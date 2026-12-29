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
    for line in head.split(b"\r\n"):
        if line.lower().startswith(b"content-length:"):
            try:
                return int(line.split(b":", 1)[1].strip())
            except ValueError:
                return 0
    return 0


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
