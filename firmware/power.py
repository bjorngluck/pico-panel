# Docked and battery power profiles. Pure logic, no hardware.

try:
    import config
except ImportError:
    from firmware import config


ACTIVE = "active"
DIM = "dim"
OFF = "off"
WIFI_OFF = "wifi_off"


def _ms(seconds):
    return int(seconds) * config.MS_PER_S


class Power:
    """ACTIVE -> DIM -> OFF, plus WIFI_OFF on battery."""

    def __init__(self):
        self.state = ACTIVE
        self.docked = False
        self.wifi_on = True
        self.low_batt = False
        self.protect = False
        self._off_at = None
        self._wifi_off_at = None
        self._report_until = None
        self._chirped = False

    def profile(self, docked):
        if docked:
            return {
                "dim_s": config.DOCK_DIM_S,
                "dim_pct": config.DOCK_DIM_PCT,
                "off_s": config.DOCK_OFF_S,
                "wifi_always": config.DOCK_WIFI_ALWAYS_ON,
                "grace_s": config.BATT_WIFI_OFF_GRACE_S,
                "wake_min": config.BATT_WIFI_WAKE_MIN,
            }
        return {
            "dim_s": config.BATT_DIM_S,
            "dim_pct": config.BATT_DIM_PCT,
            "off_s": config.BATT_OFF_S,
            "wifi_always": False,
            "grace_s": config.BATT_WIFI_OFF_GRACE_S,
            "wake_min": config.BATT_WIFI_WAKE_MIN,
        }

    def update(
            self, now_ms, idle_ms, docked, touch=False, motion=False,
            warning=False, shutdown=False, chirp=False, wake_v=None):
        """Pick a profile and return the actions for this loop."""
        docked = bool(docked)
        dock_edge = docked and not self.docked
        self.docked = docked
        woke = False
        swallow = False
        report = False
        chirp_now = False

        if self.protect:
            recovered = docked or (
                wake_v is not None and wake_v >= config.VOLT_WAKE_V)
            if recovered:
                self.protect = False
                self.state = ACTIVE
                self.wifi_on = True
                woke = True
            else:
                return self._actions(
                    duty_pct=config.OFF_PCT, display="sleep", wifi="off",
                    protect=True, low_batt=True)

        if shutdown and not docked:
            self.protect = True
            self.state = OFF
            self.wifi_on = False
            self.low_batt = True
            return self._actions(
                duty_pct=config.OFF_PCT, display="sleep", wifi="off",
                protect=True, low_batt=True)

        if warning:
            self.low_batt = True
            if chirp and config.LOW_BATT_CHIRP and not self._chirped:
                chirp_now = True
                self._chirped = True
        elif not warning:
            self.low_batt = False
            self._chirped = False

        asleep = self.state in (DIM, OFF, WIFI_OFF)
        if asleep and touch and config.WAKE_ON_TOUCH:
            woke = True
            swallow = config.SWALLOW_WAKE_TAP
        elif asleep and motion and config.WAKE_ON_MOTION:
            if self.state == DIM or config.WAKE_ON_MOTION:
                woke = True
        elif (
            self.state in (OFF, WIFI_OFF)
            and dock_edge
            and config.WAKE_ON_DOCK
        ):
            woke = True

        if woke:
            self.state = ACTIVE
            self._off_at = None
            self._wifi_off_at = None
            self._report_until = None
            self.wifi_on = True
        else:
            prof = self.profile(docked)
            dim_ms = _ms(prof["dim_s"])
            off_s = prof["off_s"]
            if idle_ms >= dim_ms and self.state == ACTIVE:
                self.state = DIM
            if off_s != 0 and idle_ms >= _ms(off_s):
                if self.state != OFF and self.state != WIFI_OFF:
                    self._off_at = now_ms
                self.state = OFF
            if self.state in (OFF, WIFI_OFF):
                if docked and prof["wifi_always"]:
                    self.state = OFF
                    self.wifi_on = True
                    self._wifi_off_at = None
                    self._report_until = None
                elif prof["grace_s"] < 0:
                    self.wifi_on = True
                    self.state = OFF
                else:
                    started = self._off_at
                    if started is None:
                        started = now_ms
                        self._off_at = now_ms
                    waited = now_ms - started
                    if waited < 0:
                        waited = 0
                    if waited >= _ms(prof["grace_s"]):
                        self.state = WIFI_OFF
                        if self._wifi_off_at is None:
                            self._wifi_off_at = now_ms
                        self.wifi_on = False
                        wake_min = prof["wake_min"]
                        if wake_min > 0:
                            period = wake_min * config.SEC_PER_MIN * config.MS_PER_S
                            since = now_ms - self._wifi_off_at
                            if since < 0:
                                since = 0
                            if self._report_until is not None:
                                if now_ms < self._report_until:
                                    self.wifi_on = True
                                    report = True
                                else:
                                    self._report_until = None
                                    self._wifi_off_at = now_ms
                                    self.wifi_on = False
                            elif since >= period:
                                self.wifi_on = True
                                report = True
                                self._report_until = now_ms + _ms(prof["grace_s"])
                    else:
                        self.wifi_on = True
                        self.state = OFF

        display = "sleep" if self.state in (OFF, WIFI_OFF) else "on"
        if self.state == ACTIVE:
            duty = config.ACTIVE_PCT
        elif self.state == DIM:
            duty = self.profile(docked)["dim_pct"]
        else:
            duty = config.OFF_PCT
        wifi = "on" if self.wifi_on else "off"
        if docked and config.DOCK_WIFI_ALWAYS_ON and not self.protect:
            wifi = "on"
            self.wifi_on = True
        return self._actions(
            duty_pct=duty, display=display, wifi=wifi, wake=woke,
            swallow_tap=swallow, chirp=chirp_now, report=report,
            low_batt=self.low_batt, protect=self.protect,
            redraw=woke)

    def _actions(
            self, duty_pct, display, wifi, wake=False, swallow_tap=False,
            chirp=False, report=False, low_batt=False, protect=False,
            redraw=False):
        return {
            "state": self.state,
            "duty_pct": duty_pct,
            "display": display,
            "wifi": wifi,
            "wake": wake,
            "swallow_tap": swallow_tap,
            "chirp": chirp,
            "report": report,
            "low_batt": low_batt,
            "protect": protect,
            "redraw": redraw,
        }
