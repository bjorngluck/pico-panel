"""Panel UI shell. Status bar, tile grid, Lights, and Settings. No full framebuffer."""

try:
    import config
    from text import fill_buf, paint_text
except ImportError:
    from firmware import config
    from firmware.text import fill_buf, paint_text


WHITE = 0xFFFF
BLACK = 0x0000
OFF_FILL = 0x18C3
OFF_BORDER = 0x4A69
ON_FILL = 0x0320
ON_BORDER = 0x07E0
STATUS_BG = 0x0000
MUTED_TEXT = 0xC618
LOW_BATT = 0xF800

MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

VIEW_GRID = "grid"
VIEW_SETTINGS = "settings"
VIEW_LIGHTS = "lights"
VIEW_ADJUST = "adjust"
VIEW_ALARM = "alarm"
VIEW_ALARM_ZONES = "alarm_zones"
VIEW_ALARM_PANIC = "alarm_panic"
VIEW_ALARM_SEND = "alarm_send"
ADJUST_LABEL = "Adjust"
RESET_LABEL = "Reset defaults"
CONFIRM_LABEL = "Confirm reset"

BACK_LABEL = "Back"
UPDATE_LABEL = "Check for update"
SETTINGS_TITLE = "Settings"
SETTINGS_ACTION = "settings"
LIGHTS_TITLE = "Lights"
LIGHTS_ACTION = "lights"
ALARM_TITLE = "Alarm"
ALARM_ACTION = "alarm"
DISARM_LABEL = "Disarm"
DISARM_ACTION = "disarm"
ARM_LABEL = "Arm"
ARM_ACTION = "arm"
STAY_LABEL = "Stay"
STAY_ACTION = "stay"
ZONES_LABEL = "Open zones"
ZONES_ACTION = "zones"
PANIC_LABEL = "Panic"
PANIC_ACTION = "panic"
TAP_AGAIN = "Tap again"
CONFIRM_PANIC = "Confirm panic"
SEND_PANIC = "Send panic?"
CANCEL_LABEL = "Cancel"
CANCEL_ACTION = "cancel"
BYPASS_LABEL = "Bypass"
UNBYPASS_LABEL = "Unbypass"
ZONE_ACTION = "zone"
ALARM_GREEN = 0x0320
ALARM_GREEN_BORDER = 0x07E0
ALARM_RED = 0xC000
ALARM_RED_BORDER = 0xF800
ALARM_AMBER = 0xC480
ALARM_AMBER_BORDER = 0xFEA0
ALARM_ZONE_ROWS = 5
BACK_ACTION = "back"
NEXT_LABEL = "Next"
NEXT_ACTION = "next"
PREV_LABEL = "Prev"
PREV_ACTION = "prev"
BLANK_ACTION = "blank"
LIGHT_ACTION = "light"
LIGHTS_SIMPLE_MAX = 7
LIGHTS_PAGE_SIZE = 6
LIGHTS_COLS = 4
LIGHTS_ROWS = 2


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

    def __init__(self, index, label=None, on=False, bounds=None, action=None,
                 available=True, light_id=None, fill=None, border=None):
        self.index = _int(index, 0)
        if label is None:
            self.label = "Tile %d" % (self.index + 1)
        else:
            self.label = str(label)
        self.on = bool(on)
        self.bounds = bounds
        self.dirty = True
        self.action = action
        self.available = bool(available)
        self.light_id = light_id
        self.highlight = False
        self.fill = fill
        self.border = border

    def toggle(self):
        if is_nav_tile(self) or is_blank_tile(self):
            return self.on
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
    last = len(bounds) - 1
    while index < len(bounds):
        if index == 0:
            tiles.append(Tile(
                index, label=LIGHTS_TITLE, bounds=bounds[index],
                action=LIGHTS_ACTION))
        elif index == 3:
            tiles.append(Tile(
                index, label=ALARM_TITLE, bounds=bounds[index],
                action=ALARM_ACTION))
        elif index == last:
            tiles.append(Tile(
                index, label=SETTINGS_TITLE, bounds=bounds[index],
                action=SETTINGS_ACTION))
        else:
            tiles.append(Tile(index, bounds=bounds[index]))
        index += 1
    return tiles


def is_settings_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == SETTINGS_ACTION


def is_lights_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == LIGHTS_ACTION


def is_alarm_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == ALARM_ACTION


def is_alarm_action(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) in (
        DISARM_ACTION, ARM_ACTION, STAY_ACTION, ZONES_ACTION, PANIC_ACTION)


def is_back_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == BACK_ACTION


def is_page_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) in (NEXT_ACTION, PREV_ACTION)


def is_blank_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == BLANK_ACTION


def is_light_tile(tile):
    if tile is None:
        return False
    return getattr(tile, "action", None) == LIGHT_ACTION


def is_nav_tile(tile):
    return (
        is_settings_tile(tile) or is_lights_tile(tile) or is_alarm_tile(tile)
        or is_alarm_action(tile) or is_back_tile(tile) or is_page_tile(tile)
    )


def lights_page_count(count):
    count = _int(count, 0)
    if count <= LIGHTS_SIMPLE_MAX:
        return 1
    pages = count // LIGHTS_PAGE_SIZE
    if count % LIGHTS_PAGE_SIZE:
        pages += 1
    return pages


def next_lights_page(page, count, action):
    """Advance the Lights page. Two pages use Next then Prev. Three or more cycle."""
    pages = lights_page_count(count)
    page = _int(page, 0)
    if pages <= 1:
        return 0
    if action == PREV_ACTION:
        page -= 1
        if page < 0:
            page = pages - 1
        return page
    return (page + 1) % pages


def _light_item(item):
    if not isinstance(item, dict):
        return None
    light_id = str(item.get("id") or "").strip()
    label = str(item.get("label") or light_id).strip()
    if not light_id:
        return None
    available = item.get("available", True)
    if available is None:
        available = True
    return {
        "id": light_id,
        "label": label or light_id,
        "on": bool(item.get("on")),
        "available": bool(available),
    }


def make_light_tiles(lights, page=0, cols=None, rows=None, screen_w=None,
                     screen_h=None, top_y=None, pad=None, gap=None):
    """Lights 4x2 grid. Up to 7 lights inline, or 6 per page with Next or Prev."""
    if cols is None:
        cols = LIGHTS_COLS
    if rows is None:
        rows = LIGHTS_ROWS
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
    items = []
    for raw in lights or []:
        parsed = _light_item(raw)
        if parsed is not None:
            items.append(parsed)
    tiles = []
    last = len(bounds) - 1
    if last < 1:
        return tiles
    count = len(items)
    if count <= LIGHTS_SIMPLE_MAX:
        slot = 0
        while slot < last:
            if slot < count:
                item = items[slot]
                tiles.append(Tile(
                    slot, label=item["label"], on=item["on"],
                    bounds=bounds[slot], action=LIGHT_ACTION,
                    available=item["available"], light_id=item["id"]))
            else:
                tiles.append(Tile(
                    slot, label="", bounds=bounds[slot], action=BLANK_ACTION))
            slot += 1
        tiles.append(Tile(
            last, label=BACK_LABEL, bounds=bounds[last], action=BACK_ACTION))
        return tiles
    pages = lights_page_count(count)
    page = _int(page, 0)
    if page < 0:
        page = 0
    if page >= pages:
        page = pages - 1
    start = page * LIGHTS_PAGE_SIZE
    chunk = items[start:start + LIGHTS_PAGE_SIZE]
    slot = 0
    while slot < LIGHTS_PAGE_SIZE and slot < last - 1:
        if slot < len(chunk):
            item = chunk[slot]
            tiles.append(Tile(
                slot, label=item["label"], on=item["on"],
                bounds=bounds[slot], action=LIGHT_ACTION,
                available=item["available"], light_id=item["id"]))
        else:
            tiles.append(Tile(
                slot, label="", bounds=bounds[slot], action=BLANK_ACTION))
        slot += 1
    nav_index = last - 1
    if pages >= 3:
        nav_label = NEXT_LABEL
        nav_action = NEXT_ACTION
    elif page >= pages - 1:
        nav_label = PREV_LABEL
        nav_action = PREV_ACTION
    else:
        nav_label = NEXT_LABEL
        nav_action = NEXT_ACTION
    tiles.append(Tile(
        nav_index, label=nav_label, bounds=bounds[nav_index], action=nav_action))
    tiles.append(Tile(
        last, label=BACK_LABEL, bounds=bounds[last], action=BACK_ACTION))
    return tiles


def make_alarm_tiles(confirm_action=None, cols=None, rows=None, screen_w=None,
                     screen_h=None, top_y=None, pad=None, gap=None):
    """Alarm 3x2 grid. Row 1 Disarm/Arm/Stay. Row 2 Open zones/Panic/Back."""
    if cols is None:
        cols = 3
    if rows is None:
        rows = 2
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
    labels = (
        (DISARM_LABEL, DISARM_ACTION, ALARM_GREEN, ALARM_GREEN_BORDER),
        (ARM_LABEL, ARM_ACTION, ALARM_RED, ALARM_RED_BORDER),
        (STAY_LABEL, STAY_ACTION, ALARM_AMBER, ALARM_AMBER_BORDER),
        (ZONES_LABEL, ZONES_ACTION, OFF_FILL, WHITE),
        (PANIC_LABEL, PANIC_ACTION, ALARM_RED, ALARM_RED_BORDER),
        (BACK_LABEL, BACK_ACTION, OFF_FILL, WHITE),
    )
    tiles = []
    index = 0
    while index < len(bounds) and index < len(labels):
        label, action, fill, border = labels[index]
        if confirm_action and action == confirm_action:
            label = TAP_AGAIN
        tiles.append(Tile(
            index, label=label, bounds=bounds[index], action=action,
            fill=fill, border=border))
        index += 1
    return tiles


def alarm_zone_row_bounds(index, screen_w=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    y = config.STATUS_BAR_H + 8 + index * 44
    return (8, y, screen_w - 16, 40)


def alarm_zone_button_bounds(index, screen_w=None):
    row = alarm_zone_row_bounds(index, screen_w)
    return (row[0] + row[2] - 132, row[1] + 2, 124, 36)


def alarm_zone_nav_bounds(which, screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    y = screen_h - 52
    if which == "prev":
        return (8, y, 90, 44)
    if which == "next":
        return (106, y, 90, 44)
    return (screen_w - 110, y, 102, 44)


def hit_alarm_zones(x, y, page_len, screen_w=None, screen_h=None):
    index = 0
    while index < page_len:
        if hit_rect(x, y, alarm_zone_button_bounds(index, screen_w)):
            return ("bypass", index)
        index += 1
    for which in ("prev", "next", "back"):
        if hit_rect(x, y, alarm_zone_nav_bounds(which, screen_w, screen_h)):
            return (which, None)
    return (None, None)


def panic_confirm_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_h
    return (24, 88, screen_w - 48, 96)


def panic_cancel_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    return (24, screen_h - 72, screen_w - 48, 52)


def panic_send_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_h
    return (24, 40, 200, 72)


def panic_send_cancel_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    return (screen_w - 224, screen_h - 88, 200, 64)


def tile_at(tiles, x, y):
    if not tiles:
        return None
    for tile in tiles:
        if hit_rect(x, y, tile.bounds):
            return tile
    return None


def tap_tile(tiles, x, y):
    """Toggle the hit tile. Nav and blank tiles are returned without a toggle."""
    tile = tile_at(tiles, x, y)
    if tile is None:
        return None
    if is_nav_tile(tile) or is_blank_tile(tile):
        return tile
    tile.toggle()
    return tile


def settings_update_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_h
    return (20, 156, screen_w - 40, 84)


def settings_back_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    del screen_w
    return (20, screen_h - 60, 180, 48)


def settings_adjust_bounds(screen_w=None, screen_h=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    if screen_h is None:
        screen_h = config.SCREEN_H
    return (screen_w - 200, screen_h - 60, 180, 48)


def hit_settings_adjust(x, y, screen_w=None, screen_h=None):
    return hit_rect(x, y, settings_adjust_bounds(screen_w, screen_h))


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
    del rssi
    if not connected:
        return "NoWiFi"
    return "WiFi"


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
        soc=None, tz_offset_min=None, low_batt=False):
    return {
        "clock": format_clock(stamp, synced, tz_offset_min),
        "wifi": format_wifi(wifi, rssi),
        "gateway": format_gateway(gateway_ok),
        "battery": format_battery(soc),
        "bars": rssi_bars(rssi) if wifi else 0,
        "soc": soc,
        "low_batt": bool(low_batt),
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
    if thickness < 0:
        thickness = 0
    if thickness > width:
        thickness = width
    full_row = bytes((hi, lo)) * width
    edge_px = bytes((hi, lo)) * thickness
    row_bytes = width * 2
    edge_bytes = thickness * 2
    row = 0
    while row < band_h:
        y = band_top + row
        row_off = row * row_bytes
        if y < thickness or y >= widget_h - thickness:
            buf[row_off:row_off + row_bytes] = full_row
        elif edge_bytes:
            buf[row_off:row_off + edge_bytes] = edge_px
            buf[row_off + (width - thickness) * 2:row_off + row_bytes] = edge_px
        row += 1


def _band_buf(buf, width, rows, band_h):
    if rows == band_h:
        return buf
    return memoryview(buf)[:width * rows * 2]


def _text_hits_band(row, rows, text_y, text_h):
    if text_h <= 0:
        return False
    return not (row + rows <= text_y or row >= text_y + text_h)


def _paint_side_borders(buf, width, rows, color, thickness):
    hi, lo = _rgb(color)
    if thickness < 1:
        return
    if thickness > width:
        thickness = width
    edge_px = bytes((hi, lo)) * thickness
    row_bytes = width * 2
    edge_bytes = thickness * 2
    row = 0
    while row < rows:
        off = row * row_bytes
        buf[off:off + edge_bytes] = edge_px
        buf[off + (width - thickness) * 2:off + row_bytes] = edge_px
        row += 1


def _paint_cap_rows(buf, width, rows, band_top, widget_h, color, thickness):
    hi, lo = _rgb(color)
    full_row = bytes((hi, lo)) * width
    row_bytes = width * 2
    row = 0
    while row < rows:
        y = band_top + row
        if y < thickness or y >= widget_h - thickness:
            off = row * row_bytes
            buf[off:off + row_bytes] = full_row
        row += 1


def _text_width(text, scale):
    return len(str(text)) * 6 * scale


def wrap_label(text, max_px, char_w):
    """Wrap a tile label onto at most two lines.

    One line is kept when it fits. Otherwise the split is the space nearest
    the middle. A single word that still does not fit is truncated with an
    ellipsis.
    """
    label = "" if text is None else str(text)
    try:
        max_px = int(max_px)
        char_w = int(char_w)
    except (TypeError, ValueError):
        return [label]
    if char_w <= 0:
        return [label]
    max_chars = max_px // char_w
    if max_chars < 1:
        max_chars = 1
    if len(label) * char_w <= max_px:
        return [label]
    words = label.split()
    if len(words) <= 1:
        return [_ellipsis(label, max_chars)]
    mid = len(label) / 2.0
    best = None
    best_dist = None
    index = 0
    while index < len(label):
        if label[index] == " ":
            dist = index - mid
            if dist < 0:
                dist = -dist
            if best is None or dist < best_dist:
                best = index
                best_dist = dist
        index += 1
    if best is None:
        return [_ellipsis(label, max_chars)]
    left = label[:best].rstrip()
    right = label[best + 1:].lstrip()
    if not left or not right:
        return [_ellipsis(label, max_chars)]
    return [left, right]


def _ellipsis(text, max_chars):
    label = "" if text is None else str(text)
    if max_chars <= 0:
        return ""
    if len(label) <= max_chars:
        return label
    if max_chars <= 3:
        return label[:max_chars]
    return label[:max_chars - 3] + "..."


def fit_tile_label(text, max_px):
    """Keep scale 2 when wrapping is enough. Shrink or ellipsis a long word."""
    scale = 2
    char_w = 6 * scale
    lines = wrap_label(text, max_px, char_w)
    if _label_lines_fit(lines, max_px, char_w):
        return lines, scale
    scale = 1
    char_w = 6 * scale
    lines = wrap_label(text, max_px, char_w)
    fitted = []
    max_chars = max_px // char_w
    if max_chars < 1:
        max_chars = 1
    for line in lines:
        if len(line) * char_w > max_px:
            fitted.append(_ellipsis(line, max_chars))
        else:
            fitted.append(line)
    return fitted, scale


def _label_lines_fit(lines, max_px, char_w):
    for line in lines:
        if len(line) * char_w > max_px:
            return False
    return True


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


def _wifi_connected(label):
    text = "" if label is None else str(label)
    if not text or text.startswith("No"):
        return False
    return text.startswith("WiFi")


def status_bar_layout(snapshot, screen_w=None, status_h=None):
    """Clock, WiFi, and battery positions. Compact scale 1, no button."""
    if snapshot is None:
        snapshot = {}
    if screen_w is None:
        screen_w = config.SCREEN_W
    if status_h is None:
        status_h = config.STATUS_BAR_H
    scale = 1
    text_h = 7 * scale
    text_y = (status_h - text_h) // 2
    clock = snapshot.get("clock") or "--:--"
    battery = snapshot.get("battery") or "--%"
    connected = _wifi_connected(snapshot.get("wifi"))
    if connected:
        wifi = "WiFi"
        wifi_color = ON_BORDER
    else:
        wifi = "NoWiFi"
        wifi_color = MUTED_TEXT
    gap = 8
    batt_x = screen_w - 6 - _text_width(battery, scale)
    wifi_x = batt_x - gap - _text_width(wifi, scale)
    batt_color = LOW_BATT if snapshot.get("low_batt") else WHITE
    return {
        "clock": (clock, 6, text_y, WHITE, scale),
        "wifi": (wifi, wifi_x, text_y, wifi_color, scale),
        "battery": (battery, batt_x, text_y, batt_color, scale),
        "text_y": text_y,
        "scale": scale,
    }


def draw_status_bar(spi, dc, cs, snapshot, panel=None, title=None):
    """Paint the top band. Uses TILE_BAND_H rows at a time."""
    panel = _panel_mod(panel)
    width = config.SCREEN_W
    height = config.STATUS_BAR_H
    band_h = config.TILE_BAND_H
    layout = status_bar_layout(snapshot, width, height)
    if title:
        clock_text = str(title)
        layout["clock"] = (
            clock_text, 6, layout["text_y"], WHITE, layout["scale"])
    buf = bytearray(width * band_h * 2)
    y = 0
    while y < height:
        rows = band_h
        if y + rows > height:
            rows = height - y
        chunk = _band_buf(buf, width, rows, band_h)
        fill_buf(chunk, width, rows, STATUS_BG)
        clock, clock_x, text_y, clock_color, scale = layout["clock"]
        wifi, wifi_x, _wifi_y, wifi_color, _wifi_scale = layout["wifi"]
        battery, batt_x, _batt_y, batt_color, _batt_scale = layout["battery"]
        paint_text(chunk, width, rows, clock, clock_x, text_y - y, clock_color, scale=scale)
        paint_text(chunk, width, rows, wifi, wifi_x, text_y - y, wifi_color, scale=scale)
        paint_text(chunk, width, rows, battery, batt_x, text_y - y, batt_color, scale=scale)
        _blit_band(panel, spi, dc, cs, 0, y, chunk, width, rows)
        y += rows


def draw_tile(spi, dc, cs, tile, panel=None):
    """Paint one tile in TILE_BAND_H strips. Marks the tile clean."""
    panel = _panel_mod(panel)
    if tile is None or tile.bounds is None:
        return
    x, y, width, height = tile.bounds
    if width <= 0 or height <= 0:
        tile.mark_clean()
        return
    nav = is_nav_tile(tile)
    blank = is_blank_tile(tile)
    highlight = bool(getattr(tile, "highlight", False))
    if blank:
        fill = OFF_FILL
        border = OFF_BORDER
        state = None
        text = MUTED_TEXT
    elif nav:
        custom_fill = getattr(tile, "fill", None)
        custom_border = getattr(tile, "border", None)
        if highlight:
            fill = ON_FILL
            border = ON_BORDER
        elif custom_fill is not None:
            fill = custom_fill
            border = custom_border if custom_border is not None else WHITE
        else:
            fill = OFF_FILL
            border = WHITE
        state = None
        text = WHITE
    elif not getattr(tile, "available", True):
        fill = OFF_FILL
        border = OFF_BORDER
        state = "N/A"
        text = MUTED_TEXT
    elif tile.on:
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
    label_lines, label_scale = fit_tile_label(tile.label, width - 8)
    line_h = 7 * label_scale
    line_gap = 2
    label_h = len(label_lines) * line_h
    if len(label_lines) > 1:
        label_h += (len(label_lines) - 1) * line_gap
    if nav or blank:
        label_y = (height - label_h) // 2
    else:
        label_y = (height // 2) - label_h - 2
        if label_y < 6:
            label_y = 6
    state_x = _center_x(width, state or "", 2)
    state_y = (height // 2) + 8
    thickness = 2
    side_band = bytearray(width * band_h * 2)
    work_buf = bytearray(width * band_h * 2)
    fill_buf(side_band, width, band_h, fill)
    _paint_side_borders(side_band, width, band_h, border, thickness)
    state_h = 14 if state is not None else 0
    while row < height:
        rows = band_h
        if row + rows > height:
            rows = height - row
        hits_cap = row < thickness or row + rows > height - thickness
        hits_text = _text_hits_band(row, rows, label_y, label_h)
        if state is not None and _text_hits_band(row, rows, state_y, state_h):
            hits_text = True
        if not hits_cap and not hits_text:
            chunk = _band_buf(side_band, width, rows, band_h)
            _blit_band(panel, spi, dc, cs, x, y + row, chunk, width, rows)
        else:
            work_buf[:] = side_band
            chunk = _band_buf(work_buf, width, rows, band_h)
            if hits_cap:
                _paint_cap_rows(chunk, width, rows, row, height, border, thickness)
            line_index = 0
            while line_index < len(label_lines):
                line = label_lines[line_index]
                line_x = _center_x(width, line, label_scale)
                line_y = label_y + line_index * (line_h + line_gap)
                paint_text(
                    chunk, width, rows, line, line_x, line_y - row, text,
                    scale=label_scale)
                line_index += 1
            if state is not None:
                paint_text(chunk, width, rows, state, state_x, state_y - row, text, scale=2)
            _blit_band(panel, spi, dc, cs, x, y + row, chunk, width, rows)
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
    thickness = 3
    side_band = bytearray(width * band_h * 2)
    work_buf = bytearray(width * band_h * 2)
    fill_buf(side_band, width, band_h, fill)
    _paint_side_borders(side_band, width, band_h, border, thickness)
    text_h = 7 * scale
    row = 0
    while row < height:
        rows = band_h
        if row + rows > height:
            rows = height - row
        hits_cap = row < thickness or row + rows > height - thickness
        hits_text = _text_hits_band(row, rows, text_y, text_h)
        if not hits_cap and not hits_text:
            chunk = _band_buf(side_band, width, rows, band_h)
            panel.blit(spi, dc, cs, x, y + row, chunk, width, rows)
        else:
            work_buf[:] = side_band
            chunk = _band_buf(work_buf, width, rows, band_h)
            if hits_cap:
                _paint_cap_rows(chunk, width, rows, row, height, border, thickness)
            paint_text(chunk, width, rows, label, text_x, text_y - row, WHITE, scale=scale)
            panel.blit(spi, dc, cs, x, y + row, chunk, width, rows)
        row += rows


def highlight_settings_button(spi, dc, cs, which, label=None, panel=None):
    """Redraw one Settings button in active green. Optional label replaces the default."""
    panel = _panel_mod(panel)
    if which == "update":
        box = settings_update_bounds()
        if label is None:
            label = UPDATE_LABEL
    elif which == "back":
        box = settings_back_bounds()
        if label is None:
            label = BACK_LABEL
    elif which == "adjust":
        box = settings_adjust_bounds()
        if label is None:
            label = ADJUST_LABEL
    else:
        return
    _draw_button(spi, dc, cs, panel, box, label, ON_FILL, ON_BORDER)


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
        scale = 2
        if _text_width(line, 2) > width - 24:
            scale = 1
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
    _draw_button(
        spi, dc, cs, panel, settings_adjust_bounds(), ADJUST_LABEL, OFF_FILL, WHITE)


def adjust_row_bounds(index, screen_w=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    y = config.SETTINGS_ROW_TOP + index * (config.SETTINGS_ROW_H + config.SETTINGS_ROW_GAP)
    return (8, y, screen_w - 16, config.SETTINGS_ROW_H)


def adjust_minus_bounds(index, screen_w=None):
    row = adjust_row_bounds(index, screen_w)
    x = row[0] + row[2] - (config.SETTINGS_BTN_W * 2) - 8
    y = row[1] + (row[3] - config.SETTINGS_BTN_H) // 2
    return (x, y, config.SETTINGS_BTN_W, config.SETTINGS_BTN_H)


def adjust_plus_bounds(index, screen_w=None):
    minus = adjust_minus_bounds(index, screen_w)
    return (minus[0] + minus[2] + 4, minus[1], minus[2], minus[3])


def adjust_nav_bounds(which, screen_w=None):
    if screen_w is None:
        screen_w = config.SCREEN_W
    y = config.SETTINGS_NAV_Y
    h = config.SETTINGS_NAV_H
    if which == "prev":
        return (8, y, 80, h)
    if which == "next":
        return (96, y, 80, h)
    if which == "reset":
        return (184, y, 188, h)
    return (screen_w - 88, y, 80, h)


def hit_adjust(x, y, page_len):
    index = 0
    while index < page_len:
        if hit_rect(x, y, adjust_minus_bounds(index)):
            return ("minus", index)
        if hit_rect(x, y, adjust_plus_bounds(index)):
            return ("plus", index)
        if hit_rect(x, y, adjust_row_bounds(index)):
            return ("row", index)
        index += 1
    for which in ("prev", "next", "reset", "back"):
        if hit_rect(x, y, adjust_nav_bounds(which)):
            return (which, None)
    return (None, None)


def draw_adjust_row(spi, dc, cs, index, label, value, panel=None, hot=None):
    panel = _panel_mod(panel)
    box = adjust_row_bounds(index)
    fill = ON_FILL if hot == "row" else OFF_FILL
    _draw_button(spi, dc, cs, panel, box, "", fill, WHITE)
    width = box[2]
    text_h = 16
    buf = bytearray(width * text_h * 2)
    fill_buf(buf, width, text_h, fill)
    scale = 2
    if _text_width(label, 2) > 168 or _text_width(value, 2) > 160:
        scale = 1
        text_h = 10
        buf = bytearray(width * text_h * 2)
        fill_buf(buf, width, text_h, fill)
    text_y = 1 if scale == 2 else 1
    paint_text(buf, width, text_h, label, 8, text_y, WHITE, scale=scale)
    value_x = 8 + _text_width(label, scale) + 12
    if value_x < 176:
        value_x = 176
    paint_text(buf, width, text_h, value, value_x, text_y, WHITE, scale=scale)
    blit_y = box[1] + (box[3] - text_h) // 2
    panel.blit(spi, dc, cs, box[0], blit_y, buf, width, text_h)
    minus = adjust_minus_bounds(index)
    plus = adjust_plus_bounds(index)
    _draw_button(
        spi, dc, cs, panel, minus, "-",
        ON_FILL if hot == "minus" else OFF_FILL, WHITE)
    _draw_button(
        spi, dc, cs, panel, plus, "+",
        ON_FILL if hot == "plus" else OFF_FILL, WHITE)


def draw_adjust(spi, dc, cs, rows, panel=None, confirm=False):
    """Settings list. rows is a list of (label, value) for this page."""
    panel = _panel_mod(panel)
    clear_body(spi, dc, cs, panel=panel)
    index = 0
    while index < len(rows):
        label, value = rows[index]
        draw_adjust_row(spi, dc, cs, index, label, value, panel=panel)
        index += 1
    _draw_button(spi, dc, cs, panel, adjust_nav_bounds("prev"), PREV_LABEL, OFF_FILL, WHITE)
    _draw_button(spi, dc, cs, panel, adjust_nav_bounds("next"), NEXT_LABEL, OFF_FILL, WHITE)
    reset_label = CONFIRM_LABEL if confirm else RESET_LABEL
    _draw_button(spi, dc, cs, panel, adjust_nav_bounds("reset"), reset_label, OFF_FILL, WHITE)
    _draw_button(spi, dc, cs, panel, adjust_nav_bounds("back"), BACK_LABEL, OFF_FILL, WHITE)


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


def draw_alarm_zones(spi, dc, cs, rows, empty=False, panel=None):
    """Open and bypassed zones. 5 rows, Prev/Next/Back."""
    panel = _panel_mod(panel)
    clear_body(spi, dc, cs, panel=panel)
    if empty or not rows:
        buf = bytearray(config.SCREEN_W * 24 * 2)
        fill_buf(buf, config.SCREEN_W, 24, BLACK)
        label = "All zones closed"
        paint_text(
            buf, config.SCREEN_W, 24, label,
            _center_x(config.SCREEN_W, label, 2), 4, WHITE, scale=2)
        panel.blit(spi, dc, cs, 0, config.STATUS_BAR_H + 40, buf, config.SCREEN_W, 24)
    else:
        index = 0
        while index < len(rows):
            item = rows[index]
            name = str(item.get("name") or "")
            if item.get("bypassed"):
                name = name + " bypassed"
            box = alarm_zone_row_bounds(index)
            _draw_button(spi, dc, cs, panel, box, "", OFF_FILL, WHITE)
            text_h = 16
            buf = bytearray((box[2] - 140) * text_h * 2)
            fill_buf(buf, box[2] - 140, text_h, OFF_FILL)
            scale = 2
            if _text_width(name, 2) > box[2] - 148:
                scale = 1
            paint_text(buf, box[2] - 140, text_h, name, 8, 0, WHITE, scale=scale)
            panel.blit(
                spi, dc, cs, box[0], box[1] + 12, buf, box[2] - 140, text_h)
            button = BYPASS_LABEL
            fill = ALARM_AMBER
            border = ALARM_AMBER_BORDER
            if item.get("bypassed"):
                button = UNBYPASS_LABEL
                fill = ALARM_GREEN
                border = ALARM_GREEN_BORDER
            _draw_button(
                spi, dc, cs, panel, alarm_zone_button_bounds(index),
                button, fill, border)
            index += 1
    _draw_button(
        spi, dc, cs, panel, alarm_zone_nav_bounds("prev"), PREV_LABEL, OFF_FILL, WHITE)
    _draw_button(
        spi, dc, cs, panel, alarm_zone_nav_bounds("next"), NEXT_LABEL, OFF_FILL, WHITE)
    _draw_button(
        spi, dc, cs, panel, alarm_zone_nav_bounds("back"), BACK_LABEL, OFF_FILL, WHITE)


def draw_panic_confirm(spi, dc, cs, panel=None):
    panel = _panel_mod(panel)
    clear_body(spi, dc, cs, panel=panel)
    _draw_button(
        spi, dc, cs, panel, panic_confirm_bounds(), CONFIRM_PANIC,
        ALARM_RED, ALARM_RED_BORDER)
    _draw_button(
        spi, dc, cs, panel, panic_cancel_bounds(), CANCEL_LABEL, OFF_FILL, WHITE)


def draw_panic_send(spi, dc, cs, panel=None):
    panel = _panel_mod(panel)
    clear_body(spi, dc, cs, panel=panel)
    buf = bytearray(config.SCREEN_W * 24 * 2)
    fill_buf(buf, config.SCREEN_W, 24, BLACK)
    paint_text(
        buf, config.SCREEN_W, 24, SEND_PANIC,
        _center_x(config.SCREEN_W, SEND_PANIC, 2), 4, WHITE, scale=2)
    panel.blit(spi, dc, cs, 0, 120, buf, config.SCREEN_W, 24)
    _draw_button(
        spi, dc, cs, panel, panic_send_bounds(), CONFIRM_PANIC,
        ALARM_RED, ALARM_RED_BORDER)
    _draw_button(
        spi, dc, cs, panel, panic_send_cancel_bounds(), CANCEL_LABEL, OFF_FILL, WHITE)


def mark_all_dirty(tiles):
    if not tiles:
        return
    for tile in tiles:
        tile.dirty = True
