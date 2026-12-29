"""TLS session reuse and one reconnect after a dropped socket."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import tlsclient


GATEWAY = "https://gateway.example.com:10443"


class _Sock:
    def __init__(self, responses, drop_first=False):
        self.responses = list(responses)
        self.drop_first = drop_first
        self.writes = []
        self.closed = False
        self._buf = b""

    def write(self, data):
        self.writes.append(data)
        if self.drop_first:
            self.drop_first = False
            self._buf = b""
            return
        if self.responses:
            self._buf += self.responses.pop(0)

    def read(self, count):
        if not self._buf:
            return b""
        out = self._buf[:count]
        self._buf = self._buf[count:]
        return out

    def close(self):
        self.closed = True


def _response(body, close=False):
    conn = b"close" if close else b"keep-alive"
    return (
        b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: %s\r\n\r\n%s"
        % (len(body), conn, body)
    )


class TlsSessionTests(unittest.TestCase):
    def test_reuses_one_socket_across_two_requests(self):
        sock = _Sock([_response(b'{"ok": true}'), _response(b'{"ok": true}')])
        opens = []

        def opener(gateway):
            opens.append(gateway)
            return sock

        session = tlsclient.TlsSession(GATEWAY, opener=opener)
        first = session.request("GET", "/status", headers={"X-Code": "panel-code"})
        second = session.request("GET", "/status", headers={"X-Code": "panel-code"})
        session.close()
        self.assertEqual(first, (200, b'{"ok": true}'))
        self.assertEqual(second, (200, b'{"ok": true}'))
        self.assertEqual(opens, [GATEWAY])
        self.assertEqual(len(sock.writes), 2)
        self.assertIn(b"HTTP/1.1", sock.writes[0])
        self.assertIn(b"Connection: keep-alive", sock.writes[0])
        self.assertTrue(sock.closed)

    def test_reconnects_once_after_dropped_socket(self):
        first = _Sock([], drop_first=True)
        second = _Sock([_response(b'{"ok": true}')])
        socks = [first, second]
        opens = []

        def opener(gateway):
            opens.append(gateway)
            return socks.pop(0)

        session = tlsclient.TlsSession(GATEWAY, opener=opener)
        status, body = session.request("GET", "/status", headers={"X-Code": "panel-code"})
        session.close()
        self.assertEqual(status, 200)
        self.assertEqual(body, b'{"ok": true}')
        self.assertEqual(len(opens), 2)
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)


if __name__ == "__main__":
    unittest.main()
