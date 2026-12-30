"""Alarm gateway endpoints, cache mapping, and panel confirm machines."""

import json
import os
import ssl
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))
sys.path.insert(0, os.path.join(ROOT, "tests", "gateway"))

import gateway.server as server
import pki
from firmware import alarm as panel_alarm
import main
import ui

SECRET = "alarm-code-secret"
ALARM = {
    "panel": "alarm_control_panel.example",
    "code": SECRET,
    "zones": [
        {
            "id": "z1",
            "name": "Front Door",
            "sensor": "binary_sensor.example_zone_1",
            "bypass": {
                "service": "switch.turn_on",
                "entity_id": "switch.example_zone_1_bypass",
            },
            "unbypass": {
                "service": "switch.turn_off",
                "entity_id": "switch.example_zone_1_bypass",
            },
            "bypassed_entity": "switch.example_zone_1_bypass",
        }
    ],
    "panic": {
        "service": "button.press",
        "entity_id": "button.example_panic",
    },
}


class _FakeHA(BaseHTTPRequestHandler):
    states = {}
    posts = []

    def log_message(self, fmt, *args):
        del fmt, args

    def do_GET(self):
        if self.path == "/api/states":
            rows = []
            for entity_id, state in self.states.items():
                rows.append({"entity_id": entity_id, "state": state})
            body = json.dumps(rows).encode("utf-8")
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            payload = {}
        _FakeHA.posts.append((self.path, payload))
        entity_id = ""
        if isinstance(payload, dict):
            entity_id = str(payload.get("entity_id") or "")
        if self.path.endswith("/alarm_disarm"):
            self.states[entity_id] = "disarmed"
        elif self.path.endswith("/alarm_arm_away"):
            self.states[entity_id] = "armed_away"
        elif self.path.endswith("/alarm_arm_home"):
            self.states[entity_id] = "armed_home"
        elif self.path.endswith("/turn_on"):
            self.states[entity_id] = "on"
        elif self.path.endswith("/turn_off"):
            self.states[entity_id] = "off"
        body = b"[]"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class AlarmGatewayTests(unittest.TestCase):
    def test_missing_alarm_json_is_503(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha({})
            gw, port, _data = self._start_gateway(tmp, ha_port, with_alarm=False)
            try:
                status, body = self._open(
                    port, "GET", "/alarm", b"", {"X-Code": "mine"})
                self.assertEqual(status, 503)
                self.assertEqual(
                    json.loads(body.decode("utf-8")),
                    {"error": "alarm not configured"})
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_alarm_requires_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha(self._states())
            gw, port, _data = self._start_gateway(tmp, ha_port)
            try:
                self.assertEqual(self._status(port, "GET", "/alarm"), 401)
                self.assertEqual(self._status(port, "POST", "/alarm/disarm"), 401)
                self.assertEqual(self._status(port, "POST", "/alarm/arm"), 401)
                self.assertEqual(self._status(port, "POST", "/alarm/stay"), 401)
                self.assertEqual(self._status(port, "POST", "/alarm/panic"), 401)
                self.assertEqual(
                    self._status(port, "POST", "/alarm/zones/z1/bypass"), 401)
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_get_alarm_from_cache_hides_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha(self._states())
            gw, port, data = self._start_gateway(tmp, ha_port)
            try:
                status, body = self._open(
                    port, "GET", "/alarm", b"", {"X-Code": "mine"})
                self.assertEqual(status, 200)
                text = body.decode("utf-8")
                self.assertNotIn(SECRET, text)
                payload = json.loads(text)
                self.assertEqual(payload["state"], "disarmed")
                self.assertTrue(payload["ready"])
                self.assertEqual(payload["zones"][0]["id"], "z1")
                self.assertFalse(payload["zones"][0]["open"])
                self.assertIn("stale", payload)
                self.assertIn("age_ms", payload)
                self.assertNotIn("code", payload)
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()
            del data

    def test_arm_passes_code_to_ha_but_not_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha(self._states())
            gw, port, data = self._start_gateway(tmp, ha_port)
            try:
                status, body = self._open(
                    port, "POST", "/alarm/arm", b"{}", {"X-Code": "mine"})
                self.assertEqual(status, 200)
                self.assertNotIn(SECRET, body.decode("utf-8"))
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(payload["state"], "armed_away")
                arm_posts = [
                    item for item in _FakeHA.posts
                    if item[0].endswith("/alarm_arm_away")
                ]
                self.assertTrue(arm_posts)
                self.assertEqual(arm_posts[0][1].get("code"), SECRET)
                log_path = os.path.join(data, "logs", "alarm.jsonl")
                self.assertTrue(os.path.isfile(log_path))
                with open(log_path, encoding="utf-8") as handle:
                    logged = handle.read()
                self.assertIn("arm", logged)
                self.assertNotIn(SECRET, logged)
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_bypass_maps_configured_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha(self._states())
            gw, port, _data = self._start_gateway(tmp, ha_port)
            try:
                status, body = self._open(
                    port, "POST", "/alarm/zones/z1/bypass",
                    b'{"bypass": true}', {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertTrue(payload["zones"][0]["bypassed"])
                paths = [item[0] for item in _FakeHA.posts]
                self.assertTrue(any(path.endswith("/switch/turn_on") for path in paths))
                status, body = self._open(
                    port, "POST", "/alarm/zones/z1/bypass",
                    b'{"bypass": false}', {"X-Code": "mine"})
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertFalse(payload["zones"][0]["bypassed"])
                paths = [item[0] for item in _FakeHA.posts]
                self.assertTrue(any(path.endswith("/switch/turn_off") for path in paths))
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_panic_needs_confirm_and_rate_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            ha_httpd, ha_port = self._start_ha(self._states())
            gw, port, data = self._start_gateway(tmp, ha_port)
            try:
                status, body = self._open(
                    port, "POST", "/alarm/panic", b"{}", {"X-Code": "mine"})
                self.assertEqual(status, 400)
                status, body = self._open(
                    port, "POST", "/alarm/panic",
                    b'{"confirm": "PANIC"}', {"X-Code": "mine"})
                self.assertEqual(status, 200)
                self.assertNotIn(SECRET, body.decode("utf-8"))
                status, body = self._open(
                    port, "POST", "/alarm/panic",
                    b'{"confirm": "PANIC"}', {"X-Code": "mine"})
                self.assertEqual(status, 429)
                log_path = os.path.join(data, "logs", "alarm.jsonl")
                with open(log_path, encoding="utf-8") as handle:
                    logged = handle.read()
                self.assertIn("panic", logged)
                self.assertNotIn(SECRET, logged)
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def _states(self):
        return {
            "alarm_control_panel.example": "disarmed",
            "binary_sensor.example_zone_1": "off",
            "switch.example_zone_1_bypass": "off",
            "button.example_panic": "unknown",
        }

    def _start_ha(self, states):
        _FakeHA.states = dict(states)
        _FakeHA.posts = []
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _FakeHA)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1]

    def _start_gateway(self, tmp, ha_port, with_alarm=True):
        ca_pem, ca_key = pki.make_ca(tmp)
        cert, key = pki.make_cert(tmp, ca_pem, ca_key, "DNS:gateway.example")
        publish = os.path.join(tmp, "publish")
        data = os.path.join(tmp, "data")
        os.makedirs(publish)
        os.makedirs(data)
        with open(os.path.join(data, "code"), "wb") as handle:
            handle.write(b"mine")
        folder = os.path.join(data, "config")
        os.makedirs(folder)
        with open(os.path.join(folder, "ha.json"), "w", encoding="utf-8") as handle:
            json.dump({
                "url": "http://127.0.0.1:%d" % ha_port,
                "token": "ha-token",
                "verify_tls": False,
            }, handle)
        if with_alarm:
            with open(os.path.join(folder, "alarm.json"), "w", encoding="utf-8") as handle:
                json.dump(ALARM, handle)
        httpd = server.serve(publish, data, cert, key, host="127.0.0.1", port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1], data

    def _status(self, port, method, path):
        status, _body = self._open(port, method, path)
        return status

    def _open(self, port, method, path, body=b"", headers=None):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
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


class AlarmPanelTests(unittest.TestCase):
    def test_arm_confirm_needs_second_tap_and_times_out(self):
        machine = panel_alarm.ArmConfirm(3000)
        self.assertEqual(machine.tap("arm", 1000), "arm")
        self.assertEqual(machine.action, "arm")
        self.assertEqual(machine.tap("arm", 2000), "fire")
        self.assertIsNone(machine.action)
        self.assertEqual(machine.tap("stay", 5000), "arm")
        self.assertTrue(machine.tick(8000))
        self.assertIsNone(machine.action)
        self.assertEqual(machine.tap("stay", 8100), "arm")

    def test_panic_confirm_two_steps_and_timeout(self):
        machine = panel_alarm.PanicConfirm(5000)
        machine.start(1000)
        self.assertEqual(machine.step, machine.CONFIRM)
        self.assertEqual(machine.confirm(2000), "send")
        self.assertEqual(machine.step, machine.SEND)
        self.assertEqual(machine.send(3000), "fire")
        machine.start(10000)
        self.assertTrue(machine.tick(15000))
        self.assertEqual(machine.step, machine.IDLE)
        machine.start(20000)
        machine.confirm(21000)
        self.assertTrue(machine.tick(26000))
        self.assertEqual(machine.step, machine.IDLE)

    def test_zone_paging_and_empty_list(self):
        self.assertEqual(panel_alarm.listed_zones({"zones": []}), [])
        zones = []
        index = 0
        while index < 6:
            zones.append({
                "id": "z%d" % (index + 1),
                "name": "Zone %d" % (index + 1),
                "open": True,
                "bypassed": False,
            })
            index += 1
        payload = {"zones": zones}
        listed = panel_alarm.listed_zones(payload)
        self.assertEqual(len(listed), 6)
        self.assertEqual(panel_alarm.zone_page_count(6, 5), 2)
        self.assertEqual(len(panel_alarm.zone_page(listed, 0, 5)), 5)
        self.assertEqual(panel_alarm.zone_page(listed, 1, 5)[0]["id"], "z6")
        closed = panel_alarm.listed_zones({
            "zones": [{"id": "z1", "name": "Front Door", "open": False, "bypassed": False}]
        })
        self.assertEqual(closed, [])

    def test_panic_buttons_use_different_positions(self):
        first = ui.panic_confirm_bounds()
        second = ui.panic_send_bounds()
        self.assertNotEqual(first, second)
        self.assertFalse(
            first[0] == second[0] and first[1] == second[1])

    def test_tile_4_is_alarm_and_does_not_toggle(self):
        tiles = ui.make_tiles(3, 2)
        self.assertEqual(tiles[3].label, "Alarm")
        self.assertTrue(ui.is_alarm_tile(tiles[3]))
        x = tiles[3].bounds[0] + tiles[3].bounds[2] // 2
        y = tiles[3].bounds[1] + tiles[3].bounds[3] // 2
        hit = ui.tap_tile(tiles, x, y)
        self.assertIs(hit, tiles[3])
        self.assertFalse(tiles[3].on)

    def test_open_alarm_draws_cache_before_refresh(self):
        cached = {
            "state": "armed_home",
            "ready": True,
            "zones": [],
            "stale": False,
            "age_ms": 10,
        }
        fresh = {
            "state": "disarmed",
            "ready": True,
            "zones": [],
            "stale": False,
            "age_ms": 0,
        }
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "wifi.json"), "w", encoding="utf-8") as handle:
                json.dump({
                    "ssid": "example",
                    "password": "secret",
                    "gateway": "https://gateway.example.com:10444",
                    "code": "panel-code",
                }, handle)
            with open(os.path.join(tmp, "alarm_cache.json"), "w", encoding="utf-8") as handle:
                json.dump(cached, handle)
            panel = _Panel()
            home = []
            real_make = ui.make_tiles
            titles = []
            order = []

            def capture_make(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                if home and not order:
                    tile = home[0][3]
                    order.append("tap")
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                return None

            real_bar = ui.draw_status_bar

            def capture_bar(spi, dc, cs, snapshot, panel=None, title=None):
                if title:
                    titles.append(title)
                    if not order or order[-1] != "draw":
                        order.append("draw")
                return real_bar(
                    spi, dc, cs, snapshot, panel=panel, title=title)

            def slow_fetch(*args, **kwargs):
                del args, kwargs
                order.append("fetch")
                time.sleep(0.05)
                return dict(fresh)

            alarm_mod = main._alarm()
            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_make):
                            with mock.patch.object(ui, "draw_status_bar", side_effect=capture_bar):
                                with mock.patch.object(
                                        alarm_mod, "open_session",
                                        return_value=mock.Mock()):
                                    with mock.patch.object(
                                            alarm_mod, "fetch_alarm",
                                            side_effect=slow_fetch):
                                        main.hold_connected(
                                            tmp, "https://gateway.example.com:10444",
                                            "panel-code", hw=_hw(panel), loops=1,
                                            sleeper=lambda _ms: None)
            self.assertEqual(order[:3], ["tap", "draw", "fetch"])
            self.assertEqual(titles[0], "Armed home")
            self.assertIn("Disarmed", titles)


class _Pin:
    def __init__(self):
        self._value = 1

    def value(self, new=None):
        if new is None:
            return self._value
        self._value = new
        return None


class _Panel:
    def blit(self, spi, dc, cs, x, y, buf, width, height):
        del spi, dc, cs, x, y, buf, width, height

    def fill_screen(self, spi, dc, cs):
        del spi, dc, cs

    def fill_rect(self, spi, dc, cs, x, y, width, height, color=0):
        del spi, dc, cs, x, y, width, height, color

    def draw_lines(self, spi, dc, cs, lines):
        del spi, dc, cs, lines


def _hw(panel):
    return (object(), _Pin(), _Pin(), panel, _Pin())


if __name__ == "__main__":
    unittest.main()
