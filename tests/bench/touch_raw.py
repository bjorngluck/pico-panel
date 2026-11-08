"""Phase 0 raw touch reads and a 5-point affine calibration.

LCD CS (GP9) and touch CS (GP16) are high before any read. Samples are taken
only while GP17 is low. 100 samples of X (0xD0), Y (0x90) and Z1 (0xB0).
Abort if the actual SPI baud is over 2.5 MHz.

PLAN_v0.md T1: spread under 30 counts. T2: fitted points within 8 px.
A timeout prints FAIL. Each target gets a crosshair. The fit must land
within 8 px or calibration is not written. Each sample is an SPI read-back
of the XPT2046 response.
"""

import json
import os
import sys
import time

SCK = 10
MOSI = 11
MISO = 12
DC = 8
LCD_CS = 9
T_CS = 16
IRQ = 17
CROSS = 12
SAMPLES = 100
SPREAD_MAX = 29
BAUD_LIMIT = 2500000
BAUD = 2_000_000
CAL_TMP = "calib.json.new"
CAL_PATH = "calib.json"

# Screen targets for the 5-point fit, in pixels (origin top left).
SCREEN_POINTS = (
    (40, 40),
    (440, 40),
    (40, 280),
    (440, 280),
    (240, 160),
)


def parse_baud(text):
    key = "baudrate="
    idx = text.find(key)
    if idx < 0:
        return None
    idx += len(key)
    num = 0
    saw = False
    while idx < len(text) and text[idx].isdigit():
        saw = True
        num = num * 10 + (ord(text[idx]) - 48)
        idx += 1
    if not saw:
        return None
    return num


def read_axis(spi, cs, cmd):
    """Command plus SPI read-back of the 2-byte XPT2046 response.

    Returns None when the controller does not return both bytes.
    """
    cs.value(0)
    tx = bytearray(3)
    tx[0] = cmd
    rx = bytearray(3)
    if hasattr(spi, "write_readinto"):
        spi.write_readinto(tx, rx)
        hi = rx[1]
        lo = rx[2]
        if rx is None or len(rx) < 3:
            cs.value(1)
            return None
    else:
        spi.write(bytearray([cmd]))
        data = spi.read(2, 0x00)
        if data is None or len(data) < 2:
            cs.value(1)
            return None
        hi = data[0]
        lo = data[1]
    cs.value(1)
    return ((hi << 8) | lo) >> 3


def _solve3(rows):
    a = []
    for row in rows:
        a.append(list(row))
    col = 0
    while col < 3:
        pivot = col
        scan = col
        while scan < 3:
            if abs(a[scan][col]) > abs(a[pivot][col]):
                pivot = scan
            scan += 1
        if a[pivot][col] == 0:
            raise ValueError("singular")
        tmp = a[col]
        a[col] = a[pivot]
        a[pivot] = tmp
        div = a[col][col]
        c = col
        while c < 4:
            a[col][c] = a[col][c] / div
            c += 1
        r = 0
        while r < 3:
            if r != col:
                factor = a[r][col]
                c = col
                while c < 4:
                    a[r][c] = a[r][c] - factor * a[col][c]
                    c += 1
            r += 1
        col += 1
    return (a[0][3], a[1][3], a[2][3])


def _normal(raw_pts, targets):
    sxx = sxy = sx = syy = sy = sn = 0.0
    sxu = syu = su = 0.0
    i = 0
    while i < len(raw_pts):
        x, y = raw_pts[i]
        u = targets[i]
        sxx += x * x
        sxy += x * y
        sx += x
        syy += y * y
        sy += y
        sn += 1.0
        sxu += x * u
        syu += y * u
        su += u
        i += 1
    return _solve3((
        (sxx, sxy, sx, sxu),
        (sxy, syy, sy, syu),
        (sx, sy, sn, su),
    ))


def fit_affine(raw_pts, screen_pts):
    """Least-squares affine. Returns (a, b, c, d, e, f) for
    x' = a*x + b*y + c, y' = d*x + e*y + f.
    """
    xs = []
    ys = []
    i = 0
    while i < len(screen_pts):
        xs.append(screen_pts[i][0])
        ys.append(screen_pts[i][1])
        i += 1
    a, b, c = _normal(raw_pts, xs)
    d, e, f = _normal(raw_pts, ys)
    return (a, b, c, d, e, f)


def apply_affine(coeff, x, y):
    a, b, c, d, e, f = coeff
    return (a * x + b * y + c, d * x + e * y + f)


def write_calib(coeff, raw_pts, screen_pts, tmp=CAL_TMP, dest=CAL_PATH):
    payload = {
        "coeff": [coeff[0], coeff[1], coeff[2], coeff[3], coeff[4], coeff[5]],
        "raw": raw_pts,
        "screen": screen_pts,
    }
    fh = open(tmp, "w")
    try:
        fh.write(json.dumps(payload))
    finally:
        fh.close()
    os.rename(tmp, dest)


def spread(values):
    lo = values[0]
    hi = values[0]
    for value in values:
        if value < lo:
            lo = value
        if value > hi:
            hi = value
    return hi - lo


def sample_while_down(spi, tp_cs, irq, ticks_ms, ticks_diff, sleep_ms, n=SAMPLES, wait_ms=30000):
    """Collect n samples, and only while the pen IRQ (GP17) is low."""
    xs = []
    ys = []
    zs = []
    start = ticks_ms()
    while len(xs) < n:
        if ticks_diff(ticks_ms(), start) > wait_ms:
            return None
        if irq.value() != 0:
            sleep_ms(5)
            continue
        x = read_axis(spi, tp_cs, 0xD0)
        y = read_axis(spi, tp_cs, 0x90)
        z = read_axis(spi, tp_cs, 0xB0)
        if x is None or y is None or z is None:
            return "readfail"
        xs.append(x)
        ys.append(y)
        zs.append(z)
    return xs, ys, zs


def _lcd_window(spi, dc, cs, x0, y0, x1, y1):
    import display_strip

    display_strip.write_cmd(spi, dc, cs, 0x2A)
    display_strip.write_data(spi, dc, cs, (x0 >> 8) & 0xFF)
    display_strip.write_data(spi, dc, cs, x0 & 0xFF)
    display_strip.write_data(spi, dc, cs, (x1 >> 8) & 0xFF)
    display_strip.write_data(spi, dc, cs, x1 & 0xFF)
    display_strip.write_cmd(spi, dc, cs, 0x2B)
    display_strip.write_data(spi, dc, cs, (y0 >> 8) & 0xFF)
    display_strip.write_data(spi, dc, cs, y0 & 0xFF)
    display_strip.write_data(spi, dc, cs, (y1 >> 8) & 0xFF)
    display_strip.write_data(spi, dc, cs, y1 & 0xFF)
    display_strip.write_cmd(spi, dc, cs, 0x2C)


def draw_crosshair(spi, dc, cs, x, y, arm=CROSS):
    """White cross at a calibration target (12 px arms, centre pixel)."""
    import display_strip

    x0 = x - arm
    if x0 < 0:
        x0 = 0
    x1 = x + arm
    if x1 > display_strip.WIDTH - 1:
        x1 = display_strip.WIDTH - 1
    y0 = y - arm
    if y0 < 0:
        y0 = 0
    y1 = y + arm
    if y1 > display_strip.HEIGHT - 1:
        y1 = display_strip.HEIGHT - 1
    white = b"\xFF\xFF"
    _lcd_window(spi, dc, cs, x0, y, x1, y)
    display_strip.write_data_buf(spi, dc, cs, white * (x1 - x0 + 1))
    _lcd_window(spi, dc, cs, x, y0, x, y1)
    display_strip.write_data_buf(spi, dc, cs, white * (y1 - y0 + 1))


def within_px(coeff, raw_pts, screen_pts, limit=8):
    """True when every fitted point is within limit px of its target."""
    i = 0
    while i < len(raw_pts):
        px, py = apply_affine(coeff, raw_pts[i][0], raw_pts[i][1])
        sx, sy = screen_pts[i]
        if abs(px - sx) > limit or abs(py - sy) > limit:
            return False
        i += 1
    return True


def collect_five(spi, tp_cs, irq, ticks_ms, ticks_diff, sleep_ms, draw=None, wait_ms=15000):
    """One raw point per screen target, taken only while GP17 is low."""
    raw = []
    for point in SCREEN_POINTS:
        print("INFO tap_target %s" % (point,))
        if draw is not None:
            draw(point)
        start = ticks_ms()
        got = None
        while got is None:
            if ticks_diff(ticks_ms(), start) > wait_ms:
                return None
            if irq.value() != 0:
                sleep_ms(5)
                continue
            xs = []
            ys = []
            k = 0
            while k < 5 and irq.value() == 0:
                x = read_axis(spi, tp_cs, 0xD0)
                y = read_axis(spi, tp_cs, 0x90)
                if x is None or y is None:
                    return "readfail"
                xs.append(x)
                ys.append(y)
                k += 1
            if xs:
                got = (sum(xs) // len(xs), sum(ys) // len(ys))
        raw.append(got)
        while irq.value() == 0:
            sleep_ms(5)
    return raw


def one_read():
    """Single X/Y/Z1 read for the mem_spike heap checkpoint. CS lines start high."""
    from machine import Pin, SPI

    lcd_cs = Pin(LCD_CS, Pin.OUT, value=1)
    tp_cs = Pin(T_CS, Pin.OUT, value=1)
    spi = SPI(1, baudrate=BAUD, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    lcd_cs.value(1)
    tp_cs.value(1)
    x = read_axis(spi, tp_cs, 0xD0)
    y = read_axis(spi, tp_cs, 0x90)
    z = read_axis(spi, tp_cs, 0xB0)
    tp_cs.value(1)
    lcd_cs.value(1)
    return x, y, z


def run_touch(spi, lcd_cs, dc, tp_cs, irq, ticks_ms, ticks_diff, sleep_ms):
    """Spread, then five crosshair taps. Timeout or an 8 px miss is FAIL."""
    print(
        "INFO draws nothing on screen. Watch the terminal for tap_target"
        " prompts at the top left, top right, bottom left, bottom right,"
        " and centre."
    )
    lcd_cs.value(1)
    tp_cs.value(1)
    text = str(spi)
    print("INFO spi %s" % text)
    baud = parse_baud(text)
    if baud is None or baud > BAUD_LIMIT:
        print("FAIL baud %s" % text)
        print("FAIL")
        return 1
    print("PASS baud %d" % baud)

    got = sample_while_down(spi, tp_cs, irq, ticks_ms, ticks_diff, sleep_ms)
    if got == "readfail":
        print("FAIL spi read-back")
        print("FAIL")
        return 1
    if got is None:
        print("FAIL samples timeout")
        print("FAIL")
        return 1
    xs, ys, zs = got
    print("INFO samples %d" % len(xs))
    print("INFO spread_x %d" % spread(xs))
    print("INFO spread_y %d" % spread(ys))
    print("INFO spread_z %d" % spread(zs))
    failed = False
    if spread(xs) <= SPREAD_MAX:
        print("PASS spread_x %d" % spread(xs))
    else:
        print("FAIL spread_x %d" % spread(xs))
        failed = True
    if spread(ys) <= SPREAD_MAX:
        print("PASS spread_y %d" % spread(ys))
    else:
        print("FAIL spread_y %d" % spread(ys))
        failed = True

    def draw(point):
        draw_crosshair(spi, dc, lcd_cs, point[0], point[1])

    raw = collect_five(
        spi, tp_cs, irq, ticks_ms, ticks_diff, sleep_ms, draw=draw
    )
    if raw == "readfail":
        print("FAIL spi read-back")
        print("FAIL")
        return 1
    if raw is None or len(raw) != 5:
        print("FAIL tap timeout")
        print("FAIL")
        return 1
    coeff = fit_affine(raw, SCREEN_POINTS)
    if not within_px(coeff, raw, SCREEN_POINTS, 8):
        print("FAIL accuracy over 8 px")
        print("FAIL")
        return 1
    write_calib(coeff, raw, SCREEN_POINTS)
    print("PASS calib_written")
    if failed:
        print("FAIL")
        return 1
    print("PASS")
    return 0


def main():
    from machine import Pin, SPI

    lcd_cs = Pin(LCD_CS, Pin.OUT, value=1)
    dc = Pin(DC, Pin.OUT, value=1)
    tp_cs = Pin(T_CS, Pin.OUT, value=1)
    irq = Pin(IRQ, Pin.IN)
    spi = SPI(1, baudrate=BAUD, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    return run_touch(
        spi, lcd_cs, dc, tp_cs, irq,
        time.ticks_ms, time.ticks_diff, time.sleep_ms,
    )


if __name__ == "__main__":
    sys.exit(main())
