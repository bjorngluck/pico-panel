"""Monotonic call counter that survives reboot and deep sleep.

The file stores the highest reserved counter. On boot the next counter is
that mark plus N (N=64). The gap is retired so a crash between saves cannot
repeat a counter that was already sent.

A new block is reserved with one atomic write before those counters are sent.
The write is skipped when cell voltage is below 3.4 V. None means USB power,
and the save runs. While a needed save has not landed, the panel does not
send a counter at or beyond the stored mark plus N, and status is
blocked_low_battery.

A missing file starts at 0. A file that exists but cannot be read as a
counter is corrupt: calls are refused and the mark is not reset to 0.
"""

import os

from firmware.sources.atomic import atomic_write

# One high-water write covers this many calls.
PERSIST_EVERY = 64
LOW_CELL_V = 3.4


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


class CounterStore:
    def __init__(self, path, battery_v=None):
        self.path = path
        self.battery_v = battery_v if battery_v is not None else (lambda: None)
        self.corrupt = False
        self.persisted = self._read()
        self.reserved_until = self.persisted
        # Boot, and a fresh store, start at the stored mark plus N.
        self.next_counter = self.persisted + PERSIST_EVERY
        self.blocked = False
        self.commit_count = 0

    def _read(self):
        if not _exists(self.path):
            return 0
        try:
            handle = open(self.path, "rb")
            try:
                text = handle.read().strip()
            finally:
                handle.close()
        except OSError:
            self.corrupt = True
            return 0
        if not text:
            self.corrupt = True
            return 0
        try:
            value = int(text)
        except (TypeError, ValueError):
            self.corrupt = True
            return 0
        if value < 0:
            self.corrupt = True
            return 0
        return value

    def _save_allowed(self):
        voltage = self.battery_v()
        if voltage is None:
            return True
        return voltage >= LOW_CELL_V

    def _commit(self, mark):
        if self.corrupt:
            return False
        if not self._save_allowed():
            return False
        atomic_write(self.path, b"%d\n" % mark)
        self.persisted = mark
        self.reserved_until = mark
        self.commit_count += 1
        self.blocked = False
        return True

    def status_name(self):
        if self.corrupt:
            return "corrupt"
        if self.blocked:
            return "blocked_low_battery"
        return "ok"

    def take(self):
        """Return the next counter, or None when a save or a corrupt file blocks it."""
        if self.corrupt:
            return None
        if self.next_counter > self.reserved_until:
            new_mark = self.next_counter + PERSIST_EVERY - 1
            if not self._commit(new_mark):
                # Refuse the boot line (stored mark + N) and every counter past it
                # until a save lands. A reboot starts at that same line.
                self.blocked = True
                return None
        if self.next_counter > self.reserved_until:
            self.blocked = True
            return None
        counter = self.next_counter
        self.next_counter = counter + 1
        return counter
