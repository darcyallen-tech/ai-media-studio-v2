"""Models launched or changed on Fal after 18 Dec 2026."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.aspect_omit import sanitize_seedance_r2v_arguments  # noqa: E402
from app.audio_registry import (  # noqa: E402
    SFX_MODELS,
    VIDEO_SFX_MODELS,
    VOICEOVER_MODELS,
    build_sfx_args,
    build_video_sfx_args,
    build_voiceover_args,
)
from app.audio_service import extract_video_url  # noqa: E402
from app.create_catalog import list_models_for_ui  # noqa: E402
from app.fal.models import IMAGE_EDIT_MODELS, build_edit_arguments  # noqa: E402
from app.fal.outputs import plan_output_files  # noqa: E402
from app.vision_registry import (  # noqa: E402
    I2V_MODELS,
    R2V_MODELS,
    T2I_MODELS,
    T2V_MODELS,
    build_vision_arguments,
    estimate_vision_cost,
)


class CatalogDec25Tests(unittest.TestCase):
    def test_new_rows_are_on_their_lanes(self):
        lanes = {
            ("video", "t2v"): [
                "bytedance/seedance-2.6/flash/text-to-video",
                "tbc/mischief/mischief-2/image-to-video",
                "minimax/h3-max/text-to-video/loop",
            ],
            ("video", "i2v"): [
                "bytedance/seedance-2.6/flash/image-to-video",
                "tbc/mischief/mischief-2/image-to-video",
                "tbc/mischief/mischief-1/image-to-video",
                "minimax/h3-max/image-to-video/loop",
            ],
            ("video", "r2v"): [
                "bytedance/seedance-2.6/flash/reference-to-video",
                "kling/v4.5-preview/reference-to-video",
            ],
            ("image", "t2i"): ["speridlabs/iris360-dev"],
            ("image", "i2i"): ["ideogram/v4.6/layerize"],
        }
        for (mode, modality), endpoints in lanes.items():
            visible = [row.endpoint for row in list_models_for_ui(mode, modality)]
            for endpoint in endpoints:
                self.assertIn(endpoint, visible, f"{mode}/{modality}")
        video = [row.endpoint for row in list_models_for_ui("video", "i2v")]
        self.assertNotIn("veed/fabric-2.0", video)
        self.assertNotIn("kling/v4.5-preview/draft-to-video", video)
        self.assertNotIn(
            "speridlabs/iris360-pro",
            [row.endpoint for row in list_models_for_ui("image", "t2i")],
        )
        self.assertEqual(
            SFX_MODELS["mirelo sfx 2.1 text"].endpoint,
            "mirelo-ai/sfx2.1/text-to-audio",
        )
        self.assertEqual(
            VIDEO_SFX_MODELS["mirelo sfx 2.1"].endpoint,
            "mirelo-ai/sfx2.1/video-to-audio",
        )
        self.assertEqual(
            VIDEO_SFX_MODELS["mirelo sfx 2.1 mix"].endpoint,
            "mirelo-ai/sfx2.1/video-to-video",
        )
        self.assertEqual(
            VOICEOVER_MODELS["mai voice 2.1"].endpoint,
            "microsoft/mai-voice-2.1/text-to-speech",
        )
        self.assertIn("mirelo sfx 2.0 text", SFX_MODELS)
        self.assertIn("mirelo sfx 2.0", VIDEO_SFX_MODELS)

    def test_seedance_26_flash_payload_and_cost(self):
        args = build_vision_arguments(
            T2V_MODELS["seedance 2.6 flash t2v"],
            prompt="a slow push down the hall",
            duration="8",
            aspect_ratio="16:9",
            resolution="1080p",
            generate_audio=True,
        )
        self.assertEqual(args["duration"], "8")
        self.assertEqual(args["resolution"], "1080p")
        self.assertIs(args["generate_audio"], True)

        i2v = build_vision_arguments(
            I2V_MODELS["seedance 2.6 flash i2v"],
            prompt="she walks in",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="auto",
            resolution="720p",
            aspect_ratio="9:16",
        )
        self.assertEqual(i2v["image_url"], "https://example.com/start.jpg")
        self.assertEqual(i2v["end_image_url"], "https://example.com/end.jpg")
        self.assertNotIn("aspect_ratio", i2v)

        raw = build_vision_arguments(
            R2V_MODELS["seedance 2.6 flash reference"],
            prompt="use @Image1",
            ref_urls=["https://example.com/a.jpg"],
            duration="12",
            resolution="4k",
            aspect_ratio="16:9",
        )
        cleaned = sanitize_seedance_r2v_arguments(
            raw, endpoint="bytedance/seedance-2.6/flash/reference-to-video"
        )
        self.assertEqual(cleaned["resolution"], "720p")
        self.assertEqual(cleaned["duration"], "12")

        cost = estimate_vision_cost(
            T2V_MODELS["seedance 2.6 flash t2v"],
            duration_token="5",
            resolution="720p",
            aspect_ratio="16:9",
        )
        self.assertAlmostEqual(cost, 1.015, places=3)

    def test_kling_mischief_and_loop_payloads(self):
        refs = build_vision_arguments(
            R2V_MODELS["kling 4.5 preview reference"],
            prompt="the skater from @Image1",
            ref_urls=["https://example.com/a.jpg", "https://example.com/b.jpg"],
            duration="10",
            resolution="1080p",
            aspect_ratio="16:9",
        )
        self.assertEqual(
            refs["image_urls"],
            ["https://example.com/a.jpg", "https://example.com/b.jpg"],
        )
        self.assertEqual(refs["duration"], 10)
        self.assertEqual(refs["resolution"], "1080p")
        self.assertNotIn("generate_audio", refs)

        mischief = build_vision_arguments(
            I2V_MODELS["mischief 2 i2v"],
            prompt="she nods",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="10",
            aspect_ratio="9:16",
            resolution="768p",
            generate_audio=False,
        )
        self.assertEqual(mischief["duration"], 10)
        self.assertIsInstance(mischief["duration"], int)
        self.assertEqual(mischief["end_image_url"], "https://example.com/end.jpg")
        self.assertIs(mischief["audio"], False)
        self.assertNotIn("generate_audio", mischief)
        self.assertNotIn("resolution", mischief)

        one = build_vision_arguments(
            I2V_MODELS["mischief 1 i2v"],
            prompt="the pumpkin lights up",
            image_url="https://example.com/start.jpg",
            duration="3",
            resolution="480p",
            aspect_ratio="16:9",
        )
        self.assertEqual(one["duration"], 3)
        self.assertEqual(one["resolution"], "480p")
        self.assertNotIn("aspect_ratio", one)

        loop = build_vision_arguments(
            T2V_MODELS["h3 max loop t2v"],
            prompt="a coat walks toward camera",
            duration="8.5",
            aspect_ratio="16:9",
            resolution="768P",
        )
        self.assertEqual(loop["duration"], 8.5)
        self.assertIsInstance(loop["duration"], float)
        self.assertEqual(loop["resolution"], "768P")

        loop_i2v = build_vision_arguments(
            I2V_MODELS["h3 max loop i2v"],
            prompt="she keeps walking",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="4.25",
            resolution="1080P",
        )
        self.assertEqual(loop_i2v["duration"], 4.25)
        self.assertEqual(loop_i2v["image_url"], "https://example.com/start.jpg")
        self.assertNotIn("end_image_url", loop_i2v)
        self.assertNotIn("aspect_ratio", loop_i2v)

    def test_iris_layerize_mirelo_and_mai(self):
        still = build_vision_arguments(
            T2I_MODELS["iris360 dev t2i"],
            prompt="a sunlit greenhouse",
            aspect_ratio="16:9",
            num_images=1,
        )
        self.assertEqual(still["prompt"], "a sunlit greenhouse")
        self.assertNotIn("image_size", still)
        self.assertNotIn("num_images", still)
        self.assertNotIn("aspect_ratio", still)

        edit, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["ideogram 4.6 layerize"],
            prompt="",
            image_urls=["https://example.com/a.jpg"],
            parameters={"resolution": "2K"},
        )
        self.assertEqual(edit["image_url"], "https://example.com/a.jpg")
        self.assertEqual(edit["resolution"], "2K")
        self.assertNotIn("prompt", edit)
        self.assertNotIn("aspect_ratio", edit)
        self.assertNotIn("output_format", edit)

        planned = plan_output_files(
            {
                "layers": [
                    {
                        "type": "image",
                        "image": {"url": "https://example.com/bg.png"},
                        "box": {"x": 0, "y": 0, "width": 10, "height": 10},
                        "rotation": 0,
                    },
                    {
                        "type": "image",
                        "image": {"url": "https://example.com/obj.png"},
                        "box": {"x": 1, "y": 1, "width": 4, "height": 4},
                        "rotation": 0,
                    },
                ],
                "width": 10,
                "height": 10,
                "seed": 1,
            }
        )
        self.assertIsNotNone(planned)
        assert planned is not None
        self.assertEqual(planned[0].url, "https://example.com/bg.png")
        self.assertEqual(planned[1].suffix, "_L1")

        text = build_sfx_args(
            SFX_MODELS["mirelo sfx 2.1 text"],
            "rain on a metal roof",
            duration_s=12,
        )
        self.assertEqual(text["num_samples"], 1)
        self.assertEqual(SFX_MODELS["mirelo sfx 2.0 text"].endpoint, "mirelo-ai/sfx2.0/text-to-audio")

        video = build_video_sfx_args(
            VIDEO_SFX_MODELS["mirelo sfx 2.1"],
            "https://example.com/clip.mp4",
            prompt="footsteps",
            duration_s=10,
        )
        self.assertEqual(video["num_samples"], 1)
        self.assertEqual(video["text_prompt"], "footsteps")

        mix = build_video_sfx_args(
            VIDEO_SFX_MODELS["mirelo sfx 2.1 mix"],
            "https://example.com/clip.mp4",
            prompt="room tone",
            duration_s=8,
        )
        self.assertEqual(mix["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(mix["num_samples"], 1)
        self.assertEqual(
            extract_video_url(
                {"video": [{"url": "https://cdn.example/mix.mp4"}], "model": "sfx-2.1"}
            ),
            "https://cdn.example/mix.mp4",
        )

        spoken = build_voiceover_args(
            VOICEOVER_MODELS["mai voice 2.1"],
            "Welcome home.",
            voice="en-US-Harper",
            delivery_notes="joyful",
        )
        self.assertEqual(spoken["text"], "Welcome home.")
        self.assertEqual(spoken["voice"], "en-US-Harper")
        self.assertEqual(spoken["style"], "joyful")
        self.assertNotIn("stability", spoken)
        flash = build_voiceover_args(
            VOICEOVER_MODELS["mai voice 2.1 flash"],
            "Hello.",
            voice="Nope",
        )
        self.assertEqual(flash["voice"], "en-US-Harper")
        self.assertEqual(
            VOICEOVER_MODELS["mai voice 2.1 flash"].endpoint,
            "microsoft/mai-voice-2.1/flash/text-to-speech",
        )


if __name__ == "__main__":
    unittest.main()
