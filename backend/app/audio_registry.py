"""
Audio utility models on fal.ai — music, SFX, video→SFX, voiceover, voice clone.

Minimal specs for the Audio tab (not a DAW).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Literal


Category = Literal["music", "sfx", "ambience", "video_sfx", "voiceover", "voice_clone"]
# per_second: cost_per_second × duration (Sonilo, ElevenLabs Music, …)
# flat_per_track: one price per generation regardless of length (Lyria 3 Pro)
# If fal starts billing Lyria by length, switch to per_sec and set cost_per_second.
PricingMode = Literal["per_sec", "per_second", "flat_per_track", "per_char"]


@dataclass(frozen=True)
class AudioSpec:
    key: str
    label: str
    category: Category
    endpoint: str
    cost_estimate_usd: float
    notes: str = ""
    supports_duration: bool = False
    duration_min_s: float = 3.0
    duration_max_s: float = 120.0
    duration_default_s: float = 30.0
    cost_per_second: float | None = None
    pricing_mode: PricingMode | None = None
    fixed_duration_s: float | None = None
    supports_voice: bool = False
    default_voice: str = "Rachel"
    # elevenlabs | minimax | grok — which default voice list / API shape
    voice_provider: str = "elevenlabs"
    # Soft/hard prompt length limit (chars). None = no enforced limit.
    max_prompt_chars: int | None = None
    extra_defaults: dict[str, Any] = field(default_factory=dict)
    # Keep callable via resolve; omit from default dropdowns
    hidden: bool = False

    def resolved_pricing_mode(self) -> str:
        raw = (self.pricing_mode or "").strip().lower()
        if raw in ("per_second", "per_sec"):
            return "per_sec"
        if raw in ("flat_per_track", "per_char"):
            return raw
        if self.category == "voiceover":
            return "per_char"
        if self.cost_per_second is not None:
            return "per_sec"
        return "flat_per_track"


# Built-in ElevenLabs voices (name or ID on fal endpoints)
ELEVENLABS_VOICES: list[str] = [
    "Rachel",
    "Aria",
    "Roger",
    "Sarah",
    "Laura",
    "Charlie",
    "George",
    "Callum",
    "River",
    "Liam",
    "Charlotte",
    "Alice",
    "Matilda",
    "Will",
    "Jessica",
    "Eric",
    "Chris",
    "Brian",
    "Daniel",
    "Lily",
    "Bill",
]

# Common MiniMax stock voice IDs (used when not a custom clone)
MINIMAX_VOICES: list[str] = [
    "Wise_Woman",
    "Friendly_Person",
    "Inspirational_girl",
    "Deep_Voice_Man",
    "Calm_Woman",
    "Casual_Guy",
    "Lively_Girl",
    "Patient_Man",
    "Young_Knight",
    "Determined_Man",
    "Lovely_Girl",
    "Decent_Boy",
    "Imposing_Manner",
    "Elegant_Man",
    "Abbess",
    "Sweet_Girl_2",
    "Exuberant_Girl",
]

# Gemini 3.8 Flash TTS prebuilt voices (fal enum).
GEMINI_TTS_VOICES: list[str] = [
    "Kore",
    "Aoede",
    "Charon",
    "Fenrir",
    "Puck",
    "Zephyr",
    "Leda",
    "Orus",
    "Achernar",
    "Achird",
    "Algenib",
    "Algieba",
    "Alnilam",
    "Autonoe",
    "Callirrhoe",
    "Despina",
    "Enceladus",
    "Erinome",
    "Gacrux",
    "Iapetus",
    "Laomedeia",
    "Pulcherrima",
    "Rasalgethi",
    "Sadachbia",
    "Sadaltager",
    "Schedar",
    "Sulafat",
    "Umbriel",
    "Vindemiatrix",
    "Zubenelgenubi",
]

# xAI Grok TTS stock voices (API expects lowercase ids)
# MAI-Voice-2.1 prebuilt voices (fal enum). Locale prefix sets the language.
MAI_VOICE_VOICES: list[str] = [
    "cs-CZ-Grant", "cs-CZ-Harper", "da-DK-Grant", "da-DK-Harper",
    "de-DE-Grant", "de-DE-Harper", "de-DE-Klaus", "de-DE-Mia",
    "en-AU-Isla", "en-GB-Emily", "en-GB-Harry", "en-IN-Dhruv", "en-IN-Priya",
    "en-US-Ethan", "en-US-Grant", "en-US-Harper", "en-US-Iris", "en-US-Jasper",
    "en-US-Olivia", "en-US-Sage", "es-ES-Marta", "es-MX-Alejo", "es-MX-Grant",
    "es-MX-Harper", "es-MX-Valeria", "fi-FI-Grant", "fi-FI-Harper",
    "fr-FR-Grant", "fr-FR-Harper", "fr-FR-Marc", "fr-FR-Soleil",
    "hi-IN-Arjun", "hi-IN-Dhruv", "hi-IN-Grant", "hi-IN-Harper", "hi-IN-Kavya",
    "hi-IN-Priya", "hu-HU-Bence", "hu-HU-Grant", "hu-HU-Harper", "hu-HU-Levente",
    "hu-HU-Lilla", "hu-HU-Reka", "id-ID-Grant", "id-ID-Harper", "it-IT-Grant",
    "it-IT-Harper", "it-IT-Luca", "it-IT-Rosa", "ko-KR-Grant", "ko-KR-Haena",
    "ko-KR-Harper", "ko-KR-Junho", "nb-NO-Grant", "nb-NO-Harper", "nl-NL-Grant",
    "nl-NL-Harper", "nl-NL-Sander", "pl-PL-Grant", "pl-PL-Harper", "pt-BR-Caio",
    "pt-BR-Grant", "pt-BR-Harper", "pt-BR-Luana", "pt-BR-Pedro", "pt-BR-Rafael",
    "pt-PT-Grant", "pt-PT-Harper", "pt-PT-Rui", "ro-RO-Andrei", "ro-RO-Elena",
    "ro-RO-Grant", "ro-RO-Harper", "ro-RO-Ioana", "ro-RO-Radu", "ru-RU-Grant",
    "ru-RU-Harper", "ru-RU-Lev", "ru-RU-Masha", "sv-SE-Grant", "sv-SE-Harper",
    "th-TH-Grant", "th-TH-Harper", "th-TH-Krit", "th-TH-Nattapong", "tr-TR-Aydin",
    "tr-TR-Elif", "tr-TR-Grant", "tr-TR-Harper", "vi-VN-Grant", "vi-VN-Harper",
    "zh-CN-Bo", "zh-CN-Grant", "zh-CN-Harper", "zh-CN-Lan", "zh-CN-Mei", "zh-CN-Wei",
]
MAI_VOICE_STYLES: frozenset[str] = frozenset(
    {
        "adventurous", "agent", "angry", "audiobook", "caringempathy", "confused",
        "curious", "customer_call_center", "determined", "disgusted", "educational",
        "embarrassed", "encouraging", "excited", "fearful", "friendlycheerful",
        "happy", "hopeful", "jealous", "joyful", "narrator", "neutral", "nostalgic",
        "reflective", "regretful", "relieved", "sad", "saddisappointed", "serious",
        "shouting", "softvoice", "surprised", "whispering",
    }
)

# xAI Grok TTS stock voices (API expects lowercase ids)
GROK_VOICES: list[str] = [
    "Eve",
    "Ara",
    "Leo",
    "Rex",
    "Sal",
]

# Qwen Audio 3.1 voice ids from the live fal enum (Dec 2026).
QWEN_VOICES: list[str] = [
    "longanhuan_v3.1",
    "longanlingxin_v3.1",
    "longanfengyue_v3.1",
    "xunanchuan_v3.1",
]

# Back-compat alias used by older UI
TTS_VOICES = ELEVENLABS_VOICES


# --- Music ---
MUSIC_MODELS: dict[str, AudioSpec] = {
    "elevenlabs music v2.5": AudioSpec(
        key="elevenlabs music v2.5",
        label="ElevenLabs Music v2.5",
        category="music",
        endpoint="elevenlabs/music/v2.5",
        cost_estimate_usd=0.60,
        notes=(
            "ElevenLabs Music v2.5 on fal. Simple prompt mode (no composition plan). "
            "Duration 3s–600s via music_length_ms. "
            "Est. $0.60 per output minute, rounded up."
        ),
        supports_duration=True,
        duration_min_s=3.0,
        duration_max_s=600.0,
        duration_default_s=30.0,
        pricing_mode="flat_per_track",
        extra_defaults={"output_format": "mp3_48000_192"},
    ),
    "lyria 4": AudioSpec(
        key="lyria 4",
        label="Lyria 4",
        category="music",
        endpoint="google/lyria-4",
        cost_estimate_usd=0.10,
        notes=(
            "Google Lyria 4 on fal. One prompt (style, then lyrics when sung). "
            "Length is steered in the prompt, about 45 seconds to 5 minutes. "
            "Est. $0.10 per generation, regardless of duration or format."
        ),
        supports_duration=True,
        duration_min_s=45.0,
        duration_max_s=300.0,
        duration_default_s=60.0,
        pricing_mode="flat_per_track",
        max_prompt_chars=5000,
        extra_defaults={"output_format": "mp3"},
    ),
    "mureka 9.6 song": AudioSpec(
        key="mureka 9.6 song",
        label="Mureka 9.6 Song",
        category="music",
        endpoint="mureka/v9.6/generate/song",
        cost_estimate_usd=0.50,
        notes=(
            "Mureka 9.6 song. Prompt is enough; lyrics are sent separately when sung. "
            "Duration 120–300s when set. $0.15 with lyrics, $0.50 from a prompt alone."
        ),
        supports_duration=True,
        duration_min_s=120.0,
        duration_max_s=300.0,
        duration_default_s=120.0,
        pricing_mode="flat_per_track",
        max_prompt_chars=2000,
        extra_defaults={"output_format": "mp3", "num_outputs": 1},
    ),
    "mureka 9.6 instrumental": AudioSpec(
        key="mureka 9.6 instrumental",
        label="Mureka 9.6 Instrumental",
        category="music",
        endpoint="mureka/v9.6/generate/instrumental",
        cost_estimate_usd=0.15,
        notes=(
            "Mureka 9.6 instrumental. Prompt only, no vocals. "
            "Duration 120–300s when set. Est. $0.15 per track."
        ),
        supports_duration=True,
        duration_min_s=120.0,
        duration_max_s=300.0,
        duration_default_s=120.0,
        pricing_mode="flat_per_track",
        max_prompt_chars=1024,
        extra_defaults={"output_format": "mp3", "num_outputs": 1},
    ),
    "lyria 3.5": AudioSpec(
        key="lyria 3.5",
        label="Lyria 3.5",
        category="music",
        endpoint="google/lyria-3.5",
        cost_estimate_usd=0.10,
        notes=(
            "Google Lyria 3.5 on fal. One prompt (style, then lyrics when sung). "
            "Length is model-chosen and steered in the prompt, not a duration field. "
            "Optional image_url from a source still. Est. $0.10 per generation."
        ),
        supports_duration=True,
        duration_min_s=15.0,
        duration_max_s=180.0,
        duration_default_s=30.0,
        pricing_mode="flat_per_track",
        extra_defaults={},
    ),
    "minimax music 3": AudioSpec(
        key="minimax music 3",
        label="MiniMax Music 3",
        category="music",
        endpoint="minimax/music-3",
        cost_estimate_usd=0.12,
        notes=(
            "MiniMax Music 3 — full songs up to 5 min. Prompt = style/arrangement; "
            "lyrics sent as [instrumental] when Instrumental is on. $0.002/s."
        ),
        supports_duration=True,
        duration_min_s=15.0,
        duration_max_s=300.0,
        duration_default_s=60.0,
        cost_per_second=0.002,
        pricing_mode="per_sec",
        extra_defaults={},
    ),
    "minimax music 2.6": AudioSpec(
        key="minimax music 2.6",
        label="MiniMax Music 2.6",
        category="music",
        endpoint="fal-ai/minimax-music/v2.6",
        cost_estimate_usd=0.15,
        notes="Default. Full tracks from style prompt. Instrumental-friendly for listings.",
        supports_duration=False,
        pricing_mode="flat_per_track",
        extra_defaults={
            "is_instrumental": True,
            "lyrics_optimizer": False,
        },
        hidden=True,
    ),
    "sonilo text music": AudioSpec(
        key="sonilo text music",
        label="Sonilo v1.1 Text-to-Music",
        category="music",
        endpoint="sonilo/v1.1/text-to-music",
        cost_estimate_usd=0.225,
        notes=(
            "Licensed commercial-use text → music. Prompt = style/mood/arrangement. "
            "Exact duration (max 10 min). $0.0025/s on fal."
        ),
        supports_duration=True,
        duration_min_s=10.0,
        duration_max_s=600.0,
        duration_default_s=90.0,
        cost_per_second=0.0025,
        pricing_mode="per_sec",
        extra_defaults={
            "num_samples": 1,
        },
    ),
    "elevenlabs music": AudioSpec(
        key="elevenlabs music",
        label="ElevenLabs Music (v1/v2)",
        category="music",
        endpoint="fal-ai/elevenlabs/music",
        cost_estimate_usd=0.12,
        notes=(
            "Earlier ElevenLabs Music on fal (v1/v2). Duration 3s–3 min. "
            "Kept below Music v2.5."
        ),
        supports_duration=True,
        duration_min_s=3.0,
        duration_max_s=180.0,
        duration_default_s=30.0,
        cost_per_second=0.0133,  # ~$0.80/min on fal
        pricing_mode="per_sec",
        extra_defaults={
            "force_instrumental": True,
            "output_format": "mp3_44100_128",
        },
    ),
    "lyria 3 pro": AudioSpec(
        key="lyria 3 pro",
        label="Google Lyria 3 Pro",
        category="music",
        endpoint="fal-ai/lyria3/pro",
        cost_estimate_usd=0.08,
        notes=(
            "Google Lyria 3 Pro — full songs up to 3 min (commercial use on fal). "
            "Duration is steered in the prompt (no duration API field). Est. $0.08/track."
        ),
        supports_duration=True,
        duration_min_s=15.0,
        duration_max_s=180.0,
        duration_default_s=30.0,
        pricing_mode="flat_per_track",
        extra_defaults={},
    ),
    "lyria 2": AudioSpec(
        key="lyria 2",
        label="Google Lyria 2",
        category="music",
        endpoint="fal-ai/lyria2",
        cost_estimate_usd=0.06,
        notes="Google Lyria 2 — ~30s clips. Great ambient / mood beds.",
        supports_duration=False,
        fixed_duration_s=30.0,
        pricing_mode="flat_per_track",
        extra_defaults={
            "negative_prompt": "vocals, lyrics, speech, low quality",
        },
        hidden=True,
    ),
    "stable audio 25": AudioSpec(
        key="stable audio 25",
        label="Stable Audio 2.5",
        category="music",
        endpoint="fal-ai/stable-audio-25/text-to-audio",
        cost_estimate_usd=0.20,
        notes="Stability AI music/SFX beds — longer ambient beds when needed.",
        supports_duration=True,
        duration_min_s=5.0,
        duration_max_s=190.0,
        duration_default_s=30.0,
        cost_per_second=0.01,
        pricing_mode="per_sec",
        extra_defaults={},
    ),
}

# --- Ambience beds (continuous background, not one-shot SFX) ---
# ElevenLabs SFX is intentionally omitted here: short one-shots, not ambience beds.
AMBIENCE_MODELS: dict[str, AudioSpec] = {
    "stable audio 25 ambience": AudioSpec(
        key="stable audio 25 ambience",
        label="Stable Audio 2.5 Ambience",
        category="ambience",
        endpoint="fal-ai/stable-audio-25/text-to-audio",
        cost_estimate_usd=0.20,
        notes=(
            "Default. Best for 15–60s+ environmental beds. "
            "Use a pure ambience prompt (no music / no melody)."
        ),
        supports_duration=True,
        duration_min_s=15.0,
        duration_max_s=190.0,
        duration_default_s=30.0,
        cost_per_second=0.01,
        pricing_mode="per_sec",
        extra_defaults={},
    ),
}

# --- Text → Sound effects ---
# Stable Audio 2.5 stays on Music / Ambience (same endpoint, longer beds).
# It is not duplicated here; Stable Audio 3 Small SFX is the dedicated SFX SKU.
SFX_MODELS: dict[str, AudioSpec] = {
    "elevenlabs sfx v3": AudioSpec(
        key="elevenlabs sfx v3",
        label="ElevenLabs Sound Effects V3",
        category="sfx",
        endpoint="elevenlabs/sound-effects/v3",
        cost_estimate_usd=0.04,
        notes=(
            "Default. Text → SFX (0.5–30s). Optional seamless loop. "
            "$0.002/s on fal. Replaces Sound Effects V2 (retires 1 Feb 2027)."
        ),
        supports_duration=True,
        duration_min_s=0.5,
        duration_max_s=30.0,
        duration_default_s=5.0,
        cost_per_second=0.002,
        pricing_mode="per_sec",
        max_prompt_chars=450,
        extra_defaults={
            "prompt_influence": 0.3,
            "output_format": "mp3_44100_128",
            "loop": False,
        },
    ),
    "sonilo text sfx": AudioSpec(
        key="sonilo text sfx",
        label="Sonilo Text-to-SFX",
        category="sfx",
        endpoint="sonilo/v1.1/text-to-sound-effects",
        cost_estimate_usd=0.0144,
        notes=(
            "Sonilo commercial-use text → SFX. Duration 0.5–180s (fal default 8s). "
            "$0.0018/s. One sample."
        ),
        supports_duration=True,
        duration_min_s=0.5,
        duration_max_s=180.0,
        duration_default_s=8.0,
        cost_per_second=0.0018,
        pricing_mode="per_sec",
        extra_defaults={
            "audio_format": "mp3",
        },
    ),
    "mirelo sfx 2.1 text": AudioSpec(
        key="mirelo sfx 2.1 text",
        label="Mirelo SFX 2.1 (Text-to-Audio)",
        category="sfx",
        endpoint="mirelo-ai/sfx2.1/text-to-audio",
        cost_estimate_usd=0.60,
        notes=(
            "Stereo text → SFX or ambience, 0.1–600s (default 30s). "
            "$0.020/s per sample. The app always requests one sample. "
            "SFX 2.0 stays in the list."
        ),
        supports_duration=True,
        duration_min_s=0.1,
        duration_max_s=600.0,
        duration_default_s=30.0,
        cost_per_second=0.020,
        pricing_mode="per_sec",
        max_prompt_chars=2000,
        extra_defaults={
            "num_samples": 1,
            "upload_audio_format": "wav",
        },
    ),
    "mirelo sfx 2.0 text": AudioSpec(
        key="mirelo sfx 2.0 text",
        label="Mirelo SFX 2.0 (Text-to-Audio)",
        category="sfx",
        endpoint="mirelo-ai/sfx2.0/text-to-audio",
        cost_estimate_usd=0.45,
        notes=(
            "Text → SFX or ambience, 0.1–600s (default 30s). "
            "$0.015/s per sample. The app always requests one sample."
        ),
        supports_duration=True,
        duration_min_s=0.1,
        duration_max_s=600.0,
        duration_default_s=30.0,
        cost_per_second=0.015,
        pricing_mode="per_sec",
        max_prompt_chars=2000,
        extra_defaults={
            "num_samples": 1,
            "upload_audio_format": "wav",
        },
    ),
    "stable audio 3 sfx": AudioSpec(
        key="stable audio 3 sfx",
        label="Stable Audio 3 Small SFX",
        category="sfx",
        endpoint="fal-ai/stable-audio-3/small/sfx/text-to-audio",
        cost_estimate_usd=0.0206,
        notes=(
            "Stable Audio 3 Small SFX. Duration 1–120s (default 30s). "
            "Est. $0.0206 per audio."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=120.0,
        duration_default_s=30.0,
        pricing_mode="flat_per_track",
        extra_defaults={
            "output_format": "mp3",
        },
    ),
    "cassetteai sfx": AudioSpec(
        key="cassetteai sfx",
        label="CassetteAI Sound Effects",
        category="sfx",
        endpoint="cassetteai/sound-effects-generator",
        cost_estimate_usd=0.01,
        notes=(
            "CassetteAI text → SFX. Duration is a required integer, 1–30s. "
            "Est. $0.01 per generation. Returns WAV."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=30.0,
        duration_default_s=5.0,
        pricing_mode="flat_per_track",
        extra_defaults={},
    ),
}

# --- Video → SFX / video-to-audio ---
# Order matters: first entry is the UI default.
# Prefer audio-track models first (Resolve A1 layering); muxed video models labeled clearly.
# controlfoley (fal-ai/controlfoley) is omitted — OpenAPI 404 / not stable on fal.
VIDEO_SFX_MODELS: dict[str, AudioSpec] = {
    "mirelo sfx 2.1": AudioSpec(
        key="mirelo sfx 2.1",
        label="Mirelo SFX 2.1 (audio track · Resolve A1)",
        category="video_sfx",
        endpoint="mirelo-ai/sfx2.1/video-to-audio",
        cost_estimate_usd=0.20,
        notes=(
            "Stereo synced SFX track. Optional prompt. "
            "$0.020/s. The app requests one sample. Speech in the source is kept. "
            "SFX 2.0 stays in the list."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=600.0,
        duration_default_s=10.0,
        cost_per_second=0.020,
        extra_defaults={
            "num_samples": 1,
            "preserve_speech": True,
            "_prompt_field": "text_prompt",
            "_max_video_seconds": 600.0,
            "_max_file_mb": 200.0,
            "_output_kind": "audio",
        },
    ),
    "mirelo sfx 2.0": AudioSpec(
        key="mirelo sfx 2.0",
        label="Mirelo SFX 2.0 (audio track · Resolve A1)",
        category="video_sfx",
        endpoint="mirelo-ai/sfx2.0/video-to-audio",
        cost_estimate_usd=0.15,
        notes=(
            "Default. Synced SFX track only. Optional prompt. "
            "$0.015/s. The app requests one sample. Speech in the source is kept."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=600.0,
        duration_default_s=10.0,
        cost_per_second=0.015,
        extra_defaults={
            "num_samples": 1,
            "preserve_speech": True,
            "_prompt_field": "text_prompt",
            "_max_video_seconds": 600.0,
            "_max_file_mb": 200.0,
            "_output_kind": "audio",
        },
    ),
    "sonilo video sfx": AudioSpec(
        key="sonilo video sfx",
        label="Sonilo Video-to-SFX (audio track)",
        category="video_sfx",
        endpoint="sonilo/v1.1/video-to-sound-effects",
        cost_estimate_usd=0.09,
        notes=(
            "Commercial-use video → matching SFX track. Optional prompt steers scenes. "
            "Returns audio for Resolve layering. $0.009/s."
        ),
        cost_per_second=0.009,
        duration_default_s=10.0,
        extra_defaults={
            "audio_format": "mp3",
            "_max_file_mb": 250.0,
            "_output_kind": "audio",
        },
    ),
    "kling video to audio": AudioSpec(
        key="kling video to audio",
        label="Kling Video-to-Audio (audio + muxed)",
        category="video_sfx",
        endpoint="fal-ai/kling-video/video-to-audio",
        cost_estimate_usd=0.035,
        notes=(
            "Fixed ~$0.035/clip. Maps Style/Pace prompt → sound_effect_prompt "
            "(max 200 chars). mp4/mov, typically short clips (≈3–20s, ≤100 MB). "
            "Returns audio track + muxed video."
        ),
        # Fixed per-job pricing (not duration-based)
        cost_per_second=None,
        max_prompt_chars=200,
        extra_defaults={
            "asmr_mode": False,
            "background_music_prompt": "none, no music, silent background bed",
            "_prompt_field": "sound_effect_prompt",
            "_max_video_seconds": 20.0,
            "_min_video_seconds": 3.0,
            "_max_file_mb": 100.0,
            "_output_kind": "audio",
        },
    ),
    "mmaudio v2": AudioSpec(
        key="mmaudio v2",
        label="MMAudio V2 (muxed video)",
        category="video_sfx",
        endpoint="fal-ai/mmaudio-v2",
        cost_estimate_usd=0.008,
        notes=(
            "Synced video→audio (prompt required). Duration 1–30s. $0.001/s. "
            "Fal returns muxed video; the app extracts the audio track for Resolve."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=30.0,
        duration_default_s=8.0,
        cost_per_second=0.001,
        max_prompt_chars=None,
        extra_defaults={
            "num_steps": 25,
            "cfg_strength": 4.5,
            "negative_prompt": (
                "music, voiceover, dialogue, speech, narration, "
                "distortion, reverb wash"
            ),
            "_prefer_video": True,
            "_max_video_seconds": 30.0,
            "_max_file_mb": 200.0,
            "_output_kind": "muxed",
        },
    ),
    "sonilo video sfx mix": AudioSpec(
        key="sonilo video sfx mix",
        label="Sonilo Video+SFX Mix (muxed video)",
        category="video_sfx",
        endpoint="sonilo/v1.1/video-to-video-sound-effects",
        cost_estimate_usd=0.09,
        notes=(
            "Returns video with generated SFX mixed in, plus a separate audio track "
            "when Fal provides one. $0.009/s."
        ),
        cost_per_second=0.009,
        duration_default_s=10.0,
        extra_defaults={
            "audio_format": "mp3",
            "_prefer_video": True,
            "_max_file_mb": 250.0,
            "_output_kind": "muxed",
        },
    ),
    "mirelo sfx 2.1 mix": AudioSpec(
        key="mirelo sfx 2.1 mix",
        label="Mirelo SFX 2.1 Video+SFX Mix (muxed video)",
        category="video_sfx",
        endpoint="mirelo-ai/sfx2.1/video-to-video",
        cost_estimate_usd=0.20,
        notes=(
            "Returns the clip with generated stereo SFX mixed in. "
            "$0.020/s. The app requests one sample."
        ),
        supports_duration=True,
        duration_min_s=1.0,
        duration_max_s=600.0,
        duration_default_s=10.0,
        cost_per_second=0.020,
        extra_defaults={
            "num_samples": 1,
            "preserve_speech": True,
            "_prompt_field": "text_prompt",
            "_prefer_video": True,
            "_max_video_seconds": 600.0,
            "_max_file_mb": 200.0,
            "_output_kind": "muxed",
        },
    ),
}

# --- Voiceover (TTS) ---
VOICEOVER_MODELS: dict[str, AudioSpec] = {
    "minimax speech 2.8 hd": AudioSpec(
        key="minimax speech 2.8 hd",
        label="MiniMax Speech 2.8 HD",
        category="voiceover",
        endpoint="fal-ai/minimax/speech-2.8-hd",
        cost_estimate_usd=0.04,
        notes=(
            "MiniMax Speech 2.8 HD TTS. $0.10 / 1k characters. "
            "Emotion + speed. Replaces Speech 02 HD in the list."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Wise_Woman",
        voice_provider="minimax",
        extra_defaults={
            "output_format": "url",
        },
    ),
    "minimax speech 2.6 hd": AudioSpec(
        key="minimax speech 2.6 hd",
        label="MiniMax Speech 2.6 HD",
        category="voiceover",
        endpoint="fal-ai/minimax/speech-2.6-hd",
        cost_estimate_usd=0.04,
        notes=(
            "MiniMax Speech 2.6 HD TTS. $0.10 / 1k characters. "
            "Emotion + speed."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Wise_Woman",
        voice_provider="minimax",
        extra_defaults={
            "output_format": "url",
        },
    ),
    "minimax speech 02 hd": AudioSpec(
        key="minimax speech 02 hd",
        label="MiniMax Speech 02 HD",
        category="voiceover",
        endpoint="fal-ai/minimax/speech-02-hd",
        cost_estimate_usd=0.04,
        notes=(
            "Default for My Voices. MiniMax HD TTS with emotion + speed control. "
            "Empty prompt → flat catalog estimate; per-character when a script is set "
            "(optional char-count param later)."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Wise_Woman",
        voice_provider="minimax",
        extra_defaults={
            "output_format": "url",
        },
        hidden=True,
    ),
    "grok tts": AudioSpec(
        key="grok tts",
        label="Grok TTS",
        category="voiceover",
        endpoint="xai/tts/v1",
        cost_estimate_usd=0.02,
        notes=(
            "xAI Grok TTS via fal. Voices: Eve, Ara, Leo, Rex, Sal. "
            "Delivery notes map to wrapping tags (slow/soft/whisper); "
            "script can also use [laugh], [pause], [sigh]. "
            "Empty prompt → flat catalog estimate; per-character when a script is set."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Eve",
        voice_provider="grok",
        extra_defaults={
            "language": "auto",
        },
    ),
    "elevenlabs v3": AudioSpec(
        key="elevenlabs v3",
        label="ElevenLabs Eleven v3",
        category="voiceover",
        endpoint="fal-ai/elevenlabs/tts/eleven-v3",
        cost_estimate_usd=0.05,
        notes=(
            "Natural TTS. Tags: [laughs], [whispers]. Stock voices. "
            "Empty prompt → flat catalog estimate; per-character when a script is set."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Rachel",
        voice_provider="elevenlabs",
        extra_defaults={"stability": 0.5},
    ),
    "elevenlabs turbo": AudioSpec(
        key="elevenlabs turbo",
        label="ElevenLabs Turbo v2.5",
        category="voiceover",
        endpoint="fal-ai/elevenlabs/tts/turbo-v2.5",
        cost_estimate_usd=0.03,
        notes=(
            "Fast multilingual TTS for quick listing reads. "
            "Empty prompt → flat catalog estimate; per-character when a script is set."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Rachel",
        voice_provider="elevenlabs",
        extra_defaults={
            "stability": 0.5,
            "similarity_boost": 0.75,
            "speed": 1.0,
        },
    ),
    "elevenlabs v4": AudioSpec(
        key="elevenlabs v4",
        label="ElevenLabs Eleven v4",
        category="voiceover",
        endpoint="elevenlabs/tts/eleven-v4",
        cost_estimate_usd=0.05,
        notes=(
            "Current ElevenLabs voice. Stock voices, including Rachel. "
            "Tags such as [laughs] still work. Stability and similarity are sent; "
            "this model has no speed or style field."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Rachel",
        voice_provider="elevenlabs",
        extra_defaults={"stability": 0.5, "similarity_boost": 0.75},
    ),
    "elevenlabs v4 turbo": AudioSpec(
        key="elevenlabs v4 turbo",
        label="ElevenLabs Eleven v4 Turbo",
        category="voiceover",
        endpoint="elevenlabs/tts/eleven-v4-turbo",
        cost_estimate_usd=0.03,
        notes=(
            "Faster Eleven v4 for listing reads. Same voices as Eleven v4. "
            "No speed or style field on this endpoint."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Rachel",
        voice_provider="elevenlabs",
        extra_defaults={"stability": 0.5, "similarity_boost": 0.75},
    ),
    "qwen tts 3.1": AudioSpec(
        key="qwen tts 3.1",
        label="Qwen TTS 3.1",
        category="voiceover",
        endpoint="alibaba/qwen-audio-3.1-tts/plus",
        cost_estimate_usd=0.02,
        notes=(
            "Qwen Audio 3.1 Plus. Language defaults to Auto. "
            "Delivery notes are sent as the instruction field, not spoken aloud."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="longanhuan_v3.1",
        voice_provider="qwen",
        extra_defaults={"language": "Auto"},
    ),
    "qwen tts 3.1 flash": AudioSpec(
        key="qwen tts 3.1 flash",
        label="Qwen TTS 3.1 Flash",
        category="voiceover",
        endpoint="alibaba/qwen-audio-3.1-tts/flash",
        cost_estimate_usd=0.01,
        notes=(
            "Faster Qwen Audio 3.1. Same four voices and Auto language as Plus. "
            "Fal bills this one by tokens ($0.23 per million input, $1.87 per million output), "
            "not by the character, so the label stays a flat planning figure."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="longanhuan_v3.1",
        voice_provider="qwen",
        extra_defaults={"language": "Auto"},
    ),
    "gemini 3.8 flash tts": AudioSpec(
        key="gemini 3.8 flash tts",
        label="Gemini 3.8 Flash TTS",
        category="voiceover",
        endpoint="google/gemini-3.8-flash-tts",
        cost_estimate_usd=0.05,
        notes=(
            "Replaces fal-ai/gemini-3.1-flash-tts, removed 18 Dec 2026. "
            "Spoken text is the prompt. Delivery notes go to style_instructions "
            "and are not spoken. $0.045 per 1,000 characters of spoken text. "
            "Default voice Kore."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="Kore",
        voice_provider="gemini",
        extra_defaults={},
    ),
    "mai voice 2.1": AudioSpec(
        key="mai voice 2.1",
        label="MAI-Voice-2.1",
        category="voiceover",
        endpoint="microsoft/mai-voice-2.1/text-to-speech",
        cost_estimate_usd=0.02,
        notes=(
            "Microsoft expressive TTS. Spoken text is the text field. "
            "Default voice en-US-Harper. $0.022 per 1,000 characters. "
            "A delivery note is sent as style only when it matches a fal style name."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="en-US-Harper",
        voice_provider="mai",
        extra_defaults={"output_format": "mp3"},
    ),
    "mai voice 2.1 flash": AudioSpec(
        key="mai voice 2.1 flash",
        label="MAI-Voice-2.1 Flash",
        category="voiceover",
        endpoint="microsoft/mai-voice-2.1/flash/text-to-speech",
        cost_estimate_usd=0.02,
        notes=(
            "Faster MAI-Voice-2.1. Same voices and text field. "
            "$0.015 per 1,000 characters. Default voice en-US-Harper."
        ),
        pricing_mode="per_char",
        supports_voice=True,
        default_voice="en-US-Harper",
        voice_provider="mai",
        extra_defaults={"output_format": "mp3"},
    ),
}

# --- Voice clone ---
# ElevenLabs Instant Voice Clone is not exposed as a standalone fal clone endpoint;
# MiniMax is the practical option that integrates with Voiceover (My Voices).
VOICE_CLONE_MODELS: dict[str, AudioSpec] = {
    "minimax voice clone": AudioSpec(
        key="minimax voice clone",
        label="MiniMax Voice Clone",
        category="voice_clone",
        endpoint="fal-ai/minimax/voice-clone",
        cost_estimate_usd=1.50,
        notes=(
            "Primary clone path on fal. ≥10s clean speech. Est. ~$1.50 per clone. "
            "Use the voice in Voiceover (MiniMax) within 7 days to keep it active. "
            "No second practical clone endpoint on fal for this workflow yet."
        ),
        extra_defaults={
            "noise_reduction": True,
            "need_volume_normalization": True,
            "model": "speech-02-hd",
            "text": (
                "Hello, this is a preview of your cloned voice for listing videos. "
                "Welcome to this beautiful home."
            ),
        },
    ),
}


def music_labels() -> list[str]:
    return [s.label for s in MUSIC_MODELS.values() if not getattr(s, "hidden", False)]


def sfx_labels() -> list[str]:
    return [s.label for s in SFX_MODELS.values() if not getattr(s, "hidden", False)]


def ambience_labels() -> list[str]:
    return [s.label for s in AMBIENCE_MODELS.values() if not getattr(s, "hidden", False)]


def video_sfx_labels() -> list[str]:
    return [s.label for s in VIDEO_SFX_MODELS.values() if not getattr(s, "hidden", False)]


def voiceover_labels() -> list[str]:
    return [s.label for s in VOICEOVER_MODELS.values() if not getattr(s, "hidden", False)]


def voice_clone_labels() -> list[str]:
    return [s.label for s in VOICE_CLONE_MODELS.values() if not getattr(s, "hidden", False)]


_AUDIO_ALIASES = {
    "elevenlabs sfx v2": "elevenlabs sfx v3",
    "audio:elevenlabs sfx v2": "elevenlabs sfx v3",
    "fal-ai/elevenlabs/sound-effects/v2": "elevenlabs sfx v3",
    "elevenlabs sound effects v2": "elevenlabs sfx v3",
    "mirelo sfx v1.5": "mirelo sfx 2.0",
    "audio:mirelo sfx v1.5": "mirelo sfx 2.0",
    "mirelo-ai/sfx-v1.5/video-to-audio": "mirelo sfx 2.0",
    "mirelo sfx v1.5 (audio track · resolve a1)": "mirelo sfx 2.0",
    "mirelo sfx v1": "mirelo sfx 2.0",
    "mirelo-ai/sfx-v1/video-to-audio": "mirelo sfx 2.0",
    "mirelo-ai/sfx-v1.0/video-to-audio": "mirelo sfx 2.0",
    "mirelo-ai/sfx1.6/video-to-audio": "mirelo sfx 2.0",
    "mirelo sfx 1.6": "mirelo sfx 2.0",
    "sfx1.6": "mirelo sfx 2.0",
    "fal-ai/gemini-3.1-flash-tts": "gemini 3.8 flash tts",
    "gemini 3.1 flash tts": "gemini 3.8 flash tts",
    "audio:gemini 3.1 flash tts": "gemini 3.8 flash tts",
}

_RETIRED_LOCAL_MUSIC = {
    "ace step 1.5": "ACE-Step",
    "audio:ace step 1.5": "ACE-Step",
    "comfy:ace-step-1.5": "ACE-Step",
    "ace-step 1.5": "ACE-Step",
    "ace-step": "ACE-Step",
    "yue2 text to music": "YuE2",
    "audio:yue2 text to music": "YuE2",
    "comfy:yue2-t2m": "YuE2",
    "yue2 cover": "YuE2 Cover",
    "audio:yue2 cover": "YuE2 Cover",
    "comfy:yue2-cover": "YuE2 Cover",
    "yue2 rerender abc": "YuE2 re-render",
    "audio:yue2 rerender abc": "YuE2 re-render",
    "comfy:yue2-rerender": "YuE2 re-render",
}


def retired_local_music_message(model_id: str | None) -> str | None:
    """Saved projects that still name a removed local music model."""
    raw = (model_id or "").strip().lower()
    if raw.startswith("audio:"):
        raw_key = raw
    else:
        raw_key = raw
    label = _RETIRED_LOCAL_MUSIC.get(raw) or _RETIRED_LOCAL_MUSIC.get(raw_key)
    if label is None and (raw.startswith("comfy:") or "yue2" in raw or "ace-step" in raw or "ace step" in raw):
        label = "Local music"
    if not label:
        return None
    return (
        f"{label} ran on local Comfy, which was removed. "
        "Pick a cloud music model (ElevenLabs Music v2.5, Lyria 4, "
        "Mureka 9.6, MiniMax Music 3, or Sonilo) and run again. Nothing was sent."
    )


def find_audio(label_or_key: str | None, registry: dict[str, AudioSpec]) -> AudioSpec | None:
    if not label_or_key:
        return None
    raw = label_or_key.strip().lower()
    if raw.startswith("audio:"):
        raw = raw[6:].strip()
    raw = _AUDIO_ALIASES.get(raw, raw)
    found: AudioSpec | None = None
    if raw in registry:
        found = registry[raw]
    else:
        for spec in registry.values():
            if spec.label.lower() == raw or spec.key == raw or spec.endpoint.lower() == raw:
                found = spec
                break
    if found is None:
        return None
    from app.catalog_policy import successor_endpoint

    nxt = successor_endpoint(found.endpoint)
    if not nxt:
        return found
    for spec in registry.values():
        if spec.endpoint.lower() == nxt.lower():
            return spec
    return found


def is_flat_per_track(spec: AudioSpec) -> bool:
    return spec.resolved_pricing_mode() == "flat_per_track"


def is_per_char(spec: AudioSpec) -> bool:
    return spec.resolved_pricing_mode() == "per_char"


def is_eleven_music_v25(spec: AudioSpec) -> bool:
    return (spec.endpoint or "").rstrip("/").lower() == "elevenlabs/music/v2.5"


def eleven_music_v25_usd(duration_s: float | None) -> float:
    """$0.60 per output minute, rounded up. A 30s song bills as 1 minute."""
    seconds = float(duration_s or 0)
    if seconds <= 0:
        seconds = 60.0
    minutes = max(1, math.ceil(seconds / 60.0))
    return round(minutes * 0.60, 2)


def estimate_audio_cost(
    spec: AudioSpec,
    *,
    duration_s: float | None = None,
    text: str | None = None,
) -> float:
    """Rough USD estimate for UI display."""
    if spec.category == "voice_clone":
        return spec.cost_estimate_usd
    if is_eleven_music_v25(spec):
        seconds = duration_s if duration_s and duration_s > 0 else spec.duration_default_s
        return eleven_music_v25_usd(seconds)
    if is_flat_per_track(spec):
        return spec.cost_estimate_usd
    if spec.cost_per_second is not None and duration_s is not None and duration_s > 0:
        return max(0.01, round(duration_s * spec.cost_per_second, 4))
    if spec.category == "voiceover" and text:
        chars = max(1, len(text.strip()))
        endpoint = (spec.endpoint or "").lower()
        if "qwen-audio-3.1-tts/flash" in endpoint:
            # Token-metered. A per-character guess would not match fal's bill.
            return spec.cost_estimate_usd
        if "eleven-v4-turbo" in endpoint:
            per_char = 0.00004  # $0.04 / 1k characters
        elif endpoint.endswith("eleven-v4") or "/eleven-v4" in endpoint:
            per_char = 0.00008  # $0.08 / 1k characters
        elif "qwen-audio-3.1-tts/plus" in endpoint:
            per_char = 0.00003  # $0.03 / 1k input characters
        elif "turbo" in spec.key:
            per_char = 0.00005  # ~$0.05 / 1k
        elif "gemini-3.8-flash-tts" in endpoint or spec.voice_provider == "gemini":
            per_char = 0.000045  # $0.045 / 1k spoken characters
        elif "mai-voice-2.1/flash" in endpoint:
            per_char = 0.000015  # $0.015 / 1k characters
        elif "mai-voice-2.1" in endpoint or spec.voice_provider == "mai":
            per_char = 0.000022  # $0.022 / 1k characters
        elif "grok" in spec.key or "xai" in spec.endpoint:
            per_char = 0.000015  # $0.015 / 1k (fal xai/tts/v1)
        elif "minimax" in spec.key:
            per_char = 0.0001  # ~$0.10 / 1k
        else:
            per_char = 0.0001  # ~$0.10 / 1k Eleven v3
        # Grok can bill under a cent for short scripts; show true ballpark
        floor = 0.001 if ("grok" in spec.key or "xai" in spec.endpoint) else 0.01
        return max(floor, round(chars * per_char, 4))
    return spec.cost_estimate_usd


def format_audio_cost(
    spec: AudioSpec,
    *,
    duration_s: float | None = None,
    text: str | None = None,
) -> str:
    """Job-total label (duration / characters when billed that way)."""
    from app.pricing import format_job_cost, format_usd_amount

    amount = estimate_audio_cost(spec, duration_s=duration_s, text=text)
    if is_eleven_music_v25(spec):
        seconds = duration_s if duration_s and duration_s > 0 else spec.duration_default_s
        minutes = max(1, math.ceil(float(seconds or 60) / 60.0))
        unit = "1 billed min" if minutes == 1 else f"{minutes} billed min"
        return format_job_cost(amount, unit=unit, model=spec.label)
    if is_flat_per_track(spec):
        # Fal Lyria 3 Pro: "$0.08 per audio" — do not imply duration scaling.
        s = format_usd_amount(amount)
        model = (spec.label or "").strip()
        tail = f" ({model})" if model else ""
        return f"Est. cost: {s} / track{tail}"
    unit = None
    if spec.category == "voice_clone":
        unit = "clone job"
    elif is_per_char(spec):
        if text and text.strip():
            unit = f"{max(1, len(text.strip()))} chars"
        else:
            unit = "empty prompt"
    elif spec.resolved_pricing_mode() == "per_sec" and duration_s is not None and duration_s > 0:
        unit = f"{float(duration_s):.0f}s"
    elif spec.cost_per_second is not None and duration_s is not None and duration_s > 0:
        unit = f"{float(duration_s):.0f}s"
    return format_job_cost(amount, unit=unit, model=spec.label)


_SECTION_TAG = re.compile(r"\[[^\]]+\]")


def pack_style_lyrics(style: str, lyrics: str, *, instrumental: bool) -> str:
    """Style paragraph, then a Lyrics block only when the track is sung."""
    text = (style or "").strip()
    body = (lyrics or "").strip()
    if instrumental or not body:
        return text
    has_tag = bool(_SECTION_TAG.search(body))
    has_line = any(line.strip() for line in body.splitlines())
    if not has_tag and not has_line:
        return text
    if text:
        return f"{text}\n\nLyrics:\n{body}"
    return f"Lyrics:\n{body}"


def build_music_args(
    spec: AudioSpec,
    prompt: str,
    *,
    duration_s: float | None = None,
    instrumental: bool = True,
    lyrics: str = "",
    seed: int | None = None,
    image_url: str | None = None,
) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    prompt = (prompt or "").strip()
    endpoint = (spec.endpoint or "").rstrip("/").lower()
    if endpoint == "elevenlabs/music/v2.5":
        args["prompt"] = pack_style_lyrics(prompt, lyrics, instrumental=instrumental)
        if duration_s is not None:
            ms = int(round(float(duration_s) * 1000))
        else:
            ms = int(round(float(spec.duration_default_s or 30) * 1000))
        args["music_length_ms"] = max(3000, min(600000, ms))
        # Prompt path only. force_instrumental is not valid on composition_plan.
        args["force_instrumental"] = bool(instrumental)
        if seed is not None:
            args["seed"] = int(seed)
        args.pop("composition_plan", None)
    elif "elevenlabs/music" in spec.endpoint:
        args["prompt"] = prompt
        if duration_s is not None:
            ms = int(max(spec.duration_min_s, min(spec.duration_max_s, duration_s)) * 1000)
            args["music_length_ms"] = ms
        args["force_instrumental"] = bool(instrumental)
    elif endpoint == "google/lyria-4":
        text = pack_style_lyrics(prompt, lyrics, instrumental=False)
        if instrumental:
            text = (prompt or "").strip()
            note = "Instrumental only, no vocals, no lyrics."
            if note not in text:
                text = f"{text}\n\n{note}".strip() if text else note
        if duration_s is not None:
            try:
                secs = int(round(max(spec.duration_min_s, min(spec.duration_max_s, float(duration_s)))))
            except (TypeError, ValueError):
                secs = int(spec.duration_default_s or 60)
            if not re.search(
                r"\b\d+\s*(s|sec|secs|second|seconds|min|mins|minute|minutes)\b",
                text,
                re.I,
            ):
                text = text.rstrip() + f"\n\nAbout {secs} seconds."
        if spec.max_prompt_chars is not None and len(text) > spec.max_prompt_chars:
            text = text[: max(0, spec.max_prompt_chars - 1)].rstrip() + "…"
        args["prompt"] = text.strip()
        args.setdefault("output_format", "mp3")
        args.pop("image_url", None)
    elif endpoint == "mureka/v9.6/generate/song":
        lyrics_text = (lyrics or "").strip()
        sung = (not instrumental) and bool(lyrics_text)
        text = (prompt or "").strip()
        if instrumental:
            note = "Instrumental only, no vocals, no lyrics."
            if note.lower() not in text.lower():
                text = f"{text}\n\n{note}".strip() if text else note
        cap = 1024 if sung else 2000
        if len(text) > cap:
            text = text[: max(0, cap - 1)].rstrip() + "…"
        args["prompt"] = text
        if sung:
            args["lyrics"] = lyrics_text[:5000]
        else:
            args.pop("lyrics", None)
            args.pop("styles", None)
        if duration_s is not None:
            try:
                secs = int(round(float(duration_s)))
            except (TypeError, ValueError):
                secs = int(spec.duration_default_s or 120)
            args["duration"] = max(120, min(300, secs))
        args.setdefault("output_format", "mp3")
        args.setdefault("num_outputs", 1)
        args.pop("image_url", None)
    elif endpoint == "mureka/v9.6/generate/instrumental":
        text = (prompt or "").strip()
        if len(text) > 1024:
            text = text[:1023].rstrip() + "…"
        args["prompt"] = text
        args.pop("lyrics", None)
        if duration_s is not None:
            try:
                secs = int(round(float(duration_s)))
            except (TypeError, ValueError):
                secs = int(spec.duration_default_s or 120)
            args["duration"] = max(120, min(300, secs))
        args.setdefault("output_format", "mp3")
        args.setdefault("num_outputs", 1)
        args.pop("image_url", None)
    elif endpoint == "google/lyria-3.5":
        text = pack_style_lyrics(prompt, lyrics, instrumental=False)
        if instrumental:
            text = (prompt or "").strip()
            note = "Instrumental only, no vocals, no lyrics."
            if note not in text:
                text = f"{text}\n\n{note}".strip() if text else note
        if duration_s is not None:
            try:
                secs = int(round(max(1.0, float(duration_s))))
            except (TypeError, ValueError):
                secs = int(spec.duration_default_s or 30)
            if not re.search(
                r"\b\d+\s*(s|sec|secs|second|seconds|min|mins|minute|minutes)\b",
                text,
                re.I,
            ):
                text = text.rstrip() + f"\n\nAbout {secs} seconds."
        args["prompt"] = text.strip()
        if image_url and str(image_url).strip():
            args["image_url"] = str(image_url).strip()
    elif "lyria3" in spec.endpoint:
        # fal-ai/lyria3/pro: prompt + optional image_url. Length via natural language.
        text = prompt
        if duration_s is not None:
            try:
                secs = int(
                    round(max(spec.duration_min_s, min(spec.duration_max_s, float(duration_s))))
                )
            except (TypeError, ValueError):
                secs = int(spec.duration_default_s or 30)
            if not re.search(
                r"\b\d+\s*(s|sec|secs|second|seconds|min|mins|minute|minutes)\b",
                text,
                re.I,
            ):
                text = text.rstrip(".") + f". Target length about {secs} seconds."
        if instrumental and "instrumental" not in text.lower():
            text = text.rstrip(".") + ". Instrumental only — no vocals, no lyrics, no choir."
        args["prompt"] = text
    elif "lyria2" in spec.endpoint:
        args["prompt"] = prompt
        # Defaults include "vocals, lyrics…" in negative_prompt for instrumental beds.
        # When the user wants vocals, drop those negatives so Lyria can actually sing.
        if not instrumental:
            neg = str(args.get("negative_prompt") or "")
            if neg:
                ban = ("vocals", "lyrics", "speech", "singing", "choir")
                parts = [p.strip() for p in neg.split(",") if p.strip()]
                kept = [p for p in parts if p.lower() not in ban]
                if kept:
                    args["negative_prompt"] = ", ".join(kept)
                else:
                    args.pop("negative_prompt", None)
    elif "minimax-music" in spec.endpoint or spec.endpoint.startswith("minimax/music"):
        args["prompt"] = prompt
        if "music-3" in spec.endpoint:
            dur = duration_s if duration_s is not None else spec.duration_default_s
            if dur is not None:
                args["duration"] = float(
                    max(spec.duration_min_s, min(spec.duration_max_s, float(dur)))
                )
            if instrumental:
                args["lyrics"] = "[instrumental]"
            else:
                args["lyrics"] = prompt
        else:
            args["is_instrumental"] = bool(instrumental)
            if not instrumental:
                args["lyrics_optimizer"] = True
            else:
                args["lyrics_optimizer"] = False
                args["lyrics"] = ""
    elif "stable-audio" in spec.endpoint:
        args["prompt"] = prompt
        if duration_s is not None:
            d = int(round(max(spec.duration_min_s, min(spec.duration_max_s, float(duration_s)))))
            # Stable Audio 2.5: seconds_total is an integer
            args["seconds_total"] = d
    elif "sonilo" in spec.endpoint and "text-to-music" in spec.endpoint:
        args["prompt"] = prompt
        dur = duration_s if duration_s is not None else spec.duration_default_s
        if dur is not None:
            args["duration"] = int(
                round(max(spec.duration_min_s, min(spec.duration_max_s, float(dur))))
            )
        args.setdefault("num_samples", 1)
    else:
        args["prompt"] = prompt
    return args


def _clamp_duration(spec: AudioSpec, duration_s: float | None) -> float:
    raw = spec.duration_default_s if duration_s is None else float(duration_s)
    return float(max(spec.duration_min_s, min(spec.duration_max_s, raw)))


def build_sfx_args(
    spec: AudioSpec,
    prompt: str,
    *,
    duration_s: float | None = None,
    loop: bool = False,
    seed: int | None = None,
    negative_prompt: str | None = None,
) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    text = (prompt or "").strip()
    if spec.max_prompt_chars is not None and text and len(text) > spec.max_prompt_chars:
        text = text[: max(0, spec.max_prompt_chars - 1)].rstrip() + "…"
    ep = (spec.endpoint or "").lower()
    neg = (negative_prompt or "").strip()

    if "sonilo" in ep and "text-to-sound" in ep:
        args["prompt"] = text
        if spec.supports_duration:
            args["duration"] = _clamp_duration(spec, duration_s)
        args.pop("loop", None)
        if seed is not None:
            args["seed"] = int(seed)
        return args

    if "mirelo" in ep and "text-to-audio" in ep:
        args["prompt"] = text
        if spec.supports_duration:
            args["duration"] = _clamp_duration(spec, duration_s)
        # Fal defaults to 2 samples and bills per sample.
        args["num_samples"] = 1
        args.setdefault("upload_audio_format", "wav")
        if neg:
            args["negative_prompt"] = neg
        if seed is not None:
            args["seed"] = int(seed)
        return args

    if "stable-audio-3" in ep and "sfx" in ep:
        args["prompt"] = text
        if spec.supports_duration:
            args["duration"] = _clamp_duration(spec, duration_s)
        args.setdefault("output_format", "mp3")
        if neg:
            args["negative_prompt"] = neg
        if seed is not None:
            args["seed"] = int(seed)
        return args

    if "cassetteai" in ep and "sound-effects" in ep:
        args["prompt"] = text
        dur = _clamp_duration(spec, duration_s)
        args["duration"] = int(round(dur))
        args["duration"] = max(1, min(30, int(args["duration"])))
        return args

    args["text"] = text
    if spec.supports_duration:
        args["duration_seconds"] = _clamp_duration(spec, duration_s)
    args["loop"] = bool(loop)
    if seed is not None:
        # ElevenLabs / others may honor seed when present; ignored if unsupported
        args["seed"] = int(seed)
    return args


def build_ambience_args(
    spec: AudioSpec,
    prompt: str,
    *,
    duration_s: float | None = None,
) -> dict[str, Any]:
    """
    Args for continuous ambience beds.

    Reuses Stable Audio / ElevenLabs SFX payload shapes with loop-friendly defaults.
    """
    args = dict(spec.extra_defaults)
    text = (prompt or "").strip()
    dur = float(duration_s) if duration_s is not None else spec.duration_default_s
    dur = max(spec.duration_min_s, min(spec.duration_max_s, dur))

    if "stable-audio" in spec.endpoint:
        args["prompt"] = text
        args["seconds_total"] = int(round(dur))
        return args

    if "elevenlabs/sound-effects" in spec.endpoint:
        args["text"] = text
        args["duration_seconds"] = float(dur)
        args["loop"] = True
        return args

    # Generic fallback
    args["prompt"] = text
    if spec.supports_duration:
        args["duration_seconds"] = float(dur)
    return args


def build_video_sfx_args(
    spec: AudioSpec,
    video_url: str,
    *,
    prompt: str | None = None,
    duration_s: float | None = None,
    seed: int | None = None,
    negative_prompt: str | None = None,
) -> dict[str, Any]:
    """
    Build fal arguments for a video→SFX / video-to-audio endpoint.

    Field names differ by model:
      - MMAudio: prompt (required) + duration
      - Mirelo: text_prompt + duration + num_samples
      - Kling: sound_effect_prompt (+ optional background_music_prompt)
      - Sonilo: prompt + audio_format
    """
    raw = dict(spec.extra_defaults)
    prompt_field = str(raw.pop("_prompt_field", "prompt") or "prompt")
    # Drop other service-only keys from the payload
    for k in list(raw.keys()):
        if str(k).startswith("_"):
            raw.pop(k, None)

    args: dict[str, Any] = dict(raw)
    args["video_url"] = video_url
    note = (prompt or "").strip()
    max_chars = spec.max_prompt_chars
    # Truncation is applied for API limits; callers should warn the user first
    # (Video → SFX char counter). Never drop silently without feedback at the UI.
    if max_chars is not None and note and len(note) > max_chars:
        note = note[: max(0, max_chars - 1)].rstrip() + "…"

    ep = spec.endpoint.lower()
    neg = (negative_prompt or "").strip()

    # --- MMAudio V2 ---
    if "mmaudio" in ep:
        # prompt is required
        args["prompt"] = note or (
            "natural real-estate foley: footsteps, doors, soft room tone, "
            "practicals; no music, no voiceover"
        )
        dur = duration_s if duration_s is not None else spec.duration_default_s
        if spec.supports_duration and dur is not None:
            d = float(max(spec.duration_min_s, min(spec.duration_max_s, float(dur))))
            args["duration"] = d
        if neg:
            args["negative_prompt"] = neg
        if seed is not None:
            args["seed"] = int(seed)
        return args

    # --- Mirelo SFX ---
    if "mirelo" in ep:
        if note:
            args["text_prompt"] = note
        else:
            args.pop("text_prompt", None)
        dur = duration_s if duration_s is not None else spec.duration_default_s
        if dur is not None:
            d = float(max(1.0, min(float(spec.duration_max_s or 60.0), float(dur))))
            args["duration"] = d
        # Fal defaults to 2 samples and bills per sample.
        args["num_samples"] = 1
        if neg:
            args["negative_prompt"] = neg
        if seed is not None:
            args["seed"] = int(seed)
        return args

    # --- Kling video-to-audio ---
    if "kling-video" in ep and "video-to-audio" in ep:
        sfx = note or (
            "natural diegetic foley for real-estate walkthrough: footsteps, "
            "doors, soft ambience"
        )
        if max_chars is not None and len(sfx) > max_chars:
            sfx = sfx[: max_chars - 1].rstrip() + "…"
        args["sound_effect_prompt"] = sfx
        # Keep music subdued unless the user baked music into the prompt
        if "background_music_prompt" not in args:
            args["background_music_prompt"] = "none, no music, silent background bed"
        args["asmr_mode"] = bool(args.get("asmr_mode", False))
        return args

    # --- Sonilo + generic ---
    if note:
        args[prompt_field if prompt_field in ("prompt", "text_prompt") else "prompt"] = note
    elif note is not None and prompt_field == "prompt":
        # optional prompt — omit when empty
        args.pop("prompt", None)
    if "sonilo" in ep and "audio_format" not in args:
        args["audio_format"] = "mp3"
    # Sonilo matches video length; duration not required
    return args


def video_sfx_limits(spec: AudioSpec) -> dict[str, float | None]:
    """Soft limits from extra_defaults for preflight checks."""
    ex = spec.extra_defaults or {}
    def _f(key: str) -> float | None:
        v = ex.get(key)
        if v is None:
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    return {
        "max_video_seconds": _f("_max_video_seconds"),
        "min_video_seconds": _f("_min_video_seconds"),
        "max_file_mb": _f("_max_file_mb"),
    }


def video_sfx_prefer_video(spec: AudioSpec) -> bool:
    """True when the model primarily returns muxed video (no separate audio)."""
    return bool((spec.extra_defaults or {}).get("_prefer_video"))


# Practical delivery presets for Voiceover UI
VOICEOVER_TONES: list[str] = [
    "Neutral",
    "Warm / Friendly",
    "Confident",
    "Calm / Professional",
    "Upbeat",
    "Serious",
]

# MiniMax speech-02 emotion enum: happy, sad, angry, fearful, disgusted, surprised, neutral
_TONE_TO_MINIMAX_EMOTION: dict[str, str] = {
    "Neutral": "neutral",
    "Warm / Friendly": "happy",
    "Confident": "neutral",
    "Calm / Professional": "neutral",
    "Upbeat": "happy",
    "Serious": "neutral",
}

# ElevenLabs stability / style knobs (no native emotion enum on fal TTS)
_TONE_TO_ELEVENLABS: dict[str, dict[str, float]] = {
    "Neutral": {"stability": 0.50, "style": 0.15, "similarity_boost": 0.75},
    "Warm / Friendly": {"stability": 0.42, "style": 0.35, "similarity_boost": 0.75},
    "Confident": {"stability": 0.55, "style": 0.28, "similarity_boost": 0.80},
    "Calm / Professional": {"stability": 0.72, "style": 0.08, "similarity_boost": 0.70},
    "Upbeat": {"stability": 0.38, "style": 0.45, "similarity_boost": 0.75},
    "Serious": {"stability": 0.68, "style": 0.05, "similarity_boost": 0.78},
}


def clamp_voiceover_speed(speed: float | None, default: float = 1.0) -> float:
    """Keep speed in a practical 0.8×–1.2× band (models may allow wider)."""
    try:
        s = float(speed) if speed is not None else default
    except (TypeError, ValueError):
        s = default
    return max(0.8, min(1.2, s))


def _clean_delivery_notes(notes: str | None) -> str:
    """Optional delivery / style notes — never spoken aloud."""
    return (notes or "").strip()


def _normalize_grok_voice(voice: str | None, default: str = "eve") -> str:
    """Map UI labels (Eve) or raw ids (eve) to fal xai/tts voice enum."""
    raw = (voice or default or "eve").strip().lower()
    allowed = {"eve", "ara", "rex", "sal", "leo"}
    if raw in allowed:
        return raw
    # Tolerate "Default · Eve" leftovers
    for name in allowed:
        if name in raw:
            return name
    return default


def _infer_minimax_emotion(tone_key: str, delivery_notes: str) -> str:
    """
    MiniMax only accepts a fixed emotion enum.
    Prefer keywords in delivery notes; fall back to Tone dropdown.
    """
    notes = (delivery_notes or "").lower()
    if notes:
        # Stem-friendly patterns so "warmly" / "authority" still match
        rules: list[tuple[str, str]] = [
            (r"\b(angry|furious|enraged|hostile)\w*\b", "angry"),
            (r"\b(sad|sorrow\w*|melanchol\w*|grief|mourn\w*)\b", "sad"),
            (r"\b(fear\w*|scared|anxious|nervous|afraid)\b", "fearful"),
            (r"\b(disgust\w*|repulsed|revolted)\b", "disgusted"),
            (r"\b(surpris\w*|amazed|shocked|astonished)\b", "surprised"),
            (
                r"\b(happy|cheer\w*|joyful|excit\w*|upbeat|energetic|enthusias\w*|"
                r"warm\w*|friend\w*)\b",
                "happy",
            ),
            (
                r"\b(calm\w*|neutral|profession\w*|serious|authorit\w*|measured|"
                r"matter[- ]of[- ]fact|documentar\w*|narrat\w*)\b",
                "neutral",
            ),
        ]
        for pattern, emotion in rules:
            if re.search(pattern, notes):
                return emotion
    return _TONE_TO_MINIMAX_EMOTION.get(tone_key, "neutral")


def _infer_elevenlabs_knobs(
    tone_key: str, delivery_notes: str
) -> dict[str, float]:
    """
    ElevenLabs fal TTS has style / stability floats, not freeform instructions.
    Start from Tone preset, then nudge from delivery notes.
    """
    base = dict(_TONE_TO_ELEVENLABS.get(tone_key, _TONE_TO_ELEVENLABS["Neutral"]))
    notes = (delivery_notes or "").lower()
    if not notes:
        return base

    style = float(base["style"])
    stability = float(base["stability"])
    sim = float(base["similarity_boost"])

    expressive = bool(
        re.search(
            r"\b(dramatic|expressi\w*|emotional|energetic|excit\w*|passion\w*|animated)\b",
            notes,
        )
    )
    composed = bool(
        re.search(
            r"\b(calm\w*|profession\w*|serious|measured|authorit\w*|"
            r"documentar\w*|narrat\w*)\b",
            notes,
        )
    )
    warm = bool(re.search(r"\b(warm\w*|friend\w*|intimate|gentle)\b", notes))
    whispery = bool(
        re.search(r"\b(whisper\w*|hushed|under[- ]breath)\b", notes)
        or re.search(r"\b(speak|talk|read)\w*\s+soft(ly)?\b", notes)
        or re.search(r"\bsoft(ly)?\s+(voice|spoken|tone)\b", notes)
    )
    slow = bool(re.search(r"\b(slow\w*|deliberate|unhurried|measured)\b", notes))

    if expressive and not composed:
        style = max(style, 0.55)
        stability = min(stability, 0.40)
    if composed:
        stability = max(stability, 0.68)
        style = min(style, 0.22 if warm else 0.18)
    if warm:
        style = max(style, 0.28 if composed else 0.32)
        if not composed:
            stability = min(stability, 0.50)
    if whispery:
        style = max(style, 0.40)
        stability = min(stability, 0.45)
    if slow:
        # No native pace field beyond speed slider — slightly calmer delivery
        stability = max(stability, 0.60)

    return {
        "stability": max(0.0, min(1.0, stability)),
        "style": max(0.0, min(1.0, style)),
        "similarity_boost": max(0.0, min(1.0, sim)),
    }


def _wrap_if_missing(body: str, tag: str) -> str:
    """Wrap spoken body in <tag>…</tag> unless already present."""
    lower = body.lower()
    open_t, close_t = f"<{tag}>", f"</{tag}>"
    if open_t in lower or close_t in lower:
        return body
    return f"{open_t}{body}{close_t}"


def _apply_grok_delivery_tags(
    text: str,
    *,
    rate: float,
    delivery_notes: str = "",
) -> str:
    """
    Map speed + delivery notes to Grok wrapping tags around the spoken script.

    Delivery notes are never inserted as words — only known control tags.
    Known tags used: slow, soft, whisper (documented wrapping styles).
    """
    body = (text or "").strip()
    if not body:
        return body

    notes = (delivery_notes or "").lower()
    tags: list[str] = []

    want_slow = rate < 0.95 or bool(
        re.search(r"\b(slow\w*|deliberate|measured|unhurried|paced)\b", notes)
    )
    want_whisper = bool(
        re.search(r"\b(whisper\w*|hushed|under[- ]breath)\b", notes)
    )
    # "quiet authority" should not force soft/whisper tags
    want_soft = bool(
        re.search(r"\b(soft\w*|gentle|tender|intimate)\b", notes)
        or re.search(r"\b(speak|talk|read)\w*\s+quiet(ly)?\b", notes)
    ) and not want_whisper

    # Innermost → outermost: whisper/soft first, then slow
    if want_whisper:
        tags.append("whisper")
    elif want_soft:
        tags.append("soft")
    if want_slow:
        tags.append("slow")

    spoken = body
    for tag in tags:
        spoken = _wrap_if_missing(spoken, tag)
    return spoken


def build_voiceover_args(
    spec: AudioSpec,
    text: str,
    *,
    voice: str | None = None,
    custom_voice_id: str | None = None,
    tone: str | None = None,
    speed: float | None = None,
    delivery_notes: str | None = None,
) -> dict[str, Any]:
    """
    Build TTS args.

    ``text`` is the spoken script only — never mix delivery notes into it as prose.

    custom_voice_id: MiniMax clone ID — forces MiniMax-shaped payload.
    voice: default stock voice name/id for the provider.
    tone: UI delivery label (see VOICEOVER_TONES).
    speed: speech rate multiplier (~0.8–1.2).
    delivery_notes: optional style direction (not spoken). Mapped to provider
      knobs/tags when supported; ignored gracefully otherwise.
    """
    body = (text or "").strip()
    notes = _clean_delivery_notes(delivery_notes)
    args: dict[str, Any] = dict(spec.extra_defaults)
    tone_key = (tone or "Neutral").strip() or "Neutral"
    rate = clamp_voiceover_speed(speed, 1.0)

    if custom_voice_id or spec.voice_provider == "minimax" or "minimax" in spec.endpoint:
        # MiniMax speech-02-hd: emotion enum + speed; no freeform style field
        voice_id = (custom_voice_id or voice or spec.default_voice or "Wise_Woman").strip()
        emotion = _infer_minimax_emotion(tone_key, notes)
        args["text"] = body  # spoken only
        args["voice_setting"] = {
            "voice_id": voice_id,
            "speed": rate,
            "vol": 1.0,
            "emotion": emotion,
        }
        args["output_format"] = "url"
        for k in ("voice", "stability", "similarity_boost", "speed", "style"):
            args.pop(k, None)
        return args

    if spec.voice_provider == "qwen" or "qwen-audio" in spec.endpoint:
        spoken_voice = (voice or spec.default_voice or QWEN_VOICES[0]).strip()
        if spoken_voice not in QWEN_VOICES:
            spoken_voice = spec.default_voice or QWEN_VOICES[0]
        args["text"] = body
        args["voice"] = spoken_voice
        args["language"] = "Auto"
        if notes:
            args["instruction"] = notes
        for key in (
            "voice_setting",
            "stability",
            "similarity_boost",
            "speed",
            "style",
            "output_format",
        ):
            args.pop(key, None)
        return args

    if spec.voice_provider == "mai" or "mai-voice-2.1" in spec.endpoint:
        spoken_voice = (voice or spec.default_voice or "en-US-Harper").strip()
        if spoken_voice not in MAI_VOICE_VOICES:
            spoken_voice = spec.default_voice or "en-US-Harper"
        spoken = body[:5000]
        args["text"] = spoken
        args["voice"] = spoken_voice
        style = (notes or "").strip().lower().replace(" ", "")
        if style in MAI_VOICE_STYLES:
            args["style"] = style
        else:
            args.pop("style", None)
        args.setdefault("output_format", "mp3")
        for key in (
            "prompt",
            "voice_setting",
            "stability",
            "similarity_boost",
            "speed",
            "language",
            "instruction",
            "style_instructions",
        ):
            args.pop(key, None)
        return args

    if spec.voice_provider == "gemini" or "gemini-3.8-flash-tts" in spec.endpoint:
        spoken_voice = (voice or spec.default_voice or "Kore").strip()
        if spoken_voice not in GEMINI_TTS_VOICES:
            spoken_voice = spec.default_voice or "Kore"
        args["prompt"] = body
        args["voice"] = spoken_voice
        if notes:
            args["style_instructions"] = notes
        for key in (
            "text",
            "voice_setting",
            "stability",
            "similarity_boost",
            "speed",
            "style",
            "output_format",
            "language",
            "instruction",
        ):
            args.pop(key, None)
        return args

    if spec.voice_provider == "grok" or "xai/tts" in spec.endpoint:
        # Grok: wrap spoken text with control tags derived from notes/speed.
        # Never inject delivery-notes prose into the payload.
        spoken = _apply_grok_delivery_tags(body, rate=rate, delivery_notes=notes)
        args["text"] = spoken
        args["voice"] = _normalize_grok_voice(voice or spec.default_voice, "eve")
        if "language" not in args:
            args["language"] = "auto"
        for k in (
            "voice_setting",
            "stability",
            "similarity_boost",
            "speed",
            "style",
            "output_format",
        ):
            args.pop(k, None)
        return args

    # ElevenLabs — spoken text only; style via stability/style floats
    args["text"] = body
    if spec.supports_voice:
        args["voice"] = (voice or spec.default_voice or "Rachel").strip() or "Rachel"
    el = _infer_elevenlabs_knobs(tone_key, notes)
    args["stability"] = el["stability"]
    args["similarity_boost"] = el["similarity_boost"]
    # Eleven v4 has stability and similarity, not speed or style.
    if "eleven-v4" in (spec.endpoint or ""):
        args.pop("speed", None)
        args.pop("style", None)
    else:
        args["speed"] = rate
        args["style"] = el["style"]
    return args


def build_voice_clone_args(
    spec: AudioSpec,
    audio_url: str,
    *,
    preview_text: str | None = None,
    noise_reduction: bool = True,
) -> dict[str, Any]:
    args = dict(spec.extra_defaults)
    args["audio_url"] = audio_url
    args["noise_reduction"] = bool(noise_reduction)
    args["need_volume_normalization"] = True
    if preview_text and preview_text.strip():
        args["text"] = preview_text.strip()
    return args


def default_voices_for_model(spec: AudioSpec | None) -> list[str]:
    if not spec:
        return ELEVENLABS_VOICES
    if spec.voice_provider == "minimax" or "minimax" in spec.endpoint:
        return MINIMAX_VOICES
    if spec.voice_provider == "qwen" or "qwen-audio" in spec.endpoint:
        return QWEN_VOICES
    if spec.voice_provider == "gemini" or "gemini-3.8-flash-tts" in spec.endpoint:
        return GEMINI_TTS_VOICES
    if spec.voice_provider == "mai" or "mai-voice-2.1" in spec.endpoint:
        return MAI_VOICE_VOICES
    if spec.voice_provider == "grok" or "xai/tts" in spec.endpoint:
        return GROK_VOICES
    return ELEVENLABS_VOICES
