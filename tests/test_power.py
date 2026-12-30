"""Docked and battery power profiles, wake sources, and low-battery protect."""

import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import config
import power


def _ms(seconds):
    return seconds * config.MS_PER_S


class PowerProfileTests(unittest.TestCase):
    def test_docked_dim_off_and_wifi_stays_on(self):
        pwr = power.Power()
        now = 0
        actions = pwr.update(now, 0, True)
        self.assertEqual(actions["state"], power.ACTIVE)
        actions = pwr.update(now, _ms(config.DOCK_DIM_S), True)
        self.assertEqual(actions["state"], power.DIM)
        self.assertEqual(actions["duty_pct"], config.DOCK_DIM_PCT)
        self.assertEqual(actions["wifi"], "on")
        actions = pwr.update(now, _ms(config.DOCK_OFF_S), True)
        self.assertEqual(actions["state"], power.OFF)
        self.assertEqual(actions["display"], "sleep")
        self.assertEqual(actions["wifi"], "on")
        later = _ms(config.DOCK_OFF_S + config.BATT_WIFI_OFF_GRACE_S + 5)
        actions = pwr.update(later, later, True)
        self.assertEqual(actions["state"], power.OFF)
        self.assertEqual(actions["wifi"], "on")

    def test_battery_dim_off_and_wifi_grace(self):
        pwr = power.Power()
        actions = pwr.update(0, _ms(config.BATT_DIM_S), False)
        self.assertEqual(actions["state"], power.DIM)
        self.assertEqual(actions["duty_pct"], config.BATT_DIM_PCT)
        off_at = _ms(config.BATT_OFF_S)
        actions = pwr.update(off_at, off_at, False)
        self.assertEqual(actions["state"], power.OFF)
        self.assertEqual(actions["wifi"], "on")
        grace = off_at + _ms(config.BATT_WIFI_OFF_GRACE_S)
        actions = pwr.update(grace, grace, False)
        self.assertEqual(actions["state"], power.WIFI_OFF)
        self.assertEqual(actions["wifi"], "off")

    def test_off_zero_never_sleeps(self):
        pwr = power.Power()
        with mock.patch.object(config, "BATT_OFF_S", 0):
            idle = _ms(config.BATT_DIM_S + 500)
            actions = pwr.update(idle, idle, False)
        self.assertEqual(actions["state"], power.DIM)
        self.assertEqual(actions["display"], "on")

    def test_wifi_grace_minus_one_keeps_radio(self):
        pwr = power.Power()
        with mock.patch.object(config, "BATT_WIFI_OFF_GRACE_S", -1):
            off_at = _ms(config.BATT_OFF_S)
            pwr.update(off_at, off_at, False)
            later = off_at + _ms(120)
            actions = pwr.update(later, later, False)
        self.assertEqual(actions["state"], power.OFF)
        self.assertEqual(actions["wifi"], "on")

    def test_scheduled_wifi_wake_reports_then_off(self):
        pwr = power.Power()
        with mock.patch.object(config, "BATT_WIFI_WAKE_MIN", 1):
            off_at = _ms(config.BATT_OFF_S)
            pwr.update(off_at, off_at, False)
            grace = off_at + _ms(config.BATT_WIFI_OFF_GRACE_S)
            actions = pwr.update(grace, grace, False)
            self.assertEqual(actions["wifi"], "off")
            wake_at = grace + config.SEC_PER_MIN * config.MS_PER_S
            actions = pwr.update(wake_at, wake_at, False)
            self.assertTrue(actions["report"])
            self.assertEqual(actions["wifi"], "on")
            done = wake_at + _ms(config.BATT_WIFI_OFF_GRACE_S)
            actions = pwr.update(done, done, False)
            self.assertEqual(actions["wifi"], "off")
            self.assertFalse(actions["report"])

    def test_dock_wakes_from_off_and_undock_uses_battery(self):
        pwr = power.Power()
        off_at = _ms(config.BATT_OFF_S)
        pwr.update(off_at, off_at, False)
        self.assertEqual(pwr.state, power.OFF)
        actions = pwr.update(off_at + 1, off_at + 1, False)
        self.assertEqual(actions["state"], power.OFF)
        actions = pwr.update(off_at + 2, off_at + 2, True)
        self.assertEqual(actions["state"], power.ACTIVE)
        self.assertTrue(actions["wake"])
        pwr.update(off_at + 3, _ms(config.BATT_DIM_S), False)
        self.assertEqual(pwr.state, power.DIM)
        self.assertEqual(pwr.profile(False)["dim_s"], config.BATT_DIM_S)

    def test_wake_sources_and_swallow_tap(self):
        pwr = power.Power()
        idle = _ms(config.BATT_DIM_S)
        pwr.update(idle, idle, False)
        actions = pwr.update(idle + 1, idle + 1, False, touch=True)
        self.assertEqual(actions["state"], power.ACTIVE)
        self.assertTrue(actions["swallow_tap"])
        pwr.update(_ms(config.BATT_OFF_S), _ms(config.BATT_OFF_S), False)
        actions = pwr.update(
            _ms(config.BATT_OFF_S) + 1, _ms(config.BATT_OFF_S) + 1,
            False, motion=True)
        self.assertEqual(actions["state"], power.ACTIVE)
        self.assertTrue(actions["wake"])
        self.assertFalse(actions["swallow_tap"])

    def test_motion_from_off_needs_wake_on_motion(self):
        pwr = power.Power()
        off_at = _ms(config.BATT_OFF_S)
        pwr.update(off_at, off_at, False)
        with mock.patch.object(config, "WAKE_ON_MOTION", False):
            actions = pwr.update(off_at + 1, off_at + 1, False, motion=True)
        self.assertEqual(actions["state"], power.OFF)

    def test_low_battery_warn_and_protect(self):
        pwr = power.Power()
        actions = pwr.update(0, 0, False, warning=True, chirp=True)
        self.assertTrue(actions["low_batt"])
        self.assertTrue(actions["chirp"])
        actions = pwr.update(1, 0, False, warning=True, chirp=True)
        self.assertFalse(actions["chirp"])
        actions = pwr.update(
            2, 0, False, warning=True, shutdown=True, wake_v=config.VOLT_SHUTDOWN_V)
        self.assertTrue(actions["protect"])
        self.assertEqual(actions["display"], "sleep")
        self.assertEqual(actions["wifi"], "off")
        actions = pwr.update(3, 0, False, wake_v=config.VOLT_SHUTDOWN_V)
        self.assertTrue(actions["protect"])
        actions = pwr.update(4, 0, True, wake_v=config.VOLT_SHUTDOWN_V)
        self.assertFalse(actions["protect"])
        self.assertEqual(actions["state"], power.ACTIVE)


class PanelSleepTests(unittest.TestCase):
    def test_sleep_and_wake_commands(self):
        import panel

        cmds = []

        class _Spi:
            def write(self, buf):
                cmds.append(buf[0])

        class _Pin:
            def value(self, _v=None):
                return 1

        class _Pwm:
            def __init__(self):
                self.duty = None

            def duty_u16(self, value):
                self.duty = value

        pwm = _Pwm()
        panel.sleep_display(_Spi(), _Pin(), _Pin(), pwm)
        self.assertEqual(pwm.duty, 0)
        self.assertIn(config.LCD_SLPIN, cmds)
        waited = []
        redraws = []
        panel.wake_display(
            _Spi(), _Pin(), _Pin(), waited.append, pwm, config.BL_MAX,
            lambda: redraws.append(True))
        self.assertEqual(waited, [config.SLPOUT_WAIT_MS])
        self.assertEqual(pwm.duty, config.BL_MAX)
        self.assertEqual(redraws, [True])
        self.assertIn(config.LCD_SLPOUT, cmds)


if __name__ == "__main__":
    unittest.main()
