#!/usr/bin/env python3
"""Build a dev OTA bundle from the repo app files.

Writes allowed .py files and manifest.json into the output directory.
Never copies site.local, local/, keys, or counter files.
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from bridge.ota import write_bundle  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(description="Build a pico-panel dev OTA bundle")
    parser.add_argument(
        "--src",
        default=ROOT,
        help="repo root that holds main.py and firmware/",
    )
    parser.add_argument(
        "--out",
        default=os.path.join(ROOT, "local", "ota"),
        help="output directory (gitignored under local/)",
    )
    parser.add_argument("--version", default=None, help="optional version string")
    args = parser.parse_args(argv)
    manifest = write_bundle(args.src, args.out, version=args.version)
    print("version %s" % manifest["version"])
    print("files %d" % len(manifest["files"]))
    print("out %s" % os.path.abspath(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
