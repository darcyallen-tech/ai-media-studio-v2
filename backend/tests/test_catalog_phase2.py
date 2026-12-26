"""Phase 2 catalog: replacements, new payloads, staging list, Fal form fields."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.audio_registry import build_voiceover_args, find_audio, VOICEOVER_MODELS  # noqa: E402
from app.catalog_policy import successor_endpoint  # noqa: E402
from app.create_catalog import list_models_for_ui, resolve_model  # noqa: E402
from app.fal.models import IMAGE_EDIT_MODELS, build_edit_arguments  # noqa: E402
from app.fal_catalog import schema_to_fields  # noqa: E402
from app.prompt_builder import list_builder_scenarios  # noqa: E402
from app.scenarios import SCENARIOS, app_scenario_items, get_scenario  # noqa: E402
from app.vision_registry import T2I_MODELS, T2V_MODELS, V2V_MODELS, build_vision_arguments  # noqa: E402


class CatalogPhase2Tests(unittest.TestCase):
    def test_replaced_model_resolves_to_the_new_one(self):
        self.assertEqual(
            successor_endpoint("blackforestlabs/flux-3/text-to-image"),
            "blackforestlabs/flux-3.1/text-to-image",
        )
        entry = resolve_model("vision:flux 3 t2i", mode="image", modality="t2i")
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry.endpoint, "blackforestlabs/flux-3.1/text-to-image")
        self.assertIn("replaced by", entry.notes.lower())
        visible = [row.endpoint for row in list_models_for_ui("image", "t2i")]
        self.assertNotIn("blackforestlabs/flux-3/text-to-image", visible)
        self.assertIn("blackforestlabs/flux-3.1/text-to-image", visible)
        self.assertIn("google/nano-banana-3", visible)
        self.assertIn("bytedance/seedream/v5.5/text-to-image", visible)
        self.assertIn("openai/gpt-image-2.6/flare/text-to-image", visible)

    def test_flux_31_video_payload_matches_live_schema(self):
        args = build_vision_arguments(
            T2V_MODELS["flux 3.1 t2v"],
            prompt="a slow push down the hall",
            duration="8",
            aspect_ratio="16:9",
            resolution="1080p",
        )
        self.assertEqual(args["duration"], 8)
        self.assertEqual(args["aspect_ratio"], "16:9")
        self.assertEqual(args["resolution"], "1080p")
        self.assertNotIn("generate_audio", args)

        auto = build_vision_arguments(
            T2V_MODELS["flux 3.1 t2v"],
            prompt="hold",
            duration="auto",
            aspect_ratio="auto",
            resolution="720p",
        )
        self.assertEqual(auto["duration"], "auto")

        from app.vision_registry import I2V_MODELS

        i2v = build_vision_arguments(
            I2V_MODELS["kling v4 i2v"],
            prompt="she walks in",
            image_url="https://example.com/start.jpg",
            duration="5",
            resolution="1080p",
            aspect_ratio="16:9",
        )
        self.assertEqual(i2v["start_image_url"], "https://example.com/start.jpg")
        self.assertEqual(i2v["duration"], 5)
        self.assertNotIn("aspect_ratio", i2v)
        self.assertEqual(i2v["resolution"], "1080p")

    def test_happy_wan_and_nano_tools(self):
        from app.vision_registry import EXTEND_MODELS, I2V_MODELS

        args = build_vision_arguments(
            I2V_MODELS["happy wan us prime i2v"],
            prompt="lights come on",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="5",
            aspect_ratio="auto",
            resolution="1080p",
            generate_audio=True,
        )
        self.assertEqual(args["start_image_url"], "https://example.com/start.jpg")
        self.assertEqual(args["end_image_url"], "https://example.com/end.jpg")
        self.assertEqual(args["aspect_ratio"], "adaptive")
        self.assertIs(args["audio"], True)
        self.assertNotIn("generate_audio", args)

        extend = build_vision_arguments(
            EXTEND_MODELS["happy wan us prime extend"],
            prompt="continue down the drive",
            source_video_url="https://example.com/clip.mp4",
            duration="8",
            resolution="720p",
        )
        self.assertEqual(extend["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(extend["duration"], 8)
        self.assertNotIn("aspect_ratio", extend)

        edit, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["nano banana 3 upsample"],
            prompt="",
            image_urls=["https://example.com/a.jpg"],
            parameters={"resolution": "4K"},
        )
        self.assertEqual(edit["image_urls"], ["https://example.com/a.jpg"])
        self.assertEqual(edit["resolution"], "4K")
        self.assertNotIn("prompt", edit)

        depth, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["nano banana 3 perception"],
            prompt="",
            image_urls=["https://example.com/a.jpg"],
            parameters={},
        )
        self.assertEqual(depth["task"], "metric_depth")
        self.assertEqual(depth["image_url"], "https://example.com/a.jpg")

    def test_voice_replacements(self):
        old = find_audio("elevenlabs v3", VOICEOVER_MODELS)
        self.assertIsNotNone(old)
        assert old is not None
        self.assertEqual(old.endpoint, "elevenlabs/tts/eleven-v4")
        args = build_voiceover_args(old, "Welcome home.", voice="Rachel")
        self.assertEqual(args["text"], "Welcome home.")
        self.assertEqual(args["voice"], "Rachel")
        self.assertNotIn("speed", args)
        self.assertNotIn("style", args)
        qwen = find_audio("qwen tts 3.1", VOICEOVER_MODELS)
        assert qwen is not None
        qargs = build_voiceover_args(qwen, "Welcome home.", voice="nope", delivery_notes="warm")
        self.assertEqual(qargs["voice"], "longanhuan_v3.1")
        self.assertEqual(qargs["language"], "Auto")
        self.assertEqual(qargs["instruction"], "warm")

    def test_staging_bar_keeps_the_core(self):
        labels = [label for _key, label in app_scenario_items()]
        self.assertIn("Furniture Pop-in", labels)
        self.assertIn("Object remove", labels)
        self.assertIn("Sky + Mood", labels)
        self.assertIn("Day → Night", labels)
        self.assertIn("Twilight Exterior", labels)
        self.assertNotIn("Lot to Home", labels)
        self.assertNotIn("Dehaze / Clear Air", labels)
        self.assertNotIn("Landscaper", labels)
        self.assertNotIn("Amenity On", labels)
        self.assertNotIn("Season Change", labels)
        retired = get_scenario("lot_to_home")
        self.assertIsNotNone(retired)
        assert retired is not None
        self.assertEqual(retired.key, "lot_to_home")
        self.assertFalse(SCENARIOS["dehaze"].enabled)
        pack = list_builder_scenarios("image", "i2i")
        keys = [row["key"] for row in pack["scenarios"]]
        self.assertIn("object_remove", keys)
        self.assertNotIn("landscaper", keys)

    def test_schema_form_uses_enum_and_required(self):
        fields = schema_to_fields(
            {
                "required": ["prompt", "image_url"],
                "properties": {
                    "prompt": {"type": "string"},
                    "image_url": {"type": "string"},
                    "resolution": {"type": "string", "enum": ["720p", "1080p"], "default": "720p"},
                    "sync_mode": {"type": "boolean", "default": False},
                    "duration": {"anyOf": [{"type": "integer", "minimum": 3, "maximum": 15}, {"type": "null"}], "default": 8},
                },
            }
        )
        names = [field["name"] for field in fields]
        self.assertNotIn("sync_mode", names)
        resolution = next(field for field in fields if field["name"] == "resolution")
        self.assertEqual(resolution["kind"], "select")
        self.assertEqual(resolution["enum"], ["720p", "1080p"])
        image = next(field for field in fields if field["name"] == "image_url")
        self.assertTrue(image["required"])
        self.assertEqual(image["kind"], "file")
        duration = next(field for field in fields if field["name"] == "duration")
        self.assertEqual(duration["kind"], "integer")

    def test_new_video_models_are_on_their_lanes(self):
        t2v = [row.endpoint for row in list_models_for_ui("video", "t2v")]
        for endpoint in (
            "kling/v4/text-to-video",
            "kling/v4/flash/text-to-video",
            "google/gemini-omni-flash/v1.2/text-to-video",
            "alibaba/happy-wan/us/prime/text-to-video",
            "blackforestlabs/flux-3.1/text-to-video",
        ):
            self.assertIn(endpoint, t2v)
        self.assertNotIn("google/gemini-omni-flash/v1.1/text-to-video", t2v)
        self.assertNotIn("alibaba/wan-3.0/text-to-video", t2v)
        v2v = [row.endpoint for row in list_models_for_ui("video", "v2v")]
        self.assertIn("lightricks/ltx-2.5/reframe", v2v)
        self.assertIn("minimax/h3-max/relight", v2v)
        self.assertNotIn("google/nano-banana-3/video-to-image", v2v)
        self.assertIn("kling/v4/video-to-video/edit", v2v)
        self.assertIn("alibaba/happy-wan/prime/edit-video", v2v)
        self.assertIn("alibaba/happy-wan/us/prime/edit-video", v2v)
        self.assertTrue(T2I_MODELS["nano banana 3 t2i"].endpoint.endswith("nano-banana-3"))
        self.assertEqual(V2V_MODELS["ltx 2.5 upscale"].resolution_choices, ("1080p", "4k", "8k"))


if __name__ == "__main__":
    unittest.main()
