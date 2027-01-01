"""
Phase 2 curated models. Specs follow live fal OpenAPI (api.fal.ai/v1/models
?expand=openapi-3.0), checked December 2026. Dollar figures are the price
lines on fal.ai/models/<id> the same day (the pricing API needs a key).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

FLUX31_IMAGE_ASPECTS = (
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
FLUX31_IMAGE_RES = ("1k", "2k", "4k")
FLUX31_VIDEO_ASPECTS = (
    "auto",
    "21:9",
    "2:1",
    "16:9",
    "4:3",
    "1:1",
    "3:4",
    "9:16",
    "9:21",
)
FLUX31_VIDEO_RES = ("720p", "1080p", "1440p", "2160p")
FLUX31_VIDEO_DUR = ("auto",) + tuple(str(n) for n in range(5, 21))

NANO3_ASPECTS = (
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
NANO3_RES = ("1K", "2K", "4K", "8K")

KLING_ASPECTS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")
KLING_RES = ("720p", "1080p", "4k")
KLING_DUR = ("3", "5", "8", "10", "15", "20", "30")
KLING_FLASH_DUR = ("3", "5", "8", "10", "15", "20")

HAPPY_ASPECTS = ("adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16")
HAPPY_RES = ("480p", "720p", "1080p")
# Non-US Prime only. "4k hdr" is a UI token: the payload sends resolution=4k and hdr=true.
HAPPY_PRIME_RES = ("480p", "720p", "1080p", "4k", "4k hdr")
HAPPY_DUR = ("5", "8", "10", "15", "30", "45")

SEEDANCE26_DUR = ("auto",) + tuple(str(n) for n in range(4, 31))
SEEDANCE26_ASPECTS = ("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16")
SEEDANCE26_RES = ("720p", "1080p", "4k")
SEEDANCE26_FLASH_RES = ("720p", "1080p")

MISCHIEF2_DUR = ("5", "10", "15")
MISCHIEF1_DUR = ("3", "5")
H3_MAX_LOOP_DUR = ("2.125", "4.25", "6.375", "8.5", "10.625", "12.75")
H3_MAX_LOOP_RES = ("480P", "768P", "1080P")

MUSE_VIDEO_ASPECTS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")
MUSE_VIDEO_DUR = tuple(str(n) for n in range(4, 31))

PIXVERSE_V7_RES = ("480p", "720p", "1080p", "2k")
PIXVERSE_V7_DUR = ("3", "5", "8", "10", "15", "20", "30", "45", "60")
PIXVERSE_V7_ASPECTS = ("16:9", "4:3", "3:2", "21:9", "1:1", "9:16", "3:4", "2:3")

KLING45_DUR = ("3", "5", "8", "10", "15", "20", "30", "45")
KLING45_RES = ("480p", "1080p")
KLING45_ASPECTS = ("auto", "16:9", "9:16", "1:1", "4:3", "3:4", "21:9")

KREA2_I2I_ASPECTS = (
    "Match source",
    "1:1",
    "4:3",
    "3:2",
    "16:9",
    "2.35:1",
    "4:5",
    "3:4",
    "2:3",
    "9:16",
)
KREA2_I2I_API_ASPECTS = (
    "1:1",
    "4:3",
    "3:2",
    "16:9",
    "2.35:1",
    "4:5",
    "3:4",
    "2:3",
    "9:16",
)

MUSE_IMAGE2_SIZES = (
    "landscape_16_9",
    "landscape_4_3",
    "square_hd",
    "square",
    "portrait_4_3",
    "portrait_16_9",
)

GEMINI_ASPECTS = ("16:9", "9:16")
GEMINI_RES = ("360p", "720p", "1080p", "4k")
GEMINI_DUR = ("4", "6", "8", "10", "15")

SEEDREAM55_SIZES = (
    "auto_2K",
    "auto_1.5K",
    "auto_1K",
    "landscape_16_9",
    "landscape_4_3",
    "portrait_16_9",
    "portrait_4_3",
    "square_hd",
    "square",
)

GPT26_SIZES = (
    "auto",
    "landscape_16_9",
    "landscape_4_3",
    "square_hd",
    "square",
    "portrait_4_3",
    "portrait_16_9",
)
GPT26_QUALITY = ("auto", "low", "medium", "high", "xhigh", "max")

SEEDANCE_FLASH_DUR = (
    "auto",
    "5",
    "8",
    "10",
    "15",
)
SEEDANCE_FLASH_ASPECTS = ("auto", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16")

# Published fal rates, 10 Dec 2026. Applied onto the specs below so a duration
# or resolution change moves the estimate. cost_estimate_usd is the default
# job (used only if a per-second rate is missing).
_LIVE_COST: dict[str, dict[str, Any]] = {
    "blackforestlabs/flux-3.1/text-to-image": {
        "cost_estimate_usd": 0.03,
        "still_cost_by_resolution": {"1k": 0.03, "2k": 0.06, "4k": 0.28},
    },
    "blackforestlabs/flux-3.1/fast/text-to-image": {
        "cost_estimate_usd": 0.015,
        "still_cost_by_resolution": {"1k": 0.015, "2k": 0.04, "4k": 0.11},
    },
    "bria/fibo-2/generate": {
        "cost_estimate_usd": 0.04,
        "still_cost_by_resolution": {"1k": 0.04, "2k": 0.06},
    },
    "bytedance/seedream/v5.5/text-to-image": {
        "cost_estimate_usd": 0.0525,
        "still_cost_by_resolution": {
            "auto_1k": 0.03,
            "auto_1.5k": 0.03,
            "auto_2k": 0.0525,
        },
    },
    "blackforestlabs/flux-3.1/text-to-video": {
        "cost_estimate_usd": 0.96,
        "cost_per_second": 0.12,
        "cost_per_second_by_resolution": {
            "720p": 0.12, "1080p": 0.22, "1440p": 0.28, "2160p": 0.41, "4k": 0.41,
        },
    },
    "blackforestlabs/flux-3.1/image-to-video": {
        "cost_estimate_usd": 0.96,
        "cost_per_second": 0.12,
        "cost_per_second_by_resolution": {
            "720p": 0.12, "1080p": 0.22, "1440p": 0.28, "2160p": 0.41, "4k": 0.41,
        },
    },
    "blackforestlabs/flux-3.1/reference-to-video": {
        "cost_estimate_usd": 1.04,
        "cost_per_second": 0.13,
        "cost_per_second_by_resolution": {
            "720p": 0.13, "1080p": 0.23, "1440p": 0.30, "2160p": 0.44, "4k": 0.44,
        },
    },
    "kling/v4/text-to-video": {
        "cost_estimate_usd": 1.175,
        "cost_per_second": 0.235,
        "cost_per_second_by_resolution": {"720p": 0.157, "1080p": 0.235, "4k": 0.549},
    },
    "kling/v4/image-to-video": {
        "cost_estimate_usd": 1.175,
        "cost_per_second": 0.235,
        "cost_per_second_by_resolution": {"720p": 0.157, "1080p": 0.235, "4k": 0.549},
    },
    "kling/v4/reference-to-video": {
        "cost_estimate_usd": 1.175,
        "cost_per_second": 0.235,
        "cost_per_second_by_resolution": {"720p": 0.157, "1080p": 0.235, "4k": 0.549},
    },
    "kling/v4/flash/text-to-video": {
        "cost_estimate_usd": 0.47,
        "cost_per_second": 0.094,
        "cost_per_second_by_resolution": {"720p": 0.094},
    },
    "kling/v4/flash/image-to-video": {
        "cost_estimate_usd": 0.47,
        "cost_per_second": 0.094,
        "cost_per_second_by_resolution": {"720p": 0.094},
    },
    "kling/v4/flash/reference-to-video": {
        "cost_estimate_usd": 0.47,
        "cost_per_second": 0.094,
        "cost_per_second_by_resolution": {"720p": 0.094},
    },
    "kling/v4/video-to-video/edit": {
        "cost_estimate_usd": 1.41,
        "cost_per_second": 0.141,
        "cost_per_second_by_resolution": {"720p": 0.094, "1080p": 0.141, "4k": 0.329},
        "bill_input_like_output": True,
    },
    "kling/v4/flash/video-to-video": {
        "cost_estimate_usd": 0.63,
        "cost_per_second": 0.063,
        "cost_per_second_by_resolution": {"720p": 0.063},
        "bill_input_like_output": True,
    },
    "google/gemini-omni-flash/v1.2/text-to-video": {
        "cost_estimate_usd": 0.655,
        "cost_per_second": 0.0819,
        "cost_per_second_by_resolution": {
            "360p": 0.0273, "720p": 0.0819, "1080p": 0.1229, "4k": 0.2457,
        },
    },
    "google/gemini-omni-flash/v1.2/image-to-video": {
        "cost_estimate_usd": 0.655,
        "cost_per_second": 0.0819,
        "cost_per_second_by_resolution": {
            "360p": 0.0273, "720p": 0.0819, "1080p": 0.1229, "4k": 0.2457,
        },
    },
    "google/gemini-omni-flash/v1.2/reference-to-video": {
        "cost_estimate_usd": 0.655,
        "cost_per_second": 0.0819,
        "cost_per_second_by_resolution": {
            "360p": 0.0273, "720p": 0.0819, "1080p": 0.1229, "4k": 0.2457,
        },
    },
    "google/gemini-omni-flash/v1.2/edit": {
        "cost_estimate_usd": 0.41,
        "cost_per_second": 0.0819,
        "cost_per_second_by_resolution": {
            "360p": 0.0273, "720p": 0.0819, "1080p": 0.1229, "4k": 0.2457,
        },
    },
    "google/gemini-omni-flash/v1.2/extend": {
        "cost_estimate_usd": 0.655,
        "cost_per_second": 0.0819,
        "cost_per_second_by_resolution": {
            "360p": 0.0273, "720p": 0.0819, "1080p": 0.1229, "4k": 0.2457,
        },
    },
    "google/gemini-omni-flash/v1.2/upscale": {
        "cost_estimate_usd": 0.205,
        "cost_per_second": 0.041,
        "cost_per_second_by_resolution": {
            "720p": 0.041, "1080p": 0.041, "4k": 0.1638,
        },
    },
    "alibaba/happy-wan/us/prime/text-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {"480p": 0.068, "720p": 0.14, "1080p": 0.28},
    },
    "alibaba/happy-wan/us/prime/image-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {"480p": 0.068, "720p": 0.14, "1080p": 0.28},
    },
    "alibaba/happy-wan/us/prime/reference-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {"480p": 0.068, "720p": 0.14, "1080p": 0.28},
    },
    "alibaba/happy-wan/us/prime/extend-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {"480p": 0.068, "720p": 0.14, "1080p": 0.28},
    },
    "alibaba/happy-wan/prime/extend-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {
            "480p": 0.068, "720p": 0.14, "1080p": 0.28, "4k": 0.51, "4k hdr": 0.59,
        },
    },
    "alibaba/happy-wan/prime/text-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {
            "480p": 0.068, "720p": 0.14, "1080p": 0.28, "4k": 0.51, "4k hdr": 0.59,
        },
    },
    "alibaba/happy-wan/prime/image-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {
            "480p": 0.068, "720p": 0.14, "1080p": 0.28, "4k": 0.51, "4k hdr": 0.59,
        },
    },
    "alibaba/happy-wan/prime/reference-to-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {
            "480p": 0.068, "720p": 0.14, "1080p": 0.28, "4k": 0.51, "4k hdr": 0.59,
        },
    },
    # Edit bills output + source (and extra reference video) seconds.
    # Default 5s estimate uses output only; /estimate adds the source when probed.
    "alibaba/happy-wan/prime/edit-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {
            "480p": 0.068, "720p": 0.14, "1080p": 0.28, "4k": 0.51, "4k hdr": 0.59,
        },
        "input_cost_per_second_by_resolution": {
            "480p": 0.0408, "720p": 0.084, "1080p": 0.168, "4k": 0.31, "4k hdr": 0.31,
        },
    },
    "alibaba/happy-wan/us/prime/edit-video": {
        "cost_estimate_usd": 1.40,
        "cost_per_second": 0.28,
        "cost_per_second_by_resolution": {"480p": 0.068, "720p": 0.14, "1080p": 0.28},
        "input_cost_per_second_by_resolution": {
            "480p": 0.0408, "720p": 0.084, "1080p": 0.168,
        },
    },
    "bytedance/seedance-2.6/text-to-video": {"cost_estimate_usd": 2.441, "cost_per_second": 0.488},
    "bytedance/seedance-2.6/image-to-video": {"cost_estimate_usd": 2.441, "cost_per_second": 0.488},
    "bytedance/seedance-2.6/reference-to-video": {"cost_estimate_usd": 2.441, "cost_per_second": 0.488},
    "meta/muse-video-2/text-to-video": {"cost_estimate_usd": 0.40, "cost_per_second": 0.08},
    "meta/muse-video-2/image-to-video": {"cost_estimate_usd": 0.40, "cost_per_second": 0.08},
    "meta/muse-video-2/reference-to-video": {"cost_estimate_usd": 0.40, "cost_per_second": 0.08},
    "meta/muse-video-2/continue-video": {
        "cost_estimate_usd": 0.80,
        "cost_per_second": 0.08,
        "input_cost_per_second": 0.08,
    },
    "meta/muse-video-2/video-to-video": {
        "cost_estimate_usd": 0.80,
        "cost_per_second": 0.08,
        "input_cost_per_second": 0.08,
    },
    "meta/muse-image-2": {"cost_estimate_usd": 0.01, "still_cost_by_resolution": {}},
    "pixverse/v7/text-to-video": {
        "cost_estimate_usd": 0.355,
        "cost_per_second": 0.07104,
        "cost_per_second_by_resolution": {
            "480p": 0.03552, "720p": 0.07104, "1080p": 0.14208, "2k": 0.26640,
        },
    },
    "pixverse/v7/image-to-video": {
        "cost_estimate_usd": 0.355,
        "cost_per_second": 0.07104,
        "cost_per_second_by_resolution": {
            "480p": 0.03552, "720p": 0.07104, "1080p": 0.14208, "2k": 0.26640,
        },
    },
    "pixverse/v7/reference-to-video": {
        "cost_estimate_usd": 0.355,
        "cost_per_second": 0.07104,
        "cost_per_second_by_resolution": {
            "480p": 0.03552, "720p": 0.07104, "1080p": 0.14208, "2k": 0.26640,
        },
    },
    "kling/v4.5-preview/text-to-video": {
        "cost_estimate_usd": 0.985,
        "cost_per_second": 0.197,
        "cost_per_second_by_resolution": {"480p": 0.049, "1080p": 0.197},
    },
    "kling/v4.5-preview/image-to-video": {
        "cost_estimate_usd": 0.985,
        "cost_per_second": 0.197,
        "cost_per_second_by_resolution": {"480p": 0.049, "1080p": 0.197},
    },
    "lightricks/ltx-2.5/layout-to-render": {"cost_estimate_usd": 1.00, "cost_per_second": 0.20},
    "descript/lipsync/v2.5": {"cost_estimate_usd": 0.40, "cost_per_second": 0.08},
    "minimax/h3-max/camera-controls": {
        "cost_estimate_usd": 0.40,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {"480p": 0.05, "768p": 0.08, "1080p": 0.16},
    },
    "minimax/h3-max/relight": {
        "cost_estimate_usd": 0.40,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {
            "480p": 0.05, "768p": 0.08, "1080p": 0.16, "2k": 0.32,
        },
    },
    "minimax/h3-max/reframe-video": {
        "cost_estimate_usd": 0.40,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {"480p": 0.05, "768p": 0.08, "1080p": 0.16},
    },
    "bytedance/seedance-2.6/flash/text-to-video": {"cost_estimate_usd": 1.015, "cost_per_second": 0.203},
    "bytedance/seedance-2.6/flash/image-to-video": {"cost_estimate_usd": 1.015, "cost_per_second": 0.203},
    "bytedance/seedance-2.6/flash/reference-to-video": {"cost_estimate_usd": 1.015, "cost_per_second": 0.203},
    "kling/v4.5-preview/reference-to-video": {
        "cost_estimate_usd": 1.23,
        "cost_per_second": 0.246,
        "cost_per_second_by_resolution": {"480p": 0.066, "1080p": 0.246},
    },
    "tbc/mischief/mischief-2/image-to-video": {
        "cost_estimate_usd": 0.10,
        "cost_per_second": 0.02,
    },
    "tbc/mischief/mischief-1/image-to-video": {
        "cost_estimate_usd": 0.05,
        "cost_per_second": 0.01,
        "cost_per_second_by_resolution": {"480p": 0.005, "720p": 0.01},
    },
    "minimax/h3-max/text-to-video/loop": {
        "cost_estimate_usd": 0.68,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {"480p": 0.05, "768p": 0.08, "1080p": 0.16},
    },
    "minimax/h3-max/image-to-video/loop": {
        "cost_estimate_usd": 0.68,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {"480p": 0.05, "768p": 0.08, "1080p": 0.16},
    },
    "speridlabs/iris360-dev": {"cost_estimate_usd": 0.15, "still_cost_by_resolution": {}},
    "ideogram/v4.6/layerize": {"cost_estimate_usd": 0.13},
    "krea/v2/large/image-to-image": {
        "cost_estimate_usd": 0.06,
        "still_cost_by_resolution": {},
    },
    "krea/v2/medium/image-to-image": {
        "cost_estimate_usd": 0.03,
        "still_cost_by_resolution": {},
    },
    "krea/v2/medium/turbo/image-to-image": {
        "cost_estimate_usd": 0.015,
        "still_cost_by_resolution": {},
    },
    "lightricks/ltx-2.5/reframe": {
        "cost_estimate_usd": 1.00,
        "cost_per_second": 0.20,
        "cost_per_second_by_resolution": {"720p": 0.10, "1080p": 0.20},
    },
    "lightricks/ltx-2.5/upscale": {
        "cost_estimate_usd": 0.40,
        "cost_per_second": 0.08,
        "cost_per_second_by_resolution": {"1080p": 0.08, "4k": 0.30, "8k": 1.20},
    },
    "lightricks/ltx-2.5/hdr": {
        "cost_estimate_usd": 1.00,
        "cost_per_second": 0.20,
        "default_resolution": "1080p",
        "cost_per_second_by_resolution": {"1080p": 0.20, "1440p": 0.40, "2160p": 0.80},
    },
    "lightricks/ltx-2.5/compositing": {
        "cost_estimate_usd": 2.00,
        "cost_per_second": 0.40,
        "default_resolution": "1080p",
        "cost_per_second_by_resolution": {
            "720p": 0.20, "1080p": 0.40, "1440p": 0.80, "2160p": 1.60,
        },
    },
    "lightricks/ltx-2.5/alpha-gen": {
        "cost_estimate_usd": 0.50,
        "cost_per_second": 0.10,
        "default_resolution": "1080p",
        "cost_per_second_by_resolution": {"1080p": 0.10, "1440p": 0.25, "2160p": 1.00},
    },
}


def install_vision_models(
    t2i: dict[str, Any],
    i2i: dict[str, Any],
    r2i: dict[str, Any],
    t2v: dict[str, Any],
    i2v: dict[str, Any],
    r2v: dict[str, Any],
    v2v: dict[str, Any],
    bridge: dict[str, Any],
    extend: dict[str, Any],
) -> None:
    from app.vision_registry import VisionModelSpec

    def put(bucket: dict[str, Any], spec: Any) -> None:
        live = _LIVE_COST.get(spec.endpoint)
        if live:
            spec = replace(spec, **live)
        bucket.setdefault(spec.key, spec)

    def still(**kwargs: Any) -> Any:
        base: dict[str, Any] = dict(
            mode="text_to_image",
            cost_estimate_usd=0.05,
            duration_choices=(),
            default_duration="",
            supports_audio=False,
            supports_negative=False,
            max_num_images=1,
        )
        base.update(kwargs)
        return VisionModelSpec(**base)

    def vid(**kwargs: Any) -> Any:
        base = dict(
            cost_estimate_usd=0.40,
            supports_negative=False,
            supports_audio=False,
            duration_param="duration",
            duration_as_int=True,
            duration_choices=("5", "8", "10"),
            default_duration="5",
            aspect_choices=("16:9", "9:16"),
            default_aspect="16:9",
            resolution_choices=("720p", "1080p"),
            default_resolution="720p",
        )
        base.update(kwargs)
        return VisionModelSpec(**base)

    put(
        t2i,
        still(
            key="flux 3.1 t2i",
            label="FLUX 3.1 · Text→Image",
            endpoint="blackforestlabs/flux-3.1/text-to-image",
            cost_estimate_usd=0.05,
            notes=(
                "Best for a new still when you want the current Flux image model. "
                "aspect_ratio includes auto; resolution is 1k, 2k, or 4k. "
                "Planning estimate only — fal bills the live meter."
            ),
            aspect_choices=FLUX31_IMAGE_ASPECTS,
            default_aspect="auto",
            resolution_choices=FLUX31_IMAGE_RES,
            default_resolution="1k",
            extra_defaults={"output_format": "jpeg", "safety_tolerance": 2},
        ),
    )
    put(
        t2i,
        still(
            key="flux 3.1 fast t2i",
            label="FLUX 3.1 Fast · Text→Image",
            endpoint="blackforestlabs/flux-3.1/fast/text-to-image",
            cost_estimate_usd=0.03,
            notes=(
                "Best for a quicker, cheaper Flux 3.1 still. Same aspect and "
                "1k/2k/4k resolution choices as FLUX 3.1."
            ),
            aspect_choices=FLUX31_IMAGE_ASPECTS,
            default_aspect="auto",
            resolution_choices=FLUX31_IMAGE_RES,
            default_resolution="1k",
            extra_defaults={"output_format": "jpeg", "safety_tolerance": 2},
        ),
    )
    put(
        t2i,
        still(
            key="nano banana 3 t2i",
            label="Nano Banana 3 · Text→Image",
            endpoint="google/nano-banana-3",
            cost_estimate_usd=0.08,
            notes=(
                "Best for prompt-faithful stills, including wide 4:1 / 8:1 frames. "
                "Resolution 1K–8K. Up to 4 images."
            ),
            aspect_choices=NANO3_ASPECTS,
            default_aspect="16:9",
            resolution_choices=NANO3_RES,
            default_resolution="1K",
            max_num_images=4,
            extra_defaults={"num_images": 1, "output_format": "png", "safety_tolerance": "4"},
        ),
    )
    put(
        t2i,
        still(
            key="seedream 5.5 t2i",
            label="Seedream 5.5 · Text→Image",
            endpoint="bytedance/seedream/v5.5/text-to-image",
            cost_estimate_usd=0.06,
            notes=(
                "Best for listing-detail stills on the current Seedream. "
                "image_size is auto_2K by default (also auto_1K, auto_1.5K, and the usual presets). "
                "No auto_4K on this model."
            ),
            aspect_choices=SEEDREAM55_SIZES,
            default_aspect="auto_2K",
            resolution_choices=(),
            default_resolution="",
            max_num_images=4,
            extra_defaults={"num_images": 1, "output_format": "png", "enable_safety_checker": True},
        ),
    )
    put(
        t2i,
        still(
            key="gpt image 2.6 flare t2i",
            label="GPT Image 2.6 Flare · Text→Image",
            endpoint="openai/gpt-image-2.6/flare/text-to-image",
            cost_estimate_usd=0.24,
            notes=(
                "Best when you want GPT Image speed plus quality. "
                "image_size presets include auto; quality runs auto through max."
            ),
            aspect_choices=GPT26_SIZES,
            default_aspect="landscape_16_9",
            resolution_choices=GPT26_QUALITY,
            default_resolution="high",
            max_num_images=4,
            extra_defaults={"num_images": 1, "output_format": "png", "background": "auto"},
        ),
    )
    put(
        t2i,
        still(
            key="gpt image 2.6 sunburst t2i",
            label="GPT Image 2.6 Sunburst · Text→Image",
            endpoint="openai/gpt-image-2.6/sunburst/text-to-image",
            cost_estimate_usd=0.24,
            notes=(
                "Best for a precise GPT Image still you may edit again. "
                "Same size and quality choices as Flare."
            ),
            aspect_choices=GPT26_SIZES,
            default_aspect="landscape_16_9",
            resolution_choices=GPT26_QUALITY,
            default_resolution="high",
            max_num_images=4,
            extra_defaults={"num_images": 1, "output_format": "png", "background": "auto"},
        ),
    )
    put(
        t2i,
        still(
            key="fibo 2 t2i",
            label="Fibo 2 · Text→Image",
            endpoint="bria/fibo-2/generate",
            cost_estimate_usd=0.04,
            notes=(
                "Best for a licensed commercial still. aspect_ratio plus resolution 1K or 2K. "
                "Prompt is optional on fal; this app still sends yours."
            ),
            aspect_choices=(
                "1:1",
                "16:9",
                "9:16",
                "4:3",
                "3:4",
                "3:2",
                "2:3",
                "21:9",
                "9:21",
            ),
            default_aspect="16:9",
            resolution_choices=("1K", "2K"),
            default_resolution="1K",
            extra_defaults={},
        ),
    )
    put(
        t2i,
        still(
            key="nano banana 3 svg",
            label="Nano Banana 3 · SVG Layering",
            endpoint="google/nano-banana-3/svg-layering",
            cost_estimate_usd=0.08,
            notes=(
                "Builds a layered SVG from a prompt, plus a flat PNG preview. "
                "Optional reference stills (up to 14) and thinking level are on this card. "
                "Resolve gets the PNG preview — it cannot import the SVG. Resolution 1K–8K. "
                "About $0.08 at 1K; 2K, 4K, and 8K cost more."
            ),
            aspect_choices=NANO3_ASPECTS,
            default_aspect="1:1",
            resolution_choices=NANO3_RES,
            default_resolution="1K",
            max_refs=14,
            extra_defaults={"safety_tolerance": "4", "thinking_level": "medium"},
        ),
    )

    put(
        t2v,
        vid(
            key="flux 3.1 t2v",
            label="FLUX 3.1 · Text→Video",
            mode="text_to_video",
            endpoint="blackforestlabs/flux-3.1/text-to-video",
            cost_estimate_usd=1.20,
            notes=(
                "Best for a Flux clip with sound, 720p–4K, 5–20s or auto. "
                "Audio is part of the model (no separate audio switch)."
            ),
            duration_choices=FLUX31_VIDEO_DUR,
            default_duration="auto",
            aspect_choices=FLUX31_VIDEO_ASPECTS,
            default_aspect="auto",
            resolution_choices=FLUX31_VIDEO_RES,
            default_resolution="720p",
            native_stereo_audio=True,
            extra_defaults={"safety_tolerance": 2},
        ),
    )
    put(
        t2v,
        vid(
            key="kling v4 t2v",
            label="Kling 4.0 · Text→Video",
            mode="text_to_video",
            endpoint="kling/v4/text-to-video",
            cost_estimate_usd=0.70,
            notes=(
                "Best for a Kling 4.0 text clip. Duration 3–30s (picker shows the usual lengths). "
                "Resolution 720p, 1080p, or 4k. Default 1080p, 5s."
            ),
            duration_choices=KLING_DUR,
            default_duration="5",
            aspect_choices=KLING_ASPECTS,
            default_aspect="16:9",
            resolution_choices=KLING_RES,
            default_resolution="1080p",
        ),
    )
    put(
        t2v,
        vid(
            key="kling v4 flash t2v",
            label="Kling 4.0 Flash · Text→Video",
            mode="text_to_video",
            endpoint="kling/v4/flash/text-to-video",
            cost_estimate_usd=0.25,
            notes=(
                "Cheaper Kling 4.0 text clip. Flash is 720p only, 3–20 seconds."
            ),
            duration_choices=KLING_FLASH_DUR,
            default_duration="5",
            aspect_choices=KLING_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
        ),
    )
    put(
        t2v,
        vid(
            key="gemini omni 1.2 t2v",
            label="Gemini Omni Flash 1.2 · Text→Video",
            mode="text_to_video",
            endpoint="google/gemini-omni-flash/v1.2/text-to-video",
            cost_estimate_usd=0.50,
            notes=(
                "Best current Gemini Omni text clip. 16:9 or 9:16, 360p–4k, 3–15 seconds. "
                "Default 8s at 720p."
            ),
            duration_choices=GEMINI_DUR,
            default_duration="8",
            aspect_choices=GEMINI_ASPECTS,
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )
    put(
        t2v,
        vid(
            key="happy wan us prime t2v",
            label="Happy Wan US Prime · Text→Video",
            mode="text_to_video",
            endpoint="alibaba/happy-wan/us/prime/text-to-video",
            cost_estimate_usd=0.80,
            notes=(
                "Best current Wan text clip (US Prime). Resolution 480p/720p/1080p, "
                "aspect includes adaptive. Audio is on by default. Duration is seconds; "
                "leave the usual 5/8/10, or use All Fal models for another length."
            ),
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        t2v,
        vid(
            key="seedance 2.5 flash t2v",
            label="Seedance 2.5 Flash · Text→Video",
            mode="text_to_video",
            endpoint="bytedance/seedance-2.5/flash/text-to-video",
            cost_estimate_usd=0.40,
            notes=(
                "Cheaper Seedance 2.5 text clip. 480p or 720p, duration auto or 4–30s "
                "(picker shows the usual lengths). Audio switch maps to generate_audio."
            ),
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE_FLASH_DUR,
            default_duration="auto",
            aspect_choices=SEEDANCE_FLASH_ASPECTS,
            default_aspect="auto",
            resolution_choices=("480p", "720p"),
            default_resolution="720p",
        ),
    )

    put(
        i2v,
        vid(
            key="flux 3.1 i2v",
            label="FLUX 3.1 · Image→Video",
            mode="image_to_video",
            endpoint="blackforestlabs/flux-3.1/image-to-video",
            cost_estimate_usd=1.20,
            notes=(
                "Animates a start still. 720p–4K, 5–20s or auto, aspect includes auto. "
                "Audio is included. Needs image_url plus a prompt."
            ),
            image_field="image_url",
            duration_choices=FLUX31_VIDEO_DUR,
            default_duration="auto",
            aspect_choices=FLUX31_VIDEO_ASPECTS,
            default_aspect="auto",
            resolution_choices=FLUX31_VIDEO_RES,
            default_resolution="720p",
            native_stereo_audio=True,
            extra_defaults={"safety_tolerance": 2},
        ),
    )
    put(
        i2v,
        vid(
            key="kling v4 i2v",
            label="Kling 4.0 · Image→Video",
            mode="image_to_video",
            endpoint="kling/v4/image-to-video",
            cost_estimate_usd=0.70,
            notes=(
                "Start frame is start_image_url. Optional end frame. "
                "No aspect field — the still sets the frame. 720p/1080p/4k, 3–30s."
            ),
            image_field="start_image_url",
            supports_end_frame=True,
            omit_aspect_ratio=True,
            duration_choices=KLING_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=KLING_RES,
            default_resolution="1080p",
        ),
    )
    put(
        i2v,
        vid(
            key="kling v4 flash i2v",
            label="Kling 4.0 Flash · Image→Video",
            mode="image_to_video",
            endpoint="kling/v4/flash/image-to-video",
            cost_estimate_usd=0.25,
            notes="Cheap Kling 4.0 image clip. 720p only, no end frame, 3–20s.",
            image_field="start_image_url",
            omit_aspect_ratio=True,
            duration_choices=KLING_FLASH_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=("720p",),
            default_resolution="720p",
        ),
    )
    put(
        i2v,
        vid(
            key="gemini omni 1.2 i2v",
            label="Gemini Omni Flash 1.2 · Image→Video",
            mode="image_to_video",
            endpoint="google/gemini-omni-flash/v1.2/image-to-video",
            cost_estimate_usd=0.50,
            notes=(
                "Start still plus optional end still. 16:9 or 9:16, 360p–4k. "
                "With an end still, fal caps duration at 10 seconds."
            ),
            image_field="image_url",
            supports_end_frame=True,
            duration_choices=GEMINI_DUR,
            default_duration="8",
            aspect_choices=GEMINI_ASPECTS,
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )
    put(
        i2v,
        vid(
            key="happy wan us prime i2v",
            label="Happy Wan US Prime · Image→Video",
            mode="image_to_video",
            endpoint="alibaba/happy-wan/us/prime/image-to-video",
            cost_estimate_usd=0.80,
            notes=(
                "Start still, optional last still. Aspect can be adaptive. "
                "Audio on by default. 480p/720p/1080p."
            ),
            image_field="start_image_url",
            supports_end_frame=True,
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        i2v,
        vid(
            key="seedance 2.5 flash i2v",
            label="Seedance 2.5 Flash · Image→Video",
            mode="image_to_video",
            endpoint="bytedance/seedance-2.5/flash/image-to-video",
            cost_estimate_usd=0.40,
            notes="Cheaper Seedance image clip. 480p or 720p. Optional end still. Prompt may be empty on fal; this app still asks for one.",
            image_field="image_url",
            supports_end_frame=True,
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE_FLASH_DUR,
            default_duration="auto",
            aspect_choices=SEEDANCE_FLASH_ASPECTS,
            default_aspect="auto",
            resolution_choices=("480p", "720p"),
            default_resolution="720p",
        ),
    )
    put(
        i2v,
        vid(
            key="h3 max camera",
            label="H3 Max · Camera Move",
            mode="image_to_video",
            endpoint="minimax/h3-max/camera-controls",
            cost_estimate_usd=0.35,
            notes=(
                "Moves the camera on a still. Default move is dolly in. "
                "Open All Fal models to pick another preset (truck, pan, tilt, and the rest). "
                "Resolution 480P/768P/1080P."
            ),
            image_field="image_url",
            omit_aspect_ratio=True,
            duration_choices=("5", "8", "10"),
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=("480P", "768P", "1080P"),
            default_resolution="768P",
            extra_defaults={
                "prompt_expansion_mode": "balanced",
                "free_camera_preset": "dolly_in",
            },
        ),
    )

    put(
        r2v,
        vid(
            key="flux 3.1 r2v",
            label="FLUX 3.1 · Reference→Video",
            mode="reference_to_video",
            endpoint="blackforestlabs/flux-3.1/reference-to-video",
            cost_estimate_usd=1.40,
            notes=(
                "Best for a Flux clip driven by references. Up to 8 total across "
                "images, videos, and audio (fal maxItems). Cite them as image 1, video 1, audio 1. "
                "720p–4K, 5–20s or auto. Audio output is included."
            ),
            image_field="image_urls",
            max_refs=8,
            max_ref_videos=8,
            max_ref_audios=8,
            max_total_refs=8,
            prompt_citation_style="plain",
            duration_choices=FLUX31_VIDEO_DUR,
            default_duration="auto",
            aspect_choices=FLUX31_VIDEO_ASPECTS,
            default_aspect="auto",
            resolution_choices=FLUX31_VIDEO_RES,
            default_resolution="720p",
            native_stereo_audio=True,
            extra_defaults={"safety_tolerance": 2},
        ),
    )
    put(
        r2v,
        vid(
            key="kling v4 r2v",
            label="Kling 4.0 · Reference→Video",
            mode="reference_to_video",
            endpoint="kling/v4/reference-to-video",
            cost_estimate_usd=0.80,
            notes=(
                "Reference stills are image_urls, cited as @Image1. "
                "Optional video_urls. Aspect auto follows the references. 720p/1080p/4k, 3–30s."
            ),
            image_field="image_urls",
            max_refs=10,
            max_ref_videos=4,
            prompt_citation_style="at",
            duration_choices=KLING_DUR,
            default_duration="5",
            aspect_choices=("auto",) + KLING_ASPECTS,
            default_aspect="16:9",
            resolution_choices=KLING_RES,
            default_resolution="1080p",
        ),
    )
    put(
        r2v,
        vid(
            key="kling v4 flash r2v",
            label="Kling 4.0 Flash · Reference→Video",
            mode="reference_to_video",
            endpoint="kling/v4/flash/reference-to-video",
            cost_estimate_usd=0.30,
            notes="Cheaper Kling 4.0 reference clip. 720p, 3–20s. Cite stills as @Image1.",
            image_field="image_urls",
            max_refs=8,
            max_ref_videos=3,
            prompt_citation_style="at",
            duration_choices=KLING_FLASH_DUR,
            default_duration="5",
            aspect_choices=("auto",) + KLING_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
        ),
    )
    put(
        r2v,
        vid(
            key="gemini omni 1.2 r2v",
            label="Gemini Omni Flash 1.2 · Reference→Video",
            mode="reference_to_video",
            endpoint="google/gemini-omni-flash/v1.2/reference-to-video",
            cost_estimate_usd=0.55,
            notes=(
                "Up to 10 reference stills (image_urls) plus reference videos. "
                "16:9 or 9:16, 360p–4k, 3–15s."
            ),
            image_field="image_urls",
            max_refs=10,
            max_ref_videos=3,
            prompt_citation_style="image_ref",
            duration_choices=GEMINI_DUR,
            default_duration="8",
            aspect_choices=GEMINI_ASPECTS,
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )
    put(
        r2v,
        vid(
            key="happy wan us prime r2v",
            label="Happy Wan US Prime · Reference→Video",
            mode="reference_to_video",
            endpoint="alibaba/happy-wan/us/prime/reference-to-video",
            cost_estimate_usd=0.90,
            notes=(
                "Reference images, videos, and audio. Aspect can be adaptive. "
                "Audio output is on by default. 480p/720p/1080p."
            ),
            image_field="reference_image_urls",
            omni_reference=True,
            max_refs=4,
            max_ref_videos=3,
            max_ref_audios=3,
            max_total_refs=8,
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )

    put(
        v2v,
        vid(
            key="happy wan prime edit",
            label="Happy Wan Prime · Edit Video",
            mode="video_to_video",
            endpoint="alibaba/happy-wan/prime/edit-video",
            cost_estimate_usd=1.40,
            notes=(
                "Camera-faithful video edit and restyle, including 3D / playblast "
                "to photoreal. Output follows the source length. Optional reference "
                "stills, extra videos, and audio. Cite Image 1, Video 1, Audio 1. "
                "Resolution 480p/720p/1080p/4K/4K HDR. HDR requires 4K. "
                "Output $0.068/s at 480p, $0.14 at 720p, $0.28 at 1080p, $0.51 at 4K, "
                "$0.59 at 4K HDR. Source and extra reference video also billed: "
                "$0.0408/s, $0.084, $0.168, or $0.31 at 4K and 4K HDR. "
                "A 5s source to 5s at 4K is $4.10 before the temporary discount."
            ),
            video_field="video_url",
            image_field="reference_image_urls",
            max_refs=50,
            max_ref_videos=10,
            max_ref_audios=10,
            max_total_refs=50,
            supports_audio=True,
            duration_choices=(),
            default_duration="5",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=HAPPY_PRIME_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        v2v,
        vid(
            key="happy wan us prime edit",
            label="Happy Wan US Prime · Edit Video",
            mode="video_to_video",
            endpoint="alibaba/happy-wan/us/prime/edit-video",
            cost_estimate_usd=1.40,
            notes=(
                "US route. Same edit and 3D-to-photoreal restyle as Happy Wan Prime, "
                "up to 1080p. Output follows the source length. Optional reference "
                "stills, extra videos, and audio. "
                "Output $0.068/s at 480p, $0.14 at 720p, $0.28 at 1080p. "
                "Source video billed at $0.0408/s, $0.084/s, or $0.168/s. "
                "A 10s source to 10s at 1080p is $4.48."
            ),
            video_field="video_url",
            image_field="reference_image_urls",
            max_refs=50,
            max_ref_videos=10,
            max_ref_audios=10,
            max_total_refs=50,
            supports_audio=True,
            duration_choices=(),
            default_duration="5",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        v2v,
        vid(
            key="kling v4 edit",
            label="Kling 4.0 · Edit Video",
            mode="video_to_video",
            endpoint="kling/v4/video-to-video/edit",
            cost_estimate_usd=1.40,
            notes=(
                "Edits a real clip (3–30s) and keeps the motion. "
                "Optional reference stills as @Image1. Resolution 720p/1080p/4k. "
                "Omit duration to follow the source; the picker sets a length when you choose one."
            ),
            video_field="video_url",
            image_field="image_urls",
            max_refs=8,
            prompt_citation_style="at",
            duration_choices=KLING_DUR,
            default_duration="5",
            aspect_choices=("auto",) + KLING_ASPECTS,
            default_aspect="auto",
            resolution_choices=KLING_RES,
            default_resolution="1080p",
            extra_defaults={"keep_audio": True},
        ),
    )
    put(
        v2v,
        vid(
            key="kling v4 flash edit",
            label="Kling 4.0 Flash · Edit Video",
            mode="video_to_video",
            endpoint="kling/v4/flash/video-to-video",
            cost_estimate_usd=0.50,
            notes="Cheaper Kling 4.0 video edit. 720p. Source clip plus a prompt.",
            video_field="video_url",
            duration_choices=KLING_FLASH_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=("720p",),
            default_resolution="720p",
            extra_defaults={"keep_audio": True},
        ),
    )
    put(
        v2v,
        vid(
            key="gemini omni 1.2 edit",
            label="Gemini Omni Flash 1.2 · Edit Video",
            mode="video_to_video",
            endpoint="google/gemini-omni-flash/v1.2/edit",
            cost_estimate_usd=0.55,
            notes="Prompt edit of a clip up to 15 seconds. Resolution 360p–4k. No aspect field.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )
    put(
        v2v,
        vid(
            key="gemini omni 1.2 upscale",
            label="Gemini Omni Flash 1.2 · Upscale Video",
            mode="video_to_video",
            endpoint="google/gemini-omni-flash/v1.2/upscale",
            cost_estimate_usd=0.40,
            notes="Upscales a clip. A prompt is not required. Pick 360p, 720p, 1080p, or 4k.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=GEMINI_RES,
            default_resolution="1080p",
        ),
    )
    put(
        v2v,
        vid(
            key="h3 max relight",
            label="H3 Max · Relight",
            mode="video_to_video",
            endpoint="minimax/h3-max/relight",
            cost_estimate_usd=0.60,
            notes=(
                "Relights a clip from one reference still (the light you want). "
                "Attach the clip as the source and the light still as a reference. "
                "Resolution 480P/768P/1080P/2K."
            ),
            video_field="video_url",
            max_refs=1,
            duration_choices=(),
            default_duration="",
            aspect_choices=("adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
            default_aspect="16:9",
            resolution_choices=("480P", "768P", "1080P", "2K"),
            default_resolution="768P",
        ),
    )
    put(
        v2v,
        vid(
            key="h3 max reframe",
            label="H3 Max · Reframe Video",
            mode="video_to_video",
            endpoint="minimax/h3-max/reframe-video",
            cost_estimate_usd=0.50,
            notes="Reframes a clip. Aspect 16:9, 9:16, 1:1, 4:3, 3:4, 21:9, 9:21. Resolution 480p/768p/1080p.",
            video_field="video_url",
            duration_choices=(),
            default_duration="",
            aspect_choices=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "9:21"),
            default_aspect="9:16",
            resolution_choices=("480p", "768p", "1080p"),
            default_resolution="768p",
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 reframe",
            label="LTX 2.5 · Reframe",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/reframe",
            cost_estimate_usd=0.40,
            notes="Current LTX reframe. Aspect 1:1, 4:5, 5:4, 9:16, 16:9. A prompt is not required.",
            video_field="video_url",
            duration_choices=(),
            default_duration="",
            aspect_choices=("16:9", "9:16", "1:1", "4:5", "5:4"),
            default_aspect="9:16",
            resolution_choices=("720p", "1080p"),
            default_resolution="1080p",
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 upscale",
            label="LTX 2.5 · Upscale",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/upscale",
            cost_estimate_usd=0.40,
            notes="Upscales a clip to 1080p, 4k, or 8k. A prompt is not required.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=("1080p", "4k", "8k"),
            default_resolution="1080p",
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 hdr",
            label="LTX 2.5 · SDR to HDR",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/hdr",
            cost_estimate_usd=0.30,
            notes="Turns an SDR clip into HDR. A prompt is not required. Output colorspace stays on the model default.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=(),
            default_resolution="",
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 compositing",
            label="LTX 2.5 · Compositing",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/compositing",
            cost_estimate_usd=0.30,
            notes="LTX compositing pass on a clip. A prompt is not required.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=(),
            default_resolution="",
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 alpha",
            label="LTX 2.5 · Alpha",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/alpha-gen",
            cost_estimate_usd=0.30,
            notes="Builds an alpha from a clip. A prompt is not required.",
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=(),
            default_duration="",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=(),
            default_resolution="",
        ),
    )
    put(
        v2v,
        vid(
            key="nano banana 3 video still",
            label="Nano Banana 3 · Video→Image",
            mode="video_to_video",
            endpoint="google/nano-banana-3/video-to-image",
            cost_estimate_usd=0.08,
            notes=(
                "Pulls a still (or a few) out of a clip. Needs a prompt and the source video. "
                "Resolution 1K–8K. The result is an image, saved like any other still."
            ),
            video_field="video_url",
            duration_choices=(),
            default_duration="",
            aspect_choices=NANO3_ASPECTS,
            default_aspect="auto",
            resolution_choices=NANO3_RES,
            default_resolution="1K",
            max_num_images=4,
            extra_defaults={"num_images": 1, "output_format": "png", "safety_tolerance": "4"},
        ),
    )

    put(
        bridge,
        vid(
            key="kling v4 bridge",
            label="Kling 4.0 · First→Last",
            mode="bridge",
            endpoint="kling/v4/image-to-video",
            cost_estimate_usd=0.80,
            notes="First and last stills on Kling 4.0. Both frames are required here. 720p/1080p/4k.",
            first_frame_field="start_image_url",
            last_frame_field="end_image_url",
            requires_end_frame=True,
            omit_aspect_ratio=True,
            duration_choices=KLING_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=KLING_RES,
            default_resolution="1080p",
        ),
    )
    put(
        bridge,
        vid(
            key="happy wan us prime bridge",
            label="Happy Wan US Prime · First→Last",
            mode="bridge",
            endpoint="alibaba/happy-wan/us/prime/image-to-video",
            cost_estimate_usd=0.80,
            notes="First and last stills on Happy Wan US Prime. Audio on by default.",
            first_frame_field="start_image_url",
            last_frame_field="end_image_url",
            requires_end_frame=True,
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        bridge,
        vid(
            key="gemini omni 1.2 bridge",
            label="Gemini Omni Flash 1.2 · First→Last",
            mode="bridge",
            endpoint="google/gemini-omni-flash/v1.2/image-to-video",
            cost_estimate_usd=0.55,
            notes="First and last stills. With an end still, keep the duration at 10 seconds or less.",
            first_frame_field="image_url",
            last_frame_field="end_image_url",
            requires_end_frame=True,
            duration_choices=("4", "6", "8", "10"),
            default_duration="8",
            aspect_choices=GEMINI_ASPECTS,
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )

    put(
        extend,
        vid(
            key="grok imagine extend",
            label="Grok Imagine · Extend",
            mode="extend",
            endpoint="xai/grok-imagine-video/extend-video",
            cost_estimate_usd=0.30,
            cost_per_second=0.05,
            input_cost_per_second=0.01,
            notes=(
                "Best current extend. Adds 2–10 seconds and returns the source "
                "with the new seconds already stitched on. "
                "$0.05/s of the new video at 480p ($0.07/s if the output is 720p) "
                "plus $0.01/s of the source clip. The source must be an MP4, 2–15s."
            ),
            video_field="video_url",
            omit_aspect_ratio=True,
            duration_choices=tuple(str(i) for i in range(2, 11)),
            default_duration="6",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=(),
            default_resolution="",
        ),
    )
    put(
        extend,
        vid(
            key="veo 3.1 extend",
            label="Veo 3.1 · Extend",
            mode="extend",
            endpoint="fal-ai/veo3.1/extend-video",
            cost_estimate_usd=2.80,
            cost_per_second=0.40,
            cost_per_second_audio_off=0.20,
            notes=(
                "Extends a Veo clip by 7 seconds at 720p. Aspect auto, 16:9, or 9:16. "
                "$0.40/s with audio, $0.20/s with audio off. Returns the extended video."
            ),
            video_field="video_url",
            supports_audio=True,
            duration_as_int=False,
            duration_choices=("7s",),
            default_duration="7s",
            aspect_choices=("auto", "16:9", "9:16"),
            default_aspect="auto",
            resolution_choices=("720p",),
            default_resolution="720p",
        ),
    )
    put(
        extend,
        vid(
            key="veo 3.1 fast extend",
            label="Veo 3.1 Fast · Extend",
            mode="extend",
            endpoint="fal-ai/veo3.1/fast/extend-video",
            cost_estimate_usd=1.05,
            cost_per_second=0.15,
            cost_per_second_audio_off=0.10,
            notes=(
                "Faster Veo extend. Same 7 seconds at 720p. "
                "$0.15/s with audio, $0.10/s with audio off."
            ),
            video_field="video_url",
            supports_audio=True,
            duration_as_int=False,
            duration_choices=("7s",),
            default_duration="7s",
            aspect_choices=("auto", "16:9", "9:16"),
            default_aspect="auto",
            resolution_choices=("720p",),
            default_resolution="720p",
        ),
    )
    put(
        extend,
        vid(
            key="gemini omni 1.2 extend",
            label="Gemini Omni Flash 1.2 · Extend",
            mode="extend",
            endpoint="google/gemini-omni-flash/v1.2/extend",
            cost_estimate_usd=0.655,
            notes=(
                "Adds 3–10 seconds after a clip. The model looks at the last 10 seconds. "
                "The file is the new segment. Join with source stitches it onto the clip. "
                "$0.0273/s at 360p, $0.0819/s at 720p, $0.1229/s at 1080p, $0.2457/s at 4K. "
                "The source clip is not billed. A normal prompt adds a fraction of a cent in input tokens."
            ),
            video_field="video_url",
            omit_aspect_ratio=True,
            returns_new_segment=True,
            duration_choices=tuple(str(i) for i in range(3, 11)),
            default_duration="8",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=GEMINI_RES,
            default_resolution="720p",
        ),
    )
    put(
        extend,
        vid(
            key="happy wan prime extend",
            label="Happy Wan Prime · Extend",
            mode="extend",
            endpoint="alibaba/happy-wan/prime/extend-video",
            cost_estimate_usd=1.40,
            notes=(
                "Returns only the new segment. Join with source stitches it onto the clip. "
                "New seconds: $0.068/s at 480p, $0.14 at 720p, $0.28 at 1080p, "
                "$0.51 at 4K, $0.59 at 4K HDR. "
                "The source is also billed: $0.0408/s, $0.084, $0.168, or $0.31 at 4K and 4K HDR. "
                "A 10s source plus 5s at 1080p is $3.08. HDR is the 4K HDR resolution choice."
            ),
            video_field="video_url",
            omit_aspect_ratio=True,
            supports_audio=True,
            returns_new_segment=True,
            input_cost_per_second_by_resolution={
                "480p": 0.0408,
                "720p": 0.084,
                "1080p": 0.168,
                "4k": 0.31,
                "4k hdr": 0.31,
            },
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=HAPPY_PRIME_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        extend,
        vid(
            key="happy wan us prime extend",
            label="Happy Wan US Prime · Extend",
            mode="extend",
            endpoint="alibaba/happy-wan/us/prime/extend-video",
            cost_estimate_usd=1.40,
            notes=(
                "US route. Same prices as Happy Wan Prime. "
                "Returns only the new segment. Join with source stitches it onto the clip. "
                "The source clip is billed at $0.0408/s, $0.084/s, or $0.168/s "
                "for 480p, 720p, and 1080p."
            ),
            video_field="video_url",
            omit_aspect_ratio=True,
            supports_audio=True,
            returns_new_segment=True,
            input_cost_per_second_by_resolution={
                "480p": 0.0408,
                "720p": 0.084,
                "1080p": 0.168,
            },
            duration_choices=("5", "8", "10", "15"),
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=HAPPY_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )
    put(
        extend,
        vid(
            key="pixverse v6 extend",
            label="PixVerse V6 · Extend",
            mode="extend",
            endpoint="fal-ai/pixverse/v6/extend",
            cost_estimate_usd=0.225,
            cost_per_second=0.045,
            cost_per_second_by_resolution={
                "360p": 0.025,
                "540p": 0.035,
                "720p": 0.045,
                "1080p": 0.090,
            },
            cost_per_second_audio_on_by_resolution={
                "360p": 0.035,
                "540p": 0.045,
                "720p": 0.060,
                "1080p": 0.115,
            },
            notes=(
                "Adds 1–15 seconds. Audio is off unless you turn it on. "
                "Without audio: $0.025/s at 360p, $0.035 at 540p, $0.045 at 720p, $0.090 at 1080p. "
                "With audio: $0.035, $0.045, $0.060, and $0.115. Returns the extended video."
            ),
            video_field="video_url",
            supports_audio=True,
            default_generate_audio=False,
            supports_negative=True,
            duration_choices=("5", "8", "10", "15"),
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=("360p", "540p", "720p", "1080p"),
            default_resolution="720p",
        ),
    )
    put(
        extend,
        vid(
            key="ltx 2.3 extend",
            label="LTX 2.3 Quality · Extend",
            mode="extend",
            endpoint="fal-ai/ltx-2.3-quality/extend-video",
            cost_estimate_usd=0.32,
            notes=(
                "Continues a clip and returns it already stitched, with the source scaled into the result. "
                "The length you pick is the new seconds. Fal also bills about one second of overlap. "
                "$0.0024075 per megapixel of that extension, rounded up. The source itself is not billed. "
                "A 5s addition at 720p is about $0.32."
            ),
            video_field="video_url",
            supports_audio=True,
            duration_param="",
            duration_choices=("4", "5", "6", "8"),
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=("auto",),
            default_resolution="auto",
        ),
    )

    put(
        t2i,
        still(
            key="muse image 2 t2i",
            label="Muse Image 2 · Text→Image",
            endpoint="meta/muse-image-2",
            cost_estimate_usd=0.01,
            notes=(
                "Muse Image 2 stills, including type and diagrams. "
                "$0.01 per image. Up to 10 images on fal; this app sends the batch you pick. "
                "image_size presets, or a custom aspect such as 16:9."
            ),
            aspect_choices=MUSE_IMAGE2_SIZES,
            default_aspect="landscape_16_9",
            resolution_choices=(),
            default_resolution="",
            max_num_images=10,
            extra_defaults={"num_images": 1, "output_format": "png"},
        ),
    )
    put(
        t2v,
        vid(
            key="seedance 2.6 t2v",
            label="Seedance 2.6 · Text→Video",
            mode="text_to_video",
            endpoint="bytedance/seedance-2.6/text-to-video",
            cost_estimate_usd=2.44,
            notes=(
                "Seedance 2.6 text clip with native audio. 4–30s or auto, 720p/1080p/4K. "
                "Audio does not change the price. Token rates: $0.0226/1k at 720p, "
                "$0.0248 at 1080p, $0.0100 at 4K."
            ),
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=SEEDANCE26_ASPECTS,
            default_aspect="auto",
            resolution_choices=SEEDANCE26_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        t2v,
        vid(
            key="muse video 2 t2v",
            label="Muse Video 2 · Text→Video",
            mode="text_to_video",
            endpoint="meta/muse-video-2/text-to-video",
            cost_estimate_usd=0.40,
            notes=(
                "Muse Video 2 text clip with audio. 4–30 seconds at 720p. "
                "$0.08 per second. A 5s clip is $0.40."
            ),
            duration_choices=MUSE_VIDEO_DUR,
            default_duration="5",
            aspect_choices=MUSE_VIDEO_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
            native_stereo_audio=True,
        ),
    )
    put(
        t2v,
        vid(
            key="pixverse v7 t2v",
            label="PixVerse V7 · Text→Video",
            mode="text_to_video",
            endpoint="pixverse/v7/text-to-video",
            cost_estimate_usd=0.36,
            notes=(
                "PixVerse V7 text clip, 3–60 seconds, up to 2K. "
                "Audio is off unless you turn it on, and it does not add to the price. "
                "$0.03552/s at 480p, $0.07104 at 720p, $0.14208 at 1080p, $0.26640 at 2K."
            ),
            supports_audio=True,
            default_generate_audio=False,
            duration_choices=PIXVERSE_V7_DUR,
            default_duration="5",
            aspect_choices=PIXVERSE_V7_ASPECTS,
            default_aspect="16:9",
            resolution_choices=PIXVERSE_V7_RES,
            default_resolution="720p",
        ),
    )
    put(
        t2v,
        vid(
            key="kling 4.5 preview t2v",
            label="Kling 4.5 Preview · Text→Video",
            mode="text_to_video",
            endpoint="kling/v4.5-preview/text-to-video",
            cost_estimate_usd=0.99,
            notes=(
                "Kling 4.5 Preview text clip, 3–45 seconds. 1080p is the final render. "
                "480p is Draft Mode ($0.049/s). Turning that draft into 1080p needs a "
                "draft_id from the same account within 14 days, which this app does not store. "
                "1080p is $0.197/s."
            ),
            duration_choices=KLING45_DUR,
            default_duration="5",
            aspect_choices=KLING45_ASPECTS,
            default_aspect="16:9",
            resolution_choices=KLING45_RES,
            default_resolution="1080p",
        ),
    )
    put(
        t2v,
        vid(
            key="happy wan prime t2v",
            label="Happy Wan Prime · Text→Video",
            mode="text_to_video",
            endpoint="alibaba/happy-wan/prime/text-to-video",
            cost_estimate_usd=1.40,
            notes=(
                "Non-US Happy Wan Prime. Same prices as the US route, plus 4K and 4K HDR. "
                "HDR requires 4K — pick 4K HDR in the resolution menu. "
                "Duration 2–45s. Audio is on by default. "
                "$0.51/s at 4K, $0.59/s at 4K HDR, before the temporary discount."
            ),
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_PRIME_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )

    put(
        i2v,
        vid(
            key="seedance 2.6 i2v",
            label="Seedance 2.6 · Image→Video",
            mode="image_to_video",
            endpoint="bytedance/seedance-2.6/image-to-video",
            cost_estimate_usd=2.44,
            notes=(
                "Animates a still, optional end frame. 4–30s or auto, 720p/1080p/4K, native audio. "
                "Aspect is always auto — the still sets the frame. Same token rates as text-to-video."
            ),
            image_field="image_url",
            supports_end_frame=True,
            supports_audio=True,
            omit_aspect_ratio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=SEEDANCE26_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        i2v,
        vid(
            key="muse video 2 i2v",
            label="Muse Video 2 · Image→Video",
            mode="image_to_video",
            endpoint="meta/muse-video-2/image-to-video",
            cost_estimate_usd=0.40,
            notes=(
                "Animates a still with audio. Needs a prompt and image_url. "
                "4–30 seconds at 720p. $0.08/s. Aspect can follow the still."
            ),
            image_field="image_url",
            duration_choices=MUSE_VIDEO_DUR,
            default_duration="5",
            aspect_choices=MUSE_VIDEO_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
            native_stereo_audio=True,
        ),
    )
    put(
        i2v,
        vid(
            key="pixverse v7 i2v",
            label="PixVerse V7 · Image→Video",
            mode="image_to_video",
            endpoint="pixverse/v7/image-to-video",
            cost_estimate_usd=0.36,
            notes=(
                "Animates one still. The still sets the aspect ratio. "
                "Prompt is optional on fal; this app still sends yours when you write one. "
                "3–60 seconds, up to 2K. Audio is optional and does not change the price."
            ),
            image_field="image_url",
            supports_audio=True,
            default_generate_audio=False,
            omit_aspect_ratio=True,
            duration_choices=PIXVERSE_V7_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=PIXVERSE_V7_RES,
            default_resolution="720p",
        ),
    )
    put(
        i2v,
        vid(
            key="kling 4.5 preview i2v",
            label="Kling 4.5 Preview · Image→Video",
            mode="image_to_video",
            endpoint="kling/v4.5-preview/image-to-video",
            cost_estimate_usd=0.99,
            notes=(
                "Start frame is start_image_url. Optional end frame. No aspect field. "
                "3–45 seconds. 1080p is $0.197/s. 480p is Draft Mode ($0.049/s); "
                "this app does not send the draft on to draft-to-video."
            ),
            image_field="start_image_url",
            supports_end_frame=True,
            omit_aspect_ratio=True,
            duration_choices=KLING45_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=KLING45_RES,
            default_resolution="1080p",
        ),
    )
    put(
        i2v,
        vid(
            key="happy wan prime i2v",
            label="Happy Wan Prime · Image→Video",
            mode="image_to_video",
            endpoint="alibaba/happy-wan/prime/image-to-video",
            cost_estimate_usd=1.40,
            notes=(
                "Non-US Prime image clip. Start still, optional last still. "
                "4K and 4K HDR are on this route. The US route stops at 1080p."
            ),
            image_field="start_image_url",
            supports_end_frame=True,
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_PRIME_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )

    put(
        r2v,
        vid(
            key="seedance 2.6 reference",
            label="Seedance 2.6 · Reference→Video",
            mode="reference_to_video",
            endpoint="bytedance/seedance-2.6/reference-to-video",
            cost_estimate_usd=2.44,
            notes=(
                "Reference stills, videos, and audio. Cite them as @Image1, @Video1, @Audio1. "
                "4–30s or auto, 720p/1080p/4K. With a video reference the token rate drops "
                "to $0.0136/1k at 720p, $0.0148 at 1080p, and $0.0062 at 4K, and input seconds are billed."
            ),
            image_field="image_urls",
            max_refs=10,
            max_ref_videos=10,
            max_ref_audios=10,
            max_total_refs=30,
            prompt_citation_style="at",
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=SEEDANCE26_ASPECTS,
            default_aspect="auto",
            resolution_choices=SEEDANCE26_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        r2v,
        vid(
            key="muse video 2 reference",
            label="Muse Video 2 · Reference→Video",
            mode="reference_to_video",
            endpoint="meta/muse-video-2/reference-to-video",
            cost_estimate_usd=0.40,
            notes=(
                "Up to 20 reference stills and 5 audio clips. Cite @Image1 and @Audio1. "
                "No reference-video field on this route. 4–30s at 720p. $0.08/s."
            ),
            image_field="reference_image_urls",
            max_refs=20,
            max_ref_audios=5,
            prompt_citation_style="at",
            duration_choices=MUSE_VIDEO_DUR,
            default_duration="5",
            aspect_choices=MUSE_VIDEO_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
            native_stereo_audio=True,
        ),
    )
    put(
        r2v,
        vid(
            key="pixverse v7 reference",
            label="PixVerse V7 · Reference→Video",
            mode="reference_to_video",
            endpoint="pixverse/v7/reference-to-video",
            cost_estimate_usd=0.36,
            notes=(
                "Named image, video, and audio references. The payload uses image_references, "
                "video_references, and audio_references, each with a ref_name. "
                "Cite them as @Image1, @Video1, @Audio1. At least one image or video. "
                "Reference-video seconds are billed with the output. Up to 2K, 3–60s."
            ),
            image_field="image_references",
            max_refs=30,
            max_ref_videos=5,
            max_ref_audios=5,
            prompt_citation_style="at",
            supports_audio=True,
            default_generate_audio=False,
            duration_choices=PIXVERSE_V7_DUR,
            default_duration="5",
            aspect_choices=("auto",) + PIXVERSE_V7_ASPECTS,
            default_aspect="auto",
            resolution_choices=PIXVERSE_V7_RES,
            default_resolution="720p",
        ),
    )
    put(
        r2v,
        vid(
            key="happy wan prime r2v",
            label="Happy Wan Prime · Reference→Video",
            mode="reference_to_video",
            endpoint="alibaba/happy-wan/prime/reference-to-video",
            cost_estimate_usd=1.40,
            notes=(
                "Non-US Prime references, including 4K and 4K HDR. "
                "Cite Image 1, Video 1, and Audio 1. Up to 50 stills."
            ),
            image_field="reference_image_urls",
            omni_reference=True,
            max_refs=50,
            max_ref_videos=10,
            max_ref_audios=10,
            max_total_refs=50,
            supports_audio=True,
            duration_choices=HAPPY_DUR,
            default_duration="5",
            aspect_choices=HAPPY_ASPECTS,
            default_aspect="adaptive",
            resolution_choices=HAPPY_PRIME_RES,
            default_resolution="1080p",
            native_stereo_audio=True,
        ),
    )

    put(
        v2v,
        vid(
            key="muse video 2 edit",
            label="Muse Video 2 · Edit Video",
            mode="video_to_video",
            endpoint="meta/muse-video-2/video-to-video",
            cost_estimate_usd=0.80,
            notes=(
                "Restyles a clip. The source is sent as video_urls (up to 5 clips, 30s combined). "
                "Optional reference stills and audio. Cite @Video1. "
                "$0.08/s of input plus $0.08/s of output. 720p, 4–30s. The prompt is required."
            ),
            video_field="video_urls",
            image_field="reference_image_urls",
            max_refs=20,
            max_ref_videos=4,
            max_ref_audios=5,
            prompt_citation_style="at",
            duration_choices=MUSE_VIDEO_DUR,
            default_duration="5",
            aspect_choices=MUSE_VIDEO_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
            native_stereo_audio=True,
            input_cost_per_second=0.08,
        ),
    )
    put(
        v2v,
        vid(
            key="ltx 2.5 layout",
            label="LTX 2.5 · Layout to Render",
            mode="video_to_video",
            endpoint="lightricks/ltx-2.5/layout-to-render",
            cost_estimate_usd=1.00,
            notes=(
                "Renders a layout or playblast in the look of one reference still. "
                "Needs the layout video, that still, and a prompt. "
                "Billed on the shorter output side: $0.15/s up to 720px, $0.20/s to 1080px, "
                "$0.30/s to 1920px. This estimate uses $0.20/s."
            ),
            video_field="video_url",
            max_refs=1,
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=(),
            default_resolution="",
        ),
    )
    put(
        v2v,
        vid(
            key="descript lipsync 2.5",
            label="Descript Lip Sync 2.5",
            mode="video_to_video",
            endpoint="descript/lipsync/v2.5",
            cost_estimate_usd=0.40,
            notes=(
                "One visible face plus a replacement speech clip. "
                "The prompt is not sent. When the lengths differ, the default is silence "
                "(pad the shorter side). $0.08 per second of output."
            ),
            video_field="video_url",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=(),
            default_resolution="",
            extra_defaults={"sync_mode": "silence"},
        ),
    )

    put(
        bridge,
        vid(
            key="kling 4.5 preview bridge",
            label="Kling 4.5 Preview · First→Last",
            mode="bridge",
            endpoint="kling/v4.5-preview/image-to-video",
            cost_estimate_usd=0.99,
            notes=(
                "First and last stills on Kling 4.5 Preview. Both frames are required here. "
                "1080p is $0.197/s. 480p is Draft Mode."
            ),
            first_frame_field="start_image_url",
            last_frame_field="end_image_url",
            requires_end_frame=True,
            omit_aspect_ratio=True,
            duration_choices=KLING45_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=KLING45_RES,
            default_resolution="1080p",
        ),
    )
    put(
        extend,
        vid(
            key="muse video 2 extend",
            label="Muse Video 2 · Extend",
            mode="extend",
            endpoint="meta/muse-video-2/continue-video",
            cost_estimate_usd=0.80,
            notes=(
                "Continues from the last frame and returns only the new clip. "
                "Join with source stitches it on. The source must be at least 4 seconds; "
                "only its last 30 seconds are sent. "
                "$0.08/s of that input plus $0.08/s of the new clip. 720p, 4–30s."
            ),
            video_field="video_url",
            returns_new_segment=True,
            input_cost_per_second=0.08,
            duration_choices=MUSE_VIDEO_DUR,
            default_duration="5",
            aspect_choices=MUSE_VIDEO_ASPECTS,
            default_aspect="16:9",
            resolution_choices=("720p",),
            default_resolution="720p",
            native_stereo_audio=True,
        ),
    )

    put(
        i2i,
        vid(
            key="muse image 2 edit i2i",
            label="Muse Image 2 · Edit",
            mode="image_to_image",
            endpoint="meta/muse-image-2/edit",
            cost_estimate_usd=0.01,
            notes=(
                "Muse Image 2 edit. 1–10 reference stills. $0.01 per image. "
                "image_size presets, or a custom aspect."
            ),
            image_field="image_urls",
            max_refs=9,
            edit_model_key="muse image 2 edit",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=("Match source",) + MUSE_IMAGE2_SIZES,
            default_aspect="Match source",
            resolution_choices=(),
            default_resolution="",
            supports_audio=False,
            max_num_images=10,
        ),
    )
    put(
        i2i,
        vid(
            key="pixelcut expand",
            label="Pixelcut · Expand",
            mode="image_to_image",
            endpoint="pixelcut/expand",
            cost_estimate_usd=0.02,
            notes=(
                "Outpaints one still. No prompt. Each side adds 256 px unless you change it. "
                "$0.02 per image. Sides are 0–2000 px."
            ),
            image_field="image_url",
            edit_model_key="pixelcut expand",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=(),
            default_resolution="",
            supports_audio=False,
        ),
    )

    put(
        t2i,
        still(
            key="iris360 dev t2i",
            label="Iris360 Dev · 360 Panorama",
            endpoint="speridlabs/iris360-dev",
            cost_estimate_usd=0.15,
            notes=(
                "One 3200×1600 equirectangular panorama from a prompt. "
                "$0.15 per image. The canvas is fixed, so aspect and size are not sent. "
                "Optional place photos are on the fal schema; this lane sends the prompt."
            ),
            aspect_choices=(),
            default_aspect="",
            resolution_choices=(),
            default_resolution="",
            extra_defaults={"output_format": "png", "no_people": True},
        ),
    )
    put(
        t2v,
        vid(
            key="seedance 2.6 flash t2v",
            label="Seedance 2.6 Flash · Text→Video",
            mode="text_to_video",
            endpoint="bytedance/seedance-2.6/flash/text-to-video",
            cost_estimate_usd=1.02,
            notes=(
                "Fast tier of Seedance 2.6. 4–30s or auto, 720p or 1080p, native audio. "
                "Token rates: $0.0094/1k at 720p and $0.0084/1k at 1080p. No 4K."
            ),
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=SEEDANCE26_ASPECTS,
            default_aspect="auto",
            resolution_choices=SEEDANCE26_FLASH_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        t2v,
        vid(
            key="mischief 2 t2v",
            label="Mischief 2 · Text→Video",
            mode="text_to_video",
            endpoint="tbc/mischief/mischief-2/image-to-video",
            cost_estimate_usd=0.10,
            notes=(
                "Mischief 2 from a prompt alone. 5, 10, or 15 seconds at 768p, 16:9 or 9:16. "
                "Audio is on by default. $0.02/s. The same endpoint also animates a start still."
            ),
            supports_audio=True,
            duration_choices=MISCHIEF2_DUR,
            default_duration="5",
            aspect_choices=("16:9", "9:16"),
            default_aspect="16:9",
            resolution_choices=(),
            default_resolution="",
            extra_defaults={"audio": True},
        ),
    )
    put(
        t2v,
        vid(
            key="h3 max loop t2v",
            label="H3 Max · Looping Text→Video",
            mode="text_to_video",
            endpoint="minimax/h3-max/text-to-video/loop",
            cost_estimate_usd=0.68,
            notes=(
                "Seamless loop from a prompt. Durations are 2.125–12.75s in 2.125s steps. "
                "480P, 768P, or 1080P. $0.05/s, $0.08/s, $0.16/s after the launch discount."
            ),
            duration_as_int=False,
            duration_choices=H3_MAX_LOOP_DUR,
            default_duration="8.5",
            aspect_choices=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
            default_aspect="16:9",
            resolution_choices=H3_MAX_LOOP_RES,
            default_resolution="768P",
            extra_defaults={
                "prompt_expansion_mode": "balanced",
                "enable_safety_checker": True,
            },
        ),
    )
    put(
        i2v,
        vid(
            key="seedance 2.6 flash i2v",
            label="Seedance 2.6 Flash · Image→Video",
            mode="image_to_video",
            endpoint="bytedance/seedance-2.6/flash/image-to-video",
            cost_estimate_usd=1.02,
            notes=(
                "Fast Seedance 2.6 image clip. Optional end frame. 720p or 1080p. "
                "Aspect follows the still. Same flash token rates as text-to-video."
            ),
            image_field="image_url",
            supports_end_frame=True,
            supports_audio=True,
            omit_aspect_ratio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=SEEDANCE26_FLASH_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        i2v,
        vid(
            key="mischief 2 i2v",
            label="Mischief 2 · Image→Video",
            mode="image_to_video",
            endpoint="tbc/mischief/mischief-2/image-to-video",
            cost_estimate_usd=0.10,
            notes=(
                "Start still, optional end frame. 5, 10, or 15 seconds at 768p. "
                "16:9 or 9:16. Audio switch maps to audio. $0.02/s."
            ),
            image_field="image_url",
            supports_end_frame=True,
            supports_audio=True,
            duration_choices=MISCHIEF2_DUR,
            default_duration="5",
            aspect_choices=("16:9", "9:16"),
            default_aspect="16:9",
            resolution_choices=(),
            default_resolution="",
            extra_defaults={"audio": True},
        ),
    )
    put(
        i2v,
        vid(
            key="mischief 1 i2v",
            label="Mischief 1 · Image→Video",
            mode="image_to_video",
            endpoint="tbc/mischief/mischief-1/image-to-video",
            cost_estimate_usd=0.05,
            notes=(
                "Start still plus a prompt. 3 or 5 seconds. 480p is $0.005/s, 720p is $0.01/s. "
                "No aspect field — the still is fitted to the landscape frame."
            ),
            image_field="image_url",
            omit_aspect_ratio=True,
            duration_choices=MISCHIEF1_DUR,
            default_duration="5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=("480p", "720p"),
            default_resolution="720p",
        ),
    )
    put(
        i2v,
        vid(
            key="h3 max loop i2v",
            label="H3 Max · Looping Image→Video",
            mode="image_to_video",
            endpoint="minimax/h3-max/image-to-video/loop",
            cost_estimate_usd=0.68,
            notes=(
                "Loop that starts and ends on the still. No end frame and no aspect field. "
                "Durations 2.125–12.75s. 480P, 768P, or 1080P."
            ),
            image_field="image_url",
            omit_aspect_ratio=True,
            duration_as_int=False,
            duration_choices=H3_MAX_LOOP_DUR,
            default_duration="8.5",
            aspect_choices=(),
            default_aspect="",
            resolution_choices=H3_MAX_LOOP_RES,
            default_resolution="768P",
            extra_defaults={
                "prompt_expansion_mode": "balanced",
                "enable_safety_checker": True,
            },
        ),
    )
    put(
        r2v,
        vid(
            key="seedance 2.6 flash reference",
            label="Seedance 2.6 Flash · Reference→Video",
            mode="reference_to_video",
            endpoint="bytedance/seedance-2.6/flash/reference-to-video",
            cost_estimate_usd=1.02,
            notes=(
                "Fast Seedance 2.6 references. Up to 10 stills, 5 videos, and 5 audio clips. "
                "Cite @Image1, @Video1, @Audio1. 720p or 1080p. "
                "With a video reference the token rate is $0.0056/1k at 720p and $0.0050 at 1080p."
            ),
            image_field="image_urls",
            max_refs=10,
            max_ref_videos=5,
            max_ref_audios=5,
            prompt_citation_style="at",
            supports_audio=True,
            duration_as_int=False,
            duration_choices=SEEDANCE26_DUR,
            default_duration="5",
            aspect_choices=SEEDANCE26_ASPECTS,
            default_aspect="auto",
            resolution_choices=SEEDANCE26_FLASH_RES,
            default_resolution="720p",
            extra_defaults={"generate_audio": True},
        ),
    )
    put(
        r2v,
        vid(
            key="kling 4.5 preview reference",
            label="Kling 4.5 Preview · Reference→Video",
            mode="reference_to_video",
            endpoint="kling/v4.5-preview/reference-to-video",
            cost_estimate_usd=1.23,
            notes=(
                "1–9 reference stills, cited as @Image1. 3–45 seconds. "
                "1080p is $0.246/s. 480p is Draft Mode ($0.066/s); "
                "this app does not send the draft on to draft-to-video."
            ),
            image_field="image_urls",
            max_refs=9,
            prompt_citation_style="at",
            duration_choices=KLING45_DUR,
            default_duration="5",
            aspect_choices=KLING45_ASPECTS,
            default_aspect="auto",
            resolution_choices=KLING45_RES,
            default_resolution="1080p",
        ),
    )
    put(
        i2i,
        vid(
            key="ideogram 4.6 layerize",
            label="Ideogram 4.6 · Layerize",
            mode="image_to_image",
            endpoint="ideogram/v4.6/layerize",
            cost_estimate_usd=0.13,
            notes=(
                "Splits one still into a background and object layers. "
                "Prompt is optional. Resolution auto, 1K, or 2K. "
                "$0.04 per input image plus $0.03 per foreground layer."
            ),
            image_field="image_url",
            edit_model_key="ideogram 4.6 layerize",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=(),
            default_aspect="",
            omit_aspect_ratio=True,
            resolution_choices=("auto", "1K", "2K"),
            default_resolution="auto",
            supports_audio=False,
        ),
    )
    put(
        i2i,
        vid(
            key="krea 2 large i2i",
            label="Krea 2 Large · Image→Image",
            mode="image_to_image",
            endpoint="krea/v2/large/image-to-image",
            cost_estimate_usd=0.06,
            notes=(
                "Krea 2 Large image-to-image. prompt plus one image_url. "
                "Strength 0–1. $0.060 per image, $0.065 with style references."
            ),
            image_field="image_url",
            edit_model_key="krea 2 large i2i",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=KREA2_I2I_ASPECTS,
            default_aspect="Match source",
            resolution_choices=(),
            default_resolution="",
            supports_audio=False,
            supports_strength=True,
            max_refs=0,
        ),
    )
    put(
        i2i,
        vid(
            key="krea 2 medium i2i",
            label="Krea 2 Medium · Image→Image",
            mode="image_to_image",
            endpoint="krea/v2/medium/image-to-image",
            cost_estimate_usd=0.03,
            notes=(
                "Krea 2 Medium image-to-image. prompt plus one image_url. "
                "Strength 0–1. $0.030 per image, $0.035 with style references."
            ),
            image_field="image_url",
            edit_model_key="krea 2 medium i2i",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=KREA2_I2I_ASPECTS,
            default_aspect="Match source",
            resolution_choices=(),
            default_resolution="",
            supports_audio=False,
            supports_strength=True,
            max_refs=0,
        ),
    )
    put(
        i2i,
        vid(
            key="krea 2 medium turbo i2i",
            label="Krea 2 Medium Turbo · Image→Image",
            mode="image_to_image",
            endpoint="krea/v2/medium/turbo/image-to-image",
            cost_estimate_usd=0.015,
            notes=(
                "Krea 2 Medium Turbo image-to-image. prompt plus one image_url. "
                "Strength 0–1. $0.015 per image, $0.0175 with style references."
            ),
            image_field="image_url",
            edit_model_key="krea 2 medium turbo i2i",
            duration_choices=(),
            default_duration="",
            duration_param="",
            aspect_choices=KREA2_I2I_ASPECTS,
            default_aspect="Match source",
            resolution_choices=(),
            default_resolution="",
            supports_audio=False,
            supports_strength=True,
            max_refs=0,
        ),
    )

    # r2i stays empty; image edits above cover multi-still Muse.
    _ = r2i


def install_image_edits(models: dict[str, Any]) -> None:
    from app.fal.models import ImageEditModelSpec

    def put(spec: Any) -> None:
        models.setdefault(spec.key, spec)

    put(
        ImageEditModelSpec(
            key="flux 3.1 edit",
            label="Image · FLUX 3.1 Edit",
            endpoint="blackforestlabs/flux-3.1/edit-image",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=8,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=FLUX31_IMAGE_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=FLUX31_IMAGE_RES,
            default_resolution="1k",
            max_resolution="4k",
            default_output_format="jpeg",
            cost_per_image=0.03,
            resolution_cost_mult={"1K": 1.0, "2K": 2.0, "4K": 0.28 / 0.03},
            extra_defaults={"safety_tolerance": 2, "output_format": "jpeg"},
            notes=(
                "Best for editing a still on current Flux. prompt + image_urls. "
                "aspect auto or a ratio; resolution 1k/2k/4k. "
                "$0.03 at 1K, $0.06 at 2K, $0.28 at 4K."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="flux 3.1 fast edit",
            label="Image · FLUX 3.1 Fast Edit",
            endpoint="blackforestlabs/flux-3.1/fast/edit-image",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=8,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=FLUX31_IMAGE_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=FLUX31_IMAGE_RES,
            default_resolution="1k",
            max_resolution="4k",
            default_output_format="jpeg",
            cost_per_image=0.015,
            resolution_cost_mult={"1K": 1.0, "2K": 0.04 / 0.015, "4K": 0.11 / 0.015},
            extra_defaults={"safety_tolerance": 2, "output_format": "jpeg"},
            notes="Faster FLUX 3.1 edit. $0.015 at 1K, $0.04 at 2K, $0.11 at 4K.",
        )
    )
    put(
        ImageEditModelSpec(
            key="nano banana 3",
            label="Image · Nano Banana 3 (edit)",
            endpoint="google/nano-banana-3/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=8,
            max_num_images=4,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=NANO3_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=NANO3_RES,
            default_resolution="1K",
            max_resolution="8K",
            default_output_format="png",
            cost_per_image=0.08,
            supports_mask=True,
            extra_defaults={"safety_tolerance": "4", "output_format": "png"},
            notes=(
                "Best general still edit. Prompt plus image_urls, optional mask. "
                "Resolution 1K–8K. Also accepts a video_url on All Fal models."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="nano banana 3 upsample",
            label="Nano Banana 3 · Upsample",
            endpoint="google/nano-banana-3/upsample",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=4,
            max_num_images=1,
            aspect_ratio_param=None,
            resolution_param="resolution",
            allowed_resolutions=("2K", "4K", "8K"),
            default_resolution="2K",
            max_resolution="8K",
            default_output_format="png",
            cost_per_image=0.08,
            extra_defaults={"output_format": "png", "safety_tolerance": "4"},
            notes="Enlarges a still. No prompt on fal. Resolution 2K, 4K, or 8K.",
        )
    )
    put(
        ImageEditModelSpec(
            key="nano banana 3 segment",
            label="Nano Banana 3 · Segment",
            endpoint="google/nano-banana-3/segment",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=NANO3_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=NANO3_RES,
            default_resolution="2K",
            max_resolution="8K",
            cost_per_image=0.08,
            notes=(
                "Cuts objects out of one still. Prompt can name what to keep. "
                "For a list of object names, use All Fal models (objects)."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="nano banana 3 layers",
            label="Nano Banana 3 · Layers",
            endpoint="google/nano-banana-3/layer-decomposition",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=NANO3_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=NANO3_RES,
            default_resolution="2K",
            max_resolution="8K",
            cost_per_image=0.10,
            resolution_cost_mult={"1K": 1.0, "2K": 1.55, "4K": 2.4, "8K": 4.0},
            extra_defaults={"num_layers": 4, "thinking_level": "high"},
            notes=(
                "Splits one still into 3–6 aligned PNGs (layer 0 is the clean background). "
                "Pick the count, optional per-layer notes, and thinking level on this card. "
                "Aspect starts as the source photo's shape. About $0.10 at 1K; "
                "2K, 4K, and 8K cost more. One request, not a charge per layer."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="nano banana 3 perception",
            label="Nano Banana 3 · Dense Perception",
            endpoint="google/nano-banana-3/dense-perception",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=NANO3_ASPECTS,
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=NANO3_RES,
            default_resolution="2K",
            max_resolution="8K",
            cost_per_image=0.08,
            resolution_cost_mult={"1K": 1.0, "2K": 1.55, "4K": 2.4, "8K": 4.0},
            extra_defaults={"task": "metric_depth", "thinking_level": "high"},
            notes=(
                "One PNG map from a still: metric depth, surface normals, or "
                "instance segmentation. Pick the task on this card. "
                "About $0.08 at 1K; 2K, 4K, and 8K cost more."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="seedream 5.5 edit",
            label="Image · Seedream 5.5 (edit)",
            endpoint="bytedance/seedream/v5.5/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=10,
            max_num_images=4,
            aspect_ratio_param=None,
            image_size_param="image_size",
            allowed_resolutions=SEEDREAM55_SIZES,
            default_resolution="auto_2K",
            max_resolution="auto_2K",
            default_output_format="png",
            # Output tier plus $0.012 for the one source image fal always bills.
            cost_per_image=0.0645,
            resolution_cost_mult={
                "AUTO_1K": 0.042 / 0.0645,
                "AUTO_1.5K": 0.042 / 0.0645,
                "AUTO_2K": 1.0,
            },
            extra_defaults={"enable_safety_checker": True},
            notes=(
                "Current Seedream edit. Up to 10 reference stills. "
                "image_size auto_2K by default (also auto_1K and auto_1.5K)."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="gpt image 2.6 flare",
            label="Image · GPT Image 2.6 Flare (edit)",
            endpoint="openai/gpt-image-2.6/flare/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=16,
            max_num_images=4,
            aspect_ratio_param=None,
            allowed_aspect_ratios=GPT26_SIZES,
            default_aspect_ratio="auto",
            resolution_param=None,
            image_size_param="image_size",
            allowed_resolutions=GPT26_QUALITY,
            default_resolution="high",
            default_output_format="png",
            cost_per_image=0.24,
            supports_mask=True,
            extra_defaults={"quality": "high", "background": "auto"},
            notes=(
                "GPT Image 2.6 Flare edit. image_urls, optional mask, "
                "quality auto through max, background auto/transparent/opaque."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="gpt image 2.6 sunburst",
            label="Image · GPT Image 2.6 Sunburst (edit)",
            endpoint="openai/gpt-image-2.6/sunburst/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=16,
            max_num_images=4,
            aspect_ratio_param=None,
            allowed_aspect_ratios=GPT26_SIZES,
            default_aspect_ratio="auto",
            resolution_param=None,
            image_size_param="image_size",
            allowed_resolutions=GPT26_QUALITY,
            default_resolution="high",
            default_output_format="png",
            cost_per_image=0.24,
            supports_mask=True,
            extra_defaults={"quality": "high", "background": "auto"},
            notes="GPT Image 2.6 Sunburst edit. Same fields as Flare, aimed at precise multi-round edits.",
        )
    )
    put(
        ImageEditModelSpec(
            key="fibo 2 edit",
            label="Image · Fibo 2 (edit)",
            endpoint="bria/fibo-2/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=4,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=(
                "1:1",
                "16:9",
                "9:16",
                "4:3",
                "3:4",
                "4:5",
                "5:4",
                "3:2",
                "2:3",
                "21:9",
                "9:21",
            ),
            default_aspect_ratio="16:9",
            resolution_param=None,
            allowed_resolutions=(),
            default_resolution="",
            cost_per_image=0.04,
            supports_mask=True,
            notes="Licensed Fibo 2 edit. The prompt is sent as instruction. Optional mask.",
        )
    )
    put(
        ImageEditModelSpec(
            key="kling v4 i2i",
            label="Image · Kling 4.0 (edit)",
            endpoint="kling/v4/image-to-image",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=10,
            max_num_images=4,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=("auto", "16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3", "21:9"),
            default_aspect_ratio="auto",
            resolution_param="resolution",
            allowed_resolutions=("2K", "4K", "8K"),
            default_resolution="2K",
            max_resolution="8K",
            cost_per_image=0.063,
            resolution_cost_mult={"2K": 1.0, "4K": 0.094 / 0.063, "8K": 0.157 / 0.063},
            notes=(
                "Kling Image 4.0. 1–10 reference stills. "
                "$0.063 at 2K, $0.094 at 4K, $0.157 at 8K, plus $0.003 per reference."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="recraft remove background",
            label="Recraft · Remove Background",
            endpoint="recraft/remove-background",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param=None,
            resolution_param=None,
            allowed_resolutions=(),
            default_resolution="",
            default_output_format="png",
            cost_per_image=0.01,
            extra_defaults={"output_format": "png"},
            notes="Cuts the subject off the background. One still, no prompt. Also on the Remove background tool.",
        )
    )
    put(
        ImageEditModelSpec(
            key="muse image 2 edit",
            label="Image · Muse Image 2 (edit)",
            endpoint="meta/muse-image-2/edit",
            image_field="image_urls",
            multi_image=True,
            max_ref_images=10,
            max_num_images=10,
            aspect_ratio_param=None,
            image_size_param="image_size",
            allowed_resolutions=MUSE_IMAGE2_SIZES,
            default_resolution="landscape_16_9",
            default_output_format="png",
            cost_per_image=0.01,
            extra_defaults={"num_images": 1, "output_format": "png"},
            notes=(
                "Muse Image 2 edit. prompt plus 1–10 image_urls. "
                "image_size is a preset. $0.01 per image."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="pixelcut expand",
            label="Image · Pixelcut Expand",
            endpoint="pixelcut/expand",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param=None,
            resolution_param=None,
            allowed_resolutions=(),
            default_resolution="",
            default_output_format="png",
            cost_per_image=0.02,
            extra_defaults={
                "left": 256,
                "top": 256,
                "right": 256,
                "bottom": 256,
                "output_format": "png",
            },
            notes=(
                "Outpaints one still. No prompt. Defaults to 256 px on each side "
                "(0–2000). $0.02 per expanded image."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="ideogram 4.6 layerize",
            label="Image · Ideogram 4.6 Layerize",
            endpoint="ideogram/v4.6/layerize",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param=None,
            resolution_param="resolution",
            allowed_resolutions=("auto", "1K", "2K"),
            default_resolution="auto",
            max_resolution="2K",
            output_format_param=None,
            cost_per_image=0.04,
            notes=(
                "Splits one still into a background and object layers at 1K or 2K. "
                "Prompt is optional. $0.04 per input image plus $0.03 per foreground layer, "
                "capped at 30 foreground layers."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="krea 2 large i2i",
            label="Image · Krea 2 Large (image-to-image)",
            endpoint="krea/v2/large/image-to-image",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=KREA2_I2I_API_ASPECTS,
            default_aspect_ratio="1:1",
            resolution_param=None,
            image_size_param=None,
            allowed_resolutions=(),
            default_resolution="",
            output_format_param=None,
            cost_per_image=0.06,
            extra_defaults={
                "strength": 0.99,
                "creativity": "medium",
                "enable_safety_checker": True,
            },
            notes=(
                "Krea 2 Large image-to-image. Required prompt and image_url. "
                "Optional strength, aspect_ratio, creativity, seed. $0.060 per image."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="krea 2 medium i2i",
            label="Image · Krea 2 Medium (image-to-image)",
            endpoint="krea/v2/medium/image-to-image",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=KREA2_I2I_API_ASPECTS,
            default_aspect_ratio="1:1",
            resolution_param=None,
            image_size_param=None,
            allowed_resolutions=(),
            default_resolution="",
            output_format_param=None,
            cost_per_image=0.03,
            extra_defaults={
                "strength": 0.99,
                "creativity": "medium",
                "enable_safety_checker": True,
            },
            notes=(
                "Krea 2 Medium image-to-image. Required prompt and image_url. "
                "Optional strength, aspect_ratio, creativity, seed. $0.030 per image."
            ),
        )
    )
    put(
        ImageEditModelSpec(
            key="krea 2 medium turbo i2i",
            label="Image · Krea 2 Medium Turbo (image-to-image)",
            endpoint="krea/v2/medium/turbo/image-to-image",
            image_field="image_url",
            multi_image=False,
            max_ref_images=1,
            max_num_images=1,
            aspect_ratio_param="aspect_ratio",
            allowed_aspect_ratios=KREA2_I2I_API_ASPECTS,
            default_aspect_ratio="1:1",
            resolution_param=None,
            image_size_param=None,
            allowed_resolutions=(),
            default_resolution="",
            output_format_param=None,
            cost_per_image=0.015,
            extra_defaults={
                "strength": 0.99,
                "creativity": "medium",
                "enable_safety_checker": True,
            },
            notes=(
                "Krea 2 Medium Turbo image-to-image. Required prompt and image_url. "
                "Optional strength, aspect_ratio, creativity, seed. $0.015 per image."
            ),
        )
    )
