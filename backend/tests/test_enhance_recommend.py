"""Enhance model recommendations: rules, LLM validation, backward-compatible fields."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.enhance import enhance_prompt_text  # noqa: E402
from app.enhance_recommend import (  # noqa: E402
    choose_recommendation,
    live_catalog,
    normalize_media,
    parse_llm_recommendation,
    resolve_current_row,
    rule_recommend,
    validate_recommendation,
)
from app.main import EnhanceIn  # noqa: E402


class EnhanceRecommendTests(unittest.TestCase):
    def test_normalize_media_from_slots_and_image_urls(self):
        media = normalize_media(
            {
                "slots": [
                    {"role": "start", "kind": "image"},
                    {"role": "end", "kind": "image"},
                    {"role": "refs", "kind": "image"},
                    {"role": "clip", "kind": "video"},
                ]
            }
        )
        self.assertTrue(media["start"])
        self.assertTrue(media["end"])
        self.assertTrue(media["clip"])
        self.assertEqual(media["refs"], 1)
        self.assertIn("image", media["kinds"])
        self.assertIn("video", media["kinds"])

        inferred = normalize_media(None, image_urls=["a.png", "b.png", "c.png"])
        self.assertEqual(inferred["images"], 3)
        self.assertTrue(inferred["start"])
        self.assertGreaterEqual(inferred["refs"], 2)

    def test_rule_multiple_refs_on_single_image_model(self):
        media = normalize_media(
            {
                "start": True,
                "refs": 2,
                "images": 3,
                "slots": [
                    {"role": "start", "kind": "image"},
                    {"role": "refs", "kind": "image"},
                    {"role": "refs", "kind": "image"},
                ],
            }
        )
        catalog = live_catalog(mode="image", modality="i2i", tab="edit", media=media)
        current = resolve_current_row(
            "studio:img:flux kontext pro", mode="image", modality="i2i", catalog=catalog
        )
        hit = rule_recommend(
            current=current, media=media, catalog=catalog, tab="edit", modality="i2i"
        )
        self.assertIsNotNone(hit)
        self.assertNotEqual(hit["recommended_model_id"], current["id"])
        self.assertIn(hit["recommended_model_id"], {row["id"] for row in catalog})
        self.assertIn("reference", hit["recommended_reason"].lower())

    def test_rule_start_end_on_model_without_end_frame(self):
        media = normalize_media(
            {
                "start": True,
                "end": True,
                "images": 2,
                "slots": [
                    {"role": "start", "kind": "image"},
                    {"role": "end", "kind": "image"},
                ],
            }
        )
        catalog = live_catalog(mode="video", modality="i2v", tab="video", media=media)
        current = resolve_current_row(
            "vision:veo 3.1 i2v", mode="video", modality="i2v", catalog=catalog
        )
        self.assertFalse(current["supports_end_frame"])
        hit = rule_recommend(
            current=current, media=media, catalog=catalog, tab="video", modality="i2v"
        )
        self.assertIsNotNone(hit)
        picked = next(row for row in catalog if row["id"] == hit["recommended_model_id"])
        self.assertTrue(picked["supports_end_frame"])
        self.assertIn("end frame", hit["recommended_reason"].lower())

    def test_rule_video_clip_on_text_sfx(self):
        media = normalize_media(
            {"clip": True, "videos": 1, "slots": [{"role": "clip", "kind": "video"}]}
        )
        catalog = live_catalog(mode="audio", modality="sfx", tab="audio", media=media)
        current = resolve_current_row(
            "audio:elevenlabs sfx v3", mode="audio", modality="sfx", catalog=catalog
        )
        hit = rule_recommend(
            current=current, media=media, catalog=catalog, tab="audio", modality="sfx"
        )
        self.assertIsNotNone(hit)
        picked = next(row for row in catalog if row["id"] == hit["recommended_model_id"])
        self.assertIn("video_sfx", picked["modalities"])

    def test_validate_drops_invalid_or_current_id(self):
        catalog = live_catalog(mode="image", modality="i2i", tab="edit")
        current = catalog[0]["id"]
        other = catalog[1]["id"]
        self.assertIsNone(validate_recommendation("not-a-real-id", current_id=current, catalog=catalog))
        self.assertIsNone(validate_recommendation(current, current_id=current, catalog=catalog))
        self.assertEqual(
            validate_recommendation(other, current_id=current, catalog=catalog)["id"],
            other,
        )
        parsed = parse_llm_recommendation(
            '{"prompt":"ok","recommended_model_id":"made-up","recommended_reason":"Nope."}'
        )
        self.assertEqual(parsed["recommended_model_id"], "made-up")
        self.assertIsNone(
            choose_recommendation(
                rule=None,
                llm_raw='{"prompt":"ok","recommended_model_id":"made-up","recommended_reason":"Nope."}',
                current_id=current,
                catalog=catalog,
            )
        )
        kept = choose_recommendation(
            rule=None,
            llm_raw=(
                '{"prompt":"ok","recommended_model_id":"%s","recommended_reason":"Better fit."}'
                % other
            ),
            current_id=current,
            catalog=catalog,
        )
        self.assertEqual(kept["recommended_model_id"], other)
        self.assertEqual(kept["recommended_reason"], "Better fit.")

    def test_enhance_keeps_existing_fields_and_adds_valid_recommendation(self):
        catalog = live_catalog(mode="image", modality="i2i", tab="edit")
        current = "studio:img:flux kontext pro"
        other = next(row["id"] for row in catalog if row["id"] != current)
        reply = (
            '{"prompt":"a weathered oak door, brass handle",'
            f'"recommended_model_id":"{other}",'
            '"recommended_reason":"This edit model handles extra reference stills."}'
        )
        with patch("app.enhance.chat_json", return_value=reply), patch(
            "app.enhance.chat_json_vision", return_value=reply
        ):
            out = enhance_prompt_text(
                prompt="oak door",
                model_id=current,
                modality="i2i",
                mode="image",
                tab="edit",
                media={
                    "start": True,
                    "refs": 2,
                    "images": 3,
                    "slots": [
                        {"role": "start", "kind": "image"},
                        {"role": "refs", "kind": "image"},
                        {"role": "refs", "kind": "image"},
                    ],
                },
            )
        self.assertTrue(out["ok"])
        self.assertEqual(out["original"], "oak door")
        self.assertTrue(out["prompt"])
        self.assertIn("vision", out)
        self.assertIn("creative", out)
        self.assertIn("enhance_model", out)
        self.assertIsNone(out["error"])
        self.assertIn("recommended_model_id", out)
        self.assertNotEqual(out["recommended_model_id"], current)
        self.assertTrue(out["recommended_reason"])
        self.assertIn(out["recommended_model_id"], {row["id"] for row in catalog} | {current})

    def test_enhance_drops_invalid_llm_recommendation(self):
        reply = (
            '{"prompt":"soft daylight kitchen",'
            '"recommended_model_id":"totally-fake-model",'
            '"recommended_reason":"Try this."}'
        )
        with patch("app.enhance.chat_json", return_value=reply):
            out = enhance_prompt_text(
                prompt="kitchen",
                model_id="studio:img:flux 3.1 edit",
                modality="i2i",
                mode="image",
            )
        self.assertTrue(out["ok"])
        self.assertEqual(out["original"], "kitchen")
        self.assertTrue(out["prompt"])
        self.assertNotIn("recommended_model_id", out)
        self.assertNotIn("recommended_reason", out)

    def test_enhance_without_new_fields_stays_compatible(self):
        body = EnhanceIn(prompt="a red door", model_id="studio:img:flux 3.1 edit")
        self.assertEqual(body.mode, "image")
        self.assertIsNone(body.tab)
        self.assertIsNone(body.media)
        reply = '{"prompt":"a weathered red door"}'
        with patch("app.enhance.chat_json", return_value=reply):
            out = enhance_prompt_text(
                prompt=body.prompt,
                model_id=body.model_id,
                modality=body.modality,
                mode=body.mode,
            )
        for key in ("ok", "prompt", "original", "error", "vision", "creative", "enhance_model"):
            self.assertIn(key, out)
        self.assertTrue(out["ok"])
        self.assertEqual(out["original"], "a red door")


if __name__ == "__main__":
    unittest.main()
