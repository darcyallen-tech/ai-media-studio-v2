"""
Supporting tools on fal.ai — upscale, cleanup, sky, dehaze, relight,
restore, blown-out repair, re-aspect.

Each entry is self-contained: endpoint, args builder, cost estimate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolSpec:
    key: str
    label: str
    category: str  # upscale | cleanup | sky | dehaze | relight | restore | blownout | reaspect | inpaint
    endpoint: str
    cost_estimate_usd: float
    notes: str = ""
    # upscale_factor, etc.
    extra_defaults: dict[str, Any] = field(default_factory=dict)
    # Inpaint / batch capabilities (UI + builders; not raw fal extras)
    max_num_images: int = 1  # 1 = no batch control; >1 shows # Images
    supports_ref: bool = False  # optional reference still
    requires_ref: bool = False  # ref required (e.g. Kontext inpaint)
    # How to pass ref: "reference_image_url" | "fill_image" (flux-lora-fill object)
    ref_mode: str = "reference_image_url"
    # V2V tools: when set, cost UI uses rate × duration (not "1 image")
    cost_per_second: float | None = None
    hidden: bool = False


# --- Upscalers (image) ---
UPSCALERS: dict[str, ToolSpec] = {
    "topaz": ToolSpec(
        key="topaz",
        label="Topaz Upscale",
        category="upscale",
        endpoint="topaz/upscale/image/precision",
        cost_estimate_usd=0.08,
        notes=(
            "Topaz precision image enhance (Standard V2). "
            "fal-ai/topaz/upscale/image sunsets 16 Jan 2027. "
            "Est. $0.08 per started 24MP of output."
        ),
        extra_defaults={"model": "Standard V2", "upscale_factor": 2, "output_format": "png"},
    ),
    "seedvr": ToolSpec(
        key="seedvr",
        label="SeedVR Upscale",
        category="upscale",
        endpoint="fal-ai/seedvr/upscale/image",
        cost_estimate_usd=0.04,
        notes=(
            "SeedVR2 image upscale — sharp, balanced enhancement. "
            "Targets: 720p / 1080p / 1440p / 2160p, or factor 1×–10×."
        ),
        extra_defaults={"upscale_mode": "factor", "upscale_factor": 2},
    ),
    "recraft crisp": ToolSpec(
        key="recraft crisp",
        label="Recraft Crisp Upscale",
        category="upscale",
        endpoint="fal-ai/recraft/upscale/crisp",
        cost_estimate_usd=0.004,
        notes="Recraft crisp upscale — detail/faces focus, low cost.",
        extra_defaults={},
    ),
    "topaz wonder": ToolSpec(
        key="topaz wonder",
        label="Topaz Wonder 3.5 (generative)",
        category="upscale",
        endpoint="topaz/upscale/image/generative",
        cost_estimate_usd=0.24,
        notes=(
            "Topaz Wonder 3.5 generative image upscale. "
            "Est. ~$0.24 / 24MP output. Face enhance on by default."
        ),
        extra_defaults={
            "model": "Wonder 3.5",
            "upscale_factor": 2,
            "output_format": "png",
            "face_enhancement": True,
        },
    ),
    "nano banana 3 upsample": ToolSpec(
        key="nano banana 3 upsample",
        label="Nano Banana 3 Upsample",
        category="upscale",
        endpoint="google/nano-banana-3/upsample",
        cost_estimate_usd=0.08,
        notes="Enlarge a still to 2K, 4K, or 8K. Pick the size in the factor menu.",
        extra_defaults={"output_format": "png", "resolution": "2K"},
    ),
}

# --- Video upscalers (V2V — not image-only endpoints) ---
# Cost estimates assume a short RE clip (~5–10s @30fps). UI can refine.
# Topaz families are explicit so denoise vs general vs generative is obvious.
VIDEO_UPSCALERS: dict[str, ToolSpec] = {
    "gemini omni 1.2 video": ToolSpec(
        key="gemini omni 1.2 video",
        label="Gemini Omni Flash 1.2 · Upscale Video",
        category="upscale",
        endpoint="google/gemini-omni-flash/v1.2/upscale",
        cost_estimate_usd=0.41,
        notes=(
            "Upscales a clip of up to 15 seconds to 720p, 1080p, or 4K. "
            "The target must be higher than the source. "
            "About $0.041/s to 1080p from 720p, $0.1638/s to 4K."
        ),
        extra_defaults={"resolution": "1080p"},
        cost_per_second=0.041,
    ),
    "ltx 2.5 video": ToolSpec(
        key="ltx 2.5 video",
        label="LTX 2.5 Video Upscale",
        category="upscale",
        endpoint="lightricks/ltx-2.5/upscale",
        cost_estimate_usd=0.40,
        notes="Upscale a listing clip to 1080p, 4K, or 8K.",
        extra_defaults={"resolution": "1080p"},
    ),
    "seedvr video": ToolSpec(
        key="seedvr video",
        label="SeedVR2 Video Upscale",
        category="upscale",
        endpoint="fal-ai/seedvr/upscale/video",
        cost_estimate_usd=0.50,
        notes=(
            "Default general upscale. SeedVR2 temporal — sharp, balanced. "
            "Not a dedicated denoise path (use Video Denoise for high-ISO). "
            "Targets: 720p / 1080p / 1440p / 2160p (4K), or factor 1×–10×. "
            "If the clip is already at the chosen target, factor 1× keeps the size and enhances."
        ),
        extra_defaults={"upscale_mode": "target", "target_resolution": "1080p"},
    ),
    "bytedance video": ToolSpec(
        key="bytedance video",
        label="Bytedance Video Upscale",
        category="upscale",
        endpoint="fal-ai/bytedance-upscaler/upscale/video",
        cost_estimate_usd=0.07,
        notes=(
            "General temporal upscale — strong edge stability. "
            "Targets: 1080p / 2K / 4K. Est. ~$0.0072/s @1080p 30fps."
        ),
        extra_defaults={"target_resolution": "1080p"},
    ),
    "topaz proteus": ToolSpec(
        key="topaz proteus",
        label="Topaz · Proteus (general upscale)",
        category="upscale",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes=(
            "Topaz Proteus on topaz/upscale/video/precision. "
            "ten_bit_output is available and stays off unless a later control sets it. "
            "Est. ~$0.01/s ≤720p, ~$0.02/s →1080p, ~$0.08/s above 1080p (60fps ×2)."
        ),
        cost_per_second=0.02,
        extra_defaults={"model": "Proteus", "upscale_factor": 2},
    ),
    "topaz artemis hq": ToolSpec(
        key="topaz artemis hq",
        label="Topaz · Artemis HQ (denoise+sharpen)",
        category="upscale",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes=(
            "Topaz Artemis HQ — denoise + sharpen for degraded / compressed sources. "
            "Prefer Video Denoise tool for pure noise cleanup without a big scale-up. "
            "Est. ~$0.02/s @1080p on topaz/upscale/video/precision."
        ),
        cost_per_second=0.02,
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 2},
    ),
    "topaz nyx": ToolSpec(
        key="topaz nyx",
        label="Topaz · Nyx (dedicated denoise)",
        category="upscale",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes=(
            "Nyx is not on the precision endpoint, so this row runs Artemis High Quality. "
            "For sliders, use the Video Denoise tool. "
            "Est. ~$0.02/s @1080p on topaz/upscale/video/precision."
        ),
        cost_per_second=0.02,
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 2},
    ),
    "topaz starlight hq": ToolSpec(
        key="topaz starlight hq",
        label="Topaz · Starlight HQ (generative restore)",
        category="upscale",
        endpoint="topaz/upscale/video/generative",
        cost_estimate_usd=1.20,
        notes=(
            "Topaz Starlight HQ on the generative upscaler. "
            "Est. $1.20 / 10s up to 1080p, $2.60 / 10s at 4K, same band as Starlight 2.7."
        ),
        cost_per_second=0.12,
        extra_defaults={"model": "Starlight HQ", "upscale_factor": 2},
    ),
    "topaz gaia hq": ToolSpec(
        key="topaz gaia hq",
        label="Topaz · Gaia HQ (renders / CG)",
        category="upscale",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes=(
            "Topaz Gaia HQ — refined rendered / CG content. "
            "Gaia 2 is half price for animation/motion graphics at 2×. "
            "Est. ~$0.02/s @1080p on topaz/upscale/video/precision."
        ),
        cost_per_second=0.02,
        extra_defaults={"model": "Gaia HQ", "upscale_factor": 2},
    ),
    # Legacy key alias kept for sessions that still store "Topaz Video Upscale"
    "topaz video": ToolSpec(
        key="topaz video",
        label="Topaz · Proteus (legacy alias)",
        category="upscale",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes="Alias of Proteus for older sessions. Prefer Topaz · Proteus.",
        extra_defaults={"model": "Proteus", "upscale_factor": 2},
    ),
    "realesrgan video": ToolSpec(
        key="realesrgan video",
        label="RealESRGAN Video Upscale",
        category="upscale",
        endpoint="fal-ai/video-upscaler",
        cost_estimate_usd=0.15,
        notes=(
            "Frame-wise RealESRGAN (cheapest). Scale 2×–4×. "
            "No temporal denoise — not ideal for high-ISO interiors."
        ),
        extra_defaults={"scale": 2},
    ),
    "flux video upscale": ToolSpec(
        key="flux video upscale",
        label="FLUX Video Upscale",
        category="upscale",
        endpoint="blackforestlabs/flux-video-upscale",
        cost_estimate_usd=1.40,
        cost_per_second=0.14,
        notes=(
            "FLUX 3 super-resolution. Precise (creativity 0) or creative (1). "
            "Est. $0.14/s @1080p precise · $0.20/s creative · $0.25–0.35/s 2K · $0.55–0.79/s 4K. "
            "Max 20s / 50 MB."
        ),
        extra_defaults={"upscale_factor": 2, "creativity": 0, "safety_tolerance": 2},
    ),
    "topaz starlight gen": ToolSpec(
        key="topaz starlight gen",
        label="Topaz · Starlight 2.7 (generative)",
        category="upscale",
        endpoint="topaz/upscale/video/generative",
        cost_estimate_usd=1.20,
        cost_per_second=0.12,
        notes=(
            "Topaz Starlight 2.7, the current generative default. "
            "sharpness (1–5) and ten_bit_output exist on this endpoint; "
            "they stay unset so Topaz keeps its own defaults. "
            "Est. $1.20 / 10s up to 1080p · $2.60 / 10s at 4K."
        ),
        extra_defaults={"model": "Starlight 2.7", "upscale_factor": 2},
    ),
    "topaz starlight fast": ToolSpec(
        key="topaz starlight fast",
        label="Topaz · Starlight Fast 3 (generative)",
        category="upscale",
        endpoint="topaz/upscale/video/generative",
        cost_estimate_usd=1.20,
        cost_per_second=0.12,
        notes=(
            "Starlight Fast 3. Same price as Starlight 2.7 "
            "($1.20 / 10s up to 1080p, $2.60 / 10s at 4K) and faster. "
            "Starlight Fast 2 is the half-price model."
        ),
        extra_defaults={"model": "Starlight Fast 3", "upscale_factor": 2},
    ),
    "topaz bit depth": ToolSpec(
        key="topaz bit depth",
        label="Topaz · 8-bit to 10-bit SDR",
        category="upscale",
        endpoint="topaz/bit-depth/video",
        cost_estimate_usd=1.92,
        cost_per_second=0.24,
        notes=(
            "Turns 8-bit SDR video into 10-bit SDR (BT.709) and reduces banding. "
            "Keeps the source resolution. At 30 fps, 10 seconds is about $2.40 up to 1080p "
            "or $5.10 at 4K. Strength sliders stay on Topaz's defaults."
        ),
        extra_defaults={
            "output_format": "mp4",
            "quant_strength": 0.5,
            "compression_strength": 0.5,
            "noise_strength": 0,
            "min_value_decrease": 0,
            "max_value_increase": 0,
        },
    ),
}

# --- Video Denoise / Clean (Topaz Nyx / Artemis — control-driven) ---
# Same fal endpoint as Topaz upscale; presets + noise/compression for cleanup.
VIDEO_DENOISE_MODELS: dict[str, ToolSpec] = {
    "nyx": ToolSpec(
        key="nyx",
        label="Nyx (dedicated denoise)",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.16,
        notes=(
            "Nyx is not on topaz/upscale/video/precision. "
            "This row runs Artemis High Quality for high-ISO interiors."
        ),
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
    ),
    "nyx fast": ToolSpec(
        key="nyx fast",
        label="Nyx Fast",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.14,
        notes="Nyx Fast is not on the precision endpoint. This row runs Artemis High Quality.",
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
    ),
    "nyx xl": ToolSpec(
        key="nyx xl",
        label="Nyx XL",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes="Nyx XL is not on the precision endpoint. This row runs Artemis High Quality.",
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
    ),
    "nyx hf": ToolSpec(
        key="nyx hf",
        label="Nyx HF",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes="Nyx HF is not on the precision endpoint. This row runs Artemis High Quality.",
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
    ),
    "artemis hq": ToolSpec(
        key="artemis hq",
        label="Artemis HQ (denoise + sharpen)",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.16,
        notes="Denoise + sharpen for compressed / soft listing clips.",
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
    ),
    "artemis mq": ToolSpec(
        key="artemis mq",
        label="Artemis MQ",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.16,
        notes="Artemis medium quality — balance of speed and cleanup.",
        extra_defaults={"model": "Artemis Medium Quality", "upscale_factor": 1.0},
    ),
    "artemis lq": ToolSpec(
        key="artemis lq",
        label="Artemis LQ",
        category="denoise",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.14,
        notes="Artemis light / fast cleanup.",
        extra_defaults={"model": "Artemis Low Quality", "upscale_factor": 1.0},
    ),
}

# --- Frame interpolate / slow-mo ---
VIDEO_INTERPOLATE_MODELS: dict[str, ToolSpec] = {
    "rife": ToolSpec(
        key="rife",
        label="RIFE (fast / cheap)",
        category="interpolate",
        endpoint="fal-ai/rife/video",
        cost_estimate_usd=0.08,
        notes=(
            "Default. Real-Time Intermediate Flow Estimation — fast, cheap. "
            "Smooth 24/30 → 60 or short hero slow-mo. Est. ~$0.0013 / compute-s."
        ),
        extra_defaults={"num_frames": 1, "use_calculated_fps": True, "use_scene_detection": False},
    ),
    "film": ToolSpec(
        key="film",
        label="FILM (large motion)",
        category="interpolate",
        endpoint="fal-ai/film/video",
        cost_estimate_usd=0.15,
        notes=(
            "Frame Interpolation for Large Motion — better on big camera moves. "
            "Slower/costlier than RIFE; enable scene detection when cuts are present."
        ),
        extra_defaults={"num_frames": 1, "use_calculated_fps": True, "use_scene_detection": False},
    ),
}

# Video deblur — Topaz enhance at 1× (no dedicated deblur endpoint)
VIDEO_DEBLUR_MODELS: dict[str, ToolSpec] = {
    "topaz artemis hq deblur": ToolSpec(
        key="topaz artemis hq deblur",
        label="Topaz · Artemis HQ (deblur)",
        category="deblur",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes="Topaz Artemis HQ at 1× — sharpen/deblur compressed or soft clips.",
        extra_defaults={"model": "Artemis High Quality", "upscale_factor": 1.0},
        cost_per_second=0.02,
    ),
    "topaz proteus deblur": ToolSpec(
        key="topaz proteus deblur",
        label="Topaz · Proteus (deblur)",
        category="deblur",
        endpoint="topaz/upscale/video/precision",
        cost_estimate_usd=0.20,
        notes="Topaz Proteus at 1× — general sharpen for listing clips.",
        extra_defaults={"model": "Proteus", "upscale_factor": 1.0},
        cost_per_second=0.02,
    ),
}

IMAGE_DEBLUR_MODELS: dict[str, ToolSpec] = {
    "nafnet deblur": ToolSpec(
        key="nafnet deblur",
        label="NAFNet Deblur",
        category="deblur",
        endpoint="fal-ai/nafnet/deblur",
        cost_estimate_usd=0.025,
        notes="Whole-frame defocus/motion deblur. ~$0.0225/MP.",
        extra_defaults={},
    ),
}

# Slow-mo factor UI labels → RIFE/FILM num_frames (frames inserted between source frames)
INTERPOLATE_FACTOR_CHOICES: list[str] = [
    "2× (e.g. 30 → 60 fps)",
    "3×",
    "4× (hero slow-mo)",
    "5×",
]

# Common target labels shown in Video Upscale UI
VIDEO_UPSCALE_TARGETS: list[str] = [
    "1080p (Full HD)",
    "1440p (2K)",
    "2160p (4K)",
    "2× scale",
    "4× scale",
]

# Cleanup uses prompt-based edit (no mask required).
# Note: dedicated mask-based erasers (e.g. Bria Eraser) need a mask UI — not practical here.
CLEANUP_MODELS: dict[str, ToolSpec] = {
    "recraft remove background": ToolSpec(
        key="recraft remove background",
        label="Recraft Remove Background",
        category="cleanup",
        endpoint="recraft/remove-background",
        cost_estimate_usd=0.01,
        notes="Cuts the subject off the background. One still, no prompt. Output is PNG.",
        extra_defaults={"output_format": "png"},
    ),
    "nano banana 3 clean": ToolSpec(
        key="nano banana 3 clean",
        label="Nano Banana 3 (prompt remove)",
        category="cleanup",
        endpoint="google/nano-banana-3/edit",
        cost_estimate_usd=0.08,
        notes="Prompt-based clutter removal. Use Object remove in the prompt builder for a written brief.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "nano banana 2 clean": ToolSpec(
        key="nano banana 2 clean",
        label="Nano Banana 2 (prompt remove)",
        category="cleanup",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Older prompt removal. Saved jobs open on Nano Banana 3.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
        hidden=True,
    ),
    "nano banana pro clean": ToolSpec(
        key="nano banana pro clean",
        label="Nano Banana Pro (prompt remove)",
        category="cleanup",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes="Higher-adherence prompt removal for tricky clutter.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
        hidden=True,
    ),
    "flux 2 pro clean": ToolSpec(
        key="flux 2 pro clean",
        label="Flux 2 Pro (prompt remove)",
        category="cleanup",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro edit for cleanup / background tidy — lower cost.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
        hidden=True,
    ),
}

# Video object / people / car removal (V2V motion-preserving edit)
VIDEO_CLEANUP_MODELS: dict[str, ToolSpec] = {
    "kling o3 standard clean": ToolSpec(
        key="kling o3 standard clean",
        label="Kling 4.0 (remove from clip)",
        category="cleanup",
        endpoint="kling/v4/video-to-video/edit",
        cost_estimate_usd=0.70,
        notes="Motion-preserving remove on Kling 4.0. Source clip 3–30s.",
        extra_defaults={"keep_audio": True},
    ),
    "kling o3 pro clean": ToolSpec(
        key="kling o3 pro clean",
        label="Kling O3 Pro (V2V remove)",
        category="cleanup",
        endpoint="fal-ai/kling-video/o3/pro/video-to-video/edit",
        cost_estimate_usd=0.84,
        notes="Higher-quality V2V object removal; length matches source.",
        extra_defaults={"keep_audio": True},
        hidden=True,
    ),
    "seedance v2v clean": ToolSpec(
        key="seedance v2v clean",
        label="Seedance 2.0 V2V (remove)",
        category="cleanup",
        endpoint="bytedance/seedance-2.0/reference-to-video",
        cost_estimate_usd=1.50,
        notes="Seedance motion-preserving cleanup via @Video1 (est. ~$0.30/s @720p).",
        extra_defaults={},
    ),
    "grok video clean": ToolSpec(
        key="grok video clean",
        label="Grok Imagine Edit Video (remove)",
        category="cleanup",
        endpoint="xai/grok-imagine-video/edit-video",
        cost_estimate_usd=0.40,
        notes="Grok video edit for remove-people/cars when Kling is unavailable.",
        extra_defaults={"resolution": "auto"},
    ),
}

# Mirror / TV / glass reflection cleanup (still + video)
MIRROR_MODELS: dict[str, ToolSpec] = {
    "nano banana 2 mirror": ToolSpec(
        key="nano banana 2 mirror",
        label="Nano Banana 2 (mirror/glass)",
        category="mirror",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Default still. Remove reflected person/tripod only; keep frame & room.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux 2 pro mirror": ToolSpec(
        key="flux 2 pro mirror",
        label="Flux 2 Pro (mirror/glass)",
        category="mirror",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Economical mirror/glass reflection cleanup.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "seedream mirror": ToolSpec(
        key="seedream mirror",
        label="Seedream 5 Pro (mirror/glass)",
        category="mirror",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes="Strong localized reflection cleanup.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K"},
    ),
}

VIDEO_MIRROR_MODELS: dict[str, ToolSpec] = {
    "kling o3 standard mirror": ToolSpec(
        key="kling o3 standard mirror",
        label="Kling O3 Standard (V2V mirror)",
        category="mirror",
        endpoint="fal-ai/kling-video/o3/standard/video-to-video/edit",
        cost_estimate_usd=0.63,
        notes="Default video. Remove operator reflection while preserving motion.",
        extra_defaults={"keep_audio": True},
    ),
    "kling o3 pro mirror": ToolSpec(
        key="kling o3 pro mirror",
        label="Kling O3 Pro (V2V mirror)",
        category="mirror",
        endpoint="fal-ai/kling-video/o3/pro/video-to-video/edit",
        cost_estimate_usd=0.84,
        notes="Higher-quality V2V mirror/glass cleanup.",
        extra_defaults={"keep_audio": True},
    ),
}

# Amenity “turn on” (pool, fireplace, lights)
AMENITY_MODELS: dict[str, ToolSpec] = {
    "flux 2 pro amenity": ToolSpec(
        key="flux 2 pro amenity",
        label="Flux 2 Pro (amenity on)",
        category="amenity",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Default. Activate pool/fire/lights only; structure locked.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "nano banana 2 amenity": ToolSpec(
        key="nano banana 2 amenity",
        label="Nano Banana 2 (amenity on)",
        category="amenity",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Strong amenity activation adherence.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "seedream amenity": ToolSpec(
        key="seedream amenity",
        label="Seedream 5 Pro (amenity on)",
        category="amenity",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes="Detail-rich pool/fire/light activation.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K"},
    ),
}

VIDEO_AMENITY_MODELS: dict[str, ToolSpec] = {
    "kling o3 standard amenity": ToolSpec(
        key="kling o3 standard amenity",
        label="Kling O3 Standard (V2V amenity)",
        category="amenity",
        endpoint="fal-ai/kling-video/o3/standard/video-to-video/edit",
        cost_estimate_usd=0.63,
        notes="Motion-preserving amenity activation on a clip.",
        extra_defaults={"keep_audio": True},
    ),
}

# Match AI plate grade to source look
MATCH_LOOK_MODELS: dict[str, ToolSpec] = {
    "flux 2 pro match": ToolSpec(
        key="flux 2 pro match",
        label="Flux 2 Pro (match source look)",
        category="match_look",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Default. Pull contrast/WB/grade toward source still.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "nano banana 2 match": ToolSpec(
        key="nano banana 2 match",
        label="Nano Banana 2 (match source look)",
        category="match_look",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Strong color-match of AI plate to source.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "seedream match": ToolSpec(
        key="seedream match",
        label="Seedream 5 Pro (match source look)",
        category="match_look",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes="Multi-ref capable grade match when source is passed as ref.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K"},
    ),
}

# Season / curb appeal (still)
SEASON_MODELS: dict[str, ToolSpec] = {
    "flux 2 pro season": ToolSpec(
        key="flux 2 pro season",
        label="Flux 2 Pro (season / curb)",
        category="season",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Default. Season/landscape cues only; house & hardscape locked.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "nano banana 2 season": ToolSpec(
        key="nano banana 2 season",
        label="Nano Banana 2 (season / curb)",
        category="season",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Strong seasonal landscape change.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "seedream season": ToolSpec(
        key="seedream season",
        label="Seedream 5 Pro (season / curb)",
        category="season",
        endpoint="bytedance/seedream/v5/pro/edit",
        cost_estimate_usd=0.07,
        notes="Detail-rich season/curb-appeal pass.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K"},
    ),
}

SKY_MODELS: dict[str, ToolSpec] = {
    "nano banana 3 sky": ToolSpec(
        key="nano banana 3 sky",
        label="Nano Banana 3 Sky Replace",
        category="sky",
        endpoint="google/nano-banana-3/edit",
        cost_estimate_usd=0.08,
        notes="Default. Replace sky via natural-language edit; preserves architecture.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "nano banana pro sky": ToolSpec(
        key="nano banana pro sky",
        label="Nano Banana Pro Sky Replace",
        category="sky",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes="Higher-quality sky swap when lighting match matters.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
        hidden=True,
    ),
    "flux 2 pro sky": ToolSpec(
        key="flux 2 pro sky",
        label="Flux 2 Pro Sky Replace",
        category="sky",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro sky pass — fast / economical.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
        hidden=True,
    ),
}

# Video sky / weather V2V (motion-stable exterior sky)
# Kling family = camera-locked edit endpoints used elsewhere in the app.
VIDEO_SKY_MODELS: dict[str, ToolSpec] = {
    "kling o3 standard sky": ToolSpec(
        key="kling o3 standard sky",
        label="Kling 4.0 (sky on a clip)",
        category="sky",
        endpoint="kling/v4/video-to-video/edit",
        cost_estimate_usd=0.70,  # planning estimate for a short clip
        cost_per_second=0.126,
        notes=(
            "Recommended for camera-locked exterior sky/weather. "
            "Optional sky-ref still; architecture + motion locked. Est. ~$0.13/s."
        ),
        extra_defaults={"keep_audio": True},
        supports_ref=True,
    ),
    "kling o3 pro sky": ToolSpec(
        key="kling o3 pro sky",
        label="Kling O3 Pro (V2V sky)",
        category="sky",
        endpoint="fal-ai/kling-video/o3/pro/video-to-video/edit",
        cost_estimate_usd=0.84,
        cost_per_second=0.168,
        notes="Higher-quality V2V sky/weather. Est. ~$0.17/s.",
        extra_defaults={"keep_audio": True},
        supports_ref=True,
        hidden=True,
    ),
    "kling o1 standard sky": ToolSpec(
        key="kling o1 standard sky",
        label="Kling O1 Standard (V2V sky)",
        category="sky",
        endpoint="fal-ai/kling-video/o1/standard/video-to-video/edit",
        cost_estimate_usd=0.63,
        cost_per_second=0.126,
        notes="Kling O1 Standard V2V sky — archived; prefer O3.",
        extra_defaults={"keep_audio": True},
        supports_ref=True,
        hidden=True,
    ),
    "kling o1 pro sky": ToolSpec(
        key="kling o1 pro sky",
        label="Kling O1 Pro (V2V sky)",
        category="sky",
        endpoint="fal-ai/kling-video/o1/video-to-video/edit",
        cost_estimate_usd=0.84,
        cost_per_second=0.168,
        notes="Kling O1 Pro V2V sky — archived; prefer O3.",
        extra_defaults={"keep_audio": True},
        supports_ref=True,
        hidden=True,
    ),
    "seedance v2v sky": ToolSpec(
        key="seedance v2v sky",
        label="Seedance 2.0 V2V (sky)",
        category="sky",
        endpoint="bytedance/seedance-2.0/reference-to-video",
        cost_estimate_usd=1.50,
        cost_per_second=0.30,
        notes="Seedance 2.0 V2V sky — archived; prefer Seedance 2.5 / Kling O3.",
        extra_defaults={},
        supports_ref=True,
        hidden=True,
    ),
}

# No dedicated MixDehazer on fal — use strong prompt-driven edit models.
DEHAZE_MODELS: dict[str, ToolSpec] = {
    "nano banana 2 dehaze": ToolSpec(
        key="nano banana 2 dehaze",
        label="Nano Banana 2 Dehaze",
        category="dehaze",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Default. Clear smoke/haze/smog while keeping the property unchanged.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux 2 pro dehaze": ToolSpec(
        key="flux 2 pro dehaze",
        label="Flux 2 Pro Dehaze",
        category="dehaze",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro clear-air fallback for exteriors.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "nano banana pro dehaze": ToolSpec(
        key="nano banana pro dehaze",
        label="Nano Banana Pro Dehaze",
        category="dehaze",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes="Stronger clear-air pass when haze is heavy.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
}

RELIGHT_MODELS: dict[str, ToolSpec] = {
    "nano banana 2 relight": ToolSpec(
        key="nano banana 2 relight",
        label="Nano Banana 2 Relight",
        category="relight",
        endpoint="google/nano-banana-3/edit",
        cost_estimate_usd=0.08,
        notes="Relight interiors and exteriors while keeping the room.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux 2 pro relight": ToolSpec(
        key="flux 2 pro relight",
        label="Flux 2 Pro Relight",
        category="relight",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro lighting adjustment.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
        hidden=True,
    ),
}

# --- Sharpen / Restore (face recovery, soft realtor shots) ---
# Without reference: CodeFormer (fidelity) default; NAFNet whole-frame deblur.
# With reference: multi-image identity lock default; specialized models still listed.
RESTORE_IMAGE_NO_REF: dict[str, ToolSpec] = {
    "topaz recovery": ToolSpec(
        key="topaz recovery",
        label="Topaz Recovery V2 (generative restore)",
        category="restore",
        endpoint="topaz/upscale/image/generative",
        cost_estimate_usd=0.48,
        notes=(
            "Topaz Recovery V2 — rebuild extreme low-resolution stills. "
            "Est. ~$0.48 / 24MP output."
        ),
        extra_defaults={
            "model": "Recovery V2",
            "upscale_factor": 2,
            "output_format": "png",
            "face_enhancement": True,
        },
    ),
    "codeformer": ToolSpec(
        key="codeformer",
        label="CodeFormer (face restore)",
        category="restore",
        endpoint="fal-ai/codeformer",
        cost_estimate_usd=0.01,
        notes=(
            "Default without reference. Face-first restore with fidelity control "
            "(higher = keep original identity closer). ~$0.002/MP on fal."
        ),
        extra_defaults={"fidelity": 0.7, "upscale_factor": 1, "face_upscale": True},
    ),
    "nafnet deblur": ToolSpec(
        key="nafnet deblur",
        label="NAFNet Deblur (whole frame)",
        category="restore",
        endpoint="fal-ai/nafnet/deblur",
        cost_estimate_usd=0.025,
        notes=(
            "Whole-frame soft/defocus/motion blur restore (no prompt, no ref still). "
            "~$0.0225 per megapixel on fal."
        ),
        extra_defaults={},
    ),
    "nano banana 2 restore": ToolSpec(
        key="nano banana 2 restore",
        label="Nano Banana 2 (prompt restore)",
        category="restore",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Prompt-based sharpen/restore without a reference still.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux kontext restore": ToolSpec(
        key="flux kontext restore",
        label="Flux Kontext Pro (prompt restore)",
        category="restore",
        endpoint="fal-ai/flux-pro/kontext",
        cost_estimate_usd=0.04,
        notes="Single-image Flux Kontext sharpen — no multi-ref.",
        extra_defaults={},
    ),
    "grok imagine restore": ToolSpec(
        key="grok imagine restore",
        label="Grok Imagine Edit (prompt restore)",
        category="restore",
        endpoint="xai/grok-imagine-image/edit",
        cost_estimate_usd=0.022,
        notes="Grok Imagine single-source restore when CodeFormer is not enough.",
        extra_defaults={"num_images": 1, "resolution": "1k", "output_format": "jpeg"},
    ),
}

RESTORE_IMAGE_WITH_REF: dict[str, ToolSpec] = {
    "nano banana 2 restore ref": ToolSpec(
        key="nano banana 2 restore ref",
        label="Nano Banana 2 (ref identity)",
        category="restore",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Default with reference. Multi-image edit — soft source + sharp identity still.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "nano banana pro restore ref": ToolSpec(
        key="nano banana pro restore ref",
        label="Nano Banana Pro (ref identity)",
        category="restore",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes="Stronger identity lock from the reference still.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "grok imagine restore ref": ToolSpec(
        key="grok imagine restore ref",
        label="Grok Imagine Edit (ref identity)",
        category="restore",
        endpoint="xai/grok-imagine-image/edit",
        cost_estimate_usd=0.022,
        notes="Grok multi-image edit — soft source + sharp person reference.",
        extra_defaults={"num_images": 1, "resolution": "1k", "output_format": "jpeg"},
    ),
    "seedream restore ref": ToolSpec(
        key="seedream restore ref",
        label="Seedream 5 Pro (ref identity)",
        category="restore",
        endpoint="fal-ai/bytedance/seedream/v4.5/edit",
        cost_estimate_usd=0.04,
        notes="Seedream multi-ref restore — good face/product detail.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K", "enable_safety_checker": True},
    ),
    "flux 2 pro restore ref": ToolSpec(
        key="flux 2 pro restore ref",
        label="Flux 2 Pro (ref identity)",
        category="restore",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro multi-ref restore — economical.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    # Specialized (no multi-ref guidance — ref still ignored)
    "codeformer": ToolSpec(
        key="codeformer",
        label="CodeFormer (face restore)",
        category="restore",
        endpoint="fal-ai/codeformer",
        cost_estimate_usd=0.01,
        notes=(
            "Face-first restore with fidelity control. Reference still is not used "
            "by this model — clear ref or use a ref-identity model for guidance."
        ),
        extra_defaults={"fidelity": 0.7, "upscale_factor": 1, "face_upscale": True},
    ),
    "nafnet deblur": ToolSpec(
        key="nafnet deblur",
        label="NAFNet Deblur (whole frame)",
        category="restore",
        endpoint="fal-ai/nafnet/deblur",
        cost_estimate_usd=0.025,
        notes=(
            "Whole-frame soft/defocus/motion blur. Reference still is not used. "
            "~$0.0225/MP on fal."
        ),
        extra_defaults={},
    ),
}

RESTORE_VIDEO_MODELS: dict[str, ToolSpec] = {
    "kling o3 standard restore": ToolSpec(
        key="kling o3 standard restore",
        label="Kling O3 Standard (V2V)",
        category="restore",
        endpoint="fal-ai/kling-video/o3/standard/video-to-video/edit",
        cost_estimate_usd=0.63,  # ~5s @ $0.126/s
        notes="Default video. Motion-preserving face restore; accepts reference still.",
        extra_defaults={"keep_audio": True},
    ),
    "kling o3 pro restore": ToolSpec(
        key="kling o3 pro restore",
        label="Kling O3 Pro (V2V)",
        category="restore",
        endpoint="fal-ai/kling-video/o3/pro/video-to-video/edit",
        cost_estimate_usd=0.84,
        notes="Higher-quality V2V restore; length matches source (3–15s).",
        extra_defaults={"keep_audio": True},
    ),
    "grok imagine restore video": ToolSpec(
        key="grok imagine restore video",
        label="Grok Imagine Edit Video",
        category="restore",
        endpoint="xai/grok-imagine-video/edit-video",
        cost_estimate_usd=0.40,  # ~5s @ ~$0.08/s
        notes=(
            "Grok video edit (prompt + clip). Reference still is identity guidance in the "
            "prompt only — API does not take multi-ref images."
        ),
        extra_defaults={"resolution": "auto"},
    ),
}

RESTORE_PROMPT_CORE = (
    "Restore sharpness and clear facial detail on the subject. "
    "If a reference image is provided, match that person's exact identity and features. "
    "Do not invent a different face. "
    "Keep pose, body, clothing, camera movement, and background unchanged."
)

# --- Freehand / mask inpaint (still only; mask required) ---
# Mask-capable fill only — do NOT list Nano Banana / Flux 2 edit (no mask contract).
INPAINT_MODELS: dict[str, ToolSpec] = {
    "flux fill": ToolSpec(
        key="flux fill",
        label="Flux Pro Fill (inpaint)",
        category="inpaint",
        endpoint="fal-ai/flux-pro/v1/fill",
        cost_estimate_usd=0.05,
        notes=(
            "Default. Masked fill / object replace. Paint the region to change; "
            "unmasked pixels stay locked. Supports # Images batch. ~$0.05/image."
        ),
        extra_defaults={"output_format": "png", "safety_tolerance": "4"},
        max_num_images=4,
    ),
    "flux lora fill": ToolSpec(
        key="flux lora fill",
        label="Flux LoRA Fill (inpaint)",
        category="inpaint",
        endpoint="fal-ai/flux-lora-fill",
        cost_estimate_usd=0.035,
        notes=(
            "Economical Flux fill. Optional fill ref (style/object to paste into "
            "the mask). Mask required."
        ),
        extra_defaults={"output_format": "png", "paste_back": True},
        max_num_images=4,
        supports_ref=True,
        requires_ref=False,
        ref_mode="fill_image",
    ),
    "flux dev inpaint": ToolSpec(
        key="flux dev inpaint",
        label="Flux Dev Inpaint (LoRA)",
        category="inpaint",
        endpoint="fal-ai/flux-lora/inpainting",
        cost_estimate_usd=0.03,
        notes=(
            "FLUX.1 [dev] inpainting with LoRA support. Strength control. "
            "Mask required. No reference still."
        ),
        extra_defaults={"output_format": "png", "num_inference_steps": 28},
        max_num_images=4,
    ),
    "flux kontext lora inpaint": ToolSpec(
        key="flux kontext lora inpaint",
        label="Flux Kontext LoRA Inpaint",
        category="inpaint",
        endpoint="fal-ai/flux-kontext-lora/inpaint",
        cost_estimate_usd=0.04,
        notes=(
            "Kontext inpaint with required reference still (identity/style lock "
            "into the mask). Strength control."
        ),
        extra_defaults={"output_format": "png", "num_inference_steps": 30},
        max_num_images=4,
        supports_ref=True,
        requires_ref=True,
        ref_mode="reference_image_url",
    ),
}


def inpaint_labels() -> list[str]:
    return [s.label for s in INPAINT_MODELS.values()]


def inpaint_supports_batch(spec: ToolSpec | None) -> bool:
    return bool(spec and int(getattr(spec, "max_num_images", 1) or 1) > 1)


def inpaint_max_num(spec: ToolSpec | None) -> int:
    if not spec:
        return 1
    return max(1, min(4, int(getattr(spec, "max_num_images", 1) or 1)))


def inpaint_shows_ref(spec: ToolSpec | None) -> bool:
    if not spec:
        return False
    return bool(getattr(spec, "supports_ref", False) or getattr(spec, "requires_ref", False))


def inpaint_requires_ref(spec: ToolSpec | None) -> bool:
    return bool(spec and getattr(spec, "requires_ref", False))


def build_inpaint_args(
    spec: ToolSpec,
    *,
    image_url: str,
    mask_url: str,
    prompt: str,
    negative_prompt: str | None = None,
    strength: float | None = None,
    num_images: int = 1,
    reference_image_url: str | None = None,
) -> dict[str, Any]:
    """Mask-capable inpaint body (white = edit, black = keep)."""
    args: dict[str, Any] = {
        **(spec.extra_defaults or {}),
        "image_url": image_url,
        "mask_url": mask_url,
        "prompt": (prompt or "").strip()
        or "Fill the masked region naturally to match the surrounding image.",
    }
    max_n = inpaint_max_num(spec)
    n = max(1, min(max_n, int(num_images or 1)))
    if max_n > 1:
        args["num_images"] = n
    neg = (negative_prompt or "").strip()
    if neg:
        # Some fill endpoints ignore negative; safe to send when present
        args["negative_prompt"] = neg
    # Strength: flux-lora/inpainting, kontext-lora/inpaint, juggernaut inpainting
    # (not flux-pro/v1/fill or flux-lora-fill — those have no strength field)
    ep = (spec.endpoint or "").lower()
    if strength is not None and (
        ep.endswith("/inpainting")
        or ep.endswith("/inpaint")
        or "/inpainting" in ep
    ):
        try:
            args["strength"] = max(0.1, min(1.0, float(strength)))
        except (TypeError, ValueError):
            pass

    ref = (reference_image_url or "").strip() or None
    if ref:
        mode = (getattr(spec, "ref_mode", None) or "reference_image_url").strip()
        if mode == "fill_image":
            # fal-ai/flux-lora-fill optional fill_image object
            args["fill_image"] = {
                "fill_image_url": ref,
                "use_prompt": True,
                "in_context_fill": False,
            }
        else:
            args["reference_image_url"] = ref
    return args

# --- Blown-out window repair (interior RE) ---
BLOWN_OUT_MODELS: dict[str, ToolSpec] = {
    "nano banana 2 blownout": ToolSpec(
        key="nano banana 2 blownout",
        label="Nano Banana 2 (window repair)",
        category="blownout",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Default. Localized window exposure repair with strong adherence.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "nano banana pro blownout": ToolSpec(
        key="nano banana pro blownout",
        label="Nano Banana Pro (window repair)",
        category="blownout",
        endpoint="fal-ai/nano-banana-pro/edit",
        cost_estimate_usd=0.15,
        notes="Higher-adherence repair for stubborn blown highlights.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux kontext blownout": ToolSpec(
        key="flux kontext blownout",
        label="Flux Kontext Pro (window repair)",
        category="blownout",
        endpoint="fal-ai/flux-pro/kontext",
        cost_estimate_usd=0.04,
        notes="Kontext single-image localized edit — good for window glass only.",
        extra_defaults={},
    ),
    "flux 2 pro blownout": ToolSpec(
        key="flux 2 pro blownout",
        label="Flux 2 Pro (window repair)",
        category="blownout",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux 2 Pro edit — economical window recovery.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
    "seedream blownout": ToolSpec(
        key="seedream blownout",
        label="Seedream 5 Pro (window repair)",
        category="blownout",
        endpoint="fal-ai/bytedance/seedream/v4.5/edit",
        cost_estimate_usd=0.04,
        notes="Seedream multi-ref class edit for detail recovery.",
        extra_defaults={"num_images": 1, "image_size": "auto_2K", "enable_safety_checker": True},
    ),
    "grok imagine blownout": ToolSpec(
        key="grok imagine blownout",
        label="Grok Imagine Edit (window repair)",
        category="blownout",
        endpoint="xai/grok-imagine-image/edit",
        cost_estimate_usd=0.022,
        notes="Grok Imagine edit for blown-window recovery.",
        extra_defaults={"num_images": 1, "resolution": "1k", "output_format": "jpeg"},
    ),
}

BLOWN_OUT_PROMPT_CORE = (
    "Realistically repair the overexposed or blown-out window(s) only. "
    "Recover natural exterior detail and correct exposure through the glass. "
    "Do not change walls, furniture, flooring, lighting on interior surfaces, "
    "camera angle, or any other part of the image."
)

# --- Re-Aspect (image + video reframe / outpaint) ---
REASPECT_ASPECT_CHOICES = [
    "9:16 (Vertical / Reels)",
    "16:9 (Horizontal / landscape)",
    "1:1 (Square)",
    "4:5 (Portrait feed)",
    "4:3 (Classic)",
    "3:4 (Portrait)",
    "21:9 (Ultrawide)",
    "5:4",
]

REASPECT_IMAGE_MODELS: dict[str, ToolSpec] = {
    "image reframe": ToolSpec(
        key="image reframe",
        label="Image Reframe (fal)",
        category="reaspect",
        endpoint="fal-ai/image-editing/reframe",
        cost_estimate_usd=0.04,
        notes="Default. Intelligent reframe to target aspect — preserves subject.",
        extra_defaults={"output_format": "png"},
    ),
    "nano banana 2 reaspect": ToolSpec(
        key="nano banana 2 reaspect",
        label="Nano Banana 2 (outpaint prompt)",
        category="reaspect",
        endpoint="fal-ai/nano-banana-2/edit",
        cost_estimate_usd=0.08,
        notes="Prompt-based outpaint reframe when dedicated reframe fails.",
        extra_defaults={"num_images": 1, "resolution": "1K", "output_format": "png"},
    ),
    "flux 2 pro reaspect": ToolSpec(
        key="flux 2 pro reaspect",
        label="Flux 2 Pro (outpaint prompt)",
        category="reaspect",
        endpoint="fal-ai/flux-2-pro/edit",
        cost_estimate_usd=0.03,
        notes="Flux edit outpaint fallback for aspect change.",
        extra_defaults={"image_size": "auto", "output_format": "png"},
    ),
}

REASPECT_VIDEO_MODELS: dict[str, ToolSpec] = {
    "ltx 2.5 reframe": ToolSpec(
        key="ltx 2.5 reframe",
        label="LTX 2.5 Reframe",
        category="reaspect",
        endpoint="lightricks/ltx-2.5/reframe",
        cost_estimate_usd=0.40,
        notes=(
            "Current LTX reframe for turning a horizontal listing clip vertical. "
            "Aspects: 16:9, 9:16, 1:1, 4:5, 5:4."
        ),
        extra_defaults={"resolution": "1080p", "aspect_ratio": "9:16"},
    ),
    "ltx reframe": ToolSpec(
        key="ltx reframe",
        label="LTX 2.3 Reframe",
        category="reaspect",
        endpoint="fal-ai/ltx-2.3/reframe",
        cost_estimate_usd=0.50,  # short clip ballpark
        notes=(
            "Default video. Generative reframe up to ~60s; 720p/1080p; "
            "1:1, 4:5, 5:4, 9:16, 16:9. Ideal for Horizontal → Vertical Reels."
        ),
        extra_defaults={"resolution": "1080p"},
    ),
    "ltx 2.3 quality outpaint": ToolSpec(
        key="ltx 2.3 quality outpaint",
        label="LTX 2.3 Quality Outpaint",
        category="reaspect",
        endpoint="fal-ai/ltx-2.3-quality/outpaint",
        cost_estimate_usd=0.27,
        notes=(
            "Prompted side-fill next to LTX 2.3 Reframe: describe what fills the new margins. "
            "$0.0024075 per megapixel (width × height × frames); "
            "~$0.27 for 121 frames at 1280×720. "
            "Also on Create → V2V."
        ),
        extra_defaults={
            "aspect_ratio": "16:9",
            "output_resolution": "720p",
            "source_scale": 1,
            "video_strength": 1,
            "generate_audio": True,
        },
    ),
    "luma ray reframe": ToolSpec(
        key="luma ray reframe",
        label="Luma Ray 3.2 Reframe",
        category="reaspect",
        endpoint="luma/agent/ray/v3.2/reframe",
        cost_estimate_usd=0.30,
        notes=(
            "Luma Ray 3.2 reframe. Replaces Ray 2, which has no live fal listing. "
            "$0.06/s at 540p, $0.12/s at 720p, $0.36/s at 1080p (per source second). "
            "A 5s 540p clip is about $0.30."
        ),
        extra_defaults={
            "aspect_ratio": "16:9",
            "resolution": "540p",
        },
    ),
}

REASPECT_PROMPT_CORE = (
    "Reframe this real-estate media to the target aspect ratio. "
    "Preserve the subject, composition, architecture, furniture, and style. "
    "Extend only the necessary edges to fill the new frame; match existing "
    "lighting, materials, and perspective. Do not crop away important content "
    "when generative fill can expand the frame instead."
)


def _visible_labels(reg: dict[str, ToolSpec], *, skip: frozenset[str] = frozenset()) -> list[str]:
    return [s.label for s in reg.values() if not s.hidden and s.key not in skip]


def upscale_labels() -> list[str]:
    return _visible_labels(UPSCALERS)


def video_upscale_labels() -> list[str]:
    # Prefer family-named Topaz entries; hide legacy alias from the picker
    return _visible_labels(VIDEO_UPSCALERS, skip=frozenset({"topaz video"}))


def video_denoise_labels() -> list[str]:
    return _visible_labels(VIDEO_DENOISE_MODELS)


def video_interpolate_labels() -> list[str]:
    return [s.label for s in VIDEO_INTERPOLATE_MODELS.values()]


def cleanup_labels() -> list[str]:
    return [s.label for s in CLEANUP_MODELS.values()]


def video_cleanup_labels() -> list[str]:
    return [s.label for s in VIDEO_CLEANUP_MODELS.values()]


def sky_labels() -> list[str]:
    return _visible_labels(SKY_MODELS)


def video_sky_labels() -> list[str]:
    return _visible_labels(VIDEO_SKY_MODELS)


def mirror_labels() -> list[str]:
    return [s.label for s in MIRROR_MODELS.values()]


def video_mirror_labels() -> list[str]:
    return [s.label for s in VIDEO_MIRROR_MODELS.values()]


def amenity_labels() -> list[str]:
    return [s.label for s in AMENITY_MODELS.values()]


def video_amenity_labels() -> list[str]:
    return [s.label for s in VIDEO_AMENITY_MODELS.values()]


def match_look_labels() -> list[str]:
    return [s.label for s in MATCH_LOOK_MODELS.values()]


def season_tool_labels() -> list[str]:
    return [s.label for s in SEASON_MODELS.values()]


def dehaze_labels() -> list[str]:
    return [s.label for s in DEHAZE_MODELS.values()]


def relight_labels() -> list[str]:
    return [s.label for s in RELIGHT_MODELS.values()]


def restore_image_labels(*, has_reference: bool) -> list[str]:
    reg = RESTORE_IMAGE_WITH_REF if has_reference else RESTORE_IMAGE_NO_REF
    return _visible_labels(reg)


def restore_video_labels() -> list[str]:
    return _visible_labels(RESTORE_VIDEO_MODELS)


def restore_image_registry(*, has_reference: bool) -> dict[str, ToolSpec]:
    return RESTORE_IMAGE_WITH_REF if has_reference else RESTORE_IMAGE_NO_REF


def blown_out_labels() -> list[str]:
    return [s.label for s in BLOWN_OUT_MODELS.values()]


def reaspect_image_labels() -> list[str]:
    return [s.label for s in REASPECT_IMAGE_MODELS.values()]


def reaspect_video_labels() -> list[str]:
    return [s.label for s in REASPECT_VIDEO_MODELS.values()]


def parse_aspect_choice(label: str | None) -> str:
    """'9:16 (Vertical / Reels)' → '9:16'."""
    raw = (label or "").strip()
    if not raw:
        return "9:16"
    token = raw.split()[0].split("(")[0].strip()
    if ":" in token:
        return token
    return raw


_TOOL_ALIASES = {
    "juggernaut flux lora inpaint": "flux dev inpaint",
    "rundiffusion-fal/juggernaut-flux-lora/inpainting": "flux dev inpaint",
    "luma photon reframe": "image reframe",
    "fal-ai/luma-photon/reframe": "image reframe",
    "luma ray 2 reframe": "luma ray reframe",
    "fal-ai/luma-dream-machine/ray-2/reframe": "luma ray reframe",
}


def find_tool(label_or_key: str | None, registry: dict[str, ToolSpec]) -> ToolSpec | None:
    if not label_or_key:
        return None
    raw = label_or_key.strip().lower()
    raw = _TOOL_ALIASES.get(raw, raw)
    if raw in registry:
        return registry[raw]
    for spec in registry.values():
        if spec.label.lower() == raw or spec.key == raw:
            return spec
    return None


def build_upscale_args(spec: ToolSpec, image_url: str, upscale_factor: float = 2.0) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    args["image_url"] = image_url
    # Topaz / SeedVR use upscale_factor; Recraft often just needs image_url
    if "upscale_factor" in args or "topaz" in spec.endpoint or "seedvr" in spec.endpoint:
        args["upscale_factor"] = float(upscale_factor)
    return args


SEEDVR_FACTOR_MIN = 1.0
SEEDVR_FACTOR_MAX = 10.0
SEEDVR_TARGET_SHORT = {
    "720p": 720,
    "1080p": 1080,
    "1440p": 1440,
    "2160p": 2160,
}
SEEDVR_VIDEO_CHOICES = ["720p", "1080p", "1440p", "2160p", "1×", "1.5×", "2×", "4×"]
SEEDVR_IMAGE_CHOICES = ["720p", "1080p", "1440p", "2160p", "1×", "2×", "3×", "4×"]


def clamp_seedvr_factor(value: float | int | str | None, default: float = 2.0) -> float:
    try:
        factor = float(value) if value is not None and str(value).strip() != "" else float(default)
    except (TypeError, ValueError):
        factor = float(default)
    return max(SEEDVR_FACTOR_MIN, min(SEEDVR_FACTOR_MAX, factor))


def parse_video_upscale_target(label: str | None) -> dict[str, Any]:
    """
    Map UI target labels → API kwargs.

    Returns keys used by build_video_upscale_args:
      target_resolution (e.g. '1080p'), scale_factor (float), or empty.
    """
    raw = (label or "").strip().lower().replace("×", "x")
    if not raw:
        return {"target_resolution": "1080p"}
    compact = raw.replace(" ", "")
    if "4k" in compact or "2160" in compact:
        return {"target_resolution": "2160p"}
    if "1440" in compact or "2k" in compact:
        return {"target_resolution": "1440p"}
    if "1080" in compact:
        return {"target_resolution": "1080p"}
    if "720p" in compact or compact == "720":
        return {"target_resolution": "720p"}
    token = compact.replace("scale", "")
    if token.endswith("x"):
        token = token[:-1]
    try:
        factor = float(token)
    except ValueError:
        factor = None
    if factor is not None and factor > 0:
        return {"scale_factor": factor}
    if compact.startswith("4"):
        return {"scale_factor": 4.0}
    if compact.startswith("2"):
        return {"scale_factor": 2.0}
    return {"target_resolution": "1080p"}


def parse_seedvr_choice(
    label: str | None,
    *,
    default_mode: str = "target",
    default_factor: float = 2.0,
    default_target: str = "1080p",
) -> dict[str, Any]:
    """Map a SeedVR UI label onto upscale_mode + target_resolution or upscale_factor."""
    raw = (label or "").strip()
    if not raw:
        if default_mode == "factor":
            return {
                "upscale_mode": "factor",
                "upscale_factor": clamp_seedvr_factor(default_factor),
            }
        return {"upscale_mode": "target", "target_resolution": default_target}
    parsed = parse_video_upscale_target(raw)
    if parsed.get("scale_factor") is not None:
        return {
            "upscale_mode": "factor",
            "upscale_factor": clamp_seedvr_factor(parsed.get("scale_factor"), default_factor),
        }
    target = str(parsed.get("target_resolution") or default_target)
    if target not in SEEDVR_TARGET_SHORT:
        target = default_target
    return {"upscale_mode": "target", "target_resolution": target}


def seedvr_source_meets_target(width: int, height: int, target: str | None) -> bool:
    """True when the source short side is already at or above the named target."""
    short = min(int(width or 0), int(height or 0))
    need = SEEDVR_TARGET_SHORT.get(str(target or "").strip().lower(), 0)
    return short > 0 and need > 0 and short >= need


def apply_seedvr_target_fallback(
    args: dict[str, Any],
    width: int,
    height: int,
) -> dict[str, Any]:
    """
    Fal rejects target mode when the source is already at or above the target.

    Fall back to factor 1× (schema minimum) so same-size SeedVR2 enhancement still runs.
    """
    out = dict(args)
    if str(out.get("upscale_mode") or "") != "target":
        if out.get("upscale_mode") == "factor":
            out["upscale_factor"] = clamp_seedvr_factor(out.get("upscale_factor"), 2.0)
            out.pop("target_resolution", None)
        return out
    target = str(out.get("target_resolution") or "1080p")
    if seedvr_source_meets_target(width, height, target):
        out["upscale_mode"] = "factor"
        out["upscale_factor"] = SEEDVR_FACTOR_MIN
        out.pop("target_resolution", None)
    return out


def build_seedvr_image_args(
    spec: ToolSpec,
    image_url: str,
    factor_label: str | None = None,
) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    args["image_url"] = image_url
    choice = parse_seedvr_choice(
        factor_label,
        default_mode="factor",
        default_factor=2.0,
        default_target="1080p",
    )
    args["upscale_mode"] = choice["upscale_mode"]
    if choice["upscale_mode"] == "factor":
        args["upscale_factor"] = float(choice["upscale_factor"])
        args.pop("target_resolution", None)
    else:
        args["target_resolution"] = choice["target_resolution"]
        args.pop("upscale_factor", None)
    return args


def build_video_upscale_args(
    spec: ToolSpec,
    video_url: str,
    *,
    target_label: str | None = None,
    upscale_factor: float | None = None,
) -> dict[str, Any]:
    """Build fal args for a video upscaler endpoint."""
    args = dict(spec.extra_defaults)
    args["video_url"] = video_url
    parsed = parse_video_upscale_target(target_label)
    target_res = parsed.get("target_resolution")
    scale = parsed.get("scale_factor")
    if upscale_factor is not None:
        scale = float(upscale_factor)

    ep = spec.endpoint.lower()
    # SeedVR: upscale_mode target|factor + target_resolution | upscale_factor (1–10)
    if "seedvr" in ep:
        choice = parse_seedvr_choice(
            target_label if target_label else (str(scale) if scale is not None else None),
            default_mode="target",
            default_factor=2.0,
            default_target="1080p",
        )
        if upscale_factor is not None and (
            not target_label or parse_video_upscale_target(target_label).get("scale_factor") is not None
        ):
            choice = {
                "upscale_mode": "factor",
                "upscale_factor": clamp_seedvr_factor(upscale_factor),
            }
        args["upscale_mode"] = choice["upscale_mode"]
        if choice["upscale_mode"] == "factor":
            args["upscale_factor"] = float(choice["upscale_factor"])
            args.pop("target_resolution", None)
        else:
            res = str(choice.get("target_resolution") or target_res or "1080p")
            if res == "2k":
                res = "1440p"
            if res in ("4k", "4K"):
                res = "2160p"
            args["target_resolution"] = res
            args.pop("upscale_factor", None)
    # Bytedance: target_resolution 1080p / 2k / 4k
    elif "bytedance-upscaler" in ep or "bytedance" in ep and "upscale" in ep:
        res = str(target_res or "1080p")
        if res in ("2160p", "4k", "4K"):
            res = "4k"
        elif res in ("1440p", "2k", "2K"):
            res = "2k"
        elif res == "720p":
            res = "1080p"  # bytedance starts at 1080p
        else:
            res = "1080p"
        args["target_resolution"] = res
        args.pop("upscale_factor", None)
        args.pop("scale", None)
    # Topaz video: model (from extra_defaults) + upscale_factor
    elif "bit-depth" in ep:
        args.pop("upscale_factor", None)
        args.pop("target_resolution", None)
        args.pop("model", None)
        args.pop("scale", None)
    elif "gemini-omni-flash" in ep and "upscale" in ep:
        label = str(target_label or args.get("resolution") or "1080p").lower()
        if "4k" in label or "2160" in label:
            args["resolution"] = "4k"
        elif "720" in label:
            args["resolution"] = "720p"
        else:
            args["resolution"] = "1080p"
        args.pop("target_resolution", None)
        args.pop("upscale_factor", None)
        args.pop("scale", None)
    elif "topaz" in ep:
        factor = float(scale if scale is not None else args.get("upscale_factor") or 2.0)
        args["upscale_factor"] = max(1.0, min(4.0, factor))
        # Keep model from extra_defaults when present
        if "model" not in args:
            args["model"] = "Proteus"
        args.pop("target_resolution", None)
    # RealESRGAN fal-ai/video-upscaler: scale
    elif ep.endswith("video-upscaler") or "video-upscaler" in ep:
        args["scale"] = float(scale if scale is not None else 2.0)
        args.pop("target_resolution", None)
        args.pop("upscale_factor", None)
    else:
        if scale is not None:
            args["upscale_factor"] = float(scale)
        if target_res:
            args["target_resolution"] = target_res
    return args


def estimate_video_upscale_cost(
    spec: ToolSpec,
    *,
    target_label: str | None = None,
    duration_s: float = 8.0,
) -> float:
    """Rough pre-generate estimate for a short real-estate clip."""
    parsed = parse_video_upscale_target(target_label)
    res = str(parsed.get("target_resolution") or "")
    scale = parsed.get("scale_factor")
    dur = max(1.0, float(duration_s or 8.0))
    ep = spec.endpoint.lower()
    key = spec.key.lower()
    if spec.cost_per_second is not None and float(spec.cost_per_second) > 0:
        return max(0.05, float(spec.cost_per_second) * dur)

    if "seedvr" in ep or "seedvr" in key:
        # ~$0.001 / MP of frames; assume 30fps, common targets
        mp_per_frame = {
            "720p": 0.92,
            "1080p": 2.07,
            "1440p": 3.69,
            "2160p": 8.29,
        }.get(res, 2.07)
        if scale:
            # unknown source — ballpark from 1080p-class source; 1× stays near source size
            mp_per_frame = 2.07 * (float(scale) ** 2)
        frames = dur * 30.0
        return max(0.05, frames * mp_per_frame * 0.001)

    if "bytedance" in ep or "bytedance" in key:
        per_s = {"1080p": 0.0072, "1440p": 0.0144, "2k": 0.0144, "2160p": 0.0288, "4k": 0.0288}
        rate = per_s.get(res, 0.0072)
        if scale and float(scale) >= 3.5:
            rate = 0.0288
        elif scale and float(scale) >= 1.5:
            rate = 0.0072
        return max(0.03, rate * dur)

    if "topaz" in ep or "topaz" in key:
        # $0.01/s ≤720, $0.02 720→1080, $0.08 above 1080
        if res in ("2160p", "4k", "1440p", "2k") or (scale and float(scale) >= 3):
            rate = 0.08
        elif res in ("1080p",) or (scale and float(scale) >= 1.5):
            rate = 0.02
        else:
            rate = 0.01
        return max(0.05, rate * dur)

    if "gemini-omni-flash" in ep and "upscale" in ep:
        label = (target_label or res or "1080p").lower()
        rate = 0.1638 if ("4k" in label or "2160" in label) else 0.041
        return max(0.05, rate * dur)

    if "ltx-2.5/upscale" in ep:
        # Fal: per second of the source, by the output resolution chosen.
        label = (target_label or res or "1080p").lower()
        if "8k" in label or "4320" in label:
            rate = 1.20
        elif "4k" in label or "2160" in label:
            rate = 0.30
        else:
            rate = 0.08
        return max(0.05, rate * dur)

    if "video-upscaler" in ep or "realesrgan" in key:
        # $0.0008 / MP; assume 720p source × scale
        sc = float(scale or 2.0)
        mp = 0.92 * (sc ** 2) * dur * 30.0
        return max(0.03, mp * 0.0008)

    return float(spec.cost_estimate_usd)


def format_video_upscale_cost(
    spec: ToolSpec,
    *,
    target_label: str | None = None,
    duration_s: float = 8.0,
) -> str:
    from app.pricing import format_job_cost

    usd = estimate_video_upscale_cost(spec, target_label=target_label, duration_s=duration_s)
    dur = max(1, int(round(float(duration_s or 8.0))))
    tgt = (target_label or "").strip()
    unit = f"{dur}s" + (f" · {tgt}" if tgt else "")
    return format_job_cost(usd, unit=unit, model=spec.label)


def parse_interpolate_factor(label: str | None) -> int:
    """
    Map UI slow-mo factor → RIFE/FILM ``num_frames`` (frames inserted between).

    2× → 1 intermediate, 4× → 3 intermediates, etc.
    """
    raw = (label or "").strip().lower()
    mult = 2
    for n in (5, 4, 3, 2):
        if f"{n}×" in raw or f"{n}x" in raw or raw.startswith(str(n)):
            mult = n
            break
    # num_frames = multiplier - 1 (API inserts N frames between each pair)
    return max(1, min(4, mult - 1))


def build_video_denoise_args(
    spec: ToolSpec,
    video_url: str,
    *,
    noise: float | None = None,
    compression: float | None = None,
    recover_detail: float | None = None,
    halo: float | None = None,
    upscale_factor: float | None = None,
) -> dict[str, Any]:
    """Topaz video enhance args focused on denoise/cleanup (control-driven)."""
    args = dict(spec.extra_defaults)
    args["video_url"] = video_url
    if "model" not in args:
        args["model"] = "Artemis High Quality"
    factor = float(upscale_factor if upscale_factor is not None else args.get("upscale_factor") or 1.0)
    args["upscale_factor"] = max(1.0, min(4.0, factor))
    # Only send controls when set (API defaults vary by model)
    if noise is not None:
        args["noise"] = max(0.0, min(1.0, float(noise)))
    if compression is not None:
        args["compression"] = max(0.0, min(1.0, float(compression)))
    if recover_detail is not None:
        args["recover_detail"] = max(0.0, min(1.0, float(recover_detail)))
    if halo is not None:
        args["halo"] = max(0.0, min(1.0, float(halo)))
    return args


def estimate_video_denoise_cost(
    spec: ToolSpec,
    *,
    duration_s: float = 8.0,
    upscale_factor: float = 1.0,
) -> float:
    """Topaz pricing by output class — denoise often stays near source res (1×)."""
    dur = max(1.0, float(duration_s or 8.0))
    sc = float(upscale_factor or 1.0)
    # Same Topaz rate table as upscale; 1× ≈ ≤720p/source class → $0.01/s ballpark
    if sc >= 3.0:
        rate = 0.08
    elif sc >= 1.6:
        rate = 0.02
    else:
        rate = 0.01
    return max(0.05, rate * dur)


def format_video_denoise_cost(
    spec: ToolSpec,
    *,
    duration_s: float = 8.0,
    upscale_factor: float = 1.0,
) -> str:
    from app.pricing import format_job_cost

    usd = estimate_video_denoise_cost(
        spec, duration_s=duration_s, upscale_factor=upscale_factor
    )
    dur = max(1, int(round(float(duration_s or 8.0))))
    sc = float(upscale_factor or 1.0)
    unit = f"{dur}s · {sc:g}× Topaz"
    return format_job_cost(usd, unit=unit, model=spec.label)


def build_video_interpolate_args(
    spec: ToolSpec,
    video_url: str,
    *,
    factor_label: str | None = None,
    num_frames: int | None = None,
    use_scene_detection: bool | None = None,
    use_calculated_fps: bool = True,
    fps: int | None = None,
) -> dict[str, Any]:
    """RIFE / FILM interpolate args."""
    args = dict(spec.extra_defaults)
    args["video_url"] = video_url
    n = int(num_frames) if num_frames is not None else parse_interpolate_factor(factor_label)
    args["num_frames"] = max(1, min(4, n))
    if use_scene_detection is not None:
        args["use_scene_detection"] = bool(use_scene_detection)
    args["use_calculated_fps"] = bool(use_calculated_fps)
    if not use_calculated_fps and fps is not None:
        args["fps"] = max(1, min(60, int(fps)))
    return args


def estimate_video_interpolate_cost(
    spec: ToolSpec,
    *,
    duration_s: float = 8.0,
    factor_label: str | None = None,
) -> float:
    """Rough interpolate cost (compute scales with output length)."""
    dur = max(1.0, float(duration_s or 8.0))
    n = parse_interpolate_factor(factor_label)
    mult = n + 1  # output length ≈ source * multiplier
    key = spec.key.lower()
    # RIFE advertised ~$0.0013 / compute-s — use duration * mult * rate
    if "film" in key:
        rate = 0.004  # heavier
    else:
        rate = 0.0015
    return max(0.03, rate * dur * mult * 8.0)  # fudge compute density


def format_video_interpolate_cost(
    spec: ToolSpec,
    *,
    duration_s: float = 8.0,
    factor_label: str | None = None,
) -> str:
    from app.pricing import format_job_cost

    usd = estimate_video_interpolate_cost(
        spec, duration_s=duration_s, factor_label=factor_label
    )
    dur = max(1, int(round(float(duration_s or 8.0))))
    fac = (factor_label or "").strip() or "2×"
    # Short unit from factor label
    short = fac.split("(")[0].strip() or fac
    unit = f"{dur}s source · {short}"
    return format_job_cost(usd, unit=unit, model=spec.label)


def build_edit_args(
    spec: ToolSpec,
    image_url: str,
    prompt: str,
    *,
    strength: float | None = None,
    image_urls: list[str] | None = None,
) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    args["prompt"] = prompt
    urls = list(image_urls) if image_urls else [image_url]
    # Prefer image_urls list (nano banana / flux 2 / seedream / grok / mai) else image_url
    if any(
        k in spec.endpoint
        for k in (
            "flux-2",
            "nano-banana",
            "seedream",
            "grok-imagine-image",
            "mai-image",
        )
    ):
        args["image_urls"] = urls
    elif "codeformer" in spec.endpoint or "kontext" in spec.endpoint:
        args["image_url"] = urls[0]
    else:
        args["image_url"] = urls[0]
    # strength is applied via prompt wording for most edit tools, not API body
    _ = strength
    return args


def build_codeformer_args(
    image_url: str,
    *,
    fidelity: float = 0.7,
    upscale_factor: float = 1.0,
) -> dict[str, Any]:
    """fal-ai/codeformer: image_url + fidelity (0–1) + optional upscale."""
    fid = max(0.0, min(1.0, float(fidelity)))
    return {
        "image_url": image_url,
        "fidelity": fid,
        "upscale_factor": float(upscale_factor),
        "face_upscale": True,
    }


def build_nafnet_deblur_args(image_url: str, *, seed: int | None = None) -> dict[str, Any]:
    """fal-ai/nafnet/deblur: image_url (+ optional seed). No prompt / ref."""
    args: dict[str, Any] = {"image_url": image_url}
    if seed is not None:
        try:
            args["seed"] = int(seed)
        except (TypeError, ValueError):
            pass
    return args


SKY_PRESETS: dict[str, str] = {
    "Clear blue": (
        "Replace only the sky with a clear bright blue sky and soft white clouds. "
        "Keep the building, landscape, windows, and all non-sky elements identical. "
        "Match natural lighting on the structure; do not recolor walls or change architecture."
    ),
    "Dramatic clouds": (
        "Replace only the sky with a dramatic cloudy sky (deep blues and layered clouds). "
        "Preserve the exact building, trees, and ground. Do not alter architecture or materials."
    ),
    "Golden hour / sunset": (
        "Replace only the sky with a warm golden-hour sunset sky. Softly match ambient warmth "
        "on exterior surfaces without repainting walls. Keep all architecture identical."
    ),
    "Overcast soft": (
        "Replace only the sky with a soft overcast sky for even listing-friendly light. "
        "Do not change buildings, landscaping, or window reflections beyond subtle sky reflection."
    ),
    "Twilight": (
        "Replace only the sky with a blue-hour twilight sky. Preserve the property and landscape "
        "exactly; only the sky changes."
    ),
}


# Optional time-of-day chips for Sky (compose with preset / free text)
SKY_TIME_OF_DAY: list[str] = [
    "Match existing light",
    "Midday",
    "Golden hour",
    "Blue hour / twilight",
    "Overcast even light",
]


def sky_prompt(
    preset: str | None,
    custom: str | None,
    *,
    time_of_day: str | None = None,
) -> str:
    custom = (custom or "").strip()
    tod = (time_of_day or "").strip()
    tod_note = ""
    if tod and tod.lower() not in ("match existing light", "match existing", ""):
        tod_note = f" Time of day / lighting feel: {tod}."
    if custom:
        return (
            f"Replace only the sky: {custom}.{tod_note} "
            "Keep architecture, landscape, and all non-sky elements identical."
        )
    if preset and preset in SKY_PRESETS:
        base = SKY_PRESETS[preset]
        if tod_note:
            return f"{base.rstrip('.')}." + tod_note
        return base
    base = SKY_PRESETS["Clear blue"]
    if tod_note:
        return f"{base.rstrip('.')}." + tod_note
    return base


def cleanup_prompt(user_prompt: str | None, strength: float = 0.7) -> str:
    base = (user_prompt or "").strip()
    if not base:
        base = (
            "remove clutter and temporary objects, keep architecture "
            "and permanent fixtures"
        )
    strength_note = ""
    if strength < 0.4:
        strength_note = " Make only subtle, minimal removals."
    elif strength > 0.75:
        strength_note = " Be thorough but keep architecture, floors, and walls unchanged."
    return (
        f"{base.rstrip('.')}. "
        "Remove only the unwanted objects described. "
        "Preserve walls, floors, ceiling, windows, doors, trim, and camera framing exactly. "
        "Do not restage furniture unless asked."
        f"{strength_note}"
    )


def relight_prompt(user_prompt: str | None) -> str:
    base = (user_prompt or "").strip()
    if not base:
        base = (
            "Relight the scene with soft, even, listing-quality natural daylight through the windows"
        )
    return (
        f"{base.rstrip('.')}. "
        "Change lighting and soft shadows only. "
        "Do not move furniture, change wall color, flooring, architecture, or camera angle."
    )


DEHAZE_STRENGTH_LABELS: list[str] = [
    "Gentle",
    "Balanced",
    "Strong (default)",
    "Maximum clear air",
]


def dehaze_strength_from_label(label: str | None) -> float:
    raw = (label or "").strip().lower()
    if raw.startswith("gentle"):
        return 0.35
    if raw.startswith("balanced"):
        return 0.55
    if raw.startswith("maximum"):
        return 0.92
    return 0.82  # Strong default


def dehaze_prompt(user_prompt: str | None = None, strength: float = 0.75) -> str:
    """Strong default prompt for smoke / haze / smog removal (real estate exteriors)."""
    custom = (user_prompt or "").strip()
    if not custom:
        custom = (
            "Remove smoke, haze, smog, wildfire smoke, fog, and atmospheric murk from the scene. "
            "Restore clear air and natural color contrast"
        )
    strength_note = ""
    if strength < 0.45:
        strength_note = " Apply a gentle dehaze only; keep some atmospheric depth."
    elif strength > 0.8:
        strength_note = " Clear the air thoroughly while staying photorealistic."
    return (
        f"{custom.rstrip('.')}. "
        "Improve clarity and visibility through the atmosphere only. "
        "Do not change buildings, walls, roof, landscaping layout, windows, cars, or camera framing. "
        "Do not restage the property or invent new objects. "
        "Preserve true surface colors once haze is removed; avoid oversaturation."
        f"{strength_note}"
    )


# --- Phase 5 RE prompt defaults ---

VIDEO_CLEANUP_DEFAULT = (
    "Remove unwanted people, cars, bins, trash, and temporary clutter from this video. "
    "Preserve exact camera motion, architecture, landscaping layout, lighting, and all "
    "permanent property features. Do not restage or invent structures."
)

MIRROR_DEFAULT = (
    "Remove only the reflected person, cameraman, tripod, or equipment visible in the "
    "mirror, TV, window, or glass surface. Keep the mirror/glass frame, room geometry, "
    "wall color, fixtures, and lighting unchanged. Do not restage the room."
)

AMENITY_CHOICES: list[str] = [
    "Pool — clear water / gentle ripples",
    "Fireplace — lit, warm fire",
    "Interior lights on",
    "Landscape / path lights on",
    "Mixed amenities on",
]

AMENITY_DEFAULT = (
    "Activate the property amenity so it looks inviting and listing-ready. "
    "Only the amenity itself may change (water, flame, or lights). "
    "Preserve structure, materials, camera angle, furniture layout, and everything else."
)

MATCH_LOOK_DEFAULT = (
    "Match the overall look of the AI-edited result to the original source photograph: "
    "align white balance, contrast, exposure, saturation, and soft grade so the plate "
    "cuts in cleanly. Do not change geometry, furniture, architecture, or composition — "
    "color and tone only."
)

SEASON_CHOICES: list[str] = [
    "Spring",
    "Summer",
    "Fall / Autumn",
    "Winter",
    "Clear snow → green lawn",
    "Curb appeal boost (same season)",
]

SEASON_DEFAULT = (
    "Change season and landscape cues only (foliage, lawn, light snow, flower beds). "
    "Preserve the house, structure, windows, hardscape layout, driveways, and camera framing exactly."
)


def video_cleanup_prompt(user_prompt: str | None = None) -> str:
    base = (user_prompt or "").strip() or VIDEO_CLEANUP_DEFAULT
    return (
        f"{base.rstrip('.')}. "
        "Remove only the specified subjects. "
        "Preserve camera motion path, architecture, and permanent features."
    )


def mirror_prompt(user_prompt: str | None = None) -> str:
    base = (user_prompt or "").strip() or MIRROR_DEFAULT
    return (
        f"{base.rstrip('.')}. "
        "Edit reflections only; keep glass/mirror frame and room geometry locked."
    )


def amenity_prompt(amenity: str | None = None, user_prompt: str | None = None) -> str:
    custom = (user_prompt or "").strip()
    a = (amenity or AMENITY_CHOICES[0]).strip()
    if custom:
        core = custom
    elif "pool" in a.lower():
        core = (
            "Make the pool look active and inviting: clear clean water with gentle natural "
            "ripples and realistic reflections"
        )
    elif "fire" in a.lower():
        core = "Light the fireplace with a warm, realistic fire and soft glow on nearby surfaces"
    elif "interior" in a.lower():
        core = "Turn on warm interior lights so rooms feel lived-in and welcoming at dusk"
    elif "landscape" in a.lower() or "path" in a.lower():
        core = "Turn on landscape, path, and exterior accent lights for an evening listing look"
    else:
        core = AMENITY_DEFAULT
    return (
        f"{core.rstrip('.')}. "
        "Only the amenity state may change. "
        "Do not move walls, furniture, camera, or redesign the property."
    )


def match_look_prompt(user_prompt: str | None = None) -> str:
    base = (user_prompt or "").strip() or MATCH_LOOK_DEFAULT
    return (
        f"{base.rstrip('.')}. "
        "Tone and grade only — no geometry, layout, or content changes."
    )


def season_tool_prompt(season: str | None = None, user_prompt: str | None = None) -> str:
    custom = (user_prompt or "").strip()
    s = (season or SEASON_CHOICES[0]).strip()
    if custom:
        core = custom
    elif "snow" in s.lower() or "green" in s.lower():
        core = (
            "Clear residual snow and restore a healthy green lawn and tidy beds "
            "for curb-appeal listing photos"
        )
    elif "curb" in s.lower():
        core = (
            "Boost curb appeal: healthier lawn, neat foundation plantings, tidy beds, "
            "same season and architecture"
        )
    elif s.lower().startswith("winter"):
        core = "Convert the landscape to a clean winter look with light natural snow where appropriate"
    elif s.lower().startswith("fall"):
        core = "Convert the landscape to autumn: warm fall foliage, no structural change"
    elif s.lower().startswith("summer"):
        core = "Convert the landscape to full summer: lush green lawn and mature plantings"
    else:
        core = "Convert the landscape to spring: fresh green growth and light seasonal plantings"
    return (
        f"{core.rstrip('.')}. "
        "Change season and softscape only. "
        "Preserve house, structure, windows, hardscape layout, and camera framing."
    )


def video_sky_prompt(preset: str | None = None, user_prompt: str | None = None) -> str:
    custom = (user_prompt or "").strip()
    if custom:
        return (
            f"{custom.rstrip('.')}. "
            "Replace or enhance sky/weather only across the clip. "
            "Keep roofline, hard tree edges, building geometry, and camera motion stable."
        )
    p = (preset or "Clear blue").strip()
    return (
        f"Replace only the sky with a {p.lower()} look suitable for real-estate exteriors. "
        "Preserve architecture, roofline, trees, hardscape, and camera motion exactly. "
        "No restructuring of the property."
    )


def format_tool_cost(
    spec: ToolSpec,
    num_images: int = 1,
    *,
    mode: str | None = None,
    duration_s: float | None = None,
) -> str:
    """
    Tool cost estimate.

    Still: per-image (or batch). V2V: rate × duration — never “1 image” on video.
    """
    from app.pricing import format_job_cost

    cat = (spec.category or "").lower()
    mode_l = (mode or "").strip().lower()
    cps = getattr(spec, "cost_per_second", None)
    # Explicit still mode always "1 image"; video mode always duration-based
    want_video_cost = mode_l in ("video", "v2v") or (
        mode_l not in ("image", "still")
        and cps is not None
        and (
            "v2v" in (spec.key or "").lower()
            or "video-to-video" in (spec.endpoint or "").lower()
        )
    )
    if want_video_cost:
        secs = float(duration_s) if duration_s and duration_s > 0 else 5.0
        if cps is not None and float(cps) > 0:
            amount = float(cps) * secs
        else:
            # Flat estimate assumed for ~5s ballpark
            amount = float(spec.cost_estimate_usd) * (secs / 5.0)
        dur_txt = f"{secs:.0f}" if abs(secs - round(secs)) < 1e-6 else f"{secs:.1f}"
        unit = f"{dur_txt}s"
        if duration_s is None or duration_s <= 0:
            unit = f"{dur_txt}s · duration unknown"
        return format_job_cost(round(max(0.05, amount), 3), unit=unit, model=spec.label)

    n = max(1, int(num_images or 1))
    max_n = max(1, int(getattr(spec, "max_num_images", 1) or 1))
    if cat == "inpaint" and max_n > 1:
        n = min(n, max_n)
        amount = float(spec.cost_estimate_usd) * n
        unit = f"{n} image" if n == 1 else f"{n} images"
        return format_job_cost(amount, unit=unit, model=spec.label)
    unit = "1 job"
    if cat in (
        "upscale",
        "cleanup",
        "sky",
        "dehaze",
        "relight",
        "restore",
        "blownout",
        "reaspect",
        "mirror",
        "amenity",
        "season",
        "match_look",
        "inpaint",
    ):
        unit = "1 image"
    return format_job_cost(float(spec.cost_estimate_usd), unit=unit, model=spec.label)


BLOWN_OUT_INTENSITY_LABELS: list[str] = [
    "Gentle",
    "Balanced (default)",
    "Strong recovery",
]


def blown_out_strength_from_label(label: str | None) -> float:
    raw = (label or "").strip().lower()
    if raw.startswith("gentle"):
        return 0.4
    if raw.startswith("strong"):
        return 0.9
    return 0.75


def blown_out_prompt(
    user_prompt: str | None = None,
    *,
    strength: float = 0.75,
    windows_only: bool = True,
) -> str:
    custom = (user_prompt or "").strip()
    base = custom if custom else BLOWN_OUT_PROMPT_CORE
    if strength < 0.4:
        strength_note = " Apply a gentle exposure recovery only."
    elif strength > 0.8:
        strength_note = " Recover as much exterior detail as possible while staying photoreal."
    else:
        strength_note = ""
    scope = (
        " Only the overexposed window glass/exterior view may change; "
        "keep the full interior identical."
        if windows_only
        else " Prefer recovering blown highlights; minimize changes outside those regions."
    )
    if custom and custom.rstrip(".") == BLOWN_OUT_PROMPT_CORE.rstrip("."):
        return f"{BLOWN_OUT_PROMPT_CORE}{scope}{strength_note}"
    if custom:
        return f"{base.rstrip('.')}.{scope}{strength_note}"
    return f"{BLOWN_OUT_PROMPT_CORE}{scope}{strength_note}"


def reaspect_prompt(
    user_prompt: str | None = None,
    *,
    aspect_ratio: str = "9:16",
    mode: str = "image",
) -> str:
    custom = (user_prompt or "").strip()
    ar = parse_aspect_choice(aspect_ratio)
    mode_bit = (
        "video frames consistently across the clip"
        if mode == "video"
        else "the image"
    )
    if custom and "aspect" in custom.lower():
        return custom
    if custom:
        return (
            f"{custom.rstrip('.')}. Target aspect ratio {ar}. "
            f"Preserve subject and composition on {mode_bit}; "
            "extend edges coherently only as needed."
        )
    return (
        f"{REASPECT_PROMPT_CORE} "
        f"Target aspect ratio: {ar}."
    )


def restore_prompt(
    user_prompt: str | None = None,
    *,
    has_reference: bool = False,
    strength: float = 0.75,
    mode: str = "image",
) -> str:
    """
    Auto-built restore prompt. User text replaces or extends the core when provided.

    Soft source is always the primary subject; reference (if any) is identity-only.
    """
    custom = (user_prompt or "").strip()
    base = custom if custom else RESTORE_PROMPT_CORE

    # Strength wording for prompt-based models (CodeFormer uses API fidelity instead)
    if strength < 0.4:
        strength_note = " Apply a gentle restore only; keep natural softness where appropriate."
    elif strength > 0.8:
        strength_note = " Restore facial detail thoroughly while staying photorealistic."
    else:
        strength_note = ""

    ref_block = ""
    if has_reference:
        if mode == "video":
            ref_block = (
                " The soft source video is the clip to restore. "
                "Use the reference still only for the subject's exact face identity and features "
                "(@Image1 when available). Do not replace body pose, clothing, camera motion, "
                "or background from the reference."
            )
        else:
            ref_block = (
                " Image 1 is the soft/out-of-focus source to restore. "
                "Image 2 is a sharp reference of the same person — match that exact identity "
                "and facial features only. Do not copy pose, body, clothing, or background "
                "from the reference."
            )
    else:
        ref_block = (
            " Restore the existing subject's face and detail from the source only; "
            "do not invent a different person."
        )

    lock = (
        " Restore sharpness and facial detail only. "
        "Do not change pose, body proportions, clothing, styling, lighting geometry, "
        "or background layout."
    )
    if mode == "video":
        lock += " Preserve camera movement and temporal consistency across frames."

    # Avoid double-pasting the core if the user already left it as the field value
    if custom and custom.rstrip(".") == RESTORE_PROMPT_CORE.rstrip("."):
        return f"{RESTORE_PROMPT_CORE}{ref_block}{lock}{strength_note}"

    if custom:
        return f"{base.rstrip('.')}.{ref_block}{lock}{strength_note}"
    return f"{RESTORE_PROMPT_CORE}{ref_block}{lock}{strength_note}"
