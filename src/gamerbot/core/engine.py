"""The main bot loop. Reads frame -> evaluates rules -> dispatches actions."""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from gamerbot.core.capture import Region, ScreenCapture
from gamerbot.core.input import Input, panic_triggered, reset_panic, start_panic_listener
from gamerbot.core.profile import Profile, Rule
from gamerbot.core.vision import COLOR_BANDS, Match, TemplateBank, read_bar_fraction

log = logging.getLogger("gamerbot.engine")


class Engine:
    """Runs a profile's perception/action loop on a background thread."""

    def __init__(
        self,
        profile: Profile,
        templates_root: Optional[Path] = None,
        status_cb: Optional[Callable[[str], None]] = None,
    ):
        self.profile = profile
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._status_cb = status_cb or (lambda msg: log.info(msg))

        cap_region: Optional[Region] = None
        if profile.capture:
            cap_region = Region(**profile.capture)
        self.capture = ScreenCapture(region=cap_region)

        root = Path(templates_root or profile.templates_dir)
        if not root.is_absolute():
            root = Path.cwd() / root
        self.templates = TemplateBank(root)

        self.input = Input()
        self._cooldowns: Dict[str, float] = {}
        self._last_match: Dict[str, Optional[Match]] = {}

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        reset_panic()
        start_panic_listener()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="gamerbot-engine")
        self._thread.start()
        self._status_cb(f"Engine started: profile={self.profile.name}")

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        self._status_cb("Engine stopped")

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def run_blocking(self) -> None:
        """Synchronous variant: runs until panic or KeyboardInterrupt."""
        self.start()
        try:
            while self.running and not panic_triggered():
                time.sleep(0.1)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    # ------------------------------------------------------------------
    # main loop
    # ------------------------------------------------------------------
    def _loop(self) -> None:
        period = 1.0 / max(self.profile.tick_hz, 1.0)
        while not self._stop.is_set():
            if panic_triggered():
                self._status_cb("Panic key pressed - stopping")
                break
            tick_start = time.time()
            try:
                frame = self.capture.grab()
                ctx = self._perceive(frame)
                self._act(ctx)
            except Exception as exc:  # keep the loop alive on transient errors
                log.exception("tick failed: %s", exc)
            elapsed = time.time() - tick_start
            time.sleep(max(0.0, period - elapsed))

    # ------------------------------------------------------------------
    # perception
    # ------------------------------------------------------------------
    def _perceive(self, frame) -> Dict[str, Any]:
        ctx: Dict[str, Any] = {"frame": frame}

        # HUD bars -> fractions in [0, 1]
        bars: Dict[str, float] = {}
        for bar_name, cfg in self.profile.bars.items():
            color = cfg.get("color", "red")
            band = COLOR_BANDS.get(color, COLOR_BANDS["red"])
            region = (cfg["x"], cfg["y"], cfg["w"], cfg["h"])
            bars[bar_name] = read_bar_fraction(
                frame,
                region,
                band[0],
                band[1],
                orientation=cfg.get("orientation", "horizontal"),
            )
        ctx["bars"] = bars

        # Template matches
        matches: Dict[str, Optional[Match]] = {}
        for tpl_name, cfg in self.profile.templates.items():
            path = cfg["path"]
            threshold = float(cfg.get("threshold", 0.8))
            matches[tpl_name] = self.templates.find(frame, path, threshold, name=tpl_name)
        ctx["matches"] = matches
        self._last_match = matches
        return ctx

    # ------------------------------------------------------------------
    # rule evaluation + action dispatch
    # ------------------------------------------------------------------
    def _eval_condition(self, when: Dict[str, Any], ctx: Dict[str, Any]) -> bool:
        # Bar predicates: {"bars": {"hp": {"lt": 0.4}}}
        bars_pred = when.get("bars")
        if bars_pred:
            for bar_name, pred in bars_pred.items():
                val = ctx["bars"].get(bar_name)
                if val is None:
                    return False
                if "lt" in pred and not (val < pred["lt"]):
                    return False
                if "gt" in pred and not (val > pred["gt"]):
                    return False

        # Template predicates: {"sees": ["boss"]} / {"not_sees": ["loading"]}
        sees = when.get("sees", [])
        for tpl in sees:
            if not ctx["matches"].get(tpl):
                return False
        not_sees = when.get("not_sees", [])
        for tpl in not_sees:
            if ctx["matches"].get(tpl):
                return False
        return True

    def _dispatch(self, action: Dict[str, Any], ctx: Dict[str, Any]) -> None:
        kind = action["type"]
        if kind == "press":
            self.input.press(action["key"], hold=action.get("hold", 0.03))
        elif kind == "hold":
            self.input.hold(action["key"], duration=action.get("duration", 0.3))
        elif kind == "click":
            self.input.click(action.get("button", "left"), count=action.get("count", 1))
        elif kind == "click_match":
            match = ctx["matches"].get(action["match"])
            if match:
                region = self.capture.region
                cx, cy = match.center
                self.input.move(region.left + cx, region.top + cy)
                self.input.click(action.get("button", "left"))
        elif kind == "wait":
            time.sleep(float(action.get("seconds", 0.1)))
        elif kind == "log":
            self._status_cb(str(action.get("message", "")))
        else:
            log.warning("unknown action type: %s", kind)

    def _act(self, ctx: Dict[str, Any]) -> None:
        now = time.time()
        # Highest priority first; first matching rule per tick wins.
        rules: List[Rule] = sorted(self.profile.rules, key=lambda r: -r.priority)
        for rule in rules:
            if self._cooldowns.get(rule.name, 0.0) > now:
                continue
            if not self._eval_condition(rule.when, ctx):
                continue
            for step in rule.do:
                if panic_triggered():
                    return
                self._dispatch(step, ctx)
            if rule.cooldown > 0:
                self._cooldowns[rule.name] = now + rule.cooldown
            return  # one rule per tick
