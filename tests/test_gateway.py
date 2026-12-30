"""Gateway X-Code, health, status, pair, and signed fetch."""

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
sys.path.insert(0, os.path.join(ROOT, "tests", "gateway"))

import gateway.cli as cli
import gateway.config as config
import gateway.server as server
import gateway.sign as sign
import gateway.store as store
import pki


class GatewayTests(unittest.TestCase):
    def test_default_port_and_secret_env_refused(self):
        cfg = config.load_config(env={})
        self.assertEqual(cfg["port"], 10444)
        self.assertTrue(cfg["cert_file"].endswith("fullchain.pem"))
        with self.assertRaises(SystemExit):
            config.load_config(env={"GATEWAY_HMAC_KEY": "nope"})
        with self.assertRaises(SystemExit):
            config.load_config(env={"GATEWAY_PORT": "-----BEGIN PRIVATE KEY-----\nabc"})

    def test_health_status_pair_and_signed_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            ca_pem, ca_key = pki.make_ca(tmp)
            cert, key = pki.make_cert(tmp, ca_pem, ca_key, "DNS:gateway.example")
            publish = os.path.join(tmp, "publish")
            data = os.path.join(tmp, "data")
            os.makedirs(publish)
            httpd = server.serve(publish, data, cert, key, host="127.0.0.1", port=0)
            httpd.gateway._now = lambda: 1_000
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            port = httpd.server_address[1]
            try:
                self.assertEqual(self._status(port, "GET", "/health"), 200)
                self.assertEqual(self._status(port, "GET", "/status"), 401)
                self.assertEqual(self._status(port, "GET", "/manifest.json"), 401)
                secret = b"mine"
                with open(os.path.join(data, "code"), "wb") as handle:
                    handle.write(secret)
                status, body = self._open(
                    port, "GET", "/status", b"", {"X-Code": "mine"})
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body.decode("utf-8")), {"ok": True})
                self.assertEqual(
                    self._status_headers(port, "GET", "/status", {"X-Code": "nope"}),
                    401,
                )
                code, _expires = store.mint(data, now=1_000, code="abcd1234")
                status, body = self._open(
                    port, "POST", "/pair",
                    json.dumps({"code": code, "device_id": "p-aa"}).encode("utf-8"))
                self.assertEqual(status, 200)
                self.assertTrue(json.loads(body.decode("utf-8")).get("key"))
                status, _body = self._open(
                    port, "POST", "/pair",
                    json.dumps({"code": code, "device_id": "p-aa"}).encode("utf-8"))
                self.assertEqual(status, 401)
                raw = b"print('new')\n"
                src = os.path.join(tmp, "src")
                os.makedirs(src)
                with open(os.path.join(src, "main.py"), "wb") as handle:
                    handle.write(raw)
                cli.cmd_publish(
                    ["--src", src, "--dest", publish, "--version", "3", "--channel", "dev",
                     "--device", "panel-1"],
                    {"publish": publish, "data": data, "src": src},
                )
                self.assertEqual(self._status(port, "GET", "/manifest.json"), 401)
                mac = sign.sign_request(secret, "GET", "/manifest.json", b"")
                status, body = self._open(
                    port, "GET", "/manifest.json", b"",
                    {"X-Device": "panel-1", "X-Signature": mac})
                self.assertEqual(status, 200)
                manifest = json.loads(body.decode("utf-8"))
                self.assertEqual(manifest["version"], "3")
                self.assertEqual(self._status(port, "GET", "/files/main.py"), 401)
                status, body = self._open(
                    port, "GET", "/files/main.py", b"",
                    {"X-Device": "panel-1", "X-Signature": sign.sign_request(secret, "GET", "/files/main.py", b"")})
                self.assertEqual(status, 200)
                self.assertEqual(body, raw)
                report = json.dumps({"device_id": "panel-1", "version": "3", "result": "installed"}).encode()
                self.assertEqual(self._status(port, "POST", "/report", report), 401)
                mac = sign.sign_request(secret, "POST", "/report", report)
                status, _body = self._open(
                    port, "POST", "/report", report,
                    {"X-Device": "panel-1", "X-Signature": mac})
                self.assertEqual(status, 200)
                self.assertEqual(os.stat(store.reports_path(data)).st_mode & 0o777, 0o600)
                with self.assertRaises(SystemExit):
                    cli.build_manifest([("boot.py", b"x")], "1", secret, "dev", core=False)
            finally:
                httpd.shutdown()
                httpd.server_close()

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
