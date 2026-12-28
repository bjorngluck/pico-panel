"""Dev-image OTA bundle. Serves a manifest and base64 chunks from one directory.

The bundle is the app only: main.py, firmware/**/*.py, and the two bench
modules the panel imports. site.local, local/, keys, and counter files are
never listed. Production images stay BOOTSEL-only. This path is unsigned.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os

from bridge.protocol import MAX_LINE

# Raw bytes per chunk. Base64 plus the JSON wrapper stays under MAX_LINE.
CHUNK_RAW = 480
MANIFEST_NAME = "manifest.json"

ALLOWED_EXACT = frozenset(
    {
        "main.py",
        "tests/bench/gauge.py",
        "tests/bench/display_strip.py",
    }
)


def path_allowed(path):
    """True when path is an app-bundle file. Secrets and parent hops fail."""
    if not isinstance(path, str) or not path:
        return False
    if path.startswith("/") or "\\" in path or ".." in path:
        return False
    if path == "site.local" or path.startswith("site.local."):
        return False
    if path == "local" or path.startswith("local/"):
        return False
    parts = path.split("/")
    if "local" in parts or "__pycache__" in parts:
        return False
    if path in ALLOWED_EXACT:
        return True
    if not path.startswith("firmware/") or not path.endswith(".py"):
        return False
    if path.endswith("/"):
        return False
    return True


def sha256_file(path):
    digest = hashlib.sha256()
    handle = open(path, "rb")
    try:
        while True:
            chunk = handle.read(4096)
            if not chunk:
                break
            digest.update(chunk)
    finally:
        handle.close()
    return digest.hexdigest()


def bundle_version(files):
    """Stable version from the file list. Same bytes keep the same version."""
    lines = []
    for item in files:
        lines.append("%s %s %s" % (item["path"], item["size"], item["sha256"]))
    blob = "\n".join(lines).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def collect_files(root):
    """Return sorted {path, size, sha256} entries under root."""
    found = []
    root = os.path.abspath(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in ("__pycache__", "local")]
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace("\\", "/")
            if not path_allowed(rel):
                continue
            size = os.path.getsize(full)
            found.append({"path": rel, "size": size, "sha256": sha256_file(full)})
    found.sort(key=lambda item: item["path"])
    return found


def build_manifest(root, version=None):
    files = collect_files(root)
    if version is None:
        version = bundle_version(files)
    return {"version": version, "files": files}


def write_bundle(src_root, dest_root, version=None):
    """Copy allowed files from src_root into dest_root and write manifest.json."""
    src_root = os.path.abspath(src_root)
    dest_root = os.path.abspath(dest_root)
    os.makedirs(dest_root, exist_ok=True)
    files = collect_files(src_root)
    for item in files:
        src = os.path.join(src_root, item["path"])
        dest = os.path.join(dest_root, item["path"])
        parent = os.path.dirname(dest)
        if parent:
            os.makedirs(parent, exist_ok=True)
        reader = open(src, "rb")
        try:
            data = reader.read()
        finally:
            reader.close()
        writer = open(dest, "wb")
        try:
            writer.write(data)
        finally:
            writer.close()
    manifest = build_manifest(dest_root, version=version)
    path = os.path.join(dest_root, MANIFEST_NAME)
    handle = open(path, "w", encoding="utf-8")
    try:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    finally:
        handle.close()
    return manifest


def _line_len(reply):
    return len(json.dumps(reply).encode("utf-8")) + 1


def manifest_pages(manifest):
    """Split the file list so each reply line stays within MAX_LINE."""
    version = manifest["version"]
    files = list(manifest["files"])
    pages = []
    current = []
    index = 0
    while index < len(files) or (not pages and not files):
        if not files:
            pages.append([])
            break
        trial = current + [files[index]]
        reply = {
            "ok": True,
            "version": version,
            "page": 0,
            "pages": 1,
            "files": trial,
        }
        if current and _line_len(reply) > MAX_LINE:
            pages.append(current)
            current = []
            continue
        current = trial
        index += 1
        if index >= len(files):
            pages.append(current)
            break
    if not pages:
        pages.append([])
    return pages


class OtaStore:
    """Read-only view of a bundle directory."""

    def __init__(self, root):
        self.root = os.path.abspath(root)

    def manifest(self):
        return build_manifest(self.root)

    def file_path(self, rel):
        if not path_allowed(rel):
            return None
        full = os.path.abspath(os.path.join(self.root, rel))
        if not full.startswith(self.root + os.sep) and full != self.root:
            return None
        if not os.path.isfile(full):
            return None
        return full

    def read_chunk(self, rel, offset):
        full = self.file_path(rel)
        if full is None:
            return None
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            return None
        size = os.path.getsize(full)
        if offset > size:
            return None
        handle = open(full, "rb")
        try:
            handle.seek(offset)
            data = handle.read(CHUNK_RAW)
        finally:
            handle.close()
        eof = offset + len(data) >= size
        return data, eof
