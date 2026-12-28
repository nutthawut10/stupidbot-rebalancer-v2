"""
StupidBot Studio v2.1.0 — Universal Windows 10/11 Dual-Format Packager

Builds BOTH production release artifacts outside Drive C (default:
D:\\stupidbot-render\\exe_build\\rebalancer_v2\\):
  1. Single-file executable (--onefile, --noupx):
       dist\\StupidBot_Rebalancer_v2.1.0.exe
  2. Portable folder ZIP (--onedir, --noupx, ZERO %TEMP% extraction, fastest launch
     and lowest Windows Defender false-positive rate):
       dist\\StupidBot_Rebalancer_v2.1.0_Portable_Win64.zip
     (includes README_WINDOWS.txt with bilingual quickstart & SmartScreen notes)

Usage:
  python build_exe.py                  # Build BOTH onefile .exe and Portable .zip
  python build_exe.py --mode onefile   # Build only onefile .exe
  python build_exe.py --mode portable  # Build only onedir + Portable .zip
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import List

from app import APP_VERSION

REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_BUILD_ROOT = Path(r"D:\stupidbot-render\exe_build\rebalancer_v2")
EXE_BASE_NAME = f"StupidBot_Rebalancer_v{APP_VERSION}"
PORTABLE_ZIP_NAME = f"{EXE_BASE_NAME}_Portable_Win64.zip"

HIDDEN_IMPORTS: List[str] = [
    # ASGI / FastAPI / Pydantic stack
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_core",
    "anyio",
    "anyio._backends._asyncio",
    # Networking / TLS / WebSocket
    "httpx",
    "httpcore",
    "h11",
    "websockets",
    "certifi",
    # Stdlib / encodings / SQLite / env
    "sqlite3",
    "encodings",
    "encodings.utf_8",
    "encodings.cp874",
    "encodings.cp1252",
    "encodings.idna",
    "dotenv",
    # Data & application modules
    "numpy",
    "pandas",
    "app",
    "app.main",
    "app.database",
    "app.models",
    "engine",
    "engine.rebalancer",
    "engine.backtester",
    "engine.notifier",
    "exchanges",
    "exchanges.adapters",
    "exchanges.market_feed",
    "data",
    "data.market_data",
]

EXCLUDE_MODULES: List[str] = [
    "torch",
    "torchvision",
    "torchaudio",
    "scipy",
    "matplotlib",
    "PIL",
    "tkinter",
    "_tkinter",
    "PyQt5",
    "PyQt6",
    "PySide6",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "cv2",
    "sklearn",
    "tensorflow",
    "keras",
    "onnxruntime",
    "pyarrow",
    "openpyxl",
    "lxml",
    "transformers",
    "diffusers",
    "playwright",
    "selenium",
    "sympy",
    "numba",
    "statsmodels",
    "seaborn",
    "plotly",
    "bokeh",
    "dask",
    "sqlalchemy",
    "win32com",
    "pythoncom",
    "pywintypes",
    "cryptography",
    "boto3",
    "botocore",
    "grpc",
    "google",
    "aiohttp",
    "flask",
    "django",
]

README_WINDOWS_TXT = f"""========================================================================
  StupidBot Studio v{APP_VERSION} — Smart Crypto Rebalancing Bot (Portable Win64)
  Open-Source MIT License | By Stupid Bot Channel (@nutthawut10)
========================================================================

[ภาษาไทย — วิธีใช้งานแบบพกพา (แนะนำ! เปิดไวและลดแจ้งเตือน SmartScreen)]
1. แตกไฟล์ ZIP ทั้งหมดลงในโฟลเดอร์ที่เขียนไฟล์ได้ (เช่น Desktop หรือ D:\\StupidBot)
   * ห้ามดับเบิลคลิก .exe จากข้างในไฟล์ ZIP โดยตรงโดยยังไม่แตกไฟล์ *
2. ดับเบิลคลิก {EXE_BASE_NAME}.exe
3. ระบบจะเปิดเว็บแดชบอร์ดที่ http://127.0.0.1:8000 อัตโนมัติ (รันเฉพาะในเครื่อง ไม่ขอเปิด Firewall)
4. เริ่มต้นด้วย Paper Trading 100% ปลอดภัย (Dry-Run Lock เปิดอยู่เสมอ)
5. ฐานข้อมูล data\\stupidbot.db และไฟล์คีย์ลับ .env จะถูกสร้างไว้ข้างไฟล์ .exe นี้โดยอัตโนมัติ

หาก Windows SmartScreen แจ้งเตือน "Windows protected your PC":
  เนื่องจากไฟล์ .exe นี้เป็นโปรเจกต์ Open-Source ฟรีที่ไม่ได้ซื้อใบรับรอง Code Signing เชิงพาณิชย์
  1) คลิก "More info" (ข้อมูลเพิ่มเติม)
  2) คลิก "Run anyway" (เรียกใช้ต่อไป)
  ตรวจสอบความถูกต้องของไฟล์ด้วย SHA-256 ได้จากไฟล์ SHA256SUMS.txt บน GitHub Releases
  หรือดูซอร์สโค้ดทั้งหมดได้ที่: https://github.com/nutthawut10/stupidbot-rebalancer-v2

------------------------------------------------------------------------

[English — Portable Win64 Quickstart]
1. Extract the entire ZIP archive to any writable folder (e.g. D:\\StupidBot).
   Do NOT launch the .exe directly from inside the ZIP preview window.
2. Double-click {EXE_BASE_NAME}.exe to start the local dashboard on http://127.0.0.1:8000.
   - Binds strictly to 127.0.0.1 (no Windows Firewall popup, no inbound network exposure).
   - Starts in 100% Safe Paper Trading Mode with Strict Dry-Run Lock enabled.
   - Saves SQLite state (data\\stupidbot.db) and secrets (.env) next to the .exe.
3. Optional CLI flags:
   {EXE_BASE_NAME}.exe --port 8080 --no-browser

Windows SmartScreen Transparency:
  Because this MIT open-source build is not signed with a commercial EV certificate,
  Windows SmartScreen may display a blue warning on first launch:
    Step 1: Click "More info"
    Step 2: Click "Run anyway"
  You can verify the exact SHA-256 hash against SHA256SUMS.txt on GitHub Releases,
  or audit/run directly from Python source using start.bat.

Links:
  GitHub : https://github.com/nutthawut10/stupidbot-rebalancer-v2
  YouTube: https://www.youtube.com/@nutthawut10
========================================================================
"""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _common_pyinstaller_args(
    work_dir: Path,
    dist_dir: Path,
    spec_dir: Path,
) -> List[str]:
    sep = ";" if os.name == "nt" else ":"
    manifest_file = REPO_ROOT / "app.manifest"
    version_file = REPO_ROOT / "version_info.txt"
    icon_file = REPO_ROOT / "brand" / "stupidbot-logo.ico"

    for required in (manifest_file, version_file, icon_file, REPO_ROOT / "launcher.py"):
        if not required.exists():
            raise FileNotFoundError(f"Required packaging file missing: {required}")

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--noupx",
        "--console",
        "--name",
        EXE_BASE_NAME,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--icon",
        str(icon_file),
        "--manifest",
        str(manifest_file),
        "--version-file",
        str(version_file),
        "--add-data",
        f"{REPO_ROOT / 'static'}{sep}static",
        "--add-data",
        f"{REPO_ROOT / 'brand'}{sep}brand",
        "--collect-data",
        "certifi",
        "--collect-submodules",
        "uvicorn",
        "--collect-submodules",
        "websockets",
    ]
    for mod in HIDDEN_IMPORTS:
        args.extend(["--hidden-import", mod])
    for mod in EXCLUDE_MODULES:
        args.extend(["--exclude-module", mod])
    args.append(str(REPO_ROOT / "launcher.py"))
    return args


def _run_pyinstaller(cmd: List[str], label: str) -> None:
    print(f"\n[build_exe] Running {label}...", flush=True)
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)


def build_onefile(build_root: Path) -> Path:
    dist_dir = build_root / "dist"
    work_dir = build_root / "work_onefile"
    spec_dir = build_root / "spec_onefile"
    for d in (dist_dir, work_dir, spec_dir):
        d.mkdir(parents=True, exist_ok=True)

    cmd = _common_pyinstaller_args(work_dir=work_dir, dist_dir=dist_dir, spec_dir=spec_dir)
    cmd.insert(3, "--onefile")
    _run_pyinstaller(cmd, label="PyInstaller --onefile (--noupx)")

    exe_path = dist_dir / f"{EXE_BASE_NAME}.exe"
    if not exe_path.exists():
        raise RuntimeError(f"Expected onefile executable not found: {exe_path}")
    return exe_path


def build_portable(build_root: Path) -> Path:
    dist_dir = build_root / "dist"
    stage_dist = build_root / "dist_onedir"
    work_dir = build_root / "work_onedir"
    spec_dir = build_root / "spec_onedir"
    for d in (dist_dir, stage_dist, work_dir, spec_dir):
        d.mkdir(parents=True, exist_ok=True)

    cmd = _common_pyinstaller_args(work_dir=work_dir, dist_dir=stage_dist, spec_dir=spec_dir)
    cmd.insert(3, "--onedir")
    _run_pyinstaller(cmd, label="PyInstaller --onedir (--noupx)")

    onedir_folder = stage_dist / EXE_BASE_NAME
    if not onedir_folder.exists():
        raise RuntimeError(f"Expected onedir output folder not found: {onedir_folder}")

    readme_path = onedir_folder / "README_WINDOWS.txt"
    readme_path.write_text(README_WINDOWS_TXT, encoding="utf-8")

    zip_path = dist_dir / PORTABLE_ZIP_NAME
    if zip_path.exists():
        zip_path.unlink()

    print(f"[build_exe] Packaging Portable ZIP -> {zip_path}", flush=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(onedir_folder.rglob("*")):
            if file_path.is_file():
                arcname = Path(EXE_BASE_NAME) / file_path.relative_to(onedir_folder)
                zf.write(file_path, arcname=arcname.as_posix())

    return zip_path


def write_checksums(dist_dir: Path, artifacts: List[Path]) -> Path:
    sums_path = dist_dir / "SHA256SUMS.txt"
    lines = [f"{sha256_file(p)}  {p.name}" for p in artifacts if p.exists()]
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sums_path


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=f"Build StupidBot Studio v{APP_VERSION} Windows .exe & Portable .zip",
    )
    parser.add_argument(
        "--mode",
        choices=("both", "onefile", "portable"),
        default="both",
        help="Build target: both (default), onefile (.exe), or portable (--onedir .zip)",
    )
    parser.add_argument(
        "--build-root",
        type=Path,
        default=DEFAULT_BUILD_ROOT,
        help=f"Output build directory (default: {DEFAULT_BUILD_ROOT}; never Drive C!)",
    )
    parser.add_argument(
        "--clean-work",
        action="store_true",
        help="Remove intermediate work/spec folders before building",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv)
    build_root: Path = args.build_root.resolve()

    if args.clean_work:
        for sub in ("work_onefile", "work_onedir", "spec_onefile", "spec_onedir", "dist_onedir"):
            target = build_root / sub
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)

    artifacts: List[Path] = []
    if args.mode in ("both", "onefile"):
        artifacts.append(build_onefile(build_root))
    if args.mode in ("both", "portable"):
        artifacts.append(build_portable(build_root))

    sums = write_checksums(build_root / "dist", artifacts)
    print("\n" + "=" * 70, flush=True)
    print(f"  StupidBot Studio v{APP_VERSION} Build Complete!", flush=True)
    for art in artifacts:
        size_mb = art.stat().st_size / (1024 * 1024)
        print(f"  - {art.name} ({size_mb:.2f} MB) -> {art}", flush=True)
    print(f"  - Checksums: {sums}", flush=True)
    print("=" * 70, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
