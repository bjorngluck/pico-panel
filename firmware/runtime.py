"""Base loop. Sensors, backlight, idle, the cell-voltage guard, and the bridge link."""

from firmware import backlight
from firmware import config
from firmware.idle import Idle
from firmware.imu import Motion
from firmware.status import StatusPage, empty_log_line
from firmware.tiles import Gesture, TileGrid, status_bar_text
from firmware.touch import TouchPad, map_point


def _due(now, last, period, diff):
    if last is None:
        return True
    return diff(now, last) >= period


class Loop:
    def __init__(self, io, guard=None, coeff=None, link=None, ota=None):
        import gauge

        self.io = io
        self.gauge = gauge
        if guard is None:
            guard = gauge.VoltageGuard(
                config.VOLT_WARN_V,
                config.VOLT_CLEAR_V,
                config.VOLT_SHUTDOWN_V,
                config.VOLT_WINDOW,
            )
        self.guard = guard
        now = io.now()
        self.idle = Idle(now)
        self.touch = TouchPad()
        self.motion = Motion()
        self.smooth = backlight.Smoother()
        self.page = StatusPage()
        self.coeff = coeff
        self.link = link
        self.ota = ota
        self._boot_ms = now
        self.last_gauge = None
        self.last_light = None
        self.sensor_duty = config.BL_MIN
        self.light = 0
        self.reading = None
        self.accel = None
        self.stopped = False
        self.last_tap = None
        self.grid = None
        self.gesture = Gesture()
        self._status_text = None
        self._swallow_press = False
        self._ensure_grid()

    def _diff(self, later, earlier):
        diff = getattr(self.io, "ticks_diff", None)
        if diff is None:
            return later - earlier
        return diff(later, earlier)

    def step(self):
        if self.stopped:
            return "shutdown"
        io = self.io
        now = io.now()
        point = io.read_point()
        z = None
        mapped = None
        if point is not None:
            z = point[2]
            mapped = self._map(point)
        tapped = self.touch.feed(z, now)
        if tapped:
            kind = self.idle.touch(now)
            if kind == "swallow":
                self.last_tap = None
                self._swallow_press = True
            else:
                self.last_tap = mapped
        self._feed_gesture(mapped if point is not None else None, now)
        if point is None:
            self._swallow_press = False
        accel = io.read_accel()
        self.accel = accel
        if self.motion.update(accel):
            self.idle.motion(now)
        self.idle.tick(now)
        if _due(now, self.last_light, config.LIGHT_PERIOD_MS, self._diff):
            self.last_light = now
            self.light = io.read_light()
            mapped = backlight.brightness(self.light)
            self.sensor_duty = self.smooth.push(mapped)
        if _due(now, self.last_gauge, config.GAUGE_SAMPLE_MS, self._diff):
            self.last_gauge = now
            reading = io.read_gauge()
            self.reading = reading
            if isinstance(reading, dict) and "vcell_v" in reading:
                outcome = self.guard.push(reading["vcell_v"])
                if outcome.chirp:
                    io.chirp()
                    # Bring the strip back if the panel had already blanked.
                    self.idle.motion(now)
                if outcome.shutdown:
                    self._shutdown(reading["vcell_v"])
                    return "shutdown"
        self._tick_link(now)
        self._tick_ota(now)
        self._ensure_grid()
        io.set_duty(self.idle.duty(self.sensor_duty))
        if self.idle.redraw():
            if self.grid is not None:
                self._draw_tiles(now)
            else:
                self.page.flush(
                    self.light,
                    self.reading,
                    self.accel,
                    self.guard.warning,
                    io.draw_status,
                    self._link_text(),
                    self._ota_text(),
                )
        return "run"

    def _link_text(self):
        if self.link is None:
            return ""
        text = getattr(self.link, "state_text", None)
        if text is None:
            return ""
        try:
            return text()
        except Exception:
            return "fail"

    def _ota_text(self):
        if self.ota is None:
            return ""
        text = getattr(self.ota, "state_text", None)
        if text is None:
            return ""
        try:
            return text()
        except Exception:
            return "ota fail"

    def _tick_ota(self, now):
        if self.ota is None:
            return
        tick = getattr(self.ota, "tick", None)
        if tick is None:
            return
        link_ok = False
        if self.link is not None and getattr(self.link, "state", "") == "ok":
            link_ok = True
        try:
            tick(now, link_ok, self._boot_ms)
        except Exception:
            pass

    def _tick_link(self, now):
        if self.link is None:
            return
        voltage = None
        if isinstance(self.reading, dict) and "vcell_v" in self.reading:
            voltage = self.reading["vcell_v"]
        tick = getattr(self.link, "tick", None)
        if tick is None:
            return
        try:
            tick(now, voltage)
        except Exception:
            pass

    def _ensure_grid(self):
        ids = []
        labels = {}
        actions = {}
        link = self.link
        if link is not None:
            getter = getattr(link, "tile_ids", None)
            if getter is not None:
                try:
                    ids = getter() or []
                except Exception:
                    ids = []
            lab = getattr(link, "tile_labels", None)
            if lab is not None:
                try:
                    labels = lab() or {}
                except Exception:
                    labels = {}
            act = getattr(link, "tile_actions", None)
            if act is not None:
                try:
                    actions = act() or {}
                except Exception:
                    actions = {}
        if not ids:
            self.grid = None
            return
        from firmware.tiles import visible_id

        visible = []
        for entity_id in ids:
            if visible_id(entity_id) and entity_id not in visible:
                visible.append(entity_id)
        if not visible:
            self.grid = None
            return
        if self.grid is None or self.grid.ids != visible:
            self.grid = TileGrid(ids, labels, actions)
            self._status_text = None

    def _link_ok(self):
        if self.link is None:
            return False
        return getattr(self.link, "state", "") == "ok"

    def _feed_gesture(self, mapped, now):
        if self.grid is None:
            return
        # A wake touch is swallowed for the whole press. It must not toggle.
        if self._swallow_press:
            self.gesture.feed(None, now)
            return
        event = self.gesture.feed(mapped, now)
        if event is None:
            return
        action = self.grid.handle_release(event, now)
        if action is None:
            return
        if action[0] == "page":
            if action[1] > 0:
                self.grid.next_page()
            else:
                self.grid.prev_page()
            return
        if action[0] == "toggle":
            self._run_toggle(action[1], now)

    def _run_toggle(self, tile, now):
        link = self.link
        reply = {"ok": False, "error": "link"}
        if link is not None:
            caller = getattr(link, "call", None)
            if caller is not None:
                try:
                    reply = caller(tile.action_id)
                except Exception:
                    reply = {"ok": False, "error": "link"}
            status = None
            client = getattr(link, "client", None)
            if client is not None:
                getter = getattr(client, "status", None)
                if getter is not None:
                    try:
                        status = getter()
                    except Exception:
                        status = None
            if isinstance(status, dict) and status.get("state") == "blocked_low_battery":
                reply = {"ok": False, "error": "blocked_low_battery"}
        self.grid.finish_toggle(tile, reply)
        if isinstance(reply, dict) and reply.get("ok") is True:
            refresh = getattr(link, "refresh_states", None)
            if refresh is not None:
                try:
                    refresh()
                except Exception:
                    pass
            self._pull_states()

    def _pull_states(self):
        if self.grid is None or self.link is None:
            return
        states = getattr(self.link, "states", None)
        if isinstance(states, dict):
            self.grid.apply_states(states)

    def _draw_tiles(self, now):
        io = self.io
        self.grid.tick_pending(now, diff=self._diff)
        self.grid.set_stale(not self._link_ok())
        self._pull_states()
        text = status_bar_text(
            self.reading,
            self.guard.warning,
            self._link_text(),
            self._ota_text(),
        )
        draw_bar = getattr(io, "draw_status_bar", None)
        if text != self._status_text:
            self._status_text = text
            if draw_bar is not None:
                draw_bar(text)
            elif getattr(io, "draw_status", None) is not None:
                io.draw_status([0], (text, "", "", text))
        page_draw = getattr(io, "draw_tile_page", None)
        tile_draw = getattr(io, "draw_tile", None)
        if self.grid.page_changed():
            if page_draw is not None:
                page_draw(self.grid)
            else:
                if tile_draw is not None:
                    for tile in self.grid.tiles:
                        tile_draw(tile)
                        self.grid.mark_drawn(tile)
                self.grid.mark_page_drawn()
            return
        dirty = self.grid.dirty_tiles()
        if tile_draw is None:
            return
        i = 0
        while i < len(dirty):
            tile_draw(dirty[i])
            self.grid.mark_drawn(dirty[i])
            i += 1

    def _map(self, point):
        coeff = self.coeff
        if coeff is None:
            return (point[0], point[1])
        return map_point(coeff, point[0], point[1])

    def _shutdown(self, volts):
        self.stopped = True
        line = empty_log_line(volts)
        self.gauge.shutdown_cell(
            self.io.write_log,
            self.io.draw_empty,
            self.io.backlight_off,
            self.io.wlan,
            self.io.deepsleep,
            config.VOLT_SLEEP_MS,
            line,
        )


def run(io, limit=None, coeff=None, link=None, ota=None):
    loop = Loop(io, coeff=coeff, link=link, ota=ota)
    n = 0
    while limit is None or n < limit:
        result = loop.step()
        n += 1
        if result == "shutdown":
            return result
        io.sleep(config.LOOP_MS)
    return "run"
