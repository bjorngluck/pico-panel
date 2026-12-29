# Phone setup. The access point password is generated per session.

import json

AP_NAME = "pico-panel"
SETUP_URL = "http://192.168.4.1"
GATEWAY_DEFAULT = "https://gateway.example.com:10443"
_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
ROOT = "/"


def need_setup(wifi, reader=None, config=None):
    """True only when no network is saved. A saved network leaves the radio off."""
    del reader
    return wifi_credentials(wifi, config) is None


def wifi_credentials(wifi, config=None):
    """SSID and password from wifi.json, or from config.json when that is where they are."""
    return _credential_pair(wifi) or _credential_pair(config)


def _credential_pair(obj):
    if not isinstance(obj, dict):
        return None
    name = str(obj.get("ssid") or "").strip()
    password = str(obj.get("password") or "")
    if not name or not password:
        return None
    return name, password


def session_password(random_bytes):
    chars = []
    for byte in random_bytes[:8]:
        chars.append(_ALPHABET[byte % len(_ALPHABET)])
    return "".join(chars)


def saved_password(existing, random_bytes, save):
    """Reuse the access-point password so the phone can join again."""
    if isinstance(existing, dict):
        password = str(existing.get("password") or "")
        if len(password) >= 8:
            return password
    password = session_password(random_bytes)
    save({"password": password})
    return password


def device_id(random_bytes):
    parts = ["p-"]
    for byte in random_bytes[:4]:
        parts.append("%02x" % byte)
    return "".join(parts)


def panel_lines(password, gateway=""):
    return [
        "Pico Panel WiFi setup",
        "Wifi Network: pico-panel",
        "Password: " + password,
        "Open Browser: 192.168.4.1",
        "Gateway: " + (gateway or GATEWAY_DEFAULT),
    ]


def failure_lines(reason, password, name=""):
    """The error first, then the attempt, then the join details."""
    lines = [reason, ""]
    if name:
        lines.extend(["Tried:", name, ""])
    return lines + panel_lines(password)


def parse_form(body):
    if isinstance(body, bytes):
        body = body.decode("utf-8")
    fields = {}
    for part in str(body).split("&"):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        fields[_unquote(key)] = _unquote(value)
    return fields


def _unquote(text):
    raw = text.replace("+", " ")
    out = []
    index = 0
    while index < len(raw):
        if raw[index] == "%" and index + 2 < len(raw):
            try:
                out.append(chr(int(raw[index + 1:index + 3], 16)))
                index += 3
                continue
            except ValueError:
                pass
        out.append(raw[index])
        index += 1
    return "".join(out)


def form_fields(form):
    """The four trimmed fields, or None when one is empty.

    A typed name wins over the selected network.
    """
    typed = str(form.get("ssid_other") or "").strip()
    chosen = typed or str(form.get("ssid") or "").strip()
    found = {"ssid": chosen}
    for key in ("password", "gateway", "code"):
        found[key] = str(form.get(key) or "").strip()
    for key in ("ssid", "password", "gateway", "code"):
        if not found[key]:
            return None
    return found


def merge_names(*groups):
    """Unique network names from every scan, including a name that failed."""
    names = []
    seen = {}
    for group in groups:
        for name in group or []:
            text = str(name or "").strip()
            if not text or text in seen:
                continue
            seen[text] = True
            names.append(text)
    names.sort()
    return names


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


def network_names(rows, limit=3):
    """The strongest unique names. RSSI is column 3. Higher is stronger."""
    best = {}
    for row in rows or []:
        raw = row[0] if row else ""
        if isinstance(raw, bytes):
            try:
                raw = raw.decode("utf-8")
            except UnicodeError:
                continue
        name = str(raw).strip()
        if not name:
            continue
        rssi = -120
        if len(row) > 3:
            try:
                rssi = int(row[3])
            except (TypeError, ValueError):
                rssi = -120
        if name not in best or rssi > best[name]:
            best[name] = rssi
    ranked = sorted(best.items(), key=lambda item: (-item[1], item[0]))
    return [name for name, _rssi in ranked[:limit]]


def apply(fields, ntp, join, pair, save_wifi, save_reader, ident):
    """Save the network and the code the user typed, then join.

    The code is their secret. The gateway does not invent one.
    """
    del ntp, pair, save_reader, ident
    if not fields:
        return "empty"
    saved = {
        "ssid": fields["ssid"],
        "password": fields["password"],
        "gateway": fields["gateway"],
        "code": fields["code"],
    }
    save_wifi(saved)
    try:
        join(fields["ssid"], fields["password"])
    except Exception as exc:
        text = str(exc).strip()
        if not text or text == "wifi":
            return "Could not join that Wi-Fi"
        return text
    saved["joined"] = True
    save_wifi(saved)
    return "joined"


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


def _html(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\"", "&quot;")
    )


def form_html(networks=None, notice="", previous=None):
    """The last attempt is filled in, even when that network was wrong."""
    banner = ""
    if notice:
        banner = "<h1>" + _html(notice) + "</h1>"
    earlier = previous if isinstance(previous, dict) else {}
    saved_name = str(earlier.get("ssid") or "").strip()
    password = str(earlier.get("password") or "")
    gateway = str(earlier.get("gateway") or "").strip() or GATEWAY_DEFAULT
    code = str(earlier.get("code") or "")
    names = []
    for name in list(networks or []):
        text = str(name or "").strip()
        if text and text not in names:
            names.append(text)
    if saved_name and saved_name not in names:
        names.insert(0, saved_name)
    chosen = saved_name if saved_name in names else (names[0] if names else "")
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
            + _html(saved_name)
            + "\" autocapitalize=none autocorrect=off>"
        )
    return _page(
        banner
        + "<h1>Pico Panel</h1>"
        "<p class=lead>Join this panel to your Wi-Fi.</p>"
        "<form method=post action=/>"
        + wifi
        + "<label>Wi-Fi password</label>"
        "<input id=pw name=password type=password value=\""
        + _html(password)
        + "\" autocapitalize=none autocorrect=off>"
        "<label><input type=checkbox style=\"width:auto\" "
        "onclick=\"var p=document.getElementById('pw');p.type=this.checked?'text':'password'\"> "
        "Show password</label>"
        "<label>Gateway</label>"
        "<input name=gateway value=\""
        + _html(gateway)
        + "\" autocapitalize=none autocorrect=off>"
        "<label>Code</label>"
        "<input name=code value=\""
        + _html(code)
        + "\" autocapitalize=characters autocorrect=off>"
        "<button type=submit>Save</button>"
        "</form>"
    )


def result_html(outcome):
    return _page("<h1>%s</h1>" % outcome)


def radio_off():
    """Power the station down."""
    try:
        import network
    except ImportError:
        return
    try:
        sta = network.WLAN(network.STA_IF)
        if not sta.active():
            return
    except Exception:
        return
    try:
        if sta.isconnected():
            sta.disconnect()
    except Exception:
        pass
    try:
        sta.active(False)
    except Exception:
        pass
    try:
        sta.deinit()
    except Exception:
        pass


def run(root="/"):
    """Setup when no network is saved. A saved network leaves the radio off."""
    import os
    try:
        os.listdir(root if root != "/" else "/")
    except OSError:
        print("setup failed")
        return
    slash = "" if root.endswith("/") else "/"
    wifi = _read_json(root + slash + "wifi.json")
    config = _read_json(root + slash + "panel.json")
    if wifi_credentials(wifi, config):
        return
    offer(root)


def offer(root="/"):
    """Scan, start the pico-panel AP, and show the credentials at once."""
    try:
        _offer(root)
    finally:
        pass


def _offer(root):
    import os
    while True:
        try:
            _collect()
            password = saved_password(
                _read_json(_path(root, "ap.json")), os.urandom(8),
                lambda obj: _save(root, "ap.json", obj))
            ident = device_id(os.urandom(4))
            _show(["Looking for Wi-Fi networks"])
            networks = _scan_best()
            ap = _start_ap(password)
            lines = panel_lines(password, _saved_gateway(root))
            if networks:
                lines = lines + ["", "Networks:"] + list(networks)
            else:
                lines = lines + ["", "No networks found"]
            _show(lines)
            _collect()
            _serve(root, password, ident, networks, ap)
            return
        except Exception as exc:
            _note_error(root, exc)
            _show(_error_lines(exc) + ["", "Reset to retry"])
            raise


def _path(root, name):
    if root.endswith("/"):
        return root + name
    return root + "/" + name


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


def _note_error(root, exc):
    try:
        import sys
        handle = open(_path(root, "setup-error.txt"), "w")
        try:
            sys.print_exception(exc, handle)
        finally:
            handle.close()
    except Exception:
        pass
    try:
        import sys
        sys.print_exception(exc)
    except Exception:
        print(exc)


def _collect():
    try:
        import gc
        gc.collect()
    except Exception:
        pass


def _error_lines(exc):
    text = str(exc).strip() or type(exc).__name__
    return [type(exc).__name__, text]


_held = [None]
_bl = [None]


def _hw():
    """SPI, panel pins, and the ILI9488. Built once."""
    if _held[0] is not None:
        return _held[0]
    from machine import Pin, SPI, PWM
    try:
        import config
        import panel
    except ImportError:
        from firmware import config
        from firmware import panel
    spi = SPI(
        1, baudrate=config.SPI_BAUD, polarity=0, phase=0,
        sck=Pin(config.SPI_SCK), mosi=Pin(config.SPI_MOSI), miso=Pin(config.SPI_MISO))
    dc = Pin(config.SPI_DC, Pin.OUT)
    cs = Pin(config.SPI_LCD_CS, Pin.OUT, value=1)
    rst = Pin(config.SPI_RST, Pin.OUT, value=1)
    touch_cs = Pin(config.TOUCH_CS, Pin.OUT, value=1)
    touch_irq = Pin(config.TOUCH_IRQ, Pin.IN, Pin.PULL_UP)
    panel.hold_touch_cs(touch_cs)
    pwm = PWM(Pin(config.BL_PIN))
    pwm.freq(config.BL_FREQ_HZ)
    pwm.duty_u16(0)
    _bl[0] = pwm
    import time
    panel.init_display(spi, dc, cs, rst, time.sleep_ms)
    panel.fill_screen(spi, dc, cs)
    pwm.duty_u16(config.BL_MAX)
    _held[0] = (spi, dc, cs, panel, touch_cs, touch_irq)
    return _held[0]


def _show(lines, kind="partial"):
    """Draw lines on the ILI9488. A draw error is printed and raised."""
    del kind
    try:
        held = _hw()
        spi, dc, cs, panel = held[0], held[1], held[2], held[3]
        panel.draw_lines(spi, dc, cs, lines)
    except Exception as exc:
        try:
            import sys
            sys.print_exception(exc)
        except Exception:
            print("draw failed", exc)
        raise


SET_VAR = 0x20F
PASSIVE_DWELL_MS = 300


def iovar_u32(name, value):
    """Bytes for a chip variable: the name, a 0, then a little-endian integer."""
    raw = name.encode("utf-8") + b"\x00"
    buf = bytearray(len(raw) + 4)
    buf[: len(raw)] = raw
    buf[len(raw)] = value & 0xFF
    buf[len(raw) + 1] = (value >> 8) & 0xFF
    buf[len(raw) + 2] = (value >> 16) & 0xFF
    buf[len(raw) + 3] = (value >> 24) & 0xFF
    return buf


def listen(sta, passes=3, dwell_ms=PASSIVE_DWELL_MS, pause=None):
    """Passive scans with a longer per-channel listen. Stops once 3 names are in."""
    try:
        sta.ioctl(SET_VAR, iovar_u32("scan_passive_time", dwell_ms))
    except Exception:
        pass
    rows_all = []
    seen = {}
    last_error = None
    for n in range(passes):
        try:
            found = sta.scan(passive=True) or []
        except Exception as exc:
            last_error = exc
            found = []
        for row in found:
            name, rssi = _row_name_rssi(row)
            if not name:
                continue
            rows_all.append((name, b"", 0, rssi))
            seen[name] = True
        if len(seen) >= 3 or n + 1 == passes:
            break
        if pause:
            pause(n)
    if not rows_all and last_error is not None:
        raise last_error
    return network_names(rows_all, limit=8)


def _scan_best():
    """Scan with the access point off. One pass listens longer than the default."""
    import network
    import time
    try:
        import rp2
        rp2.country("DE")
    except Exception:
        pass
    try:
        network.WLAN(network.AP_IF).active(False)
    except Exception:
        pass
    sta = network.WLAN(network.STA_IF)
    try:
        sta.active(False)
    except Exception:
        pass
    time.sleep(0.2)
    sta.active(True)
    time.sleep(0.8)
    try:
        sta.config(pm=0xa11140)
    except Exception:
        pass

    def pause(n):
        time.sleep(0.05 + 0.03 * n)

    return listen(sta, pause=pause)


def ap_should_stop(seen, connected, elapsed_ms, limit_ms=180000):
    """Keep setup up for 3 minutes. A dropped phone does not end it."""
    if connected:
        seen = True
    if not connected and elapsed_ms >= limit_ms:
        return "nobody", seen
    return "", seen


def _serve(root, password, ident, networks, ap=None):
    notice = {"text": ""}
    found = {"names": list(networks or [])}
    import socket
    import time
    if ap is None:
        ap = _start_ap(password)
    started = time.ticks_ms()
    seen = False
    addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    sock = socket.socket()
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(addr)
        sock.listen(1)
        sock.settimeout(0.5)
        while True:
            why, seen = ap_should_stop(
                seen, _ap_has_client(ap), time.ticks_diff(time.ticks_ms(), started))
            if why == "nobody":
                if not notice["text"]:
                    _show(["Setup closed", "", "The 3 minutes ended"])
                break
            try:
                conn, _addr = sock.accept()
            except KeyboardInterrupt:
                raise
            except OSError:
                continue
            try:
                done = _handle(root, conn, ident, found, notice)
            except OSError:
                done = False
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
            if done:
                break
            if notice["text"]:
                seen = False
                started = time.ticks_ms()
    finally:
        sock.close()
        ap.active(False)


def _ap_has_client(ap):
    """True only for a station list. A status number is not a phone."""
    try:
        stations = ap.status("stations")
    except Exception:
        return False
    return isinstance(stations, (list, tuple)) and len(stations) > 0


def _start_ap(password):
    """Start pico-panel once. The name is set before the radio comes up."""
    import network
    ap = network.WLAN(network.AP_IF)
    try:
        ap.config(essid=AP_NAME, password=password)
        ap.active(True)
    except Exception:
        ap.active(True)
        ap.config(essid=AP_NAME, password=password)
    try:
        network.WLAN(network.STA_IF).active(False)
    except Exception:
        pass
    return ap


def start_saved(ssid, password, timeout_s=30):
    """Country, radio on, one connect."""
    del timeout_s
    import network
    import time
    try:
        network.country("GB")
    except Exception:
        pass
    sta = network.WLAN(network.STA_IF)
    try:
        sta.deinit()
    except Exception:
        pass
    time.sleep(1)
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    time.sleep(3)
    try:
        sta.config(pm=0xa11140)
    except Exception:
        pass
    try:
        sta.scan(passive=True)
    except Exception:
        pass
    if not sta.isconnected():
        sta.connect(ssid, password)
    return True


def wait_saved(timeout_s=20):
    """Wait until status is 3, or the chip reports a failure."""
    import network
    import time
    sta = network.WLAN(network.STA_IF)
    count = 0
    limit = int(timeout_s)
    while count < limit:
        try:
            status = sta.status()
        except Exception:
            status = 0
        if status == 3 or sta.isconnected():
            return True
        if status < 0:
            return False
        time.sleep(1)
        count += 1
    return sta.isconnected()


def connect_saved(ssid, password, seconds=30):
    """Join and wait."""
    start_saved(ssid, password)
    if wait_saved(seconds):
        return ""
    return "Wi-Fi is not up yet"


def _try_join(ssid, password, seconds):
    return connect_saved(ssid, password, seconds)


def _restore_ap(root):
    """Bring the setup network back after a join attempt paused it."""
    stored = _read_json(_path(root, "ap.json"))
    pw = ""
    if isinstance(stored, dict):
        pw = str(stored.get("password") or "")
    if len(pw) >= 8:
        _start_ap(pw)


def _join(ssid, password):
    """Join the home network with the access point off."""
    import network
    import time
    ap = network.WLAN(network.AP_IF)
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    time.sleep(0.2)
    try:
        ap.active(False)
    except Exception:
        pass
    time.sleep(0.5)
    reason = _try_join(ssid, password, 30)
    if reason:
        raise OSError(reason)


def _ntp():
    import ntptime
    ntptime.settime()


def _save(root, name, obj):
    handle = open(_path(root, name), "w")
    try:
        handle.write(json.dumps(obj))
    finally:
        handle.close()


def _network_names(found):
    if found["names"] is None:
        found["names"] = []
    return found["names"]


def _saved_gateway(root="/"):
    stored = _read_json(_path(root, "wifi.json"))
    if isinstance(stored, dict):
        gateway = str(stored.get("gateway") or "").strip()
        if gateway:
            return gateway
    return GATEWAY_DEFAULT


def _previous_fields(root="/"):
    stored = _read_json(_path(root, "wifi.json"))
    if not isinstance(stored, dict):
        return {}
    return stored


def check_gateway(gateway, code):
    """TLS check with X-Code. /status is preferred, /health is the fallback."""
    if not gateway or not str(gateway).startswith("https://"):
        return False, "No gateway saved"
    if not code:
        return False, "No code saved"
    try:
        _ntp()
    except Exception:
        pass
    try:
        import tlsclient
    except ImportError:
        from firmware import tlsclient
    headers = {"X-Code": code}
    try:
        status, body = tlsclient.tls_get(gateway, "/status", headers)
    except Exception as exc:
        text = str(exc).strip() or type(exc).__name__
        try:
            health, _payload = tlsclient.tls_get(gateway, "/health", {})
        except Exception:
            return False, "Gateway not reached: " + text
        if health == 200:
            return False, "Gateway refused the code"
        return False, "Gateway not reached: " + text
    if status == 200:
        try:
            raw = body.decode("utf-8") if isinstance(body, bytes) else str(body)
            data = json.loads(raw) if raw else {}
        except (ValueError, UnicodeError):
            data = {}
        if isinstance(data, dict) and data.get("ok") is True:
            return True, "gateway ok"
        return True, "gateway ok"
    if status == 401:
        return False, "Gateway refused the code"
    try:
        health, _payload = tlsclient.tls_get(gateway, "/health", {})
    except Exception:
        health = 0
    if health == 200:
        return False, "Gateway refused the code"
    return False, "Gateway not reached"


def _handle(root, conn, ident, found, notice):
    data = b""
    while b"\r\n\r\n" not in data:
        part = conn.recv(512)
        if not part:
            break
        data += part
        if len(data) > 4096:
            break
    head, _, rest = data.partition(b"\r\n\r\n")
    lines = head.decode("utf-8", "replace").split("\r\n")
    bits = lines[0].split(" ")
    method = bits[0] if bits else ""
    path = bits[1] if len(bits) > 1 else "/"
    del path
    length = 0
    for line in lines[1:]:
        if line.lower().startswith("content-length:"):
            try:
                length = int(line.split(":", 1)[1].strip())
            except ValueError:
                length = 0
    while len(rest) < length:
        part = conn.recv(512)
        if not part:
            break
        rest += part
    done = False
    try:
        if method == "POST":
            fields = form_fields(parse_form(rest[:length]))
            if fields:
                _show(["Joining", fields["ssid"]])
            outcome = apply(
                fields,
                _ntp, _join, None,
                lambda obj: _save(root, "wifi.json", obj),
                lambda obj: _save(root, "panel.json", obj),
                ident,
            )
            body = result_html(outcome).encode("utf-8")
            if outcome == "joined":
                _show(["Joined", fields["ssid"] if fields else ""])
                ok, message = check_gateway(
                    fields.get("gateway") if fields else "",
                    fields.get("code") if fields else "",
                )
                if ok:
                    notice["text"] = ""
                    _show(["Connected", "gateway ok"])
                    done = True
                    body = result_html("Connected").encode("utf-8")
                else:
                    outcome = message
                    notice["text"] = outcome
                    _restore_ap(root)
                    stored = _read_json(_path(root, "ap.json"))
                    pw = ""
                    if isinstance(stored, dict):
                        pw = str(stored.get("password") or "")
                    tried = _previous_fields(root)
                    _show(failure_lines(outcome, pw, str(tried.get("ssid") or "")) + ["", "Retry from the phone"])
                    body = form_html(
                        _network_names(found), outcome, tried,
                    ).encode("utf-8")
            else:
                notice["text"] = outcome
                _restore_ap(root)
                stored = _read_json(_path(root, "ap.json"))
                pw = ""
                if isinstance(stored, dict):
                    pw = str(stored.get("password") or "")
                tried = _previous_fields(root)
                _show(failure_lines(outcome, pw, str(tried.get("ssid") or "")) + ["", "Retry from the phone"])
                body = form_html(
                    _network_names(found), outcome, tried,
                ).encode("utf-8")
        else:
            body = form_html(
                _network_names(found), notice["text"], _previous_fields(root),
            ).encode("utf-8")
        header = (
            "HTTP/1.0 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
            % len(body)
        ).encode("utf-8")
        conn.send(header + body)
    except OSError:
        return done
    return done
