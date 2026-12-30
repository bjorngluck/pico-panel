# Editable panel settings. Overrides live in settings.json on flash root.

import json
import os

try:
    import config
except ImportError:
    from firmware import config


def _item(name, label, unit, lo, hi, step, kind="int"):
    return {
        "name": name,
        "label": label,
        "unit": unit,
        "min": lo,
        "max": hi,
        "step": step,
        "kind": kind,
    }


REGISTRY = (
    _item("DOCK_DIM_S", "Dock dim", "s", 5, 600, 5),
    _item("DOCK_DIM_PCT", "Dock dim", "%", 5, 80, 5),
    _item("DOCK_OFF_S", "Dock off", "s", 0, 1800, 30),
    _item("DOCK_WIFI_ALWAYS_ON", "Dock Wi-Fi", "", 0, 1, 1, "bool"),
    _item("BATT_DIM_S", "Batt dim", "s", 5, 300, 5),
    _item("BATT_DIM_PCT", "Batt dim", "%", 5, 80, 5),
    _item("BATT_OFF_S", "Batt off", "s", 0, 600, 10),
    _item("BATT_WIFI_OFF_GRACE_S", "Wi-Fi grace", "s", -1, 300, 5),
    _item("BATT_WIFI_WAKE_MIN", "Wi-Fi wake", "min", 0, 60, 1),
    _item("AUTO_BRIGHTNESS", "Auto bright", "", 0, 1, 1, "bool"),
    _item("AUTO_GAIN", "Auto gain", "x", 1, 4, 1),
    _item("ACTIVE_PCT", "Active", "%", 10, 100, 5),
    _item("BL_MIN", "Bright floor", "", 1000, 40000, 1000),
    _item("WAKE_ON_TOUCH", "Wake touch", "", 0, 1, 1, "bool"),
    _item("WAKE_ON_MOTION", "Wake motion", "", 0, 1, 1, "bool"),
    _item("WAKE_ON_DOCK", "Wake dock", "", 0, 1, 1, "bool"),
    _item("SWALLOW_WAKE_TAP", "Swallow wake", "", 0, 1, 1, "bool"),
    _item("LOW_BATT_CHIRP", "Low chirp", "", 0, 1, 1, "bool"),
    _item("VOLT_WARN_V", "Warn", "V", 3.0, 3.8, 0.05, "float"),
    _item("VOLT_CLEAR_V", "Clear", "V", 3.1, 3.9, 0.05, "float"),
    _item("VOLT_SHUTDOWN_V", "Protect", "V", 2.9, 3.6, 0.05, "float"),
    _item("VOLT_WAKE_V", "Wake volt", "V", 3.0, 3.7, 0.05, "float"),
    _item("VOLT_WINDOW", "Volt window", "", 1, 8, 1),
    _item("VOLT_SLEEP_MS", "Protect sleep", "ms", 60000, 1800000, 60000),
)

DEFAULTS = {}
for _entry in REGISTRY:
    DEFAULTS[_entry["name"]] = getattr(config, _entry["name"])


def spec(name):
    for item in REGISTRY:
        if item["name"] == name:
            return item
    return None


def current(name):
    return getattr(config, name, DEFAULTS.get(name))


def _coerce(item, value):
    kind = item["kind"]
    if kind == "bool":
        if value in (True, False):
            return bool(value)
        if value in (0, 1, "0", "1"):
            return bool(int(value))
        return None
    try:
        if kind == "float":
            number = float(value)
        else:
            number = int(value)
    except (TypeError, ValueError):
        return None
    if number < item["min"] or number > item["max"]:
        return None
    return number


def apply_value(name, value):
    item = spec(name)
    if item is None:
        return False
    coerced = _coerce(item, value)
    if coerced is None:
        setattr(config, name, DEFAULTS[name])
        return False
    setattr(config, name, coerced)
    return True


def apply_map(payload):
    if not isinstance(payload, dict):
        reset_defaults()
        return False
    ok = True
    for item in REGISTRY:
        name = item["name"]
        if name not in payload:
            setattr(config, name, DEFAULTS[name])
            continue
        if not apply_value(name, payload.get(name)):
            ok = False
    return ok


def reset_defaults():
    for name in DEFAULTS:
        setattr(config, name, DEFAULTS[name])


def snapshot():
    out = {}
    for item in REGISTRY:
        out[item["name"]] = current(item["name"])
    return out


def step_value(name, direction):
    item = spec(name)
    if item is None:
        return current(name)
    value = current(name)
    if item["kind"] == "bool":
        value = not bool(value)
    else:
        value = value + (item["step"] * direction)
        if value < item["min"]:
            value = item["min"]
        if value > item["max"]:
            value = item["max"]
        if item["kind"] == "float":
            value = int(value * 100 + 0.5) / 100.0
    setattr(config, name, value)
    return value


def format_value(name):
    item = spec(name)
    value = current(name)
    if item is None:
        return str(value)
    if item["kind"] == "bool":
        return "On" if value else "Off"
    if item["kind"] == "float":
        text = "%.2f" % float(value)
    else:
        text = str(int(value))
    if item["unit"]:
        return text + " " + item["unit"]
    return text


def page_count():
    rows = config.SETTINGS_ROWS
    total = len(REGISTRY)
    pages = total // rows
    if total % rows:
        pages += 1
    if pages < 1:
        pages = 1
    return pages


def page_items(page):
    rows = config.SETTINGS_ROWS
    start = int(page) * rows
    return REGISTRY[start:start + rows]


def _path(root):
    if root.endswith("/"):
        return root + config.SETTINGS_PATH
    return root + "/" + config.SETTINGS_PATH


def load(root):
    path = _path(root)
    try:
        handle = open(path, "rb")
    except OSError:
        reset_defaults()
        return False
    try:
        try:
            payload = json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            reset_defaults()
            return False
    finally:
        handle.close()
    return apply_map(payload)


def save(root):
    path = _path(root)
    tmp = path + ".tmp"
    raw = json.dumps(snapshot()).encode("utf-8")
    handle = open(tmp, "wb")
    try:
        handle.write(raw)
    finally:
        handle.close()
    os.rename(tmp, path)
    return True
