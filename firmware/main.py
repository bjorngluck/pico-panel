# After setup, join the saved network and run the tile UI shell.
# Firmware updates start only when the user taps Check for update.

import json


ROOT = "/"
_clock_synced = False
_i2c = None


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


def _ui():
    try:
        import ui
        return ui
    except ImportError:
        from firmware import ui
        return ui


def _lights():
    try:
        import lights
        return lights
    except ImportError:
        from firmware import lights
        return lights


def _alarm():
    try:
        import alarm
        return alarm
    except ImportError:
        from firmware import alarm
        return alarm


def _power():
    try:
        import power
        return power
    except ImportError:
        from firmware import power
        return power


def _settings():
    try:
        import settings
        return settings
    except ImportError:
        from firmware import settings
        return settings


def _backlight():
    try:
        from firmware import backlight
        return backlight
    except ImportError:
        import backlight
        return backlight


def _config():
    try:
        import config
        return config
    except ImportError:
        from firmware import config
        return config


def _gauge():
    try:
        import gauge
        return gauge
    except ImportError:
        try:
            from tests.bench import gauge
            return gauge
        except ImportError:
            return None


def _ticks_ms():
    try:
        import time
        ticks = getattr(time, "ticks_ms", None)
        if ticks is not None:
            return ticks()
        return int(time.time() * 1000)
    except Exception:
        return 0


def _ticks_diff(now, then):
    try:
        import time
        diff = getattr(time, "ticks_diff", None)
        if diff is not None:
            return diff(now, then)
    except Exception:
        pass
    return now - then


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


def sync_clock(timeout_s=None):
    """Best-effort NTP. A miss leaves the clock unsynced and boot continues."""
    global _clock_synced
    if timeout_s is None:
        timeout_s = _config().NTP_TIMEOUT_S
    old = None
    try:
        import socket
        getter = getattr(socket, "getdefaulttimeout", None)
        if getter is not None:
            old = getter()
        setter = getattr(socket, "setdefaulttimeout", None)
        if setter is not None:
            setter(timeout_s)
        import ntptime
        ntptime.settime()
        _clock_synced = True
        return True
    except Exception:
        _clock_synced = _ui().clock_is_synced()
        return False
    finally:
        try:
            import socket
            setter = getattr(socket, "setdefaulttimeout", None)
            if setter is not None:
                setter(old)
        except Exception:
            pass


def clock_synced():
    if _clock_synced:
        return True
    return _ui().clock_is_synced()


def read_battery():
    """SOC percent and cell volts from the gauge. None when no cell is attached."""
    global _i2c
    gauge = _gauge()
    if gauge is None:
        return None
    try:
        if _i2c is None:
            from machine import I2C, Pin
            cfg = _config()
            _i2c = I2C(
                1, sda=Pin(cfg.I2C_SDA), scl=Pin(cfg.I2C_SCL), freq=cfg.I2C_FREQ)
        found = _i2c.scan()
        if gauge.ADDR not in found:
            return None
        volts = gauge.read_vcell(_i2c)
        hi, lo = gauge.read_pair(_i2c, gauge.REG_SOC)
        soc = gauge.decode_soc_pct(hi, lo)
        if volts is None or volts < 2.0:
            return None
        return {"v": volts, "soc": soc}
    except Exception:
        return None


def start_wifi(ssid, psk):
    """Activate STA and start association. Does not wait for a join."""
    try:
        import network
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if wlan.isconnected():
            return True
        wlan.connect(ssid, psk)
        return True
    except Exception:
        return False


def stop_wifi():
    """Turn the STA radio off. A missing radio is ignored."""
    try:
        import network
        wlan = network.WLAN(network.STA_IF)
        wlan.active(False)
        return True
    except Exception:
        return False


def wifi_status():
    """Connected flag, RSSI, and SSID. Missing radio is treated as down."""
    try:
        import network
        sta = network.WLAN(network.STA_IF)
        connected = bool(sta.active() and sta.isconnected())
        rssi = None
        name = ""
        if connected:
            try:
                rssi = sta.status("rssi")
            except Exception:
                try:
                    rssi = sta.rssi()
                except Exception:
                    rssi = None
            try:
                name = sta.config("essid")
            except Exception:
                try:
                    name = sta.config("ssid")
                except Exception:
                    name = ""
        return connected, rssi, name
    except Exception:
        return False, None, ""


def _hw_parts(hw):
    spi, dc, cs, panel = hw[0], hw[1], hw[2], hw[3]
    touch_cs = hw[4] if len(hw) > 4 else None
    irq = hw[5] if len(hw) > 5 else None
    return spi, dc, cs, panel, touch_cs, irq


def _ready_draw(hw):
    spi, _dc, cs, panel, touch_cs, _irq = _hw_parts(hw)
    if hasattr(panel, "ready_lcd"):
        panel.ready_lcd(spi, cs, touch_cs)
        return
    if touch_cs is not None:
        touch_cs.value(1)
    if hasattr(spi, "init"):
        try:
            spi.init(baudrate=_config().SPI_BAUD)
        except Exception:
            pass


def draw_connected(hw, gateway, version):
    """Kept for older callers. The live screen is the tile grid."""
    del gateway, version
    ui = _ui()
    spi, dc, cs, panel, _touch_cs, _irq = _hw_parts(hw)
    _ready_draw(hw)
    tiles = ui.make_tiles()
    snap = ui.status_snapshot(synced=clock_synced(), gateway_ok=True)
    ui.draw_grid(spi, dc, cs, tiles, snap, panel=panel, full=True)


def poll_tap(hw, pad, coeff, now_ms=None):
    """One shared-bus sample. Returns (x, y) once for a debounced tap."""
    touch = _touch()
    spi, _dc, lcd_cs, _panel, touch_cs, irq = _hw_parts(hw)
    if now_ms is None:
        now_ms = _ticks_ms()
    point = touch.read_shared(spi, lcd_cs, touch_cs, irq=irq)
    if point is None:
        pad.feed(None, now_ms)
        return None
    raw_x, raw_y, z = point
    x, y = touch.map_point(coeff, raw_x, raw_y)
    if not pad.feed(z, now_ms):
        return None
    return x, y


def poll_update_tap(hw, pad, coeff, now_ms=None):
    """True once when a debounced tap hits the old lower-half update zone."""
    point = poll_tap(hw, pad, coeff, now_ms)
    if point is None:
        return False
    return _touch().hit_update_button(point[0], point[1])


def _saved_fields(root):
    wifi = _read_json(_join(root, "wifi.json"))
    name = ""
    gateway = ""
    if isinstance(wifi, dict):
        name = str(wifi.get("ssid") or "").strip()
        gateway = str(wifi.get("gateway") or "").strip()
    return name, gateway


def _snapshot(gateway_ok, battery, wifi_ok, rssi, low_batt=False):
    ui = _ui()
    soc = None if battery is None else battery.get("soc")
    return ui.status_snapshot(
        synced=clock_synced(),
        wifi=wifi_ok,
        rssi=rssi,
        gateway_ok=gateway_ok,
        soc=soc,
        low_batt=low_batt,
    )


def _pwm():
    try:
        held = _setup_ap()._bl[0]
        if held is not None:
            return held
    except Exception:
        pass
    return None


def _set_duty(pwm, duty):
    if pwm is None:
        return
    try:
        pwm.duty_u16(int(duty))
    except Exception:
        pass


def _open_dock():
    try:
        from machine import Pin
        cfg = _config()
        return Pin(cfg.DOCK_PIN, Pin.IN, Pin.PULL_DOWN)
    except Exception:
        return None


def _docked(pin):
    if pin is None:
        return False
    try:
        return bool(pin.value())
    except Exception:
        return False


def _open_imu():
    try:
        from machine import I2C, Pin
        cfg = _config()
        i2c = I2C(
            1, sda=Pin(cfg.I2C_SDA), scl=Pin(cfg.I2C_SCL), freq=cfg.I2C_FREQ)
        if cfg.IMU_ADDR not in i2c.scan():
            return None
        i2c.writeto_mem(cfg.IMU_ADDR, cfg.IMU_PWR_MGMT_1, bytes([cfg.IMU_WAKE]))
        i2c.writeto_mem(cfg.IMU_ADDR, cfg.IMU_REG_BANK, bytes([cfg.IMU_BANK_0]))
        return i2c
    except Exception:
        return None


def _s16(hi, lo):
    raw = ((hi & 0xFF) << 8) | (lo & 0xFF)
    if raw & 0x8000:
        raw -= 0x10000
    return raw


def _imu_sample(i2c):
    if i2c is None:
        return None
    try:
        cfg = _config()
        raw = i2c.readfrom_mem(cfg.IMU_ADDR, cfg.IMU_ACCEL_XOUT, cfg.IMU_ACCEL_BYTES)
        return (
            _s16(raw[0], raw[1]),
            _s16(raw[2], raw[3]),
            _s16(raw[4], raw[5]),
        )
    except Exception:
        return None


def _moved(prev, sample):
    if prev is None or sample is None:
        return False
    delta = 0
    index = 0
    while index < _config().IMU_AXES:
        diff = sample[index] - prev[index]
        if diff < 0:
            diff = -diff
        delta += diff
        index += 1
    return delta >= _config().IMU_WAKE_DELTA


def _chirp():
    try:
        from machine import Pin
        cfg = _config()
        pin = Pin(cfg.BUZZER_PIN, Pin.OUT)
        pin.value(1)
        _sleep_ms(cfg.CHIRP_MS)
        pin.value(0)
    except Exception:
        pass


def _light_raw():
    try:
        from machine import ADC, Pin
        cfg = _config()
        return ADC(Pin(cfg.LIGHT_PIN)).read_u16()
    except Exception:
        return None


def hold_connected(root, gateway, code, hw=None, loops=None, on_update=None, sleeper=None):
    """Stay on the tile grid. Lights opens the HA grid. Settings opens Settings."""
    setup_ap = _setup_ap()
    update = _update()
    touch = _touch()
    ui = _ui()
    lights_mod = _lights()
    alarm_mod = _alarm()
    power_mod = _power()
    backlight = _backlight()
    settings_mod = _settings()
    cfg = _config()
    settings_mod.load(root)
    if hw is None:
        try:
            hw = setup_ap._hw()
        except Exception:
            return
    version = update.installed_version(root)
    pad = touch.TouchPad()
    coeff = touch.load_cal()
    tiles = ui.make_tiles()
    light_items = lights_mod.load_cache(root) or []
    light_tiles = []
    light_page = 0
    light_session = None
    alarm_state = alarm_mod.load_cache(root) or alarm_mod.unknown_alarm()
    alarm_tiles = []
    alarm_session = None
    alarm_page = 0
    arm_confirm = alarm_mod.ArmConfirm(cfg.ALARM_CONFIRM_MS)
    panic_confirm = alarm_mod.PanicConfirm(cfg.ALARM_PANIC_MS)
    view = ui.VIEW_GRID
    saved_ssid, saved_gateway = _saved_fields(root)
    if gateway:
        saved_gateway = gateway
    battery = read_battery()
    wifi_ok, rssi, live_ssid = wifi_status()
    if live_ssid:
        saved_ssid = live_ssid
    gateway_ok = True
    low_batt = False
    snap = _snapshot(gateway_ok, battery, wifi_ok, rssi, low_batt)
    spi, dc, cs, panel, _touch_cs, irq = _hw_parts(hw)
    _ready_draw(hw)
    ui.draw_grid(spi, dc, cs, tiles, snap, panel=panel, full=True)
    last_status = _ticks_ms()
    last_wifi_try = last_status
    last_wifi_poll = last_status
    wifi_poll_due = True
    online_done = False
    creds = setup_ap.wifi_credentials(_read_json(_join(root, "wifi.json")))
    last_snap = (
        snap.get("clock"), snap.get("wifi"), snap.get("battery"),
        snap.get("low_batt"))
    wifi_poll_ms = 2000
    pwr = power_mod.Power()
    last_active = last_status
    last_imu = last_status
    last_light = last_status
    imu_prev = None
    dock_pin = _open_dock()
    imu = None
    pwm = _pwm()
    gauge = _gauge()
    guard = None
    if gauge is not None:
        guard = gauge.VoltageGuard(
            cfg.VOLT_WARN_V, cfg.VOLT_CLEAR_V, cfg.VOLT_SHUTDOWN_V, cfg.VOLT_WINDOW)
    display_asleep = False
    wifi_wanted = True
    active_duty = cfg.BL_MAX
    last_duty = None
    smoother = backlight.Smoother()
    docked = _docked(dock_pin)
    last_dock = last_status
    adjust_page = 0
    adjust_dirty = False
    last_save = last_status
    reset_confirm = False

    def snap_key(current):
        return (
            current.get("clock"), current.get("wifi"), current.get("battery"),
            current.get("low_batt"))

    def refresh_status():
        nonlocal snap, last_snap
        snap = _snapshot(gateway_ok, battery, wifi_ok, rssi, low_batt)
        key = snap_key(snap)
        if key == last_snap:
            return
        last_snap = key
        if view == ui.VIEW_GRID or view == ui.VIEW_LIGHTS:
            _ready_draw(hw)
            ui.draw_status_bar(spi, dc, cs, snap, panel=panel)
        elif view in (
                ui.VIEW_ALARM, ui.VIEW_ALARM_ZONES, ui.VIEW_ALARM_PANIC,
                ui.VIEW_ALARM_SEND):
            _ready_draw(hw)
            ui.draw_status_bar(
                spi, dc, cs, snap, panel=panel,
                title=alarm_mod.state_label(alarm_state))

    def on_wifi_up():
        nonlocal online_done
        if online_done:
            return
        online_done = True
        if not clock_synced():
            try:
                sync_clock()
            except Exception:
                pass
        try:
            _log().started()
        except Exception:
            pass
        refresh_status()

    def paint(lines):
        _ready_draw(hw)
        panel.draw_lines(spi, dc, cs, lines)

    def show_settings():
        _ready_draw(hw)
        soc = None if battery is None else battery.get("soc")
        volts = None if battery is None else battery.get("v")
        lines = ui.settings_lines(
            version, saved_ssid, wifi_ok, saved_gateway, volts, soc)
        ui.draw_status_bar(spi, dc, cs, snap, panel=panel)
        ui.draw_settings(spi, dc, cs, lines, panel=panel)

    def show_grid(full=False):
        _ready_draw(hw)
        if full:
            ui.draw_grid(spi, dc, cs, tiles, snap, panel=panel, full=True)
        else:
            ui.draw_tiles(spi, dc, cs, tiles, panel=panel, only_dirty=True)

    def show_lights(full=True):
        nonlocal light_tiles
        if full or not light_tiles:
            light_tiles = ui.make_light_tiles(light_items, page=light_page)
        _ready_draw(hw)
        if full:
            ui.draw_grid(spi, dc, cs, light_tiles, snap, panel=panel, full=True)
        else:
            ui.draw_tiles(spi, dc, cs, light_tiles, panel=panel, only_dirty=True)

    def show_alarm(full=True):
        nonlocal alarm_tiles
        alarm_tiles = ui.make_alarm_tiles(confirm_action=arm_confirm.action)
        _ready_draw(hw)
        ui.draw_status_bar(
            spi, dc, cs, snap, panel=panel,
            title=alarm_mod.state_label(alarm_state))
        if full:
            ui.clear_body(spi, dc, cs, panel=panel)
            ui.mark_all_dirty(alarm_tiles)
        ui.draw_tiles(spi, dc, cs, alarm_tiles, panel=panel, only_dirty=True)

    def show_alarm_zones():
        _ready_draw(hw)
        ui.draw_status_bar(
            spi, dc, cs, snap, panel=panel,
            title=alarm_mod.state_label(alarm_state))
        listed = alarm_mod.listed_zones(alarm_state)
        rows = alarm_mod.zone_page(listed, alarm_page, cfg.ALARM_ZONE_ROWS)
        ui.draw_alarm_zones(
            spi, dc, cs, rows, empty=not listed, panel=panel)

    def show_panic_confirm():
        _ready_draw(hw)
        ui.draw_status_bar(
            spi, dc, cs, snap, panel=panel,
            title=alarm_mod.state_label(alarm_state))
        ui.draw_panic_confirm(spi, dc, cs, panel=panel)

    def show_panic_send():
        _ready_draw(hw)
        ui.draw_status_bar(
            spi, dc, cs, snap, panel=panel,
            title=alarm_mod.state_label(alarm_state))
        ui.draw_panic_send(spi, dc, cs, panel=panel)

    def pause(ms):
        if sleeper is None:
            _sleep_ms(ms)
        else:
            sleeper(ms)

    def refresh_lights():
        nonlocal light_items, light_tiles
        try:
            session = ensure_light_session()
            fresh = lights_mod.fetch_lights(
                saved_gateway or gateway, code, session=session)
        except Exception:
            close_light_session()
            if view == ui.VIEW_LIGHTS and (
                    not light_items or str(light_items[0].get("id") or "").startswith("unknown-")):
                paint(["Lights error"])
                pause(1200)
                view_back_home()
            return
        changed = lights_mod.diff_lights(light_items, fresh)
        same_ids = [str(item.get("id")) for item in light_items] == [
            str(item.get("id")) for item in fresh]
        light_items = fresh
        lights_mod.remember_lights(light_items)
        lights_mod.save_cache(root, now)
        if view != ui.VIEW_LIGHTS:
            return
        if not same_ids:
            show_lights(full=True)
            return
        if not changed:
            return
        for tile in light_tiles:
            if ui.is_light_tile(tile) and str(tile.light_id) in changed:
                item = find_light(tile.light_id)
                if item is not None:
                    tile.on = bool(item.get("on"))
                    tile.available = bool(item.get("available", True))
                    tile.label = str(item.get("label") or tile.label)
                tile.dirty = True
        show_lights(full=False)

    def view_back_home():
        nonlocal view
        view = ui.VIEW_GRID
        ui.mark_all_dirty(tiles)
        show_grid(full=True)

    def find_light(light_id):
        for item in light_items:
            if isinstance(item, dict) and str(item.get("id") or "") == str(light_id):
                return item
        return None

    def close_light_session():
        nonlocal light_session
        if light_session is None:
            return
        try:
            light_session.close()
        except Exception:
            pass
        light_session = None

    def ensure_light_session():
        nonlocal light_session
        if light_session is None:
            light_session = lights_mod.open_session(saved_gateway or gateway)
        return light_session

    def close_alarm_session():
        nonlocal alarm_session
        if alarm_session is None:
            return
        try:
            alarm_session.close()
        except Exception:
            pass
        alarm_session = None

    def ensure_alarm_session():
        nonlocal alarm_session
        if alarm_session is None:
            alarm_session = alarm_mod.open_session(saved_gateway or gateway)
        return alarm_session

    def refresh_alarm():
        nonlocal alarm_state
        try:
            session = ensure_alarm_session()
            fresh = alarm_mod.fetch_alarm(
                saved_gateway or gateway, code, session=session)
        except Exception:
            close_alarm_session()
            if view == ui.VIEW_ALARM and str(
                    (alarm_state or {}).get("state") or "") in ("", "unknown"):
                paint(["Alarm error"])
                pause(1200)
                view_back_home()
            return
        changed = alarm_mod.diff_alarm(alarm_state, fresh)
        alarm_state = fresh
        alarm_mod.remember_alarm(alarm_state)
        alarm_mod.save_cache(root, now)
        if view == ui.VIEW_ALARM and changed:
            show_alarm(full=False)
        elif view == ui.VIEW_ALARM_ZONES and "zones" in changed:
            show_alarm_zones()

    def redraw_view():
        if view == ui.VIEW_SETTINGS:
            show_settings()
        elif view == ui.VIEW_ADJUST:
            show_adjust()
        elif view == ui.VIEW_LIGHTS:
            show_lights(full=True)
        elif view == ui.VIEW_ALARM:
            show_alarm(full=True)
        elif view == ui.VIEW_ALARM_ZONES:
            show_alarm_zones()
        elif view == ui.VIEW_ALARM_PANIC:
            show_panic_confirm()
        elif view == ui.VIEW_ALARM_SEND:
            show_panic_send()
        else:
            show_grid(full=True)

    def show_adjust():
        _ready_draw(hw)
        rows = []
        for item in settings_mod.page_items(adjust_page):
            rows.append((item["label"], settings_mod.format_value(item["name"])))
        ui.draw_status_bar(spi, dc, cs, snap, panel=panel)
        ui.draw_adjust(spi, dc, cs, rows, panel=panel, confirm=reset_confirm)

    def refresh_guard():
        if guard is None:
            return
        guard.warn_v = cfg.VOLT_WARN_V
        guard.clear_v = cfg.VOLT_CLEAR_V
        guard.shutdown_v = cfg.VOLT_SHUTDOWN_V
        guard.window = cfg.VOLT_WINDOW

    def save_settings(force=False):
        nonlocal adjust_dirty, last_save
        if not adjust_dirty:
            return
        now_save = _ticks_ms()
        if (not force) and _ticks_diff(now_save, last_save) < cfg.SETTINGS_SAVE_MS:
            return
        try:
            settings_mod.save(root)
        except Exception:
            return
        adjust_dirty = False
        last_save = now_save

    def apply_power(actions):
        nonlocal display_asleep, wifi_wanted, wifi_ok, rssi, live_ssid, last_duty
        duty = backlight.duty_for_pct(actions["duty_pct"], active_duty)
        if actions["display"] == "sleep":
            if not display_asleep:
                if hasattr(panel, "sleep_display"):
                    panel.sleep_display(spi, dc, cs, pwm)
                else:
                    _set_duty(pwm, 0)
                display_asleep = True
                last_duty = 0
        else:
            if display_asleep:
                if hasattr(panel, "wake_display"):
                    panel.wake_display(
                        spi, dc, cs, pause, pwm, duty, redraw_view)
                else:
                    _set_duty(pwm, duty)
                    redraw_view()
                display_asleep = False
                last_duty = duty
            elif duty != last_duty:
                _set_duty(pwm, duty)
                last_duty = duty
        want_wifi = actions["wifi"] == "on"
        if want_wifi and not wifi_wanted:
            if creds is not None:
                start_wifi(creds[0], creds[1])
            wifi_wanted = True
        elif (not want_wifi) and wifi_wanted:
            stop_wifi()
            wifi_wanted = False
            wifi_ok = False
            rssi = None
        if actions.get("chirp"):
            _chirp()
        if actions.get("report"):
            read_battery()

    count = 0
    try:
      while True:
        now = _ticks_ms()
        if _ticks_diff(now, last_dock) >= cfg.DOCK_POLL_MS:
            docked = _docked(dock_pin)
            last_dock = now
        state_before = pwr.state
        asleep = state_before in (power_mod.OFF, power_mod.WIFI_OFF)
        tap = None
        if (not asleep) or irq is None or irq.value() == 0:
            tap = poll_tap(hw, pad, coeff, now)
        motion = False
        if (
            state_before != power_mod.ACTIVE
            and _ticks_diff(now, last_imu) >= cfg.IMU_POLL_MS
        ):
            if imu is None:
                imu = _open_imu()
            sample = _imu_sample(imu)
            motion = _moved(imu_prev, sample)
            if sample is not None:
                imu_prev = sample
            last_imu = now
        if tap is not None or motion:
            last_active = now
        idle_ms = _ticks_diff(now, last_active)
        warning = False
        shutdown = False
        chirp = False
        wake_v = None if battery is None else battery.get("v")
        if (
            guard is not None
            and battery is not None
            and battery.get("v") is not None
            and _ticks_diff(now, last_status) >= cfg.GAUGE_SAMPLE_MS
        ):
            outcome = guard.push(battery.get("v"))
            warning = outcome.warning
            shutdown = outcome.shutdown
            chirp = outcome.chirp
        actions = pwr.update(
            now, idle_ms, docked, touch=tap is not None, motion=motion,
            warning=warning, shutdown=shutdown, chirp=chirp, wake_v=wake_v)
        low_batt = bool(actions.get("low_batt"))
        apply_power(actions)
        if actions.get("protect"):
            pause(cfg.VOLT_SLEEP_MS)
            battery = read_battery()
            count += 1
            if loops is not None and count >= loops:
                return
            continue
        if (
            actions.get("swallow_tap")
            and state_before in (power_mod.DIM, power_mod.OFF, power_mod.WIFI_OFF)
        ):
            tap = None
        if tap is not None and not asleep and not display_asleep:
            x, y = tap
            if view == ui.VIEW_GRID:
                hit = ui.tap_tile(tiles, x, y)
                if hit is not None and ui.is_settings_tile(hit):
                    view = ui.VIEW_SETTINGS
                    show_settings()
                elif hit is not None and ui.is_lights_tile(hit):
                    hit.highlight = True
                    hit.dirty = True
                    show_grid(full=False)
                    hit.highlight = False
                    light_page = 0
                    view = ui.VIEW_LIGHTS
                    if not light_items:
                        light_items = lights_mod.unknown_lights()
                    show_lights(full=True)
                    refresh_lights()
                elif hit is not None and ui.is_alarm_tile(hit):
                    hit.highlight = True
                    hit.dirty = True
                    show_grid(full=False)
                    hit.highlight = False
                    view = ui.VIEW_ALARM
                    arm_confirm.clear()
                    panic_confirm.cancel()
                    if not alarm_state:
                        alarm_state = alarm_mod.unknown_alarm()
                    show_alarm(full=True)
                    refresh_alarm()
                elif hit is not None:
                    show_grid(full=False)
            elif view == ui.VIEW_LIGHTS:
                hit = ui.tap_tile(light_tiles, x, y)
                if hit is not None and ui.is_back_tile(hit):
                    hit.highlight = True
                    hit.dirty = True
                    _ready_draw(hw)
                    ui.draw_tile(spi, dc, cs, hit, panel=panel)
                    close_light_session()
                    view = ui.VIEW_GRID
                    ui.mark_all_dirty(tiles)
                    show_grid(full=True)
                elif hit is not None and ui.is_page_tile(hit):
                    light_page = ui.next_lights_page(
                        light_page, len(light_items), hit.action)
                    show_lights(full=True)
                elif hit is not None and ui.is_light_tile(hit):
                    item = find_light(hit.light_id)
                    if item is not None:
                        item["on"] = hit.on
                    show_lights(full=False)
                    try:
                        confirmed = lights_mod.toggle_light(
                            saved_gateway or gateway, code, hit.light_id,
                            want_on=hit.on, session=light_session)
                    except Exception:
                        hit.toggle()
                        if item is not None:
                            item["on"] = hit.on
                        hit.dirty = True
                        show_lights(full=False)
                    else:
                        want_on = bool(confirmed.get("on"))
                        available = confirmed.get("available", True)
                        if item is not None:
                            item["on"] = want_on
                            item["available"] = bool(available)
                        lights_mod.remember_lights(light_items)
                        lights_mod.save_cache(root, now)
                        if hit.on != want_on or bool(hit.available) != bool(available):
                            hit.on = want_on
                            hit.available = bool(available)
                            hit.dirty = True
                            show_lights(full=False)
            elif view == ui.VIEW_ALARM:
                hit = ui.tap_tile(alarm_tiles, x, y)
                if hit is not None and ui.is_back_tile(hit):
                    arm_confirm.clear()
                    close_alarm_session()
                    view = ui.VIEW_GRID
                    ui.mark_all_dirty(tiles)
                    show_grid(full=True)
                elif hit is not None and hit.action == ui.ZONES_ACTION:
                    arm_confirm.clear()
                    alarm_page = 0
                    view = ui.VIEW_ALARM_ZONES
                    show_alarm_zones()
                elif hit is not None and hit.action == ui.PANIC_ACTION:
                    arm_confirm.clear()
                    panic_confirm.start(now)
                    view = ui.VIEW_ALARM_PANIC
                    show_panic_confirm()
                elif hit is not None and hit.action in (
                        ui.DISARM_ACTION, ui.ARM_ACTION, ui.STAY_ACTION):
                    result = arm_confirm.tap(hit.action, now)
                    if result == "fire":
                        path = "/alarm/disarm"
                        if hit.action == ui.ARM_ACTION:
                            path = "/alarm/arm"
                        elif hit.action == ui.STAY_ACTION:
                            path = "/alarm/stay"
                        try:
                            session = ensure_alarm_session()
                            alarm_state = alarm_mod.post_alarm(
                                saved_gateway or gateway, code, path, {},
                                session=session)
                            alarm_mod.remember_alarm(alarm_state)
                            alarm_mod.save_cache(root, now)
                        except Exception:
                            close_alarm_session()
                        show_alarm(full=True)
                    else:
                        show_alarm(full=False)
            elif view == ui.VIEW_ALARM_ZONES:
                listed = alarm_mod.listed_zones(alarm_state)
                rows = alarm_mod.zone_page(listed, alarm_page, cfg.ALARM_ZONE_ROWS)
                hit, index = ui.hit_alarm_zones(x, y, len(rows))
                if hit == "back":
                    view = ui.VIEW_ALARM
                    show_alarm(full=True)
                elif hit == "prev":
                    pages = alarm_mod.zone_page_count(len(listed), cfg.ALARM_ZONE_ROWS)
                    alarm_page -= 1
                    if alarm_page < 0:
                        alarm_page = pages - 1
                    show_alarm_zones()
                elif hit == "next":
                    pages = alarm_mod.zone_page_count(len(listed), cfg.ALARM_ZONE_ROWS)
                    alarm_page = (alarm_page + 1) % pages
                    show_alarm_zones()
                elif hit == "bypass" and index is not None:
                    item = rows[index]
                    want = not bool(item.get("bypassed"))
                    try:
                        session = ensure_alarm_session()
                        alarm_state = alarm_mod.post_alarm(
                            saved_gateway or gateway, code,
                            "/alarm/zones/" + item["id"] + "/bypass",
                            {"bypass": want}, session=session)
                        alarm_mod.remember_alarm(alarm_state)
                        alarm_mod.save_cache(root, now)
                    except Exception:
                        close_alarm_session()
                    show_alarm_zones()
            elif view == ui.VIEW_ALARM_PANIC:
                if ui.hit_rect(x, y, ui.panic_cancel_bounds()):
                    panic_confirm.cancel()
                    view = ui.VIEW_ALARM
                    show_alarm(full=True)
                elif ui.hit_rect(x, y, ui.panic_confirm_bounds()):
                    if panic_confirm.confirm(now) == "send":
                        view = ui.VIEW_ALARM_SEND
                        show_panic_send()
                    else:
                        view = ui.VIEW_ALARM
                        show_alarm(full=True)
            elif view == ui.VIEW_ALARM_SEND:
                if ui.hit_rect(x, y, ui.panic_send_cancel_bounds()):
                    panic_confirm.cancel()
                    view = ui.VIEW_ALARM
                    show_alarm(full=True)
                elif ui.hit_rect(x, y, ui.panic_send_bounds()):
                    if panic_confirm.send(now) == "fire":
                        try:
                            session = ensure_alarm_session()
                            alarm_state = alarm_mod.post_alarm(
                                saved_gateway or gateway, code, "/alarm/panic",
                                {"confirm": "PANIC"}, session=session)
                            alarm_mod.remember_alarm(alarm_state)
                        except Exception:
                            close_alarm_session()
                    view = ui.VIEW_ALARM
                    show_alarm(full=True)
            elif view == ui.VIEW_ADJUST:
                page_len = len(settings_mod.page_items(adjust_page))
                hit, index = ui.hit_adjust(x, y, page_len)
                items = settings_mod.page_items(adjust_page)
                if hit in ("minus", "plus", "row") and index is not None:
                    item = items[index]
                    direction = -1 if hit == "minus" else 1
                    if hit == "row" and item["kind"] != "bool":
                        direction = 0
                    if direction != 0 or item["kind"] == "bool":
                        settings_mod.step_value(item["name"], direction)
                        refresh_guard()
                        adjust_dirty = True
                        reset_confirm = False
                        _ready_draw(hw)
                        ui.draw_adjust_row(
                            spi, dc, cs, index, item["label"],
                            settings_mod.format_value(item["name"]),
                            panel=panel, hot=hit)
                        save_settings()
                elif hit == "prev":
                    adjust_page -= 1
                    if adjust_page < 0:
                        adjust_page = settings_mod.page_count() - 1
                    reset_confirm = False
                    show_adjust()
                elif hit == "next":
                    adjust_page += 1
                    if adjust_page >= settings_mod.page_count():
                        adjust_page = 0
                    reset_confirm = False
                    show_adjust()
                elif hit == "reset":
                    if reset_confirm:
                        settings_mod.reset_defaults()
                        refresh_guard()
                        adjust_dirty = True
                        reset_confirm = False
                        save_settings(force=True)
                        show_adjust()
                    else:
                        reset_confirm = True
                        show_adjust()
                elif hit == "back":
                    save_settings(force=True)
                    reset_confirm = False
                    view = ui.VIEW_SETTINGS
                    show_settings()
            elif view == ui.VIEW_SETTINGS:
                if ui.hit_settings_back(x, y):
                    _ready_draw(hw)
                    ui.highlight_settings_button(spi, dc, cs, "back", panel=panel)
                    view = ui.VIEW_GRID
                    ui.mark_all_dirty(tiles)
                    show_grid(full=True)
                elif ui.hit_settings_adjust(x, y):
                    _ready_draw(hw)
                    ui.highlight_settings_button(spi, dc, cs, "adjust", panel=panel)
                    view = ui.VIEW_ADJUST
                    adjust_page = 0
                    reset_confirm = False
                    show_adjust()
                elif ui.hit_settings_update(x, y):
                    _ready_draw(hw)
                    ui.highlight_settings_button(
                        spi, dc, cs, "update", label="Checking...", panel=panel)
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
                    show_settings()
        if not asleep:
            if cfg.AUTO_BRIGHTNESS and _ticks_diff(now, last_light) >= cfg.LIGHT_PERIOD_MS:
                raw = _light_raw()
                if raw is not None:
                    active_duty = smoother.push(backlight.brightness(raw))
                last_light = now
            elif not cfg.AUTO_BRIGHTNESS:
                active_duty = backlight.duty_for_pct(cfg.ACTIVE_PCT)
            if wifi_wanted and (
                    wifi_poll_due or _ticks_diff(now, last_wifi_poll) >= wifi_poll_ms):
                wifi_ok, rssi, live_ssid = wifi_status()
                last_wifi_poll = now
                wifi_poll_due = False
                if live_ssid:
                    saved_ssid = live_ssid
                if wifi_ok:
                    on_wifi_up()
                elif creds is not None:
                    if _ticks_diff(now, last_wifi_try) >= cfg.LINK_WIFI_TIMEOUT_MS:
                        start_wifi(creds[0], creds[1])
                        last_wifi_try = now
                        wifi_ok, rssi, live_ssid = wifi_status()
                        last_wifi_poll = now
                        if live_ssid:
                            saved_ssid = live_ssid
                        if wifi_ok:
                            on_wifi_up()
            battery_now = battery
            due = _ticks_diff(now, last_status) >= cfg.STATUS_REFRESH_MS
            if due:
                battery_now = read_battery()
                last_status = now
            battery = battery_now
            refresh_status()
        if view == ui.VIEW_ALARM and arm_confirm.tick(now):
            show_alarm(full=False)
        if view in (ui.VIEW_ALARM_PANIC, ui.VIEW_ALARM_SEND) and panic_confirm.tick(now):
            view = ui.VIEW_ALARM
            show_alarm(full=True)
        save_settings()
        delay = cfg.OFF_LOOP_MS if asleep else cfg.LOOP_MS
        if sleeper is None:
            _sleep_ms(delay)
        else:
            sleeper(delay)
        count += 1
        if loops is not None and count >= loops:
            return
    finally:
        close_light_session()
        close_alarm_session()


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
    _settings().load(root)
    start_wifi(creds[0], creds[1])
    gateway = ""
    code = ""
    if isinstance(wifi, dict):
        gateway = str(wifi.get("gateway") or "").strip()
        code = str(wifi.get("code") or "").strip()
    hold_connected(root, gateway, code)


def main():
    run()


if __name__ == "__main__":
    main()
