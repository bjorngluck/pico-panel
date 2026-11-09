"""ILI9488 480x320 RGB565. SPI at 24 MHz, falling back to 12 MHz.

Host tests and the board call init_display. One strip buffer is 480x30
RGB565 (28800 bytes, 28.8 KB). A dirty tile is one set-window plus the
pixels for that tile only.
"""

from __future__ import annotations

import time

SPI_HZ = 24000000
SPI_HZ_FALLBACK = 12000000
STRIP_W = 480
STRIP_H = 30
STRIP_BYTES = STRIP_W * STRIP_H * 2

SWRESET = 0x01
SLPOUT = 0x11
MADCTL = 0x36
COLMOD = 0x3A
DISPON = 0x29
CASET = 0x2A
PASET = 0x2B
RAMWR = 0x2C


def ticks_ms():
    fn = getattr(time, "ticks_ms", None)
    if fn is not None:
        return fn()
    return int(time.monotonic() * 1000)


def mem_free():
    try:
        import gc
    except ImportError:
        return -1
    fn = getattr(gc, "mem_free", None)
    if fn is None:
        return -1
    try:
        return fn()
    except Exception:
        return -1


class FakeSPI:
    """Records writes. Used by host tests and as a stand-in bus."""

    def __init__(self, baud):
        self.baud = baud
        self.chunks = []

    def write(self, data):
        self.chunks.append(bytes(data))

    def write_readinto(self, out, into):
        into[:] = out


class Display:
    def __init__(self, spi, dc, width=480, height=320, baud=SPI_HZ, now=None, mem_free_fn=None):
        self.spi = spi
        self.dc = dc
        self.width = width
        self.height = height
        self.baud = baud
        self.now = now or ticks_ms
        self.mem_free_fn = mem_free_fn or mem_free
        self.strip = bytearray(STRIP_BYTES)
        self.windows = []
        self.pixel_writes = []
        self.pixel_bytes = 0
        self.peak_mem_free = None

    def _sample_mem(self):
        value = self.mem_free_fn()
        if self.peak_mem_free is None or value < self.peak_mem_free:
            self.peak_mem_free = value
        return value

    def _cmd(self, command, data=b""):
        self.dc(0)
        self.spi.write(bytes((command,)))
        if data:
            self.dc(1)
            self.spi.write(data)

    def init_panel(self):
        self._cmd(SWRESET)
        self._cmd(SLPOUT)
        self._cmd(COLMOD, b"\x55")
        self._cmd(MADCTL, b"\x48")
        self._cmd(DISPON)

    def set_window(self, x, y, w, h):
        x1 = x + w - 1
        y1 = y + h - 1
        self.windows.append((x, y, w, h))
        self._cmd(CASET, bytes((x >> 8, x & 0xFF, x1 >> 8, x1 & 0xFF)))
        self._cmd(PASET, bytes((y >> 8, y & 0xFF, y1 >> 8, y1 & 0xFF)))
        self._cmd(RAMWR)

    def _clear_strip(self, width, height):
        count = width * height * 2
        buf = self.strip
        index = 0
        while index < count:
            buf[index] = 0
            index += 1

    def blit_band(self, width, height):
        count = width * height * 2
        payload = self.strip[:count]
        self.spi.write(payload)
        self.pixel_writes.append(count)
        self.pixel_bytes += count

    def redraw_tile(self, tile, state):
        """Redraw one tile. One window, pixel bytes equal to width times height times 2."""
        started = self.now()
        self._sample_mem()
        x, y, width, height = tile.bounds
        self.set_window(x, y, width, height)
        band_top = 0
        while band_top < height:
            band_h = STRIP_H if band_top + STRIP_H <= height else height - band_top
            self._clear_strip(width, band_h)
            surface = BandSurface(self, x, y + band_top, width, band_h)
            tile.render(surface, state)
            self.blit_band(width, band_h)
            band_top += band_h
            self._sample_mem()
        free = self._sample_mem()
        elapsed = self.now() - started
        peak = self.peak_mem_free if self.peak_mem_free is not None else -1
        print(
            "INFO redraw_ms=%d tile=%s mem_free=%d peak_mem_free=%d"
            % (elapsed, tile.tile_id, free, peak)
        )
        return elapsed


class BandSurface:
    """Screen-space drawing clipped to one strip of a tile, packed tightly."""

    def __init__(self, display, x0, y0, width, height):
        self.display = display
        self.x0 = x0
        self.y0 = y0
        self.w = width
        self.h = height

    def fill_rect(self, x, y, w, h, color):
        x1 = x if x > self.x0 else self.x0
        y1 = y if y > self.y0 else self.y0
        x2 = x + w if x + w < self.x0 + self.w else self.x0 + self.w
        y2 = y + h if y + h < self.y0 + self.h else self.y0 + self.h
        if x1 >= x2 or y1 >= y2:
            return
        hi = (color >> 8) & 0xFF
        lo = color & 0xFF
        buf = self.display.strip
        for yy in range(y1, y2):
            row = (yy - self.y0) * self.w
            for xx in range(x1, x2):
                index = (row + (xx - self.x0)) * 2
                buf[index] = hi
                buf[index + 1] = lo


def init_display(spi_factory, dc, width=480, height=320, now=None, mem_free_fn=None):
    """Open SPI at 24 MHz. If that fails, open it at 12 MHz and init the panel."""
    try:
        spi = spi_factory(SPI_HZ)
        baud = SPI_HZ
    except Exception:
        spi = spi_factory(SPI_HZ_FALLBACK)
        baud = SPI_HZ_FALLBACK
    display = Display(spi, dc, width, height, baud, now=now, mem_free_fn=mem_free_fn)
    display.init_panel()
    return display
