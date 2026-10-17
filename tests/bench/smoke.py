"""Phase 0 smoke. PLAN_v0.md D0: import network, blink Pin('LED'), never drive GP25.

Wi-Fi comes from the gitignored site.local. Copy site_config.py onto the board first.
"""

import sys
import time

import site_config


def main():
    failed = False
    boot_ms = time.ticks_ms()
    print("INFO boot_ms %d" % boot_ms)

    cfg, err = site_config.require_site()
    if cfg is None:
        print("FAIL site_local %s" % err)
        print("FAIL")
        return 1
    print("PASS site_local")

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

    _wlan, ok = site_config.connect_wifi(cfg)
    if ok:
        print("PASS wifi_up")
    else:
        print("FAIL wifi_up")
        failed = True

    if failed:
        print("FAIL")
        return 1
    print("PASS")
    return 0


sys.exit(main())
