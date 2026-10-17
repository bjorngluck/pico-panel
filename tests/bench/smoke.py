"""Phase 0 smoke. PLAN_v0.md D0: import network, blink Pin('LED'), never drive GP25.

Does not read site.local and does not join Wi-Fi.
"""

import sys
import time


def main():
    import gc
    import os

    boot_ms = time.ticks_ms()
    print("INFO boot_ms %d" % boot_ms)
    print("INFO uname %s" % (os.uname(),))
    print("INFO freq %s" % (_freq(),))
    print("INFO unique_id %s" % (_unique_id(),))
    print("INFO mem_free %d" % gc.mem_free())
    print("INFO statvfs %s" % (os.statvfs("/"),))

    try:
        import network  # noqa: F401
    except ImportError:
        print("FAIL import_network")
        print("FAIL")
        return 1
    print("PASS import_network")

    from machine import Pin

    led = Pin("LED", Pin.OUT)
    led.value(0)
    time.sleep_ms(20)
    led.value(1)
    time.sleep_ms(20)
    led.value(0)
    print("PASS led")
    # D0: demos that drive GP25 are wrong on Pico 2 W. This script never constructs it.
    print("PASS gp25_untouched")
    print("PASS")
    return 0


def _freq():
    import machine

    return machine.freq()


def _unique_id():
    import machine

    return machine.unique_id()


if __name__ == "__main__":
    sys.exit(main())
