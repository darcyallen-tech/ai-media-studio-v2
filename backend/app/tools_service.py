"""Result-tool generate: upscale / denoise / restore / deblur / interpolate."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.errors import format_fal_user_error, friendly_error, looks_like_fal_error
from app.fal.client import (
    FalClientError,
    download_url,
    extract_image_urls,
    extract_video_url,
    subscribe,
    upload_file,
)
from app.naming import job_media_dir, make_output_stem, timestamp_now, unique_path
from app.pricing import (
    extract_cost_usd_from_response,
    format_cost_label,
    format_render_metrics,
)
from app.tools_registry import (
    CLEANUP_MODELS,
    IMAGE_DEBLUR_MODELS,
    INTERPOLATE_FACTOR_CHOICES,
    RESTORE_IMAGE_NO_REF,
    RESTORE_VIDEO_MODELS,
    UPSCALERS,
    VIDEO_CLEANUP_MODELS,
    VIDEO_DEBLUR_MODELS,
    VIDEO_DENOISE_MODELS,
    VIDEO_INTERPOLATE_MODELS,
    VIDEO_UPSCALERS,
    ToolSpec,
    build_codeformer_args,
    build_nafnet_deblur_args,
    build_upscale_args,
    build_video_denoise_args,
    build_video_interpolate_args,
    build_video_upscale_args,
    estimate_video_denoise_cost,
    estimate_video_interpolate_cost,
    estimate_video_upscale_cost,
    SEEDVR_IMAGE_CHOICES,
    SEEDVR_VIDEO_CHOICES,
    apply_seedvr_target_fallback,
    build_seedvr_image_args,
    find_tool,
    format_tool_cost,
    format_video_denoise_cost,
    format_video_interpolate_cost,
    format_video_upscale_cost,
    parse_interpolate_factor,
    parse_seedvr_choice,
    parse_video_upscale_target,
    restore_prompt,
)


@dataclass
class ToolResult:
    ok: bool
    path: str | None = None
    status: str = ""
    metrics_line: str = ""
    cost_label: str = ""
    notes: list[str] = field(default_factory=list)
    render_seconds: float | None = None
    model: str = ""
    model_key: str = ""
    endpoint: str = ""
    job_kind: str = "tool"


def _registries(category: str, kind: str) -> dict[str, ToolSpec]:
    cat = (category or "").strip().lower()
    media = (kind or "").strip().lower()
    if cat in ("upscale", "cleanup"):
        if cat == "cleanup":
            src = CLEANUP_MODELS if media != "video" else VIDEO_CLEANUP_MODELS
        else:
            src = UPSCALERS if media != "video" else VIDEO_UPSCALERS
        return {
            k: v for k, v in src.items()
            if not v.hidden and k != "topaz video"
        }
    def _vis(reg: dict) -> dict:
        return {k: v for k, v in reg.items() if not getattr(v, "hidden", False)}

    if cat == "denoise":
        return _vis(VIDEO_DENOISE_MODELS)
    if cat == "restore":
        src = RESTORE_IMAGE_NO_REF if media != "video" else RESTORE_VIDEO_MODELS
        return _vis(src)
    if cat == "deblur":
        src = IMAGE_DEBLUR_MODELS if media != "video" else VIDEO_DEBLUR_MODELS
        return _vis(src)
    if cat == "interpolate":
        if media != "video":
            return {}
        return _vis(VIDEO_INTERPOLATE_MODELS)
    return {}


def list_tools(category: str, kind: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    media = (kind or "image").strip().lower()
    for spec in _registries(category, media).values():
        factor_choices: list[str] = []
        default_factor = ""
        supports_factor = False
        if category == "upscale":
            supports_factor = True
            if "nano-banana-3/upsample" in spec.endpoint:
                factor_choices = ["2K", "4K", "8K"]
                default_factor = "2K"
            elif media == "video":
                if "gemini-omni-flash" in spec.endpoint and "upscale" in spec.endpoint:
                    factor_choices = ["720p", "1080p", "4k"]
                    default_factor = "1080p"
                elif "seedvr" in spec.endpoint:
                    factor_choices = list(SEEDVR_VIDEO_CHOICES)
                    default_factor = "1080p"
                else:
                    factor_choices = ["720p", "1080p", "1440p", "2160p", "2×"]
                    default_factor = "1080p"
            elif "seedvr" in spec.endpoint:
                factor_choices = list(SEEDVR_IMAGE_CHOICES)
                default_factor = "2×"
            else:
                factor_choices = ["2", "3", "4"]
                default_factor = "2"
        elif category == "interpolate":
            supports_factor = True
            factor_choices = list(INTERPOLATE_FACTOR_CHOICES)
            default_factor = INTERPOLATE_FACTOR_CHOICES[0]
        elif category in ("denoise", "deblur") and media == "video":
            supports_factor = True
            factor_choices = ["1", "2"]
            default_factor = "1"
        cost = format_tool_cost(spec, mode=media)
        if category == "upscale" and media == "video":
            cost = format_video_upscale_cost(spec, target_label="1080p", duration_s=5.0)
        elif category == "denoise" and media == "video":
            cost = format_video_denoise_cost(spec, duration_s=5.0, upscale_factor=1.0)
        elif category == "interpolate":
            cost = format_video_interpolate_cost(spec, factor_label=default_factor, duration_s=5.0)
        rows.append(
            {
                "id": f"tool:{spec.key}",
                "key": spec.key,
                "label": spec.label,
                "category": spec.category,
                "notes": spec.notes,
                "cost": cost,
                "cost_estimate_usd": spec.cost_estimate_usd,
                "endpoint": spec.endpoint,
                "kind": media,
                "mode": "tool",
                "modality": "upscale",
                "modalities": ["upscale"],
                "required_slots": ["source_video"] if media == "video" else ["start_still"],
                "optional_slots": [],
                "supports_factor": supports_factor,
                "factor_choices": factor_choices,
                "default_factor": default_factor,
                "supports_strength": spec.key == "codeformer",
                "default_strength": 0.7 if spec.key == "codeformer" else None,
            }
        )
    return rows


def resolve_tool(model_id: str | None, category: str, kind: str) -> ToolSpec | None:
    raw = (model_id or "").strip()
    if raw.startswith("tool:"):
        raw = raw[5:]
    return find_tool(raw, _registries(category, kind))


def _extract_image(result: dict[str, Any]) -> str | None:
    urls = extract_image_urls(result)
    if urls:
        return urls[0]
    img = result.get("image")
    if isinstance(img, dict) and img.get("url"):
        return str(img["url"])
    if isinstance(img, str) and img.strip():
        return img.strip()
    return None


def _run_image(
    *,
    spec: ToolSpec,
    image_path: str,
    arguments: dict[str, Any],
    output_dir: str | Path,
    prompt_for_name: str,
    kind: str,
    est_usd: float,
    est_label: str,
) -> ToolResult:
    path = Path(image_path)
    if not path.is_file():
        return ToolResult(ok=False, status="Tool needs an image.")
    try:
        url = upload_file(path)
    except (FalClientError, Exception) as exc:
        return ToolResult(ok=False, status=friendly_error(exc, context=spec.label), cost_label=est_label)
    args = dict(arguments)
    if "image_url" in args and not str(args.get("image_url") or "").startswith("http"):
        args["image_url"] = url
    if "image_urls" in args:
        args["image_urls"] = [url]
    if "image_url" not in args and "image_urls" not in args:
        args["image_url"] = url
    t0 = time.perf_counter()
    try:
        result = subscribe(spec.endpoint, args)
    except FalClientError as exc:
        return ToolResult(
            ok=False,
            status=_tool_fail_status(exc, spec.label),
            cost_label=est_label,
            render_seconds=time.perf_counter() - t0,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    render_s = time.perf_counter() - t0
    exact = extract_cost_usd_from_response(result)
    cost_usd = exact if exact is not None else est_usd
    cost_lbl = format_cost_label(cost_usd, estimate=exact is None)
    metrics = format_render_metrics(render_s, cost_usd, cost_is_estimate=exact is None)
    out_url = _extract_image(result)
    if not out_url:
        return ToolResult(
            ok=False,
            status=f"{spec.label}: fal returned no image.",
            cost_label=cost_lbl,
            metrics_line=metrics,
            render_seconds=render_s,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    dest = unique_path(
        job_media_dir(output_dir, stamp=timestamp_now()),
        make_output_stem(prompt_for_name, spec.key, stamp=timestamp_now(), kind=kind),
        ".png",
    )
    try:
        download_url(out_url, dest)
    except FalClientError as exc:
        return ToolResult(
            ok=False,
            status=_tool_fail_status(exc, spec.label),
            cost_label=cost_lbl,
            model=spec.label,
        )
    return ToolResult(
        ok=True,
        path=str(dest.resolve()),
        status=f"{spec.label} OK. {metrics}.",
        metrics_line=metrics,
        cost_label=cost_lbl,
        notes=[spec.notes] if spec.notes else [],
        render_seconds=render_s,
        model=spec.label,
        model_key=spec.key,
        endpoint=spec.endpoint,
        job_kind=kind,
    )


def _run_video(
    *,
    spec: ToolSpec,
    video_path: str,
    arguments: dict[str, Any],
    output_dir: str | Path,
    prompt_for_name: str,
    kind: str,
    est_usd: float,
    est_label: str,
) -> ToolResult:
    path = Path(video_path)
    if not path.is_file():
        return ToolResult(ok=False, status="Tool needs a video.")
    try:
        url = upload_file(path)
    except (FalClientError, Exception) as exc:
        return ToolResult(ok=False, status=friendly_error(exc, context=spec.label), cost_label=est_label)
    args = dict(arguments)
    if "video_url" not in args:
        args["video_url"] = url
    elif not str(args.get("video_url") or "").startswith("http"):
        args["video_url"] = url
    t0 = time.perf_counter()
    try:
        result = subscribe(spec.endpoint, args)
    except FalClientError as exc:
        return ToolResult(
            ok=False,
            status=_tool_fail_status(exc, spec.label),
            cost_label=est_label,
            render_seconds=time.perf_counter() - t0,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    render_s = time.perf_counter() - t0
    exact = extract_cost_usd_from_response(result)
    cost_usd = exact if exact is not None else est_usd
    cost_lbl = format_cost_label(cost_usd, estimate=exact is None)
    metrics = format_render_metrics(render_s, cost_usd, cost_is_estimate=exact is None)
    out_url = extract_video_url(result)
    if not out_url:
        return ToolResult(
            ok=False,
            status=f"{spec.label}: fal returned no video.",
            cost_label=cost_lbl,
            metrics_line=metrics,
            render_seconds=render_s,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    dest = unique_path(
        job_media_dir(output_dir, stamp=timestamp_now()),
        make_output_stem(prompt_for_name, spec.key, stamp=timestamp_now(), kind=kind),
        ".mp4",
    )
    try:
        download_url(out_url, dest)
    except FalClientError as exc:
        return ToolResult(
            ok=False,
            status=_tool_fail_status(exc, spec.label),
            cost_label=cost_lbl,
            model=spec.label,
        )
    return ToolResult(
        ok=True,
        path=str(dest.resolve()),
        status=f"{spec.label} OK. {metrics}.",
        metrics_line=metrics,
        cost_label=cost_lbl,
        notes=[spec.notes] if spec.notes else [],
        render_seconds=render_s,
        model=spec.label,
        model_key=spec.key,
        endpoint=spec.endpoint,
        job_kind=kind,
    )


def _tool_fail_status(exc: BaseException, label: str) -> str:
    raw = str(exc).strip()
    if looks_like_fal_error(raw):
        return format_fal_user_error(exc, context=label)
    if raw.lower().startswith((label or "").lower()):
        return raw
    return friendly_error(exc, context=label)


def probe_source_size(path: str, media: str) -> tuple[int, int]:
    """Return (width, height) for a still or clip, or (0, 0) if unreadable."""
    src = Path(path)
    if not src.is_file():
        return 0, 0
    kind = (media or "").strip().lower()
    if kind != "video":
        try:
            from app.media import image_metadata

            meta = image_metadata(src)
            return int(meta.get("width") or 0), int(meta.get("height") or 0)
        except Exception:
            return 0, 0
    try:
        from app.video_prep import probe_clip

        meta = probe_clip(src)
        width, height = int(meta.get("width") or 0), int(meta.get("height") or 0)
        if width > 0 and height > 0:
            return width, height
    except Exception:
        pass
    try:
        import json
        import subprocess

        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "json",
                str(src),
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        payload = json.loads(proc.stdout or "{}")
        streams = payload.get("streams") or []
        if streams:
            return int(streams[0].get("width") or 0), int(streams[0].get("height") or 0)
    except Exception:
        return 0, 0
    return 0, 0


def generate_tool(
    *,
    category: str,
    model_id: str,
    source_path: str,
    kind: str,
    factor: str | None = None,
    strength: float | None = None,
    prompt: str | None = None,
    duration_s: float | None = None,
    output_dir: str | Path,
) -> ToolResult:
    media = (kind or "").strip().lower()
    if media not in ("image", "video"):
        p = Path(source_path)
        media = "video" if p.suffix.lower() in {".mp4", ".mov", ".webm", ".m4v"} else "image"
    spec = resolve_tool(model_id, category, media)
    if spec is None:
        return ToolResult(ok=False, status=f"Unknown {category} model.")
    dur = float(duration_s or 5.0)
    cat = (category or "").strip().lower()

    if cat == "cleanup" and media == "image":
        args = dict(spec.extra_defaults)
        if "nano-banana-3/edit" in spec.endpoint:
            text = (prompt or "").strip() or "Remove clutter and distracting objects. Keep the room, windows, and architecture."
            args["prompt"] = text
            args["image_urls"] = ["pending"]
        return _run_image(
            spec=spec,
            image_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="remove-background",
            kind="cleanup",
            est_usd=spec.cost_estimate_usd,
            est_label=format_tool_cost(spec, mode="image"),
        )

    if cat == "upscale" and media == "image":
        if "nano-banana-3/upsample" in spec.endpoint:
            res = str(factor or "2K")
            if res not in ("2K", "4K", "8K"):
                res = "2K"
            args = {"image_urls": ["pending"], "resolution": res, "output_format": "png"}
            return _run_image(
                spec=spec,
                image_path=source_path,
                arguments=args,
                output_dir=output_dir,
                prompt_for_name=f"upsample-{res}",
                kind="upscale",
                est_usd=spec.cost_estimate_usd,
                est_label=format_tool_cost(spec, mode="image"),
            )
        if "seedvr" in spec.endpoint:
            args = build_seedvr_image_args(spec, "pending", factor)
            width, height = probe_source_size(source_path, "image")
            args = apply_seedvr_target_fallback(args, width, height)
            tag = (
                f"upscale-x{args.get('upscale_factor')}"
                if args.get("upscale_mode") == "factor"
                else f"upscale-{args.get('target_resolution') or '1080p'}"
            )
            return _run_image(
                spec=spec,
                image_path=source_path,
                arguments=args,
                output_dir=output_dir,
                prompt_for_name=tag,
                kind="upscale",
                est_usd=spec.cost_estimate_usd,
                est_label=format_tool_cost(spec, mode="image"),
            )
        try:
            scale = float(factor or 2)
        except (TypeError, ValueError):
            scale = 2.0
        args = build_upscale_args(spec, "pending", upscale_factor=scale)
        return _run_image(
            spec=spec,
            image_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=f"upscale-x{scale}",
            kind="upscale",
            est_usd=spec.cost_estimate_usd,
            est_label=format_tool_cost(spec, mode="image"),
        )

    if cat == "upscale" and media == "video":
        if "ltx-2.5/upscale" in spec.endpoint or (
            "gemini-omni-flash" in spec.endpoint and "upscale" in spec.endpoint
        ):
            raw = str(factor or "1080p").lower()
            if "gemini-omni-flash" in spec.endpoint:
                res = "4k" if ("4k" in raw or "2160" in raw) else "720p" if "720" in raw else "1080p"
            else:
                res = "8k" if "8k" in raw else "4k" if ("4k" in raw or "2160" in raw) else "1080p"
            args = {"resolution": res}
            return _run_video(
                spec=spec,
                video_path=source_path,
                arguments=args,
                output_dir=output_dir,
                prompt_for_name=f"ltx-upscale-{res}",
                kind="upscale",
                est_usd=spec.cost_estimate_usd,
                est_label=format_tool_cost(spec, mode="video"),
            )
        target = factor or "1080p"
        parsed = parse_video_upscale_target(str(target))
        if parsed.get("scale_factor") is not None:
            target_label = str(target)
            upscale_factor = float(parsed["scale_factor"])
        else:
            try:
                scale = float(target)
                target_label = str(target)
                upscale_factor = scale
            except (TypeError, ValueError):
                target_label = str(target)
                upscale_factor = None
        args = build_video_upscale_args(
            spec, "pending", target_label=target_label, upscale_factor=upscale_factor
        )
        if "seedvr" in spec.endpoint:
            width, height = probe_source_size(source_path, "video")
            args = apply_seedvr_target_fallback(args, width, height)
        estimate_label = target_label or "1080p"
        if args.get("upscale_mode") == "factor" and args.get("upscale_factor") is not None:
            estimate_label = f"{args['upscale_factor']:g}×"
        est = estimate_video_upscale_cost(spec, target_label=estimate_label, duration_s=dur)
        return _run_video(
            spec=spec,
            video_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=f"vupscale-{target}",
            kind="upscale",
            est_usd=est,
            est_label=format_video_upscale_cost(
                spec, target_label=estimate_label, duration_s=dur
            ),
        )

    if cat == "denoise":
        try:
            scale = float(factor or 1)
        except (TypeError, ValueError):
            scale = 1.0
        args = build_video_denoise_args(spec, "pending", upscale_factor=scale)
        est = estimate_video_denoise_cost(spec, duration_s=dur, upscale_factor=scale)
        return _run_video(
            spec=spec,
            video_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="denoise",
            kind="denoise",
            est_usd=est,
            est_label=format_video_denoise_cost(spec, duration_s=dur, upscale_factor=scale),
        )

    if cat == "deblur" and media == "image":
        args = build_nafnet_deblur_args("pending") if "nafnet" in spec.endpoint else {
            **spec.extra_defaults,
            "image_url": "pending",
        }
        return _run_image(
            spec=spec,
            image_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="deblur",
            kind="deblur",
            est_usd=spec.cost_estimate_usd,
            est_label=format_tool_cost(spec, mode="image"),
        )

    if cat == "deblur" and media == "video":
        try:
            scale = float(factor or 1)
        except (TypeError, ValueError):
            scale = 1.0
        args = build_video_denoise_args(spec, "pending", upscale_factor=scale)
        est = estimate_video_denoise_cost(spec, duration_s=dur, upscale_factor=scale)
        return _run_video(
            spec=spec,
            video_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="deblur",
            kind="deblur",
            est_usd=est,
            est_label=format_video_denoise_cost(spec, duration_s=dur, upscale_factor=scale),
        )

    if cat == "restore" and media == "image":
        if spec.key == "codeformer":
            fid = 0.7 if strength is None else float(strength)
            args = build_codeformer_args("pending", fidelity=fid, upscale_factor=1.0)
        elif "nafnet" in spec.endpoint:
            args = build_nafnet_deblur_args("pending")
        else:
            args = dict(spec.extra_defaults)
            args["prompt"] = restore_prompt(prompt)
            args["image_url"] = "pending"
        return _run_image(
            spec=spec,
            image_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="restore",
            kind="restore",
            est_usd=spec.cost_estimate_usd,
            est_label=format_tool_cost(spec, mode="image"),
        )

    if cat == "restore" and media == "video":
        args = dict(spec.extra_defaults)
        args["prompt"] = restore_prompt(prompt)
        args["video_url"] = "pending"
        return _run_video(
            spec=spec,
            video_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name="restore",
            kind="restore",
            est_usd=spec.cost_estimate_usd,
            est_label=format_tool_cost(spec, mode="video", duration_s=dur),
        )

    if cat == "interpolate":
        label = factor or INTERPOLATE_FACTOR_CHOICES[0]
        n = parse_interpolate_factor(label)
        args = build_video_interpolate_args(spec, "pending", factor_label=label, num_frames=n)
        est = estimate_video_interpolate_cost(spec, factor_label=label, duration_s=dur)
        return _run_video(
            spec=spec,
            video_path=source_path,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=f"interp-{label}",
            kind="interpolate",
            est_usd=est,
            est_label=format_video_interpolate_cost(spec, factor_label=label, duration_s=dur),
        )

    return ToolResult(ok=False, status=f"{spec.label} is not wired for {cat}/{media}.")


def estimate_tool_label(
    *,
    category: str,
    model_id: str,
    kind: str,
    factor: str | None = None,
    duration_s: float | None = None,
) -> str:
    spec = resolve_tool(model_id, category, kind)
    if spec is None:
        return ""
    dur = float(duration_s or 5.0)
    if category == "upscale" and kind == "video":
        try:
            label = factor or "1080p"
            if "seedvr" in spec.endpoint:
                choice = parse_seedvr_choice(label, default_mode="target", default_target="1080p")
                if choice.get("upscale_mode") == "factor":
                    label = f"{float(choice['upscale_factor']):g}×"
                else:
                    label = str(choice.get("target_resolution") or "1080p")
            return format_video_upscale_cost(spec, target_label=label, duration_s=dur)
        except Exception:
            return format_tool_cost(spec, mode=kind, duration_s=dur)
    if category == "denoise":
        try:
            scale = float(factor or 1)
        except (TypeError, ValueError):
            scale = 1.0
        return format_video_denoise_cost(spec, duration_s=dur, upscale_factor=scale)
    if category == "interpolate":
        return format_video_interpolate_cost(
            spec, factor_label=factor or INTERPOLATE_FACTOR_CHOICES[0], duration_s=dur
        )
    return format_tool_cost(spec, mode=kind, duration_s=dur)
