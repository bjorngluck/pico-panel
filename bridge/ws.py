"""Minimal WebSocket text frames for the HA client and the mock server."""

from __future__ import annotations

import base64
import hashlib
import os
import struct

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_PAYLOAD = 60000


class Conn:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def read(self, size):
        while len(self.buf) < size:
            chunk = self.sock.recv(max(4096, size - len(self.buf)))
            if not chunk:
                raise ConnectionError("closed")
            self.buf += chunk
        data = self.buf[:size]
        self.buf = self.buf[size:]
        return data

    def read_until(self, marker, limit):
        while marker not in self.buf:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise ConnectionError("closed")
            self.buf += chunk
            if len(self.buf) > limit:
                raise ValueError("too large")
        idx = self.buf.index(marker) + len(marker)
        data = self.buf[:idx]
        self.buf = self.buf[idx:]
        return data

    def sendall(self, data):
        self.sock.sendall(data)


def accept_value(key):
    digest = hashlib.sha1((key + GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def client_handshake(conn, host, path):
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        "GET %s HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        "Sec-WebSocket-Key: %s\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        "\r\n"
    ) % (path, host, key)
    conn.sendall(req.encode("ascii"))
    head = conn.read_until(b"\r\n\r\n", 8192).decode("ascii", "replace")
    lines = head.split("\r\n")
    if "101" not in lines[0]:
        raise ConnectionError("handshake")
    accept = ""
    for line in lines[1:]:
        if line.lower().startswith("sec-websocket-accept:"):
            accept = line.split(":", 1)[1].strip()
    if accept != accept_value(key):
        raise ConnectionError("bad accept")


def server_handshake(conn):
    head = conn.read_until(b"\r\n\r\n", 8192).decode("ascii", "replace")
    key = ""
    for line in head.split("\r\n"):
        if line.lower().startswith("sec-websocket-key:"):
            key = line.split(":", 1)[1].strip()
    if not key:
        raise ConnectionError("handshake")
    body = (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        "Sec-WebSocket-Accept: %s\r\n"
        "\r\n"
    ) % accept_value(key)
    conn.sendall(body.encode("ascii"))


def encode_frame(text, mask):
    payload = text.encode("utf-8")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("frame too large")
    header = bytearray()
    header.append(0x81)
    length = len(payload)
    mask_bit = 0x80 if mask else 0
    if length < 126:
        header.append(mask_bit | length)
    else:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", length))
    if mask:
        key = os.urandom(4)
        masked = bytes(payload[i] ^ key[i % 4] for i in range(length))
        return bytes(header) + key + masked
    return bytes(header) + payload


def read_text(conn):
    while True:
        first = conn.read(2)
        opcode = first[0] & 0x0F
        masked = bool(first[1] & 0x80)
        length = first[1] & 0x7F
        if length == 126:
            length = struct.unpack("!H", conn.read(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", conn.read(8))[0]
        if length > MAX_PAYLOAD:
            raise ValueError("frame too large")
        mask = conn.read(4) if masked else b""
        payload = conn.read(length) if length else b""
        if masked:
            payload = bytes(payload[i] ^ mask[i % 4] for i in range(length))
        if opcode == 0x8:
            raise ConnectionError("closed")
        if opcode == 0x9:
            conn.sendall(bytes([0x8A, 0]) )
            continue
        if opcode == 0xA:
            continue
        if opcode != 0x1:
            raise ValueError("unsupported frame")
        return payload.decode("utf-8")


def send_text(conn, text, mask):
    conn.sendall(encode_frame(text, mask))
