"""Page link. Touch returns a page action id such as page.lights."""

from __future__ import annotations

from spikes.ui.font8 import draw_text_x2
from spikes.ui.tiles.base import Tile

FACE = 0x3186
INK = 0xFFFF


class NavTile(Tile):
    def __init__(self, tile_id, bounds, label, action_id):
        super().__init__(tile_id, bounds, label)
        self.action_id = action_id

    def render(self, fb, state):
        left, top, width, height = self.bounds
        fb.fill_rect(left, top, width, height, FACE)
        draw_text_x2(fb, self.label, left + 8, top + 8, INK)

    def on_touch(self, x, y):
        if not self.contains(x, y):
            return None
        return self.action_id
