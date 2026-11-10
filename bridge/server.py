"""TLS listener for the panel protocol. One connection, one JSON line."""

from __future__ import annotations

import json
import socket
import threading

from bridge.protocol import MAX_LINE


class PanelServer:
    def __init__(self, protocol, ssl_ctx, host, port):
        self.protocol = protocol
        self.ssl_ctx = ssl_ctx
        self.host = host
        self.port = port
        self._raw = None
        self._thread = None
        self._stop = threading.Event()

    def start(self):
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        raw.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        raw.bind((self.host, self.port))
        raw.listen(8)
        raw.settimeout(0.2)
        self.port = raw.getsockname()[1]
        self._raw = raw

        def run():
            while not self._stop.is_set():
                try:
                    conn, _addr = raw.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                worker = threading.Thread(target=self._client, args=(conn,), daemon=True)
                worker.start()

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        return self.port

    def stop(self):
        self._stop.set()
        if self._raw is not None:
            try:
                self._raw.close()
            except OSError:
                pass

    def _client(self, conn):
        tls = None
        try:
            tls = self.ssl_ctx.wrap_socket(conn, server_side=True)
            buf = b""
            while not self._stop.is_set():
                chunk = tls.recv(256)
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_LINE and b"\n" not in buf:
                    tls.sendall(b'{"ok": false, "error": "bad_sig"}\n')
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if len(line) > MAX_LINE:
                        reply = {"ok": False, "error": "bad_sig"}
                    else:
                        try:
                            msg = json.loads(line.decode("utf-8"))
                        except ValueError:
                            reply = {"ok": False, "error": "bad_sig"}
                        else:
                            reply = self.protocol.handle(msg)
                    tls.sendall(json.dumps(reply).encode("utf-8") + b"\n")
        except Exception:
            pass
        finally:
            try:
                if tls is not None:
                    tls.close()
            except Exception:
                pass
            try:
                conn.close()
            except OSError:
                pass
