# Fetch and toggle Home Assistant lights through the gateway. X-Code only.

import json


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


def fetch_lights(gateway, code, getter=None):
    """GET /lights. Returns the list of light dicts, or raises OSError."""
    get = getter
    if get is None:
        get = _tlsclient().tls_get
    status, body = get(gateway, "/lights", _link().code_headers(code))
    if status != 200:
        raise OSError("lights")
    data = _parse(body)
    if not isinstance(data, list):
        raise OSError("lights")
    return data


def toggle_light(gateway, code, light_id, poster=None):
    """POST /lights/<id>/toggle. Returns the confirmed light dict."""
    post = poster
    if post is None:
        post = _tlsclient().tls_post
    path = "/lights/" + str(light_id) + "/toggle"
    status, body = post(
        gateway, path, b"{}", headers=_link().code_headers(code))
    if status != 200:
        raise OSError("toggle")
    data = _parse(body)
    if not isinstance(data, dict):
        raise OSError("toggle")
    return data
