"""Panel protocol. HMAC-SHA256 over panel_id, action_id and counter.

The signature is compared with hmac.compare_digest. The last accepted
counter for each panel is stored with an atomic replace. Subscribe checks
panel_id and drops ids that are not on that panel's read allow-list.
"""

from __future__ import annotations

import base64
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
    def __init__(self, keys, policy, counters, source, ota=None):
        self.keys = keys
        self.policy = policy
        self.counters = counters
        self.source = source
        self.ota = ota

    def handle(self, msg):
        if not isinstance(msg, dict):
            return {"ok": False, "error": "bad_sig"}
        op = msg.get("op")
        if op == "subscribe":
            return self._subscribe(msg)
        if op == "ota_manifest":
            return self._ota_manifest(msg)
        if op == "ota_chunk":
            return self._ota_chunk(msg)
        return self._call(msg)

    def _ota_auth(self, msg, message):
        panel_id = msg.get("panel_id")
        sig = msg.get("sig")
        if not isinstance(panel_id, str):
            return None, {"ok": False, "error": "bad_sig"}
        key = self.keys.get(panel_id)
        policy = self.policy.get(panel_id)
        if key is None or policy is None:
            return None, {"ok": False, "error": "bad_sig"}
        if not sig_ok(key, message, sig):
            return None, {"ok": False, "error": "bad_sig"}
        return panel_id, None

    def _ota_manifest(self, msg):
        from bridge.ota import manifest_pages

        page = msg.get("page", 0)
        if not isinstance(page, int) or isinstance(page, bool) or page < 0:
            return {"ok": False, "error": "bad_sig"}
        panel_id = msg.get("panel_id")
        if not isinstance(panel_id, str):
            return {"ok": False, "error": "bad_sig"}
        message = ("%s|ota_manifest|%s" % (panel_id, page)).encode("utf-8")
        _panel, err = self._ota_auth(msg, message)
        if err is not None:
            return err
        if self.ota is None:
            return {"ok": False, "error": "ota_off"}
        pages = manifest_pages(self.ota.manifest())
        if page >= len(pages):
            return {"ok": False, "error": "bad_page"}
        reply = {
            "ok": True,
            "version": self.ota.manifest()["version"],
            "page": page,
            "pages": len(pages),
            "files": pages[page],
        }
        line = json.dumps(reply).encode("utf-8") + b"\n"
        if len(line) > MAX_LINE:
            return {"ok": False, "error": "too_long"}
        return reply

    def _ota_chunk(self, msg):
        path = msg.get("path")
        offset = msg.get("offset")
        panel_id = msg.get("panel_id")
        if not isinstance(panel_id, str) or not isinstance(path, str):
            return {"ok": False, "error": "bad_sig"}
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            return {"ok": False, "error": "bad_sig"}
        message = ("%s|ota_chunk|%s|%s" % (panel_id, path, offset)).encode("utf-8")
        _panel, err = self._ota_auth(msg, message)
        if err is not None:
            return err
        if self.ota is None:
            return {"ok": False, "error": "ota_off"}
        chunk = self.ota.read_chunk(path, offset)
        if chunk is None:
            return {"ok": False, "error": "unknown_file"}
        data, eof = chunk
        reply = {
            "ok": True,
            "path": path,
            "offset": offset,
            "eof": eof,
            "data": base64.b64encode(data).decode("ascii"),
        }
        line = json.dumps(reply).encode("utf-8") + b"\n"
        if len(line) > MAX_LINE:
            return {"ok": False, "error": "too_long"}
        return reply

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
            return {"ok": False, "error": "bad_sig"}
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
                item = {"id": entity_id, "value": state.get("value")}
                if state.get("brightness") is not None:
                    item["brightness"] = state.get("brightness")
                name = state.get("name") or state.get("friendly_name")
                if name:
                    item["name"] = name
                states.append(item)

        self.source.subscribe(allowed, collect)
        return {"ok": True, "ids": allowed, "states": states}
