"""Base loop. Sensors, backlight, idle, and the cell-voltage guard. No HA client."""

from firmware import backlight
from firmware import config
from firmware.idle import Idle
from firmware.imu import Motion
from firmware.status import StatusPage, empty_log_line
from firmware.touch import TouchPad, map_point


def _due(now, last, period, diff):
    if last is None:
        return True
    return diff(now, last) >= period


class Loop:
    def __init__(self, io, guard=None, coeff=None):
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
        self.last_gauge = None
        self.last_light = None
        self.sensor_duty = config.BL_MIN
        self.light = 0
        self.reading = None
        self.accel = None
        self.stopped = False
        self.last_tap = None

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
        if point is not None:
            z = point[2]
        if self.touch.feed(z, now):
            kind = self.idle.touch(now)
            if kind == "swallow":
                self.last_tap = None
            else:
                self.last_tap = self._map(point)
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
        io.set_duty(self.idle.duty(self.sensor_duty))
        if self.idle.redraw():
            self.page.flush(
                self.light,
                self.reading,
                self.accel,
                self.guard.warning,
                io.draw_status,
            )
        return "run"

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


def run(io, limit=None, coeff=None):
    loop = Loop(io, coeff=coeff)
    n = 0
    while limit is None or n < limit:
        result = loop.step()
        n += 1
        if result == "shutdown":
            return result
        io.sleep(config.LOOP_MS)
    return "run"
