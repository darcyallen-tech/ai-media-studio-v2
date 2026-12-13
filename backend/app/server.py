"""Production server entry: uvicorn + native pywebview window."""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

WINDOW_TITLE = "AI Media Studio V2"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
FALLBACK_PORT = 8001
HEALTH_TIMEOUT_SEC = 15.0
HEALTH_POLL_SEC = 0.25
WEBVIEW2_URL = "https://developer.microsoft.com/microsoft-edge/webview2/"

_PORT_BUSY_HINT = (
    "Close the other AI Media Studio V2 window (or whatever is using that port), then try again."
)
AIMS_APP_NAME = "AI Media Studio V2"
SECOND_COPY_MSG = (
    "AI Media Studio is already running on port {port}. "
    "Starting a second copy is what makes the Resolve panel talk to the wrong Python, "
    "the one that can't load DaVinciResolveScript. "
    "Close the other AI Media Studio window, or stop the other python that is running "
    "run_server.py, then start this one again."
)


def is_aims_health(body: object) -> bool:
    return (
        isinstance(body, dict)
        and body.get("ok") is True
        and body.get("app") == AIMS_APP_NAME
    )


def decide_listen_port(preferred: int, *, port_open, health) -> tuple[int | None, str | None]:
    """Pick a port, or refuse when another AI Media Studio is already up.

    `port_open(port)` is true when something is already listening.
    `health(port)` returns the parsed /health JSON, or None.
    A second studio is refused. A foreign program on 8000 still falls through to 8001.
    """
    if not port_open(preferred):
        return preferred, None
    if is_aims_health(health(preferred)):
        return None, SECOND_COPY_MSG.format(port=preferred)
    if preferred == DEFAULT_PORT and not port_open(FALLBACK_PORT):
        return (
            FALLBACK_PORT,
            f"Port {preferred} is in use by another program, not AI Media Studio. "
            f"Starting on port {FALLBACK_PORT} instead.",
        )
    if preferred == DEFAULT_PORT and is_aims_health(health(FALLBACK_PORT)):
        return None, SECOND_COPY_MSG.format(port=FALLBACK_PORT)
    if preferred == DEFAULT_PORT:
        return None, (
            f"Ports {preferred} and {FALLBACK_PORT} are already in use. {_PORT_BUSY_HINT}"
        )
    return None, f"Port {preferred} is already in use. {_PORT_BUSY_HINT}"


def _read_health(host: str, port: int) -> dict | None:
    url = f"http://{host}:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=0.6) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None


def _ensure_backend_on_path() -> None:
    backend = Path(__file__).resolve().parent.parent
    text = str(backend)
    if text not in sys.path:
        sys.path.insert(0, text)


def _port_in_use(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.3)
    try:
        sock.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def _pick_port(host: str, preferred: int) -> int | None:
    chosen, warning = decide_listen_port(
        preferred,
        port_open=lambda port: _port_in_use(host, port),
        health=lambda port: _read_health(host, port),
    )
    if warning:
        print(warning, flush=True)
        if chosen is not None and chosen != preferred:
            print(f"Trying port {chosen} instead.", flush=True)
    return chosen


def _wait_health(url: str, timeout: float = HEALTH_TIMEOUT_SEC) -> bool:
    health = url.rstrip("/") + "/health"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health, timeout=0.6) as resp:
                if getattr(resp, "status", 200) < 500:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(HEALTH_POLL_SEC)
    return False


def _shutdown_server(server, thread: threading.Thread) -> None:
    try:
        server.should_exit = True
        server.force_exit = True
    except Exception:
        pass
    thread.join(timeout=8)


def _open_native_window(url: str) -> bool:
    """Show the SPA in a desktop window. False if pywebview / WebView2 cannot start."""
    try:
        import webview
    except Exception as exc:
        print(f"pywebview import failed: {exc}", file=sys.stderr, flush=True)
        return False
    try:
        webview.create_window(
            WINDOW_TITLE,
            url,
            width=1400,
            height=900,
            resizable=True,
        )
        kwargs = {}
        if sys.platform.startswith("win"):
            kwargs["gui"] = "edgechromium"
        webview.start(**kwargs)
        return True
    except Exception as exc:
        print(f"Native window failed: {exc}", file=sys.stderr, flush=True)
        print(
            "Microsoft Edge WebView2 Runtime is required for the desktop window.\n"
            f"Install it from {WEBVIEW2_URL}",
            file=sys.stderr,
            flush=True,
        )
        return False


def _browser_fallback(url: str) -> None:
    print(f"Opening default browser at {url}", flush=True)
    print(
        "Desktop window unavailable. Install Microsoft Edge WebView2 Runtime:\n"
        f"  {WEBVIEW2_URL}",
        flush=True,
    )
    try:
        webbrowser.open(url)
    except Exception as exc:
        print(f"Could not open browser: {exc}", file=sys.stderr, flush=True)


def main(*, open_browser: bool = True, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    _ensure_backend_on_path()
    os.environ["AMS_DEV"] = "0"
    import uvicorn
    from app.main import app

    chosen = _pick_port(host, port)
    if chosen is None:
        sys.exit(1)
    port = chosen
    url = f"http://{host}:{port}/"

    config = uvicorn.Config(app, host=host, port=port, reload=False, log_level="info")
    server = uvicorn.Server(config)
    # uvicorn tries to install signal handlers; that only works on the main thread.
    server.install_signal_handlers = lambda: None

    thread = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    thread.start()

    if not _wait_health(url):
        print(
            f"Server did not become ready at {url}health within {int(HEALTH_TIMEOUT_SEC)}s.",
            file=sys.stderr,
            flush=True,
        )
        _shutdown_server(server, thread)
        sys.exit(1)

    print(f"{WINDOW_TITLE} is running at {url}", flush=True)

    try:
        if open_browser:
            if not _open_native_window(url):
                _browser_fallback(url)
                thread.join()
        else:
            thread.join()
    except KeyboardInterrupt:
        print("\nShutting down.", flush=True)
    finally:
        _shutdown_server(server, thread)


if __name__ == "__main__":
    main(open_browser="--no-browser" not in sys.argv)
