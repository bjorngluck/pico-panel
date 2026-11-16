"""Idle dim and screen-off. A waking touch is swallowed."""

from firmware import config

AWAKE = "awake"
DIM = "dim"
OFF = "off"


class Idle:
    def __init__(self, now_ms, dim_ms=None, off_ms=None):
        if dim_ms is None:
            dim_ms = config.IDLE_DIM_S * 1000
        if off_ms is None:
            off_ms = config.IDLE_OFF_S * 1000
        self.last = now_ms
        self.dim_ms = dim_ms
        self.off_ms = off_ms
        self.state = AWAKE

    def tick(self, now_ms):
        elapsed = now_ms - self.last
        if elapsed >= self.off_ms:
            self.state = OFF
        elif elapsed >= self.dim_ms:
            self.state = DIM
        else:
            self.state = AWAKE
        return self.state

    def touch(self, now_ms):
        """'tap' while awake. 'swallow' when this touch is what woke the screen."""
        waking = self.state != AWAKE
        self.state = AWAKE
        self.last = now_ms
        if waking:
            return "swallow"
        return "tap"

    def motion(self, now_ms):
        """IMU pickup wakes like a touch. There is no tap to deliver."""
        waking = self.state != AWAKE
        self.state = AWAKE
        self.last = now_ms
        if waking:
            return "wake"
        return "activity"

    def duty(self, sensor_duty):
        if self.state == OFF:
            return 0
        if self.state == DIM:
            return config.BL_MIN
        return sensor_duty

    def redraw(self):
        return self.state != OFF
