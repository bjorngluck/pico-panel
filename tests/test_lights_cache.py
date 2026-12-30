"""Gateway light cache, stale flags, panel cache, and open timing."""

import json
import os
import ssl
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))
sys.path.insert(0, os.path.join(ROOT, "tests", "gateway"))

import gateway.ha as ha
import gateway.server as server
import pki
from firmware import lights
import main

ui = main._ui()


LIGHTS = [
    {"id": "kitchen", "label": "Kitchen", "entity_id": "light.kitchen"},
    {"id": "hall", "label": "Hall", "entity_id": "light.hall"},
]


class _FakeHA(BaseHTTPRequestHandler):
    states = {}
    gets = []
    delay = 0

    def log_message(self, fmt, *args):
        del fmt, args

    def do_GET(self):
        _FakeHA.gets.append(self.path)
        if _FakeHA.delay:
            time.sleep(_FakeHA.delay)
        if self.path == "/api/states":
            rows = []
            for entity_id, state in self.states.items():
                rows.append({"entity_id": entity_id, "state": state})
            body = json.dumps(rows).encode("utf-8")
        elif self.path.startswith("/api/states/"):
            entity_id = self.path[len("/api/states/"):]
            body = json.dumps({
                "entity_id": entity_id,
                "state": self.states.get(entity_id),
            }).encode("utf-8")
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class LightCacheTests(unittest.TestCase):
    def test_cache_update_and_stale_logic(self):
        clock = {"now": 1000.0}

        def now():
            return clock["now"]

        with tempfile.TemporaryDirectory() as tmp:
            self._write_config(tmp, "http://127.0.0.1:9")
            cache = ha.LightCache(tmp, now=now)
            cache.reload(force=True)
            cache.apply_state("light.kitchen", "on")
            cache.apply_state("light.hall", "off")
            cache.apply_state("light.other", "on")
            cache.set_ws_up(True)
            rows = cache.snapshot()
            self.assertEqual(rows[0]["on"], True)
            self.assertFalse(rows[0]["stale"])
            self.assertEqual(rows[0]["age_ms"], 0)
            cache.set_ws_up(False)
            clock["now"] = 1020.0
            rows = cache.snapshot()
            self.assertFalse(rows[0]["stale"])
            self.assertEqual(rows[0]["age_ms"], 20000)
            clock["now"] = 1031.0
            rows = cache.snapshot()
            self.assertTrue(rows[0]["stale"])
            self.assertGreater(rows[0]["age_ms"], 30000)
            cache.apply_toggle({
                "id": "kitchen", "on": False, "available": True,
            })
            rows = cache.snapshot()
            self.assertFalse(rows[0]["on"])
            self.assertEqual(rows[0]["age_ms"], 0)

    def test_reload_lights_json_into_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_config(tmp, "http://127.0.0.1:9")
            cache = ha.LightCache(tmp)
            cache.reload(force=True)
            cache.apply_state("light.kitchen", "on")
            cache.apply_state("light.hall", "on")
            with open(os.path.join(tmp, "lights.json"), "w", encoding="utf-8") as handle:
                json.dump([LIGHTS[0]], handle)
            rows = cache.snapshot()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["id"], "kitchen")
            self.assertTrue(rows[0]["on"])

    def test_get_lights_does_not_call_ha_after_fill(self):
        ha_httpd, ha_port = self._start_ha({
            "light.kitchen": "on",
            "light.hall": "off",
        }, delay=0.05)
        with tempfile.TemporaryDirectory() as tmp:
            gw, port = self._start_gateway(tmp, ha_port)
            try:
                _FakeHA.gets[:] = []
                started = time.perf_counter()
                status, body = self._open(port, "/lights")
                elapsed_ms = (time.perf_counter() - started) * 1000
                self.assertEqual(status, 200)
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(payload[0]["id"], "kitchen")
                self.assertTrue(payload[0]["on"])
                self.assertEqual(_FakeHA.gets, [])
                self.assertLess(elapsed_ms, 40)
            finally:
                gw.shutdown()
                gw.server_close()
                ha_httpd.shutdown()
                ha_httpd.server_close()

    def test_panel_cache_round_trip_and_diff(self):
        lights.remember_lights([])
        with tempfile.TemporaryDirectory() as tmp:
            items = [
                {"id": "kitchen", "label": "Kitchen", "on": False, "available": True},
                {"id": "hall", "label": "Hall", "on": True, "available": True},
            ]
            lights.remember_lights(items)
            self.assertTrue(lights.save_cache(tmp, 1000, force=True))
            lights.remember_lights([])
            loaded = lights.load_cache(tmp)
            self.assertEqual(loaded[0]["id"], "kitchen")
            self.assertFalse(lights.save_cache(tmp, 2000))
            fresh = [
                {"id": "kitchen", "label": "Kitchen", "on": True, "available": True},
                {"id": "hall", "label": "Hall", "on": True, "available": True},
            ]
            self.assertEqual(lights.diff_lights(loaded, fresh), ["kitchen"])

    def test_open_lights_draws_cache_before_refresh(self):
        payload = [
            {"id": "kitchen", "label": "Kitchen", "on": True, "available": True},
        ]
        cached = [
            {"id": "kitchen", "label": "Kitchen", "on": False, "available": True},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            self._write_wifi(tmp)
            with open(os.path.join(tmp, "lights_cache.json"), "w", encoding="utf-8") as handle:
                json.dump(cached, handle)
            panel = _Panel()
            home = []
            real_make = ui.make_tiles
            order = []
            drawn_on = []

            def capture_make(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                if home and not order:
                    tile = home[0][0]
                    order.append("tap")
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                return None

            real_grid = ui.draw_grid
            real_tiles = ui.draw_tiles

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                labels = [tile.label for tile in tiles]
                if labels and labels[0] == "Kitchen":
                    order.append("draw")
                    drawn_on.append(tiles[0].on)
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            def capture_tiles(spi, dc, cs, tiles, panel=None, only_dirty=True):
                labels = [tile.label for tile in tiles]
                if labels and labels[0] == "Kitchen":
                    drawn_on.append(tiles[0].on)
                return real_tiles(
                    spi, dc, cs, tiles, panel=panel, only_dirty=only_dirty)

            def slow_fetch(*args, **kwargs):
                del args, kwargs
                order.append("fetch")
                time.sleep(0.05)
                return list(payload)

            lights_mod = main._lights()
            started = {"t": None}
            drawn = {"t": None}

            def timed_tap(hw, pad, coeff, now_ms=None):
                point = fake_tap(hw, pad, coeff, now_ms)
                if point is not None and started["t"] is None:
                    started["t"] = time.perf_counter()
                return point

            def timed_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                result = capture_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)
                labels = [tile.label for tile in tiles]
                if labels and labels[0] == "Kitchen" and drawn["t"] is None:
                    drawn["t"] = time.perf_counter()
                return result

            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=timed_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_make):
                            with mock.patch.object(ui, "draw_grid", side_effect=timed_grid):
                                with mock.patch.object(ui, "draw_tiles", side_effect=capture_tiles):
                                    with mock.patch.object(
                                            lights_mod, "open_session",
                                            return_value=mock.Mock()):
                                        with mock.patch.object(
                                                lights_mod, "fetch_lights",
                                                side_effect=slow_fetch):
                                            main.hold_connected(
                                                tmp, "https://gateway.example.com:10444",
                                                "panel-code", hw=_hw(panel), loops=1,
                                                sleeper=lambda _ms: None)
            self.assertEqual(order[:3], ["tap", "draw", "fetch"])
            self.assertEqual(drawn_on[0], False)
            self.assertTrue(drawn_on[-1])
            self.assertIsNotNone(started["t"])
            self.assertIsNotNone(drawn["t"])
            self.assertLess((drawn["t"] - started["t"]) * 1000, 40)

    def test_first_boot_draws_unknown_without_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_wifi(tmp)
            panel = _Panel()
            home = []
            real_make = ui.make_tiles
            labels = []

            def capture_make(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home.append(tiles)
                return tiles

            taps = {"n": 0}

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] == 1 and home:
                    tile = home[0][0]
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                return None

            real_grid = ui.draw_grid

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                labels.append([tile.label for tile in tiles])
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            def slow_fetch(*args, **kwargs):
                del args, kwargs
                time.sleep(0.05)
                return [{
                    "id": "kitchen", "label": "Kitchen",
                    "on": False, "available": True,
                }]

            lights_mod = main._lights()
            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_make):
                            with mock.patch.object(ui, "draw_grid", side_effect=capture_grid):
                                with mock.patch.object(
                                        lights_mod, "open_session",
                                        return_value=mock.Mock()):
                                    with mock.patch.object(
                                            lights_mod, "fetch_lights",
                                            side_effect=slow_fetch):
                                        main.hold_connected(
                                            tmp, "https://gateway.example.com:10444",
                                            "panel-code", hw=_hw(panel), loops=1,
                                            sleeper=lambda _ms: None)
            unknown = [row for row in labels if row and row[0] == "Unknown"]
            kitchen = [row for row in labels if row and row[0] == "Kitchen"]
            self.assertTrue(unknown)
            self.assertTrue(kitchen)
            self.assertLess(labels.index(unknown[0]), labels.index(kitchen[0]))

    def _write_config(self, folder, url):
        with open(os.path.join(folder, "ha.json"), "w", encoding="utf-8") as handle:
            json.dump({
                "url": url,
                "token": "ha-token",
                "verify_tls": False,
            }, handle)
        with open(os.path.join(folder, "lights.json"), "w", encoding="utf-8") as handle:
            json.dump(LIGHTS, handle)

    def _write_wifi(self, folder):
        with open(os.path.join(folder, "wifi.json"), "w", encoding="utf-8") as handle:
            json.dump({
                "ssid": "example",
                "password": "secret",
                "gateway": "https://gateway.example.com:10444",
                "code": "panel-code",
            }, handle)

    def _start_ha(self, states, delay=0):
        _FakeHA.states = dict(states)
        _FakeHA.gets = []
        _FakeHA.delay = delay
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _FakeHA)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1]

    def _start_gateway(self, tmp, ha_port):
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
        with open(os.path.join(folder, "lights.json"), "w", encoding="utf-8") as handle:
            json.dump(LIGHTS, handle)
        httpd = server.serve(publish, data, cert, key, host="127.0.0.1", port=0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, httpd.server_address[1]

    def _open(self, port, path):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        req = urllib.request.Request(
            "https://127.0.0.1:%s%s" % (port, path), method="GET")
        req.add_header("X-Code", "mine")
        with opener.open(req, timeout=5) as resp:
            return resp.status, resp.read()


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
