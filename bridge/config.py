"""Allow-lists and the gitignored local config.

The public file holds read ids and light actions only. Locks, alarms, covers,
PIN and fleet actions are refused here, before the process serves anything.
The HA URL, token path and TLS paths live only in the local file.
"""

from __future__ import annotations

import json
import os
from urllib.parse import urlsplit

from bridge.files import ConfigError

# The panel reboot gap. The bridge stores the last accepted counter and
# accepts a later one, including a jump of this size after a restart.
HIGH_WATER_N = 64

FORBIDDEN_DOMAINS = frozenset(
    {
        "lock",
        "alarm",
        "alarm_control_panel",
        "cover",
        "garage",
    }
)
SENSITIVE_TOKENS = frozenset(
    {"pin", "fleet", "lock", "alarm", "cover", "garage", "unlock", "disarm", "arm"}
)
ALLOWED_SERVICES = frozenset({"light.toggle", "light.turn_on"})
ACTION_KEYS = frozenset({"service", "target", "brightness"})

# Host settings. Not secret material. The process does not read a log level.
ALLOWED_ENV_NAMES = frozenset({"BRIDGE_LAN_IP", "BRIDGE_PORT", "BRIDGE_LOG_LEVEL"})
_SECRET_ENV_PREFIXES = (
    "BRIDGE_",
    "HA_",
    "HASS_",
    "HOMEASSISTANT_",
    "PANEL_",
    "TLS_",
)
_SECRET_ENV_MARKERS = ("TOKEN", "SECRET", "KEY", "PASSWORD", "PANEL_KEYS")


def refuse_secret_environment(environ=None):
    """Refuse secret-bearing environment variables at startup.

    The error names the variable. It never includes the value.
    """
    env = os.environ if environ is None else environ
    found = []
    for name in env:
        upper = name.upper()
        if upper in ALLOWED_ENV_NAMES:
            continue
        if not upper.startswith(_SECRET_ENV_PREFIXES):
            continue
        if any(marker in upper for marker in _SECRET_ENV_MARKERS):
            found.append(name)
    if found:
        found.sort(key=str.upper)
        raise ConfigError("refused secret in the environment: %s" % ", ".join(found))


def _tokens(text):
    low = text.lower()
    parts = []
    for chunk in low.replace("-", ".").replace("_", ".").split("."):
        if chunk:
            parts.append(chunk)
    return parts


def is_sensitive(text):
    if not isinstance(text, str) or not text:
        return False
    low = text.lower()
    if "patch_all" in low or "patch-all" in low:
        return True
    for part in _tokens(text):
        if part in SENSITIVE_TOKENS or part.startswith("alarm"):
            return True
    domain = low.split(".", 1)[0]
    return domain in FORBIDDEN_DOMAINS


def _entity_ok(entity_id):
    if not isinstance(entity_id, str) or entity_id.count(".") != 1:
        return False
    if "*" in entity_id or " " in entity_id:
        return False
    domain, name = entity_id.split(".", 1)
    if not domain or not name:
        return False
    for part in (domain, name):
        if not part[0].isalpha():
            return False
        for char in part:
            if not (char.islower() or char.isdigit() or char == "_"):
                return False
    return True


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def parse_ha_url(url):
    if not isinstance(url, str) or not url:
        raise ConfigError("HA URL is missing")
    low = url.lower()
    if low.startswith("ws://") or low.startswith("http://"):
        raise ConfigError("plaintext URL refused")
    if "ws://" in low or "http://" in low:
        raise ConfigError("plaintext URL refused")
    parsed = urlsplit(url)
    if parsed.scheme != "wss":
        raise ConfigError("HA URL must be wss")
    if parsed.username or parsed.password:
        raise ConfigError("HA URL must not carry credentials")
    if not parsed.hostname:
        raise ConfigError("HA URL missing host")
    return url


class Action:
    def __init__(self, action_id, service, target, brightness):
        self.action_id = action_id
        self.service = service
        self.target = target
        self.brightness = brightness


class PanelPolicy:
    def __init__(self, panel_id, read, actions):
        self.panel_id = panel_id
        self.read = read
        self.actions = actions


def _load_action(action_id, body, read):
    if not isinstance(body, dict):
        raise ConfigError("action %s is not an object" % action_id)
    extra = set(body) - ACTION_KEYS
    if extra:
        raise ConfigError("action %s has unknown fields" % action_id)
    service = body.get("service")
    target = body.get("target")
    if is_sensitive(action_id) or is_sensitive(service or "") or is_sensitive(target or ""):
        raise ConfigError("refused sensitive action %s" % action_id)
    if service not in ALLOWED_SERVICES:
        raise ConfigError("only light toggle and brightness are allowed")
    if not _entity_ok(target) or not target.startswith("light."):
        raise ConfigError("action target must be a light")
    if target not in read:
        raise ConfigError("action target is not on the read allow-list")
    brightness = None
    if service == "light.turn_on":
        if "brightness" not in body:
            raise ConfigError("brightness required")
        brightness = body["brightness"]
        if isinstance(brightness, bool) or not isinstance(brightness, int):
            raise ConfigError("brightness range")
        if brightness < 0 or brightness > 255:
            raise ConfigError("brightness range")
    elif "brightness" in body:
        raise ConfigError("brightness only on light.turn_on")
    return Action(action_id, service, target, brightness)


def load_public_data(data):
    if not isinstance(data, dict) or set(data) != {"panels"}:
        raise ConfigError("public config must contain only panels")
    panels = data["panels"]
    if not isinstance(panels, dict) or not panels:
        raise ConfigError("panels missing")
    loaded = {}
    seen_actions = set()
    for panel_id, body in panels.items():
        if not isinstance(panel_id, str) or is_sensitive(panel_id):
            raise ConfigError("refused panel id")
        if not isinstance(body, dict):
            raise ConfigError("panel policy is not an object")
        read_list = body.get("read")
        actions = body.get("actions")
        if set(body) - {"read", "actions"}:
            raise ConfigError("panel policy has unknown fields")
        if not isinstance(read_list, list) or not read_list:
            raise ConfigError("read allow-list is empty")
        read = []
        for entity_id in read_list:
            if is_sensitive(entity_id):
                raise ConfigError("refused sensitive read")
            if not _entity_ok(entity_id):
                raise ConfigError("entity id")
            if entity_id not in read:
                read.append(entity_id)
        if not isinstance(actions, dict) or not actions:
            raise ConfigError("action allow-list is empty")
        mapped = {}
        for action_id, spec in actions.items():
            if action_id in seen_actions:
                raise ConfigError("duplicate action id")
            seen_actions.add(action_id)
            mapped[action_id] = _load_action(action_id, spec, read)
        loaded[panel_id] = PanelPolicy(panel_id, read, mapped)
    return loaded


def load_public(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return load_public_data(data)


def load_local_data(data):
    if not isinstance(data, dict):
        raise ConfigError("local config must be an object")
    if "ha_allow_plaintext" in data:
        raise ConfigError("plaintext is refused")
    for text in _walk_strings(data):
        low = text.lower()
        if low.startswith("ws://") or low.startswith("http://"):
            raise ConfigError("plaintext URL refused")
        if "ws://" in low or "http://" in low:
            raise ConfigError("plaintext URL refused")
    required = (
        "ha_url",
        "tls_cert",
        "tls_key",
        "ha_token_file",
        "panel_key_file",
        "counter_path",
        "listen_host",
        "listen_port",
    )
    for key in required:
        if key not in data:
            raise ConfigError("local config missing %s" % key)
    ha_url = parse_ha_url(data["ha_url"])
    ha_ca = data.get("ha_ca") or None
    if ha_ca is not None and not isinstance(ha_ca, str):
        raise ConfigError("ha_ca must be a path")
    ota_dir = data.get("ota_dir") or None
    if ota_dir is not None and not isinstance(ota_dir, str):
        raise ConfigError("ota_dir must be a path")
    pair_secret_file = data.get("pair_secret_file") or None
    if pair_secret_file is not None and not isinstance(pair_secret_file, str):
        raise ConfigError("pair_secret_file must be a path")
    pair_panel_id = data.get("pair_panel_id") or None
    if pair_panel_id is not None and not isinstance(pair_panel_id, str):
        raise ConfigError("pair_panel_id must be a panel id")
    port = data["listen_port"]
    if isinstance(port, bool) or not isinstance(port, int) or port < 1 or port > 65535:
        raise ConfigError("listen_port")
    host = data["listen_host"]
    if not isinstance(host, str) or not host or host == "*":
        raise ConfigError("listen_host")
    return {
        "ha_url": ha_url,
        "ha_ca": ha_ca,
        "tls_cert": data["tls_cert"],
        "tls_key": data["tls_key"],
        "ha_token_file": data["ha_token_file"],
        "panel_key_file": data["panel_key_file"],
        "counter_path": data["counter_path"],
        "listen_host": host,
        "listen_port": port,
        "ota_dir": ota_dir,
        "pair_secret_file": pair_secret_file,
        "pair_panel_id": pair_panel_id,
    }


def load_local(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return load_local_data(data)
