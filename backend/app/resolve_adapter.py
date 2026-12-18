"""
Small DaVinci Resolve scripting adapter.

Live calls go through DaVinciResolveScript.scriptapp("Resolve"). Tests pass a
fake object into open_resolve() and never load the real module.

Resolve 21 calls this app actually uses (see resolve_pull.py and
resolve_export.py):

- ProjectManager.GetCurrentProject
- Project.GetCurrentTimeline / GetMediaPool
- Timeline.GetSelectedClips (20.1+, present in 21)
- Timeline.GetCurrentVideoItem / GetItemListInTrack (playhead fallback)
- Timeline.GetCurrentTimecode / GetStartFrame / GetSetting("timelineFrameRate")
- Timeline.ExportFrame (21.1+) and TimelineItem.ExportFrame (21.1+)
- Timeline.GetCurrentClipThumbnailImage (Color page thumbnail, last resort)
- Timeline.AddTrack / GetTrackCount / GetIsTrackLocked / AddMarker
- TimelineItem.GetMediaPoolItem / GetSourceStartFrame / GetSourceEndFrame
- TimelineItem.GetLeftOffset / GetRightOffset / GetStart / GetTrackTypeAndIndex
- TimelineItem.GetUniqueId / GetName
- MediaPoolItem.GetClipProperty (no-arg dict; keyed call still works on 21.0)
- MediaPool.AddSubFolder / SetCurrentFolder / ImportMedia / AppendToTimeline
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any


class ResolveFault(Exception):
    """A condition Darcy can act on. `code` is stable; `message` is the UI copy."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


NOT_RUNNING_MSG = (
    "DaVinci Resolve isn't running. Open Resolve Studio, load a project, then try again."
)
SCRIPTING_DISABLED_MSG = (
    "Resolve is open, but external scripting is off or the preference was not saved. "
    "In Resolve, open Preferences → System → General, set External scripting using to Local, "
    "and click Save. Restart Resolve if a pull still fails. "
    "The free version of Resolve can't do this. "
    "The Resolve panel can pull and send without this setting when you open it from "
    "Workspace → Workflow Integrations."
)
SCRIPTING_UNKNOWN_MSG = (
    "Couldn't connect to DaVinci Resolve. Open Resolve Studio with a project, "
    "and set Preferences → System → General → External scripting using to Local, then click Save. "
    "The free version of Resolve doesn't include scripting."
)
MODULE_MISSING_MSG = (
    "This copy of AI Media Studio can't load Resolve's scripting module "
    "(DaVinciResolveScript). Close every other AI Media Studio window and any extra "
    "python running run_server.py, so only one copy is running, then start it again. "
    "Two copies often use different Pythons, and the one the panel reaches is the one "
    "that can't see Resolve. "
    "The Resolve panel can still pull and send on its own from "
    "Workspace → Workflow Integrations. That path does not need this module or "
    "the External scripting preference."
)
NO_PROJECT_MSG = (
    "No project is open in Resolve. Open or create a project, then try again."
)
NO_TIMELINE_MSG = (
    "No timeline is open in Resolve. Open a timeline, then try again."
)
NOTHING_SELECTED_MSG = (
    "Nothing is selected on the timeline, and there's no clip under the playhead. "
    "Select a clip, or park the playhead on one, then try again."
)


def describe_disconnected(process_running: bool | None) -> ResolveFault:
    """scriptapp() returned None. Split 'not open' from 'scripting is off' when we can."""
    if process_running is False:
        return ResolveFault("not_running", NOT_RUNNING_MSG)
    if process_running is True:
        return ResolveFault("scripting_disabled", SCRIPTING_DISABLED_MSG)
    return ResolveFault("not_running", SCRIPTING_UNKNOWN_MSG)


def describe_import_error(exc: BaseException) -> ResolveFault:
    detail = str(exc).strip()
    message = MODULE_MISSING_MSG if not detail else f"{MODULE_MISSING_MSG} ({detail})"
    return ResolveFault("scripting_missing", message)


def _ensure_resolve_module_path() -> None:
    candidates: list[Path] = []
    env_api = os.environ.get("RESOLVE_SCRIPT_API") or os.environ.get(
        "RESOLVE_SCRIPT_API_PATH"
    )
    if env_api:
        candidates.append(Path(env_api) / "Modules")
    if sys.platform.startswith("win"):
        program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
        candidates.append(
            Path(program_data)
            / "Blackmagic Design"
            / "DaVinci Resolve"
            / "Support"
            / "Developer"
            / "Scripting"
            / "Modules"
        )
        for base in (
            r"C:\Program Files\Blackmagic Design\DaVinci Resolve",
            r"C:\Program Files\Blackmagic Design\DaVinci Resolve Studio",
        ):
            candidates.append(Path(base) / "Developer" / "Scripting" / "Modules")
        lib = os.environ.get("RESOLVE_SCRIPT_LIB")
        if not lib:
            for dll in (
                r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll",
                r"C:\Program Files\Blackmagic Design\DaVinci Resolve Studio\fusionscript.dll",
            ):
                if Path(dll).is_file():
                    os.environ.setdefault("RESOLVE_SCRIPT_LIB", dll)
                    break
    elif sys.platform == "darwin":
        candidates.append(
            Path(
                "/Library/Application Support/Blackmagic Design/DaVinci Resolve/"
                "Developer/Scripting/Modules"
            )
        )
    else:
        candidates.append(Path("/opt/resolve/Developer/Scripting/Modules"))

    for mod in candidates:
        if mod.is_dir():
            folder = str(mod.resolve())
            if folder not in sys.path:
                sys.path.insert(0, folder)


def resolve_process_running() -> bool | None:
    """True/False when the OS can answer, None when the check itself failed."""
    try:
        if sys.platform.startswith("win"):
            proc = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            text = f"{proc.stdout or ''}\n{proc.stderr or ''}"
            if "Resolve.exe" in text:
                return True
            if "No tasks" in text or proc.returncode == 0:
                return False
            return None
        names = ("Resolve", "resolve")
        if sys.platform == "darwin":
            names = ("Resolve", "DaVinci Resolve")
        for name in names:
            proc = subprocess.run(
                ["pgrep", "-x", name],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0 and (proc.stdout or "").strip():
                return True
        return False
    except (OSError, subprocess.TimeoutExpired):
        return None


def open_resolve(resolve: Any | None = None) -> Any:
    """Return the scripting app. Pass `resolve` in tests to skip the live connection."""
    if resolve is not None:
        return resolve
    _ensure_resolve_module_path()
    try:
        import DaVinciResolveScript as dvr  # type: ignore
    except ImportError as exc:
        raise describe_import_error(exc) from exc
    except Exception as exc:
        raise ResolveFault(
            "scripting_missing",
            "Resolve's scripting library failed to load "
            f"({exc}). Reinstall DaVinci Resolve Studio and set External scripting to Local.",
        ) from exc
    try:
        app = dvr.scriptapp("Resolve")
    except Exception as exc:
        raise ResolveFault(
            "not_running",
            "Couldn't talk to Resolve "
            f"({exc}). Open DaVinci Resolve Studio, load a project, "
            "and set External scripting to Local.",
        ) from exc
    if app is None:
        raise describe_disconnected(resolve_process_running())
    return app


def call_api(obj: Any, name: str, *args: Any, default: Any = None) -> Any:
    """Call a Resolve method. Missing methods and runtime errors become `default`."""
    if obj is None:
        return default
    fn = getattr(obj, name, None)
    if not callable(fn):
        return default
    try:
        return fn(*args)
    except TypeError:
        if args:
            try:
                return fn()
            except Exception:
                return default
        return default
    except Exception:
        return default


def require_project(resolve: Any) -> Any:
    manager = call_api(resolve, "GetProjectManager")
    project = call_api(manager, "GetCurrentProject") if manager is not None else None
    if project is None:
        raise ResolveFault("no_project", NO_PROJECT_MSG)
    return project


def require_timeline(project: Any) -> Any:
    timeline = call_api(project, "GetCurrentTimeline")
    if timeline is None:
        raise ResolveFault("no_timeline", NO_TIMELINE_MSG)
    return timeline


def require_media_pool(project: Any) -> tuple[Any, Any]:
    pool = call_api(project, "GetMediaPool")
    root = call_api(pool, "GetRootFolder") if pool is not None else None
    if pool is None or root is None:
        raise ResolveFault(
            "no_project",
            "Couldn't open the Media Pool. Open a project in Resolve and try again.",
        )
    return pool, root
