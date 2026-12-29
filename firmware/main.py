# After setup, join the saved network and check the gateway.
# Firmware updates start only when the user taps Check for update.

import json


ROOT = "/"


def _join(root, name):
    if root.endswith("/"):
        return root + name
    return root + "/" + name


def _read_json(path):
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        try:
            return json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()


def _setup_ap():
    try:
        import setup_ap
        return setup_ap
    except ImportError:
        from firmware import setup_ap
        return setup_ap


def _log():
    try:
        import log
        return log
    except ImportError:
        from firmware import log
        return log


def _update():
    try:
        import update
        return update
    except ImportError:
        from firmware import update
        return update


def _touch():
    try:
        import touch
        return touch
    except ImportError:
        from firmware import touch
        return touch


def _panel():
    try:
        import panel
        return panel
    except ImportError:
        from firmware import panel
        return panel


def _config():
    try:
        import config
        return config
    except ImportError:
        from firmware import config
        return config


def _ticks_ms():
    try:
        import time
        ticks = getattr(time, "ticks_ms", None)
        if ticks is not None:
            return ticks()
        return int(time.time() * 1000)
    except Exception:
        return 0


def _sleep_ms(ms):
    try:
        import time
        sleeper = getattr(time, "sleep_ms", None)
        if sleeper is not None:
            sleeper(ms)
            return
        time.sleep(ms / 1000.0)
    except Exception:
        pass


def connected_version(root=ROOT):
    return _update().installed_version(root)


def draw_connected(hw, gateway, version):
    spi, dc, cs, panel = hw[0], hw[1], hw[2], hw[3]
    touch_cs = hw[4] if len(hw) > 4 else None
    if touch_cs is not None:
        touch_cs.value(1)
    if hasattr(spi, "init"):
        try:
            spi.init(baudrate=_config().SPI_BAUD)
        except Exception:
            pass
    panel.draw_connected(spi, dc, cs, gateway, version)


def poll_update_tap(hw, pad, coeff, now_ms=None):
    """One shared-bus sample. True once when a debounced tap hits the button."""
    touch = _touch()
    spi, lcd_cs = hw[0], hw[2]
    touch_cs = hw[4] if len(hw) > 4 else None
    if now_ms is None:
        now_ms = _ticks_ms()
    point = touch.read_shared(spi, lcd_cs, touch_cs)
    if point is None:
        pad.feed(None, now_ms)
        return False
    raw_x, raw_y, z = point
    x, y = touch.map_point(coeff, raw_x, raw_y)
    if not pad.feed(z, now_ms):
        return False
    return touch.hit_update_button(x, y)


def hold_connected(root, gateway, code, hw=None, loops=None, on_update=None, sleeper=None):
    """Stay on the Connected screen and wait for Check for update."""
    del code
    setup_ap = _setup_ap()
    update = _update()
    touch = _touch()
    if hw is None:
        try:
            hw = setup_ap._hw()
        except Exception:
            return
    version = update.installed_version(root)
    pad = touch.TouchPad()
    coeff = touch.load_cal()
    draw_connected(hw, gateway, version)

    def paint(lines):
        spi, dc, cs, panel = hw[0], hw[1], hw[2], hw[3]
        touch_cs = hw[4] if len(hw) > 4 else None
        if touch_cs is not None:
            touch_cs.value(1)
        panel.draw_lines(spi, dc, cs, lines)

    count = 0
    while True:
        if poll_update_tap(hw, pad, coeff):
            runner = on_update if on_update is not None else update.run_button_update
            result = runner(root, paint=paint)
            version = update.installed_version(root)
            if result and result[0] == "Up to date":
                paint(["Up to date", "version " + str(version)])
                if sleeper is None:
                    _sleep_ms(1200)
                else:
                    sleeper(1200)
            elif result and result[0] == "Update failed":
                if sleeper is None:
                    _sleep_ms(1600)
                else:
                    sleeper(1600)
            draw_connected(hw, gateway, version)
        if sleeper is None:
            _sleep_ms(_config().LOOP_MS)
        else:
            sleeper(_config().LOOP_MS)
        count += 1
        if loops is not None and count >= loops:
            return


def run(root=ROOT):
    setup_ap = _setup_ap()
    wifi = _read_json(_join(root, "wifi.json"))
    creds = setup_ap.wifi_credentials(wifi)
    if creds is None:
        setup_ap.run(root)
        wifi = _read_json(_join(root, "wifi.json"))
        creds = setup_ap.wifi_credentials(wifi)
        if creds is None:
            return
    setup_ap._show(["Joining", creds[0]])
    reason = setup_ap.connect_saved(creds[0], creds[1], 30)
    if reason:
        setup_ap._show(["Could not join Wi-Fi", reason, "Reset to retry"])
        return
    gateway = ""
    code = ""
    if isinstance(wifi, dict):
        gateway = str(wifi.get("gateway") or "").strip()
        code = str(wifi.get("code") or "").strip()
    ok, message = setup_ap.check_gateway(gateway, code)
    if ok:
        setup_ap._show(["Connected", "gateway ok", gateway])
        try:
            _log().started()
        except Exception:
            pass
        hold_connected(root, gateway, code)
        return
    setup_ap._show(["Gateway error", message, "Reset to retry"])


def main():
    run()


if __name__ == "__main__":
    main()
