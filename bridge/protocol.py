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
import secrets

from bridge.files import atomic_write
from bridge.keys import clear_secret_file, format_key_line, write_key_file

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
    def __init__(
        self,
        keys,
        policy,
        counters,
        source,
        ota=None,
        pair_secret=None,
        pair_secret_file=None,
        panel_key_file=None,
        pair_panel_id=None,
    ):
        self.keys = keys
        self.policy = policy
        self.counters = counters
        self.source = source
        self.ota = ota
        self.pair_secret = pair_secret or None
        self.pair_secret_file = pair_secret_file
        self.panel_key_file = panel_key_file
        self.pair_panel_id = pair_panel_id

    def handle(self, msg):
        if not isinstance(msg, dict):
            return {"ok": False, "error": "bad_sig"}
        op = msg.get("op")
        if op == "pair":
            return self._pair(msg)
        if op == "subscribe":
            return self._subscribe(msg)
        if op == "ota_manifest":
            return self._ota_manifest(msg)
        if op == "ota_chunk":
            return self._ota_chunk(msg)
        return self._call(msg)

    def _secret_matches(self, given):
        expect = self.pair_secret
        if not expect or not isinstance(given, str):
            return False
        left = given.encode("utf-8")
        right = expect.encode("utf-8")
        if len(left) != len(right):
            hmac.compare_digest(right, right)
            return False
        return hmac.compare_digest(left, right)

    def _pick_panel_id(self, requested):
        if isinstance(requested, str) and requested in self.policy:
            return requested
        configured = self.pair_panel_id
        if isinstance(configured, str) and configured in self.policy:
            return configured
        unpaired = [panel_id for panel_id in self.policy if panel_id not in self.keys]
        if unpaired:
            return unpaired[0]
        if len(self.policy) == 1:
            return next(iter(self.policy))
        return None

    def _consume_pair_secret(self):
        self.pair_secret = None
        path = self.pair_secret_file
        if not path:
            return
        clear_secret_file(path)

    def _pair(self, msg):
        if not self.pair_secret:
            return {"ok": False, "error": "pairing_closed"}
        if not self._secret_matches(msg.get("secret")):
            return {"ok": False, "error": "invalid_secret"}
        panel_id = self._pick_panel_id(msg.get("panel_id"))
        if panel_id is None or not self.panel_key_file:
            return {"ok": False, "error": "pairing_closed"}
        minted = secrets.token_hex(32)
        key = bytes.fromhex(minted)
        line = format_key_line(panel_id, key)
        updated = {}
        for existing_id in self.keys:
            updated[existing_id] = self.keys[existing_id]
        updated[panel_id] = key
        write_key_file(self.panel_key_file, updated)
        self.keys[panel_id] = key
        self._consume_pair_secret()
        return {"ok": True, "op": "pair", "panel_id": panel_id, "key": line}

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
