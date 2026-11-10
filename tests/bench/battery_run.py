"""Cell runtime with USB unplugged. Run this file as main.py.

One JSON line per minute goes to /log_battery.jsonl. The backlight stays at
20 percent. One 480x40 strip is redrawn each minute so the panel shows a
live tile. Wi-Fi comes from site.local (name and passphrase only) and is
rejoined if it drops. The gauge reading is included when the MAX17048
answers, otherwise null. No HA token is read.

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
TILE = 8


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


def _block(buf, x, hi, lo, width):
    row = 0
    while row < TILE:
        col = 0
        while col < TILE:
            off = ((row * width) + x + col) * 2
            buf[off] = hi
            buf[off + 1] = lo
            col += 1
        row += 1


def paint_tile(buf, step, width=None):
    """Move an 8 px white block across the strip. One block per minute."""
    if width is None:
        width = display_strip.WIDTH
    span = width - TILE
    if span < 1:
        span = 1
    x = (step * 16) % span
    if step > 0:
        prev = ((step - 1) * 16) % span
        _block(buf, prev, 0, 0, width)
    _block(buf, x, 0xFF, 0xFF, width)


def redraw_tile(spi, dc, cs, buf, step):
    paint_tile(buf, step)
    display_strip.blit_strip(spi, dc, cs, 0, buf)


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
        redraw(n)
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

    def redraw(step):
        redraw_tile(spi, dc, cs, buf, step)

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
