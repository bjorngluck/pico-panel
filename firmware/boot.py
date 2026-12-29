# The radio stays off. A saved network is joined only for setup check or an update.

try:
    import update
    update.boot("/", "/")
except Exception:
    pass

try:
    import guard
    guard.boot("/")
except Exception:
    pass

try:
    import setup_ap
    setup_ap.run("/")
except Exception as exc:
    try:
        import log
        log.failed(exc)
    except Exception:
        pass
    import sys
    sys.print_exception(exc)
    print("setup failed")
