# serve and publish. Secrets stay in /data and /certs, not in the environment.

import hashlib
import json
import logging
import os
import sys

import gateway.config as config
import gateway.server as server
import gateway.sign as sign
import gateway.store as store

PROTECTED = {
    "boot.py",
    "update.py",
    "setup_ap.py",
    "tlsclient.py",
    "isrgrootx1.pem",
    "isrgrootx2.pem",
    "ca/isrg-root-x1.pem",
    "ca/isrg-root-x2.pem",
    "wifi.json",
    "ap.json",
    "panel.json",
    "settings.json",
    "lights_cache.json",
    "alarm_cache.json",
}
BENCH_SCRIPTS = ("display_strip.py", "gauge.py")


def _skip_secret(rel):
    base = rel.replace("\\", "/").rsplit("/", 1)[-1]
    if base in ("panel.json", "wifi.json", "ap.json", "settings.json", "lights_cache.json", "alarm_cache.json") or base.endswith(".key"):
        return True
    return False


def _protected(rel):
    norm = rel.replace("\\", "/").lstrip("/")
    if norm.startswith("app/"):
        norm = norm[4:]
    base = norm.rsplit("/", 1)[-1]
    return norm in PROTECTED or ("app/" + norm) in PROTECTED or base in PROTECTED


def collect(src_dir, core=True):
    found = []
    src_dir = os.path.abspath(src_dir)
    for dirpath, _dirs, names in os.walk(src_dir):
        for name in sorted(names):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, src_dir).replace("\\", "/")
            if _skip_secret(rel):
                continue
            if not (name.endswith(".py") or name.endswith(".pem")):
                continue
            if _protected(rel) and not core:
                continue
            parent = rel.rsplit("/", 1)[0] if "/" in rel else ""
            if parent == "certs" or parent.endswith("/certs"):
                rel = name
            with open(full, "rb") as handle:
                found.append((rel, handle.read()))
    found.sort(key=lambda item: item[0])
    return add_bench_scripts(src_dir, found)


def add_bench_scripts(src_dir, entries):
    """Ship the bench scripts flash.sh copies, even when --src is firmware."""
    have = set(path for path, _data in entries)
    found = list(entries)
    src_dir = os.path.abspath(src_dir)
    parent = os.path.dirname(src_dir)
    folders = (src_dir, os.path.join(parent, "tests", "bench"))
    for name in BENCH_SCRIPTS:
        if name in have:
            continue
        for folder in folders:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                with open(path, "rb") as handle:
                    found.append((name, handle.read()))
                have.add(name)
                break
    found.sort(key=lambda item: item[0])
    return found


def build_manifest(entries, version, key, channel, core=False):
    files = []
    for path, data in entries:
        if _protected(path) and not core:
            raise SystemExit("protected")
        files.append({
            "path": path,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
        })
    manifest = {
        "version": str(version),
        "channel": channel,
        "core": bool(core),
        "files": files,
    }
    return sign.sign_manifest(manifest, key)


def _chmod_dir(path):
    try:
        os.chmod(path, 0o755)
    except OSError:
        pass


def _chmod_file(path):
    os.chmod(path, 0o644)


def write_release(dest, entries, manifest):
    os.makedirs(dest, exist_ok=True)
    _chmod_dir(dest)
    files_dir = os.path.join(dest, "files")
    os.makedirs(files_dir, exist_ok=True)
    _chmod_dir(files_dir)
    for path, data in entries:
        out = os.path.join(files_dir, path)
        parent = os.path.dirname(out)
        os.makedirs(parent, exist_ok=True)
        walk = parent
        while walk and walk.startswith(files_dir):
            _chmod_dir(walk)
            if walk == files_dir:
                break
            walk = os.path.dirname(walk)
        with open(out, "wb") as handle:
            handle.write(data)
        _chmod_file(out)
    manifest_path = os.path.join(dest, "manifest.json")
    text = json.dumps(manifest)
    with open(manifest_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    _chmod_file(manifest_path)
    return manifest


def default_src(cfg):
    if cfg.get("src"):
        return cfg["src"]
    payload = "/opt/gateway/payload"
    if os.path.isdir(payload):
        return payload
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "firmware")


def _setup_log(level):
    logging.basicConfig(
        level=getattr(logging, str(level).upper(), logging.INFO),
        stream=sys.stdout,
        format="%(asctime)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _key_bytes(path):
    with open(path, "rb") as handle:
        data = handle.read().strip()
    try:
        text = data.decode("ascii")
        if len(text) >= 32 and len(text) % 2 == 0:
            return bytes.fromhex(text)
    except ValueError:
        pass
    return data


def cmd_publish(argv, cfg):
    channel = "dev"
    version = None
    src = None
    dest = None
    key_path = None
    device = None
    core = True
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--channel":
            channel = argv[i + 1]
            i += 2
        elif arg == "--version":
            version = argv[i + 1]
            i += 2
        elif arg == "--src":
            src = argv[i + 1]
            i += 2
        elif arg == "--dest":
            dest = argv[i + 1]
            i += 2
        elif arg == "--key":
            key_path = argv[i + 1]
            i += 2
        elif arg == "--device":
            device = argv[i + 1]
            i += 2
        elif arg == "--core":
            i += 1
        else:
            print("usage: publish --channel dev [--core]")
            return 2
    src = src or default_src(cfg)
    dest = dest or cfg["publish"]
    if version is None:
        previous = os.path.join(dest, "manifest.json")
        if os.path.isfile(previous):
            with open(previous, encoding="utf-8") as handle:
                version = str(int(json.load(handle)["version"]) + 1)
        else:
            version = "1"
    if key_path:
        key = _key_bytes(key_path)
    else:
        key = store.reader_key(cfg["data"], device)
    entries = collect(src, core=core)
    entries = [e for e in entries if e[0] != "version.py"]
    entries.append(("version.py", ('VERSION = "%s"\n' % version).encode()))
    manifest = build_manifest(entries, version, key, channel, core=core)
    write_release(dest, entries, manifest)
    print(dest)
    return 0


def _pair_data(cfg):
    data = cfg["data"]
    if os.path.isdir(data) and os.access(data, os.W_OK):
        return data
    if data == "/data":
        here = os.path.dirname(os.path.abspath(__file__))
        local = os.path.join(os.path.dirname(here), "gateway", "deploy", "local")
        if os.path.isdir(os.path.dirname(local)):
            os.makedirs(local, exist_ok=True)
            return local
    return data


def cmd_pair(cfg):
    code, expires = store.mint(_pair_data(cfg))
    print(code)
    print(expires)
    return 0


def cmd_serve(cfg):
    _setup_log(cfg["log_level"])
    httpd = server.serve(
        cfg["publish"], cfg["data"], cfg["cert_file"], cfg["key_file"],
        host=cfg["host"], port=cfg["port"])
    server.install_sighup(httpd)
    logging.getLogger("gateway").info("listening %s:%s", cfg["host"], cfg["port"])
    httpd.serve_forever()
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    cfg = config.load_config()
    if not args or args[0] == "serve":
        return cmd_serve(cfg)
    if args[0] == "publish":
        return cmd_publish(args[1:], cfg)
    if args[0] == "pair":
        return cmd_pair(cfg)
    print("usage: python -m gateway [serve|publish|pair]")
    return 2
