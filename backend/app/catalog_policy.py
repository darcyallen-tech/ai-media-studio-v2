"""
Curated-catalog replacements.

Older endpoints stay registered so code can still see them, but the
dropdowns skip anything in SUPERSEDED. resolve_model / find_audio follow
the chain onto the current endpoint, and the Create model list publishes
the same map so a saved project can say which model replaced the old one.
"""

from __future__ import annotations

# Old endpoint -> current endpoint. Values must be live fal ids.
SUPERSEDED: dict[str, str] = {
    # FLUX 3 image + the video lanes 3.1 actually replaces. Extend and
    # first-last stay on FLUX 3 (3.1 has no those routes).
    "blackforestlabs/flux-3/text-to-image": "blackforestlabs/flux-3.1/text-to-image",
    "blackforestlabs/flux-3/edit-image": "blackforestlabs/flux-3.1/edit-image",
    "blackforestlabs/flux-3/text-to-video": "blackforestlabs/flux-3.1/text-to-video",
    "blackforestlabs/flux-3/image-to-video": "blackforestlabs/flux-3.1/image-to-video",
    # Nano Banana 1 / 2 / Pro -> 3
    "fal-ai/nano-banana": "google/nano-banana-3",
    "fal-ai/nano-banana-2": "google/nano-banana-3",
    "fal-ai/nano-banana-pro": "google/nano-banana-3",
    "fal-ai/nano-banana/edit": "google/nano-banana-3/edit",
    "fal-ai/nano-banana-2/edit": "google/nano-banana-3/edit",
    "fal-ai/nano-banana-pro/edit": "google/nano-banana-3/edit",
    # Seedream 4.5 / 5.0 -> 5.5
    "bytedance/seedream/v5/pro/text-to-image": "bytedance/seedream/v5.5/text-to-image",
    "bytedance/seedream/v5/pro/edit": "bytedance/seedream/v5.5/edit",
    "fal-ai/bytedance/seedream/v4.5/text-to-image": "bytedance/seedream/v5.5/text-to-image",
    "fal-ai/bytedance/seedream/v4.5/edit": "bytedance/seedream/v5.5/edit",
    "fal-ai/bytedance/seedream/v5/lite/text-to-image": "bytedance/seedream/v5.5/text-to-image",
    # GPT Image 2 / 2.5 -> 2.6 (flare = speed, sunburst = precision)
    "openai/gpt-image-2": "openai/gpt-image-2.6/flare/text-to-image",
    "openai/gpt-image-2/edit": "openai/gpt-image-2.6/flare/edit",
    "openai/gpt-image-2.5/flare/text-to-image": "openai/gpt-image-2.6/flare/text-to-image",
    "openai/gpt-image-2.5/flare/edit": "openai/gpt-image-2.6/flare/edit",
    "openai/gpt-image-2.5/sunburst/text-to-image": "openai/gpt-image-2.6/sunburst/text-to-image",
    "openai/gpt-image-2.5/sunburst/edit": "openai/gpt-image-2.6/sunburst/edit",
    # Fibo 1 / 1.5 -> 2
    "bria/fibo-gen-1.5/text-to-image": "bria/fibo-2/generate",
    "bria/fibo-edit-1.5/edit": "bria/fibo-2/edit",
    "bria/fibo-edit/edit": "bria/fibo-2/edit",
    "fal-ai/recraft/v3/text-to-image": "fal-ai/recraft/v4/text-to-image",
    # Gemini Omni 1.1 -> 1.2
    "google/gemini-omni-flash/v1.1/text-to-video": "google/gemini-omni-flash/v1.2/text-to-video",
    "google/gemini-omni-flash/v1.1/image-to-video": "google/gemini-omni-flash/v1.2/image-to-video",
    "google/gemini-omni-flash/v1.1/reference-to-video": "google/gemini-omni-flash/v1.2/reference-to-video",
    "google/gemini-omni-flash/v1.1/edit": "google/gemini-omni-flash/v1.2/edit",
    # Wan 3.0 -> Happy Wan US Prime (Dec 2026)
    "alibaba/wan-3.0/text-to-video": "alibaba/happy-wan/us/prime/text-to-video",
    "alibaba/wan-3.0/image-to-video": "alibaba/happy-wan/us/prime/image-to-video",
    "alibaba/wan-3.0/reference-to-video": "alibaba/happy-wan/us/prime/reference-to-video",
    # Kling O1 / O3 / v2 / v3 -> Kling 4.0 (flash = the cheaper tier)
    "fal-ai/kling-video/o3/pro/text-to-video": "kling/v4/text-to-video",
    "fal-ai/kling-video/o3/standard/text-to-video": "kling/v4/flash/text-to-video",
    "fal-ai/kling-video/v3/pro/text-to-video": "kling/v4/text-to-video",
    "fal-ai/kling-video/v3/standard/text-to-video": "kling/v4/flash/text-to-video",
    "fal-ai/kling-video/o3/pro/image-to-video": "kling/v4/image-to-video",
    "fal-ai/kling-video/o3/standard/image-to-video": "kling/v4/flash/image-to-video",
    "fal-ai/kling-video/v3/pro/image-to-video": "kling/v4/image-to-video",
    "fal-ai/kling-video/v3/standard/image-to-video": "kling/v4/flash/image-to-video",
    "fal-ai/kling-video/o1/standard/image-to-video": "kling/v4/image-to-video",
    "fal-ai/kling-video/v2.5-turbo/pro/image-to-video": "kling/v4/flash/image-to-video",
    "fal-ai/kling-video/v2.6/pro/image-to-video": "kling/v4/image-to-video",
    "fal-ai/kling-video/o3/pro/video-to-video/edit": "kling/v4/video-to-video/edit",
    "fal-ai/kling-video/o3/standard/video-to-video/edit": "kling/v4/flash/video-to-video",
    "fal-ai/kling-video/o3/4k/video-to-video/edit": "kling/v4/video-to-video/edit",
    "fal-ai/kling-video/o3/4k/video-to-video/reference": "kling/v4/reference-to-video",
    "fal-ai/kling-video/o1/standard/video-to-video/edit": "kling/v4/flash/video-to-video",
    "fal-ai/kling-video/o1/video-to-video/edit": "kling/v4/video-to-video/edit",
    # Seedance 2.0 -> 2.5 (flash where that route exists)
    "bytedance/seedance-2.0/image-to-video": "bytedance/seedance-2.5/image-to-video",
    "bytedance/seedance-2.0/reference-to-video": "bytedance/seedance-2.5/reference-to-video",
    "bytedance/seedance-2.0/fast/image-to-video": "bytedance/seedance-2.5/flash/image-to-video",
    "bytedance/seedance-2.0/fast/reference-to-video": "bytedance/seedance-2.5/reference-to-video",
    "fal-ai/minimax/hailuo-02/standard/image-to-video": "minimax/h3/image-to-video",
    # Qwen Image 3 -> 3.5
    "alibaba/qwen-image-3/text-to-image": "alibaba/qwen-image-3.5/text-to-image",
    "alibaba/qwen-image-3/edit": "alibaba/qwen-image-3.5/edit",
    # Voice / music
    "fal-ai/elevenlabs/tts/eleven-v3": "elevenlabs/tts/eleven-v4",
    "fal-ai/elevenlabs/tts/turbo-v2.5": "elevenlabs/tts/eleven-v4-turbo",
    "fal-ai/minimax/speech-02-hd": "fal-ai/minimax/speech-2.8-hd",
    "fal-ai/minimax/speech-2.6-hd": "fal-ai/minimax/speech-2.8-hd",
    "fal-ai/elevenlabs/music": "elevenlabs/music/v2.5",
    "fal-ai/lyria2": "google/lyria-3.5",
    "fal-ai/lyria3/pro": "google/lyria-3.5",
    "google/lyria-3.5": "google/lyria-4",
    "fal-ai/minimax-music/v2.6": "minimax/music-3",
    # Removed 18 Dec 2026. The live Gemini Flash TTS id.
    "fal-ai/gemini-3.1-flash-tts": "google/gemini-3.8-flash-tts",
    # Sunsets 16 Jan 2027. Image precision is the faithful replacement.
    "fal-ai/topaz/upscale/image": "topaz/upscale/image/precision",
}


def successor_endpoint(endpoint: str | None) -> str | None:
    """Final live endpoint after following replacements. None if current."""
    cur = (endpoint or "").strip()
    if not cur:
        return None
    origin = cur
    seen: set[str] = set()
    while cur in SUPERSEDED and cur not in seen:
        seen.add(cur)
        cur = SUPERSEDED[cur]
    if cur == origin:
        return None
    return cur


def is_superseded(endpoint: str | None) -> bool:
    return successor_endpoint(endpoint) is not None
