"""Waveshare landscape default calibration and calib.json loading."""

import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import touch
from firmware import config


class _Map:
    def __init__(self, files):
        self.files = files
        self.opened = []

    def __call__(self, path, mode="r"):
        del mode
        self.opened.append(path)
        if path not in self.files:
            raise OSError("missing")
        return io.StringIO(self.files[path])


class TouchTests(unittest.TestCase):
    def test_default_coeff_maps_waveshare_landscape_corners(self):
        coeff = touch.default_coeff()
        self.assertEqual(
            coeff,
            (
                0.0,
                config.SCREEN_W / 3270.0,
                -430.0 * config.SCREEN_W / 3270.0,
                -config.SCREEN_H / 3270.0,
                0.0,
                config.SCREEN_H + 430.0 * config.SCREEN_H / 3270.0,
            ),
        )
        self.assertEqual(touch.map_point(coeff, 3700, 430), (0, 0))
        self.assertEqual(touch.map_point(coeff, 3700, 3700), (479, 0))
        self.assertEqual(touch.map_point(coeff, 430, 430), (0, 319))
        self.assertEqual(touch.map_point(coeff, 430, 3700), (479, 319))

    def test_load_cal_prefers_calib_json(self):
        opener = _Map({
            "calib.json": '{"coeff": [1, 0, 0, 0, 1, 0]}',
            config.TOUCH_CAL_PATH: '{"coeff": [2, 0, 0, 0, 2, 0]}',
        })
        coeff = touch.load_cal(opener=opener)
        self.assertEqual(coeff, (1.0, 0.0, 0.0, 0.0, 1.0, 0.0))
        self.assertEqual(opener.opened[0], "calib.json")

    def test_load_cal_falls_back_to_touch_cal_path(self):
        opener = _Map({
            config.TOUCH_CAL_PATH: '{"coeff": [2, 0, 0, 0, 2, 0]}',
        })
        coeff = touch.load_cal(opener=opener)
        self.assertEqual(coeff, (2.0, 0.0, 0.0, 0.0, 2.0, 0.0))
        self.assertEqual(opener.opened, ["calib.json", config.TOUCH_CAL_PATH])

    def test_load_cal_missing_files_use_default(self):
        opener = _Map({})
        coeff = touch.load_cal(opener=opener)
        self.assertEqual(coeff, touch.default_coeff())
        self.assertEqual(opener.opened, ["calib.json", config.TOUCH_CAL_PATH])

    def test_default_debounce_needs_two_samples(self):
        self.assertEqual(config.TOUCH_DEBOUNCE_MS, 15)
        self.assertEqual(config.LOOP_MS, 10)
        pad = touch.TouchPad()
        self.assertFalse(pad.feed(200, 0))
        self.assertFalse(pad.feed(200, 10))
        self.assertTrue(pad.feed(200, 20))
        self.assertFalse(pad.feed(200, 30))
        pad.feed(None, 40)
        self.assertFalse(pad.feed(200, 50))

    def test_read_shared_skips_spi_when_irq_is_high(self):
        class _Irq:
            def value(self, new=None):
                del new
                return 1

        class _Spi:
            def __init__(self):
                self.inits = 0

            def init(self, baudrate=None, **_kwargs):
                del baudrate
                self.inits += 1

        spi = _Spi()
        self.assertIsNone(touch.read_shared(spi, None, None, irq=_Irq()))
        self.assertEqual(spi.inits, 0)

    def test_load_cal_explicit_path_skips_calib_json(self):
        opener = _Map({
            "calib.json": '{"coeff": [1, 0, 0, 0, 1, 0]}',
            "other.json": '{"coeff": [3, 0, 0, 0, 3, 0]}',
        })
        coeff = touch.load_cal(path="other.json", opener=opener)
        self.assertEqual(coeff, (3.0, 0.0, 0.0, 0.0, 3.0, 0.0))
        self.assertEqual(opener.opened, ["other.json"])


if __name__ == "__main__":
    unittest.main()
