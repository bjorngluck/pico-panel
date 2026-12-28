"""Tile grid for lights and switches.

Layout is a 3x2 page under the status line. State comes from bridge
subscribe updates. A tap sends one action id through the existing HMAC
call path. Locks, alarms, covers, and PIN stay phase 2 and are hidden.
"""

from firmware import config
from firmware.text import fill_buf, paint_text

ON = 0x07E0
OFF = 0x2104
PENDING = 0xFD20
STALE = 0x8410
INK = 0xFFFF
BG = 0x0000
DOT_ON = 0xFFFF
DOT_OFF = 0x4208

TOGGLE_DOMAINS = ("light", "switch")
HIDDEN_DOMAINS = (
    "lock",
    "alarm",
    "alarm_control_panel",
    "cover",
    "garage",
)


def parse_pairs(text):
    """Parse comma-separated entity_id:value pairs. Empty input is {}."""
    found = {}
    if not text:
        return found
    for part in text.split(","):
        item = part.strip()
        if not item or ":" not in item:
            continue
        key, val = item.split(":", 1)
        key = key.strip()
        val = val.strip()
        if key and val:
            found[key] = val
    return found


def domain_of(entity_id):
    if not entity_id or "." not in entity_id:
        return ""
    return entity_id.split(".", 1)[0]


def object_id(entity_id):
    if not entity_id or "." not in entity_id:
        return entity_id or ""
    return entity_id.split(".", 1)[1]


def visible_id(entity_id):
    domain = domain_of(entity_id)
    if domain in HIDDEN_DOMAINS:
        return False
    return domain in TOGGLE_DOMAINS


def default_label(entity_id, name=None):
    if name:
        return str(name)
    return object_id(entity_id).replace("_", " ")


def default_action(entity_id):
    return "toggle_" + object_id(entity_id)


def is_on(value):
    if value is True:
        return True
    if not isinstance(value, str):
        return False
    return value.lower() in ("on", "true", "1", "open")


def tile_color(on, pending, stale):
    if stale:
        return STALE
    if pending:
        return PENDING
    if on:
        return ON
    return OFF


def state_text(on, brightness, pending, stale):
    if stale:
        return "stale"
    if pending:
        return "wait"
    if on and brightness is not None:
        try:
            return str(int(brightness))
        except (TypeError, ValueError):
            return "on"
    if on:
        return "on"
    return "off"


class Tile:
    def __init__(self, entity_id, action_id, label, bounds):
        self.entity_id = entity_id
        self.action_id = action_id
        self.label = label
        self.bounds = bounds
        self.value = "off"
        self.brightness = None
        self.name = None
        self.pending = False
        self.pending_from = None
        self.saved_value = "off"
        self.saved_brightness = None
        self.stale = False
        self.seen = False

    def signature(self):
        return (
            self.label,
            self.value,
            self.brightness,
            self.pending,
            self.stale,
        )

    def contains(self, x, y):
        left, top, width, height = self.bounds
        return left <= x < left + width and top <= y < top + height


def page_count(n, per_page=None):
    if per_page is None:
        per_page = config.TILE_COLS * config.TILE_ROWS
    if n <= 0:
        return 1
    pages = n // per_page
    if n % per_page:
        pages += 1
    return pages


def layout_bounds(slot, pages=1):
    """Pixel bounds for slot 0..5 on a 480x320 panel."""
    cols = config.TILE_COLS
    rows = config.TILE_ROWS
    margin = config.TILE_MARGIN
    gap = config.TILE_GAP
    status_h = config.TILE_STATUS_H
    dots_h = config.TILE_DOTS_H if pages > 1 else 0
    usable_w = config.SCREEN_W - margin * 2 - gap * (cols - 1)
    usable_h = (
        config.SCREEN_H - status_h - dots_h - margin * 2 - gap * (rows - 1)
    )
    tile_w = usable_w // cols
    tile_h = usable_h // rows
    col = slot % cols
    row = slot // cols
    x = margin + col * (tile_w + gap)
    y = status_h + margin + row * (tile_h + gap)
    return (x, y, tile_w, tile_h)


def hit_slot(x, y, pages=1):
    slot = 0
    last = config.TILE_COLS * config.TILE_ROWS
    while slot < last:
        left, top, width, height = layout_bounds(slot, pages)
        if left <= x < left + width and top <= y < top + height:
            return slot
        slot += 1
    return None


def edge_page(x, y):
    """Left or right edge tap pages. Status line and dots are ignored."""
    if y < config.TILE_STATUS_H:
        return 0
    if x < config.TILE_EDGE:
        return -1
    if x >= config.SCREEN_W - config.TILE_EDGE:
        return 1
    return 0


class Gesture:
    """Press, hold, release. A swipe pages. A short tap is delivered once."""

    def __init__(self, hold_ms=None, swipe_min=None):
        if hold_ms is None:
            hold_ms = config.TOUCH_DEBOUNCE_MS
        if swipe_min is None:
            swipe_min = config.TILE_SWIPE_MIN
        self.hold_ms = hold_ms
        self.swipe_min = swipe_min
        self._down = False
        self._since = 0
        self._x0 = 0
        self._y0 = 0
        self._x1 = 0
        self._y1 = 0
        self._held = False

    def feed(self, point, now_ms):
        """point is (x, y) while pressed, else None.

        Returns None, ("tap", x, y), or ("swipe", dx).
        """
        if point is None:
            if not self._down:
                return None
            held = self._held
            x0 = self._x0
            y0 = self._y0
            dx = self._x1 - self._x0
            dy = self._y1 - self._y0
            self._down = False
            self._held = False
            if abs(dx) >= self.swipe_min and abs(dx) > abs(dy):
                return ("swipe", dx)
            if held:
                return ("tap", x0, y0)
            return None
        x, y = point[0], point[1]
        if not self._down:
            self._down = True
            self._since = now_ms
            self._x0 = x
            self._y0 = y
            self._x1 = x
            self._y1 = y
            self._held = False
            return None
        self._x1 = x
        self._y1 = y
        if now_ms - self._since >= self.hold_ms:
            self._held = True
        return None


class TileGrid:
    def __init__(self, ids, labels=None, actions=None):
        self.labels = labels or {}
        self.actions = actions or {}
        self.ids = []
        for entity_id in ids or []:
            if visible_id(entity_id) and entity_id not in self.ids:
                self.ids.append(entity_id)
        self.page = 0
        self.pages = page_count(len(self.ids))
        self.stale = False
        self.tiles = []
        self._drawn = {}
        self._page_drawn = None
        self._rebuild()

    def per_page(self):
        return config.TILE_COLS * config.TILE_ROWS

    def _rebuild(self):
        self.pages = page_count(len(self.ids))
        if self.page >= self.pages:
            self.page = self.pages - 1
        if self.page < 0:
            self.page = 0
        start = self.page * self.per_page()
        chunk = self.ids[start : start + self.per_page()]
        old = {}
        for tile in self.tiles:
            old[tile.entity_id] = tile
        tiles = []
        slot = 0
        while slot < len(chunk):
            entity_id = chunk[slot]
            label = self.labels.get(entity_id) or default_label(entity_id)
            action_id = self.actions.get(entity_id) or default_action(entity_id)
            tile = Tile(
                entity_id,
                action_id,
                label,
                layout_bounds(slot, self.pages),
            )
            prev = old.get(entity_id)
            if prev is not None:
                tile.value = prev.value
                tile.brightness = prev.brightness
                tile.name = prev.name
                tile.pending = prev.pending
                tile.pending_from = prev.pending_from
                tile.saved_value = prev.saved_value
                tile.saved_brightness = prev.saved_brightness
                tile.seen = prev.seen
                if entity_id not in self.labels and prev.name:
                    tile.label = default_label(entity_id, prev.name)
            tile.stale = self.stale
            tiles.append(tile)
            slot += 1
        self.tiles = tiles

    def set_stale(self, stale):
        stale = bool(stale)
        if stale == self.stale:
            return
        self.stale = stale
        for tile in self.tiles:
            tile.stale = stale

    def apply_state(self, entity_id, state):
        if entity_id not in self.ids:
            return False
        if not isinstance(state, dict):
            state = {"value": state}
        value = state.get("value")
        brightness = state.get("brightness")
        name = state.get("name")
        changed = False
        for tile in self.tiles:
            if tile.entity_id != entity_id:
                continue
            if name and entity_id not in self.labels:
                label = default_label(entity_id, name)
                if label != tile.label:
                    tile.label = label
                    changed = True
                tile.name = name
            if tile.pending:
                if value is not None and str(value) != str(tile.saved_value):
                    tile.pending = False
                    tile.pending_from = None
                    changed = True
            if value is not None and str(value) != str(tile.value):
                tile.value = value
                changed = True
            if brightness != tile.brightness:
                tile.brightness = brightness
                changed = True
            tile.seen = True
        # Keep off-page state so a later page shows the last subscribe value.
        store = getattr(self, "_store", None)
        if store is None:
            self._store = {}
            store = self._store
        store[entity_id] = {
            "value": value,
            "brightness": brightness,
            "name": name,
        }
        if entity_id not in [tile.entity_id for tile in self.tiles]:
            return False
        return changed

    def apply_states(self, states):
        if not states:
            return
        for entity_id in states:
            self.apply_state(entity_id, states[entity_id])

    def tile_at(self, x, y):
        for tile in self.tiles:
            if tile.contains(x, y):
                return tile
        return None

    def begin_toggle(self, tile, now_ms):
        if tile is None or tile.pending or self.stale:
            return None
        if not tile.action_id:
            return None
        tile.saved_value = tile.value
        tile.saved_brightness = tile.brightness
        tile.value = "off" if is_on(tile.value) else "on"
        tile.pending = True
        tile.pending_from = now_ms
        return tile.action_id

    def finish_toggle(self, tile, reply):
        if tile is None:
            return
        ok = isinstance(reply, dict) and reply.get("ok") is True
        if ok:
            return
        self.revert(tile)

    def revert(self, tile):
        if tile is None:
            return
        tile.value = tile.saved_value
        tile.brightness = tile.saved_brightness
        tile.pending = False
        tile.pending_from = None

    def tick_pending(self, now_ms, timeout_ms=None, diff=None):
        if timeout_ms is None:
            timeout_ms = config.TILE_PENDING_MS
        if diff is None:
            diff = lambda later, earlier: later - earlier
        reverted = []
        for tile in self.tiles:
            if not tile.pending or tile.pending_from is None:
                continue
            if diff(now_ms, tile.pending_from) >= timeout_ms:
                self.revert(tile)
                reverted.append(tile.entity_id)
        return reverted

    def set_page(self, page):
        if page < 0:
            page = 0
        if page >= self.pages:
            page = self.pages - 1
        if page == self.page:
            return False
        self.page = page
        self._rebuild()
        store = getattr(self, "_store", None) or {}
        for entity_id in store:
            self.apply_state(entity_id, store[entity_id])
        self._drawn = {}
        self._page_drawn = None
        return True

    def next_page(self):
        if self.pages <= 1:
            return False
        nxt = self.page + 1
        if nxt >= self.pages:
            nxt = 0
        return self.set_page(nxt)

    def prev_page(self):
        if self.pages <= 1:
            return False
        nxt = self.page - 1
        if nxt < 0:
            nxt = self.pages - 1
        return self.set_page(nxt)

    def page_changed(self):
        return self._page_drawn != self.page

    def dirty_tiles(self):
        dirty = []
        for tile in self.tiles:
            sig = tile.signature()
            if self._drawn.get(tile.entity_id) != sig:
                dirty.append(tile)
        return dirty

    def mark_drawn(self, tile):
        self._drawn[tile.entity_id] = tile.signature()

    def mark_page_drawn(self):
        self._page_drawn = self.page

    def handle_release(self, event, now_ms):
        """Return ("toggle", tile), ("page", delta), or None."""
        if event is None:
            return None
        kind = event[0]
        if kind == "swipe":
            dx = event[1]
            if dx < 0:
                return ("page", 1)
            return ("page", -1)
        if kind != "tap":
            return None
        x, y = event[1], event[2]
        edge = edge_page(x, y)
        if edge:
            return ("page", edge)
        tile = self.tile_at(x, y)
        if tile is None:
            return None
        action_id = self.begin_toggle(tile, now_ms)
        if action_id is None:
            return None
        return ("toggle", tile)


def paint_tile_band(tile, band_y, band_h=None):
    """RGB565 band of one tile. band_y is relative to the tile top."""
    if band_h is None:
        band_h = config.TILE_BAND_H
    _x, _y, width, height = tile.bounds
    if band_y < 0:
        band_y = 0
    if band_y >= height:
        band_h = 0
    elif band_y + band_h > height:
        band_h = height - band_y
    buf = bytearray(width * band_h * 2)
    on = is_on(tile.value)
    color = tile_color(on, tile.pending, tile.stale)
    fill_buf(buf, width, band_h, color)
    # Label near the top, state under it. Coordinates are tile-local.
    paint_text(buf, width, band_h, tile.label, 6, 8 - band_y, INK, 2)
    paint_text(
        buf,
        width,
        band_h,
        state_text(on, tile.brightness, tile.pending, tile.stale),
        6,
        32 - band_y,
        INK,
        2,
    )
    return buf, width, band_h


def paint_status_line(text, width=None, height=None):
    if width is None:
        width = config.SCREEN_W
    if height is None:
        height = config.TILE_STATUS_H
    buf = bytearray(width * height * 2)
    fill_buf(buf, width, height, BG)
    paint_text(buf, width, height, text or "", 2, 1, INK, 2)
    return buf


def paint_dots(page, pages, width=None, height=None):
    if width is None:
        width = config.SCREEN_W
    if height is None:
        height = config.TILE_DOTS_H
    buf = bytearray(width * height * 2)
    fill_buf(buf, width, height, BG)
    if pages <= 1:
        return buf
    gap = 10
    total = pages * gap
    x = (width - total) // 2
    y = height // 2
    i = 0
    while i < pages:
        color = DOT_ON if i == page else DOT_OFF
        hi = (color >> 8) & 0xFF
        lo = color & 0xFF
        dx = -1
        while dx <= 1:
            dy = -1
            while dy <= 1:
                px = x + i * gap + dx
                py = y + dy
                if 0 <= px < width and 0 <= py < height:
                    off = (py * width + px) * 2
                    buf[off] = hi
                    buf[off + 1] = lo
                dy += 1
            dx += 1
        i += 1
    return buf


def status_bar_text(reading, warning, link="", ota=""):
    if warning:
        return "charge me"
    parts = []
    if isinstance(reading, dict):
        try:
            from firmware.text import format_fixed

            parts.append("batt %sv" % format_fixed(reading["vcell_v"], 2))
        except (KeyError, TypeError, ValueError):
            parts.append("batt n/a")
    else:
        parts.append("batt n/a")
    if ota:
        parts.append(str(ota))
    elif link:
        parts.append(str(link))
    return "  ".join(parts)
