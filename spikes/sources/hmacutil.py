"""HMAC-SHA256 using hashlib.sha256.

MicroPython builds often omit the hmac module. This hand-rolled form matches
the standard construction so the host bridge and the board agree.
"""

from __future__ import annotations

import hashlib

BLOCK = 64


def hmac_sha256(key, message):
    """Return raw HMAC-SHA256 digest bytes."""
    if not isinstance(key, (bytes, bytearray)):
        raise TypeError("key must be bytes")
    if not isinstance(message, (bytes, bytearray)):
        raise TypeError("message must be bytes")
    key_bytes = bytes(key)
    if len(key_bytes) > BLOCK:
        key_bytes = hashlib.sha256(key_bytes).digest()
    if len(key_bytes) < BLOCK:
        key_bytes = key_bytes + (b"\x00" * (BLOCK - len(key_bytes)))
    outer = bytes((byte ^ 0x5C) for byte in key_bytes)
    inner = bytes((byte ^ 0x36) for byte in key_bytes)
    inner_hash = hashlib.sha256(inner + bytes(message)).digest()
    return hashlib.sha256(outer + inner_hash).digest()


def ct_equal(left, right):
    """Compare two byte strings without stopping at the first difference."""
    if not isinstance(left, (bytes, bytearray)) or not isinstance(right, (bytes, bytearray)):
        return False
    diff = len(left) ^ len(right)
    size = len(left) if len(left) < len(right) else len(right)
    for index in range(size):
        diff |= left[index] ^ right[index]
    # Walk the longer tail so a length mismatch still touches every extra byte.
    longer = left if len(left) > len(right) else right
    for index in range(size, len(longer)):
        diff |= longer[index]
    return diff == 0
