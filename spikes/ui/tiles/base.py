"""Shared tile bounds."""

from __future__ import annotations


class Tile:
    def __init__(self, tile_id, bounds, label):
        self.tile_id = tile_id
        self.bounds = bounds
        self.label = label
        self.needs_confirm = False
        self.needs_pin = False

    def contains(self, x, y):
        left, top, width, height = self.bounds
        return left <= x < left + width and top <= y < top + height

    def render(self, fb, state):
        raise NotImplementedError

    def on_touch(self, x, y):
        return None
