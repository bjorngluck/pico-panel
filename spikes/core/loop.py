"""Board entry. Host runs the tests instead of this loop."""

from __future__ import annotations

from spikes.core.app import App


def _on_device():
    try:
        import machine
    except ImportError:
        return False
    return hasattr(machine, "Pin")


def main():
    if not _on_device():
        print("INFO host has no panel bus. Run pytest tests/test_spike_*.py")
        return
    app = App()
    app.boot()
    app.start_runtime()
    app.redraw_all()
    while True:
        import time

        app.tick(time.ticks_ms())


if __name__ == "__main__":
    main()
