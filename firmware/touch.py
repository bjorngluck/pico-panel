"""XPT2046 tap: pressure gate, debounce, and a calibration file."""

import json

try:
    import config
except ImportError:
    from firmware import config


def default_coeff():
    """Waveshare LCD_TEST.py landscape map onto the 480x320 panel."""
    return (
        0.0,
        config.SCREEN_W / 3270.0,
        -430.0 * config.SCREEN_W / 3270.0,
        -config.SCREEN_H / 3270.0,
        0.0,
        config.SCREEN_H + 430.0 * config.SCREEN_H / 3270.0,
    )


def _coeff_from_text(text):
    try:
        payload = json.loads(text)
    except (ValueError, TypeError):
        return None
    coeff = None
    if isinstance(payload, dict):
        coeff = payload.get("coeff")
    if not isinstance(coeff, (list, tuple)) or len(coeff) != 6:
        return None
    try:
        return tuple(float(item) for item in coeff)
    except (TypeError, ValueError):
        return None


def _read_coeff(path, opener):
    try:
        handle = opener(path, "r")
    except OSError:
        return None
    try:
        text = handle.read()
    finally:
        handle.close()
    return _coeff_from_text(text)


def load_cal(path=None, opener=open):
    """Read calib.json, then local/touch_cal. A missing file returns the default."""
    if path is None:
        coeff = _read_coeff("calib.json", opener)
        if coeff is not None:
            return coeff
        path = config.TOUCH_CAL_PATH
    coeff = _read_coeff(path, opener)
    if coeff is None:
        return default_coeff()
    return coeff


def map_point(coeff, raw_x, raw_y):
    a, b, c, d, e, f = coeff
    x = int(a * raw_x + b * raw_y + c)
    y = int(d * raw_x + e * raw_y + f)
    if x < 0:
        x = 0
    if y < 0:
        y = 0
    if x >= config.SCREEN_W:
        x = config.SCREEN_W - 1
    if y >= config.SCREEN_H:
        y = config.SCREEN_H - 1
    return x, y


def above_pressure(z, z_min=None):
    if z_min is None:
        z_min = config.TOUCH_Z_MIN
    if z is None:
        return False
    return z >= z_min


class TouchPad:
    """One tap after the press has stayed down for hold_ms. Repeats are ignored."""

    def __init__(self, hold_ms=None, z_min=None):
        if hold_ms is None:
            hold_ms = config.TOUCH_DEBOUNCE_MS
        if z_min is None:
            z_min = config.TOUCH_Z_MIN
        self.hold_ms = hold_ms
        self.z_min = z_min
        self._down = False
        self._since = 0
        self._fired = False

    def feed(self, z, now_ms):
        pressed = above_pressure(z, self.z_min)
        if not pressed:
            self._down = False
            self._fired = False
            return False
        if not self._down:
            self._down = True
            self._since = now_ms
            return False
        if self._fired:
            return False
        if now_ms - self._since < self.hold_ms:
            return False
        self._fired = True
        return True


def read_axis(spi, cs, cmd):
    """Command plus the 2-byte XPT2046 response. None when the read is short."""
    cs.value(0)
    tx = bytearray(3)
    tx[0] = cmd
    if hasattr(spi, "write_readinto"):
        rx = bytearray(3)
        spi.write_readinto(tx, rx)
        hi = rx[1]
        lo = rx[2]
    else:
        spi.write(bytearray([cmd]))
        data = spi.read(2, 0x00)
        if data is None or len(data) < 2:
            cs.value(1)
            return None
        hi = data[0]
        lo = data[1]
    cs.value(1)
    return ((hi << 8) | lo) >> 3


def read_point(spi, cs):
    """(x, y, z) when pressure is at the threshold, else None."""
    z = read_axis(spi, cs, config.TOUCH_CMD_Z)
    if not above_pressure(z):
        return None
    x = read_axis(spi, cs, config.TOUCH_CMD_X)
    y = read_axis(spi, cs, config.TOUCH_CMD_Y)
    if x is None or y is None:
        return None
    return x, y, z


def hit_update_button(x, y, screen_h=None):
    """True when the tap is in the lower half of the 480x320 screen."""
    if screen_h is None:
        screen_h = config.SCREEN_H
    try:
        y = int(y)
    except (TypeError, ValueError):
        return False
    return y >= (screen_h // 2)


def _set_baud(spi, baud):
    if spi is None or baud is None:
        return
    if hasattr(spi, "init"):
        try:
            spi.init(baudrate=baud)
            return
        except Exception:
            pass
    if hasattr(spi, "baudrate"):
        try:
            spi.baudrate = baud
        except Exception:
            pass


def read_shared(spi, lcd_cs, touch_cs, lcd_baud=None, touch_baud=None, irq=None):
    """Read XPT2046 on the shared SPI1 bus. LCD CS stays high during the read."""
    if irq is not None:
        try:
            if irq.value() != 0:
                return None
        except Exception:
            pass
    if lcd_baud is None:
        lcd_baud = config.SPI_BAUD
    if touch_baud is None:
        touch_baud = config.TOUCH_BAUD
    if lcd_cs is not None:
        lcd_cs.value(1)
    _set_baud(spi, touch_baud)
    try:
        return read_point(spi, touch_cs)
    finally:
        if touch_cs is not None:
            touch_cs.value(1)
        _set_baud(spi, lcd_baud)
