"""
Send a still or clip to DaVinci Resolve Studio (same muscle as V1).

Default (no destination): import into Media Pool bin AI Media Studio / <date>,
place on the current timeline at the playhead, optional marker.

destination="pool": that AI Media Studio bin only.
destination="timeline": the same bin, then the timeline at the source clip's
record frame or the playhead, on a track above, with a marker that names the
model and prompt and stores the source clip id.

Soft-fail: if Resolve is closed or scripting is off, reveal the file
in Explorer and return a clear error. Never crash.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from app.library import kind_for
from app.resolve_adapter import (
    ResolveFault,
    open_resolve,
    require_media_pool,
    require_project,
    require_timeline,
)


@dataclass
class ResolveSendResult:
    ok: bool
    message: str
    code: str | None = None
    bin_name: str | None = None
    clips: int = 0
    placed_on_timeline: bool = False
    marker_added: bool = False
    fallback_folder: bool = False
    notes: list[str] = field(default_factory=list)


def _safe_bin_segment(name: str, *, max_len: int = 64) -> str:
    raw = (name or "").strip()
    if not raw:
        return date.today().isoformat()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = date.today().isoformat()
    return cleaned[:max_len]


def _find_or_create_bin(media_pool: Any, parent_folder: Any, bin_name: str) -> Any:
    try:
        subs = parent_folder.GetSubFolderList() or []
    except Exception:
        subs = []
    for sub in subs:
        try:
            name = sub.GetName()
        except Exception:
            name = None
        if name == bin_name:
            return sub
    create = getattr(media_pool, "AddSubFolder", None)
    if callable(create):
        try:
            folder = create(parent_folder, bin_name)
            if folder:
                return folder
        except Exception:
            pass
    return parent_folder


def _find_or_create_nested(media_pool: Any, root_folder: Any, segments: list[str]) -> Any:
    folder = root_folder
    for seg in segments:
        if seg:
            folder = _find_or_create_bin(media_pool, folder, seg)
    return folder


def _timeline_fps(timeline: Any) -> float:
    try:
        fps = float(timeline.GetSetting("timelineFrameRate"))
        if fps > 1.0:
            return fps
    except Exception:
        pass
    return 24.0


def _timecode_to_frame(tc: str | None, fps: float) -> int | None:
    if not tc:
        return None
    s = str(tc).strip().replace(";", ":")
    parts = s.split(":")
    if len(parts) != 4:
        return None
    try:
        h, m, sec, fr = (int(p) for p in parts)
    except ValueError:
        return None
    return int(round((h * 3600 + m * 60 + sec) * float(fps) + fr))


def _playhead_frame(timeline: Any) -> int | None:
    fps = _timeline_fps(timeline)
    try:
        fr = _timecode_to_frame(timeline.GetCurrentTimecode(), fps)
        if fr is not None:
            return max(0, fr)
    except Exception:
        pass
    return None


def _first_clip(clips: Any) -> Any | None:
    if clips is None:
        return None
    if isinstance(clips, (list, tuple)):
        return clips[0] if clips else None
    return clips


def _append_at_playhead(
    media_pool: Any, timeline: Any, clip: Any, *, track_index: int
) -> bool:
    record = _playhead_frame(timeline)
    try:
        info: dict[str, Any] = {
            "mediaPoolItem": clip,
            "trackIndex": max(1, int(track_index)),
            "mediaType": 1,
        }
        if record is not None:
            info["recordFrame"] = int(record)
        if media_pool.AppendToTimeline([info]):
            return True
    except Exception:
        pass
    try:
        return bool(media_pool.AppendToTimeline([clip]))
    except Exception:
        return False


def _add_markers(
    timeline: Any | None,
    clip: Any | None,
    *,
    note: str,
    record_frame: int | None,
) -> bool:
    added = False
    if timeline is not None:
        try:
            fr = record_frame if record_frame is not None else _playhead_frame(timeline)
            if timeline.AddMarker(int(fr or 0), "Blue", "AI Media Studio", note, 1, ""):
                added = True
        except Exception:
            pass
    if clip is not None:
        try:
            if clip.AddMarker(0, "Blue", "AI Media Studio", note, 1, ""):
                added = True
        except Exception:
            pass
    return added


def resolve_clip_name(song_name: str | None) -> str:
    """Media Pool clip name. Blank leaves the imported filename as-is."""
    label = (song_name or "").replace("\\", " ").replace("/", " ").strip()
    return label[:120]


def _rename_media_pool_clip(clip: Any, label: str) -> bool:
    if clip is None or not label:
        return False
    try:
        clip.SetClipProperty("Clip Name", label)
        return True
    except Exception:
        pass
    try:
        clip.SetName(label)
        return True
    except Exception:
        return False


def _one_line(text: str | None, limit: int) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    return cleaned[:limit]


def _fault_result(fault: ResolveFault) -> ResolveSendResult:
    return ResolveSendResult(
        ok=False,
        message=fault.message,
        code=fault.code,
        fallback_folder=True,
    )


def _track_count(timeline: Any, track_type: str) -> int:
    try:
        return int(timeline.GetTrackCount(track_type) or 0)
    except Exception:
        return 0


def _ensure_track(timeline: Any, track_type: str, index: int) -> int:
    """Make sure `index` exists, and step over a locked track."""
    wanted = max(1, int(index))
    guard = 0
    count = _track_count(timeline, track_type)
    while count < wanted and guard < 12:
        try:
            created = timeline.AddTrack(track_type)
        except Exception:
            break
        if created is False:
            break
        updated = _track_count(timeline, track_type)
        count = updated if updated > count else count + 1
        guard += 1
    guard = 0
    while guard < 6:
        locked = False
        try:
            locked = bool(timeline.GetIsTrackLocked(track_type, wanted))
        except Exception:
            locked = False
        if not locked:
            return wanted
        wanted += 1
        if _track_count(timeline, track_type) < wanted:
            try:
                timeline.AddTrack(track_type)
            except Exception:
                return wanted
        guard += 1
    return wanted


def _append_clip(
    media_pool: Any,
    clip: Any,
    *,
    track_index: int,
    record: int | None,
    media_type: int,
    strict: bool,
) -> bool:
    info: dict[str, Any] = {
        "mediaPoolItem": clip,
        "trackIndex": max(1, int(track_index)),
        "mediaType": int(media_type),
    }
    if record is not None:
        info["recordFrame"] = int(record)
    try:
        if media_pool.AppendToTimeline([info]):
            return True
    except Exception:
        if strict:
            return False
    if strict:
        return False
    try:
        return bool(media_pool.AppendToTimeline([clip]))
    except Exception:
        return False


def _marker_name(model: str | None, prompt: str | None) -> str:
    model_bit = _one_line(model, 48) or "AI Media Studio"
    prompt_bit = _one_line(prompt, 40)
    if prompt_bit:
        return f"{model_bit} — {prompt_bit}"[:80]
    return model_bit


def _marker_note(
    prompt: str | None,
    source_name: str | None,
    source_id: str | None,
    cost: str | None,
) -> str:
    parts: list[str] = []
    full_prompt = _one_line(prompt, 500)
    if full_prompt:
        parts.append(full_prompt)
    who = _one_line(source_name, 80)
    ident = _one_line(source_id, 80)
    if who and ident:
        parts.append(f"Source clip: {who} ({ident})")
    elif who:
        parts.append(f"Source clip: {who}")
    elif ident:
        parts.append(f"Source clip: {ident}")
    cost_bit = _one_line(cost, 80)
    if cost_bit:
        parts.append(cost_bit)
    return " · ".join(parts)[:900]


def _add_link_marker(
    timeline: Any | None,
    clip: Any | None,
    *,
    frame: int | None,
    model: str | None,
    prompt: str | None,
    cost: str | None,
    source_name: str | None,
    source_id: str | None,
) -> bool:
    name = _marker_name(model, prompt)
    note = _marker_note(prompt, source_name, source_id, cost)
    ident = _one_line(source_id, 120)
    custom = f"aims:{ident}" if ident else ""
    added = False
    if timeline is not None and frame is not None:
        try:
            if timeline.AddMarker(int(frame), "Blue", name, note, 1, custom):
                added = True
        except Exception:
            pass
    if clip is not None:
        try:
            if clip.AddMarker(0, "Blue", name, note, 1, custom):
                added = True
        except Exception:
            pass
    return added


def send_file_to_resolve(
    path: str | Path | None,
    *,
    job_name: str | None = None,
    model: str | None = None,
    cost: str | None = None,
    clip_name: str | None = None,
    place_on_timeline: bool = True,
    add_marker: bool = True,
    video_track: int = 2,
    destination: str | None = None,
    prompt: str | None = None,
    source_frame: int | None = None,
    source_track: int | None = None,
    source_clip_id: str | None = None,
    source_clip_name: str | None = None,
    resolve: Any | None = None,
) -> ResolveSendResult:
    dest = (destination or "").strip().lower()
    if dest in ("", "legacy", "both"):
        dest = ""
    elif dest not in ("pool", "timeline"):
        return ResolveSendResult(
            ok=False,
            code="bad_destination",
            message="Choose the Media Pool or the timeline.",
        )
    place = place_on_timeline
    mark = add_marker
    if dest == "pool":
        place = False
        mark = False
    elif dest == "timeline":
        place = True
        mark = True

    if not path or not str(path).strip():
        return ResolveSendResult(ok=False, message="No file path to send.")
    file_path = Path(path).expanduser()
    try:
        file_path = file_path.resolve()
    except OSError as exc:
        return ResolveSendResult(ok=False, message=f"Invalid path: {exc}")
    if not file_path.is_file():
        return ResolveSendResult(ok=False, message=f"File not found: {file_path}")

    abs_path = str(file_path)
    try:
        app = open_resolve(resolve)
        project = require_project(app)
        timeline = require_timeline(project) if dest == "timeline" else None
        if timeline is None and dest != "timeline":
            try:
                timeline = project.GetCurrentTimeline()
            except Exception:
                timeline = None
        media_pool, root = require_media_pool(project)
    except ResolveFault as fault:
        return _fault_result(fault)

    notes: list[str] = []
    try:
        leaf = _safe_bin_segment(job_name or date.today().isoformat())
        segments = ["AI Media Studio", leaf]
        display_bin = " / ".join(segments)
        folder = _find_or_create_nested(media_pool, root, segments)
        try:
            media_pool.SetCurrentFolder(folder)
        except Exception:
            pass

        try:
            clips = media_pool.ImportMedia([abs_path])
        except Exception as exc:
            return ResolveSendResult(
                ok=False,
                message=f"Import failed ({exc}).",
                bin_name=display_bin,
                fallback_folder=True,
            )
        if not clips:
            return ResolveSendResult(
                ok=False,
                message=f"Import returned no clips for {file_path.name}.",
                bin_name=display_bin,
                fallback_folder=True,
            )

        n = len(clips) if isinstance(clips, (list, tuple)) else 1
        clip = _first_clip(clips)
        label = resolve_clip_name(clip_name)
        if label and _rename_media_pool_clip(clip, label):
            notes.append(f"clip name: {label}")
        placed = False
        marker_ok = False
        record_fr: int | None = None
        media_kind = kind_for(file_path) or "video"
        track_index = max(1, int(video_track))

        if place and timeline is not None and clip is not None:
            if dest == "timeline":
                if source_frame is not None:
                    record_fr = int(source_frame)
                    where = "at the source clip"
                else:
                    record_fr = _playhead_frame(timeline)
                    where = (
                        "at the playhead"
                        if record_fr is not None
                        else "at the timeline end (playhead timecode was missing)"
                    )
                if media_kind == "audio":
                    track_index = _ensure_track(timeline, "audio", 1)
                    track_label = f"A{track_index}"
                    media_type = 2
                else:
                    if source_track is not None and int(source_track) >= 1:
                        track_index = int(source_track) + 1
                    track_index = _ensure_track(timeline, "video", track_index)
                    track_label = f"V{track_index}"
                    media_type = 1
                placed = _append_clip(
                    media_pool,
                    clip,
                    track_index=track_index,
                    record=record_fr,
                    media_type=media_type,
                    strict=True,
                )
                notes.append(
                    f"timeline {track_label} {where}" if placed else "timeline place skipped"
                )
            else:
                record_fr = _playhead_frame(timeline)
                placed = _append_at_playhead(
                    media_pool, timeline, clip, track_index=track_index
                )
                notes.append(
                    "timeline V" + str(track_index) if placed else "timeline place skipped"
                )
        elif place and timeline is None:
            notes.append("no active timeline — Media Pool only")
        elif dest == "pool":
            notes.append("media pool only")

        if dest == "timeline" and not placed:
            return ResolveSendResult(
                ok=False,
                code="timeline_place",
                message=(
                    f"“{file_path.name}” is in the AI Media Studio bin ({display_bin}), "
                    "but Resolve didn't place it on the timeline. "
                    "Check that the timeline isn't locked, then try Timeline again."
                ),
                bin_name=display_bin,
                clips=int(n),
                placed_on_timeline=False,
                notes=notes,
            )

        if mark and dest == "timeline":
            marker_ok = _add_link_marker(
                timeline,
                clip,
                frame=record_fr,
                model=model,
                prompt=prompt,
                cost=cost,
                source_name=source_clip_name,
                source_id=source_clip_id,
            )
            if marker_ok:
                notes.append("marker names the model, prompt, and source clip")
        elif mark:
            bits = [b for b in (model, cost, "From AI Media Studio V2") if b]
            note = " · ".join(bits)[:240]
            marker_ok = _add_markers(
                timeline, clip, note=note, record_frame=record_fr
            )
            if marker_ok:
                notes.append(f"marker: {note}")

        msg = f"Sent “{file_path.name}” to Resolve Media Pool → {display_bin}"
        if notes:
            msg += " · " + "; ".join(notes[:4])
        return ResolveSendResult(
            ok=True,
            message=msg,
            bin_name=display_bin,
            clips=int(n),
            placed_on_timeline=placed,
            marker_added=marker_ok,
            notes=notes,
        )
    except ResolveFault as fault:
        return _fault_result(fault)
    except Exception as exc:
        return ResolveSendResult(
            ok=False,
            code="scripting_error",
            message=(
                f"Resolve scripting error: {exc}. "
                "Confirm Studio is open, a project is loaded, and External scripting = Local."
            ),
            fallback_folder=True,
        )
