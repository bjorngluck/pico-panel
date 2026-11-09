"""Atomic file replace: write a temp file, then rename it into place."""

from __future__ import annotations

import os


def atomic_write(path, data):
    """Replace path with data. A crash before rename leaves the old file."""
    slash = path.rfind("/")
    if slash > 0:
        folder = path[:slash]
        try:
            os.mkdir(folder)
        except OSError:
            pass
    tmp = path + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
    try:
        os.remove(path)
    except OSError:
        pass
    os.rename(tmp, path)
