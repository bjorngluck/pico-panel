"""Status page. Four lines, redrawn only when a line's text changes."""

from firmware import config
from firmware.text import format_fixed

CHARGE_ME = "charge me"
BATTERY_EMPTY = "battery empty"


def light_line(raw):
    try:
        return "light %d" % int(raw)
    except (TypeError, ValueError):
        return "light n/a"


def batt_line(reading):
    if not isinstance(reading, dict):
        return "batt n/a"
    try:
        volts = format_fixed(reading["vcell_v"], 2)
        pct = format_fixed(reading["soc_pct"], 1)
    except (KeyError, TypeError, ValueError):
        return "batt n/a"
    return "batt %sv %s%%" % (volts, pct)


def accel_line(sample):
    if sample is None or len(sample) < 3:
        return "accel n/a"
    try:
        return "accel %d %d %d" % (int(sample[0]), int(sample[1]), int(sample[2]))
    except (TypeError, ValueError):
        return "accel n/a"


def charge_line(warning):
    if warning:
        return CHARGE_ME
    return ""


def link_line(link):
    if not link:
        return ""
    return str(link)


def ota_line(ota):
    if not ota:
        return ""
    return str(ota)


def status_lines(light, reading, accel, warning, link="", ota=""):
    last = charge_line(warning)
    if not last:
        text = ota_line(ota)
        if text:
            last = text
        else:
            last = link_line(link)
    return (
        light_line(light),
        batt_line(reading),
        accel_line(accel),
        last,
    )


def empty_log_line(volts):
    try:
        text = format_fixed(volts, 2)
    except (TypeError, ValueError):
        text = "0.00"
    return '{"event":"%s","vcell_v":%s}\n' % (BATTERY_EMPTY, text)


class StatusPage:
    def __init__(self):
        self.prev = None

    def flush(self, light, reading, accel, warning, draw, link="", ota=""):
        """draw(changed_indexes, lines) for the lines that differ. Returns those indexes."""
        lines = status_lines(light, reading, accel, warning, link, ota)
        if self.prev is None:
            changed = list(range(len(lines)))
        else:
            changed = []
            i = 0
            while i < len(lines):
                old = ""
                if i < len(self.prev):
                    old = self.prev[i]
                if lines[i] != old:
                    changed.append(i)
                i += 1
        self.prev = lines
        if changed and draw is not None:
            draw(changed, lines)
        return changed
