"""KEY1 is GP2. It is read only after runtime starts, never during boot.

A short press calls the same home handler as the on-screen button.
A long press does nothing.
"""

from __future__ import annotations

KEY1_PIN = "GP2"
LONG_PRESS_MS = 500


class BootPinError(RuntimeError):
    """Raised when KEY1 is read before the runtime has started."""


class KeyInput:
    def __init__(self, on_short, long_ms=LONG_PRESS_MS):
        self.on_short = on_short
        self.long_ms = long_ms
        self.runtime = False
        self._reader = None
        self._down = False
        self._t0 = 0

    def boot(self):
        """Boot path. Does not read GP2."""
        self.runtime = False
        self._reader = None
        self._down = False

    def enter_runtime(self, reader):
        self.runtime = True
        self._reader = reader

    def poll(self, now_ms):
        if not self.runtime or self._reader is None:
            raise BootPinError("KEY1 GP2 is runtime only")
        pressed = self._reader() == 0
        if pressed and not self._down:
            self._down = True
            self._t0 = now_ms
            return
        if not pressed and self._down:
            self._down = False
            held = now_ms - self._t0
            if held < self.long_ms:
                self.on_short()
            # A long press has no action.


def device_key_reader():
    """Build a GP2 reader. Call this only from start_runtime, not from boot."""
    import machine

    pin = machine.Pin(KEY1_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
    return pin.value
