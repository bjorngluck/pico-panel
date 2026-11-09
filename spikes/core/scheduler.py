"""Dirty-region scheduler. Only marked tiles are redrawn."""

from __future__ import annotations

from spikes.core.display import ticks_ms


class Scheduler:
    def __init__(self, display, now=None):
        self.display = display
        self.now = now or ticks_ms
        self.dirty = []

    def mark(self, tile):
        for item in self.dirty:
            if item.tile_id == tile.tile_id:
                return
        self.dirty.append(tile)

    def mark_all(self, tiles):
        for tile in tiles:
            self.mark(tile)

    def clear(self):
        self.dirty = []

    def flush(self, state, full=False):
        tiles = list(self.dirty)
        self.dirty = []
        if not tiles:
            return 0
        started = self.now()
        for tile in tiles:
            self.display.redraw_tile(tile, state)
        elapsed = self.now() - started
        if full:
            print("INFO full_redraw_ms=%d tiles=%d" % (elapsed, len(tiles)))
        return elapsed
