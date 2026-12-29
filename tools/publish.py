# Host-side publish and pair. The same commands run in the gateway image.
# The per-panel key is a file or the key written at pairing. It is not in the repo.

import importlib.util
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import gateway.cli as cli

DEFAULT_SRC = os.path.join(ROOT, "firmware")
DEFAULT_DEST = os.path.join(ROOT, "gateway", "deploy", "local", "releases")
DEFAULT_KEY = os.path.join(ROOT, "gateway", "deploy", "local", "code")
DEFAULT_CHANNEL = "dev"


def _tree_hash(src):
    path = os.path.join(os.path.dirname(__file__), "treehash.py")
    spec = importlib.util.spec_from_file_location("pico_panel_treehash", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.firmware_tree_hash(src)


def _src_of(argv):
    if "--src" in argv:
        index = argv.index("--src")
        if index + 1 < len(argv):
            return argv[index + 1]
    return DEFAULT_SRC


def _gate_refusal(argv):
    if "--skip-gate" in argv:
        print("publish refused: there is no skip flag")
        return 1
    digest = _tree_hash(_src_of(argv))
    record = os.path.join(ROOT, "gate", digest + ".json")
    if not os.path.isfile(record):
        print("publish refused: no gate record for this firmware tree")
        return 1
    try:
        data = json.load(open(record, encoding="utf-8"))
    except (OSError, ValueError):
        print("publish refused: gate record is unreadable")
        return 1
    if data.get("tree") != digest:
        print("publish refused: gate record is stale")
        return 1
    if data.get("passed") is not True:
        print("publish refused: gate record did not pass")
        return 1
    return 0


def main(argv):
    if "--skip-gate" in argv:
        print("publish refused: there is no skip flag")
        return 1
    if len(argv) > 1 and argv[1] in ("pair", "serve"):
        return cli.main(argv[1:])
    if len(argv) > 1 and argv[1] == "publish":
        refused = _gate_refusal(argv[1:])
        if refused:
            return refused
        return cli.main(argv[1:])
    src = None
    dest = None
    version = None
    key_path = None
    channel = DEFAULT_CHANNEL
    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg == "--src":
            src = argv[i + 1]
            i += 2
        elif arg == "--dest":
            dest = argv[i + 1]
            i += 2
        elif arg == "--version":
            version = argv[i + 1]
            i += 2
        elif arg == "--key":
            key_path = argv[i + 1]
            i += 2
        elif arg == "--channel":
            channel = argv[i + 1]
            i += 2
        elif arg == "--core":
            i += 1
        else:
            print("usage: publish.py [--src DIR] [--dest DIR] [--version V] [--key FILE] [--core]")
            print("       publish.py pair")
            return 2
    src = src or DEFAULT_SRC
    dest = dest or DEFAULT_DEST
    key_path = key_path or DEFAULT_KEY
    if not os.path.isfile(key_path):
        print("publish refused: key file is missing")
        return 1
    args = ["publish", "--src", src, "--dest", dest, "--key", key_path, "--channel", channel]
    if version is not None:
        args.extend(["--version", version])
    refused = _gate_refusal(args)
    if refused:
        return refused
    return cli.main(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
