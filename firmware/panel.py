"""ILI9488 window blits for the 480x320 panel."""

try:
    import config
    from text import fill_buf, paint_line, paint_text
except ImportError:
    from firmware import config
    from firmware.text import fill_buf, paint_line, paint_text


_touch_cs = None
BUTTON_LABEL = "Check for update"
BUTTON_X = 20
BUTTON_Y = 176
BUTTON_W = 440
BUTTON_H = 112
WHITE = 0xFFFF
BLACK = 0x0000


def hold_touch_cs(cs):
    """Keep the touch chip select so LCD writes can leave it high."""
    global _touch_cs
    _touch_cs = cs


def _idle_touch():
    if _touch_cs is not None:
        _touch_cs.value(1)


def write_cmd(spi, dc, cs, cmd):
    _idle_touch()
    cs.value(1)
    dc.value(0)
    cs.value(0)
    spi.write(bytearray([cmd]))
    cs.value(1)


def write_data(spi, dc, cs, value):
    _idle_touch()
    cs.value(1)
    dc.value(1)
    cs.value(0)
    spi.write(bytearray([value & 0xFF]))
    cs.value(1)


def write_buf(spi, dc, cs, buf):
    _idle_touch()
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


def fill_rect(spi, dc, cs, x, y, width, height, color=BLACK):
    """Fill using the existing 40-row strip. No full framebuffer."""
    if width <= 0 or height <= 0:
        return
    buf = bytearray(width * 40 * 2)
    fill_buf(buf, width, 40, color)
    row = 0
    while row < height:
        band = 40
        if row + band > height:
            band = height - row
        blit(spi, dc, cs, x, y + row, buf[: width * band * 2], width, band)
        row += band


def draw_button(spi, dc, cs, x=None, y=None, width=None, height=None, label=None):
    """White bordered button with a centered label. Drawn in 40-row strips."""
    if x is None:
        x = BUTTON_X
    if y is None:
        y = BUTTON_Y
    if width is None:
        width = BUTTON_W
    if height is None:
        height = BUTTON_H
    if label is None:
        label = BUTTON_LABEL
    fill_rect(spi, dc, cs, x, y, width, height, BLACK)
    fill_rect(spi, dc, cs, x, y, width, 3, WHITE)
    fill_rect(spi, dc, cs, x, y + height - 3, width, 3, WHITE)
    fill_rect(spi, dc, cs, x, y, 3, height, WHITE)
    fill_rect(spi, dc, cs, x + width - 3, y, 3, height, WHITE)
    text_w = len(label) * 12
    text_x = x + max(8, (width - text_w) // 2)
    text_y = y + (height - config.LINE_H) // 2
    buf = bytearray(width * config.LINE_H * 2)
    fill_buf(buf, width, config.LINE_H, BLACK)
    paint_text(buf, width, config.LINE_H, label, text_x - x, 1, WHITE, scale=2)
    blit(spi, dc, cs, x, text_y, buf, width, config.LINE_H)


def sleep_display(spi, dc, cs, pwm=None):
    """Backlight off, then ILI9488 sleep-in."""
    if pwm is not None:
        try:
            pwm.duty_u16(0)
        except Exception:
            pass
    write_cmd(spi, dc, cs, config.LCD_SLPIN)


def wake_display(spi, dc, cs, sleep_ms, pwm=None, duty=None, redraw=None):
    """ILI9488 sleep-out, wait, restore backlight, then redraw."""
    write_cmd(spi, dc, cs, config.LCD_SLPOUT)
    sleep_ms(config.SLPOUT_WAIT_MS)
    if pwm is not None and duty is not None:
        try:
            pwm.duty_u16(int(duty))
        except Exception:
            pass
    if redraw is not None:
        redraw()


def ready_lcd(spi, lcd_cs, touch_cs):
    """Touch CS high, LCD CS idle, LCD baud restored. Call before a blit."""
    if touch_cs is not None:
        touch_cs.value(1)
    if lcd_cs is not None:
        lcd_cs.value(1)
    if hasattr(spi, "init"):
        try:
            spi.init(baudrate=config.SPI_BAUD)
        except Exception:
            pass


def draw_connected(spi, dc, cs, gateway, version):
    """Connected status plus the Check for update button."""
    fill_screen(spi, dc, cs)
    lines = (
        "Connected",
        "gateway ok",
        "" if gateway is None else str(gateway),
        "version " + str(version),
    )
    y = 4
    for line in lines:
        buf = paint_line(line, config.SCREEN_W, scale=2)
        blit(spi, dc, cs, 0, y, buf, config.SCREEN_W, config.LINE_H)
        y += config.LINE_H
    draw_button(spi, dc, cs)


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
