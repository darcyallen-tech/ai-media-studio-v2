"""Phase 2 cost labels against fal's published price lines (10 Dec 2026)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.audio_registry import (  # noqa: E402
    VOICEOVER_MODELS,
    estimate_audio_cost,
    find_audio,
)
from app.fal.models import resolve_image_edit_model  # noqa: E402
from app.vision_registry import estimate_vision_cost, find_vision_model  # noqa: E402


class Phase2PriceTests(unittest.TestCase):
    def test_kling_flash_20s_720p_is_published_rate(self):
        spec = find_vision_model("kling v4 flash t2v", "text_to_video")
        self.assertIsNotNone(spec)
        # $0.094/s × 20s. The old flat estimate scaled to about $1.
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="20", resolution="720p"),
            1.88,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="5", resolution="720p"),
            0.47,
            places=2,
        )

    def test_kling_4_follows_resolution(self):
        spec = find_vision_model("kling v4 t2v", "text_to_video")
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="5", resolution="1080p"),
            1.175,
            places=3,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="5", resolution="720p"),
            0.785,
            places=3,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="5", resolution="4k"),
            2.745,
            places=3,
        )

    def test_kling_edit_bills_input_and_output(self):
        spec = find_vision_model("kling v4 edit", "video_to_video")
        # 5s out, input treated as the same length → 10 billable seconds at $0.141.
        self.assertAlmostEqual(
            estimate_vision_cost(spec, duration_token="5", resolution="1080p"),
            1.41,
            places=2,
        )

    def test_flux_31_video_and_still(self):
        video = find_vision_model("flux 3.1 t2v", "text_to_video")
        self.assertAlmostEqual(
            estimate_vision_cost(video, duration_token="5", resolution="720p"),
            0.60,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(video, duration_token="5", resolution="2160p"),
            2.05,
            places=2,
        )
        still = find_vision_model("flux 3.1 t2i", "text_to_image")
        self.assertAlmostEqual(
            estimate_vision_cost(still, resolution="1k"),
            0.03,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(still, resolution="4k", aspect_ratio="16:9"),
            0.28,
            places=2,
        )

    def test_seedance_token_price_follows_duration_and_resolution(self):
        full = find_vision_model("seedance 2.5 t2v", "text_to_video")
        flash = find_vision_model("seedance 2.5 flash t2v", "text_to_video")
        five_720 = estimate_vision_cost(
            full, duration_token="5", resolution="720p", aspect_ratio="16:9"
        )
        ten_720 = estimate_vision_cost(
            full, duration_token="10", resolution="720p", aspect_ratio="16:9"
        )
        five_480 = estimate_vision_cost(
            full, duration_token="5", resolution="480p", aspect_ratio="16:9"
        )
        # 720p 16:9 is about $0.462/s from the token formula (fal says roughly $0.473).
        self.assertAlmostEqual(five_720, 2.311, places=2)
        self.assertAlmostEqual(ten_720, five_720 * 2, places=2)
        self.assertLess(five_480, five_720)
        flash_5 = estimate_vision_cost(
            flash, duration_token="5", resolution="720p", aspect_ratio="16:9"
        )
        flash_10 = estimate_vision_cost(
            flash, duration_token="10", resolution="720p", aspect_ratio="16:9"
        )
        # Flash is $0.014/1k tokens → $0.3024/s at 720p 16:9, not the full $0.47.
        self.assertAlmostEqual(flash_5, 1.512, places=3)
        self.assertAlmostEqual(flash_10, 3.024, places=3)
        self.assertAlmostEqual(
            estimate_vision_cost(
                full, duration_token="5", resolution="1080p", aspect_ratio="16:9"
            ),
            5.82,
            places=2,
        )

    def test_gemini_and_happy_wan_and_h3(self):
        gemini = find_vision_model("gemini omni 1.2 t2v", "text_to_video")
        self.assertAlmostEqual(
            estimate_vision_cost(gemini, duration_token="10", resolution="720p"),
            0.819,
            places=3,
        )
        wan = find_vision_model("happy wan us prime t2v", "text_to_video")
        self.assertAlmostEqual(
            estimate_vision_cost(wan, duration_token="5", resolution="1080p"),
            1.40,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(wan, duration_token="5", resolution="480p"),
            0.34,
            places=2,
        )
        camera = find_vision_model("h3 max camera", "image_to_video")
        self.assertAlmostEqual(
            estimate_vision_cost(camera, duration_token="5", resolution="768P"),
            0.40,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(camera, duration_token="5", resolution="1080P"),
            0.80,
            places=2,
        )

    def test_image_edit_rates(self):
        flux = resolve_image_edit_model("flux 3.1 edit")
        self.assertAlmostEqual(flux.estimate_cost(1, "1k"), 0.03, places=2)
        self.assertAlmostEqual(flux.estimate_cost(1, "4k"), 0.28, places=2)
        kling = resolve_image_edit_model("kling v4 i2i")
        self.assertAlmostEqual(kling.estimate_cost(1, "2K"), 0.063, places=3)
        self.assertAlmostEqual(kling.estimate_cost(1, "8K"), 0.157, places=3)
        seed = resolve_image_edit_model("seedream 5.5 edit")
        self.assertAlmostEqual(seed.estimate_cost(1, "auto_2K"), 0.0645, places=4)
        self.assertAlmostEqual(seed.estimate_cost(1, "auto_1K"), 0.042, places=3)

    def test_voice_character_rates(self):
        v4 = find_audio("elevenlabs v4", VOICEOVER_MODELS)
        turbo = find_audio("elevenlabs v4 turbo", VOICEOVER_MODELS)
        plus = find_audio("qwen tts 3.1", VOICEOVER_MODELS)
        script = "a" * 1000
        self.assertAlmostEqual(estimate_audio_cost(v4, text=script), 0.08, places=4)
        self.assertAlmostEqual(estimate_audio_cost(turbo, text=script), 0.04, places=4)
        self.assertAlmostEqual(estimate_audio_cost(plus, text=script), 0.03, places=4)


if __name__ == "__main__":
    unittest.main()
