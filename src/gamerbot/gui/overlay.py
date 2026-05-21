"""Floating HUD overlay: a draggable corner circle that opens a 'where is X?'
search. When you ask for something, the overlay grabs a frame, matches it
against the named template, and draws a pulsing arrow + label at the hit.

Transparency:
  - Windows: uses -transparentcolor (a magic color goes fully see-through).
  - Linux/macOS: falls back to whole-window alpha. The circle still works,
    but the marker overlay will be a soft tinted rectangle rather than
    pure click-through.
"""
from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable, List, Optional, Tuple

from gamerbot.core.capture import ScreenCapture
from gamerbot.core.vision import TemplateBank


TRANSPARENT_COLOR = "magenta"  # arbitrary; matched against transparentcolor


def _supports_transparent_color() -> bool:
    return sys.platform.startswith("win")


# ----------------------------------------------------------------------
# Marker overlay - the arrow + label that flashes over the located thing.
# ----------------------------------------------------------------------
class MarkerOverlay:
    def __init__(self, parent: tk.Misc, x: int, y: int, label: str, ttl_ms: int = 4000):
        self.win = tk.Toplevel(parent)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-alpha", 0.92)
        except tk.TclError:
            pass

        size_w, size_h = 220, 110
        # Center the arrow tip at (x, y); the tip lives at canvas (110, 90).
        win_x = max(0, x - 110)
        win_y = max(0, y - 90)
        self.win.geometry(f"{size_w}x{size_h}+{win_x}+{win_y}")

        bg = TRANSPARENT_COLOR if _supports_transparent_color() else "#101418"
        self.canvas = tk.Canvas(self.win, width=size_w, height=size_h, bg=bg, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        if _supports_transparent_color():
            try:
                self.win.attributes("-transparentcolor", TRANSPARENT_COLOR)
            except tk.TclError:
                pass

        # Label box.
        self.canvas.create_rectangle(10, 10, 210, 50, fill="#ffd84a", outline="#5a4a00", width=2)
        self.canvas.create_text(110, 30, text=label, font=("Segoe UI", 11, "bold"), fill="#3a2c00")

        # Arrow pointing down-right from label box to tip.
        self._arrow = self.canvas.create_line(
            150, 50, 110, 90, arrow="last", width=4, fill="#ff5544", arrowshape=(14, 18, 6)
        )
        # Pulsing ring at the tip.
        self._ring = self.canvas.create_oval(95, 75, 125, 105, outline="#ff5544", width=3)

        self._frame = 0
        self._ttl = ttl_ms
        self._t0 = int(time.time() * 1000)
        self._tick()
        self.win.after(ttl_ms, self.close)
        self.canvas.bind("<Button-1>", lambda _e: self.close())

    def _tick(self) -> None:
        if not self.win.winfo_exists():
            return
        self._frame = (self._frame + 1) % 20
        scale = 1.0 + 0.25 * (self._frame % 10) / 10.0
        cx, cy, base = 110, 90, 15
        r = base * scale
        self.canvas.coords(self._ring, cx - r, cy - r, cx + r, cy + r)
        # Fade label over the last 25% of ttl.
        elapsed = int(time.time() * 1000) - self._t0
        if elapsed > self._ttl * 0.75:
            try:
                self.win.attributes("-alpha", max(0.1, 0.92 * (1 - (elapsed - self._ttl * 0.75) / (self._ttl * 0.25))))
            except tk.TclError:
                pass
        self.win.after(50, self._tick)

    def close(self) -> None:
        try:
            if self.win.winfo_exists():
                self.win.destroy()
        except tk.TclError:
            pass


# ----------------------------------------------------------------------
# Search popup - small box that asks "where is...?" and lists templates.
# ----------------------------------------------------------------------
class SearchPopup:
    def __init__(
        self,
        parent: tk.Misc,
        templates_root: Path,
        on_submit: Callable[[str], None],
        anchor: Tuple[int, int],
    ):
        self.win = tk.Toplevel(parent)
        self.win.title("Find on screen")
        self.win.attributes("-topmost", True)
        self.win.geometry(f"320x140+{anchor[0]}+{anchor[1]}")
        self.win.resizable(False, False)

        ttk.Label(self.win, text="Where is...").pack(anchor="w", padx=10, pady=(10, 2))

        self.var = tk.StringVar()
        choices = self._scan_templates(templates_root)
        self.combo = ttk.Combobox(self.win, textvariable=self.var, values=choices, width=36)
        self.combo.pack(padx=10, fill="x")
        if choices:
            self.combo.current(0)

        ttk.Label(
            self.win,
            text="(template name from your templates folder)",
            foreground="#666",
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=10, pady=(2, 6))

        btns = ttk.Frame(self.win)
        btns.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(btns, text="Find", command=lambda: self._go(on_submit)).pack(side="right")
        ttk.Button(btns, text="Cancel", command=self.win.destroy).pack(side="right", padx=(0, 6))

        self.win.bind("<Return>", lambda _e: self._go(on_submit))
        self.win.bind("<Escape>", lambda _e: self.win.destroy())
        self.combo.focus_set()

    def _scan_templates(self, root: Path) -> List[str]:
        if not root.exists():
            return []
        results = []
        for p in sorted(root.rglob("*.png")):
            results.append(str(p.relative_to(root)).replace("\\", "/"))
        return results

    def _go(self, on_submit: Callable[[str], None]) -> None:
        query = self.var.get().strip()
        if query:
            on_submit(query)
        self.win.destroy()


# ----------------------------------------------------------------------
# The floating circle.
# ----------------------------------------------------------------------
class CornerCircle:
    """A frameless, always-on-top circle. Drag to move, click to search."""

    SIZE = 56

    def __init__(self, templates_root: Optional[Path] = None):
        self.templates_root = Path(templates_root) if templates_root else Path.cwd() / "templates"
        self.root = tk.Tk()
        self.root.withdraw()  # hide the implicit root; we'll only use Toplevels

        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-alpha", 0.92)
        except tk.TclError:
            pass

        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        x = screen_w - self.SIZE - 24
        y = screen_h - self.SIZE - 80
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+{x}+{y}")

        bg = TRANSPARENT_COLOR if _supports_transparent_color() else "#101418"
        self.canvas = tk.Canvas(
            self.win, width=self.SIZE, height=self.SIZE, bg=bg, highlightthickness=0, cursor="hand2"
        )
        self.canvas.pack()
        if _supports_transparent_color():
            try:
                self.win.attributes("-transparentcolor", TRANSPARENT_COLOR)
            except tk.TclError:
                pass

        # The visible disc.
        pad = 4
        self.canvas.create_oval(
            pad, pad, self.SIZE - pad, self.SIZE - pad,
            fill="#2a72ff", outline="#0a3aa6", width=2,
        )
        self.canvas.create_text(self.SIZE // 2, self.SIZE // 2, text="?", fill="white",
                                font=("Segoe UI", 22, "bold"))

        # Bindings: left-drag to move, left-click (no drag) to open search.
        self._drag_start: Optional[Tuple[int, int]] = None
        self._dragged = False
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_right_click)

        try:
            self.capture = ScreenCapture()
        except Exception as exc:
            from tkinter import messagebox
            messagebox.showerror(
                "Overlay failed to start",
                "Could not access the screen for capture.\n\n"
                f"{exc}\n\n"
                "Install runtime deps with: pip install -e .",
            )
            self.root.destroy()
            raise
        self.templates = TemplateBank(self.templates_root)

    # --- drag / click ----------------------------------------------------
    def _on_press(self, event: tk.Event) -> None:
        self._drag_start = (event.x_root, event.y_root)
        self._dragged = False

    def _on_drag(self, event: tk.Event) -> None:
        if self._drag_start is None:
            return
        dx = event.x_root - self._drag_start[0]
        dy = event.y_root - self._drag_start[1]
        if abs(dx) + abs(dy) > 4:
            self._dragged = True
        new_x = self.win.winfo_x() + dx
        new_y = self.win.winfo_y() + dy
        self.win.geometry(f"+{new_x}+{new_y}")
        self._drag_start = (event.x_root, event.y_root)

    def _on_release(self, event: tk.Event) -> None:
        if not self._dragged:
            self._open_search()
        self._drag_start = None

    def _on_right_click(self, _event: tk.Event) -> None:
        # Right-click on the circle exits the overlay.
        self.close()

    # --- search ----------------------------------------------------------
    def _open_search(self) -> None:
        anchor = (max(0, self.win.winfo_x() - 260), max(0, self.win.winfo_y() - 160))
        SearchPopup(self.root, self.templates_root, self._locate, anchor)

    def _locate(self, query: str) -> None:
        # Hide ourselves briefly so we don't match our own circle in the frame.
        try:
            self.win.withdraw()
            self.win.update_idletasks()
            time.sleep(0.05)
            frame = self.capture.grab()
        finally:
            self.win.deiconify()

        # Allow query like "boss_bar.png", "boss_bar", or "diablo_arpg/boss_bar.png".
        candidates = [query]
        if not query.endswith(".png"):
            candidates.append(query + ".png")
        match = None
        for cand in candidates:
            match = self.templates.find(frame, cand, threshold=0.7, name=cand)
            if match:
                break

        region = self.capture.region
        if match is None:
            MarkerOverlay(
                self.root,
                region.left + region.width // 2,
                region.top + 80,
                f"Not found: {query}",
                ttl_ms=2500,
            )
            return

        screen_x = region.left + match.center[0]
        screen_y = region.top + match.center[1]
        MarkerOverlay(self.root, screen_x, screen_y, query, ttl_ms=4000)

    # --- lifecycle -------------------------------------------------------
    def run(self) -> None:
        self.root.mainloop()

    def close(self) -> None:
        try:
            self.capture.close()
        finally:
            self.root.destroy()


def launch_overlay(templates_root: Optional[Path] = None) -> None:
    CornerCircle(templates_root=templates_root).run()


if __name__ == "__main__":
    launch_overlay()
