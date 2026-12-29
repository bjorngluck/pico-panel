# Non-secret settings. Paths and the listen port may come from the environment
# or from one JSON file. Key material is refused if it shows up in the environment.

import json
import os

_FILE_KEYS = (
    "host", "port", "cert_file", "key_file", "publish", "data", "log_level", "src",
)
_ENV = {
    "GATEWAY_HOST": ("host", str),
    "GATEWAY_PORT": ("port", int),
    "GATEWAY_CERT_FILE": ("cert_file", str),
    "GATEWAY_KEY_FILE": ("key_file", str),
    "GATEWAY_PUBLISH": ("publish", str),
    "GATEWAY_DATA": ("data", str),
    "GATEWAY_LOG_LEVEL": ("log_level", str),
    "GATEWAY_SRC": ("src", str),
}
_BANNED = ("GATEWAY_SECRET", "GATEWAY_TOKEN", "GATEWAY_PASSWORD", "GATEWAY_HMAC_KEY")


def defaults():
    return {
        "host": "0.0.0.0",
        "port": 10443,
        "cert_file": "/certs/fullchain.pem",
        "key_file": "/certs/tls.key",
        "publish": "/releases",
        "data": "/data",
        "log_level": "info",
        "src": "",
    }


def load_config(env=None):
    real = env is None
    if env is None:
        env = os.environ
    for name in _BANNED:
        if env.get(name):
            raise SystemExit("refusing a secret in the environment")
    cfg = defaults()
    if real:
        path = env.get("GATEWAY_CONFIG", "/etc/gateway/gateway.json")
    else:
        path = env.get("GATEWAY_CONFIG", "")
    if path and os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            file_cfg = json.load(handle)
        if isinstance(file_cfg, dict):
            for key in _FILE_KEYS:
                if key in file_cfg:
                    cfg[key] = file_cfg[key]
    for env_name, (key, cast) in _ENV.items():
        if not env.get(env_name):
            continue
        value = env[env_name]
        if "BEGIN " in value:
            raise SystemExit("refusing a secret in the environment")
        cfg[key] = cast(value)
    cfg["port"] = int(cfg["port"])
    return cfg
