"""Bridge client. Sends panel_id, action_id, counter, and an HMAC. Never the key."""

import json

from firmware.sources.base import DataSource
from firmware.sources.hmacutil import hmac_sha256, to_hex

MAX_LINE = 1024


def _mem_free():
    try:
        import gc
    except ImportError:
        return -1
    fn = getattr(gc, "mem_free", None)
    if fn is None:
        return -1
    return fn()


def _read_text(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def _read_bytes(path):
    handle = open(path, "rb")
    try:
        return handle.read()
    finally:
        handle.close()


def load_bridge_tls(path):
    """Read bridge_host, bridge_port and bridge_ca_file from a site.local file.

    The CA file is a public root or the throwaway bench CA. The hostname
    check uses bridge_host, which must match the certificate.
    """
    cfg = {}
    text = _read_text(path)
    for line in text.split("\n"):
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, val = item.split("=", 1)
        cfg[key.strip()] = val.strip()
    host = cfg.get("bridge_host") or ""
    ca_file = cfg.get("bridge_ca_file") or ""
    port_text = cfg.get("bridge_port") or "8443"
    if not host or not ca_file:
        raise ValueError("site.local needs bridge_host and bridge_ca_file")
    if "://" in host:
        raise ValueError("bridge_host is a DNS name")
    return host, int(port_text), ca_file


def _send_all(sock, data):
    sent = 0
    length = len(data)
    while sent < length:
        wrote = sock.send(data[sent:])
        if not wrote:
            raise OSError("send")
        sent += wrote


class TcpTransport:
    """One JSON object per line over TLS. Bounded read and write.

    ca_file is required. The certificate is checked against that CA and
    server_hostname (bridge_host from site.local). There is no plaintext
    or CERT_NONE fallback.
    """

    def __init__(
        self,
        host,
        port,
        ca_file=None,
        server_hostname=None,
        socket_mod=None,
        ssl_mod=None,
        timeout=5,
    ):
        self.host = host
        self.port = port
        self.ca_file = ca_file
        self.server_hostname = server_hostname or host
        self.socket_mod = socket_mod
        self.ssl_mod = ssl_mod
        self.timeout = timeout
        self._sock = None

    def _drop(self):
        sock = self._sock
        self._sock = None
        if sock is None:
            return
        try:
            sock.close()
        except Exception:
            pass

    def _open(self):
        if not self.ca_file:
            raise ValueError("bridge CA file is required")
        socket_mod = self.socket_mod
        ssl_mod = self.ssl_mod
        if socket_mod is None:
            import socket as socket_mod
        if ssl_mod is None:
            import ssl as ssl_mod

        ca_pem = _read_bytes(self.ca_file)
        if not ca_pem:
            raise ValueError("bridge CA file is empty")
        ctx = ssl_mod.SSLContext(ssl_mod.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl_mod.CERT_REQUIRED
        try:
            ctx.load_verify_locations(cadata=ca_pem)
        except Exception:
            # CPython wants PEM as text. MicroPython accepts the file bytes.
            ctx.load_verify_locations(cadata=ca_pem.decode())
        sock = socket_mod.socket()
        wrapped = None
        try:
            sock.settimeout(self.timeout)
            addr = socket_mod.getaddrinfo(self.host, self.port)[0][-1]
            sock.connect(addr)
            wrapped = ctx.wrap_socket(sock, server_hostname=self.server_hostname)
            return wrapped
        except Exception:
            if wrapped is not None:
                try:
                    wrapped.close()
                except Exception:
                    pass
            try:
                sock.close()
            except Exception:
                pass
            raise

    def request(self, payload):
        line = json.dumps(payload).encode() + b"\n"
        if len(line) > MAX_LINE:
            raise ValueError("request line too long")
        try:
            if self._sock is None:
                self._sock = self._open()
            _send_all(self._sock, line)
            buf = b""
            while b"\n" not in buf:
                chunk = self._sock.recv(128)
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_LINE:
                    raise ValueError("reply line too long")
            if b"\n" not in buf:
                raise OSError("reply closed")
            text, _sep, _rest = buf.partition(b"\n")
            return json.loads(text.decode())
        except Exception:
            self._drop()
            raise


class BridgeClient(DataSource):
    def __init__(self, panel_id, key, counter, transport, mem_free_fn=None):
        self.panel_id = panel_id
        self._key = key
        self.counter = counter
        self.transport = transport
        self.mem_free_fn = mem_free_fn or _mem_free
        self.allowed = set()
        self.id_list = []
        self.callbacks = []
        self.peak_mem_free = None

    def _sample_mem(self):
        value = self.mem_free_fn()
        if self.peak_mem_free is None or value < self.peak_mem_free:
            self.peak_mem_free = value
        return value

    def _sign(self, action_id, counter):
        message = ("%s|%s|%s" % (self.panel_id, action_id, counter)).encode()
        return to_hex(hmac_sha256(self._key, message))

    def pair(self, secret):
        """Send the one-time pairing secret. Returns (panel_id, key_line)."""
        from firmware.sources.keyfile import parse_key_line

        if self.transport is None:
            raise ValueError("pair fail")
        payload = {"op": "pair", "secret": secret}
        reply = self.transport.request(payload)
        if not isinstance(reply, dict) or reply.get("ok") is not True:
            raise ValueError("pair fail")
        panel_id = reply.get("panel_id")
        key_line = reply.get("key")
        if not isinstance(panel_id, str) or not isinstance(key_line, str):
            raise ValueError("pair fail")
        try:
            got_id, _key = parse_key_line(key_line)
        except ValueError:
            raise ValueError("pair fail")
        if got_id != panel_id:
            raise ValueError("pair fail")
        return panel_id, key_line.strip()

    def subscribe(self, ids, cb):
        clean = []
        for entity_id in ids:
            if entity_id not in clean:
                clean.append(entity_id)
        self.allowed = set(clean)
        self.id_list = list(clean)
        self.callbacks.append(cb)
        joined = ",".join(clean)
        message = ("%s|subscribe|%s" % (self.panel_id, joined)).encode()
        payload = {
            "op": "subscribe",
            "panel_id": self.panel_id,
            "ids": clean,
            "sig": to_hex(hmac_sha256(self._key, message)),
        }
        if self.transport is None:
            return
        reply = self.transport.request(payload)
        if isinstance(reply, dict):
            for item in reply.get("states") or []:
                self._deliver_item(item)

    def refresh(self):
        """Re-send subscribe with the current ids. Does not add a callback."""
        if self.transport is None or not self.allowed:
            return
        clean = list(self.id_list)
        joined = ",".join(clean)
        message = ("%s|subscribe|%s" % (self.panel_id, joined)).encode()
        payload = {
            "op": "subscribe",
            "panel_id": self.panel_id,
            "ids": clean,
            "sig": to_hex(hmac_sha256(self._key, message)),
        }
        reply = self.transport.request(payload)
        if isinstance(reply, dict):
            for item in reply.get("states") or []:
                self._deliver_item(item)

    def _deliver_item(self, item):
        if not isinstance(item, dict):
            return
        entity_id = item.get("id")
        if entity_id not in self.allowed:
            return
        state = {"value": item.get("value")}
        if "brightness" in item:
            state["brightness"] = item.get("brightness")
        if item.get("name"):
            state["name"] = item.get("name")
        for cb in self.callbacks:
            cb(entity_id, state)

    def _deliver(self, entity_id, value):
        self._deliver_item({"id": entity_id, "value": value})

    def handle_state(self, entity_id, value):
        self._deliver(entity_id, value)

    def call(self, action_id):
        self._sample_mem()
        if getattr(self.counter, "corrupt", False):
            return {"ok": False, "error": "corrupt_counter"}
        counter = self.counter.take()
        self._sample_mem()
        if counter is None:
            if getattr(self.counter, "corrupt", False):
                return {"ok": False, "error": "corrupt_counter"}
            return {"ok": False, "error": "blocked_low_battery"}
        payload = {
            "panel_id": self.panel_id,
            "action_id": action_id,
            "counter": counter,
            "sig": self._sign(action_id, counter),
        }
        # The key bytes are an input to the HMAC only. They are not a field.
        reply = self.transport.request(payload)
        self._sample_mem()
        return reply

    def status(self):
        name = self.counter.status_name()
        return {"state": name}
