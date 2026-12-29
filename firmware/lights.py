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


def open_session(gateway):
    """Open a reusable TLS session to the gateway."""
    return _tlsclient().TlsSession(gateway)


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
