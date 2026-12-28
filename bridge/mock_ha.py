"""Mock Home Assistant WebSocket. Tests only. No token leaves this process."""

from __future__ import annotations

import json
import socket
import threading

from bridge.tlsutil import server_context
from bridge.ws import Conn, read_text, send_text, server_handshake


class MockHa:
    def __init__(self, token, states):
        self.token = token
        self.states = {key: dict(value) for key, value in states.items()}
        self.calls = []
        self._sock = None
        self._thread = None
        self._stop = threading.Event()
        self.port = None

    def start(self, cert, key, host="127.0.0.1"):
        ctx = server_context(cert, key)
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        raw.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        raw.bind((host, 0))
        raw.listen(4)
        raw.settimeout(0.2)
        self.port = raw.getsockname()[1]
        self._sock = raw

        def run():
            while not self._stop.is_set():
                try:
                    conn, _addr = raw.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                try:
                    tls = ctx.wrap_socket(conn, server_side=True)
                    self._session(Conn(tls))
                except Exception:
                    pass
                finally:
                    try:
                        conn.close()
                    except OSError:
                        pass

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        return self.port

    def stop(self):
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass

    def _session(self, conn):
        server_handshake(conn)
        send_text(
            conn,
            json.dumps({"type": "auth_required", "ha_version": "2026.1.0"}),
            mask=False,
        )
        auth = json.loads(read_text(conn))
        if auth.get("type") != "auth" or auth.get("access_token") != self.token:
            send_text(
                conn,
                json.dumps({"type": "auth_invalid", "message": "invalid"}),
                mask=False,
            )
            return
        send_text(
            conn,
            json.dumps({"type": "auth_ok", "ha_version": "2026.1.0"}),
            mask=False,
        )
        while True:
            msg = json.loads(read_text(conn))
            kind = msg.get("type")
            if kind == "subscribe_entities":
                self._subscribe(conn, msg)
            elif kind == "call_service":
                self._call(conn, msg)
            else:
                send_text(
                    conn,
                    json.dumps(
                        {
                            "id": msg.get("id"),
                            "type": "result",
                            "success": False,
                        }
                    ),
                    mask=False,
                )

    def _subscribe(self, conn, msg):
        send_text(
            conn,
            json.dumps({"id": msg.get("id"), "type": "result", "success": True}),
            mask=False,
        )
        added = {}
        for entity_id in msg.get("entity_ids") or []:
            state = self.states.get(entity_id)
            if state is None:
                continue
            attrs = {"brightness": state.get("brightness")}
            if state.get("friendly_name"):
                attrs["friendly_name"] = state.get("friendly_name")
            added[entity_id] = {
                "s": state.get("state"),
                "a": attrs,
            }
        send_text(
            conn,
            json.dumps({"type": "event", "event": {"a": added}}),
            mask=False,
        )

    def _call(self, conn, msg):
        domain = msg.get("domain")
        service = msg.get("service")
        target = ((msg.get("target") or {}).get("entity_id"))
        data = msg.get("service_data") or {}
        self.calls.append(
            {
                "domain": domain,
                "service": service,
                "target": target,
                "data": dict(data),
            }
        )
        state = self.states.setdefault(target, {"state": "off", "brightness": None})
        if domain == "light" and service == "toggle":
            state["state"] = "off" if state.get("state") == "on" else "on"
        elif domain == "light" and service == "turn_on":
            state["state"] = "on"
            if "brightness" in data:
                state["brightness"] = data["brightness"]
        send_text(
            conn,
            json.dumps({"id": msg.get("id"), "type": "result", "success": True}),
            mask=False,
        )
