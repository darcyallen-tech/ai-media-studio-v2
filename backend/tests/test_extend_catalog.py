"""Curated Extend chip: order, prices, and join-with-source."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.create_catalog import default_model_for, list_models_for_ui  # noqa: E402
from app.vision_registry import (  # noqa: E402
    EXTEND_MODELS,
    estimate_vision_cost,
    format_vision_cost,
)


class ExtendCatalogTests(unittest.TestCase):
    def test_extend_chip_order_and_defaults(self):
        rows = list_models_for_ui("video", "extend")
        labels = [row.label for row in rows]
        self.assertEqual(labels[0], "Grok Imagine · Extend")
        self.assertEqual(default_model_for("video", "extend").label, labels[0])
        endpoints = [row.endpoint for row in rows]
        for required in (
            "xai/grok-imagine-video/extend-video",
            "fal-ai/veo3.1/extend-video",
            "fal-ai/veo3.1/fast/extend-video",
            "google/gemini-omni-flash/v1.2/extend",
            "minimax/h3-max/extend-video",
            "minimax/h3-max-turbo/extend-video",
            "alibaba/happy-wan/prime/extend-video",
            "alibaba/happy-wan/us/prime/extend-video",
            "blackforestlabs/flux-3/extend-video",
            "fal-ai/pixverse/v6/extend",
            "fal-ai/ltx-2.3-quality/extend-video",
        ):
            self.assertIn(required, endpoints)
        v2v = [row.endpoint for row in list_models_for_ui("video", "v2v")]
        self.assertNotIn("blackforestlabs/flux-3/extend-video", v2v)
        join = {row.endpoint for row in rows if row.supports_join_source}
        self.assertIn("alibaba/happy-wan/us/prime/extend-video", join)
        self.assertIn("google/gemini-omni-flash/v1.2/extend", join)
        self.assertIn("blackforestlabs/flux-3/extend-video", join)
        self.assertNotIn("xai/grok-imagine-video/extend-video", join)

    def test_extend_prices_follow_the_page(self):
        grok = EXTEND_MODELS["grok imagine extend"]
        self.assertAlmostEqual(
            estimate_vision_cost(grok, duration_token="6", input_video_duration_s=6),
            0.36,
            places=2,
        )
        label = format_vision_cost(grok, duration_token="6")
        self.assertIn("source", label)
        wan = EXTEND_MODELS["happy wan prime extend"]
        self.assertAlmostEqual(
            estimate_vision_cost(
                wan,
                duration_token="5",
                resolution="1080p",
                input_video_duration_s=10,
            ),
            3.08,
            places=2,
        )
        veo = EXTEND_MODELS["veo 3.1 extend"]
        self.assertAlmostEqual(
            estimate_vision_cost(veo, duration_token="7s", generate_audio=True),
            2.80,
            places=2,
        )
        self.assertAlmostEqual(
            estimate_vision_cost(veo, duration_token="7s", generate_audio=False),
            1.40,
            places=2,
        )
        pix = EXTEND_MODELS["pixverse v6 extend"]
        self.assertAlmostEqual(
            estimate_vision_cost(
                pix, duration_token="5", resolution="720p", generate_audio=False
            ),
            0.225,
            places=3,
        )

    def test_join_writes_a_stitched_file(self):
        exe = shutil.which("ffmpeg")
        if not exe:
            self.skipTest("ffmpeg is not installed")
        from app.video_prep import concat_source_and_segment

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.mp4"
            segment = root / "segment.mp4"
            joined = root / "joined.mp4"
            for path, color in ((source, "black"), (segment, "white")):
                subprocess.run(
                    [
                        exe, "-y", "-f", "lavfi", "-i",
                        f"color=c={color}:s=160x120:d=0.4",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", str(path),
                    ],
                    check=True,
                    capture_output=True,
                )
            concat_source_and_segment(source, segment, joined)
            self.assertGreater(joined.stat().st_size, 500)


if __name__ == "__main__":
    unittest.main()
