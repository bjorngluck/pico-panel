# Home Assistant lights for the panel. Stdlib only. The token stays in
# /data/config/ha.json and is never logged.

import json
import os
import ssl
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TIMEOUT_S = 4
ALLOWED_DOMAINS = ("light", "switch", "input_boolean", "fan")
UNAVAILABLE = ("unavailable", "unknown", None)


class LightsError(Exception):
    """A clean JSON error for the panel. status is the HTTP code."""

    def __init__(self, status, error):
        Exception.__init__(self, error)
        self.status = status
        self.error = error


def config_dir(data_dir):
    return os.path.join(data_dir, "config")


def _read_json(path):
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        try:
            return json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()


def _safe_id(value):
    text = str(value or "").strip()
    if not text:
        return ""
    for ch in text:
        if not (ch.isalnum() or ch in "-_"):
            return ""
    return text


def load_ha(folder):
    """Return ha.json fields, or None when the file is missing or invalid."""
    data = _read_json(os.path.join(folder, "ha.json"))
    if not isinstance(data, dict):
        return None
    url = str(data.get("url") or "").strip().rstrip("/")
    token = str(data.get("token") or "").strip()
    if not url or not token:
        return None
    if not (url.startswith("https://") or url.startswith("http://")):
        return None
    verify = data.get("verify_tls", True)
    return {"url": url, "token": token, "verify_tls": bool(verify)}


def load_lights(folder):
    """Return every valid lights.json item. There is no item cap."""
    data = _read_json(os.path.join(folder, "lights.json"))
    if not isinstance(data, list):
        return None
    found = []
    seen = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        light_id = _safe_id(item.get("id"))
        label = str(item.get("label") or "").strip()
        entity_id = str(item.get("entity_id") or "").strip()
        if not light_id or not label or "." not in entity_id:
            continue
        if light_id in seen:
            continue
        seen.add(light_id)
        found.append({
            "id": light_id,
            "label": label,
            "entity_id": entity_id,
        })
    if not found:
        return None
    return found


def _configured(folder):
    ha = load_ha(folder)
    lights = load_lights(folder)
    if ha is None or lights is None:
        raise LightsError(503, "lights not configured")
    return ha, lights


def _ssl_context(verify_tls):
    if verify_tls:
        return ssl.create_default_context()
    return ssl._create_unverified_context()


def _request(ha, method, path, body=None):
    url = ha["url"] + path
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + ha["token"])
    req.add_header("Content-Type", "application/json")
    kwargs = {"timeout": TIMEOUT_S}
    if url.startswith("https://"):
        kwargs["context"] = _ssl_context(ha["verify_tls"])
    try:
        with urllib.request.urlopen(req, **kwargs) as resp:
            raw = resp.read()
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        return None
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError):
        return None


def _state_of(ha, entity_id):
    payload = _request(ha, "GET", "/api/states/" + entity_id)
    if not isinstance(payload, dict):
        return None
    return payload.get("state")


def _view(item, state):
    return {
        "id": item["id"],
        "label": item["label"],
        "on": state == "on",
        "available": state not in UNAVAILABLE,
    }


def list_lights(folder):
    """Live state for every configured light. Missing config is 503."""
    ha, lights = _configured(folder)
    workers = min(8, len(lights))
    if workers < 1:
        return []

    def fetch(item):
        return _view(item, _state_of(ha, item["entity_id"]))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(fetch, lights))


def _find(lights, light_id):
    want = _safe_id(light_id)
    if not want:
        return None
    for item in lights:
        if item["id"] == want:
            return item
    return None


def toggle_light(folder, light_id, want_on=None):
    """Set or toggle one allow-listed light. Unknown ids are 404."""
    ha, lights = _configured(folder)
    item = _find(lights, light_id)
    if item is None:
        raise LightsError(404, "unknown light")
    domain = item["entity_id"].split(".", 1)[0]
    if domain not in ALLOWED_DOMAINS:
        raise LightsError(404, "unknown light")
    if want_on is True or want_on is False:
        service = "turn_on" if want_on else "turn_off"
        posted = _request(
            ha, "POST", "/api/services/" + domain + "/" + service,
            {"entity_id": item["entity_id"]})
        if posted is None:
            raise LightsError(502, "lights unavailable")
        return {
            "id": item["id"],
            "label": item["label"],
            "on": want_on,
            "available": True,
        }
    posted = _request(
        ha, "POST", "/api/services/" + domain + "/toggle",
        {"entity_id": item["entity_id"]})
    if posted is None:
        raise LightsError(502, "lights unavailable")
    state = None
    if isinstance(posted, list):
        for changed in posted:
            if (
                isinstance(changed, dict)
                and changed.get("entity_id") == item["entity_id"]
                and "state" in changed
            ):
                state = changed.get("state")
                break
    elif isinstance(posted, dict) and posted.get("entity_id") == item["entity_id"]:
        if "state" in posted:
            state = posted.get("state")
    if state is None:
        state = _state_of(ha, item["entity_id"])
    return _view(item, state)
