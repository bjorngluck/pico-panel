# Minimal Home Assistant WebSocket client. Stdlib only.

import base64
import hashlib
import json
import os
import socket
import ssl
import struct
from urllib.parse import urlparse


GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class WsError(Exception):
    """The socket closed or the handshake failed."""


def ws_url(http_url):
    parsed = urlparse(http_url)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    host = parsed.hostname or ""
    port = parsed.port
    if port is None:
        port = 443 if scheme == "wss" else 80
    return scheme, host, port, "/api/websocket"


def connect(http_url, verify_tls=True, timeout=4):
    scheme, host, port, path = ws_url(http_url)
    raw = socket.create_connection((host, port), timeout)
    sock = raw
    if scheme == "wss":
        if verify_tls:
            ctx = ssl.create_default_context()
        else:
            ctx = ssl._create_unverified_context()
        sock = ctx.wrap_socket(raw, server_hostname=host)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        "GET %s HTTP/1.1\r\n"
        "Host: %s:%d\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        "Sec-WebSocket-Key: %s\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        "\r\n" % (path, host, port, key)
    )
    sock.sendall(req.encode("ascii"))
    header = _read_http_header(sock)
    if b" 101 " not in header.split(b"\r\n", 1)[0]:
        sock.close()
        raise WsError("handshake")
    expect = base64.b64encode(hashlib.sha1((key + GUID).encode("ascii")).digest())
    if expect not in header:
        sock.close()
        raise WsError("accept")
    sock.settimeout(timeout)
    return sock


def send_json(sock, payload):
    raw = json.dumps(payload).encode("utf-8")
    _send_frame(sock, 0x1, raw)


def recv_json(sock):
    chunks = []
    started = False
    while True:
        fin, opcode, payload = _recv_frame(sock)
        if opcode == 0x8:
            raise WsError("closed")
        if opcode == 0x9:
            _send_frame(sock, 0xA, payload)
            continue
        if opcode == 0xA:
            continue
        if opcode == 0x1:
            chunks = [payload]
            started = True
        elif opcode == 0x0 and started:
            chunks.append(payload)
        else:
            continue
        if not fin:
            continue
        raw = b"".join(chunks)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise WsError("json")


def close(sock):
    try:
        _send_frame(sock, 0x8, b"")
    except Exception:
        pass
    try:
        sock.close()
    except Exception:
        pass


def _read_http_header(sock):
    buf = b""
    while b"\r\n\r\n" not in buf:
        part = sock.recv(256)
        if not part:
            raise WsError("handshake")
        buf += part
        if len(buf) > 8192:
            raise WsError("handshake")
    return buf.split(b"\r\n\r\n", 1)[0]


def _send_frame(sock, opcode, payload):
    if payload is None:
        payload = b""
    mask = os.urandom(4)
    length = len(payload)
    header = bytearray()
    header.append(0x80 | (opcode & 0x0F))
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask)
    masked = bytearray(length)
    index = 0
    while index < length:
        masked[index] = payload[index] ^ mask[index % 4]
        index += 1
    sock.sendall(bytes(header) + bytes(masked))


def _recv_exact(sock, count):
    buf = b""
    while len(buf) < count:
        part = sock.recv(count - len(buf))
        if not part:
            raise WsError("closed")
        buf += part
    return buf


def _recv_frame(sock):
    head = _recv_exact(sock, 2)
    fin = (head[0] & 0x80) != 0
    opcode = head[0] & 0x0F
    masked = (head[1] & 0x80) != 0
    length = head[1] & 0x7F
    if length == 126:
        length = struct.unpack("!H", _recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
    mask = b""
    if masked:
        mask = _recv_exact(sock, 4)
    payload = _recv_exact(sock, length) if length else b""
    if masked:
        raw = bytearray(payload)
        index = 0
        while index < length:
            raw[index] ^= mask[index % 4]
            index += 1
        payload = bytes(raw)
    return fin, opcode, payload
