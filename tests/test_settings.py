"""On-panel settings registry, persistence, and brightness mapping."""

import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import config
import settings
import ui
import update
from firmware import backlight


REQUIRED = (
    "DOCK_DIM_S",
    "DOCK_DIM_PCT",
    "DOCK_OFF_S",
    "DOCK_WIFI_ALWAYS_ON",
    "BATT_DIM_S",
    "BATT_DIM_PCT",
    "BATT_OFF_S",
    "BATT_WIFI_OFF_GRACE_S",
    "BATT_WIFI_WAKE_MIN",
    "AUTO_BRIGHTNESS",
    "AUTO_GAIN",
    "ACTIVE_PCT",
    "BL_MIN",
    "WAKE_ON_TOUCH",
    "WAKE_ON_MOTION",
    "WAKE_ON_DOCK",
    "SWALLOW_WAKE_TAP",
    "LOW_BATT_CHIRP",
    "VOLT_WARN_V",
    "VOLT_CLEAR_V",
    "VOLT_SHUTDOWN_V",
    "VOLT_WAKE_V",
    "VOLT_WINDOW",
    "VOLT_SLEEP_MS",
)


class SettingsRegistryTests(unittest.TestCase):
    def setUp(self):
        settings.reset_defaults()

    def tearDown(self):
        settings.reset_defaults()

    def test_registry_covers_power_brightness_wake_and_battery(self):
        names = [item["name"] for item in settings.REGISTRY]
        for name in REQUIRED:
            self.assertIn(name, names)
            self.assertTrue(hasattr(config, name), name)
            item = settings.spec(name)
            self.assertTrue(item["label"])
            self.assertIn("unit", item)
            self.assertLessEqual(item["min"], item["max"])
            self.assertGreater(item["step"], 0)
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("settings.py", update.SCRIPTS)

    def test_step_clamps_and_toggles(self):
        settings.apply_value("DOCK_DIM_S", settings.spec("DOCK_DIM_S")["min"])
        settings.step_value("DOCK_DIM_S", -1)
        self.assertEqual(config.DOCK_DIM_S, settings.spec("DOCK_DIM_S")["min"])
        settings.apply_value("DOCK_DIM_S", settings.spec("DOCK_DIM_S")["max"])
        settings.step_value("DOCK_DIM_S", 1)
        self.assertEqual(config.DOCK_DIM_S, settings.spec("DOCK_DIM_S")["max"])
        settings.reset_defaults()
        before = config.DOCK_DIM_S
        settings.step_value("DOCK_DIM_S", 1)
        self.assertEqual(config.DOCK_DIM_S, before + settings.spec("DOCK_DIM_S")["step"])
        settings.step_value("AUTO_BRIGHTNESS", 1)
        self.assertFalse(config.AUTO_BRIGHTNESS)
        settings.step_value("AUTO_BRIGHTNESS", -1)
        self.assertTrue(config.AUTO_BRIGHTNESS)
        self.assertFalse(settings.apply_value("DOCK_DIM_S", 9999))
        self.assertEqual(config.DOCK_DIM_S, settings.DEFAULTS["DOCK_DIM_S"])
        self.assertFalse(settings.apply_value("VOLT_WARN_V", "nope"))
        self.assertEqual(config.VOLT_WARN_V, settings.DEFAULTS["VOLT_WARN_V"])

    def test_persistence_round_trip_and_bad_file_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings.step_value("DOCK_DIM_S", 1)
            settings.step_value("AUTO_GAIN", 1)
            saved = config.DOCK_DIM_S
            gain = config.AUTO_GAIN
            self.assertTrue(settings.save(tmp))
            path = os.path.join(tmp, "settings.json")
            self.assertTrue(os.path.isfile(path))
            self.assertFalse(os.path.isfile(path + ".tmp"))
            settings.reset_defaults()
            self.assertEqual(config.DOCK_DIM_S, settings.DEFAULTS["DOCK_DIM_S"])
            self.assertTrue(settings.load(tmp))
            self.assertEqual(config.DOCK_DIM_S, saved)
            self.assertEqual(config.AUTO_GAIN, gain)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            self.assertFalse(settings.load(tmp))
            self.assertEqual(config.DOCK_DIM_S, settings.DEFAULTS["DOCK_DIM_S"])
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"DOCK_DIM_S": 9999, "AUTO_GAIN": 2}, handle)
            self.assertFalse(settings.load(tmp))
            self.assertEqual(config.DOCK_DIM_S, settings.DEFAULTS["DOCK_DIM_S"])
            self.assertEqual(config.AUTO_GAIN, 2)
            missing = os.path.join(tmp, "missing")
            os.makedirs(missing)
            settings.step_value("BATT_DIM_S", 1)
            self.assertFalse(settings.load(missing))
            self.assertEqual(config.BATT_DIM_S, settings.DEFAULTS["BATT_DIM_S"])

    def test_auto_gain_and_floor_raise_active_brightness(self):
        self.assertEqual(config.AUTO_GAIN, 2)
        self.assertEqual(config.BL_MIN, 16000)
        raw = 8000
        plain = int(raw) * int(config.BL_MAX) // int(config.ADC_FULL)
        mapped = backlight.map_light(raw)
        self.assertEqual(mapped, plain * config.AUTO_GAIN)
        self.assertGreater(mapped, plain)
        self.assertGreaterEqual(backlight.brightness(raw), config.BL_MIN)
        self.assertGreaterEqual(backlight.duty_for_pct(20), config.BL_MIN)

    def test_adjust_buttons_are_large_enough(self):
        minus = ui.adjust_minus_bounds(0)
        plus = ui.adjust_plus_bounds(0)
        self.assertGreaterEqual(minus[2], 56)
        self.assertGreaterEqual(minus[3], 40)
        self.assertGreaterEqual(plus[2], 56)
        self.assertGreaterEqual(plus[3], 40)
        self.assertEqual(ui.hit_adjust(minus[0] + 4, minus[1] + 4, 5), ("minus", 0))
        self.assertEqual(ui.hit_adjust(plus[0] + 4, plus[1] + 4, 5), ("plus", 0))
        adjust = ui.settings_adjust_bounds()
        back = ui.settings_back_bounds()
        self.assertTrue(ui.hit_settings_adjust(adjust[0] + 8, adjust[1] + 8))
        self.assertFalse(ui.hit_settings_back(adjust[0] + 8, adjust[1] + 8))
        self.assertLessEqual(back[0] + back[2], adjust[0])
        self.assertGreaterEqual(config.SETTINGS_ROWS, 4)
        self.assertLessEqual(config.SETTINGS_ROWS, 5)


if __name__ == "__main__":
    unittest.main()
