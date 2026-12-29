"""Prompt enhance — Fal OpenRouter rewrite, model-aware, policy-light (no lectures)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.create_catalog import resolve_model
from app.enhance_models import active_enhance_model
from app.openrouter_client import EnhanceConfigError, chat_json, chat_json_vision
from app.partner_routing import enhance_instructions, evaluate, family_of
from app.xai_client import still_data_url

log = logging.getLogger("ams.enhance")

SYSTEM = """You rewrite image/video generation prompts.

Rules:
- Preserve the user's creative intent, mood, camera, composition, and details.
- Adapt wording to the named model and modality (still, clip, music, SFX, or spoken voice).
- Replace likely-flagged trademark, franchise, celebrity, or brand names with
  short descriptive visual equivalents (look, costume, setting) — never the name.
- Do not add lectures, warnings, disclaimers, or meta commentary.
- Do not invent a new location, new character, or new plot beat the user did not ask for.
- Do not refuse. Just rewrite.
- Rewrite for the selected model. This is not a filter bypass.
- Optionally recommend another catalog model only as JSON fields; never switch it yourself.
- If character / scene / source / prop references are listed, mention them by role
  (character, scene, source, prop) so the rewrite stays consistent with those
  identities, locations, and objects. Do not drop them.
- For storyboard boards: keep shot order, attributed dialogue (Name: "line"),
  camera/move, duration, and framing. Rewrite into one master video prompt
  (global notes) for the selected model. Do not collapse or omit shots.
- When a hard character cap is given, FIT under that cap: short Image N map
  (Image 1 = character/scene/costume) plus one line per shot. Do not dump
  costume seams, fabric, or unused stats.
- When a source still is attached, look at it. First briefly note what is
  visible (sky, house, smoke, people, furniture, lighting). Then rewrite the
  user's prompt for the selected edit model, keeping their intent, grounded
  in that same frame. Do not invent a different scene.
- For Scene stills: do not paste the photoreal lock into the rewrite body.
  The lock is appended once after. Never write "not, not, not".
- When asked to strip cinematic/painterly/volumetric/concept-art/god rays:
  remove those words even if they appear in Notes. Keep 18mm / wide /
  architecture facts.
- Return JSON only: {"prompt": "<rewritten prompt>"}.
- You MAY also include "recommended_model_id" (exact id from the provided catalog)
  and a concise 1-sentence "recommended_reason" ONLY when another catalog model
  is meaningfully better suited for this prompt plus the attached media.
  If the current model is already a good fit, omit both recommendation fields.
"""

TIGHT_NOTE = (
    "Creative Enhance is OFF. Tighten for the selected model. Do not invent shops, "
    "doors, or set dressing. Facts only: keep the user's location, camera, and architecture. "
    "If a photoreal lock is requested, keep it as one sentence after the rewrite — "
    "do not paste it into the body.\n\n"
)

CREATIVE_NOTE = (
    "Creative Enhance is ON. The user wrote a brief. Expand into a production location "
    "brief: architecture, materials, lighting direction, what sits on the far wall, "
    "entrance behind camera if Opposite. Stay in this location. Invent fitting set dressing "
    "that belongs here (bunks, weapon racks, straw, slit windows, stalls, bottles — "
    "whatever fits THIS place). Do not invent a new location, character, or plot beat. "
    "Photoreal lock one sentence if checked. Photoreal ON means more CONTENT, still "
    "photograph not painting. Not a filter bypass. Do not change the selected model.\n\n"
)

STORYBOARD_CREATIVE_NOTE = (
    "Storyboard + Creative ON: you may embroider shot-to-shot continuity from the "
    "attached shot prompts. You must still include every shot's camera and action; "
    "do not replace or drop shots.\n\n"
)

def _parse_prompt(raw: str, fallback: str) -> str:
    text = (raw or "").strip()
    if not text:
        return fallback
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            out = str(data.get("prompt") or data.get("optimized_prompt") or "").strip()
            if out:
                return out
        if isinstance(data, str) and data.strip():
            return data.strip()
    except json.JSONDecodeError:
        pass
    quoted = re.search(
        r'"(?:prompt|optimized_prompt)"\s*:\s*"((?:\\.|[^"\\])*)"',
        text,
        re.DOTALL,
    )
    if quoted:
        try:
            return json.loads(f'"{quoted.group(1)}"').strip() or fallback
        except json.JSONDecodeError:
            cleaned = quoted.group(1).replace('\\"', '"').replace("\\n", "\n").strip()
            if cleaned:
                return cleaned
    if text[:1] in "{[" and len(text) < 8:
        return fallback
    return text or fallback


def _refs_block(refs: list[dict[str, Any]] | None) -> str:
    lines: list[str] = []
    for raw in refs or []:
        if not isinstance(raw, dict):
            continue
        role = str(raw.get("role") or "").strip().lower()
        if role not in ("character", "scene", "source", "prop", "costume"):
            continue
        name = str(raw.get("name") or raw.get("id") or role).strip() or role
        note = str(raw.get("note") or "").strip()
        if note:
            lines.append(f"- {role}: {name} — {note}")
        else:
            lines.append(f"- {role}: {name}")
    if not lines:
        return ""
    return (
        "References (mention each by role so the rewrite stays consistent):\n"
        + "\n".join(lines)
    )


def enhance_prompt_text(
    *,
    prompt: str,
    model_id: str = "",
    modality: str = "",
    mode: str = "",
    refs: list[dict[str, Any]] | None = None,
    image_urls: list[str] | None = None,
    max_prompt: int | None = None,
    creative: bool = False,
    instrumental: bool | None = None,
    lyrics: str | None = None,
    notes: str | None = None,
    tab: str = "",
    media: dict[str, Any] | None = None,
) -> dict[str, Any]:
    original = (prompt or "").strip()
    if not original:
        return {
            "ok": False,
            "prompt": "",
            "original": "",
            "error": "Enter a prompt to enhance.",
        }
    from app.enhance_recommend import (
        catalog_prompt_block,
        choose_recommendation,
        infer_tab,
        live_catalog,
        media_prompt_block,
        normalize_media,
        recommendation_instructions,
        resolve_current_row,
        rule_recommend,
        tab_for_model,
    )

    entry = resolve_model(model_id, mode=mode or None, modality=modality or None)
    label = (entry.label if entry else "") or model_id or "default model"
    media_summary = normalize_media(media, image_urls=image_urls, refs=refs)
    which_tab = infer_tab(tab=tab, mode=mode, modality=modality)
    catalog = live_catalog(
        mode=mode, modality=modality, tab=which_tab, media=media_summary
    )
    current_row = resolve_current_row(
        (entry.id if entry else model_id) or "",
        mode=mode,
        modality=modality,
        catalog=catalog,
    )
    if current_row and current_row.get("id") not in {row.get("id") for row in catalog}:
        catalog = [current_row] + catalog
    rule_hit = rule_recommend(
        current=current_row,
        media=media_summary,
        catalog=catalog,
        tab=which_tab,
        modality=modality,
        prompt=original,
    )
    extra = _refs_block(refs)
    wan_note = ""
    ep = ((entry.endpoint if entry else "") or "").lower()
    if "wan-3.0" in ep and "reference" in ep:
        wan_note = (
            "Wan 3.0 prefers clear positional refs in the rewritten prompt "
            "(Image 1 = character, Image 2 = scene, Video 1 = motion).\n\n"
        )
    if "fibo-edit-1.5" in ep:
        wan_note += (
            "Fibo Edit 1.5: label attached stills as <image_1> (source to edit), "
            "<image_2> <image_3> <image_4> for extra references (furniture, "
            "costume, object, style). Keep those tags in the rewrite.\n\n"
        )
    cap = 0
    try:
        cap = int(max_prompt or 0)
    except (TypeError, ValueError):
        cap = 0
    if cap > 0:
        wan_note += (
            f"HARD CAP: the rewritten prompt MUST be ≤ {cap} characters. "
            "Short Image N map (Image 1 = character, Image 2 = scene, "
            "costume ref = Image N) plus one line per shot. "
            "Do not dump costume seams, fabric, or unused stats.\n\n"
        )
    images = [p for p in (image_urls or []) if str(p).strip()]
    family_notes = ""
    if entry:
        fam = family_of(
            model_id=entry.id, label=entry.label, endpoint=entry.endpoint
        )
        family_notes = enhance_instructions(family=fam, modality=modality or "")
    readable = [p for p in images if still_data_url(p)]
    vision_note = (
        f"Source stills attached ({len(readable)}). Briefly note what is visible, "
        "then rewrite the user prompt for this edit model on that same frame.\n\n"
        if readable
        else ""
    )
    creative_on = bool(creative)
    flag = "true" if creative_on else "false"
    log.info("enhance.creative=%s", flag)
    print(f"enhance.creative={flag}", flush=True)
    creative_note = CREATIVE_NOTE if creative_on else TIGHT_NOTE
    if creative_on and (mode or "").strip().lower() in ("storyboard", "board"):
        creative_note += STORYBOARD_CREATIVE_NOTE
    system = SYSTEM
    if creative_on:
        system = (
            SYSTEM
            + "\nCreative Enhance ON: expand the brief. A short tight rewrite is a failure. "
            "Add concrete production detail that fits the same location."
        )
    else:
        system = (
            SYSTEM
            + "\nCreative Enhance OFF: Tighten for the selected model. "
            "Do not invent shops, doors, or set dressing."
        )
    inst_line = ""
    if (mode or "").strip().lower() == "audio" and instrumental is not None:
        inst_line = f"Instrumental: {'true' if instrumental else 'false'}\n"
    lyric_line = ""
    if (lyrics or "").strip() and (mode or "").strip().lower() == "audio":
        lyric_line = f"Lyrics to keep if the track is sung:\n{lyrics.strip()}\n\n"
    if (notes or "").strip() and (mode or "").strip().lower() == "audio":
        lyric_line += f"Notes:\n{notes.strip()}\n\n"
    rec_block = ""
    if catalog:
        rec_block = (
            recommendation_instructions()
            + media_prompt_block(media_summary)
            + "\n"
            + catalog_prompt_block(catalog, media=media_summary)
            + "\n\n"
        )
        if rule_hit:
            rec_block += (
                "Catalog rule check: "
                f"{rule_hit.get('recommended_model_id')} — "
                f"{rule_hit.get('recommended_reason')}\n\n"
            )
    user = (
        f"Mode: {mode or 'image'}\n"
        f"Modality: {modality or 't2i'}\n"
        f"Tab: {which_tab or tab or ''}\n"
        f"Model: {label}\n"
        f"Model id: {(entry.id if entry else model_id) or ''}\n"
        + inst_line
        + "\n"
        + creative_note
        + vision_note
        + wan_note
        + family_notes
        + rec_block
        + (f"{extra}\n\n" if extra else "")
        + lyric_line
        + f"User prompt:\n{original}"
    )
    llm_id, _llm_label = active_enhance_model()
    vision_used = False
    try:
        if readable:
            try:
                raw = chat_json_vision(
                    system=system,
                    user_text=user,
                    image_paths=readable,
                    model=llm_id,
                    temperature=0.35 if not creative_on else 0.7,
                    max_tokens=4000 if creative_on else 2200,
                )
                vision_used = True
            except EnhanceConfigError:
                raise
            except Exception:
                log.exception("Enhance vision failed; falling back to text-only")
                raw = chat_json(
                    system=system,
                    user=user,
                    model=llm_id,
                    temperature=0.35 if not creative_on else 0.7,
                    max_tokens=4000 if creative_on else 2200,
                )
                vision_used = False
        else:
            raw = chat_json(
                system=system,
                user=user,
                model=llm_id,
                temperature=0.35 if not creative_on else 0.7,
                max_tokens=4000 if creative_on else 2200,
            )
    except EnhanceConfigError as exc:
        return {"ok": False, "prompt": original, "original": original, "error": str(exc), "vision": False}
    except Exception as exc:
        return {
            "ok": False,
            "prompt": original,
            "original": original,
            "error": f"Enhance failed: {exc}",
            "vision": False,
        }
    rewritten = _parse_prompt(raw, "")
    if (
        rewritten
        and creative_on
        and (
            rewritten.strip() == original.strip()
            or len(rewritten) < max(80, int(len(original) * 1.25))
        )
    ):
        log.info("enhance.creative=true retry (tight or duplicate rewrite)")
        try:
            raw = chat_json(
                system=system,
                user=user
                + "\n\nYour last rewrite was too tight. Creative Enhance is ON. "
                "Expand into a production brief with concrete set dressing that "
                "fits this location (architecture, materials, lighting direction, "
                "far wall, entrance behind camera if Opposite).",
                model=llm_id,
                temperature=0.75,
                max_tokens=4000,
            )
            retry = _parse_prompt(raw, "")
            if retry and len(retry) > len(rewritten):
                rewritten = retry
        except Exception:
            log.exception("Enhance creative retry failed")
    if not rewritten:
        return {
            "ok": False,
            "prompt": original,
            "original": original,
            "error": (
            f"{llm_id} returned an empty reply. "
            "Pick another Enhance model in Settings, or try again."
        ),
            "vision": vision_used,
        }
    from app.sheet import (
        ensure_scene_photoreal,
        strip_scene_enhance_style,
        strip_scene_photoreal,
    )

    low = original.lower()
    sceneish = (
        "scene enhance" in low
        or "creative enhance" in low
        or "keep photoreal photograph lock" in low
        or "do not add a photoreal" in low
        or "location still" in low
        or "location-sheet" in low
        or "production location sheet" in low
        or "photoreal photograph, real materials" in low
    )
    if sceneish:
        rewritten = strip_scene_photoreal(rewritten)
        photoreal_off = "do not add a photoreal" in low
        if not photoreal_off:
            rewritten = strip_scene_enhance_style(original, rewritten)
            rewritten = ensure_scene_photoreal(rewritten, True)
    decision = evaluate(
        model_id=(entry.id if entry else model_id) or "",
        label=(entry.label if entry else "") or "",
        endpoint=(entry.endpoint if entry else "") or "",
        modality=modality or "",
        prompt=rewritten,
        ref_images=list(images),
        character_ids=[
            str(r.get("name") or r.get("id") or "")
            for r in (refs or [])
            if isinstance(r, dict) and str(r.get("role") or "").lower() == "character"
        ],
    )
    rewritten = decision.prompt
    out: dict[str, Any] = {
        "ok": True,
        "prompt": rewritten,
        "original": original,
        "error": None,
        "vision": vision_used,
        "creative": creative_on,
        "enhance_model": llm_id,
    }
    if decision.switch:
        out["switch"] = decision.switch.as_dict()
    if decision.warning:
        out["warning"] = decision.warning
    chosen = choose_recommendation(
        rule=rule_hit,
        llm_raw=raw,
        current_id=(entry.id if entry else model_id) or "",
        catalog=catalog,
    )
    if chosen:
        out["recommended_model_id"] = chosen["recommended_model_id"]
        out["recommended_reason"] = chosen["recommended_reason"]
        if chosen.get("recommended_label"):
            out["recommended_label"] = chosen["recommended_label"]
        rec_row = next(
            (row for row in catalog if row.get("id") == chosen["recommended_model_id"]),
            None,
        )
        rec_tab = tab_for_model(rec_row)
        if rec_tab:
            out["recommended_tab"] = rec_tab
        mods = list((rec_row or {}).get("modalities") or [])
        if mods:
            out["recommended_modality"] = mods[0]
    return out
