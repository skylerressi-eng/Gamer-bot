"""Profile loader. A profile is a YAML doc that describes:
  - capture region
  - template paths
  - HUD bar regions
  - a list of rules (condition -> action)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class Rule:
    name: str
    when: Dict[str, Any]
    do: List[Dict[str, Any]]
    cooldown: float = 0.0
    priority: int = 0


@dataclass
class Profile:
    name: str
    description: str = ""
    tick_hz: float = 10.0
    templates_dir: str = "templates"
    capture: Optional[Dict[str, int]] = None  # left, top, width, height
    bars: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    templates: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    rules: List[Rule] = field(default_factory=list)
    defaults: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Profile":
        rules = [Rule(**r) for r in data.get("rules", [])]
        return cls(
            name=data["name"],
            description=data.get("description", ""),
            tick_hz=float(data.get("tick_hz", 10.0)),
            templates_dir=data.get("templates_dir", "templates"),
            capture=data.get("capture"),
            bars=data.get("bars", {}),
            templates=data.get("templates", {}),
            rules=rules,
            defaults=data.get("defaults", {}),
        )


def _profiles_root() -> Path:
    # Works both when installed and when run from source.
    return Path(__file__).resolve().parent.parent / "profiles"


def list_profiles() -> List[str]:
    root = _profiles_root()
    return sorted(p.stem for p in root.glob("*.yaml"))


def load_profile(name_or_path: str) -> Profile:
    p = Path(name_or_path)
    if not p.exists():
        p = _profiles_root() / f"{name_or_path}.yaml"
    if not p.exists():
        raise FileNotFoundError(
            f"Profile not found: {name_or_path}. "
            f"Available: {', '.join(list_profiles())}"
        )
    with p.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return Profile.from_dict(data)
