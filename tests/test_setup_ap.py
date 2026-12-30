"""Phone setup saves the network and the code the user typed."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import setup_ap
import tlsclient


class _Ctx:
    def __init__(self, sticks):
        self._sticks = sticks
        self._verify = None
        self.check_hostname = False
        self.loaded = []

    @property
    def verify_mode(self):
        return self._verify

    @verify_mode.setter
    def verify_mode(self, value):
        if self._sticks:
            self._verify = value

    def load_verify_locations(self, name):
        self.loaded.append(name)


class _Ssl:
    PROTOCOL_TLS_CLIENT = 1
    CERT_REQUIRED = 2

    def __init__(self, sticks):
        self.sticks = sticks
        self.made = None

    def SSLContext(self, _protocol):
        self.made = _Ctx(self.sticks)
        return self.made


class SetupTests(unittest.TestCase):
    def test_quote_path_encodes_spaces(self):
        quoted = tlsclient._quote_path("/files/main.py")
        self.assertEqual(quoted, "/files/main.py")
        self.assertNotIn(" ", quoted)

    def test_missing_file_needs_setup(self):
        wifi = {"ssid": "home", "password": "secret", "joined": True}
        self.assertFalse(setup_ap.need_setup(wifi, None))
        self.assertTrue(setup_ap.need_setup(None, None))
        self.assertFalse(setup_ap.need_setup({"ssid": "home", "password": "secret"}, None))
        self.assertFalse(setup_ap.need_setup(None, None, {"ssid": "home", "password": "secret"}))
        self.assertTrue(setup_ap.need_setup({"ssid": "home"}, None))

    def test_panel_shows_the_session(self):
        password = setup_ap.session_password(b"\x10\x11\x12\x13\x14\x15\x16\x17")
        self.assertEqual(len(password), 8)
        self.assertNotEqual(password, setup_ap.session_password(b"\x00\x01\x02\x03\x04\x05\x06\x07"))
        kept = []
        again = setup_ap.saved_password({"password": password}, b"\xff" * 8, kept.append)
        self.assertEqual(again, password)
        self.assertEqual(kept, [])
        made = setup_ap.saved_password(None, b"\x10\x11\x12\x13\x14\x15\x16\x17", kept.append)
        self.assertEqual(made, password)
        self.assertEqual(kept, [{"password": password}])
        lines = setup_ap.panel_lines(password)
        self.assertEqual(setup_ap._error_lines(OSError("wifi"))[0], "OSError")
        self.assertIn("Pico Panel WiFi setup", lines)
        self.assertIn("Wifi Network: pico-panel", lines)
        self.assertIn("Password: " + password, lines)
        self.assertIn("Open Browser: 192.168.4.1", lines)
        self.assertTrue(any(line.startswith("Gateway:") for line in lines))
        page = setup_ap.form_html()
        self.assertIn("width=device-width", page)
        self.assertIn("font-size:22px", page)
        self.assertIn("Show password", page)
        self.assertIn("id=pw", page)
        self.assertIn("Pico Panel", page)
        self.assertEqual(
            setup_ap.parse_form("ssid" + "=Cafe%40Home&password=a%40b")["ssid"],
            "Cafe@Home",
        )
        self.assertIn("Wifi Network", page)
        self.assertIn("Wrong Wi-Fi password", setup_ap.form_html(None, "Wrong Wi-Fi password"))
        self.assertEqual(setup_ap.failure_lines("Wrong Wi-Fi password", "samepass")[0], "Wrong Wi-Fi password")
        self.assertEqual(setup_ap.ap_should_stop(False, False, 179000), ("", False))
        self.assertEqual(setup_ap.ap_should_stop(False, False, 180000), ("nobody", False))
        self.assertEqual(setup_ap.ap_should_stop(False, True, 180000), ("", True))
        self.assertEqual(setup_ap.ap_should_stop(True, False, 1000), ("", True))
        self.assertEqual(setup_ap.ap_should_stop(True, False, 180000), ("nobody", True))

        class _StatusAp:
            def status(self, _key):
                return 3

        class _StationAp:
            def status(self, _key):
                return [("aa",)]

        self.assertFalse(setup_ap._ap_has_client(_StatusAp()))
        self.assertTrue(setup_ap._ap_has_client(_StationAp()))
        names = setup_ap.network_names([
            (b"Weak", b"", 1, -80),
            (b"Near", b"", 6, -40),
            (b"Far", b"", 11, -90),
            (b"Mid", b"", 3, -60),
            (b"Near", b"", 6, -55),
        ])
        self.assertEqual(names, ["Near", "Mid", "Weak"])
        listed = setup_ap.form_html(names)
        self.assertIn("type=radio name=ssid", listed)
        self.assertIn("value=\"Near\" checked", listed)
        self.assertIn("Mid", listed)
        self.assertIn("Weak", listed)
        self.assertNotIn("Far", listed)
        chosen = setup_ap.form_fields({
            "ssid": "Home",
            "ssid_other": "Shed",
            "password": "secret",
            "gateway": "https://gateway.example.com:10444",
            "code": "1234",
        })
        self.assertEqual(chosen["ssid"], "Shed")

    def test_listen_uses_a_longer_passive_dwell(self):
        buf = setup_ap.iovar_u32("scan_passive_time", 300)
        self.assertTrue(buf.startswith(b"scan_passive_time\x00"))
        self.assertEqual(bytes(buf[-4:]), b"\x2c\x01\x00\x00")

        class _Sta:
            def __init__(self, batches, boom=None):
                self.batches = list(batches)
                self.boom = boom
                self.cmds = []
                self.passive = []

            def ioctl(self, cmd, buf):
                self.cmds.append((cmd, bytes(buf)))

            def scan(self, passive=False):
                self.passive.append(passive)
                if self.boom and not self.batches:
                    raise self.boom
                return self.batches.pop(0)

        one = _Sta([[(b"Near", b"", 1, -40), (b"Mid", b"", 6, -60)]])
        self.assertEqual(setup_ap.listen(one, passes=3), ["Near", "Mid"])
        self.assertEqual(len(one.passive), 3)
        self.assertTrue(all(one.passive))
        self.assertEqual(one.cmds[0][0], setup_ap.SET_VAR)

        full = _Sta([[
            (b"A", b"", 1, -40),
            (b"B", b"", 2, -50),
            (b"C", b"", 3, -60),
        ]])
        self.assertEqual(setup_ap.listen(full, passes=3), ["A", "B", "C"])
        self.assertEqual(len(full.passive), 1)

        empty = _Sta([], OSError("radio"))
        with self.assertRaises(OSError):
            setup_ap.listen(empty, passes=2)

    def test_failed_join_keeps_the_attempt(self):
        wifi = []

        def join(*_args):
            raise OSError("Wrong Wi-Fi password")

        outcome = setup_ap.apply(
            {
                "ssid": "Cafe@Home",
                "password": "nope",
                "gateway": "https://gateway.example.com:10444",
                "code": "1234",
            },
            lambda: None, join, lambda *_args: None, wifi.append, lambda _obj: None, "p-aa",
        )
        self.assertEqual(outcome, "Wrong Wi-Fi password")
        self.assertEqual(wifi[0]["ssid"], "Cafe@Home")
        self.assertEqual(wifi[0]["password"], "nope")
        page = setup_ap.form_html(["Other"], outcome, wifi[0])
        self.assertIn("type=radio name=ssid", page)
        self.assertIn("value=\"Cafe@Home\" checked", page)
        self.assertIn("value=\"nope\"", page)
        self.assertIn("value=\"1234\"", page)
        self.assertEqual(setup_ap.failure_lines(outcome, "ap-pass", "Cafe@Home")[2], "Tried:")

    def test_empty_form_writes_nothing(self):
        wifi, reader, calls = [], [], []
        outcome = setup_ap.apply(
            None, lambda: calls.append("ntp"), lambda *_a: None,
            lambda *_a: calls.append("pair"), wifi.append, reader.append, "p-aa",
        )
        self.assertEqual(outcome, "empty")
        self.assertEqual(wifi, [])
        self.assertEqual(reader, [])
        self.assertEqual(calls, [])

    def test_saved_boot_leaves_the_radio_off(self):
        import json
        import tempfile
        joined = []
        real = setup_ap.start_saved
        setup_ap.start_saved = lambda *_a, **_k: joined.append("join")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                with open(os.path.join(tmp, "wifi.json"), "w", encoding="utf-8") as handle:
                    json.dump({"ssid": "home", "password": "secret"}, handle)
                setup_ap.run(tmp)
        finally:
            setup_ap.start_saved = real
        self.assertEqual(joined, [])

    def test_form_save_and_join(self):
        wifi = []

        def join(ssid, password):
            self.assertEqual(ssid, "Home")
            self.assertEqual(password, "secret")

        outcome = setup_ap.apply(
            {
                "ssid": "Home",
                "password": "secret",
                "gateway": "https://gateway.example.com:10444",
                "code": "abcd",
            },
            lambda: None, join, None, wifi.append, lambda _obj: None, "p-aa",
        )
        self.assertEqual(outcome, "joined")
        self.assertEqual(wifi[0]["ssid"], "Home")
        self.assertTrue(wifi[-1]["joined"])

    def test_tls_requires_verify(self):
        ssl_mod = _Ssl(True)
        ctx = tlsclient.context(ssl_mod)
        self.assertEqual(ctx.verify_mode, ssl_mod.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.loaded, ["isrgrootx1.pem", "isrgrootx2.pem"])
        stuck = _Ssl(False)
        with self.assertRaises(OSError):
            tlsclient.context(stuck)

    def test_setup_lines_have_glyphs(self):
        from firmware.text import missing_glyphs
        password = "abcd2345"
        lines = setup_ap.panel_lines(password, "https://gateway.example.com:10444")
        lines = ["Looking for Wi-Fi networks"] + lines + ["Networks:", "Cafe-Home"]
        for line in lines:
            self.assertEqual(missing_glyphs(line), [])


if __name__ == "__main__":
    unittest.main()
