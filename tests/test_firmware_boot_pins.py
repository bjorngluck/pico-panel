"""Host check: firmware boot files do not read KEY1."""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRMWARE = os.path.join(ROOT, "firmware")


def test_firmware_boot_files_skip_key1():
    """boot.py and main.py under firmware/ must not reference GP2 or Pin(2).

    Missing files pass. KEY1 and RESET are reachable outside the case, so
    boot must not depend on them.
    """
    for dirpath, dirs, files in os.walk(FIRMWARE):
        dirs[:] = [name for name in dirs if name != "__pycache__"]
        for name in files:
            if name not in ("boot.py", "main.py"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, "r").read()
            assert "GP2" not in text, path
            assert "Pin(2)" not in text, path


if __name__ == "__main__":
    test_firmware_boot_files_skip_key1()
    print("PASS")
