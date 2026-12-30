# Verified TLS POST. There is no path that turns verification off.

import json

ROOTS = ("isrgrootx1.pem", "isrgrootx2.pem")


def context(ssl_module):
    """A client context that requires the two ISRG roots and checks the name."""
    ctx = ssl_module.SSLContext(ssl_module.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl_module.CERT_REQUIRED
    ctx.check_hostname = True
    if getattr(ctx, "verify_mode", None) != ssl_module.CERT_REQUIRED:
        raise OSError("tls verify")
    if not getattr(ctx, "check_hostname", False):
        raise OSError("tls verify")
    for name in ROOTS:
        ctx.load_verify_locations(name)
    return ctx


def tls_post(gateway, path, body, ssl_module=None, opener=None, headers=None):
    """POST body to https gateway. Returns (status, payload bytes)."""
    if ssl_module is None:
        import ssl as ssl_module
    ctx = context(ssl_module)
    if opener is None:
        opener = _socket_post
    return opener(ctx, gateway, path, body, headers)


def tls_get(gateway, path, headers, ssl_module=None, opener=None):
    """GET path from https gateway. Returns (status, payload bytes)."""
    if ssl_module is None:
        import ssl as ssl_module
    ctx = context(ssl_module)
    if opener is None:
        opener = _socket_get
    return opener(ctx, gateway, path, headers or {})


# One write is many SD sectors, so the card stays in a multi-block write.
_SAVE_CHUNK = 32768


def tls_save(gateway, path, headers, dest, ssl_module=None, opener=None, progress=None):
    """GET path and write the body to dest. Returns the HTTP status.

    progress(got, total) is the body so far and Content-Length, or 0 when
    the length is missing. It is not called for a failed status.
    """
    if ssl_module is None:
        import ssl as ssl_module
    ctx = context(ssl_module)
    if opener is None:
        opener = _socket_save
    return opener(ctx, gateway, path, headers or {}, dest, progress)


def pair(gateway, code, device_id, post):
    """POST /pair. Returns (status, key or None). post is not a clock."""
    payload = json.dumps({"code": code, "device_id": device_id})
    status, raw = post(gateway, "/pair", payload)
    if status != 200:
        return status, None
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    try:
        key = json.loads(raw).get("key")
    except (ValueError, TypeError, AttributeError):
        return status, None
    if not key:
        return status, None
    return 200, str(key)


def _split(url):
    if not url.startswith("https://"):
        raise OSError("tls verify")
    rest = url[len("https://"):]
    if "/" in rest:
        raise OSError("tls verify")
    if ":" in rest:
        host, port = rest.rsplit(":", 1)
        return host, int(port)
    return rest, 443


def _quote_path(path):
    """Encode a request path. A space in a title must not split the GET line."""
    parts = []
    for b in path.encode("utf-8"):
        if (
            48 <= b <= 57
            or 65 <= b <= 90
            or 97 <= b <= 122
            or b in b"-._~/"
        ):
            parts.append(chr(b))
        else:
            parts.append("%%%02X" % b)
    return "".join(parts)


def _socket_get(ctx, gateway, path, headers):
    host, port = _split(gateway)
    extra = ""
    for name in headers:
        extra += "%s: %s\r\n" % (name, headers[name])
    request = (
        "GET %s HTTP/1.0\r\nHost: %s\r\n%sConnection: close\r\n\r\n"
        % (_quote_path(path), host, extra)
    ).encode("utf-8")
    return _finish(ctx, host, port, request)


def _socket_save(ctx, gateway, path, headers, dest, progress=None):
    host, port = _split(gateway)
    extra = ""
    for name in headers:
        extra += "%s: %s\r\n" % (name, headers[name])
    request = (
        "GET %s HTTP/1.0\r\nHost: %s\r\n%sConnection: close\r\n\r\n"
        % (_quote_path(path), host, extra)
    ).encode("utf-8")
    return _save(ctx, host, port, request, dest, progress)


def _length(head):
    found = _length_or_none(head)
    if found is None:
        return 0
    return found


def _length_or_none(head):
    for line in head.split(b"\r\n"):
        if line.lower().startswith(b"content-length:"):
            try:
                return int(line.split(b":", 1)[1].strip())
            except ValueError:
                return None
    return None


def _header_value(head, name):
    want = name.lower().encode("ascii")
    for line in head.split(b"\r\n"):
        if line.lower().startswith(want + b":"):
            return line.split(b":", 1)[1].strip()
    return b""


class TlsSession:
    """One TLS socket to the gateway. Reused across Lights requests."""

    def __init__(self, gateway, ssl_module=None, opener=None):
        self.gateway = gateway
        self._ssl_module = ssl_module
        self._opener = opener
        self._sock = None
        self._secured = None

    def close(self):
        secured = self._secured
        sock = self._sock
        self._secured = None
        self._sock = None
        if secured is not None:
            try:
                secured.close()
            except Exception:
                pass
        elif sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    def request(self, method, path, headers=None, body=None):
        """Send one HTTP/1.1 request. Reconnect once if the socket dropped."""
        try:
            return self._once(method, path, headers, body)
        except OSError:
            self.close()
            return self._once(method, path, headers, body)

    def _connect(self):
        if self._secured is not None:
            return self._secured
        if self._opener is not None:
            self._secured = self._opener(self.gateway)
            return self._secured
        import socket
        ssl_module = self._ssl_module
        if ssl_module is None:
            import ssl as ssl_module
        ctx = context(ssl_module)
        host, port = _split(self.gateway)
        family, kind, proto, _canon, addr = socket.getaddrinfo(host, port)[0]
        sock = socket.socket(family, kind, proto)
        sock.settimeout(8)
        self._sock = sock
        sock.connect(addr)
        self._secured = ctx.wrap_socket(sock, server_hostname=host)
        return self._secured

    def _once(self, method, path, headers, body):
        secured = self._connect()
        host, _port = _split(self.gateway)
        extra = ""
        for name in headers or {}:
            extra += "%s: %s\r\n" % (name, headers[name])
        raw = b""
        if body is not None:
            raw = body.encode("utf-8") if isinstance(body, str) else body
        request = (
            "%s %s HTTP/1.1\r\nHost: %s\r\n%sConnection: keep-alive\r\n"
            % (method, _quote_path(path), host, extra)
        )
        if method == "POST" or raw:
            request += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(raw)
        request = request.encode("utf-8") + b"\r\n" + raw
        secured.write(request)
        status, payload, close = _read_keepalive(secured)
        if close:
            self.close()
        return status, payload


def _readline(secured):
    """Read one header line. MicroPython read(n) waits for n bytes or EOF."""
    readline = getattr(secured, "readline", None)
    if readline is not None:
        line = readline()
        if line is None:
            return b""
        return line
    buf = b""
    while True:
        part = secured.read(1)
        if not part:
            return buf
        buf += part
        if buf.endswith(b"\n"):
            return buf
        if len(buf) > 8192:
            raise OSError("headers")


def _read_exact(secured, count, already):
    payload = already
    while len(payload) < count:
        part = secured.read(count - len(payload))
        if not part:
            raise OSError("short")
        payload += part
    if len(payload) > count:
        payload = payload[:count]
    return payload


def _read_keepalive(secured):
    line = _readline(secured)
    if not line:
        raise OSError("empty")
    lines = [line.rstrip(b"\r\n")]
    total = len(line)
    count = 1
    while True:
        hline = _readline(secured)
        if not hline or hline == b"\r\n" or hline == b"\n":
            if not hline:
                raise OSError("empty")
            break
        count += 1
        total += len(hline)
        if count > 64 or total > 8192:
            raise OSError("headers")
        lines.append(hline.rstrip(b"\r\n"))
    head = b"\r\n".join(lines)
    status_line = lines[0]
    if not status_line:
        raise OSError("empty")
    status = int(status_line.split(b" ")[1])
    length = _length_or_none(head)
    conn = _header_value(head, "connection").lower()
    close = conn == b"close" or length is None
    if length is None:
        chunks = []
        while True:
            part = secured.read(1024)
            if not part:
                break
            chunks.append(part)
        payload = b"".join(chunks)
        close = True
    elif length == 0:
        payload = b""
    else:
        payload = _read_exact(secured, length, b"")
    return status, payload, close


def _save(ctx, host, port, request, dest, progress=None):
    """Stream a response body to dest. A failed status leaves no file."""
    import os
    import socket
    family, kind, proto, _canon, addr = socket.getaddrinfo(host, port)[0]
    sock = socket.socket(family, kind, proto)
    sock.settimeout(20)
    secured = None
    handle = None
    tmp = dest + ".tmp"
    status = 0
    try:
        sock.connect(addr)
        secured = ctx.wrap_socket(sock, server_hostname=host)
        secured.write(request)
        buf = b""
        while b"\r\n\r\n" not in buf:
            part = secured.read(1024)
            if not part:
                return status
            buf += part
        head, _, rest = buf.partition(b"\r\n\r\n")
        status = int(head.split(b"\r\n", 1)[0].split(b" ")[1])
        if status != 200:
            return status
        total = _length(head)
        stash = bytearray(_SAVE_CHUNK)
        view = memoryview(stash)
        used = len(rest)
        stash[:used] = rest
        got = used
        handle = open(tmp, "wb")
        if progress is not None:
            progress(0, total)
        while True:
            # Read straight into the stash. No new buffer per read.
            n = secured.readinto(view[used:])
            if not n:
                break
            used += n
            got += n
            if used == _SAVE_CHUNK:
                handle.write(stash)
                used = 0
                if progress is not None:
                    progress(got, total)
        if used:
            handle.write(view[:used])
            if progress is not None:
                progress(got, total)
        handle.close()
        handle = None
        if total and got != total:
            raise OSError("short")
        os.rename(tmp, dest)
    finally:
        if handle is not None:
            handle.close()
        if secured is not None:
            secured.close()
        else:
            sock.close()
        try:
            os.remove(tmp)
        except OSError:
            pass
    return status


def tls_post_file(gateway, path, src, headers=None, ssl_module=None):
    """POST a file in small reads. Returns the status. The file is not held in RAM."""
    if ssl_module is None:
        import ssl as ssl_module
    ctx = context(ssl_module)
    return _socket_post_file(ctx, gateway, path, src, headers or {})


def _socket_post_file(ctx, gateway, path, src, headers):
    import os
    host, port = _split(gateway)
    size = os.stat(src)[6]
    extra = ""
    for name in headers:
        extra += "%s: %s\r\n" % (name, headers[name])
    head = (
        "POST %s HTTP/1.0\r\nHost: %s\r\n%sContent-Type: text/plain\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
        % (_quote_path(path), host, extra, size)
    ).encode("utf-8")
    return _send_file(ctx, host, port, head, src)


def _send_file(ctx, host, port, head, src):
    import socket
    family, kind, proto, _canon, addr = socket.getaddrinfo(host, port)[0]
    sock = socket.socket(family, kind, proto)
    sock.settimeout(20)
    secured = None
    handle = None
    buf = bytearray(512)
    view = memoryview(buf)
    try:
        sock.connect(addr)
        secured = ctx.wrap_socket(sock, server_hostname=host)
        secured.write(head)
        handle = open(src, "rb")
        while True:
            n = handle.readinto(view)
            if not n:
                break
            secured.write(view[:n])
        handle.close()
        handle = None
        data = b""
        while b"\r\n" not in data and len(data) < 256:
            part = secured.read(64)
            if not part:
                break
            data += part
    finally:
        if handle is not None:
            handle.close()
        if secured is not None:
            secured.close()
        else:
            sock.close()
    line = data.split(b"\r\n", 1)[0]
    return int(line.split(b" ")[1])


def _socket_post(ctx, gateway, path, body, headers=None):
    host, port = _split(gateway)
    raw = body.encode("utf-8") if isinstance(body, str) else body
    extra = ""
    for name in headers or {}:
        extra += "%s: %s\r\n" % (name, headers[name])
    request = (
        "POST %s HTTP/1.0\r\nHost: %s\r\n%sContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
        % (path, host, extra, len(raw))
    ).encode("utf-8") + raw
    return _finish(ctx, host, port, request)


def _finish(ctx, host, port, request):
    import socket
    # connect((name, port)) raises ValueError on this port. Use the
    # address getaddrinfo already resolved.
    family, kind, proto, _canon, addr = socket.getaddrinfo(host, port)[0]
    sock = socket.socket(family, kind, proto)
    sock.settimeout(20)
    secured = None
    try:
        sock.connect(addr)
        secured = ctx.wrap_socket(sock, server_hostname=host)
        secured.write(request)
        chunks = []
        while True:
            part = secured.read(1024)
            if not part:
                break
            chunks.append(part)
    finally:
        if secured is not None:
            secured.close()
        else:
            sock.close()
    data = b"".join(chunks)
    head, _, payload = data.partition(b"\r\n\r\n")
    line = head.split(b"\r\n", 1)[0]
    status = int(line.split(b" ")[1])
    return status, payload
