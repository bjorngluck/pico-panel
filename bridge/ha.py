"""Home Assistant WebSocket client behind DataSource.

Auth, then subscribe_entities. call(action_id) looks up the allow-list and
sends one fixed service. The panel does not choose the target.
"""

from __future__ import annotations

import json
import socket
from urllib.parse import urlsplit

from bridge.datasource import DataSource
from bridge.ws import Conn, client_handshake, read_text, send_text


class HaClient(DataSource):
    def __init__(self, url, token, read_allow, actions, ssl_context, connect_host=None):
        self.url = url
        self.token = token
        self.read_allow = set(read_allow)
        self.actions = actions
        self.ssl_context = ssl_context
        self.connect_host = connect_host
        self._conn = None
        self._next = 1
        self._raw = None

    def _id(self):
        value = self._next
        self._next += 1
        return value

    def connect(self):
        parsed = urlsplit(self.url)
        host = parsed.hostname
        port = parsed.port or 443
        path = parsed.path or "/api/websocket"
        dial = self.connect_host or host
        raw = socket.create_connection((dial, port), 5)
        raw.settimeout(5)
        self._raw = raw
        try:
            sock = self.ssl_context.wrap_socket(raw, server_hostname=host)
        except Exception:
            raw.close()
            raise
        self._conn = Conn(sock)
        client_handshake(self._conn, host, path)
        hello = json.loads(read_text(self._conn))
        if hello.get("type") != "auth_required":
            raise ConnectionError("auth")
        send_text(
            self._conn,
            json.dumps({"type": "auth", "access_token": self.token}),
            mask=True,
        )
        reply = json.loads(read_text(self._conn))
        if reply.get("type") != "auth_ok":
            raise ConnectionError("auth failed")

    def close(self):
        if self._raw is not None:
            try:
                self._raw.close()
            except OSError:
                pass
            self._raw = None
            self._conn = None

    def subscribe(self, ids, cb):
        allowed = []
        for entity_id in ids:
            if entity_id in self.read_allow and entity_id not in allowed:
                allowed.append(entity_id)
        if self._conn is None:
            return allowed
        send_text(
            self._conn,
            json.dumps(
                {
                    "id": self._id(),
                    "type": "subscribe_entities",
                    "entity_ids": allowed,
                }
            ),
            mask=True,
        )
        result = json.loads(read_text(self._conn))
        if result.get("type") != "result" or not result.get("success"):
            raise ConnectionError("subscribe")
        event = json.loads(read_text(self._conn))
        added = (event.get("event") or {}).get("a") or {}
        for entity_id in allowed:
            body = added.get(entity_id) or {}
            state = body.get("s")
            attrs = body.get("a") or {}
            payload = {"value": state, "brightness": attrs.get("brightness")}
            name = attrs.get("friendly_name")
            if name:
                payload["name"] = name
            cb(entity_id, payload)
        return allowed

    def call(self, action_id):
        spec = self.actions.get(action_id)
        if spec is None:
            return {"ok": False, "error": "unknown_action"}
        domain, service = spec.service.split(".", 1)
        message = {
            "id": self._id(),
            "type": "call_service",
            "domain": domain,
            "service": service,
            "target": {"entity_id": spec.target},
        }
        if spec.brightness is not None:
            message["service_data"] = {"brightness": spec.brightness}
        send_text(self._conn, json.dumps(message), mask=True)
        result = json.loads(read_text(self._conn))
        if result.get("type") == "result" and result.get("success"):
            return {"ok": True}
        return {"ok": False, "error": "upstream"}

    def status(self):
        if self._conn is None:
            return {"state": "down"}
        return {"state": "ok"}
