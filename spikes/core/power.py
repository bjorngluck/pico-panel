"""Backlight auto-dim and idle screen-off. Touch or a key resets the timer."""

from __future__ import annotations


class PowerHooks:
    def __init__(self, dim_after_ms=15000, off_after_ms=60000, on_dim=None, on_off=None, on_wake=None):
        self.dim_after_ms = dim_after_ms
        self.off_after_ms = off_after_ms
        self.on_dim = on_dim or (lambda: None)
        self.on_off = on_off or (lambda: None)
        self.on_wake = on_wake or (lambda: None)
        self.last = 0
        self.dimmed = False
        self.off = False

    def note_activity(self, now):
        was_off = self.off
        self.last = now
        self.dimmed = False
        self.off = False
        if was_off:
            self.on_wake()

    def tick(self, now):
        idle = now - self.last
        if not self.off and idle >= self.off_after_ms:
            self.off = True
            self.dimmed = True
            self.on_off()
            return
        if not self.dimmed and idle >= self.dim_after_ms:
            self.dimmed = True
            self.on_dim()


def read_rssi(wlan):
    """Return the radio RSSI, or None when there is no radio."""
    if wlan is None:
        return None
    try:
        return wlan.status("rssi")
    except Exception:
        return None
