"""Cell runtime with USB unplugged. Run this file as main.py.

One JSON line per minute goes to /log_battery.jsonl. The backlight stays at
20 percent. One 480x40 strip is redrawn each minute. It shows uptime (h:mm),
Wi-Fi status and RSSI, and the gauge voltage and percent. A missing or
failed gauge shows gauge n/a. Wi-Fi comes from site.local (name and
passphrase only) and is rejoined if it drops. The gauge reading is included
when the MAX17048 answers, otherwise null. No HA token is read.

Ctrl-C prints INFO stopped, flushes and closes the log, and returns to the REPL.
The last line's uptime_s is the runtime once the screen has died.
"""

import json
import os

import backlight
import display_strip
import gauge
import site_config

LOG_PATH = "/log_battery.jsonl"
INTERVAL_MS = 60 * 1000
DUTY_PCT = 20
TEXT_X = 2
TEXT_Y = (2, 20)
TEXT_SCALE = 2
_BLANK = bytes(256)


def load_wifi(path="site.local"):
    """SSID and PSK only. Other site.local keys are not used."""
    cfg = site_config.load_site(path)
    if not cfg:
        return None, "missing site.local"
    name = cfg.get("wifi_ssid", "")
    phrase = cfg.get("wifi_psk", "")
    if (not name) or (not phrase) or name.startswith("<") or phrase.startswith("<"):
        return None, "site.local wifi"
    return {"wifi_ssid": name, "wifi_psk": phrase}, ""


def open_log(path=LOG_PATH, opener=open):
    return opener(path, "a")


def read_gauge(i2c, now):
    """gauge.read_sample when 0x36 answers, else None."""
    try:
        found = i2c.scan()
    except Exception:
        return None
    if gauge.ADDR not in found:
        return None
    try:
        return gauge.read_sample(i2c, now, "cell")
    except Exception:
        return None


def _rows(*text):
    return tuple(int(row, 2) for row in text)


# 5x7 glyphs the backlight font does not include. Bit 4 is the left pixel.
_EXTRA = {
    ":": _rows("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    ".": _rows("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": _rows("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "/": _rows("00001", "00001", "00010", "00100", "01000", "10000", "10000"),
    "g": _rows("00000", "00000", "01111", "10001", "01111", "00001", "01110"),
    "v": _rows("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
}


def glyph_rows(ch):
    rows = _EXTRA.get(ch)
    if rows is None:
        rows = backlight.FONT.get(ch)
    if rows is None:
        rows = backlight.FONT[" "]
    return rows


def _fmt_fixed(value, digits):
    number = float(value)
    sign = ""
    if number < 0:
        sign = "-"
        number = -number
    scale = 1
    i = 0
    while i < digits:
        scale *= 10
        i += 1
    scaled = int(number * scale + 0.5)
    whole = scaled // scale
    if digits <= 0:
        return sign + str(whole)
    frac = scaled % scale
    text = str(frac)
    while len(text) < digits:
        text = "0" + text
    return "%s%d.%s" % (sign, whole, text)


def uptime_text(uptime_s):
    """Hours and minutes, truncated. h:mm."""
    total = int(uptime_s)
    if total < 0:
        total = 0
    hours = total // 3600
    minutes = (total % 3600) // 60
    return "%d:%02d" % (hours, minutes)


def wifi_line(status, rssi):
    """Link status integer and RSSI. The network name is not drawn."""
    try:
        text = "wifi %d" % int(status)
    except (TypeError, ValueError):
        text = "wifi na"
    if rssi is None:
        return text
    try:
        return text + " %d" % int(rssi)
    except (TypeError, ValueError):
        return text


def gauge_line(reading):
    """VCELL volts and SOC percent. Other gauge registers stay off the strip."""
    if not isinstance(reading, dict):
        return "gauge n/a"
    try:
        volts = _fmt_fixed(reading["vcell_v"], 2)
        pct = _fmt_fixed(reading["soc_pct"], 1)
    except Exception:
        return "gauge n/a"
    return volts + "v " + pct + "%"


def status_lines(uptime_s, wifi_status, rssi, reading):
    return (
        uptime_text(uptime_s) + " " + wifi_line(wifi_status, rssi),
        gauge_line(reading),
    )


def _clear(buf):
    n = len(buf)
    i = 0
    step = len(_BLANK)
    while i + step <= n:
        buf[i:i + step] = _BLANK
        i += step
    while i < n:
        buf[i] = 0
        i += 1


def _draw_char(buf, ch, x, y, width, scale):
    rows = glyph_rows(ch)
    row = 0
    limit_y = display_strip.STRIP_H
    while row < 7:
        bits = rows[row]
        col = 0
        while col < 5:
            if (bits >> (4 - col)) & 1:
                sy = 0
                while sy < scale:
                    sx = 0
                    py = y + row * scale + sy
                    while sx < scale:
                        px = x + col * scale + sx
                        if px >= 0 and py >= 0 and px < width and py < limit_y:
                            off = (py * width + px) * 2
                            buf[off] = 0xFF
                            buf[off + 1] = 0xFF
                        sx += 1
                    sy += 1
            col += 1
        row += 1


def _draw_text(buf, text, x, y, width, scale):
    advance = 6 * scale
    i = 0
    while i < len(text):
        if x >= width:
            break
        _draw_char(buf, text[i], x, y, width, scale)
        x += advance
        i += 1


def paint_status(buf, uptime_s, wifi_status, rssi, reading, width=None):
    """Clear the 480x40 strip and draw this minute's status."""
    if width is None:
        width = display_strip.WIDTH
    _clear(buf)
    lines = status_lines(uptime_s, wifi_status, rssi, reading)
    i = 0
    while i < len(lines):
        _draw_text(buf, lines[i], TEXT_X, TEXT_Y[i], width, TEXT_SCALE)
        i += 1
    return lines


def redraw_status(spi, dc, cs, buf, uptime_s, wifi_status, rssi, reading):
    lines = paint_status(buf, uptime_s, wifi_status, rssi, reading)
    display_strip.blit_strip(spi, dc, cs, 0, buf)
    return lines


def prepare_panel(spi, dc, cs, rst, pwm, sleep_ms):
    """Init the ILI9488 and hold the backlight at 20 percent."""
    display_strip.init_display(spi, dc, cs, rst, sleep_ms)
    duty = backlight.duty_u16(DUTY_PCT)
    pwm.duty_u16(duty)
    return duty


def _wifi_now(wlan):
    try:
        status = wlan.status()
    except Exception:
        status = None
    rssi = None
    if wlan.isconnected():
        try:
            rssi = wlan.status("rssi")
        except Exception:
            rssi = None
    return status, rssi


def run(wlan, cfg, log, ticks_ms, ticks_diff, sleep_ms, blink, redraw, gauge_read, connect, sync, limit=None):
    """Log once a minute until limit, or until Ctrl-C when limit is None."""
    start = ticks_ms()
    n = 0
    while limit is None or n < limit:
        if not wlan.isconnected():
            wlan, _ok = connect(cfg)
        now = ticks_ms()
        status, rssi = _wifi_now(wlan)
        payload = {
            "uptime_s": ticks_diff(now, start) // 1000,
            "wifi_status": status,
            "rssi": rssi,
            "gauge": gauge_read(now),
        }
        if n == 0:
            payload["start_ticks_ms"] = start
            payload["duty_pct"] = DUTY_PCT
            payload["duty_u16"] = backlight.duty_u16(DUTY_PCT)
        line = json.dumps(payload)
        print(line)
        log.write(line + "\n")
        log.flush()
        sync()
        blink()
        redraw(n, payload["uptime_s"], status, rssi, payload["gauge"])
        n += 1
        if limit is not None and n >= limit:
            break
        sleep_ms(INTERVAL_MS)
    return 0


def run_guard(body, log, sync):
    try:
        return body()
    except KeyboardInterrupt:
        print("INFO stopped")
        return 0
    finally:
        log.flush()
        sync()
        log.close()


def main():
    from machine import I2C, Pin, PWM, SPI
    import network
    import time

    cfg, err = load_wifi()
    if cfg is None:
        print("FAIL " + err)
        return 1

    led = backlight.open_led(Pin)
    led.value(0)
    pwm = backlight.open_pwm(PWM, Pin)
    tp_cs = Pin(display_strip.TP_CS, Pin.OUT, value=1)
    cs = Pin(display_strip.LCD_CS, Pin.OUT, value=1)
    dc = Pin(display_strip.DC, Pin.OUT, value=1)
    rst = Pin(display_strip.RST, Pin.OUT, value=1)
    spi = SPI(
        1, baudrate=display_strip.BAUD,
        sck=Pin(display_strip.SCK),
        mosi=Pin(display_strip.MOSI),
        miso=Pin(display_strip.MISO),
    )
    prepare_panel(spi, dc, cs, rst, pwm, time.sleep_ms)
    tp_cs.value(1)
    buf = bytearray(display_strip.STRIP_BYTES)

    def redraw(_step, uptime_s, wifi_status, rssi, reading):
        redraw_status(spi, dc, cs, buf, uptime_s, wifi_status, rssi, reading)

    i2c = I2C(1, sda=Pin(gauge.SDA), scl=Pin(gauge.SCL), freq=gauge.FREQ)

    def gauge_read(now):
        return read_gauge(i2c, now)

    wlan = network.WLAN(network.STA_IF)

    def connect(got):
        return site_config.connect_wifi(got)

    log = open_log()

    def blink():
        backlight.blink_led(led, time.sleep_ms)

    return run_guard(
        lambda: run(
            wlan, cfg, log, time.ticks_ms, time.ticks_diff, time.sleep_ms,
            blink, redraw, gauge_read, connect, os.sync,
        ),
        log, os.sync,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("INFO stopped")
