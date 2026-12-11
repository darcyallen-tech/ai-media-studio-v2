"""Resolve pull and send, against a fake Resolve scripting object."""

from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.resolve_adapter import (  # noqa: E402
    describe_disconnected,
    open_resolve,
)
from app.resolve_export import send_file_to_resolve  # noqa: E402
from app.library import resolve_library_file  # noqa: E402
from app.resolve_pull import (  # noqa: E402
    ffmpeg_trim_args,
    plan_source_trim,
    pull_from_resolve,
    write_thumbnail_png,
)


class FakeFolder:
    def __init__(self, name: str = "Master") -> None:
        self.name = name
        self.subs: list[FakeFolder] = []

    def GetName(self) -> str:
        return self.name

    def GetSubFolderList(self) -> list[FakeFolder]:
        return list(self.subs)


class FakePoolItem:
    def __init__(self, props: dict[str, str]) -> None:
        self.props = dict(props)
        self.markers: list[tuple] = []

    def GetClipProperty(self, key: str | None = None):
        if key in (None, ""):
            return dict(self.props)
        return self.props.get(key, "")

    def SetClipProperty(self, key: str, value: str) -> bool:
        self.props[key] = value
        return True

    def AddMarker(self, *args) -> bool:
        self.markers.append(args)
        return True


class FakeTimelineItem:
    def __init__(self, **kwargs) -> None:
        self.name = kwargs.get("name", "Clip")
        self.uid = kwargs.get("uid", "id")
        self.pool = kwargs.get("pool")
        self.src_start = kwargs.get("src_start", 0)
        self.src_end = kwargs.get("src_end", 24)
        self.record = kwargs.get("record", 0)
        self.end = kwargs.get("end", self.record + 24)
        self.track = kwargs.get("track", 1)
        self.left = kwargs.get("left", 0)
        self.right = kwargs.get("right", 0)
        self.exports: list[tuple] = []

    def GetName(self) -> str:
        return self.name

    def GetUniqueId(self) -> str:
        return self.uid

    def GetMediaPoolItem(self):
        return self.pool

    def GetSourceStartFrame(self) -> int:
        return self.src_start

    def GetSourceEndFrame(self) -> int:
        return self.src_end

    def GetStart(self, *_args) -> int:
        return self.record

    def GetEnd(self, *_args) -> int:
        return self.end

    def GetLeftOffset(self, *_args):
        return self.left

    def GetRightOffset(self, *_args):
        return self.right

    def GetTrackTypeAndIndex(self):
        return ["video", self.track]

    def ExportFrame(self, offset, options=None):
        self.exports.append((offset, options))
        path = (options or {}).get("filePath")
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(b"\x89PNG\r\n\x1a\nframe")
        return {"success": True}


class FakeMediaPool:
    def __init__(self) -> None:
        self.root = FakeFolder("Master")
        self.imported: list[str] = []
        self.appended: list = []
        self.current = None

    def GetRootFolder(self) -> FakeFolder:
        return self.root

    def AddSubFolder(self, parent: FakeFolder, name: str) -> FakeFolder:
        folder = FakeFolder(name)
        parent.subs.append(folder)
        return folder

    def SetCurrentFolder(self, folder: FakeFolder) -> bool:
        self.current = folder
        return True

    def ImportMedia(self, paths: list[str]):
        self.imported.extend(paths)
        return [FakePoolItem({"File Path": path, "Clip Name": Path(path).name}) for path in paths]

    def AppendToTimeline(self, clips):
        self.appended.append(clips)
        return [FakePoolItem({"File Path": "placed", "Clip Name": "placed"})]


class FakeTimeline:
    def __init__(self) -> None:
        self.fps = "24"
        self.tc = "01:00:00:00"
        self.start = 86400
        self.tracks = {"video": 1, "audio": 1}
        self.locked: set[tuple[str, int]] = set()
        self.markers: list[tuple] = []
        self.added: list[str] = []
        self.selected: list = []
        self.current_item = None
        self.by_track: dict[tuple[str, int], list] = {}
        self.exports: list[tuple] = []
        self.name = "Timeline 1"
        self.thumb = None

    def GetName(self) -> str:
        return self.name

    def GetSetting(self, key: str):
        if key == "timelineFrameRate":
            return self.fps
        return ""

    def GetCurrentTimecode(self) -> str:
        return self.tc

    def GetStartFrame(self) -> int:
        return self.start

    def GetSelectedClips(self):
        return list(self.selected)

    def GetCurrentVideoItem(self):
        return self.current_item

    def GetTrackCount(self, kind: str) -> int:
        return self.tracks.get(kind, 0)

    def AddTrack(self, kind: str, *_args) -> bool:
        self.tracks[kind] = self.tracks.get(kind, 0) + 1
        self.added.append(kind)
        return True

    def GetIsTrackLocked(self, kind: str, index: int) -> bool:
        return (kind, int(index)) in self.locked

    def AddMarker(self, *args) -> bool:
        self.markers.append(args)
        return True

    def GetItemListInTrack(self, kind: str, index: int):
        return list(self.by_track.get((kind, int(index)), []))

    def ExportFrame(self, offset, options=None):
        self.exports.append((offset, options))
        path = (options or {}).get("filePath")
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(b"\x89PNG\r\n\x1a\nfake")
        return {"success": True, "width": 8, "height": 8}

    def GetCurrentClipThumbnailImage(self):
        return self.thumb


class FakeProject:
    def __init__(self, timeline, pool: FakeMediaPool) -> None:
        self.timeline = timeline
        self.pool = pool

    def GetCurrentTimeline(self):
        return self.timeline

    def GetMediaPool(self) -> FakeMediaPool:
        return self.pool


class FakeResolve:
    def __init__(self, project: FakeProject | None) -> None:
        self.project = project

    def GetProjectManager(self):
        return self

    def GetCurrentProject(self):
        return self.project


def _session(timeline=None, pool=None):
    timeline = timeline if timeline is not None else FakeTimeline()
    pool = pool if pool is not None else FakeMediaPool()
    project = FakeProject(timeline, pool)
    return FakeResolve(project), project, timeline, pool


class ResolveMathTests(unittest.TestCase):
    def test_trim_plan_whole_file_and_exclusive_end(self):
        whole = plan_source_trim(
            start_frame=0,
            end_frame=48,
            total_frames=48,
            fps=24,
        )
        self.assertFalse(whole.needed)
        self.assertTrue(whole.valid)

        offsets_say_full = plan_source_trim(
            start_frame=10,
            end_frame=20,
            total_frames=100,
            fps=24,
            left_offset=0,
            right_offset=0,
        )
        self.assertFalse(offsets_say_full.needed)

        partial = plan_source_trim(
            start_frame=24,
            end_frame=72,
            total_frames=200,
            fps=24,
            left_offset=24,
            right_offset=48,
        )
        self.assertTrue(partial.needed)
        self.assertAlmostEqual(partial.start_seconds, 1.0)
        self.assertAlmostEqual(partial.duration_seconds, 2.0)

        from_frames = plan_source_trim(
            start_frame=10,
            end_frame=34,
            total_frames=100,
            fps=24,
        )
        self.assertTrue(from_frames.needed)
        self.assertAlmostEqual(from_frames.start_seconds, 10 / 24)
        self.assertAlmostEqual(from_frames.duration_seconds, 1.0)

        unknown = plan_source_trim(
            start_frame=0,
            end_frame=50,
            total_frames=None,
            fps=25,
        )
        self.assertFalse(unknown.needed)

        empty = plan_source_trim(
            start_frame=10,
            end_frame=10,
            total_frames=100,
            fps=24,
            left_offset=5,
            right_offset=0,
        )
        self.assertFalse(empty.valid)

    def test_ffmpeg_trim_args_use_seconds(self):
        plan = plan_source_trim(
            start_frame=24,
            end_frame=72,
            total_frames=200,
            fps=24,
            left_offset=24,
            right_offset=1,
        )
        args = ffmpeg_trim_args("ffmpeg", Path("in.mov"), Path("out.mp4"), plan)
        self.assertEqual(args[args.index("-ss") + 1], "1.000000")
        self.assertEqual(args[args.index("-t") + 1], "2.000000")
        self.assertIn("0:a?", args)
        self.assertEqual(args[-1], "out.mp4")

    def test_disconnect_messages(self):
        closed = describe_disconnected(False)
        self.assertEqual(closed.code, "not_running")
        self.assertIn("isn't running", closed.message)

        scripting = describe_disconnected(True)
        self.assertEqual(scripting.code, "scripting_disabled")
        self.assertIn("External scripting", scripting.message)

        unknown = describe_disconnected(None)
        self.assertIn("External scripting", unknown.message)
        self.assertIn("free version", unknown.message)

        sentinel = object()
        self.assertIs(open_resolve(sentinel), sentinel)

    def test_thumbnail_png(self):
        raw = bytes(
            [
                255, 0, 0,
                0, 255, 0,
                0, 0, 255,
                255, 255, 255,
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "thumb.png"
            wrote = write_thumbnail_png(
                {"width": 2, "height": 2, "data": base64.b64encode(raw).decode("ascii")},
                dest,
            )
            self.assertTrue(wrote)
            self.assertGreater(dest.stat().st_size, 8)
            self.assertFalse(write_thumbnail_png({"width": 2, "height": 2, "data": "@@@"}, dest))


class ResolvePullTests(unittest.TestCase):
    def _media(self, path: Path, frames: str = "200") -> FakePoolItem:
        path.write_bytes(b"media")
        return FakePoolItem(
            {
                "File Path": str(path),
                "FPS": "24",
                "Frames": frames,
                "Clip Name": path.name,
            }
        )

    def test_selection_pull_trims_partial_and_copies_full(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            uploads = root / "uploads"
            full = root / "door.mov"
            part = root / "window.mov"
            resolve, _project, timeline, _pool = _session()
            timeline.selected = [
                FakeTimelineItem(
                    name="Window",
                    uid="win",
                    pool=self._media(part),
                    src_start=24,
                    src_end=72,
                    record=80,
                    left=24,
                    right=48,
                    track=2,
                ),
                FakeTimelineItem(
                    name="Door",
                    uid="door",
                    pool=self._media(full),
                    src_start=0,
                    src_end=200,
                    record=10,
                    left=0,
                    right=0,
                    track=1,
                ),
            ]
            seen = []

            def runner(src, dest, plan):
                seen.append(plan)
                dest.write_bytes(b"trimmed")

            with patch("app.resolve_pull.UPLOADS_DIR", uploads):
                result = pull_from_resolve("selection", resolve=resolve, trim_runner=runner)

            self.assertTrue(result.ok, result.message)
            self.assertIsNone(result.fallback)
            self.assertEqual(len(result.items), 2)
            self.assertEqual(result.items[0]["resolve"]["clip_id"], "door")
            self.assertEqual(result.items[0]["resolve"]["record_frame"], 10)
            self.assertFalse(result.items[0]["resolve"]["trimmed"])
            self.assertEqual(result.items[1]["resolve"]["clip_id"], "win")
            self.assertTrue(result.items[1]["resolve"]["trimmed"])
            self.assertEqual(len(seen), 1)
            self.assertAlmostEqual(seen[0].start_seconds, 1.0)
            self.assertAlmostEqual(seen[0].duration_seconds, 2.0)
            self.assertTrue(Path(result.items[0]["path"]).is_file())
            self.assertEqual(result.items[0]["kind"], "video")
            self.assertEqual(result.items[0]["source"], "uploads")

    def test_empty_selection_uses_playhead_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "hero.mov"
            resolve, _project, timeline, _pool = _session()
            clip = FakeTimelineItem(
                name="Hero",
                uid="hero-1",
                pool=self._media(src, frames="48"),
                src_start=0,
                src_end=48,
                record=100,
                left=0,
                right=0,
                track=3,
            )
            timeline.selected = []
            timeline.current_item = clip
            with patch("app.resolve_pull.UPLOADS_DIR", Path(tmp) / "uploads"):
                result = pull_from_resolve("selection", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.fallback, "playhead")
            self.assertIn("playhead", result.note or "")
            self.assertIn("V3", result.note or "")
            self.assertEqual(result.items[0]["resolve"]["clip_id"], "hero-1")
            self.assertEqual(result.items[0]["resolve"]["fallback"], "playhead")

    def test_missing_selection_api_scans_track_under_playhead(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "scan.mov"
            resolve, _project, timeline, _pool = _session()
            timeline.tc = "00:00:01:00"
            timeline.start = 0
            timeline.fps = "24"

            def explode():
                raise RuntimeError("selection unavailable")

            timeline.GetSelectedClips = explode  # type: ignore[method-assign]
            timeline.current_item = None
            clip = FakeTimelineItem(
                name="Under",
                uid="under",
                pool=self._media(src, frames="100"),
                src_start=0,
                src_end=100,
                record=0,
                end=100,
                left=0,
                right=0,
                track=1,
            )
            timeline.by_track[("video", 1)] = [clip]
            with patch("app.resolve_pull.UPLOADS_DIR", Path(tmp) / "uploads"):
                result = pull_from_resolve("selection", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.fallback, "playhead")
            self.assertIn("V1", result.note or "")
            self.assertEqual(result.items[0]["resolve"]["clip_id"], "under")

    def test_nothing_selected_and_no_project_and_no_timeline(self):
        resolve, _project, timeline, _pool = _session()
        timeline.selected = []
        timeline.current_item = None
        result = pull_from_resolve("selection", resolve=resolve)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "nothing_selected")
        self.assertIn("playhead", result.message)

        empty = pull_from_resolve("selection", resolve=FakeResolve(None))
        self.assertEqual(empty.code, "no_project")
        self.assertIn("project", empty.message)

        resolve.project.timeline = None
        missing = pull_from_resolve("frame", resolve=resolve)
        self.assertEqual(missing.code, "no_timeline")
        self.assertIn("timeline", missing.message)

    def test_title_selection_explains_itself(self):
        resolve, _project, timeline, _pool = _session()
        timeline.selected = [FakeTimelineItem(name="Lower Third", pool=None, uid="title")]
        timeline.current_item = None
        result = pull_from_resolve("selection", resolve=resolve)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "no_media")
        self.assertIn("Lower Third", result.message)
        self.assertIn("Playhead frame", result.message)

    def test_offline_original_uses_proxy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proxy = root / "proxy.mov"
            proxy.write_bytes(b"proxy")
            pool_item = FakePoolItem(
                {
                    "File Path": str(root / "missing.mov"),
                    "Proxy Media Path": str(proxy),
                    "FPS": "24",
                    "Frames": "10",
                }
            )
            resolve, _project, timeline, _pool = _session()
            timeline.selected = [
                FakeTimelineItem(
                    name="Offline",
                    uid="off",
                    pool=pool_item,
                    src_start=0,
                    src_end=10,
                    left=0,
                    right=0,
                )
            ]
            with patch("app.resolve_pull.UPLOADS_DIR", root / "uploads"):
                result = pull_from_resolve("selection", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertIn("proxy", result.message.lower())

    def test_still_is_copied_without_trim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            still = root / "plate.png"
            still.write_bytes(b"\x89PNG\r\n\x1a\nnot-really")
            pool_item = FakePoolItem({"File Path": str(still), "FPS": "24", "Frames": "1"})
            resolve, _project, timeline, _pool = _session()
            timeline.selected = [
                FakeTimelineItem(
                    name="Plate",
                    uid="plate",
                    pool=pool_item,
                    left=12,
                    right=0,
                    src_start=0,
                    src_end=1,
                )
            ]
            with patch("app.resolve_pull.UPLOADS_DIR", root / "uploads"):
                result = pull_from_resolve("selection", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.items[0]["kind"], "image")
            self.assertFalse(result.items[0]["resolve"]["trimmed"])
            self.assertIn("still", result.message.lower())

    def test_drop_frame_playhead_still_is_an_attachable_library_image(self):
        """The card attaches whatever this returns, the same way as an upload."""
        with tempfile.TemporaryDirectory() as tmp:
            uploads = Path(tmp) / "uploads"
            resolve, _project, timeline, _pool = _session()
            timeline.tc = "01:28:22;14"
            timeline.start = 0
            timeline.fps = "24"
            timeline.current_item = FakeTimelineItem(
                name="Hero",
                uid="hero",
                record=100,
                track=1,
                pool=FakePoolItem({"File Path": "unused.mov"}),
            )
            with (
                patch("app.resolve_pull.UPLOADS_DIR", uploads),
                patch("app.library.UPLOADS_DIR", uploads),
            ):
                result = pull_from_resolve("frame", resolve=resolve)
                self.assertTrue(result.ok, result.message)
                self.assertIn("01:28:22;14", result.message)
                item = result.items[0]
                self.assertEqual(item["kind"], "image")
                self.assertEqual(item["source"], "uploads")
                self.assertTrue(item["path"])
                self.assertTrue(item["url"].startswith("/library/file?"))
                self.assertTrue(item["thumb_url"].startswith("/library/thumb?"))
                self.assertNotIn(";", item["name"])
                self.assertTrue(item["name"].lower().endswith(".png"))
                rel = parse_qs(urlparse(item["url"]).query)["rel"][0]
                self.assertNotIn(";", rel)
                self.assertTrue(rel.startswith("resolve/"))
                stored = resolve_library_file("uploads", rel)
                self.assertTrue(stored.is_file())
                self.assertEqual(stored.read_bytes()[:4], b"\x89PNG")
                self.assertEqual(Path(item["path"]).resolve(), stored.resolve())

    def test_source_card_pull_uses_the_upload_slot_path(self):
        root = Path(__file__).resolve().parents[2] / "frontend" / "src"
        source = (root / "SourceNode.tsx").read_text(encoding="utf-8")
        app = (root / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("attachToSlot(id, match)", source)
        self.assertNotIn("data.onAttach(match)", source)
        self.assertIn("bindSlotAttach(tryAttachSlot)", app)

    def test_playhead_frame_export_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            resolve, _project, timeline, _pool = _session()
            timeline.tc = "01:00:02:00"
            timeline.start = 86400
            timeline.fps = "24"
            timeline.current_item = FakeTimelineItem(
                name="Hero",
                uid="hero",
                record=86400,
                end=86600,
                track=1,
                pool=FakePoolItem({"File Path": "unused.mov"}),
            )
            with patch("app.resolve_pull.UPLOADS_DIR", Path(tmp) / "uploads"):
                result = pull_from_resolve("frame", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertEqual(timeline.exports[0][0], 48)
            self.assertEqual(result.items[0]["kind"], "image")
            self.assertEqual(result.items[0]["resolve"]["record_frame"], 86448)
            self.assertEqual(result.items[0]["resolve"]["clip_id"], "hero")
            self.assertTrue(Path(result.items[0]["path"]).is_file())

    def test_frame_falls_back_to_clip_then_color_thumbnail(self):
        with tempfile.TemporaryDirectory() as tmp:
            uploads = Path(tmp) / "uploads"
            resolve, _project, timeline, _pool = _session()
            timeline.tc = "01:00:00:00"
            timeline.start = 86400

            def fail_export(*_args, **_kwargs):
                return {"success": False, "error": "needs 21.1"}

            timeline.ExportFrame = fail_export  # type: ignore[method-assign]
            item = FakeTimelineItem(name="Hero", uid="hero", record=86400, track=1)
            timeline.current_item = item
            with patch("app.resolve_pull.UPLOADS_DIR", uploads):
                clip_frame = pull_from_resolve("frame", resolve=resolve)
            self.assertTrue(clip_frame.ok, clip_frame.message)
            self.assertEqual(clip_frame.fallback, "clip_frame")
            self.assertIn("21.1", clip_frame.note or "")
            self.assertEqual(item.exports[0][0], 0)

            def missing_export(*_args, **_kwargs):
                raise AttributeError("no ExportFrame")

            timeline.ExportFrame = missing_export  # type: ignore[method-assign]
            item.ExportFrame = missing_export  # type: ignore[method-assign]
            timeline.thumb = {
                "width": 2,
                "height": 2,
                "data": base64.b64encode(bytes([255, 0, 0]) * 4).decode("ascii"),
            }
            with patch("app.resolve_pull.UPLOADS_DIR", uploads):
                thumb = pull_from_resolve("frame", resolve=resolve)
            self.assertTrue(thumb.ok, thumb.message)
            self.assertEqual(thumb.fallback, "color_thumbnail")
            self.assertIn("Color page", thumb.note or "")

            timeline.thumb = None
            with patch("app.resolve_pull.UPLOADS_DIR", uploads):
                failed = pull_from_resolve("frame", resolve=resolve)
            self.assertFalse(failed.ok)
            self.assertEqual(failed.code, "no_frame")
            self.assertIn("21.1", failed.message)


class ResolveSendTests(unittest.TestCase):
    def test_legacy_send_stays_on_the_playhead(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "result.png"
            src.write_bytes(b"png")
            resolve, _project, timeline, pool = _session()
            timeline.tc = "01:00:00:00"
            timeline.fps = "24"
            result = send_file_to_resolve(
                src,
                model="Kling",
                cost="$0.10",
                source_frame=10,
                source_track=4,
                destination=None,
                resolve=resolve,
            )
            self.assertTrue(result.ok, result.message)
            self.assertTrue(result.placed_on_timeline)
            self.assertEqual(pool.imported, [str(src.resolve())])
            info = pool.appended[0][0]
            self.assertEqual(info["recordFrame"], 86400)
            self.assertEqual(info["trackIndex"], 2)
            self.assertNotIn("startFrame", info)
            self.assertEqual(timeline.markers[0][2], "AI Media Studio")
            self.assertIn("Kling", timeline.markers[0][3])
            self.assertEqual(timeline.markers[0][5], "")
            self.assertEqual(timeline.added, [])
            self.assertIn("AI Media Studio", result.bin_name or "")

    def test_pool_import_does_not_touch_the_timeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "result.png"
            src.write_bytes(b"png")
            resolve, _project, timeline, pool = _session()
            result = send_file_to_resolve(src, destination="pool", resolve=resolve)
            self.assertTrue(result.ok, result.message)
            self.assertFalse(result.placed_on_timeline)
            self.assertFalse(result.marker_added)
            self.assertEqual(pool.appended, [])
            self.assertEqual(timeline.markers, [])
            self.assertEqual(pool.root.subs[0].name, "AI Media Studio")
            self.assertIn("media pool only", result.message)

    def test_timeline_placement_track_above_and_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "shot.mp4"
            src.write_bytes(b"mp4")
            resolve, _project, timeline, pool = _session()
            timeline.tracks["video"] = 1
            result = send_file_to_resolve(
                src,
                destination="timeline",
                model="Kling",
                prompt="a red boat",
                cost="$0.20",
                source_frame=90000,
                source_track=2,
                source_clip_id="item-7",
                source_clip_name="door.mov",
                resolve=resolve,
            )
            self.assertTrue(result.ok, result.message)
            self.assertTrue(result.placed_on_timeline)
            self.assertTrue(result.marker_added)
            info = pool.appended[0][0]
            self.assertEqual(info["recordFrame"], 90000)
            self.assertEqual(info["trackIndex"], 3)
            self.assertEqual(info["mediaType"], 1)
            self.assertGreaterEqual(timeline.tracks["video"], 3)
            frame, color, name, note, duration, custom = timeline.markers[0]
            self.assertEqual(frame, 90000)
            self.assertEqual(color, "Blue")
            self.assertIn("Kling", name)
            self.assertIn("red boat", name)
            self.assertIn("a red boat", note)
            self.assertIn("door.mov", note)
            self.assertIn("item-7", note)
            self.assertEqual(duration, 1)
            self.assertEqual(custom, "aims:item-7")
            self.assertIn("source clip", result.message)

    def test_locked_track_steps_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "shot.mp4"
            src.write_bytes(b"mp4")
            resolve, _project, timeline, pool = _session()
            timeline.tracks["video"] = 2
            timeline.locked.add(("video", 3))
            result = send_file_to_resolve(
                src,
                destination="timeline",
                source_frame=1000,
                source_track=2,
                model="Flux",
                resolve=resolve,
            )
            self.assertTrue(result.ok, result.message)
            self.assertEqual(pool.appended[0][0]["trackIndex"], 4)

    def test_timeline_destination_requires_a_timeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "shot.mp4"
            src.write_bytes(b"mp4")
            resolve, project, _timeline, pool = _session()
            project.timeline = None
            result = send_file_to_resolve(src, destination="timeline", resolve=resolve)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "no_timeline")
            self.assertEqual(pool.imported, [])
            self.assertIn("timeline", result.message)


if __name__ == "__main__":
    unittest.main()
