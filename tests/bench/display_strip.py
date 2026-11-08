"""Phase 0 display init and 480x40 strip timing.

Init follows research LCD_TEST.py:63-125. The bench requests 24 MHz and
prints the actual baud from str(spi). A 37.5 MHz run is an INFO sweep only.
Strip median of 20 over 20 ms fails. Eight strips (full 480x320) over 150 ms
fails. Strip pixels are filled before either timer. The timed work is the
SPI transfer and the window commands. At most two buffers are live.

Visual check (on the board): eight colour bars and a 1 px white border,
origin top left. One 480x40 buffer is blitted eight times, then the top
and bottom border rows. Backlight GP13 is driven high. See tests/bench/README.md.
"""

import sys
import time

WIDTH = 480
HEIGHT = 320
STRIP_H = 40
STRIP_BYTES = WIDTH * STRIP_H * 2
BAUD = 24_000_000
SWEEP_BAUD = 37_500_000
# 0x3A is COLMOD. 0x55 is 16 bits per pixel (RGB565).
COLMOD_CMD = 0x3A
COLMOD_VALUE = 0x55
BPP = 16
STRIP_LIMIT_US = 20 * 1000
FULL_LIMIT_US = 150 * 1000
MEDIAN_N = 20

SCK = 10
MOSI = 11
MISO = 12
DC = 8
LCD_CS = 9
BL = 13
RST = 15
TP_CS = 16

# Gamma tables copied from LCD_TEST.py:82-113.
E0 = (
    0x00, 0x13, 0x18, 0x04, 0x0F, 0x06, 0x3A, 0x56,
    0x4D, 0x03, 0x0A, 0x06, 0x30, 0x3E, 0x0F,
)
E1 = (
    0x00, 0x13, 0x18, 0x01, 0x11, 0x06, 0x38, 0x34,
    0x4D, 0x06, 0x0D, 0x0B, 0x31, 0x37, 0x0F,
)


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
    """LCD_TEST.py:63-125. The caller turns GP13 on for the bars."""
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
    write_cmd(spi, dc, cs, COLMOD_CMD)
    write_data(spi, dc, cs, COLMOD_VALUE)
    write_cmd(spi, dc, cs, 0x11)
    sleep_ms(120)
    write_cmd(spi, dc, cs, 0x29)
    write_cmd(spi, dc, cs, 0xB6)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x62)
    write_cmd(spi, dc, cs, 0x36)
    write_data(spi, dc, cs, 0x28)


def rgb565(red, green, blue):
    return ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >> 3)


def _bar_colours():
    return (
        rgb565(255, 0, 0),
        rgb565(0, 255, 0),
        rgb565(0, 0, 255),
        rgb565(255, 255, 0),
        rgb565(255, 255, 255),
        rgb565(0, 0, 0),
        rgb565(255, 128, 0),
        rgb565(128, 0, 255),
    )


def _put_colour(buf, off, colour):
    buf[off] = (colour >> 8) & 0xFF
    buf[off + 1] = colour & 0xFF


def _solid_row(colour):
    row = bytearray(WIDTH * 2)
    i = 0
    span = WIDTH * 2
    while i < span:
        _put_colour(row, i, colour)
        i += 2
    return row


def _bar_row(colours, bar_w):
    """One 480 px row of colour bars, as bytes. Borders are patched per row."""
    row = bytearray(WIDTH * 2)
    col = 0
    while col < WIDTH:
        idx = col // bar_w
        if idx < len(colours):
            colour = colours[idx]
        else:
            colour = colours[-1]
        _put_colour(row, col * 2, colour)
        col += 1
    return row


def fill_bars(buf, y0):
    """Fill the one 480x40 strip buffer. The same buffer is reused for every strip.

    Builds one 480 px bar row and copies it with slice assignment. Left and
    right borders, and a full-white row at y 0 and y HEIGHT-1, are patched
    on each row.
    """
    colours = _bar_colours()
    bar_w = WIDTH // len(colours)
    white = rgb565(255, 255, 255)
    row = _bar_row(colours, bar_w)
    blank = _solid_row(white)
    span = WIDTH * 2
    white_hi = (white >> 8) & 0xFF
    white_lo = white & 0xFF
    r = 0
    while r < STRIP_H:
        y = y0 + r
        start = r * span
        if y == 0 or y == HEIGHT - 1:
            buf[start:start + span] = blank
        else:
            buf[start:start + span] = row
            buf[start] = white_hi
            buf[start + 1] = white_lo
            buf[start + span - 2] = white_hi
            buf[start + span - 1] = white_lo
        r += 1
    return buf


def set_window(spi, dc, cs, y0):
    y1 = y0 + STRIP_H - 1
    write_cmd(spi, dc, cs, 0x2A)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x01)
    write_data(spi, dc, cs, 0xDF)
    write_cmd(spi, dc, cs, 0x2B)
    write_data(spi, dc, cs, (y0 >> 8) & 0xFF)
    write_data(spi, dc, cs, y0 & 0xFF)
    write_data(spi, dc, cs, (y1 >> 8) & 0xFF)
    write_data(spi, dc, cs, y1 & 0xFF)
    write_cmd(spi, dc, cs, 0x2C)


def blit_strip(spi, dc, cs, y0, buf):
    set_window(spi, dc, cs, y0)
    write_data_buf(spi, dc, cs, buf)


def blit_row(spi, dc, cs, y, row):
    """One horizontal line. Window command plus the SPI write, no pixel fill."""
    write_cmd(spi, dc, cs, 0x2A)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x00)
    write_data(spi, dc, cs, 0x01)
    write_data(spi, dc, cs, 0xDF)
    write_cmd(spi, dc, cs, 0x2B)
    write_data(spi, dc, cs, (y >> 8) & 0xFF)
    write_data(spi, dc, cs, y & 0xFF)
    write_data(spi, dc, cs, (y >> 8) & 0xFF)
    write_data(spi, dc, cs, y & 0xFF)
    write_cmd(spi, dc, cs, 0x2C)
    write_data_buf(spi, dc, cs, row)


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


def wire_time_text(baud):
    """Milliseconds to clock one full RGB565 frame, to 0.1 ms, at this baud."""
    bits = WIDTH * HEIGHT * BPP
    tenths = (bits * 10000) // baud
    return "%d.%d" % (tenths // 10, tenths % 10)


def median(values):
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def time_us(ticks_us, ticks_diff, fn):
    start = ticks_us()
    fn()
    return ticks_diff(ticks_us(), start)


def run_display(spi, dc, cs, rst, tp_cs, bl, sleep_ms, ticks_us, ticks_diff, reinit):
    """Drive the panel. reinit(baud) returns an SPI whose str() shows that rate."""
    failed = False
    bl.value(1)
    tp_cs.value(1)
    cs.value(1)
    text = str(spi)
    print("INFO spi %s" % text)
    baud = parse_baud(text)
    print("INFO actual_baud %s" % baud)
    print("INFO pixel_format COLMOD 0x%02X %d bpp" % (COLMOD_VALUE, BPP))
    if baud:
        print("INFO wire_time_ms %s" % wire_time_text(baud))

    init_display(spi, dc, cs, rst, sleep_ms)
    bl.value(1)
    # One strip buffer for the blits. A second buffer, the white border
    # row, is built after the fills and before the full-screen timer.
    buf = bytearray(STRIP_BYTES)
    fill_bars(buf, 0)

    samples = []
    n = 0
    while n < MEDIAN_N:
        samples.append(time_us(ticks_us, ticks_diff, lambda: blit_strip(spi, dc, cs, 0, buf)))
        n += 1
    med = median(samples)
    print("INFO strip_median_us %d" % med)
    if med > STRIP_LIMIT_US:
        print("FAIL strip_median %d > %d" % (med, STRIP_LIMIT_US))
        failed = True
    else:
        print("PASS strip_median %d <= %d" % (med, STRIP_LIMIT_US))

    # Interior bars (no top or bottom screen edge). The border rows go on
    # after the eight blits, from the second buffer.
    fill_bars(buf, STRIP_H)
    edge = _solid_row(rgb565(255, 255, 255))

    def full():
        i = 0
        while i < 8:
            blit_strip(spi, dc, cs, i * STRIP_H, buf)
            i += 1
        blit_row(spi, dc, cs, 0, edge)
        blit_row(spi, dc, cs, HEIGHT - 1, edge)

    full_us = time_us(ticks_us, ticks_diff, full)
    print("INFO full_us %d" % full_us)
    if full_us > FULL_LIMIT_US:
        print("FAIL full_screen %d > %d" % (full_us, FULL_LIMIT_US))
        failed = True
    else:
        print("PASS full_screen %d <= %d" % (full_us, FULL_LIMIT_US))

    sweep = reinit(SWEEP_BAUD)
    print("INFO sweep %s" % sweep)
    if failed:
        print("FAIL")
        return 1
    print("PASS")
    return 0


def bench_once():
    """One init plus one strip blit, for the mem_spike heap checkpoint."""
    from machine import Pin, SPI

    bl = Pin(BL, Pin.OUT, value=1)
    tp_cs = Pin(TP_CS, Pin.OUT, value=1)
    cs = Pin(LCD_CS, Pin.OUT, value=1)
    dc = Pin(DC, Pin.OUT, value=1)
    rst = Pin(RST, Pin.OUT, value=1)
    spi = SPI(1, baudrate=BAUD, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    init_display(spi, dc, cs, rst, time.sleep_ms)
    bl.value(1)
    buf = bytearray(STRIP_BYTES)
    fill_bars(buf, 0)
    blit_strip(spi, dc, cs, 0, buf)
    tp_cs.value(1)
    cs.value(1)
    return spi


def main():
    from machine import Pin, SPI

    bl = Pin(BL, Pin.OUT, value=1)
    tp_cs = Pin(TP_CS, Pin.OUT, value=1)
    cs = Pin(LCD_CS, Pin.OUT, value=1)
    dc = Pin(DC, Pin.OUT, value=1)
    rst = Pin(RST, Pin.OUT, value=1)
    spi = SPI(1, baudrate=BAUD, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    return run_display(
        spi, dc, cs, rst, tp_cs, bl,
        time.sleep_ms, time.ticks_us, time.ticks_diff, reinit,
    )


if __name__ == "__main__":
    sys.exit(main())
