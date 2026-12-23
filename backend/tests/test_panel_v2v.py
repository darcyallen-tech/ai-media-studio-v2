"""Resolve panel V2V catalog listing and Enhance recommendations."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.create_catalog import list_models_for_ui  # noqa: E402
from app.enhance_recommend import (  # noqa: E402
    live_catalog,
    normalize_media,
    resolve_current_row,
    rule_recommend,
)


V2V_IDS = (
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


if __name__ == "__main__":
    unittest.main()
