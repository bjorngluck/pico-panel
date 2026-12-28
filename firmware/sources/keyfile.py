"""Load the per-panel bridge key. The file is git-ignored and never sent."""

from firmware.sources.hmacutil import from_hex

PREFIX = "PHPK1."


def parse_key_line(text):
    """Return (panel_id, key_bytes) or raise ValueError.

    Format: PHPK1.<panel_id>.<64 hex chars>
    """
    line = text.strip()
    if not line.startswith(PREFIX):
        raise ValueError("panel key prefix")
    rest = line[len(PREFIX):]
    dot = rest.rfind(".")
    if dot <= 0 or dot == len(rest) - 1:
        raise ValueError("panel key shape")
    panel_id = rest[:dot]
    hex_body = rest[dot + 1:]
    if len(hex_body) != 64:
        raise ValueError("panel key length")
    for char in panel_id:
        ok = ("A" <= char <= "Z") or ("a" <= char <= "z") or ("0" <= char <= "9")
        if not ok and char not in "-_":
            raise ValueError("panel id")
    try:
        key = from_hex(hex_body)
    except ValueError:
        raise ValueError("panel key hex")
    if len(key) != 32:
        raise ValueError("panel key bytes")
    return panel_id, key


def load_key_file(path):
    handle = open(path, "rb")
    try:
        raw = handle.read()
    finally:
        handle.close()
    text = raw.decode()
    for line in text.split("\n"):
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        return parse_key_line(item)
    raise ValueError("panel key missing")
