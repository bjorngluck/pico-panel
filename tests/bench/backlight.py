"""Backlight current steps on GP13 (PWM, 1 kHz), then an idle demo.

Steps, held 30 s each. The label and duty are drawn on the LCD and one
JSON line is appended to /log_backlight.jsonl. The on-board LED blinks
once at each step change. On Pico 2 W that LED is Pin("LED"). GPIO 25 is
the wireless clock and is not driven.

Idle demo: full on, dim to 20% after 15 s with no touch, off after 60 s
with no touch. XPT2046 IRQ on GP17 is active low and wakes the backlight
to 100%.

Run as main.py with the Pico USB unplugged so the dock meter and CRATE
are not skewed by VBUS. Ctrl-C prints INFO stopped, closes the log, and
returns to the REPL.
"""

import json

BL_PIN = 13
IRQ_PIN = 17
LED_NAME = "LED"
FREQ_HZ = 1000
HOLD_MS = 30000
DIM_AFTER_MS = 15000
OFF_AFTER_MS = 60000
DUTY_FULL = 65535
LOG_PATH = "/log_backlight.jsonl"
PLACE_PATH = "/place.txt"
PLACES = ("docked", "undocked", "bench")

WIDTH = 480
HEIGHT = 320
SCK = 10
MOSI = 11
MISO = 12
DC = 8
LCD_CS = 9
RST = 15
TP_CS = 16
BAUD = 18_750_000
SCALE = 8

STEPS = (
    ("on 100%", 100),
    ("50%", 50),
    ("20%", 20),
    ("5%", 5),
    ("off", 0),
)

E0 = (
    0x00, 0x13, 0x18, 0x04, 0x0F, 0x06, 0x3A, 0x56,
    0x4D, 0x03, 0x0A, 0x06, 0x30, 0x3E, 0x0F,
)
E1 = (
    0x00, 0x13, 0x18, 0x01, 0x11, 0x06, 0x38, 0x34,
    0x4D, 0x06, 0x0D, 0x0B, 0x31, 0x37, 0x0F,
)


def _rows(*text):
    return tuple(int(row, 2) for row in text)


# 5x7, bit 4 is the left pixel. Enough for the step labels and a duty line.
FONT = {
    " ": _rows("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "%": _rows("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "0": _rows("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": _rows("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": _rows("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": _rows("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": _rows("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": _rows("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": _rows("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": _rows("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": _rows("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": _rows("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "a": _rows("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "d": _rows("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    "e": _rows("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": _rows("00110", "01001", "01000", "11100", "01000", "01000", "01000"),
    "i": _rows("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "k": _rows("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": _rows("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": _rows("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": _rows("00000", "00000", "10110", "11001", "10001", "10001", "10001"),
    "o": _rows("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "t": _rows("00100", "00100", "01110", "00100", "00100", "00101", "00010"),
    "u": _rows("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "w": _rows("00000", "00000", "10001", "10001", "10101", "10101", "01010"),
    "y": _rows("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
}


def duty_u16(pct):
    if pct <= 0:
        return 0
    if pct >= 100:
        return DUTY_FULL
    return (DUTY_FULL * pct) // 100


def step_duties():
    return [duty_u16(pct) for _label, pct in STEPS]


def glyph_on(ch, col, row):
    bits = FONT.get(ch, FONT[" "])[row]
    return (bits >> (4 - col)) & 1


def render_line(text, scale=SCALE):
    """Black line with white glyphs. Returns (buf, width, height)."""
    advance = 6 * scale
    height = 7 * scale
    width = advance * len(text)
    if width < 1:
        width = 1
    if width > WIDTH:
        width = WIDTH
    buf = bytearray(width * height * 2)
    hi = 0xFF
    lo = 0xFF
    col_i = 0
    for ch in text:
        if col_i >= width:
            break
        row = 0
        while row < 7:
            col = 0
            while col < 5:
                if glyph_on(ch, col, row):
                    sy = 0
                    while sy < scale:
                        sx = 0
                        while sx < scale:
                            x = col_i + col * scale + sx
                            y = row * scale + sy
                            if x < width:
                                off = (y * width + x) * 2
                                buf[off] = hi
                                buf[off + 1] = lo
                            sx += 1
                        sy += 1
                col += 1
            row += 1
        col_i += advance
    return buf, width, height


class Idle:
    """Touch (IRQ low) restarts the full-on timer."""

    def __init__(self, now_ms):
        self.anchor = now_ms
        self.pct = 100

    def update(self, now_ms, irq_low):
        if irq_low:
            changed = self.pct != 100
            self.anchor = now_ms
            self.pct = 100
            return self.pct, changed
        elapsed = now_ms - self.anchor
        if elapsed >= OFF_AFTER_MS:
            nxt = 0
        elif elapsed >= DIM_AFTER_MS:
            nxt = 20
        else:
            nxt = 100
        changed = nxt != self.pct
        self.pct = nxt
        return self.pct, changed


def load_place(path=PLACE_PATH, opener=open):
    try:
        fh = opener(path, "r")
    except OSError:
        return None
    try:
        text = fh.read().strip()
    finally:
        fh.close()
    if text in PLACES:
        return text
    return None


def open_log(path=LOG_PATH, opener=open):
    return opener(path, "a")


def blink_led(led, sleep_ms, ms=150):
    """One pulse. The LED is off during the meter hold."""
    led.value(1)
    sleep_ms(ms)
    led.value(0)


def announce(label, pct, ticks_ms, hold_s, place, draw, blink, log):
    draw(label, pct)
    blink()
    payload = {
        "label": label,
        "duty_pct": pct,
        "duty_u16": duty_u16(pct),
        "freq_hz": FREQ_HZ,
        "ticks_ms": ticks_ms,
        "place": place,
    }
    if hold_s is not None:
        payload["hold_s"] = hold_s
    line = json.dumps(payload)
    print("LABEL %s" % label)
    print(line)
    log.write(line + "\n")
    log.flush()
    return line


def run_steps(set_duty, sleep_ms, ticks_ms, draw, blink, log, place, hold_ms=HOLD_MS):
    duties = []
    for label, pct in STEPS:
        duty = duty_u16(pct)
        set_duty(FREQ_HZ, duty)
        duties.append(duty)
        announce(label, pct, ticks_ms(), hold_ms // 1000, place, draw, blink, log)
        sleep_ms(hold_ms)
    return duties


def idle_name(pct, previous):
    if pct == 100 and previous not in (None, 100):
        return "idle wake"
    if pct == 100:
        return "idle on"
    if pct == 20:
        return "idle dim"
    return "idle off"


def run_idle(idle, set_duty, ticks_ms, irq_value, points, draw, blink, log, place):
    """Apply idle.update at each timestamp. irq_value(now) is 0 when touched."""
    seen = []
    for now in points:
        pct, changed = idle.update(now, irq_value(now) == 0)
        if changed or not seen:
            set_duty(FREQ_HZ, duty_u16(pct))
            previous = seen[-1] if seen else None
            announce(idle_name(pct, previous), pct, now, None, place, draw, blink, log)
            seen.append(pct)
    return seen


def run_guard(body, log):
    """Ctrl-C prints INFO stopped, flushes the log, and returns 0.

    The script then falls off the end and the board returns to the REPL.
    """
    try:
        return body()
    except KeyboardInterrupt:
        print("INFO stopped")
        return 0
    finally:
        log.flush()
        log.close()


def open_pwm(PWM, Pin):
    pwm = PWM(Pin(BL_PIN))
    pwm.freq(FREQ_HZ)
    return pwm


def open_irq(Pin):
    return Pin(IRQ_PIN, Pin.IN)


def open_led(Pin):
    return Pin(LED_NAME, Pin.OUT)


def write_cmd(spi, dc, cs, cmd):
    cs.value(1)
    dc.value(0)
    cs.value(0)
    spi.write(bytearray([cmd]))
    cs.value(1)


def write_data(spi, dc, cs, value):
    cs.value(1)
    dc.value(1)
    cs.value(0)
    spi.write(bytearray([value]))
    cs.value(1)


def write_data_buf(spi, dc, cs, buf):
    cs.value(1)
    dc.value(1)
    cs.value(0)
    spi.write(buf)
    cs.value(1)


def init_display(spi, dc, cs, rst, sleep_ms):
    """Same init as display_strip.py (LCD_TEST.py:63-125)."""
    rst.value(1)
    sleep_ms(5)
    rst.value(0)
    sleep_ms(10)
    rst.value(1)
    sleep_ms(5)
    write_cmd(spi, dc, cs, 0x21)
    write_cmd(spi, dc, cs, 0xC2)
    write_data(spi, dc, cs, 0x33)
    write_cmd(spi, dc, cs, 0xC5)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x1E)
    write_data(spi, dc, cs, 0x80)
    write_cmd(spi, dc, cs, 0xB1)
    write_data(spi, dc, cs, 0xB0)
    write_cmd(spi, dc, cs, 0x36)
    write_data(spi, dc, cs, 0x28)
    write_cmd(spi, dc, cs, 0xE0)
    for value in E0:
        write_data(spi, dc, cs, value)
    write_cmd(spi, dc, cs, 0xE1)
    for value in E1:
        write_data(spi, dc, cs, value)
    write_cmd(spi, dc, cs, 0x3A)
    write_data(spi, dc, cs, 0x55)
    write_cmd(spi, dc, cs, 0x11)
    sleep_ms(120)
    write_cmd(spi, dc, cs, 0x29)
    write_cmd(spi, dc, cs, 0xB6)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x62)
    write_cmd(spi, dc, cs, 0x36)
    write_data(spi, dc, cs, 0x28)


def set_window(spi, dc, cs, x0, y0, x1, y1):
    write_cmd(spi, dc, cs, 0x2A)
    write_data(spi, dc, cs, (x0 >> 8) & 0xFF)
    write_data(spi, dc, cs, x0 & 0xFF)
    write_data(spi, dc, cs, (x1 >> 8) & 0xFF)
    write_data(spi, dc, cs, x1 & 0xFF)
    write_cmd(spi, dc, cs, 0x2B)
    write_data(spi, dc, cs, (y0 >> 8) & 0xFF)
    write_data(spi, dc, cs, y0 & 0xFF)
    write_data(spi, dc, cs, (y1 >> 8) & 0xFF)
    write_data(spi, dc, cs, y1 & 0xFF)
    write_cmd(spi, dc, cs, 0x2C)


def blit_buf(spi, dc, cs, x, y, buf, width, height):
    set_window(spi, dc, cs, x, y, x + width - 1, y + height - 1)
    write_data_buf(spi, dc, cs, buf)


def fill_screen(spi, dc, cs, colour=0x0000):
    strip_h = 40
    buf = bytearray(WIDTH * strip_h * 2)
    hi = (colour >> 8) & 0xFF
    lo = colour & 0xFF
    i = 0
    while i < len(buf):
        buf[i] = hi
        buf[i + 1] = lo
        i += 2
    y = 0
    while y < HEIGHT:
        blit_buf(spi, dc, cs, 0, y, buf, WIDTH, strip_h)
        y += strip_h


def paint_step(spi, dc, cs, label, pct):
    """Draw the step label and the duty word in large text."""
    lines = (label, "duty %d" % duty_u16(pct))
    y = 40
    for text in lines:
        buf, width, height = render_line(text, SCALE)
        blit_buf(spi, dc, cs, 16, y, buf, width, height)
        y += height + 16


def main():
    from machine import Pin, PWM, SPI
    import time

    place = "bench"
    filed = load_place()
    if filed:
        place = filed
    led = open_led(Pin)
    led.value(0)
    pwm = open_pwm(PWM, Pin)
    irq = open_irq(Pin)
    tp_cs = Pin(TP_CS, Pin.OUT, value=1)
    cs = Pin(LCD_CS, Pin.OUT, value=1)
    dc = Pin(DC, Pin.OUT, value=1)
    rst = Pin(RST, Pin.OUT, value=1)
    spi = SPI(1, baudrate=BAUD, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))

    def set_duty(freq, duty):
        pwm.freq(freq)
        pwm.duty_u16(duty)

    def draw(label, pct):
        paint_step(spi, dc, cs, label, pct)

    def blink():
        blink_led(led, time.sleep_ms)

    log = open_log()

    def body():
        set_duty(FREQ_HZ, DUTY_FULL)
        init_display(spi, dc, cs, rst, time.sleep_ms)
        tp_cs.value(1)
        fill_screen(spi, dc, cs)
        run_steps(set_duty, time.sleep_ms, time.ticks_ms, draw, blink, log, place)
        idle = Idle(time.ticks_ms())
        start = time.ticks_ms()
        last = None
        while time.ticks_diff(time.ticks_ms(), start) < OFF_AFTER_MS + 1000:
            now = time.ticks_ms()
            pct, changed = idle.update(now, irq.value() == 0)
            if changed or last is None:
                set_duty(FREQ_HZ, duty_u16(pct))
                announce(idle_name(pct, last), pct, now, None, place, draw, blink, log)
                last = pct
            time.sleep_ms(50)
            if last == 0 and time.ticks_diff(time.ticks_ms(), idle.anchor) >= OFF_AFTER_MS:
                break
        return 0

    return run_guard(body, log)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("INFO stopped")
