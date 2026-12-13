"""Second-server refusal, clearer Resolve errors, and panel ingest without scripting."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.resolve_adapter import describe_disconnected, describe_import_error  # noqa: E402
from app.resolve_pull import ffmpeg_accurate_frame_args, ingest_local_clip  # noqa: E402
from app.server import decide_listen_port, listener_from_ss, pid_from_netstat  # noqa: E402
from app.spend_ledger import session_total  # noqa: E402


class PortDecisionTests(unittest.TestCase):
    def test_a_second_studio_is_refused(self):
        port, warning = decide_listen_port(
            8000,
            port_open=lambda _port: True,
            health=lambda _port: {"ok": True, "app": "AI Media Studio V2"},
        )
        self.assertIsNone(port)
        self.assertIn("already running on port 8000", warning)
        self.assertIn("DaVinciResolveScript", warning)

    def test_a_foreign_program_on_8000_falls_through_to_8001(self):
        port, warning = decide_listen_port(
            8000,
            port_open=lambda candidate: candidate == 8000,
            health=lambda _port: None,
        )
        self.assertEqual(port, 8001)
        self.assertIn("another program", warning)

    def test_the_message_names_the_program_holding_the_port(self):
        port, warning = decide_listen_port(
            8000,
            port_open=lambda _port: True,
            health=lambda _port: {"ok": True, "app": "AI Media Studio V2"},
            port_owner=lambda _port: "Cursor.exe (pid 4242)",
        )
        self.assertIsNone(port)
        self.assertIn("Cursor.exe (pid 4242)", warning)
        self.assertIn("already running on port 8000", warning)

    def test_netstat_matches_the_port_exactly(self):
        text = "\n".join(
            [
                "TCP 127.0.0.1:18000 0.0.0.0:0 LISTENING 11",
                "TCP 127.0.0.1:8000 0.0.0.0:0 LISTENING 4242",
            ]
        )
        self.assertEqual(pid_from_netstat(text, 8000), 4242)
        self.assertIsNone(pid_from_netstat(text, 80))

    def test_ss_names_the_listener_without_its_command_line(self):
        text = 'LISTEN 0 128 127.0.0.1:8000 0.0.0.0:* users:(("Cursor",pid=99,fd=8))'
        pid, name = listener_from_ss(text, 8000)
        self.assertEqual((pid, name), (99, "Cursor"))
        self.assertIsNone(listener_from_ss(text, 18000)[0])

    def test_health_names_this_panel_session(self):
        from fastapi.testclient import TestClient
        from app.main import app

        body = TestClient(app).get("/health").json()
        self.assertEqual(body["panel_api"], 1)
        self.assertTrue(body.get("started_at"))
        panel = TestClient(app).get("/panel/health").json()
        self.assertEqual(panel["panel_api"], 1)

    def test_a_free_port_starts_there(self):
        port, warning = decide_listen_port(
            8000,
            port_open=lambda _port: False,
            health=lambda _port: None,
        )
        self.assertEqual(port, 8000)
        self.assertIsNone(warning)


class ResolveMessageTests(unittest.TestCase):
    def test_a_missing_module_is_not_described_as_a_preference_problem(self):
        fault = describe_import_error(ModuleNotFoundError("No module named 'DaVinciResolveScript'"))
        self.assertEqual(fault.code, "scripting_missing")
        self.assertIn("DaVinciResolveScript", fault.message)
        self.assertIn("only one copy", fault.message)
        self.assertIn("Workflow Integrations", fault.message)

    def test_an_open_resolve_with_scripting_off_says_to_save_the_preference(self):
        fault = describe_disconnected(True)
        self.assertEqual(fault.code, "scripting_disabled")
        self.assertIn("External scripting", fault.message)
        self.assertIn("Save", fault.message)
        self.assertIn("free version", fault.message)


class IngestTests(unittest.TestCase):
    def test_a_still_is_copied_without_calling_resolve(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "frame.png"
            Image.new("RGB", (8, 8), (180, 90, 40)).save(src)
            with patch("app.resolve_pull.open_resolve", side_effect=AssertionError("scripting")):
                result = ingest_local_clip(
                    src,
                    clip_name="Playhead",
                    frame_still=True,
                    record_frame=120,
                    timeline="Timeline 1",
                )
        self.assertTrue(result.ok)
        self.assertIn("playhead", result.message.lower())
        self.assertEqual(result.items[0]["resolve"]["record_frame"], 120)
        self.assertTrue(Path(result.items[0]["path"]).is_file())

    def test_playhead_frame_seeks_into_the_source_instead_of_copying_the_first_frame(self):
        args = ffmpeg_accurate_frame_args("ffmpeg", Path("clip.mov"), Path("out.png"), 97 / 24)
        self.assertGreater(args.index("-ss"), args.index("-i"))
        self.assertEqual(args[args.index("-frames:v") + 1], "1")
        self.assertTrue(args[args.index("-ss") + 1].startswith("4.0416"))
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "clip.mov"
            src.write_bytes(b"not a real movie")
            seen: list[float] = []

            def runner(path: Path, dest: Path, seconds: float) -> None:
                seen.append(seconds)
                from PIL import Image

                Image.new("RGB", (4, 4), (10, 20, 30)).save(dest)

            result = ingest_local_clip(
                src,
                clip_name="Living Room",
                frame_still=True,
                source_seconds=97 / 24,
                timecode="01:00:33:01",
                record_frame=87193,
                frame_runner=runner,
            )
        self.assertTrue(result.ok)
        self.assertAlmostEqual(seen[0], 97 / 24)
        self.assertIn("01:00:33:01", result.message)
        self.assertTrue(result.items[0]["path"].lower().endswith(".png"))


class SessionSpendTests(unittest.TestCase):
    def test_session_total_ignores_older_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spend.jsonl"
            path.write_text(
                "\n".join(
                    [
                        '{"ts":"2020-01-01T00:00:00+00:00","amount":9}',
                        '{"ts":"2026-12-13T12:00:00+00:00","amount":0.4}',
                        '{"ts":"2026-12-13T12:05:00+00:00","amount":0.44}',
                    ]
                ),
                encoding="utf-8",
            )
            started = datetime(2026, 12, 13, 11, 0, tzinfo=timezone.utc)
            with patch("app.spend_ledger.ledger_path", return_value=path):
                summary = session_total(started)
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["label"], "$0.84")
