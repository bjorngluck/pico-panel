"""Shared fixtures for bridge tests. Placeholder names only."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def key_line(panel_id="panel-example"):
    return "PHPK1.%s.%s" % (panel_id, "ab" * 32)


def write_mode(path, text, mode=0o600):
    path = Path(path)
    path.write_text(text)
    os.chmod(path, mode)
    return path


def public_example():
    return json.loads((ROOT / "bridge" / "config.example.json").read_text())


def write_public(path, data=None):
    path = Path(path)
    body = public_example() if data is None else data
    path.write_text(json.dumps(body))
    return path


def local_paths(tmp):
    tmp = Path(tmp)
    write_mode(tmp / "ha_token", "example-token\n")
    write_mode(tmp / "panel.keys", key_line() + "\n")
    write_mode(tmp / "tls.key", "example-tls-key\n")
    (tmp / "tls.pem").write_text("example-cert\n")
    return {
        "ha_url": "wss://ha.example.invalid/api/websocket",
        "tls_cert": str(tmp / "tls.pem"),
        "tls_key": str(tmp / "tls.key"),
        "ha_token_file": str(tmp / "ha_token"),
        "panel_key_file": str(tmp / "panel.keys"),
        "counter_path": str(tmp / "counters.json"),
        "listen_host": "127.0.0.1",
        "listen_port": 8443,
    }


def write_local(tmp, **overrides):
    data = local_paths(tmp)
    data.update(overrides)
    path = Path(tmp) / "local.json"
    path.write_text(json.dumps(data))
    return path


def mint_bench(tmp, name):
    subprocess.check_call(
        ["sh", str(ROOT / "scripts" / "make_bench_ca.sh"), name, str(tmp)],
        cwd=str(ROOT),
    )
    return (
        Path(tmp) / "bench-ca.pem",
        Path(tmp) / "bench-server.pem",
        Path(tmp) / "bench-server.key",
    )
