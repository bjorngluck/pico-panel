"""Phone Wi-Fi setup. The access point password is generated per session.

Compatible with MicroPython 1.29 and CPython. The Wi-Fi PSK, the pairing
secret, and the panel key are never logged.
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
DEFAULT_KEY_PATH = "local/panel.keys"
SCAN_LIMIT = 5
PANEL_MAX_ROWS = 20
PANEL_LINE_MAX = 40
_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"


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


def _clip(text, limit=PANEL_LINE_MAX):
    value = str(text or "")
    if len(value) <= limit:
        return value
    return value[:limit]


def panel_lines(password, bridge_host="", networks=None):
    """Join instructions sized for the 480x320 panel.

    Found network names are added when the remaining rows can hold them.
    """
    host = str(bridge_host or "").strip() or DEFAULT_BRIDGE_HOST
    lines = [
        "wifi setup",
        "",
        "network",
        AP_NAME,
        "password",
        str(password),
        "open browser",
        AP_IP,
        "bridge",
        _clip(host),
    ]
    names = []
    for name in list(networks or []):
        text = str(name or "").strip()
        if text and text not in names:
            names.append(text)
    if not names:
        return lines
    room = PANEL_MAX_ROWS - len(lines) - 2
    if room < 1:
        return lines
    shown = names[:room]
    extra = ["", "found"]
    for name in shown:
        extra.append(_clip(name))
    return lines + extra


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


def _field(form, *names):
    for name in names:
        if name in form:
            return str(form.get(name) or "").strip()
    return ""


def split_bridge_host(text):
    """Return (host, port) from host or host:port. Port defaults to 8443."""
    raw = str(text or "").strip()
    if not raw or "://" in raw:
        return None
    host = raw
    port = DEFAULT_BRIDGE_PORT
    if raw.count(":") == 1:
        host, port = raw.split(":", 1)
        host = host.strip()
        port = port.strip() or DEFAULT_BRIDGE_PORT
    if not host or not _numeric_port(port):
        return None
    return host, port


def form_fields(form):
    """Trimmed setup fields, or None when SSID, password, or bridge host is invalid.

    A typed name wins over the selected network.
    """
    if not isinstance(form, dict):
        return None
    typed = _field(form, "ssid_other")
    chosen = typed or _field(form, "ssid", "wifi_ssid")
    password = _field(form, "password", "wifi_psk")
    if not chosen or not password:
        return None
    parsed = split_bridge_host(_field(form, "bridge_host"))
    if parsed is None:
        return None
    host, port = parsed
    return {
        "wifi_ssid": chosen,
        "wifi_psk": password,
        "bridge_host": host,
        "bridge_port": port,
        "pair_secret": _field(form, "pair_secret"),
    }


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


def _row_name_rssi(row):
    raw = row[0] if row else ""
    if isinstance(raw, (bytes, bytearray)):
        try:
            name = bytes(raw).decode("utf-8").strip()
        except UnicodeError:
            return "", -120
    else:
        name = str(raw).strip()
    rssi = -120
    if row and len(row) > 3:
        try:
            rssi = int(row[3])
        except (TypeError, ValueError):
            rssi = -120
    return name, rssi


def network_names(rows, limit=5):
    """The strongest unique names. RSSI is column 3. Higher is stronger."""
    best = {}
    for row in rows or []:
        name, rssi = _row_name_rssi(row)
        if not name:
            continue
        if name not in best or rssi > best[name]:
            best[name] = rssi
    ranked = sorted(best.items(), key=lambda item: (-item[1], item[0]))
    names = []
    cap = int(limit)
    if cap < 0:
        cap = 0
    for name, _rssi in ranked[:cap]:
        names.append(name)
    return names


def scan_networks(sta=None, limit=SCAN_LIMIT):
    """Scan with the station radio. An empty list means none were found."""
    radio = sta
    if radio is None:
        try:
            import network
        except ImportError:
            return []
        try:
            radio = network.WLAN(network.STA_IF)
            radio.active(True)
        except Exception:
            return []
    try:
        rows = radio.scan() or []
    except Exception:
        return []
    return network_names(rows, limit=limit)


def _html(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _page(body):
    return (
        "<!doctype html><html><head>"
        "<meta name=viewport content=\"width=device-width,initial-scale=1\">"
        "<style>"
        "body{font-family:sans-serif;font-size:20px;margin:0;padding:20px;"
        "background:#fff;color:#111}"
        "h1{font-size:28px;margin:0 0 8px}"
        "p.lead{font-size:18px;margin:0 0 8px}"
        "label{display:block;font-size:18px;margin:20px 0 8px}"
        "input,select{width:100%;box-sizing:border-box;font-size:22px;"
        "padding:14px;border:1px solid #333;border-radius:10px}"
        "button{width:100%;font-size:22px;padding:16px;margin-top:28px;"
        "background:#111;color:#fff;border:0;border-radius:10px}"
        "label.pick{display:flex;align-items:center;font-size:22px;font-weight:400;"
        "padding:14px;border:1px solid #ccc;border-radius:10px;margin:8px 0}"
        "label.pick input{width:auto;min-height:0;margin:0 12px 0 0;padding:0}"
        "</style></head><body>"
        + body
        + "</body></html>"
    )


def _bridge_display(previous):
    earlier = previous if isinstance(previous, dict) else {}
    host = str(earlier.get("bridge_host") or "").strip() or DEFAULT_BRIDGE_HOST
    port = str(earlier.get("bridge_port") or "").strip()
    if port and port != DEFAULT_BRIDGE_PORT and ":" not in host:
        return host + ":" + port
    return host


def form_html(networks=None, notice="", previous=None, key_saved=False):
    """Mobile setup form. Scanned names are radio cards when any were found."""
    banner = ""
    if notice:
        banner = "<h1>" + _html(notice) + "</h1>"
    earlier = previous if isinstance(previous, dict) else {}
    wifi_name = str(earlier.get("wifi_ssid") or earlier.get("ssid") or "").strip()
    names = []
    for name in list(networks or []):
        text = str(name or "").strip()
        if text and text not in names:
            names.append(text)
    if wifi_name and wifi_name not in names:
        names.insert(0, wifi_name)
    chosen = wifi_name if wifi_name in names else (names[0] if names else "")
    if names:
        options = []
        for name in names:
            safe = _html(name)
            mark = " checked" if name == chosen else ""
            options.append(
                "<label class=pick><input type=radio name=ssid value=\"%s\"%s>%s</label>"
                % (safe, mark, safe)
            )
        wifi = (
            "<label>Wifi Network</label>"
            + "".join(options)
            + "<label>Or type a name</label>"
            "<input name=ssid_other autocapitalize=none autocorrect=off>"
        )
    else:
        wifi = (
            "<label>Wifi Network</label>"
            "<input name=ssid value=\""
            + _html(wifi_name)
            + "\" autocapitalize=none autocorrect=off>"
        )
    secret_hint = "Pairing secret"
    if key_saved:
        secret_hint = "Pairing secret (leave blank to keep the current key)"
    return _page(
        banner
        + "<h1>pico-panel</h1>"
        "<p class=lead>Join this panel to your Wi-Fi.</p>"
        "<form method=post action=/>"
        + wifi
        + "<label>Wi-Fi password</label>"
        "<input id=pw name=password type=password autocapitalize=none autocorrect=off>"
        "<label><input type=checkbox style=\"width:auto\" "
        "onclick=\"var p=document.getElementById('pw');p.type=this.checked?'text':'password'\"> "
        "Show password</label>"
        "<label>Bridge host</label>"
        "<input name=bridge_host value=\""
        + _html(_bridge_display(earlier))
        + "\" autocapitalize=none autocorrect=off>"
        "<label>"
        + _html(secret_hint)
        + "</label>"
        "<input name=pair_secret type=password autocapitalize=none autocorrect=off>"
        "<button type=submit>Save</button>"
        "</form>"
    )


def result_html(text):
    return _page("<h1>" + _html(text) + "</h1>")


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
        "pair_secret",
    )
    skip = {
        "panel_key": True,
        "ssid": True,
        "ssid_other": True,
        "password": True,
    }
    for key in order:
        if key in skip:
            continue
        if key in values and values[key] != "":
            lines.append(key + "=" + str(values[key]))
            seen[key] = True
        elif key in ("bridge_port", "bridge_ca_file") and key in values:
            lines.append(key + "=" + str(values[key]))
            seen[key] = True
    extra = []
    for key in values:
        if key not in seen and key not in skip:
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


def _ensure_parent(path):
    slash = path.rfind("/")
    if slash > 0:
        folder = path[:slash]
        try:
            os.mkdir(folder)
        except OSError:
            pass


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
            if key in ("panel_key", "ssid", "ssid_other", "password"):
                continue
            if key == "pair_secret" and not str(values[key] or "").strip():
                continue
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


def key_path_for(site_path, key_path=None):
    if key_path:
        return key_path
    path = str(site_path or "")
    slash = path.rfind("/")
    if slash >= 0:
        return path[: slash + 1] + DEFAULT_KEY_PATH
    return DEFAULT_KEY_PATH


def key_file_exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def parse_panel_key(text):
    """Return the trimmed key line, or None when it is not PHPK1.<id>.<64 hex>."""
    from firmware.sources.keyfile import parse_key_line

    line = str(text or "").strip()
    if not line:
        return None
    try:
        parse_key_line(line)
    except ValueError:
        return None
    return line


def drop_pair_secret(path, battery_v=None):
    """Rewrite site.local without pair_secret. Refuse below 3.4 V."""
    if not _save_allowed(battery_v):
        return False
    current = load_site(path)
    if not isinstance(current, dict):
        return False
    merged = {}
    for key in current:
        if key == "pair_secret":
            continue
        merged[key] = current[key]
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


def save_panel_key(path, line, battery_v=None):
    """Write local/panel.keys by replacing a temp file. Refuse below 3.4 V."""
    if not _save_allowed(battery_v):
        return False
    parsed = parse_panel_key(line)
    if parsed is None:
        return False
    _ensure_parent(path)
    tmp = path + ".tmp"
    handle = open(tmp, "w")
    try:
        handle.write(parsed + "\n")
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


def handle_request(
    method,
    path,
    body,
    site_path="site.local",
    battery_v=None,
    networks=None,
    key_path=None,
):
    """Return (status, html, saved). saved is True after a successful POST."""
    del path
    previous = load_site(site_path) or {}
    keys = key_path_for(site_path, key_path)
    have_key = key_file_exists(keys)
    shown = list(networks or [])
    if method == "POST":
        fields = form_fields(parse_form(body))
        if not fields:
            html = form_html(
                shown,
                "Check the Wi-Fi name, password, and bridge host",
                previous,
                key_saved=have_key,
            )
            return 400, html, False
        pair_secret = fields.get("pair_secret") or ""
        site_values = {
            "wifi_ssid": fields["wifi_ssid"],
            "wifi_psk": fields["wifi_psk"],
            "bridge_host": fields["bridge_host"],
            "bridge_port": fields["bridge_port"],
        }
        if pair_secret:
            site_values["pair_secret"] = pair_secret
        elif not have_key:
            html = form_html(
                shown,
                "Enter the pairing secret",
                previous,
                key_saved=False,
            )
            return 400, html, False
        if not _save_allowed(battery_v):
            html = form_html(
                shown, "Charge the panel before saving", previous, key_saved=have_key
            )
            return 503, html, False
        saved = save_site(site_path, site_values, battery_v=battery_v)
        if not saved:
            html = form_html(
                shown, "Charge the panel before saving", previous, key_saved=have_key
            )
            return 503, html, False
        return 200, result_html("Saved. You can close this page."), True
    return 200, form_html(shown, "", previous, key_saved=have_key), False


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
    scanner=None,
    sta=None,
    key_path=None,
):
    """Scan, start the setup AP, and serve the form until saved or idle timeout."""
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
    if scanner is not None:
        try:
            networks = list(scanner() or [])
        except Exception:
            networks = []
    else:
        networks = scan_networks(sta=sta)
    lines = panel_lines(password, cfg.get("bridge_host") or "", networks)
    if draw is not None:
        try:
            draw(lines)
        except Exception:
            pass
    radio = start_ap(password, ap=ap)
    server = None
    saved = False
    keys = key_path_for(path, key_path)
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
                    method,
                    req_path,
                    body,
                    site_path=path,
                    battery_v=battery_v,
                    networks=networks,
                    key_path=keys,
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
