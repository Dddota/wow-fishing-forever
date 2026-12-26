"""What the last session used, so the next Start does not ask again.

Two things are remembered: which window was the game, and the box the gear is looked for in.
The box is stored as fractions of the frame, so it stays right if the resolution changes.
"""

from __future__ import annotations

import json
from typing import Any

from wowfish import paths
from wowfish.vision.region import Region


def _read() -> dict[str, Any]:
    path = paths.state_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict[str, Any]) -> None:
    try:
        paths.state_file().write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass  # a missing memory only costs the user one extra click


def last_window() -> tuple[str, str]:
    """(title, app) of the window used last time; ("", "") when nothing was remembered."""
    data = _read()
    return str(data.get("window_title") or ""), str(data.get("window_app") or "")


def remember_window(title: str, app: str) -> None:
    data = _read()
    data["window_title"] = title
    data["window_app"] = app
    _write(data)


def last_zone() -> Region | None:
    """The gear-search box used last time, or None when it was never set."""
    data = _read()
    box = data.get("zone")
    if not (isinstance(box, list) and len(box) == 4):
        return None
    try:
        return Region(*(float(v) for v in box))
    except (TypeError, ValueError):
        return None


def remember_zone(zone: Region) -> None:
    data = _read()
    data["zone"] = [zone.left, zone.top, zone.right, zone.bottom]
    _write(data)


def title_rotation() -> tuple[float, str]:
    """(when the rotated title last changed, the title in use); (0.0, "") when never."""
    data = _read()
    try:
        return float(data.get("title_changed_at") or 0.0), str(data.get("rotated_title") or "")
    except (TypeError, ValueError):
        return 0.0, ""


def remember_title_rotation(when: float, name: str) -> None:
    data = _read()
    data["title_changed_at"] = float(when)
    data["rotated_title"] = name
    _write(data)
