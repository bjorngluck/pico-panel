"""ILI9488 window blits for the status lines and the empty-cell screen."""

from firmware import config
from firmware.status import BATTERY_EMPTY
from firmware.text import paint_line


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
    spi.write(bytearray([value & 0xFF]))
    cs.value(1)


def write_buf(spi, dc, cs, buf):
    cs.value(1)
    dc.value(1)
    cs.value(0)
    spi.write(buf)
    cs.value(1)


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


def blit(spi, dc, cs, x, y, buf, width, height):
    set_window(spi, dc, cs, x, y, x + width - 1, y + height - 1)
    write_buf(spi, dc, cs, buf)


def init_display(spi, dc, cs, rst, sleep_ms):
    """Same init sequence as the bench strip. Touch CS stays high."""
    import display_strip

    display_strip.init_display(spi, dc, cs, rst, sleep_ms)


def _black_strip():
    return bytearray(config.SCREEN_W * 40 * 2)


def fill_screen(spi, dc, cs):
    buf = _black_strip()
    y = 0
    while y < config.SCREEN_H:
        blit(spi, dc, cs, 0, y, buf, config.SCREEN_W, 40)
        y += 40


def draw_status(spi, dc, cs, changed, lines, cache):
    """Blit only the indexes in changed. cache holds one line buffer per row."""
    width = config.SCREEN_W
    height = config.LINE_H
    i = 0
    while i < len(changed):
        index = changed[i]
        buf = paint_line(lines[index], width)
        cache[index] = buf
        blit(spi, dc, cs, 0, index * height, buf, width, height)
        i += 1


def draw_empty(spi, dc, cs, sleep_ms=None):
    """Full black frame with the empty-cell words, then a short hold."""
    fill_screen(spi, dc, cs)
    buf = paint_line(BATTERY_EMPTY)
    y = (config.SCREEN_H - config.LINE_H) // 2
    blit(spi, dc, cs, 0, y, buf, config.SCREEN_W, config.LINE_H)
    if sleep_ms is not None:
        sleep_ms(config.EMPTY_HOLD_MS)
