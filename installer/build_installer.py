"""Bundle GamerBot into a single-file executable using PyInstaller.

Usage:
    python installer/build_installer.py

Output:
    installer/dist/GamerBot[.exe]
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PROFILES = SRC / "gamerbot" / "profiles"
BUILD = ROOT / "installer" / "build"
DIST = ROOT / "installer" / "dist"


def ensure_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])


def main() -> int:
    ensure_pyinstaller()

    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)

    sep = ";" if os.name == "nt" else ":"
    add_data = f"{PROFILES}{sep}gamerbot/profiles"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "GamerBot",
        "--onefile",
        "--windowed",
        "--clean",
        "--noconfirm",
        "--workpath", str(BUILD),
        "--distpath", str(DIST),
        "--specpath", str(BUILD),
        "--paths", str(SRC),
        "--add-data", add_data,
        "--collect-submodules", "gamerbot",
        str(SRC / "gamerbot" / "__main__.py"),
    ]
    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd)

    exe = DIST / ("GamerBot.exe" if os.name == "nt" else "GamerBot")
    if not exe.exists():
        print("Build did not produce expected binary:", exe)
        return 1

    # Stage a small "setup" folder next to it.
    setup_dir = DIST / "GamerBotSetup"
    if setup_dir.exists():
        shutil.rmtree(setup_dir)
    setup_dir.mkdir()
    shutil.copy2(exe, setup_dir / exe.name)
    shutil.copy2(ROOT / "README.md", setup_dir / "README.md")
    (setup_dir / "templates").mkdir(exist_ok=True)
    (setup_dir / "templates" / "PUT_YOUR_TEMPLATES_HERE.txt").write_text(
        "Drop captured HUD/enemy template PNGs under subfolders matching the "
        "templates_dir key of each profile (e.g. templates/diablo_arpg/).\n"
    )

    print(f"\nDone. Bundle: {setup_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
