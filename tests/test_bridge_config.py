"""Allow-list load, plaintext refusal, and mode 600."""

from __future__ import annotations

import json
import os

import pytest

from bridge.config import (
    HIGH_WATER_N,
    load_local_data,
    load_public,
    load_public_data,
    parse_ha_url,
    refuse_secret_environment,
)
from bridge.files import ConfigError
from bridge.identity import read_host_identity
from bridge.main import boot, main
from tests.bridge_lab import local_paths, public_example, write_local, write_mode, write_public


def test_example_policy_loads():
    policy = load_public_data(public_example())
    panel = policy["panel-example"]
    assert "light.example_1" in panel.read
    assert "sensor.example_temp" in panel.read
    toggle = panel.actions["toggle_example_1"]
    assert toggle.service == "light.toggle"
    assert toggle.target == "light.example_1"
    bright = panel.actions["brightness_example_1"]
    assert bright.brightness == 180
    assert HIGH_WATER_N == 64


@pytest.mark.parametrize(
    "service,target,action_id",
    [
        ("lock.unlock", "lock.example_1", "unlock_example_1"),
        ("alarm_control_panel.alarm_disarm", "alarm_control_panel.example_1", "disarm_example_1"),
        ("cover.open_cover", "cover.example_1", "open_example_1"),
        ("garage.open", "garage.example_1", "open_garage_example"),
        ("fleet.patch_all", "light.example_1", "fleet.patch_all"),
        ("light.toggle", "light.example_1", "confirm_pin"),
    ],
)
def test_sensitive_actions_refused(service, target, action_id):
    data = public_example()
    data["panels"]["panel-example"]["actions"] = {
        action_id: {"service": service, "target": target}
    }
    if target.startswith("light."):
        pass
    else:
        data["panels"]["panel-example"]["read"] = [target, "light.example_1"]
    with pytest.raises(ConfigError, match="refused"):
        load_public_data(data)


def test_lock_on_the_read_list_is_refused():
    data = public_example()
    data["panels"]["panel-example"]["read"] = ["lock.example_1"]
    with pytest.raises(ConfigError, match="refused"):
        load_public_data(data)


def test_brightness_range():
    data = public_example()
    actions = data["panels"]["panel-example"]["actions"]
    actions["brightness_example_1"]["brightness"] = 256
    with pytest.raises(ConfigError, match="brightness"):
        load_public_data(data)
    actions["brightness_example_1"]["brightness"] = True
    with pytest.raises(ConfigError, match="brightness"):
        load_public_data(data)
    del actions["brightness_example_1"]["brightness"]
    with pytest.raises(ConfigError, match="brightness"):
        load_public_data(data)


def test_switch_toggle_refused():
    data = public_example()
    data["panels"]["panel-example"]["actions"]["toggle_example_1"] = {
        "service": "switch.toggle",
        "target": "switch.example_1",
    }
    data["panels"]["panel-example"]["read"].append("switch.example_1")
    with pytest.raises(ConfigError):
        load_public_data(data)


def test_public_config_rejects_an_ha_url(tmp_path):
    data = public_example()
    data["ha_url"] = "wss://ha.example.invalid/api/websocket"
    path = tmp_path / "public.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ConfigError):
        load_public(path)


@pytest.mark.parametrize(
    "url",
    [
        "ws://ha.example.invalid/api/websocket",
        "http://ha.example.invalid/api",
        "http://192.0.2.10/api",
    ],
)
def test_plaintext_url_refused(url):
    with pytest.raises(ConfigError, match="plaintext"):
        parse_ha_url(url)


def test_plaintext_flag_is_refused_even_with_wss():
    data = local_paths_without_files()
    data["ha_allow_plaintext"] = True
    data["ha_url"] = "wss://ha.example.invalid/api/websocket"
    with pytest.raises(ConfigError, match="plaintext"):
        load_local_data(data)


def test_wss_accepted_without_ha_ca():
    data = local_paths_without_files()
    loaded = load_local_data(data)
    assert loaded["ha_url"].startswith("wss://")
    assert loaded["ha_ca"] is None


def local_paths_without_files():
    return {
        "ha_url": "wss://ha.example.invalid/api/websocket",
        "tls_cert": "local/tls.pem",
        "tls_key": "local/tls.key",
        "ha_token_file": "local/ha_token",
        "panel_key_file": "local/panel.keys",
        "counter_path": "local/counters.json",
        "listen_host": "127.0.0.1",
        "listen_port": 8443,
    }


def test_loose_token_refuses_start(tmp_path):
    local = write_local(tmp_path)
    os.chmod(tmp_path / "ha_token", 0o644)
    public = write_public(tmp_path / "public.json")
    with pytest.raises(ConfigError, match="HA token file"):
        boot(str(local), str(public), machine_id_path=str(tmp_path / "machine-id"))


def test_loose_panel_key_refuses_start(tmp_path):
    write_mode(tmp_path / "ha_token", "example-token\n", 0o600)
    write_mode(tmp_path / "panel.keys", "PHPK1.panel-example." + ("ab" * 32) + "\n", 0o644)
    write_mode(tmp_path / "tls.key", "example-tls-key\n", 0o600)
    data = local_paths(tmp_path)
    # local_paths rewrites the key as 600. Force 644 again.
    os.chmod(tmp_path / "panel.keys", 0o644)
    path = tmp_path / "local.json"
    path.write_text(json.dumps(data))
    public = write_public(tmp_path / "public.json")
    with pytest.raises(ConfigError, match="panel key file"):
        boot(str(path), str(public), machine_id_path=str(tmp_path / "machine-id"))


def test_mode_600_boots_and_exposes_identity(tmp_path):
    (tmp_path / "machine-id").write_text("machine-example\n")
    local = write_local(tmp_path)
    public = write_public(tmp_path / "public.json")
    app = boot(
        str(local),
        str(public),
        machine_id_path=str(tmp_path / "machine-id"),
    )
    assert app.identity["machine_id"] == "machine-example"
    assert "hostname" not in app.identity
    assert "fleet.patch_all" in app.identity["exclude"]
    saved = json.loads((tmp_path / "identity.json").read_text())
    assert saved["machine_id"] == "machine-example"
    assert saved["exclude"] == ["fleet.patch_all"]
    assert app.status()["identity"]["machine_id"] == "machine-example"


def test_machine_id_present_missing_and_empty(tmp_path):
    present = tmp_path / "machine-id"
    present.write_text("machine-example\n")
    identity = read_host_identity(str(present))
    assert identity == {
        "machine_id": "machine-example",
        "exclude": ["fleet.patch_all"],
    }
    text = open(
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "bridge", "identity.py"),
        encoding="utf-8",
    ).read()
    assert "gethostname" not in text

    with pytest.raises(ConfigError, match="missing"):
        read_host_identity(str(tmp_path / "absent"))

    empty = tmp_path / "empty-id"
    empty.write_text(" \n")
    with pytest.raises(ConfigError, match="empty"):
        read_host_identity(str(empty))

    local = write_local(tmp_path)
    public = write_public(tmp_path / "public.json")
    with pytest.raises(ConfigError, match="missing"):
        boot(str(local), str(public), machine_id_path=str(tmp_path / "absent"))
    with pytest.raises(ConfigError, match="empty"):
        boot(str(local), str(public), machine_id_path=str(empty))


_SENTINEL = "sentinel-value-9f3c2a"


@pytest.mark.parametrize(
    "name",
    [
        "HA_TOKEN",
        "BRIDGE_TLS_KEY",
        "PANEL_KEYS",
        "ha_token",
        "HASS_TOKEN",
        "HOMEASSISTANT_TOKEN",
    ],
)
def test_secret_env_refuses_start(monkeypatch, capsys, name):
    monkeypatch.setenv(name, _SENTINEL)
    with pytest.raises(ConfigError, match=name) as caught:
        refuse_secret_environment()
    assert _SENTINEL not in str(caught.value)
    with pytest.raises(ConfigError, match=name) as caught_boot:
        boot("/no/local.json", "/no/public.json")
    assert _SENTINEL not in str(caught_boot.value)
    code = main(["/no/local.json", "/no/public.json"])
    assert code != 0
    captured = capsys.readouterr()
    assert _SENTINEL not in captured.out
    assert _SENTINEL not in captured.err
    assert name in captured.out
    assert "refused secret in the environment" in captured.out


def test_empty_secret_env_is_still_refused_and_value_is_absent():
    with pytest.raises(ConfigError, match="HA_TOKEN") as caught:
        refuse_secret_environment({"HA_TOKEN": ""})
    assert str(caught.value) == "refused secret in the environment: HA_TOKEN"
    with pytest.raises(ConfigError) as caught_many:
        refuse_secret_environment(
            {"PANEL_KEYS": "one-value", "ha_token": "other-value"}
        )
    message = str(caught_many.value)
    assert message == "refused secret in the environment: ha_token, PANEL_KEYS"
    assert "one-value" not in message
    assert "other-value" not in message


def test_gpg_key_does_not_refuse(monkeypatch, capsys):
    monkeypatch.setenv("GPG_KEY", _SENTINEL)
    refuse_secret_environment({"GPG_KEY": _SENTINEL})
    code = main(["/no/local.json", "/no/public.json"])
    assert code != 0
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "refused secret" not in text
    assert _SENTINEL not in text


def test_allowed_and_unrelated_env_names_do_not_refuse(monkeypatch, capsys):
    env = {
        "BRIDGE_LAN_IP": "192.0.2.20",
        "BRIDGE_PORT": "8443",
        "bridge_log_level": "INFO",
        "PATH": "/opt/keyring/bin",
        "HOME": "/home/user",
    }
    refuse_secret_environment(env)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    code = main(["/no/local.json", "/no/public.json"])
    assert code != 0
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "refused secret" not in text
    assert "192.0.2.20" not in text
    assert "/opt/keyring/bin" not in text
