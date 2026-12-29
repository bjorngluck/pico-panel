"""Per-panel keys. Format PHPK1.<panel_id>.<64 hex chars>, one panel per line."""

from __future__ import annotations

import os

from bridge.files import ConfigError, atomic_write, read_secret

PREFIX = "PHPK1."


def parse_key_line(text):
    line = text.strip()
    if not line or line.startswith("#"):
        return None
    if not line.startswith(PREFIX):
        raise ConfigError("panel key prefix")
    rest = line[len(PREFIX) :]
    dot = rest.rfind(".")
    if dot <= 0 or dot == len(rest) - 1:
        raise ConfigError("panel key shape")
    panel_id = rest[:dot]
    hex_body = rest[dot + 1 :]
    if len(hex_body) != 64:
        raise ConfigError("panel key length")
    for char in panel_id:
        ok = ("A" <= char <= "Z") or ("a" <= char <= "z") or ("0" <= char <= "9")
        if not ok and char not in "-_":
            raise ConfigError("panel id")
    try:
        key = bytes.fromhex(hex_body)
    except ValueError as exc:
        raise ConfigError("panel key hex") from exc
    if len(key) != 32:
        raise ConfigError("panel key bytes")
    return panel_id, key


def format_key_line(panel_id, key):
    return "%s%s.%s" % (PREFIX, panel_id, key.hex())


def load_key_file(path, allow_missing=False):
    if allow_missing:
        try:
            os.stat(path)
        except OSError:
            return {}
    raw = read_secret(path, "panel key file")
    keys = {}
    for line in raw.splitlines():
        parsed = parse_key_line(line)
        if parsed is None:
            continue
        panel_id, key = parsed
        if panel_id in keys:
            raise ConfigError("duplicate panel key")
        keys[panel_id] = key
    if not keys:
        if allow_missing:
            return {}
        raise ConfigError("panel key file is empty")
    return keys


def write_key_file(path, keys):
    """Replace the panel key file. Mode 600. Other panel keys stay."""
    lines = []
    for panel_id in keys:
        lines.append(format_key_line(panel_id, keys[panel_id]))
    body = ""
    if lines:
        body = "\n".join(lines) + "\n"
    atomic_write(path, body.encode("utf-8"))
    os.chmod(path, 0o600)


def clear_secret_file(path):
    """Write empty content so a consumed pairing secret cannot be reused."""
    atomic_write(path, b"")
    os.chmod(path, 0o600)
