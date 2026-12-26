"""
Save Fal results that are not a plain ``images`` list.

Live shapes (checked 13 Dec 2026, file objects with ``url``, not bare strings):

- ``google/nano-banana-3/svg-layering``: ``svg`` (image/svg+xml) and optional
  ``preview_image`` (PNG).
- ``google/nano-banana-3/layer-decomposition``: ``layers`` list of full-canvas
  PNGs. Index 0 is the inpainted background.
- ``ideogram/v4.6/layerize``: ``layers`` list whose image layers nest the file
  under ``image``. Index 0 is the background.
- ``google/nano-banana-3/dense-perception``: one ``image`` PNG plus ``task``
  (metric_depth, surface_normals, or instance_segmentation).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from app.naming import unique_path

THINKING_LEVELS = ("minimal", "medium", "high")
PERCEPTION_TASKS = ("metric_depth", "surface_normals", "instance_segmentation")
LAYER_MIN = 3
LAYER_MAX = 6

DownloadFn = Callable[[str, Path], None]


@dataclass(frozen=True)
class RemoteFile:
    url: str
    content_type: str = ""
    file_name: str = ""


@dataclass(frozen=True)
class PlannedFile:
    url: str
    role: str  # preview | svg | layer | perception
    ext: str
    suffix: str = ""
    label: str = ""


def clamp_thinking(value: Any, default: str = "medium") -> str:
    raw = str(value or "").strip().lower()
    if raw in THINKING_LEVELS:
        return raw
    fallback = str(default or "medium").strip().lower()
    return fallback if fallback in THINKING_LEVELS else "medium"


def clamp_perception_task(value: Any, default: str = "metric_depth") -> str:
    raw = str(value or "").strip().lower()
    if raw in PERCEPTION_TASKS:
        return raw
    fallback = str(default or "metric_depth").strip().lower()
    return fallback if fallback in PERCEPTION_TASKS else "metric_depth"


def clamp_num_layers(value: Any, default: int = 4) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        n = int(default)
    if n < LAYER_MIN:
        return LAYER_MIN
    if n > LAYER_MAX:
        return LAYER_MAX
    return n


def layer_descriptions(value: Any) -> list[str]:
    """Ordered layer notes. Blank lines are dropped. Fal wants 3–6 when set."""
    if isinstance(value, str):
        parts = [line.strip() for line in value.replace("\r\n", "\n").split("\n")]
    elif isinstance(value, list):
        parts = [str(item).strip() for item in value]
    else:
        return []
    return [part for part in parts if part]


def _as_file(node: Any) -> RemoteFile | None:
    if isinstance(node, str):
        text = node.strip()
        if text.startswith(("http://", "https://", "data:")):
            return RemoteFile(url=text)
        return None
    if isinstance(node, dict):
        url = node.get("url") or node.get("file_url")
        if isinstance(url, str) and url.strip():
            return RemoteFile(
                url=url.strip(),
                content_type=str(node.get("content_type") or ""),
                file_name=str(node.get("file_name") or ""),
            )
    return None


def _ext_for(remote: RemoteFile, fallback: str) -> str:
    content = (remote.content_type or "").split(";")[0].strip().lower()
    name = (remote.file_name or "").lower()
    path = remote.url.lower().split("?", 1)[0]
    if "svg" in content or name.endswith(".svg") or path.endswith(".svg"):
        return ".svg"
    if content == "image/png" or name.endswith(".png") or path.endswith(".png"):
        return ".png"
    if content in ("image/jpeg", "image/jpg") or name.endswith((".jpg", ".jpeg")) or path.endswith((".jpg", ".jpeg")):
        return ".jpg"
    if content == "image/webp" or name.endswith(".webp") or path.endswith(".webp"):
        return ".webp"
    return fallback if fallback.startswith(".") else f".{fallback}"


def _layer_file(item: Any) -> RemoteFile | None:
    """Nano Banana layers are file objects. Ideogram nests the file under image."""
    remote = _as_file(item)
    if remote is not None:
        return remote
    if isinstance(item, dict):
        return _as_file(item.get("image"))
    return None


def _is_file_list(node: Any) -> bool:
    return isinstance(node, list) and any(_layer_file(item) is not None for item in node)


def plan_output_files(result: Any) -> list[PlannedFile] | None:
    """
    Ordered files for the three special Nano Banana 3 shapes.

    ``None`` means this result is a normal image or video payload.
    """
    if not isinstance(result, dict):
        return None
    if "svg" in result or _as_file(result.get("svg")) is not None:
        planned: list[PlannedFile] = []
        preview = _as_file(result.get("preview_image"))
        if preview is not None:
            planned.append(
                PlannedFile(
                    url=preview.url,
                    role="preview",
                    ext=_ext_for(preview, ".png"),
                    label="Preview",
                )
            )
        svg = _as_file(result.get("svg"))
        if svg is not None:
            planned.append(
                PlannedFile(
                    url=svg.url,
                    role="svg",
                    ext=".svg",
                    label="SVG",
                )
            )
        return planned
    if _is_file_list(result.get("layers")):
        planned = []
        for index, item in enumerate(result.get("layers") or []):
            remote = _layer_file(item)
            if remote is None:
                continue
            if index == 0:
                suffix = "_L0_background"
                label = "L0 background"
            else:
                suffix = f"_L{index}"
                label = f"L{index}"
            planned.append(
                PlannedFile(
                    url=remote.url,
                    role="layer",
                    ext=_ext_for(remote, ".png"),
                    suffix=suffix,
                    label=label,
                )
            )
        return planned
    image = _as_file(result.get("image"))
    task = str(result.get("task") or "").strip().lower()
    if image is not None and task in PERCEPTION_TASKS and not result.get("images"):
        return [
            PlannedFile(
                url=image.url,
                role="perception",
                ext=_ext_for(image, ".png"),
                suffix=f"_{task}",
                label=task.replace("_", " "),
            )
        ]
    return None


def destination_for(directory: Path, stem: str, item: PlannedFile) -> Path:
    """Preview and SVG share a stem. Layers and perception maps add a suffix."""
    if item.role == "svg":
        return unique_path(directory, stem, ".svg")
    if item.role == "preview":
        return unique_path(directory, stem, item.ext or ".png")
    suffix = item.suffix or ""
    return unique_path(directory, f"{stem}{suffix}", item.ext or ".png")


def save_planned_files(
    planned: list[PlannedFile],
    directory: Path,
    stem: str,
    download: DownloadFn,
) -> tuple[list[str], list[str]]:
    saved: list[str] = []
    errors: list[str] = []
    for item in planned:
        dest = destination_for(directory, stem, item)
        try:
            download(item.url, dest)
            saved.append(str(dest.resolve()))
        except Exception as exc:
            errors.append(f"Could not save {item.label or item.role}: {exc}")
    return saved, errors


def preview_png_beside_svg(path: str | Path) -> Path | None:
    """Matching PNG preview saved next to an SVG (same name, .png)."""
    file_path = Path(path)
    if file_path.suffix.lower() != ".svg":
        return None
    preview = file_path.with_suffix(".png")
    if preview.is_file():
        return preview
    return None
