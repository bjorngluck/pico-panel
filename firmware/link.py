# Read-only radio state. The panel does not join or start a radio here.
# OTA fetches run only after the on-screen Check for update tap.


def _tlsclient():
    try:
        import tlsclient
        return tlsclient
    except ImportError:
        from firmware import tlsclient
        return tlsclient


def mode():
    """'ap' while the setup radio is up, 'up' when joined, 'wait' while connect() is retrying."""
    try:
        import network
    except ImportError:
        return ""
    try:
        sta = network.WLAN(network.STA_IF)
        if sta.active():
            status = sta.status()
            if sta.isconnected() or status in (2, 3):
                return "up"
            if status in (0, 1):
                return "wait"
            if status < 0:
                return "down"
            return ""
    except Exception:
        pass
    try:
        ap_if = getattr(network.WLAN, "IF_AP", None)
        if ap_if is None:
            ap_if = network.AP_IF
        ap = network.WLAN(ap_if)
        if ap.active():
            return "ap"
    except Exception:
        pass
    return ""


def code_headers(code):
    """X-Code header for a panel onboarded with the phone form."""
    return {"X-Code": str(code)}


def fetch_manifest(gateway, code, getter=None):
    """GET /manifest.json over TLS with X-Code. Returns (status, body)."""
    get = getter
    if get is None:
        get = _tlsclient().tls_get
    return get(gateway, "/manifest.json", code_headers(code))


def save_file(gateway, code, rel, dest, saver=None, progress=None):
    """GET /files/<path> over TLS with X-Code and write dest. Returns status."""
    save = saver
    if save is None:
        save = _tlsclient().tls_save
    path = "/files/" + str(rel).lstrip("/")
    return save(gateway, path, code_headers(code), dest, progress=progress)
