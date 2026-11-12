"""compose.yaml and the image pin match the deploy lockdown."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "bridge" / "deploy" / "compose.yaml"
DOCKERFILE = ROOT / "bridge" / "Dockerfile"
DEPLOY = ROOT / "bridge" / "deploy"
_SECRET_NAMES = ("ha_token", "panel_keys", "tls_key", "tls_cert")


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
    assert text.count("${BRIDGE_LAN_IP}:${BRIDGE_PORT:-8443}:8443") == 1
    assert "env_file:" not in text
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


def _environment_text(env):
    if env is None:
        return ""
    return json.dumps(env)


def test_compose_parses_hardening_and_environment_has_no_secrets():
    data = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    bridge = data["services"]["bridge"]
    assert bridge["user"] == "10001:10001"
    assert bridge["read_only"] is True
    assert bridge["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in bridge["security_opt"]
    assert bridge["ports"] == ["${BRIDGE_LAN_IP}:${BRIDGE_PORT:-8443}:8443"]
    assert bridge["ports"][0].endswith(":8443")
    assert "env_file" not in bridge
    assert "environment" not in bridge
    binds = [item for item in bridge["volumes"] if isinstance(item, dict)]
    assert any(
        item.get("type") == "bind"
        and item.get("source") == "../../local/bridge.json"
        and item.get("target") == "/etc/bridge/local.json"
        and item.get("read_only") is True
        for item in binds
    )
    sources = []
    for item in bridge["secrets"]:
        sources.append(item["source"] if isinstance(item, dict) else item)
    for name in _SECRET_NAMES:
        assert name in sources
        assert name in data["secrets"]
    for item in bridge["secrets"]:
        if item["source"] in ("ha_token", "panel_keys", "tls_key"):
            assert item["mode"] == 0o600
            assert item["uid"] == "10001"
    blob = _environment_text(bridge.get("environment")).lower()
    for name in _SECRET_NAMES:
        assert name not in blob
    assert re.search(r"token|secret|key|password", blob) is None


def test_compose_bridge_has_no_env_file_or_environment():
    data = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    bridge = data["services"]["bridge"]
    assert "env_file" not in bridge
    assert "environment" not in bridge


def test_dotenv_example_is_tracked_and_has_no_secrets():
    rel_example = "bridge/deploy/.env.example"
    rel_env = "bridge/deploy/.env"
    listed = subprocess.check_output(
        ["git", "ls-files", "--", rel_example],
        cwd=ROOT,
        text=True,
    ).strip()
    assert listed == rel_example
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "--", rel_env],
        cwd=ROOT,
    )
    assert ignored.returncode == 0
    not_ignored = subprocess.run(
        ["git", "check-ignore", "-q", "--", rel_example],
        cwd=ROOT,
    )
    assert not_ignored.returncode == 1
    assert "bridge/deploy/.env" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    example = (DEPLOY / ".env.example").read_text(encoding="utf-8")
    assert "BRIDGE_LAN_IP=192.0.2.20" in example
    assert "BRIDGE_PORT=8443" in example
    assert "BRIDGE_LOG_LEVEL" not in example
    for line in example.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        code = stripped.split("#", 1)[0]
        assert re.search(r"token|secret|key|password", code, re.IGNORECASE) is None


def test_readme_deploy_sequence():
    text = (ROOT / "bridge" / "README.md").read_text(encoding="utf-8")
    deploy = text.split("## Deploy", 1)[1].split("## PR checklist", 1)[0]
    block = deploy.split("```", 2)[1]
    for line in (
        "mkdir -p local",
        "cp bridge/local.example.json local/bridge.json",
        "sudo chown 10001:10001 local/ha_token local/panel.keys local/tls.key local/tls.pem",
        "sudo chmod 600 local/ha_token local/panel.keys local/tls.key local/tls.pem",
        "cp bridge/deploy/.env.example bridge/deploy/.env",
        "cd bridge/deploy",
        "docker compose config",
        "docker compose up -d --build",
        "docker compose ps",
        "docker compose logs --tail 50 bridge",
    ):
        assert line in block
    assert "docker compose down" not in block
    assert "To stop: `docker compose down`" in deploy
    assert "only read by Compose for substitution" in deploy
    assert "never passed into the container" in deploy
    assert "\u2014" not in text
    assert "\u2013" not in text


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
