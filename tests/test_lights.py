"""Lights fetch and toggle use a session and send want_on."""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import lights


GATEWAY = "https://gateway.example.com:10443"


class _Session:
    def __init__(self):
        self.calls = []

    def request(self, method, path, headers=None, body=None):
        self.calls.append((method, path, headers, body))
        if path == "/lights":
            return 200, b'[{"id": "kitchen", "label": "Kitchen", "on": false, "available": true}]'
        return 200, b'{"id": "kitchen", "label": "Kitchen", "on": true, "available": true}'


class LightsClientTests(unittest.TestCase):
    def test_fetch_and_toggle_use_session(self):
        session = _Session()
        items = lights.fetch_lights(GATEWAY, "panel-code", session=session)
        self.assertEqual(items[0]["id"], "kitchen")
        result = lights.toggle_light(
            GATEWAY, "panel-code", "kitchen", want_on=True, session=session)
        self.assertTrue(result["on"])
        self.assertEqual(session.calls[0][0], "GET")
        self.assertEqual(session.calls[1][0], "POST")
        self.assertEqual(session.calls[1][1], "/lights/kitchen/toggle")
        self.assertEqual(json.loads(session.calls[1][3].decode("utf-8")), {"on": True})


if __name__ == "__main__":
    unittest.main()
