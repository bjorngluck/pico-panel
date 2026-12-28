"""High-water counter, crash gap, and the low-battery save skip."""

from __future__ import annotations

import os

from spikes.mock_bridge import MockBridge
from firmware.sources.bridge import BridgeClient
from firmware.sources.counter import PERSIST_EVERY, CounterStore
from firmware.sources.keyfile import parse_key_line


def _key():
    panel_id, key = parse_key_line("PHPK1.panel-example." + ("ab" * 32))
    return panel_id, key


class Direct:
    def __init__(self, bridge):
        self.bridge = bridge
        self.sent = []

    def request(self, payload):
        self.sent.append(dict(payload))
        return self.bridge.handle(payload)


def test_writes_once_per_n_calls(tmp_path):
    store = CounterStore(str(tmp_path / "mark"))
    for _ in range(PERSIST_EVERY):
        assert store.take() is not None
    assert store.commit_count == 1
    store.take()
    assert store.commit_count == 2
    for _ in range(PERSIST_EVERY - 1):
        assert store.take() is not None
    assert store.commit_count == 2
    assert not os.path.exists(str(tmp_path / "mark.tmp"))


def test_crash_between_persists_never_reuses_a_counter(tmp_path):
    path = str(tmp_path / "mark")
    store = CounterStore(path)
    sent = []
    for _ in range(10):
        sent.append(store.take())
    assert store.commit_count == 1
    crashed = max(sent)
    reloaded = CounterStore(path)
    nxt = reloaded.take()
    assert nxt > crashed
    assert nxt not in sent
    assert nxt == store.persisted + PERSIST_EVERY


def test_save_skipped_below_3_4v(tmp_path):
    path = str(tmp_path / "mark")
    store = CounterStore(path, battery_v=lambda: 3.39)
    assert store.take() is None
    assert store.commit_count == 0
    assert not os.path.exists(path)
    assert store.status_name() == "blocked_low_battery"

    usb = CounterStore(path, battery_v=lambda: None)
    assert usb.take() == PERSIST_EVERY
    assert usb.commit_count == 1
    boundary = CounterStore(str(tmp_path / "boundary"), battery_v=lambda: 3.4)
    assert boundary.take() == PERSIST_EVERY
    assert boundary.commit_count == 1


def test_calls_past_mark_plus_n_refused_while_unsaved(tmp_path):
    path = str(tmp_path / "mark")
    panel_id, key = _key()
    bridge = MockBridge(key, str(tmp_path / "bridge.json"), panel_id=panel_id)
    store = CounterStore(path, battery_v=lambda: None)
    transport = Direct(bridge)
    client = BridgeClient(panel_id, key, store, transport)
    for _ in range(PERSIST_EVERY):
        assert client.call("toggle_example_lamp")["ok"] is True
    mark = store.persisted
    sent_before = len(transport.sent)
    store.battery_v = lambda: 3.2
    refused = client.call("toggle_example_lamp")
    assert refused["ok"] is False
    assert refused["error"] == "blocked_low_battery"
    assert client.status()["state"] == "blocked_low_battery"
    assert len(transport.sent) == sent_before
    assert open(path, "rb").read() == b"%d\n" % mark
    store.next_counter = mark + PERSIST_EVERY + 1
    assert store.take() is None
    assert store.status_name() == "blocked_low_battery"
    assert len(transport.sent) == sent_before


def test_calls_resume_after_successful_save(tmp_path):
    path = str(tmp_path / "mark")
    panel_id, key = _key()
    bridge = MockBridge(key, str(tmp_path / "bridge.json"), panel_id=panel_id)
    store = CounterStore(path)
    transport = Direct(bridge)
    client = BridgeClient(panel_id, key, store, transport)
    for _ in range(PERSIST_EVERY):
        assert client.call("toggle_example_lamp")["ok"] is True
    store.battery_v = lambda: 3.1
    assert client.call("toggle_example_lamp")["error"] == "blocked_low_battery"
    store.battery_v = lambda: None
    resumed = client.call("toggle_example_lamp")
    assert resumed["ok"] is True
    assert client.status()["state"] == "ok"
    assert store.blocked is False
    assert transport.sent[-1]["counter"] == PERSIST_EVERY + PERSIST_EVERY


def test_reboot_after_skipped_save_accepted_by_mock_bridge(tmp_path):
    path = str(tmp_path / "mark")
    panel_id, key = _key()
    bridge = MockBridge(key, str(tmp_path / "bridge.json"), panel_id=panel_id)
    store = CounterStore(path)
    transport = Direct(bridge)
    client = BridgeClient(panel_id, key, store, transport)
    for _ in range(PERSIST_EVERY):
        assert client.call("toggle_example_lamp")["ok"] is True
    last = bridge.last[panel_id]
    store.battery_v = lambda: 3.0
    assert client.call("toggle_example_lamp")["error"] == "blocked_low_battery"
    assert open(path, "rb").read() == b"%d\n" % last

    rebooted_store = CounterStore(path, battery_v=lambda: None)
    rebooted = BridgeClient(panel_id, key, rebooted_store, transport)
    reply = rebooted.call("toggle_example_lamp")
    assert reply["ok"] is True
    assert transport.sent[-1]["counter"] == last + PERSIST_EVERY
    assert transport.sent[-1]["counter"] > last
    replay = bridge.handle(transport.sent[-1])
    assert replay["error"] == "replay"
