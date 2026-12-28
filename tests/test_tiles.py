"""Host checks for tile layout, hit testing, toggle revert, and dirty redraw."""

from firmware import config
from firmware.runtime import Loop
from firmware.tiles import (
    Gesture,
    TileGrid,
    default_action,
    default_label,
    edge_page,
    hit_slot,
    layout_bounds,
    page_count,
    parse_pairs,
    status_bar_text,
    visible_id,
)
from tests.test_base_runtime import IO


IDS = [
    "light.example_1",
    "light.example_2",
    "switch.example_1",
    "light.example_3",
    "light.example_4",
    "light.example_5",
    "light.example_6",
]


class TileIO(IO):
    def __init__(self):
        IO.__init__(self)
        self.bars = []
        self.tiles = []
        self.pages = []

    def draw_status_bar(self, text):
        self.bars.append(text)

    def draw_tile(self, tile):
        self.tiles.append(tile.entity_id)

    def draw_tile_page(self, grid):
        self.pages.append(grid.page)
        for tile in grid.tiles:
            self.tiles.append(tile.entity_id)
            grid.mark_drawn(tile)
        grid.mark_page_drawn()


class FakeLink:
    def __init__(self, ids, states=None, reply=None, call_error=None):
        self.ids = list(ids)
        self.states = dict(states or {})
        self.state = "ok"
        self.reply = reply if reply is not None else {"ok": True}
        self.call_error = call_error
        self.calls = []
        self.refreshes = 0
        self.client = None

    def tick(self, now, voltage=None):
        return None

    def state_text(self):
        return self.state

    def tile_ids(self):
        return list(self.ids)

    def tile_labels(self):
        return {"light.example_1": "Lamp"}

    def tile_actions(self):
        return {"light.example_1": "toggle_example_1"}

    def call(self, action_id):
        self.calls.append(action_id)
        if self.call_error:
            return {"ok": False, "error": self.call_error}
        return dict(self.reply)

    def refresh_states(self):
        self.refreshes += 1
        return True


def test_layout_is_three_by_two_under_the_status_line():
    assert config.TILE_COLS == 3
    assert config.TILE_ROWS == 2
    assert page_count(0) == 1
    assert page_count(6) == 1
    assert page_count(7) == 2
    bounds = [layout_bounds(slot, 1) for slot in range(6)]
    xs = sorted({item[0] for item in bounds})
    ys = sorted({item[1] for item in bounds})
    assert len(xs) == 3
    assert len(ys) == 2
    for x, y, w, h in bounds:
        assert w >= 60 and h >= 60
        assert x >= config.TILE_MARGIN
        assert y >= config.TILE_STATUS_H
        assert x + w <= config.SCREEN_W - config.TILE_MARGIN
        assert y + h <= config.SCREEN_H
    paged = layout_bounds(0, 2)
    assert paged[1] >= config.TILE_STATUS_H
    assert paged[1] + paged[3] <= config.SCREEN_H - config.TILE_DOTS_H


def test_hit_testing_and_edge_page():
    x, y, w, h = layout_bounds(0, 1)
    assert hit_slot(x + 2, y + 2, 1) == 0
    x5, y5, w5, h5 = layout_bounds(5, 1)
    assert hit_slot(x5 + w5 - 1, y5 + h5 - 1, 1) == 5
    assert hit_slot(0, 0, 1) is None
    assert edge_page(4, 80) == -1
    assert edge_page(config.SCREEN_W - 4, 80) == 1
    assert edge_page(200, 80) == 0
    assert edge_page(4, 2) == 0


def test_hidden_domains_and_default_labels():
    assert visible_id("light.example_1") is True
    assert visible_id("switch.example_1") is True
    assert visible_id("lock.example_1") is False
    assert visible_id("cover.example_1") is False
    assert visible_id("alarm_control_panel.example_1") is False
    assert default_label("light.example_1") == "example 1"
    assert default_label("light.example_1", "Hall") == "Hall"
    assert default_action("light.example_1") == "toggle_example_1"
    assert parse_pairs("light.example_1:Lamp,switch.example_1:Fan") == {
        "light.example_1": "Lamp",
        "switch.example_1": "Fan",
    }
    grid = TileGrid(
        ["light.example_1", "lock.example_1", "switch.example_1"],
        {"light.example_1": "Lamp"},
    )
    assert grid.ids == ["light.example_1", "switch.example_1"]
    assert grid.tiles[0].label == "Lamp"
    grid.apply_state("switch.example_1", {"value": "off", "name": "Desk fan"})
    assert grid.tiles[1].label == "Desk fan"


def test_toggle_flow_reverts_on_error_and_low_battery():
    grid = TileGrid(["light.example_1"], {"light.example_1": "Lamp"})
    grid.apply_state("light.example_1", {"value": "off"})
    tile = grid.tiles[0]
    action = grid.begin_toggle(tile, 0)
    assert action == "toggle_example_1"
    assert tile.value == "on"
    assert tile.pending is True
    grid.finish_toggle(tile, {"ok": False, "error": "upstream"})
    assert tile.value == "off"
    assert tile.pending is False

    action = grid.begin_toggle(tile, 10)
    assert action == "toggle_example_1"
    grid.finish_toggle(tile, {"ok": False, "error": "blocked_low_battery"})
    assert tile.value == "off"
    assert tile.pending is False

    action = grid.begin_toggle(tile, 20)
    grid.finish_toggle(tile, {"ok": True})
    assert tile.pending is True
    reverted = grid.tick_pending(20 + config.TILE_PENDING_MS)
    assert reverted == ["light.example_1"]
    assert tile.value == "off"
    assert tile.pending is False


def test_redraw_only_dirty_regions():
    grid = TileGrid(IDS[:3])
    assert grid.page_changed() is True
    grid.mark_page_drawn()
    for tile in grid.tiles:
        grid.mark_drawn(tile)
    assert grid.dirty_tiles() == []
    grid.apply_state("light.example_2", {"value": "on"})
    dirty = grid.dirty_tiles()
    assert [tile.entity_id for tile in dirty] == ["light.example_2"]
    grid.mark_drawn(dirty[0])
    assert grid.dirty_tiles() == []
    grid.set_stale(True)
    dirty = grid.dirty_tiles()
    assert len(dirty) == 3


def test_link_down_greys_tiles_and_blocks_toggle():
    grid = TileGrid(["light.example_1"])
    grid.apply_state("light.example_1", {"value": "on", "brightness": 180})
    grid.set_stale(True)
    tile = grid.tiles[0]
    assert tile.stale is True
    assert grid.begin_toggle(tile, 0) is None
    assert tile.value == "on"


def test_gesture_swipe_and_debounced_tap():
    gesture = Gesture(hold_ms=30, swipe_min=60)
    assert gesture.feed((40, 80), 0) is None
    assert gesture.feed((40, 80), 20) is None
    assert gesture.feed((40, 80), 30) is None
    assert gesture.feed(None, 40) == ("tap", 40, 80)
    assert gesture.feed((40, 80), 50) is None
    assert gesture.feed((120, 82), 80) is None
    event = gesture.feed(None, 90)
    assert event[0] == "swipe"
    assert event[1] == 80


def test_status_bar_charge_me_wins():
    reading = {"vcell_v": 3.84, "soc_pct": 80.0}
    assert status_bar_text(reading, False, "ok", "") == "batt 3.84v  ok"
    assert status_bar_text(reading, False, "ok", "ota wait") == "batt 3.84v  ota wait"
    assert status_bar_text(reading, True, "ok", "ota wait") == "charge me"


def _press(io, loop, x, y, t0):
    io.point = (x, y, 400)
    io.t = t0
    loop.step()
    io.t = t0 + config.TOUCH_DEBOUNCE_MS
    loop.step()
    io.point = None
    io.t = t0 + config.TOUCH_DEBOUNCE_MS + 10
    loop.step()


def test_loop_tap_toggles_and_wake_does_not():
    io = TileIO()
    link = FakeLink(
        ["light.example_1"],
        {"light.example_1": {"value": "off"}},
    )
    loop = Loop(io, link=link)
    loop.step()
    assert io.pages == [0]
    tile = loop.grid.tiles[0]
    x, y, w, h = tile.bounds
    _press(io, loop, x + w // 2, y + h // 2, 100)
    assert link.calls == ["toggle_example_1"]
    assert loop.grid.tiles[0].pending is True

    io = TileIO()
    link = FakeLink(
        ["light.example_1"],
        {"light.example_1": {"value": "off"}},
    )
    loop = Loop(io, link=link)
    loop.step()
    io.t = 120 * 1000
    loop.step()
    assert loop.idle.state == "off"
    tile = loop.grid.tiles[0]
    x, y, w, h = tile.bounds
    _press(io, loop, x + w // 2, y + h // 2, 120 * 1000 + 20)
    assert loop.idle.state == "awake"
    assert link.calls == []
    assert loop.grid.tiles[0].value == "off"


def test_loop_error_revert_low_battery_and_link_down():
    io = TileIO()
    link = FakeLink(
        ["light.example_1"],
        {"light.example_1": {"value": "off"}},
        call_error="upstream",
    )
    loop = Loop(io, link=link)
    loop.step()
    tile = loop.grid.tiles[0]
    x, y, w, h = tile.bounds
    _press(io, loop, x + w // 2, y + h // 2, 100)
    assert link.calls == ["toggle_example_1"]
    assert loop.grid.tiles[0].value == "off"
    assert loop.grid.tiles[0].pending is False

    io = TileIO()
    link = FakeLink(
        ["light.example_1"],
        {"light.example_1": {"value": "off"}},
        call_error="blocked_low_battery",
    )
    loop = Loop(io, link=link)
    loop.step()
    tile = loop.grid.tiles[0]
    x, y, w, h = tile.bounds
    _press(io, loop, x + w // 2, y + h // 2, 100)
    assert loop.grid.tiles[0].value == "off"
    assert loop.grid.tiles[0].pending is False

    io = TileIO()
    link = FakeLink(
        ["light.example_1"],
        {"light.example_1": {"value": "on"}},
    )
    loop = Loop(io, link=link)
    loop.step()
    link.state = "retry"
    io.t = 40
    loop.step()
    assert loop.grid.stale is True
    assert loop.grid.tiles[0].stale is True
    drawn = list(io.tiles)
    io.t = 60
    loop.step()
    assert io.tiles == drawn
    tile = loop.grid.tiles[0]
    x, y, w, h = tile.bounds
    _press(io, loop, x + w // 2, y + h // 2, 100)
    assert link.calls == []


def test_loop_redraws_only_changed_tile():
    io = TileIO()
    link = FakeLink(
        ["light.example_1", "light.example_2"],
        {
            "light.example_1": {"value": "off"},
            "light.example_2": {"value": "off"},
        },
    )
    loop = Loop(io, link=link)
    loop.step()
    assert io.pages == [0]
    io.tiles = []
    link.states["light.example_2"] = {"value": "on"}
    io.t = 40
    loop.step()
    assert io.pages == [0]
    assert io.tiles == ["light.example_2"]
    io.tiles = []
    io.t = 60
    loop.step()
    assert io.tiles == []


def test_loop_charge_me_wins_on_tile_status_bar():
    io = TileIO()
    link = FakeLink(["light.example_1"], {"light.example_1": {"value": "off"}})
    loop = Loop(io, link=link)
    loop.step()
    assert io.bars[-1] != "charge me"
    io.gauge_value = {"vcell_v": 3.40, "soc_pct": 12.0}
    io.t = config.GAUGE_SAMPLE_MS
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 2
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 3
    loop.step()
    assert io.bars[-1] == "charge me"
