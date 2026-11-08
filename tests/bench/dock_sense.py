"""Dock sense on GP27. Digital input, pull-down, debounced.

Docked is about 2.86 V (logic high). Undocked is 0 V (logic low).
A level counts only after 5 reads, 10 ms apart, all agree.
Prints docked or undocked on each change, with ticks_ms.
Default window is 60 s. Pass seconds to override: dock_sense.py [seconds]
Ctrl-C prints INFO stopped and returns to the REPL.
"""

import sys

PIN = 27
STABLE = 5
GAP_MS = 10
DEFAULT_S = 60


def parse_args(argv):
    if len(argv) < 2:
        return DEFAULT_S
    seconds = int(argv[1])
    if seconds < 1:
        return None
    return seconds


def sample_stable(read, sleep_ms, stable=STABLE, gap_ms=GAP_MS):
    """Return 0 or 1 after `stable` agreeing reads, else keep trying.

    A mismatch starts the count over. The caller bounds the wait.
    """
    first = read()
    got = 1
    while got < stable:
        sleep_ms(gap_ms)
        value = read()
        if value != first:
            return None
        got += 1
    return 1 if first else 0


def watch(read, sleep_ms, ticks_ms, ticks_diff, duration_ms):
    """Print one line per level change. Returns the list of states."""
    start = ticks_ms()
    last = None
    changes = []
    while ticks_diff(ticks_ms(), start) < duration_ms:
        level = sample_stable(read, sleep_ms)
        now = ticks_ms()
        if level is None:
            if ticks_diff(now, start) >= duration_ms:
                break
            continue
        state = "docked" if level else "undocked"
        if state != last:
            last = state
            changes.append(state)
            print("%s ticks_ms=%d" % (state, now))
        if ticks_diff(now, start) >= duration_ms:
            break
    docked = 0
    undocked = 0
    for state in changes:
        if state == "docked":
            docked += 1
        else:
            undocked += 1
    print("INFO changes docked=%d undocked=%d" % (docked, undocked))
    return changes


def open_pin(Pin):
    return Pin(PIN, Pin.IN, Pin.PULL_DOWN)


def main():
    from machine import Pin
    import time

    seconds = parse_args(sys.argv)
    if seconds is None:
        print("FAIL args")
        return 2
    pin = open_pin(Pin)
    watch(
        pin.value,
        time.sleep_ms,
        time.ticks_ms,
        time.ticks_diff,
        seconds * 1000,
    )
    return 0


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("INFO stopped")
