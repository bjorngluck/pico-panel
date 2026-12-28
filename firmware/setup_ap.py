"""Phone Wi-Fi setup. The access point password is generated per session.

Compatible with MicroPython 1.29 and CPython. The Wi-Fi PSK is never logged.
"""

import os
import sys

AP_NAME = "pico-panel"
AP_IP = "192.168.4.1"
AP_PORT = 80
IDLE_TIMEOUT_S = 300
LOW_CELL_V = 3.4
DEFAULT_BRIDGE_PORT = "8443"
DEFAULT_BRIDGE_CA = "local/bench-ca.pem"
DEFAULT_BRIDGE_HOST = "bridge.example.invalid"
_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"

_FORM_KEYS = (
    "wifi_ssid",
    "wifi_psk",
    "ntp_host",
    "bridge_host",
    "bridge_port",
    "bridge_ca_file",
    "bridge_ids",
)


def _on_micropython():
    impl = getattr(sys, "implementation", None)
    name = getattr(impl, "name", "")
    return name == "micropython"


def _read_text(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def load_site(path="site.local"):
    """Return a dict of site.local keys, or None when the file cannot be read."""
    try:
        text = _read_text(path)
    except OSError:
        return None
    except Exception:
        return None
    cfg = {}
    for line in text.split("\n"):
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, val = item.split("=", 1)
        cfg[key.strip()] = val.strip()
    return cfg


def _placeholder(value):
    text = str(value or "").strip()
    if not text:
        return True
    return text.startswith("<")


def need_setup(path="site.local"):
    """True when site.local is missing, unreadable, or lacks real Wi-Fi keys."""
    cfg = load_site(path)
    if cfg is None:
        return True
    if _placeholder(cfg.get("wifi_ssid")):
        return True
    if _placeholder(cfg.get("wifi_psk")):
        return True
    return False


def session_password(random_bytes):
    """Fresh 8-character password. Callers must not persist or reuse it."""
    chars = []
    data = random_bytes or b""
    index = 0
    while len(chars) < 8:
        if index < len(data):
            byte = data[index]
        else:
            byte = index
        chars.append(_ALPHABET[byte % len(_ALPHABET)])
        index += 1
    return "".join(chars)


def panel_lines(password, bridge_host=""):
    """Join instructions sized for the 480x320 panel."""
    host = str(bridge_host or "").strip() or DEFAULT_BRIDGE_HOST
    return [
        "wifi setup",
        "",
        "network",
        AP_NAME,
        "password",
        str(password),
        "open browser",
        AP_IP,
        "bridge",
        host,
    ]


def draw_lines(spi, dc, cs, lines):
    """Paint setup lines with the panel blit and the status font."""
    from firmware import config
    from firmware.panel import blit, fill_screen
    from firmware.text import paint_line

    fill_screen(spi, dc, cs)
    height = config.LINE_H
    max_rows = config.SCREEN_H // height
    row = 0
    index = 0
    while index < len(lines) and row < max_rows:
        text = lines[index]
        if text:
            buf = paint_line(text, config.SCREEN_W)
            blit(spi, dc, cs, 0, row * height, buf, config.SCREEN_W, height)
        row += 1
        index += 1


def parse_form(body):
    """Parse application/x-www-form-urlencoded bytes or text."""
    if body is None:
        body = b""
    if isinstance(body, str):
        body = body.encode("utf-8")
    fields = {}
    for part in body.split(b"&"):
        if b"=" not in part:
            continue
        key, value = part.split(b"=", 1)
        fields[_unquote(key)] = _unquote(value)
    return fields


def _unquote(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    raw = raw.replace(b"+", b" ")
    out = bytearray()
    index = 0
    size = len(raw)
    while index < size:
        if raw[index] == 37 and index + 2 < size:
            hexpart = raw[index + 1:index + 3]
            try:
                out.append(int(hexpart, 16))
                index += 3
                continue
            except ValueError:
                pass
        out.append(raw[index])
        index += 1
    try:
        return bytes(out).decode("utf-8")
    except UnicodeError:
        chars = []
        for byte in out:
            chars.append(chr(byte))
        return "".join(chars)


def form_fields(form):
    """Trimmed setup fields, or None when SSID, PSK, or port is invalid."""
    if not isinstance(form, dict):
        return None
    found = {}
    for key in _FORM_KEYS:
        found[key] = str(form.get(key) or "").strip()
    if not found["wifi_ssid"] or not found["wifi_psk"]:
        return None
    if not found["bridge_port"]:
        found["bridge_port"] = DEFAULT_BRIDGE_PORT
    if not _numeric_port(found["bridge_port"]):
        return None
    if not found["bridge_ca_file"]:
        found["bridge_ca_file"] = DEFAULT_BRIDGE_CA
    return found


def _numeric_port(text):
    if not text:
        return False
    index = 0
    while index < len(text):
        ch = text[index]
        if ch < "0" or ch > "9":
            return False
        index += 1
    try:
        port = int(text)
    except ValueError:
        return False
    return 1 <= port <= 65535


def _html(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def form_html(notice="", previous=None):
    earlier = previous if isinstance(previous, dict) else {}
    banner = ""
    if notice:
        banner = "<p>" + _html(notice) + "</p>"
    wifi_name = _html(earlier.get("wifi_ssid") or "")
    ntp_host = _html(earlier.get("ntp_host") or "")
    bridge_host = _html(earlier.get("bridge_host") or DEFAULT_BRIDGE_HOST)
    bridge_port = _html(earlier.get("bridge_port") or DEFAULT_BRIDGE_PORT)
    bridge_ca = _html(earlier.get("bridge_ca_file") or DEFAULT_BRIDGE_CA)
    bridge_ids = _html(earlier.get("bridge_ids") or "")
    return (
        "<!doctype html><html><head>"
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>pico-panel setup</title></head><body>"
        "<h1>pico-panel</h1>"
        + banner
        + '<form method="post" action="/">'
        "<label>Wi-Fi name</label>"
        '<input name="wifi_ssid" value="' + wifi_name + '" autocapitalize="none">'
        "<label>Wi-Fi password</label>"
        '<input name="wifi_psk" type="password" autocapitalize="none">'
        "<label>NTP host</label>"
        '<input name="ntp_host" value="' + ntp_host + '" autocapitalize="none">'
        "<label>Bridge host</label>"
        '<input name="bridge_host" value="' + bridge_host + '" autocapitalize="none">'
        "<label>Bridge port</label>"
        '<input name="bridge_port" value="' + bridge_port + '">'
        "<label>Bridge CA file</label>"
        '<input name="bridge_ca_file" value="' + bridge_ca + '" autocapitalize="none">'
        "<label>Bridge ids</label>"
        '<input name="bridge_ids" value="' + bridge_ids + '" autocapitalize="none">'
        '<button type="submit">Save</button>'
        "</form></body></html>"
    )


def result_html(text):
    return (
        "<!doctype html><html><head>"
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>pico-panel setup</title></head><body><h1>"
        + _html(text)
        + "</h1></body></html>"
    )


def _voltage_of(battery_v):
    if battery_v is None:
        return None
    if callable(battery_v):
        return battery_v()
    return battery_v


def _save_allowed(battery_v):
    voltage = _voltage_of(battery_v)
    if voltage is None:
        return True
    try:
        return float(voltage) >= LOW_CELL_V
    except (TypeError, ValueError):
        return True


def _site_text(values):
    lines = []
    seen = {}
    order = (
        "wifi_ssid",
        "wifi_psk",
        "ntp_host",
        "bridge_host",
        "bridge_port",
        "bridge_ca_file",
        "bridge_ids",
    )
    for key in order:
        if key in values and values[key] != "":
            lines.append(key + "=" + str(values[key]))
            seen[key] = True
        elif key in ("bridge_port", "bridge_ca_file") and key in values:
            lines.append(key + "=" + str(values[key]))
            seen[key] = True
    extra = []
    for key in values:
        if key not in seen:
            extra.append(key)
    extra.sort()
    for key in extra:
        lines.append(key + "=" + str(values[key]))
    return "\n".join(lines) + "\n"


def _atomic_replace(tmp, path):
    if _on_micropython():
        os.rename(tmp, path)
        return
    replace = getattr(os, "replace", None)
    if replace is not None:
        replace(tmp, path)
        return
    os.rename(tmp, path)


def save_site(path, values, battery_v=None):
    """Write site.local by replacing a temp file. Refuse below 3.4 V.

    The live file is not deleted first. Existing keys that the form does
    not send are kept.
    """
    if not _save_allowed(battery_v):
        return False
    merged = {}
    current = load_site(path)
    if isinstance(current, dict):
        for key in current:
            merged[key] = current[key]
    if isinstance(values, dict):
        for key in values:
            merged[key] = values[key]
    data = _site_text(merged)
    tmp = path + ".tmp"
    handle = open(tmp, "w")
    try:
        handle.write(data)
        handle.flush()
    finally:
        handle.close()
    _atomic_replace(tmp, path)
    return True


def parse_request(data):
    """Split an HTTP request into method, path, headers, and body."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    head, _, rest = data.partition(b"\r\n\r\n")
    lines = head.decode("utf-8", "replace").split("\r\n")
    bits = lines[0].split(" ") if lines else []
    method = bits[0] if bits else ""
    path = bits[1] if len(bits) > 1 else "/"
    headers = {}
    index = 1
    while index < len(lines):
        line = lines[index]
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.strip().lower()] = value.strip()
        index += 1
    length = 0
    raw_len = headers.get("content-length") or "0"
    try:
        length = int(raw_len)
    except ValueError:
        length = 0
    if length < 0:
        length = 0
    body = rest[:length]
    return method, path, headers, body


def handle_request(method, path, body, site_path="site.local", battery_v=None):
    """Return (status, html, saved). saved is True after a successful POST."""
    del path
    previous = load_site(site_path) or {}
    if method == "POST":
        fields = form_fields(parse_form(body))
        if not fields:
            html = form_html("Check the Wi-Fi name, password, and port", previous)
            return 400, html, False
        saved = save_site(site_path, fields, battery_v=battery_v)
        if not saved:
            html = form_html("Charge the panel before saving", previous)
            return 503, html, False
        return 200, result_html("Saved. You can close this page."), True
    return 200, form_html("", previous), False


def _http_response(status, body):
    reason = "OK"
    if status == 400:
        reason = "Bad Request"
    elif status == 503:
        reason = "Service Unavailable"
    payload = body.encode("utf-8")
    header = (
        "HTTP/1.0 %d %s\r\nContent-Type: text/html\r\n"
        "Content-Length: %d\r\nConnection: close\r\n\r\n"
        % (status, reason, len(payload))
    )
    return header.encode("utf-8") + payload


def _recv_request(conn):
    data = b""
    while b"\r\n\r\n" not in data:
        part = conn.recv(512)
        if not part:
            break
        data += part
        if len(data) > 4096:
            break
    if b"\r\n\r\n" not in data:
        data = data + b"\r\n\r\n"
    method, path, headers, rest = parse_request(data)
    length = 0
    raw_len = headers.get("content-length") or "0"
    try:
        length = int(raw_len)
    except ValueError:
        length = 0
    body = rest
    while len(body) < length:
        part = conn.recv(512)
        if not part:
            break
        body += part
        if len(body) > 4096:
            break
    return method, path, body[:length]


def _now_s(clock):
    if clock is not None:
        return clock()
    import time

    ticks = getattr(time, "ticks_ms", None)
    if ticks is not None and _on_micropython():
        return ticks() / 1000.0
    return time.time()


def _sleep_s(seconds, sleeper):
    if sleeper is not None:
        sleeper(seconds)
        return
    import time

    sleep_ms = getattr(time, "sleep_ms", None)
    if sleep_ms is not None and _on_micropython():
        sleep_ms(int(seconds * 1000))
        return
    time.sleep(seconds)


def start_ap(password, ap=None):
    """Bring up the setup network with WPA2."""
    if ap is None:
        import network

        ap = network.WLAN(network.AP_IF)
        try:
            network.WLAN(network.STA_IF).active(False)
        except Exception:
            pass
    try:
        ap.config(essid=AP_NAME, password=password)
        ap.active(True)
    except Exception:
        ap.active(True)
        ap.config(essid=AP_NAME, password=password)
    try:
        ap.config(essid=AP_NAME, password=password, authmode=3)
    except Exception:
        pass
    return ap


def stop_ap(ap):
    """Drop the setup network and power the AP radio down."""
    if ap is None:
        return
    try:
        ap.active(False)
    except Exception:
        pass
    deinit = getattr(ap, "deinit", None)
    if deinit is not None:
        try:
            deinit()
        except Exception:
            pass


def _open_server(sock, bind_host):
    if sock is None:
        import socket

        sock = socket.socket()
    try:
        sock.setsockopt(1, 2, 1)
    except Exception:
        try:
            import socket

            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except Exception:
            pass
    sock.bind((bind_host, AP_PORT))
    sock.listen(1)
    try:
        sock.settimeout(0.5)
    except Exception:
        pass
    return sock


def run(
    path="site.local",
    timeout_s=IDLE_TIMEOUT_S,
    random_bytes=None,
    ap=None,
    sock=None,
    clock=None,
    sleeper=None,
    battery_v=None,
    draw=None,
    bind_host="0.0.0.0",
):
    """Start the setup AP and serve the form until saved or idle timeout."""
    if random_bytes is None:
        try:
            random_bytes = os.urandom(8)
        except Exception:
            import time

            stamp = int(_now_s(clock) * 1000) & 0xFFFFFFFF
            random_bytes = bytes(
                (
                    (stamp >> 24) & 0xFF,
                    (stamp >> 16) & 0xFF,
                    (stamp >> 8) & 0xFF,
                    stamp & 0xFF,
                    1,
                    2,
                    3,
                    4,
                )
            )
    password = session_password(random_bytes)
    cfg = load_site(path) or {}
    lines = panel_lines(password, cfg.get("bridge_host") or "")
    if draw is not None:
        try:
            draw(lines)
        except Exception:
            pass
    radio = start_ap(password, ap=ap)
    server = None
    saved = False
    try:
        server = _open_server(sock, bind_host)
        started = _now_s(clock)
        last = started
        limit = float(timeout_s)
        while True:
            now = _now_s(clock)
            if (now - last) >= limit:
                break
            try:
                conn, _addr = server.accept()
            except KeyboardInterrupt:
                raise
            except OSError:
                _sleep_s(0.05, sleeper)
                continue
            last = _now_s(clock)
            try:
                method, req_path, body = _recv_request(conn)
                status, html, did_save = handle_request(
                    method, req_path, body, site_path=path, battery_v=battery_v
                )
                conn.send(_http_response(status, html))
                if did_save:
                    saved = True
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
            if saved:
                break
    finally:
        if server is not None:
            try:
                server.close()
            except Exception:
                pass
        stop_ap(radio)
    return "saved" if saved else "timeout"
