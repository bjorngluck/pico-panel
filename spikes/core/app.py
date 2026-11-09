"""Panel app. Home button and KEY1 share one handler."""

from __future__ import annotations

import os

from spikes.core.display import BandSurface, init_display
from spikes.core.keys import KeyInput
from spikes.core.power import PowerHooks, read_rssi
from spikes.core.prompts import Prompts
from spikes.core.scheduler import Scheduler
from spikes.core.touch import Affine, Debouncer, hit_tile, inside, load_calib, solve_affine
from spikes.sources.fake import FakeSource
from spikes.ui.font8 import draw_text_x2
from spikes.ui.pages import action_entities, entity_ids, load_config

INK = 0xFFFF
HEADER_FACE = 0x1082
HOME_FACE = 0xF800


def _package_root():
    here = os.path.abspath(__file__)
    return os.path.dirname(os.path.dirname(here))


class App:
    def __init__(
        self,
        root=None,
        source=None,
        spi_factory=None,
        dc=None,
        battery_v=None,
        wlan=None,
    ):
        self.root = root or _package_root()
        self.source = source
        self.spi_factory = spi_factory
        self.dc = dc if dc is not None else (lambda _level: None)
        self.battery_v = battery_v if battery_v is not None else (lambda: None)
        self.wlan = wlan
        self._pin_reader = None
        self.display = None
        self.scheduler = None
        self.pages = {}
        self.order = []
        self.page_id = "home"
        self.page = None
        self.state = {}
        self.config = None
        self.prompts = Prompts()
        self.keys = KeyInput(on_short=self.on_home)
        self.power = PowerHooks(on_dim=self._dim, on_off=self._screen_off, on_wake=self._wake)
        self.debouncer = Debouncer()
        self.affine = None
        self._dimmed_flag = False
        self._off_flag = False

    def boot(self, pin_reader=None):
        """Load config and the panel. Does not read KEY1 / GP2."""
        self._pin_reader = pin_reader
        self.keys.boot()
        config_path = self.root + "/config.json"
        self.config = load_config(config_path)
        self.pages = self.config["pages"]
        self.order = self.config["order"]
        calib_path = self.root + "/calib.json"
        try:
            self.affine = load_calib(calib_path)
        except OSError:
            self.affine = Affine(solve_affine([(0, 0, 0, 0), (100, 0, 100, 0), (0, 100, 0, 100)]))
        if self.source is None:
            self.source = FakeSource(action_entities(self.pages))
        self.source.subscribe(entity_ids(self.pages), self._on_entity)
        factory = self.spi_factory or _default_spi
        screen = self.config["screen"]
        self.display = init_display(factory, self.dc, screen["w"], screen["h"])
        self.scheduler = Scheduler(self.display)
        self.page_id = "home"
        self.page = self.pages["home"]
        self._now = 0
        self.power.note_activity(0)

    def start_runtime(self):
        """Arm KEY1. This is the first moment GP2 may be read."""
        reader = self._pin_reader
        if reader is None:
            from spikes.core.keys import device_key_reader

            reader = device_key_reader()
        self.keys.enter_runtime(reader)

    def _on_entity(self, entity_id, value):
        self.state[entity_id] = value
        if self.page is None:
            return
        for tile in self.page.tiles:
            if getattr(tile, "entity_id", None) == entity_id:
                self.scheduler.mark(tile)

    def on_home(self):
        """Cancel a confirm or PIN prompt and show home. No other action."""
        self.prompts.cancel()
        self.show_page("home")
        self.power.note_activity(self._now)

    def show_page(self, page_id):
        self.page_id = page_id
        self.page = self.pages[page_id]
        self.scheduler.clear()
        self.scheduler.mark_all(self.page.tiles)
        self._draw_chrome()

    def _draw_chrome(self):
        page = self.page
        if page.home_button is not None:
            self._draw_header(page)
        elif page.status_bar_h:
            self._draw_status_bar(page)

    def _draw_header(self, page):
        # Header is chrome, not a tile. One window, drawn in 30 px strips.
        self.display.set_window(0, 0, self.display.width, page.header_h)
        band = 0
        while band < page.header_h:
            band_h = 30 if band + 30 <= page.header_h else page.header_h - band
            self.display._clear_strip(self.display.width, band_h)
            surface = BandSurface(self.display, 0, band, self.display.width, band_h)
            surface.fill_rect(0, 0, self.display.width, page.header_h, HEADER_FACE)
            bx, by, bw, bh = page.home_button.bounds
            surface.fill_rect(bx, by, bw, bh, HOME_FACE)
            draw_text_x2(surface, "Home", bx + 8, 22, INK)
            draw_text_x2(surface, page.title, page.title_x + 8, 22, INK)
            status = self.source.status().get("state", "")
            draw_text_x2(surface, status, page.status_x, 22, INK)
            self.display.blit_band(self.display.width, band_h)
            band += band_h

    def _draw_status_bar(self, page):
        height = page.status_bar_h
        self.display.set_window(0, 0, self.display.width, height)
        self.display._clear_strip(self.display.width, height)
        surface = BandSurface(self.display, 0, 0, self.display.width, height)
        surface.fill_rect(0, 0, self.display.width, height, HEADER_FACE)
        status = self.source.status().get("state", "")
        draw_text_x2(surface, status, page.status_x, 6, INK)
        self.display.blit_band(self.display.width, height)

    def _dispatch(self, action_id):
        if not action_id:
            return None
        if action_id.startswith("page."):
            self.show_page(action_id[5:])
            return None
        tile = self._tile_for_action(action_id)
        if tile is not None and tile.needs_confirm and self.prompts.confirm_action != action_id:
            self.prompts.open_confirm(action_id)
            return None
        if tile is not None and tile.needs_pin and self.prompts.pin_action != action_id:
            self.prompts.open_pin(action_id)
            return None
        self.prompts.cancel()
        return self.source.call(action_id)

    def _tile_for_action(self, action_id):
        for page in self.pages.values():
            for tile in page.tiles:
                if getattr(tile, "action_id", None) == action_id:
                    return tile
        return None

    def on_pointer(self, x, y):
        page = self.page
        if page.home_button is not None and inside(page.home_button.bounds, x, y):
            self.on_home()
            return
        tile = hit_tile(x, y, page.tiles)
        if tile is None:
            return
        self._dispatch(tile.on_touch(x, y))

    def feed_touch_screen(self, x, y, pressed, now):
        self._now = now
        self.power.note_activity(now)
        event = self.debouncer.feed(pressed, now)
        if event != "down":
            return None
        self.on_pointer(x, y)
        return (x, y)

    def feed_touch_raw(self, raw_x, raw_y, pressed, now):
        self._now = now
        self.power.note_activity(now)
        event = self.debouncer.feed(pressed, now)
        if event != "down":
            return None
        sx, sy = self.affine.map(raw_x, raw_y)
        x = int(round(sx))
        y = int(round(sy))
        self.on_pointer(x, y)
        return (x, y)

    def tick(self, now):
        self._now = now
        if self.keys.runtime:
            self.keys.poll(now)
        self.power.tick(now)
        if self.scheduler is not None:
            self.scheduler.flush(self.state)
        rssi = read_rssi(self.wlan)
        if rssi is not None:
            print("INFO rssi=%s" % rssi)

    def redraw_all(self):
        self.scheduler.clear()
        self.scheduler.mark_all(self.page.tiles)
        self._draw_chrome()
        return self.scheduler.flush(self.state, full=True)

    def _dim(self):
        self._dimmed_flag = True

    def _screen_off(self):
        self._off_flag = True

    def _wake(self):
        self._dimmed_flag = False
        self._off_flag = False


def _default_spi(baud):
    from spikes.core.display import FakeSPI

    return FakeSPI(baud)
