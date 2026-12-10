"""
Frame Editor clip prep. Does not modify the original.

Writes a temp proxy under outputs/_frame_proxies. Older proxies in
outputs/_aleph_proxies are left on disk and ignored by the library index.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import OUTPUT_DIR, ensure_output_dir
from app.media import is_video_path

PROXY_DIRNAME = "_frame_proxies"


@dataclass
class PrepResult:
    ok: bool
    path: str | None = None
    status: str = ""
    used_proxy: bool = False
    duration_s: float | None = None
    width: int = 0
    height: int = 0
    notes: list[str] | None = None


def _even(n: int) -> int:
    n = max(2, int(n))
    return n - (n % 2)


@dataclass(frozen=True)
class ClipLimits:
    """What the selected Frame Editor model will accept."""

    name: str
    min_s: float
    max_s: float
    max_long: int = 1920
    max_short: int = 1080
    max_mb: float = 200.0
    fps_min: float | None = None
    fps_max: float | None = None
    target_fps: float | None = None
    max_frames: int | None = None


def fit_box(width: int, height: int, max_long: int, max_short: int) -> tuple[int, int] | None:
    w, h = int(width), int(height)
    if w <= 0 or h <= 0:
        return None
    if h >= w:
        box_w, box_h = max_short, max_long
    else:
        box_w, box_h = max_long, max_short
    if w <= box_w and h <= box_h and max(w, h) <= max_long:
        return None
    scale = min(box_w / w, box_h / h, 1.0)
    if scale >= 0.999:
        return None
    tw, th = _even(round(w * scale)), _even(round(h * scale))
    if tw < 2 or th < 2 or (tw >= w and th >= h):
        return None
    return tw, th


def fit_1080p_dims(width: int, height: int) -> tuple[int, int] | None:
    return fit_box(width, height, 1920, 1080)


def probe_clip(path: Path) -> dict[str, Any]:
    import cv2

    meta: dict[str, Any] = {
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "duration": None,
        "size_mb": 0.0,
    }
    try:
        meta["size_mb"] = path.stat().st_size / (1024 * 1024)
    except OSError:
        pass
    cap = cv2.VideoCapture(str(path))
    try:
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        meta["width"] = w
        meta["height"] = h
        meta["fps"] = fps
        if fps > 0 and frames > 0:
            meta["duration"] = round(frames / fps, 3)
    finally:
        cap.release()
    return meta


def _proxy_dir(output_dir: str | Path | None) -> Path:
    root = ensure_output_dir(Path(output_dir) if output_dir else OUTPUT_DIR)
    dest = root / PROXY_DIRNAME
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def _proxy_path(src: Path, output_dir: str | Path | None, tag: str) -> Path:
    try:
        st = src.stat()
        raw = f"{src.resolve()}|{st.st_size}|{int(st.st_mtime)}|{tag}"
    except OSError:
        raw = f"{src}|{tag}"
    fp = hashlib.sha1(raw.encode("utf-8", errors="replace")).hexdigest()[:16]
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in src.stem)[:48]
    return _proxy_dir(output_dir) / f"{safe}_{fp}.mp4"


def concat_source_and_segment(source: Path, segment: Path, dest: Path) -> None:
    """Stitch a source clip and a new extend segment. Re-encodes so the codecs can differ."""
    exe = _find_ffmpeg()
    if not exe:
        try:
            import imageio_ffmpeg

            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if not exe:
        raise RuntimeError("ffmpeg was not found, so the clip was not joined.")
    width, height = 1280, 720
    try:
        import cv2

        cap = cv2.VideoCapture(str(source))
        try:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        finally:
            cap.release()
        if w >= 2 and h >= 2:
            width, height = w - (w % 2), h - (h % 2)
    except Exception:
        pass
    dest.parent.mkdir(parents=True, exist_ok=True)
    scale = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
    )
    video_only = (
        f"[0:v]{scale}[v0];[1:v]{scale}[v1];[v0][v1]concat=n=2:v=1:a=0[v]"
    )
    with_audio = (
        f"[0:v]{scale}[v0];[1:v]{scale}[v1];"
        "[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];"
        "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    attempts = (
        [
            exe, "-y", "-i", str(source), "-i", str(segment),
            "-filter_complex", with_audio,
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-movflags", "+faststart", str(dest),
        ],
        [
            exe, "-y", "-i", str(source), "-i", str(segment),
            "-filter_complex", video_only,
            "-map", "[v]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(dest),
        ],
    )
    last_err = "ffmpeg could not join the clips."
    for cmd in attempts:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
        except subprocess.TimeoutExpired:
            last_err = "Joining the clips timed out."
            continue
        if proc.returncode == 0 and dest.is_file() and dest.stat().st_size > 0:
            return
        last_err = (proc.stderr or proc.stdout or last_err).strip()
        if dest.exists():
            dest.unlink(missing_ok=True)
    raise RuntimeError(last_err[-400:] if last_err else "ffmpeg could not join the clips.")


def _find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in (
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
        Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
    ):
        if cand.is_file():
            return str(cand)
    return None


def _ffmpeg_prep(
    src: Path,
    dest: Path,
    *,
    tw: int,
    th: int,
    max_s: float,
    scale: bool,
    trim: bool,
    fps: float | None = None,
) -> bool:
    exe = _find_ffmpeg()
    if not exe:
        return False
    args = [exe, "-y", "-hide_banner", "-loglevel", "error"]
    if trim:
        args += ["-t", f"{max_s:.2f}"]
    args += ["-i", str(src)]
    vf: list[str] = []
    if scale:
        vf.append(f"scale={tw}:{th}:flags=lanczos")
    if fps and fps > 1:
        vf.append(f"fps={fps:.3f}")
    if vf:
        args += ["-vf", ",".join(vf)]
    args += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and dest.is_file() and dest.stat().st_size > 10_000


def _opencv_prep(
    src: Path,
    dest: Path,
    *,
    tw: int,
    th: int,
    max_s: float,
    scale: bool,
    trim: bool,
    fps: float | None = None,
) -> bool:
    import cv2

    cap = cv2.VideoCapture(str(src))
    try:
        src_fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
        if src_fps <= 1:
            src_fps = 24.0
        fps = float(fps) if fps and fps > 1 else src_fps
        ow = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or tw)
        oh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or th)
        out_w, out_h = (tw, th) if scale else (_even(ow), _even(oh))
        max_frames = int(max_s * fps) + 1 if trim else 10_000_000
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(dest), fourcc, fps, (out_w, out_h))
        if not writer.isOpened():
            return False
        n = 0
        try:
            while n < max_frames:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                if scale and (frame.shape[1] != out_w or frame.shape[0] != out_h):
                    frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)
                writer.write(frame)
                n += 1
        finally:
            writer.release()
        return n > 0 and dest.is_file() and dest.stat().st_size > 10_000
    finally:
        cap.release()


def prepare_frame_source(
    video_path: str | None,
    limits: ClipLimits,
    *,
    output_dir: str | Path | None = None,
) -> PrepResult:
    """
    Return a path the selected Frame Editor model can ingest.

    The original file is never overwritten. Over-long clips are trimmed.
    Clips shorter than the model minimum are rejected.
    """
    name = limits.name
    if not video_path:
        return PrepResult(ok=False, status="Attach a Source video for Frame edit.")
    src = Path(video_path)
    if not src.is_file() or not is_video_path(src):
        return PrepResult(ok=False, status="Source must be a video clip, not a still.")

    meta = probe_clip(src)
    dur = meta.get("duration")
    w, h = int(meta.get("width") or 0), int(meta.get("height") or 0)
    fps = float(meta.get("fps") or 0.0)
    size_mb = float(meta.get("size_mb") or 0.0)
    notes: list[str] = []

    if dur is not None and dur + 0.05 < limits.min_s:
        return PrepResult(
            ok=False,
            status=(
                f"{name} needs about {limits.min_s:.0f}–{limits.max_s:.0f}s "
                f"(yours is {dur:.1f}s). Use a longer clip."
            ),
            duration_s=dur,
            width=w,
            height=h,
        )

    need_trim = bool(dur is not None and dur > limits.max_s + 0.25)
    if limits.max_frames and limits.target_fps and dur is not None:
        frame_cap_s = limits.max_frames / float(limits.target_fps)
        if dur > frame_cap_s + 0.05:
            need_trim = True
    fitted = fit_box(w, h, limits.max_long, limits.max_short) if w and h else None
    need_scale = fitted is not None
    tw, th = fitted if fitted else (w or 1280, h or 720)
    need_fps = False
    out_fps: float | None = None
    if limits.fps_min is not None and limits.fps_max is not None and limits.target_fps:
        if fps <= 1 or fps + 0.05 < limits.fps_min or fps - 0.05 > limits.fps_max:
            need_fps = True
            out_fps = float(limits.target_fps)
    need_reencode = size_mb > limits.max_mb

    if not need_trim and not need_scale and not need_reencode and not need_fps:
        return PrepResult(
            ok=True,
            path=str(src.resolve()),
            status=f"Clip already within {name} limits.",
            used_proxy=False,
            duration_s=dur,
            width=w,
            height=h,
        )

    max_s = limits.max_s
    if limits.max_frames and (out_fps or limits.target_fps):
        max_s = min(max_s, limits.max_frames / float(out_fps or limits.target_fps))
    if need_trim:
        notes.append(f"trim to {max_s:.0f}s")
    if need_scale:
        notes.append(f"downscale {w}×{h} → {tw}×{th}")
    if need_fps and out_fps:
        notes.append(f"frame rate → {out_fps:.0f} fps")
    if need_reencode:
        notes.append(f"re-encode {size_mb:.0f} MB")

    tag = f"{tw}x{th}_{int(max_s) if need_trim else 'full'}_{int(out_fps or 0)}"
    dest = _proxy_path(src, output_dir, tag)
    if dest.is_file() and dest.stat().st_size > 10_000:
        return PrepResult(
            ok=True,
            path=str(dest.resolve()),
            status=f"Using prepared clip ({', '.join(notes)}).",
            used_proxy=True,
            duration_s=min(dur, max_s) if dur else None,
            width=tw if need_scale else w,
            height=th if need_scale else h,
            notes=notes,
        )

    wrote = _ffmpeg_prep(
        src,
        dest,
        tw=tw,
        th=th,
        max_s=max_s,
        scale=need_scale,
        trim=need_trim,
        fps=out_fps,
    )
    if not wrote:
        wrote = _opencv_prep(
            src,
            dest,
            tw=tw,
            th=th,
            max_s=max_s,
            scale=need_scale,
            trim=need_trim,
            fps=out_fps,
        )
    if not wrote:
        try:
            if dest.is_file():
                dest.unlink()
        except OSError:
            pass
        return PrepResult(
            ok=False,
            status=(
                f"Could not prepare this clip for {name} "
                f"({', '.join(notes) or 'oversize'}). "
                f"Export a {limits.min_s:.0f}–{limits.max_s:.0f}s proxy and retry."
            ),
            duration_s=dur,
            width=w,
            height=h,
            notes=notes,
        )

    check = probe_clip(dest)
    cd = check.get("duration")
    if cd is not None and cd + 0.05 < limits.min_s:
        return PrepResult(
            ok=False,
            status=(
                f"Prepared clip is only {cd:.1f}s — {name} needs at least "
                f"{limits.min_s:.0f}s."
            ),
            duration_s=cd,
            width=int(check.get("width") or 0),
            height=int(check.get("height") or 0),
        )
    if check["size_mb"] > limits.max_mb + 5:
        return PrepResult(
            ok=False,
            status=(
                f"Prepared clip is still {check['size_mb']:.0f} MB — too large for {name}. "
                "Export a shorter proxy and retry."
            ),
            duration_s=cd,
            width=int(check.get("width") or 0),
            height=int(check.get("height") or 0),
        )

    return PrepResult(
        ok=True,
        path=str(dest.resolve()),
        status=f"Prepared clip for {name} ({', '.join(notes)}).",
        used_proxy=True,
        duration_s=cd if cd is not None else (min(dur, max_s) if dur else None),
        width=int(check.get("width") or tw),
        height=int(check.get("height") or th),
        notes=notes,
    )
