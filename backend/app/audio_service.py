"""Run Audio-tab utilities (music / SFX / video SFX / voiceover) via fal."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from app.audio_registry import (
    MUSIC_MODELS,
    SFX_MODELS,
    VIDEO_SFX_MODELS,
    VOICEOVER_MODELS,
    AudioSpec,
    build_music_args,
    build_sfx_args,
    build_video_sfx_args,
    build_voiceover_args,
    estimate_audio_cost,
    find_audio,
    format_audio_cost,
    retired_local_music_message,
)
from app.errors import friendly_error
from app.fal.client import FalClientError, download_url, subscribe
from app.naming import job_media_dir, make_output_stem, music_output_stem, timestamp_now, unique_path
from app.pricing import (
    extract_cost_usd_from_response,
    format_cost_label,
    format_render_metrics,
)

ProgressCallback = Callable[[str], None]

_REGISTRIES: dict[str, dict[str, AudioSpec]] = {
    "music": MUSIC_MODELS,
    "sfx": SFX_MODELS,
    "video_sfx": VIDEO_SFX_MODELS,
    "voice": VOICEOVER_MODELS,
    "voiceover": VOICEOVER_MODELS,
}


@dataclass
class AudioResult:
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
    job_kind: str = "audio"
    abc: str = ""
    abc_path: str = ""


def normalize_audio_modality(raw: str | None) -> str:
    m = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if m in ("voice", "tts", "voiceover"):
        return "voiceover"
    if m in ("video_sfx", "vsfx", "video_to_sfx"):
        return "video_sfx"
    if m in ("music", "sfx"):
        return m
    return m or "music"


def ui_audio_registries(modality: str | None) -> dict[str, dict[str, AudioSpec]]:
    want = normalize_audio_modality(modality) if modality else None
    if want == "voiceover":
        return {"voiceover": VOICEOVER_MODELS}
    if want == "music":
        return {"music": MUSIC_MODELS}
    if want == "sfx":
        return {"sfx": SFX_MODELS}
    if want == "video_sfx":
        return {"video_sfx": VIDEO_SFX_MODELS}
    return {
        "music": MUSIC_MODELS,
        "sfx": SFX_MODELS,
        "video_sfx": VIDEO_SFX_MODELS,
        "voiceover": VOICEOVER_MODELS,
    }


def resolve_audio_spec(model_id: str | None, modality: str | None) -> AudioSpec | None:
    raw = (model_id or "").strip()
    if raw.startswith("audio:"):
        raw = raw[6:].strip()
    want = normalize_audio_modality(modality) if modality else None
    registries = ui_audio_registries(want)
    if want and want in _REGISTRIES:
        hit = find_audio(raw, _REGISTRIES[want])
        if hit:
            return hit
    for registry in registries.values():
        hit = find_audio(raw, registry)
        if hit:
            return hit
    return None


def parse_duration_s(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    text = str(raw).strip().lower().rstrip("s").strip()
    if not text or text in ("auto", "default"):
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def duration_tokens(spec: AudioSpec) -> tuple[list[str], str]:
    if not spec.supports_duration:
        return [], ""
    lo = float(spec.duration_min_s or 0)
    hi = float(spec.duration_max_s or 0)
    default = float(spec.duration_default_s or lo or 5)
    ladder = (
        0.1,
        0.5,
        1,
        2,
        3,
        5,
        8,
        10,
        15,
        20,
        22,
        30,
        45,
        60,
        90,
        120,
        180,
        240,
        300,
        420,
        600,
    )
    toks: list[str] = []
    for val in sorted(set(ladder)):
        if val + 0.01 < lo or val - 0.01 > hi:
            continue
        toks.append(_dur_token(val))
    def_tok = _dur_token(default)
    if def_tok not in toks:
        toks.append(def_tok)
        toks.sort(key=lambda t: float(t))
    return toks, def_tok


def _dur_token(val: float) -> str:
    if abs(val - round(val)) < 0.01:
        return str(int(round(val)))
    return f"{val:.1f}".rstrip("0").rstrip(".")


def _url_from_fileish(item: Any) -> str | None:
    if isinstance(item, str) and item.strip():
        return item.strip()
    if isinstance(item, dict):
        url = item.get("url") or item.get("file_url") or item.get("audio_url")
        if url:
            return str(url)
    return None


def extract_audio_url(result: dict[str, Any]) -> str | None:
    if not isinstance(result, dict):
        return None
    audio = (
        result.get("audio")
        or result.get("audio_file")
        or result.get("audio_url")
        or result.get("output")
    )
    if isinstance(audio, list) and audio:
        for item in audio:
            u = _url_from_fileish(item)
            if u:
                return u
    u = _url_from_fileish(audio)
    if u:
        lower = u.lower()
        if not any(lower.endswith(ext) for ext in (".mp4", ".mov", ".webm", ".mkv")):
            return u
    for key in ("audios", "files", "outputs", "audio_files"):
        items = result.get(key)
        if isinstance(items, list) and items:
            for item in items:
                u2 = _url_from_fileish(item)
                if u2:
                    low = u2.lower()
                    if any(
                        low.endswith(ext)
                        for ext in (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".opus")
                    ):
                        return u2
            u3 = _url_from_fileish(items[0])
            if u3 and not any(
                u3.lower().endswith(ext) for ext in (".mp4", ".mov", ".webm", ".mkv")
            ):
                return u3
    url = result.get("url")
    if isinstance(url, str) and url.strip():
        lower = url.lower()
        if any(lower.endswith(ext) for ext in (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac")):
            return url.strip()
        if "audio" in lower or "sound" in lower or "music" in lower:
            return url.strip()
    return None


_VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv", ".m4v")
_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".opus"}


def extract_video_url(result: dict[str, Any]) -> str | None:
    """Muxed video URL when a model returns picture+audio and no separate track."""
    if not isinstance(result, dict):
        return None
    video = result.get("video") or result.get("video_url")
    if isinstance(video, list) and video:
        for item in video:
            u = _url_from_fileish(item)
            if u:
                return u
    u = _url_from_fileish(video)
    if u:
        return u
    for key in ("videos", "outputs", "files"):
        items = result.get(key)
        if isinstance(items, list) and items:
            for item in items:
                u2 = _url_from_fileish(item)
                if u2 and any(u2.lower().endswith(ext) for ext in _VIDEO_EXTS):
                    return u2
    url = result.get("url")
    if isinstance(url, str) and url.strip():
        lower = url.lower()
        if any(lower.endswith(ext) for ext in _VIDEO_EXTS):
            return url.strip()
    return None


def _extension_from_url(url: str, default: str = ".mp3") -> str:
    path = urlparse(url).path
    suffix = Path(path).suffix.lower()
    if suffix in _AUDIO_EXTS or suffix in set(_VIDEO_EXTS):
        return suffix
    return default


def _extract_audio_track(video_path: Path, dest: Path) -> bool:
    """Pull a WAV stem out of a muxed clip so Resolve can layer it on A1."""
    from app.video_prep import _find_ffmpeg

    exe = _find_ffmpeg()
    if not exe:
        try:
            import imageio_ffmpeg

            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if not exe:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                exe,
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-acodec",
                "pcm_s16le",
                str(dest),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and dest.is_file() and dest.stat().st_size > 0


def _run_audio(
    *,
    spec: AudioSpec,
    arguments: dict[str, Any],
    output_dir: str | Path,
    prompt_for_name: str,
    kind: str,
    est_cost: float,
    on_progress: ProgressCallback | None = None,
    song_name: str = "",
) -> AudioResult:
    def progress(msg: str) -> None:
        if on_progress:
            on_progress(msg)

    est = format_cost_label(est_cost, estimate=True)
    progress(f"{spec.label} · {est}")
    t0 = time.perf_counter()
    try:
        result = subscribe(spec.endpoint, arguments, on_progress=progress)
    except FalClientError as exc:
        render_s = time.perf_counter() - t0
        return AudioResult(
            ok=False,
            status=str(exc),
            metrics_line=format_render_metrics(render_s, None, cost_is_estimate=True),
            cost_label=est,
            render_seconds=render_s,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    except Exception as exc:
        render_s = time.perf_counter() - t0
        return AudioResult(
            ok=False,
            status=friendly_error(exc, context=spec.label),
            metrics_line=format_render_metrics(render_s, None, cost_is_estimate=True),
            cost_label=est,
            render_seconds=render_s,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )
    render_s = time.perf_counter() - t0
    exact = extract_cost_usd_from_response(result)
    cost_usd = exact if exact is not None else est_cost
    is_est = exact is None
    metrics = format_render_metrics(render_s, cost_usd, cost_is_estimate=is_est)
    cost_lbl = format_cost_label(cost_usd, estimate=is_est)
    out_url = extract_audio_url(result)
    video_url = None if out_url else extract_video_url(result)
    if not out_url and not video_url:
        return AudioResult(
            ok=False,
            status=f"{spec.label}: fal returned no audio.",
            metrics_line=metrics,
            cost_label=cost_lbl,
            render_seconds=render_s,
            model=spec.label,
            model_key=spec.key,
            endpoint=spec.endpoint,
            job_kind=kind,
        )

    stamp = timestamp_now()
    media_dir = job_media_dir(output_dir, stamp=stamp)
    stem = music_output_stem(
        song_name=song_name,
        stamp=stamp,
        fallback=make_output_stem(prompt_for_name, spec.key, stamp=stamp, kind=kind),
    )
    notes = [spec.notes] if spec.notes else []
    if out_url:
        dest = unique_path(media_dir, stem, _extension_from_url(out_url))
        try:
            download_url(out_url, dest, on_progress=progress)
        except FalClientError as exc:
            return AudioResult(
                ok=False,
                status=str(exc),
                metrics_line=metrics,
                cost_label=cost_lbl,
                render_seconds=render_s,
                model=spec.label,
                model_key=spec.key,
                endpoint=spec.endpoint,
                job_kind=kind,
            )
    else:
        video_dest = unique_path(media_dir, stem, _extension_from_url(video_url or "", ".mp4"))
        try:
            download_url(video_url or "", video_dest, on_progress=progress)
        except FalClientError as exc:
            return AudioResult(
                ok=False,
                status=str(exc),
                metrics_line=metrics,
                cost_label=cost_lbl,
                render_seconds=render_s,
                model=spec.label,
                model_key=spec.key,
                endpoint=spec.endpoint,
                job_kind=kind,
            )
        audio_dest = unique_path(media_dir, stem, ".wav")
        if _extract_audio_track(video_dest, audio_dest):
            dest = audio_dest
            notes.append("Extracted the audio track from the muxed video for Resolve.")
        else:
            dest = video_dest
            notes.append(
                "This model returned muxed video. ffmpeg was not available to extract a separate audio track."
            )
    resolved = str(dest.resolve())
    return AudioResult(
        ok=True,
        path=resolved,
        status=f"{spec.label} OK. Saved {Path(resolved).name}. {metrics}.",
        metrics_line=metrics,
        cost_label=cost_lbl,
        notes=notes,
        render_seconds=render_s,
        model=spec.label,
        model_key=spec.key,
        endpoint=spec.endpoint,
        job_kind=kind,
    )


def _music_image_url(spec: AudioSpec, extra: dict[str, Any]) -> str | None:
    """Lyria 3.5 can take one source still. Other music models ignore it."""
    if (spec.endpoint or "").rstrip("/").lower() != "google/lyria-3.5":
        return None
    direct = str(extra.get("image_url") or "").strip()
    if direct.startswith("http://") or direct.startswith("https://"):
        return direct
    path = str(extra.get("image_path") or direct or "").strip()
    if not path:
        return None
    file = Path(path)
    if not file.is_file():
        return None
    from app.fal.client import upload_file

    return upload_file(file)


def _optional_seed(raw: Any) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _source_video_url(extra: dict[str, Any]) -> str | AudioResult:
    direct = str(extra.get("video_url") or "").strip()
    if direct.startswith("http://") or direct.startswith("https://"):
        return direct
    path = str(
        extra.get("video_path") or extra.get("source_video") or direct or ""
    ).strip()
    if not path:
        return AudioResult(ok=False, status="Attach a source clip for Video SFX.")
    file = Path(path)
    if not file.is_file():
        return AudioResult(ok=False, status=f"Source clip not found: {path}")
    from app.fal.client import upload_file

    try:
        return upload_file(file)
    except FalClientError as exc:
        return AudioResult(ok=False, status=str(exc))
    except Exception as exc:
        return AudioResult(ok=False, status=friendly_error(exc, context="Video SFX upload"))


def _generate_video_sfx(
    *,
    spec: AudioSpec,
    prompt: str,
    duration_s: float | None,
    extra: dict[str, Any],
    output_dir: str | Path,
) -> AudioResult:
    uploaded = _source_video_url(extra)
    if isinstance(uploaded, AudioResult):
        return uploaded
    args = build_video_sfx_args(
        spec,
        uploaded,
        prompt=prompt,
        duration_s=duration_s if spec.supports_duration else None,
        seed=_optional_seed(extra.get("seed")),
        negative_prompt=str(extra.get("negative_prompt") or ""),
    )
    use_dur = duration_s if duration_s and duration_s > 0 else spec.duration_default_s
    est = estimate_audio_cost(spec, duration_s=use_dur)
    return _run_audio(
        spec=spec,
        arguments=args,
        output_dir=output_dir,
        prompt_for_name=prompt or spec.key,
        kind="video_sfx",
        est_cost=est,
    )


def generate_audio(
    *,
    modality: str,
    model_id: str,
    prompt: str,
    duration: str | None = None,
    extra: dict[str, Any] | None = None,
    output_dir: str | Path,
) -> AudioResult:
    retired = retired_local_music_message(model_id)
    if retired:
        return AudioResult(ok=False, status=retired)
    spec = resolve_audio_spec(model_id, modality)
    if spec is None:
        return AudioResult(ok=False, status=f"Unknown audio model: {model_id or '(none)'}.")
    text = (prompt or "").strip()
    extra = extra or {}
    dur = parse_duration_s(duration)
    if dur is None:
        dur = spec.duration_default_s
    kind = (
        spec.category
        if spec.category in ("music", "sfx", "voiceover", "video_sfx")
        else "audio"
    )

    if spec.category != "video_sfx" and not text:
        return AudioResult(ok=False, status="Enter a prompt.")

    if spec.category == "music":
        if len(text) < 3:
            return AudioResult(ok=False, status="Prompt is too short.")
        instrumental = extra.get("instrumental")
        if instrumental is None:
            instrumental = True
        use_dur = dur if spec.supports_duration else spec.fixed_duration_s
        seed_raw = extra.get("seed")
        seed = None
        if seed_raw is not None and str(seed_raw).strip() != "":
            try:
                seed = int(seed_raw)
            except (TypeError, ValueError):
                seed = None
        image_url = _music_image_url(spec, extra)
        args = build_music_args(
            spec,
            text,
            duration_s=use_dur if spec.supports_duration else None,
            instrumental=bool(instrumental),
            lyrics=str(extra.get("lyrics") or ""),
            seed=seed,
            image_url=image_url,
        )
        est = estimate_audio_cost(
            spec,
            duration_s=use_dur if spec.supports_duration else (spec.fixed_duration_s or 30.0),
        )
        return _run_audio(
            spec=spec,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=text,
            kind="music",
            est_cost=est,
            song_name=str(extra.get("song_name") or ""),
        )

    if spec.category == "sfx":
        seed = _optional_seed(extra.get("seed"))
        args = build_sfx_args(
            spec,
            text,
            duration_s=dur,
            seed=seed,
            negative_prompt=str(extra.get("negative_prompt") or ""),
        )
        est = estimate_audio_cost(spec, duration_s=dur)
        return _run_audio(
            spec=spec,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=text,
            kind="sfx",
            est_cost=est,
        )

    if spec.category == "video_sfx":
        return _generate_video_sfx(
            spec=spec,
            prompt=text,
            duration_s=dur,
            extra=extra,
            output_dir=output_dir,
        )

    if spec.category == "voiceover":
        if len(text) < 2:
            return AudioResult(ok=False, status="Script is too short.")
        voice = str(extra.get("voice") or spec.default_voice or "").strip() or None
        args = build_voiceover_args(spec, text, voice=voice)
        est = estimate_audio_cost(spec, text=text)
        return _run_audio(
            spec=spec,
            arguments=args,
            output_dir=output_dir,
            prompt_for_name=text[:80],
            kind="voiceover",
            est_cost=est,
        )

    return AudioResult(ok=False, status=f"{spec.label} is not wired in Phase 7.")


def estimate_audio_label(
    model_id: str,
    modality: str | None,
    *,
    duration: str | None = None,
    prompt: str | None = None,
) -> str:
    spec = resolve_audio_spec(model_id, modality)
    if spec is None:
        return ""
    from app.audio_registry import is_flat_per_track, is_per_char

    dur = parse_duration_s(duration)
    if is_flat_per_track(spec) or is_per_char(spec):
        return format_audio_cost(spec, duration_s=None, text=prompt)
    if dur is None:
        dur = spec.duration_default_s if spec.supports_duration else spec.fixed_duration_s
        if dur is None and spec.cost_per_second is not None:
            dur = spec.duration_default_s or 10.0
    return format_audio_cost(spec, duration_s=dur, text=prompt)
