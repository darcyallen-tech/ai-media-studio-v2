"""Models launched on Fal after 25 Dec 2026."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.audio_registry import (  # noqa: E402
    MUSIC_MODELS,
    build_music_args,
    estimate_audio_cost,
    find_audio,
)
from app.catalog_policy import successor_endpoint  # noqa: E402
from app.create_catalog import list_models_for_ui, resolve_model  # noqa: E402
from app.fal.models import IMAGE_EDIT_MODELS, build_edit_arguments  # noqa: E402
from app.vision_registry import (  # noqa: E402
    I2I_MODELS,
    R2I_MODELS,
    T2I_MODELS,
    build_vision_arguments,
    estimate_vision_cost,
)


class CatalogJan01Tests(unittest.TestCase):
    def test_new_rows_are_on_their_lanes(self):
        t2i = [row.endpoint for row in list_models_for_ui("image", "t2i")]
        i2i = [row.endpoint for row in list_models_for_ui("image", "i2i")]
        r2i = [row.endpoint for row in list_models_for_ui("image", "r2i")]
        self.assertIn("alibaba/qwen-image-3.5/text-to-image", t2i)
        self.assertNotIn("alibaba/qwen-image-3/text-to-image", t2i)
        self.assertIn("alibaba/qwen-image-3.5/edit", i2i)
        self.assertNotIn("alibaba/qwen-image-3/edit", i2i)
        self.assertIn("alibaba/qwen-image-3.5/edit", r2i)
        self.assertIn("krea/v2/large/image-to-image", i2i)
        self.assertIn("krea/v2/medium/image-to-image", i2i)
        self.assertIn("krea/v2/medium/turbo/image-to-image", i2i)
        self.assertNotIn("krea/v2/large/text-to-image", t2i)
        self.assertEqual(T2I_MODELS["qwen image 3 t2i"].endpoint, "alibaba/qwen-image-3/text-to-image")
        self.assertEqual(I2I_MODELS["qwen image 3 i2i"].endpoint, "alibaba/qwen-image-3/edit")
        self.assertEqual(R2I_MODELS["qwen image 3.5 r2i"].max_refs, 10)
        self.assertEqual(MUSIC_MODELS["lyria 4"].endpoint, "google/lyria-4")
        self.assertEqual(MUSIC_MODELS["mureka 9.6 song"].endpoint, "mureka/v9.6/generate/song")
        self.assertEqual(
            MUSIC_MODELS["mureka 9.6 instrumental"].endpoint,
            "mureka/v9.6/generate/instrumental",
        )
        self.assertNotIn("mureka/v9.6/generate/song/stream", {s.endpoint for s in MUSIC_MODELS.values()})
        self.assertNotIn(
            "mureka/v9.6/generate/instrumental/stream",
            {s.endpoint for s in MUSIC_MODELS.values()},
        )
        self.assertNotIn("mureka/v9.6/stream", {s.endpoint for s in MUSIC_MODELS.values()})

    def test_supersession_keeps_old_endpoints_callable(self):
        self.assertEqual(
            successor_endpoint("alibaba/qwen-image-3/text-to-image"),
            "alibaba/qwen-image-3.5/text-to-image",
        )
        self.assertEqual(
            successor_endpoint("alibaba/qwen-image-3/edit"),
            "alibaba/qwen-image-3.5/edit",
        )
        self.assertEqual(successor_endpoint("google/lyria-3.5"), "google/lyria-4")
        self.assertEqual(successor_endpoint("fal-ai/lyria2"), "google/lyria-4")
        self.assertEqual(successor_endpoint("fal-ai/lyria3/pro"), "google/lyria-4")
        qwen = resolve_model("vision:qwen image 3 t2i", mode="image", modality="t2i")
        self.assertIsNotNone(qwen)
        assert qwen is not None
        self.assertEqual(qwen.endpoint, "alibaba/qwen-image-3.5/text-to-image")
        lyria = find_audio("lyria 3.5", MUSIC_MODELS)
        self.assertIsNotNone(lyria)
        assert lyria is not None
        self.assertEqual(lyria.endpoint, "google/lyria-4")
        self.assertEqual(MUSIC_MODELS["lyria 3.5"].endpoint, "google/lyria-3.5")
        self.assertEqual(MUSIC_MODELS["lyria 2"].endpoint, "fal-ai/lyria2")

    def test_qwen_35_payload_and_cost(self):
        still = build_vision_arguments(
            T2I_MODELS["qwen image 3.5 t2i"],
            prompt="a shop sign that says OPEN",
            aspect_ratio="16:9 landscape",
            resolution="2K",
            num_images=1,
            negative_prompt="blurry",
        )
        self.assertEqual(still["prompt"], "a shop sign that says OPEN")
        self.assertIn("image_size", still)
        self.assertNotIn("negative_prompt", still)
        self.assertAlmostEqual(
            estimate_vision_cost(
                T2I_MODELS["qwen image 3.5 t2i"],
                resolution="1K",
            ),
            0.012,
            places=3,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(
                T2I_MODELS["qwen image 3.5 t2i"],
                resolution="2K",
            ),
            0.024,
            places=3,
        )

        edit, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["qwen image 3.5"],
            prompt="rewrite the sign",
            image_urls=["https://example.com/a.jpg", "https://example.com/b.jpg"],
            parameters={"resolution": "1K", "negative_prompt": "blurry"},
        )
        self.assertEqual(
            edit["image_urls"],
            ["https://example.com/a.jpg", "https://example.com/b.jpg"],
        )
        self.assertIn("image_size", edit)
        self.assertNotIn("negative_prompt", edit)
        self.assertNotIn("image_url", edit)

    def test_krea_i2i_sends_singular_image_url(self):
        args, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["krea 2 large i2i"],
            prompt="make it dusk",
            image_urls=["https://example.com/start.jpg", "https://example.com/extra.jpg"],
            parameters={"aspect_ratio": "16:9", "strength": 0.7, "resolution": "1K"},
        )
        self.assertEqual(args["prompt"], "make it dusk")
        self.assertEqual(args["image_url"], "https://example.com/start.jpg")
        self.assertNotIn("image_urls", args)
        self.assertEqual(args["aspect_ratio"], "16:9")
        self.assertEqual(args["strength"], 0.7)
        self.assertNotIn("num_images", args)
        self.assertNotIn("output_format", args)
        self.assertNotIn("resolution", args)
        self.assertNotIn("image_size", args)
        self.assertEqual(IMAGE_EDIT_MODELS["krea 2 medium i2i"].cost_per_image, 0.03)
        self.assertEqual(IMAGE_EDIT_MODELS["krea 2 medium turbo i2i"].cost_per_image, 0.015)

        matched, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["krea 2 medium turbo i2i"],
            prompt="keep the crop",
            image_urls=["https://example.com/start.jpg"],
            parameters={"aspect_ratio": "auto"},
        )
        self.assertIn(matched["aspect_ratio"], IMAGE_EDIT_MODELS["krea 2 medium turbo i2i"].allowed_aspect_ratios)
        self.assertNotEqual(matched["aspect_ratio"], "auto")

    def test_mureka_and_lyria_4_music_payloads(self):
        song = build_music_args(
            MUSIC_MODELS["mureka 9.6 song"],
            "bright indie pop",
            duration_s=30,
            instrumental=False,
            lyrics="[Verse]\nhold on",
        )
        self.assertEqual(song["prompt"], "bright indie pop")
        self.assertEqual(song["lyrics"], "[Verse]\nhold on")
        self.assertEqual(song["duration"], 120)
        self.assertEqual(song["output_format"], "mp3")
        self.assertEqual(song["num_outputs"], 1)
        self.assertNotIn("styles", song)

        prompt_only = build_music_args(
            MUSIC_MODELS["mureka 9.6 song"],
            "night drive synthwave",
            duration_s=180,
            instrumental=True,
        )
        self.assertIn("night drive synthwave", prompt_only["prompt"])
        self.assertNotIn("lyrics", prompt_only)
        self.assertEqual(prompt_only["duration"], 180)

        inst = build_music_args(
            MUSIC_MODELS["mureka 9.6 instrumental"],
            "warm piano bed",
            duration_s=90,
            instrumental=True,
            lyrics="should be ignored",
        )
        self.assertEqual(inst["prompt"], "warm piano bed")
        self.assertNotIn("lyrics", inst)
        self.assertEqual(inst["duration"], 120)
        self.assertEqual(estimate_audio_cost(MUSIC_MODELS["mureka 9.6 instrumental"]), 0.15)

        lyria = build_music_args(
            MUSIC_MODELS["lyria 4"],
            "arena rock",
            duration_s=90,
            instrumental=False,
            lyrics="[Chorus]\nsing it",
            image_url="https://example.com/still.png",
        )
        self.assertIn("arena rock\n\nLyrics:\n[Chorus]\nsing it", lyria["prompt"])
        self.assertIn("About 90 seconds.", lyria["prompt"])
        self.assertEqual(lyria["output_format"], "mp3")
        self.assertNotIn("image_url", lyria)
        self.assertEqual(estimate_audio_cost(MUSIC_MODELS["lyria 4"], duration_s=180), 0.10)


if __name__ == "__main__":
    unittest.main()
