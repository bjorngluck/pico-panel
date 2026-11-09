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


class TcpTransport:
    """One JSON object per line. Bounded read and write."""

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self._sock = None

    def request(self, payload):
        line = json.dumps(payload).encode() + b"\n"
        if len(line) > MAX_LINE:
            raise ValueError("request line too long")
        if self._sock is None:
            self._sock = socket.create_connection((self.host, self.port), 3)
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
