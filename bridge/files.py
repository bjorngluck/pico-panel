"""Small file helpers. Secret files must be mode 600 before they are read."""

from __future__ import annotations

import os
import stat


class ConfigError(ValueError):
    """The bridge refuses to start or to load this config."""


def require_mode_600(path, label):
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError as exc:
        raise ConfigError("%s is missing" % label) from exc
    if mode != 0o600:
        raise ConfigError("%s must be mode 600" % label)


def read_secret(path, label):
    require_mode_600(path, label)
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read().strip()


def atomic_write(path, data):
    slash = path.rfind("/")
    if slash > 0:
        folder = path[:slash]
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
    tmp = path + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
