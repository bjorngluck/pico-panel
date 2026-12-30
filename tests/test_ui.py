"""Tile grid layout, hit tests, status text, and flash listing for ui.py."""

import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import ui
from firmware import config


GATEWAY = "https://gateway.example.com:10444"


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _fits(bounds, screen_w, screen_h):
    x, y, w, h = bounds
    if w <= 0 or h <= 0:
        return False
    if x < 0 or y < 0:
        return False
    return x + w <= screen_w and y + h <= screen_h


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

    def blit(self, spi, dc, cs, x, y, buf, width, height):
        del spi, dc, cs, buf
        self.blits.append((x, y, width, height))

    def fill_screen(self, spi, dc, cs):
        del spi, dc, cs
        self.blits.append((0, 0, config.SCREEN_W, config.SCREEN_H))

    def fill_rect(self, spi, dc, cs, x, y, width, height, color=0):
        del spi, dc, cs, color
        self.blits.append((x, y, width, height))


def _assert_grid(test, cols, rows):
    bounds = ui.grid_bounds(
        cols, rows, config.SCREEN_W, config.SCREEN_H,
        config.STATUS_BAR_H, config.TILE_PAD, config.TILE_GAP)
    test.assertEqual(len(bounds), cols * rows)
    for item in bounds:
        test.assertTrue(_fits(item, config.SCREEN_W, config.SCREEN_H), item)
        test.assertGreaterEqual(item[1], config.STATUS_BAR_H)
    i = 0
    while i < len(bounds):
        j = i + 1
        while j < len(bounds):
            test.assertFalse(_overlap(bounds[i], bounds[j]), (bounds[i], bounds[j]))
            j += 1
        i += 1
    return bounds


class UiTests(unittest.TestCase):
    def test_grid_3x2_fits_without_overlap(self):
        bounds = _assert_grid(self, 3, 2)
        self.assertEqual(len(bounds), 6)
        tiles = ui.make_tiles(3, 2)
        self.assertEqual(len(tiles), 6)
        self.assertEqual(tiles[0].label, "Lights")
        self.assertTrue(ui.is_lights_tile(tiles[0]))
        self.assertEqual(tiles[1].label, "Tile 2")
        self.assertEqual(tiles[3].label, "Alarm")
        self.assertTrue(ui.is_alarm_tile(tiles[3]))
        self.assertEqual(tiles[5].label, "Settings")
        self.assertTrue(ui.is_settings_tile(tiles[5]))
        self.assertFalse(ui.is_settings_tile(tiles[0]))
        self.assertFalse(tiles[0].on)
        self.assertTrue(tiles[0].dirty)

    def test_grid_4x2_and_4x3_fit_without_overlap(self):
        _assert_grid(self, 4, 2)
        _assert_grid(self, 4, 3)

    def test_tile_tap_toggles_and_redraws_only_dirty(self):
        tiles = ui.make_tiles(3, 2)
        panel = _Panel()
        spi = dc = cs = None
        for tile in tiles:
            tile.dirty = False
        target = tiles[2]
        x = target.bounds[0] + target.bounds[2] // 2
        y = target.bounds[1] + target.bounds[3] // 2
        hit = ui.tap_tile(tiles, x, y)
        self.assertIs(hit, target)
        self.assertTrue(target.on)
        self.assertTrue(target.dirty)
        dirty = [tile.index for tile in tiles if tile.dirty]
        self.assertEqual(dirty, [2])
        drawn = ui.draw_tiles(spi, dc, cs, tiles, panel=panel, only_dirty=True)
        self.assertEqual(drawn, [2])
        self.assertFalse(target.dirty)
        self.assertTrue(panel.blits)
        tx, ty, tw, th = target.bounds
        for bx, by, bw, bh in panel.blits:
            self.assertGreaterEqual(bx, tx)
            self.assertGreaterEqual(by, ty)
            self.assertLessEqual(bx + bw, tx + tw)
            self.assertLessEqual(by + bh, ty + th)
        miss = ui.tap_tile(tiles, 0, 0)
        self.assertIsNone(miss)
        hit = ui.tap_tile(tiles, x, y)
        self.assertFalse(hit.on)

    def test_settings_tile_does_not_toggle(self):
        tiles = ui.make_tiles(3, 2)
        settings = tiles[-1]
        self.assertEqual(settings.label, "Settings")
        self.assertTrue(ui.is_settings_tile(settings))
        x = settings.bounds[0] + settings.bounds[2] // 2
        y = settings.bounds[1] + settings.bounds[3] // 2
        hit = ui.tap_tile(tiles, x, y)
        self.assertIs(hit, settings)
        self.assertFalse(settings.on)
        lights = tiles[0]
        lx = lights.bounds[0] + lights.bounds[2] // 2
        ly = lights.bounds[1] + lights.bounds[3] // 2
        hit = ui.tap_tile(tiles, lx, ly)
        self.assertIs(hit, lights)
        self.assertFalse(lights.on)
        self.assertFalse(hasattr(ui, "hit_set") and ui.hit_set(4, 4))
        self.assertFalse(hasattr(ui, "set_button_bounds"))

    def test_lights_grid_simple_and_paged(self):
        two = [
            {"id": "kitchen", "label": "Kitchen", "on": True, "available": True},
            {"id": "hall", "label": "Hall", "on": False, "available": False},
        ]
        tiles = ui.make_light_tiles(two)
        self.assertEqual(len(tiles), 8)
        self.assertEqual(tiles[0].label, "Kitchen")
        self.assertTrue(tiles[0].on)
        self.assertEqual(tiles[1].label, "Hall")
        self.assertFalse(tiles[1].available)
        self.assertEqual(tiles[2].label, "")
        self.assertTrue(ui.is_blank_tile(tiles[2]))
        self.assertEqual(tiles[7].label, "Back")
        self.assertTrue(ui.is_back_tile(tiles[7]))
        self.assertFalse(any(ui.is_page_tile(tile) for tile in tiles))
        six = []
        names6 = ("Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan")
        index = 0
        while index < 6:
            six.append({
                "id": "light-%d" % (index + 1),
                "label": names6[index],
                "on": False,
                "available": True,
            })
            index += 1
        six_tiles = ui.make_light_tiles(six)
        self.assertEqual(
            [tile.label for tile in six_tiles],
            ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "", "Back"])
        self.assertFalse(any(ui.is_page_tile(tile) for tile in six_tiles))
        seven = list(six) + [{
            "id": "light-7", "label": "Spare", "on": True, "available": True,
        }]
        seven_tiles = ui.make_light_tiles(seven)
        self.assertEqual(
            [tile.label for tile in seven_tiles],
            ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Spare", "Back"])
        self.assertFalse(any(ui.is_page_tile(tile) for tile in seven_tiles))
        self.assertEqual(ui.lights_page_count(7), 1)
        eight = list(seven) + [{
            "id": "light-8", "label": "Eight", "on": False, "available": True,
        }]
        page0 = ui.make_light_tiles(eight, page=0)
        self.assertEqual(
            [tile.label for tile in page0],
            ["Kitchen", "Hall", "Porch", "Desk", "Lamp", "Fan", "Next", "Back"])
        self.assertEqual(page0[6].action, "next")
        page1 = ui.make_light_tiles(eight, page=1)
        self.assertEqual(
            [tile.label for tile in page1],
            ["Spare", "Eight", "", "", "", "", "Prev", "Back"])
        self.assertEqual(page1[6].action, "prev")
        self.assertEqual(ui.next_lights_page(0, 8, "next"), 1)
        self.assertEqual(ui.next_lights_page(1, 8, "prev"), 0)
        thirteen = list(eight)
        index = 9
        while index <= 13:
            thirteen.append({
                "id": "light-%d" % index,
                "label": "L%d" % index,
                "on": False,
                "available": True,
            })
            index += 1
        self.assertEqual(ui.lights_page_count(13), 3)
        last = ui.make_light_tiles(thirteen, page=2)
        self.assertEqual(last[6].label, "Next")
        self.assertEqual(ui.next_lights_page(2, 13, "next"), 0)

    def test_wrap_label_one_two_three_words_and_overlong(self):
        char_w = 12
        self.assertEqual(ui.wrap_label("Kitchen", 96, char_w), ["Kitchen"])
        self.assertEqual(ui.wrap_label("Living room", 96, char_w), ["Living", "room"])
        self.assertEqual(
            ui.wrap_label("Front porch light", 132, char_w),
            ["Front porch", "light"])
        overlong = ui.wrap_label("Supercalifragilistic", 96, char_w)
        self.assertEqual(len(overlong), 1)
        self.assertTrue(overlong[0].endswith("..."))
        self.assertLessEqual(len(overlong[0]) * char_w, 96)
        lines, scale = ui.fit_tile_label("Living room", 102)
        self.assertEqual(scale, 2)
        self.assertEqual(lines, ["Living", "room"])
        short, short_scale = ui.fit_tile_label("Kitchen", 102)
        self.assertEqual(short_scale, 2)
        self.assertEqual(short, ["Kitchen"])

    def test_adjust_rows_are_tall_and_do_not_overlap_nav(self):
        self.assertGreaterEqual(config.SETTINGS_ROW_H, 48)
        self.assertGreaterEqual(config.SETTINGS_BTN_H, 48)
        self.assertGreaterEqual(config.SETTINGS_NAV_H, 48)
        last = ui.adjust_row_bounds(config.SETTINGS_ROWS - 1)
        nav = ui.adjust_nav_bounds("prev")
        reset = ui.adjust_nav_bounds("reset")
        back = ui.adjust_nav_bounds("back")
        self.assertLessEqual(last[1] + last[3], nav[1])
        self.assertLessEqual(nav[1] + nav[3], config.SCREEN_H)
        self.assertFalse(_overlap(reset, back))
        minus = ui.adjust_minus_bounds(0)
        plus = ui.adjust_plus_bounds(0)
        self.assertGreaterEqual(minus[3], 48)
        self.assertGreaterEqual(plus[3], 48)
        self.assertGreaterEqual(minus[2], 56)
        self.assertGreaterEqual(plus[2], 56)

    def test_settings_update_and_back_hits(self):
        update = ui.settings_update_bounds()
        back = ui.settings_back_bounds()
        self.assertEqual(update, (20, 156, config.SCREEN_W - 40, 84))
        self.assertEqual(back, (20, config.SCREEN_H - 60, 180, 48))
        self.assertTrue(ui.hit_settings_update(
            update[0] + 8, update[1] + 8))
        self.assertTrue(ui.hit_settings_back(back[0] + 8, back[1] + 8))
        self.assertFalse(ui.hit_settings_update(back[0] + 8, back[1] + 8))
        self.assertFalse(ui.hit_settings_back(update[0] + 8, update[1] + 8))
        self.assertFalse(ui.hit_settings_back(4, 4))
        self.assertGreaterEqual(update[1], config.STATUS_BAR_H)
        self.assertGreaterEqual(update[3], 36)
        self.assertGreaterEqual(back[3], 48)
        self.assertLessEqual(update[1] + update[3], back[1])
        self.assertLessEqual(back[1] + back[3], config.SCREEN_H)

    def test_highlight_settings_button_redraws_one_button(self):
        class _Capture:
            def __init__(self):
                self.blits = []

            def blit(self, spi, dc, cs, x, y, buf, width, height):
                del spi, dc, cs
                self.blits.append((x, y, width, height, bytes(buf[:2])))

        spi = dc = cs = None
        hi = (ui.ON_BORDER >> 8) & 0xFF
        lo = ui.ON_BORDER & 0xFF
        panel = _Capture()
        ui.highlight_settings_button(
            spi, dc, cs, "update", label="Checking...", panel=panel)
        box = ui.settings_update_bounds()
        self.assertTrue(panel.blits)
        for x, y, width, height, pixel in panel.blits:
            self.assertGreaterEqual(x, box[0])
            self.assertGreaterEqual(y, box[1])
            self.assertLessEqual(x + width, box[0] + box[2])
            self.assertLessEqual(y + height, box[1] + box[3])
            self.assertEqual(pixel, bytes((hi, lo)))
        panel.blits[:] = []
        ui.highlight_settings_button(spi, dc, cs, "back", panel=panel)
        box = ui.settings_back_bounds()
        self.assertTrue(panel.blits)
        for x, y, width, height, pixel in panel.blits:
            self.assertGreaterEqual(x, box[0])
            self.assertGreaterEqual(y, box[1])
            self.assertLessEqual(x + width, box[0] + box[2])
            self.assertLessEqual(y + height, box[1] + box[3])
            self.assertEqual(pixel, bytes((hi, lo)))
        panel.blits[:] = []
        ui.highlight_settings_button(spi, dc, cs, "other", panel=panel)
        self.assertEqual(panel.blits, [])
        lines = ui.settings_lines("3", "example", True, GATEWAY, 3.84, 80)
        self.assertEqual(lines[0], "Settings")
        self.assertIn("version 3", lines)
        self.assertIn(GATEWAY, lines)
        self.assertIn("192.0.2.10", ui.settings_lines(
            "3", "example", True, "https://192.0.2.10:10444", 3.84, 80)[3])

    def test_status_clock_with_and_without_ntp(self):
        stamp = (2026, 12, 29, 18, 19, 0, 1, 363)
        self.assertEqual(ui.format_clock(stamp, synced=True), "29 Dec 18:19")
        self.assertEqual(ui.format_clock(stamp, synced=False), "--:--")
        self.assertEqual(ui.format_clock(None, synced=False), "--:--")
        unsynced = ui.status_snapshot(stamp=stamp, synced=False)
        self.assertEqual(unsynced["clock"], "--:--")
        synced = ui.status_snapshot(stamp=stamp, synced=True)
        self.assertEqual(synced["clock"], "29 Dec 18:19")

    def test_status_battery_wifi_and_gateway(self):
        self.assertEqual(ui.format_battery(None), "--%")
        self.assertEqual(ui.format_battery(80.4), "80%")
        self.assertEqual(ui.format_wifi(False), "NoWiFi")
        self.assertEqual(ui.format_wifi(True, -50), "WiFi")
        self.assertEqual(ui.format_gateway(True), "GW")
        self.assertEqual(ui.format_gateway(False), "GW off")
        missing = ui.status_snapshot(
            stamp=(2026, 12, 29, 18, 19, 0, 1, 363),
            synced=True, wifi=False, gateway_ok=False, soc=None)
        self.assertEqual(missing["wifi"], "NoWiFi")
        self.assertEqual(missing["battery"], "--%")
        self.assertEqual(missing["gateway"], "GW off")
        present = ui.status_snapshot(
            stamp=(2026, 12, 29, 18, 19, 0, 1, 363),
            synced=True, wifi=True, rssi=-60, gateway_ok=True, soc=91)
        self.assertEqual(present["wifi"], "WiFi")
        self.assertEqual(present["battery"], "91%")
        self.assertEqual(present["gateway"], "GW")
        self.assertNotIn("set", present)

    def test_status_bar_scale1_layout_does_not_overlap(self):
        self.assertEqual(config.STATUS_BAR_H, 24)
        self.assertEqual(config.TILE_STATUS_H, config.STATUS_BAR_H)
        snapshot = ui.status_snapshot(
            stamp=(2026, 12, 29, 18, 19, 0, 1, 363),
            synced=True, wifi=True, rssi=-60, gateway_ok=True, soc=100)
        layout = ui.status_bar_layout(snapshot)
        self.assertEqual(layout["scale"], 1)
        self.assertEqual(layout["text_y"], (config.STATUS_BAR_H - 7) // 2)
        self.assertNotIn("menu", layout)
        clock, clock_x, clock_y, clock_color, clock_scale = layout["clock"]
        wifi, wifi_x, wifi_y, wifi_color, wifi_scale = layout["wifi"]
        battery, batt_x, batt_y, batt_color, batt_scale = layout["battery"]
        self.assertEqual(clock, "29 Dec 18:19")
        self.assertEqual(clock_x, 6)
        self.assertEqual(wifi, "WiFi")
        self.assertEqual(wifi_color, ui.ON_BORDER)
        self.assertEqual(battery, "100%")
        self.assertEqual(batt_color, ui.WHITE)
        warn = ui.status_snapshot(
            stamp=(2026, 12, 29, 18, 19, 0, 1, 363),
            synced=True, wifi=True, rssi=-40, gateway_ok=True,
            soc=100, low_batt=True)
        self.assertEqual(ui.status_bar_layout(warn)["battery"][3], ui.LOW_BATT)
        self.assertEqual(clock_scale, 1)
        self.assertEqual(wifi_scale, 1)
        self.assertEqual(batt_scale, 1)
        self.assertEqual(clock_y, layout["text_y"])
        self.assertEqual(wifi_y, layout["text_y"])
        self.assertEqual(batt_y, layout["text_y"])
        clock_box = (clock_x, clock_y, ui._text_width(clock, 1), 7)
        wifi_box = (wifi_x, wifi_y, ui._text_width(wifi, 1), 7)
        batt_box = (batt_x, batt_y, ui._text_width(battery, 1), 7)
        self.assertFalse(_overlap(clock_box, wifi_box))
        self.assertFalse(_overlap(wifi_box, batt_box))
        self.assertEqual(wifi_x + wifi_box[2] + 8, batt_x)
        self.assertEqual(batt_x + batt_box[2], config.SCREEN_W - 6)
        self.assertLessEqual(clock_box[0] + clock_box[2], wifi_x)
        down = ui.status_snapshot(
            stamp=(2026, 12, 29, 18, 19, 0, 1, 363),
            synced=False, wifi=False, soc=None)
        down_layout = ui.status_bar_layout(down)
        self.assertEqual(down_layout["clock"][0], "--:--")
        self.assertEqual(down_layout["wifi"][0], "NoWiFi")
        self.assertEqual(down_layout["wifi"][3], ui.MUTED_TEXT)
        self.assertEqual(down_layout["battery"][0], "--%")
        down_wifi = down_layout["wifi"]
        down_batt = down_layout["battery"]
        down_clock = down_layout["clock"]
        down_clock_box = (
            down_clock[1], down_clock[2], ui._text_width(down_clock[0], 1), 7)
        down_wifi_box = (
            down_wifi[1], down_wifi[2], ui._text_width(down_wifi[0], 1), 7)
        down_batt_box = (
            down_batt[1], down_batt[2], ui._text_width(down_batt[0], 1), 7)
        self.assertFalse(_overlap(down_clock_box, down_wifi_box))
        self.assertFalse(_overlap(down_wifi_box, down_batt_box))
        self.assertLessEqual(down_clock_box[0] + down_clock_box[2], down_wifi[1])

    def test_flash_dry_run_lists_ui(self):
        script = os.path.join(ROOT, "flash.sh")
        out = subprocess.check_output(
            [script, "--dry-run"], cwd=ROOT, text=True)
        self.assertIn("firmware/ui.py -> ui.py", out)
        self.assertIn("firmware/ui.py", out)


if __name__ == "__main__":
    unittest.main()
