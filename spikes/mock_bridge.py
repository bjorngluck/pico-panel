"""Host-side mock bridge.

Default deny: an action id is accepted only when it is in the allow list.
Each allow-listed id maps to one fixed downstream call. The panel never
sends that map. The panel key is not accepted as a field. Compare the HMAC
in constant time. The last accepted counter for each panel is stored with
an atomic replace so a restart still rejects a replay.

Run: python spikes/mock_bridge.py PORT
"""

from __future__ import annotations

import asyncio
import json
import os
import sys

from firmware.sources.atomic import atomic_write
from firmware.sources.hmacutil import ct_equal, hmac_sha256
from firmware.sources.keyfile import load_key_file

# action id -> (service, target). The panel never sends either value.
DEFAULT_ACTIONS = {
    "toggle_example_lamp": ("light.toggle", "light.example_lamp"),
    "toggle_example_desk": ("light.toggle", "light.example_desk"),
    "toggle_example_hall": ("light.toggle", "light.example_hall"),
    "toggle_example_porch": ("light.toggle", "light.example_porch"),
    "toggle_example_fan": ("switch.toggle", "switch.example_fan"),
    "toggle_example_pump": ("switch.toggle", "switch.example_pump"),
    "toggle_example_bench": ("light.toggle", "light.example_bench"),
    "toggle_example_nook": ("light.toggle", "light.example_nook"),
}

MAX_LINE = 1024


class MockBridge:
    def __init__(self, key, state_path, actions=None, panel_id="panel-example"):
        self.key = key
        self.state_path = state_path
        self.actions = dict(DEFAULT_ACTIONS if actions is None else actions)
        self.panel_id = panel_id
        self.last = self._load()
        self.accepted = []

    def _load(self):
        try:
            with open(self.state_path, "rb") as handle:
                raw = handle.read()
        except OSError:
            return {}
        if not raw:
            return {}
        data = json.loads(raw.decode())
        return {str(k): int(v) for k, v in data.items()}

    def _save(self):
        atomic_write(self.state_path, json.dumps(self.last).encode())

    def _sig(self, panel_id, action_id, counter):
        message = ("%s|%s|%s" % (panel_id, action_id, counter)).encode()
        return hmac_sha256(self.key, message)

    def _subscribe_sig(self, panel_id, ids):
        message = ("%s|subscribe|%s" % (panel_id, ",".join(ids))).encode()
        return hmac_sha256(self.key, message)

    def handle(self, msg):
        if not isinstance(msg, dict):
            return {"ok": False, "error": "bad_sig"}
        if msg.get("op") == "subscribe":
            return self._subscribe(msg)
        panel_id = msg.get("panel_id")
        action_id = msg.get("action_id")
        counter = msg.get("counter")
        sig = msg.get("sig")
        if not isinstance(panel_id, str) or not isinstance(action_id, str):
            return {"ok": False, "error": "bad_sig"}
        if not isinstance(counter, int) or isinstance(counter, bool):
            return {"ok": False, "error": "bad_sig"}
        if not isinstance(sig, str):
            return {"ok": False, "error": "bad_sig"}
        try:
            got = bytes.fromhex(sig)
        except ValueError:
            return {"ok": False, "error": "bad_sig"}
        expect = self._sig(panel_id, action_id, counter)
        if not ct_equal(got, expect):
            return {"ok": False, "error": "bad_sig"}
        if action_id not in self.actions:
            return {"ok": False, "error": "unknown_action"}
        if panel_id != self.panel_id:
            return {"ok": False, "error": "bad_sig"}
        last = self.last.get(panel_id)
        if last is not None and counter <= last:
            return {"ok": False, "error": "replay"}
        self.last[panel_id] = counter
        self._save()
        service, target = self.actions[action_id]
        self.accepted.append(
            {
                "action_id": action_id,
                "service": service,
                "target": target,
                "counter": counter,
            }
        )
        return {"ok": True}

    def _subscribe(self, msg):
        panel_id = msg.get("panel_id")
        ids = msg.get("ids")
        sig = msg.get("sig")
        if not isinstance(panel_id, str) or not isinstance(ids, list) or not isinstance(sig, str):
            return {"ok": False, "error": "bad_sig"}
        try:
            got = bytes.fromhex(sig)
        except ValueError:
            return {"ok": False, "error": "bad_sig"}
        expect = self._subscribe_sig(panel_id, ids)
        if not ct_equal(got, expect):
            return {"ok": False, "error": "bad_sig"}
        return {"ok": True, "states": []}


def _serve(bridge, port):
    async def client(reader, writer):
        try:
            while True:
                line = await reader.readline()
                if not line:
                    break
                if len(line) > MAX_LINE:
                    writer.write(b'{"ok": false, "error": "bad_sig"}\n')
                    await writer.drain()
                    break
                try:
                    msg = json.loads(line.decode())
                except ValueError:
                    reply = {"ok": False, "error": "bad_sig"}
                else:
                    reply = bridge.handle(msg)
                writer.write(json.dumps(reply).encode() + b"\n")
                await writer.drain()
        finally:
            writer.close()
            wait = getattr(writer, "wait_closed", None)
            if wait is not None:
                await wait()

    async def run():
        server = await asyncio.start_server(client, "127.0.0.1", port)
        async with server:
            await server.serve_forever()

    asyncio.run(run())


def main(argv):
    if len(argv) != 2:
        print("usage: python spikes/mock_bridge.py PORT")
        return 2
    port = int(argv[1])
    root = os.path.dirname(os.path.abspath(__file__))
    key_path = root + "/local/panel.key"
    state_path = root + "/local/bridge_counters.json"
    try:
        panel_id, key = load_key_file(key_path)
    except OSError:
        print("INFO missing panel key file. Create the git-ignored key file, then retry.")
        return 2
    bridge = MockBridge(key, state_path, panel_id=panel_id)
    print("INFO mock bridge listening on 127.0.0.1:%d" % port)
    _serve(bridge, port)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
