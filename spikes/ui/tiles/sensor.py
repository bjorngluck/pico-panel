"""Read-only sensor tile. Touch returns None."""

from __future__ import annotations

from spikes.ui.font8 import draw_text_x2
from spikes.ui.tiles.base import Tile

FACE = 0x001F
INK = 0xFFFF


class SensorTile(Tile):
    def __init__(self, tile_id, bounds, label, entity_id):
        super().__init__(tile_id, bounds, label)
        self.entity_id = entity_id
        self.action_id = None

    def render(self, fb, state):
        left, top, width, height = self.bounds
        fb.fill_rect(left, top, width, height, FACE)
        value = state.get(self.entity_id, {}).get("value", "--")
        draw_text_x2(fb, self.label, left + 8, top + 8, INK)
        draw_text_x2(fb, str(value), left + 8, top + 32, INK)

    def on_touch(self, x, y):
        return None
