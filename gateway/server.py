# HTTPS gateway. The certificate is loaded from files that external automation
# drops in. There is no ACME client here. The context is rebuilt when those
# files change, and also on SIGHUP. HMAC is required on top of TLS.

import hashlib
import hmac
import json
import logging
import os
import signal
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import gateway.alarm as alarm
import gateway.ha as ha
import gateway.sign as sign
import gateway.store as store

log = logging.getLogger("gateway")

OPEN = {"/health", "/pair"}


def _safe(root, rel):
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel or rel.startswith("../") or "/../" in "/%s/" % rel or rel == "..":
        return None
    full = os.path.normpath(os.path.join(root, rel))
    root_norm = os.path.normpath(root)
    if full != root_norm and not full.startswith(root_norm + os.sep):
        return None
    return full


class Gateway:
    def __init__(self, publish_dir, data_dir, now=None):
        self.publish_dir = publish_dir
        self.data_dir = data_dir
        self.config_dir = ha.config_dir(data_dir)
        self._now = now or __import__("time").time
        os.makedirs(self.data_dir, exist_ok=True)
        self.light_cache = ha.cache_for(self.config_dir, start=True)
        self.panic_at = 0
        try:
            store.prepare_logs(self.data_dir)
        except OSError as exc:
            log.error(
                "%s is not writable (%s). On the host: "
                "mkdir -p gateway/deploy/local/logs && "
                "chown 10001:10001 gateway/deploy/local/logs",
                store.logs_dir(self.data_dir),
                exc,
            )

    def now(self):
        return int(self._now())

    def manifest(self):
        path = os.path.join(self.publish_dir, "manifest.json")
        with open(path, "rb") as handle:
            return handle.read()

    def accepts_code(self, header):
        """True when the header is the user code. The code is not logged."""
        saved = store.user_code(self.data_dir)
        if not saved or not header:
            return False
        got = header.strip().encode("utf-8")
        return hmac.compare_digest(
            hashlib.sha256(got).digest(), hashlib.sha256(saved).digest())

    def file(self, rel):
        path = _safe(os.path.join(self.publish_dir, "files"), rel)
        if path is None or not os.path.isfile(path):
            return None
        with open(path, "rb") as handle:
            return handle.read()

    def key_for(self, device_id):
        del device_id
        return store.user_code(self.data_dir)

    def authorized(self, device_id, method, path, body, signature):
        key = self.key_for(device_id)
        if key is None:
            return False
        return sign.verify_request(key, method, path, body, signature)


def make_handler(gateway):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            log.info("%s - %s", self.address_string(), fmt % args)

        def _send(self, status, body, content_type, headers=()):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            version = self.request_version or ""
            conn = (self.headers.get("Connection") or "").lower()
            if version == "HTTP/1.1" and "close" not in conn:
                self.send_header("Connection", "keep-alive")
            elif version != "HTTP/1.1" and "keep-alive" not in conn:
                self.send_header("Connection", "close")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _path(self):
            return unquote(self.path.split("?", 1)[0])

        def _guard(self, method, body):
            path = self._path()
            if path in OPEN or path.startswith("/health"):
                return True
            device = self.headers.get("X-Device", "")
            signature = self.headers.get("X-Signature", "")
            if not gateway.authorized(device, method, path, body, signature):
                self._send(401, b"", "text/plain")
                return False
            return True

        def _ota_ok(self, method, body):
            """X-Code from phone setup, or the existing HMAC headers."""
            if gateway.accepts_code(self.headers.get("X-Code")):
                return True
            device = self.headers.get("X-Device", "")
            signature = self.headers.get("X-Signature", "")
            return gateway.authorized(device, method, self._path(), body, signature)

        def _lights_json(self, status, payload):
            body = json.dumps(payload).encode("utf-8")
            self._send(status, body, "application/json")

        def _lights_error(self, exc):
            self._lights_json(exc.status, {"error": exc.error})

        def _alarm_error(self, exc):
            self._lights_json(exc.status, {"error": exc.error})

        def do_GET(self):
            if hasattr(self.server, "maybe_reload"):
                self.server.maybe_reload()
            path = self._path()
            if path == "/health":
                self._send(200, b"", "text/plain")
                return
            if path == "/status":
                if not gateway.accepts_code(self.headers.get("X-Code")):
                    self._send(401, b"", "text/plain")
                    return
                self._send(200, b'{"ok": true}', "application/json")
                return
            if path == "/lights":
                if not self._ota_ok("GET", b""):
                    self._send(401, b"", "text/plain")
                    return
                try:
                    self._lights_json(200, gateway.light_cache.snapshot())
                except ha.LightsError as exc:
                    self._lights_error(exc)
                return
            if path == "/alarm":
                if not self._ota_ok("GET", b""):
                    self._send(401, b"", "text/plain")
                    return
                try:
                    self._lights_json(
                        200, alarm.snapshot(gateway.config_dir, gateway.light_cache))
                except alarm.AlarmError as exc:
                    self._alarm_error(exc)
                return
            if path == "/manifest.json" or path.startswith("/files/"):
                if not self._ota_ok("GET", b""):
                    self._send(401, b"", "text/plain")
                    return
                if path == "/manifest.json":
                    try:
                        body = gateway.manifest()
                    except OSError:
                        self._send(404, b"", "text/plain")
                        return
                    self._send(200, body, "application/json")
                    return
                body = gateway.file(path[len("/files/"):])
                if body is None:
                    self._send(404, b"", "text/plain")
                    return
                self._send(200, body, "application/octet-stream")
                return
            if not self._guard("GET", b""):
                return
            self._send(404, b"", "text/plain")

        def do_POST(self):
            if hasattr(self.server, "maybe_reload"):
                self.server.maybe_reload()
            length = int(self.headers.get("Content-Length", "0") or "0")
            path = self._path()
            body = self.rfile.read(length) if length else b""
            if path in ("/alarm/disarm", "/alarm/arm", "/alarm/stay", "/alarm/panic") or (
                    path.startswith("/alarm/zones/") and path.endswith("/bypass")):
                if not self._ota_ok("POST", body):
                    self._send(401, b"", "text/plain")
                    return
                payload = None
                if body:
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except (ValueError, UnicodeError):
                        payload = None
                try:
                    if path == "/alarm/disarm":
                        result = alarm.disarm(gateway.config_dir, gateway.light_cache)
                        alarm.log_action(gateway.data_dir, "disarm")
                    elif path == "/alarm/arm":
                        result = alarm.arm_away(gateway.config_dir, gateway.light_cache)
                        alarm.log_action(gateway.data_dir, "arm")
                    elif path == "/alarm/stay":
                        result = alarm.arm_home(gateway.config_dir, gateway.light_cache)
                        alarm.log_action(gateway.data_dir, "stay")
                    elif path == "/alarm/panic":
                        confirm = None
                        if isinstance(payload, dict):
                            confirm = payload.get("confirm")
                        result = alarm.panic(
                            gateway.config_dir, gateway.light_cache, confirm,
                            gateway.panic_at, gateway.now())
                        gateway.panic_at = gateway.now()
                        alarm.log_action(gateway.data_dir, "panic")
                    else:
                        zone_id = path[len("/alarm/zones/"):-len("/bypass")]
                        if not zone_id or "/" in zone_id:
                            self._send(404, b"", "text/plain")
                            return
                        if not isinstance(payload, dict) or not isinstance(
                                payload.get("bypass"), bool):
                            self._lights_json(400, {"error": "bypass required"})
                            return
                        result = alarm.set_bypass(
                            gateway.config_dir, gateway.light_cache, zone_id,
                            payload.get("bypass"))
                        alarm.log_action(
                            gateway.data_dir, "bypass" if payload.get("bypass") else "unbypass",
                            zone_id=zone_id)
                    self._lights_json(200, result)
                except alarm.AlarmError as exc:
                    alarm.log_action(gateway.data_dir, path, ok=False)
                    self._alarm_error(exc)
                return
            if path.startswith("/lights/") and path.endswith("/toggle"):
                if not self._ota_ok("POST", body):
                    self._send(401, b"", "text/plain")
                    return
                light_id = path[len("/lights/"):-len("/toggle")]
                if not light_id or "/" in light_id:
                    self._send(404, b"", "text/plain")
                    return
                want_on = None
                if body:
                    try:
                        payload = json.loads(body.decode("utf-8"))
                    except (ValueError, UnicodeError):
                        payload = None
                    if isinstance(payload, dict) and isinstance(payload.get("on"), bool):
                        want_on = payload.get("on")
                try:
                    result = ha.toggle_light(
                        gateway.config_dir, light_id, want_on=want_on)
                    gateway.light_cache.apply_toggle(result)
                    self._lights_json(200, result)
                except ha.LightsError as exc:
                    self._lights_error(exc)
                return
            if path == "/pair":
                try:
                    incoming = json.loads(body.decode("utf-8")) if body else {}
                except (ValueError, UnicodeError):
                    self._send(400, b"", "text/plain")
                    return
                if not isinstance(incoming, dict):
                    self._send(400, b"", "text/plain")
                    return
                code = str(incoming.get("code") or "")
                device_id = str(incoming.get("device_id") or "")
                if not code or not device_id:
                    self._send(400, b"", "text/plain")
                    return
                key, _why = store.redeem(gateway.data_dir, code, device_id, gateway.now())
                if not key:
                    self._send(401, b"", "text/plain")
                    return
                payload = json.dumps({"key": key}).encode("utf-8")
                self._send(200, payload, "application/json")
                return
            if path not in OPEN and not self._guard("POST", body):
                return
            if path != "/report":
                self._send(404, b"", "text/plain")
                return
            try:
                json.loads(body.decode("utf-8"))
            except (ValueError, UnicodeError):
                self._send(400, b"", "text/plain")
                return
            store.append_report(gateway.data_dir, body)
            self._send(200, b'{"ok":true}', "application/json")

    return Handler


class TlsServer(ThreadingHTTPServer):
    """Plain accept, then wrap with the current context so a reload is visible."""

    def __init__(self, address, handler, cert_file, key_file):
        super().__init__(address, handler)
        self.cert_file = cert_file
        self.key_file = key_file
        self.ctx = None
        self._mtime = None
        self.reloads = 0
        self.reload_ssl()

    def reload_ssl(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=self.cert_file, keyfile=self.key_file)
        self.ctx = ctx
        self._mtime = _mtime(self.cert_file, self.key_file)
        self.reloads += 1
        log.info("tls context loaded")

    def maybe_reload(self):
        current = _mtime(self.cert_file, self.key_file)
        if current != self._mtime:
            self.reload_ssl()

    def get_request(self):
        sock, addr = super().get_request()
        self.maybe_reload()
        try:
            tls = self.ctx.wrap_socket(sock, server_side=True)
        except ssl.SSLError:
            sock.close()
            raise
        return tls, addr


def _mtime(cert_file, key_file):
    return (
        os.stat(cert_file).st_mtime_ns,
        os.stat(key_file).st_mtime_ns,
    )


def install_sighup(httpd):
    def handler(signum, frame):
        httpd.reload_ssl()
        log.info("sighup reloaded tls")

    signal.signal(signal.SIGHUP, handler)
    return handler


def serve(publish_dir, data_dir, cert_file, key_file, host="0.0.0.0", port=10444, now=None):
    gateway = Gateway(publish_dir, data_dir, now=now)
    httpd = TlsServer((host, port), make_handler(gateway), cert_file, key_file)
    httpd.gateway = gateway
    return httpd
