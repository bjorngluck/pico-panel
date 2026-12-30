"""Gateway Home Assistant lights: X-Code, live state, toggle, and config errors."""

import json
import os
import socket
import ssl
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests", "gateway"))

import gateway.ha as ha
import gateway.server as server
import pki


LIGHTS = [
    {"id": "kitchen", "label": "Kitchen", "entity_id": "light.kitchen"},
    {"id": "fan", "label": "Fan", "entity_id": "switch.fan"},
]


class _FakeHA(BaseHTTPRequestHandler):
    states = {}
    token = "ha-token"
    gets = []
    posts = []

    def log_message(self, fmt, *args):
        del fmt, args

    def _auth(self):
        got = self.headers.get("Authorization", "")
        return got == "Bearer " + self.token

    def do_GET(self):
        _FakeHA.gets.append(self.path)
        if not self._auth():
            self.send_response(401)
            self.end_headers()
            return
        if self.path == "/api/states":
            rows = []
            for entity_id, state in self.states.items():
                rows.append({"entity_id": entity_id, "state": state})
            body = json.dumps(rows).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        prefix = "/api/states/"
        if not self.path.startswith(prefix):
            self.send_response(404)
            self.end_headers()
            return
        entity_id = self.path[len(prefix):]
        state = self.states.get(entity_id)
        if state is None:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps({"entity_id": entity_id, "state": state}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        _FakeHA.posts.append(self.path)
        if not self._auth():
            self.send_response(401)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            self.send_response(400)
            self.end_headers()
            return
        entity_id = str(payload.get("entity_id") or "")
        if entity_id not in self.states:
            self.send_response(404)
            self.end_headers()
            return
        current = self.states[entity_id]
        if self.path.endswith("/turn_on"):
            self.states[entity_id] = "on"
        elif self.path.endswith("/turn_off"):
            self.states[entity_id] = "off"
        else:
            self.states[entity_id] = "off" if current == "on" else "on"
        body = json.dumps([{
            "entity_id": entity_id,
            "state": self.states[entity_id],
        }]).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class HaGatewayTests(unittest.TestCase):
    def test_load_lights_keeps_every_item(self):
        with tempfile.TemporaryDirectory() as tmp:
            items = []
            index = 0
            while index < 7:
                items.append({
                    "id": "light-%d" % (index + 1),
                    "label": "Light %d" % (index + 1),
                    "entity_id": "light.room_%d" % (index + 1),
                })
                index += 1
            with open(os.path.join(tmp, "lights.json"), "w", encoding="utf-8") as handle:
                json.dump(items, handle)
            loaded = ha.load_lights(tmp)
            self.assertEqual(len(loaded), 7)
            self.assertEqual(loaded[6]["id"], "light-7")

    def test_lights_require_code_and_map_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha({
                "light.kitchen": "on",
                "switch.fan": "unavailable",
            })
            gw, port, data = self._start_gateway(tmp, ha_port, LIGHTS)
            try:
                self.assertEqual(self._status(port, "GET", "/lights"), 401)
                self.assertEqual(
                    self._status_headers(port, "GET", "/lights", {"X-Code": "nope"}),
                    401,
                )
                status, body = self._open(
                    port, "GET", "/lights", b"", {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(len(payload), 2)
                self.assertEqual(payload[0]["id"], "kitchen")
                self.assertEqual(payload[0]["label"], "Kitchen")
                self.assertTrue(payload[0]["on"])
                self.assertTrue(payload[0]["available"])
                self.assertIn("stale", payload[0])
                self.assertIn("age_ms", payload[0])
                self.assertEqual(payload[1]["id"], "fan")
                self.assertFalse(payload[1]["on"])
                self.assertFalse(payload[1]["available"])
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()
            del data

    def test_toggle_allow_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha({
                "light.kitchen": "off",
                "switch.fan": "off",
            })
            gw, port, _data = self._start_gateway(tmp, ha_port, LIGHTS)
            try:
                self.assertEqual(
                    self._status(port, "POST", "/lights/kitchen/toggle"), 401)
                status, body = self._open(
                    port, "POST", "/lights/missing/toggle", b"{}",
                    {"X-Code": "mine"})
                self.assertEqual(status, 404)
                self.assertEqual(
                    json.loads(body.decode("utf-8")), {"error": "unknown light"})
                status, body = self._open(
                    port, "POST", "/lights/kitchen/toggle", b"{}",
                    {"X-Code": "mine"})
                self.assertEqual(status, 200)
                kitchen = json.loads(body.decode("utf-8"))
                self.assertEqual(kitchen["id"], "kitchen")
                self.assertTrue(kitchen["on"])
                status, body = self._open(
                    port, "POST", "/lights/fan/toggle", b"{}",
                    {"X-Code": "mine"})
                self.assertEqual(status, 200)
                fan = json.loads(body.decode("utf-8"))
                self.assertEqual(fan["id"], "fan")
                self.assertTrue(fan["on"])
                state_gets = [
                    path for path in _FakeHA.gets
                    if path.startswith("/api/states/")
                ]
                # list_lights is not called here. Each toggle should use the
                # POST body and skip a follow-up GET /api/states.
                self.assertEqual(state_gets, [])
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_toggle_falls_back_to_get_when_post_has_no_state(self):
        calls = []

        def fake_request(ha_cfg, method, path, body=None):
            del ha_cfg, body
            calls.append((method, path))
            if method == "POST":
                return []
            if path == "/api/states/light.kitchen":
                return {"entity_id": "light.kitchen", "state": "on"}
            return None

        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "ha.json"), "w", encoding="utf-8") as handle:
                json.dump({
                    "url": "https://ha.example.invalid:8123",
                    "token": "ha-token",
                    "verify_tls": True,
                }, handle)
            with open(os.path.join(tmp, "lights.json"), "w", encoding="utf-8") as handle:
                json.dump(LIGHTS, handle)
            with mock.patch.object(ha, "_request", side_effect=fake_request):
                result = ha.toggle_light(tmp, "kitchen")
        self.assertTrue(result["on"])
        self.assertEqual(calls[0][0], "POST")
        self.assertIn(("GET", "/api/states/light.kitchen"), calls)

    def test_toggle_skips_get_when_post_includes_state(self):
        calls = []

        def fake_request(ha_cfg, method, path, body=None):
            del ha_cfg, body
            calls.append((method, path))
            if method == "POST":
                return [{"entity_id": "light.kitchen", "state": "on"}]
            raise AssertionError("toggle should not GET state")

        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "ha.json"), "w", encoding="utf-8") as handle:
                json.dump({
                    "url": "https://ha.example.invalid:8123",
                    "token": "ha-token",
                    "verify_tls": True,
                }, handle)
            with open(os.path.join(tmp, "lights.json"), "w", encoding="utf-8") as handle:
                json.dump(LIGHTS, handle)
            with mock.patch.object(ha, "_request", side_effect=fake_request):
                result = ha.toggle_light(tmp, "kitchen")
        self.assertEqual(result["on"], True)
        self.assertEqual(calls, [("POST", "/api/services/light/toggle")])

    def test_want_on_calls_turn_on_without_state_get(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha({"light.kitchen": "off", "switch.fan": "off"})
            gw, port, _data = self._start_gateway(tmp, ha_port, LIGHTS)
            try:
                status, body = self._open(
                    port, "POST", "/lights/kitchen/toggle",
                    b'{"on": true}', {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(payload["on"], True)
                self.assertEqual(payload["id"], "kitchen")
                self.assertTrue(any(path.endswith("/turn_on") for path in _FakeHA.posts))
                self.assertFalse(any(path.endswith("/toggle") for path in _FakeHA.posts))
                self.assertEqual(
                    [path for path in _FakeHA.gets if path.startswith("/api/states/")],
                    [],
                )
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_want_off_calls_turn_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha({"light.kitchen": "on", "switch.fan": "off"})
            gw, port, _data = self._start_gateway(tmp, ha_port, LIGHTS)
            try:
                status, body = self._open(
                    port, "POST", "/lights/kitchen/toggle",
                    b'{"on": false}', {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(payload["on"], False)
                self.assertTrue(any(path.endswith("/turn_off") for path in _FakeHA.posts))
                self.assertEqual(
                    [path for path in _FakeHA.gets if path.startswith("/api/states/")],
                    [],
                )
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_http11_keepalive_serves_two_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            gw, port, _data = self._start_gateway(tmp, None, None)
            try:
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                raw = socket.create_connection(("127.0.0.1", port), 5)
                tls = ctx.wrap_socket(raw)
                try:
                    first = self._keepalive_get(tls, "/status")
                    second = self._keepalive_get(tls, "/status")
                finally:
                    tls.close()
                self.assertEqual(first[0], 200)
                self.assertEqual(second[0], 200)
                self.assertEqual(first[1], b'{"ok": true}')
                self.assertEqual(second[1], b'{"ok": true}')
                self.assertIn(b"keep-alive", first[2].lower())
                self.assertEqual(first[3], len(first[1]))
                self.assertEqual(second[3], len(second[1]))
            finally:
                gw.shutdown()
                gw.server_close()

    def _keepalive_get(self, tls, path):
        req = (
            "GET %s HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Code: mine\r\n"
            "Connection: keep-alive\r\n\r\n" % path
        ).encode("utf-8")
        tls.sendall(req)
        buf = b""
        while b"\r\n\r\n" not in buf:
            part = tls.recv(256)
            if not part:
                break
            buf += part
        head, _, rest = buf.partition(b"\r\n\r\n")
        status = int(head.split(b"\r\n", 1)[0].split(b" ")[1])
        length = None
        conn = b""
        for line in head.split(b"\r\n"):
            low = line.lower()
            if low.startswith(b"content-length:"):
                length = int(line.split(b":", 1)[1].strip())
            if low.startswith(b"connection:"):
                conn = line.split(b":", 1)[1].strip()
        self.assertIsNotNone(length)
        body = rest
        while len(body) < length:
            part = tls.recv(length - len(body))
            if not part:
                break
            body += part
        return status, body[:length], conn, length

    def test_missing_config_is_503(self):
        with tempfile.TemporaryDirectory() as tmp:
            gw, port, _data = self._start_gateway(tmp, None, None)
            try:
                status, body = self._open(
                    port, "GET", "/lights", b"", {"X-Code": "mine"})
                self.assertEqual(status, 503)
                self.assertEqual(
                    json.loads(body.decode("utf-8")),
                    {"error": "lights not configured"})
            finally:
                gw.shutdown()
                gw.server_close()

    def test_get_lights_returns_more_than_five(self):
        with tempfile.TemporaryDirectory() as tmp:
            items = []
            states = {}
            index = 0
            while index < 7:
                entity = "light.room_%d" % (index + 1)
                items.append({
                    "id": "light-%d" % (index + 1),
                    "label": "Light %d" % (index + 1),
                    "entity_id": entity,
                })
                states[entity] = "on" if index % 2 == 0 else "off"
                index += 1
            ha_httpd, ha_port = self._start_ha(states)
            gw, port, _data = self._start_gateway(tmp, ha_port, items)
            try:
                status, body = self._open(
                    port, "GET", "/lights", b"", {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(len(payload), 7)
                self.assertEqual(payload[6]["id"], "light-7")
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def _start_ha(self, states):
        _FakeHA.states = dict(states)
        _FakeHA.gets = []
        _FakeHA.posts = []
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _FakeHA)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1]

    def _start_gateway(self, tmp, ha_port, lights):
        ca_pem, ca_key = pki.make_ca(tmp)
        cert, key = pki.make_cert(tmp, ca_pem, ca_key, "DNS:gateway.example")
        publish = os.path.join(tmp, "publish")
        data = os.path.join(tmp, "data")
        os.makedirs(publish)
        os.makedirs(data)
        with open(os.path.join(data, "code"), "wb") as handle:
            handle.write(b"mine")
        if ha_port is not None and lights is not None:
            folder = os.path.join(data, "config")
            os.makedirs(folder)
            with open(os.path.join(folder, "ha.json"), "w", encoding="utf-8") as handle:
                json.dump({
                    "url": "http://127.0.0.1:%d" % ha_port,
                    "token": "ha-token",
                    "verify_tls": False,
                }, handle)
            with open(os.path.join(folder, "lights.json"), "w", encoding="utf-8") as handle:
                json.dump(lights, handle)
        httpd = server.serve(publish, data, cert, key, host="127.0.0.1", port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1], data

    def _status(self, port, method, path, body=b""):
        status, _body = self._open(port, method, path, body)
        return status

    def _status_headers(self, port, method, path, headers):
        status, _body = self._open(port, method, path, b"", headers)
        return status

    def _open(self, port, method, path, body=b"", headers=None):
        ctx = __import__("ssl").SSLContext(__import__("ssl").PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = __import__("ssl").CERT_NONE
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        req = urllib.request.Request(
            "https://127.0.0.1:%s%s" % (port, path),
            data=body if method == "POST" else None,
            method=method)
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with opener.open(req, timeout=5) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()


if __name__ == "__main__":
    unittest.main()
