"""
Creative Vision model registry — T2I, I2I, T2V, I2V, bridge.

Cinematic invention only (not listing camera-lock staging). Costs are
intentionally conservative ballparks — show them before generate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

VisionMode = Literal[
    "text_to_image",
    "image_to_image",
    "reference_to_image",  # R2I — build still from identity/style/prop refs
    "text_to_video",
    "image_to_video",
    "reference_to_video",  # R2V — multi identity / omni refs (not start-frame lock)
    "video_to_video",  # V2V — source clip + prompt (align with Studio)
    "bridge",
    "extend",
]

# UI pill rows (aligned with Studio naming: T2I/I2I/R2I · I2V/T2V/R2V/V2V)
VISION_IMAGE_PILLS: tuple[tuple[str, str], ...] = (
    ("text_to_image", "Text→Image"),
    ("image_to_image", "Image→Image"),
    ("reference_to_image", "R2I"),
)
VISION_VIDEO_PILLS: tuple[tuple[str, str], ...] = (
    ("text_to_video", "Text→Video"),
    ("image_to_video", "Image→Video"),
    ("reference_to_video", "R2V"),
    ("video_to_video", "V2V"),
    ("bridge", "Bridge/Connect"),
    ("extend", "Extend Video"),
)


@dataclass(frozen=True)
class VisionModelSpec:
    key: str
    label: str
    mode: VisionMode
    endpoint: str
    # Flat estimate for default duration (shown when no length yet)
    cost_estimate_usd: float
    notes: str = ""
    cost_per_second: float | None = None
    # e.g. {"720p": 0.17, "1080p": 0.29} — overrides flat cost_per_second by res
    cost_per_second_by_resolution: dict[str, float] = field(default_factory=dict)
    # Still models: exact USD per image by resolution or size preset. Skips the
    # generic 2K/4K multipliers when set.
    still_cost_by_resolution: dict[str, float] = field(default_factory=dict)
    # Kling edit: bill output + max(input, output), at least 2× output.
    # Unknown input length is treated as equal to the output.
    bill_input_like_output: bool = False
    # Extend models whose file is only the new seconds. The UI can stitch it
    # onto the source clip.
    returns_new_segment: bool = False
    # Extra dollars per second of the source clip (Happy Wan, Grok extend).
    input_cost_per_second: float | None = None
    input_cost_per_second_by_resolution: dict[str, float] = field(default_factory=dict)
    # When fal quotes a lower rate with audio off, or a higher rate with audio on
    # and the stored per-second price is the audio-off default.
    cost_per_second_audio_off: float | None = None
    cost_per_second_audio_off_by_resolution: dict[str, float] = field(default_factory=dict)
    cost_per_second_audio_on_by_resolution: dict[str, float] = field(default_factory=dict)
    # Checkbox starts on unless this is false (PixVerse audio defaults off).
    default_generate_audio: bool = True
    # FLUX 3 draft workflow
    draft_endpoint: str | None = None
    enhance_endpoint: str | None = None
    cost_per_second_draft: float | None = None
    # Duration API shape
    duration_param: str = "duration"
    duration_choices: tuple[str, ...] = ("4s", "6s", "8s")
    default_duration: str = "8s"
    # Aspect
    aspect_choices: tuple[str, ...] = ("16:9", "9:16")
    default_aspect: str = "16:9"
    resolution_choices: tuple[str, ...] = ("720p", "1080p")
    default_resolution: str = "720p"
    supports_audio: bool = True
    supports_negative: bool = True
    # Reference stills: T2V reference pack size, or I2I max *extra* refs (0 = primary only)
    max_refs: int = 0
    # Bridge: first + last frame field names
    first_frame_field: str = "first_frame_url"
    last_frame_field: str = "last_frame_url"
    # I2V start frame / I2I source field
    image_field: str = "image_url"
    # Extend / V2V-style: source clip field
    video_field: str = "video_url"
    # I2V optional end frame (e.g. Hailuo / MiniMax H3) — hide UI when False
    supports_end_frame: bool = False
    # Dedicated first→last endpoints require both frames
    requires_end_frame: bool = False
    # Omni reference-to-video (MiniMax H3): images + videos + audio
    omni_reference: bool = False
    max_ref_videos: int = 0
    max_ref_audios: int = 0
    max_total_refs: int = 0  # 0 = no combined cap; H3 = 12
    # Duration sent as integer seconds (H3) vs string enums
    duration_as_int: bool = False
    # Native stereo always on output — hide generate_audio; show note in UI
    native_stereo_audio: bool = False
    # Prompt citation: "plain" → Image 1 / Video 1; "at" → @Image1
    prompt_citation_style: str = ""
    # Image→Image: key into fal IMAGE_EDIT_MODELS for build_edit_arguments
    edit_model_key: str = ""
    # Show strength slider when True (passed if API accepts)
    supports_strength: bool = False
    # Max images per single fal call (T2I multi-variant). UI may request more
    # and vision_service will run sequential calls when needed.
    max_num_images: int = 1
    # Never send aspect_ratio (e.g. FLUX 3 I2V — frame follows the still)
    omit_aspect_ratio: bool = False
    extra_defaults: dict[str, Any] = field(default_factory=dict)
    # Keep callable via resolve; omit from default dropdowns
    hidden: bool = False
    supports_elements: bool = False
    max_elements: int = 0
    element_allows_video: bool = False
    supports_multi_prompt: bool = False
    max_multi_prompt: int = 0
    # Optional mask_url on the fal edit schema (typically single-ref only).
    supports_mask: bool = False
    supports_region_boxes: bool = False


# UI sentinel when aspect follows the still (disabled control)
ASPECT_FOLLOWS_STILL = "Follows still"


# UI batch cap for still multi-variant generate (Phase 2)
VISION_BATCH_MAX = 4


# Friendly aspect labels for Flux / Seedream image_size enums
T2I_ASPECT_CHOICES: tuple[str, ...] = (
    "16:9 landscape",
    "9:16 portrait",
    "4:3 landscape",
    "3:4 portrait",
    "1:1 square",
    "1:1 square HD",
)

# Flux 2 Pro / Flex / Max T2I — fal image_size enums (not friendly labels)
FLUX_T2I_IMAGE_SIZES: tuple[str, ...] = (
    "landscape_16_9",
    "landscape_4_3",
    "square_hd",
    "square",
    "portrait_4_3",
    "portrait_16_9",
)
FLUX_T2I_QUALITY: tuple[str, ...] = ("1K", "~2K (4MP max)")

GPT_IMAGE_SIZES: tuple[str, ...] = (
    "landscape_16_9",
    "landscape_4_3",
    "square_hd",
    "square",
    "portrait_4_3",
    "portrait_16_9",
    "auto",
)
GPT_IMAGE_QUALITY: tuple[str, ...] = ("auto", "low", "medium", "high")
GPT_IMAGE_25_QUALITY: tuple[str, ...] = ("auto", "low", "medium", "high", "xhigh", "max")
GPT_IMAGE_25_BACKGROUND: tuple[str, ...] = ("auto", "transparent", "opaque")

_FLUX_T2I_PRESET_PX: dict[str, tuple[int, int]] = {
    "landscape_16_9": (1024, 576),
    "landscape_4_3": (1024, 768),
    "square_hd": (1024, 1024),
    "square": (1024, 1024),
    "portrait_4_3": (768, 1024),
    "portrait_16_9": (576, 1024),
}

# Nano Banana family uses colon aspect ratios (+ resolution on 2/Pro)
T2I_NANO_ASPECT_CHOICES: tuple[str, ...] = (
    "auto",
    "21:9",
    "16:9",
    "3:2",
    "4:3",
    "5:4",
    "1:1",
    "4:5",
    "3:4",
    "2:3",
    "9:16",
    "4:1",
    "1:4",
    "8:1",
    "1:8",
)

T2I_NANO2_RES_CHOICES: tuple[str, ...] = ("0.5K", "1K", "2K", "4K")
T2I_NANO_PRO_RES_CHOICES: tuple[str, ...] = ("1K", "2K", "4K")

# Seedream: image_size presets (+ auto 2K/4K where supported)
T2I_SEEDREAM_ASPECT_CHOICES: tuple[str, ...] = (
    "16:9 landscape",
    "9:16 portrait",
    "4:3 landscape",
    "3:4 portrait",
    "1:1 square",
    "1:1 square HD",
    "Auto 2K",
    "Auto 4K",
)

_T2I_ASPECT_TO_IMAGE_SIZE: dict[str, str] = {
    "16:9 landscape": "landscape_16_9",
    "9:16 portrait": "portrait_16_9",
    "4:3 landscape": "landscape_4_3",
    "3:4 portrait": "portrait_4_3",
    "1:1 square": "square",
    "1:1 square hd": "square_hd",
    "landscape_16_9": "landscape_16_9",
    "portrait_16_9": "portrait_16_9",
    "landscape_4_3": "landscape_4_3",
    "portrait_4_3": "portrait_4_3",
    "square": "square",
    "square_hd": "square_hd",
    "auto 2k": "auto_2K",
    "auto 4k": "auto_4K",
    "auto 1k": "auto_1K",
    "auto_2k": "auto_2K",
    "auto_4k": "auto_4K",
    "auto_1k": "auto_1K",
    "auto 1.5k": "auto_1.5K",
    "auto_1.5k": "auto_1.5K",
}


_QWEN_2K_SIZE: dict[str, dict[str, int]] = {
    "landscape_16_9": {"width": 2048, "height": 1152},
    "portrait_16_9": {"width": 1152, "height": 2048},
    "landscape_4_3": {"width": 2048, "height": 1536},
    "portrait_4_3": {"width": 1536, "height": 2048},
    "square_hd": {"width": 2048, "height": 2048},
    "square": {"width": 2048, "height": 2048},
}


def qwen_t2i_image_size(size_enum: str, resolution: str | None) -> str | dict[str, int]:
    """1K uses Flux-style enums; 2K uses explicit 2048-capped dimensions."""
    if (resolution or "").strip().lower() in ("2k", "2048"):
        return _QWEN_2K_SIZE.get(size_enum, {"width": 2048, "height": 1152})
    return size_enum


_VIDEO_SIZE_TOKENS: frozenset[str] = frozenset(
    {"360p", "480p", "540p", "720p", "1080p", "1440p", "2160p"}
)
_QUALITY_SIZE_TOKENS: frozenset[str] = frozenset({"0.5k", "1k", "2k", "4k"})

# Image-edit ladders (never inherit VisionModelSpec video 720p/1080p defaults)
FLUX_EDIT_RESOLUTIONS: tuple[str, ...] = ("auto",)
SEEDREAM_EDIT_RESOLUTIONS: tuple[str, ...] = (
    "auto_2K",
    "auto_4K",
    "square_hd",
    "landscape_16_9",
    "portrait_16_9",
)
NANO_PRO_EDIT_RESOLUTIONS: tuple[str, ...] = ("1K", "2K")


def map_t2i_image_size(aspect_label: str | None) -> str:
    """Map UI aspect label → fal image_size enum (Flux / Seedream)."""
    raw = (aspect_label or "").strip().lower()
    if not raw:
        return "landscape_16_9"
    compact = raw.replace(" ", "")
    # Video / quality tokens are not image_size enums — never 720p → landscape_16_9.
    if compact in _VIDEO_SIZE_TOKENS or compact in _QUALITY_SIZE_TOKENS:
        return ""
    if raw in ("match source", "match", "auto", "default"):
        return ""
    if raw in _T2I_ASPECT_TO_IMAGE_SIZE:
        return _T2I_ASPECT_TO_IMAGE_SIZE[raw]
    # Bare ratios (Scenes / simple pickers) + HD square
    bare = raw.replace(" ", "")
    if "hd" in raw and ("1:1" in bare or "square" in raw):
        return "square_hd"
    bare_map = {
        "16:9": "landscape_16_9",
        "9:16": "portrait_16_9",
        "4:3": "landscape_4_3",
        "3:4": "portrait_4_3",
        "1:1": "square",
        "3:2": "landscape_16_9",
        "2:3": "portrait_16_9",
        "21:9": "landscape_16_9",
        "9:21": "portrait_16_9",
    }
    if bare in bare_map:
        return bare_map[bare]
    # Substring fallback (e.g. "Horizontal · 16:9")
    for tok, size in (
        ("9:16", "portrait_16_9"),
        ("16:9", "landscape_16_9"),
        ("3:4", "portrait_4_3"),
        ("4:3", "landscape_4_3"),
        ("1:1", "square"),
    ):
        if tok in bare:
            if tok == "1:1" and "hd" in raw:
                return "square_hd"
            return size
    return "landscape_16_9"


def flux_t2i_image_size(aspect_label: str | None, quality: str | None = None) -> str | dict[str, int]:
    """Flux 2 Pro/Flex/Max T2I image_size: enum at 1K, {width,height} at ~2K (4MP max)."""
    enum = map_t2i_image_size(aspect_label) or "landscape_16_9"
    if enum not in _FLUX_T2I_PRESET_PX:
        enum = "landscape_16_9"
    q = (quality or "").strip().lower()
    want_2k = "2k" in q or "4mp" in q
    if not want_2k:
        return enum
    w, h = _FLUX_T2I_PRESET_PX[enum]
    w2, h2 = w * 2, h * 2
    max_area = 4194304
    max_edge = 2560
    if w2 * h2 > max_area or max(w2, h2) > max_edge:
        scale = min(max_edge / max(w2, h2), (max_area / float(w2 * h2)) ** 0.5)
        w2 = max(256, int(w2 * scale) // 16 * 16)
        h2 = max(256, int(h2 * scale) // 16 * 16)
    return {"width": w2, "height": h2}


def map_t2i_aspect_colon(aspect_label: str | None) -> str:
    """Map UI aspect label → '16:9' style string for Nano Banana / Recraft / Ultra."""
    raw = (aspect_label or "").strip().lower()
    if not raw or raw in ("auto", "default"):
        return "auto" if raw == "auto" else "16:9"
    compact = raw.replace(" ", "").replace("_", "").replace("-", "").replace(":", "")
    if compact in ("portrait169", "portrait916"):
        return "9:16"
    if compact in ("landscape169",):
        return "16:9"
    bare = raw.replace(" ", "")
    # Prefer longer tokens first so 9:16 wins over 16:9 substring false positives
    for tok in (
        "21:9",
        "9:21",
        "9:16",
        "16:9",
        "3:4",
        "4:3",
        "2:3",
        "3:2",
        "4:5",
        "5:4",
        "1:1",
    ):
        if tok in bare:
            return "9:16" if tok == "9:21" else tok
    size = map_t2i_image_size(aspect_label)
    return {
        "landscape_16_9": "16:9",
        "portrait_16_9": "9:16",
        "landscape_4_3": "4:3",
        "portrait_4_3": "3:4",
        "square": "1:1",
        "square_hd": "1:1",
    }.get(size, "16:9")


def clamp_nano_aspect(aspect_label: str | None) -> str:
    """Exact Nano Banana aspect_ratio enum — never '9:16 portrait'."""
    allowed = {a.lower(): a for a in T2I_NANO_ASPECT_CHOICES}
    raw = (aspect_label or "").strip()
    compact = raw.lower().replace(" ", "")
    # Video / quality tokens are not aspects — caller picks 9:16 vs 16:9.
    if compact in _VIDEO_SIZE_TOKENS or compact in _QUALITY_SIZE_TOKENS:
        return ""
    if raw.lower() in allowed:
        return allowed[raw.lower()]
    colon = map_t2i_aspect_colon(raw)
    if colon.lower() in allowed:
        return allowed[colon.lower()]
    return "9:16"


# ---------------------------------------------------------------------------
# Text → Image (pure T2I — no source still required)
# ---------------------------------------------------------------------------

T2I_MODELS: dict[str, VisionModelSpec] = {
    "flux 2 pro t2i": VisionModelSpec(
        key="flux 2 pro t2i",
        label="Flux 2 Pro (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/flux-2-pro",
        cost_estimate_usd=0.04,
        notes=(
            "Default. Studio-grade Flux 2 Pro text→image. Nail an end/start still "
            "cheaply before expensive Veo bridge. ~$0.03–0.05 / image."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=FLUX_T2I_IMAGE_SIZES,
        default_aspect="landscape_16_9",
        resolution_choices=FLUX_T2I_QUALITY,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "flux 2 t2i": VisionModelSpec(
        key="flux 2 t2i",
        label="Flux 2 (T2I · cheaper)",
        mode="text_to_image",
        endpoint="fal-ai/flux-2",
        cost_estimate_usd=0.02,
        notes="Flux 2 [dev] text→image — faster/cheaper iteration. ~$0.012/MP.",
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "flux 2 flex t2i": VisionModelSpec(
        key="flux 2 flex t2i",
        label="Flux 2 Flex (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/flux-2-flex",
        cost_estimate_usd=0.05,
        notes="Flux 2 Flex — more control / quality tradeoff. ~$0.05/MP.",
        duration_choices=(),
        default_duration="",
        aspect_choices=FLUX_T2I_IMAGE_SIZES,
        default_aspect="landscape_16_9",
        resolution_choices=FLUX_T2I_QUALITY,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "flux 2 max t2i": VisionModelSpec(
        key="flux 2 max t2i",
        label="Flux 2 Max (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/flux-2-max",
        cost_estimate_usd=0.07,
        notes=(
            "FLUX.2 [max] text→image — highest Flux T2I quality. "
            "Est. $0.07 first MP, +$0.03 extra MP. Up to 4MP."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=FLUX_T2I_IMAGE_SIZES,
        default_aspect="landscape_16_9",
        resolution_choices=FLUX_T2I_QUALITY,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "flux 3 t2i": VisionModelSpec(
        key="flux 3 t2i",
        label="FLUX 3 · Text→Image",
        mode="text_to_image",
        endpoint="blackforestlabs/flux-3/text-to-image",
        cost_estimate_usd=0.024,
        notes=(
            "Best for native 2K/4K stills from a prompt. "
            "Promo $0.024 per 1K (1 MP) until Oct 8 2026, then $0.048; "
            "price scales with resolution (512sq/768sq/1k/2k/4k)."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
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
        ),
        default_aspect="auto",
        resolution_choices=("512sq", "768sq", "1k", "2k", "4k"),
        default_resolution="1k",
        supports_audio=False,
        supports_negative=False,
        max_num_images=1,
        extra_defaults={
            "safety_tolerance": 2,
            "output_format": "jpeg",
            "enable_prompt_expansion": False,
        },
    ),
    "flux 1.1 pro ultra t2i": VisionModelSpec(
        key="flux 1.1 pro ultra t2i",
        label="Flux 1.1 Pro Ultra (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/flux-pro/v1.1-ultra",
        cost_estimate_usd=0.06,
        notes="Flux 1.1 Pro Ultra — high-res photoreal stills (up to ~2K).",
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "2"},
        hidden=True,
    ),
    "recraft v4 t2i": VisionModelSpec(
        key="recraft v4 t2i",
        label="Recraft V4 (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/recraft/v4/text-to-image",
        cost_estimate_usd=0.04,
        notes=(
            "Recraft V4 text→image — design/illustration, type, brand stills. "
            "~$0.04/image. Replaces V3 in the default list."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("16:9 landscape", "9:16 portrait", "1:1 square", "4:3 landscape"),
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=1,
        extra_defaults={"enable_safety_checker": True},
    ),
    "recraft v3 t2i": VisionModelSpec(
        key="recraft v3 t2i",
        label="Recraft V3 (T2I · archive)",
        mode="text_to_image",
        endpoint="fal-ai/recraft/v3/text-to-image",
        cost_estimate_usd=0.04,
        notes="Recraft V3 text→image — archived; V4 is the default Recraft.",
        duration_choices=(),
        default_duration="",
        aspect_choices=("16:9 landscape", "9:16 portrait", "1:1 square", "4:3 landscape"),
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=1,
        extra_defaults={},
        hidden=True,
    ),
    "qwen image 3 t2i": VisionModelSpec(
        key="qwen image 3 t2i",
        label="Qwen Image 3 (T2I)",
        mode="text_to_image",
        endpoint="alibaba/qwen-image-3/text-to-image",
        cost_estimate_usd=0.04,
        notes=(
            "Qwen Image 3 — faces, type, signage, multilingual text. "
            "Up to 2K. Est. $0.04 @1K · $0.075 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=True,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    "qwen image 3.5 t2i": VisionModelSpec(
        key="qwen image 3.5 t2i",
        label="Qwen Image 3.5 (T2I)",
        mode="text_to_image",
        endpoint="alibaba/qwen-image-3.5/text-to-image",
        cost_estimate_usd=0.012,
        notes=(
            "Qwen Image 3.5 — faces, type, signage, multilingual text. "
            "Up to 2K. Est. $0.012 @1K · $0.024 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=6,
        still_cost_by_resolution={"1K": 0.012, "2K": 0.024, "1k": 0.012, "2k": 0.024},
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    # --- Nano Banana family ---
    "nano banana t2i": VisionModelSpec(
        key="nano banana t2i",
        label="Nano Banana (T2I · archive)",
        mode="text_to_image",
        endpoint="fal-ai/nano-banana",
        cost_estimate_usd=0.04,
        notes="Original Nano Banana T2I — archived; prefer Nano Banana 2 / Pro.",
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_NANO_ASPECT_CHOICES,
        default_aspect="16:9",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
        hidden=True,
    ),
    "nano banana 2 t2i": VisionModelSpec(
        key="nano banana 2 t2i",
        label="Nano Banana 2 (T2I · fast)",
        mode="text_to_image",
        endpoint="fal-ai/nano-banana-2",
        cost_estimate_usd=0.06,
        notes=(
            "Nano Banana 2 — faster T2I with resolution control (0.5K–4K). "
            "Good for quick end-frame exploration before video."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_NANO_ASPECT_CHOICES,
        default_aspect="16:9",
        resolution_choices=T2I_NANO2_RES_CHOICES,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "nano banana pro t2i": VisionModelSpec(
        key="nano banana pro t2i",
        label="Nano Banana Pro (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/nano-banana-pro",
        cost_estimate_usd=0.12,
        notes=(
            "Nano Banana Pro — higher adherence T2I; resolution 1K/2K/4K. "
            "Pricier stills; great when prompt fidelity matters."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_NANO_ASPECT_CHOICES,
        default_aspect="16:9",
        resolution_choices=T2I_NANO_PRO_RES_CHOICES,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    # --- Seedream family ---
    "seedream 4.5 t2i": VisionModelSpec(
        key="seedream 4.5 t2i",
        label="Seedream 4.5 (T2I)",
        mode="text_to_image",
        endpoint="fal-ai/bytedance/seedream/v4.5/text-to-image",
        cost_estimate_usd=0.05,
        notes="ByteDance Seedream 4.5 text→image — strong detail / listing-friendly stills.",
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_SEEDREAM_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "enable_safety_checker": True},
        hidden=True,
    ),
    "seedream 5 lite t2i": VisionModelSpec(
        key="seedream 5 lite t2i",
        label="Seedream 5.0 Lite (T2I · cheaper)",
        mode="text_to_image",
        endpoint="fal-ai/bytedance/seedream/v5/lite/text-to-image",
        cost_estimate_usd=0.03,
        notes="Seedream 5 Lite — cheaper/faster Seedream 5 T2I for iteration.",
        duration_choices=(),
        default_duration="",
        aspect_choices=T2I_SEEDREAM_ASPECT_CHOICES,
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={"num_images": 1, "enable_safety_checker": True},
    ),
    "seedream 5 pro t2i": VisionModelSpec(
        key="seedream 5 pro t2i",
        label="Seedream 5.0 Pro (T2I)",
        mode="text_to_image",
        endpoint="bytedance/seedream/v5/pro/text-to-image",
        cost_estimate_usd=0.07,
        notes=(
            "Seedream 5 Pro text→image — highest Seedream T2I quality on fal "
            "(stable pro T2I endpoint)."
        ),
        duration_choices=(),
        default_duration="",
        # Pro image_size: no auto_4K; keep Auto 2K + presets
        aspect_choices=(
            "16:9 landscape",
            "9:16 portrait",
            "4:3 landscape",
            "3:4 portrait",
            "1:1 square",
            "1:1 square HD",
            "Auto 2K",
        ),
        default_aspect="16:9 landscape",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "enable_safety_checker": True,
            "output_format": "jpeg",
        },
    ),
    "grok imagine 2.0 t2i": VisionModelSpec(
        key="grok imagine 2.0 t2i",
        label="Grok Imagine Image 2.0 (T2I)",
        mode="text_to_image",
        endpoint="xai/grok-imagine-image/v2.0/text-to-image",
        cost_estimate_usd=0.06,
        notes=(
            "xAI Grok Imagine Image 2.0 T2I. Quality low/medium · 1k/2k. "
            "Est. $0.04 low 1K · $0.06 medium 1K or low 2K · $0.08 medium 2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
            "16:9",
            "9:16",
            "4:3",
            "3:2",
            "1:1",
            "2:3",
            "3:4",
            "2:1",
            "1:2",
        ),
        default_aspect="16:9",
        resolution_choices=("1k", "2k"),
        default_resolution="1k",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "output_format": "jpeg",
            "quality": "medium",
        },
    ),
    "fibo gen 1.5 t2i": VisionModelSpec(
        key="fibo gen 1.5 t2i",
        label="Fibo Gen 1.5 (T2I)",
        mode="text_to_image",
        endpoint="bria/fibo-gen-1.5/text-to-image",
        cost_estimate_usd=0.04,
        notes=(
            "Bria Fibo Gen 1.5 — high-fidelity T2I, typography, structured/"
            "controllable prompts, licensed data. ~$0.04/image. Commercial OK."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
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
        default_aspect="1:1",
        resolution_choices=("1MP", "4MP"),
        default_resolution="1MP",
        supports_audio=False,
        supports_negative=False,
        max_num_images=1,
        extra_defaults={"style_preset": "No Style"},
    ),
    "muse image t2i": VisionModelSpec(
        key="muse image t2i",
        label="Muse Image (T2I)",
        mode="text_to_image",
        endpoint="meta/muse-image/text-to-image",
        cost_estimate_usd=0.01,
        notes=(
            "Meta Muse Image T2I — instruction-following and typography. "
            "~$0.01/image. Aspects 21:9–9:21. Up to 10 images per call."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
            "21:9", "16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16", "9:21",
        ),
        default_aspect="16:9",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_num_images=10,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "gpt image 2.5 flare t2i": VisionModelSpec(
        key="gpt image 2.5 flare t2i",
        label="GPT Image 2.5 Flare (quality / speed)",
        mode="text_to_image",
        endpoint="openai/gpt-image-2.5/flare/text-to-image",
        cost_estimate_usd=0.21,
        notes=(
            "OpenAI GPT Image 2.5 Flare on fal — quality/speed lane. "
            "image_size presets or auto (max edge 3840). "
            "quality auto/low/medium/high/xhigh/max (default high). "
            "background auto/transparent/opaque. Token-billed; "
            "est. ~$0.21 @ high 1024², less at low/medium, more at xhigh/max."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="landscape_4_3",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2.5 sunburst t2i": VisionModelSpec(
        key="gpt image 2.5 sunburst t2i",
        label="GPT Image 2.5 Sunburst (precision / multi-round edit)",
        mode="text_to_image",
        endpoint="openai/gpt-image-2.5/sunburst/text-to-image",
        cost_estimate_usd=0.21,
        notes=(
            "OpenAI GPT Image 2.5 Sunburst on fal — precision lane, same price as Flare. "
            "image_size presets or auto. quality auto/low/medium/high/xhigh/max. "
            "background auto/transparent/opaque. Token-billed; "
            "est. ~$0.21 @ high 1024²."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="landscape_4_3",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2 t2i": VisionModelSpec(
        key="gpt image 2 t2i",
        label="GPT Image 2 (T2I)",
        mode="text_to_image",
        endpoint="openai/gpt-image-2",
        cost_estimate_usd=0.16,
        notes=(
            "OpenAI GPT Image 2 T2I on fal. image_size presets or auto; "
            "quality auto/low/medium/high (default high). Token-billed; "
            "est. ~$0.13–$0.20 @ high 1K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="landscape_16_9",
        resolution_choices=GPT_IMAGE_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_num_images=4,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
}

# ---------------------------------------------------------------------------
# Image → Image (creative still edit)
# Endpoints mirror Studio image-edit models via edit_model_key.
# ---------------------------------------------------------------------------

I2I_ASPECT_CHOICES: tuple[str, ...] = (
    "Match source",
    "16:9 landscape",
    "9:16 portrait",
    "4:3 landscape",
    "3:4 portrait",
    "1:1 square",
    "1:1 square HD",
)

# I2I multi-ref: max_refs = max *extra* reference stills (primary is separate).
# Total stills = IMAGE_EDIT_MODELS.max_ref_images; extras = that minus 1.

I2I_MODELS: dict[str, VisionModelSpec] = {
    "flux 2 pro i2i": VisionModelSpec(
        key="flux 2 pro i2i",
        label="Flux 2 Pro (edit)",
        mode="image_to_image",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes=(
            "Default. Creative edit via Flux 2 Pro. Multi-ref: up to 9 refs "
            "(identity / material / furniture). ~$0.03/image."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=8,
        image_field="image_urls",
        edit_model_key="flux 2 pro",
        supports_strength=True,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "flux 2 max i2i": VisionModelSpec(
        key="flux 2 max i2i",
        label="Flux 2 Max (edit)",
        mode="image_to_image",
        endpoint="fal-ai/flux-2-max/edit",
        cost_estimate_usd=0.07,
        notes=(
            "Highest quality Flux edit. Multi-ref up to 8 refs. "
            "~$0.07 first MP."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=7,
        image_field="image_urls",
        edit_model_key="flux 2 max",
        supports_strength=True,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "flux 3 edit i2i": VisionModelSpec(
        key="flux 3 edit i2i",
        label="FLUX 3 · Edit Image",
        mode="image_to_image",
        endpoint="blackforestlabs/flux-3/edit-image",
        cost_estimate_usd=0.024,
        notes=(
            "Best for multi-ref edits (up to 10 images) with native 2K/4K. "
            "Promo $0.024 per 1K (1 MP) until Oct 8 2026, then $0.048; "
            "price scales with resolution (512sq/768sq/1k/2k/4k)."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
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
        ),
        default_aspect="auto",
        resolution_choices=("512sq", "768sq", "1k", "2k", "4k"),
        default_resolution="1k",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        max_num_images=1,
        image_field="image_urls",
        edit_model_key="flux 3 edit",
        supports_strength=False,
        extra_defaults={
            "safety_tolerance": 2,
            "output_format": "jpeg",
            "enable_prompt_expansion": False,
        },
    ),
    "gpt image 2.5 flare i2i": VisionModelSpec(
        key="gpt image 2.5 flare i2i",
        label="GPT Image 2.5 Flare (quality / speed)",
        mode="image_to_image",
        endpoint="openai/gpt-image-2.5/flare/edit",
        cost_estimate_usd=0.24,
        notes=(
            "OpenAI GPT Image 2.5 Flare edit on fal. Up to 16 image_urls. "
            "image_size auto infers from the input. "
            "quality auto/low/medium/high/xhigh/max. "
            "background auto/transparent/opaque. Token-billed."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_refs=15,
        image_field="image_urls",
        edit_model_key="gpt image 2.5 flare",
        supports_mask=True,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2.5 sunburst i2i": VisionModelSpec(
        key="gpt image 2.5 sunburst i2i",
        label="GPT Image 2.5 Sunburst (precision / multi-round edit)",
        mode="image_to_image",
        endpoint="openai/gpt-image-2.5/sunburst/edit",
        cost_estimate_usd=0.24,
        notes=(
            "OpenAI GPT Image 2.5 Sunburst edit on fal. Precision / multi-round. "
            "Up to 16 image_urls. quality through max. "
            "background auto/transparent/opaque. Same token price as Flare."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_refs=15,
        image_field="image_urls",
        edit_model_key="gpt image 2.5 sunburst",
        supports_mask=True,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2 i2i": VisionModelSpec(
        key="gpt image 2 i2i",
        label="GPT Image 2 (edit)",
        mode="image_to_image",
        endpoint="openai/gpt-image-2/edit",
        cost_estimate_usd=0.18,
        notes=(
            "OpenAI GPT Image 2 edit on fal. Up to 16 refs. image_size auto infers "
            "from input; quality auto/low/medium/high."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_QUALITY,
        default_resolution="high",
        supports_audio=False,
        supports_negative=False,
        max_refs=15,
        image_field="image_urls",
        edit_model_key="gpt image 2",
        extra_defaults={"num_images": 1, "output_format": "png", "quality": "high", "background": "auto"},
    ),
    "flux 2 flex i2i": VisionModelSpec(
        key="flux 2 flex i2i",
        label="Flux 2 Flex (edit)",
        mode="image_to_image",
        endpoint="fal-ai/flux-2-flex/edit",
        cost_estimate_usd=0.04,
        notes="Flux 2 Flex edit. Multi-ref up to 10 refs. ~$0.04/image.",
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        image_field="image_urls",
        edit_model_key="flux 2 flex",
        supports_strength=True,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "flux kontext pro i2i": VisionModelSpec(
        key="flux kontext pro i2i",
        label="Flux Kontext Pro (edit)",
        mode="image_to_image",
        endpoint="fal-ai/flux-pro/kontext",
        cost_estimate_usd=0.04,
        notes=(
            "Flux Kontext Pro — single-image only (extra refs hidden). "
            "Strong subject/context preservation."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source", "16:9", "9:16", "4:3", "3:4", "1:1", "3:2", "2:3"),
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=0,
        image_field="image_url",
        edit_model_key="flux kontext pro",
        supports_strength=True,
        extra_defaults={},
    ),
    "nano banana pro i2i": VisionModelSpec(
        key="nano banana pro i2i",
        label="Nano Banana Pro (edit)",
        mode="image_to_image",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes=(
            "Nano Banana Pro edit — multi-ref up to 14 refs. "
            "Excellent prompt adherence. 1K/2K/4K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source",) + T2I_NANO_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=T2I_NANO_PRO_RES_CHOICES,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_refs=13,
        image_field="image_urls",
        edit_model_key="nano banana pro",
        supports_strength=False,
        extra_defaults={"num_images": 1},
    ),
    "nano banana 2 i2i": VisionModelSpec(
        key="nano banana 2 i2i",
        label="Nano Banana 2 (edit · fast)",
        mode="image_to_image",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Nano Banana 2 edit — multi-ref (primary + up to 3). Faster/cheaper. 0.5K–4K.",
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source",) + T2I_NANO_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=T2I_NANO2_RES_CHOICES,
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_refs=3,
        image_field="image_urls",
        edit_model_key="nano banana 2",
        supports_strength=False,
        extra_defaults={"num_images": 1},
    ),
    "nano banana i2i": VisionModelSpec(
        key="nano banana i2i",
        label="Nano Banana (edit · archive)",
        mode="image_to_image",
        endpoint="fal-ai/nano-banana/edit",
        cost_estimate_usd=0.04,
        notes="Original Nano Banana edit — archived; prefer Nano Banana 2 / Pro.",
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source",) + T2I_NANO_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=("1K",),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_refs=3,
        image_field="image_urls",
        edit_model_key="nano banana",
        supports_strength=False,
        extra_defaults={"num_images": 1},
        hidden=True,
    ),
    "qwen image 3 i2i": VisionModelSpec(
        key="qwen image 3 i2i",
        label="Qwen Image 3 (edit)",
        mode="image_to_image",
        endpoint="alibaba/qwen-image-3/edit",
        cost_estimate_usd=0.04,
        notes=(
            "Qwen Image 3 edit — 1–3 refs. Strong faces, type, and signage. "
            "Est. $0.04 @1K · $0.075 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=True,
        max_refs=2,
        image_field="image_urls",
        edit_model_key="qwen image 3",
        supports_strength=False,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    "qwen image 3.5 i2i": VisionModelSpec(
        key="qwen image 3.5 i2i",
        label="Qwen Image 3.5 (edit)",
        mode="image_to_image",
        endpoint="alibaba/qwen-image-3.5/edit",
        cost_estimate_usd=0.02,
        notes=(
            "Qwen Image 3.5 edit — 1–10 refs. Strong faces, type, and signage. "
            "Est. $0.008 per input plus $0.012 @1K · $0.024 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        image_field="image_urls",
        edit_model_key="qwen image 3.5",
        supports_strength=False,
        max_num_images=6,
        still_cost_by_resolution={"1K": 0.02, "2K": 0.032, "1k": 0.02, "2k": 0.032},
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    "seedream 5 pro i2i": VisionModelSpec(
        key="seedream 5 pro i2i",
        label="Seedream 5.0 Pro (edit)",
        mode="image_to_image",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes=(
            "Seedream 5 Pro edit — multi-ref (primary + up to 3). "
            "Grounded still edits; listing-friendly detail."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES + ("Auto 2K", "Auto 4K"),
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=3,
        image_field="image_urls",
        edit_model_key="seedream 5 pro",
        supports_strength=False,
        supports_region_boxes=True,
        extra_defaults={"num_images": 1, "enable_safety_checker": True},
    ),
    "fibo edit 1.5 i2i": VisionModelSpec(
        key="fibo edit 1.5 i2i",
        label="Fibo Edit 1.5",
        mode="image_to_image",
        endpoint="bria/fibo-edit-1.5/edit",
        cost_estimate_usd=0.04,
        notes=(
            "Bria Fibo Edit 1.5 — multi-ref (source + up to 3 refs). "
            "Cite <image_1> (source) and <image_2>… in the instruction. "
            "Try-on / object combo / bg swap; furniture pop-in is a test case. "
            "~$0.04/image. Licensed, commercial OK. Strong for staging / furniture pop-in. "
            "Flux 2 Pro and Nano Banana Pro remain available."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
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
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=3,
        image_field="image_urls",
        edit_model_key="fibo edit 1.5",
        supports_strength=False,
        supports_mask=True,
        extra_defaults={},
    ),
    "muse image edit i2i": VisionModelSpec(
        key="muse image edit i2i",
        label="Muse Image Edit",
        mode="image_to_image",
        endpoint="meta/muse-image/edit",
        cost_estimate_usd=0.01,
        notes=(
            "Meta Muse Image edit — precise “change only what I asked.” "
            "1–10 stills (I2I / R2I). No mask. ~$0.01/image."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
            "Match source",
            "21:9", "16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16", "9:21",
        ),
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        image_field="image_urls",
        edit_model_key="muse image edit",
        supports_strength=False,
        supports_mask=False,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
    "fibo edit i2i": VisionModelSpec(
        key="fibo edit i2i",
        label="Fibo Edit (v1)",
        mode="image_to_image",
        endpoint="bria/fibo-edit/edit",
        cost_estimate_usd=0.04,
        notes=(
            "Bria Fibo Edit v1 — single-image local edits, optional mask. "
            "~$0.04/image. Prefer Fibo Edit 1.5 for multi-ref. "
            "Licensed data, commercial OK."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source",),
        default_aspect="Match source",
        resolution_choices=(),
        default_resolution="",
        supports_audio=False,
        supports_negative=True,
        max_refs=0,
        image_field="image_url",
        edit_model_key="fibo edit",
        supports_strength=False,
        supports_mask=True,
        extra_defaults={"steps_num": 30},
        hidden=True,
    ),
}

# ---------------------------------------------------------------------------
# Text → Video
# ---------------------------------------------------------------------------

T2V_MODELS: dict[str, VisionModelSpec] = {
    "veo 3.1": VisionModelSpec(
        key="veo 3.1",
        label="Veo 3.1",
        mode="text_to_video",
        endpoint="fal-ai/veo3.1",
        # fal billing: $0.40/s (user invoice)
        cost_estimate_usd=3.20,  # 8s × $0.40
        cost_per_second=0.40,
        notes="Highest quality T2V. ~$0.40/s on fal. 4/6/8s · 16:9 or 9:16 · optional audio.",
        default_duration="8s",
        extra_defaults={"generate_audio": True, "auto_fix": True, "safety_tolerance": "4"},
    ),
    "veo 3.1 fast": VisionModelSpec(
        key="veo 3.1 fast",
        label="Veo 3.1 Fast",
        mode="text_to_video",
        endpoint="fal-ai/veo3.1/fast",
        # fal billing: $0.15/s (fast family)
        cost_estimate_usd=0.90,  # 6s × $0.15
        cost_per_second=0.15,
        notes="Faster/cheaper Veo 3.1. ~$0.15/s on fal. Good default for exploration.",
        default_duration="6s",
        extra_defaults={"generate_audio": True, "auto_fix": True, "safety_tolerance": "4"},
    ),
    "minimax h3 t2v": VisionModelSpec(
        key="minimax h3 t2v",
        label="MiniMax H3 · Text→Video",
        mode="text_to_video",
        endpoint="minimax/h3/text-to-video",
        cost_estimate_usd=1.30,  # 5s × $0.26
        cost_per_second=0.26,
        notes=(
            "MiniMax H3 (Hailuo-03) T2V — 5–15s · 2K · native stereo audio. "
            "Est. ~$0.26/s @2K. Prefer Omni when you have stills/motion/audio refs."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("2K",),
        default_resolution="2K",
        supports_audio=False,  # native stereo always; no toggle
        supports_negative=False,
        duration_as_int=True,
        native_stereo_audio=True,
    ),
    "minimax h3 max t2v": VisionModelSpec(
        key="minimax h3 max t2v",
        label="MiniMax H3 Max · Text→Video",
        mode="text_to_video",
        endpoint="minimax/h3-max/text-to-video",
        cost_estimate_usd=0.20,  # 5s × $0.04 @768P promo
        cost_per_second=0.04,
        cost_per_second_by_resolution={"480p": 0.025, "768p": 0.04},
        notes=(
            "MiniMax H3 Max T2V — 5–15s · 480P/768P. Beside H3 (does not replace it). "
            "Launch promo $0.025/s @480P · $0.04/s @768P until 1 Sep 2026; "
            "catalog after that $0.05/s · $0.08/s. prompt_expansion_mode default balanced."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
    "minimax h3 max turbo t2v": VisionModelSpec(
        key="minimax h3 max turbo t2v",
        label="H3 Max Turbo — cheap scout, 768p cap.",
        mode="text_to_video",
        endpoint="minimax/h3-max-turbo/text-to-video",
        cost_estimate_usd=0.05,  # 5s × $0.01 @768P promo
        cost_per_second=0.01,
        cost_per_second_by_resolution={"480p": 0.00625, "768p": 0.01},
        notes=(
            "H3 Max Turbo — cheap scout, 768p cap. T2V 5–15s · 480P/768P. "
            "Does not replace H3 Max or H3 R2V. "
            "Promo $0.00625/s @480P · $0.01/s @768P until 7 Sep 2026; "
            "then $0.025/s · $0.04/s. prompt_expansion_mode default balanced."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
    "gemini omni 1.1 t2v": VisionModelSpec(
        key="gemini omni 1.1 t2v",
        label="Gemini Omni Flash 1.1 · Text→Video",
        mode="text_to_video",
        endpoint="google/gemini-omni-flash/v1.1/text-to-video",
        cost_estimate_usd=0.80,  # 8s × $0.10 @720p
        cost_per_second=0.10,
        cost_per_second_by_resolution={
            "360p": 0.03, "720p": 0.10, "1080p": 0.15, "4k": 0.30,
        },
        notes=(
            "Gemini Omni Flash 1.1 T2V — 3–10s (default 8) · 16:9/9:16. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
        duration_choices=tuple(str(i) for i in range(3, 11)),
        default_duration="8",
        aspect_choices=("16:9", "9:16"),
        default_aspect="16:9",
        resolution_choices=("360p", "720p", "1080p", "4k"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
    ),
    "luma ray 3.2": VisionModelSpec(
        key="luma ray 3.2",
        label="Luma Ray 3.2",
        mode="text_to_video",
        endpoint="luma/agent/ray/v3.2/text-to-video",
        cost_estimate_usd=0.50,  # 5s @540p
        cost_per_second=0.10,
        cost_per_second_by_resolution={"540p": 0.10, "720p": 0.20, "1080p": 0.40},
        notes=(
            "Luma Ray 3.2 T2V — 5s or 10s · 540p/720p/1080p. "
            "Est. $0.50 / $1 / $2 for 5s at 540/720/1080; 10s doubles. Replaces Ray 2 in the list."
        ),
        duration_choices=("5s", "10s"),
        default_duration="5s",
        aspect_choices=("3:4", "4:3", "1:1", "9:16", "16:9", "21:9"),
        default_aspect="16:9",
        resolution_choices=("540p", "720p", "1080p"),
        default_resolution="540p",
        supports_audio=False,
        supports_negative=False,
    ),
    "grok imagine 1.5 t2v": VisionModelSpec(
        key="grok imagine 1.5 t2v",
        label="Grok Imagine 1.5 · Text→Video",
        mode="text_to_video",
        endpoint="xai/grok-imagine-video/v1.5/text-to-video",
        cost_estimate_usd=0.84,  # 6s × $0.14 @720p
        cost_per_second=0.14,
        notes=(
            "xAI Grok Imagine Video 1.5 T2V — strong motion quality + native audio. "
            "1–15s · 480p/720p/1080p. Est. $0.08/s @480p, $0.14/s @720p, $0.25/s @1080p."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="6",
        aspect_choices=("16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=False,  # native audio always
        supports_negative=False,
        duration_as_int=True,
        native_stereo_audio=True,
    ),
    "grok imagine 1.5 lite t2v": VisionModelSpec(
        key="grok imagine 1.5 lite t2v",
        label="Grok Imagine 1.5 Lite · Text→Video",
        mode="text_to_video",
        endpoint="xai/grok-imagine-video/v1.5/lite/text-to-video",
        cost_estimate_usd=0.18,  # 6s × $0.03 @720p
        cost_per_second=0.03,
        cost_per_second_by_resolution={"480p": 0.02, "720p": 0.03, "1080p": 0.14},
        notes=(
            "Best for cheap T2V drafts with native audio. "
            "$0.02/s @480p, $0.03/s @720p, $0.14/s @1080p."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="6",
        aspect_choices=("16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
        native_stereo_audio=True,
    ),
    "flux 3 t2v": VisionModelSpec(
        key="flux 3 t2v",
        label="FLUX 3 · Text→Video",
        mode="text_to_video",
        endpoint="blackforestlabs/flux-3/text-to-video",
        cost_estimate_usd=1.36,  # 8s × $0.17 @720p
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        draft_endpoint="blackforestlabs/flux-3/text-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 (BFL on fal) T2V — full quality with optional native audio. "
            "5–20s or auto · 720p/1080p. Draft first → Enhance to full. "
            "Est. ~$0.17/s @720p · ~$0.29/s @1080p · draft ~$0.06/s."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        aspect_choices=(
            "auto", "21:9", "2:1", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        duration_as_int=True,
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
    "seedance 2.5 t2v": VisionModelSpec(
        key="seedance 2.5 t2v",
        label="Seedance 2.5 · Text→Video",
        mode="text_to_video",
        endpoint="bytedance/seedance-2.5/text-to-video",
        # 5s @720p 16:9 ≈ $2.31 (token formula); UI scales by duration
        cost_estimate_usd=2.31,
        cost_per_second=0.473,  # approx 16:9 720p; estimate_vision_cost uses tokens
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        notes=(
            "ByteDance Seedance 2.5 T2V — up to 30s single-pass with native audio. "
            "480p/720p · duration auto or 4–30s · aspect auto|ratios. "
            "Token billing ~$0.0214/1k tokens (≈$0.47/s @720p 16:9). "
            "Partner photoreal-face filter may reject some people prompts."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(4, 31)),
        default_duration="5",
        aspect_choices=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("480p", "720p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        duration_as_int=False,
        extra_defaults={"generate_audio": True},
    ),
    "wan 3.0 t2v": VisionModelSpec(
        key="wan 3.0 t2v",
        label="Wan 3.0 · Text→Video",
        mode="text_to_video",
        endpoint="alibaba/wan-3.0/text-to-video",
        cost_estimate_usd=1.00,  # 5s × $0.20 @1080p
        cost_per_second=0.20,
        cost_per_second_by_resolution={"480p": 0.05, "720p": 0.10, "1080p": 0.20},
        notes=(
            "Alibaba Wan 3.0 T2V — up to 30s @ 1080p with native audio. "
            "Duration 2–30s or auto · 480p/720p/1080p (default 1080p) · "
            "aspect adaptive|16:9|4:3|1:1|3:4|9:16. "
            "Est. $0.05/s @480p · $0.10/s @720p · $0.20/s @1080p. Commercial OK on fal."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(2, 31)),
        default_duration="5",
        aspect_choices=(
            "adaptive",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="adaptive",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        duration_as_int=True,
        extra_defaults={"audio": True, "enable_prompt_expansion": True},
    ),
    "ltx 2.5 pro t2v": VisionModelSpec(
        key="ltx 2.5 pro t2v",
        label="LTX 2.5 Pro · Text→Video",
        mode="text_to_video",
        endpoint="lightricks/ltx-2.5/text-to-video/pro",
        cost_estimate_usd=1.36,
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.12, "1080p": 0.17},
        notes=(
            "Lightricks LTX 2.5 Pro T2V — quality pass with native audio. "
            "6/8/10s or auto · 720p/1080p. Est. ~$0.12/s @720p · ~$0.17/s @1080p."
        ),
        duration_choices=("auto", "6", "8", "10"),
        default_duration="6",
        aspect_choices=("16:9", "9:16"),
        default_aspect="16:9",
        resolution_choices=("720p", "1080p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        extra_defaults={"generate_audio": True},
    ),
    "kling v3 pro t2v": VisionModelSpec(
        key="kling v3 pro t2v",
        label="Kling 3.0 Pro · Text→Video",
        mode="text_to_video",
        endpoint="fal-ai/kling-video/v3/pro/text-to-video",
        cost_estimate_usd=0.84,  # 5s × $0.168 audio on
        cost_per_second=0.168,
        notes=(
            "Kling 3.0 Pro T2V — cinematic 3–15s · 16:9/9:16/1:1 · native audio. "
            "Est. $0.112/s audio off · $0.168/s audio on."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        resolution_choices=(),
        supports_audio=True,
        supports_multi_prompt=True,
        max_multi_prompt=6,
        extra_defaults={"generate_audio": True},
    ),
    "kling v3 standard t2v": VisionModelSpec(
        key="kling v3 standard t2v",
        label="Kling 3.0 Standard · Text→Video",
        mode="text_to_video",
        endpoint="fal-ai/kling-video/v3/standard/text-to-video",
        cost_estimate_usd=0.63,  # 5s × $0.126 audio on
        cost_per_second=0.126,
        notes=(
            "Kling 3.0 Standard T2V — 3–15s · native audio. "
            "Est. $0.084/s audio off · $0.126/s audio on (not Pro)."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        resolution_choices=(),
        supports_audio=True,
        supports_multi_prompt=True,
        max_multi_prompt=6,
        extra_defaults={"generate_audio": True},
    ),
    "kling o3 pro t2v": VisionModelSpec(
        key="kling o3 pro t2v",
        label="Kling O3 Pro · Text→Video",
        mode="text_to_video",
        endpoint="fal-ai/kling-video/o3/pro/text-to-video",
        cost_estimate_usd=0.84,
        cost_per_second=0.168,
        notes="Kling O3 Pro T2V — 3–15s · native audio. Est. ~$0.168/s with audio.",
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        resolution_choices=(),
        supports_audio=True,
        extra_defaults={"generate_audio": True},
    ),
    "kling o3 standard t2v": VisionModelSpec(
        key="kling o3 standard t2v",
        label="Kling O3 Standard · Text→Video",
        mode="text_to_video",
        endpoint="fal-ai/kling-video/o3/standard/text-to-video",
        cost_estimate_usd=0.56,
        cost_per_second=0.112,
        notes="Kling O3 Standard T2V — 3–15s · native audio. Est. ~$0.112/s.",
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        resolution_choices=(),
        supports_audio=True,
        extra_defaults={"generate_audio": True},
    ),
    "ltx 2.5 fast t2v": VisionModelSpec(
        key="ltx 2.5 fast t2v",
        label="LTX 2.5 Fast · Text→Video",
        mode="text_to_video",
        endpoint="lightricks/ltx-2.5/text-to-video/fast",
        cost_estimate_usd=0.78,
        cost_per_second=0.13,
        cost_per_second_by_resolution={
            "720p": 0.09,
            "1080p": 0.13,
            "1440p": 0.19,
            "2160p": 0.30,
        },
        notes=(
            "Lightricks LTX 2.5 Fast T2V — iteration + 4K. "
            "6–20s or auto. Est. $0.09/s @720p · $0.13/s @1080p · $0.19/s @1440p · $0.30/s @4K."
        ),
        duration_choices=("auto", "6", "8", "10", "12", "14", "16", "18", "20"),
        default_duration="6",
        aspect_choices=("16:9", "9:16"),
        default_aspect="16:9",
        resolution_choices=("720p", "1080p", "1440p", "2160p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        extra_defaults={"generate_audio": True},
    ),
}

# ---------------------------------------------------------------------------
# Image → Video
# ---------------------------------------------------------------------------

I2V_MODELS: dict[str, VisionModelSpec] = {
    "veo 3.1 fast i2v": VisionModelSpec(
        key="veo 3.1 fast i2v",
        label="Veo 3.1 Fast · Image→Video",
        mode="image_to_video",
        endpoint="fal-ai/veo3.1/fast/image-to-video",
        # fal billing: $0.15/s
        cost_estimate_usd=0.90,  # 6s × $0.15
        cost_per_second=0.15,
        notes="Faster still → move. ~$0.15/s on fal. Recommended default for I2V experiments.",
        default_duration="6s",
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        extra_defaults={"generate_audio": True, "auto_fix": False, "safety_tolerance": "4"},
    ),
    "veo 3.1 i2v": VisionModelSpec(
        key="veo 3.1 i2v",
        label="Veo 3.1 · Image→Video",
        mode="image_to_video",
        endpoint="fal-ai/veo3.1/image-to-video",
        # fal billing: $0.40/s (user invoice)
        cost_estimate_usd=3.20,  # 8s × $0.40
        cost_per_second=0.40,
        notes="Still → cinematic move. ~$0.40/s on fal. Keep architecture in the prompt.",
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        extra_defaults={"generate_audio": True, "auto_fix": False, "safety_tolerance": "4"},
    ),
    "kling o3 standard i2v": VisionModelSpec(
        key="kling o3 standard i2v",
        label="Kling O3 Standard · Image→Video",
        mode="image_to_video",
        endpoint="fal-ai/kling-video/o3/standard/image-to-video",
        cost_estimate_usd=0.56,  # 5s × ~$0.112
        cost_per_second=0.112,
        notes=(
            "Kling O3 Standard I2V — start still; optional end_image_url for first→last. "
            "Duration 3–15s. Optional generate_audio."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        supports_audio=True,
        supports_end_frame=True,
        resolution_choices=(),
        extra_defaults={"generate_audio": True},
    ),
    "kling o3 pro i2v": VisionModelSpec(
        key="kling o3 pro i2v",
        label="Kling O3 Pro · Image→Video",
        mode="image_to_video",
        endpoint="fal-ai/kling-video/o3/pro/image-to-video",
        cost_estimate_usd=0.70,  # 5s × $0.14
        cost_per_second=0.14,
        notes=(
            "Kling O3 Pro I2V — start still; optional end_image_url for first→last. "
            "Duration 3–15s (not 5/10-only). Optional generate_audio."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="5",
        aspect_choices=("16:9", "9:16", "1:1"),
        supports_audio=True,
        supports_end_frame=True,
        resolution_choices=(),
        extra_defaults={"generate_audio": True},
    ),
    "seedance 2.0 i2v": VisionModelSpec(
        key="seedance 2.0 i2v",
        label="Seedance 2.0 · Image→Video (archive)",
        mode="image_to_video",
        endpoint="bytedance/seedance-2.0/image-to-video",
        cost_estimate_usd=0.30,
        cost_per_second=0.05,
        notes="ByteDance Seedance 2.0 I2V — archived; prefer Seedance 2.5.",
        duration_choices=("5", "8", "10"),
        default_duration="5",
        supports_audio=False,
        resolution_choices=(),
        extra_defaults={},
        hidden=True,
    ),
    "seedance 2.5 i2v": VisionModelSpec(
        key="seedance 2.5 i2v",
        label="Seedance 2.5 · Image→Video",
        mode="image_to_video",
        endpoint="bytedance/seedance-2.5/image-to-video",
        cost_estimate_usd=2.31,
        cost_per_second=0.473,
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        notes=(
            "Seedance 2.5 I2V — animate a still up to 30s with native audio. "
            "Optional end frame. 480p/720p · duration auto|4–30. "
            "Token est. ~$0.0214/1k tokens (image refs not billed). "
            "Partner photoreal-face filter may reject photoreal people stills."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(4, 31)),
        default_duration="5",
        aspect_choices=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("480p", "720p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=False,
        image_field="image_url",
        extra_defaults={"generate_audio": True},
    ),
    "hailuo 02 i2v": VisionModelSpec(
        key="hailuo 02 i2v",
        label="MiniMax Hailuo 02 · Image→Video (archive)",
        mode="image_to_video",
        endpoint="fal-ai/minimax/hailuo-02/standard/image-to-video",
        cost_estimate_usd=0.28,
        cost_per_second=0.04,
        notes="I2V with optional end frame (also listed under Bridge).",
        duration_choices=("6", "10"),
        default_duration="6",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=True,
        resolution_choices=("512P", "768P"),
        default_resolution="768P",
        extra_defaults={"prompt_optimizer": True},
        hidden=True,
    ),
    "minimax h3 i2v": VisionModelSpec(
        key="minimax h3 i2v",
        label="MiniMax H3 · Image→Video",
        mode="image_to_video",
        endpoint="minimax/h3/image-to-video",
        cost_estimate_usd=1.30,
        cost_per_second=0.26,
        notes=(
            "H3 I2V — start still as first frame; optional end still for first→last "
            "(day→night / porch→interior). 5–15s · 2K · native stereo. "
            "Est. ~$0.26/s @2K. Aspect follows the start image."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("2K",),
        default_resolution="2K",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=True,
        native_stereo_audio=True,
    ),
    "minimax h3 max i2v": VisionModelSpec(
        key="minimax h3 max i2v",
        label="MiniMax H3 Max · Image→Video",
        mode="image_to_video",
        endpoint="minimax/h3-max/image-to-video",
        cost_estimate_usd=0.20,
        cost_per_second=0.04,
        cost_per_second_by_resolution={"480p": 0.025, "768p": 0.04},
        notes=(
            "H3 Max I2V — start still as first frame; optional end still (end_image_url). "
            "5–15s · 480P/768P. Aspect follows the start image. "
            "Promo $0.025/s @480P · $0.04/s @768P until 1 Sep 2026; then $0.05 / $0.08."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=True,
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
    "minimax h3 max turbo i2v": VisionModelSpec(
        key="minimax h3 max turbo i2v",
        label="H3 Max Turbo — cheap scout, 768p cap.",
        mode="image_to_video",
        endpoint="minimax/h3-max-turbo/image-to-video",
        cost_estimate_usd=0.05,
        cost_per_second=0.01,
        cost_per_second_by_resolution={"480p": 0.00625, "768p": 0.01},
        notes=(
            "H3 Max Turbo I2V — cheap scout, 768p cap. Start still as first frame; "
            "optional end still (end_image_url) for Bridge. 5–15s · 480P/768P. "
            "Aspect follows the start image. Does not replace H3 Max or H3 R2V."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=True,
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
    "gemini omni 1.1 i2v": VisionModelSpec(
        key="gemini omni 1.1 i2v",
        label="Gemini Omni Flash 1.1 · Image→Video",
        mode="image_to_video",
        endpoint="google/gemini-omni-flash/v1.1/image-to-video",
        cost_estimate_usd=0.80,
        cost_per_second=0.10,
        cost_per_second_by_resolution={
            "360p": 0.03, "720p": 0.10, "1080p": 0.15, "4k": 0.30,
        },
        notes=(
            "Gemini Omni Flash 1.1 I2V — start still required; optional last frame "
            "(end_image_url). 3–10s · 16:9/9:16 · 360p–4k. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
        duration_choices=tuple(str(i) for i in range(3, 11)),
        default_duration="8",
        aspect_choices=("16:9", "9:16"),
        default_aspect="16:9",
        resolution_choices=("360p", "720p", "1080p", "4k"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=True,
        image_field="image_url",
    ),
    "grok imagine 1.5 i2v": VisionModelSpec(
        key="grok imagine 1.5 i2v",
        label="Grok Imagine 1.5 · Image→Video",
        mode="image_to_video",
        endpoint="xai/grok-imagine-video/v1.5/image-to-video",
        cost_estimate_usd=0.85,  # 6s × 0.14 + 0.01
        cost_per_second=0.14,
        notes=(
            "xAI Grok Imagine Video 1.5 I2V — animate a still with strong motion + native audio. "
            "1–15s · 480p/720p/1080p. Est. $0.08/s @480p, $0.14/s @720p, $0.25/s @1080p + $0.01 image."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="6",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=False,
        duration_as_int=True,
        native_stereo_audio=True,
        image_field="image_url",
    ),
    "grok imagine 1.5 lite i2v": VisionModelSpec(
        key="grok imagine 1.5 lite i2v",
        label="Grok Imagine 1.5 Lite · Image→Video",
        mode="image_to_video",
        endpoint="xai/grok-imagine-video/v1.5/lite/image-to-video",
        cost_estimate_usd=0.19,  # 6s × $0.03 + $0.01
        cost_per_second=0.03,
        cost_per_second_by_resolution={"480p": 0.02, "720p": 0.03, "1080p": 0.14},
        notes=(
            "Best for cheap I2V drafts with native audio. "
            "$0.02/s @480p, $0.03/s @720p, $0.14/s @1080p, plus $0.01 per input still."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="6",
        aspect_choices=(),
        default_aspect="",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=False,
        duration_as_int=True,
        native_stereo_audio=True,
        omit_aspect_ratio=True,
        image_field="image_url",
    ),
    "ltx 2.5 pro i2v": VisionModelSpec(
        key="ltx 2.5 pro i2v",
        label="LTX 2.5 Pro · Image→Video",
        mode="image_to_video",
        endpoint="lightricks/ltx-2.5/image-to-video/pro",
        cost_estimate_usd=1.02,
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.12, "1080p": 0.17},
        notes=(
            "Lightricks LTX 2.5 Pro I2V — animate a still with native audio. "
            "6/8/10s or auto · 720p/1080p. Optional last frame. Est. ~$0.17/s @1080p."
        ),
        duration_choices=("auto", "6", "8", "10"),
        default_duration="6",
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        resolution_choices=("720p", "1080p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        supports_end_frame=True,
        extra_defaults={"generate_audio": True},
        image_field="image_url",
    ),
    "ltx 2.5 fast i2v": VisionModelSpec(
        key="ltx 2.5 fast i2v",
        label="LTX 2.5 Fast · Image→Video",
        mode="image_to_video",
        endpoint="lightricks/ltx-2.5/image-to-video/fast",
        cost_estimate_usd=0.78,
        cost_per_second=0.13,
        cost_per_second_by_resolution={
            "720p": 0.09,
            "1080p": 0.13,
            "1440p": 0.19,
            "2160p": 0.30,
        },
        notes=(
            "Lightricks LTX 2.5 Fast I2V — 6–20s · up to 4K. Optional last frame. "
            "Est. $0.09–0.30/s by resolution."
        ),
        duration_choices=("auto", "6", "8", "10", "12", "14", "16", "18", "20"),
        default_duration="6",
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        resolution_choices=("720p", "1080p", "1440p", "2160p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        supports_end_frame=True,
        extra_defaults={"generate_audio": True},
        image_field="image_url",
    ),
    "flux 3 i2v": VisionModelSpec(
        key="flux 3 i2v",
        label="FLUX 3 · Image→Video",
        mode="image_to_video",
        endpoint="blackforestlabs/flux-3/image-to-video",
        cost_estimate_usd=1.36,  # 8s × $0.17
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        draft_endpoint="blackforestlabs/flux-3/image-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 I2V (BFL on fal) — animate a still with optional native audio. "
            "Aspect follows the still (no aspect_ratio). "
            "Start frame = layout lock; Character = identity ref (freer framing). "
            "5–20s or auto · 720p/1080p. Draft first → Enhance to full. "
            "Est. ~$0.17/s @720p · ~$0.29/s @1080p · draft ~$0.06/s."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        aspect_choices=(ASPECT_FOLLOWS_STILL,),
        default_aspect=ASPECT_FOLLOWS_STILL,
        omit_aspect_ratio=True,
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        supports_end_frame=False,
        duration_as_int=True,
        image_field="image_url",
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
    "wan 3.0 i2v": VisionModelSpec(
        key="wan 3.0 i2v",
        label="Wan 3.0 · Image→Video",
        mode="image_to_video",
        endpoint="alibaba/wan-3.0/image-to-video",
        cost_estimate_usd=1.00,
        cost_per_second=0.20,
        cost_per_second_by_resolution={"480p": 0.05, "720p": 0.10, "1080p": 0.20},
        notes=(
            "Wan 3.0 I2V — start still required; optional last frame. "
            "2–30s or auto · 1080p default · native audio. "
            "Est. $0.05/s @480p · $0.10/s @720p · $0.20/s @1080p."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(2, 31)),
        default_duration="5",
        aspect_choices=(
            "adaptive",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="adaptive",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        supports_end_frame=True,
        duration_as_int=True,
        image_field="start_image_url",
        extra_defaults={"audio": True, "enable_prompt_expansion": True},
    ),
}

# ---------------------------------------------------------------------------
# R2I — Reference → Image (build still from identity/style/prop refs, not plate edit)
# ---------------------------------------------------------------------------

R2I_MODELS: dict[str, VisionModelSpec] = {
    # Multi-ref edit endpoints — tab intent: build still from refs (not plate-edit I2I)
    "flux 2 pro r2i": VisionModelSpec(
        key="flux 2 pro r2i",
        label="Flux 2 Pro · R2I",
        mode="reference_to_image",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes=(
            "Build a still from Character / style / prop refs (multi-ref). "
            "Not plate-edit I2I — freer composition from identity pack. ~$0.03/image. "
            "image_size auto only — 2K is not a Flux-edit field."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=FLUX_EDIT_RESOLUTIONS,
        default_resolution="auto",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        image_field="image_urls",
        edit_model_key="flux 2 pro",
        supports_strength=False,
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "qwen image 3 r2i": VisionModelSpec(
        key="qwen image 3 r2i",
        label="Qwen Image 3 · R2I",
        mode="reference_to_image",
        endpoint="alibaba/qwen-image-3/edit",
        cost_estimate_usd=0.04,
        notes=(
            "Build a still from 1–3 identity/style/signage refs. "
            "Strong type and faces. Est. $0.04 @1K · $0.075 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=True,
        max_refs=3,
        image_field="image_urls",
        edit_model_key="qwen image 3",
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    "qwen image 3.5 r2i": VisionModelSpec(
        key="qwen image 3.5 r2i",
        label="Qwen Image 3.5 · R2I",
        mode="reference_to_image",
        endpoint="alibaba/qwen-image-3.5/edit",
        cost_estimate_usd=0.02,
        notes=(
            "Build a still from 1–10 identity/style/signage refs. "
            "Strong type and faces. Est. $0.008 per input plus $0.012 @1K · $0.024 @2K."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES,
        default_aspect="Match source",
        resolution_choices=("1K", "2K"),
        default_resolution="1K",
        supports_audio=False,
        supports_negative=False,
        max_refs=10,
        image_field="image_urls",
        edit_model_key="qwen image 3.5",
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "enable_prompt_expansion": True,
            "enable_safety_checker": True,
        },
    ),
    "flux 2 max r2i": VisionModelSpec(
        key="flux 2 max r2i",
        label="Flux 2 Max · R2I",
        mode="reference_to_image",
        endpoint="fal-ai/flux-2-max/edit",
        cost_estimate_usd=0.07,
        notes=(
            "Highest-quality multi-ref still from character/style refs. "
            "image_size auto only — 2K is not a Flux-edit field."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=FLUX_EDIT_RESOLUTIONS,
        default_resolution="auto",
        supports_audio=False,
        max_refs=8,
        image_field="image_urls",
        edit_model_key="flux 2 max",
        extra_defaults={"num_images": 1, "output_format": "jpeg", "safety_tolerance": "4"},
    ),
    "flux 3 edit r2i": VisionModelSpec(
        key="flux 3 edit r2i",
        label="FLUX 3 · Edit Image",
        mode="reference_to_image",
        endpoint="blackforestlabs/flux-3/edit-image",
        cost_estimate_usd=0.024,
        notes=(
            "Best for building a still from up to 10 reference images, native 2K/4K. "
            "Promo $0.024 per 1K (1 MP) until Oct 8 2026, then $0.048; "
            "price scales with resolution (512sq/768sq/1k/2k/4k)."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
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
        ),
        default_aspect="auto",
        resolution_choices=("512sq", "768sq", "1k", "2k", "4k"),
        default_resolution="1k",
        supports_audio=False,
        supports_negative=False,
        max_refs=10,
        max_num_images=1,
        image_field="image_urls",
        edit_model_key="flux 3 edit",
        supports_strength=False,
        extra_defaults={
            "safety_tolerance": 2,
            "output_format": "jpeg",
            "enable_prompt_expansion": False,
        },
    ),
    "gpt image 2.5 flare r2i": VisionModelSpec(
        key="gpt image 2.5 flare r2i",
        label="GPT Image 2.5 Flare (quality / speed)",
        mode="reference_to_image",
        endpoint="openai/gpt-image-2.5/flare/edit",
        cost_estimate_usd=0.24,
        notes=(
            "Build a still from refs with GPT Image 2.5 Flare edit. Up to 16 refs. "
            "image_size auto; quality through max; background can be transparent."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        max_refs=16,
        image_field="image_urls",
        edit_model_key="gpt image 2.5 flare",
        supports_mask=True,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2.5 sunburst r2i": VisionModelSpec(
        key="gpt image 2.5 sunburst r2i",
        label="GPT Image 2.5 Sunburst (precision / multi-round edit)",
        mode="reference_to_image",
        endpoint="openai/gpt-image-2.5/sunburst/edit",
        cost_estimate_usd=0.24,
        notes=(
            "Build a still from refs with GPT Image 2.5 Sunburst edit. "
            "Precision / multi-round. Up to 16 refs. Same token price as Flare."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_25_QUALITY,
        default_resolution="high",
        supports_audio=False,
        max_refs=16,
        image_field="image_urls",
        edit_model_key="gpt image 2.5 sunburst",
        supports_mask=True,
        extra_defaults={
            "num_images": 1,
            "output_format": "png",
            "quality": "high",
            "background": "auto",
        },
    ),
    "gpt image 2 r2i": VisionModelSpec(
        key="gpt image 2 r2i",
        label="GPT Image 2 · R2I",
        mode="reference_to_image",
        endpoint="openai/gpt-image-2/edit",
        cost_estimate_usd=0.18,
        notes=(
            "Build a still from refs with GPT Image 2 edit. Up to 16 refs. "
            "image_size auto; quality auto/low/medium/high."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=GPT_IMAGE_SIZES,
        default_aspect="auto",
        resolution_choices=GPT_IMAGE_QUALITY,
        default_resolution="high",
        supports_audio=False,
        max_refs=16,
        image_field="image_urls",
        edit_model_key="gpt image 2",
        extra_defaults={"num_images": 1, "output_format": "png", "quality": "high", "background": "auto"},
    ),
    "nano banana pro r2i": VisionModelSpec(
        key="nano banana pro r2i",
        label="Nano Banana Pro · R2I",
        mode="reference_to_image",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.08,
        notes="Creative multi-ref still from identity/style refs. Colon aspect + 1K/2K (edit max 2K).",
        duration_choices=(),
        default_duration="",
        aspect_choices=("Match source",) + T2I_NANO_ASPECT_CHOICES,
        default_aspect="9:16",
        resolution_choices=NANO_PRO_EDIT_RESOLUTIONS,
        default_resolution="2K",
        supports_audio=False,
        max_refs=14,
        image_field="image_urls",
        edit_model_key="nano banana pro",
        extra_defaults={"num_images": 1},
    ),
    "seedream 5 pro r2i": VisionModelSpec(
        key="seedream 5 pro r2i",
        label="Seedream 5 Pro · R2I",
        mode="reference_to_image",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes=(
            "Grounded multi-ref still from character/style refs. "
            "auto_2K / portrait_16_9 / landscape_16_9 — never 720p."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=I2I_ASPECT_CHOICES + ("Auto 2K", "Auto 4K"),
        default_aspect="Auto 2K",
        resolution_choices=SEEDREAM_EDIT_RESOLUTIONS,
        default_resolution="auto_2K",
        supports_audio=False,
        max_refs=10,
        image_field="image_urls",
        edit_model_key="seedream 5 pro",
        supports_region_boxes=True,
        extra_defaults={"num_images": 1},
    ),
    "muse image edit r2i": VisionModelSpec(
        key="muse image edit r2i",
        label="Muse Image Edit · R2I",
        mode="reference_to_image",
        endpoint="meta/muse-image/edit",
        cost_estimate_usd=0.01,
        notes=(
            "Meta Muse multi-ref stills — precise instruction edits. "
            "Up to 10 images. No mask. ~$0.01/image. "
            "Character Sheet compose can attach all angle stills (max 10)."
        ),
        duration_choices=(),
        default_duration="",
        aspect_choices=(
            "Match source",
            "21:9", "16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16", "9:21",
        ),
        default_aspect="Match source",
        supports_audio=False,
        max_refs=10,
        image_field="image_urls",
        edit_model_key="muse image edit",
        supports_mask=False,
        extra_defaults={"num_images": 1, "output_format": "jpeg"},
    ),
}

# ---------------------------------------------------------------------------
# R2V — Reference → Video (multi identity / omni; freer framing)
# ---------------------------------------------------------------------------

R2V_MODELS: dict[str, VisionModelSpec] = {
    "minimax h3 omni": VisionModelSpec(
        key="minimax h3 omni",
        label="MiniMax H3 · Omni reference",
        mode="reference_to_video",
        endpoint="minimax/h3/reference-to-video",
        cost_estimate_usd=1.30,
        cost_per_second=0.26,
        notes=(
            "H3 omni R2V — Character-first multi identity (up to 9 images) + optional "
            "video/audio advanced refs. Cite Image 1 / Video 1 / Audio 1. "
            "Native stereo · 2K · 5–15s. Default R2V model. Also Studio Video → R2V."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=(
            "adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect="adaptive",
        resolution_choices=("2K",),
        default_resolution="2K",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        max_ref_videos=3,
        max_ref_audios=3,
        max_total_refs=12,
        omni_reference=True,
        duration_as_int=True,
        native_stereo_audio=True,
        prompt_citation_style="plain",
    ),
    "minimax h3 max omni": VisionModelSpec(
        key="minimax h3 max omni",
        label="MiniMax H3 Max · R2V",
        mode="reference_to_video",
        endpoint="minimax/h3-max/reference-to-video",
        cost_estimate_usd=0.40,
        cost_per_second=0.08,
        cost_per_second_by_resolution={"480p": 0.08, "768p": 0.08},
        notes=(
            "H3 Max R2V — cheaper Max stack, multi-ref characters/scenes. "
            "Cite Image 1 / Video 1 / Audio 1. Up to 9 images + 3 videos + 3 audio (≤12). "
            "5–15s · 480P/768P. Est. $0.08/s output; first 4096 ref tokens included, "
            "then $0.02 / 1k tokens. Also Studio Video → R2V. "
            "Optional middle frame: middle_image_url + middle_frame_time (seconds, strictly "
            "between start and end); requires start and end images and native 480P or 768P."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=(
            "adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect="adaptive",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        max_refs=9,
        max_ref_videos=3,
        max_ref_audios=3,
        max_total_refs=12,
        omni_reference=True,
        duration_as_int=True,
        supports_end_frame=True,
        prompt_citation_style="plain",
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
    "gemini omni 1.1 reference": VisionModelSpec(
        key="gemini omni 1.1 reference",
        label="Gemini Omni Flash 1.1 · Reference→Video",
        mode="reference_to_video",
        endpoint="google/gemini-omni-flash/v1.1/reference-to-video",
        cost_estimate_usd=0.80,
        cost_per_second=0.10,
        cost_per_second_by_resolution={
            "360p": 0.03, "720p": 0.10, "1080p": 0.15, "4k": 0.30,
        },
        notes=(
            "Gemini Omni Flash 1.1 R2V — cite <IMAGE_REF_0> / <VIDEO_REF_0> in the prompt. "
            "image_urls plus up to 3 reference videos (each ≤3s). No audio refs on this schema. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
        duration_choices=tuple(str(i) for i in range(3, 11)),
        default_duration="8",
        aspect_choices=("16:9", "9:16"),
        default_aspect="16:9",
        resolution_choices=("360p", "720p", "1080p", "4k"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        max_refs=8,
        max_ref_videos=3,
        max_ref_audios=0,
        duration_as_int=True,
        prompt_citation_style="image_ref",
        image_field="image_urls",
    ),
    "grok imagine 1.5 reference": VisionModelSpec(
        key="grok imagine 1.5 reference",
        label="Grok Imagine 1.5 · Reference pack",
        mode="reference_to_video",
        endpoint="xai/grok-imagine-video/v1.5/reference-to-video",
        cost_estimate_usd=0.66,
        cost_per_second=0.08,
        notes=(
            "Grok Imagine 1.5 R2V — 1–7 reference stills; tag <IMAGE_0>… in the prompt. "
            "Native audio. 1–15s · 480p/720p. Also Studio Video → R2V."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="8",
        aspect_choices=("16:9", "4:3", "3:2", "1:1", "2:3", "3:4", "9:16"),
        default_aspect="16:9",
        resolution_choices=("480p", "720p"),
        default_resolution="480p",
        supports_audio=False,
        supports_negative=False,
        max_refs=7,
        duration_as_int=True,
        native_stereo_audio=True,
        prompt_citation_style="angle",
        image_field="reference_image_urls",
    ),
    "veo 3.1 reference": VisionModelSpec(
        key="veo 3.1 reference",
        label="Veo 3.1 Reference pack",
        mode="reference_to_video",
        endpoint="fal-ai/veo3.1/reference-to-video",
        cost_estimate_usd=3.20,
        cost_per_second=0.40,
        notes="R2V guided by 1–N reference stills. ~$0.40/s on fal (standard Veo family).",
        max_refs=8,
        duration_choices=("8s",),
        default_duration="8s",
        extra_defaults={"generate_audio": True, "auto_fix": False, "safety_tolerance": "4"},
    ),
    "seedance 2.0 reference": VisionModelSpec(
        key="seedance 2.0 reference",
        label="Seedance 2.0 · Reference-to-Video",
        mode="reference_to_video",
        endpoint="bytedance/seedance-2.0/reference-to-video",
        cost_estimate_usd=1.50,
        cost_per_second=0.30,
        notes=(
            "Seedance 2.0 R2V — multi reference stills (identity/style). "
            "aspect_ratio: auto | 21:9 | 16:9 | 4:3 | 1:1 | 3:4 | 9:16 (default auto). "
            "Not I2V start-frame lock. Also Studio Video → R2V."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(4, 16)),
        default_duration="5",
        aspect_choices=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="auto",
        omit_aspect_ratio=False,
        resolution_choices=("480p", "720p"),  # fal R2V schema (not 1080p)
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,  # never send negative_prompt
        max_refs=9,
        duration_as_int=False,  # API expects string "15" / "auto", not int
        image_field="image_urls",
        extra_defaults={"generate_audio": True},
        hidden=True,
    ),
    "seedance 2.5 reference": VisionModelSpec(
        key="seedance 2.5 reference",
        label="Seedance 2.5 · Reference-to-Video",
        mode="reference_to_video",
        endpoint="bytedance/seedance-2.5/reference-to-video",
        cost_estimate_usd=2.31,
        cost_per_second=0.473,
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        notes=(
            "Seedance 2.5 R2V — up to 50 multimodal refs (images/video/audio), "
            "up to 30s single-pass, native audio. Cite [Image1] / [Video1] / [Audio1]. "
            "Character/Scene sheets bind as real image_urls. "
            "Token est. $0.0214/1k tokens; video refs ×0.6 (image/audio refs free). "
            "Limitation: partner photoreal-face filter. Strengths: long take, high ref count, action."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(4, 31)),
        default_duration="5",
        aspect_choices=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="auto",
        omit_aspect_ratio=False,
        resolution_choices=("480p", "720p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        max_refs=30,  # images; total multimodal cap 50 with video/audio
        max_ref_videos=10,
        max_ref_audios=10,
        max_total_refs=50,
        duration_as_int=False,
        image_field="image_urls",
        prompt_citation_style="plain",
        extra_defaults={"generate_audio": True},
    ),
    "wan 3.0 reference": VisionModelSpec(
        key="wan 3.0 reference",
        label="Wan 3.0 · Reference→Video",
        mode="reference_to_video",
        endpoint="alibaba/wan-3.0/reference-to-video",
        cost_estimate_usd=1.00,
        cost_per_second=0.20,
        cost_per_second_by_resolution={"480p": 0.05, "720p": 0.10, "1080p": 0.20},
        notes=(
            "Wan 3.0 R2V — up to 10 images + 5 videos (~15s) + 5 audio (~15s). "
            "Cite Image 1 / Image 2 (character vs scene), Video 1, Audio 1 in the prompt. "
            "2–30s or auto · 1080p default · native audio. "
            "Est. $0.05/s @480p · $0.10/s @720p · $0.20/s @1080p. Also Studio Video → R2V."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(2, 31)),
        default_duration="5",
        aspect_choices=(
            "adaptive",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="adaptive",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="1080p",
        supports_audio=True,
        supports_negative=False,
        max_refs=10,
        max_ref_videos=5,
        max_ref_audios=5,
        omni_reference=True,
        duration_as_int=True,
        native_stereo_audio=False,
        prompt_citation_style="plain",
        image_field="reference_image_urls",
        extra_defaults={"audio": True, "enable_prompt_expansion": True},
    ),
    # FLUX 3 listed under R2V as identity-ref emphasis (still single-image API)
    "flux 3 r2v": VisionModelSpec(
        key="flux 3 r2v",
        label="FLUX 3 · Identity ref (R2V)",
        mode="reference_to_video",
        endpoint="blackforestlabs/flux-3/image-to-video",
        cost_estimate_usd=1.36,
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        draft_endpoint="blackforestlabs/flux-3/image-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 with Character as identity ref (freer framing). "
            "Single still only — no multi-char element API. "
            "For multi-pose timed pins use Director · Keyframe Take. "
            "Aspect follows still (no aspect_ratio)."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        aspect_choices=(ASPECT_FOLLOWS_STILL,),
        default_aspect=ASPECT_FOLLOWS_STILL,
        omit_aspect_ratio=True,
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        max_refs=1,
        duration_as_int=True,
        image_field="image_url",
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
}

# ---------------------------------------------------------------------------
# V2V — Video → Video (source clip + prompt; align with Studio V2V)
# ---------------------------------------------------------------------------

V2V_MODELS: dict[str, VisionModelSpec] = {
    "h3 max recast": VisionModelSpec(
        key="h3 max recast",
        label="H3 Max Recast",
        mode="video_to_video",
        endpoint="minimax/h3-max/recast",
        cost_estimate_usd=2.25,  # 5s × $0.45 @1080p
        cost_per_second=0.45,
        cost_per_second_by_resolution={"768p": 0.30, "1080p": 0.45},
        notes=(
            "Best for swapping up to 4 people from reference photos while keeping "
            "motion, cuts, and audio. Source 5–30s (no single shot over 15s). "
            "$0.30/s @768p, $0.45/s @1080p, billed on output seconds."
        ),
        duration_param="",
        duration_choices=tuple(str(i) for i in range(5, 31)),
        default_duration="5",
        aspect_choices=(),
        default_aspect="",
        resolution_choices=("768P", "1080P"),
        default_resolution="1080P",
        supports_audio=False,
        supports_negative=False,
        max_refs=4,
        video_field="video_url",
        image_field="reference_image_urls",
    ),
    "ltx 2.3 quality outpaint": VisionModelSpec(
        key="ltx 2.3 quality outpaint",
        label="LTX 2.3 Quality Outpaint",
        mode="video_to_video",
        endpoint="fal-ai/ltx-2.3-quality/outpaint",
        cost_estimate_usd=0.27,
        cost_per_second=None,
        notes=(
            "Best for prompted side-fill: describe what fills the new margins. "
            "$0.0024075 per megapixel (width × height × frames); "
            "~$0.27 for 121 frames at 1280×720."
        ),
        duration_param="",
        duration_choices=tuple(str(i) for i in range(1, 21)),
        default_duration="5",
        aspect_choices=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16", "9:21"),
        default_aspect="16:9",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        video_field="video_url",
        extra_defaults={
            "source_scale": 1,
            "video_strength": 1,
            "generate_audio": True,
        },
    ),
    "flux 3 extend v2v": VisionModelSpec(
        key="flux 3 extend v2v",
        label="FLUX 3 · Extend (V2V)",
        mode="video_to_video",
        endpoint="blackforestlabs/flux-3/extend-video",
        hidden=True,
        cost_estimate_usd=3.28,  # 8s × $0.41 @720p
        cost_per_second=0.41,
        cost_per_second_by_resolution={"720p": 0.41, "1080p": 0.53},
        draft_endpoint="blackforestlabs/flux-3/extend-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "Continue a clip with prompt + optional native audio. "
            "Same family as Extend Video tab; listed here for Studio-aligned V2V. "
            "Est. $0.41/s @720p · $0.53/s @1080p (extend, not I2V)."
        ),
        duration_choices=("auto",) + tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        duration_as_int=True,
        video_field="video_url",
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
    "gemini omni 1.1 edit": VisionModelSpec(
        key="gemini omni 1.1 edit",
        label="Gemini Omni Flash 1.1 · Edit (V2V)",
        mode="video_to_video",
        endpoint="google/gemini-omni-flash/v1.1/edit",
        cost_estimate_usd=0.80,  # estimate uses ~8s @720p; output follows source
        cost_per_second=0.10,
        cost_per_second_by_resolution={
            "360p": 0.03, "720p": 0.10, "1080p": 0.15, "4k": 0.30,
        },
        notes=(
            "Gemini Omni Flash 1.1 NL video edit — prompt + source clip (video_url). "
            "No first/last frame. No duration/aspect on the API; output follows the source. "
            "Optional resolution 360p/720p/1080p/4k. "
            "Est. $0.03/s @360p · $0.10/s @720p · $0.15/s @1080p · $0.30/s @4k."
        ),
        duration_param="",
        duration_choices=(),
        default_duration="8",
        aspect_choices=(),
        default_aspect="",
        resolution_choices=("360p", "720p", "1080p", "4k"),
        default_resolution="720p",
        supports_audio=False,
        supports_negative=False,
        supports_end_frame=False,
        video_field="video_url",
    ),
    "sync 3 lipsync": VisionModelSpec(
        key="sync 3 lipsync",
        label="sync-3 · Lipsync (V2V)",
        mode="video_to_video",
        endpoint="fal-ai/sync-lipsync/v3",
        cost_estimate_usd=1.33,  # ~10s at $8/min
        cost_per_second=8.0 / 60.0,
        notes=(
            "sync-3 lipsync — source clip + dialogue audio. Est. $8/min. "
            "Prompt is unused; attach an audio ref. Estimate uses source length (max 120s)."
        ),
        duration_choices=("5", "10", "15", "30", "60", "90", "120"),
        default_duration="10",
        aspect_choices=(),
        resolution_choices=(),
        supports_audio=False,
        supports_negative=False,
        max_ref_audios=1,
        video_field="video_url",
        extra_defaults={"sync_mode": "cut_off"},
    ),
}

# ---------------------------------------------------------------------------
# Bridge / connect shots (start + end frame)
# ---------------------------------------------------------------------------

BRIDGE_MODELS: dict[str, VisionModelSpec] = {
    "veo 3.1 fast bridge": VisionModelSpec(
        key="veo 3.1 fast bridge",
        label="Veo 3.1 Fast · First→Last frame",
        mode="bridge",
        endpoint="fal-ai/veo3.1/fast/first-last-frame-to-video",
        # fal billing: $0.15/s
        cost_estimate_usd=0.90,  # 6s × $0.15
        cost_per_second=0.15,
        notes="Faster bridge. ~$0.15/s on fal. Recommended default for connect shots.",
        default_duration="6s",
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        extra_defaults={"generate_audio": True, "auto_fix": False, "safety_tolerance": "4"},
    ),
    "veo 3.1 bridge": VisionModelSpec(
        key="veo 3.1 bridge",
        label="Veo 3.1 · First→Last frame",
        mode="bridge",
        endpoint="fal-ai/veo3.1/first-last-frame-to-video",
        # fal billing: $0.40/s (user invoice)
        cost_estimate_usd=3.20,  # 8s × $0.40
        cost_per_second=0.40,
        notes=(
            "Bridge two stills into a continuous move (e.g. upstairs → living room). "
            "~$0.40/s on fal. Prompt: path, speed, keep architecture consistent."
        ),
        aspect_choices=("auto", "16:9", "9:16"),
        default_aspect="auto",
        extra_defaults={"generate_audio": True, "auto_fix": False, "safety_tolerance": "4"},
    ),
    "hailuo 02 bridge": VisionModelSpec(
        key="hailuo 02 bridge",
        label="Hailuo 02 · Start+End frame",
        mode="bridge",
        endpoint="fal-ai/minimax/hailuo-02/standard/image-to-video",
        cost_estimate_usd=0.30,
        cost_per_second=0.04,
        notes="Uses image_url + end_image_url. Cheaper bridge alternative.",
        duration_choices=("6", "10"),
        default_duration="6",
        supports_audio=False,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        resolution_choices=("512P", "768P"),
        default_resolution="768P",
        extra_defaults={"prompt_optimizer": True},
        hidden=True,
    ),
    # --- First→Last via I2V endpoints (Kling / Seedance / H3) — listed early ---
    "kling o3 pro bridge": VisionModelSpec(
        key="kling o3 pro bridge",
        label="Kling O3 Pro · First→Last",
        mode="bridge",
        endpoint="fal-ai/kling-video/o3/pro/image-to-video",
        cost_estimate_usd=0.42,  # ~3s × $0.14
        cost_per_second=0.14,
        notes=(
            "Kling O3 Pro first→last — image_url + end_image_url. "
            "Duration 3–15s (default 3 for cut bridges). Optional generate_audio."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="3",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        supports_audio=True,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        resolution_choices=(),
        extra_defaults={"generate_audio": True},
    ),
    "kling o3 standard bridge": VisionModelSpec(
        key="kling o3 standard bridge",
        label="Kling O3 Standard · First→Last",
        mode="bridge",
        endpoint="fal-ai/kling-video/o3/standard/image-to-video",
        cost_estimate_usd=0.34,  # ~3s × $0.112
        cost_per_second=0.112,
        notes=(
            "Kling O3 Standard first→last — image_url + end_image_url. "
            "Duration 3–15s (shortest bridge ~3s). Optional generate_audio."
        ),
        duration_choices=tuple(str(i) for i in range(3, 16)),
        default_duration="3",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        supports_audio=True,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        resolution_choices=(),
        extra_defaults={"generate_audio": True},
    ),
    "kling o1 bridge": VisionModelSpec(
        key="kling o1 bridge",
        label="Kling O1 · First→Last",
        mode="bridge",
        endpoint="fal-ai/kling-video/o1/standard/image-to-video",
        cost_estimate_usd=0.39,  # ~3s × $0.13
        cost_per_second=0.13,
        notes=(
            "Kling O1 Standard first→last — start_image_url + end_image_url. "
            "Duration 3–10s."
        ),
        duration_choices=tuple(str(i) for i in range(3, 11)),
        default_duration="3",
        aspect_choices=("16:9", "9:16", "1:1"),
        default_aspect="16:9",
        supports_audio=False,
        supports_negative=False,
        first_frame_field="start_image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        resolution_choices=(),
        extra_defaults={},
        hidden=True,
    ),
    "flux 3 bridge": VisionModelSpec(
        key="flux 3 bridge",
        label="FLUX 3 · First→Last frame",
        mode="bridge",
        endpoint="blackforestlabs/flux-3/first-last-frame-to-video",
        cost_estimate_usd=1.36,  # 8s × $0.17
        cost_per_second=0.17,
        cost_per_second_by_resolution={"720p": 0.17, "1080p": 0.29},
        draft_endpoint="blackforestlabs/flux-3/first-last-frame-to-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "FLUX 3 first→last (BFL on fal) — bridge two stills (day→night, porch→interior). "
            "Requires start + end. 5–20s · 720p/1080p · optional native audio. "
            "Draft first → Enhance to full. "
            "Est. ~$0.17/s @720p · ~$0.29/s @1080p · draft ~$0.06/s."
        ),
        duration_choices=tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        aspect_choices=(
            "auto", "21:9", "2:1", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        first_frame_field="start_image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        duration_as_int=True,
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
    "seedance 2.5 bridge": VisionModelSpec(
        key="seedance 2.5 bridge",
        label="Seedance 2.5 · First→Last",
        mode="bridge",
        endpoint="bytedance/seedance-2.5/image-to-video",
        cost_estimate_usd=1.89,  # ~4s @720p token ballpark
        cost_per_second=0.473,
        cost_per_second_by_resolution={"480p": 0.2205, "720p": 0.473},
        notes=(
            "Seedance 2.5 I2V first→last — image_url + end_image_url. "
            "Duration 4–30s · 480p/720p · native audio. "
            "Partner photoreal-face filter may apply."
        ),
        duration_choices=tuple(str(i) for i in range(4, 31)),
        default_duration="4",
        aspect_choices=(
            "auto",
            "21:9",
            "16:9",
            "4:3",
            "1:1",
            "3:4",
            "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("480p", "720p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        duration_as_int=False,
        extra_defaults={"generate_audio": True},
    ),
    "seedance 2.0 bridge": VisionModelSpec(
        key="seedance 2.0 bridge",
        label="Seedance 2.0 · First→Last",
        mode="bridge",
        endpoint="bytedance/seedance-2.0/image-to-video",
        cost_estimate_usd=1.20,  # ~4s @720p
        cost_per_second=0.30,
        notes=(
            "Seedance 2.0 I2V first→last — image_url + end_image_url. "
            "Duration 4–15s. Prefer 2.5 when available."
        ),
        duration_choices=tuple(str(i) for i in range(4, 16)),
        default_duration="4",
        aspect_choices=("auto", "16:9", "9:16", "1:1"),
        default_aspect="auto",
        resolution_choices=("480p", "720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        duration_as_int=False,
        extra_defaults={"generate_audio": True},
        hidden=True,
    ),
    "minimax h3 bridge": VisionModelSpec(
        key="minimax h3 bridge",
        label="H3 · First→Last",
        mode="bridge",
        endpoint="minimax/h3/image-to-video",
        cost_estimate_usd=1.30,  # 5s × $0.26
        cost_per_second=0.26,
        notes=(
            "MiniMax H3 I2V first→last — first frame + end_image_url. "
            "Duration 5–15s · 2K · native stereo on output. Aspect follows start still."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("2K",),
        default_resolution="2K",
        supports_audio=False,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        duration_as_int=True,
        native_stereo_audio=True,
        omit_aspect_ratio=True,
    ),
    "minimax h3 max turbo bridge": VisionModelSpec(
        key="minimax h3 max turbo bridge",
        label="H3 Max Turbo · First→Last",
        mode="bridge",
        endpoint="minimax/h3-max-turbo/image-to-video",
        cost_estimate_usd=0.05,
        cost_per_second=0.01,
        cost_per_second_by_resolution={"480p": 0.00625, "768p": 0.01},
        notes=(
            "H3 Max Turbo first→last — image_url + end_image_url. "
            "Cheap scout, 768p cap. 5–15s · 480P/768P. Aspect follows start still. "
            "Does not replace H3 Max or H3 R2V."
        ),
        duration_choices=tuple(str(i) for i in range(5, 16)),
        default_duration="5",
        aspect_choices=("auto",),
        default_aspect="auto",
        resolution_choices=("480P", "768P"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        first_frame_field="image_url",
        last_frame_field="end_image_url",
        requires_end_frame=True,
        duration_as_int=True,
        omit_aspect_ratio=True,
        extra_defaults={
            "prompt_expansion_mode": "balanced",
            "enable_safety_checker": True,
        },
    ),
}

# ---------------------------------------------------------------------------
# Extend video (source clip + prompt)
# ---------------------------------------------------------------------------

EXTEND_MODELS: dict[str, VisionModelSpec] = {
    "flux 3 extend": VisionModelSpec(
        key="flux 3 extend",
        label="FLUX 3 · Extend Video",
        mode="extend",
        endpoint="blackforestlabs/flux-3/extend-video",
        cost_estimate_usd=3.28,  # 8s × $0.41 @720p
        cost_per_second=0.41,
        cost_per_second_by_resolution={"720p": 0.41, "1080p": 0.53},
        draft_endpoint="blackforestlabs/flux-3/extend-video/draft",
        enhance_endpoint="blackforestlabs/flux-3/draft-enhance",
        cost_per_second_draft=0.06,
        notes=(
            "Continues a clip from its last frames. Source under 50 MB and 15s. "
            "5–20s or auto, 720p or 1080p. $0.41/s at 720p, $0.53/s at 1080p. "
            "The file is the new footage. Join with source stitches it onto the clip. "
            "Draft first, then Enhance, if you want the cheaper pass."
        ),
        returns_new_segment=True,
        duration_choices=("auto",) + tuple(str(i) for i in range(5, 21)),
        default_duration="8",
        aspect_choices=(
            "auto", "21:9", "2:1", "16:9", "4:3", "1:1", "3:4", "9:16",
        ),
        default_aspect="auto",
        resolution_choices=("720p", "1080p"),
        default_resolution="720p",
        supports_audio=True,
        supports_negative=False,
        duration_as_int=True,
        video_field="video_url",
        extra_defaults={"generate_audio": True, "safety_tolerance": 2},
    ),
    "h3 max extend": VisionModelSpec(
        key="h3 max extend",
        label="H3 Max · Extend Video",
        mode="extend",
        endpoint="minimax/h3-max/extend-video",
        cost_estimate_usd=0.40,
        cost_per_second=0.08,
        cost_per_second_by_resolution={
            "480p": 0.05,
            "768p": 0.08,
            "1080p": 0.16,
            "2k": 0.32,
        },
        notes=(
            "Best for continuing an H3 Max clip. Adds 1–15s to a source up to 60s "
            "and returns the full clip (source plus the new seconds). "
            "$0.05/s at 480p, $0.08/s at 768p, $0.16/s at 1080p, $0.32/s at 2K, "
            "on the new seconds. The first 4,096 reference tokens are included; "
            "extra source tokens are $0.02 per 1,000."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="5",
        aspect_choices=("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect="auto",
        resolution_choices=("480P", "768P", "1080P", "2K"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
        max_ref_audios=3,
        video_field="video_url",
        extra_defaults={
            "enable_prompt_expansion": True,
            "output": "extended",
            "enable_safety_checker": True,
        },
    ),
    "h3 max turbo extend": VisionModelSpec(
        key="h3 max turbo extend",
        label="H3 Max Turbo · Extend Video",
        mode="extend",
        endpoint="minimax/h3-max-turbo/extend-video",
        cost_estimate_usd=0.20,
        cost_per_second=0.04,
        cost_per_second_by_resolution={
            "480p": 0.025,
            "768p": 0.04,
            "1080p": 0.08,
            "2k": 0.16,
        },
        notes=(
            "Best for a cheaper H3 Max continuation. Adds 1–15s and returns the full clip. "
            "$0.025/s at 480p, $0.04/s at 768p, $0.08/s at 1080p, $0.16/s at 2K. "
            "The source clip itself is not billed."
        ),
        duration_choices=tuple(str(i) for i in range(1, 16)),
        default_duration="5",
        aspect_choices=("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        default_aspect="auto",
        resolution_choices=("480P", "768P", "1080P", "2K"),
        default_resolution="768P",
        supports_audio=False,
        supports_negative=False,
        duration_as_int=True,
        max_ref_audios=3,
        video_field="video_url",
        extra_defaults={
            "enable_prompt_expansion": True,
            "output": "extended",
            "enable_safety_checker": True,
        },
    ),
}


def models_for_mode(mode: VisionMode) -> dict[str, VisionModelSpec]:
    if mode == "text_to_image":
        return T2I_MODELS
    if mode == "image_to_image":
        return I2I_MODELS
    if mode == "reference_to_image":
        return R2I_MODELS
    if mode == "text_to_video":
        return T2V_MODELS
    if mode == "image_to_video":
        return I2V_MODELS
    if mode == "reference_to_video":
        return R2V_MODELS
    if mode == "video_to_video":
        return V2V_MODELS
    if mode == "extend":
        return EXTEND_MODELS
    return BRIDGE_MODELS


def vision_labels(mode: VisionMode) -> list[str]:
    return [s.label for s in models_for_mode(mode).values() if not s.hidden]


def find_vision_model(
    label_or_key: str | None,
    mode: VisionMode | None = None,
) -> VisionModelSpec | None:
    if not label_or_key:
        return None
    raw = label_or_key.strip().lower()
    # Ray 2 no longer has a live fal listing. Saved projects use Ray 3.2.
    if raw in {
        "luma ray 2",
        "vision:luma ray 2",
        "fal-ai/luma-dream-machine/ray-2",
        "luma ray 2 t2v",
    }:
        raw = "luma ray 3.2"
    registries = (
        [models_for_mode(mode)]
        if mode
        else [
            T2I_MODELS,
            I2I_MODELS,
            R2I_MODELS,
            T2V_MODELS,
            I2V_MODELS,
            R2V_MODELS,
            V2V_MODELS,
            BRIDGE_MODELS,
            EXTEND_MODELS,
        ]
    )
    for reg in registries:
        if raw in reg:
            return reg[raw]
        for spec in reg.values():
            if spec.label.lower() == raw or spec.key == raw:
                return spec
    return None


def default_vision_model(mode: VisionMode) -> VisionModelSpec:
    reg = models_for_mode(mode)
    # Prefer practical defaults per mode
    for key in (
        "flux 2 pro t2i",
        "flux 2 pro i2i",
        "flux 2 pro r2i",
        "veo 3.1 fast",
        "veo 3.1 fast i2v",
        "flux 3 i2v",
        "minimax h3 omni",
        "flux 3 extend v2v",
        "veo 3.1 fast bridge",
        "flux 3 extend",
    ):
        if key in reg:
            return reg[key]
    return next(iter(reg.values()))


def is_still_mode(mode: VisionMode | str | None) -> bool:
    """True for pure still modes (T2I / I2I / R2I) — no video duration / audio."""
    return mode in ("text_to_image", "image_to_image", "reference_to_image")


def is_r2v_mode(mode: VisionMode | str | None) -> bool:
    return mode == "reference_to_video"


def is_r2i_mode(mode: VisionMode | str | None) -> bool:
    return mode == "reference_to_image"


def vision_duration_eff(
    spec: VisionModelSpec,
    duration_token: str | None,
) -> tuple[float, str]:
    """Clamp requested duration to this model's enum / max before pricing."""
    from app.pricing import clamp_estimate_duration

    return clamp_estimate_duration(
        duration_token,
        duration_enum=spec.duration_choices,
        default=spec.default_duration,
    )


def duration_seconds(token: str | None) -> float:
    """
    Parse UI duration tokens to seconds.

    Accepts ``\"8s\"``, ``\"8\"``, ``\"10\"``, etc. Defaults to 8s when missing/invalid.
    """
    if not token:
        return 8.0
    t = str(token).strip().lower()
    # FLUX 3 / Seedance-style "auto" — use a mid ballpark for cost UI
    if t in ("auto", "default"):
        return 8.0
    # Keep only leading number (handles "8s", "8 sec", "10")
    num = ""
    for ch in t:
        if ch.isdigit() or ch == ".":
            num += ch
        elif num:
            break
    try:
        secs = float(num) if num else 8.0
    except (TypeError, ValueError):
        secs = 8.0
    return max(0.5, secs)


# fal Seedance 2.5 supported frame sizes (authoritative for token cost)
_SEEDANCE_25_FRAMES: dict[tuple[str, str], tuple[int, int]] = {
    ("480p", "21:9"): (992, 432),
    ("480p", "16:9"): (864, 496),
    ("480p", "4:3"): (752, 560),
    ("480p", "1:1"): (640, 640),
    ("480p", "3:4"): (560, 752),
    ("480p", "9:16"): (496, 864),
    ("720p", "21:9"): (1470, 630),
    ("720p", "16:9"): (1280, 720),
    ("720p", "4:3"): (1112, 834),
    ("720p", "1:1"): (960, 960),
    ("720p", "3:4"): (834, 1112),
    ("720p", "9:16"): (720, 1280),
}
# Full Seedance 2.5, fal price line 10 Dec 2026. 480p and 720p share a token rate.
SEEDANCE_25_TOKEN_USD_PER_1K = 0.0214
SEEDANCE_25_TOKEN_1080 = 0.0234
SEEDANCE_25_TOKEN_4K = 0.0094
# With any video reference the whole request uses these rates instead.
SEEDANCE_25_VIDEO_REF_TOKEN = 0.0128
SEEDANCE_25_VIDEO_REF_TOKEN_1080 = 0.0140
SEEDANCE_25_VIDEO_REF_TOKEN_4K = 0.0058
# Flash is a lower token rate. Video inputs multiply that rate by 0.614.
SEEDANCE_25_FLASH_TOKEN_USD_PER_1K = 0.014
SEEDANCE_25_FLASH_VIDEO_REF_MULTIPLIER = 0.614
# Published "roughly per second" for tiers we do not have a frame table for.
SEEDANCE_25_ROUGH_PER_S = {"1080p": 1.164, "4k": 1.840, "2160p": 1.840}

# Seedance 2.6 token rates, fal price line 18 Dec 2026.
# 1080p and 4K frames are the 720p table scaled 1.5× and 3× (1920×1080, 3840×2160 at 16:9).
SEEDANCE_26_TOKEN_USD_PER_1K = {"720p": 0.0226, "1080p": 0.0248, "4k": 0.0100}
SEEDANCE_26_VIDEO_REF_TOKEN = {"720p": 0.0136, "1080p": 0.0148, "4k": 0.0062}
# Flash rates from the live fal price line, 25 Dec 2026. No 4K tier.
SEEDANCE_26_FLASH_TOKEN_USD_PER_1K = {"720p": 0.0094, "1080p": 0.0084}
SEEDANCE_26_FLASH_VIDEO_REF_TOKEN = {"720p": 0.0056, "1080p": 0.0050}


def is_seedance_26_endpoint(endpoint: str | None) -> bool:
    ep = (endpoint or "").strip().lower()
    return "seedance-2.6" in ep or "seedance/2.6" in ep


def is_seedance_26_spec(spec: VisionModelSpec | None) -> bool:
    if spec is None:
        return False
    if is_seedance_26_endpoint(spec.endpoint):
        return True
    return "2.6" in (spec.key or "").lower() and "seedance" in (spec.key or "").lower()


def _seedance_26_frame(resolution: str, aspect_ratio: str) -> tuple[int, int]:
    ar = (aspect_ratio or "16:9").strip().lower()
    if ar in ("auto", "default", "", "—", "none", "follows still"):
        ar = "16:9"
    base = _SEEDANCE_25_FRAMES.get(("720p", ar)) or _SEEDANCE_25_FRAMES[("720p", "16:9")]
    res = (resolution or "720p").strip().lower()
    if res in ("4k", "2160p"):
        scale = 3.0
    elif res == "1080p":
        scale = 1.5
    else:
        scale = 1.0
    return int(round(base[0] * scale)), int(round(base[1] * scale))


def estimate_seedance_26_cost(
    *,
    duration_s: float,
    resolution: str | None = "720p",
    aspect_ratio: str | None = "16:9",
    has_video_refs: bool = False,
    input_video_duration_s: float = 0.0,
    endpoint: str | None = None,
) -> float:
    """Seedance 2.6 token formula. Audio does not change the rate."""
    flash = "/flash/" in (endpoint or "").strip().lower()
    res = (resolution or "720p").strip().lower()
    if res in ("2160p", "4k"):
        res = "1080p" if flash else "4k"
    elif res != "1080p":
        res = "720p"
    out_dur = max(0.5, float(duration_s or 5.0))
    in_dur = max(0.0, float(input_video_duration_s or 0.0)) if has_video_refs else 0.0
    if flash:
        table = (
            SEEDANCE_26_FLASH_VIDEO_REF_TOKEN
            if has_video_refs
            else SEEDANCE_26_FLASH_TOKEN_USD_PER_1K
        )
    else:
        table = SEEDANCE_26_VIDEO_REF_TOKEN if has_video_refs else SEEDANCE_26_TOKEN_USD_PER_1K
    rate = table[res]
    w, h = _seedance_26_frame(res, aspect_ratio or "16:9")
    tokens = (h * w * (in_dur + out_dur) * 24.0) / 1024.0
    return round(max(0.05, (tokens / 1000.0) * rate), 3)


def is_seedance_25_endpoint(endpoint: str | None) -> bool:
    ep = (endpoint or "").strip().lower()
    return "seedance-2.5" in ep or "seedance/2.5" in ep


def is_seedance_25_spec(spec: VisionModelSpec | None) -> bool:
    if spec is None:
        return False
    if is_seedance_25_endpoint(spec.endpoint):
        return True
    return "2.5" in (spec.key or "").lower() and "seedance" in (spec.key or "").lower()


def _seedance_token_usd_per_1k(
    endpoint: str | None,
    resolution: str,
    *,
    has_video_refs: bool,
) -> float:
    """Fal's per-1,000-token rate. Flash is cheaper. Video refs use their own rate."""
    flash = "flash" in (endpoint or "").lower()
    res = (resolution or "720p").strip().lower()
    if flash:
        rate = SEEDANCE_25_FLASH_TOKEN_USD_PER_1K
        if has_video_refs:
            rate *= SEEDANCE_25_FLASH_VIDEO_REF_MULTIPLIER
        return rate
    if res in ("4k", "2160p"):
        return SEEDANCE_25_VIDEO_REF_TOKEN_4K if has_video_refs else SEEDANCE_25_TOKEN_4K
    if res == "1080p":
        return SEEDANCE_25_VIDEO_REF_TOKEN_1080 if has_video_refs else SEEDANCE_25_TOKEN_1080
    return SEEDANCE_25_VIDEO_REF_TOKEN if has_video_refs else SEEDANCE_25_TOKEN_USD_PER_1K


def estimate_seedance_25_cost(
    *,
    duration_s: float,
    resolution: str | None = "720p",
    aspect_ratio: str | None = "16:9",
    has_video_refs: bool = False,
    input_video_duration_s: float = 0.0,
    endpoint: str | None = None,
) -> float:
    """
    Seedance 2.5 fal token formula.

    tokens = (height * width * (input_video_duration + output_duration) * 24) / 1024
    480p and 720p use the frame table. 1080p and 4K use fal's published
    per-second figures (they follow duration; aspect is folded into "roughly").
    Flash is $0.014 / 1k tokens (about $0.3024/s at 720p 16:9).
    Video references bill input and output seconds at the video-ref rate.
    Image and audio references are not billed.
    """
    res = (resolution or "720p").strip().lower()
    out_dur = max(0.5, float(duration_s or 5.0))
    in_dur = max(0.0, float(input_video_duration_s or 0.0)) if has_video_refs else 0.0
    rate = _seedance_token_usd_per_1k(endpoint, res, has_video_refs=has_video_refs)
    if res in ("1080p", "4k", "2160p"):
        # Fal publishes a per-second figure here, not a frame size.
        # Video refs use the ratio of the two published token rates.
        per_s = SEEDANCE_25_ROUGH_PER_S.get(res, SEEDANCE_25_ROUGH_PER_S["1080p"])
        if has_video_refs:
            plain = _seedance_token_usd_per_1k(endpoint, res, has_video_refs=False)
            if plain:
                per_s *= rate / plain
        return round(max(0.05, per_s * (out_dur + in_dur)), 3)
    if res not in ("480p", "720p"):
        res = "720p"
    ar = (aspect_ratio or "16:9").strip().lower()
    if ar in ("auto", "default", "", "—", "none", "follows still"):
        ar = "16:9"
    wh = _SEEDANCE_25_FRAMES.get((res, ar)) or _SEEDANCE_25_FRAMES[(res, "16:9")]
    w, h = wh
    tokens = (h * w * (in_dur + out_dur) * 24.0) / 1024.0
    cost = (tokens / 1000.0) * rate
    return round(max(0.05, cost), 3)


def clamp_vision_num_images(spec: VisionModelSpec, n: int | None) -> int:
    """UI batch count for stills: 1..VISION_BATCH_MAX (sequential if API is 1-at-a-time)."""
    try:
        want = int(n) if n is not None else 1
    except (TypeError, ValueError):
        want = 1
    want = max(1, want)
    if is_still_mode(spec.mode):
        return min(want, VISION_BATCH_MAX)
    return 1


# Kling reference-to-video, when the request includes video (fal, 10 Dec 2026).
# Billable seconds are input + output, at least 2× the output.
_KLING_VIDEO_REF_RATES: dict[str, dict[str, float]] = {
    "kling/v4/reference-to-video": {"720p": 0.094, "1080p": 0.141, "4k": 0.329},
    "kling/v4/flash/reference-to-video": {"720p": 0.063},
}

_RES_ALIASES = {
    "2160p": "4k",
    "4k": "2160p",
    "4320p": "8k",
    "8k": "4320p",
    "uhd": "4k",
}


def _price_from_table(table: dict, *candidates: str | None) -> float | None:
    """Case-insensitive lookup. 4k and 2160p match each other."""
    if not table:
        return None
    amap = {str(k).strip().lower(): float(v) for k, v in table.items()}
    for raw in candidates:
        key = (raw or "").strip().lower()
        if not key or key in ("auto", "default", "—", "none"):
            continue
        if key in amap:
            return amap[key]
        alt = _RES_ALIASES.get(key)
        if alt and alt in amap:
            return amap[alt]
    return None


def estimate_vision_cost(
    spec: VisionModelSpec,
    *,
    duration_token: str | None = None,
    resolution: str | None = None,
    aspect_ratio: str | None = None,
    generate_audio: bool | None = None,
    num_images: int | None = None,
    has_video_refs: bool = False,
    input_video_duration_s: float = 0.0,
    draft: bool = False,
) -> float:
    """
    Conservative USD ballpark for UI (not billing).

    Video modes: **total job cost** = rate × selected duration (seconds), then
    resolution / audio multipliers. Never show a bare per-second rate as the total.
    Still modes: per-image × count (multi-variant batch).

    Seedance 2.5 uses fal's token formula ($0.0214/1k tokens; video refs ×0.6).
    """
    if is_still_mode(spec.mode):
        ep_still = (spec.endpoint or "").lower()
        n = clamp_vision_num_images(spec, num_images)
        still_table = getattr(spec, "still_cost_by_resolution", None) or {}
        if still_table:
            unit = _price_from_table(
                still_table,
                resolution,
                aspect_ratio,
                spec.default_resolution,
                spec.default_aspect,
            )
            if unit is not None:
                return round(max(0.01, unit * n), 4)
        res = (resolution or spec.default_resolution or "").lower()
        if "qwen-image-3.5" in ep_still:
            if "edit" in ep_still:
                unit = 0.032 if res in ("2k", "2048") else 0.02
            else:
                unit = 0.024 if res in ("2k", "2048") else 0.012
            return round(max(0.01, unit * n), 3)
        if "qwen-image-3" in ep_still:
            unit = 0.075 if res in ("2k", "2048") else 0.04
            return round(max(0.01, unit * n), 3)
        if "blackforestlabs/flux-3/" in ep_still and (
            "text-to-image" in ep_still or "edit-image" in ep_still
        ):
            from app.fal.models import flux3_image_unit_usd

            return round(max(0.01, flux3_image_unit_usd(resolution) * n), 4)
        # Flat per-image estimates; bump for large aspect / higher resolution
        base = float(spec.cost_estimate_usd)
        asp = (aspect_ratio or spec.default_aspect or "").lower()
        if "match" in asp:
            pass  # source-sized edit — no bump
        elif "16:9" in asp or "9:16" in asp or "hd" in asp or "auto 4" in asp:
            base *= 1.15
        if "auto 4" in asp or "auto_4" in asp:
            base *= 1.35
        res = (resolution or spec.default_resolution or "").lower()
        if "gpt-image-2.5" in ep_still:
            q = res if res in ("auto", "low", "medium", "high", "xhigh", "max") else "high"
            base *= {
                "low": 0.03,
                "medium": 0.25,
                "high": 1.0,
                "auto": 1.0,
                "xhigh": 1.8,
                "max": 2.6,
            }.get(q, 1.0)
        elif "gpt-image-2" in ep_still:
            q = res if res in ("auto", "low", "medium", "high") else "high"
            if q == "low":
                base *= 0.4
            elif q == "medium":
                base *= 0.7
        elif "4k" in res and "4mp" not in res:
            base *= 2.4
        elif "2k" in res or "4mp" in res:
            base *= 1.55
        elif res in ("0.5k",):
            base *= 0.7
        # Nano Banana Pro is steeper at high res
        if "nano-banana-pro" in spec.endpoint and res in ("2k", "4k"):
            base *= 1.15
        # Nano Banana 3 bills image tokens by pixel area. 8K is well above 4K.
        if "nano-banana-3" in ep_still and "8k" in res:
            base *= 4.0
        return round(max(0.01, base * n), 3)

    # --- Video: total = per-second rate × duration_eff (clamped to enum / max) ---
    secs, _dur_tok = vision_duration_eff(spec, duration_token)
    default_secs = duration_seconds(spec.default_duration) or 8.0
    ep_early = (spec.endpoint or "").lower()
    if "ltx-2.3-quality/extend-video" in ep_early:
        from app.fal.models import ltx23_extend_cost_usd

        return round(
            max(0.01, ltx23_extend_cost_usd(secs, resolution or spec.default_resolution)),
            4,
        )
    if "ltx-2.3-quality/outpaint" in ep_early:
        from app.fal.models import ltx23_outpaint_cost_usd

        return round(
            max(
                0.01,
                ltx23_outpaint_cost_usd(
                    secs, resolution or spec.default_resolution
                ),
            ),
            4,
        )

    if draft and getattr(spec, "draft_endpoint", None):
        from app.flux3_draft import estimate_draft_cost_usd

        amt = estimate_draft_cost_usd(spec, duration_s=secs)
        if amt is not None:
            return float(amt)

    if is_seedance_26_spec(spec):
        return estimate_seedance_26_cost(
            duration_s=secs,
            resolution=resolution or spec.default_resolution or "720p",
            aspect_ratio=aspect_ratio or spec.default_aspect or "16:9",
            has_video_refs=bool(has_video_refs),
            input_video_duration_s=float(input_video_duration_s or 0.0),
            endpoint=spec.endpoint,
        )

    # Seedance 2.5 — token formula (prefer over flat $/s tables)
    if is_seedance_25_spec(spec):
        return estimate_seedance_25_cost(
            duration_s=secs,
            resolution=resolution or spec.default_resolution or "720p",
            aspect_ratio=aspect_ratio or spec.default_aspect or "16:9",
            has_video_refs=bool(has_video_refs),
            input_video_duration_s=float(input_video_duration_s or 0.0),
            endpoint=spec.endpoint,
        )

    by_res = getattr(spec, "cost_per_second_by_resolution", None) or {}
    rate: float | None = None
    if by_res and has_video_refs:
        ref_table = _KLING_VIDEO_REF_RATES.get((spec.endpoint or "").lower())
        if ref_table:
            by_res = ref_table
    if by_res:
        res_key = (resolution or spec.default_resolution or "720p").strip().lower()
        if not res_key or res_key in ("auto", "default"):
            res_key = (spec.default_resolution or "720p").strip().lower()
        rate = _price_from_table(by_res, res_key, spec.default_resolution, "720p")

    if rate is None and spec.cost_per_second is not None and float(spec.cost_per_second) > 0:
        rate = float(spec.cost_per_second)

    res_for_rate = (resolution or spec.default_resolution or "").strip().lower()
    if generate_audio is True:
        on_table = getattr(spec, "cost_per_second_audio_on_by_resolution", None) or {}
        on = _price_from_table(on_table, res_for_rate, spec.default_resolution)
        if on is not None and on > 0:
            rate = on
    elif generate_audio is False:
        off_table = getattr(spec, "cost_per_second_audio_off_by_resolution", None) or {}
        off = _price_from_table(off_table, res_for_rate, spec.default_resolution)
        if off is None and spec.cost_per_second_audio_off is not None:
            off = float(spec.cost_per_second_audio_off)
        if off is not None and off > 0:
            rate = off

    if rate is not None and rate > 0:
        # Full job total — never return the bare $/s figure
        billed = secs
        ref_billed = bool(has_video_refs) and (spec.endpoint or "").lower() in _KLING_VIDEO_REF_RATES
        if getattr(spec, "bill_input_like_output", False) or ref_billed:
            in_s = float(input_video_duration_s or 0.0)
            if in_s <= 0:
                in_s = secs
            billed = max(secs + max(in_s, secs), 2.0 * secs)
        base = float(rate) * billed
    else:
        # Flat estimate assumed for default_duration; scale linearly with selected length
        flat = float(spec.cost_estimate_usd or 0.0)
        base = flat * (secs / default_secs) if default_secs > 0 else flat

    # Resolution multipliers only when the model bills by res (not flat $/s Veo/H3/FLUX table)
    ep = (spec.endpoint or "").lower()
    is_flat_rate = (
        "veo3.1" in ep
        or "veo3" in ep
        or "minimax/h3" in ep
        or "hailuo-03" in ep
        or "flux-3" in ep
        or bool(by_res)
        or (spec.cost_per_second is not None and "2k" in (spec.default_resolution or "").lower())
    )
    if not is_flat_rate:
        res = (resolution or spec.default_resolution or "720p").lower()
        if "1080" in res or res == "1080p":
            base *= 1.35
        elif "4k" in res or "2160" in res:
            base *= 2.2
        elif "512" in res:
            base *= 0.75

    if "grok-imagine-video/v1.5/lite/image-to-video" in ep:
        base += 0.01

    in_rate = _extend_input_rate(spec, resolution)
    if in_rate and float(input_video_duration_s or 0.0) > 0:
        base += in_rate * float(input_video_duration_s)

    return round(max(0.05, base), 3)


def _extend_input_rate(spec: VisionModelSpec, resolution: str | None) -> float | None:
    """Dollars per second of the source clip, when fal bills the input."""
    table = getattr(spec, "input_cost_per_second_by_resolution", None) or {}
    found = _price_from_table(table, resolution, spec.default_resolution)
    if found is not None:
        return found
    flat = getattr(spec, "input_cost_per_second", None)
    if flat is not None and float(flat) > 0:
        return float(flat)
    return None


def format_vision_cost(
    spec: VisionModelSpec,
    *,
    duration_token: str | None = None,
    resolution: str | None = None,
    aspect_ratio: str | None = None,
    generate_audio: bool | None = None,
    num_images: int | None = None,
    has_video_refs: bool = False,
    input_video_duration_s: float = 0.0,
    draft: bool = False,
) -> str:
    """
    Human label for the **total** estimated job cost.

    Video: ``Est. cost: $X.XX · {duration}s ({model})``
    Still: ``Est. cost: $X.XX · N image(s) ({model})`` — per-image × count
    Seedance 2.5 with video refs notes the ×0.6 video-ref flag.
    """
    from app.pricing import format_job_cost

    amt = estimate_vision_cost(
        spec,
        duration_token=duration_token,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        generate_audio=generate_audio,
        num_images=num_images,
        has_video_refs=has_video_refs,
        input_video_duration_s=input_video_duration_s,
        draft=draft,
    )
    if is_still_mode(spec.mode):
        n = clamp_vision_num_images(spec, num_images)
        unit = "1 image" if n == 1 else f"{n} images"
        api_max = max(1, int(getattr(spec, "max_num_images", 1) or 1))
        if n > api_max:
            unit = f"{unit} · {n} sequential runs"
        return format_job_cost(amt, unit=unit, model=spec.label)
    secs, _dur_tok = vision_duration_eff(spec, duration_token)
    dur_txt = f"{secs:.0f}" if abs(secs - round(secs)) < 1e-6 else f"{secs:.1f}"
    unit = f"{dur_txt}s"
    if draft and getattr(spec, "draft_endpoint", None):
        unit = f"{dur_txt}s draft"
    if is_seedance_25_spec(spec) and has_video_refs:
        unit = f"{dur_txt}s · video-ref ×0.6"
    in_rate = _extend_input_rate(spec, resolution)
    if in_rate:
        src = float(input_video_duration_s or 0.0)
        if src > 0:
            src_txt = f"{src:.0f}" if abs(src - round(src)) < 1e-6 else f"{src:.1f}"
            unit = f"{dur_txt}s new + {src_txt}s source"
        else:
            shown = f"{in_rate:.4f}".rstrip("0").rstrip(".")
            unit = f"{dur_txt}s · source ${shown}/s"
    return format_job_cost(amt, unit=unit, model=spec.label)


def build_vision_arguments(
    spec: VisionModelSpec,
    *,
    prompt: str,
    image_url: str | None = None,
    first_frame_url: str | None = None,
    last_frame_url: str | None = None,
    ref_urls: list[str] | None = None,
    ref_video_urls: list[str] | None = None,
    ref_audio_urls: list[str] | None = None,
    source_video_url: str | None = None,
    middle_image_url: str | None = None,
    middle_frame_time: Any = None,
    duration: str | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    negative_prompt: str | None = None,
    generate_audio: bool | None = None,
    num_images: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Map UI fields → fal payload for the selected Vision model."""
    args: dict[str, Any] = dict(spec.extra_defaults)
    text = (prompt or "").strip()
    ep_early = spec.endpoint.lower()
    prompt_optional = any(
        token in ep_early
        for token in (
            "/relight",
            "/reframe",
            "/upscale",
            "/hdr",
            "/alpha-gen",
            "/compositing",
            "remove-background",
            "/upsample",
        )
    )
    # Upscale / relight / reframe / HDR do not require a prompt on fal.
    if (
        not text
        and not prompt_optional
        and "sync-lipsync" not in ep_early
        and "descript/lipsync" not in ep_early
        and not getattr(spec, "supports_multi_prompt", False)
    ):
        raise ValueError(
            "Enter a prompt."
            if is_still_mode(spec.mode)
            else "Enter a motion / shot prompt."
        )
    if text:
        args["prompt"] = text
    if seed is not None:
        try:
            args["seed"] = int(seed)
        except (TypeError, ValueError):
            pass
    if "sync-lipsync" in spec.endpoint.lower() or "descript/lipsync" in spec.endpoint.lower():
        args.pop("prompt", None)

    # --- Text → Image (no media uploads) ---
    if spec.mode == "text_to_image":
        ep = spec.endpoint.lower()
        size = map_t2i_image_size(aspect_ratio or spec.default_aspect)
        if not size:
            size = map_t2i_image_size(spec.default_aspect) or "landscape_16_9"
        colon_ar = map_t2i_aspect_colon(aspect_ratio or spec.default_aspect)
        res = (resolution or spec.default_resolution or "").strip()
        # Batch size for this API call (caller may loop for sequential variants)
        n = clamp_vision_num_images(spec, num_images)
        api_max = max(1, int(spec.max_num_images or 1))
        args["num_images"] = min(n, api_max)

        if "grok-imagine-image" in ep:
            args["aspect_ratio"] = colon_ar
            picked = None
            for a in spec.resolution_choices or ():
                if str(a).lower() == res.lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or (spec.default_resolution or "1k")
            args.setdefault("quality", "medium")
        elif "nano-banana" in ep:
            # Nano Banana / 2 / Pro: exact colon enum only (never "9:16 portrait")
            args["aspect_ratio"] = (
                clamp_nano_aspect(aspect_ratio or colon_ar)
                or spec.default_aspect
                or "16:9"
            )
            if spec.resolution_choices:
                # Map loose UI value to API enum (0.5K, 1K, 2K, 4K)
                picked = None
                for a in spec.resolution_choices:
                    if str(a).lower() == res.lower():
                        picked = str(a)
                        break
                args["resolution"] = picked or (spec.default_resolution or "1K")
            if "svg-layering" in ep:
                args.pop("num_images", None)
                stills = [u for u in (ref_urls or []) if str(u).strip()][:14]
                if stills:
                    args["image_urls"] = stills
                level = str(args.get("thinking_level") or "medium").strip().lower()
                if level not in ("minimal", "medium", "high"):
                    args["thinking_level"] = "medium"
        elif "seedream" in ep or "bytedance" in ep:
            # Seedream T2I: image_size preset or auto_2K / auto_4K
            args["image_size"] = size
        elif "qwen-image-3.5" in ep or "qwen-image-3" in ep:
            args["image_size"] = qwen_t2i_image_size(size, res)
        elif "recraft/v4" in ep:
            args["image_size"] = size
        elif "recraft" in ep:
            args["aspect_ratio"] = colon_ar
        elif "flux-pro/v1.1-ultra" in ep or "flux-pro/v1.1" in ep:
            args["aspect_ratio"] = colon_ar
        elif "fibo-gen-1.5" in ep or "fibo/generate" in ep or "fibo-2/generate" in ep:
            ar = colon_ar if colon_ar and colon_ar not in ("auto",) else "1:1"
            if ar not in (spec.aspect_choices or ()):
                ar = spec.default_aspect or "1:1"
            args["aspect_ratio"] = ar
            picked = None
            for a in spec.resolution_choices or ():
                if str(a).lower() == res.lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or (spec.default_resolution or "1MP")
            args.pop("num_images", None)
            args.pop("image_size", None)
        elif "muse-image-2" in ep:
            allowed = {str(a).lower(): str(a) for a in (spec.aspect_choices or ())}
            raw_size = (aspect_ratio or spec.default_aspect or "landscape_16_9").strip()
            mapped = map_t2i_image_size(raw_size) or raw_size
            args["image_size"] = (
                allowed.get(str(mapped).lower())
                or allowed.get(raw_size.lower())
                or spec.default_aspect
                or "landscape_16_9"
            )
            args.pop("aspect_ratio", None)
        elif "muse-image" in ep:
            raw_ar = (aspect_ratio or spec.default_aspect or "16:9").strip()
            allowed = {str(a).lower(): str(a) for a in (spec.aspect_choices or ())}
            picked_ar = allowed.get(raw_ar.lower())
            if not picked_ar:
                bare = raw_ar.replace(" ", "")
                if "9:21" in bare:
                    picked_ar = allowed.get("9:21")
                else:
                    picked_ar = allowed.get(colon_ar.lower())
            args["aspect_ratio"] = picked_ar or spec.default_aspect or "16:9"
            args.pop("image_size", None)
        elif "gpt-image-2" in ep:
            allowed = {str(a).lower(): str(a) for a in (spec.aspect_choices or GPT_IMAGE_SIZES)}
            raw_size = (aspect_ratio or spec.default_aspect or "landscape_16_9").strip()
            picked_size = allowed.get(raw_size.lower()) or allowed.get(
                str(size).lower()
            )
            args["image_size"] = picked_size or spec.default_aspect or "landscape_16_9"
            q_allowed = {str(a).lower(): str(a) for a in (spec.resolution_choices or GPT_IMAGE_QUALITY)}
            q_raw = (res or spec.default_resolution or "high").strip().lower()
            args["quality"] = q_allowed.get(q_raw) or spec.default_resolution or "high"
        elif "blackforestlabs/flux-3" in ep and "text-to-image" in ep:
            allowed_ar = {str(a).lower(): str(a) for a in (spec.aspect_choices or ())}
            raw_ar = (aspect_ratio or spec.default_aspect or "auto").strip()
            args["aspect_ratio"] = allowed_ar.get(raw_ar.lower(), spec.default_aspect or "auto")
            allowed_res = {str(a).lower(): str(a) for a in (spec.resolution_choices or ())}
            args["resolution"] = allowed_res.get(
                res.lower(), spec.default_resolution or "1k"
            )
            args.pop("num_images", None)
            args.pop("image_size", None)
        elif "flux-2" in ep:
            args["image_size"] = flux_t2i_image_size(aspect_ratio or size, res)
        elif "iris360" in ep:
            # Fixed 3200×1600 panorama. Schema has prompt, not image_size.
            args.pop("num_images", None)
            args.pop("image_size", None)
            args.pop("aspect_ratio", None)
            args.pop("resolution", None)
            args.setdefault("output_format", "png")
        else:
            # Flux 2 family: image_size enum
            args["image_size"] = size

        neg = (negative_prompt or "").strip()
        if neg and spec.supports_negative:
            args["negative_prompt"] = neg
        for k in list(args.keys()):
            if args[k] is None or args[k] == "":
                args.pop(k, None)
        return args

    # --- Image → Image is built via fal build_edit_arguments in vision_service ---
    if spec.mode == "image_to_image":
        raise ValueError(
            "Image→Image uses build_edit_arguments in vision_service (not this path)."
        )

    ep = spec.endpoint.lower()
    is_h3 = "minimax/h3" in ep or "hailuo-03" in ep
    is_flux3 = "flux-3" in ep or "blackforestlabs/flux-3" in ep

    dur = (duration or spec.default_duration or "").strip()
    if dur and spec.duration_param and spec.duration_choices:
        # Normalize: some models want "8s", others "8" / "5" / "auto"
        if "veo" in ep or "luma" in ep:
            if not dur.endswith("s") and dur.isdigit():
                dur = f"{dur}s"
        elif (
            "kling" in ep
            or "seedance" in ep
            or "hailuo" in ep
            or is_h3
            or is_flux3
            or "grok-imagine-video" in ep
            or "ltx-2.5" in ep
            or "lightricks/ltx" in ep
            or "wan-3.0" in ep
            or getattr(spec, "duration_as_int", False)
        ):
            dur = dur.replace("s", "").strip()
        if str(dur).lower() == "auto" and any(
            str(c).lower() == "auto" for c in (spec.duration_choices or ())
        ):
            args[spec.duration_param] = "auto"
        else:
            if spec.duration_choices and dur not in spec.duration_choices:
                # try closest allowed (skip auto)
                dur = spec.default_duration
            if str(dur).lower() == "auto":
                args[spec.duration_param] = "auto"
            elif "/loop" in ep and "h3-max" in ep:
                try:
                    args[spec.duration_param] = float(str(dur).replace("s", ""))
                except (TypeError, ValueError):
                    args[spec.duration_param] = 8.5
            elif getattr(spec, "duration_as_int", False) or is_h3 or is_flux3:
                try:
                    args[spec.duration_param] = int(str(dur).replace("s", ""))
                except (TypeError, ValueError):
                    args[spec.duration_param] = dur
            elif "veo" in ep or "luma" in ep:
                # Veo / Luma Ray enums are "5s" / "10s"
                args[spec.duration_param] = dur
            else:
                # Seedance (and similar): string enum "15" / "auto", not int
                args[spec.duration_param] = str(dur).replace("s", "").strip()

    aspect = (aspect_ratio or spec.default_aspect or "").strip()
    is_grok_v = "grok-imagine-video" in ep

    if is_h3:
        res = resolution or spec.default_resolution or "2K"
        # API expects "2K" on H3; H3 Max uses 480P / 768P
        choices = tuple(spec.resolution_choices or ())
        amap = {str(a).lower(): str(a) for a in choices}
        if str(res).lower() == "2k" and (not amap or "2k" in amap):
            res = amap.get("2k", "2K")
        elif amap:
            res = amap.get(str(res).lower(), amap.get(str(spec.default_resolution or "").lower(), res))
        args["resolution"] = res
        # I2V: aspect follows start image (no aspect_ratio param)
        # T2V / omni: send aspect including "adaptive"
        if "image-to-video" not in ep:
            if aspect and aspect not in ("", "—"):
                args["aspect_ratio"] = aspect
    elif is_flux3:
        res = resolution or spec.default_resolution or "720p"
        if res and spec.resolution_choices:
            # Prefer exact allowed casing
            picked = None
            for a in spec.resolution_choices:
                if str(a).lower() == str(res).lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or str(res)
        # FLUX 3 I2V + central omit list (aspect_omit.py)
        from app.aspect_omit import (
            endpoint_omits_aspect_ratio,
            is_aspect_omit_ui_sentinel,
        )

        omit_ar = (
            bool(getattr(spec, "omit_aspect_ratio", False))
            or endpoint_omits_aspect_ratio(ep)
            or (
                "image-to-video" in ep
                and "first-last" not in ep
                and "flux-3.1" not in ep
            )
        )
        if omit_ar:
            args.pop("aspect_ratio", None)
        elif aspect and not is_aspect_omit_ui_sentinel(aspect):
            al = aspect.strip().lower()
            if al not in ("", "—", "none"):
                args["aspect_ratio"] = aspect
    elif is_grok_v:
        res = resolution or spec.default_resolution
        if res and spec.resolution_choices:
            args["resolution"] = res
        # I2V: no aspect_ratio; T2V / R2V: send aspect
        if "image-to-video" not in ep and aspect and aspect not in ("", "auto", "—"):
            args["aspect_ratio"] = aspect
    elif "hailuo" in ep:
        res = resolution or spec.default_resolution
        if res:
            args["resolution"] = res
    elif "seedance" in ep:
        from app.aspect_omit import is_aspect_omit_ui_sentinel

        # R2V accepts aspect including "auto"; I2V same enum family
        if aspect and not is_aspect_omit_ui_sentinel(aspect):
            args["aspect_ratio"] = aspect
        elif "reference-to-video" in ep:
            args["aspect_ratio"] = "auto"
        res = resolution or spec.default_resolution or "720p"
        res_l = str(res).strip().lower()
        # 2.0 / 2.5 reference routes are 480p/720p. 2.6 accepts 1080p and 4k.
        if (
            "reference-to-video" in ep
            and "seedance-2.6" not in ep
            and res_l in ("1080p", "4k", "2k")
        ):
            res = "720p"
        if res and spec.resolution_choices:
            picked = None
            for a in spec.resolution_choices:
                if str(a).lower() == str(res).lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or str(res)
        else:
            args["resolution"] = str(res)
    elif "kling-video" in ep or (
        "kling/v4" in ep and "image-to-video" in ep and "reference" not in ep
    ):
        # Older Kling I2V has no resolution field. Kling 4.0 I2V does, and
        # neither accepts aspect_ratio (the still sets the frame).
        if "kling/v4" in ep:
            res = resolution or spec.default_resolution or "1080p"
            if res and spec.resolution_choices:
                picked = None
                for a in spec.resolution_choices:
                    if str(a).lower() == str(res).lower():
                        picked = str(a)
                        break
                args["resolution"] = picked or str(res)
        else:
            args.pop("resolution", None)
        args.pop("aspect_ratio", None)
    elif "happy-wan" in ep:
        res = resolution or spec.default_resolution or "1080p"
        if res and spec.resolution_choices:
            picked = None
            for a in spec.resolution_choices:
                if str(a).lower() == str(res).lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or str(res)
        picked_res = str(args.get("resolution") or "").strip().lower()
        if picked_res == "4k hdr":
            if "/us/" in ep:
                args["resolution"] = "1080p"
                args.pop("hdr", None)
            else:
                args["resolution"] = "4k"
                args["hdr"] = True
        else:
            args.pop("hdr", None)
        if getattr(spec, "omit_aspect_ratio", False):
            args.pop("aspect_ratio", None)
        elif aspect and aspect not in ("", "—"):
            args["aspect_ratio"] = "adaptive" if aspect.strip().lower() == "auto" else aspect
    else:
        # Veo / Luma / Gemini / reference
        if aspect and aspect not in ("", "—"):
            args["aspect_ratio"] = aspect
        res = resolution or spec.default_resolution
        if res and spec.resolution_choices:
            picked = None
            for a in spec.resolution_choices:
                if str(a).lower() == str(res).lower():
                    picked = str(a)
                    break
            args["resolution"] = picked or str(res)

    if generate_audio is not None and spec.supports_audio:
        args["generate_audio"] = bool(generate_audio)
    elif is_flux3 and "generate_audio" not in args and spec.supports_audio:
        # Prefer explicit UI value; fall back to extra_defaults already merged
        pass

    neg = (negative_prompt or "").strip()
    if neg and spec.supports_negative:
        args["negative_prompt"] = neg

    if spec.mode == "image_to_video":
        if not image_url:
            raise ValueError("Image→Video needs a start still.")
        args[spec.image_field] = image_url
        # Optional last frame for Hailuo / H3 I2V
        if last_frame_url and (
            "hailuo" in ep or is_h3 or getattr(spec, "supports_end_frame", False)
        ):
            args["end_image_url"] = last_frame_url

    elif spec.mode == "reference_to_video":
        # R2V: multi-ref / omni / single identity — freer framing (not start-frame lock)
        imgs = [u for u in (ref_urls or []) if u]
        if image_url and image_url not in imgs:
            imgs = [image_url] + imgs
        vids = [u for u in (ref_video_urls or []) if u]
        auds = [u for u in (ref_audio_urls or []) if u]
        if not imgs and not vids:
            raise ValueError(
                "R2V needs Character 1 / identity refs (or a motion clip)."
            )
        if "gemini-omni-flash" in ep:
            cap_i = max(1, int(spec.max_refs or 8))
            cap_v = max(0, int(getattr(spec, "max_ref_videos", 0) or 0)) or 3
            if imgs:
                args["image_urls"] = imgs[:cap_i]
            if vids:
                args["reference_video_urls"] = vids[:cap_v]
        elif getattr(spec, "omni_reference", False) or (
            is_h3 and "reference-to-video" in ep
        ):
            cap_i = max(1, int(spec.max_refs or 9))
            cap_v = max(0, int(getattr(spec, "max_ref_videos", 0) or 0)) or 3
            cap_a = max(0, int(getattr(spec, "max_ref_audios", 0) or 0)) or 3
            total_cap = int(getattr(spec, "max_total_refs", 0) or 0) or 12
            imgs, vids, auds = imgs[:cap_i], vids[:cap_v], auds[:cap_a]
            while len(imgs) + len(vids) + len(auds) > total_cap:
                if auds:
                    auds.pop()
                elif imgs and len(imgs) > 1:
                    imgs.pop()
                elif vids:
                    vids.pop()
                else:
                    break
            if imgs:
                args["reference_image_urls"] = imgs
            if vids:
                args["reference_video_urls"] = vids
            if auds:
                args["reference_audio_urls"] = auds
            if last_frame_url and "minimax/h3-max/reference-to-video" in ep:
                args["end_image_url"] = last_frame_url
        elif "pixverse/v7" in ep and "reference" in ep:
            def _named(urls: list[str], prefix: str, url_key: str, cap: int) -> list[dict[str, str]]:
                named: list[dict[str, str]] = []
                for index, url in enumerate(urls[:cap], start=1):
                    named.append({url_key: url, "ref_name": f"{prefix}{index}"})
                return named

            if imgs:
                args["image_references"] = _named(imgs, "Image", "image_url", 30)
            if vids:
                args["video_references"] = _named(vids, "Video", "video_url", 5)
            if auds:
                args["audio_references"] = _named(auds, "Audio", "audio_url", 5)
        elif "muse-video-2" in ep and "reference-to-video" in ep:
            if imgs:
                args["reference_image_urls"] = imgs[: max(1, int(spec.max_refs or 20))]
            if auds:
                args["reference_audio_urls"] = auds[: max(1, int(spec.max_ref_audios or 5))]
        elif "image_urls" in (spec.image_field or "") or "seedance" in ep:
            # Seedance 2.0/2.5 R2V: image_urls + optional video_urls / audio_urls
            cap_i = max(1, int(spec.max_refs or 9))
            cap_v = max(0, int(getattr(spec, "max_ref_videos", 0) or 0))
            cap_a = max(0, int(getattr(spec, "max_ref_audios", 0) or 0))
            total_cap = int(getattr(spec, "max_total_refs", 0) or 0) or 0
            if not cap_v and "seedance" in ep:
                cap_v = 3 if "2.5" not in ep else 10
            if not cap_a and "seedance" in ep:
                cap_a = 3 if "2.5" not in ep else 10
            if not total_cap and "seedance-2.5" in ep:
                total_cap = 50
            use_imgs = imgs[:cap_i]
            use_vids = vids[:cap_v] if cap_v else []
            use_auds = auds[:cap_a] if cap_a else []
            if total_cap > 0:
                while len(use_imgs) + len(use_vids) + len(use_auds) > total_cap:
                    if use_auds:
                        use_auds.pop()
                    elif use_imgs and len(use_imgs) > 1:
                        use_imgs.pop()
                    elif use_vids:
                        use_vids.pop()
                    else:
                        break
            if use_imgs:
                args["image_urls"] = use_imgs
            if use_vids:
                args["video_urls"] = use_vids
            if use_auds:
                args["audio_urls"] = use_auds
        elif "reference_image" in (spec.image_field or ""):
            field = spec.image_field or "reference_image_urls"
            args[field] = imgs[: max(1, int(spec.max_refs or 7))]
        else:
            # Single-image R2V (e.g. FLUX 3 identity) — first ref as image_url
            field = (spec.image_field or "image_url").strip() or "image_url"
            args[field] = imgs[0]
        # Soft-inject citation if missing
        if (imgs or vids) and (
            getattr(spec, "omni_reference", False)
            or int(spec.max_refs or 0) > 1
            or (spec.prompt_citation_style or "") == "image_ref"
        ):
            low = text.lower()
            style = (spec.prompt_citation_style or "plain").lower()
            if style == "angle" and "<image_0>" not in low and "<image0>" not in low:
                tags = ", ".join(f"<IMAGE_{i}>" for i in range(min(len(imgs), 7)))
                args["prompt"] = (
                    text.rstrip(".")
                    + f". Use {tags} as visual reference(s) for subject and style."
                )
            elif style == "image_ref" and "<image_ref_0>" not in low and "<video_ref_0>" not in low:
                tags: list[str] = []
                n_img = len(args.get("image_urls") or imgs or [])
                n_vid = len(args.get("reference_video_urls") or vids or [])
                tags.extend(f"<IMAGE_REF_{i}>" for i in range(min(n_img, 8)))
                tags.extend(f"<VIDEO_REF_{i}>" for i in range(min(n_vid, 3)))
                if tags:
                    args["prompt"] = (
                        text.rstrip(".")
                        + f". Use {', '.join(tags)} as reference(s)."
                    )
            elif style == "at" and "@image1" not in low:
                tags = " ".join(f"@Image{i + 1}" for i in range(min(len(imgs), 8)))
                if tags:
                    args["prompt"] = text.rstrip(".") + f" {tags}"
            elif style == "plain" and "image 1" not in low:
                args["prompt"] = (
                    text.rstrip(".")
                    + ". Use Image 1 (and Image 2…) as character identity reference(s)."
                )

    elif spec.mode == "bridge":
        if not first_frame_url or not last_frame_url:
            raise ValueError("Bridge needs both a start frame and an end frame.")
        args[spec.first_frame_field] = first_frame_url
        args[spec.last_frame_field] = last_frame_url

    elif spec.mode in ("extend", "video_to_video"):
        vid = (source_video_url or "").strip()
        if not vid and ref_video_urls:
            vid = str(ref_video_urls[0] or "").strip()
        if not vid:
            raise ValueError(
                "V2V needs a source video clip."
                if spec.mode == "video_to_video"
                else "Extend needs a source video clip."
            )
        vfield = (getattr(spec, "video_field", None) or "video_url").strip() or "video_url"
        args[vfield] = vid
        if "minimax/h3-max/recast" in ep:
            refs = [u for u in (ref_urls or []) if u]
            if image_url and image_url not in refs:
                refs = [image_url] + refs
            refs = refs[:4]
            if not refs:
                raise ValueError(
                    "H3 Max Recast needs 1–4 reference photos (people, left to right)."
                )
            args["reference_image_urls"] = refs
            args.pop("duration", None)
            args.pop("aspect_ratio", None)
        elif "minimax/h3-max/relight" in ep:
            refs = [u for u in (ref_urls or []) if u]
            if image_url and image_url not in refs:
                refs = [image_url] + refs
            if not refs:
                raise ValueError("H3 Max Relight needs a reference still for the light.")
            args["reference_image_url"] = refs[0]
            args.pop("duration", None)
            if not text:
                args.pop("prompt", None)
        elif "ltx-2.3-quality/outpaint" in ep:
            from app.fal.models import _ltx_outpaint_frames

            args.pop("duration", None)
            args.pop("resolution", None)
            res_raw = (resolution or spec.default_resolution or "720p").strip()
            picked_res = None
            for choice in spec.resolution_choices or ():
                if str(choice).lower() == res_raw.lower():
                    picked_res = str(choice)
                    break
            args["output_resolution"] = picked_res or spec.default_resolution or "720p"
            args["num_frames"] = _ltx_outpaint_frames(duration or spec.default_duration)
            args.setdefault("source_scale", spec.extra_defaults.get("source_scale", 1))
            args.setdefault("video_strength", spec.extra_defaults.get("video_strength", 1))
            if "generate_audio" not in args:
                args["generate_audio"] = True
        elif "extend-video" in ep and "minimax/h3" in ep:
            auds = [u for u in (ref_audio_urls or []) if u][:3]
            if auds:
                args["reference_audio_urls"] = auds
        elif "ltx-2.3-quality/extend-video" in ep:
            from app.fal.models import ltx23_extend_num_frames

            args.pop("duration", None)
            args.pop("aspect_ratio", None)
            args["num_frames"] = ltx23_extend_num_frames(
                duration_seconds(duration or spec.default_duration)
            )
            args["resolution"] = "auto"
        if "muse-video-2/video-to-video" in ep:
            src = args.get("video_urls")
            clips: list[str] = []
            if isinstance(src, str) and src.strip():
                clips.append(src.strip())
            elif isinstance(src, list):
                clips.extend(str(u) for u in src if u)
            for extra in ref_video_urls or []:
                if extra and extra not in clips:
                    clips.append(str(extra))
            if not clips:
                raise ValueError("Muse Video 2 edit needs a source video clip.")
            args["video_urls"] = clips[:5]
            stills = [u for u in (ref_urls or []) if u]
            if image_url and image_url not in stills:
                stills = [image_url] + stills
            if stills:
                args["reference_image_urls"] = stills[:20]
            auds = [u for u in (ref_audio_urls or []) if u][:5]
            if auds:
                args["reference_audio_urls"] = auds
        elif "happy-wan" in ep and "edit-video" in ep:
            args.pop("duration", None)
            args.pop("aspect_ratio", None)
            stills = [u for u in (ref_urls or []) if u]
            if image_url and image_url not in stills:
                stills = [image_url] + stills
            if stills:
                args["reference_image_urls"] = stills[:50]
            extra_vids = [
                u
                for u in (ref_video_urls or [])
                if u and u != vid
            ]
            if extra_vids:
                args["reference_video_urls"] = extra_vids[:10]
            auds = [u for u in (ref_audio_urls or []) if u][:10]
            if auds:
                args["reference_audio_urls"] = auds
        elif "layout-to-render" in ep:
            stills = [u for u in (ref_urls or []) if u]
            if image_url and image_url not in stills:
                stills = [image_url] + stills
            if not stills:
                raise ValueError("LTX Layout to Render needs a look reference still.")
            args["reference_image_url"] = stills[0]
            args.pop("duration", None)
            args.pop("resolution", None)
            args.pop("generate_audio", None)
        if "sync-lipsync" in ep or "descript/lipsync" in ep:
            auds = [u for u in (ref_audio_urls or []) if u]
            if not auds:
                need = (
                    "Descript Lip Sync needs a speech clip."
                    if "descript/lipsync" in ep
                    else "sync-3 lipsync needs a dialogue audio clip."
                )
                raise ValueError(need)
            args["audio_url"] = auds[0]
            args.pop("prompt", None)
            if "descript/lipsync" in ep:
                mode = str(args.get("sync_mode") or "silence").strip().lower()
                if mode not in ("cut_off", "loop", "bounce", "silence", "remap"):
                    mode = "silence"
                args["sync_mode"] = mode

    elif spec.mode == "text_to_video":
        if getattr(spec, "omni_reference", False) or (
            is_h3 and "reference-to-video" in ep
        ):
            # Legacy path if omni still tagged text_to_video
            imgs = [u for u in (ref_urls or []) if u]
            vids = [u for u in (ref_video_urls or []) if u]
            auds = [u for u in (ref_audio_urls or []) if u]
            if not imgs and not vids:
                raise ValueError(
                    "Omni reference needs at least one still or motion clip "
                    "(audio cannot be the only reference)."
                )
            if auds and not imgs and not vids:
                raise ValueError(
                    "Reference audio must accompany an image or video reference."
                )
            cap_i = max(1, int(spec.max_refs or 9))
            cap_v = max(0, int(getattr(spec, "max_ref_videos", 0) or 0)) or 3
            cap_a = max(0, int(getattr(spec, "max_ref_audios", 0) or 0)) or 3
            total_cap = int(getattr(spec, "max_total_refs", 0) or 0) or 12
            imgs = imgs[:cap_i]
            vids = vids[:cap_v]
            auds = auds[:cap_a]
            while len(imgs) + len(vids) + len(auds) > total_cap:
                if auds:
                    auds.pop()
                elif imgs and len(imgs) > 1:
                    imgs.pop()
                elif vids:
                    vids.pop()
                else:
                    break
            if imgs:
                args["reference_image_urls"] = imgs
            if vids:
                args["reference_video_urls"] = vids
            if auds:
                args["reference_audio_urls"] = auds
            # Soft-inject citation language if missing
            style = (getattr(spec, "prompt_citation_style", None) or "plain").lower()
            low = text.lower()
            if style == "plain" and "image 1" not in low and "video 1" not in low:
                cite_bits: list[str] = []
                if imgs:
                    cite_bits.append("Image 1 as subject/style lock")
                if vids:
                    cite_bits.append("Video 1 as camera path / motion only")
                if auds:
                    cite_bits.append("Audio 1 as timed bed")
                if cite_bits:
                    args["prompt"] = (
                        text.rstrip(".") + ". Use " + "; ".join(cite_bits) + "."
                    )
        elif spec.max_refs > 0:
            urls = [u for u in (ref_urls or []) if u]
            if not urls:
                raise ValueError(
                    "Reference pack model needs at least one reference still."
                )
            field = (spec.image_field or "image_urls").strip() or "image_urls"
            # Grok Imagine 1.5 R2V uses reference_image_urls + <IMAGE_n> tags
            if "reference-to-video" in ep and "image_url" not in field:
                field = "reference_image_urls"
            args[field] = urls[: max(1, spec.max_refs)]
            style = (getattr(spec, "prompt_citation_style", None) or "").lower()
            low = text.lower()
            if style == "angle" and "<image_0>" not in low:
                n = min(len(args[field]), 7)
                tags = ", ".join(f"<IMAGE_{i}>" for i in range(n))
                args["prompt"] = (
                    text.rstrip(".")
                    + f". Use {tags} as visual reference(s) for subject and style."
                )
        elif ref_urls and "reference-to-video" in spec.endpoint:
            if "grok-imagine-video" in ep:
                args["reference_image_urls"] = list(ref_urls)[:7]
            else:
                args["image_urls"] = list(ref_urls)[:8]

    # Clean empty optionals
    for k in list(args.keys()):
        if args[k] is None or args[k] == "":
            args.pop(k, None)

    # Single durable aspect policy (omit list + send enums) — last word before return
    from app.aspect_omit import apply_aspect_policy

    req = aspect_ratio
    if req is None and "aspect_ratio" in args:
        req = args.get("aspect_ratio")
    args = apply_aspect_policy(
        args,
        endpoint=spec.endpoint,
        mode=getattr(spec, "mode", None),
        requested=req,
    )
    # Seedance R2V: strict allowlist (no negative_prompt), duration str, res 480p/720p
    from app.aspect_omit import sanitize_seedance_r2v_arguments

    if getattr(spec, "omit_aspect_ratio", False):
        args.pop("aspect_ratio", None)
    if "pixverse" in ep:
        if "generate_audio" in args:
            args["generate_audio_switch"] = bool(args.pop("generate_audio"))
        if "extend" in ep or "image-to-video" in ep:
            args.pop("aspect_ratio", None)
    if "happy-wan" in ep:
        if "generate_audio" in args:
            args["audio"] = bool(args.pop("generate_audio"))
        elif spec.supports_audio and "audio" not in args:
            args["audio"] = True
        if str(args.get("duration") or "").lower() in ("", "auto", "none"):
            args.pop("duration", None)
        if str(args.get("aspect_ratio") or "").lower() == "auto":
            args["aspect_ratio"] = "adaptive"
    if "mischief" in ep:
        args.pop("negative_prompt", None)
        args.pop("generate_audio", None)
        if "mischief-2" in ep:
            args.pop("resolution", None)
            if spec.supports_audio:
                args["audio"] = bool(
                    generate_audio if generate_audio is not None else args.get("audio", True)
                )
        else:
            args.pop("aspect_ratio", None)
            args.pop("audio", None)
            args.pop("end_image_url", None)
        if "duration" in args:
            try:
                args["duration"] = int(args["duration"])
            except (TypeError, ValueError):
                args["duration"] = 5
    if "h3-max" in ep and ep.rstrip("/").endswith("/loop"):
        args.pop("generate_audio", None)
        args.pop("negative_prompt", None)
        args.pop("end_image_url", None)
        if "image-to-video" in ep:
            args.pop("aspect_ratio", None)
        if "duration" in args:
            try:
                args["duration"] = float(args["duration"])
            except (TypeError, ValueError):
                args["duration"] = 8.5
    if not str(args.get("prompt") or "").strip():
        args.pop("prompt", None)
    args = sanitize_seedance_r2v_arguments(args, endpoint=spec.endpoint)
    from app.fal.models import apply_h3_max_middle_frame, apply_wan30_payload

    args = apply_wan30_payload(args, endpoint=spec.endpoint)
    apply_h3_max_middle_frame(
        args,
        endpoint=spec.endpoint,
        start_image_url=image_url,
        end_image_url=last_frame_url or args.get("end_image_url"),
        middle_image_url=middle_image_url,
        middle_frame_time=middle_frame_time,
    )
    return args


_EXTEND_ORDER = (
    "grok imagine extend",
    "veo 3.1 extend",
    "veo 3.1 fast extend",
    "gemini omni 1.2 extend",
    "muse video 2 extend",
    "h3 max extend",
    "h3 max turbo extend",
    "happy wan prime extend",
    "happy wan us prime extend",
    "flux 3 extend",
    "pixverse v6 extend",
    "ltx 2.3 extend",
)


def _install_phase2_catalog() -> None:
    from app.catalog_additions import install_vision_models

    install_vision_models(
        T2I_MODELS,
        I2I_MODELS,
        R2I_MODELS,
        T2V_MODELS,
        I2V_MODELS,
        R2V_MODELS,
        V2V_MODELS,
        BRIDGE_MODELS,
        EXTEND_MODELS,
    )
    ordered = {key: EXTEND_MODELS[key] for key in _EXTEND_ORDER if key in EXTEND_MODELS}
    for key, spec in list(EXTEND_MODELS.items()):
        ordered.setdefault(key, spec)
    EXTEND_MODELS.clear()
    EXTEND_MODELS.update(ordered)


_install_phase2_catalog()
