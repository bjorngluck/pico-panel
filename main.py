"""Base panel loop.

The multi-day cell log stays in tests/bench/battery_run.py and is copied
on its own when that run is needed. This file does not talk to Home Assistant.
"""

from firmware.main import main

if __name__ == "__main__":
    main()
