"""Phase 0 raw touch reads and a calibration dump.

PLAN_v0.md T1: at 2 MHz the spread of raw counts stays under 30.
"""

import sys
import time

import site_config

SCK = 10
MOSI = 11
MISO = 12
T_CS = 16
SAMPLES = 20
# T1 pass: spread under 30 counts.
SPREAD_MAX = 29

CAL_NAMES = ("calibration.json", "cal.json")


def read_axis(spi, cs, cmd):
    cs.value(0)
    spi.write(bytearray([cmd]))
    data = spi.read(2, 0x00)
    cs.value(1)
    return ((data[0] << 8) | data[1]) >> 3


def spread(values):
    lo = values[0]
    hi = values[0]
    for value in values:
        if value < lo:
            lo = value
        if value > hi:
            hi = value
    return hi - lo


def dump_calibration():
    for name in CAL_NAMES:
        try:
            text = site_config.read_text(name)
        except OSError:
            continue
        print("INFO calibration %s" % name)
        print(text)
        return True
    print("INFO calibration none")
    return False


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

    spi = SPI(1, baudrate=2000000, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    cs = Pin(T_CS, Pin.OUT, value=1)
    xs = []
    ys = []
    n = 0
    while n < SAMPLES:
        xs.append(read_axis(spi, cs, 0xD0))
        ys.append(read_axis(spi, cs, 0x90))
        n += 1
        time.sleep_ms(5)

    x_spread = spread(xs)
    y_spread = spread(ys)
    print("INFO raw_x %s" % xs)
    print("INFO raw_y %s" % ys)
    print("INFO spread_x %d" % x_spread)
    print("INFO spread_y %d" % y_spread)
    dump_calibration()
    print("PASS cal_dump")

    failed = False
    if x_spread <= SPREAD_MAX:
        print("PASS spread_x %d" % x_spread)
    else:
        print("FAIL spread_x %d" % x_spread)
        failed = True
    if y_spread <= SPREAD_MAX:
        print("PASS spread_y %d" % y_spread)
    else:
        print("FAIL spread_y %d" % y_spread)
        failed = True

    if failed:
        print("FAIL")
        return 1
    print("PASS")
    return 0


sys.exit(main())
