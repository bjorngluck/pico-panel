"""USB flash copies the panel and the setup code, and no credentials."""
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SCRIPT = os.path.join(ROOT, "flash.sh")
LINES = (
    "firmware/boot.py -> boot.py",
    "firmware/guard.py -> guard.py",
    "firmware/setup_ap.py -> setup_ap.py",
    "firmware/tlsclient.py -> tlsclient.py",
    "firmware/update.py -> update.py",
    "firmware/certs/isrgrootx1.pem -> isrgrootx1.pem",
    "firmware/certs/isrgrootx2.pem -> isrgrootx2.pem",
    "firmware/link.py -> link.py",
    "firmware/log.py -> log.py",
    "firmware/main.py -> main.py",
    "firmware/config.py -> config.py",
    "firmware/panel.py -> panel.py",
    "firmware/text.py -> text.py",
    "firmware/backlight.py -> backlight.py",
    "firmware/touch.py -> touch.py",
    "firmware/ui.py -> ui.py",
    "firmware/lights.py -> lights.py",
    "firmware/alarm.py -> alarm.py",
    "firmware/power.py -> power.py",
    "firmware/settings.py -> settings.py",
    "tests/bench/display_strip.py -> display_strip.py",
    "tests/bench/gauge.py -> gauge.py",
)


class FlashTests(unittest.TestCase):
    def test_dry_run_lists_setup_and_panel(self):
        out = subprocess.check_output(
            [SCRIPT, "--dry-run", "--port", "/dev/ttyACM0"],
            cwd=ROOT, text=True)
        arrows = [line for line in out.splitlines() if "->" in line]
        self.assertEqual(tuple(arrows), LINES)
        self.assertIn("remove :firmware", out)
        self.assertNotIn("wifi.json", out)
        self.assertNotIn("settings.json", out)
        self.assertNotIn("lights_cache.json", out)
        self.assertNotIn("alarm_cache.json", out)
        self.assertNotIn("ap.json", out)
        self.assertNotIn("panel.json", out)

    def test_mpremote_copies_setup_and_resets(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = os.path.join(tmp, "log")
            fake = os.path.join(tmp, "mpremote")
            with open(fake, "w", encoding="utf-8") as handle:
                handle.write(
                    "#!/bin/sh\n"
                    "printf '%s\\n' \"$*\" >> \"$MP_LOG\"\n"
                    "cat >/dev/null\n"
                )
            os.chmod(fake, 0o755)
            env = os.environ.copy()
            env["PATH"] = tmp + os.pathsep + env.get("PATH", "")
            env["MP_LOG"] = log
            env["FLASH_NO_BREAK"] = "1"
            subprocess.check_call([SCRIPT], cwd=ROOT, env=env)
            with open(log, encoding="utf-8") as handle:
                text = handle.read()
        self.assertIn("_wipe('/firmware')", text)
        self.assertIn("cp %s :boot.py" % os.path.join(ROOT, "firmware", "boot.py"), text)
        self.assertIn("cp %s :guard.py" % os.path.join(ROOT, "firmware", "guard.py"), text)
        self.assertIn("cp %s :main.py" % os.path.join(ROOT, "firmware", "main.py"), text)
        self.assertIn("cp %s :config.py" % os.path.join(ROOT, "firmware", "config.py"), text)
        self.assertNotIn("wifi.json", text)
        self.assertNotIn("settings.json", text)
        self.assertNotIn("lights_cache.json", text)
        self.assertNotIn("alarm_cache.json", text)
        self.assertNotIn("ap.json", text)
        self.assertIn("reset", text)


if __name__ == "__main__":
    unittest.main()
