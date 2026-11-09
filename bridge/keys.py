"""Per-panel keys. Format PHPK1.<panel_id>.<64 hex chars>, one panel per line."""

from __future__ import annotations

from bridge.files import ConfigError, read_secret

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


def load_key_file(path):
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
        raise ConfigError("panel key file is empty")
    return keys
