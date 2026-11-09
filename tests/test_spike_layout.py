"""Layout: margins, home button, and the lights grid."""

from __future__ import annotations

import os

from spikes.ui.pages import SCREEN_H, SCREEN_W, load_config

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spikes")


def _config():
    return load_config(os.path.join(ROOT, "config.json"))


def test_home_button_on_every_subpage():
    cfg = _config()
    subpages = [page_id for page_id in cfg["order"] if page_id != "home"]
    assert subpages
    for page_id in subpages:
        page = cfg["pages"][page_id]
        assert page.header_h == 60
        assert page.home_button is not None
        assert page.home_button.bounds == (0, 0, 96, 60)
        assert page.title_x == 96
        assert page.status_x > page.title_x


def test_home_page_keeps_status_bar_and_has_no_home_button():
    page = _config()["pages"]["home"]
    assert page.status_bar_h == 28
    assert page.header_h == 0
    assert page.home_button is None


def test_tiles_are_at_least_60_and_10_from_edges():
    cfg = _config()
    for page in cfg["pages"].values():
        for tile in page.tiles:
            x, y, w, h = tile.bounds
            assert w >= 60 and h >= 60
            assert x >= 10
            assert y >= 10
            assert x + w <= SCREEN_W - 10
            assert y + h <= SCREEN_H - 10
            if page.page_id == "home":
                assert y >= page.status_bar_h
            else:
                assert y >= page.header_h


def test_lights_grid_is_4_by_2_of_109_by_112_under_header():
    page = _config()["pages"]["lights"]
    assert len(page.tiles) == 8
    xs = sorted({tile.bounds[0] for tile in page.tiles})
    ys = sorted({tile.bounds[1] for tile in page.tiles})
    assert xs == [10, 127, 244, 361]
    assert ys == [70, 198]
    for tile in page.tiles:
        x, y, w, h = tile.bounds
        assert (w, h) == (109, 112)
        assert y >= 60
        assert y + h <= SCREEN_H - 10
        assert x >= 10
        assert x + w <= SCREEN_W - 10


def test_entity_ids_are_placeholders_without_locks_alarms_or_covers():
    banned = ("lock.", "alarm.", "cover.")
    seen = []
    for page in _config()["pages"].values():
        for tile in page.tiles:
            entity_id = getattr(tile, "entity_id", None)
            if not entity_id:
                continue
            seen.append(entity_id)
            assert entity_id.startswith(("light.example_", "switch.example_", "sensor.example_"))
            for prefix in banned:
                assert not entity_id.startswith(prefix)
    assert "light.example_lamp" in seen
    assert "sensor.example_temp" in seen
    cfg = _config()
    sensor = cfg["pages"]["sensors"].tiles[0]
    assert sensor.on_touch(20, 90) is None
    nav = cfg["pages"]["home"].tiles[0]
    assert nav.on_touch(20, 60) == "page.lights"
