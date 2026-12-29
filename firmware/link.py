# Read-only radio state. The panel does not join or start a radio here.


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
