"""Light or switch tile. Touch returns an action id."""

from __future__ import annotations

from spikes.ui.font8 import draw_text_x2
from spikes.ui.tiles.base import Tile

ON = 0x07E0
OFF = 0x2104
INK = 0xFFFF


class ToggleTile(Tile):
    def __init__(self, tile_id, bounds, label, entity_id, action_id, needs_confirm=False, needs_pin=False):
        super().__init__(tile_id, bounds, label)
        self.entity_id = entity_id
        self.action_id = action_id
        self.needs_confirm = needs_confirm
        self.needs_pin = needs_pin

    def render(self, fb, state):
        left, top, width, height = self.bounds
        value = state.get(self.entity_id, {}).get("value", "off")
        color = ON if value == "on" else OFF
        fb.fill_rect(left, top, width, height, color)
        draw_text_x2(fb, self.label, left + 8, top + 8, INK)
        draw_text_x2(fb, "ON" if value == "on" else "OFF", left + 8, top + 32, INK)

    def on_touch(self, x, y):
        if not self.contains(x, y):
            return None
        return self.action_id
