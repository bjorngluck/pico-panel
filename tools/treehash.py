# Stable hash of a firmware tree. publish and the gate share this.

import hashlib
import os


def firmware_tree_hash(firmware_dir):
    """sha256 of sorted relative paths and file bytes. Skips caches."""
    digest = hashlib.sha256()
    base = os.path.abspath(firmware_dir)
    paths = []
    for dirpath, dirnames, names in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in names:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, name)
            if os.path.isfile(full):
                paths.append(full)
    for full in sorted(paths):
        rel = os.path.relpath(full, base).replace("\\", "/")
        digest.update(rel.encode("utf-8"))
        digest.update(b"\n")
        with open(full, "rb") as handle:
            digest.update(handle.read())
        digest.update(b"\n")
    return digest.hexdigest()
