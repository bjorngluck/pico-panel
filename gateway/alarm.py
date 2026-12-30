# Home Assistant alarm for the panel. Stdlib only. The code stays in
# /data/config/alarm.json and is never logged or returned.

import json
import os
import time

import gateway.ha as ha
import gateway.store as store

PANIC_GAP_S = 30
OPEN_STATES = ("on", "open", "true")
BYPASS_ON = ("on", "true")


class AlarmError(Exception):
    """A clean JSON error for the panel. status is the HTTP code."""

    def __init__(self, status, error):
        Exception.__init__(self, error)
        self.status = status
        self.error = error


def load_alarm(folder):
    """Return alarm.json fields, or None when the file is missing or invalid."""
    data = ha._read_json(os.path.join(folder, "alarm.json"))
    if not isinstance(data, dict):
        return None
    panel = str(data.get("panel") or "").strip()
    if "." not in panel:
        return None
    code = str(data.get("code") or "")
    zones = []
    seen = set()
    raw_zones = data.get("zones")
    if isinstance(raw_zones, list):
        for item in raw_zones:
            parsed = _zone(item)
            if parsed is None or parsed["id"] in seen:
                continue
            seen.add(parsed["id"])
            zones.append(parsed)
    panic = _action(data.get("panic"))
    return {
        "panel": panel,
        "code": code,
        "zones": zones,
        "panic": panic,
    }


def _action(raw):
    if not isinstance(raw, dict):
        return None
    service = str(raw.get("service") or "").strip()
    entity_id = str(raw.get("entity_id") or "").strip()
    if "." not in service or "." not in entity_id:
        return None
    out = {"service": service, "entity_id": entity_id}
    extra = raw.get("data")
    if isinstance(extra, dict):
        out["data"] = extra
    return out


def _zone(raw):
    if not isinstance(raw, dict):
        return None
    zone_id = ha._safe_id(raw.get("id"))
    name = str(raw.get("name") or "").strip()
    sensor = str(raw.get("sensor") or "").strip()
    if not zone_id or not name or "." not in sensor:
        return None
    bypass = _action(raw.get("bypass"))
    unbypass = _action(raw.get("unbypass"))
    bypassed_entity = str(raw.get("bypassed_entity") or "").strip()
    if bypassed_entity and "." not in bypassed_entity:
        bypassed_entity = ""
    return {
        "id": zone_id,
        "name": name,
        "sensor": sensor,
        "bypass": bypass,
        "unbypass": unbypass,
        "bypassed_entity": bypassed_entity,
    }


def entity_ids(cfg):
    """Entities the shared cache must follow for this alarm config."""
    if not cfg:
        return []
    found = [cfg["panel"]]
    for zone in cfg.get("zones") or []:
        found.append(zone["sensor"])
        if zone.get("bypassed_entity"):
            found.append(zone["bypassed_entity"])
    return found


def configured(folder):
    ha_cfg = ha.load_ha(folder)
    alarm = load_alarm(folder)
    if ha_cfg is None or alarm is None:
        raise AlarmError(503, "alarm not configured")
    return ha_cfg, alarm


def _is_open(state):
    return str(state or "").strip().lower() in OPEN_STATES


def _is_bypassed(state):
    return str(state or "").strip().lower() in BYPASS_ON


def snapshot(folder, cache):
    """Cached alarm view. Missing config is 503. Does not call Home Assistant."""
    ha_cfg, alarm = configured(folder)
    del ha_cfg
    cache.reload()
    states, stale, age_ms = cache.states_view()
    zones = []
    ready = True
    panel_state = states.get(alarm["panel"])
    if panel_state in ha.UNAVAILABLE:
        ready = False
    for zone in alarm["zones"]:
        open_now = _is_open(states.get(zone["sensor"]))
        bypassed = False
        if zone.get("bypassed_entity"):
            bypassed = _is_bypassed(states.get(zone["bypassed_entity"]))
        if open_now and not bypassed:
            ready = False
        zones.append({
            "id": zone["id"],
            "name": zone["name"],
            "open": open_now,
            "bypassed": bypassed,
        })
    state = panel_state if panel_state not in (None, "") else "unknown"
    return {
        "state": state,
        "ready": bool(ready),
        "zones": zones,
        "stale": bool(stale),
        "age_ms": int(age_ms),
    }


def _service_path(service):
    domain, name = service.split(".", 1)
    return "/api/services/" + domain + "/" + name


def call_action(ha_cfg, action):
    if not action:
        raise AlarmError(503, "alarm not configured")
    body = {"entity_id": action["entity_id"]}
    extra = action.get("data")
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key == "code":
                continue
            body[key] = value
    posted = ha._request(ha_cfg, "POST", _service_path(action["service"]), body)
    if posted is None:
        raise AlarmError(502, "alarm unavailable")
    return posted


def _panel_call(ha_cfg, alarm, service, cache, want_state):
    body = {"entity_id": alarm["panel"]}
    if alarm.get("code"):
        body["code"] = alarm["code"]
    posted = ha._request(
        ha_cfg, "POST", "/api/services/alarm_control_panel/" + service, body)
    if posted is None:
        raise AlarmError(502, "alarm unavailable")
    cache.apply_state(alarm["panel"], want_state)
    return snapshot_from_cache(cache, alarm)


def snapshot_from_cache(cache, alarm):
    states, stale, age_ms = cache.states_view()
    zones = []
    ready = True
    panel_state = states.get(alarm["panel"])
    if panel_state in ha.UNAVAILABLE:
        ready = False
    for zone in alarm["zones"]:
        open_now = _is_open(states.get(zone["sensor"]))
        bypassed = False
        if zone.get("bypassed_entity"):
            bypassed = _is_bypassed(states.get(zone["bypassed_entity"]))
        if open_now and not bypassed:
            ready = False
        zones.append({
            "id": zone["id"],
            "name": zone["name"],
            "open": open_now,
            "bypassed": bypassed,
        })
    state = panel_state if panel_state not in (None, "") else "unknown"
    return {
        "state": state,
        "ready": bool(ready),
        "zones": zones,
        "stale": bool(stale),
        "age_ms": int(age_ms),
    }


def disarm(folder, cache):
    ha_cfg, alarm = configured(folder)
    return _panel_call(ha_cfg, alarm, "alarm_disarm", cache, "disarmed")


def arm_away(folder, cache):
    ha_cfg, alarm = configured(folder)
    return _panel_call(ha_cfg, alarm, "alarm_arm_away", cache, "armed_away")


def arm_home(folder, cache):
    ha_cfg, alarm = configured(folder)
    return _panel_call(ha_cfg, alarm, "alarm_arm_home", cache, "armed_home")


def set_bypass(folder, cache, zone_id, bypass):
    ha_cfg, alarm = configured(folder)
    want = ha._safe_id(zone_id)
    zone = None
    for item in alarm["zones"]:
        if item["id"] == want:
            zone = item
            break
    if zone is None:
        raise AlarmError(404, "unknown zone")
    action = zone["bypass"] if bypass else zone["unbypass"]
    if action is None:
        raise AlarmError(503, "alarm not configured")
    call_action(ha_cfg, action)
    entity_id = zone.get("bypassed_entity") or action["entity_id"]
    cache.apply_state(entity_id, "on" if bypass else "off")
    return snapshot_from_cache(cache, alarm)


def panic(folder, cache, confirm, last_panic, now):
    if confirm != "PANIC":
        raise AlarmError(400, "panic not confirmed")
    if last_panic and (now - last_panic) < PANIC_GAP_S:
        raise AlarmError(429, "panic rate limited")
    ha_cfg, alarm = configured(folder)
    if alarm.get("panic") is None:
        raise AlarmError(503, "alarm not configured")
    call_action(ha_cfg, alarm["panic"])
    return snapshot_from_cache(cache, alarm)


def log_action(data_dir, action, zone_id=None, ok=True):
    """Append one alarm action. The code is never written."""
    folder = store.logs_dir(data_dir)
    try:
        os.makedirs(folder, exist_ok=True)
        row = {
            "ts": int(time.time()),
            "action": str(action),
            "ok": bool(ok),
        }
        if zone_id:
            row["zone"] = str(zone_id)
        path = os.path.join(folder, "alarm.jsonl")
        handle = open(path, "ab")
        try:
            handle.write(json.dumps(row).encode("utf-8") + b"\n")
        finally:
            handle.close()
        os.chmod(path, 0o600)
    except OSError:
        return
