"""Load pages, tiles, entity ids, and action ids from config.json."""

from __future__ import annotations

import json

from spikes.ui.tiles.nav import NavTile
from spikes.ui.tiles.sensor import SensorTile
from spikes.ui.tiles.toggle import ToggleTile

SCREEN_W = 480
SCREEN_H = 320
HEADER_H = 60
HOME_BUTTON = (0, 0, 96, 60)
STATUS_BAR_H = 28


class HomeButton:
    def __init__(self, bounds):
        self.bounds = bounds


class Page:
    def __init__(self, page_id, title, tiles, header_h, status_bar_h, home_button):
        self.page_id = page_id
        self.title = title
        self.tiles = tiles
        self.header_h = header_h
        self.status_bar_h = status_bar_h
        self.home_button = home_button
        if home_button is None:
            self.title_x = 10
            self.status_x = 360
        else:
            _x, _y, width, _h = home_button.bounds
            self.title_x = _x + width
            self.status_x = 360


def _tile_from(spec):
    bounds = (spec["x"], spec["y"], spec["w"], spec["h"])
    kind = spec["type"]
    if kind == "toggle":
        return ToggleTile(
            spec["id"],
            bounds,
            spec["label"],
            spec["entity_id"],
            spec["action_id"],
            needs_confirm=bool(spec.get("confirm")),
            needs_pin=bool(spec.get("pin")),
        )
    if kind == "sensor":
        return SensorTile(spec["id"], bounds, spec["label"], spec["entity_id"])
    if kind == "nav":
        return NavTile(spec["id"], bounds, spec["label"], spec["action_id"])
    raise ValueError("unknown tile type")


def load_config(path):
    with open(path, "rb") as handle:
        raw = json.loads(handle.read().decode())
    pages = {}
    order = []
    for spec in raw["pages"]:
        button = None
        if "home_button" in spec:
            box = spec["home_button"]
            button = HomeButton((box["x"], box["y"], box["w"], box["h"]))
        page = Page(
            spec["id"],
            spec["title"],
            [_tile_from(tile) for tile in spec["tiles"]],
            int(spec.get("header_h", 0)),
            int(spec.get("status_bar_h", 0)),
            button,
        )
        pages[page.page_id] = page
        order.append(page.page_id)
    return {
        "panel_id": raw["panel_id"],
        "bridge_host": raw["bridge_host"],
        "bridge_port": int(raw["bridge_port"]),
        "screen": raw.get("screen", {"w": SCREEN_W, "h": SCREEN_H}),
        "pages": pages,
        "order": order,
    }


def entity_ids(pages):
    found = []
    for page in pages.values():
        for tile in page.tiles:
            entity_id = getattr(tile, "entity_id", None)
            if entity_id and entity_id not in found:
                found.append(entity_id)
    return found


def action_entities(pages):
    """Map an action id to the entity id it flips. Page links are left out."""
    found = {}
    for page in pages.values():
        for tile in page.tiles:
            action_id = getattr(tile, "action_id", None)
            entity_id = getattr(tile, "entity_id", None)
            if action_id and entity_id and not action_id.startswith("page."):
                found[action_id] = entity_id
    return found
