"""Dirty tiles: one window and the tile byte count. Strip buffer is 480x30."""

from __future__ import annotations

from spikes.core.app import App
from spikes.core.display import STRIP_BYTES, init_display
from spikes.core.display import FakeSPI
from spikes.ui.font8 import draw_text_x2, glyph_rows


def _app():
    def factory(baud):
        return FakeSPI(baud)

    app = App(spi_factory=factory)
    app.boot()
    return app


def test_strip_buffer_is_480_by_30():
    app = _app()
    assert len(app.display.strip) == STRIP_BYTES
    assert STRIP_BYTES == 480 * 30 * 2


def test_spi_falls_back_to_12_mhz():
    seen = []

    def factory(baud):
        seen.append(baud)
        if baud == 24000000:
            raise OSError("fast spi refused")
        return FakeSPI(baud)

    display = init_display(factory, lambda _level: None)
    assert seen == [24000000, 12000000]
    assert display.baud == 12000000


def test_changing_one_tile_sends_only_that_window(capsys):
    app = _app()
    lamp = app.pages["lights"].tiles[0]
    x, y, w, h = lamp.bounds
    samples = {"n": 0}

    def now():
        samples["n"] += 5
        return samples["n"]

    def mem():
        return 80000 - samples["n"]

    app.display.now = now
    app.display.mem_free_fn = mem
    app.display.windows.clear()
    app.display.pixel_bytes = 0
    app.display.pixel_writes.clear()
    app.scheduler.mark(lamp)
    app.scheduler.flush(app.state)
    assert app.display.windows == [(x, y, w, h)]
    assert app.display.pixel_bytes == w * h * 2
    assert sum(app.display.pixel_writes) == w * h * 2
    log = capsys.readouterr().out
    assert "INFO redraw_ms=" in log
    assert "tile=lamp" in log
    assert "peak_mem_free=" in log


def test_full_redraw_prints_full_redraw_ms(capsys):
    app = _app()
    app.show_page("home")
    app.display.windows.clear()
    app.redraw_all()
    log = capsys.readouterr().out
    assert "INFO full_redraw_ms=" in log
    assert "INFO redraw_ms=" in log


def test_font_is_scaled_by_two():
    class Rec:
        def __init__(self):
            self.ops = []

        def fill_rect(self, x, y, w, h, color):
            self.ops.append((x, y, w, h, color))

    rec = Rec()
    draw_text_x2(rec, "I", 0, 0, 0xFFFF)
    assert rec.ops
    assert all(op[2] == 2 and op[3] == 2 for op in rec.ops)
    rows = glyph_rows("I")
    assert any(bits for bits in rows)
