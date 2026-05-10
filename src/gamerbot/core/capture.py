"""Screen capture. Wraps mss so the rest of the codebase deals in numpy arrays."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

try:
    import mss
except ImportError:  # pragma: no cover - mss is a runtime dep
    mss = None


@dataclass
class Region:
    left: int
    top: int
    width: int
    height: int

    def as_mss_dict(self) -> dict:
        return {"left": self.left, "top": self.top, "width": self.width, "height": self.height}


class ScreenCapture:
    """Grabs frames from a screen region as BGR numpy arrays."""

    def __init__(self, region: Optional[Region] = None, monitor: int = 1):
        if mss is None:
            raise RuntimeError("mss is not installed. Run: pip install mss")
        self._sct = mss.mss()
        self._monitor_index = monitor
        self._region = region

    @property
    def region(self) -> Region:
        if self._region is not None:
            return self._region
        mon = self._sct.monitors[self._monitor_index]
        return Region(mon["left"], mon["top"], mon["width"], mon["height"])

    def set_region(self, region: Optional[Region]) -> None:
        self._region = region

    def grab(self) -> np.ndarray:
        """Return the current frame as a HxWx3 BGR uint8 array."""
        raw = self._sct.grab(self.region.as_mss_dict())
        # mss returns BGRA; drop alpha.
        frame = np.asarray(raw, dtype=np.uint8)[:, :, :3]
        return frame

    def close(self) -> None:
        try:
            self._sct.close()
        except Exception:
            pass
