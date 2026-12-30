# Home Assistant lights for the panel. Stdlib only. The token stays in
# /data/config/ha.json and is never logged.

import json
import os
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request

import gateway.ha_ws as ha_ws

TIMEOUT_S = 4
ALLOWED_DOMAINS = ("light", "switch", "input_boolean", "fan")
UNAVAILABLE = ("unavailable", "unknown", None)
REST_POLL_S = 10
STALE_MS = 30000
WS_BACKOFF_START_S = 1
WS_BACKOFF_MAX_S = 16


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


def _view(item, state, stale=False, age_ms=0):
    return {
        "id": item["id"],
        "label": item["label"],
        "on": state == "on",
        "available": state not in UNAVAILABLE,
        "stale": bool(stale),
        "age_ms": int(age_ms),
    }


class LightCache:
    """In-memory state for the entities in lights.json."""

    def __init__(self, folder, now=None):
        self.folder = folder
        self._now = now or time.time
        self._lock = threading.Lock()
        self._lights = []
        self._alarm_ids = []
        self._states = {}
        self._updated = {}
        self._ha = None
        self._mtime = None
        self._filled = False
        self._ws_up = False
        self._last_refresh = 0.0
        self._stop = False
        self._thread = None

    def start(self):
        self.reload(force=True)
        self.refresh_rest()
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self):
        self._stop = True

    def _file_mtime(self, name):
        try:
            return os.stat(os.path.join(self.folder, name)).st_mtime_ns
        except OSError:
            return None

    def reload(self, force=False):
        mtime = (
            self._file_mtime("lights.json"),
            self._file_mtime("ha.json"),
            self._file_mtime("alarm.json"),
        )
        if not force and mtime == self._mtime:
            return False
        ha = load_ha(self.folder)
        lights = load_lights(self.folder)
        import gateway.alarm as alarm_mod
        alarm = alarm_mod.load_alarm(self.folder)
        alarm_ids = alarm_mod.entity_ids(alarm)
        with self._lock:
            self._mtime = mtime
            self._ha = ha
            self._lights = list(lights or [])
            self._alarm_ids = list(alarm_ids)
            keep = {}
            stamps = {}
            wanted = []
            for item in self._lights:
                wanted.append(item["entity_id"])
            for entity_id in self._alarm_ids:
                wanted.append(entity_id)
            for entity_id in wanted:
                if entity_id in self._states:
                    keep[entity_id] = self._states[entity_id]
                    stamps[entity_id] = self._updated.get(entity_id, 0.0)
            self._states = keep
            self._updated = stamps
        return True

    def _wanted(self):
        wanted = {}
        for item in self._lights:
            wanted[item["entity_id"]] = True
        for entity_id in self._alarm_ids:
            wanted[entity_id] = True
        return wanted

    def refresh_rest(self):
        ha = None
        lights = []
        with self._lock:
            ha = self._ha
            wanted = self._wanted()
        if ha is None or not wanted:
            return False
        payload = _request(ha, "GET", "/api/states")
        if not isinstance(payload, list):
            return False
        now = self._now()
        with self._lock:
            for row in payload:
                if not isinstance(row, dict):
                    continue
                entity_id = row.get("entity_id")
                if entity_id not in wanted:
                    continue
                self._states[entity_id] = row.get("state")
                self._updated[entity_id] = now
            self._last_refresh = now
            self._filled = True
        return True

    def apply_state(self, entity_id, state):
        now = self._now()
        with self._lock:
            if entity_id not in self._wanted():
                return False
            self._states[entity_id] = state
            self._updated[entity_id] = now
            self._last_refresh = now
            self._filled = True
        return True

    def apply_toggle(self, result):
        if not isinstance(result, dict):
            return
        light_id = result.get("id")
        with self._lock:
            entity_id = None
            for item in self._lights:
                if item["id"] == light_id:
                    entity_id = item["entity_id"]
                    break
        if entity_id is None:
            return
        state = "on" if result.get("on") else "off"
        if result.get("available") is False:
            state = "unavailable"
        self.apply_state(entity_id, state)

    def states_view(self):
        now = self._now()
        with self._lock:
            ws_up = self._ws_up
            last = self._last_refresh
            states = dict(self._states)
        age_ms = 0
        if last:
            age_ms = int((now - last) * 1000)
            if age_ms < 0:
                age_ms = 0
        stale = (not ws_up) and (last == 0 or age_ms > STALE_MS)
        return states, stale, age_ms

    def snapshot(self):
        self.reload()
        ha, lights = _configured(self.folder)
        del ha
        now = self._now()
        with self._lock:
            ws_up = self._ws_up
            last = self._last_refresh
            states = dict(self._states)
            stamps = dict(self._updated)
        age_refresh = 0
        if last:
            age_refresh = int((now - last) * 1000)
            if age_refresh < 0:
                age_refresh = 0
        stale = (not ws_up) and (last == 0 or age_refresh > STALE_MS)
        out = []
        for item in lights:
            entity_id = item["entity_id"]
            stamp = stamps.get(entity_id, last)
            age_ms = 0
            if stamp:
                age_ms = int((now - stamp) * 1000)
                if age_ms < 0:
                    age_ms = 0
            out.append(_view(item, states.get(entity_id), stale=stale, age_ms=age_ms))
        return out

    def set_ws_up(self, up):
        with self._lock:
            self._ws_up = bool(up)

    def _run(self):
        backoff = WS_BACKOFF_START_S
        last_poll = 0.0
        while not self._stop:
            if self.reload():
                self.refresh_rest()
            if self._ws_loop():
                backoff = WS_BACKOFF_START_S
                continue
            now = self._now()
            if now - last_poll >= REST_POLL_S:
                self.refresh_rest()
                last_poll = now
            time.sleep(backoff)
            backoff *= 2
            if backoff > WS_BACKOFF_MAX_S:
                backoff = WS_BACKOFF_MAX_S

    def _ws_loop(self):
        with self._lock:
            ha = self._ha
            wanted = self._wanted()
        if ha is None or not wanted:
            return False
        sock = None
        try:
            sock = ha_ws.connect(ha["url"], verify_tls=ha["verify_tls"])
            hello = ha_ws.recv_json(sock)
            if not isinstance(hello, dict) or hello.get("type") != "auth_required":
                return False
            ha_ws.send_json(sock, {"type": "auth", "access_token": ha["token"]})
            auth = ha_ws.recv_json(sock)
            if not isinstance(auth, dict) or auth.get("type") != "auth_ok":
                return False
            ha_ws.send_json(sock, {
                "id": 1,
                "type": "subscribe_events",
                "event_type": "state_changed",
            })
            self.set_ws_up(True)
            self.refresh_rest()
            sock.settimeout(30)
            while not self._stop:
                try:
                    msg = ha_ws.recv_json(sock)
                except socket.timeout:
                    continue
                except (OSError, ha_ws.WsError):
                    break
                if self.reload():
                    self.refresh_rest()
                if not isinstance(msg, dict) or msg.get("type") != "event":
                    continue
                event = msg.get("event")
                if not isinstance(event, dict):
                    continue
                data = event.get("data")
                if not isinstance(data, dict):
                    continue
                entity_id = data.get("entity_id")
                new_state = data.get("new_state")
                state = None
                if isinstance(new_state, dict):
                    state = new_state.get("state")
                self.apply_state(entity_id, state)
            return True
        except Exception:
            return False
        finally:
            self.set_ws_up(False)
            if sock is not None:
                ha_ws.close(sock)


_CACHES = {}
_CACHES_LOCK = threading.Lock()


def cache_for(folder, start=False):
    with _CACHES_LOCK:
        cache = _CACHES.get(folder)
        if cache is None:
            cache = LightCache(folder)
            _CACHES[folder] = cache
        if start:
            cache.start()
        return cache


def list_lights(folder):
    """Cached state for every configured light. Missing config is 503."""
    _configured(folder)
    cache = cache_for(folder)
    return cache.snapshot()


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
        result = {
            "id": item["id"],
            "label": item["label"],
            "on": want_on,
            "available": True,
            "stale": False,
            "age_ms": 0,
        }
        cache_for(folder).apply_toggle(result)
        return result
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
    result = _view(item, state)
    cache_for(folder).apply_toggle(result)
    return result
