"""Ray 3.2 V2V stays on Create. Frame Editor is the pin path."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.create_catalog import list_models_for_ui, resolve_model  # noqa: E402
from app.fal.models import VIDEO_MODELS, build_video_edit_arguments  # noqa: E402
from app.frame_service import (  # noqa: E402
    FRAME_MODELS,
    FrameKeyframe,
    build_frame_arguments,
    frame_models_for_ui,
    resolve_frame_model,
)


class ShortPinV2VTests(unittest.TestCase):
    def test_id_v2v_removed_and_ray_stays_on_v2v(self):
        rows = list_models_for_ui("video", "v2v")
        endpoints = {r.endpoint for r in rows}
        self.assertNotIn("fal-ai/id-v2v", endpoints)
        self.assertNotIn("fal-ai/id-v2v/relight", endpoints)
        ray = next(r for r in rows if r.endpoint == "luma/agent/ray/v3.2/video-to-video")
        self.assertEqual(ray.modalities, ("v2v",))
        self.assertEqual(tuple(ray.duration_enum), ("5", "10"))
        self.assertNotIn("4k", ray.resolution_choices)
        frame_eps = {row["endpoint"] for row in frame_models_for_ui()}
        self.assertIn("lightricks/ltx-2.5/shot-edit", frame_eps)
        self.assertNotIn("fal-ai/id-v2v", frame_eps)

    def test_ray_v2v_is_five_or_ten_seconds(self):
        spec = VIDEO_MODELS["ray 3.2 v2v"]
        args, _notes = build_video_edit_arguments(
            spec,
            prompt="watercolor",
            video_url="https://example.test/clip.mp4",
            image_urls=["https://example.test/start.png"],
            parameters={"duration": "30", "resolution": "4k"},
        )
        self.assertEqual(args["duration"], "10s")
        self.assertEqual(args["resolution"], "540p")
        self.assertEqual(args["start_image_url"], "https://example.test/start.png")
        five = spec.estimate_cost(5, resolution="540p")
        ten = spec.estimate_cost(10, resolution="1080p")
        self.assertAlmostEqual(five or 0, 0.72, places=2)
        self.assertAlmostEqual(ten or 0, 4.32, places=2)

    def test_frame_pin_modes_and_legacy_aleph(self):
        self.assertEqual(resolve_frame_model("runware:aleph@2.0").model_id, "fal:ltx-2.5-shot-edit")
        ltx = FRAME_MODELS["ltx 2.5 shot edit"]
        pins = [
            (FrameKeyframe("a.png", "timestamp", 0.0), "https://example.test/a.png"),
            (FrameKeyframe("b.png", "timestamp", 1.5), "https://example.test/b.png"),
        ]
        args, notes = build_frame_arguments(
            ltx, prompt="red jacket", video_url="https://example.test/clip.mp4", pins=pins
        )
        self.assertEqual(args["keyframes"][1]["time"], 1.5)
        self.assertTrue(any("timestamp" in n.lower() for n in notes))

        wan = FRAME_MODELS["happy wan edit"]
        args, notes = build_frame_arguments(
            wan, prompt="clay", video_url="https://example.test/clip.mp4", pins=pins
        )
        self.assertEqual(len(args["reference_image_urls"]), 2)
        self.assertNotIn("keyframes", args)
        self.assertTrue(any("not sent" in n.lower() or "untimed" in n.lower() for n in notes))

        kling = FRAME_MODELS["kling v4 edit"]
        args, notes = build_frame_arguments(
            kling, prompt="sunset", video_url="https://example.test/clip.mp4", pins=pins
        )
        self.assertEqual(args["start_image_url"], "https://example.test/a.png")
        self.assertEqual(args["end_image_url"], "https://example.test/b.png")
        self.assertNotIn("middle_image_urls", args)
        self.assertTrue(any("time order" in n.lower() or "timestamp" in n.lower() for n in notes))

    def test_retired_catalog_ids_resolve_or_explain(self):
        mai = resolve_model("studio:img:mai image 2.5 pro")
        self.assertIsNotNone(mai)
        self.assertEqual(mai.endpoint, "microsoft/mai-image-2.7/edit")
        ray = resolve_model("vision:luma ray 2")
        self.assertIsNotNone(ray)
        self.assertEqual(ray.endpoint, "luma/agent/ray/v3.2/text-to-video")
        self.assertIsNone(resolve_model("studio:vid:id v2v"))


if __name__ == "__main__":
    unittest.main()
