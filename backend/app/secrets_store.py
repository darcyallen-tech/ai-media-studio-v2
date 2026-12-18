"""
Local API key storage for distribution builds.

Keys are stored under the OS user app-data directory — never next to the
project folder that might be shared or committed. Full key values are never
logged by this module.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


APP_DIR_NAME = "AI Media Studio V2"
SECRETS_FILENAME = "secrets.json"

# JSON keys (internal)
_FAL = "fal_key"
_XAI = "xai_api_key"


def app_data_dir() -> Path:
    """Per-user app data directory (not the project checkout)."""
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    # Linux / other
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "ai-media-studio"
    return Path.home() / ".config" / "ai-media-studio"


def secrets_path() -> Path:
    return app_data_dir() / SECRETS_FILENAME


_MIGRATED = False
_FAL_NAMES = ("fal_key", "FAL_KEY", "fal", "FAL_API_KEY")
_XAI_NAMES = ("xai_api_key", "XAI_API_KEY", "XAI_KEY")
_ENV_KEY_NAMES = {"FAL_KEY", "FAL_API_KEY", "XAI_API_KEY", "XAI_KEY"}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _legacy_secret_files() -> list[Path]:
    """Older places a key may have been saved. The stable file is not included."""
    found: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    roaming = os.environ.get("APPDATA")
    if local:
        found.append(Path(local) / "AI Media Studio" / SECRETS_FILENAME)
        found.append(Path(local) / "ai-media-studio" / SECRETS_FILENAME)
    if roaming:
        found.append(Path(roaming) / APP_DIR_NAME / SECRETS_FILENAME)
    root = _project_root()
    found.append(root / SECRETS_FILENAME)
    found.append(root / "data" / SECRETS_FILENAME)
    found.append(Path.cwd() / SECRETS_FILENAME)
    stable = secrets_path()
    unique: list[Path] = []
    seen: set[str] = set()
    for path in found:
        try:
            key = str(path.resolve())
        except OSError:
            key = str(path)
        if key == str(stable) or key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def _env_files() -> list[Path]:
    root = _project_root()
    paths = [root / ".env", Path.cwd() / ".env"]
    unique: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        try:
            key = str(path.resolve())
        except OSError:
            key = str(path)
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def _pick(data: dict[str, Any], names: tuple[str, ...]) -> str:
    for name in names:
        value = data.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _env_file_values(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return {}
    found: dict[str, str] = {}
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        name, _, value = raw.partition("=")
        name = name.strip()
        if name not in _ENV_KEY_NAMES or name in found:
            continue
        cleaned = value.strip().strip('"').strip("'")
        if cleaned:
            found[name] = cleaned
    return found


def migrate_secrets() -> bool:
    """Copy a missing key into the one stable secrets file. Never prints the key."""
    global _MIGRATED
    if _MIGRATED:
        return False
    _MIGRATED = True
    current = _read_raw()
    fal = str(current.get(_FAL) or "").strip()
    xai = str(current.get(_XAI) or "").strip()
    if fal and xai:
        return False
    changed = False
    for path in _legacy_secret_files():
        if not path.is_file():
            continue
        data = _read_json_file(path)
        if not fal:
            found = _pick(data, _FAL_NAMES)
            if found:
                fal = found
                changed = True
        if not xai:
            found = _pick(data, _XAI_NAMES)
            if found:
                xai = found
                changed = True
    for path in _env_files():
        if not path.is_file():
            continue
        values = _env_file_values(path)
        if not fal:
            found = values.get("FAL_KEY") or values.get("FAL_API_KEY") or ""
            if found:
                fal = found
                changed = True
        if not xai:
            found = values.get("XAI_API_KEY") or values.get("XAI_KEY") or ""
            if found:
                xai = found
                changed = True
    if not changed:
        return False
    _write_raw({_FAL: fal, _XAI: xai})
    return True


def _read_raw() -> dict[str, Any]:
    path = secrets_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_raw(data: dict[str, Any]) -> None:
    folder = app_data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = secrets_path()
    # Restrictive permissions on Unix
    text = json.dumps(data, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")
    try:
        if not sys.platform.startswith("win"):
            os.chmod(path, 0o600)
    except OSError:
        pass


def load_secrets() -> dict[str, str]:
    """Return stored keys (may be empty strings)."""
    migrate_secrets()
    raw = _read_raw()
    return {
        "fal_key": str(raw.get(_FAL) or "").strip(),
        "xai_api_key": str(raw.get(_XAI) or "").strip(),
    }


def save_secrets(
    *,
    fal_key: str | None = None,
    xai_api_key: str | None = None,
    clear_fal: bool = False,
    clear_xai: bool = False,
) -> dict[str, str]:
    """
    Update stored keys.

    Pass a non-empty string to set; leave as None to keep existing.
    clear_* removes the stored value.
    """
    current = load_secrets()
    if clear_fal:
        current["fal_key"] = ""
    elif fal_key is not None and fal_key.strip():
        current["fal_key"] = fal_key.strip()

    if clear_xai:
        current["xai_api_key"] = ""
    elif xai_api_key is not None and xai_api_key.strip():
        current["xai_api_key"] = xai_api_key.strip()

    _write_raw(
        {
            _FAL: current["fal_key"],
            _XAI: current["xai_api_key"],
        }
    )
    return current


def mask_key(key: str | None, *, visible_tail: int = 4) -> str:
    """Safe display string — never the full key."""
    k = (key or "").strip()
    if not k:
        return "(not set)"
    if len(k) <= visible_tail:
        return "••••"
    return f"••••{k[-visible_tail:]}"


def has_fal_key() -> bool:
    """True if a FAL key is available (local store or environment)."""
    return bool(effective_fal_key())


def has_xai_key() -> bool:
    return bool(effective_xai_key())


def effective_fal_key() -> str:
    """Local secrets win over environment / .env."""
    stored = load_secrets().get("fal_key") or ""
    if stored.strip():
        return stored.strip()
    return (os.environ.get("FAL_KEY") or os.environ.get("FAL_API_KEY") or "").strip()


def effective_xai_key() -> str:
    stored = load_secrets().get("xai_api_key") or ""
    if stored.strip():
        return stored.strip()
    return (os.environ.get("XAI_API_KEY") or os.environ.get("XAI_KEY") or "").strip()


def apply_secrets_to_env() -> None:
    """Push effective keys into process env so fal and xAI clients work."""
    fal = effective_fal_key()
    xai = effective_xai_key()
    if fal:
        os.environ["FAL_KEY"] = fal
    if xai:
        os.environ["XAI_API_KEY"] = xai
    # Invalidate cached xAI client so new keys take effect
    try:
        from app.xai_client import get_client

        get_client.cache_clear()
    except Exception:
        pass
