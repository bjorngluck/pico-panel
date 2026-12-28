"""Panel paths do not pass a target or a service name, and do not send the key."""

from __future__ import annotations

import inspect
import os

from firmware.sources.base import DataSource
from firmware.sources.bridge import BridgeClient
from spikes.sources.fake import FakeSource

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL = ("firmware/sources", "spikes/sources", "spikes/ui", "spikes/core")
BANNED = (
    "target",
    "service",
    "call_service",
    "subscribe_entities",
    "auth_required",
    "auth_ok",
    "light.toggle",
    "switch.toggle",
    "homeassistant",
)


def test_panel_sources_and_ui_never_pass_target_or_service():
    for folder in PANEL:
        base = os.path.join(ROOT, folder)
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                if not name.endswith(".py"):
                    continue
                text = open(os.path.join(dirpath, name), encoding="utf-8").read().lower()
                for word in BANNED:
                    assert word not in text, name


def test_call_signature_is_action_id_only():
    for cls in (DataSource, FakeSource, BridgeClient):
        params = list(inspect.signature(cls.call).parameters)
        assert params == ["self", "action_id"]


def test_spikes_have_no_upstream_protocol_strings():
    banned = ("subscribe_entities", "auth_required", "auth_ok", "call_service")
    base = os.path.join(ROOT, "spikes")
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            if not name.endswith(".py"):
                continue
            text = open(os.path.join(dirpath, name), encoding="utf-8").read()
            for word in banned:
                assert word not in text
