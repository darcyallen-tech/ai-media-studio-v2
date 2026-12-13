"""
Frame Editor on fal.

Source clip plus optional timestamped pin stills. Each model uses pins only
as far as its live input schema allows. Pins are never dropped without a note.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from app.errors import friendly_error
from app.fal.client import (
    FalClientError,
    FalConfigError,
    download_url,
    extract_video_url,
    subscribe,
    upload_file,
)
from app.history import append_history
from app.library import UPLOADS_DIR, _item, ensure_library_dirs, is_allowed_path
from app.media import extract_frame_at, is_video_path
from app.naming import job_media_dir, make_output_stem, timestamp_now, unique_path
from app.pricing import format_cost_label, format_render_metrics, probe_video_duration
from app.video_prep import ClipLimits, prepare_frame_source

ProgressCallback = Callable[[str], None]
PinMode = Literal["timestamps", "references", "ordered"]
KeyframePin = Literal["first", "last", "timestamp"]

DEFAULT_FRAME_ID = "fal:ltx-2.5-shot-edit"


@dataclass(frozen=True)
class FrameModel:
    key: str
    model_id: str
    label: str
    endpoint: str
    pin_mode: PinMode
    pin_note: str
    notes: str
    min_s: float
    max_s: float
    max_pins: int
    pins_required: bool
    max_long: int
    max_short: int
    max_mb: float
    cost_per_second: float
    resolutions: tuple[str, ...] = ()
    default_resolution: str = ""
    cost_by_resolution: dict[str, float] = field(default_factory=dict)
    fps_min: float | None = None
    fps_max: float | None = None
    target_fps: float | None = None
    max_frames: int | None = None

    def limits_for(self, resolution: str | None = None) -> ClipLimits:
        long_side, short_side = self.max_long, self.max_short
        res = (resolution or self.default_resolution or "").lower()
        if res == "480p":
            long_side, short_side = 854, 480
        elif res == "720p":
            long_side, short_side = 1280, 720
        elif res == "1080p":
            long_side, short_side = min(self.max_long, 1920), min(self.max_short, 1080)
        elif res == "4k":
            long_side, short_side = min(self.max_long, 3840), min(self.max_short, 2160)
        return ClipLimits(
            name=self.label,
            min_s=self.min_s,
            max_s=self.max_s,
            max_long=long_side,
            max_short=short_side,
            max_mb=self.max_mb,
            fps_min=self.fps_min,
            fps_max=self.fps_max,
            target_fps=self.target_fps,
            max_frames=self.max_frames,
        )

    def rate(self, resolution: str | None = None) -> float:
        res = (resolution or self.default_resolution or "").lower()
        if res and res in self.cost_by_resolution:
            return float(self.cost_by_resolution[res])
        return float(self.cost_per_second)


FRAME_MODELS: dict[str, FrameModel] = {
    "ltx 2.5 shot edit": FrameModel(
        key="ltx 2.5 shot edit",
        model_id="fal:ltx-2.5-shot-edit",
        label="LTX 2.5 Shot Edit",
        endpoint="lightricks/ltx-2.5/shot-edit",
        pin_mode="timestamps",
        pin_note=(
            "Pins lock to these times. LTX Shot Edit takes up to 10 edited stills, "
            "each with a time in seconds."
        ),
        notes=(
            "Propagates edited keyframe stills across the source clip. "
            "Source ≤241 frames, 20–30 fps, long side ≤1920. "
            "$0.12/s of input up to 720p, $0.17/s above 720p (fal, Dec 2026)."
        ),
        min_s=1.0,
        max_s=10.0,
        max_pins=10,
        pins_required=True,
        max_long=1920,
        max_short=1080,
        max_mb=200.0,
        cost_per_second=0.12,
        fps_min=20.0,
        fps_max=30.0,
        target_fps=24.0,
        max_frames=241,
    ),
    "happy wan edit": FrameModel(
        key="happy wan edit",
        model_id="fal:happy-wan-edit",
        label="Happy Wan Edit",
        endpoint="alibaba/happy-wan/edit-video",
        pin_mode="references",
        pin_note=(
            "This model cannot take pin times. Stills are sent as untimed reference "
            "images. The timestamps stay on screen so you can see them, but Happy Wan "
            "does not lock a still to a frame."
        ),
        notes=(
            "Text edit of the source clip. Output follows the source length. "
            "Optional reference stills are not timestamped. "
            "Billed input + output: $0.10/s at 480p, $0.20/s at 720p, $0.40/s at 1080p "
            "of source (fal list price, Dec 2026)."
        ),
        min_s=1.0,
        max_s=30.0,
        max_pins=10,
        pins_required=False,
        max_long=1920,
        max_short=1080,
        max_mb=200.0,
        cost_per_second=0.40,
        resolutions=("480p", "720p", "1080p"),
        default_resolution="1080p",
        cost_by_resolution={"480p": 0.10, "720p": 0.20, "1080p": 0.40},
    ),
    "happy wan prime edit": FrameModel(
        key="happy wan prime edit",
        model_id="fal:happy-wan-prime-edit",
        label="Happy Wan Prime Edit",
        endpoint="alibaba/happy-wan/prime/edit-video",
        pin_mode="references",
        pin_note=(
            "This model cannot take pin times. Stills are sent as untimed reference "
            "images. The timestamps stay on screen so you can see them, but Happy Wan "
            "Prime does not lock a still to a frame."
        ),
        notes=(
            "Prime text edit. Output follows the source length. Reference stills are "
            "not timestamped. Billed input + output at 1080p ≈ $0.45/s of source "
            "($0.28 output + $0.168 input). 720p ≈ $0.22/s, 480p ≈ $0.11/s. "
            "List price; fal had a 50% promo through 14 Dec 2026."
        ),
        min_s=1.0,
        max_s=30.0,
        max_pins=10,
        pins_required=False,
        max_long=1920,
        max_short=1080,
        max_mb=200.0,
        cost_per_second=0.448,
        resolutions=("480p", "720p", "1080p"),
        default_resolution="1080p",
        cost_by_resolution={"480p": 0.1088, "720p": 0.224, "1080p": 0.448},
    ),
    "kling v4 edit": FrameModel(
        key="kling v4 edit",
        model_id="fal:kling-v4-edit",
        label="Kling 4.0 Edit",
        endpoint="kling/v4/video-to-video/edit",
        pin_mode="ordered",
        pin_note=(
            "Kling does not take pin times. Stills are sent in time order as the "
            "first frame, up to 8 middle frames, and the last frame. Exact timestamps "
            "are not sent."
        ),
        notes=(
            "Kling 4.0 video edit, 3–30s. Optional stills are first / middle / last, "
            "not timestamped pins. Billable seconds are input + output. "
            "At 1080p that is about $0.28 per source second ($0.141 × 2). "
            "720p ≈ $0.19/s, 4K ≈ $0.66/s (fal, Dec 2026). Original audio is kept."
        ),
        min_s=3.0,
        max_s=30.0,
        max_pins=10,
        pins_required=False,
        max_long=3840,
        max_short=2160,
        max_mb=300.0,
        cost_per_second=0.282,
        resolutions=("720p", "1080p", "4k"),
        default_resolution="1080p",
        cost_by_resolution={"720p": 0.188, "1080p": 0.282, "4k": 0.658},
        fps_min=23.9,
        fps_max=60.05,
        target_fps=24.0,
    ),
}

_BY_ID = {m.model_id: m for m in FRAME_MODELS.values()}
_LEGACY_IDS = {
    "runware:aleph@2.0": DEFAULT_FRAME_ID,
    "runway:aleph@2.0": DEFAULT_FRAME_ID,
    "aleph": DEFAULT_FRAME_ID,
    "aleph 2.0": DEFAULT_FRAME_ID,
    "aleph 2.0 (runware)": DEFAULT_FRAME_ID,
}


@dataclass
class FrameKeyframe:
    image_path: str
    pin: KeyframePin = "timestamp"
    timestamp_s: float | None = None

    def time_s(self) -> float:
        try:
            ts = float(self.timestamp_s) if self.timestamp_s is not None else 0.0
        except (TypeError, ValueError):
            ts = 0.0
        return max(0.0, round(ts, 2))

    def position_label(self) -> str:
        return f"t={self.time_s():.2f}s"


@dataclass
class FrameResult:
    ok: bool
    path: str | None = None
    status: str = ""
    cost_label: str = ""
    metrics_line: str = ""
    notes: list[str] = field(default_factory=list)
    timestamp: str = ""
    model: str = ""
    model_key: str = ""
    endpoint: str = ""
    job_kind: str = "frame_edit"
    render_seconds: float | None = None


def resolve_frame_model(model_id: str | None) -> FrameModel:
    raw = (model_id or "").strip()
    low = raw.lower()
    if low in _LEGACY_IDS:
        raw = _LEGACY_IDS[low]
        low = raw.lower()
    if raw in _BY_ID:
        return _BY_ID[raw]
    for spec in FRAME_MODELS.values():
        if low in (spec.key, spec.label.lower(), spec.endpoint.lower(), spec.model_id.lower()):
            return spec
    return FRAME_MODELS["ltx 2.5 shot edit"]


def frame_models_for_ui() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in FRAME_MODELS.values():
        rows.append(
            {
                "id": spec.model_id,
                "label": spec.label,
                "mode": "frame",
                "modality": "frame",
                "endpoint": spec.endpoint,
                "notes": f"{spec.notes} {spec.pin_note}",
                "pin_mode": spec.pin_mode,
                "pin_note": spec.pin_note,
                "pins_required": spec.pins_required,
                "max_pins": spec.max_pins,
                "cost_estimate_usd": spec.cost_per_second,
                "cost": format_frame_cost(spec, 8.0),
                "backend": "fal",
                "requires_fal": True,
                "duration_min": spec.min_s,
                "duration_max": spec.max_s,
                "duration_enum": [],
                "default_duration": "",
                "supports_duration": False,
                "resolution_choices": list(spec.resolutions),
                "default_resolution": spec.default_resolution,
                "required_slots": ["source_video"],
            }
        )
    return rows


def estimate_frame_usd(
    model_id: str | None,
    duration: float | str | None = None,
    resolution: str | None = None,
) -> float:
    spec = resolve_frame_model(model_id)
    secs = _parse_duration_s(duration)
    if secs is None:
        secs = 8.0
    secs = max(spec.min_s, min(spec.max_s, secs))
    return round(secs * spec.rate(resolution), 2)


def estimate_frame_label(
    duration: float | str | None = None,
    model_id: str | None = None,
    resolution: str | None = None,
) -> str:
    return format_frame_cost(resolve_frame_model(model_id), duration, resolution)


def format_frame_cost(
    spec: FrameModel,
    duration: float | str | None = None,
    resolution: str | None = None,
) -> str:
    secs = _parse_duration_s(duration)
    rate = spec.rate(resolution)
    if secs is None:
        return f"~${rate:.2f}/s · {spec.label}"
    secs = max(spec.min_s, min(spec.max_s, secs))
    usd = round(secs * rate, 2)
    return f"~${usd:.2f} ({secs:.0f}s × ${rate:.2f}/s) · {spec.label}"


def _parse_duration_s(raw: float | str | None) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().lower().rstrip("s")
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def keyframes_from_payload(raw: list[Any] | None, *, limit: int = 10) -> list[FrameKeyframe]:
    out: list[FrameKeyframe] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("image_path") or item.get("path") or "").strip()
        if not path:
            continue
        pin_raw = str(item.get("pin") or "timestamp").strip().lower()
        pin: KeyframePin = pin_raw if pin_raw in ("first", "last", "timestamp") else "timestamp"  # type: ignore[assignment]
        ts_raw = item.get("timestamp_s", item.get("timestamp"))
        try:
            ts = float(ts_raw) if ts_raw is not None else None
        except (TypeError, ValueError):
            ts = None
        out.append(FrameKeyframe(image_path=path, pin=pin, timestamp_s=ts))
        if len(out) >= limit:
            break
    return out


def _index_pin_still(dest: Path, seconds: float) -> dict[str, Any]:
    row = _item(source="uploads", path=dest, root=UPLOADS_DIR)
    if row is None:
        raise RuntimeError("Pinned still could not be indexed.")
    row["timestamp_s"] = seconds
    return row


def save_pin_from_data_url(
    image: str,
    seconds: float,
    *,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Decode a canvas data-URL still and store it under Library uploads/frames."""
    import base64
    import re

    raw = (image or "").strip()
    match = re.match(r"^data:(image/[\w.+-]+);base64,(.+)$", raw, re.I | re.S)
    if not match:
        raise ValueError("Pin image must be a data-URL still (image/*;base64).")
    mime = match.group(1).lower()
    try:
        blob = base64.b64decode(match.group(2), validate=False)
    except Exception as exc:
        raise ValueError(f"Could not decode pin still: {exc}") from exc
    if len(blob) < 32:
        raise ValueError("Pin still was empty.")
    if "png" in mime:
        ext = ".png"
    elif "webp" in mime:
        ext = ".webp"
    else:
        ext = ".jpg"
    ensure_library_dirs()
    dest_dir = UPLOADS_DIR / "frames"
    dest_dir.mkdir(parents=True, exist_ok=True)
    t = max(0.0, round(float(seconds), 2))
    tag = f"{t:.2f}".replace(".", "p")
    src_stem = Path(source_path).stem if source_path else "pin"
    src_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in src_stem)[:40] or "pin"
    dest = dest_dir / f"{src_stem}_t{tag}{ext}"
    if dest.exists():
        dest = dest_dir / f"{src_stem}_t{tag}_{timestamp_now()}{ext}"
    dest.write_bytes(blob)
    return _index_pin_still(dest, t)


def _resolve_still_path(raw: str) -> Path | None:
    from app.config import OUTPUT_DIR

    text = (raw or "").strip()
    if not text:
        return None
    if text.startswith("/outputs/"):
        cand = OUTPUT_DIR / text[len("/outputs/") :]
        if cand.is_file():
            return cand
    p = Path(text)
    if p.is_file():
        return p
    return None


def apply_pin_still(
    image_path: str,
    seconds: float,
    *,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Copy an edited still onto a pin under uploads/frames."""
    import shutil

    from app.config import OUTPUT_DIR
    from app.media import is_image_path

    raw = (image_path or "").strip()
    src = _resolve_still_path(raw)
    if src is None or not src.is_file():
        raise FileNotFoundError("Apply still not found.")
    if not is_image_path(src):
        raise ValueError("Apply to pin needs an image still.")
    if not is_allowed_path(src):
        try:
            src.resolve().relative_to(OUTPUT_DIR.resolve())
        except ValueError as exc:
            raise PermissionError("Still is outside the Library.") from exc
    ensure_library_dirs()
    dest_dir = UPLOADS_DIR / "frames"
    dest_dir.mkdir(parents=True, exist_ok=True)
    t = max(0.0, round(float(seconds), 2))
    tag = f"{t:.2f}".replace(".", "p")
    stem_src = Path(source_path).stem if source_path else src.stem
    src_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem_src)[:40] or "pin"
    ext = src.suffix.lower() or ".png"
    dest = dest_dir / f"{src_stem}_t{tag}_edit{ext}"
    if dest.exists():
        dest = dest_dir / f"{src_stem}_t{tag}_edit_{timestamp_now()}{ext}"
    shutil.copy2(src, dest)
    return _index_pin_still(dest, t)


def extract_pin_still(video_path: str, seconds: float) -> dict[str, Any]:
    src = Path(video_path)
    if not src.is_file() or not is_video_path(src):
        raise FileNotFoundError("Source video not found.")
    if not is_allowed_path(src):
        raise PermissionError("Video is outside the Library.")
    ensure_library_dirs()
    dest_dir = UPLOADS_DIR / "frames"
    dest_dir.mkdir(parents=True, exist_ok=True)
    t = max(0.0, round(float(seconds), 2))
    tag = f"{t:.2f}".replace(".", "p")
    dest = dest_dir / f"{src.stem}_t{tag}.png"
    if dest.exists():
        dest = dest_dir / f"{src.stem}_t{tag}_{timestamp_now()}.png"
    written = extract_frame_at(src, t, output_path=dest)
    return _index_pin_still(written, t)


def _resolution(spec: FrameModel, raw: str | None) -> str:
    if not spec.resolutions:
        return ""
    want = (raw or spec.default_resolution or "").strip().lower()
    allowed = {r.lower(): r for r in spec.resolutions}
    return allowed.get(want, spec.default_resolution)


def build_frame_arguments(
    spec: FrameModel,
    *,
    prompt: str,
    video_url: str,
    pins: list[tuple[FrameKeyframe, str]],
    resolution: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Map pins onto the live fal schema. Returns (arguments, user-facing notes)."""
    notes: list[str] = []
    text = (prompt or "").strip()
    res = _resolution(spec, resolution)
    if spec.pin_mode == "timestamps":
        frames: list[dict[str, Any]] = []
        seen: set[float] = set()
        for kf, url in pins:
            t = kf.time_s()
            if t in seen:
                raise ValueError(
                    f"Two pins land on the same time ({t:.2f}s). "
                    "LTX Shot Edit needs a different source frame for each pin."
                )
            seen.add(t)
            frames.append({"time": t, "image_url": url})
        if not frames:
            raise ValueError("Pin at least one frame. LTX Shot Edit requires keyframe stills.")
        return (
            {
                "video_url": video_url,
                "prompt": text,
                "keyframes": frames,
            },
            [f"Sent {len(frames)} timestamped pin(s)."],
        )

    if spec.pin_mode == "references":
        urls = [url for _kf, url in pins]
        args: dict[str, Any] = {"prompt": text, "video_url": video_url, "audio": True}
        if res:
            args["resolution"] = res
        if urls:
            args["reference_image_urls"] = urls
            notes.append(
                f"Sent {len(urls)} still(s) as untimed references. Pin times were not sent."
            )
        else:
            notes.append("No pins. The edit uses the prompt and the source clip only.")
        return args, notes

    ordered = sorted(pins, key=lambda row: row[0].time_s())
    args = {
        "prompt": text,
        "video_url": video_url,
        "keep_audio": True,
    }
    if res:
        args["resolution"] = res
    if not ordered:
        notes.append("No pins. Kling edits from the prompt and the source clip only.")
        return args, notes
    if len(ordered) == 1:
        args["start_image_url"] = ordered[0][1]
        notes.append(
            "One still was sent as the first frame. Kling does not use its timestamp."
        )
        return args, notes
    args["start_image_url"] = ordered[0][1]
    args["end_image_url"] = ordered[-1][1]
    middle = [url for _kf, url in ordered[1:-1]][:8]
    if middle:
        args["middle_image_urls"] = middle
    notes.append(
        f"Sent stills in time order: first, {len(middle)} middle, last. "
        "Exact timestamps were not sent."
    )
    return args, notes


def run_frame_edit(
    *,
    video_path: str | None,
    prompt: str | None,
    keyframes: list[FrameKeyframe] | None = None,
    output_dir: str | Path,
    model_id: str | None = None,
    resolution: str | None = None,
    on_progress: ProgressCallback | None = None,
) -> FrameResult:
    spec = resolve_frame_model(model_id)

    def progress(msg: str) -> None:
        if on_progress:
            on_progress(msg)

    path = Path(video_path) if video_path else None
    if not path or not path.is_file():
        return FrameResult(ok=False, status="Attach a Source video for Frame edit.", model=spec.label, model_key=spec.model_id)
    if not is_video_path(path):
        return FrameResult(ok=False, status="Source must be a video clip, not a still.", model=spec.label, model_key=spec.model_id)

    res = _resolution(spec, resolution)
    prep = prepare_frame_source(str(path), spec.limits_for(res), output_dir=output_dir)
    if not prep.ok or not prep.path:
        return FrameResult(
            ok=False,
            status=prep.status or f"Could not prepare this clip for {spec.label}.",
            model=spec.label,
            model_key=spec.model_id,
            endpoint=spec.endpoint,
        )
    path = Path(prep.path)
    prep_notes = list(prep.notes or [])

    text = (prompt or "").strip()
    if not text:
        return FrameResult(
            ok=False,
            status='Enter a short prompt: what to change (e.g. "Change the jacket to red").',
            model=spec.label,
            model_key=spec.model_id,
        )
    if len(text) > 4000:
        text = text[:3999].rstrip() + "…"

    dur = prep.duration_s if prep.duration_s is not None else probe_video_duration(path)
    est = estimate_frame_usd(spec.model_id, dur, res)
    est_lbl = format_cost_label(est, estimate=True)
    if dur is not None and dur + 0.05 < spec.min_s:
        return FrameResult(
            ok=False,
            status=(
                f"{spec.label} needs about {spec.min_s:.0f}–{spec.max_s:.0f}s "
                f"(yours is {dur:.1f}s)."
            ),
            cost_label=est_lbl,
            model=spec.label,
            model_key=spec.model_id,
        )

    kfs = list(keyframes or [])
    if len(kfs) > spec.max_pins:
        return FrameResult(
            ok=False,
            status=(
                f"{spec.label} accepts at most {spec.max_pins} stills "
                f"(this job has {len(kfs)}). Remove extras — they are not dropped silently."
            ),
            cost_label=est_lbl,
            model=spec.label,
            model_key=spec.model_id,
            notes=[spec.pin_note],
        )
    if spec.pins_required and not kfs:
        return FrameResult(
            ok=False,
            status="Pin at least one frame (scrub the clip, then Pin current frame).",
            cost_label=est_lbl,
            model=spec.label,
            model_key=spec.model_id,
            notes=[spec.pin_note],
        )
    for kf in kfs:
        if not Path(kf.image_path).is_file():
            return FrameResult(
                ok=False,
                status=f"Pinned still missing: {kf.image_path}",
                cost_label=est_lbl,
                model=spec.label,
                model_key=spec.model_id,
            )

    progress(format_frame_cost(spec, dur, res))
    if spec.pin_mode != "timestamps" and kfs:
        progress(spec.pin_note)
    if dur is not None:
        progress(f"Source ≈ {dur:.1f}s · {len(kfs)} pin(s)")

    t0 = time.perf_counter()
    try:
        video_url = upload_file(path, on_progress=progress)
        uploaded: list[tuple[FrameKeyframe, str]] = []
        for i, kf in enumerate(kfs):
            progress(f"Uploading pin {i + 1}/{len(kfs)}…")
            uploaded.append((kf, upload_file(kf.image_path, on_progress=progress)))
        arguments, pin_notes = build_frame_arguments(
            spec,
            prompt=text,
            video_url=video_url,
            pins=uploaded,
            resolution=res,
        )
        for note in pin_notes:
            progress(note)
        result = subscribe(spec.endpoint, arguments, on_progress=progress)
        out_url = extract_video_url(result if isinstance(result, dict) else {})
        if not out_url:
            raise FalClientError(f"{spec.label} returned no video.")
    except FalConfigError as exc:
        return FrameResult(ok=False, status=str(exc), cost_label=est_lbl, model=spec.label, model_key=spec.model_id, endpoint=spec.endpoint)
    except (FalClientError, ValueError) as exc:
        return FrameResult(
            ok=False,
            status=friendly_error(exc, context=spec.label, media_kind="video"),
            cost_label=est_lbl,
            model=spec.label,
            model_key=spec.model_id,
            endpoint=spec.endpoint,
            notes=prep_notes + [spec.pin_note],
        )
    except Exception as exc:
        return FrameResult(
            ok=False,
            status=friendly_error(exc, context=spec.label, media_kind="video"),
            cost_label=est_lbl,
            model=spec.label,
            model_key=spec.model_id,
            endpoint=spec.endpoint,
        )

    render_s = time.perf_counter() - t0
    metrics = format_render_metrics(render_s, est, cost_is_estimate=True)
    cost_lbl = format_cost_label(est, estimate=True)
    stamp = timestamp_now()
    media_dir = job_media_dir(output_dir, stamp=stamp)
    stem = make_output_stem(text or "frame", spec.key, stamp=stamp, kind="frame-edit")
    dest = unique_path(media_dir, stem, ".mp4")
    try:
        download_url(out_url, dest, on_progress=progress)
    except FalClientError as exc:
        return FrameResult(
            ok=False,
            status=str(exc),
            cost_label=cost_lbl,
            metrics_line=metrics,
            timestamp=stamp,
            model=spec.label,
            model_key=spec.model_id,
            endpoint=spec.endpoint,
            render_seconds=render_s,
        )

    resolved = str(dest.resolve())
    notes = prep_notes + pin_notes
    if spec.pin_mode != "timestamps":
        notes.append(spec.pin_note)
    status = f"{spec.label} OK. Saved {Path(resolved).name}. {metrics}."
    try:
        append_history(
            job_kind="frame_edit",
            model=spec.label,
            prompt=text,
            files=[resolved],
            cost_estimate=cost_lbl,
            notes=[f"pins={len(kfs)}", f"endpoint={spec.endpoint}"],
            output_dir=output_dir,
            timestamp=stamp,
            scenario="frame_edit",
        )
    except Exception:
        pass
    return FrameResult(
        ok=True,
        path=resolved,
        status=status,
        cost_label=cost_lbl,
        metrics_line=metrics,
        notes=notes,
        timestamp=stamp,
        model=spec.label,
        model_key=spec.model_id,
        endpoint=spec.endpoint,
        render_seconds=render_s,
    )
