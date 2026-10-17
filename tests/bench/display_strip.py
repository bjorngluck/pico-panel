"""Phase 0: time a 480x40 RGB565 strip blit.

PLAN_v0.md section 2.3 wire time at 37.5 MHz is 8.2 ms. D4 pass is within 1.5x
of that table, so the mean of 100 blits must be <= 12.3 ms.
"""

import sys
import time

import site_config

WIDTH = 480
HEIGHT = 40
STRIP_BYTES = WIDTH * HEIGHT * 2
BLITS = 100
# 8.2 ms * 1.5 = 12.3 ms (PLAN 2.3 and D4).
LIMIT_US = 12300

SCK = 10
MOSI = 11
MISO = 12
DC = 8
CS = 9


def write_cmd(spi, dc, cs, cmd, data=b""):
    cs.value(0)
    dc.value(0)
    spi.write(bytearray([cmd]))
    if data:
        dc.value(1)
        spi.write(data)
    cs.value(1)


def blit_strip(spi, dc, cs, buf):
    # 0x2A / 0x2B window for a full-width 40-row strip at y=0, then 0x2C RAM write.
    write_cmd(spi, dc, cs, 0x2A, b"\x00\x00\x01\xdf")
    write_cmd(spi, dc, cs, 0x2B, b"\x00\x00\x00\x27")
    cs.value(0)
    dc.value(0)
    spi.write(bytearray([0x2C]))
    dc.value(1)
    spi.write(buf)
    cs.value(1)


def main():
    boot_ms = time.ticks_ms()
    print("INFO boot_ms %d" % boot_ms)

    cfg, err = site_config.require_site()
    if cfg is None:
        print("FAIL site_local %s" % err)
        print("FAIL")
        return 1
    print("PASS site_local")

    from machine import Pin, SPI

    spi = SPI(1, baudrate=60000000, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    print("INFO spi %s" % spi)
    dc = Pin(DC, Pin.OUT, value=1)
    cs = Pin(CS, Pin.OUT, value=1)
    buf = bytearray(STRIP_BYTES)
    for i in range(0, STRIP_BYTES, 2):
        buf[i] = 0xF8
        buf[i + 1] = 0x00

    # One untimed blit warms the path. D4 times 100 blits.
    blit_strip(spi, dc, cs, buf)
    start = time.ticks_us()
    n = 0
    while n < BLITS:
        blit_strip(spi, dc, cs, buf)
        n += 1
    elapsed = time.ticks_diff(time.ticks_us(), start)
    mean_us = elapsed // BLITS
    print("INFO strip_mean_us %d" % mean_us)
    if mean_us <= LIMIT_US:
        print("PASS strip_blit %d <= %d" % (mean_us, LIMIT_US))
        print("PASS")
        return 0
    print("FAIL strip_blit %d > %d" % (mean_us, LIMIT_US))
    print("FAIL")
    return 1


sys.exit(main())
