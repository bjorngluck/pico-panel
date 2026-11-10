"""Bridge client. Sends panel_id, action_id, counter, and an HMAC. Never the key."""

from __future__ import annotations

import json
import socket

from spikes.sources.base import DataSource
from spikes.sources.hmacutil import hmac_sha256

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


def load_bridge_tls(path):
    """Read bridge_host, bridge_port and bridge_ca_file from a site.local file.

    The CA file is a public root or the throwaway bench CA. The hostname
    check uses bridge_host, which must match the certificate.
    """
    cfg = {}
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            text = line.strip()
            if not text or text.startswith("#") or "=" not in text:
                continue
            key, val = text.split("=", 1)
            cfg[key.strip()] = val.strip()
    host = cfg.get("bridge_host") or ""
    ca_file = cfg.get("bridge_ca_file") or ""
    port_text = cfg.get("bridge_port") or "8443"
    if not host or not ca_file:
        raise ValueError("site.local needs bridge_host and bridge_ca_file")
    if "://" in host:
        raise ValueError("bridge_host is a DNS name")
    return host, int(port_text), ca_file


class TcpTransport:
    """One JSON object per line over TLS. Bounded read and write.

    ca_file is required. The certificate is checked against that CA and
    server_hostname (bridge_host from site.local).
    """

    def __init__(self, host, port, ca_file=None, server_hostname=None):
        self.host = host
        self.port = port
        self.ca_file = ca_file
        self.server_hostname = server_hostname or host
        self._sock = None

    def _open(self):
        if not self.ca_file:
            raise ValueError("bridge CA file is required")
        import ssl

        raw = socket.create_connection((self.host, self.port), 3)
        raw.settimeout(5)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_verify_locations(cafile=self.ca_file)
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        try:
            return ctx.wrap_socket(raw, server_hostname=self.server_hostname)
        except Exception:
            raw.close()
            raise

    def request(self, payload):
        line = json.dumps(payload).encode() + b"\n"
        if len(line) > MAX_LINE:
            raise ValueError("request line too long")
        if self._sock is None:
            self._sock = self._open()
        self._sock.sendall(line)
        buf = b""
        while b"\n" not in buf:
            chunk = self._sock.recv(128)
            if not chunk:
                break
            buf += chunk
            if len(buf) > MAX_LINE:
                raise ValueError("reply line too long")
        text, _sep, _rest = buf.partition(b"\n")
        return json.loads(text.decode())


class BridgeClient(DataSource):
    def __init__(self, panel_id, key, counter, transport, mem_free_fn=None):
        self.panel_id = panel_id
        self._key = key
        self.counter = counter
        self.transport = transport
        self.mem_free_fn = mem_free_fn or _mem_free
        self.allowed = set()
        self.callbacks = []
        self.peak_mem_free = None

    def _sample_mem(self):
        value = self.mem_free_fn()
        if self.peak_mem_free is None or value < self.peak_mem_free:
            self.peak_mem_free = value
        return value

    def _sign(self, action_id, counter):
        message = ("%s|%s|%s" % (self.panel_id, action_id, counter)).encode()
        return hmac_sha256(self._key, message).hex()

    def subscribe(self, ids, cb):
        clean = []
        for entity_id in ids:
            if entity_id not in clean:
                clean.append(entity_id)
        self.allowed = set(clean)
        self.callbacks.append(cb)
        joined = ",".join(clean)
        message = ("%s|subscribe|%s" % (self.panel_id, joined)).encode()
        payload = {
            "op": "subscribe",
            "panel_id": self.panel_id,
            "ids": clean,
            "sig": hmac_sha256(self._key, message).hex(),
        }
        if self.transport is None:
            return
        reply = self.transport.request(payload)
        if isinstance(reply, dict):
            for item in reply.get("states") or []:
                self._deliver(item.get("id"), item.get("value"))

    def _deliver(self, entity_id, value):
        if entity_id not in self.allowed:
            return
        state = {"value": value}
        for cb in self.callbacks:
            cb(entity_id, state)

    def handle_state(self, entity_id, value):
        self._deliver(entity_id, value)

    def call(self, action_id):
        self._sample_mem()
        counter = self.counter.take()
        self._sample_mem()
        if counter is None:
            print("INFO bridge_call peak_mem_free=%s" % self.peak_mem_free)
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
        print("INFO bridge_call peak_mem_free=%s" % self.peak_mem_free)
        return reply

    def status(self):
        if self.counter.blocked:
            return {"state": "blocked_low_battery"}
        return {"state": "ok"}
