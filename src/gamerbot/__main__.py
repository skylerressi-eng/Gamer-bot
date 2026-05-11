"""Entry point: `python -m gamerbot` or `gamerbot`."""
from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(prog="gamerbot")
    parser.add_argument(
        "--headless",
        metavar="PROFILE",
        help="Run a profile without the GUI (e.g. 'diablo_arpg').",
    )
    parser.add_argument(
        "--list-profiles",
        action="store_true",
        help="List bundled profiles and exit.",
    )
    parser.add_argument(
        "--overlay",
        action="store_true",
        help="Launch only the floating-circle overlay (no engine).",
    )
    parser.add_argument(
        "--templates",
        metavar="DIR",
        help="Templates folder to search when locating things on screen.",
    )
    args = parser.parse_args()

    if args.list_profiles:
        from gamerbot.core.profile import list_profiles
        for name in list_profiles():
            print(name)
        return 0

    if args.overlay:
        from pathlib import Path
        from gamerbot.gui.overlay import launch_overlay
        launch_overlay(Path(args.templates) if args.templates else None)
        return 0

    if args.headless:
        from gamerbot.core.engine import Engine
        from gamerbot.core.profile import load_profile
        engine = Engine(load_profile(args.headless))
        engine.run_blocking()
        return 0

    from gamerbot.gui.app import launch
    launch()
    return 0


if __name__ == "__main__":
    sys.exit(main())
