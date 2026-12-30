"""Boot goes straight to the tile grid when wifi.json is already saved."""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import main

config = main._config()
ui = main._ui()


GATEWAY = "https://gateway.example.com:10444"
WIFI = {
    "ssid": "example",
    "password": "secret",
    "gateway": GATEWAY,
    "code": "panel-code",
}


class _Pin:
    def __init__(self):
        self._value = 1

    def value(self, new=None):
        if new is None:
            return self._value
        self._value = new
        return None


class _Panel:
    def __init__(self):
        self.blits = []
        self.lines = []

    def blit(self, spi, dc, cs, x, y, buf, width, height):
        del spi, dc, cs, buf
        self.blits.append((x, y, width, height))

    def fill_screen(self, spi, dc, cs):
        del spi, dc, cs
        self.blits.append((0, 0, config.SCREEN_W, config.SCREEN_H))

    def fill_rect(self, spi, dc, cs, x, y, width, height, color=0):
        del spi, dc, cs, color
        self.blits.append((x, y, width, height))

    def draw_lines(self, spi, dc, cs, lines):
        del spi, dc, cs
        self.lines.append(list(lines))


def _write_wifi(folder, payload):
    path = os.path.join(folder, "wifi.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)


def _hw(panel):
    return (object(), _Pin(), _Pin(), panel, _Pin())


class MainBootTests(unittest.TestCase):
    def test_missing_wifi_json_runs_setup(self):
        with tempfile.TemporaryDirectory() as tmp:
            ran = []

            def fake_setup(root):
                ran.append(root)

            with mock.patch.object(main._setup_ap(), "run", side_effect=fake_setup):
                with mock.patch.object(main, "hold_connected") as hold:
                    with mock.patch.object(main, "start_wifi") as start:
                        main.run(tmp)
            self.assertEqual(ran, [tmp])
            hold.assert_not_called()
            start.assert_not_called()

    def test_saved_wifi_skips_splash_and_enters_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            shown = []
            setup = main._setup_ap()

            def capture_show(lines):
                shown.append(list(lines))

            with mock.patch.object(setup, "run") as setup_run:
                with mock.patch.object(setup, "_show", side_effect=capture_show):
                    with mock.patch.object(setup, "connect_saved") as connect:
                        with mock.patch.object(setup, "check_gateway") as check:
                            with mock.patch.object(main, "start_wifi") as start:
                                with mock.patch.object(main, "hold_connected") as hold:
                                    main.run(tmp)
            setup_run.assert_not_called()
            connect.assert_not_called()
            check.assert_not_called()
            start.assert_called_once_with("example", "secret")
            hold.assert_called_once_with(tmp, GATEWAY, "panel-code")
            flat = [line for group in shown for line in group]
            self.assertNotIn("Joining", flat)
            self.assertNotIn("Connected", flat)
            self.assertNotIn("Gateway error", flat)
            self.assertNotIn("Could not join Wi-Fi", flat)

    def test_setup_then_saved_wifi_still_skips_splash(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = main._setup_ap()

            def fake_setup(root):
                _write_wifi(root, WIFI)

            with mock.patch.object(setup, "run", side_effect=fake_setup):
                with mock.patch.object(setup, "_show") as show:
                    with mock.patch.object(setup, "connect_saved") as connect:
                        with mock.patch.object(main, "start_wifi") as start:
                            with mock.patch.object(main, "hold_connected") as hold:
                                main.run(tmp)
            show.assert_not_called()
            connect.assert_not_called()
            start.assert_called_once_with("example", "secret")
            hold.assert_called_once()

    def test_start_wifi_connects_without_waiting(self):
        wlan = mock.Mock()
        wlan.isconnected.return_value = False
        network = mock.Mock()
        network.STA_IF = 0
        network.WLAN.return_value = wlan
        with mock.patch.dict(sys.modules, {"network": network}):
            self.assertTrue(main.start_wifi("example", "secret"))
        wlan.active.assert_called_with(True)
        wlan.connect.assert_called_once_with("example", "secret")

    def test_start_wifi_skips_connect_when_already_up(self):
        wlan = mock.Mock()
        wlan.isconnected.return_value = True
        network = mock.Mock()
        network.STA_IF = 0
        network.WLAN.return_value = wlan
        with mock.patch.dict(sys.modules, {"network": network}):
            self.assertTrue(main.start_wifi("example", "secret"))
        wlan.connect.assert_not_called()

    def test_start_wifi_swallows_radio_errors(self):
        network = mock.Mock()
        network.STA_IF = 0
        network.WLAN.side_effect = OSError("radio")
        with mock.patch.dict(sys.modules, {"network": network}):
            self.assertFalse(main.start_wifi("example", "secret"))

    def test_hold_connected_draws_grid_before_wifi(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            snaps = []
            real_draw = ui.draw_grid

            def capture_draw(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                snaps.append(dict(snapshot))
                return real_draw(spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            with mock.patch.object(main, "wifi_status", return_value=(False, None, "")):
                with mock.patch.object(main, "poll_tap", return_value=None):
                    with mock.patch.object(main, "start_wifi") as start:
                        with mock.patch.object(main._ui(), "draw_grid", side_effect=capture_draw):
                            main.hold_connected(
                                tmp, GATEWAY, "panel-code",
                                hw=_hw(panel), loops=1, sleeper=lambda _ms: None)
            self.assertTrue(snaps)
            self.assertEqual(snaps[0]["wifi"], "NoWiFi")
            self.assertTrue(panel.blits)
            start.assert_not_called()

    def test_hold_connected_syncs_once_when_wifi_comes_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            states = [(False, None, ""), (True, -60, "example")]
            synced = []
            started = []

            def fake_status():
                if states:
                    return states.pop(0)
                return True, -60, "example"

            with mock.patch.object(main, "wifi_status", side_effect=fake_status):
                with mock.patch.object(main, "poll_tap", return_value=None):
                    with mock.patch.object(main, "clock_synced", return_value=False):
                        with mock.patch.object(
                                main, "sync_clock",
                                side_effect=lambda: synced.append(True) or True):
                            with mock.patch.object(
                                    main._log(), "started",
                                    side_effect=lambda: started.append(True)):
                                main.hold_connected(
                                    tmp, GATEWAY, "panel-code",
                                    hw=_hw(panel), loops=2, sleeper=lambda _ms: None)
            self.assertEqual(synced, [True])
            self.assertEqual(started, [True])

    def test_hold_connected_retries_wifi_without_leaving_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            clock = {"now": 1000}

            def ticks():
                return clock["now"]

            def sleeper(_ms):
                clock["now"] += config.LINK_WIFI_TIMEOUT_MS

            with mock.patch.object(main, "_ticks_ms", side_effect=ticks):
                with mock.patch.object(main, "wifi_status", return_value=(False, None, "")):
                    with mock.patch.object(main, "poll_tap", return_value=None):
                        with mock.patch.object(main, "start_wifi") as start:
                            main.hold_connected(
                                tmp, GATEWAY, "panel-code",
                                hw=_hw(panel), loops=2, sleeper=sleeper)
            start.assert_called_with("example", "secret")
            self.assertGreaterEqual(start.call_count, 1)
            self.assertTrue(panel.blits)
            self.assertEqual(panel.lines, [])

    def test_settings_tile_opens_settings_without_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            taps = {"n": 0}

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] != 1 or not tiles_holder:
                    return None
                tile = tiles_holder[0][-1]
                return (
                    tile.bounds[0] + tile.bounds[2] // 2,
                    tile.bounds[1] + tile.bounds[3] // 2,
                )

            drawn = []
            real_settings = ui.draw_settings

            def capture_settings(spi, dc, cs, lines, panel=None):
                drawn.append(list(lines) if lines else [])
                return real_settings(spi, dc, cs, lines, panel=panel)

            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                            with mock.patch.object(ui, "draw_settings", side_effect=capture_settings):
                                main.hold_connected(
                                    tmp, GATEWAY, "panel-code",
                                    hw=_hw(panel), loops=1, sleeper=lambda _ms: None)
            self.assertTrue(tiles_holder)
            settings = tiles_holder[0][-1]
            self.assertEqual(settings.label, "Settings")
            self.assertFalse(settings.on)
            self.assertTrue(drawn)

    def test_rssi_change_does_not_redraw_settings_or_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            rssi_values = [-50, -61, -72, -80]
            status_draws = []
            settings_draws = []
            real_status = ui.draw_status_bar
            real_settings = ui.draw_settings

            def fake_status():
                rssi = rssi_values[0]
                if len(rssi_values) > 1:
                    rssi_values.pop(0)
                return True, rssi, "example"

            def capture_status(spi, dc, cs, snapshot, panel=None):
                status_draws.append(snapshot.get("wifi"))
                return real_status(spi, dc, cs, snapshot, panel=panel)

            def capture_settings(spi, dc, cs, lines, panel=None):
                settings_draws.append(True)
                return real_settings(spi, dc, cs, lines, panel=panel)

            with mock.patch.object(main, "wifi_status", side_effect=fake_status):
                with mock.patch.object(main, "poll_tap", return_value=None):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "draw_status_bar", side_effect=capture_status):
                            with mock.patch.object(ui, "draw_settings", side_effect=capture_settings):
                                main.hold_connected(
                                    tmp, GATEWAY, "panel-code",
                                    hw=_hw(panel), loops=3, sleeper=lambda _ms: None)
            self.assertEqual(settings_draws, [])
            self.assertEqual(len(status_draws), 1)

    def test_rssi_change_on_settings_does_not_redraw_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles
            rssi_values = [-50, -61, -72, -80]
            settings_draws = []
            real_settings = ui.draw_settings
            taps = {"n": 0}

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] != 1 or not tiles_holder:
                    return None
                tile = tiles_holder[0][-1]
                return (
                    tile.bounds[0] + tile.bounds[2] // 2,
                    tile.bounds[1] + tile.bounds[3] // 2,
                )

            def fake_status():
                rssi = rssi_values[0]
                if len(rssi_values) > 1:
                    rssi_values.pop(0)
                return True, rssi, "example"

            def capture_settings(spi, dc, cs, lines, panel=None):
                settings_draws.append(True)
                return real_settings(spi, dc, cs, lines, panel=panel)

            with mock.patch.object(main, "wifi_status", side_effect=fake_status):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                            with mock.patch.object(ui, "draw_settings", side_effect=capture_settings):
                                main.hold_connected(
                                    tmp, GATEWAY, "panel-code",
                                    hw=_hw(panel), loops=3, sleeper=lambda _ms: None)
            self.assertEqual(settings_draws, [True])

    def test_update_tap_highlights_checking_before_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles
            taps = {"n": 0}
            order = []
            real_highlight = ui.highlight_settings_button

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if not tiles_holder:
                    return None
                if taps["n"] == 1:
                    tile = tiles_holder[0][-1]
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                if taps["n"] == 2:
                    box = ui.settings_update_bounds()
                    return (box[0] + 8, box[1] + 8)
                return None

            def capture_highlight(spi, dc, cs, which, label=None, panel=None):
                order.append(("highlight", which, label))
                return real_highlight(
                    spi, dc, cs, which, label=label, panel=panel)

            def fake_update(root, paint=None):
                del root, paint
                order.append(("update",))
                return ["Up to date"]

            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                            with mock.patch.object(
                                    ui, "highlight_settings_button",
                                    side_effect=capture_highlight):
                                main.hold_connected(
                                    tmp, GATEWAY, "panel-code",
                                    hw=_hw(panel), loops=2, sleeper=lambda _ms: None,
                                    on_update=fake_update)
            self.assertEqual(order[0], ("highlight", "update", "Checking..."))
            self.assertEqual(order[1], ("update",))

    def test_back_tap_highlights_before_show_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles
            taps = {"n": 0}
            order = []
            real_highlight = ui.highlight_settings_button
            real_grid = ui.draw_grid

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if not tiles_holder:
                    return None
                if taps["n"] == 1:
                    tile = tiles_holder[0][-1]
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                if taps["n"] == 2:
                    box = ui.settings_back_bounds()
                    return (box[0] + 8, box[1] + 8)
                return None

            def capture_highlight(spi, dc, cs, which, label=None, panel=None):
                order.append(("highlight", which, label))
                return real_highlight(
                    spi, dc, cs, which, label=label, panel=panel)

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                if taps["n"] >= 2:
                    order.append(("grid", full))
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                            with mock.patch.object(
                                    ui, "highlight_settings_button",
                                    side_effect=capture_highlight):
                                with mock.patch.object(
                                        ui, "draw_grid", side_effect=capture_grid):
                                    main.hold_connected(
                                        tmp, GATEWAY, "panel-code",
                                        hw=_hw(panel), loops=2, sleeper=lambda _ms: None)
            self.assertEqual(order[0], ("highlight", "back", None))
            self.assertEqual(order[1], ("grid", True))

    def test_wifi_status_is_not_polled_every_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            calls = []

            def fake_status():
                calls.append(True)
                return True, -60, "example"

            with mock.patch.object(main, "wifi_status", side_effect=fake_status):
                with mock.patch.object(main, "poll_tap", return_value=None):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        main.hold_connected(
                            tmp, GATEWAY, "panel-code",
                            hw=_hw(panel), loops=5, sleeper=lambda _ms: None)
            self.assertEqual(len(calls), 2)

    def test_lights_tile_opens_grid_toggles_and_returns(self):
        lights_payload = [
            {"id": "kitchen", "label": "Kitchen", "on": False, "available": True},
            {"id": "hall", "label": "Hall", "on": True, "available": True},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            home_holder = []
            lights_holder = []
            real_make = ui.make_tiles
            real_lights = ui.make_light_tiles

            def capture_home(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home_holder.append(tiles)
                return tiles

            def capture_lights(*args, **kwargs):
                tiles = real_lights(*args, **kwargs)
                lights_holder.append(tiles)
                return tiles

            taps = {"n": 0}

            def center(tile):
                return (
                    tile.bounds[0] + tile.bounds[2] // 2,
                    tile.bounds[1] + tile.bounds[3] // 2,
                )

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] == 1 and home_holder:
                    return center(home_holder[0][0])
                if taps["n"] == 2 and lights_holder:
                    return center(lights_holder[-1][0])
                if taps["n"] == 3 and lights_holder:
                    return center(lights_holder[-1][7])
                return None

            views = []
            real_grid = ui.draw_grid

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                views.append([tile.label for tile in tiles])
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            drawn = []
            real_draw_tiles = ui.draw_tiles

            def capture_draw_tiles(spi, dc, cs, tiles, panel=None, only_dirty=True):
                dirty = [tile.index for tile in tiles if tile.dirty]
                result = real_draw_tiles(
                    spi, dc, cs, tiles, panel=panel, only_dirty=only_dirty)
                drawn.append((list(result), dirty, len(tiles)))
                return result

            toggled = []
            drawn_before_toggle = []

            def fake_toggle(gateway, code, light_id, want_on=None, poster=None,
                            session=None):
                del gateway, poster
                drawn_before_toggle.append(list(drawn))
                toggled.append((code, light_id, want_on, session))
                return {
                    "id": light_id, "label": "Kitchen",
                    "on": True, "available": True,
                }

            class _Session:
                def __init__(self):
                    self.closed = 0

                def close(self):
                    self.closed += 1

            session = _Session()
            lights_mod = main._lights()
            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_home):
                            with mock.patch.object(
                                    ui, "make_light_tiles", side_effect=capture_lights):
                                with mock.patch.object(
                                        ui, "draw_grid", side_effect=capture_grid):
                                    with mock.patch.object(
                                            ui, "draw_tiles",
                                            side_effect=capture_draw_tiles):
                                        with mock.patch.object(
                                                lights_mod, "open_session",
                                                return_value=session):
                                            with mock.patch.object(
                                                    lights_mod, "fetch_lights",
                                                    return_value=list(lights_payload)):
                                                with mock.patch.object(
                                                        lights_mod, "toggle_light",
                                                        side_effect=fake_toggle):
                                                    main.hold_connected(
                                                        tmp, GATEWAY, "panel-code",
                                                        hw=_hw(panel), loops=3,
                                                        sleeper=lambda _ms: None)
            self.assertEqual(home_holder[0][0].label, "Lights")
            self.assertTrue(any(
                len(row) == 8 and row[0] == "Kitchen" and row[7] == "Back"
                for row in views))
            self.assertEqual(toggled, [("panel-code", "kitchen", True, session)])
            self.assertGreaterEqual(session.closed, 1)
            self.assertTrue(drawn_before_toggle)
            tap_draws = [
                item for item in drawn_before_toggle[0]
                if item[2] == 8 and item[0] == [0]
            ]
            self.assertTrue(tap_draws)
            self.assertEqual(views[-1][0], "Lights")
            self.assertEqual(views[-1][5], "Settings")

    def test_seven_lights_stay_on_one_page(self):
        payload = []
        names = ("Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Spare")
        index = 0
        while index < 7:
            payload.append({
                "id": "light-%d" % (index + 1),
                "label": names[index],
                "on": False,
                "available": True,
            })
            index += 1
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            home_holder = []
            real_make = ui.make_tiles

            def capture_home(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home_holder.append(tiles)
                return tiles

            taps = {"n": 0}

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] == 1 and home_holder:
                    tile = home_holder[0][0]
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                return None

            pages = []
            real_grid = ui.draw_grid

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                labels = [tile.label for tile in tiles]
                if labels and labels[-1] == "Back":
                    pages.append(labels)
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            lights_mod = main._lights()
            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_home):
                            with mock.patch.object(
                                    ui, "draw_grid", side_effect=capture_grid):
                                with mock.patch.object(
                                        lights_mod, "open_session",
                                        return_value=mock.Mock()):
                                    with mock.patch.object(
                                            lights_mod, "fetch_lights",
                                            return_value=list(payload)):
                                        main.hold_connected(
                                            tmp, GATEWAY, "panel-code",
                                            hw=_hw(panel), loops=1,
                                            sleeper=lambda _ms: None)
            self.assertEqual(
                pages[-1],
                ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Spare", "Back"])
            self.assertNotIn("Next", pages[-1])
            self.assertNotIn("Prev", pages[-1])

    def test_eight_lights_page_next_and_prev(self):
        payload = []
        names = (
            "Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Spare", "Eight",
        )
        index = 0
        while index < 8:
            payload.append({
                "id": "light-%d" % (index + 1),
                "label": names[index],
                "on": False,
                "available": True,
            })
            index += 1
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            home_holder = []
            lights_holder = []
            real_make = ui.make_tiles
            real_lights = ui.make_light_tiles

            def capture_home(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                home_holder.append(tiles)
                return tiles

            def capture_lights(*args, **kwargs):
                tiles = real_lights(*args, **kwargs)
                lights_holder.append(tiles)
                return tiles

            taps = {"n": 0}

            def center(tile):
                return (
                    tile.bounds[0] + tile.bounds[2] // 2,
                    tile.bounds[1] + tile.bounds[3] // 2,
                )

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] == 1 and home_holder:
                    return center(home_holder[0][0])
                if taps["n"] == 2 and lights_holder:
                    return center(lights_holder[-1][6])
                if taps["n"] == 3 and lights_holder:
                    return center(lights_holder[-1][6])
                return None

            pages = []
            real_grid = ui.draw_grid

            def capture_grid(spi, dc, cs, tiles, snapshot, panel=None, full=True):
                labels = [tile.label for tile in tiles]
                if labels and labels[-1] == "Back":
                    pages.append(labels)
                return real_grid(
                    spi, dc, cs, tiles, snapshot, panel=panel, full=full)

            lights_mod = main._lights()
            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_home):
                            with mock.patch.object(
                                    ui, "make_light_tiles", side_effect=capture_lights):
                                with mock.patch.object(
                                        ui, "draw_grid", side_effect=capture_grid):
                                    with mock.patch.object(
                                            lights_mod, "open_session",
                                            return_value=mock.Mock()):
                                        with mock.patch.object(
                                                lights_mod, "fetch_lights",
                                                return_value=list(payload)):
                                            main.hold_connected(
                                                tmp, GATEWAY, "panel-code",
                                                hw=_hw(panel), loops=3,
                                                sleeper=lambda _ms: None)
            self.assertIn(
                ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Next", "Back"],
                pages)
            self.assertIn(
                ["Spare", "Eight", "", "", "", "", "Prev", "Back"], pages)
            self.assertEqual(
                pages[-1],
                ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Next", "Back"])

    def test_active_loop_skips_imu_adc_and_gauge(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            clock = {"now": 1000}
            calls = {"imu_open": 0, "imu": 0, "light": 0, "gauge": 0}

            def ticks():
                return clock["now"]

            def sleeper(_ms):
                clock["now"] += config.LOOP_MS

            def count_open():
                calls["imu_open"] += 1
                return None

            def count_imu(_i2c):
                calls["imu"] += 1
                return None

            def count_light():
                calls["light"] += 1
                return 1000

            def count_gauge():
                calls["gauge"] += 1
                return None

            with mock.patch.object(main, "_ticks_ms", side_effect=ticks):
                with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                    with mock.patch.object(main, "poll_tap", return_value=None):
                        with mock.patch.object(main, "clock_synced", return_value=True):
                            with mock.patch.object(main, "_open_imu", side_effect=count_open):
                                with mock.patch.object(main, "_imu_sample", side_effect=count_imu):
                                    with mock.patch.object(main, "_light_raw", side_effect=count_light):
                                        with mock.patch.object(main, "read_battery", side_effect=count_gauge):
                                            main.hold_connected(
                                                tmp, GATEWAY, "panel-code",
                                                hw=_hw(panel), loops=3,
                                                sleeper=sleeper)
            self.assertEqual(calls["imu_open"], 0)
            self.assertEqual(calls["imu"], 0)
            self.assertEqual(calls["light"], 0)
            self.assertEqual(calls["gauge"], 1)

    def test_active_tap_is_never_swallowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles
            taps = {"n": 0}

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if taps["n"] != 1 or not tiles_holder:
                    return None
                tile = tiles_holder[0][1]
                return (
                    tile.bounds[0] + tile.bounds[2] // 2,
                    tile.bounds[1] + tile.bounds[3] // 2,
                )

            with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                    with mock.patch.object(main, "clock_synced", return_value=True):
                        with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                            main.hold_connected(
                                tmp, GATEWAY, "panel-code",
                                hw=_hw(panel), loops=1, sleeper=lambda _ms: None)
            self.assertTrue(tiles_holder)
            tile = tiles_holder[0][1]
            self.assertFalse(ui.is_settings_tile(tile))
            self.assertFalse(ui.is_lights_tile(tile))
            self.assertTrue(tile.on)

    def test_adjust_row_tap_changes_value_and_redraws_one_row(self):
        settings_mod = main._settings()
        settings_mod.reset_defaults()
        with tempfile.TemporaryDirectory() as tmp:
            _write_wifi(tmp, WIFI)
            panel = _Panel()
            tiles_holder = []
            real_make = ui.make_tiles
            taps = {"n": 0}
            row_draws = []
            full_draws = []
            real_row = ui.draw_adjust_row
            real_adjust = ui.draw_adjust

            def capture_tiles(*args, **kwargs):
                tiles = real_make(*args, **kwargs)
                tiles_holder.append(tiles)
                return tiles

            def fake_tap(hw, pad, coeff, now_ms=None):
                del hw, pad, coeff, now_ms
                taps["n"] += 1
                if not tiles_holder:
                    return None
                if taps["n"] == 1:
                    tile = tiles_holder[0][-1]
                    return (
                        tile.bounds[0] + tile.bounds[2] // 2,
                        tile.bounds[1] + tile.bounds[3] // 2,
                    )
                if taps["n"] == 2:
                    box = ui.settings_adjust_bounds()
                    return (box[0] + 8, box[1] + 8)
                if taps["n"] == 3:
                    box = ui.adjust_plus_bounds(0)
                    return (box[0] + 8, box[1] + 8)
                return None

            def capture_row(spi, dc, cs, index, label, value, panel=None, hot=None):
                row_draws.append((index, label, value, hot))
                return real_row(
                    spi, dc, cs, index, label, value, panel=panel, hot=hot)

            def capture_adjust(spi, dc, cs, rows, panel=None, confirm=False):
                full_draws.append(list(rows))
                return real_adjust(
                    spi, dc, cs, rows, panel=panel, confirm=confirm)

            before = config.DOCK_DIM_S
            try:
                with mock.patch.object(main, "wifi_status", return_value=(True, -60, "example")):
                    with mock.patch.object(main, "poll_tap", side_effect=fake_tap):
                        with mock.patch.object(main, "clock_synced", return_value=True):
                            with mock.patch.object(ui, "make_tiles", side_effect=capture_tiles):
                                with mock.patch.object(ui, "draw_adjust_row", side_effect=capture_row):
                                    with mock.patch.object(ui, "draw_adjust", side_effect=capture_adjust):
                                        main.hold_connected(
                                            tmp, GATEWAY, "panel-code",
                                            hw=_hw(panel), loops=3,
                                            sleeper=lambda _ms: None)
                self.assertEqual(config.DOCK_DIM_S, before + settings_mod.spec("DOCK_DIM_S")["step"])
                self.assertEqual(len(full_draws), 1)
                changed = [item for item in row_draws if item[3] == "plus"]
                self.assertEqual(len(changed), 1)
                self.assertEqual(changed[0][0], 0)
                self.assertIn(str(config.DOCK_DIM_S), changed[0][2])
            finally:
                settings_mod.reset_defaults()


if __name__ == "__main__":
    unittest.main()
