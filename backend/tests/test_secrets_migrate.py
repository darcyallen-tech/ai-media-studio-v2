"""The Fal key lives in one user folder, and a stored key beats the environment."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.secrets_store as secrets_store  # noqa: E402
from app.fal.client import get_fal_key  # noqa: E402


class SecretMigrationTests(unittest.TestCase):
    def test_env_file_is_copied_once_and_not_printed(self):
        secret = "fal-test-value-should-not-print"
        other = "xai-test-value-should-not-print"
        with self._isolated() as root:
            env = root / "project.env"
            env.write_text(f"FAL_KEY={secret}\nXAI_API_KEY={other}\n", encoding="utf-8")
            stable = root / "stable"
            buf = io.StringIO()
            with redirect_stdout(buf):
                copied = secrets_store.migrate_secrets()
            self.assertTrue(copied)
            saved = json.loads((stable / "secrets.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["fal_key"], secret)
            self.assertEqual(saved["xai_api_key"], other)
            self.assertNotIn(secret, buf.getvalue())
            self.assertNotIn(other, buf.getvalue())
            secrets_store._MIGRATED = False
            with redirect_stdout(buf):
                self.assertFalse(secrets_store.migrate_secrets())

    def test_a_saved_key_is_not_replaced_by_an_env_file(self):
        with self._isolated() as root:
            stable = root / "stable"
            stable.mkdir()
            (stable / "secrets.json").write_text(
                json.dumps({"fal_key": "already-saved", "xai_api_key": ""}),
                encoding="utf-8",
            )
            (root / "project.env").write_text("FAL_KEY=from-dotenv\n", encoding="utf-8")
            secrets_store.migrate_secrets()
            saved = json.loads((stable / "secrets.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["fal_key"], "already-saved")

    def test_an_older_secrets_file_is_copied(self):
        with self._isolated() as root:
            legacy = root / "old" / "secrets.json"
            legacy.parent.mkdir()
            legacy.write_text(json.dumps({"fal_key": "from-old-file"}), encoding="utf-8")
            with patch.object(secrets_store, "_legacy_secret_files", return_value=[legacy]):
                secrets_store._MIGRATED = False
                secrets_store.migrate_secrets()
            saved = json.loads((root / "stable" / "secrets.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["fal_key"], "from-old-file")

    def test_stored_key_wins_over_the_environment(self):
        with self._isolated():
            secrets_store._write_raw({"fal_key": "from-settings", "xai_api_key": ""})
            os.environ["FAL_KEY"] = "from-env"
            try:
                self.assertEqual(get_fal_key(), "from-settings")
            finally:
                os.environ.pop("FAL_KEY", None)

    def _isolated(self):
        return _Isolation()


class _Isolation:
    def __enter__(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        stable = root / "stable"
        self._patches = [
            patch.object(secrets_store, "app_data_dir", return_value=stable),
            patch.object(secrets_store, "_env_files", return_value=[root / "project.env"]),
            patch.object(secrets_store, "_legacy_secret_files", return_value=[]),
        ]
        for item in self._patches:
            item.start()
        secrets_store._MIGRATED = False
        self.root = root
        return root

    def __exit__(self, exc_type, exc, tb):
        secrets_store._MIGRATED = True
        for item in reversed(self._patches):
            item.stop()
        self._tmp.cleanup()
        return False
