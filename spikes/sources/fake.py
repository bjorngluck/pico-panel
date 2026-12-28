"""In-process source for host tests and a board with no bridge."""

from __future__ import annotations

from firmware.sources.base import DataSource


class FakeSource(DataSource):
    def __init__(self, action_entities=None, states=None):
        self.action_entities = dict(action_entities or {})
        self.states = dict(states or {})
        self.callbacks = []
        self.calls = []

    def subscribe(self, ids, cb):
        self.callbacks.append((tuple(ids), cb))
        for entity_id in ids:
            if entity_id in self.states:
                cb(entity_id, self.states[entity_id])

    def call(self, action_id):
        self.calls.append(action_id)
        entity_id = self.action_entities.get(action_id)
        if entity_id is None:
            return {"ok": False, "error": "unknown_action"}
        current = self.states.get(entity_id, {}).get("value", "off")
        nxt = "off" if current == "on" else "on"
        self.states[entity_id] = {"value": nxt}
        for ids, cb in self.callbacks:
            if entity_id in ids:
                cb(entity_id, self.states[entity_id])
        return {"ok": True}

    def status(self):
        return {"state": "ok"}
