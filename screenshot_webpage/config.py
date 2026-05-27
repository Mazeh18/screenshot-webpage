import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULTS: dict[str, Any] = {
    "max_scroll_height_px": 20000,
    "scroll_step_px": 800,
    "scroll_delay_ms": 300,
    "navigation_timeout_s": 30,
    "per_url_timeout_s": 60,
    "viewport": {"width": 1440, "height": 900},
}


@dataclass(frozen=True)
class Config:
    max_scroll_height_px: int = DEFAULTS["max_scroll_height_px"]
    scroll_step_px: int = DEFAULTS["scroll_step_px"]
    scroll_delay_ms: int = DEFAULTS["scroll_delay_ms"]
    navigation_timeout_s: int = DEFAULTS["navigation_timeout_s"]
    per_url_timeout_s: int = DEFAULTS["per_url_timeout_s"]
    viewport: dict = field(default_factory=lambda: dict(DEFAULTS["viewport"]))


def load_config(path: Path) -> Config:
    if not Path(path).exists():
        return Config()
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return Config()

    merged: dict[str, Any] = {}
    for key, default in DEFAULTS.items():
        if key == "viewport":
            vp = dict(default)
            if isinstance(raw.get("viewport"), dict):
                for vk in ("width", "height"):
                    if vk in raw["viewport"]:
                        vp[vk] = raw["viewport"][vk]
            merged["viewport"] = vp
        elif key in raw:
            merged[key] = raw[key]
        else:
            merged[key] = default
    return Config(**merged)
