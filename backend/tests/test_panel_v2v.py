"""Resolve panel V2V catalog listing and Enhance recommendations."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.create import CreateParams, CreateSlots, CreateState, estimate_create_cost  # noqa: E402
from app.create_catalog import list_models_for_ui  # noqa: E402
from app.enhance_recommend import (  # noqa: E402
    live_catalog,
    normalize_media,
    resolve_current_row,
    rule_recommend,
)
from app.tools_service import list_tools  # noqa: E402
from app.vision_registry import (  # noqa: E402
    V2V_MODELS,
    build_vision_arguments,
    estimate_vision_cost,
    format_vision_cost,
)


V2V_IDS = (
    "vision:happy wan prime edit",
    "vision:happy wan us prime edit",
    "studio:vid:ray 3.2 v2v",
    "vision:kling v4 edit",
    "vision:kling v4 flash edit",
    "vision:gemini omni 1.2 edit",
    "vision:muse video 2 edit",
    "vision:ltx 2.5 layout",
    "vision:h3 max relight",
    "vision:h3 max reframe",
    "vision:ltx 2.5 reframe",
    "vision:ltx 2.5 compositing",
    "vision:ltx 2.5 alpha",
    "vision:ltx 2.5 hdr",
    "vision:sync 3 lipsync",
    "vision:descript lipsync 2.5",
)


class PanelV2VCatalogTests(unittest.TestCase):
    def test_v2v_catalog_lists_edit_models_and_skips_extend(self):
        rows = list_models_for_ui("video", "v2v")
        ids = {row.id for row in rows}
        for model_id in V2V_IDS:
            self.assertIn(model_id, ids)
        for row in rows:
            self.assertIn("v2v", row.modalities)
            self.assertIn("source_video", row.required_slots)
            self.assertNotIn("extend", row.modalities)
        extend_eps = {row.endpoint for row in list_models_for_ui("video", "extend")}
        self.assertTrue(extend_eps)
        self.assertFalse({row.endpoint for row in rows} & extend_eps)

    def test_t2v_happy_wan_does_not_require_a_start_still(self):
        rows = {row.id: row for row in list_models_for_ui("video", "t2v")}
        wan = rows["vision:happy wan us prime t2v"]
        self.assertEqual(wan.required_slots, ())
        self.assertNotIn("start_still", wan.optional_slots)

    def test_enhance_recommends_v2v_when_a_clip_is_attached(self):
        media = normalize_media(
            {"clip": True, "videos": 1, "slots": [{"role": "clip", "kind": "video"}]}
        )
        catalog = live_catalog(mode="video", modality="t2v", tab="video", media=media)
        self.assertTrue(any("v2v" in (row.get("modalities") or []) for row in catalog))
        current = resolve_current_row(
            "vision:happy wan us prime t2v",
            mode="video",
            modality="t2v",
            catalog=catalog,
        )
        self.assertIsNotNone(current)
        hit = rule_recommend(
            current=current, media=media, catalog=catalog, tab="video", modality="t2v"
        )
        self.assertIsNotNone(hit)
        picked = next(row for row in catalog if row["id"] == hit["recommended_model_id"])
        self.assertIn("v2v", picked["modalities"])
        self.assertIn("clip", hit["recommended_reason"].lower())

    def test_happy_wan_edit_builds_payload_and_estimates(self):
        rows = {row.id: row for row in list_models_for_ui("video", "v2v")}
        prime = rows["vision:happy wan prime edit"]
        self.assertEqual(prime.endpoint, "alibaba/happy-wan/prime/edit-video")
        self.assertEqual(prime.required_slots, ("source_video",))
        self.assertIn("4k hdr", prime.resolution_choices)
        us = rows["vision:happy wan us prime edit"]
        self.assertEqual(us.endpoint, "alibaba/happy-wan/us/prime/edit-video")
        self.assertEqual(us.resolution_choices, ("480p", "720p", "1080p"))

        args = build_vision_arguments(
            V2V_MODELS["happy wan prime edit"],
            prompt="turn the playblast into a photoreal dusk street",
            source_video_url="https://example.com/clip.mp4",
            ref_urls=["https://example.com/look.jpg"],
            resolution="4k hdr",
            generate_audio=True,
            aspect_ratio="16:9",
            duration="8",
        )
        self.assertEqual(args["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(args["prompt"], "turn the playblast into a photoreal dusk street")
        self.assertEqual(args["resolution"], "4k")
        self.assertIs(args["hdr"], True)
        self.assertIs(args["audio"], True)
        self.assertEqual(args["reference_image_urls"], ["https://example.com/look.jpg"])
        self.assertNotIn("duration", args)
        self.assertNotIn("aspect_ratio", args)
        self.assertNotIn("generate_audio", args)
        self.assertNotIn("negative_prompt", args)

        us_args = build_vision_arguments(
            V2V_MODELS["happy wan us prime edit"],
            prompt="make it claymation",
            source_video_url="https://example.com/clip.mp4",
            resolution="1080p",
        )
        self.assertEqual(us_args["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(us_args["resolution"], "1080p")
        self.assertNotIn("hdr", us_args)

        spec = V2V_MODELS["happy wan prime edit"]
        self.assertAlmostEqual(
            estimate_vision_cost(
                spec,
                duration_token="5",
                resolution="1080p",
                input_video_duration_s=5,
            ),
            2.24,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(
                spec,
                duration_token="5",
                resolution="4k",
                input_video_duration_s=5,
            ),
            4.10,
            places=2,
        )
        label = format_vision_cost(
            spec,
            duration_token="5",
            resolution="1080p",
            input_video_duration_s=5,
        )
        self.assertIn("2.24", label)
        cost = estimate_create_cost(
            CreateState(
                mode="video",
                modality="v2v",
                model_id="vision:happy wan prime edit",
                prompt="restyle the clip",
                params=CreateParams(duration="5", resolution="1080p", audio_on=True),
                slots=CreateSlots(source_video="clip.mp4"),
            )
        )
        self.assertTrue(cost)
        self.assertNotEqual(cost, "Est. cost: —")

    def test_v2v_lane_excludes_upscale_and_video_still(self):
        rows = list_models_for_ui("video", "v2v")
        ids = {row.id for row in rows}
        endpoints = {row.endpoint for row in rows}
        labels = {row.label for row in rows}
        self.assertNotIn("vision:gemini omni 1.2 upscale", ids)
        self.assertNotIn("vision:ltx 2.5 upscale", ids)
        self.assertNotIn("vision:nano banana 3 video still", ids)
        self.assertNotIn("google/gemini-omni-flash/v1.2/upscale", endpoints)
        self.assertNotIn("lightricks/ltx-2.5/upscale", endpoints)
        self.assertNotIn("google/nano-banana-3/video-to-image", endpoints)
        self.assertNotIn("Nano Banana 3 · Video→Image", labels)

        upscalers = list_tools("upscale", "video")
        up_eps = {row.get("endpoint") for row in upscalers}
        up_ids = {row.get("id") for row in upscalers}
        self.assertIn("lightricks/ltx-2.5/upscale", up_eps)
        self.assertIn("google/gemini-omni-flash/v1.2/upscale", up_eps)
        self.assertIn("tool:ltx 2.5 video", up_ids)
        self.assertIn("tool:gemini omni 1.2 video", up_ids)

    def test_enhance_recommends_happy_wan_for_3d_restyle(self):
        media = normalize_media(
            {"clip": True, "videos": 1, "slots": [{"role": "clip", "kind": "video"}]}
        )
        catalog = live_catalog(mode="video", modality="v2v", tab="video", media=media)
        current = resolve_current_row(
            "vision:kling v4 edit",
            mode="video",
            modality="v2v",
            catalog=catalog,
        )
        hit = rule_recommend(
            current=current,
            media=media,
            catalog=catalog,
            tab="video",
            modality="v2v",
            prompt="restyle this 3D playblast to photoreal",
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["recommended_model_id"], "vision:happy wan prime edit")
        self.assertIn("photoreal", hit["recommended_reason"].lower())


if __name__ == "__main__":
    unittest.main()
