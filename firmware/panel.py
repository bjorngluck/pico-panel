"""ILI9488 window blits for the 480x320 panel."""

try:
    import config
    from text import paint_line
except ImportError:
    from firmware import config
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
    try:
        import display_strip
    except ImportError:
        from firmware import display_strip

    display_strip.init_display(spi, dc, cs, rst, sleep_ms)


def _black_strip():
    return bytearray(config.SCREEN_W * 40 * 2)


def fill_screen(spi, dc, cs):
    buf = _black_strip()
    y = 0
    while y < config.SCREEN_H:
        blit(spi, dc, cs, 0, y, buf, config.SCREEN_W, 40)
        y += 40


def fill_rect(spi, dc, cs, x, y, width, height):
    """Black fill using the existing 40-row strip. No full framebuffer."""
    if width <= 0 or height <= 0:
        return
    buf = bytearray(width * 40 * 2)
    row = 0
    while row < height:
        band = 40
        if row + band > height:
            band = height - row
        blit(spi, dc, cs, x, y + row, buf[: width * band * 2], width, band)
        row += band


def draw_lines(spi, dc, cs, lines):
    """Paint setup lines from the top. A draw error is raised, not swallowed."""
    fill_screen(spi, dc, cs)
    y = 4
    for line in lines:
        text = "" if line is None else str(line)
        buf = paint_line(text, config.SCREEN_W, scale=2)
        blit(spi, dc, cs, 0, y, buf, config.SCREEN_W, config.LINE_H)
        y += config.LINE_H
        if y + config.LINE_H > config.SCREEN_H:
            break
