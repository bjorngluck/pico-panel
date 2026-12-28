"""Atomic file replace: write a temp file, then put it in place.

The live file is never deleted first. Host CPython uses os.replace.
MicroPython uses os.rename onto the live path.
"""

import os
import sys


def _on_micropython():
    impl = getattr(sys, "implementation", None)
    name = getattr(impl, "name", "")
    return name == "micropython"


def atomic_write(path, data):
    """Replace path with data. A crash before the replace leaves the old file."""
    slash = path.rfind("/")
    if slash > 0:
        folder = path[:slash]
        try:
            os.mkdir(folder)
        except OSError:
            pass
    tmp = path + ".tmp"
    handle = open(tmp, "wb")
    try:
        handle.write(data)
        handle.flush()
    finally:
        handle.close()
    if _on_micropython():
        os.rename(tmp, path)
        return
    replace = getattr(os, "replace", None)
    if replace is not None:
        replace(tmp, path)
        return
    os.rename(tmp, path)
