# Fetch and command the alarm through the gateway. X-Code only. No f-strings.

import json
import os


_ram = None
_last_save = 0

CONFIRM_MS = 3000
PANIC_MS = 5000
ZONE_ROWS = 5


def _tlsclient():
    try:
        import tlsclient
        return tlsclient
    except ImportError:
        from firmware import tlsclient
        return tlsclient


def _link():
    try:
        import link
        return link
    except ImportError:
        from firmware import link
        return link


def _config():
    try:
        import config
        return config
    except ImportError:
        from firmware import config
        return config


def _decode(body):
    if body is None:
        return ""
    if isinstance(body, bytes):
        return body.decode("utf-8")
    return str(body)


def _parse(body):
    try:
        return json.loads(_decode(body))
    except (ValueError, UnicodeError, TypeError):
        return None


def open_session(gateway):
    return _tlsclient().TlsSession(gateway)


def unknown_alarm():
    return {
        "state": "unknown",
        "ready": False,
        "zones": [],
        "stale": True,
        "age_ms": 0,
    }


def cached_alarm():
    if _ram is None:
        return None
    return dict(_ram)


def remember_alarm(payload):
    global _ram
    if not isinstance(payload, dict):
        return
    _ram = dict(payload)


def _cache_path(root):
    name = _config().ALARM_CACHE_PATH
    if root.endswith("/"):
        return root + name
    return root + "/" + name


def load_cache(root):
    path = _cache_path(root)
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        try:
            payload = json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()
    if not isinstance(payload, dict):
        return None
    remember_alarm(payload)
    return cached_alarm()


def save_cache(root, now_ms=0, force=False):
    global _last_save
    payload = cached_alarm()
    if payload is None:
        return False
    period = _config().ALARM_CACHE_SAVE_MS
    if (not force) and _last_save and (now_ms - _last_save) < period:
        return False
    path = _cache_path(root)
    tmp = path + ".tmp"
    raw = json.dumps(payload).encode("utf-8")
    handle = open(tmp, "wb")
    try:
        handle.write(raw)
    finally:
        handle.close()
    os.rename(tmp, path)
    _last_save = now_ms
    return True


def state_label(payload):
    if not isinstance(payload, dict):
        return "Unknown"
    state = str(payload.get("state") or "").strip().lower()
    ready = payload.get("ready", True)
    if state in ("disarmed",):
        if ready is False:
            return "Not ready"
        return "Disarmed"
    if state in ("armed_away",):
        return "Armed away"
    if state in ("armed_home", "armed_night", "armed_custom_bypass"):
        return "Armed home"
    if state in ("arming", "pending"):
        return "Arming"
    if state in ("triggered",):
        return "Triggered"
    if ready is False and state in ("", "unknown", "unavailable"):
        return "Unknown"
    if ready is False:
        return "Not ready"
    return "Unknown"


def listed_zones(payload):
    found = []
    if not isinstance(payload, dict):
        return found
    for item in payload.get("zones") or []:
        if not isinstance(item, dict):
            continue
        zone_id = str(item.get("id") or "").strip()
        name = str(item.get("name") or zone_id).strip()
        if not zone_id:
            continue
        open_now = bool(item.get("open"))
        bypassed = bool(item.get("bypassed"))
        if open_now or bypassed:
            found.append({
                "id": zone_id,
                "name": name or zone_id,
                "open": open_now,
                "bypassed": bypassed,
            })
    return found


def zone_page_count(count, rows=None):
    if rows is None:
        rows = ZONE_ROWS
    count = int(count or 0)
    rows = int(rows or ZONE_ROWS)
    if count <= 0:
        return 1
    pages = count // rows
    if count % rows:
        pages += 1
    return pages


def zone_page(items, page, rows=None):
    if rows is None:
        rows = ZONE_ROWS
    page = int(page or 0)
    pages = zone_page_count(len(items or []), rows)
    if page < 0:
        page = 0
    if page >= pages:
        page = pages - 1
    start = page * rows
    return list(items or [])[start:start + rows]


def diff_alarm(old, new):
    """Return which alarm fields changed."""
    changed = []
    if not isinstance(old, dict):
        return ["state", "zones"]
    if not isinstance(new, dict):
        return ["state", "zones"]
    if str(old.get("state") or "") != str(new.get("state") or ""):
        changed.append("state")
    if bool(old.get("ready")) != bool(new.get("ready")):
        changed.append("ready")
    if listed_zones(old) != listed_zones(new):
        changed.append("zones")
    return changed


class ArmConfirm:
    """One extra tap within 3 s for Disarm, Arm, and Stay."""

    def __init__(self, hold_ms=None):
        if hold_ms is None:
            hold_ms = CONFIRM_MS
        self.hold_ms = hold_ms
        self.action = None
        self.until = 0

    def tap(self, action, now_ms):
        if self.action == action and now_ms < self.until:
            self.action = None
            self.until = 0
            return "fire"
        self.action = action
        self.until = now_ms + self.hold_ms
        return "arm"

    def tick(self, now_ms):
        if self.action and now_ms >= self.until:
            self.action = None
            self.until = 0
            return True
        return False

    def clear(self):
        self.action = None
        self.until = 0


class PanicConfirm:
    """Two confirm screens. Each step auto-cancels after 5 s."""

    IDLE = 0
    CONFIRM = 1
    SEND = 2

    def __init__(self, hold_ms=None):
        if hold_ms is None:
            hold_ms = PANIC_MS
        self.hold_ms = hold_ms
        self.step = self.IDLE
        self.until = 0

    def start(self, now_ms):
        self.step = self.CONFIRM
        self.until = now_ms + self.hold_ms

    def confirm(self, now_ms):
        if self.step != self.CONFIRM or now_ms >= self.until:
            self.cancel()
            return "cancel"
        self.step = self.SEND
        self.until = now_ms + self.hold_ms
        return "send"

    def send(self, now_ms):
        if self.step != self.SEND or now_ms >= self.until:
            self.cancel()
            return "cancel"
        self.cancel()
        return "fire"

    def tick(self, now_ms):
        if self.step != self.IDLE and now_ms >= self.until:
            self.cancel()
            return True
        return False

    def cancel(self):
        self.step = self.IDLE
        self.until = 0


def fetch_alarm(gateway, code, getter=None, session=None):
    headers = _link().code_headers(code)
    if getter is None and session is not None:
        status, body = session.request("GET", "/alarm", headers=headers)
    else:
        get = getter
        if get is None:
            get = _tlsclient().tls_get
        status, body = get(gateway, "/alarm", headers)
    if status != 200:
        raise OSError("alarm")
    data = _parse(body)
    if not isinstance(data, dict):
        raise OSError("alarm")
    return data


def post_alarm(gateway, code, path, payload, poster=None, session=None):
    headers = _link().code_headers(code)
    raw = json.dumps(payload).encode("utf-8") if payload is not None else b"{}"
    if poster is None and session is not None:
        status, body = session.request("POST", path, headers=headers, body=raw)
    else:
        post = poster
        if post is None:
            post = _tlsclient().tls_post
        status, body = post(gateway, path, raw, headers=headers)
    if status != 200:
        raise OSError("alarm")
    data = _parse(body)
    if not isinstance(data, dict):
        raise OSError("alarm")
    return data
