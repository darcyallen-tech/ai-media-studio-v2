"""Text-to-SFX and Video-to-SFX catalog, payloads, and output URLs."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.audio_registry import (  # noqa: E402
    SFX_MODELS,
    VIDEO_SFX_MODELS,
    build_sfx_args,
    build_video_sfx_args,
)
from app.audio_service import (  # noqa: E402
    duration_tokens,
    extract_audio_url,
    extract_video_url,
    generate_audio,
    ui_audio_registries,
)


class AudioSfxCatalogTests(unittest.TestCase):
    def test_models_endpoint_lists_sfx_and_video_sfx(self):
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)
        sfx = client.get("/models", params={"mode": "audio", "modality": "sfx"}).json()
        video = client.get("/models", params={"mode": "audio", "modality": "video_sfx"}).json()

        sfx_ids = [row["id"] for row in sfx["models"]]
        self.assertEqual(sfx["modality"], "sfx")
        self.assertIn("audio:elevenlabs sfx v3", sfx_ids)
        self.assertIn("audio:sonilo text sfx", sfx_ids)
        self.assertIn("audio:mirelo sfx 2.0 text", sfx_ids)
        self.assertIn("audio:stable audio 3 sfx", sfx_ids)
        self.assertIn("audio:cassetteai sfx", sfx_ids)
        self.assertTrue(all(row["modality"] == "sfx" for row in sfx["models"]))

        video_ids = [row["id"] for row in video["models"]]
        self.assertEqual(video["modality"], "video_sfx")
        self.assertIn("audio:mirelo sfx 2.0", video_ids)
        self.assertIn("audio:sonilo video sfx", video_ids)
        self.assertIn("audio:kling video to audio", video_ids)
        self.assertIn("audio:mmaudio v2", video_ids)
        self.assertIn("audio:sonilo video sfx mix", video_ids)
        self.assertTrue(all(row["modality"] == "video_sfx" for row in video["models"]))

        sonilo = next(row for row in sfx["models"] if row["id"] == "audio:sonilo text sfx")
        self.assertEqual(sonilo["duration_max"], 180.0)
        self.assertEqual(sonilo["default_duration"], "8")
        self.assertIn("180", sonilo["duration_enum"])

    def test_registries_keep_stable_audio_25_off_sfx(self):
        sfx_endpoints = {spec.endpoint for spec in SFX_MODELS.values()}
        self.assertNotIn("fal-ai/stable-audio-25/text-to-audio", sfx_endpoints)
        self.assertEqual(
            set(ui_audio_registries("sfx")),
            {"sfx"},
        )
        self.assertEqual(
            set(ui_audio_registries("video_sfx")),
            {"video_sfx"},
        )


class AudioSfxPayloadTests(unittest.TestCase):
    def test_mirelo_text_always_sends_one_sample(self):
        spec = SFX_MODELS["mirelo sfx 2.0 text"]
        args = build_sfx_args(spec, "rain on a metal roof", duration_s=12, seed=9)
        self.assertEqual(args["prompt"], "rain on a metal roof")
        self.assertEqual(args["duration"], 12.0)
        self.assertEqual(args["num_samples"], 1)
        self.assertEqual(args["upload_audio_format"], "wav")
        self.assertEqual(args["seed"], 9)
        clamped = build_sfx_args(spec, "wind", duration_s=900)
        self.assertEqual(clamped["duration"], 600.0)
        tiny = build_sfx_args(spec, "tick", duration_s=0.05)
        self.assertEqual(tiny["duration"], 0.1)

    def test_sonilo_text_allows_180s(self):
        spec = SFX_MODELS["sonilo text sfx"]
        args = build_sfx_args(spec, "distant thunder", duration_s=180)
        self.assertEqual(args["duration"], 180.0)
        over = build_sfx_args(spec, "distant thunder", duration_s=240)
        self.assertEqual(over["duration"], 180.0)
        toks, default = duration_tokens(spec)
        self.assertEqual(default, "8")
        self.assertIn("180", toks)

    def test_stable_audio_3_and_cassette_payloads(self):
        sa3 = build_sfx_args(
            SFX_MODELS["stable audio 3 sfx"],
            "harbor bells",
            duration_s=22,
            negative_prompt="music",
        )
        self.assertEqual(sa3["prompt"], "harbor bells")
        self.assertEqual(sa3["duration"], 22.0)
        self.assertEqual(sa3["output_format"], "mp3")
        self.assertEqual(sa3["negative_prompt"], "music")
        over = build_sfx_args(SFX_MODELS["stable audio 3 sfx"], "hit", duration_s=200)
        self.assertEqual(over["duration"], 120.0)

        cassette = build_sfx_args(
            SFX_MODELS["cassetteai sfx"],
            "dog barking",
            duration_s=7.4,
        )
        self.assertEqual(cassette["prompt"], "dog barking")
        self.assertEqual(cassette["duration"], 7)
        self.assertIsInstance(cassette["duration"], int)
        short = build_sfx_args(SFX_MODELS["cassetteai sfx"], "tick", duration_s=0.2)
        self.assertEqual(short["duration"], 1)

    def test_elevenlabs_still_uses_text_and_duration_seconds(self):
        args = build_sfx_args(
            SFX_MODELS["elevenlabs sfx v3"],
            "glass break",
            duration_s=4,
            loop=True,
        )
        self.assertEqual(args["text"], "glass break")
        self.assertEqual(args["duration_seconds"], 4.0)
        self.assertTrue(args["loop"])
        self.assertNotIn("prompt", args)

    def test_mirelo_video_always_sends_one_sample(self):
        spec = VIDEO_SFX_MODELS["mirelo sfx 2.0"]
        args = build_video_sfx_args(
            spec,
            "https://example.com/clip.mp4",
            prompt="footsteps",
            duration_s=10,
        )
        self.assertEqual(args["video_url"], "https://example.com/clip.mp4")
        self.assertEqual(args["text_prompt"], "footsteps")
        self.assertEqual(args["num_samples"], 1)
        self.assertEqual(args["duration"], 10.0)


class AudioSfxOutputTests(unittest.TestCase):
    def test_extract_audio_url_shapes(self):
        self.assertEqual(
            extract_audio_url({"audio": {"url": "https://cdn.example/a.mp3"}}),
            "https://cdn.example/a.mp3",
        )
        self.assertEqual(
            extract_audio_url(
                {"audio": [{"url": "https://cdn.example/mirelo.wav"}]}
            ),
            "https://cdn.example/mirelo.wav",
        )
        self.assertEqual(
            extract_audio_url(
                {"audio_file": {"url": "https://cdn.example/cassette.wav"}}
            ),
            "https://cdn.example/cassette.wav",
        )
        self.assertEqual(
            extract_audio_url(
                {
                    "audio": {"url": "https://cdn.example/sonilo.mp3"},
                    "audios": [{"url": "https://cdn.example/sonilo.mp3"}],
                }
            ),
            "https://cdn.example/sonilo.mp3",
        )

    def test_extract_video_url_for_muxed_mmaudio(self):
        self.assertEqual(
            extract_video_url({"video": {"url": "https://cdn.example/out.mp4"}}),
            "https://cdn.example/out.mp4",
        )
        self.assertIsNone(extract_audio_url({"video": {"url": "https://cdn.example/out.mp4"}}))

    def test_video_sfx_requires_a_source_clip(self):
        result = generate_audio(
            modality="video_sfx",
            model_id="audio:mirelo sfx 2.0",
            prompt="",
            duration="10",
            extra={},
            output_dir=".",
        )
        self.assertFalse(result.ok)
        self.assertIn("source clip", result.status.lower())


if __name__ == "__main__":
    unittest.main()
