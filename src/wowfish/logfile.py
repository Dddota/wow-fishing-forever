"""The file log sink, and a fresh log file for every fishing run.

One run writes a lot of DEBUG lines; keeping each run in its own file makes the log of the
run being debugged small enough to read, and leaves the previous run intact beside it.
"""

from __future__ import annotations

import time
from pathlib import Path

from loguru import logger

from wowfish import paths

_FILE_FORMAT = "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <7} | {name}:{line} | {message}"
_KEEP = 20  # how many per-run files to leave in the log directory

_handler_id: int | None = None
_active: Path | None = None


def open_() -> Path:
    """Close the file sink, start a file named after this moment, and return its path."""
    global _handler_id, _active
    close()
    _prune()
    _active = paths.log_dir() / f"uu-boost-{time.strftime('%Y%m%d-%H%M%S')}.log"
    _handler_id = logger.add(_active, level="DEBUG", format=_FILE_FORMAT)
    return _active


def close() -> None:
    global _handler_id, _active
    if _handler_id is not None:
        try:
            logger.remove(_handler_id)
        except ValueError:  # already gone, e.g. after a logger.remove() of everything
            pass
        _handler_id = None
    _active = None


def active() -> Path | None:
    return _active


def _prune() -> None:
    """Keep the newest _KEEP run files; delete the rest."""
    try:
        files = sorted(
            paths.log_dir().glob("uu-boost-*.log"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return
    for old in files[_KEEP:]:
        try:
            old.unlink()
        except OSError:
            pass
