"""Input synthesis with a hard panic-stop.

We use pynput for low-level events and watch for F12 globally as a kill switch.
PyAutoGUI's corner fail-safe is also enabled by default.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

try:
    from pynput import keyboard as _kb
    from pynput import mouse as _ms
    from pynput.keyboard import Controller as KeyboardController
    from pynput.keyboard import Key
    from pynput.mouse import Button, Controller as MouseController
except ImportError:  # pragma: no cover
    _kb = None
    _ms = None

try:
    import pyautogui as _pyautogui
    # Mouse-to-top-left corner aborts. README promises this; enable it.
    _pyautogui.FAILSAFE = True
    _pyautogui.PAUSE = 0.0
except Exception:  # pragma: no cover - optional safety dep
    _pyautogui = None


_PANIC_EVENT = threading.Event()
_PANIC_LISTENER: Optional["_kb.Listener"] = None


def _on_press(key) -> None:
    try:
        if key == Key.f12:
            _PANIC_EVENT.set()
    except AttributeError:
        pass


def start_panic_listener() -> None:
    """Install the global F12 panic listener (idempotent)."""
    global _PANIC_LISTENER
    if _kb is None or _PANIC_LISTENER is not None:
        return
    _PANIC_LISTENER = _kb.Listener(on_press=_on_press)
    _PANIC_LISTENER.daemon = True
    _PANIC_LISTENER.start()


def panic_triggered() -> bool:
    return _PANIC_EVENT.is_set()


def reset_panic() -> None:
    _PANIC_EVENT.clear()


_SPECIAL_KEYS = {
    "space": Key.space if _kb else None,
    "enter": Key.enter if _kb else None,
    "esc": Key.esc if _kb else None,
    "shift": Key.shift if _kb else None,
    "ctrl": Key.ctrl if _kb else None,
    "alt": Key.alt if _kb else None,
    "tab": Key.tab if _kb else None,
}


class Input:
    """Thin wrapper around pynput so profiles can say press('q')."""

    def __init__(self) -> None:
        if _kb is None or _ms is None:
            raise RuntimeError("pynput is not installed. Run: pip install pynput")
        self._kb = KeyboardController()
        self._ms = MouseController()

    # --- keyboard -----------------------------------------------------
    def _resolve(self, key: str):
        key = key.lower()
        if key in _SPECIAL_KEYS:
            return _SPECIAL_KEYS[key]
        if key.startswith("f") and key[1:].isdigit():
            return getattr(Key, key, key)
        return key

    def press(self, key: str, hold: float = 0.03) -> None:
        if panic_triggered():
            return
        k = self._resolve(key)
        self._kb.press(k)
        time.sleep(max(hold, 0.0))
        self._kb.release(k)

    def hold(self, key: str, duration: float) -> None:
        if panic_triggered():
            return
        k = self._resolve(key)
        self._kb.press(k)
        end = time.time() + duration
        while time.time() < end:
            if panic_triggered():
                break
            time.sleep(0.01)
        self._kb.release(k)

    # --- mouse --------------------------------------------------------
    def _failsafe_check(self) -> bool:
        """Honor PyAutoGUI's top-left-corner fail-safe even though we use pynput."""
        if _pyautogui is None:
            return False
        try:
            x, y = self._ms.position
        except Exception:
            return False
        if x <= 0 and y <= 0:
            _PANIC_EVENT.set()
            return True
        return False

    def move(self, x: int, y: int) -> None:
        if panic_triggered() or self._failsafe_check():
            return
        self._ms.position = (x, y)

    def click(self, button: str = "left", count: int = 1) -> None:
        if panic_triggered() or self._failsafe_check():
            return
        btn = Button.left if button == "left" else Button.right if button == "right" else Button.middle
        self._ms.click(btn, count)
