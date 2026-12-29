"""Enhance-time model recommendations.

Two lightweight layers, no extra LLM round-trip:
1. Deterministic catalog rule checks against attached media.
2. Optional LLM fields on the existing Enhance JSON reply.

``recommended_model_id`` is kept only when it is an exact live-catalog id
and differs from the current model.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.create_catalog import (
    ModelEntry,
    default_model_for,
    list_models_for_ui,
    resolve_model,
)

_OPENISH = (
    "flux",
    "wan",
    "happy-wan",
    "happy wan",
    "ltx",
    "qwen",
    "hunyuan",
    "stable-audio",
    "stable audio",
    "cassette",
    "fibo",
    "bria",
)

_RESTRICTIVE = (
    "seedance",
    "veo",
    "kling",
    "gemini-omni",
    "gemini omni",
    "nano-banana",
    "nano banana",
    "ideogram",
    "hailuo",
    "minimax",
)


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, (list, tuple)):
        return [item for item in value if item not in (None, "")]
    return []


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def infer_tab(*, tab: str = "", mode: str = "", modality: str = "") -> str:
    raw = (tab or "").strip().lower()
    if raw in ("image", "edit", "video", "extend", "audio", "upscale"):
        return raw
    mod = (modality or "").strip().lower()
    md = (mode or "").strip().lower()
    if md == "audio" or mod in ("music", "sfx", "video_sfx", "voiceover", "voice"):
        return "audio"
    if md == "tool" or mod == "upscale":
        return "upscale"
    if mod in ("i2i", "r2i", "region"):
        return "edit"
    if mod == "extend":
        return "extend"
    if md == "video" or mod in ("t2v", "i2v", "r2v", "v2v", "bridge"):
        return "video"
    return "image"


def normalize_media(
    media: dict[str, Any] | None = None,
    *,
    image_urls: list[str] | None = None,
    refs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Normalize attached-media summary from the panel or web app."""
    raw = media if isinstance(media, dict) else {}
    slots_in = raw.get("slots") if isinstance(raw.get("slots"), list) else []
    slots: list[dict[str, str]] = []
    for row in slots_in:
        if not isinstance(row, dict):
            continue
        role = str(row.get("role") or row.get("slot") or "").strip().lower()
        kind = str(row.get("kind") or "").strip().lower()
        if role in ("start", "start_still", "start_image"):
            role = "start"
        elif role in ("end", "end_still", "end_image"):
            role = "end"
        elif role in ("clip", "source_video", "video"):
            role = "clip"
        elif role in ("ref", "refs", "ref_images", "reference"):
            role = "refs"
        if kind not in ("image", "video", "audio"):
            if role == "clip":
                kind = "video"
            elif role in ("start", "end", "refs"):
                kind = "image"
        if role:
            slots.append({"role": role, "kind": kind or "image"})

    counts_in = raw.get("counts") if isinstance(raw.get("counts"), dict) else {}
    start = bool(raw.get("start") or raw.get("has_start"))
    end = bool(raw.get("end") or raw.get("has_end"))
    clip = bool(raw.get("clip") or raw.get("has_clip") or raw.get("video"))
    ref_count = _int(raw.get("refs") or raw.get("ref_count") or counts_in.get("refs"))
    image_count = _int(raw.get("images") or counts_in.get("image") or counts_in.get("images"))
    video_count = _int(raw.get("videos") or counts_in.get("video") or counts_in.get("videos"))
    audio_count = _int(raw.get("audios") or counts_in.get("audio") or counts_in.get("audios"))

    if slots:
        start = start or any(row["role"] == "start" for row in slots)
        end = end or any(row["role"] == "end" for row in slots)
        clip = clip or any(row["role"] == "clip" or row["kind"] == "video" for row in slots)
        if not ref_count:
            ref_count = sum(1 for row in slots if row["role"] == "refs")
        if not image_count:
            image_count = sum(1 for row in slots if row["kind"] == "image")
        if not video_count:
            video_count = sum(1 for row in slots if row["kind"] == "video")
        if not audio_count:
            audio_count = sum(1 for row in slots if row["kind"] == "audio")

    urls = [str(p).strip() for p in (image_urls or []) if str(p).strip()]
    if urls and not image_count:
        image_count = len(urls)
        if not start:
            start = True
        if image_count > 1 and not ref_count:
            ref_count = image_count - 1
        if image_count > 1 and not end and not ref_count:
            ref_count = image_count - 1

    ref_roles = 0
    for row in refs or []:
        if isinstance(row, dict) and str(row.get("role") or "").strip():
            ref_roles += 1
    if ref_roles and not ref_count:
        ref_count = ref_roles

    if start and image_count < 1:
        image_count = 1
    if end:
        image_count = max(image_count, (1 if start else 0) + 1 + ref_count)
    if clip:
        video_count = max(video_count, 1)

    kinds = []
    if image_count:
        kinds.append("image")
    if video_count:
        kinds.append("video")
    if audio_count:
        kinds.append("audio")

    return {
        "slots": slots,
        "start": start,
        "end": end,
        "clip": clip,
        "refs": ref_count,
        "images": image_count,
        "videos": video_count,
        "audios": audio_count,
        "kinds": kinds,
        "counts": {
            "image": image_count,
            "video": video_count,
            "audio": audio_count,
            "refs": ref_count,
            "start": 1 if start else 0,
            "end": 1 if end else 0,
            "clip": 1 if clip else 0,
        },
    }


def _entry_row(entry: ModelEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "label": entry.label,
        "mode": entry.mode,
        "modalities": list(entry.modalities),
        "endpoint": entry.endpoint,
        "notes": entry.notes or "",
        "required_slots": list(entry.required_slots),
        "optional_slots": list(entry.optional_slots),
        "supports_end_frame": bool(entry.supports_end_frame or entry.requires_end_frame),
        "requires_end_frame": bool(entry.requires_end_frame),
        "size_limits": dict(entry.size_limits or {}),
        "aspect_choices": list(entry.aspect_choices or ()),
        "duration_enum": list(entry.duration_enum or ()),
        "duration_min": entry.duration_min,
        "duration_max": entry.duration_max,
        "tags": list(entry.tags or ()),
    }


def _audio_row(spec: Any, category: str) -> dict[str, Any]:
    cat = str(getattr(spec, "category", "") or category or "")
    needs_clip = cat == "video_sfx"
    return {
        "id": f"audio:{spec.key}",
        "label": spec.label,
        "mode": "audio",
        "modalities": [cat],
        "endpoint": spec.endpoint,
        "notes": spec.notes or "",
        "required_slots": ["source_video"] if needs_clip else [],
        "optional_slots": [],
        "supports_end_frame": False,
        "requires_end_frame": False,
        "size_limits": {},
        "aspect_choices": [],
        "duration_enum": [],
        "duration_min": getattr(spec, "duration_min_s", None),
        "duration_max": getattr(spec, "duration_max_s", None),
        "tags": [cat] if cat else [],
    }


def _tool_row(row: dict[str, Any]) -> dict[str, Any]:
    kind = str(row.get("kind") or "image")
    required = ["source_video"] if kind == "video" else ["start_still"]
    return {
        "id": str(row.get("id") or ""),
        "label": str(row.get("label") or row.get("id") or ""),
        "mode": "tool",
        "modalities": ["upscale"],
        "endpoint": str(row.get("endpoint") or ""),
        "notes": str(row.get("notes") or ""),
        "required_slots": required,
        "optional_slots": [],
        "supports_end_frame": False,
        "requires_end_frame": False,
        "size_limits": {},
        "aspect_choices": [],
        "duration_enum": [],
        "duration_min": None,
        "duration_max": None,
        "tags": ["upscale", kind],
        "kind": kind,
    }


def live_catalog(
    *,
    mode: str = "",
    modality: str = "",
    tab: str = "",
    media: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Live catalog subset the Enhance recommender may pick from."""
    summary = media if isinstance(media, dict) and "counts" in media else normalize_media(media)
    which = infer_tab(tab=tab, mode=mode, modality=modality)
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(row: dict[str, Any] | None) -> None:
        if not row:
            return
        mid = str(row.get("id") or "").strip()
        if not mid or mid in seen:
            return
        seen.add(mid)
        rows.append(row)

    if which == "audio" or (mode or "").strip().lower() == "audio":
        from app.audio_service import ui_audio_registries
        from app.catalog_policy import is_superseded

        kinds = []
        want = (modality or "").strip().lower()
        if want:
            kinds.append(want)
        if summary.get("clip") and "video_sfx" not in kinds:
            kinds.append("video_sfx")
        if not kinds:
            kinds = ["music", "sfx", "video_sfx", "voiceover"]
        for kind in kinds:
            for category, registry in ui_audio_registries(kind).items():
                for spec in registry.values():
                    if getattr(spec, "hidden", False) or is_superseded(spec.endpoint):
                        continue
                    _add(_audio_row(spec, category))
        return rows

    if which == "upscale" or (mode or "").strip().lower() == "tool":
        from app.tools_service import list_tools

        # Always expose both lanes so Enhance can recommend across Image / Video.
        for row in list_tools("upscale", "image"):
            _add(_tool_row(row))
        for row in list_tools("upscale", "video"):
            _add(_tool_row(row))
        return rows

    want_mode = (mode or "").strip().lower() or None
    want_mod = (modality or "").strip().lower() or None
    modalities: list[str | None] = []
    if which == "edit":
        modalities = ["i2i", "r2i"]
        want_mode = "image"
    elif which == "image":
        modalities = ["t2i", "r2i"] if (summary.get("refs") or 0) > 0 else ["t2i"]
        want_mode = "image"
    elif which == "extend":
        modalities = ["extend"]
        want_mode = "video"
    elif which == "video":
        modalities = (
            ["v2v", "extend", "i2v", "t2v", "r2v", "bridge"]
            if summary.get("clip")
            else ["i2v", "t2v", "r2v", "bridge", "v2v"]
        )
        want_mode = "video"
    elif want_mod:
        modalities = [want_mod]
    else:
        modalities = [None]

    if want_mode in ("image", "video") or want_mode is None:
        for mod in modalities:
            for entry in list_models_for_ui(want_mode, mod):
                _add(_entry_row(entry))
        if want_mod and want_mod not in {(m or "") for m in modalities}:
            for entry in list_models_for_ui(want_mode, want_mod):
                _add(_entry_row(entry))
    if which == "video" and summary.get("clip"):
        from app.tools_service import list_tools

        for row in list_tools("upscale", "video"):
            _add(_tool_row(row))
    if which in ("image", "edit") and (summary.get("start") or _int(summary.get("images")) > 0):
        from app.tools_service import list_tools

        for row in list_tools("upscale", "image"):
            _add(_tool_row(row))
    return rows


def catalog_ids(catalog: list[dict[str, Any]]) -> set[str]:
    return {str(row.get("id") or "") for row in catalog if row.get("id")}


def lookup_row(catalog: list[dict[str, Any]], model_id: str) -> dict[str, Any] | None:
    want = (model_id or "").strip()
    if not want:
        return None
    for row in catalog:
        if str(row.get("id") or "") == want:
            return row
    low = want.lower()
    for row in catalog:
        if str(row.get("id") or "").lower() == low:
            return row
        if str(row.get("label") or "").lower() == low:
            return row
        if str(row.get("endpoint") or "").lower() == low:
            return row
    return None


def resolve_current_row(
    model_id: str,
    *,
    mode: str = "",
    modality: str = "",
    catalog: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    hit = lookup_row(catalog or [], model_id)
    if hit:
        return hit
    entry = resolve_model(model_id, mode=mode or None, modality=modality or None)
    if entry:
        return _entry_row(entry)
    if (model_id or "").startswith("audio:") or (mode or "") == "audio":
        from app.audio_service import resolve_audio_spec

        spec = resolve_audio_spec(model_id, modality or None)
        if spec:
            return _audio_row(spec, spec.category)
    if (model_id or "").startswith("tool:") or (mode or "") == "tool":
        from app.tools_service import list_tools

        want = (model_id or "").strip()
        for kind in ("image", "video"):
            for row in list_tools("upscale", kind):
                tool = _tool_row(row)
                if tool.get("id") == want or str(row.get("key") or "") == want:
                    return tool
    return None


def max_refs(row: dict[str, Any] | None) -> int:
    if not row:
        return 0
    limits = row.get("size_limits") if isinstance(row.get("size_limits"), dict) else {}
    n = _int(limits.get("max_ref_images") if limits.get("max_ref_images") is not None else limits.get("max_refs"))
    if n > 0:
        return n
    slots = list(row.get("required_slots") or []) + list(row.get("optional_slots") or [])
    if "ref_images" in slots:
        return 4
    return 0


def takes_video(row: dict[str, Any] | None) -> bool:
    if not row:
        return False
    slots = list(row.get("required_slots") or []) + list(row.get("optional_slots") or [])
    if "source_video" in slots:
        return True
    mods = [str(m).lower() for m in (row.get("modalities") or [])]
    return any(m in ("v2v", "extend", "video_sfx") for m in mods)


def supports_end(row: dict[str, Any] | None) -> bool:
    if not row:
        return False
    if row.get("supports_end_frame") or row.get("requires_end_frame"):
        return True
    return False


def image_load(media: dict[str, Any]) -> int:
    images = _int(media.get("images"))
    refs = _int(media.get("refs"))
    start = 1 if media.get("start") else 0
    end = 1 if media.get("end") else 0
    return max(images, start + end + refs, refs)


def _blob(row: dict[str, Any]) -> str:
    return " ".join(
        str(row.get(key) or "")
        for key in ("id", "label", "endpoint", "notes")
    ).lower()


def is_openish(row: dict[str, Any]) -> bool:
    blob = _blob(row)
    return any(token in blob for token in _OPENISH)


def is_restrictive(row: dict[str, Any]) -> bool:
    blob = _blob(row)
    return any(token in blob for token in _RESTRICTIVE)


def fits_media(row: dict[str, Any], media: dict[str, Any]) -> bool:
    if media.get("clip") and not takes_video(row) and "start_still" not in (
        list(row.get("required_slots") or []) + list(row.get("optional_slots") or [])
    ):
        mods = [str(m).lower() for m in (row.get("modalities") or [])]
        if "video_sfx" not in mods and row.get("mode") != "tool":
            return False
    if media.get("clip") and row.get("mode") == "audio":
        mods = [str(m).lower() for m in (row.get("modalities") or [])]
        if "video_sfx" not in mods:
            return False
    if media.get("end") and not supports_end(row) and row.get("mode") == "video":
        return False
    load = image_load(media)
    cap = max_refs(row)
    required = list(row.get("required_slots") or [])
    if load > 1 and cap <= 1 and "ref_images" not in required:
        # Single-image models cannot use extra stills.
        if media.get("refs") or (media.get("start") and media.get("end") and not supports_end(row)):
            if not (media.get("end") and supports_end(row)):
                if cap <= 1 and (media.get("refs") or load > 1 and not media.get("end")):
                    return False
    if media.get("refs") and cap and media["refs"] > cap:
        return False
    if "start_still" in required and not media.get("start") and not media.get("images"):
        if not media.get("clip"):
            return False
    if "source_video" in required and not media.get("clip"):
        return False
    if "end_still" in required and not media.get("end"):
        return False
    return True


def _pick(
    catalog: list[dict[str, Any]],
    *,
    current_id: str,
    media: dict[str, Any],
    predicate,
    prefer_open: bool = False,
    prefer_mods: list[str] | None = None,
) -> dict[str, Any] | None:
    wanted = [str(m).lower() for m in (prefer_mods or []) if m]
    needed_refs = max(_int(media.get("refs")), 1 if image_load(media) > 1 else 0)
    scored: list[tuple[tuple[int, int, int, int, int], dict[str, Any]]] = []
    for row in catalog:
        mid = str(row.get("id") or "")
        if not mid or mid == current_id:
            continue
        if not predicate(row):
            continue
        mods = [str(m).lower() for m in (row.get("modalities") or [])]
        cap = max_refs(row)
        score = (
            1 if fits_media(row, media) else 0,
            1 if wanted and any(m in wanted for m in mods) else 0,
            1 if prefer_open and is_openish(row) else 0,
            0 if prefer_open and is_restrictive(row) else 1,
            -abs((cap or 0) - needed_refs) if needed_refs else 0,
        )
        scored.append((score, row))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


_RESTYLE_HINTS = (
    "3d",
    "playblast",
    "previz",
    "previs",
    "blender",
    "unreal",
    "maya",
    "cinema 4d",
    "photoreal",
    "photo real",
    "photo-real",
    "layout pass",
    "realistic scene",
    "realistic remake",
    "cinematic styling",
    "cinematic scene",
    "camera movement",
    "camera motion",
    "exact camera",
    "follow the camera",
    "following the camera",
    "following the exact camera",
    "same camera",
    "keep the camera",
    "keep camera",
    "actions in the clip",
    "same actions",
    "keep the motion",
    "keep motion",
    "keep the action",
)

_RESTYLE_VERBS = (
    "remake",
    "restyle",
    "re-style",
    "recreate",
    "re-create",
    "transform",
    "convert",
    "turn this",
    "turn the clip",
    "make this",
    "make it",
)

_RESTYLE_LOOKS = (
    "realistic",
    "photoreal",
    "photo real",
    "cinematic",
    "live action",
    "live-action",
    "real scene",
    "real-world",
)

_UPSCALE_HINTS = (
    "upscale",
    "up scale",
    "upscaling",
    "up-scale",
    "image quality",
    "video quality",
    "picture quality",
    "higher quality",
    "increase the quality",
    "increase quality",
    "better quality",
    "sharpen",
    "sharper",
    "clean up",
    "cleanup",
    "clean-up",
    "denoise",
    "de-noise",
    "4k",
    "8k",
    "1080p",
    "higher resolution",
    "super resolution",
    "super-resolution",
    "super res",
)

_GRADE_HINTS = (
    "color grade",
    "colour grade",
    "color-grade",
    "colour-grade",
    "rec 709",
    "rec.709",
    "rec709",
    "bt.709",
    "bt 709",
    "bt709",
    "clean grade",
)

_BIT_DEPTH_HINTS = (
    "8-bit to 10-bit",
    "8 bit to 10 bit",
    "8-bit to 10 bit",
    "8 bit to 10-bit",
    "8-bit→10-bit",
    "8-bit -> 10-bit",
    "bit-depth",
    "bit depth",
    "bitdepth",
    "deband",
    "de-band",
    "debanding",
    "reduce banding",
    "reducing banding",
    "banding",
    "10-bit sdr",
    "10 bit sdr",
    "to 10-bit",
    "to 10 bit",
)


def _prompt_text(prompt: str) -> str:
    return (prompt or "").strip().lower()


def _wants_3d_restyle(prompt: str) -> bool:
    text = _prompt_text(prompt)
    if not text:
        return False
    if any(hint in text for hint in _RESTYLE_HINTS):
        return True
    has_verb = any(verb in text for verb in _RESTYLE_VERBS)
    has_look = any(look in text for look in _RESTYLE_LOOKS)
    keeps_camera = any(
        token in text
        for token in (
            "camera",
            "camera movement",
            "camera motion",
            "actions in the clip",
            "same motion",
            "same action",
        )
    )
    return bool(has_verb and has_look) or bool(has_look and keeps_camera)


def _wants_quality_upscale(prompt: str) -> bool:
    text = _prompt_text(prompt)
    if not text:
        return False
    return any(hint in text for hint in _UPSCALE_HINTS)


def _wants_color_grade(prompt: str) -> bool:
    text = _prompt_text(prompt)
    if not text:
        return False
    return any(hint in text for hint in _GRADE_HINTS)


def _wants_upscale(prompt: str) -> bool:
    return _wants_quality_upscale(prompt) or _wants_color_grade(prompt)


def _wants_rec709(prompt: str) -> bool:
    text = _prompt_text(prompt)
    return any(
        hint in text
        for hint in ("rec 709", "rec.709", "rec709", "bt.709", "bt 709", "bt709")
    )


def _wants_bit_depth(prompt: str) -> bool:
    text = _prompt_text(prompt)
    if not text:
        return False
    return any(hint in text for hint in _BIT_DEPTH_HINTS)


def _wants_8k(prompt: str) -> bool:
    return "8k" in _prompt_text(prompt)


def _wants_4k(prompt: str) -> bool:
    text = _prompt_text(prompt)
    return "4k" in text or "2160" in text


def _happy_wan_edit_row(catalog: list[dict[str, Any]]) -> dict[str, Any] | None:
    preferred = (
        "vision:happy wan prime edit",
        "vision:happy wan us prime edit",
    )
    by_id = {str(row.get("id") or ""): row for row in catalog}
    for mid in preferred:
        if mid in by_id:
            return by_id[mid]
    for row in catalog:
        blob = f"{row.get('id') or ''} {row.get('label') or ''} {row.get('endpoint') or ''}".lower()
        if "happy wan" in blob and "edit" in blob and "v2v" in [
            str(m).lower() for m in (row.get("modalities") or [])
        ]:
            return row
    return None


def _is_upscale_row(row: dict[str, Any] | None, *, kind: str = "") -> bool:
    if not row:
        return False
    mods = [str(m).lower() for m in (row.get("modalities") or [])]
    if row.get("mode") != "tool" and "upscale" not in mods:
        return False
    if not kind:
        return True
    row_kind = str(row.get("kind") or "").strip().lower()
    if row_kind:
        return row_kind == kind
    tags = [str(t).lower() for t in (row.get("tags") or [])]
    return kind in tags


def _pick_named(
    catalog: list[dict[str, Any]],
    preferred: tuple[str, ...],
) -> dict[str, Any] | None:
    by_id = {str(row.get("id") or ""): row for row in catalog}
    for mid in preferred:
        if mid in by_id:
            return by_id[mid]
    return None


def _is_bit_depth_row(row: dict[str, Any] | None) -> bool:
    if not row:
        return False
    blob = f"{row.get('id') or ''} {row.get('label') or ''} {row.get('endpoint') or ''}".lower()
    return "bit depth" in blob or "bit-depth" in blob or "bit-depth/video" in blob


def _bit_depth_row(catalog: list[dict[str, Any]]) -> dict[str, Any] | None:
    hit = _pick_named(catalog, ("tool:topaz bit depth",))
    if hit:
        return hit
    for row in catalog:
        if _is_bit_depth_row(row):
            return row
    return None


def _video_upscale_row(
    catalog: list[dict[str, Any]],
    prompt: str = "",
) -> dict[str, Any] | None:
    """Best live video upscaler for a quality request.

    None of the current video upscalers take a free-text prompt or apply a
    Rec.709 color grade. SeedVR2 is the default general temporal upscale.
    Gemini Omni Flash 1.2 is the fast 4K path. LTX 2.5 reaches 8K.
    Topaz 8-bit to 10-bit SDR is not an upscaler.
    """
    preferred: list[str] = []
    if _wants_8k(prompt):
        preferred.extend(("tool:ltx 2.5 video", "tool:gemini omni 1.2 video", "tool:seedvr video"))
    elif _wants_4k(prompt):
        preferred.extend(("tool:gemini omni 1.2 video", "tool:ltx 2.5 video", "tool:seedvr video"))
    preferred.extend(
        (
            "tool:seedvr video",
            "tool:gemini omni 1.2 video",
            "tool:ltx 2.5 video",
            "tool:bytedance video",
            "tool:topaz proteus",
        )
    )
    hit = _pick_named(catalog, tuple(preferred))
    if hit and not _is_bit_depth_row(hit):
        return hit
    for row in catalog:
        if _is_upscale_row(row, kind="video") and not _is_bit_depth_row(row):
            return row
    return None


def _image_upscale_row(catalog: list[dict[str, Any]]) -> dict[str, Any] | None:
    hit = _pick_named(
        catalog,
        (
            "tool:topaz",
            "tool:seedvr",
            "tool:topaz wonder",
            "tool:nano banana 3 upsample",
            "tool:recraft crisp",
        ),
    )
    if hit:
        return hit
    for row in catalog:
        if _is_upscale_row(row, kind="image"):
            return row
    return None


def rule_recommend(
    *,
    current: dict[str, Any] | None,
    media: dict[str, Any],
    catalog: list[dict[str, Any]],
    tab: str = "",
    modality: str = "",
    prompt: str = "",
) -> dict[str, str] | None:
    """Return a catalog recommendation when attached media mismatches the model."""
    if not current or not catalog:
        return None
    current_id = str(current.get("id") or "")
    which = infer_tab(tab=tab, modality=modality)

    current_mods = [str(m).lower() for m in (current.get("modalities") or [])]
    if media.get("clip") and _wants_3d_restyle(prompt):
        pick = _happy_wan_edit_row(catalog)
        if pick and str(pick.get("id") or "") != current_id:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": (
                    "Happy Wan Prime Edit Video keeps the camera and actions "
                    "and restyles the clip toward a photoreal cinematic scene."
                ),
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if (
        media.get("clip")
        and _wants_bit_depth(prompt)
        and not _wants_quality_upscale(prompt)
        and not _is_bit_depth_row(current)
    ):
        pick = _bit_depth_row(catalog)
        if pick and str(pick.get("id") or "") != current_id:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": (
                    "This asks for 8-bit to 10-bit conversion or debanding — "
                    "Topaz 8-bit to 10-bit SDR keeps the source resolution and "
                    "reduces banding."
                ),
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if media.get("clip") and _wants_upscale(prompt) and not (
        _is_upscale_row(current, kind="video") and not _is_bit_depth_row(current)
    ):
        pick = _video_upscale_row(catalog, prompt)
        if pick and str(pick.get("id") or "") != current_id:
            label = pick.get("label") or pick["id"]
            if _wants_color_grade(prompt) or _wants_rec709(prompt):
                reason = (
                    f"{label} handles the video quality upscale. The Rec.709 "
                    "color grade still needs to be done separately, for example "
                    "on Resolve's Color page."
                )
            else:
                reason = (
                    "This asks to raise clip quality — a video upscaler on the "
                    "Upscale tab fits better than a generate or edit model."
                )
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": reason,
                "recommended_label": label,
                "source": "rules",
            }

    still_attached = bool(media.get("start") or _int(media.get("images")) > 0)
    if (
        still_attached
        and not media.get("clip")
        and _wants_upscale(prompt)
        and not _is_upscale_row(current, kind="image")
        and which in ("image", "edit", "upscale", "")
    ):
        pick = _image_upscale_row(catalog)
        if pick and str(pick.get("id") or "") != current_id:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": (
                    "This asks to sharpen or upscale the still — an image "
                    "upscaler on the Upscale tab fits better."
                ),
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if media.get("clip") and not takes_video(current):
        prefer = ["video_sfx"] if (which == "audio" or current.get("mode") == "audio") else ["v2v", "extend"]
        pick = _pick(
            catalog,
            current_id=current_id,
            media=media,
            predicate=lambda row: takes_video(row),
            prefer_mods=prefer,
        )
        if pick:
            if which == "audio" or (current.get("mode") == "audio"):
                reason = "A video clip is attached — this model fits Video SFX better."
            elif which == "edit":
                reason = "A video clip is attached — a video-edit model fits better than a still editor."
            else:
                reason = "A video clip is attached — this model can use the clip."
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": reason,
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if media.get("end") and media.get("start") and not supports_end(current):
        pick = _pick(
            catalog,
            current_id=current_id,
            media=media,
            predicate=lambda row: supports_end(row),
            prefer_mods=["i2v", "bridge"] + current_mods,
        )
        if pick:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": "Start and End frames are attached, and this model does not support an end frame.",
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    refs = _int(media.get("refs"))
    load = image_load(media)
    cap = max_refs(current)
    extra_stills = refs > 0 or load > 1
    if extra_stills and cap <= 1 and not (media.get("end") and supports_end(current) and refs == 0):
        pick = _pick(
            catalog,
            current_id=current_id,
            media=media,
            predicate=lambda row: max_refs(row) >= max(2, load if not media.get("end") else refs + 1),
            prefer_mods=current_mods or ["i2i", "r2i"],
        )
        if pick:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": "Multiple reference images are attached, and this model only takes a single image.",
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if refs and cap and refs > cap:
        pick = _pick(
            catalog,
            current_id=current_id,
            media=media,
            predicate=lambda row: max_refs(row) >= refs,
            prefer_mods=current_mods,
        )
        if pick:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": f"This model accepts up to {cap} refs, and {refs} are attached.",
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    if which == "video" and refs >= 2 and "r2v" not in [str(m).lower() for m in (current.get("modalities") or [])]:
        pick = _pick(
            catalog,
            current_id=current_id,
            media=media,
            predicate=lambda row: "r2v" in [str(m).lower() for m in (row.get("modalities") or [])]
            and max_refs(row) >= refs,
            prefer_mods=["r2v"],
        )
        if pick:
            return {
                "recommended_model_id": pick["id"],
                "recommended_reason": "Several reference stills are attached — a reference-to-video model fits better.",
                "recommended_label": pick.get("label") or pick["id"],
                "source": "rules",
            }

    return None


def _clip_relevant(row: dict[str, Any]) -> bool:
    mods = [str(m).lower() for m in (row.get("modalities") or [])]
    if "v2v" in mods or "extend" in mods:
        return True
    if _is_upscale_row(row, kind="video"):
        return True
    return takes_video(row)


def _prompt_catalog_rows(
    catalog: list[dict[str, Any]],
    media: dict[str, Any] | None,
    *,
    limit: int,
) -> list[dict[str, Any]]:
    summary = media if isinstance(media, dict) else {}
    rows = list(catalog)
    if summary.get("clip"):
        relevant = [row for row in rows if _clip_relevant(row)]
        if relevant:
            rows = relevant
        def _rank(row: dict[str, Any]) -> tuple[int, str]:
            mods = [str(m).lower() for m in (row.get("modalities") or [])]
            if "v2v" in mods:
                bucket = 0
            elif _is_upscale_row(row, kind="video"):
                bucket = 1
            elif "extend" in mods:
                bucket = 2
            else:
                bucket = 3
            return (bucket, str(row.get("id") or ""))

        rows = sorted(rows, key=_rank)
        return rows
    if summary.get("start") or _int(summary.get("images")) > 0:
        fitting = [row for row in rows if fits_media(row, summary) or _is_upscale_row(row, kind="image")]
        if fitting:
            rows = fitting
        rows = sorted(
            rows,
            key=lambda row: (0 if _is_upscale_row(row, kind="image") else 1, str(row.get("id") or "")),
        )
        return rows[: max(limit, len(rows))]
    return rows[:limit]


def catalog_prompt_block(
    catalog: list[dict[str, Any]],
    *,
    limit: int = 28,
    media: dict[str, Any] | None = None,
) -> str:
    lines = [
        "Live catalog subset (recommend ONLY an exact id from this list, or omit both recommendation fields):"
    ]
    note_cap = 80 if media and media.get("clip") else 140
    for row in _prompt_catalog_rows(catalog, media, limit=limit):
        bits = [str(row.get("id") or ""), str(row.get("label") or "")]
        cap = max_refs(row)
        flags = []
        if supports_end(row):
            flags.append("end-frame")
        if takes_video(row):
            flags.append("video-clip")
        if cap:
            flags.append(f"refs<={cap}")
        if _is_upscale_row(row):
            flags.append("upscale")
            flags.append("no-prompt")
            kind = str(row.get("kind") or "")
            if kind:
                flags.append(kind)
        req = ",".join(row.get("required_slots") or []) or "text"
        note = str(row.get("notes") or "").strip().replace("\n", " ")
        if note:
            note = note[:note_cap].rstrip()
        lines.append(
            f"- {bits[0]} | {bits[1]} | needs:{req}"
            + (f" | {', '.join(flags)}" if flags else "")
            + (f" | {note}" if note else "")
        )
    return "\n".join(lines)


def media_prompt_block(media: dict[str, Any]) -> str:
    roles = []
    if media.get("start"):
        roles.append("start")
    if media.get("end"):
        roles.append("end")
    if media.get("clip"):
        roles.append("clip")
    if media.get("refs"):
        roles.append(f"refs×{media['refs']}")
    kinds = ",".join(media.get("kinds") or []) or "none"
    return (
        "Attached media: "
        f"roles={'+'.join(roles) or 'none'}; "
        f"kinds={kinds}; "
        f"images={media.get('images') or 0}; "
        f"videos={media.get('videos') or 0}; "
        f"audio={media.get('audios') or 0}."
    )


def recommendation_instructions() -> str:
    return (
        "Optional model recommendation: rewrite for the CURRENT selected model. "
        "Do not change the selected model in the rewrite. "
        "ONLY if another catalog model is meaningfully better suited for this prompt "
        "plus the attached media, also return recommended_model_id (exact id from the "
        "catalog list) and a concise 1-sentence recommended_reason. "
        "The recommended model may live on another tab (Video→Video, Upscale, Extend). "
        "If a video clip is attached and the user asks to raise quality, upscale, "
        "sharpen, clean up, or also mentions a Rec.709 / color grade, recommend a "
        "real video upscaler. Current video upscalers do not take a free-text prompt "
        "and do not apply a color grade: SeedVR2 is the default general temporal "
        "upscale; Gemini Omni Flash 1.2 · Upscale Video is the fast 4K path; "
        "LTX 2.5 · Upscale reaches 8K. If you recommend an upscaler for a grade "
        "request, say in recommended_reason that the upscaler handles quality and "
        "the Rec.709 grade still needs to be done separately, for example on "
        "Resolve's Color page. Do NOT recommend Topaz 8-bit to 10-bit SDR for "
        "quality, upscale, or Rec.709 grade requests — it keeps source resolution "
        "and only reduces banding. Recommend Topaz 8-bit to 10-bit SDR only when "
        "the user specifically asks for 8-bit to 10-bit, bit-depth conversion, or "
        "debanding. "
        "If a clip is attached and the user asks to remake, restyle, or transform it "
        "into a realistic or cinematic scene while keeping the camera movement or "
        "actions, recommend Happy Wan Prime · Edit Video even when they never say "
        "3D, Blender, or playblast. "
        "If a still is attached and the user asks to sharpen, upscale, or clean it "
        "up, recommend an image upscaler. "
        "If the current model is already a good fit, omit both fields.\n"
    )


def parse_llm_recommendation(raw: str) -> dict[str, str]:
    text = (raw or "").strip()
    if not text:
        return {}
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    data: Any = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                data = None
    if not isinstance(data, dict):
        rec_id = ""
        reason = ""
        id_m = re.search(r'"recommended_model_id"\s*:\s*"((?:\\.|[^"\\])*)"', text)
        reason_m = re.search(r'"recommended_reason"\s*:\s*"((?:\\.|[^"\\])*)"', text)
        if id_m:
            rec_id = id_m.group(1).strip()
        if reason_m:
            reason = reason_m.group(1).strip()
        out: dict[str, str] = {}
        if rec_id:
            out["recommended_model_id"] = rec_id
        if reason:
            out["recommended_reason"] = reason
        return out
    rec_id = str(data.get("recommended_model_id") or "").strip()
    reason = str(data.get("recommended_reason") or "").strip()
    out = {}
    if rec_id:
        out["recommended_model_id"] = rec_id
    if reason:
        out["recommended_reason"] = reason[:240]
    return out


def validate_recommendation(
    rec_id: str,
    *,
    current_id: str,
    catalog: list[dict[str, Any]],
) -> dict[str, Any] | None:
    want = (rec_id or "").strip()
    if not want:
        return None
    if want == (current_id or "").strip():
        return None
    ids = catalog_ids(catalog)
    if want not in ids:
        return None
    return lookup_row(catalog, want)


def choose_recommendation(
    *,
    rule: dict[str, str] | None,
    llm_raw: str,
    current_id: str,
    catalog: list[dict[str, Any]],
) -> dict[str, str] | None:
    if rule:
        hit = validate_recommendation(
            rule.get("recommended_model_id") or "",
            current_id=current_id,
            catalog=catalog,
        )
        if hit:
            return {
                "recommended_model_id": hit["id"],
                "recommended_reason": rule.get("recommended_reason")
                or "Another catalog model fits the attached media better.",
                "recommended_label": hit.get("label") or hit["id"],
            }
    parsed = parse_llm_recommendation(llm_raw)
    hit = validate_recommendation(
        parsed.get("recommended_model_id") or "",
        current_id=current_id,
        catalog=catalog,
    )
    if not hit:
        return None
    reason = (parsed.get("recommended_reason") or "").strip()
    if not reason:
        reason = f"{hit.get('label') or hit['id']} fits this prompt and attached media better."
    # Keep it to one sentence.
    reason = reason.split("\n")[0].strip()
    if len(reason) > 180:
        reason = reason[:177].rstrip() + "…"
    return {
        "recommended_model_id": hit["id"],
        "recommended_reason": reason,
        "recommended_label": hit.get("label") or hit["id"],
    }


def tab_for_model(row: dict[str, Any] | None) -> str:
    if not row:
        return ""
    mode = str(row.get("mode") or "")
    mods = [str(m).lower() for m in (row.get("modalities") or [])]
    if mode == "audio" or any(m in ("music", "sfx", "video_sfx", "voiceover") for m in mods):
        return "audio"
    if mode == "tool" or "upscale" in mods:
        return "upscale"
    if "extend" in mods:
        return "extend"
    if mode == "video" or any(m in ("t2v", "i2v", "r2v", "v2v", "bridge") for m in mods):
        return "video"
    if any(m in ("i2i", "r2i", "region") for m in mods):
        return "edit"
    return "image"


def default_open_fallback(catalog: list[dict[str, Any]], current_id: str) -> dict[str, Any] | None:
    return _pick(
        catalog,
        current_id=current_id,
        media={},
        predicate=lambda row: True,
        prefer_open=True,
    )
