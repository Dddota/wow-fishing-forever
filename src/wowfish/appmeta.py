"""What the program calls itself: the window title and the icon it shows.

A bundled exe takes both from itself — its own file name for the title, and the icon the build
embedded — so renaming the file renames the window, and only swapping the icon needs a rebuild.
Running from source there is no file name to borrow, so the configured title is used instead.
"""

from __future__ import annotations

import sys
from pathlib import Path


def is_bundled() -> bool:
    return bool(getattr(sys, "frozen", False))


def window_title(fallback: str) -> str:
    """The exe's own file name when bundled; `fallback` when running from source."""
    if is_bundled():
        stem = Path(sys.executable).stem.strip()
        if stem:
            return stem
    return fallback


def icon_file() -> Path | None:
    """The .ico shipped inside the bundle as assets/app.ico, or None when there is none."""
    try:
        from importlib.resources import files

        candidate = files("wowfish").joinpath("assets", "app.ico")
        if candidate.is_file():
            return Path(str(candidate))
    except Exception:
        return None
    return None
