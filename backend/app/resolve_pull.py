"""
Pull the current Resolve timeline into the library as a generation input.

Selection uses Timeline.GetSelectedClips(). That call exists in Resolve 21
(added in 20.1). When it is missing, throws, or returns no media clip, the
pull uses the clip under the playhead: GetCurrentVideoItem(), then a scan of
GetItemListInTrack for the span that contains the playhead.

The used range comes from TimelineItem.GetSourceStartFrame / GetSourceEndFrame.
GetSourceEndFrame is the first source frame *after* the out point. GetLeftOffset
and GetRightOffset say whether that range is the whole file. A partial range is
re-encoded with ffmpeg so the cut lands on the in point.

The playhead still uses Timeline.ExportFrame (Resolve 21.1+, offset from the
timeline start). Older builds fall back to TimelineItem.ExportFrame on the clip
under the playhead, then to the Color-page thumbnail.
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.library import (
    UPLOADS_DIR,
    _item,
    apply_exif_orientation,
    kind_for,
)
from app.resolve_adapter import (
    NOTHING_SELECTED_MSG,
    ResolveFault,
    call_api,
    open_resolve,
    require_project,
    require_timeline,
)
from app.resolve_export import _playhead_frame, _timeline_fps, _timecode_to_frame

TrimRunner = Callable[[Path, Path, "TrimPlan"], None]


@dataclass(frozen=True)
class TrimPlan:
    needed: bool
    valid: bool
    start_seconds: float
    duration_seconds: float
    start_frame: int
    end_frame: int
    fps: float
    reason: str


@dataclass
class PullResult:
    ok: bool
    message: str
    code: str | None = None
    note: str | None = None
    fallback: str | None = None
    items: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "message": self.message,
            "code": self.code,
            "note": self.note,
            "fallback": self.fallback,
            "items": self.items,
        }


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, dict):
        return [row for row in value.values() if row is not None]
    if isinstance(value, (list, tuple)):
        return [row for row in value if row is not None]
    return [value]


def parse_fps(value: Any, fallback: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        fps = float(value)
        return fps if fps > 1 else fallback
    text = str(value or "").strip().lower().replace("fps", "").strip()
    if not text:
        return fallback if fallback > 1 else 24.0
    if "/" in text:
        left, right = text.split("/", 1)
        try:
            fps = float(left) / float(right)
        except (TypeError, ValueError, ZeroDivisionError):
            fps = 0.0
        return fps if fps > 1 else (fallback if fallback > 1 else 24.0)
    match = re.match(r"[0-9]+(?:\.[0-9]+)?", text)
    if not match:
        return fallback if fallback > 1 else 24.0
    try:
        fps = float(match.group(0))
    except ValueError:
        return fallback if fallback > 1 else 24.0
    return fps if fps > 1 else (fallback if fallback > 1 else 24.0)


def parse_frame_count(value: Any, fps: float) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        count = int(round(float(value)))
        return count if count > 0 else None
    text = str(value).strip()
    if not text:
        return None
    if ":" in text:
        frames = _timecode_to_frame(text, fps if fps > 1 else 24.0)
        return frames if frames and frames > 0 else None
    try:
        count = int(round(float(text)))
    except ValueError:
        return None
    return count if count > 0 else None


def plan_source_trim(
    *,
    start_frame: int | None,
    end_frame: int | None,
    total_frames: int | None,
    fps: float,
    left_offset: float | None = None,
    right_offset: float | None = None,
) -> TrimPlan:
    """
    Decide whether the timeline in/out is a subrange of the source file.

    `end_frame` is exclusive (Resolve GetSourceEndFrame). Offsets come from
    GetLeftOffset / GetRightOffset; a value of at least one frame means the
    edit does not use the whole file. Sub-frame leftovers are ignored.
    """
    rate = fps if fps > 1 else 24.0
    start = 0 if start_frame is None else max(0, int(start_frame))
    end = -1 if end_frame is None else int(end_frame)

    def pack(needed: bool, valid: bool, reason: str) -> TrimPlan:
        duration_frames = end - start if end > start else 0
        return TrimPlan(
            needed=needed,
            valid=valid,
            start_seconds=(start / rate) if needed else 0.0,
            duration_seconds=(duration_frames / rate) if needed else 0.0,
            start_frame=start,
            end_frame=end if end > start else start,
            fps=rate,
            reason=reason,
        )

    offsets_known = left_offset is not None or right_offset is not None
    left = 0.0 if left_offset is None else float(left_offset)
    right = 0.0 if right_offset is None else float(right_offset)
    partial = (left >= 1.0) or (right >= 1.0)
    if offsets_known and not partial:
        return pack(False, True, "Timeline in/out uses the whole file.")

    if not offsets_known:
        if start <= 0 and (total_frames is None or (end > 0 and end >= int(total_frames))):
            return pack(False, True, "Timeline in/out uses the whole file.")
        if start <= 0 and total_frames is None:
            return pack(False, True, "Used the whole file; Resolve didn't report a shorter range.")
        partial = True

    if end <= start:
        return pack(False, False, "Resolve reported an empty in/out range for this clip.")
    if (end - start) / rate <= 0:
        return pack(False, False, "Resolve reported an empty in/out range for this clip.")
    return pack(True, True, "Trimmed to the timeline in/out.")


def ffmpeg_trim_args(exe: str, src: Path, dest: Path, plan: TrimPlan) -> list[str]:
    start = f"{plan.start_seconds:.6f}"
    duration = f"{plan.duration_seconds:.6f}"
    args = [
        exe,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        start,
        "-i",
        str(src),
        "-t",
        duration,
    ]
    suffix = dest.suffix.lower()
    if suffix == ".wav":
        return args + ["-c:a", "pcm_s16le", str(dest)]
    if suffix in {".mp3", ".m4a", ".aac", ".flac", ".ogg"}:
        return args + ["-vn", "-c:a", "aac", "-b:a", "192k", str(dest)]
    return args + [
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(dest),
    ]


def ffmpeg_accurate_frame_args(exe: str, src: Path, dest: Path, seconds: float) -> list[str]:
    """Seek after the input so ffmpeg decodes to that source time, then take one frame."""
    stamp = max(0.0, float(seconds))
    return [
        exe,
        "-y",
        "-i",
        str(src),
        "-ss",
        f"{stamp:.6f}",
        "-frames:v",
        "1",
        str(dest),
    ]


def find_ffmpeg() -> str | None:
    from app.video_prep import _find_ffmpeg

    found = _find_ffmpeg()
    if found:
        return found
    if not sys.platform.startswith("win"):
        return None
    local = (os.environ.get("LOCALAPPDATA") or "").strip()
    if not local:
        return None
    root = Path(local) / "Microsoft" / "WinGet" / "Packages"
    if not root.is_dir():
        return None
    matches = sorted(root.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"))
    if not matches:
        matches = sorted(root.glob("*/**/ffmpeg.exe"))
    for path in matches:
        if path.is_file():
            return str(path)
    return None


def default_trim_runner(src: Path, dest: Path, plan: TrimPlan) -> None:
    exe = find_ffmpeg()
    if not exe:
        raise ResolveFault(
            "no_ffmpeg",
            "ffmpeg isn't available, so the clip couldn't be trimmed to the in/out from Resolve. "
            "Install ffmpeg (WinGet is fine) and try again.",
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ffmpeg_trim_args(exe, src, dest, plan),
            capture_output=True,
            text=True,
            timeout=900,
        )
    except subprocess.TimeoutExpired as exc:
        raise ResolveFault("trim_failed", f"ffmpeg took too long trimming {src.name}.") from exc
    except OSError as exc:
        raise ResolveFault("trim_failed", f"ffmpeg couldn't start ({exc}).") from exc
    if proc.returncode != 0 or not dest.is_file() or dest.stat().st_size <= 0:
        err = (proc.stderr or proc.stdout or "").strip()
        tail = err[-300:] if err else "no details"
        dest.unlink(missing_ok=True)
        raise ResolveFault(
            "trim_failed",
            f"ffmpeg couldn't trim {src.name} to the timeline in/out. "
            "Camera RAW and some codecs need a transcode in Resolve first. "
            f"({tail})",
        )


def write_thumbnail_png(thumb: dict[str, Any], dest: Path) -> bool:
    """Decode GetCurrentClipThumbnailImage (base64 RGB) into a PNG."""
    try:
        width = int(thumb.get("width") or 0)
        height = int(thumb.get("height") or 0)
    except (TypeError, ValueError):
        return False
    if width < 1 or height < 1:
        return False
    raw_b64 = thumb.get("data") or ""
    try:
        raw = base64.b64decode(raw_b64)
    except Exception:
        return False
    need = width * height * 3
    if len(raw) < need:
        return False
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        image = Image.frombytes("RGB", (width, height), raw[:need])
        dest.parent.mkdir(parents=True, exist_ok=True)
        image.save(dest, format="PNG")
    except Exception:
        return False
    return dest.is_file() and dest.stat().st_size > 0


def _clip_properties(pool_item: Any) -> dict[str, Any]:
    fn = getattr(pool_item, "GetClipProperty", None)
    if not callable(fn):
        return {}
    got: Any = None
    try:
        got = fn()
    except TypeError:
        got = None
    except Exception:
        return {}
    if isinstance(got, dict) and got:
        return dict(got)
    out: dict[str, Any] = {}
    for key in (
        "File Path",
        "FilePath",
        "Proxy Media Path",
        "FPS",
        "Frames",
        "Clip Name",
        "Duration",
    ):
        try:
            value = fn(key)
        except Exception:
            continue
        if isinstance(value, dict):
            out.update(value)
        elif value not in (None, ""):
            out[key] = value
    return out


def _media_path(pool_item: Any) -> tuple[Path | None, str]:
    props = _clip_properties(pool_item)
    candidates: list[tuple[str, Path]] = []
    for key in ("File Path", "FilePath", "Proxy Media Path"):
        raw = str(props.get(key) or "").strip().strip('"')
        if raw:
            candidates.append((key, Path(raw)))
    existing = [(key, path) for key, path in candidates if path.is_file()]
    for key, path in existing:
        if key != "Proxy Media Path":
            return path, ""
    if existing:
        return existing[0][1], "Used the proxy because the original file is offline."
    if candidates:
        return candidates[0][1], ""
    return None, ""


def _track_of(item: Any) -> tuple[str, int | None]:
    raw = call_api(item, "GetTrackTypeAndIndex")
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        kind = str(raw[0] or "").strip().lower()
        return kind, _as_int(raw[1])
    return "", None


def _item_name(item: Any) -> str:
    name = str(call_api(item, "GetName") or "").strip()
    return name or "clip"


def _safe_stem(name: str) -> str:
    # Drop-frame timecode uses ';'. Keep the library filename URL-safe so
    # /library/file?rel=... survives query parsing and the card can load it.
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
    cleaned = cleaned.strip(" .-_")
    return (cleaned or "resolve")[:48]


def _dest_path(name: str, suffix: str) -> Path:
    folder = UPLOADS_DIR / "resolve"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest = folder / f"{_safe_stem(name)}_{stamp}{suffix}"
    return dest


def _publish(path: Path, extra: dict[str, Any]) -> dict[str, Any]:
    if kind_for(path) == "image":
        apply_exif_orientation(path)
    row = _item(source="uploads", path=path, root=UPLOADS_DIR, extra=extra)
    if row is None:
        raise ResolveFault("no_media", f"Couldn't add {path.name} to the library.")
    return row


def _resolve_meta(
    item: Any,
    timeline: Any,
    *,
    trimmed: bool,
    note: str,
) -> dict[str, Any]:
    track_kind, track_index = _track_of(item)
    return {
        "clip_id": str(call_api(item, "GetUniqueId") or "").strip(),
        "clip_name": _item_name(item),
        "record_frame": _as_int(call_api(item, "GetStart")),
        "track_index": track_index,
        "track_type": track_kind or "video",
        "timeline": str(call_api(timeline, "GetName") or "").strip(),
        "trimmed": trimmed,
        "note": note,
    }


def _copy_whole(src: Path, label: str) -> Path:
    dest = _dest_path(label, src.suffix.lower() or ".bin")
    shutil.copy2(src, dest)
    return dest


def _output_suffix(src: Path, plan: TrimPlan) -> str:
    kind = kind_for(src)
    if kind == "audio":
        return ".wav" if src.suffix.lower() == ".wav" else ".m4a"
    if plan.needed and kind == "video":
        return ".mp4"
    return src.suffix.lower() or ".mp4"


def _pull_media_item(
    item: Any,
    timeline: Any,
    *,
    trim_runner: TrimRunner | None,
) -> dict[str, Any]:
    track_kind, _track_index = _track_of(item)
    if track_kind in ("audio", "subtitle"):
        raise ResolveFault(
            "no_media",
            f"“{_item_name(item)}” is on an {track_kind} track. Select a video clip.",
        )
    pool_item = call_api(item, "GetMediaPoolItem")
    if pool_item is None:
        raise ResolveFault(
            "no_media",
            f"“{_item_name(item)}” isn't a media file (titles, generators, and transitions can't be pulled). "
            "Select a clip that points at a file, or use Playhead frame.",
        )
    path, proxy_note = _media_path(pool_item)
    label = _item_name(item)
    if path is None:
        raise ResolveFault(
            "no_media",
            f"“{label}” has no file path in the Media Pool. "
            "It may be a title, generator, or compound clip.",
        )
    if not path.is_file():
        raise ResolveFault(
            "no_media",
            f"Resolve lists “{label}”, but the file isn't on disk: {path}",
        )
    kind = kind_for(path)
    if kind not in ("image", "video", "audio"):
        raise ResolveFault(
            "no_media",
            f"“{label}” is a {path.suffix or 'file'} Resolve can open, but this app can't use that format. "
            "Transcode it or grab the playhead frame.",
        )

    notes = [proxy_note] if proxy_note else []
    trimmed = False
    if kind == "image":
        dest = _copy_whole(path, label)
        notes.append("Used the still image.")
    else:
        rate = parse_fps(
            _clip_properties(pool_item).get("FPS"),
            _timeline_fps(timeline),
        )
        props = _clip_properties(pool_item)
        plan = plan_source_trim(
            start_frame=_as_int(call_api(item, "GetSourceStartFrame")),
            end_frame=_as_int(call_api(item, "GetSourceEndFrame")),
            total_frames=parse_frame_count(props.get("Frames"), rate),
            fps=rate,
            left_offset=_as_float(call_api(item, "GetLeftOffset")),
            right_offset=_as_float(call_api(item, "GetRightOffset")),
        )
        if not plan.valid:
            raise ResolveFault("trim_failed", f"“{label}”: {plan.reason}")
        if not plan.needed:
            dest = _copy_whole(path, label)
            notes.append(plan.reason)
        else:
            dest = _dest_path(label, _output_suffix(path, plan))
            runner = trim_runner or default_trim_runner
            runner(path, dest, plan)
            trimmed = True
            start_s = plan.start_seconds
            end_s = plan.start_seconds + plan.duration_seconds
            notes.append(f"Trimmed to the timeline in/out ({start_s:.2f}s–{end_s:.2f}s).")

    meta = _resolve_meta(item, timeline, trimmed=trimmed, note=" ".join(n for n in notes if n))
    row = _publish(dest, {"resolve": meta})
    return row


def _playhead_note(item: Any, prefix: str) -> str:
    _kind, index = _track_of(item)
    if index:
        return f"{prefix} on V{index}."
    return f"{prefix}."


def _clip_under_playhead(timeline: Any) -> tuple[Any | None, str]:
    current = call_api(timeline, "GetCurrentVideoItem")
    if current is not None:
        return current, _playhead_note(
            current,
            "Nothing was selected, so this used the clip under the playhead",
        )
    playhead = _playhead_frame(timeline)
    if playhead is None:
        return None, ""
    try:
        count = int(call_api(timeline, "GetTrackCount", "video") or 0)
    except (TypeError, ValueError):
        count = 0
    for index in range(count, 0, -1):
        for item in _as_list(call_api(timeline, "GetItemListInTrack", "video", index)):
            start = _as_int(call_api(item, "GetStart"))
            end = _as_int(call_api(item, "GetEnd"))
            if start is None or end is None:
                continue
            if start <= playhead < end:
                return item, (
                    "Nothing was selected, so this used the clip under the playhead "
                    f"on V{index}."
                )
    return None, ""


def _selected_items(timeline: Any) -> tuple[list[Any], str | None, str | None]:
    """
    Returns (items, fallback note, hard error).

    A hard error means the user did select something, and it wasn't media,
    and there is also nothing under the playhead.
    """
    fn = getattr(timeline, "GetSelectedClips", None)
    unreliable = not callable(fn)
    raw: Any = None
    if callable(fn):
        try:
            raw = fn()
        except Exception:
            raw = None
            unreliable = True
    selected = _as_list(raw)
    if selected:
        backed = [item for item in selected if call_api(item, "GetMediaPoolItem") is not None]
        if backed:
            backed.sort(key=lambda item: _as_int(call_api(item, "GetStart")) or 0)
            return backed, None, None
        playhead, _note = _clip_under_playhead(timeline)
        names = ", ".join(f"“{_item_name(item)}”" for item in selected[:3])
        if playhead is not None:
            return (
                [playhead],
                f"The selection ({names}) wasn't a media clip, so this used the clip under the playhead.",
                None,
            )
        verb = "isn't" if len(selected) == 1 else "aren't"
        return (
            [],
            None,
            f"{names} {verb} a media file (titles, generators, and transitions can't be pulled). "
            "Select a clip that points at a file, or use Playhead frame.",
        )
    playhead, note = _clip_under_playhead(timeline)
    if playhead is None:
        return [], None, None
    if unreliable:
        note = _playhead_note(
            playhead,
            "Resolve didn't report which clips are selected, so this used the clip under the playhead",
        )
    return [playhead], note, None


def _success_message(items: list[dict[str, Any]], skipped: list[str]) -> str:
    names = [str((row.get("resolve") or {}).get("clip_name") or row.get("name") or "clip") for row in items]
    if len(items) == 1:
        text = f"Pulled “{names[0]}” from Resolve."
    else:
        text = (
            f"Pulled {len(items)} clips from Resolve. This input uses “{names[0]}”. "
            "The others are in the Library under Uploads."
        )
    trim_notes = [
        str((row.get("resolve") or {}).get("note") or "").strip()
        for row in items[:2]
    ]
    extra = " ".join(note for note in trim_notes if note)
    if extra:
        text = f"{text} {extra}"
    if skipped:
        text = f"{text} Skipped: {'; '.join(skipped[:3])}."
    return text


def pull_selection(
    resolve: Any,
    *,
    trim_runner: TrimRunner | None = None,
) -> PullResult:
    project = require_project(resolve)
    timeline = require_timeline(project)
    chosen, fallback_note, hard_error = _selected_items(timeline)
    if hard_error:
        return PullResult(ok=False, code="no_media", message=hard_error)
    if not chosen:
        return PullResult(ok=False, code="nothing_selected", message=NOTHING_SELECTED_MSG)
    published: list[dict[str, Any]] = []
    skipped: list[str] = []
    for item in chosen:
        try:
            row = _pull_media_item(item, timeline, trim_runner=trim_runner)
        except ResolveFault as fault:
            skipped.append(fault.message)
            continue
        if fallback_note:
            link = row.get("resolve")
            if isinstance(link, dict):
                link["fallback"] = "playhead"
        published.append(row)
    if not published:
        message = skipped[0] if skipped else NOTHING_SELECTED_MSG
        code = "no_media"
        if skipped and "ffmpeg isn't available" in skipped[0]:
            code = "no_ffmpeg"
        elif skipped and "couldn't trim" in skipped[0]:
            code = "trim_failed"
        return PullResult(ok=False, code=code, message=message)
    return PullResult(
        ok=True,
        message=_success_message(published, skipped),
        note=fallback_note,
        fallback="playhead" if fallback_note else None,
        items=published,
    )


def _playhead_absolute(timeline: Any) -> int:
    fps = _timeline_fps(timeline)
    timecode = call_api(timeline, "GetCurrentTimecode")
    absolute = _timecode_to_frame(str(timecode), fps) if timecode else None
    if absolute is None:
        raise ResolveFault(
            "no_playhead",
            "Resolve didn't report the playhead timecode. Click the timeline and try again.",
        )
    return int(absolute)


def _export_ok(result: Any, dest: Path) -> tuple[bool, str]:
    if isinstance(result, dict):
        success = bool(result.get("success"))
        error = str(result.get("error") or "").strip()
    else:
        success = bool(result)
        error = ""
    if success and dest.is_file() and dest.stat().st_size > 0:
        return True, ""
    dest.unlink(missing_ok=True)
    return False, error


def _try_export_frame(obj: Any, offset: int, dest: Path) -> tuple[bool, str, bool]:
    """Returns (wrote file, error, method existed)."""
    fn = getattr(obj, "ExportFrame", None)
    if not callable(fn):
        return False, "", False
    try:
        result = fn(
            int(offset),
            {"outputType": "file", "filePath": str(dest)},
        )
    except Exception as exc:
        dest.unlink(missing_ok=True)
        return False, str(exc), True
    ok, error = _export_ok(result, dest)
    return ok, error, True


def pull_playhead_frame(resolve: Any) -> PullResult:
    project = require_project(resolve)
    timeline = require_timeline(project)
    absolute = _playhead_absolute(timeline)
    start = _as_int(call_api(timeline, "GetStartFrame")) or 0
    offset = max(0, absolute - start)
    timecode = str(call_api(timeline, "GetCurrentTimecode") or "playhead")
    dest = _dest_path(f"playhead_{timecode.replace(':', '-')}", ".png")

    wrote, error, timeline_method = _try_export_frame(timeline, offset, dest)
    if wrote:
        meta = {
            "clip_id": "",
            "clip_name": "Playhead",
            "record_frame": absolute,
            "track_index": None,
            "track_type": "video",
            "timeline": str(call_api(timeline, "GetName") or "").strip(),
            "trimmed": False,
            "fallback": None,
            "note": f"Playhead frame at {timecode}.",
        }
        current = call_api(timeline, "GetCurrentVideoItem")
        if current is not None:
            meta["clip_id"] = str(call_api(current, "GetUniqueId") or "").strip()
            meta["clip_name"] = _item_name(current)
            _kind, index = _track_of(current)
            meta["track_index"] = index
            # record_frame stays on the playhead so a later Timeline send
            # lands on the grabbed frame, not the head of the clip.
        row = _publish(dest, {"resolve": meta})
        return PullResult(
            ok=True,
            message=f"Grabbed the playhead frame ({timecode}).",
            items=[row],
        )

    current = call_api(timeline, "GetCurrentVideoItem")
    item_offset = 0
    if current is not None:
        item_start = _as_int(call_api(current, "GetStart")) or 0
        item_offset = max(0, absolute - item_start)
        wrote, item_error, item_method = _try_export_frame(current, item_offset, dest)
        if wrote:
            meta = _resolve_meta(
                current,
                timeline,
                trimmed=False,
                note=(
                    "This is the source frame of the clip under the playhead. "
                    "Timeline.ExportFrame needs Resolve 21.1 or newer, so grades and "
                    "overlays on other tracks are not in this still."
                ),
            )
            meta["fallback"] = "clip_frame"
            row = _publish(dest, {"resolve": meta})
            return PullResult(
                ok=True,
                message=f"Grabbed a frame from “{_item_name(current)}”.",
                note=(
                    "Resolve couldn't export the timeline frame (that needs Resolve 21.1 or newer). "
                    "This is the source frame of the clip under the playhead, without grades or overlays."
                ),
                fallback="clip_frame",
                items=[row],
            )
        if item_error:
            error = item_error
        elif not item_method and not timeline_method:
            error = error or "ExportFrame is not available"

    thumb = call_api(timeline, "GetCurrentClipThumbnailImage")
    if isinstance(thumb, dict) and write_thumbnail_png(thumb, dest):
        meta = {
            "clip_id": "",
            "clip_name": "Playhead",
            "record_frame": absolute,
            "track_index": None,
            "track_type": "video",
            "timeline": str(call_api(timeline, "GetName") or "").strip(),
            "trimmed": False,
            "fallback": "color_thumbnail",
            "note": "Color page thumbnail.",
        }
        row = _publish(dest, {"resolve": meta})
        return PullResult(
            ok=True,
            message="Grabbed the Color page thumbnail.",
            note=(
                "This still is the Color page thumbnail. "
                "Frame export from the Edit page needs Resolve 21.1 or newer."
            ),
            fallback="color_thumbnail",
            items=[row],
        )

    detail = f" ({error})" if error else ""
    return PullResult(
        ok=False,
        code="no_frame",
        message=(
            "Couldn't grab the playhead frame. Frame export needs DaVinci Resolve Studio 21.1 "
            "or newer. On an older 21.0 build, open the Color page and try again, "
            f"or export a still by hand.{detail}"
        ),
    )


def ingest_local_clip(
    path: str | Path,
    *,
    label: str | None = None,
    start_frame: int | None = None,
    end_frame: int | None = None,
    total_frames: int | None = None,
    fps: float | None = None,
    left_offset: float | None = None,
    right_offset: float | None = None,
    clip_id: str = "",
    clip_name: str = "",
    record_frame: int | None = None,
    track_index: int | None = None,
    timeline: str = "",
    frame_still: bool = False,
    source_seconds: float | None = None,
    timecode: str = "",
    trim_runner: TrimRunner | None = None,
    frame_runner: Callable[[Path, Path, float], None] | None = None,
) -> PullResult:
    """Copy a file the panel already read from Resolve. Does not call scriptapp()."""
    raw = str(path or "").strip()
    if not raw:
        return PullResult(ok=False, code="no_media", message="No file path to pull.")
    src = Path(raw).expanduser()
    try:
        src = src.resolve()
    except OSError as exc:
        return PullResult(ok=False, code="no_media", message=f"Invalid path: {exc}")
    if not src.is_file():
        return PullResult(
            ok=False,
            code="no_media",
            message=f"Resolve lists this clip, but the file isn't on disk: {src}",
        )
    kind = kind_for(src)
    if kind not in ("image", "video", "audio", "svg"):
        return PullResult(
            ok=False,
            code="no_media",
            message=(
                f"“{src.name}” is a {src.suffix or 'file'} Resolve can open, "
                "but this app can't use that format."
            ),
        )
    name = (clip_name or label or src.stem).strip() or "clip"
    meta = {
        "clip_id": (clip_id or "").strip(),
        "clip_name": name,
        "record_frame": record_frame,
        "track_index": track_index,
        "track_type": "video",
        "timeline": (timeline or "").strip(),
        "trimmed": False,
        "note": "",
    }
    if source_seconds is not None and kind == "video":
        dest = _dest_path(name, ".png")
        try:
            if frame_runner is not None:
                frame_runner(src, dest, float(source_seconds))
            else:
                exe = find_ffmpeg()
                if not exe:
                    return PullResult(
                        ok=False,
                        code="no_ffmpeg",
                        message=(
                            "ffmpeg isn't available, so the playhead frame couldn't be read from the clip. "
                            "Install ffmpeg (WinGet is fine) and try again."
                        ),
                    )
                dest.parent.mkdir(parents=True, exist_ok=True)
                proc = subprocess.run(
                    ffmpeg_accurate_frame_args(exe, src, dest, float(source_seconds)),
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if proc.returncode != 0 or not dest.is_file() or dest.stat().st_size <= 0:
                    dest.unlink(missing_ok=True)
                    return PullResult(
                        ok=False,
                        code="no_frame",
                        message="Couldn't read that frame from the clip. Park the playhead on the picture and try again.",
                    )
        except Exception as exc:
            return PullResult(ok=False, code="no_frame", message=f"Couldn't read that frame ({exc}).")
        when = (timecode or "").strip()
        meta["note"] = f"Playhead frame at {when}." if when else "Playhead frame."
        meta["record_frame"] = record_frame
        row = _publish(dest, {"resolve": meta})
        message = f"Grabbed the playhead frame{f' ({when})' if when else ''}."
        return PullResult(ok=True, message=message, note=meta["note"], items=[row])
    if frame_still or kind in ("image", "svg"):
        dest = _copy_whole(src, name)
        meta["note"] = "Playhead frame." if frame_still else "Used the still image."
        row = _publish(dest, {"resolve": meta})
        message = (
            "Grabbed the playhead frame."
            if frame_still
            else f"Pulled “{name}” from Resolve."
        )
        return PullResult(ok=True, message=message, items=[row])

    rate = parse_fps(fps, 24.0)
    plan = plan_source_trim(
        start_frame=start_frame,
        end_frame=end_frame,
        total_frames=total_frames,
        fps=rate,
        left_offset=left_offset,
        right_offset=right_offset,
    )
    if not plan.valid:
        return PullResult(ok=False, code="trim_failed", message=f"“{name}”: {plan.reason}")
    notes: list[str] = []
    trimmed = False
    if not plan.needed:
        dest = _copy_whole(src, name)
        notes.append(plan.reason)
    else:
        dest = _dest_path(name, _output_suffix(src, plan))
        runner = trim_runner or default_trim_runner
        try:
            runner(src, dest, plan)
        except ResolveFault as fault:
            return PullResult(ok=False, code=fault.code, message=fault.message)
        except Exception as exc:
            return PullResult(
                ok=False,
                code="trim_failed",
                message=f"Couldn't trim “{name}” ({exc}).",
            )
        trimmed = True
        notes.append(
            "Trimmed to the timeline in/out "
            f"({plan.start_seconds:.2f}s–{plan.start_seconds + plan.duration_seconds:.2f}s)."
        )
    meta["trimmed"] = trimmed
    meta["note"] = " ".join(note for note in notes if note)
    row = _publish(dest, {"resolve": meta})
    return PullResult(
        ok=True,
        message=f"Pulled “{name}” from Resolve.",
        note=meta["note"] or None,
        items=[row],
    )


def pull_from_resolve(
    mode: str,
    *,
    resolve: Any | None = None,
    trim_runner: TrimRunner | None = None,
) -> PullResult:
    kind = (mode or "").strip().lower()
    try:
        app = open_resolve(resolve)
        if kind == "frame":
            return pull_playhead_frame(app)
        if kind == "selection":
            return pull_selection(app, trim_runner=trim_runner)
        return PullResult(
            ok=False,
            code="bad_mode",
            message="Choose a selected clip or the playhead frame.",
        )
    except ResolveFault as fault:
        return PullResult(ok=False, code=fault.code, message=fault.message)
    except Exception as exc:
        return PullResult(
            ok=False,
            code="scripting_error",
            message=(
                f"Resolve scripting hit an unexpected error ({exc}). "
                "Confirm Studio is open, a project and timeline are loaded, "
                "and External scripting is set to Local."
            ),
        )
