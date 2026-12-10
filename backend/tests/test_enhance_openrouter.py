"""Enhance bills through Fal OpenRouter, not an xAI key."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.enhance_models import (  # noqa: E402
    ENHANCE_MODELS,
    RECOMMENDED_ENHANCE_MODEL,
    active_enhance_model,
    recommended_model,
)
from app.openrouter_client import (  # noqa: E402
    CHAT_URL,
    EnhanceConfigError,
    _message_text,
    auth_headers,
)


class EnhanceOpenRouterTests(unittest.TestCase):
    def test_chat_url_and_auth_header(self):
        self.assertEqual(
            CHAT_URL,
            "https://fal.run/openrouter/router/openai/v1/chat/completions",
        )
        headers = auth_headers("test-key")
        self.assertEqual(headers["Authorization"], "Key test-key")
        self.assertNotIn("Bearer", headers["Authorization"])

    def test_recommended_default_is_haiku(self):
        spec = recommended_model()
        self.assertEqual(spec.id, RECOMMENDED_ENHANCE_MODEL)
        self.assertTrue(spec.recommended)
        self.assertTrue(spec.vision)
        self.assertIn("0.00006", spec.cost_label())
        ids = {row.id for row in ENHANCE_MODELS}
        for required in (
            "google/gemini-3.8-flash",
            "google/gemini-3.1-flash-lite",
            "anthropic/claude-haiku-5.5",
            "x-ai/grok-4.3",
            "deepseek/deepseek-v4-flash",
        ):
            self.assertIn(required, ids)
        self.assertNotIn("qwen/qwen3.7-flash", ids)
        self.assertNotIn("openai/gpt-5-mini", ids)
        deepseek = next(row for row in ENHANCE_MODELS if row.id.startswith("deepseek/"))
        self.assertIn("Light rewrites", deepseek.notes)
        grok = next(row for row in ENHANCE_MODELS if row.id.startswith("x-ai/"))
        self.assertIn("Light rewrites", grok.notes)

    def test_missing_fal_key_message(self):
        from app.openrouter_client import _fal_key

        import os

        saved = {
            name: os.environ.get(name)
            for name in ("FAL_KEY", "FAL_API_KEY")
        }
        os.environ.pop("FAL_KEY", None)
        os.environ.pop("FAL_API_KEY", None)
        try:
            with self.assertRaises(EnhanceConfigError) as caught:
                _fal_key()
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        self.assertIn("Fal key", str(caught.exception))

    def test_active_model_uses_custom_id(self):
        from app import prefs

        original = prefs.load_prefs

        def fake_prefs():
            data = original()
            data["enhance_model"] = "google/gemini-3.8-flash"
            data["enhance_model_custom"] = "vendor/other-model"
            return data

        prefs.load_prefs = fake_prefs  # type: ignore[method-assign]
        try:
            model_id, label = active_enhance_model()
        finally:
            prefs.load_prefs = original  # type: ignore[method-assign]
        self.assertEqual(model_id, "vendor/other-model")
        self.assertEqual(label, "vendor/other-model")

    def test_removed_model_falls_back_to_haiku(self):
        from app import prefs

        original = prefs.load_prefs

        def fake_prefs():
            data = original()
            data["enhance_model"] = "qwen/qwen3.7-flash"
            data["enhance_model_custom"] = ""
            return data

        prefs.load_prefs = fake_prefs  # type: ignore[method-assign]
        try:
            model_id, _label = active_enhance_model()
        finally:
            prefs.load_prefs = original  # type: ignore[method-assign]
        self.assertEqual(model_id, RECOMMENDED_ENHANCE_MODEL)

    def test_empty_reply_text_is_blank(self):
        self.assertEqual(_message_text({"content": ""}), "")
        self.assertEqual(_message_text({"content": None, "reasoning": "thinking"}), "")
        self.assertEqual(
            _message_text({"content": [{"type": "text", "text": "  hello  "}]}),
            "hello",
        )


if __name__ == "__main__":
    unittest.main()
