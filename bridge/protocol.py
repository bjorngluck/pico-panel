"""Panel protocol. HMAC-SHA256 over panel_id, action_id and counter.

The signature is compared with hmac.compare_digest. The last accepted
counter for each panel is stored with an atomic replace. Subscribe checks
panel_id and drops ids that are not on that panel's read allow-list.
"""

from __future__ import annotations

import hashlib
import hmac
import json

from bridge.files import atomic_write

MAX_LINE = 1024


def sign(key, message):
    return hmac.new(key, message, hashlib.sha256).digest()


def sig_ok(key, message, sig_hex):
    if not isinstance(sig_hex, str):
        return False
    try:
        got = bytes.fromhex(sig_hex)
    except ValueError:
        return False
    expect = sign(key, message)
    return hmac.compare_digest(got, expect)


class CounterLog:
    """Last accepted counter per panel. A restart still rejects a replay."""

    def __init__(self, path):
        self.path = path
        self.last = self._load()

    def _load(self):
        try:
            with open(self.path, "rb") as handle:
                raw = handle.read()
        except OSError:
            return {}
        if not raw:
            return {}
        data = json.loads(raw.decode("utf-8"))
        return {str(key): int(value) for key, value in data.items()}

    def _save(self):
        atomic_write(self.path, json.dumps(self.last).encode("utf-8"))

    def accept(self, panel_id, counter):
        last = self.last.get(panel_id)
        if last is not None and counter <= last:
            return False
        self.last[panel_id] = counter
        self._save()
        return True


class PanelProtocol:
    def __init__(self, keys, policy, counters, source):
        self.keys = keys
        self.policy = policy
        self.counters = counters
        self.source = source

    def handle(self, msg):
        if not isinstance(msg, dict):
            return {"ok": False, "error": "bad_sig"}
        if msg.get("op") == "subscribe":
            return self._subscribe(msg)
        return self._call(msg)

    def _call(self, msg):
        panel_id = msg.get("panel_id")
        action_id = msg.get("action_id")
        counter = msg.get("counter")
        sig = msg.get("sig")
        if not isinstance(panel_id, str) or not isinstance(action_id, str):
            return {"ok": False, "error": "bad_sig"}
        if not isinstance(counter, int) or isinstance(counter, bool):
            return {"ok": False, "error": "bad_sig"}
        key = self.keys.get(panel_id)
        policy = self.policy.get(panel_id)
        if key is None or policy is None:
            return {"ok": False, "error": "bad_sig"}
        message = ("%s|%s|%s" % (panel_id, action_id, counter)).encode("utf-8")
        if not sig_ok(key, message, sig):
            return {"ok": False, "error": "bad_sig"}
        if action_id not in policy.actions:
            return {"ok": False, "error": "unknown_action"}
        if not self.counters.accept(panel_id, counter):
            return {"ok": False, "error": "replay"}
        result = self.source.call(action_id)
        if not isinstance(result, dict):
            return {"ok": False, "error": "upstream"}
        return result

    def _subscribe(self, msg):
        panel_id = msg.get("panel_id")
        ids = msg.get("ids")
        sig = msg.get("sig")
        if not isinstance(panel_id, str) or not isinstance(ids, list):
            return {"ok": False, "error": "bad_sig"}
        key = self.keys.get(panel_id)
        policy = self.policy.get(panel_id)
        if key is None or policy is None:
            return {"ok": False, "error": "unknown_panel"}
        if any(not isinstance(item, str) for item in ids):
            return {"ok": False, "error": "bad_sig"}
        joined = ",".join(ids)
        message = ("%s|subscribe|%s" % (panel_id, joined)).encode("utf-8")
        if not sig_ok(key, message, sig):
            return {"ok": False, "error": "bad_sig"}
        allowed = [item for item in ids if item in policy.read]
        states = []

        def collect(entity_id, state):
            if entity_id in allowed:
                states.append({"id": entity_id, "value": state.get("value")})

        self.source.subscribe(allowed, collect)
        return {"ok": True, "ids": allowed, "states": states}
