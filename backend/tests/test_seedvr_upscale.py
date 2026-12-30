"""SeedVR2 factor / target handling and cost estimates."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.tools_registry import (  # noqa: E402
    SEEDVR_FACTOR_MAX,
    SEEDVR_FACTOR_MIN,
    UPSCALERS,
    VIDEO_UPSCALERS,
    apply_seedvr_target_fallback,
    build_seedvr_image_args,
    build_video_upscale_args,
    clamp_seedvr_factor,
    estimate_video_upscale_cost,
    parse_seedvr_choice,
    parse_video_upscale_target,
    seedvr_source_meets_target,
)
from app.tools_service import estimate_tool_label, list_tools  # noqa: E402


class SeedVRChoiceTests(unittest.TestCase):
    def test_factor_labels_parse_inside_fal_bounds(self):
        self.assertEqual(parse_video_upscale_target("1×")["scale_factor"], 1.0)
        self.assertEqual(parse_video_upscale_target("1.5x")["scale_factor"], 1.5)
        self.assertEqual(parse_video_upscale_target("2×")["scale_factor"], 2.0)
        self.assertEqual(parse_video_upscale_target("4x")["scale_factor"], 4.0)
        self.assertEqual(parse_video_upscale_target("1080p")["target_resolution"], "1080p")
        self.assertEqual(parse_video_upscale_target("2160p")["target_resolution"], "2160p")
        self.assertEqual(clamp_seedvr_factor(0.2), SEEDVR_FACTOR_MIN)
        self.assertEqual(clamp_seedvr_factor(12), SEEDVR_FACTOR_MAX)
        choice = parse_seedvr_choice("1×")
        self.assertEqual(choice["upscale_mode"], "factor")
        self.assertEqual(choice["upscale_factor"], 1.0)

    def test_video_args_send_factor_or_target(self):
        spec = VIDEO_UPSCALERS["seedvr video"]
        target = build_video_upscale_args(spec, "pending", target_label="1080p")
        self.assertEqual(target["upscale_mode"], "target")
        self.assertEqual(target["target_resolution"], "1080p")
        self.assertNotIn("upscale_factor", target)

        factor = build_video_upscale_args(spec, "pending", target_label="1.5×")
        self.assertEqual(factor["upscale_mode"], "factor")
        self.assertEqual(factor["upscale_factor"], 1.5)
        self.assertNotIn("target_resolution", factor)

        same = build_video_upscale_args(spec, "pending", target_label="1×")
        self.assertEqual(same["upscale_mode"], "factor")
        self.assertEqual(same["upscale_factor"], 1.0)

    def test_image_args_support_target_and_factor(self):
        spec = UPSCALERS["seedvr"]
        factor = build_seedvr_image_args(spec, "pending", "2×")
        self.assertEqual(factor["upscale_mode"], "factor")
        self.assertEqual(factor["upscale_factor"], 2.0)
        target = build_seedvr_image_args(spec, "pending", "1440p")
        self.assertEqual(target["upscale_mode"], "target")
        self.assertEqual(target["target_resolution"], "1440p")
        self.assertNotIn("upscale_factor", target)

    def test_source_already_at_target_falls_back_to_factor_one(self):
        self.assertTrue(seedvr_source_meets_target(1920, 1080, "1080p"))
        self.assertTrue(seedvr_source_meets_target(3840, 2160, "1080p"))
        self.assertTrue(seedvr_source_meets_target(3840, 2160, "2160p"))
        self.assertFalse(seedvr_source_meets_target(1280, 720, "1080p"))
        args = apply_seedvr_target_fallback(
            {"upscale_mode": "target", "target_resolution": "1080p", "video_url": "pending"},
            1920,
            1080,
        )
        self.assertEqual(args["upscale_mode"], "factor")
        self.assertEqual(args["upscale_factor"], 1.0)
        self.assertNotIn("target_resolution", args)

        keep = apply_seedvr_target_fallback(
            {"upscale_mode": "target", "target_resolution": "2160p"},
            1920,
            1080,
        )
        self.assertEqual(keep["upscale_mode"], "target")
        self.assertEqual(keep["target_resolution"], "2160p")

    def test_catalog_exposes_factor_and_target_choices(self):
        video = {row["id"]: row for row in list_tools("upscale", "video")}
        seedvr = video["tool:seedvr video"]
        self.assertIn("1080p", seedvr["factor_choices"])
        self.assertIn("1×", seedvr["factor_choices"])
        self.assertIn("1.5×", seedvr["factor_choices"])
        self.assertIn("2×", seedvr["factor_choices"])
        image = {row["id"]: row for row in list_tools("upscale", "image")}
        still = image["tool:seedvr"]
        self.assertIn("1080p", still["factor_choices"])
        self.assertIn("2×", still["factor_choices"])

    def test_estimate_handles_target_and_factor_without_crashing(self):
        spec = VIDEO_UPSCALERS["seedvr video"]
        target_cost = estimate_video_upscale_cost(spec, target_label="1080p", duration_s=5.0)
        factor_cost = estimate_video_upscale_cost(spec, target_label="1×", duration_s=5.0)
        half = estimate_video_upscale_cost(spec, target_label="1.5×", duration_s=5.0)
        self.assertGreater(target_cost, 0)
        self.assertGreater(factor_cost, 0)
        self.assertGreater(half, factor_cost)
        label = estimate_tool_label(
            category="upscale",
            model_id="tool:seedvr video",
            kind="video",
            factor="1×",
            duration_s=5.0,
        )
        self.assertTrue(label)
        target_label = estimate_tool_label(
            category="upscale",
            model_id="tool:seedvr video",
            kind="video",
            factor="2160p",
            duration_s=5.0,
        )
        self.assertTrue(target_label)
        weird = estimate_tool_label(
            category="upscale",
            model_id="tool:seedvr video",
            kind="video",
            factor="not-a-size",
            duration_s=5.0,
        )
        self.assertTrue(weird)


if __name__ == "__main__":
    unittest.main()
