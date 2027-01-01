"""
fal.ai model registry — image edit, video-to-video edit, image-to-video.

UI labels are grouped for readability (Image · … / Video · …).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Sequence

TaskKind = Literal["image_edit", "video_edit", "image_to_video"]

# fal-ai/flux-pro/kontext (and similar Flux Kontext endpoints)
FLUX_KONTEXT_ASPECT_RATIOS: tuple[str, ...] = (
    "21:9",
    "16:9",
    "4:3",
    "3:2",
    "1:1",
    "2:3",
    "3:4",
    "9:16",
    "9:21",
)

# Values that must never be sent as aspect_ratio to strict enum APIs
_ASPECT_PLACEHOLDERS = frozenset(
    {
        "",
        "auto",
        "default",
        "none",
        "null",
        "—",
        "-",
        "n/a",
        "na",
        "auto (default)",
    }
)


# ---------------------------------------------------------------------------
# Aspect-ratio helpers (strict enum APIs e.g. Flux Kontext)
# ---------------------------------------------------------------------------


def _parse_ratio_token(token: str) -> float | None:
    """Parse '16:9' / '16/9' into float width/height; None if invalid."""
    t = (token or "").strip().lower().replace(" ", "")
    if not t:
        return None
    for sep in (":", "/", "x", "×"):
        if sep in t:
            a, _, b = t.partition(sep)
            try:
                w, h = float(a), float(b)
                if w > 0 and h > 0:
                    return w / h
            except (TypeError, ValueError):
                return None
    return None


def nearest_allowed_aspect_ratio(
    ratio: float,
    allowed: Sequence[str],
    *,
    fallback: str = "1:1",
) -> str:
    """Pick the allowed W:H whose numeric ratio is closest to ``ratio``."""
    if not allowed:
        return fallback
    scored: list[tuple[float, str]] = []
    for token in allowed:
        r = _parse_ratio_token(token)
        if r is None:
            continue
        scored.append((abs(r - ratio), token))
    if not scored:
        return fallback if fallback in allowed else str(allowed[0])
    scored.sort(key=lambda x: (x[0], x[1]))
    return scored[0][1]


def aspect_ratio_from_image(path: str | Path | None) -> float | None:
    """Return width/height of a local still, or None if unreadable."""
    if not path:
        return None
    try:
        p = Path(path)
        if not p.is_file():
            return None
        from PIL import Image

        with Image.open(p) as im:
            w, h = int(im.width), int(im.height)
        if w > 0 and h > 0:
            return w / h
    except Exception:
        return None
    return None


def aspect_hint_from_label(value: str | None) -> float | None:
    """
    Map UI resolution / aspect labels to a numeric ratio when possible.

    Examples: landscape_16_9 → 16/9, square_hd → 1.0, 4:3 → 4/3.
    """
    if value is None:
        return None
    raw = str(value).strip().lower().replace(" ", "").replace("-", "_")
    if not raw or raw in _ASPECT_PLACEHOLDERS:
        return None

    # Direct W:H / W/H (before alias table)
    direct = _parse_ratio_token(str(value).strip())
    if direct is not None:
        return direct

    aliases: dict[str, float] = {
        "square": 1.0,
        "square_hd": 1.0,
        "1_1": 1.0,
        "landscape_16_9": 16 / 9,
        "landscape16_9": 16 / 9,
        "16_9": 16 / 9,
        "portrait_16_9": 9 / 16,
        "portrait16_9": 9 / 16,
        "9_16": 9 / 16,
        "landscape_4_3": 4 / 3,
        "landscape4_3": 4 / 3,
        "4_3": 4 / 3,
        "portrait_4_3": 3 / 4,
        "portrait4_3": 3 / 4,
        "3_4": 3 / 4,
        "landscape_3_2": 3 / 2,
        "3_2": 3 / 2,
        "portrait_3_2": 2 / 3,
        "2_3": 2 / 3,
        "21_9": 21 / 9,
        "9_21": 9 / 21,
        "ultrawide": 21 / 9,
        "widescreen": 16 / 9,
        "portrait": 9 / 16,
        "landscape": 16 / 9,
    }
    if raw in aliases:
        return aliases[raw]
    # landscape_16_9 style already covered; try embedded W_H
    if "_" in raw:
        parts = raw.split("_")
        for i in range(len(parts) - 1):
            cand = f"{parts[i]}:{parts[i + 1]}"
            r = _parse_ratio_token(cand)
            if r is not None:
                return r
    return None


def resolve_enum_aspect_ratio(
    requested: str | None,
    *,
    allowed: Sequence[str],
    default: str = "1:1",
    source_image: str | Path | None = None,
    resolution_hint: str | None = None,
) -> tuple[str, str | None]:
    """
    Map UI / auto aspect into a strict API enum literal.

    Never returns placeholders like ``default`` or ``auto``.
    Preference order: exact allowed match → parse requested → resolution hint →
    source image → default (1:1 if allowed).
    """
    allowed_list = tuple(allowed) if allowed else FLUX_KONTEXT_ASPECT_RATIOS
    allowed_map = {a.lower(): a for a in allowed_list}
    fallback = default if default in allowed_list else (
        "1:1" if "1:1" in allowed_list else allowed_list[0]
    )

    raw = (str(requested).strip() if requested is not None else "") or ""
    raw_l = raw.lower()

    # Exact allowed literal
    if raw_l in allowed_map:
        return allowed_map[raw_l], None

    note: str | None = None
    ratio: float | None = None

    if raw and raw_l not in _ASPECT_PLACEHOLDERS:
        ratio = _parse_ratio_token(raw) or aspect_hint_from_label(raw)
        if ratio is not None:
            chosen = nearest_allowed_aspect_ratio(ratio, allowed_list, fallback=fallback)
            if chosen != raw:
                note = f"aspect_ratio {raw!r} → {chosen}."
            return chosen, note

    # Derive from resolution / image_size UI value
    ratio = aspect_hint_from_label(resolution_hint)
    if ratio is not None:
        chosen = nearest_allowed_aspect_ratio(ratio, allowed_list, fallback=fallback)
        note = f"aspect_ratio auto from resolution {resolution_hint!r} → {chosen}."
        return chosen, note

    # Derive from source still
    ratio = aspect_ratio_from_image(source_image)
    if ratio is not None:
        chosen = nearest_allowed_aspect_ratio(ratio, allowed_list, fallback=fallback)
        note = f"aspect_ratio auto from source still → {chosen}."
        return chosen, note

    # Last resort: never send "default"/"auto"
    if raw_l in _ASPECT_PLACEHOLDERS or not raw:
        note = f"aspect_ratio {raw or 'auto'!r} → {fallback} (safe default)."
    else:
        note = f"aspect_ratio {raw!r} unsupported; using {fallback}."
    return fallback, note


# ---------------------------------------------------------------------------
# Image edit models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ImageEditModelSpec:
    key: str
    label: str
    endpoint: str
    image_field: str = "image_urls"
    multi_image: bool = True
    # Max input stills (primary + optional refs). 1 = single-ref UI/path.
    max_ref_images: int = 1
    num_images_param: str = "num_images"
    max_num_images: int = 4
    aspect_ratio_param: str | None = "aspect_ratio"
    # When non-empty, aspect_ratio is a strict enum (never send auto/default)
    allowed_aspect_ratios: tuple[str, ...] = ()
    resolution_param: str | None = "resolution"
    # Some Flux models use image_size instead of resolution
    image_size_param: str | None = None
    allowed_resolutions: tuple[str, ...] = ("1K", "2K", "4K")
    max_resolution: str = "2K"
    default_resolution: str = "1K"
    default_aspect_ratio: str = "auto"
    output_format_param: str | None = "output_format"
    default_output_format: str = "png"
    cost_per_image: float | None = None  # base 1K estimate
    # resolution multipliers: 1K=1, 2K=1.5, 4K=2 (nano banana style)
    resolution_cost_mult: dict[str, float] = field(default_factory=dict)
    extra_defaults: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    hidden: bool = False
    # Optional mask_url / mask on the fal edit schema (single-ref unless noted).
    supports_mask: bool = False
    # Colored annotation boxes on the source still (Seedream-style).
    supports_region_boxes: bool = False

    def clamp_num_images(self, n: int | None) -> int:
        if n is None or n < 1:
            return 1
        return min(int(n), self.max_num_images)

    def clamp_ref_images(self, n: int | None) -> int:
        """How many input stills this model accepts (primary + optional refs)."""
        if not self.multi_image or self.image_field == "image_url":
            return 1
        cap = int(self.max_ref_images or 1)
        if cap < 1:
            return 1
        if n is None or n < 1:
            return 1
        return min(int(n), cap)

    def clamp_resolution(self, value: str | None) -> str | None:
        if not self.resolution_param and not self.image_size_param:
            return None
        if not value:
            return self.default_resolution
        original = str(value).strip()
        # Preserve exact casing for model-specific enums (e.g. Seedream auto_2K, square_hd)
        allowed_map = {a.lower(): a for a in self.allowed_resolutions}
        if original.lower() in allowed_map:
            res = allowed_map[original.lower()]
        else:
            raw = original.upper().replace(" ", "")
            aliases = {
                "0.5K": "0.5K",
                "512": "0.5K",
                "1K": "1K",
                "1024": "1K",
                "2K": "2K",
                "2048": "2K",
                "4K": "4K",
                "4096": "4K",
                "1080P": "1K",
                "720P": "1K",
                "AUTO": "auto",
                "AUTO_2K": "auto_2K",
                "AUTO_4K": "auto_4K",
                "SQUARE_HD": "square_hd",
                "SQUARE": "square",
                "PORTRAIT_4_3": "portrait_4_3",
                "PORTRAIT_16_9": "portrait_16_9",
                "LANDSCAPE_4_3": "landscape_4_3",
                "LANDSCAPE_16_9": "landscape_16_9",
            }
            mapped = aliases.get(raw)
            if mapped and mapped.lower() in allowed_map:
                res = allowed_map[mapped.lower()]
            elif mapped and mapped in self.allowed_resolutions:
                res = mapped
            else:
                res = self.default_resolution
        if res not in self.allowed_resolutions and res != "auto":
            # case-insensitive membership already handled; final fallback
            if res.lower() in allowed_map:
                res = allowed_map[res.lower()]
            else:
                res = self.default_resolution
        # Max resolution only applies to classic 1K/2K/4K ladders
        order = [r for r in self.allowed_resolutions if r in ("0.5K", "1K", "2K", "4K")]
        if self.max_resolution in order and res in order:
            if order.index(res) > order.index(self.max_resolution):
                res = self.max_resolution
        return res

    def estimate_cost(self, num_images: int = 1, resolution: str | None = None) -> float | None:
        """
        Total job estimate: per-image rate × selected count × resolution mult.

        Uses the **requested** batch count (not ``max_num_images``). Models that
        only accept 1 output per API call still sequential-batch in the app, so
        4 images must estimate as 4 × rate, not 1 × rate.
        """
        if self.cost_per_image is None and "flux-3/" not in (self.endpoint or ""):
            return None
        try:
            n = max(1, int(num_images or 1))
        except (TypeError, ValueError):
            n = 1
        if "blackforestlabs/flux-3/" in (self.endpoint or "") and (
            "edit-image" in self.endpoint or "text-to-image" in self.endpoint
        ):
            return flux3_image_unit_usd(resolution) * n
        if self.cost_per_image is None:
            return None
        mult = 1.0
        res = (resolution or self.default_resolution or "1K").upper()
        if self.resolution_cost_mult:
            mult = self.resolution_cost_mult.get(res, 1.0)
        return self.cost_per_image * n * mult


# ---------------------------------------------------------------------------
# Video models (v2v edit + i2v)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VideoModelSpec:
    key: str
    label: str
    endpoint: str
    task: TaskKind  # video_edit | image_to_video
    video_field: str = "video_url"
    image_field: str | None = "image_urls"  # v2v refs or i2v uses image_url
    i2v_image_field: str = "image_url"  # start frame for i2v
    multi_image: bool = True
    max_ref_images: int = 4
    # Omni / reference-to-video: optional motion + audio plates (MiniMax H3)
    max_ref_videos: int = 0
    max_ref_audios: int = 0
    max_total_refs: int = 0  # 0 = no combined cap; H3 uses 12
    # Field names for multi-ref endpoints (None → Seedance-style image_urls / video_urls)
    ref_image_field: str | None = None  # e.g. reference_image_urls
    ref_video_field: str | None = None  # e.g. reference_video_urls
    ref_audio_field: str | None = None  # e.g. reference_audio_urls
    # Prompt citation style for auto-inject: "at" → @Image1; "plain" → Image 1
    prompt_citation_style: str = "at"
    supports_end_frame: bool = False  # I2V optional last frame (end_image_url)
    # First→last dedicated endpoints (e.g. FLUX 3) require both start + end stills
    requires_end_frame: bool = False
    # Native stereo always on output (no generate_audio toggle) — MiniMax H3
    native_stereo_audio: bool = False
    keep_audio_param: str | None = "keep_audio"
    default_keep_audio: bool = True
    generate_audio_param: str | None = None
    default_generate_audio: bool = False
    aspect_ratio_param: str | None = None
    default_aspect_ratio: str | None = None
    # When non-empty, aspect_ratio is a strict enum (never send auto/default)
    allowed_aspect_ratios: tuple[str, ...] = ()
    duration_param: str | None = None
    default_duration: str | None = "5"
    allowed_durations: tuple[str, ...] = (
        "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15",
    )
    max_duration_seconds: float = 15.0
    min_duration_seconds: float = 3.0
    # Some APIs want integer duration (e.g. Grok Imagine); others want string enums.
    duration_as_int: bool = False
    # Optional output resolution (Grok edit-video / I2V, etc.)
    resolution_param: str | None = None
    allowed_resolutions: tuple[str, ...] = ()
    default_resolution: str | None = None
    cost_per_second: float | None = None
    cost_per_second_audio_on: float | None = None
    # e.g. {"480p": 0.06, "720p": 0.08}; keys lowercased at lookup
    cost_per_second_by_resolution: dict[str, float] = field(default_factory=dict)
    # Fixed add-on (e.g. $0.01 input image for Grok I2V)
    cost_fixed: float | None = None
    auto_image_refs_in_prompt: bool = True
    extra_defaults: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    # FLUX 3 draft workflow: cheaper /draft endpoint + draft-enhance with cache
    draft_endpoint: str | None = None
    enhance_endpoint: str | None = None  # e.g. blackforestlabs/flux-3/draft-enhance
    # Ballpark $/s for draft (no resolution param on draft endpoints)
    cost_per_second_draft: float | None = None
    hidden: bool = False
    # Kling 3.0 / O3: @ElementN tray + native multi_prompt
    supports_elements: bool = False
    max_elements: int = 0
    element_allows_video: bool = False
    supports_multi_prompt: bool = False
    max_multi_prompt: int = 0

    def nearest_duration(self, value: Any) -> str:
        """
        Clamp to allowed durations for UI / cost estimates.

        Works even when the API has no duration param (V2V edit follows source
        length — we still surface a matched duration for cost + user feedback).
        """
        fallback = self.default_duration or str(int(self.min_duration_seconds) or 5)
        if value is None or value == "":
            return str(fallback)
        raw = str(value).strip().lower().replace("s", "").replace("seconds", "").strip()
        # Seedance (and similar) accept literal "auto"
        if raw == "auto" and (
            "auto" in self.allowed_durations
            or any(str(a).lower() == "auto" for a in self.allowed_durations)
        ):
            return "auto"
        try:
            n = int(round(float(raw)))
        except (TypeError, ValueError):
            return str(fallback)
        n = max(int(self.min_duration_seconds), min(n, int(self.max_duration_seconds)))
        s = str(n)
        allowed = tuple(self.allowed_durations) or tuple(
            str(i)
            for i in range(int(self.min_duration_seconds), int(self.max_duration_seconds) + 1)
        )
        if s not in allowed:
            nums = sorted(int(x) for x in allowed)
            closest = min(nums, key=lambda a: abs(a - n))
            s = str(closest)
        return s

    def clamp_duration(self, value: Any) -> str | None:
        """API duration value, or None if this model does not accept a duration param."""
        if not self.duration_param:
            return None
        return self.nearest_duration(value)

    def clamp_resolution(self, value: str | None) -> str | None:
        """Normalize video resolution against allowed list, or None if unused."""
        if not self.resolution_param:
            return None
        allowed = tuple(self.allowed_resolutions) if self.allowed_resolutions else ()
        fallback = self.default_resolution or (allowed[0] if allowed else None)
        if not value or not str(value).strip():
            return fallback
        raw = str(value).strip()
        if raw.lower().startswith("matches"):
            return fallback
        if not allowed:
            return raw
        amap = {a.lower(): a for a in allowed}
        if raw.lower() in amap:
            return amap[raw.lower()]
        return fallback

    def estimate_cost(
        self,
        duration_seconds: float | None = None,
        *,
        generate_audio: bool = False,
        resolution: str | None = None,
        draft: bool = False,
    ) -> float | None:
        if "ltx-2.3-quality/outpaint" in (self.endpoint or ""):
            tok = self.nearest_duration(duration_seconds)
            try:
                secs = float(str(tok).replace("s", "").strip())
            except (TypeError, ValueError):
                secs = float(duration_seconds or 5)
            return ltx23_outpaint_cost_usd(
                secs, resolution or self.default_resolution
            )
        if draft and self.cost_per_second_draft is not None:
            tok = self.nearest_duration(duration_seconds)
            if tok == "auto":
                try:
                    secs = float(str(self.default_duration or 5).replace("s", "").strip())
                except (TypeError, ValueError):
                    secs = 5.0
            else:
                try:
                    secs = float(str(tok).replace("s", "").strip())
                except (TypeError, ValueError):
                    secs = float(duration_seconds or 5)
            return float(self.cost_per_second_draft) * float(secs)
        rate = self.cost_per_second
        if generate_audio and self.cost_per_second_audio_on is not None:
            rate = self.cost_per_second_audio_on
        if self.cost_per_second_by_resolution:
            res = (resolution or self.default_resolution or "").strip().lower()
            if not res or res in ("auto", "default") or res.startswith("matches"):
                # Prefer default_resolution; if still auto, pick 720p then first key
                res = (self.default_resolution or "").strip().lower()
                if not res or res in ("auto", "default"):
                    res = (
                        "720p"
                        if "720p" in self.cost_per_second_by_resolution
                        else next(iter(self.cost_per_second_by_resolution), "")
                    )
            amap = {str(k).lower(): float(v) for k, v in self.cost_per_second_by_resolution.items()}
            rate = amap.get(res, rate)
        if rate is None and self.cost_fixed is None:
            return None
        tok = self.nearest_duration(duration_seconds)
        if tok == "auto":
            try:
                secs = float(str(self.default_duration or 5).replace("s", "").strip())
            except (TypeError, ValueError):
                secs = 5.0
        else:
            try:
                secs = float(str(tok).replace("s", "").strip())
            except (TypeError, ValueError):
                secs = float(duration_seconds or 5)
        total = (rate or 0.0) * float(secs)
        if self.cost_fixed is not None:
            total += float(self.cost_fixed)
        return total


# Alibaba Wan 3.0 (fal) — T2V / I2V / R2V share duration, res, aspect, audio, $/s
WAN30_DURATIONS: tuple[str, ...] = ("auto",) + tuple(str(i) for i in range(2, 31))
WAN30_ASPECTS: tuple[str, ...] = (
    "adaptive",
    "16:9",
    "4:3",
    "1:1",
    "3:4",
    "9:16",
)
WAN30_RESOLUTIONS: tuple[str, ...] = ("480p", "720p", "1080p")
WAN30_COST_PER_S: dict[str, float] = {"480p": 0.05, "720p": 0.10, "1080p": 0.20}

# Meta Muse Image
MUSE_ASPECT_RATIOS: tuple[str, ...] = (
    "21:9", "16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16", "9:21",
)

# MiniMax H3 Max — promo $/s until 2026-09-01; catalog after is $0.05 / $0.08
H3MAX_ASPECTS: tuple[str, ...] = (
    "21:9", "16:9", "4:3", "1:1", "3:4", "9:16",
)
H3MAX_RESOLUTIONS: tuple[str, ...] = ("480P", "768P")
H3MAX_DURATIONS: tuple[str, ...] = tuple(str(i) for i in range(5, 16))
H3MAX_COST_PER_S: dict[str, float] = {"480p": 0.025, "768p": 0.04}
H3MAX_CATALOG_COST_PER_S: dict[str, float] = {"480p": 0.05, "768p": 0.08}
# H3 Max Turbo — promo until 2026-09-07; catalog after is $0.025 / $0.04
H3MAX_TURBO_COST_PER_S: dict[str, float] = {"480p": 0.00625, "768p": 0.01}
H3MAX_TURBO_CATALOG_COST_PER_S: dict[str, float] = {"480p": 0.025, "768p": 0.04}

# FLUX 3 Image (T2I + edit). Fal promo is 50% off through Oct 8 2026.
# 1K (1 MP) is $0.024 promo / $0.048 list. Other tiers follow BFL's per-image
# table (fal's floor "starting at $0.0205" is the 768sq / 512sq promo rate).
FLUX3_IMAGE_PROMO_UNTIL = "2026-10-08"
FLUX3_IMAGE_ASPECTS: tuple[str, ...] = (
    "auto",
    "21:9",
    "2:1",
    "16:9",
    "3:2",
    "7:5",
    "4:3",
    "5:4",
    "1:1",
    "4:5",
    "3:4",
    "5:7",
    "2:3",
    "9:16",
    "1:2",
)
FLUX3_IMAGE_RESOLUTIONS: tuple[str, ...] = ("512sq", "768sq", "1k", "2k", "4k")
FLUX3_IMAGE_PROMO_USD: dict[str, float] = {
    "512sq": 0.0205,
    "768sq": 0.0205,
    "1k": 0.024,
    "2k": 0.050,
    "4k": 0.3035,
}
FLUX3_IMAGE_LIST_USD: dict[str, float] = {
    "512sq": 0.041,
    "768sq": 0.041,
    "1k": 0.048,
    "2k": 0.100,
    "4k": 0.607,
}

# LTX 2.3 Quality outpaint: $0.0024075 per megapixel of width × height × frames.
LTX23_OUTPAINT_USD_PER_MP = 0.0024075
LTX23_OUTPAINT_CANVAS: dict[str, tuple[int, int]] = {
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
}
LTX23_OUTPAINT_ASPECTS: tuple[str, ...] = (
    "21:9",
    "16:9",
    "4:3",
    "1:1",
    "3:4",
    "9:16",
    "9:21",
)
H3_EXTEND_ASPECTS: tuple[str, ...] = (
    "auto",
    "21:9",
    "16:9",
    "4:3",
    "1:1",
    "3:4",
    "9:16",
)
H3_EXTEND_RESOLUTIONS: tuple[str, ...] = ("480P", "768P", "1080P", "2K")
H3_EXTEND_COST_PER_S: dict[str, float] = {
    "480p": 0.05,
    "768p": 0.08,
    "1080p": 0.16,
    "2k": 0.32,
}
H3_EXTEND_TURBO_COST_PER_S: dict[str, float] = {
    "480p": 0.025,
    "768p": 0.04,
    "1080p": 0.08,
    "2k": 0.16,
}
H3_RECAST_COST_PER_S: dict[str, float] = {"768p": 0.30, "1080p": 0.45}
GROK_LITE_COST_PER_S: dict[str, float] = {
    "480p": 0.02,
    "720p": 0.03,
    "1080p": 0.14,
}


def flux3_image_on_promo(today: Any | None = None) -> bool:
    """True through Oct 8 2026 (inclusive). Promo 1K rate is $0.024, then $0.048."""
    from datetime import date, datetime

    if today is None:
        day = date.today()
    elif isinstance(today, datetime):
        day = today.date()
    elif isinstance(today, date):
        day = today
    else:
        day = date.fromisoformat(str(today)[:10])
    return day <= date.fromisoformat(FLUX3_IMAGE_PROMO_UNTIL)


def flux3_image_unit_usd(resolution: str | None = None, *, today: Any | None = None) -> float:
    """Per-image FLUX 3 price for a resolution tier (promo until Oct 8 2026)."""
    table = FLUX3_IMAGE_PROMO_USD if flux3_image_on_promo(today) else FLUX3_IMAGE_LIST_USD
    raw = (resolution or "1k").strip().lower().replace(" ", "")
    aliases = {
        "512": "512sq",
        "512sq": "512sq",
        "0.5k": "512sq",
        "768": "768sq",
        "768sq": "768sq",
        "1k": "1k",
        "1mp": "1k",
        "2k": "2k",
        "4k": "4k",
    }
    key = aliases.get(raw, raw)
    return float(table.get(key, table["1k"]))


def ltx23_outpaint_cost_usd(
    duration_seconds: float | None = None,
    resolution: str | None = None,
    *,
    fps: float = 24.0,
) -> float:
    """
    LTX 2.3 Quality outpaint: $/MP of generated video (width × height × frames).

    Frames = duration × fps, clamped to the API range 9–481. Canvas is the
    16:9 tier for the selected output_resolution (480p / 720p / 1080p).
    """
    res = (resolution or "720p").strip().lower()
    w, h = LTX23_OUTPAINT_CANVAS.get(res, LTX23_OUTPAINT_CANVAS["720p"])
    try:
        secs = float(duration_seconds if duration_seconds is not None else 5.0)
    except (TypeError, ValueError):
        secs = 5.0
    secs = max(0.0, secs)
    frames = int(round(secs * float(fps or 24.0)))
    frames = max(9, min(481, frames))
    megapixels = (w * h * frames) / 1_000_000.0
    return megapixels * LTX23_OUTPAINT_USD_PER_MP


def ltx23_extend_num_frames(
    new_seconds: float | None = None,
    *,
    fps: float = 24.0,
    context_frames: int = 25,
) -> int:
    """Frames fal bills for an LTX extend: new seconds plus the context overlap, on the 8k+1 grid."""
    try:
        secs = float(new_seconds if new_seconds is not None else 5.0)
    except (TypeError, ValueError):
        secs = 5.0
    secs = max(0.5, secs)
    raw = int(round(secs * float(fps or 24.0) + int(context_frames)))
    step = max(1, (raw - 1) // 8)
    frames = 8 * step + 1
    return max(9, min(481, frames))


def ltx23_extend_cost_usd(
    new_seconds: float | None = None,
    resolution: str | None = None,
) -> float:
    """
    LTX 2.3 extend: $0.0024075 per megapixel of the extension, rounded up
    to a whole megapixel. The source clip is not billed. ``auto`` uses 720p.
    """
    import math

    res = (resolution or "720p").strip().lower()
    if res in ("", "auto", "default"):
        res = "720p"
    w, h = LTX23_OUTPAINT_CANVAS.get(res, LTX23_OUTPAINT_CANVAS["720p"])
    frames = ltx23_extend_num_frames(new_seconds)
    megapixels = (w * h * frames) / 1_000_000.0
    billed = max(1, math.ceil(megapixels - 1e-9))
    return billed * LTX23_OUTPAINT_USD_PER_MP

# Google Gemini Omni Flash v1.1
GEMINI_OMNI_ASPECTS: tuple[str, ...] = ("16:9", "9:16")
GEMINI_OMNI_RESOLUTIONS: tuple[str, ...] = ("360p", "720p", "1080p", "4k")
GEMINI_OMNI_DURATIONS: tuple[str, ...] = tuple(str(i) for i in range(3, 11))
GEMINI_OMNI_COST_PER_S: dict[str, float] = {
    "360p": 0.03,
    "720p": 0.10,
    "1080p": 0.15,
    "4k": 0.30,
}

# Luma Ray 3.2 T2V — $0.50/$1/$2 for 5s at 540/720/1080; 10s doubles
RAY32_ASPECTS: tuple[str, ...] = ("3:4", "4:3", "1:1", "9:16", "16:9", "21:9")
RAY32_RESOLUTIONS: tuple[str, ...] = ("540p", "720p", "1080p")
RAY32_COST_PER_S: dict[str, float] = {"540p": 0.10, "720p": 0.20, "1080p": 0.40}


def is_wan30_endpoint(endpoint: str | None) -> bool:
    ep = (endpoint or "").lower().replace("_", "-")
    return "wan-3.0" in ep or "alibaba/wan-3.0" in ep


def apply_wan30_payload(
    args: dict[str, Any],
    *,
    endpoint: str | None = None,
) -> dict[str, Any]:
    """Map UI fields onto Wan 3.0: audio (not generate_audio); omit duration for auto."""
    if not is_wan30_endpoint(endpoint):
        return args
    out = dict(args)
    if "generate_audio" in out:
        out["audio"] = bool(out.pop("generate_audio"))
    dur = out.get("duration")
    if dur is None or str(dur).strip().lower() in ("auto", "smart", "-1", ""):
        out.pop("duration", None)
    out.pop("negative_prompt", None)
    return out


def _inject_fibo15_image_tags(instruction: str, n_images: int) -> str:
    """Ensure Fibo Edit 1.5 instructions cite <image_1>… for attached stills."""
    text = (instruction or "").strip()
    n = max(0, int(n_images or 0))
    if n < 1:
        return text
    low = text.lower()
    missing = [f"<image_{i}>" for i in range(1, n + 1) if f"<image_{i}>" not in low]
    if not missing:
        return text
    if n == 1:
        suffix = "<image_1> is the source image to edit."
    else:
        refs = ", ".join(f"<image_{i}>" for i in range(2, n + 1))
        suffix = (
            f"<image_1> is the source to edit; {refs} "
            f"{'is a reference image' if n == 2 else 'are reference images'}."
        )
    if text:
        return text.rstrip(".") + ". " + suffix
    return suffix


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

IMAGE_EDIT_MODELS: dict[str, ImageEditModelSpec] = {
    # Primary Studio image-edit options (real-estate friendly)
    "flux 2 pro": ImageEditModelSpec(
        key="flux 2 pro",
        label="Image · Flux 2 Pro (edit)",
        endpoint="fal-ai/flux-2-pro/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=9,
        max_num_images=1,
        resolution_param=None,
        image_size_param="image_size",
        default_resolution="auto",
        allowed_resolutions=("auto",),
        aspect_ratio_param=None,
        default_output_format="jpeg",
        cost_per_image=0.03,
        notes=(
            "Default. FLUX.2 Pro multi-ref edit (~$0.03 first MP). Strong for staging. "
            "Up to 9 refs (fal product page). image_size auto only — 2K is not a Flux-edit field."
        ),
    ),
    "flux 2 max": ImageEditModelSpec(
        key="flux 2 max",
        label="Image · Flux 2 Max (edit)",
        endpoint="fal-ai/flux-2-max/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=8,
        max_num_images=1,
        resolution_param=None,
        image_size_param="image_size",
        default_resolution="auto",
        allowed_resolutions=("auto",),
        aspect_ratio_param=None,
        default_output_format="jpeg",
        cost_per_image=0.07,
        notes=(
            "FLUX.2 Max edit — highest quality Flux edit. "
            "Est. $0.07 first processed MP, +$0.03 each additional MP (input counted). "
            "Up to 8 refs (fal product page). image_size auto only — 2K is not a Flux-edit field."
        ),
    ),
    "flux 3 edit": ImageEditModelSpec(
        key="flux 3 edit",
        label="Image · FLUX 3 Edit",
        endpoint="blackforestlabs/flux-3/edit-image",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=10,
        max_num_images=1,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=FLUX3_IMAGE_ASPECTS,
        default_aspect_ratio="auto",
        resolution_param="resolution",
        image_size_param=None,
        allowed_resolutions=FLUX3_IMAGE_RESOLUTIONS,
        default_resolution="1k",
        max_resolution="4k",
        default_output_format="jpeg",
        cost_per_image=0.024,
        extra_defaults={
            "safety_tolerance": 2,
            "output_format": "jpeg",
            "enable_prompt_expansion": False,
        },
        notes=(
            "Best for multi-ref edits (up to 10 images) with native 2K/4K. "
            "Promo $0.024 per 1K (1 MP) until Oct 8 2026, then $0.048; "
            "price scales with resolution (512sq/768sq/1k/2k/4k)."
        ),
    ),
    "gpt image 2.5 flare": ImageEditModelSpec(
        key="gpt image 2.5 flare",
        label="Image · GPT Image 2.5 Flare (quality / speed)",
        endpoint="openai/gpt-image-2.5/flare/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=16,
        max_num_images=4,
        aspect_ratio_param=None,
        allowed_aspect_ratios=(
            "auto",
            "landscape_16_9",
            "landscape_4_3",
            "square_hd",
            "square",
            "portrait_4_3",
            "portrait_16_9",
        ),
        default_aspect_ratio="auto",
        resolution_param=None,
        image_size_param="image_size",
        allowed_resolutions=("auto", "low", "medium", "high", "xhigh", "max"),
        default_resolution="high",
        max_resolution="",
        default_output_format="png",
        cost_per_image=0.24,
        resolution_cost_mult={
            "AUTO": 1.0,
            "HIGH": 1.0,
            "MEDIUM": 0.25,
            "LOW": 0.03,
            "XHIGH": 1.8,
            "MAX": 2.6,
        },
        extra_defaults={"quality": "high", "background": "auto"},
        supports_mask=True,
        notes=(
            "OpenAI GPT Image 2.5 Flare edit on fal. Up to 16 image_urls. "
            "quality auto/low/medium/high/xhigh/max. background auto/transparent/opaque. "
            "Token-billed; est. ~$0.24 @ high."
        ),
    ),
    "gpt image 2.5 sunburst": ImageEditModelSpec(
        key="gpt image 2.5 sunburst",
        label="Image · GPT Image 2.5 Sunburst (precision / multi-round edit)",
        endpoint="openai/gpt-image-2.5/sunburst/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=16,
        max_num_images=4,
        aspect_ratio_param=None,
        allowed_aspect_ratios=(
            "auto",
            "landscape_16_9",
            "landscape_4_3",
            "square_hd",
            "square",
            "portrait_4_3",
            "portrait_16_9",
        ),
        default_aspect_ratio="auto",
        resolution_param=None,
        image_size_param="image_size",
        allowed_resolutions=("auto", "low", "medium", "high", "xhigh", "max"),
        default_resolution="high",
        max_resolution="",
        default_output_format="png",
        cost_per_image=0.24,
        resolution_cost_mult={
            "AUTO": 1.0,
            "HIGH": 1.0,
            "MEDIUM": 0.25,
            "LOW": 0.03,
            "XHIGH": 1.8,
            "MAX": 2.6,
        },
        extra_defaults={"quality": "high", "background": "auto"},
        supports_mask=True,
        notes=(
            "OpenAI GPT Image 2.5 Sunburst edit on fal. Precision / multi-round. "
            "Up to 16 image_urls. Same token price as Flare. "
            "background auto/transparent/opaque."
        ),
    ),
    "gpt image 2": ImageEditModelSpec(
        key="gpt image 2",
        label="Image · GPT Image 2 (edit)",
        endpoint="openai/gpt-image-2/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=16,
        max_num_images=4,
        aspect_ratio_param=None,
        allowed_aspect_ratios=(
            "auto",
            "landscape_16_9",
            "landscape_4_3",
            "square_hd",
            "square",
            "portrait_4_3",
            "portrait_16_9",
        ),
        default_aspect_ratio="auto",
        resolution_param=None,
        image_size_param="image_size",
        allowed_resolutions=("auto", "low", "medium", "high"),
        default_resolution="high",
        max_resolution="",
        default_output_format="png",
        cost_per_image=0.18,
        resolution_cost_mult={"AUTO": 1.0, "HIGH": 1.0, "MEDIUM": 0.7, "LOW": 0.4},
        extra_defaults={"quality": "high", "background": "auto"},
        supports_mask=True,
        notes=(
            "OpenAI GPT Image 2 edit on fal. Up to 16 refs. image_size auto infers "
            "from input; quality auto/low/medium/high (default high). Token-billed."
        ),
    ),
    "mai image 2.7": ImageEditModelSpec(
        key="mai image 2.7",
        label="Image · MAI-Image-2.7 (edit)",
        endpoint="microsoft/mai-image-2.7/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=5,
        max_num_images=1,
        resolution_param="resolution",
        image_size_param=None,
        default_resolution="1K",
        allowed_resolutions=("1K", "2K"),
        aspect_ratio_param=None,
        default_output_format="png",
        cost_per_image=0.05,
        notes=(
            "Microsoft MAI-Image-2.7 edit. Up to 5 stills. "
            "Token-billed: about $0.043 for 1024 image-in + 1024 image-out tokens, plus text. "
            "Replaces MAI-Image-2.5 and 2.5 Pro, which no longer have a live fal API."
        ),
    ),
    "nano banana pro": ImageEditModelSpec(
        key="nano banana pro",
        label="Image · Nano Banana Pro (edit)",
        endpoint="fal-ai/nano-banana-pro/edit",
        multi_image=True,
        max_ref_images=14,
        max_num_images=4,
        max_resolution="2K",
        allowed_resolutions=("1K", "2K", "4K"),
        cost_per_image=0.15,
        resolution_cost_mult={"1K": 1.0, "2K": 1.0, "4K": 2.0},
        notes="Google Gemini image edit on fal — excellent prompt adherence. Up to 14 refs (fal product page).",
    ),
    "nano banana 2": ImageEditModelSpec(
        key="nano banana 2",
        label="Image · Nano Banana 2 (edit)",
        endpoint="fal-ai/nano-banana-2/edit",
        multi_image=True,
        max_ref_images=4,
        max_num_images=4,
        max_resolution="2K",
        allowed_resolutions=("0.5K", "1K", "2K", "4K"),
        default_resolution="1K",
        cost_per_image=0.08,
        resolution_cost_mult={"0.5K": 0.75, "1K": 1.0, "2K": 1.5, "4K": 2.0},
        notes="Faster Nano Banana 2 edit — good cost/quality balance. Up to 4 refs.",
    ),
    "seedream 5 pro": ImageEditModelSpec(
        key="seedream 5 pro",
        label="Image · Seedream 5 Pro (edit)",
        # Seedream 5.0 Pro on fal — region-precise / annotation-box friendly
        endpoint="bytedance/seedream/v5/pro/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=10,
        max_num_images=10,
        resolution_param=None,
        image_size_param="image_size",
        default_resolution="auto_2K",
        allowed_resolutions=("auto_2K", "auto_4K", "square_hd", "landscape_16_9", "portrait_16_9"),
        aspect_ratio_param=None,
        output_format_param=None,  # Seedream schema has no output_format
        cost_per_image=0.0675,
        notes=(
            "ByteDance Seedream 5.0 Pro edit — grounded region-precise edits "
            "(colored-box / annotation workflows). Multi-ref up to 10. "
            "Est. ~$0.0675/image @≤1536."
        ),
        extra_defaults={"num_images": 1, "enable_safety_checker": True},
        supports_region_boxes=True,
    ),
    # Extra practical options (still curated)
    "flux 2 flex": ImageEditModelSpec(
        key="flux 2 flex",
        label="Image · Flux 2 Flex (edit)",
        endpoint="fal-ai/flux-2-flex/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=10,
        max_num_images=1,
        resolution_param=None,
        image_size_param="image_size",
        default_resolution="auto",
        allowed_resolutions=("auto",),
        aspect_ratio_param=None,
        default_output_format="jpeg",
        cost_per_image=0.04,
        notes=(
            "FLUX.2 Flex multi-ref edit — flexible style control. "
            "Up to 10 refs (fal product page). image_size auto only — 2K is not a Flux-edit field."
        ),
    ),
    "flux kontext pro": ImageEditModelSpec(
        key="flux kontext pro",
        label="Image · Flux Kontext Pro",
        endpoint="fal-ai/flux-pro/kontext",
        image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        max_num_images=1,
        resolution_param=None,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=FLUX_KONTEXT_ASPECT_RATIOS,
        # UI may show "auto"; build_edit_arguments maps to nearest enum (never "default")
        default_aspect_ratio="auto",
        cost_per_image=0.04,
        notes="FLUX Kontext Pro single-image edit. aspect_ratio is a strict enum.",
    ),
    # Grok Imagine (xAI on fal) — comparison testing
    "grok imagine edit": ImageEditModelSpec(
        key="grok imagine edit",
        label="Image · Grok Imagine Edit",
        endpoint="xai/grok-imagine-image/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=3,
        max_num_images=3,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "2:1",
            "20:9",
            "19.5:9",
            "16:9",
            "4:3",
            "3:2",
            "1:1",
            "2:3",
            "3:4",
            "9:16",
            "9:19.5",
            "9:20",
            "1:2",
        ),
        default_aspect_ratio="auto",
        resolution_param="resolution",
        allowed_resolutions=("1k", "2k"),
        default_resolution="1k",
        max_resolution="2k",
        default_output_format="jpeg",
        cost_per_image=0.022,
        resolution_cost_mult={"1K": 1.0, "2K": 1.0},
        notes=(
            "xAI Grok Imagine image edit (~$0.022/image: $0.02 out + $0.002 in). "
            "Up to 3 source images. Strength is optional if the API accepts it."
        ),
        hidden=True,
    ),
    "grok imagine quality edit": ImageEditModelSpec(
        key="grok imagine quality edit",
        label="Image · Grok Imagine Quality Edit",
        endpoint="xai/grok-imagine-image/quality/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=3,
        max_num_images=3,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "2:1",
            "20:9",
            "19.5:9",
            "16:9",
            "4:3",
            "3:2",
            "1:1",
            "2:3",
            "3:4",
            "9:16",
            "9:19.5",
            "9:20",
            "1:2",
        ),
        default_aspect_ratio="auto",
        resolution_param="resolution",
        allowed_resolutions=("1k", "2k"),
        default_resolution="1k",
        max_resolution="2k",
        default_output_format="jpeg",
        # ~$0.05 out + $0.01 in @1k; ~$0.07 out + $0.01 in @2k (one input image)
        cost_per_image=0.06,
        resolution_cost_mult={"1K": 1.0, "2K": 1.333},
        notes=(
            "xAI Grok Imagine Quality / Pro edit — stronger detail & text. "
            "Est. ~$0.06/image @1k, ~$0.08 @2k (includes one input). Up to 3 refs."
        ),
        hidden=True,
    ),
    "grok imagine 2.0 edit": ImageEditModelSpec(
        key="grok imagine 2.0 edit",
        label="Image · Grok Imagine 2.0 Edit",
        endpoint="xai/grok-imagine-image/v2.0/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=3,
        max_num_images=3,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "2:1",
            "20:9",
            "19.5:9",
            "16:9",
            "4:3",
            "3:2",
            "1:1",
            "2:3",
            "3:4",
            "9:16",
            "9:19.5",
            "9:20",
            "1:2",
        ),
        default_aspect_ratio="auto",
        resolution_param="resolution",
        allowed_resolutions=("1k", "2k"),
        default_resolution="1k",
        max_resolution="2k",
        default_output_format="jpeg",
        cost_per_image=0.07,
        resolution_cost_mult={"1K": 1.0, "2K": 1.14, "1k": 1.0, "2k": 1.14},
        extra_defaults={"quality": "medium"},
        notes=(
            "xAI Grok Imagine Image 2.0 edit. Quality low/medium · 1k/2k. "
            "Est. $0.04–0.08 + $0.01 per input. Up to 3 refs."
        ),
    ),
    # Kept for history / aliases only (not in primary dropdown)
    "nano banana": ImageEditModelSpec(
        key="nano banana",
        label="Image · Nano Banana (edit)",
        endpoint="fal-ai/nano-banana/edit",
        multi_image=True,
        max_ref_images=4,
        max_num_images=4,
        max_resolution="1K",
        allowed_resolutions=("1K",),
        cost_per_image=0.039,
        notes="Original Nano Banana edit (legacy). Up to 4 refs.",
        hidden=True,
    ),
    "qwen image 3": ImageEditModelSpec(
        key="qwen image 3",
        label="Image · Qwen Image 3 (edit)",
        endpoint="alibaba/qwen-image-3/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=3,
        max_num_images=4,
        resolution_param=None,
        image_size_param="image_size",
        allowed_resolutions=("1K", "2K"),
        default_resolution="1K",
        max_resolution="2K",
        aspect_ratio_param=None,
        default_output_format="png",
        cost_per_image=0.04,
        resolution_cost_mult={"1K": 1.0, "2K": 1.875, "1k": 1.0, "2k": 1.875},
        extra_defaults={
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
        notes=(
            "Qwen Image 3 edit — 1–3 refs. Faces, type, signage. "
            "Est. $0.04 @1K · $0.075 @2K."
        ),
    ),
    "qwen image 3.5": ImageEditModelSpec(
        key="qwen image 3.5",
        label="Image · Qwen Image 3.5 (edit)",
        endpoint="alibaba/qwen-image-3.5/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=10,
        max_num_images=6,
        resolution_param=None,
        image_size_param="image_size",
        allowed_resolutions=("1K", "2K"),
        default_resolution="1K",
        max_resolution="2K",
        aspect_ratio_param=None,
        default_output_format="png",
        cost_per_image=0.02,
        resolution_cost_mult={"1K": 1.0, "2K": 1.6, "1k": 1.0, "2k": 1.6},
        extra_defaults={
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
        notes=(
            "Qwen Image 3.5 edit — 1–10 refs. Faces, type, signage. "
            "Est. $0.008 per input plus $0.012 @1K · $0.024 @2K."
        ),
    ),
    "fibo edit 1.5": ImageEditModelSpec(
        key="fibo edit 1.5",
        label="Image · Fibo Edit 1.5",
        endpoint="bria/fibo-edit-1.5/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=4,
        max_num_images=1,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "Match source",
            "1:1",
            "16:9",
            "9:16",
            "4:3",
            "3:4",
            "3:2",
            "2:3",
            "4:5",
            "5:4",
        ),
        default_aspect_ratio="Match source",
        resolution_param=None,
        image_size_param=None,
        allowed_resolutions=(),
        output_format_param=None,
        default_output_format="png",
        cost_per_image=0.04,
        extra_defaults={},
        supports_mask=True,
        notes=(
            "Bria Fibo Edit 1.5 — multi-ref I2I/R2I (1–4 images). "
            "Image 1 is the source to edit; 2–4 are optional refs "
            "(furniture, costume, object, style). Cite <image_1> <image_2> in the "
            "instruction. Optional mask on single-image edits. ~$0.04/image. "
            "Licensed data, commercial OK. Strong for staging / furniture pop-in. "
            "Flux 2 Pro and Nano Banana Pro remain available."
        ),
    ),
    "fibo edit": ImageEditModelSpec(
        key="fibo edit",
        label="Image · Fibo Edit (v1)",
        endpoint="bria/fibo-edit/edit",
        image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        max_num_images=1,
        aspect_ratio_param=None,
        resolution_param=None,
        image_size_param=None,
        allowed_resolutions=(),
        output_format_param=None,
        default_output_format="png",
        cost_per_image=0.04,
        extra_defaults={"steps_num": 30},
        supports_mask=True,
        notes=(
            "Bria Fibo Edit v1 — single-image local edits, optional mask. "
            "~$0.04/image. Prefer Fibo Edit 1.5 for multi-ref. "
            "Licensed training data, commercial OK."
        ),
        hidden=True,
    ),
    "muse image edit": ImageEditModelSpec(
        key="muse image edit",
        label="Image · Muse Image Edit",
        endpoint="meta/muse-image/edit",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=10,
        max_num_images=10,
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=("Match source",) + MUSE_ASPECT_RATIOS,
        default_aspect_ratio="Match source",
        resolution_param=None,
        image_size_param=None,
        allowed_resolutions=(),
        output_format_param="output_format",
        default_output_format="jpeg",
        cost_per_image=0.01,
        extra_defaults={"output_format": "jpeg", "num_images": 1},
        supports_mask=False,
        notes=(
            "Meta Muse Image edit — precise “change only what I asked.” "
            "1–10 stills (I2I / R2I). No mask_url on this schema. ~$0.01/image. "
            "Character Sheet compose can attach all angle stills (max 10). "
            "Strength: instruction + typography."
        ),
    ),
}

VIDEO_MODELS: dict[str, VideoModelSpec] = {
    "ray 3.2 v2v": VideoModelSpec(
        key="ray 3.2 v2v",
        label="Ray 3.2 V2V",
        endpoint="luma/agent/ray/v3.2/video-to-video",
        task="video_edit",
        video_field="video_url",
        image_field=None,
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        auto_image_refs_in_prompt=False,
        duration_param="duration",
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=10.0,
        allowed_durations=("5", "10"),
        resolution_param="resolution",
        allowed_resolutions=("540p", "720p", "1080p"),
        default_resolution="540p",
        cost_per_second=0.144,
        cost_per_second_by_resolution={"540p": 0.144, "720p": 0.216, "1080p": 0.432},
        notes=(
            "Luma Ray 3.2 video-to-video. Duration 5s or 10s only. "
            "Source video, optional start image or indexed keyframes. "
            "540p/720p/1080p. Est. $0.72 / $1.08 / $2.16 for 5s; 10s doubles. "
            "Not the Frame Editor. Frame Editor uses LTX Shot Edit, Happy Wan, or Kling 4.0."
        ),
    ),
    # --- Video-to-video edit (camera-lock / motion-preserving) ---
    "kling o3 standard edit": VideoModelSpec(
        key="kling o3 standard edit",
        label="Video · Kling O3 Standard – V2V Edit",
        endpoint="fal-ai/kling-video/o3/standard/video-to-video/edit",
        task="video_edit",
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        # API follows source clip length (3–15s); no duration field on request.
        duration_param=None,
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        cost_per_second=0.126,
        supports_elements=True,
        max_elements=4,
        element_allows_video=False,
        notes=(
            "Default. Kling O3 Standard V2V edit — motion-preserving; length matches source (3–15s). "
            "Elements (@ElementN) + optional @ImageN refs (max 4 combined)."
        ),
    ),
    "kling o3 pro edit": VideoModelSpec(
        key="kling o3 pro edit",
        label="Video · Kling O3 Pro – V2V Edit",
        endpoint="fal-ai/kling-video/o3/pro/video-to-video/edit",
        task="video_edit",
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        duration_param=None,
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        cost_per_second=0.168,
        supports_elements=True,
        max_elements=4,
        element_allows_video=False,
        notes=(
            "Kling O3 Pro V2V edit — higher quality; length matches source (3–15s). "
            "Elements (@ElementN) + optional @ImageN refs (max 4 combined)."
        ),
    ),
    "kling o3 4k edit": VideoModelSpec(
        key="kling o3 4k edit",
        label="Video · Kling O3 4K Edit",
        endpoint="fal-ai/kling-video/o3/4k/video-to-video/edit",
        task="video_edit",
        video_field="video_url",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=4,
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        duration_param=None,
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        cost_per_second=0.42,
        supports_elements=True,
        max_elements=4,
        element_allows_video=False,
        notes=(
            "Kling O3 4K V2V edit — native 4K NL edit of a source clip (@Video1). "
            "Optional @ImageN / @ElementN (max 4 combined). "
            "Source: mp4/mov, 3–15s, 720–3840px, max 200MB. Length follows source. "
            "Est. $0.42/s (audio on or off)."
        ),
    ),
    "kling o3 4k reference": VideoModelSpec(
        key="kling o3 4k reference",
        label="Video · Kling O3 4K Reference",
        endpoint="fal-ai/kling-video/o3/4k/video-to-video/reference",
        task="video_edit",
        video_field="video_url",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=4,
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=("auto", "16:9", "9:16", "1:1"),
        default_aspect_ratio="auto",
        cost_per_second=0.42,
        supports_elements=True,
        max_elements=4,
        element_allows_video=False,
        notes=(
            "Kling O3 4K V2V reference — keep camera/motion from the source clip (@Video1), "
            "swap subject/look with @ElementN / @ImageN (max 4 combined). Native 4K. "
            "Source: mp4/mov, 3–15s, 720–3840px, max 200MB. Duration 3–15s · aspect auto|16:9|9:16|1:1. "
            "Est. $0.42/s (audio on or off)."
        ),
    ),
    "kling o1 standard edit": VideoModelSpec(
        key="kling o1 standard edit",
        label="Video · Kling O1 Standard – V2V Edit",
        endpoint="fal-ai/kling-video/o1/standard/video-to-video/edit",
        task="video_edit",
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        duration_param=None,
        min_duration_seconds=3.0,
        max_duration_seconds=10.0,
        allowed_durations=tuple(str(i) for i in range(3, 11)),
        cost_per_second=0.126,
        notes="Kling O1 Standard V2V — natural-language edit, motion structure preserved.",
        hidden=True,
    ),
    "kling o1 pro edit": VideoModelSpec(
        key="kling o1 pro edit",
        label="Video · Kling O1 Pro – V2V Edit",
        endpoint="fal-ai/kling-video/o1/video-to-video/edit",
        task="video_edit",
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        duration_param=None,
        min_duration_seconds=3.0,
        max_duration_seconds=10.0,
        allowed_durations=tuple(str(i) for i in range(3, 11)),
        cost_per_second=0.168,
        notes="Kling O1 Pro V2V — stronger semantic edits; motion-preserving.",
        hidden=True,
    ),
    "ltx retake": VideoModelSpec(
        key="ltx retake",
        label="Video · LTX 2.3 Retake",
        endpoint="fal-ai/ltx-2.3/retake-video",
        task="video_edit",
        keep_audio_param=None,
        image_field=None,  # retake is prompt + video segment, not multi-ref
        multi_image=False,
        duration_param="duration",
        default_duration="5",
        min_duration_seconds=2.0,
        max_duration_seconds=16.0,
        allowed_durations=tuple(str(i) for i in range(2, 17)),
        cost_per_second=0.10,
        auto_image_refs_in_prompt=False,
        extra_defaults={
            "start_time": 0.0,
            "retake_mode": "replace_audio_and_video",
        },
        notes=(
            "LTX 2.3 Retake — regenerate a 2–16s segment while locking surrounding motion. "
            "Best for local reshoots, not multi-image ref swaps."
        ),
    ),
    "ltx 2.3 quality outpaint": VideoModelSpec(
        key="ltx 2.3 quality outpaint",
        label="Video · LTX 2.3 Quality Outpaint",
        endpoint="fal-ai/ltx-2.3-quality/outpaint",
        task="video_edit",
        video_field="video_url",
        image_field=None,
        multi_image=False,
        max_ref_images=0,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param=None,
        default_duration="5",
        min_duration_seconds=1.0,
        max_duration_seconds=20.0,
        allowed_durations=tuple(str(i) for i in range(1, 21)),
        resolution_param="output_resolution",
        allowed_resolutions=("480p", "720p", "1080p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=LTX23_OUTPAINT_ASPECTS,
        default_aspect_ratio="16:9",
        auto_image_refs_in_prompt=False,
        extra_defaults={
            "source_scale": 1,
            "video_strength": 1,
            "generate_audio": True,
        },
        notes=(
            "Best for prompted side-fill: describe what fills the new margins. "
            "$0.0024075 per megapixel (width × height × frames); "
            "~$0.27 for 121 frames at 1280×720."
        ),
    ),
    "h3 max recast": VideoModelSpec(
        key="h3 max recast",
        label="Video · H3 Max Recast",
        endpoint="minimax/h3-max/recast",
        task="video_edit",
        video_field="video_url",
        image_field="reference_image_urls",
        multi_image=True,
        max_ref_images=4,
        keep_audio_param=None,
        duration_param=None,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=30.0,
        allowed_durations=tuple(str(i) for i in range(5, 31)),
        resolution_param="resolution",
        allowed_resolutions=("768P", "1080P"),
        default_resolution="1080P",
        auto_image_refs_in_prompt=False,
        cost_per_second=0.45,
        cost_per_second_by_resolution=dict(H3_RECAST_COST_PER_S),
        notes=(
            "Best for swapping up to 4 people from reference photos while keeping "
            "motion, cuts, and audio. Source 5–30s (no single shot over 15s). "
            "$0.30/s @768p, $0.45/s @1080p, billed on output seconds."
        ),
    ),
    # Grok Imagine video (xAI on fal) — comparison testing
    "grok imagine edit video": VideoModelSpec(
        key="grok imagine edit video",
        label="Video · Grok Imagine Edit Video",
        endpoint="xai/grok-imagine-video/edit-video",
        task="video_edit",
        video_field="video_url",
        image_field=None,  # API is prompt + video only (no multi-ref stills)
        multi_image=False,
        keep_audio_param=None,
        duration_param=None,  # follows source, truncated to 8s by API
        min_duration_seconds=1.0,
        max_duration_seconds=8.0,
        allowed_durations=tuple(str(i) for i in range(1, 9)),
        default_duration="5",
        resolution_param="resolution",
        allowed_resolutions=("auto", "480p", "720p"),
        default_resolution="auto",
        # $0.05 out + $0.01 in @480p; $0.07 out + $0.01 in @720p (per second)
        cost_per_second=0.08,
        cost_per_second_by_resolution={"480p": 0.06, "720p": 0.08, "auto": 0.08},
        auto_image_refs_in_prompt=False,
        notes=(
            "xAI Grok Imagine video edit (prompt + source clip). "
            "API truncates to ~8s and resizes to max 854×480 area before edit. "
            "Optional resolution auto/480p/720p. Ref stills are not sent to the API."
        ),
    ),
    # --- Grok Imagine Video 1.5 (xAI on fal) — I2V / R2V (T2V is Vision registry) ---
    "grok imagine 1.5 i2v": VideoModelSpec(
        key="grok imagine 1.5 i2v",
        label="Video · Grok Imagine 1.5 – Image-to-Video",
        endpoint="xai/grok-imagine-video/v1.5/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,  # native audio on output
        native_stereo_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="6",
        min_duration_seconds=1.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(1, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p", "1080p"),
        default_resolution="720p",
        cost_per_second=0.14,
        cost_per_second_by_resolution={
            "480p": 0.08,
            "720p": 0.14,
            "1080p": 0.25,
        },
        cost_fixed=0.01,  # per input image
        notes=(
            "xAI Grok Imagine Video 1.5 I2V — strong motion + native audio from a start still. "
            "1–15s · 480p/720p/1080p. Est. $0.08/s @480p, $0.14/s @720p, $0.25/s @1080p "
            "+ $0.01 input image. Default 6s / 720p."
        ),
    ),
    "grok imagine 1.5 lite i2v": VideoModelSpec(
        key="grok imagine 1.5 lite i2v",
        label="Video · Grok Imagine 1.5 Lite – Image-to-Video",
        endpoint="xai/grok-imagine-video/v1.5/lite/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,
        native_stereo_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="6",
        min_duration_seconds=1.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(1, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p", "1080p"),
        default_resolution="720p",
        aspect_ratio_param=None,
        cost_per_second=0.03,
        cost_per_second_by_resolution=dict(GROK_LITE_COST_PER_S),
        cost_fixed=0.01,
        notes=(
            "Best for cheap I2V drafts with native audio. "
            "$0.02/s @480p, $0.03/s @720p, $0.14/s @1080p, plus $0.01 per input still."
        ),
    ),
    "grok imagine 1.5 reference": VideoModelSpec(
        key="grok imagine 1.5 reference",
        label="Video · Grok Imagine 1.5 – Reference-to-Video",
        endpoint="xai/grok-imagine-video/v1.5/reference-to-video",
        task="image_to_video",
        image_field="reference_image_urls",
        i2v_image_field="reference_image_urls",
        multi_image=True,
        max_ref_images=7,
        ref_image_field="reference_image_urls",
        prompt_citation_style="angle",  # <IMAGE_0>, <IMAGE_1>, …
        keep_audio_param=None,
        generate_audio_param=None,
        native_stereo_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=1.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(1, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),
        default_resolution="480p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16",
        ),
        default_aspect_ratio="16:9",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.08,
        cost_per_second_by_resolution={
            "480p": 0.08,
            "720p": 0.14,
        },
        cost_fixed=0.01,  # per reference image (estimate uses 1; multi-ref scales in UI notes)
        notes=(
            "xAI Grok Imagine Video 1.5 R2V — up to 7 reference stills for subject/style lock. "
            "Tag refs as <IMAGE_0> … <IMAGE_6> in the prompt. Native audio. 1–15s · 480p/720p. "
            "Est. $0.08/s @480p, $0.14/s @720p + $0.01 per ref image."
        ),
    ),
    # Legacy aliases kept for Enhance / old history
    "kling edit": VideoModelSpec(
        key="kling edit",
        label="Video · Kling O3 Standard – V2V Edit",
        endpoint="fal-ai/kling-video/o3/standard/video-to-video/edit",
        task="video_edit",
        keep_audio_param="keep_audio",
        default_keep_audio=True,
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        cost_per_second=0.126,
        notes="Alias → Kling O3 Standard V2V edit.",
    ),
    # --- Image-to-video ---
    "kling o3 standard i2v": VideoModelSpec(
        key="kling o3 standard i2v",
        label="Video · Kling O3 Standard – Image-to-Video",
        endpoint="fal-ai/kling-video/o3/standard/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        duration_param="duration",
        default_duration="5",
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        supports_end_frame=True,
        cost_per_second=0.084,
        cost_per_second_audio_on=0.112,
        notes=(
            "Kling O3 Standard I2V. Start still + optional end_image_url. "
            "Duration 3–15s (not 5/10-only)."
        ),
    ),
    "kling o3 pro i2v": VideoModelSpec(
        key="kling o3 pro i2v",
        label="Video · Kling O3 Pro – Image-to-Video",
        endpoint="fal-ai/kling-video/o3/pro/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        duration_param="duration",
        default_duration="5",
        min_duration_seconds=3.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(3, 16)),
        supports_end_frame=True,
        cost_per_second=0.14,
        cost_per_second_audio_on=0.14,
        notes=(
            "Kling O3 Pro I2V. Start still + optional end_image_url. "
            "Duration 3–15s (not 5/10-only)."
        ),
    ),
    "kling v3 standard i2v": VideoModelSpec(
        key="kling v3 standard i2v",
        label="Video · Kling v3 / 3.0 Standard (I2V)",
        endpoint="fal-ai/kling-video/v3/standard/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        duration_param="duration",
        default_duration="5",
        max_duration_seconds=15.0,
        i2v_image_field="start_image_url",
        supports_end_frame=True,
        supports_elements=True,
        max_elements=3,
        element_allows_video=True,
        supports_multi_prompt=True,
        max_multi_prompt=6,
        cost_per_second=0.112,
        notes=(
            "Kling 3.0 Standard image-to-video. "
            "Start still + optional Last Frame. Elements (@Element1) and multi_prompt."
        ),
    ),
    "kling v3 pro i2v": VideoModelSpec(
        key="kling v3 pro i2v",
        label="Video · Kling v3 / 3.0 Pro (I2V)",
        endpoint="fal-ai/kling-video/v3/pro/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        duration_param="duration",
        default_duration="5",
        max_duration_seconds=15.0,
        i2v_image_field="start_image_url",
        supports_end_frame=True,
        supports_elements=True,
        max_elements=3,
        element_allows_video=True,
        supports_multi_prompt=True,
        max_multi_prompt=6,
        cost_per_second=0.14,
        notes=(
            "Kling 3.0 Pro image-to-video. "
            "Start still + optional Last Frame. Elements (@Element1) and multi_prompt."
        ),
    ),
    "kling 2.6 pro i2v": VideoModelSpec(
        key="kling 2.6 pro i2v",
        label="Video · Kling 2.6 Pro (I2V)",
        endpoint="fal-ai/kling-video/v2.6/pro/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        duration_param="duration",
        default_duration="5",
        max_duration_seconds=10.0,
        allowed_durations=("5", "10"),
        cost_per_second=0.07,
        notes="Kling 2.6 Pro image-to-video (native audio).",
        hidden=True,
    ),
    "kling 2.5 turbo pro i2v": VideoModelSpec(
        key="kling 2.5 turbo pro i2v",
        label="Video · Kling 2.5 Turbo Pro (I2V)",
        endpoint="fal-ai/kling-video/v2.5-turbo/pro/image-to-video",
        task="image_to_video",
        image_field=None,
        keep_audio_param=None,
        generate_audio_param=None,
        duration_param="duration",
        default_duration="5",
        max_duration_seconds=10.0,
        allowed_durations=("5", "10"),
        cost_per_second=0.07,
        notes="Kling 2.5 Turbo Pro — fast cinematic I2V.",
        hidden=True,
    ),
    # --- Seedance 2.0 (ByteDance on fal) — furniture motion / high-res I2V ---
    "seedance 2.0 i2v": VideoModelSpec(
        key="seedance 2.0 i2v",
        label="Video · Seedance 2.0 – Image-to-Video",
        endpoint="bytedance/seedance-2.0/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=15.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p", "1080p", "4k"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect_ratio="auto",
        # Est. from fal docs (~$3.02 / 10s @720p → ~$0.30/s); scale by resolution
        cost_per_second=0.30,
        cost_per_second_by_resolution={
            "480p": 0.18,
            "720p": 0.30,
            "1080p": 0.45,
            "4k": 0.90,
        },
        notes=(
            "ByteDance Seedance 2.0 I2V — strong furniture/product motion, up to 4K. "
            "Optional end frame via end_image_url. Duration 4–15s or auto. "
            "Est. ~$0.30/s @720p, higher at 1080p/4K."
        ),
        hidden=True,
    ),
    "seedance 2.5 i2v": VideoModelSpec(
        key="seedance 2.5 i2v",
        label="Video · Seedance 2.5 – Image-to-Video",
        endpoint="bytedance/seedance-2.5/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=30.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 31)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect_ratio="auto",
        cost_per_second=0.473,
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        supports_end_frame=True,
        notes=(
            "Seedance 2.5 I2V — up to 30s single-pass with native audio. "
            "Optional end frame via end_image_url (Last Frame). 480p/720p. "
            "Token est. ~$0.0214/1k tokens (≈$0.47/s @720p 16:9). "
            "Partner photoreal-face filter."
        ),
    ),
    "seedance 2.0 fast i2v": VideoModelSpec(
        key="seedance 2.0 fast i2v",
        label="Video · Seedance 2.0 Fast – Image-to-Video",
        endpoint="bytedance/seedance-2.0/fast/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=15.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect_ratio="auto",
        cost_per_second=0.15,
        cost_per_second_by_resolution={"480p": 0.10, "720p": 0.15},
        notes=(
            "Seedance 2.0 Fast I2V — cheaper/faster tests (up to 720p). "
            "Optional end frame. Est. ~$0.15/s @720p."
        ),
        hidden=True,
    ),
    "seedance 2.0 reference": VideoModelSpec(
        key="seedance 2.0 reference",
        label="Video · Seedance 2.0 – Reference-to-Video",
        endpoint="bytedance/seedance-2.0/reference-to-video",
        task="image_to_video",  # still-driven; optional video refs via parameters
        image_field="image_urls",
        multi_image=True,
        max_ref_images=9,
        i2v_image_field="image_urls",  # build_i2v special-cases list field
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,  # string "15" / "auto" per fal schema
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=15.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),  # R2V schema
        default_resolution="720p",
        # fal docs: aspect_ratio enum auto|21:9|16:9|4:3|1:1|3:4|9:16
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect_ratio="auto",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.18,
        cost_per_second_by_resolution={
            "480p": 0.12,
            "720p": 0.18,
        },
        notes=(
            "Seedance 2.0 Reference-to-Video — multi-ref from still(s) (+ optional video). "
            "aspect_ratio: auto (default) or listed ratios · res 480p/720p. "
            "Prompt: @Image1 / @Video1. Est. ~$0.18/s @720p."
        ),
        hidden=True,
    ),
    "seedance 2.5 reference": VideoModelSpec(
        key="seedance 2.5 reference",
        label="Video · Seedance 2.5 – Reference-to-Video",
        endpoint="bytedance/seedance-2.5/reference-to-video",
        task="image_to_video",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=30,
        i2v_image_field="image_urls",
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=30.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 31)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect_ratio="auto",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.473,
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        notes=(
            "Seedance 2.5 R2V — up to 50 multimodal refs (image/video/audio), "
            "up to 30s native take, native audio. Cite [Image1]/[Video1]. "
            "Token est. $0.0214/1k tokens; video refs ×0.6. "
            "Strengths: long take, high ref count, action. Limitation: photoreal face filter."
        ),
    ),
    # Motion-preserving edits via reference-to-video (source clip as @Video1)
    "seedance 2.0 v2v": VideoModelSpec(
        key="seedance 2.0 v2v",
        label="Video · Seedance 2.0 – V2V / Ref Edit",
        endpoint="bytedance/seedance-2.0/reference-to-video",
        task="video_edit",
        video_field="video_urls",  # special-cased in build_video_edit_arguments
        image_field="image_urls",
        multi_image=True,
        max_ref_images=4,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=15.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p", "1080p"),
        default_resolution="720p",
        # Same endpoint as R2V — sends aspect_ratio (fal docs)
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect_ratio="auto",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.30,
        cost_per_second_by_resolution={
            "480p": 0.18,
            "720p": 0.30,
            "1080p": 0.45,
        },
        notes=(
            "Seedance 2.0 motion-preserving edit via reference-to-video: source clip as "
            "@Video1 + optional ref still as @Image1. aspect_ratio auto or listed ratios. "
            "Strong alternative to Kling for furniture/product V2V. Est. ~$0.30/s @720p."
        ),
        hidden=True,
    ),
    "seedance 2.0 fast v2v": VideoModelSpec(
        key="seedance 2.0 fast v2v",
        label="Video · Seedance 2.0 Fast – V2V / Ref Edit",
        endpoint="bytedance/seedance-2.0/fast/reference-to-video",
        task="video_edit",
        video_field="video_urls",
        image_field="image_urls",
        multi_image=True,
        max_ref_images=4,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=False,
        default_duration="5",
        min_duration_seconds=4.0,
        max_duration_seconds=15.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(4, 16)),
        resolution_param="resolution",
        allowed_resolutions=("480p", "720p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect_ratio="auto",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.15,
        cost_per_second_by_resolution={"480p": 0.10, "720p": 0.15},
        notes=(
            "Seedance 2.0 Fast V2V / ref edit — cheaper tests (up to 720p). "
            "aspect_ratio auto or listed ratios. "
            "Source clip @Video1 + optional still @Image1. Est. ~$0.15/s @720p."
        ),
        hidden=True,
    ),
    # --- FLUX 3 Video (Black Forest Labs on fal) — full quality ---
    "flux 3 i2v": VideoModelSpec(
        key="flux 3 i2v",
        label="Video · FLUX 3 – Image-to-Video",
        endpoint="blackforestlabs/flux-3/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=5.0,
        max_duration_seconds=20.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(5, 21)),
        resolution_param="resolution",
        allowed_resolutions=("720p", "1080p"),
        default_resolution="720p",
        # API rejects aspect_ratio (even "auto") — frame follows the still
        aspect_ratio_param=None,
        allowed_aspect_ratios=(),
        default_aspect_ratio=None,
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        extra_defaults={"safety_tolerance": 2},
        draft_endpoint="blackforestlabs/flux-3/image-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 I2V (BFL on fal) — animate a still with native audio. "
            "Aspect follows the still (do not send aspect_ratio). "
            "Start frame = layout lock; Character = identity ref (freer framing). "
            "5–20s or auto · 720p/1080p · generate_audio default on. "
            "Optional Draft first → Enhance to full. "
            "Est. ~$0.17/s @720p · ~$0.29/s @1080p · draft ~$0.06/s (ballpark)."
        ),
    ),
    "flux 3 first last": VideoModelSpec(
        key="flux 3 first last",
        label="Video · FLUX 3 – First→Last Frame",
        endpoint="blackforestlabs/flux-3/first-last-frame-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="start_image_url",
        multi_image=False,
        max_ref_images=1,
        supports_end_frame=True,
        requires_end_frame=True,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=5.0,
        max_duration_seconds=20.0,
        allowed_durations=tuple(str(i) for i in range(5, 21)),
        resolution_param="resolution",
        allowed_resolutions=("720p", "1080p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto", "21:9", "2:1", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect_ratio="auto",
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        extra_defaults={"safety_tolerance": 2},
        draft_endpoint="blackforestlabs/flux-3/first-last-frame-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 first→last (BFL on fal) — bridge two stills with native audio. "
            "Requires start + end stills. 5–20s · 720p/1080p. "
            "Optional Draft first → Enhance to full. "
            "Est. ~$0.17/s @720p · ~$0.29/s @1080p · draft ~$0.06/s (ballpark)."
        ),
    ),
    "flux 3 extend": VideoModelSpec(
        key="flux 3 extend",
        label="Video · FLUX 3 – Extend Video",
        endpoint="blackforestlabs/flux-3/extend-video",
        task="video_edit",
        video_field="video_url",
        image_field=None,
        multi_image=False,
        max_ref_images=0,
        keep_audio_param=None,
        generate_audio_param="generate_audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=5.0,
        max_duration_seconds=20.0,
        allowed_durations=("auto",) + tuple(str(i) for i in range(5, 21)),
        resolution_param="resolution",
        allowed_resolutions=("720p", "1080p"),
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "auto", "21:9", "2:1", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect_ratio="auto",
        auto_image_refs_in_prompt=False,
        cost_per_second=0.41,
        cost_per_second_by_resolution={"720p": 0.41, "1080p": 0.53},
        extra_defaults={"safety_tolerance": 2},
        draft_endpoint="blackforestlabs/flux-3/extend-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        hidden=True,
        notes=(
            "Moved to the Extend chip. Saved projects that name this row still open there."
        ),
    ),
    # --- MiniMax H3 (Hailuo-03) — multimodal T2V/I2V/omni reference ---
    "minimax h3 i2v": VideoModelSpec(
        key="minimax h3 i2v",
        label="Video · MiniMax H3 – Image-to-Video",
        endpoint="minimax/h3/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,
        native_stereo_audio=True,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(5, 16)),
        resolution_param="resolution",
        allowed_resolutions=("2K",),
        default_resolution="2K",
        aspect_ratio_param=None,  # aspect follows start frame
        cost_per_second=0.26,
        notes=(
            "MiniMax H3 (Hailuo-03) I2V — first frame still; optional end_image_url "
            "for first→last (day→night / porch→interior). Duration 5–15s · 2K. "
            "Native stereo audio on output. Est. ~$0.26/s @2K (+ ref surcharges per fal)."
        ),
    ),
    "minimax h3 max i2v": VideoModelSpec(
        key="minimax h3 max i2v",
        label="Video · MiniMax H3 Max – Image-to-Video",
        endpoint="minimax/h3-max/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=15.0,
        allowed_durations=H3MAX_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=H3MAX_RESOLUTIONS,
        default_resolution="768P",
        aspect_ratio_param=None,  # aspect follows start frame when image_url is set
        cost_per_second=0.04,
        cost_per_second_by_resolution=dict(H3MAX_COST_PER_S),
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
        notes=(
            "MiniMax H3 Max I2V — start still; optional end_image_url last frame. "
            "5–15s · 480P/768P. Beside H3 (does not replace it). "
            "Launch promo $0.025/s @480P · $0.04/s @768P until 1 Sep 2026; "
            "catalog after that $0.05/s · $0.08/s."
        ),
    ),
    "minimax h3 max turbo i2v": VideoModelSpec(
        key="minimax h3 max turbo i2v",
        label="H3 Max Turbo — cheap scout, 768p cap.",
        endpoint="minimax/h3-max-turbo/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=15.0,
        allowed_durations=H3MAX_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=H3MAX_RESOLUTIONS,
        default_resolution="768P",
        aspect_ratio_param=None,  # aspect follows start frame when image_url is set
        cost_per_second=0.01,
        cost_per_second_by_resolution=dict(H3MAX_TURBO_COST_PER_S),
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
        notes=(
            "H3 Max Turbo — cheap scout, 768p cap. Start still; optional "
            "end_image_url last frame (Bridge). 5–15s · 480P/768P. "
            "Does not replace H3 Max or H3 R2V. "
            "Promo $0.00625/s @480P · $0.01/s @768P until 7 Sep 2026; "
            "then $0.025 / $0.04."
        ),
    ),
    "gemini omni 1.1 i2v": VideoModelSpec(
        key="gemini omni 1.1 i2v",
        label="Video · Gemini Omni Flash 1.1 – Image-to-Video",
        endpoint="google/gemini-omni-flash/v1.1/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param=None,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=3.0,
        max_duration_seconds=10.0,
        allowed_durations=GEMINI_OMNI_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=GEMINI_OMNI_RESOLUTIONS,
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=GEMINI_OMNI_ASPECTS,
        default_aspect_ratio="16:9",
        cost_per_second=0.10,
        cost_per_second_by_resolution=dict(GEMINI_OMNI_COST_PER_S),
        notes=(
            "Gemini Omni Flash 1.1 I2V — image_url required; optional end_image_url. "
            "3–10s · 16:9/9:16 · 360p/720p/1080p/4k. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
    ),
    "gemini omni 1.1 reference": VideoModelSpec(
        key="gemini omni 1.1 reference",
        label="Video · Gemini Omni Flash 1.1 – Reference-to-Video",
        endpoint="google/gemini-omni-flash/v1.1/reference-to-video",
        task="image_to_video",
        image_field="image_urls",
        i2v_image_field="image_urls",
        multi_image=True,
        max_ref_images=8,
        max_ref_videos=3,
        max_ref_audios=0,
        ref_image_field="image_urls",
        ref_video_field="reference_video_urls",
        prompt_citation_style="image_ref",
        keep_audio_param=None,
        generate_audio_param=None,
        duration_param="duration",
        duration_as_int=True,
        default_duration="8",
        min_duration_seconds=3.0,
        max_duration_seconds=10.0,
        allowed_durations=GEMINI_OMNI_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=GEMINI_OMNI_RESOLUTIONS,
        default_resolution="720p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=GEMINI_OMNI_ASPECTS,
        default_aspect_ratio="16:9",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.10,
        cost_per_second_by_resolution=dict(GEMINI_OMNI_COST_PER_S),
        notes=(
            "Gemini Omni Flash 1.1 R2V — cite <IMAGE_REF_0> / <VIDEO_REF_0>. "
            "image_urls + up to 3 reference_video_urls (each ≤3s). No audio refs. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
    ),
    "gemini omni 1.1 edit": VideoModelSpec(
        key="gemini omni 1.1 edit",
        label="Video · Gemini Omni Flash 1.1 – Edit",
        endpoint="google/gemini-omni-flash/v1.1/edit",
        task="video_edit",
        video_field="video_url",
        image_field=None,
        multi_image=False,
        keep_audio_param=None,
        duration_param=None,
        min_duration_seconds=1.0,
        max_duration_seconds=10.0,
        allowed_durations=GEMINI_OMNI_DURATIONS,
        default_duration="8",
        resolution_param="resolution",
        allowed_resolutions=GEMINI_OMNI_RESOLUTIONS,
        default_resolution="720p",
        cost_per_second=0.10,
        cost_per_second_by_resolution=dict(GEMINI_OMNI_COST_PER_S),
        auto_image_refs_in_prompt=False,
        notes=(
            "Gemini Omni Flash 1.1 NL video edit — prompt + source video_url. "
            "No first/last frame. No duration/aspect on the API. Optional resolution. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
    ),
    "minimax h3 reference": VideoModelSpec(
        key="minimax h3 reference",
        label="Video · MiniMax H3 – Omni Reference",
        endpoint="minimax/h3/reference-to-video",
        task="image_to_video",
        image_field="reference_image_urls",
        i2v_image_field="reference_image_urls",
        multi_image=True,
        max_ref_images=9,
        max_ref_videos=3,
        max_ref_audios=3,
        max_total_refs=12,
        ref_image_field="reference_image_urls",
        ref_video_field="reference_video_urls",
        ref_audio_field="reference_audio_urls",
        prompt_citation_style="plain",
        keep_audio_param=None,
        generate_audio_param=None,
        native_stereo_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=15.0,
        allowed_durations=tuple(str(i) for i in range(5, 16)),
        resolution_param="resolution",
        allowed_resolutions=("2K",),
        default_resolution="2K",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect_ratio="adaptive",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.26,
        notes=(
            "MiniMax H3 omni reference-to-video — up to 9 images + 3 videos + 3 audio "
            "(≤12 files). Cite as Image 1 / Video 1 / Audio 1 in the prompt. "
            "Motion transfer + subject lock. Native stereo. 2K · 5–15s. "
            "Est. ~$0.26/s @2K (+ ref image/video surcharges per fal)."
        ),
    ),
    "minimax h3 max reference": VideoModelSpec(
        key="minimax h3 max reference",
        label="Video · H3 Max R2V",
        endpoint="minimax/h3-max/reference-to-video",
        task="image_to_video",
        image_field="reference_image_urls",
        i2v_image_field="reference_image_urls",
        multi_image=True,
        max_ref_images=9,
        max_ref_videos=3,
        max_ref_audios=3,
        max_total_refs=12,
        ref_image_field="reference_image_urls",
        ref_video_field="reference_video_urls",
        ref_audio_field="reference_audio_urls",
        prompt_citation_style="plain",
        keep_audio_param=None,
        generate_audio_param=None,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=5.0,
        max_duration_seconds=15.0,
        allowed_durations=H3MAX_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=H3MAX_RESOLUTIONS,
        default_resolution="768P",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=(
            "adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect_ratio="adaptive",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.08,
        cost_per_second_by_resolution={"480p": 0.08, "768p": 0.08},
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
        notes=(
            "MiniMax H3 Max R2V — cheaper Max stack, multi-ref characters/scenes. "
            "Cite Image 1 / Video 1 / Audio 1. Up to 9 images + 3 videos + 3 audio (≤12 files). "
            "5–15s · 480P/768P · aspect adaptive|ratios. "
            "Est. $0.08/s output; first 4096 ref tokens included, then $0.02 / 1k tokens. "
            "Optional middle frame: middle_image_url + middle_frame_time (seconds, strictly "
            "between start and end); requires start and end images and native 480P or 768P."
        ),
    ),
    # --- Alibaba Wan 3.0 (fal) — 2–30s, 1080p, native audio ---
    "wan 3.0 i2v": VideoModelSpec(
        key="wan 3.0 i2v",
        label="Video · Wan 3.0 – Image-to-Video",
        endpoint="alibaba/wan-3.0/image-to-video",
        task="image_to_video",
        image_field=None,
        i2v_image_field="start_image_url",
        multi_image=False,
        max_ref_images=1,
        keep_audio_param=None,
        generate_audio_param="audio",
        default_generate_audio=True,
        supports_end_frame=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=2.0,
        max_duration_seconds=30.0,
        allowed_durations=WAN30_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=WAN30_RESOLUTIONS,
        default_resolution="1080p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=WAN30_ASPECTS,
        default_aspect_ratio="adaptive",
        cost_per_second=0.20,
        cost_per_second_by_resolution=dict(WAN30_COST_PER_S),
        extra_defaults={"enable_prompt_expansion": True},
        notes=(
            "Wan 3.0 I2V — start still required; optional last frame (end_image_url). "
            "2–30s or auto · 480p/720p/1080p (default 1080p) · aspect adaptive|ratios. "
            "Native audio (toggle). Est. $0.05/s @480p · $0.10/s @720p · $0.20/s @1080p. "
            "Commercial use OK on fal."
        ),
    ),
    "wan 3.0 reference": VideoModelSpec(
        key="wan 3.0 reference",
        label="Video · Wan 3.0 – Reference-to-Video",
        endpoint="alibaba/wan-3.0/reference-to-video",
        task="image_to_video",
        image_field="reference_image_urls",
        i2v_image_field="reference_image_urls",
        multi_image=True,
        max_ref_images=10,
        max_ref_videos=5,
        max_ref_audios=5,
        ref_image_field="reference_image_urls",
        ref_video_field="reference_video_urls",
        ref_audio_field="reference_audio_urls",
        prompt_citation_style="plain",
        keep_audio_param=None,
        generate_audio_param="audio",
        default_generate_audio=True,
        duration_param="duration",
        duration_as_int=True,
        default_duration="5",
        min_duration_seconds=2.0,
        max_duration_seconds=30.0,
        allowed_durations=WAN30_DURATIONS,
        resolution_param="resolution",
        allowed_resolutions=WAN30_RESOLUTIONS,
        default_resolution="1080p",
        aspect_ratio_param="aspect_ratio",
        allowed_aspect_ratios=WAN30_ASPECTS,
        default_aspect_ratio="adaptive",
        auto_image_refs_in_prompt=True,
        cost_per_second=0.20,
        cost_per_second_by_resolution=dict(WAN30_COST_PER_S),
        extra_defaults={"enable_prompt_expansion": True},
        notes=(
            "Wan 3.0 R2V — up to 10 images + 5 videos (~15s total) + 5 audio (~15s). "
            "Address refs in the prompt as Image 1 / Image 2 (character vs scene), "
            "Video 1, Audio 1. 2–30s or auto · 1080p default · native audio. "
            "Est. $0.05/s @480p · $0.10/s @720p · $0.20/s @1080p."
        ),
    ),
}

# Back-compat name used by older code
VIDEO_EDIT_MODELS = {
    k: v for k, v in VIDEO_MODELS.items() if v.task == "video_edit"
}

# Aliases → registry key
_ALIASES: dict[str, str] = {
    # image
    "nano banana pro": "nano banana pro",
    "nano banana pro (edit)": "nano banana pro",
    "image · nano banana pro (edit)": "nano banana pro",
    "fal-ai/nano-banana-pro/edit": "nano banana pro",
    "nano banana 2": "nano banana 2",
    "nano banana 2 (edit)": "nano banana 2",
    "image · nano banana 2 (edit)": "nano banana 2",
    "fal-ai/nano-banana-2/edit": "nano banana 2",
    "nano banana": "nano banana",
    "image · nano banana (edit)": "nano banana",
    "qwen image 3": "qwen image 3",
    "qwen image 3 (edit)": "qwen image 3",
    "image · qwen image 3 (edit)": "qwen image 3",
    "alibaba/qwen-image-3/edit": "qwen image 3",
    "qwen image 3.5": "qwen image 3.5",
    "qwen image 3.5 (edit)": "qwen image 3.5",
    "image · qwen image 3.5 (edit)": "qwen image 3.5",
    "alibaba/qwen-image-3.5/edit": "qwen image 3.5",
    "qwen": "qwen image 3.5",
    "krea 2 large i2i": "krea 2 large i2i",
    "krea 2 large": "krea 2 large i2i",
    "image · krea 2 large (image-to-image)": "krea 2 large i2i",
    "krea/v2/large/image-to-image": "krea 2 large i2i",
    "krea 2 medium i2i": "krea 2 medium i2i",
    "krea 2 medium": "krea 2 medium i2i",
    "image · krea 2 medium (image-to-image)": "krea 2 medium i2i",
    "krea/v2/medium/image-to-image": "krea 2 medium i2i",
    "krea 2 medium turbo i2i": "krea 2 medium turbo i2i",
    "krea 2 medium turbo": "krea 2 medium turbo i2i",
    "image · krea 2 medium turbo (image-to-image)": "krea 2 medium turbo i2i",
    "krea/v2/medium/turbo/image-to-image": "krea 2 medium turbo i2i",
    "flux 2 pro": "flux 2 pro",
    "flux 2 pro (edit)": "flux 2 pro",
    "image · flux 2 pro (edit)": "flux 2 pro",
    "fal-ai/flux-2-pro/edit": "flux 2 pro",
    "flux 2 max": "flux 2 max",
    "flux 2 max (edit)": "flux 2 max",
    "image · flux 2 max (edit)": "flux 2 max",
    "fal-ai/flux-2-max/edit": "flux 2 max",
    "flux 3 edit": "flux 3 edit",
    "flux 3 edit image": "flux 3 edit",
    "image · flux 3 edit": "flux 3 edit",
    "blackforestlabs/flux-3/edit-image": "flux 3 edit",
    "gpt image 2.5 flare": "gpt image 2.5 flare",
    "gpt image 2.5 flare (edit)": "gpt image 2.5 flare",
    "image · gpt image 2.5 flare (quality / speed)": "gpt image 2.5 flare",
    "openai/gpt-image-2.5/flare/edit": "gpt image 2.5 flare",
    "openai/gpt-image-2.5/flare/text-to-image": "gpt image 2.5 flare",
    "gpt image 2.5 sunburst": "gpt image 2.5 sunburst",
    "gpt image 2.5 sunburst (edit)": "gpt image 2.5 sunburst",
    "image · gpt image 2.5 sunburst (precision / multi-round edit)": "gpt image 2.5 sunburst",
    "openai/gpt-image-2.5/sunburst/edit": "gpt image 2.5 sunburst",
    "openai/gpt-image-2.5/sunburst/text-to-image": "gpt image 2.5 sunburst",
    "gpt image 2": "gpt image 2",
    "gpt image 2 (edit)": "gpt image 2",
    "image · gpt image 2 (edit)": "gpt image 2",
    "openai/gpt-image-2/edit": "gpt image 2",
    "openai/gpt-image-2": "gpt image 2",
    "mai image 2.7": "mai image 2.7",
    "mai-image-2.7": "mai image 2.7",
    "image · mai-image-2.7 (edit)": "mai image 2.7",
    "microsoft/mai-image-2.7/edit": "mai image 2.7",
    "mai image 2.5 pro": "mai image 2.7",
    "mai-image-2.5-pro": "mai image 2.7",
    "mai-image-2.5-pro edit": "mai image 2.7",
    "image · mai-image-2.5-pro (edit)": "mai image 2.7",
    "microsoft/mai-image-2.5-pro/edit": "mai image 2.7",
    "mai image 2.5": "mai image 2.7",
    "mai-image-2.5": "mai image 2.7",
    "image · mai-image-2.5 (edit)": "mai image 2.7",
    "microsoft/mai-image-2.5/edit": "mai image 2.7",
    "flux 2 flex": "flux 2 flex",
    "flux 2 flex (edit)": "flux 2 flex",
    "image · flux 2 flex (edit)": "flux 2 flex",
    "fal-ai/flux-2-flex/edit": "flux 2 flex",
    "flux kontext": "flux kontext pro",
    "flux kontext pro": "flux kontext pro",
    "image · flux kontext pro": "flux kontext pro",
    "fal-ai/flux-pro/kontext": "flux kontext pro",
    "seedream": "seedream 5 pro",
    "seedream 5": "seedream 5 pro",
    "seedream 5.0": "seedream 5 pro",
    "seedream 5 pro": "seedream 5 pro",
    "seedream 5 pro (edit)": "seedream 5 pro",
    "seedream 5.0 pro": "seedream 5 pro",
    "seedream 4.5": "seedream 5 pro",
    "image · seedream 5 pro (edit)": "seedream 5 pro",
    "fal-ai/bytedance/seedream/v4.5/edit": "seedream 5 pro",
    "fal-ai/bytedance/seedream/v5/pro/edit": "seedream 5 pro",
    "bytedance/seedream/v5/pro/edit": "seedream 5 pro",
    "bytedance/seedream/v4.5/edit": "seedream 5 pro",
    # video
    "kling edit": "kling o3 standard edit",
    "ray 3.2 v2v": "ray 3.2 v2v",
    "luma/agent/ray/v3.2/video-to-video": "ray 3.2 v2v",
    "kling o3 standard edit": "kling o3 standard edit",
    "kling o3 standard – v2v edit": "kling o3 standard edit",
    "kling o3 standard - v2v edit": "kling o3 standard edit",
    "video · kling o3 standard – v2v edit": "kling o3 standard edit",
    "video · kling o3 standard - v2v edit": "kling o3 standard edit",
    "fal-ai/kling-video/o3/standard/video-to-video/edit": "kling o3 standard edit",
    "kling o3 pro edit": "kling o3 pro edit",
    "kling o3 pro – v2v edit": "kling o3 pro edit",
    "video · kling o3 pro – v2v edit": "kling o3 pro edit",
    "fal-ai/kling-video/o3/pro/video-to-video/edit": "kling o3 pro edit",
    "kling o3 4k edit": "kling o3 4k edit",
    "kling o3 4k v2v": "kling o3 4k edit",
    "kling o3 4k v2v edit": "kling o3 4k edit",
    "video · kling o3 4k edit": "kling o3 4k edit",
    "fal-ai/kling-video/o3/4k/video-to-video/edit": "kling o3 4k edit",
    "kling o3 4k reference": "kling o3 4k reference",
    "kling o3 4k v2v reference": "kling o3 4k reference",
    "video · kling o3 4k reference": "kling o3 4k reference",
    "fal-ai/kling-video/o3/4k/video-to-video/reference": "kling o3 4k reference",
    "kling o1": "kling o1 standard edit",
    "kling o1 edit": "kling o1 standard edit",
    "kling o1 standard edit": "kling o1 standard edit",
    "kling o1 standard – v2v edit": "kling o1 standard edit",
    "video · kling o1 standard – v2v edit": "kling o1 standard edit",
    "fal-ai/kling-video/o1/standard/video-to-video/edit": "kling o1 standard edit",
    "kling o1 pro": "kling o1 pro edit",
    "kling o1 pro edit": "kling o1 pro edit",
    "kling o1 pro – v2v edit": "kling o1 pro edit",
    "video · kling o1 pro – v2v edit": "kling o1 pro edit",
    "fal-ai/kling-video/o1/video-to-video/edit": "kling o1 pro edit",
    "ltx": "ltx retake",
    "ltx retake": "ltx retake",
    "ltx 2.3 retake": "ltx retake",
    "video · ltx 2.3 retake": "ltx retake",
    "fal-ai/ltx-2.3/retake-video": "ltx retake",
    # grok imagine
    "grok imagine": "grok imagine edit",
    "grok imagine edit": "grok imagine edit",
    "grok imagine (edit)": "grok imagine edit",
    "image · grok imagine edit": "grok imagine edit",
    "xai/grok-imagine-image/edit": "grok imagine edit",
    "grok imagine quality": "grok imagine quality edit",
    "grok imagine quality edit": "grok imagine quality edit",
    "grok imagine pro edit": "grok imagine quality edit",
    "image · grok imagine quality edit": "grok imagine quality edit",
    "xai/grok-imagine-image/quality/edit": "grok imagine quality edit",
    "grok imagine 2.0 edit": "grok imagine 2.0 edit",
    "grok imagine 2.0": "grok imagine 2.0 edit",
    "grok imagine image 2.0": "grok imagine 2.0 edit",
    "image · grok imagine 2.0 edit": "grok imagine 2.0 edit",
    "xai/grok-imagine-image/v2.0/edit": "grok imagine 2.0 edit",
    "fibo edit 1.5": "fibo edit 1.5",
    "fibo-edit-1.5": "fibo edit 1.5",
    "fibo edit 1.5 multi-ref": "fibo edit 1.5",
    "bria fibo edit 1.5": "fibo edit 1.5",
    "image · fibo edit 1.5": "fibo edit 1.5",
    "bria/fibo-edit-1.5/edit": "fibo edit 1.5",
    "fibo edit": "fibo edit",
    "fibo-edit": "fibo edit",
    "fibo edit v1": "fibo edit",
    "fibo edit (v1)": "fibo edit",
    "bria fibo edit": "fibo edit",
    "image · fibo edit": "fibo edit",
    "image · fibo edit (v1)": "fibo edit",
    "bria/fibo-edit/edit": "fibo edit",
    "muse image edit": "muse image edit",
    "muse edit": "muse image edit",
    "muse image": "muse image edit",
    "image · muse image edit": "muse image edit",
    "meta/muse-image/edit": "muse image edit",
    "grok imagine edit video": "grok imagine edit video",
    "grok imagine video edit": "grok imagine edit video",
    "grok edit video": "grok imagine edit video",
    "video · grok imagine edit video": "grok imagine edit video",
    "xai/grok-imagine-video/edit-video": "grok imagine edit video",
    "grok imagine 1.5 i2v": "grok imagine 1.5 i2v",
    "grok imagine 1.5": "grok imagine 1.5 i2v",
    "grok imagine 1.5 image-to-video": "grok imagine 1.5 i2v",
    "grok imagine 1.5 – image-to-video": "grok imagine 1.5 i2v",
    "video · grok imagine 1.5 – image-to-video": "grok imagine 1.5 i2v",
    "xai/grok-imagine-video/v1.5/image-to-video": "grok imagine 1.5 i2v",
    "grok imagine 1.5 reference": "grok imagine 1.5 reference",
    "grok imagine 1.5 r2v": "grok imagine 1.5 reference",
    "grok imagine 1.5 reference-to-video": "grok imagine 1.5 reference",
    "video · grok imagine 1.5 – reference-to-video": "grok imagine 1.5 reference",
    "xai/grok-imagine-video/v1.5/reference-to-video": "grok imagine 1.5 reference",
    "kling o3 standard i2v": "kling o3 standard i2v",
    "kling o3 standard – image-to-video": "kling o3 standard i2v",
    "video · kling o3 standard – image-to-video": "kling o3 standard i2v",
    "fal-ai/kling-video/o3/standard/image-to-video": "kling o3 standard i2v",
    "kling o3 pro i2v": "kling o3 pro i2v",
    "kling o3 pro – image-to-video": "kling o3 pro i2v",
    "video · kling o3 pro – image-to-video": "kling o3 pro i2v",
    "fal-ai/kling-video/o3/pro/image-to-video": "kling o3 pro i2v",
    "kling v3 standard": "kling v3 standard i2v",
    "kling v3 / 3.0 standard": "kling v3 standard i2v",
    "kling v3 standard i2v": "kling v3 standard i2v",
    "video · kling v3 / 3.0 standard (i2v)": "kling v3 standard i2v",
    "fal-ai/kling-video/v3/standard/image-to-video": "kling v3 standard i2v",
    "kling v3 pro": "kling v3 pro i2v",
    "kling v3 / 3.0 pro": "kling v3 pro i2v",
    "kling v3 pro i2v": "kling v3 pro i2v",
    "video · kling v3 / 3.0 pro (i2v)": "kling v3 pro i2v",
    "fal-ai/kling-video/v3/pro/image-to-video": "kling v3 pro i2v",
    "kling 2.6 pro": "kling 2.6 pro i2v",
    "kling 2.6 pro i2v": "kling 2.6 pro i2v",
    "video · kling 2.6 pro (i2v)": "kling 2.6 pro i2v",
    "fal-ai/kling-video/v2.6/pro/image-to-video": "kling 2.6 pro i2v",
    "kling 2.5 turbo pro": "kling 2.5 turbo pro i2v",
    "kling 2.5 turbo pro i2v": "kling 2.5 turbo pro i2v",
    "video · kling 2.5 turbo pro (i2v)": "kling 2.5 turbo pro i2v",
    "fal-ai/kling-video/v2.5-turbo/pro/image-to-video": "kling 2.5 turbo pro i2v",
    "kling reference": "kling o3 standard edit",
    # Seedance 2.0
    "seedance 2.0": "seedance 2.0 i2v",
    "seedance 2.0 i2v": "seedance 2.0 i2v",
    "seedance 2.0 image-to-video": "seedance 2.0 i2v",
    "video · seedance 2.0 – image-to-video": "seedance 2.0 i2v",
    "bytedance/seedance-2.0/image-to-video": "seedance 2.0 i2v",
    "seedance 2.0 fast": "seedance 2.0 fast i2v",
    "seedance 2.0 fast i2v": "seedance 2.0 fast i2v",
    "video · seedance 2.0 fast – image-to-video": "seedance 2.0 fast i2v",
    "bytedance/seedance-2.0/fast/image-to-video": "seedance 2.0 fast i2v",
    "seedance 2.0 reference": "seedance 2.0 reference",
    "seedance 2.0 reference-to-video": "seedance 2.0 reference",
    "video · seedance 2.0 – reference-to-video": "seedance 2.0 reference",
    "bytedance/seedance-2.0/reference-to-video": "seedance 2.0 reference",
    "seedance 2.0 v2v": "seedance 2.0 v2v",
    "seedance 2.0 edit": "seedance 2.0 v2v",
    "video · seedance 2.0 – v2v / ref edit": "seedance 2.0 v2v",
    "seedance 2.0 fast v2v": "seedance 2.0 fast v2v",
    "video · seedance 2.0 fast – v2v / ref edit": "seedance 2.0 fast v2v",
    "bytedance/seedance-2.0/fast/reference-to-video": "seedance 2.0 fast v2v",
    # Seedance 2.5
    "seedance 2.5": "seedance 2.5 i2v",
    "seedance 2.5 i2v": "seedance 2.5 i2v",
    "seedance 2.5 image-to-video": "seedance 2.5 i2v",
    "video · seedance 2.5 – image-to-video": "seedance 2.5 i2v",
    "bytedance/seedance-2.5/image-to-video": "seedance 2.5 i2v",
    "seedance 2.5 reference": "seedance 2.5 reference",
    "seedance 2.5 r2v": "seedance 2.5 reference",
    "seedance 2.5 reference-to-video": "seedance 2.5 reference",
    "video · seedance 2.5 – reference-to-video": "seedance 2.5 reference",
    "bytedance/seedance-2.5/reference-to-video": "seedance 2.5 reference",
    "seedance 2.5 t2v": "seedance 2.5 i2v",  # Studio has no pure T2V path; map to I2V
    "bytedance/seedance-2.5/text-to-video": "seedance 2.5 i2v",
    # MiniMax H3 (Hailuo-03)
    "minimax h3": "minimax h3 i2v",
    "minimax h3 i2v": "minimax h3 i2v",
    "minimax h3 image-to-video": "minimax h3 i2v",
    "hailuo 03 i2v": "minimax h3 i2v",
    "hailuo-03 i2v": "minimax h3 i2v",
    "video · minimax h3 – image-to-video": "minimax h3 i2v",
    "minimax/h3/image-to-video": "minimax h3 i2v",
    "fal-ai/minimax/hailuo-03/image-to-video": "minimax h3 i2v",
    "minimax h3 reference": "minimax h3 reference",
    "minimax h3 omni": "minimax h3 reference",
    "minimax h3 omni reference": "minimax h3 reference",
    "hailuo 03 reference": "minimax h3 reference",
    "video · minimax h3 – omni reference": "minimax h3 reference",
    "minimax/h3/reference-to-video": "minimax h3 reference",
    "fal-ai/minimax/hailuo-03/reference-to-video": "minimax h3 reference",
    "minimax h3 max": "minimax h3 max i2v",
    "minimax h3 max i2v": "minimax h3 max i2v",
    "minimax h3 max image-to-video": "minimax h3 max i2v",
    "video · minimax h3 max – image-to-video": "minimax h3 max i2v",
    "minimax/h3-max/image-to-video": "minimax h3 max i2v",
    "minimax h3 max turbo": "minimax h3 max turbo i2v",
    "minimax h3 max turbo i2v": "minimax h3 max turbo i2v",
    "h3 max turbo": "minimax h3 max turbo i2v",
    "h3 max turbo i2v": "minimax h3 max turbo i2v",
    "video · h3 max turbo": "minimax h3 max turbo i2v",
    "h3 max turbo — cheap scout, 768p cap.": "minimax h3 max turbo i2v",
    "minimax/h3-max-turbo/image-to-video": "minimax h3 max turbo i2v",
    "minimax h3 max reference": "minimax h3 max reference",
    "minimax h3 max r2v": "minimax h3 max reference",
    "h3 max r2v": "minimax h3 max reference",
    "video · h3 max r2v": "minimax h3 max reference",
    "video · minimax h3 max – r2v": "minimax h3 max reference",
    "minimax/h3-max/reference-to-video": "minimax h3 max reference",
    "gemini omni 1.1 i2v": "gemini omni 1.1 i2v",
    "gemini omni flash 1.1 i2v": "gemini omni 1.1 i2v",
    "gemini omni 1.1 image-to-video": "gemini omni 1.1 i2v",
    "video · gemini omni flash 1.1 – image-to-video": "gemini omni 1.1 i2v",
    "google/gemini-omni-flash/v1.1/image-to-video": "gemini omni 1.1 i2v",
    "gemini omni 1.1 reference": "gemini omni 1.1 reference",
    "gemini omni 1.1 r2v": "gemini omni 1.1 reference",
    "gemini omni flash 1.1 reference": "gemini omni 1.1 reference",
    "video · gemini omni flash 1.1 – reference-to-video": "gemini omni 1.1 reference",
    "google/gemini-omni-flash/v1.1/reference-to-video": "gemini omni 1.1 reference",
    "gemini omni 1.1 edit": "gemini omni 1.1 edit",
    "gemini omni 1.1 v2v": "gemini omni 1.1 edit",
    "gemini omni flash 1.1 edit": "gemini omni 1.1 edit",
    "video · gemini omni flash 1.1 – edit": "gemini omni 1.1 edit",
    "google/gemini-omni-flash/v1.1/edit": "gemini omni 1.1 edit",
    # Alibaba Wan 3.0
    "wan 3.0": "wan 3.0 i2v",
    "wan 3.0 i2v": "wan 3.0 i2v",
    "wan 3.0 image-to-video": "wan 3.0 i2v",
    "video · wan 3.0 – image-to-video": "wan 3.0 i2v",
    "alibaba/wan-3.0/image-to-video": "wan 3.0 i2v",
    "wan 3.0 reference": "wan 3.0 reference",
    "wan 3.0 r2v": "wan 3.0 reference",
    "wan 3.0 reference-to-video": "wan 3.0 reference",
    "video · wan 3.0 – reference-to-video": "wan 3.0 reference",
    "alibaba/wan-3.0/reference-to-video": "wan 3.0 reference",
    # FLUX 3 Video (BFL on fal)
    "flux 3": "flux 3 i2v",
    "flux 3 i2v": "flux 3 i2v",
    "flux 3 image-to-video": "flux 3 i2v",
    "flux 3 image to video": "flux 3 i2v",
    "video · flux 3 – image-to-video": "flux 3 i2v",
    "blackforestlabs/flux-3/image-to-video": "flux 3 i2v",
    "flux 3 first last": "flux 3 first last",
    "flux 3 first→last": "flux 3 first last",
    "flux 3 first-last": "flux 3 first last",
    "flux 3 bridge": "flux 3 first last",
    "video · flux 3 – first→last frame": "flux 3 first last",
    "blackforestlabs/flux-3/first-last-frame-to-video": "flux 3 first last",
    "flux 3 extend": "flux 3 extend",
    "flux 3 extend video": "flux 3 extend",
    "flux 3 v2v": "flux 3 extend",
    "video · flux 3 – extend video": "flux 3 extend",
    "blackforestlabs/flux-3/extend-video": "flux 3 extend",
    "ltx 2.3 quality outpaint": "ltx 2.3 quality outpaint",
    "ltx 2.3 outpaint": "ltx 2.3 quality outpaint",
    "video · ltx 2.3 quality outpaint": "ltx 2.3 quality outpaint",
    "fal-ai/ltx-2.3-quality/outpaint": "ltx 2.3 quality outpaint",
    "h3 max recast": "h3 max recast",
    "minimax h3 max recast": "h3 max recast",
    "video · h3 max recast": "h3 max recast",
    "minimax/h3-max/recast": "h3 max recast",
    "grok imagine 1.5 lite i2v": "grok imagine 1.5 lite i2v",
    "grok imagine 1.5 lite": "grok imagine 1.5 lite i2v",
    "video · grok imagine 1.5 lite – image-to-video": "grok imagine 1.5 lite i2v",
    "xai/grok-imagine-video/v1.5/lite/image-to-video": "grok imagine 1.5 lite i2v",
}


def model_dropdown_choices() -> list[str]:
    """Ordered, grouped labels for the UI dropdown (curated — not the full fal catalog)."""
    labels = ["Auto (default)"]
    # Image group — practical staging defaults first (Flux 2 Pro remains default)
    for key in (
        "flux 2 pro",
        "flux 2 max",
        "flux 3 edit",
        "gpt image 2.5 flare",
        "gpt image 2.5 sunburst",
        "gpt image 2",
        "mai image 2.7",
        "nano banana pro",
        "nano banana 2",
        "qwen image 3.5",
        "qwen image 3",
        "krea 2 large i2i",
        "krea 2 medium i2i",
        "krea 2 medium turbo i2i",
        "seedream 5 pro",
        "flux 2 flex",
        "flux kontext pro",
        "grok imagine 2.0 edit",
        "fibo edit 1.5",
        "muse image edit",
    ):
        spec = IMAGE_EDIT_MODELS.get(key)
        if spec and not spec.hidden:
            labels.append(spec.label)
    # Video V2V edit (camera-lock workflow) + extend
    for key in (
        "ray 3.2 v2v",
        "kling o3 standard edit",
        "kling o3 pro edit",
        "kling o3 4k edit",
        "kling o3 4k reference",
        "flux 3 extend",
        "ltx retake",
        "ltx 2.3 quality outpaint",
        "h3 max recast",
        "grok imagine edit video",
        "gemini omni 1.1 edit",
    ):
        spec = VIDEO_MODELS.get(key)
        if spec and not spec.hidden:
            labels.append(spec.label)
    # Image-to-video (when starting from a still)
    for key in (
        "kling o3 standard i2v",
        "kling o3 pro i2v",
        "kling v3 standard i2v",
        "kling v3 pro i2v",
        "grok imagine 1.5 i2v",
        "grok imagine 1.5 lite i2v",
        "grok imagine 1.5 reference",
        "seedance 2.5 i2v",
        "seedance 2.5 reference",
        "flux 3 i2v",
        "flux 3 first last",
        "minimax h3 i2v",
        "minimax h3 max i2v",
        "minimax h3 max turbo i2v",
        "minimax h3 reference",
        "minimax h3 max reference",
        "gemini omni 1.1 i2v",
        "gemini omni 1.1 reference",
        "wan 3.0 i2v",
        "wan 3.0 reference",
    ):
        spec = VIDEO_MODELS.get(key)
        if spec and not spec.hidden:
            labels.append(spec.label)
    return labels


def _normalize_choice(choice: str | None) -> str:
    if not choice:
        return ""
    raw = choice.strip()
    # strip group prefix for matching
    lower = raw.lower()
    if lower.startswith("image · "):
        lower = lower[len("image · ") :]
    if lower.startswith("video · "):
        lower = lower[len("video · ") :]
    return lower


def resolve_image_edit_model(choice: str | None) -> ImageEditModelSpec | None:
    if not choice:
        return None
    raw = choice.strip()
    if not raw or raw.lower() in ("auto", "auto (default)", "default"):
        return None
    lower = raw.lower()
    if lower in IMAGE_EDIT_MODELS:
        return IMAGE_EDIT_MODELS[lower]
    if lower in _ALIASES and _ALIASES[lower] in IMAGE_EDIT_MODELS:
        return IMAGE_EDIT_MODELS[_ALIASES[lower]]
    norm = _normalize_choice(raw)
    if norm in IMAGE_EDIT_MODELS:
        return IMAGE_EDIT_MODELS[norm]
    if norm in _ALIASES and _ALIASES[norm] in IMAGE_EDIT_MODELS:
        return IMAGE_EDIT_MODELS[_ALIASES[norm]]
    for spec in IMAGE_EDIT_MODELS.values():
        if spec.label.lower() == lower or spec.endpoint.lower() == lower:
            return spec
        # Exact match on label without "Image · " prefix (avoid substring collisions)
        if norm and norm == _normalize_choice(spec.label):
            return spec
    return None


def max_ref_images_for_choice(choice: str | None) -> int:
    """
    How many input stills (primary + optional refs) the selected image model accepts.

    Auto / unknown → 1 (safe single-ref). Region / single-image models stay at 1.
    Single source of truth for Studio + Vision multi-ref caps.
    """
    spec = resolve_image_edit_model(choice)
    if spec is None:
        return 1
    return spec.clamp_ref_images(spec.max_ref_images or 1)


def max_extra_ref_images_for_choice(choice: str | None) -> int:
    """
    Max *extra* reference stills (excluding primary).

    Vision I2I UI/service should use this — not a parallel max_refs table.
    """
    return max(0, max_ref_images_for_choice(choice) - 1)


def resolve_video_model(choice: str | None) -> VideoModelSpec | None:
    if not choice:
        return None
    raw = choice.strip()
    if not raw or raw.lower() in ("auto", "auto (default)", "default"):
        return None
    lower = raw.lower()
    if lower in VIDEO_MODELS:
        return VIDEO_MODELS[lower]
    if lower in _ALIASES and _ALIASES[lower] in VIDEO_MODELS:
        return VIDEO_MODELS[_ALIASES[lower]]
    norm = _normalize_choice(raw)
    if norm in VIDEO_MODELS:
        return VIDEO_MODELS[norm]
    if norm in _ALIASES and _ALIASES[norm] in VIDEO_MODELS:
        return VIDEO_MODELS[_ALIASES[norm]]
    for key, spec in VIDEO_MODELS.items():
        if spec.label.lower() == lower or spec.endpoint.lower() == lower:
            return spec
        # Exact match only — "grok imagine edit" must not match "grok imagine edit video"
        if norm and (norm == key or norm == _normalize_choice(spec.label)):
            return spec
    return None


# Back-compat
def resolve_video_edit_model(choice: str | None) -> VideoModelSpec | None:
    spec = resolve_video_model(choice)
    if spec and spec.task == "video_edit":
        return spec
    # Old callers expecting any video model for "kling edit"
    if spec and spec.task == "image_to_video":
        return None
    return None


def default_image_edit_model() -> ImageEditModelSpec:
    """Auto + image-edit default: Flux 2 Pro (edit)."""
    return IMAGE_EDIT_MODELS["flux 2 pro"]


def default_video_edit_model() -> VideoModelSpec:
    """Auto + V2V default: Kling O3 Standard edit."""
    return VIDEO_MODELS["kling o3 standard edit"]


def default_i2v_model() -> VideoModelSpec:
    return VIDEO_MODELS["kling o3 standard i2v"]


def resolve_job_kind(
    model_choice: str | None,
    *,
    has_image: bool,
    has_video: bool,
) -> str:
    """
    Return: image | video | image_to_video
    """
    # Prefer modality from UI label prefix when present (avoids cross-group collisions)
    raw = (model_choice or "").strip().lower()
    if raw.startswith("image ·"):
        if resolve_image_edit_model(model_choice):
            return "image"
    if raw.startswith("video ·"):
        vspec = resolve_video_model(model_choice)
        if vspec:
            return "image_to_video" if vspec.task == "image_to_video" else "video"

    vspec = resolve_video_model(model_choice)
    if vspec:
        return "image_to_video" if vspec.task == "image_to_video" else "video"
    if resolve_image_edit_model(model_choice):
        return "image"
    # Auto
    if has_video:
        return "video"
    return "image"


def _is_match_source_aspect(value: Any) -> bool:
    if value is None:
        return False
    low = str(value).strip().lower()
    if not low:
        return False
    if low in ("match source", "match"):
        return True
    try:
        from app.aspect_omit import is_aspect_omit_ui_sentinel

        return is_aspect_omit_ui_sentinel(low)
    except Exception:
        return False


def _apply_aspect_ratio_arg(
    args: dict[str, Any],
    notes: list[str],
    *,
    param_name: str | None,
    requested: Any,
    allowed: Sequence[str],
    default: str | None,
    source_image: str | Path | None = None,
    resolution_hint: str | None = None,
) -> None:
    """Set aspect_ratio on args with enum-safe mapping when allowed is non-empty."""
    if not param_name:
        return
    raw = str(requested).strip() if requested is not None and requested != "" else ""
    # "Match source" / empty-with-that-default: omit the field (Muse/Fibo).
    if _is_match_source_aspect(raw) or (
        (not raw or raw.lower() in _ASPECT_PLACEHOLDERS)
        and _is_match_source_aspect(default)
    ):
        args.pop(param_name, None)
        notes.append("aspect_ratio omitted (match source).")
        return
    if allowed:
        # Never treat the UI sentinel as an API enum
        allowed_api = tuple(
            a for a in allowed if not _is_match_source_aspect(a)
        )
        ar, note = resolve_enum_aspect_ratio(
            raw or None,
            allowed=allowed_api or allowed,
            default=default if default and default.lower() not in _ASPECT_PLACEHOLDERS and not _is_match_source_aspect(default) else "1:1",
            source_image=source_image,
            resolution_hint=resolution_hint,
        )
        if _is_match_source_aspect(ar):
            args.pop(param_name, None)
            notes.append("aspect_ratio omitted (match source).")
            return
        args[param_name] = ar
        if note:
            notes.append(note)
        return
    # Freeform / optional: never send placeholder "default"/"auto"
    if not raw or raw.lower() in _ASPECT_PLACEHOLDERS:
        return
    args[param_name] = raw


def build_edit_arguments(
    spec: ImageEditModelSpec,
    *,
    prompt: str,
    image_urls: list[str],
    parameters: dict[str, Any] | None = None,
    source_image_path: str | Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    params = dict(parameters or {})
    notes: list[str] = []
    other = params.get("other") if isinstance(params.get("other"), dict) else {}

    num_raw = params.get("num_images")
    if num_raw is None and other:
        num_raw = other.get("num_images")
    try:
        num = int(num_raw) if num_raw is not None else 1
    except (TypeError, ValueError):
        num = 1
        notes.append(f"Invalid num_images={num_raw!r}; using 1.")
    clamped = spec.clamp_num_images(num)
    if clamped != num:
        notes.append(f"num_images clamped {num} → {clamped} (max {spec.max_num_images}).")
    num = clamped

    args: dict[str, Any] = {"prompt": prompt, **spec.extra_defaults}

    if not image_urls:
        raise ValueError("image_urls is required for image editing.")
    max_refs = spec.clamp_ref_images(len(image_urls))
    if len(image_urls) > max_refs:
        notes.append(
            f"Reference images truncated to {max_refs} "
            f"(model max_ref_images={spec.max_ref_images})."
        )
    urls = list(image_urls[:max_refs])
    if spec.image_field == "image_url":
        args["image_url"] = urls[0]
        if len(image_urls) > 1:
            notes.append("Model accepts a single image; using the first upload only.")
    elif spec.multi_image:
        args[spec.image_field] = urls
    else:
        args[spec.image_field] = [urls[0]]
        if len(image_urls) > 1:
            notes.append("Model accepts a single image; using the first upload only.")

    if spec.num_images_param and spec.max_num_images > 1:
        args[spec.num_images_param] = num

    if spec.aspect_ratio_param:
        ar_req = params.get("aspect_ratio")
        if ar_req is None:
            ar_req = other.get("aspect_ratio")
        if ar_req is None:
            ar_req = spec.default_aspect_ratio
        res_hint = (
            params.get("resolution")
            or params.get("image_size")
            or other.get("resolution")
            or other.get("image_size")
        )
        _apply_aspect_ratio_arg(
            args,
            notes,
            param_name=spec.aspect_ratio_param,
            requested=ar_req,
            allowed=spec.allowed_aspect_ratios,
            default=spec.default_aspect_ratio,
            source_image=source_image_path,
            resolution_hint=str(res_hint) if res_hint is not None else None,
        )

    if spec.resolution_param:
        res_in = params.get("resolution") or other.get("resolution")
        res = spec.clamp_resolution(str(res_in) if res_in else None)
        if (
            res_in
            and res
            and str(res_in).strip().lower() != str(res).strip().lower()
        ):
            notes.append(f"resolution normalized/clamped {res_in!r} → {res}.")
        if res:
            args[spec.resolution_param] = res

    if spec.image_size_param:
        ep = (spec.endpoint or "").lower()
        if "gpt-image-2" in ep:
            size_in = (
                params.get("aspect_ratio")
                or other.get("aspect_ratio")
                or params.get("image_size")
                or other.get("image_size")
                or spec.default_aspect_ratio
                or "auto"
            )
            size_s = str(size_in or "auto").strip()
            allowed_sizes = {
                str(a).lower(): str(a)
                for a in (spec.allowed_aspect_ratios or ())
            }
            args[spec.image_size_param] = (
                allowed_sizes.get(size_s.lower()) or spec.default_aspect_ratio or "auto"
            )
            q_in = (
                params.get("resolution")
                or other.get("resolution")
                or params.get("quality")
                or other.get("quality")
                or spec.default_resolution
                or "high"
            )
            q_allowed = {
                str(a).lower(): str(a)
                for a in (spec.allowed_resolutions or ("auto", "low", "medium", "high"))
            }
            q_s = str(q_in or "high").strip().lower()
            args["quality"] = q_allowed.get(q_s) or spec.default_resolution or "high"
        elif "qwen-image-3.5" in ep or "qwen-image-3" in ep:
            from app.vision_registry import map_t2i_image_size, qwen_t2i_image_size

            asp = str(
                params.get("aspect_ratio")
                or other.get("aspect_ratio")
                or params.get("image_size")
                or other.get("image_size")
                or ""
            )
            res = str(
                params.get("resolution")
                or other.get("resolution")
                or spec.default_resolution
                or "1K"
            )
            enum = map_t2i_image_size(asp) if asp else ""
            if not enum:
                enum = "portrait_16_9"
            args[spec.image_size_param] = qwen_t2i_image_size(enum, res)
            if "qwen-image-3.5" in ep:
                args.pop("negative_prompt", None)
        elif "krea/v2/" in ep and "image-to-image" in ep:
            args.pop("num_images", None)
            args.pop("output_format", None)
            args.pop("resolution", None)
            args.pop("image_size", None)
            args.pop("negative_prompt", None)
            strength_raw = args.get("strength")
            if strength_raw is None:
                args["strength"] = float(spec.extra_defaults.get("strength", 0.99))
            else:
                try:
                    args["strength"] = max(0.0, min(1.0, float(strength_raw)))
                except (TypeError, ValueError):
                    args["strength"] = 0.99
                    notes.append("strength was not a number; using 0.99.")
            args.setdefault("creativity", spec.extra_defaults.get("creativity", "medium"))
        else:
            size = (
                params.get("image_size")
                or other.get("image_size")
                or params.get("resolution")
                or ""
            )
            clamped = spec.clamp_resolution(str(size) if size else None)
            allowed = {str(a).lower(): str(a) for a in (spec.allowed_resolutions or ())}
            if clamped and allowed and str(clamped).lower() not in allowed:
                fallback = spec.default_resolution
                if fallback and str(fallback).lower() in allowed:
                    clamped = allowed[str(fallback).lower()]
                elif allowed:
                    # never send bare "auto" unless the model lists it
                    prefer = (
                        "auto",
                        "auto_2K",
                        "portrait_16_9",
                        "portrait_4_3",
                        "2K",
                        "square_hd",
                        "auto_4K",
                        "4K",
                        "1K",
                    )
                    clamped = next(
                        (allowed[p.lower()] for p in prefer if p.lower() in allowed),
                        next(iter(allowed.values())),
                    )
            args[spec.image_size_param] = str(
                clamped or spec.default_resolution or "auto_2K"
            )

    if spec.output_format_param:
        fmt = (
            params.get("output_format")
            or other.get("output_format")
            or spec.default_output_format
        )
        if fmt:
            args[spec.output_format_param] = str(fmt).lower()

    seed = params.get("seed")
    if seed is None and other:
        seed = other.get("seed")
    if seed is not None and seed != "":
        try:
            args["seed"] = int(seed)
        except (TypeError, ValueError):
            notes.append(f"Ignoring non-integer seed={seed!r}.")

    neg = params.get("negative_prompt")
    if neg is None and other:
        neg = other.get("negative_prompt")
    neg_s = str(neg or "").strip()
    if neg_s:
        args["negative_prompt"] = neg_s

    strength = params.get("strength")
    if strength is None and other:
        strength = other.get("strength")
    if strength is not None and strength != "":
        try:
            args["strength"] = float(strength)
        except (TypeError, ValueError):
            notes.append(f"Ignoring non-numeric strength={strength!r}.")

    ep = (spec.endpoint or "").lower()
    if "fibo-edit-1.5" in ep:
        instr = (prompt or "").strip()
        args.pop("prompt", None)
        n_imgs = 0
        raw_urls = args.get("image_urls")
        if isinstance(raw_urls, list):
            n_imgs = len(raw_urls)
        elif args.get("image_url"):
            n_imgs = 1
        args["instruction"] = _inject_fibo15_image_tags(instr, n_imgs)
        if n_imgs and "<image_1>" in args["instruction"].lower() and (
            "<image_1>" not in instr.lower()
        ):
            notes.append("Labeled refs as <image_1>… in the Fibo Edit 1.5 instruction.")
        args.pop("num_images", None)
        args.pop("output_format", None)
        args.pop("image_size", None)
        args.pop("strength", None)
        args.pop("negative_prompt", None)
        ar = str(args.get("aspect_ratio") or "").strip().lower()
        if n_imgs < 2 or ar in ("", "auto", "default", "match source", "match"):
            args.pop("aspect_ratio", None)
        mask_url = (
            params.get("mask_url")
            or other.get("mask_url")
            or params.get("mask")
            or other.get("mask")
        )
        if mask_url and n_imgs <= 1:
            args["mask_url"] = str(mask_url)
            notes.append("Fibo Edit 1.5: optional mask attached (single-ref only).")
            print(f"[generate] mask_url={args['mask_url']}", flush=True)
        elif mask_url and n_imgs > 1:
            notes.append("Fibo Edit 1.5: mask ignored when more than one reference is sent.")
    elif "fibo-2/edit" in ep or "fibo-edit" in ep:
        instr = (prompt or "").strip()
        args.pop("prompt", None)
        if instr:
            args["instruction"] = instr
        args.pop("num_images", None)
        args.pop("output_format", None)
        args.pop("image_size", None)
        args.pop("strength", None)
        mask_url = (
            params.get("mask_url")
            or other.get("mask_url")
            or params.get("mask")
            or other.get("mask")
        )
        if mask_url:
            args["mask_url"] = str(mask_url)
            notes.append("Fibo Edit: optional mask attached.")
            print(f"[generate] mask_url={args['mask_url']}", flush=True)
    elif "flux-3/edit-image" in ep or "flux-3.1/edit-image" in ep or "flux-3.1/fast/edit-image" in ep:
        # Schema: prompt, image_urls, aspect_ratio (auto ok), resolution, safety, format.
        args.pop("strength", None)
        args.pop("num_images", None)
        args.pop("negative_prompt", None)
        args.pop("image_size", None)
        ar_raw = params.get("aspect_ratio")
        if ar_raw is None:
            ar_raw = other.get("aspect_ratio", spec.default_aspect_ratio or "auto")
        ar_s = str(ar_raw or "auto").strip()
        allowed_ar = {a.lower(): a for a in (spec.allowed_aspect_ratios or FLUX3_IMAGE_ASPECTS)}
        if not ar_s or ar_s.lower() in ("auto", "default", "match source", "match"):
            args["aspect_ratio"] = "auto"
        elif ar_s.lower() in allowed_ar:
            args["aspect_ratio"] = allowed_ar[ar_s.lower()]
        else:
            args["aspect_ratio"] = allowed_ar.get(
                str(spec.default_aspect_ratio or "auto").lower(), "auto"
            )
            notes.append(f"aspect_ratio {ar_s!r} → {args['aspect_ratio']}.")
        res_in = params.get("resolution") or other.get("resolution")
        res = spec.clamp_resolution(str(res_in) if res_in else None)
        if res:
            args["resolution"] = res
    elif any(
        token in ep
        for token in (
            "nano-banana-3/upsample",
            "nano-banana-3/segment",
            "nano-banana-3/layer-decomposition",
            "nano-banana-3/dense-perception",
            "remove-background",
        )
    ):
        args.pop("strength", None)
        args.pop("num_images", None)
        args.pop("negative_prompt", None)
        args.pop("image_size", None)
        if not str(args.get("prompt") or "").strip():
            args.pop("prompt", None)
        if "dense-perception" in ep:
            from app.fal.outputs import clamp_perception_task, clamp_thinking

            task = clamp_perception_task(
                params.get("task")
                if params.get("task") not in (None, "")
                else other.get("task", spec.extra_defaults.get("task")),
            )
            args["task"] = task
            args["thinking_level"] = clamp_thinking(
                params.get("thinking_level")
                if params.get("thinking_level") not in (None, "")
                else other.get(
                    "thinking_level", spec.extra_defaults.get("thinking_level")
                ),
                default="high",
            )
            target = params.get("target")
            if target in (None, ""):
                target = other.get("target")
            if task == "instance_segmentation" and str(target or "").strip():
                args["target"] = str(target).strip()
            else:
                args.pop("target", None)
        if "layer-decomposition" in ep:
            from app.fal.outputs import (
                LAYER_MAX,
                LAYER_MIN,
                clamp_num_layers,
                clamp_thinking,
                layer_descriptions,
            )

            descriptions = layer_descriptions(
                params.get("layers")
                if params.get("layers") not in (None, "")
                else other.get("layers")
            )
            if descriptions and LAYER_MIN <= len(descriptions) <= LAYER_MAX:
                args["layers"] = descriptions
                args.pop("num_layers", None)
                notes.append(
                    f"Using {len(descriptions)} layer descriptions "
                    "(layer 0 is the clean background)."
                )
            else:
                if descriptions:
                    notes.append(
                        "Layer descriptions need 3 to 6 lines, so the layer count is used instead."
                    )
                raw_n = params.get("num_layers")
                if raw_n in (None, ""):
                    raw_n = other.get("num_layers", spec.extra_defaults.get("num_layers"))
                count = clamp_num_layers(raw_n, default=4)
                args["num_layers"] = count
                args.pop("layers", None)
            args["thinking_level"] = clamp_thinking(
                params.get("thinking_level")
                if params.get("thinking_level") not in (None, "")
                else other.get(
                    "thinking_level", spec.extra_defaults.get("thinking_level")
                ),
                default="high",
            )
            # Fal's "auto" drifts. Match the source still when the card says auto.
            ar_now = str(args.get("aspect_ratio") or "").strip().lower()
            if ar_now in ("", "auto"):
                ratio = aspect_ratio_from_image(source_image_path)
                allowed = tuple(
                    a
                    for a in (spec.allowed_aspect_ratios or ())
                    if str(a).strip().lower() not in ("", "auto")
                )
                if ratio is not None and allowed:
                    chosen = nearest_allowed_aspect_ratio(
                        ratio, allowed, fallback="1:1"
                    )
                    args["aspect_ratio"] = chosen
                    notes.append(f"aspect_ratio matched the source still → {chosen}.")
    elif "muse-image-2" in ep:
        args.pop("strength", None)
        args.pop("negative_prompt", None)
        requested = str(
            params.get("aspect_ratio") or other.get("aspect_ratio") or ""
        ).strip().lower()
        if requested in ("", "auto", "match source", "match", "default"):
            args.pop("image_size", None)
            notes.append("image_size omitted so the edit can follow the still.")
    elif "pixelcut/expand" in ep:
        args.pop("prompt", None)
        args.pop("strength", None)
        args.pop("num_images", None)
        args.pop("negative_prompt", None)
        args.pop("image_size", None)
        args.pop("aspect_ratio", None)
        args.pop("resolution", None)
        for side in ("left", "top", "right", "bottom"):
            raw_side = params.get(side)
            if raw_side in (None, ""):
                raw_side = other.get(side, spec.extra_defaults.get(side, 256))
            try:
                pixels = int(raw_side)
            except (TypeError, ValueError):
                pixels = 256
                notes.append(f"{side} was not a whole number; using 256.")
            args[side] = max(0, min(2000, pixels))
        if args["left"] + args["top"] + args["right"] + args["bottom"] <= 0:
            for side in ("left", "top", "right", "bottom"):
                args[side] = 256
            notes.append("Expand needs pixels on at least one side. Using 256 px each side.")
        fmt = str(
            params.get("output_format")
            or other.get("output_format")
            or spec.default_output_format
            or "png"
        ).strip().lower()
        args["output_format"] = "png" if fmt == "png" else "jpeg"
    elif "ideogram/v4.6/layerize" in ep:
        args.pop("strength", None)
        args.pop("num_images", None)
        args.pop("negative_prompt", None)
        args.pop("image_size", None)
        args.pop("aspect_ratio", None)
        args.pop("output_format", None)
        args.pop("seed", None)
        if not str(args.get("prompt") or "").strip():
            args.pop("prompt", None)
        res = str(args.get("resolution") or spec.default_resolution or "auto").strip()
        allowed = {a.lower(): a for a in (spec.allowed_resolutions or ("auto", "1K", "2K"))}
        args["resolution"] = allowed.get(res.lower(), "auto")
    elif "qwen-image-3.5" in ep:
        args.pop("negative_prompt", None)

    return args, notes


def _pin_seconds(spec: VideoModelSpec, raw: Any) -> str:
    return spec.nearest_duration(raw)


def _indexed_keyframes(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = str(item.get("image_url") or "").strip()
        if not url:
            continue
        try:
            index = int(item.get("frame_index"))
        except (TypeError, ValueError):
            continue
        if index < 0:
            continue
        out.append({"image_url": url, "frame_index": index})
    return out


def _build_short_pin_edit_arguments(
    spec: VideoModelSpec,
    *,
    prompt: str,
    video_url: str,
    image_urls: list[str] | None = None,
    parameters: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Ray 3.2 V2V. Source clip required. No 4K and no 30s."""
    params = dict(parameters or {})
    notes: list[str] = []
    other = params.get("other") if isinstance(params.get("other"), dict) else {}
    prompt_out = (prompt or "").strip()
    if not prompt_out:
        raise ValueError("prompt is required for video editing.")
    if not video_url:
        raise ValueError("video_url is required for video editing.")
    stills = [u for u in (image_urls or []) if str(u).strip()]
    dur_in = params.get("duration") or params.get("duration_seconds")
    if dur_in is None:
        dur_in = other.get("duration", other.get("duration_seconds"))
    seconds = _pin_seconds(spec, dur_in)
    res = spec.clamp_resolution(
        str(params.get("resolution") or other.get("resolution") or "")
    )
    args: dict[str, Any] = {"prompt": prompt_out, "video_url": video_url}
    args["duration"] = f"{seconds}s" if not str(seconds).endswith("s") else str(seconds)
    args["resolution"] = res or "540p"
    kfs = _indexed_keyframes(params.get("keyframes") or other.get("keyframes"))
    indexes = params.get("keyframe_indexes") or other.get("keyframe_indexes")
    if kfs:
        args["keyframes"] = [item["image_url"] for item in kfs]
        args["keyframe_indexes"] = [item["frame_index"] for item in kfs]
    elif (
        isinstance(indexes, list)
        and stills
        and len(indexes) == len(stills)
    ):
        args["keyframes"] = stills[:64]
        args["keyframe_indexes"] = [int(i) for i in indexes[:64]]
    elif stills:
        args["start_image_url"] = stills[0]
    notes.append("Ray 3.2 V2V is 5s or 10s only. Longer pin edits use Frame Editor.")
    seed = params.get("seed", other.get("seed"))
    if seed is not None and str(seed).strip() != "":
        try:
            args["seed"] = int(seed)
        except (TypeError, ValueError):
            pass
    return args, notes


def apply_h3_max_middle_frame(
    args: dict[str, Any],
    *,
    endpoint: str | None,
    start_image_url: str | None = None,
    end_image_url: str | None = None,
    middle_image_url: str | None = None,
    middle_frame_time: Any = None,
) -> list[str]:
    """
    Map H3 Max R2V middle-frame fields.

    Fal requires image_url + end_image_url, native 480P or 768P, and
    middle_frame_time strictly between the start and the end of the clip.
    No-op unless a middle image is actually provided (does not change the
    existing reference-image payload).
    """
    ep = (endpoint or "").lower()
    if "minimax/h3-max/reference-to-video" not in ep:
        return []
    middle = str(middle_image_url or "").strip()
    if not middle:
        return []
    notes: list[str] = []
    start = str(start_image_url or args.get("image_url") or "").strip()
    end = str(end_image_url or args.get("end_image_url") or "").strip()
    if not start or not end:
        raise ValueError(
            "H3 Max middle frame needs a start image and an end image "
            "(image_url + end_image_url), plus middle_image_url."
        )
    if middle_frame_time is None or str(middle_frame_time).strip() == "":
        raise ValueError(
            "H3 Max middle frame needs middle_frame_time in seconds, "
            "strictly between the start and the end."
        )
    try:
        t = float(middle_frame_time)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "middle_frame_time must be seconds, strictly between start and end."
        ) from exc
    try:
        dur = float(args.get("duration") if args.get("duration") is not None else 5)
    except (TypeError, ValueError):
        dur = 5.0
    if not (t > 0.0 and t < dur):
        raise ValueError(
            f"middle_frame_time {t:g}s must be strictly between the start (0s) "
            f"and the end ({dur:g}s)."
        )
    res = str(args.get("resolution") or "768P").strip()
    res_u = res.upper()
    if res_u not in ("480P", "768P"):
        raise ValueError(
            "H3 Max middle frame requires native 480P or 768P "
            f"(got {res or 'unset'})."
        )
    args["image_url"] = start
    args["end_image_url"] = end
    args["middle_image_url"] = middle
    args["middle_frame_time"] = t
    args["resolution"] = "480P" if res_u == "480P" else "768P"
    notes.append(
        f"Middle frame at {t:g}s ({args['resolution']}; start + end required)."
    )
    return notes


def _ltx_outpaint_frames(duration_seconds: Any) -> int:
    try:
        secs = float(str(duration_seconds).lower().replace("s", "").strip())
    except (TypeError, ValueError):
        secs = 5.0
    frames = int(round(max(0.0, secs) * 24.0))
    return max(9, min(481, frames))


def build_video_edit_arguments(
    spec: VideoModelSpec,
    *,
    prompt: str,
    video_url: str,
    image_urls: list[str] | None = None,
    parameters: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    if spec.task != "video_edit":
        raise ValueError(f"Model {spec.key} is not a video_edit model.")
    ep = (spec.endpoint or "").lower()
    if ep.endswith("/ray/v3.2/video-to-video"):
        return _build_short_pin_edit_arguments(
            spec,
            prompt=prompt,
            video_url=video_url,
            image_urls=image_urls,
            parameters=parameters,
        )
    params = dict(parameters or {})
    notes: list[str] = []
    other = params.get("other") if isinstance(params.get("other"), dict) else {}
    image_urls = list(image_urls or [])

    prompt_out = (prompt or "").strip()
    if "minimax/h3-max/recast" in ep:
        if not video_url:
            raise ValueError("video_url is required for H3 Max Recast.")
        refs = [str(u).strip() for u in image_urls if str(u).strip()][:4]
        if not refs:
            raise ValueError(
                "H3 Max Recast needs 1–4 reference photos (people, left to right)."
            )
        if len(image_urls) > 4:
            notes.append("Reference photos truncated to 4.")
        res_in = params.get("resolution") or other.get("resolution")
        res = spec.clamp_resolution(str(res_in) if res_in else None) or "1080P"
        args = {
            "video_url": video_url,
            "reference_image_urls": refs,
            "resolution": res,
        }
        if prompt_out:
            args["prompt"] = prompt_out
        seed = params.get("seed", other.get("seed"))
        if seed is not None and str(seed).strip() != "":
            try:
                args["seed"] = int(seed)
            except (TypeError, ValueError):
                notes.append(f"Ignoring non-integer seed={seed!r}.")
        notes.append(
            "Recast keeps source motion, cuts, and audio. "
            "Source 5–30s; no single shot over 15s. Billed on output seconds."
        )
        return args, notes

    if "ltx-2.3-quality/outpaint" in ep:
        if not prompt_out:
            raise ValueError(
                "prompt is required — describe what fills the new margins."
            )
        if not video_url:
            raise ValueError("video_url is required for LTX outpaint.")
        ar_req = params.get("aspect_ratio")
        if ar_req is None:
            ar_req = other.get("aspect_ratio", spec.default_aspect_ratio or "16:9")
        allowed_ar = {a.lower(): a for a in LTX23_OUTPAINT_ASPECTS}
        ar = allowed_ar.get(str(ar_req or "").strip().lower(), "16:9")
        res_in = params.get("resolution") or other.get("output_resolution")
        if res_in is None:
            res_in = other.get("resolution", other.get("output_resolution"))
        res = spec.clamp_resolution(str(res_in) if res_in else None) or "720p"

        def _unit(name: str, default: float) -> float:
            raw = params.get(name)
            if raw is None:
                raw = other.get(name, spec.extra_defaults.get(name, default))
            try:
                return float(raw)
            except (TypeError, ValueError):
                return float(default)

        dur_in = params.get("duration_seconds") or params.get("duration")
        if dur_in is None:
            dur_in = other.get(
                "duration_seconds", other.get("duration", spec.default_duration)
            )
        gen = params.get("generate_audio")
        if gen is None:
            gen = other.get("generate_audio", spec.default_generate_audio)
        args = {
            "prompt": prompt_out,
            "video_url": video_url,
            "aspect_ratio": ar,
            "output_resolution": res,
            "source_scale": _unit("source_scale", 1.0),
            "video_strength": _unit("video_strength", 1.0),
            "num_frames": _ltx_outpaint_frames(dur_in),
            "generate_audio": bool(gen if gen is not None else True),
        }
        seed = params.get("seed", other.get("seed"))
        if seed is not None and str(seed).strip() != "":
            try:
                args["seed"] = int(seed)
            except (TypeError, ValueError):
                notes.append(f"Ignoring non-integer seed={seed!r}.")
        notes.append(
            "Outpaint side-fill: prompt describes the new margins. "
            f"{args['num_frames']} frames @ {res} {ar}."
        )
        return args, notes

    if not prompt_out:
        raise ValueError("prompt is required for video editing.")
    if not video_url:
        raise ValueError("video_url is required for video editing.")

    # LTX Retake: segment rewrite — different payload than Kling V2V
    if "ltx" in spec.endpoint and "retake" in spec.endpoint:
        dur_in = params.get("duration_seconds") or params.get("duration")
        if dur_in is None:
            dur_in = other.get("duration_seconds", other.get("duration"))
        dur = spec.clamp_duration(dur_in) or spec.default_duration or "5"
        start = params.get("start_time")
        if start is None:
            start = other.get("start_time", spec.extra_defaults.get("start_time", 0.0))
        try:
            start_f = float(start)
        except (TypeError, ValueError):
            start_f = 0.0
        args: dict[str, Any] = {
            "video_url": video_url,
            "prompt": prompt_out,
            "start_time": max(0.0, start_f),
            "duration": float(dur),
            "retake_mode": str(
                other.get("retake_mode")
                or spec.extra_defaults.get("retake_mode")
                or "replace_audio_and_video"
            ),
        }
        if image_urls:
            notes.append("LTX Retake ignores reference stills (prompt + video segment only).")
        return args, notes

    if image_urls and spec.auto_image_refs_in_prompt:
        missing_tags = []
        for i in range(1, min(len(image_urls), spec.max_ref_images) + 1):
            tag = f"@Image{i}"
            if tag.lower() not in prompt_out.lower():
                missing_tags.append(tag)
        if missing_tags:
            ref_hint = (
                f" Use {', '.join(missing_tags)} as visual reference "
                f"for appearance/style of the edited result."
            )
            prompt_out = prompt_out.rstrip(".") + "." + ref_hint
            notes.append(f"Injected reference tags into prompt: {', '.join(missing_tags)}.")

    # Seedance reference-to-video V2V: video_urls[] + optional image_urls[]
    if "seedance" in spec.key and "reference-to-video" in spec.endpoint:
        if "@video1" not in prompt_out.lower() and "[video1]" not in prompt_out.lower():
            prompt_out = (
                prompt_out.rstrip(".")
                + ". Preserve camera motion and timing from @Video1."
            )
            notes.append("Injected @Video1 motion-lock tag into Seedance prompt.")
        args = {
            "prompt": prompt_out,
            "video_urls": [video_url],
            **spec.extra_defaults,
        }
        if image_urls:
            refs = image_urls[: spec.max_ref_images]
            args["image_urls"] = refs
        # Duration / resolution / aspect below (shared)
    else:
        # O3 prompts often reference @Video1
        if "@video1" not in prompt_out.lower() and "video" in spec.endpoint:
            pass  # optional; don't force

        args = {
            "prompt": prompt_out,
            spec.video_field: video_url,
            **spec.extra_defaults,
        }

        if spec.image_field and image_urls:
            refs = image_urls[: spec.max_ref_images]
            if len(image_urls) > spec.max_ref_images:
                notes.append(f"Reference images truncated to {spec.max_ref_images}.")
            if spec.multi_image:
                args[spec.image_field] = refs
            else:
                args[spec.image_field] = refs[0]

    if spec.keep_audio_param:
        keep = params.get("keep_audio")
        if keep is None:
            keep = other.get("keep_audio", spec.default_keep_audio)
        args[spec.keep_audio_param] = bool(keep)

    # Aspect: provisional set for models with param; apply_aspect_policy is last word
    ar_req = params.get("aspect_ratio")
    if ar_req is None:
        ar_req = other.get("aspect_ratio")
    if ar_req is None:
        ar_req = spec.default_aspect_ratio
    if spec.aspect_ratio_param and ar_req is not None:
        args[spec.aspect_ratio_param] = ar_req

    if spec.duration_param:
        dur_in = params.get("duration_seconds") or params.get("duration")
        if dur_in is None:
            dur_in = other.get("duration_seconds", other.get("duration"))
        raw_dur = str(dur_in).strip().lower() if dur_in is not None else ""
        if raw_dur == "auto" and any(
            str(a).lower() == "auto" for a in (spec.allowed_durations or ())
        ):
            args[spec.duration_param] = "auto"
        else:
            dur = spec.clamp_duration(dur_in)
            if dur is not None:
                if dur_in is not None and str(dur_in).strip() not in (dur, f"{dur}s"):
                    notes.append(f"duration normalized/clamped {dur_in!r} → {dur}s.")
                if spec.duration_as_int and dur != "auto":
                    try:
                        args[spec.duration_param] = int(dur)
                    except (TypeError, ValueError):
                        args[spec.duration_param] = dur
                else:
                    args[spec.duration_param] = dur

    if spec.generate_audio_param:
        gen = params.get("generate_audio")
        if gen is None:
            gen = other.get("generate_audio", spec.default_generate_audio)
        args[spec.generate_audio_param] = bool(gen)

    if spec.resolution_param:
        res_in = params.get("resolution") or other.get("resolution")
        res = spec.clamp_resolution(str(res_in) if res_in is not None else None)
        if res:
            if res.lower() == "4k":
                res = "4k"
            args[spec.resolution_param] = res
            if res_in and str(res_in).strip().lower() != str(res).lower():
                notes.append(f"resolution normalized {res_in!r} → {res}.")

    if image_urls and not spec.image_field:
        notes.append(
            f"{spec.label} uses prompt + video only; reference stills are not sent to the API."
        )

    from app.aspect_omit import (
        apply_aspect_policy,
        aspect_omit_note,
        endpoint_omits_aspect_ratio,
    )

    before = "aspect_ratio" in args
    args = apply_aspect_policy(
        args,
        endpoint=spec.endpoint,
        mode=spec.task,
        requested=ar_req,
    )
    if before and "aspect_ratio" not in args and endpoint_omits_aspect_ratio(
        spec.endpoint
    ):
        notes.append(aspect_omit_note(spec.endpoint))

    from app.aspect_omit import sanitize_seedance_r2v_arguments
    from app.kling_elements import apply_kling_extras

    args = sanitize_seedance_r2v_arguments(args, endpoint=spec.endpoint)
    args, kling_notes = apply_kling_extras(args, params, spec=spec)
    notes.extend(kling_notes)
    return args, notes


def build_i2v_arguments(
    spec: VideoModelSpec,
    *,
    prompt: str,
    image_url: str,
    parameters: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    if spec.task != "image_to_video":
        raise ValueError(f"Model {spec.key} is not an image_to_video model.")
    params = dict(parameters or {})
    notes: list[str] = []
    other = params.get("other") if isinstance(params.get("other"), dict) else {}

    # Multi-ref / omni reference-to-video (H3, Grok Imagine 1.5 R2V, …)
    is_ref_r2v = bool(spec.ref_image_field) and "reference-to-video" in (
        spec.endpoint or ""
    )
    if not image_url and not is_ref_r2v:
        raise ValueError("Start-frame image is required for image-to-video.")

    # Extra image URLs (multi-ref) from parameters
    extra_imgs = (
        params.get("image_urls")
        or other.get("image_urls")
        or params.get("reference_image_urls")
        or other.get("reference_image_urls")
        or []
    )
    if isinstance(extra_imgs, str):
        extra_imgs = [extra_imgs]
    extra_imgs = [str(u) for u in extra_imgs if u]

    # --- Image field(s) ---
    if is_ref_r2v:
        img_field = spec.ref_image_field or "reference_image_urls"
        all_imgs: list[str] = []
        if image_url:
            all_imgs.append(image_url)
        for u in extra_imgs:
            if u not in all_imgs:
                all_imgs.append(u)
        cap_i = max(1, int(spec.max_ref_images or 9))
        args: dict[str, Any] = {**spec.extra_defaults}
        if all_imgs:
            args[img_field] = all_imgs[:cap_i]
    elif spec.i2v_image_field in ("image_urls",) or (
        "reference-to-video" in spec.endpoint and spec.multi_image
    ):
        imgs = [image_url] if image_url else []
        for u in extra_imgs:
            if u not in imgs:
                imgs.append(u)
        args = {
            "image_urls": imgs[: max(1, int(spec.max_ref_images or 9))],
            **spec.extra_defaults,
        }
    else:
        args = {
            spec.i2v_image_field: image_url,
            **spec.extra_defaults,
        }

    prompt_out = (prompt or "").strip()
    if prompt_out:
        style = (spec.prompt_citation_style or "at").lower()
        # Inject citation for multi-ref / omni when missing
        if (
            spec.auto_image_refs_in_prompt
            and (
                is_ref_r2v
                or ("seedance" in spec.key and "reference" in spec.key)
            )
        ):
            low = prompt_out.lower()
            if style == "image_ref":
                # Gemini Omni Flash 1.1 R2V: <IMAGE_REF_0>, <VIDEO_REF_0>
                if "<image_ref_0>" not in low and "<video_ref_0>" not in low:
                    n_img = 0
                    n_vid = 0
                    for fk in (spec.ref_image_field, "image_urls", "reference_image_urls"):
                        if fk and isinstance(args.get(fk), list):
                            n_img = max(n_img, len(args[fk]))
                    for fk in (spec.ref_video_field, "reference_video_urls"):
                        if fk and isinstance(args.get(fk), list):
                            n_vid = max(n_vid, len(args[fk]))
                    pending_v = (
                        params.get("reference_video_urls")
                        or other.get("reference_video_urls")
                        or params.get("video_urls")
                        or other.get("video_urls")
                        or []
                    )
                    if isinstance(pending_v, str):
                        pending_v = [pending_v]
                    n_vid = max(n_vid, len([u for u in pending_v if u]))
                    n_img = max(1 if (image_url or extra_imgs) else 0, n_img)
                    tags = [f"<IMAGE_REF_{i}>" for i in range(min(n_img, 8))]
                    tags.extend(f"<VIDEO_REF_{i}>" for i in range(min(n_vid, 3)))
                    if tags:
                        prompt_out = (
                            prompt_out.rstrip(".")
                            + f". Use {', '.join(tags)} as reference(s)."
                        )
                        notes.append("Injected <IMAGE_REF_n> / <VIDEO_REF_n> tags into prompt.")
            elif style == "angle":
                # Grok Imagine 1.5 R2V: <IMAGE_0>, <IMAGE_1>, …
                if "<image_0>" not in low and "<image0>" not in low:
                    n_refs = 0
                    for fk in (
                        spec.ref_image_field,
                        "reference_image_urls",
                        "image_urls",
                    ):
                        if fk and isinstance(args.get(fk), list):
                            n_refs = max(n_refs, len(args[fk]))
                    n_refs = max(1, n_refs)
                    tags = ", ".join(f"<IMAGE_{i}>" for i in range(min(n_refs, 7)))
                    prompt_out = (
                        prompt_out.rstrip(".")
                        + f". Use {tags} as visual reference(s) for subject and style."
                    )
                    notes.append("Injected <IMAGE_n> reference tags into prompt.")
            elif style == "plain":
                if "image 1" not in low and "video 1" not in low:
                    prompt_out = (
                        prompt_out.rstrip(".")
                        + ". Use Image 1 as the primary subject/style reference"
                        + (
                            "; Video 1 for camera path / motion only"
                            if (
                                params.get("video_urls")
                                or other.get("video_urls")
                                or params.get("reference_video_urls")
                                or other.get("reference_video_urls")
                            )
                            else ""
                        )
                        + "."
                    )
                    notes.append("Injected Image 1 citation into prompt.")
            elif (
                "@image1" not in low
                and "[image1]" not in low
            ):
                prompt_out = (
                    prompt_out.rstrip(".")
                    + ". Use @Image1 as the primary visual reference for appearance and layout."
                )
                notes.append("Injected @Image1 reference tag into prompt.")
        args["prompt"] = prompt_out
    elif is_ref_r2v:
        raise ValueError("Reference-to-video needs a prompt.")

    if spec.duration_param:
        dur_in = params.get("duration_seconds") or params.get("duration")
        if dur_in is None:
            dur_in = other.get("duration_seconds", other.get("duration"))
        # Pass through "auto" when allowed (Seedance)
        raw_dur = str(dur_in).strip().lower() if dur_in is not None else ""
        if raw_dur == "auto" and any(
            str(a).lower() == "auto" for a in (spec.allowed_durations or ())
        ):
            args[spec.duration_param] = "auto"
        else:
            dur = spec.clamp_duration(dur_in)
            if dur is not None:
                if spec.duration_as_int and dur != "auto":
                    try:
                        args[spec.duration_param] = int(dur)
                    except (TypeError, ValueError):
                        args[spec.duration_param] = dur
                else:
                    args[spec.duration_param] = dur

    if spec.generate_audio_param:
        gen = params.get("generate_audio")
        if gen is None:
            gen = other.get("generate_audio", spec.default_generate_audio)
        args[spec.generate_audio_param] = bool(gen)

    if spec.resolution_param:
        res_in = params.get("resolution") or other.get("resolution")
        res = spec.clamp_resolution(str(res_in) if res_in is not None else None)
        if res:
            # Normalize 4K casing for Seedance (API uses "4k"); H3 uses "2K"
            if res.lower() == "4k":
                res = "4k"
            elif res.lower() == "2k":
                res = "2K"
            args[spec.resolution_param] = res

    # Provisional aspect for models with a param; unified policy is last word below
    ar_req_i2v = params.get("aspect_ratio")
    if ar_req_i2v is None:
        ar_req_i2v = other.get("aspect_ratio")
    if ar_req_i2v is None:
        ar_req_i2v = spec.default_aspect_ratio
    if spec.aspect_ratio_param and ar_req_i2v is not None:
        args[spec.aspect_ratio_param] = ar_req_i2v

    # Image role: start_frame (layout lock) vs identity_ref (likeness only)
    image_role = (
        params.get("image_role")
        or other.get("image_role")
        or params.get("i2v_image_role")
        or other.get("i2v_image_role")
        or "start_frame"
    )
    role_low = str(image_role or "start_frame").strip().lower()
    if role_low in ("identity", "identity_ref", "character", "character_ref"):
        notes.append("I2V image role: character / identity ref (freer framing).")
        p = (args.get("prompt") or "").strip()
        if p and "identity" not in p.lower() and "likeness" not in p.lower():
            args["prompt"] = (
                p.rstrip(".")
                + ". Use the reference image for character likeness / identity only; "
                "freer framing and action — do not treat the plate as a locked "
                "opening frame or preserve exact composition."
            )
    elif role_low in ("start", "start_frame", "first_frame", "layout"):
        notes.append("I2V image role: start frame (layout lock).")

    end = params.get("end_image_url") or other.get("end_image_url")
    end_ok = bool(
        spec.supports_end_frame
        or getattr(spec, "requires_end_frame", False)
        or "hailuo" in spec.endpoint
        or "minimax/h3" in spec.endpoint
        or "first-last-frame" in (spec.endpoint or "")
    )
    if end and end_ok:
        args["end_image_url"] = str(end)
    elif getattr(spec, "requires_end_frame", False) or "first-last-frame" in (
        spec.endpoint or ""
    ):
        raise ValueError(
            f"{spec.label} needs both a start still and an end still "
            "(first→last frame)."
        )

    middle_url = params.get("middle_image_url") or other.get("middle_image_url")
    middle_t = params.get("middle_frame_time")
    if middle_t is None:
        middle_t = other.get("middle_frame_time")
    start_for_middle = image_url
    if not start_for_middle:
        packed = args.get(spec.ref_image_field or "reference_image_urls")
        if isinstance(packed, list) and packed:
            start_for_middle = str(packed[0])
    notes.extend(
        apply_h3_max_middle_frame(
            args,
            endpoint=spec.endpoint,
            start_image_url=start_for_middle,
            end_image_url=str(end) if end else args.get("end_image_url"),
            middle_image_url=str(middle_url) if middle_url else None,
            middle_frame_time=middle_t,
        )
    )

    # Reference videos (Seedance video_urls or H3 reference_video_urls)
    vrefs = (
        params.get("reference_video_urls")
        or other.get("reference_video_urls")
        or params.get("video_urls")
        or other.get("video_urls")
    )
    if vrefs and "reference-to-video" in spec.endpoint:
        if isinstance(vrefs, str):
            vrefs = [vrefs]
        vlist = [str(u) for u in vrefs if u]
        cap_v = max(1, int(spec.max_ref_videos or 3))
        vfield = spec.ref_video_field or "video_urls"
        if vlist:
            args[vfield] = vlist[:cap_v]

    # Reference audio (H3 only)
    arefs = (
        params.get("reference_audio_urls")
        or other.get("reference_audio_urls")
        or params.get("audio_urls")
        or other.get("audio_urls")
    )
    if arefs and spec.ref_audio_field:
        if isinstance(arefs, str):
            arefs = [arefs]
        alist = [str(u) for u in arefs if u]
        cap_a = max(1, int(spec.max_ref_audios or 3))
        if alist:
            args[spec.ref_audio_field] = alist[:cap_a]

    # Combined file cap (H3: ≤12)
    if spec.max_total_refs and int(spec.max_total_refs) > 0:
        total = 0
        for fk in (
            spec.ref_image_field,
            spec.ref_video_field,
            spec.ref_audio_field,
            "image_urls",
            "video_urls",
        ):
            if fk and isinstance(args.get(fk), list):
                total += len(args[fk])
        if total > int(spec.max_total_refs):
            notes.append(
                f"Reference pack exceeds {spec.max_total_refs} files — trim images/videos/audio."
            )

    # Ref R2V needs at least one image (H3 also allows video-only)
    if is_ref_r2v:
        has_i = bool(args.get(spec.ref_image_field or "reference_image_urls"))
        has_v = bool(
            args.get(spec.ref_video_field or "reference_video_urls")
            or args.get("video_urls")
        )
        if not has_i and not has_v:
            raise ValueError(
                "Reference-to-video needs at least one reference still"
                + (" or motion clip." if spec.ref_video_field else ".")
            )
        if args.get(spec.ref_audio_field) and not has_i and not has_v:
            raise ValueError(
                "Reference audio must accompany an image or video reference."
            )

    if getattr(spec, "native_stereo_audio", False):
        notes.append("Native stereo / generated audio on output (no toggle).")

    from app.aspect_omit import (
        apply_aspect_policy,
        aspect_omit_note,
        endpoint_omits_aspect_ratio,
    )

    before_ar = "aspect_ratio" in args
    args = apply_aspect_policy(
        args,
        endpoint=spec.endpoint,
        mode="image_to_video",
        requested=ar_req_i2v,
    )
    if before_ar and "aspect_ratio" not in args and endpoint_omits_aspect_ratio(
        spec.endpoint
    ):
        notes.append(aspect_omit_note(spec.endpoint))
    elif not before_ar and "aspect_ratio" not in args and endpoint_omits_aspect_ratio(
        spec.endpoint
    ):
        notes.append(aspect_omit_note(spec.endpoint))

    seed = params.get("seed")
    if seed is None:
        seed = other.get("seed")
    if seed is not None and seed != "":
        try:
            args["seed"] = int(seed)
        except (TypeError, ValueError):
            notes.append(f"Ignoring non-integer seed={seed!r}.")

    neg = params.get("negative_prompt")
    if neg is None:
        neg = other.get("negative_prompt")
    neg_s = str(neg or "").strip()
    ep = (spec.endpoint or "").lower()
    if neg_s and "seedance" not in ep and not is_wan30_endpoint(ep):
        args["negative_prompt"] = neg_s

    from app.aspect_omit import sanitize_seedance_r2v_arguments
    from app.kling_elements import apply_kling_extras

    args = sanitize_seedance_r2v_arguments(args, endpoint=spec.endpoint)
    args, kling_notes = apply_kling_extras(args, params, spec=spec)
    notes.extend(kling_notes)
    args = apply_wan30_payload(args, endpoint=spec.endpoint)
    return args, notes


def catalog_for_enhance() -> dict[str, dict]:
    """MODEL_CATALOG-style dict for the Grok system prompt."""
    out: dict[str, dict] = {}
    for key, spec in IMAGE_EDIT_MODELS.items():
        out[key] = {
            "label": spec.label,
            "modality": "image",
            "provider": "fal.ai",
            "fal_endpoint": spec.endpoint,
            "tasks": ["image_edit"],
            "max_resolution": spec.max_resolution,
            "max_num_images": spec.max_num_images,
            "notes": spec.notes,
        }
    for key, spec in VIDEO_MODELS.items():
        if key == "kling edit":  # skip alias duplicate
            continue
        out[key] = {
            "label": spec.label,
            "modality": "video",
            "provider": "fal.ai",
            "fal_endpoint": spec.endpoint,
            "tasks": [spec.task],
            "max_duration_seconds": spec.max_duration_seconds,
            "notes": spec.notes,
        }
    return out


def _install_phase2_edits() -> None:
    from app.catalog_additions import install_image_edits

    install_image_edits(IMAGE_EDIT_MODELS)


_install_phase2_edits()
