"""
StupidBot Studio V2 — Standalone & Source Launcher

Starts the embedded FastAPI + Uvicorn server on port 8000 (or the next free port
in 8001-8010), waits until /api/health responds 200 OK, and opens the Clean &
Bright Web Dashboard automatically in the user's default browser.

Supports both:
  - Standalone Windows executable (StupidBotStudioV2.exe built with PyInstaller)
  - Standard Python source execution (`python launcher.py`)
"""

from __future__ import annotations

import argparse
import multiprocessing
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from typing import Optional

import uvicorn

from app.database import BUNDLE_DIR, DEFAULT_DB_PATH, ENV_FILE_PATH, RUNTIME_DIR


def _configure_console_utf8() -> None:
    """Prevent UnicodeEncodeError on legacy Windows consoles (CP874/CP1252)."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _is_port_available(host: str, port: int) -> bool:
    """Return True if TCP (host, port) can be bound cleanly."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def pick_available_port(host: str, preferred_port: int = 8000, fallback_end: int = 8010) -> int:
    """Pick preferred_port if free; otherwise scan 8000..8010 (or preferred+1..preferred+10)."""
    if _is_port_available(host, preferred_port):
        return preferred_port

    scan_start = preferred_port + 1
    scan_end = max(fallback_end, preferred_port + 10)
    for candidate in range(scan_start, scan_end + 1):
        if _is_port_available(host, candidate):
            return candidate

    raise RuntimeError(
        f"No free port available on {host} in range {preferred_port}-{scan_end}."
    )


def _open_browser_when_ready(url: str, health_url: str, timeout_sec: float = 25.0) -> None:
    """Poll /api/health in a background thread and open browser as soon as server is live."""
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    time.sleep(0.2)
                    webbrowser.open(url)
                    return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.25)


def _print_banner(host: str, port: int, open_browser: bool) -> None:
    mode_label = (
        "Standalone Windows .exe"
        if getattr(sys, "frozen", False)
        else "Python Source Mode"
    )
    url = f"http://{host}:{port}"
    print("=" * 68, flush=True)
    print("  StupidBot Studio V2 — Starting...", flush=True)
    print("  Smart Crypto Rebalancing Bot | Open-Source MIT License", flush=True)
    print("  By Stupid Bot Channel (@nutthawut10)", flush=True)
    print("=" * 68, flush=True)
    print(f"  Mode       : {mode_label}", flush=True)
    print(f"  Dashboard  : {url}", flush=True)
    print(f"  Data File  : {DEFAULT_DB_PATH}", flush=True)
    print(f"  Env File   : {ENV_FILE_PATH}", flush=True)
    if getattr(sys, "frozen", False):
        print(f"  App Folder : {RUNTIME_DIR}", flush=True)
        print(f"  Assets Dir : {BUNDLE_DIR}", flush=True)
    if open_browser:
        print("  Browser    : Opening automatically once server is ready...", flush=True)
    else:
        print("  Browser    : Disabled (--no-browser)", flush=True)
    print("-" * 68, flush=True)
    print("  100% Safe Paper Trading Mode by default.", flush=True)
    print("  Press CTRL+C (or close this window) to stop the bot safely.", flush=True)
    print("=" * 68, flush=True)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="StupidBotStudioV2",
        description="StupidBot Studio V2 — Smart Crypto Rebalancing Bot Launcher",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Preferred TCP port (default: 8000; auto-fallback 8001-8010 if busy)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser on startup",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    _configure_console_utf8()
    args = parse_args(argv)

    port = pick_available_port(args.host, preferred_port=args.port, fallback_end=8010)
    if port != args.port:
        print(
            f"[Notice] Port {args.port} is busy — automatically switching to port {port}.",
            flush=True,
        )

    url = f"http://{args.host}:{port}"
    health_url = f"{url}/api/health"
    open_browser = not args.no_browser

    _print_banner(args.host, port, open_browser=open_browser)

    # Import app object directly so PyInstaller bundles and resolves everything cleanly
    from app.main import app as fastapi_app

    if open_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(url, health_url),
            daemon=True,
        ).start()

    use_colors = bool(sys.stdout and hasattr(sys.stdout, "isatty") and sys.stdout.isatty())
    try:
        uvicorn.run(
            fastapi_app,
            host=args.host,
            port=port,
            log_level="info",
            use_colors=use_colors,
        )
    except KeyboardInterrupt:
        print("\n[StupidBot Studio V2] Shutdown requested. SQLite state saved safely.", flush=True)
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
