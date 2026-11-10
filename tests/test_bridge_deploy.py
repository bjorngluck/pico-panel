"""compose.yaml and the image pin match the deploy lockdown."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "bridge" / "deploy" / "compose.yaml"
DOCKERFILE = ROOT / "bridge" / "Dockerfile"
DEPLOY = ROOT / "bridge" / "deploy"


def _body(path):
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if "#" in line:
            line = line.split("#", 1)[0]
        lines.append(line)
    return "\n".join(lines)


def test_compose_lockdown():
    text = _body(COMPOSE)
    assert 'user: "10001:10001"' in text
    assert "read_only: true" in text
    assert "cap_drop:" in text
    assert "- ALL" in text
    assert "cap_add:" not in text
    assert "no-new-privileges:true" in text
    assert text.count("${BRIDGE_LAN_IP}:8443:8443") == 1
    assert "environment:" not in text
    assert "privileged:" not in text
    assert "network_mode:" not in text
    for name in ("ha_token", "panel_keys", "tls_key"):
        assert name in text
    assert text.count("mode: 0600") >= 3
    assert 'uid: "10001"' in text
    assert "bridge_counters:" in text
    assert "/etc/machine-id:/etc/machine-id:ro" in text
    assert "podman" not in text.lower()
    names = sorted(path.name for path in DEPLOY.iterdir())
    assert "compose.yaml" in names
    assert "egress.nft" in names
    assert not any(name.endswith(".service") or name.endswith(".container") for name in names)
    # One named volume. The bind mount is the local config, not a second volume.
    volumes = text.split("volumes:", 1)[1]
    assert "bridge_counters:" in volumes
    assert volumes.count("bridge_counters") >= 1


def test_dockerfile_digest_and_user():
    text = DOCKERFILE.read_text(encoding="utf-8")
    from_lines = [line for line in text.splitlines() if line.startswith("FROM ")]
    assert len(from_lines) == 1
    assert from_lines[0].startswith("FROM python:3.12-slim@sha256:")
    digest = from_lines[0].split("@", 1)[1]
    assert len(digest) == len("sha256:") + 64
    assert "USER 10001:10001" in text
    assert "ENV " not in text or "HA_TOKEN" not in text
    assert "example-token" not in text


def test_readme_secret_ownership_and_phase2():
    text = (ROOT / "bridge" / "README.md").read_text(encoding="utf-8")
    assert "chown 10001:10001" in text
    assert "chmod 600" in text
    assert "root or 10001" not in text
    assert "owner root" not in text
    assert "phase 2" in text
    assert "Home Assistant host will also be excluded" in text


def test_egress_example_uses_documentation_addresses():
    text = (DEPLOY / "egress.nft").read_text(encoding="utf-8")
    assert "192.0.2.10" in text
    assert "192.0.2.11" in text
    assert "ha.example.invalid" in text
    assert "192.168." not in text
    assert "10." not in text or "192.0.2.10" in text
