"""Affine map, debounce, and tile hit testing."""

from __future__ import annotations

from spikes.core.app import App
from spikes.core.display import FakeSPI
from spikes.core.touch import Debouncer, decode_xpt_pair, hit_tile, load_calib, solve_affine
from spikes.ui.tiles.toggle import ToggleTile


def test_three_point_affine_maps_synthetic_samples():
    samples = [
        (0, 0, 10, 20),
        (100, 0, 110, 20),
        (0, 50, 10, 70),
    ]
    coeff = solve_affine(samples)
    a, b, c, d, e, f = coeff
    assert abs(c - 10) < 1e-6
    assert abs(f - 20) < 1e-6
    assert abs(a - 1) < 1e-6
    assert abs(e - 1) < 1e-6
    assert abs(b) < 1e-6
    assert abs(d) < 1e-6
    from spikes.core.touch import Affine

    mapped = Affine(coeff).map(50, 25)
    assert abs(mapped[0] - 60) < 1e-6
    assert abs(mapped[1] - 45) < 1e-6


def test_calib_file_loads():
    import os

    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spikes")
    affine = load_calib(os.path.join(root, "calib.json"))
    x, y = affine.map(200, 200)
    assert abs(x - 10) < 1.0
    assert abs(y - 10) < 1.0


def test_debounce_fires_once_per_press():
    deb = Debouncer(hold_ms=30)
    assert deb.feed(True, 0) is None
    assert deb.feed(True, 10) is None
    assert deb.feed(True, 30) == "down"
    assert deb.feed(True, 40) is None
    assert deb.feed(False, 50) is None
    assert deb.feed(False, 80) == "up"
    assert deb.feed(True, 100) is None
    assert deb.feed(True, 130) == "down"


def test_hit_tile_and_raw_sample_routes_to_one_tile():
    tile = ToggleTile("lamp", (10, 70, 109, 112), "Lamp", "light.example_lamp", "toggle_example_lamp")
    other = ToggleTile("desk", (127, 70, 109, 112), "Desk", "light.example_desk", "toggle_example_desk")
    assert hit_tile(64, 126, [tile, other]) is tile
    assert hit_tile(5, 126, [tile, other]) is None
    assert tile.on_touch(64, 126) == "toggle_example_lamp"
    assert tile.on_touch(5, 126) is None

    def factory(baud):
        return FakeSPI(baud)

    app = App(spi_factory=factory)
    app.boot()
    from spikes.core.touch import Affine

    app.affine = Affine(solve_affine([(0, 0, 0, 0), (480, 0, 480, 0), (0, 320, 0, 320)]))
    app.show_page("lights")
    before = list(app.source.calls)
    app.feed_touch_raw(64, 126, True, 0)
    app.feed_touch_raw(64, 126, True, 30)
    assert app.source.calls == before + ["toggle_example_lamp"]
    app.feed_touch_raw(64, 126, True, 40)
    assert app.source.calls == before + ["toggle_example_lamp"]


def test_xpt_decode_synthetic_bytes():
    # 12-bit value sits in the top of the two reply bytes.
    raw_x, raw_y = decode_xpt_pair(b"\xd0\x10\x00", b"\x90\x20\x00")
    assert raw_x == (0x1000 >> 3)
    assert raw_y == (0x2000 >> 3)
