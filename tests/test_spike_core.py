"""Home handler, KEY1, boot pin guard, dim, and screen-off."""

from __future__ import annotations

from spikes.core.app import App
from spikes.core.display import FakeSPI
from spikes.core.keys import BootPinError


def _app():
    def factory(baud):
        return FakeSPI(baud)

    app = App(spi_factory=factory)
    app.boot()
    return app


def test_boot_pin_guard():
    reads = []

    def reader():
        reads.append("GP2")
        return 1

    app = _app()
    app.boot(pin_reader=reader)
    assert reads == []
    try:
        app.keys.poll(0)
        raised = False
    except BootPinError:
        raised = True
    assert raised
    assert reads == []
    app.start_runtime()
    app.keys.poll(0)
    assert reads == ["GP2"]


def test_home_handler_cancels_confirm_and_pin_and_only_goes_home():
    app = _app()
    app.show_page("lights")
    app.prompts.open_confirm("toggle_example_porch")
    app.prompts.open_pin("toggle_example_pump")
    app.prompts.pin_digits = "12"
    before = list(app.source.calls)
    assert app.keys.on_short.__func__ is type(app).on_home
    assert app.keys.on_short.__self__ is app
    app.on_home()
    assert app.prompts.confirm_action is None
    assert app.prompts.pin_action is None
    assert app.prompts.pin_digits == ""
    assert app.page_id == "home"
    assert app.source.calls == before


def test_home_button_and_key1_share_handler():
    app = _app()
    levels = {"v": 1, "reads": 0}

    def reader():
        levels["reads"] += 1
        return levels["v"]

    app.boot(pin_reader=reader)
    app.start_runtime()
    app.show_page("lights")
    app.prompts.open_confirm("toggle_example_porch")
    app.prompts.open_pin("toggle_example_pump")
    # Press inside the 96x60 home button.
    app.feed_touch_screen(10, 10, True, 1000)
    app.feed_touch_screen(10, 10, True, 1040)
    assert app.page_id == "home"
    assert app.prompts.pending() is False

    app.show_page("sensors")
    app.prompts.open_confirm("toggle_example_lamp")
    app.prompts.open_pin("toggle_example_pump")
    app._now = 2000
    levels["v"] = 0
    app.keys.poll(2000)
    levels["v"] = 1
    app.keys.poll(2200)
    assert app.page_id == "home"
    assert app.prompts.confirm_action is None
    assert app.prompts.pin_action is None


def test_long_press_has_no_action():
    app = _app()
    levels = {"v": 1}

    def reader():
        return levels["v"]

    app.boot(pin_reader=reader)
    app.start_runtime()
    app.show_page("lights")
    app.prompts.open_confirm("toggle_example_porch")
    app.prompts.open_pin("toggle_example_pump")
    levels["v"] = 0
    app.keys.poll(0)
    levels["v"] = 1
    app.keys.poll(800)
    assert app.page_id == "lights"
    assert app.prompts.confirm_action == "toggle_example_porch"
    assert app.prompts.pin_action == "toggle_example_pump"


def test_backlight_dim_and_screen_off_then_wake():
    app = _app()
    events = []
    app.power.on_dim = lambda: events.append("dim")
    app.power.on_off = lambda: events.append("off")
    app.power.on_wake = lambda: events.append("wake")
    app.power.note_activity(0)
    app.power.tick(15000)
    assert events == ["dim"]
    app.power.tick(60000)
    assert events == ["dim", "off"]
    app.feed_touch_screen(20, 60, True, 60000)
    assert "wake" in events
    assert app.power.off is False
