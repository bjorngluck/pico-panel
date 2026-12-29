"""Panel UI shell. Status bar, tile grid, and Settings. No full framebuffer."""

try:
    import config
    from text import fill_buf, paint_text, put_pixel
except ImportError:
    from firmware import config
    from firmware.text import fill_buf, paint_text, put_pixel


WHITE = 0xFFFF
BLACK = 0x0000
OFF_FILL = 0x18C3
OFF_BORDER = 0x4A69
ON_FILL = 0x0320
ON_BORDER = 0x07E0
STATUS_BG = 0x0000
SET_BORDER = 0xFFFF
MUTED_TEXT = 0xC618

MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

VIEW_GRID = "grid"
VIEW_SETTINGS = "settings"

SET_LABEL = "SET"
BACK_LABEL = "Back"
UPDATE_LABEL = "Check for update"
SETTINGS_TITLE = "Settings"


def _int(value, fallback=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def grid_bounds(cols, rows, screen_w, screen_h, top_y, pad, gap):
    """Return (x, y, w, h) for each tile, row-major. Fits the screen, no overlap."""
    cols = max(1, _int(cols, 1))
    rows = max(1, _int(rows, 1))
    screen_w = max(1, _int(screen_w, config.SCREEN_W))
    screen_h = max(1, _int(screen_h, config.SCREEN_H))
    top_y = max(0, _int(top_y, 0))
    pad = max(0, _int(pad, 0))
    gap = max(0, _int(gap, 0))
    x0 = pad
    y0 = top_y
    avail_w = screen_w - pad - x0
    avail_h = screen_h - pad - y0
    if avail_w < cols:
        avail_w = cols
    if avail_h < rows:
        avail_h = rows
    inner_w = avail_w - gap * (cols - 1)
    inner_h = avail_h - gap * (rows - 1)
    if inner_w < cols:
        inner_w = cols
        gap_x = 0
    else:
        gap_x = gap
    if inner_h < rows:
        inner_h = rows
        gap_y = 0
    else:
        gap_y = gap
    base_w = inner_w // cols
    base_h = inner_h // rows
    extra_w = inner_w % cols
    extra_h = inner_h % rows
    bounds = []
    y = y0
    row = 0
    while row < rows:
        height = base_h + (1 if row < extra_h else 0)
        x = x0
        col = 0
        while col < cols:
            width = base_w + (1 if col < extra_w else 0)
            bounds.append((x, y, width, height))
            x += width + gap_x
            col += 1
        y += height + gap_y
        row += 1
    return bounds


def hit_rect(x, y, bounds):
    if bounds is None:
        return False
    try:
        px = int(x)
        py = int(y)
        bx, by, bw, bh = bounds
    except (TypeError, ValueError):
        return False
    return bx <= px < bx + bw and by <= py < by + bh


class Tile:
    """One grid cell. A tap toggles `on` locally and marks only this tile dirty."""

    def __init__(self, index, label=None, on=False, bounds=None):
        self.index = _int(index, 0)
        if label is None:
            self.label = "Tile %d" % (self.index + 1)
        else:
            self.label = str(label)
        self.on = bool(on)
        self.bounds = bounds
        self.dirty = True

    def toggle(self):
        self.on = not self.on
        self.dirty = True
        return self.on

    def mark_clean(self):
        self.dirty = False


def make_tiles(cols=None, rows=None, screen_w=None, screen_h=None, top_y=None, pad=None, gap=None):
    if cols is None:
        cols = config.GRID_COLS
    if rows is None:
        rows = config.GRID_ROWS
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    if top_y is None:
        top_y = config.STATUS_BAR_H
    if pad is None:
        pad = config.TILE_PAD
    if gap is None:
        gap = config.TILE_GAP
    bounds = grid_bounds(cols, rows, screen_w, screen_h, top_y, pad, gap)
    tiles = []
    index = 0
    while index < len(bounds):
        tiles.append(Tile(index, bounds=bounds[index]))
        index += 1
    return tiles


def tile_at(tiles, x, y):
    if not tiles:
        return None
    for tile in tiles:
        if hit_rect(x, y, tile.bounds):
            return tile
    return None


def tap_tile(tiles, x, y):
    """Toggle the hit tile. Returns that tile, or None."""
    tile = tile_at(tiles, x, y)
    if tile is None:
        return None
    tile.toggle()
    return tile


def set_button_bounds(screen_w=None, status_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if status_h is None:
        status_h = config.STATUS_BAR_H
    width = 44
    height = status_h - 8
    if height < 16:
        height = status_h
    x = screen_w - 4 - width
    y = (status_h - height) // 2
    return (x, y, width, height)


def hit_set(x, y, screen_w=None, status_h=None):
    return hit_rect(x, y, set_button_bounds(screen_w, status_h))


def settings_update_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_h
    return (20, 168, screen_w - 40, 88)


def settings_back_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_w
    return (20, screen_h - 48, 140, 36)


def hit_settings_update(x, y, screen_w=None, screen_h=None):
    return hit_rect(x, y, settings_update_bounds(screen_w, screen_h))


def hit_settings_back(x, y, screen_w=None, screen_h=None):
    return hit_rect(x, y, settings_back_bounds(screen_w, screen_h))


def clock_is_synced(stamp=None):
    if stamp is None:
        try:
            import time
            stamp = time.localtime()
        except Exception:
            return False
    try:
        return int(stamp[0]) >= 2024
    except (TypeError, ValueError, IndexError):
        return False


def local_stamp(tz_offset_min=None, now=None):
    """UTC clock plus TZ_OFFSET_MIN. None when the host clock cannot be read."""
    if tz_offset_min is None:
        tz_offset_min = config.TZ_OFFSET_MIN
    try:
        import time
        if now is None:
            now = time.time()
        shifted = now + (_int(tz_offset_min, 0) * 60)
        return time.localtime(shifted)
    except Exception:
        return None


def format_clock(stamp=None, synced=None, tz_offset_min=None):
    """`DD Mon HH:MM`, or `--:--` when the clock is not synced."""
    if stamp is None and synced is not False:
        stamp = local_stamp(tz_offset_min)
    if synced is None:
        synced = clock_is_synced(stamp)
    if not synced or stamp is None:
        return "--:--"
    try:
        month = int(stamp[1])
        day = int(stamp[2])
        hour = int(stamp[3])
        minute = int(stamp[4])
    except (TypeError, ValueError, IndexError):
        return "--:--"
    if month < 1 or month > 12:
        return "--:--"
    return "%02d %s %02d:%02d" % (day, MONTHS[month - 1], hour, minute)


def rssi_bars(rssi):
    if rssi is None:
        return 0
    try:
        value = int(rssi)
    except (TypeError, ValueError):
        return 0
    if value >= -55:
        return 4
    if value >= -67:
        return 3
    if value >= -75:
        return 2
    if value >= -85:
        return 1
    return 0


def format_wifi(connected, rssi=None):
    if not connected:
        return "No WiFi"
    bars = rssi_bars(rssi)
    if bars <= 0:
        return "WiFi"
    return "WiFi " + ("#" * bars)


def format_gateway(ok):
    if ok:
        return "GW"
    return "GW off"


def format_battery(soc):
    if soc is None:
        return "--%"
    try:
        pct = int(float(soc) + 0.5)
    except (TypeError, ValueError):
        return "--%"
    if pct < 0:
        pct = 0
    if pct > 100:
        pct = 100
    return "%d%%" % pct


def format_voltage(volts):
    if volts is None:
        return "-- V"
    try:
        value = float(volts)
    except (TypeError, ValueError):
        return "-- V"
    whole = int(value)
    frac = int((value - whole) * 100 + 0.5)
    if frac >= 100:
        whole += 1
        frac = 0
    return "%d.%02d V" % (whole, frac)


def status_snapshot(
        stamp=None, synced=None, wifi=False, rssi=None, gateway_ok=False,
        soc=None, tz_offset_min=None):
    return {
        "clock": format_clock(stamp, synced, tz_offset_min),
        "wifi": format_wifi(wifi, rssi),
        "gateway": format_gateway(gateway_ok),
        "battery": format_battery(soc),
        "set": SET_LABEL,
        "bars": rssi_bars(rssi) if wifi else 0,
        "soc": soc,
    }


def settings_lines(version, ssid, wifi_ok, gateway, volts, soc):
    wifi_text = "Wi-Fi down"
    if wifi_ok:
        wifi_text = "Wi-Fi up"
    name = "" if ssid is None else str(ssid)
    if name:
        wifi_text = wifi_text + " " + name
    host = "" if gateway is None else str(gateway)
    batt = format_battery(soc) + "  " + format_voltage(volts)
    return (
        SETTINGS_TITLE,
        "version " + str(version),
        wifi_text,
        host,
        "battery " + batt,
    )


def dirty_tiles(tiles):
    found = []
    if not tiles:
        return found
    for tile in tiles:
        if tile.dirty:
            found.append(tile)
    return found


def _rgb(color):
    return (color >> 8) & 0xFF, color & 0xFF


def _fill_border(buf, width, band_h, band_top, widget_h, color, thickness):
    hi, lo = _rgb(color)
    row = 0
    while row < band_h:
        y = band_top + row
        col = 0
        while col < width:
            edge = (
                y < thickness
                or y >= widget_h - thickness
                or col < thickness
                or col >= width - thickness
            )
            if edge:
                put_pixel(buf, width, band_h, col, row, hi, lo)
            col += 1
        row += 1


def _text_width(text, scale):
    return len(str(text)) * 6 * scale


def _center_x(width, text, scale, inset=4):
    text_w = _text_width(text, scale)
    x = (width - text_w) // 2
    if x < inset:
        x = inset
    return x


def _blit_band(panel, spi, dc, cs, x, y, buf, width, height):
    panel.blit(spi, dc, cs, x, y, buf, width, height)


def _panel_mod(panel):
    if panel is not None:
        return panel
    try:
        import panel as panel_mod
        return panel_mod
    except ImportError:
        from firmware import panel as panel_mod
        return panel_mod


def draw_status_bar(spi, dc, cs, snapshot, panel=None):
    """Paint the top band. Uses TILE_BAND_H rows at a time."""
    panel = _panel_mod(panel)
    width = config.SCREEN_W
    height = config.STATUS_BAR_H
    band_h = config.TILE_BAND_H
    set_box = set_button_bounds(width, height)
    y = 0
    while y < height:
        rows = band_h
        if y + rows > height:
            rows = height - y
        buf = bytearray(width * rows * 2)
        fill_buf(buf, width, rows, STATUS_BG)
        clock = snapshot.get("clock") or "--:--"
        paint_text(buf, width, rows, clock, 4, 10 - y, WHITE, scale=2)
        wifi = snapshot.get("wifi") or "No WiFi"
        gateway = snapshot.get("gateway") or "GW off"
        battery = snapshot.get("battery") or "--%"
        right = set_box[0] - 6
        batt_x = right - _text_width(battery, 1) - 14
        gw_x = batt_x - _text_width(gateway, 1) - 8
        wifi_x = gw_x - _text_width(wifi, 1) - 8
        paint_text(buf, width, rows, wifi, wifi_x, 14 - y, WHITE, scale=1)
        paint_text(buf, width, rows, gateway, gw_x, 14 - y, WHITE, scale=1)
        _paint_battery_icon(buf, width, rows, y, batt_x - 12, snapshot.get("soc"))
        paint_text(buf, width, rows, battery, batt_x, 14 - y, WHITE, scale=1)
        _paint_set_button(buf, width, rows, y, set_box)
        _blit_band(panel, spi, dc, cs, 0, y, buf, width, rows)
        y += rows


def _paint_battery_icon(buf, width, band_h, band_top, x, soc):
    hi, lo = _rgb(WHITE)
    top = 12
    body_w = 10
    body_h = 12
    row = 0
    while row < band_h:
        y = band_top + row
        col = 0
        while col < body_w:
            px = x + col
            edge = (
                y == top or y == top + body_h - 1
                or col == 0 or col == body_w - 1
            )
            if top <= y < top + body_h and edge:
                put_pixel(buf, width, band_h, px, row, hi, lo)
            col += 1
        if top + 3 <= y < top + body_h - 3:
            put_pixel(buf, width, band_h, x + body_w, row, hi, lo)
            put_pixel(buf, width, band_h, x + body_w + 1, row, hi, lo)
        row += 1
    if soc is None:
        return
    try:
        pct = int(float(soc) + 0.5)
    except (TypeError, ValueError):
        return
    if pct < 0:
        pct = 0
    if pct > 100:
        pct = 100
    fill_w = (body_w - 2) * pct // 100
    fill_h = body_h - 4
    row = 0
    while row < band_h:
        y = band_top + row
        if top + 2 <= y < top + 2 + fill_h:
            col = 0
            while col < fill_w:
                put_pixel(buf, width, band_h, x + 1 + col, row, hi, lo)
                col += 1
        row += 1


def _paint_set_button(buf, width, band_h, band_top, box):
    bx, by, bw, bh = box
    hi, lo = _rgb(SET_BORDER)
    row = 0
    while row < band_h:
        y = band_top + row
        if by <= y < by + bh:
            col = 0
            while col < bw:
                edge = (
                    y == by or y == by + bh - 1
                    or col == 0 or col == bw - 1
                    or y == by + 1 or y == by + bh - 2
                    or col == 1 or col == bw - 2
                )
                if edge:
                    put_pixel(buf, width, band_h, bx + col, row, hi, lo)
                col += 1
        row += 1
    label_x = bx + max(2, (bw - _text_width(SET_LABEL, 1)) // 2)
    label_y = by + max(2, (bh - 7) // 2)
    paint_text(buf, width, band_h, SET_LABEL, label_x, label_y - band_top, WHITE, scale=1)


def draw_tile(spi, dc, cs, tile, panel=None):
    """Paint one tile in TILE_BAND_H strips. Marks the tile clean."""
    panel = _panel_mod(panel)
    if tile is None or tile.bounds is None:
        return
    x, y, width, height = tile.bounds
    if width <= 0 or height <= 0:
        tile.mark_clean()
        return
    if tile.on:
        fill = ON_FILL
        border = ON_BORDER
        state = "ON"
        text = WHITE
    else:
        fill = OFF_FILL
        border = OFF_BORDER
        state = "OFF"
        text = MUTED_TEXT
    band_h = config.TILE_BAND_H
    row = 0
    label = tile.label
    label_scale = 2
    if _text_width(label, 2) > width - 8:
        label_scale = 1
    label_x = _center_x(width, label, label_scale)
    label_y = (height // 2) - 10
    state_x = _center_x(width, state, 2)
    state_y = (height // 2) + 8
    while row < height:
        rows = band_h
        if row + rows > height:
            rows = height - row
        buf = bytearray(width * rows * 2)
        fill_buf(buf, width, rows, fill)
        _fill_border(buf, width, rows, row, height, border, 2)
        paint_text(buf, width, rows, label, label_x, label_y - row, text, scale=label_scale)
        paint_text(buf, width, rows, state, state_x, state_y - row, text, scale=2)
        _blit_band(panel, spi, dc, cs, x, y + row, buf, width, rows)
        row += rows
    tile.mark_clean()


def draw_tiles(spi, dc, cs, tiles, panel=None, only_dirty=True):
    """Redraw dirty tiles, or every tile when only_dirty is false."""
    drawn = []
    if not tiles:
        return drawn
    for tile in tiles:
        if only_dirty and not tile.dirty:
            continue
        draw_tile(spi, dc, cs, tile, panel=panel)
        drawn.append(tile.index)
    return drawn


def clear_body(spi, dc, cs, panel=None):
    """Black the area under the status bar, in 40-row strips."""
    panel = _panel_mod(panel)
    top = config.STATUS_BAR_H
    if hasattr(panel, "fill_rect"):
        panel.fill_rect(
            spi, dc, cs, 0, top, config.SCREEN_W, config.SCREEN_H - top, BLACK)
        return
    y = top
    buf = bytearray(config.SCREEN_W * 40 * 2)
    fill_buf(buf, config.SCREEN_W, 40, BLACK)
    while y < config.SCREEN_H:
        rows = 40
        if y + rows > config.SCREEN_H:
            rows = config.SCREEN_H - y
        panel.blit(spi, dc, cs, 0, y, buf[: config.SCREEN_W * rows * 2], config.SCREEN_W, rows)
        y += rows


def _draw_button(spi, dc, cs, panel, box, label, fill, border):
    x, y, width, height = box
    band_h = config.TILE_BAND_H
    scale = 2
    if _text_width(label, 2) > width - 12:
        scale = 1
    text_x = _center_x(width, label, scale)
    text_y = (height - 7 * scale) // 2
    row = 0
    while row < height:
        rows = band_h
        if row + rows > height:
            rows = height - row
        buf = bytearray(width * rows * 2)
        fill_buf(buf, width, rows, fill)
        _fill_border(buf, width, rows, row, height, border, 3)
        paint_text(buf, width, rows, label, text_x, text_y - row, WHITE, scale=scale)
        panel.blit(spi, dc, cs, x, y + row, buf, width, rows)
        row += rows


def draw_settings(spi, dc, cs, lines, panel=None):
    """Settings page: facts, Check for update, and Back. Band buffers only."""
    panel = _panel_mod(panel)
    clear_body(spi, dc, cs, panel=panel)
    width = config.SCREEN_W
    band_h = config.TILE_BAND_H
    text_lines = []
    if lines:
        for line in lines:
            text_lines.append("" if line is None else str(line))
    y = config.STATUS_BAR_H + 8
    index = 0
    while index < len(text_lines):
        line = text_lines[index]
        scale = 2 if index == 0 else 1
        line_h = 16 if scale == 2 else 10
        row = 0
        while row < line_h:
            rows = band_h
            if row + rows > line_h:
                rows = line_h - row
            buf = bytearray(width * rows * 2)
            fill_buf(buf, width, rows, BLACK)
            paint_text(buf, width, rows, line, 12, -row, WHITE, scale=scale)
            panel.blit(spi, dc, cs, 0, y + row, buf, width, rows)
            row += rows
        y += line_h + 4
        index += 1
    _draw_button(
        spi, dc, cs, panel, settings_update_bounds(), UPDATE_LABEL, OFF_FILL, WHITE)
    _draw_button(
        spi, dc, cs, panel, settings_back_bounds(), BACK_LABEL, OFF_FILL, WHITE)


def draw_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
    """Status bar plus tiles. A tap redraw uses only_dirty through draw_tiles."""
    panel = _panel_mod(panel)
    if full:
        if hasattr(panel, "fill_screen"):
            panel.fill_screen(spi, dc, cs)
        draw_status_bar(spi, dc, cs, snapshot, panel=panel)
        for tile in tiles:
            tile.dirty = True
        return draw_tiles(spi, dc, cs, tiles, panel=panel, only_dirty=True)
    draw_status_bar(spi, dc, cs, snapshot, panel=panel)
    return draw_tiles(spi, dc, cs, tiles, panel=panel, only_dirty=True)


def mark_all_dirty(tiles):
    if not tiles:
        return
    for tile in tiles:
        tile.dirty = True
