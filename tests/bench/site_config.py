"""Load the gitignored site.local used by the phase 0 bench scripts."""

REQUIRED = ("wifi_ssid", "wifi_psk", "endpoint", "ntp_host", "ca_file")


def load_site(path="site.local"):
    cfg = {}
    try:
        fh = open(path, "r")
    except OSError:
        return None
    try:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            cfg[key.strip()] = val.strip()
    finally:
        fh.close()
    return cfg


def require_site(path="site.local"):
    cfg = load_site(path)
    if cfg is None:
        return None, "missing site.local"
    for key in cfg:
        if cfg[key].startswith("<"):
            return None, "site.local placeholder " + key
    missing = []
    for key in REQUIRED:
        if not cfg.get(key):
            missing.append(key)
    if missing:
        return None, "site.local missing " + ",".join(missing)
    if "endpoint_port" not in cfg or not cfg["endpoint_port"]:
        cfg["endpoint_port"] = "443"
    return cfg, ""


def connect_wifi(cfg, timeout_ms=30000):
    import network
    import time

    wlan = network.WLAN(network.STA_IF)
    wlan.disconnect()
    wlan.active(False)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(cfg["wifi_ssid"], cfg["wifi_psk"])
        start = time.ticks_ms()
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), start) > timeout_ms:
                return wlan, False
            time.sleep_ms(200)
    return wlan, True


def read_text(path):
    fh = open(path, "r")
    try:
        return fh.read()
    finally:
        fh.close()


def read_bytes(path):
    fh = open(path, "rb")
    try:
        return fh.read()
    finally:
        fh.close()
