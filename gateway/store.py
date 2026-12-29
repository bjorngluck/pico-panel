# Pairing codes, the user code, and reports. Files under /data are mode 600.

import json
import logging
import os
import time

log = logging.getLogger("gateway")


def _write(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def _read_json(path):
    try:
        with open(path, "rb") as handle:
            data = json.loads(handle.read().decode("utf-8"))
    except (OSError, ValueError, UnicodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def codes_path(data_dir):
    return os.path.join(data_dir, "codes.json")


def readers_path(data_dir):
    return os.path.join(data_dir, "readers.json")


def reports_path(data_dir):
    return os.path.join(data_dir, "reports.jsonl")


LOG_MAX = 2 * 1024 * 1024


def load_codes(data_dir):
    return _read_json(codes_path(data_dir))


def save_codes(data_dir, codes):
    _write(codes_path(data_dir), json.dumps(codes).encode("utf-8"))


def load_readers(data_dir):
    return _read_json(readers_path(data_dir))


def save_readers(data_dir, readers):
    _write(readers_path(data_dir), json.dumps(readers).encode("utf-8"))


def mint(data_dir, now=None, code=None):
    """One-time code. It expires ten minutes after it is printed."""
    if code is None:
        code = os.urandom(4).hex()
    current = int(time.time() if now is None else now)
    codes = load_codes(data_dir)
    codes[code] = {"expires": current + 600, "used": False}
    save_codes(data_dir, codes)
    return code, current + 600


def redeem(data_dir, code, device_id, now=None):
    """Swap a code for a new per-panel key. Expired and reused codes fail."""
    current = int(time.time() if now is None else now)
    codes = load_codes(data_dir)
    row = codes.get(code)
    if not row:
        return None, "unknown"
    if row.get("used"):
        return None, "used"
    if int(row.get("expires", 0)) < current:
        return None, "expired"
    row["used"] = True
    key = os.urandom(32).hex()
    readers = load_readers(data_dir)
    readers[device_id] = key
    save_readers(data_dir, readers)
    save_codes(data_dir, codes)
    return key, "ok"


def user_code(data_dir):
    """The secret the user wrote. The panel types the same text."""
    path = os.path.join(data_dir, "code")
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        text = handle.read().strip()
    finally:
        handle.close()
    return text or None


def reader_key(data_dir, device=None):
    del device
    raw = user_code(data_dir)
    if not raw:
        raise SystemExit("code missing")
    return raw


def logs_dir(data_dir):
    return os.path.join(data_dir, "logs")


def prepare_logs(data_dir):
    """Create logs and prove this process can write a file there."""
    folder = logs_dir(data_dir)
    os.makedirs(folder, exist_ok=True)
    probe = os.path.join(folder, ".writable")
    handle = open(probe, "ab")
    try:
        handle.write(b"\n")
    finally:
        handle.close()
    try:
        os.remove(probe)
    except OSError:
        pass


def append_report(data_dir, body):
    path = reports_path(data_dir)
    os.makedirs(data_dir, exist_ok=True)
    with open(path, "ab") as handle:
        handle.write(body.strip() + b"\n")
    os.chmod(path, 0o600)
