"""Models launched or changed on Fal after 10 Dec 2026."""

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
    build_voiceover_args,
    find_audio,
)
from app.create_catalog import list_models_for_ui  # noqa: E402
from app.fal.models import IMAGE_EDIT_MODELS, build_edit_arguments  # noqa: E402
from app.tools_registry import (  # noqa: E402
    UPSCALERS,
    VIDEO_DENOISE_MODELS,
    VIDEO_DEBLUR_MODELS,
    VIDEO_UPSCALERS,
    build_video_upscale_args,
)
from app.vision_registry import (  # noqa: E402
    I2V_MODELS,
    R2V_MODELS,
    T2I_MODELS,
    T2V_MODELS,
    V2V_MODELS,
    build_vision_arguments,
    estimate_vision_cost,
)


class CatalogDec18Tests(unittest.TestCase):
    def test_new_video_rows_are_on_their_lanes(self):
        lanes = {
            "t2v": [
                "bytedance/seedance-2.6/text-to-video",
                "meta/muse-video-2/text-to-video",
                "pixverse/v7/text-to-video",
                "kling/v4.5-preview/text-to-video",
                "alibaba/happy-wan/prime/text-to-video",
            ],
            "i2v": [
                "bytedance/seedance-2.6/image-to-video",
                "meta/muse-video-2/image-to-video",
                "pixverse/v7/image-to-video",
                "kling/v4.5-preview/image-to-video",
                "alibaba/happy-wan/prime/image-to-video",
            ],
            "r2v": [
                "bytedance/seedance-2.6/reference-to-video",
                "meta/muse-video-2/reference-to-video",
                "pixverse/v7/reference-to-video",
                "alibaba/happy-wan/prime/reference-to-video",
            ],
            "v2v": [
                "meta/muse-video-2/video-to-video",
                "lightricks/ltx-2.5/layout-to-render",
                "descript/lipsync/v2.5",
                "alibaba/happy-wan/prime/edit-video",
                "alibaba/happy-wan/us/prime/edit-video",
            ],
            "extend": ["meta/muse-video-2/continue-video"],
        }
        for modality, endpoints in lanes.items():
            visible = [row.endpoint for row in list_models_for_ui("video", modality)]
            for endpoint in endpoints:
                self.assertIn(endpoint, visible, modality)
        self.assertNotIn(
            "kling/v4.5-preview/draft-to-video",
            [row.endpoint for row in list_models_for_ui("video", "t2v")],
        )

    def test_seedance_26_payload_keeps_4k_and_string_duration(self):
        args = build_vision_arguments(
            T2V_MODELS["seedance 2.6 t2v"],
            prompt="a slow push down the hall",
            duration="8",
            aspect_ratio="16:9",
            resolution="4k",
            generate_audio=True,
        )
        self.assertEqual(args["duration"], "8")
        self.assertEqual(args["resolution"], "4k")
        self.assertEqual(args["aspect_ratio"], "16:9")
        self.assertIs(args["generate_audio"], True)
        self.assertNotIn("negative_prompt", args)

        i2v = build_vision_arguments(
            I2V_MODELS["seedance 2.6 i2v"],
            prompt="she walks in",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="auto",
            resolution="1080p",
            aspect_ratio="9:16",
        )
        self.assertEqual(i2v["image_url"], "https://example.com/start.jpg")
        self.assertEqual(i2v["end_image_url"], "https://example.com/end.jpg")
        self.assertEqual(i2v["duration"], "auto")
        self.assertEqual(i2v["resolution"], "1080p")
        self.assertNotIn("aspect_ratio", i2v)

        raw = build_vision_arguments(
            R2V_MODELS["seedance 2.6 reference"],
            prompt="use @Image1",
            ref_urls=["https://example.com/a.jpg"],
            ref_video_urls=["https://example.com/clip.mp4"],
            duration="12",
            resolution="1080p",
            aspect_ratio="16:9",
        )
        cleaned = sanitize_seedance_r2v_arguments(
            raw, endpoint="bytedance/seedance-2.6/reference-to-video"
        )
        self.assertEqual(cleaned["resolution"], "1080p")
        self.assertEqual(cleaned["duration"], "12")
        self.assertEqual(cleaned["image_urls"], ["https://example.com/a.jpg"])
        self.assertEqual(cleaned["video_urls"], ["https://example.com/clip.mp4"])
        self.assertNotIn("negative_prompt", cleaned)

        cost = estimate_vision_cost(
            T2V_MODELS["seedance 2.6 t2v"],
            duration_token="5",
            resolution="720p",
            aspect_ratio="16:9",
        )
        self.assertAlmostEqual(cost, 2.441, places=3)

    def test_muse_pixverse_and_kling_payloads(self):
        muse = build_vision_arguments(
            T2V_MODELS["muse video 2 t2v"],
            prompt="a red panda looks up",
            duration="6",
            aspect_ratio="9:16",
            resolution="720p",
        )
        self.assertEqual(muse["duration"], 6)
        self.assertEqual(muse["resolution"], "720p")
        self.assertNotIn("generate_audio", muse)

        refs = build_vision_arguments(
            R2V_MODELS["muse video 2 reference"],
            prompt="the subject in @Image1",
            ref_urls=["https://example.com/a.jpg"],
            ref_audio_urls=["https://example.com/a.wav"],
            duration="5",
        )
        self.assertEqual(refs["reference_image_urls"], ["https://example.com/a.jpg"])
        self.assertEqual(refs["reference_audio_urls"], ["https://example.com/a.wav"])
        self.assertNotIn("image_urls", refs)
        self.assertNotIn("video_urls", refs)

        edit = build_vision_arguments(
            V2V_MODELS["muse video 2 edit"],
            prompt="make @Video1 a night scene",
            source_video_url="https://example.com/clip.mp4",
            ref_urls=["https://example.com/look.jpg"],
            duration="5",
        )
        self.assertEqual(edit["video_urls"], ["https://example.com/clip.mp4"])
        self.assertEqual(edit["reference_image_urls"], ["https://example.com/look.jpg"])

        pix = build_vision_arguments(
            T2V_MODELS["pixverse v7 t2v"],
            prompt="camera drifts left",
            duration="5",
            aspect_ratio="16:9",
            resolution="2k",
            generate_audio=True,
        )
        self.assertEqual(pix["duration"], 5)
        self.assertEqual(pix["resolution"], "2k")
        self.assertIs(pix["generate_audio_switch"], True)
        self.assertNotIn("generate_audio", pix)

        pix_i2v = build_vision_arguments(
            I2V_MODELS["pixverse v7 i2v"],
            prompt="a small nod",
            image_url="https://example.com/start.jpg",
            duration="8",
            aspect_ratio="16:9",
            resolution="720p",
            generate_audio=False,
        )
        self.assertEqual(pix_i2v["image_url"], "https://example.com/start.jpg")
        self.assertNotIn("aspect_ratio", pix_i2v)
        self.assertIs(pix_i2v["generate_audio_switch"], False)

        named = build_vision_arguments(
            R2V_MODELS["pixverse v7 reference"],
            prompt="@Image1 walks like @Video1",
            ref_urls=["https://example.com/a.jpg"],
            ref_video_urls=["https://example.com/clip.mp4"],
            duration="5",
            resolution="720p",
        )
        self.assertEqual(
            named["image_references"],
            [{"image_url": "https://example.com/a.jpg", "ref_name": "Image1"}],
        )
        self.assertEqual(
            named["video_references"],
            [{"video_url": "https://example.com/clip.mp4", "ref_name": "Video1"}],
        )

        kling = build_vision_arguments(
            I2V_MODELS["kling 4.5 preview i2v"],
            prompt="a breeze",
            image_url="https://example.com/start.jpg",
            last_frame_url="https://example.com/end.jpg",
            duration="10",
            resolution="1080p",
            aspect_ratio="16:9",
        )
        self.assertEqual(kling["start_image_url"], "https://example.com/start.jpg")
        self.assertEqual(kling["end_image_url"], "https://example.com/end.jpg")
        self.assertEqual(kling["duration"], 10)
        self.assertEqual(kling["resolution"], "1080p")
        self.assertNotIn("aspect_ratio", kling)

    def test_layout_lipsync_and_happy_wan_4k_hdr(self):
        layout = build_vision_arguments(
            V2V_MODELS["ltx 2.5 layout"],
            prompt="warm afternoon light, oak floors",
            source_video_url="https://example.com/layout.mp4",
            ref_urls=["https://example.com/look.jpg"],
        )
        self.assertEqual(layout["video_url"], "https://example.com/layout.mp4")
        self.assertEqual(layout["reference_image_url"], "https://example.com/look.jpg")
        self.assertNotIn("duration", layout)
        with self.assertRaises(ValueError):
            build_vision_arguments(
                V2V_MODELS["ltx 2.5 layout"],
                prompt="warm light",
                source_video_url="https://example.com/layout.mp4",
            )

        lips = build_vision_arguments(
            V2V_MODELS["descript lipsync 2.5"],
            prompt="this should not be sent",
            source_video_url="https://example.com/face.mp4",
            ref_audio_urls=["https://example.com/line.wav"],
        )
        self.assertEqual(lips["video_url"], "https://example.com/face.mp4")
        self.assertEqual(lips["audio_url"], "https://example.com/line.wav")
        self.assertEqual(lips["sync_mode"], "silence")
        self.assertNotIn("prompt", lips)

        from app.vision_registry import T2V_MODELS as t2v

        wan = build_vision_arguments(
            t2v["happy wan prime t2v"],
            prompt="lights come on",
            duration="5",
            aspect_ratio="16:9",
            resolution="4k hdr",
            generate_audio=True,
        )
        self.assertEqual(wan["resolution"], "4k")
        self.assertIs(wan["hdr"], True)
        self.assertIs(wan["audio"], True)
        self.assertNotIn("generate_audio", wan)

        us = build_vision_arguments(
            t2v["happy wan us prime t2v"],
            prompt="lights come on",
            duration="5",
            resolution="1080p",
        )
        self.assertEqual(us["resolution"], "1080p")
        self.assertNotIn("hdr", us)

    def test_image_rows_and_retired_endpoints(self):
        self.assertEqual(T2I_MODELS["muse image 2 t2i"].endpoint, "meta/muse-image-2")
        still = build_vision_arguments(
            T2I_MODELS["muse image 2 t2i"],
            prompt="a poster",
            aspect_ratio="landscape_16_9",
            num_images=1,
        )
        self.assertEqual(still["image_size"], "landscape_16_9")
        self.assertNotIn("aspect_ratio", still)

        edit, _notes = build_edit_arguments(
            IMAGE_EDIT_MODELS["pixelcut expand"],
            prompt="ignored",
            image_urls=["https://example.com/a.jpg"],
            parameters={},
        )
        self.assertEqual(edit["image_url"], "https://example.com/a.jpg")
        self.assertEqual(edit["left"], 256)
        self.assertEqual(edit["top"], 256)
        self.assertNotIn("prompt", edit)

        self.assertEqual(
            IMAGE_EDIT_MODELS["muse image 2 edit"].endpoint, "meta/muse-image-2/edit"
        )
        self.assertNotIn("google/nano-banana-lite/edit", [
            spec.endpoint for spec in IMAGE_EDIT_MODELS.values()
        ])

        endpoints = []
        for registry in (SFX_MODELS, VIDEO_SFX_MODELS, VOICEOVER_MODELS, T2V_MODELS, V2V_MODELS):
            endpoints.extend(spec.endpoint for spec in registry.values())
        for tool_reg in (UPSCALERS, VIDEO_UPSCALERS, VIDEO_DENOISE_MODELS, VIDEO_DEBLUR_MODELS):
            endpoints.extend(spec.endpoint for spec in tool_reg.values())
        blob = " ".join(endpoints)
        self.assertNotIn("sfx-v1", blob)
        self.assertNotIn("sfx1.6", blob)
        self.assertNotIn("fal-ai/topaz/upscale/image", blob)
        self.assertNotIn("fal-ai/topaz/upscale/video", blob)
        self.assertNotIn("fal-ai/gemini-3.1-flash-tts", blob)

        voice = find_audio("fal-ai/gemini-3.1-flash-tts", VOICEOVER_MODELS)
        self.assertIsNotNone(voice)
        assert voice is not None
        self.assertEqual(voice.endpoint, "google/gemini-3.8-flash-tts")
        spoken = "a" * 1000
        args = build_voiceover_args(voice, spoken, voice="Nope", delivery_notes="warm")
        self.assertEqual(args["prompt"], spoken)
        self.assertEqual(args["voice"], "Kore")
        self.assertEqual(args["style_instructions"], "warm")
        self.assertNotIn("text", args)

        bit = build_video_upscale_args(
            VIDEO_UPSCALERS["topaz bit depth"],
            "https://example.com/clip.mp4",
            target_label="2× scale",
        )
        self.assertEqual(bit["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(bit["output_format"], "mp4")
        self.assertNotIn("upscale_factor", bit)
        self.assertNotIn("model", bit)
        self.assertEqual(VIDEO_UPSCALERS["topaz starlight gen"].extra_defaults["model"], "Starlight 2.7")
        self.assertEqual(
            VIDEO_DENOISE_MODELS["nyx"].extra_defaults["model"], "Artemis High Quality"
        )
        self.assertEqual(UPSCALERS["topaz"].endpoint, "topaz/upscale/image/precision")


if __name__ == "__main__":
    unittest.main()
