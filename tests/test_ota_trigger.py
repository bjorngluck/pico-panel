"""Human-triggered OTA: X-Code fetch, version compare, hash check, and the button."""

import hashlib
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))
sys.path.insert(0, os.path.join(ROOT, "tests", "gateway"))

import gateway.server as server
import gateway.sign as sign
import pki
import touch
import update


CODE = "panel-code"
GATEWAY = "https://gateway.example.com:10444"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with open(path, "wb") as handle:
        handle.write(data)


class _Pin:
    def __init__(self, value=1):
        self._value = value

    def value(self, new=None):
        if new is None:
            return self._value
        self._value = new
        return None


class _Spi:
    def __init__(self):
        self.baudrate = 40000000
        self.lcd_cs = None
        self.touch_cs = None
        self.seen = []

    def init(self, baudrate=None, **_kwargs):
        if baudrate is not None:
            self.baudrate = baudrate

    def write_readinto(self, tx, rx):
        self.seen.append((
            self.baudrate,
            None if self.lcd_cs is None else self.lcd_cs.value(),
            None if self.touch_cs is None else self.touch_cs.value(),
        ))
        rx[0] = 0
        rx[1] = 0x20
        rx[2] = 0x00


class OtaTriggerTests(unittest.TestCase):
    def test_manifest_and_files_need_code_or_hmac(self):
        with tempfile.TemporaryDirectory() as tmp:
            ca_pem, ca_key = pki.make_ca(tmp)
            cert, key = pki.make_cert(tmp, ca_pem, ca_key, "DNS:gateway.example.com")
            publish = os.path.join(tmp, "publish")
            data = os.path.join(tmp, "data")
            files = os.path.join(publish, "files")
            os.makedirs(files)
            os.makedirs(data)
            raw = b"print('panel')\n"
            _write(os.path.join(files, "main.py"), raw)
            manifest = {
                "version": "3",
                "channel": "dev",
                "core": True,
                "files": [{"path": "main.py", "sha256": _sha(raw), "size": len(raw)}],
            }
            _write(os.path.join(publish, "manifest.json"), json.dumps(manifest))
            _write(os.path.join(data, "code"), CODE.encode("utf-8"))
            httpd = server.serve(publish, data, cert, key, host="127.0.0.1", port=0)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            port = httpd.server_address[1]
            try:
                self.assertEqual(self._status(port, "/manifest.json"), 401)
                self.assertEqual(self._status(port, "/files/main.py"), 401)
                self.assertEqual(
                    self._status(port, "/manifest.json", {"X-Code": "nope"}), 401)
                self.assertEqual(
                    self._status(port, "/files/main.py", {"X-Code": "nope"}), 401)
                status, body = self._open(
                    port, "/manifest.json", {"X-Code": CODE})
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body.decode("utf-8"))["version"], "3")
                status, body = self._open(
                    port, "/files/main.py", {"X-Code": CODE})
                self.assertEqual(status, 200)
                self.assertEqual(body, raw)
                mac = sign.sign_request(CODE.encode("utf-8"), "GET", "/manifest.json", b"")
                status, body = self._open(
                    port, "/manifest.json",
                    {"X-Device": "panel", "X-Signature": mac})
                self.assertEqual(status, 200)
            finally:
                httpd.shutdown()
                httpd.server_close()

    def test_version_compare_newer_and_up_to_date(self):
        self.assertEqual(update.installed_version("/no/such/root"), "0")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(update.installed_version(tmp), "0")
            _write(os.path.join(tmp, "version.py"), 'VERSION = "2"\n')
            self.assertEqual(update.installed_version(tmp), "2")
        self.assertTrue(update.is_newer("3", "2"))
        self.assertTrue(update.is_newer("1", "0"))
        self.assertFalse(update.is_newer("2", "2"))
        self.assertFalse(update.is_newer("1", "2"))
        self.assertFalse(update.is_newer("bad", "0"))

    def test_sha256_refuses_mismatch(self):
        data = b"print('ok')\n"
        digest = _sha(data)
        self.assertTrue(update.hashes_match(data, digest, len(data)))
        self.assertFalse(update.hashes_match(data, "0" * 64, len(data)))
        self.assertFalse(update.hashes_match(data, digest, len(data) + 1))
        planned = [{"path": "main.py", "sha256": digest, "size": len(data)}]
        with tempfile.TemporaryDirectory() as tmp:
            _write(os.path.join(tmp, "main.py"), b"old\n")
            ok, reason = update.stage_and_swap(tmp, planned, {"main.py": b"tampered\n"})
            self.assertFalse(ok)
            self.assertEqual(reason, "hash mismatch")
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), b"old\n")

    def test_stage_and_swap_preserves_wifi_json(self):
        old = b"print('old')\n"
        new = b"print('new')\n"
        wifi = b'{"ssid":"example","gateway":"%s","code":"%s"}\n' % (
            GATEWAY.encode("utf-8"), CODE.encode("utf-8"))
        planned = [
            {"path": "main.py", "sha256": _sha(new), "size": len(new)},
            {"path": "wifi.json", "sha256": _sha(b"stolen"), "size": 6},
            {"path": "ap.json", "sha256": _sha(b"stolen"), "size": 6},
            {"path": "panel.json", "sha256": _sha(b"stolen"), "size": 6},
            {"path": "settings.json", "sha256": _sha(b"stolen"), "size": 6},
            {"path": "lights_cache.json", "sha256": _sha(b"stolen"), "size": 6},
            {"path": "alarm_cache.json", "sha256": _sha(b"stolen"), "size": 6},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            _write(os.path.join(tmp, "main.py"), old)
            _write(os.path.join(tmp, "wifi.json"), wifi)
            _write(os.path.join(tmp, "ap.json"), b'{"note":"keep-ap"}\n')
            _write(os.path.join(tmp, "panel.json"), b'{"note":"keep"}\n')
            _write(os.path.join(tmp, "settings.json"), b'{"DOCK_DIM_S":90}\n')
            _write(os.path.join(tmp, "lights_cache.json"), b'[{"id":"kitchen"}]\n')
            _write(os.path.join(tmp, "alarm_cache.json"), b'{"state":"disarmed"}\n')
            ok, reason = update.stage_and_swap(
                tmp, planned, {"main.py": new, "wifi.json": b"stolen"})
            self.assertTrue(ok, reason)
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), new)
            with open(os.path.join(tmp, "wifi.json"), "rb") as handle:
                self.assertEqual(handle.read(), wifi)
            with open(os.path.join(tmp, "ap.json"), "rb") as handle:
                self.assertEqual(handle.read(), b'{"note":"keep-ap"}\n')
            with open(os.path.join(tmp, "panel.json"), "rb") as handle:
                self.assertEqual(handle.read(), b'{"note":"keep"}\n')
            with open(os.path.join(tmp, "settings.json"), "rb") as handle:
                self.assertEqual(handle.read(), b'{"DOCK_DIM_S":90}\n')
            with open(os.path.join(tmp, "lights_cache.json"), "rb") as handle:
                self.assertEqual(handle.read(), b'[{"id":"kitchen"}]\n')
            with open(os.path.join(tmp, "alarm_cache.json"), "rb") as handle:
                self.assertEqual(handle.read(), b'{"state":"disarmed"}\n')
            update.record_version(tmp, "4")
            self.assertEqual(update.installed_version(tmp), "4")

    def test_button_hit_lower_half(self):
        self.assertFalse(touch.hit_update_button(240, 10))
        self.assertFalse(touch.hit_update_button(240, 159))
        self.assertTrue(touch.hit_update_button(240, 160))
        self.assertTrue(touch.hit_update_button(10, 300))
        self.assertTrue(touch.hit_update_button(470, 319))
        pad = touch.TouchPad(hold_ms=30, z_min=150)
        self.assertFalse(pad.feed(200, 0))
        self.assertFalse(pad.feed(200, 10))
        self.assertTrue(pad.feed(200, 30))
        self.assertFalse(pad.feed(200, 40))
        self.assertFalse(pad.feed(None, 50))
        self.assertFalse(pad.feed(200, 60))
        self.assertTrue(pad.feed(200, 90))

    def test_shared_spi_keeps_chip_selects_apart(self):
        spi = _Spi()
        lcd_cs = _Pin(0)
        touch_cs = _Pin(1)
        spi.lcd_cs = lcd_cs
        spi.touch_cs = touch_cs
        point = touch.read_shared(spi, lcd_cs, touch_cs)
        self.assertIsNotNone(point)
        self.assertEqual(lcd_cs.value(), 1)
        self.assertEqual(touch_cs.value(), 1)
        self.assertEqual(spi.baudrate, 40000000)
        self.assertTrue(spi.seen)
        for baud, lcd, touch_sel in spi.seen:
            self.assertEqual(baud, 2000000)
            self.assertEqual(lcd, 1)
            self.assertEqual(touch_sel, 0)

    def test_button_update_up_to_date_and_newer(self):
        raw = b"print('new')\n"
        manifest = {
            "version": "2",
            "core": True,
            "files": [{"path": "main.py", "sha256": _sha(raw), "size": len(raw)}],
        }
        painted = []

        def paint(lines):
            painted.append(list(lines))

        with tempfile.TemporaryDirectory() as tmp:
            _write(os.path.join(tmp, "wifi.json"), json.dumps({
                "ssid": "example",
                "gateway": GATEWAY,
                "code": CODE,
            }))
            _write(os.path.join(tmp, "version.py"), 'VERSION = "2"\n')
            _write(os.path.join(tmp, "main.py"), b"print('old')\n")

            def fetch(_gateway, code):
                self.assertEqual(code, CODE)
                self.assertEqual(_gateway, GATEWAY)
                return 200, json.dumps(manifest).encode("utf-8")

            result = update.run_button_update(
                tmp, paint=paint, fetch_manifest=fetch, save_file=lambda *_a: (200, raw),
                reset=lambda: None)
            self.assertEqual(result[0], "Up to date")
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), b"print('old')\n")

            manifest["version"] = "3"
            reset_calls = []
            result = update.run_button_update(
                tmp, paint=paint, fetch_manifest=fetch,
                save_file=lambda *_a: (200, raw),
                reset=lambda: reset_calls.append(1))
            self.assertEqual(result[0], "Rebooting...")
            self.assertEqual(reset_calls, [1])
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), raw)
            self.assertEqual(update.installed_version(tmp), "3")
            self.assertTrue(any(line and line[0] == "Updating v3" for line in painted))
            self.assertTrue(any("Downloading" in " ".join(line) for line in painted))

            painted[:] = []
            newer = b"print('newer')\n"
            bad = dict(manifest)
            bad["version"] = "4"
            bad["files"] = [{"path": "main.py", "sha256": _sha(newer), "size": len(newer)}]
            result = update.run_button_update(
                tmp, paint=paint,
                fetch_manifest=lambda *_a: (200, json.dumps(bad).encode("utf-8")),
                save_file=lambda *_a: (200, b"nope"),
                reset=lambda: None)
            self.assertEqual(result[0], "Update failed")
            self.assertIn("hash mismatch", result)
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), raw)

    def test_button_update_from_2_to_3_includes_ui(self):
        main_v2 = b"print('main-2')\n"
        ui_v2 = b"print('ui-2')\n"
        main_v3 = b"print('main-3')\n"
        ui_v3 = b"print('ui-3')\n"
        config_v3 = b"STATUS_REFRESH_MS = 1\n"
        panel_v3 = b"BUTTON_LABEL = 'Check for update'\n"
        files = {
            "main.py": main_v3,
            "ui.py": ui_v3,
            "config.py": config_v3,
            "panel.py": panel_v3,
        }
        manifest = {
            "version": "3",
            "core": True,
            "files": [
                {"path": name, "sha256": _sha(data), "size": len(data)}
                for name, data in files.items()
            ],
        }
        self.assertFalse(update._protected("ui.py"))
        self.assertFalse(update._protected("main.py"))
        self.assertFalse(update._protected("config.py"))
        self.assertFalse(update._protected("panel.py"))
        painted = []

        def paint(lines):
            painted.append(list(lines))

        with tempfile.TemporaryDirectory() as tmp:
            _write(os.path.join(tmp, "wifi.json"), json.dumps({
                "ssid": "example",
                "gateway": GATEWAY,
                "code": CODE,
            }))
            _write(os.path.join(tmp, "version.py"), 'VERSION = "2"\n')
            _write(os.path.join(tmp, "main.py"), main_v2)
            _write(os.path.join(tmp, "ui.py"), ui_v2)
            reset_calls = []

            def fetch(_gateway, code):
                self.assertEqual(code, CODE)
                return 200, json.dumps(manifest).encode("utf-8")

            def save(_gateway, _code, rel, dest):
                data = files[rel]
                with open(dest, "wb") as handle:
                    handle.write(data)
                return 200

            result = update.run_button_update(
                tmp, paint=paint, fetch_manifest=fetch, save_file=save,
                reset=lambda: reset_calls.append(1))
            self.assertEqual(result[0], "Rebooting...")
            self.assertEqual(reset_calls, [1])
            self.assertEqual(update.installed_version(tmp), "3")
            with open(os.path.join(tmp, "ui.py"), "rb") as handle:
                self.assertEqual(handle.read(), ui_v3)
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), main_v3)
            with open(os.path.join(tmp, "config.py"), "rb") as handle:
                self.assertEqual(handle.read(), config_v3)
            with open(os.path.join(tmp, "panel.py"), "rb") as handle:
                self.assertEqual(handle.read(), panel_v3)
            self.assertFalse(os.path.isfile(os.path.join(tmp, "ui.py.new")))
            self.assertTrue(any(line and line[0] == "Updating v3" for line in painted))

    def _status(self, port, path, headers=None):
        status, _body = self._open(port, path, headers)
        return status

    def _open(self, port, path, headers=None):
        ctx = __import__("ssl").SSLContext(__import__("ssl").PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = __import__("ssl").CERT_NONE
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        req = urllib.request.Request(
            "https://127.0.0.1:%s%s" % (port, path), method="GET")
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with opener.open(req, timeout=5) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()


if __name__ == "__main__":
    unittest.main()
