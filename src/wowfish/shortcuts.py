"""The names of the shortcuts on the desktop, offered when naming the window.

Only the file names: a shortcut on the desktop is the name the user already sees every day,
which makes it the least conspicuous thing to borrow.
"""

from __future__ import annotations

import os
from pathlib import Path


def _desktop_dirs() -> list[Path]:
    dirs: list[Path] = []
    user = os.environ.get("USERPROFILE")
    if user:
        home = Path(user)
        dirs.append(home / "Desktop")
        dirs.append(home / "OneDrive" / "Desktop")  # desktops moved into OneDrive
    public = os.environ.get("PUBLIC")
    if public:
        dirs.append(Path(public) / "Desktop")
    return dirs


def desktop_names() -> list[str]:
    """Every desktop shortcut's name without ".lnk", sorted and deduplicated."""
    seen: set[str] = set()
    for folder in _desktop_dirs():
        try:
            entries = list(folder.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.suffix.lower() == ".lnk":
                name = entry.stem.strip()
                if name:
                    seen.add(name)
    return sorted(seen)
