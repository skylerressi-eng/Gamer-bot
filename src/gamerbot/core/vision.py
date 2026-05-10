"""Vision primitives: template matching + colored-bar reading.

These are intentionally simple so a profile YAML can call them by name.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


@dataclass
class Match:
    name: str
    score: float
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> Tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)


class TemplateBank:
    """Loads PNG templates from disk once and matches them against frames."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._cache: Dict[str, np.ndarray] = {}

    def _load(self, rel_path: str) -> np.ndarray:
        if rel_path in self._cache:
            return self._cache[rel_path]
        path = self.root / rel_path
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}")
        img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Could not decode template: {path}")
        self._cache[rel_path] = img
        return img

    def find(
        self,
        frame: np.ndarray,
        template_path: str,
        threshold: float = 0.8,
        name: Optional[str] = None,
    ) -> Optional[Match]:
        """Return the best match if it exceeds threshold, else None."""
        try:
            tpl = self._load(template_path)
        except (FileNotFoundError, ValueError):
            return None
        if tpl.shape[0] > frame.shape[0] or tpl.shape[1] > frame.shape[1]:
            return None
        result = cv2.matchTemplate(frame, tpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val < threshold:
            return None
        h, w = tpl.shape[:2]
        return Match(
            name=name or template_path,
            score=float(max_val),
            x=int(max_loc[0]),
            y=int(max_loc[1]),
            w=w,
            h=h,
        )


def read_bar_fraction(
    frame: np.ndarray,
    region: Tuple[int, int, int, int],
    hsv_lower: Tuple[int, int, int],
    hsv_upper: Tuple[int, int, int],
    orientation: str = "horizontal",
) -> float:
    """Estimate how full a colored bar is, as a fraction in [0, 1].

    region: (x, y, w, h) within `frame`.
    hsv_lower/upper: color band to count as "filled".
    orientation: "horizontal" or "vertical".
    """
    x, y, w, h = region
    if w <= 0 or h <= 0:
        return 0.0
    crop = frame[y : y + h, x : x + w]
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(hsv_lower), np.array(hsv_upper))
    if orientation == "horizontal":
        column_has_fill = (mask > 0).any(axis=0)
        return float(column_has_fill.mean())
    row_has_fill = (mask > 0).any(axis=1)
    return float(row_has_fill.mean())


# Common color bands for HP/MP/stamina. HSV ranges in OpenCV (H: 0-179).
COLOR_BANDS: Dict[str, Tuple[Tuple[int, int, int], Tuple[int, int, int]]] = {
    "red": ((0, 120, 70), (10, 255, 255)),
    "red_wrap": ((170, 120, 70), (179, 255, 255)),
    "green": ((40, 80, 70), (80, 255, 255)),
    "blue": ((100, 120, 70), (130, 255, 255)),
    "yellow": ((20, 120, 120), (35, 255, 255)),
}
