"""
StupidBot Studio v2.1.0 — Standalone & Source Launcher

Starts the embedded FastAPI + Uvicorn server strictly on 127.0.0.1 (eliminates
Windows Defender Firewall popups), waits until /api/health responds 200 OK, and
opens the Swiss-Modern Web Dashboard automatically in the user's default browser.

Supports both:
  - Standalone Windows builds (Onefile .exe & Portable .zip via PyInstaller)
  - Standard Python source execution (`python launcher.py`)
"""

from __future__ import annotations

import argparse
import ctypes
import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from typing import Optional

from app import APP_VERSION
from app.database import BUNDLE_DIR, DEFAULT_DB_PATH, ENV_FILE_PATH, RUNTIME_DIR

# Strictly bind loopback only — never 0.0.0.0 — so Windows Firewall never prompts.
BIND_HOST = "127.0.0.1"


def _configure_ssl_certs() -> Optional[str]:
    """Ensure certifi CA bundle is registered on fresh Windows 10/11 machines."""
    try:
        import certifi

        ca_bundle = certifi.where()
        if ca_bundle and os.path.exists(ca_bundle):
            os.environ.setdefault("SSL_CERT_FILE", ca_bundle)
            os.environ.setdefault("REQUESTS_CA_BUNDLE", ca_bundle)
            return ca_bundle
    except Exception:
        pass
    return None


def _configure_console_utf8() -> None:
    """Guard stdout/stderr safely even when None (windowed/redirected) or legacy CP874/CP1252."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _set_windows_console_title(title: str) -> None:
    """Set a friendly Windows terminal title when running on Windows."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.kernel32.SetConsoleTitleW(title)  # type: ignore[attr-defined]
    except Exception:
        pass


def _is_port_available(host: str, port: int) -> bool:
    """Return True if TCP (host, port) has no active listener and can be bound exclusively."""
    # First check if a server is already actively accepting connections on (host, port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.2)
        if probe.connect_ex((host, port)) == 0:
            return False

    # Then verify we can bind cleanly (use SO_EXCLUSIVEADDRUSE on Windows; never SO_REUSEADDR)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def pick_available_port(
    host: str = BIND_HOST,
    preferred_port: int = 8000,
    fallback_end: int = 8010,
) -> int:
    """Pick preferred_port if free; otherwise scan preferred+1..max(fallback_end, preferred+10)."""
    bind_host = BIND_HOST if host != BIND_HOST else host
    if _is_port_available(bind_host, preferred_port):
        return preferred_port

    scan_start = preferred_port + 1
    scan_end = max(fallback_end, preferred_port + 10)
    for candidate in range(scan_start, scan_end + 1):
        if _is_port_available(bind_host, candidate):
            return candidate

    raise RuntimeError(
        f"No free port available on {bind_host} in range {preferred_port}-{scan_end}."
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
        "Standalone Windows Build"
        if getattr(sys, "frozen", False)
        else "Python Source Mode"
    )
    url = f"http://{host}:{port}"
    print("=" * 70, flush=True)
    print(f"  StupidBot Studio v{APP_VERSION} — Smart Crypto Rebalancing Bot", flush=True)
    print("  Open-Source MIT License | By Stupid Bot Channel (@nutthawut10)", flush=True)
    print("=" * 70, flush=True)
    print(f"  Mode       : {mode_label}", flush=True)
    print(f"  Dashboard  : {url} (Loopback 127.0.0.1 only)", flush=True)
    print(f"  Data File  : {DEFAULT_DB_PATH}", flush=True)
    print(f"  Env File   : {ENV_FILE_PATH}", flush=True)
    if getattr(sys, "frozen", False):
        print(f"  App Folder : {RUNTIME_DIR}", flush=True)
        print(f"  Assets Dir : {BUNDLE_DIR}", flush=True)
    if open_browser:
        print("  Browser    : Opening automatically once /api/health is ready...", flush=True)
    else:
        print("  Browser    : Disabled (--no-browser)", flush=True)
    print("-" * 70, flush=True)
    print("  100% Safe Paper Trading Mode by default (Dry-Run Lock ON).", flush=True)
    print("  Press CTRL+C (or close this window) to stop the bot safely.", flush=True)
    print("=" * 70, flush=True)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=f"StupidBot_Rebalancer_v{APP_VERSION}",
        description=f"StupidBot Studio v{APP_VERSION} — Smart Crypto Rebalancing Bot Launcher",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Preferred TCP port on 127.0.0.1 (default: 8000; auto-fallback 8001-8010 if busy)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser on startup",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    _configure_console_utf8()
    _configure_ssl_certs()
    _set_windows_console_title(
        f"StupidBot Studio v{APP_VERSION} — Smart Rebalancing Bot (@nutthawut10)"
    )

    args = parse_args(argv)
    if not (1024 <= args.port <= 65535):
        print(f"[Error] Invalid port {args.port}. Must be between 1024 and 65535.", flush=True)
        return 2

    host = BIND_HOST
    port = pick_available_port(host, preferred_port=args.port, fallback_end=8010)
    if port != args.port:
        print(
            f"[Notice] Port {args.port} is busy — automatically switching to port {port}.",
            flush=True,
        )

    url = f"http://{host}:{port}"
    health_url = f"{url}/api/health"
    open_browser = not args.no_browser

    _print_banner(host, port, open_browser=open_browser)

    # Import uvicorn & app object directly so PyInstaller bundles and resolves everything cleanly
    import uvicorn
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
            host=host,
            port=port,
            log_level="info",
            use_colors=use_colors,
        )
    except KeyboardInterrupt:
        print(
            f"\n[StupidBot Studio v{APP_VERSION}] Shutdown requested. SQLite state saved safely.",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
