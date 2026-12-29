# One line at a time on flash. A failure here must not stop the panel.

CAP = 1024 * 1024
_FILE = "/log.txt"
_OLD = "/log.old"


def event(name, detail=""):
    """Append one line. Any flash error is ignored."""
    try:
        _append(name, detail)
    except Exception:
        return


def started():
    """Boot, after the first draw. Version and reset cause."""
    version = "0"
    cause = "?"
    try:
        import version as bundled
        version = str(bundled.VERSION)
    except Exception:
        version = "0"
    try:
        import machine
        cause = _cause(machine)
    except Exception:
        cause = "?"
    event("boot", "version %s cause %s" % (version, cause))


def failed(exc):
    """Uncaught error, one line, before the caller stops.

    Type and message are kept even when the traceback cannot be formatted.
    """
    try:
        name = type(exc).__name__
    except Exception:
        name = "Exception"
    try:
        message = str(exc)
    except Exception:
        message = ""
    head = name if not message else "%s %s" % (name, message)
    trace = ""
    try:
        trace = _flat(exc)
    except Exception:
        trace = ""
    if trace:
        event("exception", "%s %s" % (head, trace))
    else:
        event("exception", head)


def _cause(machine):
    value = machine.reset_cause()
    for name in ("PWRON_RESET", "HARD_RESET", "WDT_RESET", "DEEPSLEEP_RESET", "SOFT_RESET"):
        if getattr(machine, name, None) == value:
            return name
    return str(value)


def _flat(exc):
    """Traceback as one line. Empty when that formatting fails."""
    import io
    import sys
    out = io.StringIO()
    write = getattr(sys, "print_exception", None)
    if write is not None:
        try:
            write(exc, out)
        except Exception:
            pass
        return " ".join(out.getvalue().split())
    import traceback
    try:
        traceback.print_exception(
            type(exc), exc, getattr(exc, "__traceback__", None), file=out)
    except Exception:
        pass
    return " ".join(out.getvalue().split())


def _append(name, detail):
    import time
    ticks = time.ticks_ms()
    wall = "-"
    try:
        parts = time.gmtime()
        if parts[0] >= 2024:
            wall = "%04d-%02d-%02d %02d:%02d:%02d" % parts[:6]
    except Exception:
        wall = "-"
    text = str(detail).replace("\r", " ").replace("\n", " ").strip()
    if len(text) > 240:
        text = text[:240]
    if text:
        line = "%s %s %s %s\n" % (ticks, wall, name, text)
    else:
        line = "%s %s %s\n" % (ticks, wall, name)
    _roll()
    handle = open(_FILE, "a")
    try:
        handle.write(line)
    finally:
        handle.close()


def _roll():
    """At 1 MB, keep the full file as log.old and start again."""
    import os
    try:
        size = os.stat(_FILE)[6]
    except OSError:
        return
    if size < CAP:
        return
    try:
        os.remove(_OLD)
    except OSError:
        pass
    try:
        os.rename(_FILE, _OLD)
    except OSError:
        return
