# GamerBot

A screen-capture + computer-vision + input-simulation framework that automates
combat loops in single-player action games. Ships with starter profiles for
Diablo-style ARPGs, Assassin's-Creed-style action games, and a generic profile
you can adapt.

It does **not** read game memory, inject DLLs, hook the rendering pipeline, or
tamper with anti-cheat. It only looks at your screen and presses keys the same
way you do.

## Read this before you use it

- **Most game EULAs prohibit automation, even in single-player.** Diablo IV
  (Battle.net) and Ubisoft titles (Ubisoft Connect) both ban third-party
  automation tools in their terms of service. Running this against an online
  account can get that account suspended or banned.
- The safest place to use this is on **truly offline, single-player games**
  where no anti-cheat is present and no account is on the line.
- This is a framework, not a magic bot. You will tune templates, hotkeys, and
  detection thresholds for each game. The included profiles are starting
  points.
- The panic key is **F12**. Press it any time to stop the bot. Moving your
  mouse to the top-left corner of the screen also triggers PyAutoGUI's
  fail-safe.

## Install

### Windows (recommended)

Double-click `installer/install.bat`, or from PowerShell:

```powershell
.\installer\install.ps1
```

This creates a virtual environment, installs dependencies, and adds a
`GamerBot` shortcut to your desktop.

### Linux / macOS

```bash
./installer/install.sh
```

### From source

```bash
python -m venv .venv
. .venv/bin/activate    # or: .venv\Scripts\activate on Windows
pip install -e .
gamerbot                # launches the GUI
```

### Build a standalone .exe installer

```bash
python installer/build_installer.py
```

Produces `installer/dist/GamerBotSetup.exe` (Windows) using PyInstaller.

## How it works

1. **Capture** — `mss` grabs the game window or a screen region at 30 FPS.
2. **Vision** — OpenCV does template matching for boss/enemy markers, health
   bars, and ability cooldown icons. Color-band detection reads HP/MP/stamina
   bars.
3. **Decide** — The active profile's state machine picks the next action
   (engage, dodge, drink potion, use cooldown, retreat).
4. **Act** — `pynput` synthesizes the keyboard/mouse input.

All four steps are pluggable. See `src/gamerbot/profiles/diablo_arpg.yaml` for
a worked example.

## Building a profile for a new game

1. Launch `gamerbot` and open the **Capture** tab.
2. Stand in the game, frame the boss/HUD, and click **Snip template**. Save
   the cropped image into `templates/<your_game>/`.
3. Create `src/gamerbot/profiles/your_game.yaml`, copy the structure from
   `generic.yaml`, and point the rules at your new templates.
4. Pick your profile in the launcher, set your potion/cooldown keys, and hit
   **Start**.

## Project layout

```
src/gamerbot/
  core/           # capture, vision, input, engine
  profiles/       # YAML game profiles
  gui/            # tkinter launcher
installer/        # PyInstaller spec + bootstrap scripts
templates/        # user-supplied screenshot templates (gitignored)
```

## License

For personal, educational use. You are responsible for complying with the
terms of service of any game you point this at.
