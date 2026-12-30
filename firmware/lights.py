# Fetch and toggle Home Assistant lights through the gateway. X-Code only.

import json
import os


_ram = None
_last_save = 0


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
    """Open a reusable TLS session to the gateway."""
    return _tlsclient().TlsSession(gateway)


def _config():
    try:
        import config
        return config
    except ImportError:
        from firmware import config
        return config


def unknown_lights(count=7):
    """Placeholder tiles for a first boot with no cache."""
    items = []
    index = 0
    while index < count:
        items.append({
            "id": "unknown-%d" % (index + 1),
            "label": "Unknown",
            "on": False,
            "available": False,
        })
        index += 1
    return items


def cached_lights():
    if _ram is None:
        return None
    return list(_ram)


def remember_lights(items):
    global _ram
    if not isinstance(items, list):
        return
    _ram = list(items)


def _cache_path(root):
    name = _config().LIGHTS_CACHE_PATH
    if root.endswith("/"):
        return root + name
    return root + "/" + name


def load_cache(root):
    """Load lights_cache.json into RAM. Missing or bad files are ignored."""
    path = _cache_path(root)
    try:
        handle = open(path, "rb")
    except OSError:
        remember_lights([])
        return None
    try:
        try:
            payload = json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()
    if not isinstance(payload, list):
        remember_lights([])
        return None
    remember_lights(payload)
    return cached_lights()


def save_cache(root, now_ms=0, force=False):
    """Write the RAM cache at most once a minute."""
    global _last_save
    items = cached_lights()
    if items is None:
        return False
    period = _config().LIGHTS_CACHE_SAVE_MS
    if (not force) and _last_save and (now_ms - _last_save) < period:
        return False
    path = _cache_path(root)
    tmp = path + ".tmp"
    raw = json.dumps(items).encode("utf-8")
    handle = open(tmp, "wb")
    try:
        handle.write(raw)
    finally:
        handle.close()
    os.rename(tmp, path)
    _last_save = now_ms
    return True


def diff_lights(old, new):
    """Return ids whose on or available state changed."""
    before = {}
    for item in old or []:
        if isinstance(item, dict) and item.get("id"):
            before[str(item.get("id"))] = item
    changed = []
    for item in new or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        light_id = str(item.get("id"))
        prev = before.get(light_id)
        if prev is None:
            changed.append(light_id)
            continue
        if bool(prev.get("on")) != bool(item.get("on")):
            changed.append(light_id)
            continue
        if bool(prev.get("available", True)) != bool(item.get("available", True)):
            changed.append(light_id)
            continue
        if str(prev.get("label") or "") != str(item.get("label") or ""):
            changed.append(light_id)
    return changed


def fetch_lights(gateway, code, getter=None, session=None):
    """GET /lights. Returns the list of light dicts, or raises OSError."""
    headers = _link().code_headers(code)
    if getter is None and session is not None:
        status, body = session.request("GET", "/lights", headers=headers)
    else:
        get = getter
        if get is None:
            get = _tlsclient().tls_get
        status, body = get(gateway, "/lights", headers)
    if status != 200:
        raise OSError("lights")
    data = _parse(body)
    if not isinstance(data, list):
        raise OSError("lights")
    return data


def toggle_light(gateway, code, light_id, want_on=None, poster=None, session=None):
    """POST /lights/<id>/toggle. Returns the confirmed light dict."""
    path = "/lights/" + str(light_id) + "/toggle"
    headers = _link().code_headers(code)
    if want_on is True or want_on is False:
        payload = json.dumps({"on": want_on}).encode("utf-8")
    else:
        payload = b"{}"
    if poster is None and session is not None:
        status, body = session.request(
            "POST", path, headers=headers, body=payload)
    else:
        post = poster
        if post is None:
            post = _tlsclient().tls_post
        status, body = post(gateway, path, payload, headers=headers)
    if status != 200:
        raise OSError("toggle")
    data = _parse(body)
    if not isinstance(data, dict):
        raise OSError("toggle")
    return data
