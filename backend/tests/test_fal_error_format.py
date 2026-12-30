"""Clean Fal 422 / FalClientHTTPError messages for the UI."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.errors import format_fal_user_error, friendly_error  # noqa: E402


RAW_422 = (
    "RAW fal: FalClientHTTPError: [{'loc': ['body', 'target_resolution'], "
    "'msg': 'The video is already at or larger than the target resolution. "
    "If you wish to upscale it further, please use a higher target resolution "
    "or use factor-based upscale mode.', 'type': 'value_error', 'input': '1080p'}] "
    "| message=[{'loc': ['body', 'target_resolution'], 'msg': 'The video is already "
    "at or larger than the target resolution. If you wish to upscale it further, "
    "please use a higher target resolution or use factor-based upscale mode.', "
    "'type': 'value_error', 'input': '1080p'}] | args=([{'loc': ['body', "
    "'target_resolution'], 'msg': 'The video is already at or larger than the "
    "target resolution.', 'type': 'value_error', 'input': '1080p'}], 422, "
    "[{'content-type': 'application/json', 'x-fal-served-from': 'fal'}], "
    "'https://docs.fal.ai/errors#unprocessable-entity') "
    "fal (fal-ai/seedvr/upscale/video): Request rejected by the model (invalid input)."
)


class FalErrorFormatTests(unittest.TestCase):
    def test_raw_seedvr_422_becomes_one_clean_sentence(self):
        text = format_fal_user_error(RAW_422, context="SeedVR2 Video Upscale")
        self.assertEqual(
            text,
            "SeedVR2 Video Upscale: The video is already at or larger than 1080p. "
            "Pick a higher target resolution or use factor mode.",
        )
        low = text.lower()
        self.assertNotIn("falclienthttperror", low)
        self.assertNotIn("x-fal-served-from", low)
        self.assertNotIn("args=", low)
        self.assertNotIn("docs.fal.ai", low)
        self.assertNotIn("content-type", low)
        self.assertEqual(text.count("already at or larger"), 1)

    def test_friendly_error_strips_the_same_dump(self):
        text = friendly_error(RAW_422, context="SeedVR2 Video Upscale")
        self.assertIn("already at or larger than 1080p", text)
        self.assertNotIn("RAW fal:", text)
        self.assertNotIn("FalClientHTTPError", text)
        self.assertNotIn("x-fal-served-from", text)


if __name__ == "__main__":
    unittest.main()
