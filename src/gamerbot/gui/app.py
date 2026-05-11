"""Tkinter launcher. Pick a profile, hit Start, watch the status log."""
from __future__ import annotations

import logging
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from gamerbot.core.engine import Engine
from gamerbot.core.profile import list_profiles, load_profile

log = logging.getLogger("gamerbot.gui")


WARNING_TEXT = (
    "Read me first:\n"
    "  - Most game EULAs prohibit automation, including in single-player.\n"
    "  - Use only on offline, single-player games. Account bans are real.\n"
    "  - Panic key: F12. Mouse to top-left corner also stops everything.\n"
)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("GamerBot")
        root.geometry("640x520")
        root.minsize(560, 460)

        self._engine: Optional[Engine] = None
        self._msg_q: "queue.Queue[str]" = queue.Queue()

        self._build_ui()
        self._poll_status()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 6}

        banner = tk.Label(
            self.root,
            text=WARNING_TEXT,
            justify="left",
            anchor="w",
            bg="#fff4d6",
            fg="#5a4a00",
            relief="groove",
        )
        banner.pack(fill="x", **pad)

        frm = ttk.Frame(self.root)
        frm.pack(fill="x", **pad)

        ttk.Label(frm, text="Profile:").grid(row=0, column=0, sticky="w")
        self.profile_var = tk.StringVar()
        profiles = list_profiles() or ["generic"]
        self.profile_combo = ttk.Combobox(
            frm, textvariable=self.profile_var, values=profiles, state="readonly", width=30
        )
        self.profile_combo.current(0)
        self.profile_combo.grid(row=0, column=1, sticky="we", padx=(8, 0))

        ttk.Button(frm, text="Load file...", command=self._load_custom).grid(
            row=0, column=2, padx=(8, 0)
        )
        frm.columnconfigure(1, weight=1)

        ttk.Label(frm, text="Templates dir:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.templates_var = tk.StringVar(value=str(Path.cwd() / "templates"))
        ttk.Entry(frm, textvariable=self.templates_var).grid(
            row=1, column=1, sticky="we", padx=(8, 0), pady=(8, 0)
        )
        ttk.Button(frm, text="Browse", command=self._browse_templates).grid(
            row=1, column=2, padx=(8, 0), pady=(8, 0)
        )

        btns = ttk.Frame(self.root)
        btns.pack(fill="x", **pad)
        self.start_btn = ttk.Button(btns, text="Start  (F12 to stop)", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(btns, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Open overlay", command=self._open_overlay).pack(side="left", padx=(8, 0))

        self.state_var = tk.StringVar(value="Idle")
        ttk.Label(btns, textvariable=self.state_var, foreground="#555").pack(side="right")

        ttk.Label(self.root, text="Status log:").pack(anchor="w", padx=10)
        self.log_box = tk.Text(self.root, height=15, wrap="word", state="disabled", bg="#101418", fg="#d6e2ee")
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Sane teardown on window close.
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    def _append_log(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _status(self, msg: str) -> None:
        self._msg_q.put(msg)

    def _poll_status(self) -> None:
        try:
            while True:
                self._append_log(self._msg_q.get_nowait())
        except queue.Empty:
            pass
        if self._engine and not self._engine.running and self.stop_btn["state"] == "normal":
            # Engine stopped on its own (panic key, etc.)
            self._on_engine_stopped()
        self.root.after(150, self._poll_status)

    # ------------------------------------------------------------------
    def _load_custom(self) -> None:
        path = filedialog.askopenfilename(
            title="Select profile YAML",
            filetypes=[("YAML profile", "*.yaml *.yml"), ("All files", "*.*")],
        )
        if path:
            self.profile_combo.set(path)

    def _browse_templates(self) -> None:
        path = filedialog.askdirectory(title="Templates folder")
        if path:
            self.templates_var.set(path)

    # ------------------------------------------------------------------
    def start(self) -> None:
        try:
            profile = load_profile(self.profile_var.get())
        except Exception as exc:
            messagebox.showerror("Profile error", str(exc))
            return

        templates_root = Path(self.templates_var.get()) if self.templates_var.get() else None
        try:
            self._engine = Engine(profile, templates_root=templates_root, status_cb=self._status)
            self._engine.start()
        except Exception as exc:
            messagebox.showerror("Could not start", str(exc))
            self._engine = None
            return

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.state_var.set("Running")

    def stop(self) -> None:
        if self._engine:
            threading.Thread(target=self._engine.stop, daemon=True).start()
        self._on_engine_stopped()

    def _on_engine_stopped(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.state_var.set("Idle")

    def _open_overlay(self) -> None:
        # Spawn the overlay in its own process so its mainloop doesn't fight ours.
        import subprocess
        import sys as _sys
        cmd = [_sys.executable, "-m", "gamerbot", "--overlay"]
        tdir = self.templates_var.get().strip()
        if tdir:
            cmd += ["--templates", tdir]
        try:
            subprocess.Popen(cmd, close_fds=True)
            self._status("Overlay launched - drag the blue circle, click to search")
        except Exception as exc:
            messagebox.showerror("Overlay failed", str(exc))

    def _on_close(self) -> None:
        try:
            if self._engine:
                self._engine.stop()
        finally:
            self.root.destroy()


def launch() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    launch()
