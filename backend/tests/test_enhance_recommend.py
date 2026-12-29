"""Enhance model recommendations: rules, LLM validation, backward-compatible fields."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.enhance import enhance_prompt_text  # noqa: E402
from app.enhance_recommend import (  # noqa: E402
    catalog_prompt_block,
    choose_recommendation,
    live_catalog,
    normalize_media,
    parse_llm_recommendation,
    resolve_current_row,
    rule_recommend,
    tab_for_model,
    validate_recommendation,
)
from app.tools_service import list_tools  # noqa: E402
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

    def _clip_media(self):
        return normalize_media(
            {"clip": True, "videos": 1, "slots": [{"role": "clip", "kind": "video"}]}
        )

    def test_live_catalog_includes_video_upscalers_when_clip_attached(self):
        media = self._clip_media()
        catalog = live_catalog(mode="video", modality="t2v", tab="video", media=media)
        ids = {row["id"] for row in catalog}
        self.assertIn("tool:gemini omni 1.2 video", ids)
        self.assertIn("tool:ltx 2.5 video", ids)
        self.assertIn("tool:seedvr video", ids)
        up_ids = {row["id"] for row in list_tools("upscale", "video")}
        self.assertTrue(up_ids <= ids)

    def test_live_catalog_includes_image_upscalers_when_still_attached(self):
        media = normalize_media(
            {"start": True, "images": 1, "slots": [{"role": "start", "kind": "image"}]}
        )
        for tab, mode, modality in (
            ("image", "image", "t2i"),
            ("edit", "image", "i2i"),
        ):
            catalog = live_catalog(mode=mode, modality=modality, tab=tab, media=media)
            ids = {row["id"] for row in catalog}
            self.assertIn("tool:topaz", ids)
            self.assertIn("tool:seedvr", ids)

    def test_catalog_prompt_block_keeps_v2v_and_video_upscalers_with_clip(self):
        media = self._clip_media()
        catalog = live_catalog(mode="video", modality="v2v", tab="video", media=media)
        block = catalog_prompt_block(catalog, media=media)
        self.assertIn("vision:happy wan prime edit", block)
        self.assertIn("tool:gemini omni 1.2 video", block)
        self.assertIn("tool:ltx 2.5 video", block)
        self.assertIn("tool:seedvr video", block)
        self.assertNotIn("vision:happy wan us prime t2v", block)
        v2v_ids = [
            row["id"]
            for row in catalog
            if "v2v" in (row.get("modalities") or [])
        ]
        for model_id in v2v_ids:
            self.assertIn(model_id, block)
        for row in list_tools("upscale", "video"):
            self.assertIn(row["id"], block)

    def test_quality_grade_prompt_recommends_video_upscaler(self):
        prompt = (
            "Increase the image quality of the video clip and a clean color grade for rec 709"
        )
        media = self._clip_media()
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
            prompt=prompt,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["recommended_model_id"], "tool:seedvr video")
        self.assertNotEqual(hit["recommended_model_id"], "tool:topaz bit depth")
        picked = next(row for row in catalog if row["id"] == hit["recommended_model_id"])
        self.assertEqual(picked.get("mode"), "tool")
        self.assertIn("upscale", picked.get("modalities") or [])
        self.assertEqual(picked.get("kind"), "video")
        self.assertEqual(tab_for_model(picked), "upscale")
        reason = hit["recommended_reason"].lower()
        self.assertIn("upscale", reason)
        self.assertTrue("color grade" in reason or "rec.709" in reason)
        self.assertTrue("separately" in reason or "color page" in reason)
        self.assertNotIn("8-bit to 10-bit", reason)

        reply = '{"prompt":"Increase clip quality and deliver a clean Rec.709 grade."}'
        with patch("app.enhance.chat_json", return_value=reply):
            out = enhance_prompt_text(
                prompt=prompt,
                model_id="vision:kling v4 edit",
                modality="v2v",
                mode="video",
                tab="video",
                media={
                    "clip": True,
                    "videos": 1,
                    "slots": [{"role": "clip", "kind": "video"}],
                },
            )
        self.assertTrue(out["ok"])
        self.assertEqual(out.get("recommended_model_id"), "tool:seedvr video")
        self.assertNotEqual(out.get("recommended_model_id"), "tool:topaz bit depth")
        self.assertEqual(out.get("recommended_tab"), "upscale")
        self.assertEqual(out.get("recommended_modality"), "upscale")
        out_reason = str(out.get("recommended_reason") or "").lower()
        self.assertTrue("separately" in out_reason or "color page" in out_reason)

        four_k = rule_recommend(
            current=current,
            media=media,
            catalog=catalog,
            tab="video",
            modality="v2v",
            prompt="Upscale this clip to 4K and keep a clean Rec.709 grade",
        )
        self.assertEqual(four_k["recommended_model_id"], "tool:gemini omni 1.2 video")
        eight_k = rule_recommend(
            current=current,
            media=media,
            catalog=catalog,
            tab="video",
            modality="v2v",
            prompt="Upscale this listing clip to 8K",
        )
        self.assertEqual(eight_k["recommended_model_id"], "tool:ltx 2.5 video")

    def test_explicit_bit_depth_prompt_recommends_topaz_bit_depth(self):
        prompt = "Convert this 8-bit clip to 10-bit SDR and reduce banding"
        media = self._clip_media()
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
            prompt=prompt,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["recommended_model_id"], "tool:topaz bit depth")
        self.assertEqual(tab_for_model(next(row for row in catalog if row["id"] == hit["recommended_model_id"])), "upscale")

    def test_realistic_camera_faithful_prompt_recommends_happy_wan_edit(self):
        prompt = (
            "Remake into a realistic scene with cinematic styling following the "
            "exact camera movement and actions in the clip"
        )
        media = self._clip_media()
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
            prompt=prompt,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["recommended_model_id"], "vision:happy wan prime edit")
        self.assertNotIn("blender", prompt.lower())
        self.assertNotIn("3d", prompt.lower())

        reply = '{"prompt":"Remake the clip as a realistic cinematic scene, keeping camera and action."}'
        with patch("app.enhance.chat_json", return_value=reply):
            out = enhance_prompt_text(
                prompt=prompt,
                model_id="vision:kling v4 edit",
                modality="v2v",
                mode="video",
                tab="video",
                media={
                    "clip": True,
                    "videos": 1,
                    "slots": [{"role": "clip", "kind": "video"}],
                },
            )
        self.assertTrue(out["ok"])
        self.assertEqual(out.get("recommended_model_id"), "vision:happy wan prime edit")
        self.assertEqual(out.get("recommended_tab"), "video")
        self.assertEqual(out.get("recommended_modality"), "v2v")


if __name__ == "__main__":
    unittest.main()
