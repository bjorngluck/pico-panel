"""Join Wi-Fi, set the clock from ntp_host, then TLS and one subscribe.

Missing or failing config leaves the caller running. Keys and the Wi-Fi
PSK are never logged. TLS starts only after NTP succeeds. A blank
ntp_host uses pool.ntp.org. A blank bridge_ca_file uses local/bench-ca.pem.
A blank bridge_port uses 8443.
"""

from firmware import config
from firmware.sources.atomic import atomic_write
from firmware.sources.bridge import BridgeClient, TcpTransport
from firmware.sources.counter import CounterStore
from firmware.sources.keyfile import load_key_file, parse_key_line

SITE_PATH = "site.local"
KEY_PATH = "local/panel.keys"
COUNTER_PATH = "local/counter"
DEFAULT_NTP_HOST = "pool.ntp.org"
DEFAULT_BRIDGE_CA = "local/bench-ca.pem"
DEFAULT_BRIDGE_PORT = "8443"

REQUIRED = (
    "wifi_ssid",
    "wifi_psk",
    "bridge_host",
)


def _read_text(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def load_site(path=SITE_PATH):
    """Return a dict of site.local keys, or None when the file is missing."""
    try:
        text = _read_text(path)
    except OSError:
        return None
    cfg = {}
    for line in text.split("\n"):
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, val = item.split("=", 1)
        cfg[key.strip()] = val.strip()
    return cfg


def parse_ids(text):
    ids = []
    if not text:
        return ids
    for part in text.split(","):
        item = part.strip()
        if item and item not in ids:
            ids.append(item)
    return ids


def with_defaults(cfg):
    """Fill omitted or blank NTP, CA, and port values. Placeholders stay."""
    if not cfg:
        return cfg
    out = {}
    for key in cfg:
        out[key] = cfg[key]
    ntp_host = str(out.get("ntp_host") or "").strip()
    if not ntp_host:
        out["ntp_host"] = DEFAULT_NTP_HOST
    ca_file = str(out.get("bridge_ca_file") or "").strip()
    if not ca_file:
        out["bridge_ca_file"] = DEFAULT_BRIDGE_CA
    port_text = str(out.get("bridge_port") or "").strip()
    if not port_text:
        out["bridge_port"] = DEFAULT_BRIDGE_PORT
    return out


def site_ready(cfg):
    cfg = with_defaults(cfg)
    if not cfg:
        return False
    for key in REQUIRED:
        value = cfg.get(key) or ""
        if not value or value.startswith("<"):
            return False
    host = cfg.get("bridge_host") or ""
    if "://" in host:
        return False
    ntp_host = cfg.get("ntp_host") or ""
    if not ntp_host or ntp_host.startswith("<") or "://" in ntp_host:
        return False
    ca_file = cfg.get("bridge_ca_file") or ""
    if not ca_file or ca_file.startswith("<"):
        return False
    return True


class DeviceWifi:
    """Non-blocking STA connect. start() returns at once."""

    def __init__(self, wlan):
        self.wlan = wlan

    def start(self, ssid, psk):
        self.wlan.active(True)
        if not self.wlan.isconnected():
            self.wlan.connect(ssid, psk)

    def connected(self):
        return bool(self.wlan.isconnected())


def device_ntp(host):
    import ntptime

    ntptime.host = host
    seconds = config.LINK_NTP_TIMEOUT_MS // 1000
    if seconds < 1:
        seconds = 1
    ntptime.timeout = seconds
    try:
        ntptime.settime()
    except Exception:
        return False
    return True


class Link:
    def __init__(
        self,
        site_path=SITE_PATH,
        key_path=KEY_PATH,
        counter_path=COUNTER_PATH,
        wifi=None,
        ntp=None,
        make_transport=None,
        ticks_diff=None,
        log=None,
        wlan=None,
    ):
        self.site_path = site_path
        self.key_path = key_path
        self.counter_path = counter_path
        self.wifi = wifi
        if self.wifi is None and wlan is not None:
            self.wifi = DeviceWifi(wlan)
        self.ntp = ntp or device_ntp
        self.make_transport = make_transport
        self.ticks_diff = ticks_diff
        self.log = log
        self.state = "no cfg"
        self.cfg = None
        self.panel_id = None
        self._key = None
        self.counter = None
        self.client = None
        self.transport = None
        self._volts = None
        self._wifi_started = False
        self._wifi_t0 = None
        self._ntp_ok = False
        self._subscribed = False
        self._backoff = config.LINK_RETRY_MS
        self._wait_from = None
        self.states = {}
        self._refresh_from = None
        self._need_pair = False
        self._load()

    def _say(self, line):
        if self.log is None:
            return
        text = str(line)
        if self.cfg:
            secret = self.cfg.get("wifi_psk") or ""
            if secret and secret in text:
                return
            pair_secret = self.cfg.get("pair_secret") or ""
            if pair_secret and pair_secret in text:
                return
        if self._key is not None:
            return
        self.log(text)

    def battery_v(self):
        return self._volts

    def state_text(self):
        return self.state

    def tile_ids(self):
        if not self.cfg:
            return []
        return parse_ids(self.cfg.get("bridge_ids") or "")

    def tile_labels(self):
        from firmware.tiles import parse_pairs

        if not self.cfg:
            return {}
        return parse_pairs(self.cfg.get("tile_labels") or "")

    def tile_actions(self):
        from firmware.tiles import parse_pairs

        if not self.cfg:
            return {}
        return parse_pairs(self.cfg.get("tile_actions") or "")

    def call(self, action_id):
        """HMAC call through the live client. Never raises."""
        if self.client is None or self.state != "ok":
            return {"ok": False, "error": "link"}
        try:
            reply = self.client.call(action_id)
        except Exception:
            return {"ok": False, "error": "link"}
        if not isinstance(reply, dict):
            return {"ok": False, "error": "link"}
        return reply

    def refresh_states(self):
        client = self.client
        if client is None:
            return False
        refresh = getattr(client, "refresh", None)
        if refresh is None:
            return False
        try:
            refresh()
        except Exception:
            return False
        return True

    def _diff(self, later, earlier):
        if self.ticks_diff is None:
            return later - earlier
        return self.ticks_diff(later, earlier)

    def _load(self):
        cfg = with_defaults(load_site(self.site_path))
        if not site_ready(cfg):
            self.state = "no cfg"
            self.cfg = None
            return
        self.cfg = cfg
        try:
            panel_id, key = load_key_file(self.key_path)
        except (OSError, ValueError):
            pair_secret = str(cfg.get("pair_secret") or "").strip()
            if pair_secret and not pair_secret.startswith("<"):
                self._need_pair = True
                self._key = None
                self.panel_id = None
                self.state = "wifi"
                return
            self.state = "no key"
            self._key = None
            return
        self._need_pair = False
        self.panel_id = panel_id
        self._key = key
        self.counter = CounterStore(self.counter_path, battery_v=self.battery_v)
        if self.counter.corrupt:
            self.state = "fail"
            return
        self.state = "wifi"

    def _fail(self, now):
        self._drop_tls()
        self._wifi_started = False
        self._wifi_t0 = None
        self._subscribed = False
        self._refresh_from = None
        self.state = "retry"
        self._wait_from = now
        nxt = self._backoff * 2
        if nxt > config.LINK_BACKOFF_MAX_MS:
            nxt = config.LINK_BACKOFF_MAX_MS
        self._backoff = nxt

    def _drop_tls(self):
        transport = self.transport
        self.transport = None
        self.client = None
        if transport is None:
            return
        drop = getattr(transport, "_drop", None)
        if drop is not None:
            drop()

    def _waiting(self, now):
        if self._wait_from is None:
            return False
        delay = self._backoff // 2
        if delay < config.LINK_RETRY_MS:
            delay = config.LINK_RETRY_MS
        if self._diff(now, self._wait_from) < delay:
            return True
        self._wait_from = None
        return False

    def tick(self, now, voltage=None):
        """Advance one step. Never raises. TLS stays off until NTP succeeds."""
        try:
            self._volts = voltage
            self._tick(now)
        except Exception:
            try:
                self._fail(now)
            except Exception:
                self.state = "fail"

    def _tick(self, now):
        if self.state in ("no cfg", "no key"):
            return
        if self.counter is not None and self.counter.corrupt:
            self.state = "fail"
            return
        if self._waiting(now):
            if self.state != "pair fail":
                self.state = "retry"
            return
        if self.state == "ok" and self._subscribed:
            if self.wifi is not None and not self.wifi.connected():
                self._ntp_ok = False
                self._fail(now)
                return
            self._maybe_refresh(now)
            return
        if self.wifi is None:
            self.state = "fail"
            return
        if not self.wifi.connected():
            self.state = "wifi"
            if not self._wifi_started:
                self.wifi.start(self.cfg["wifi_ssid"], self.cfg["wifi_psk"])
                self._wifi_started = True
                self._wifi_t0 = now
                return
            if self._wifi_t0 is not None:
                waited = self._diff(now, self._wifi_t0)
                if waited >= config.LINK_WIFI_TIMEOUT_MS:
                    self._fail(now)
            return
        self._wifi_started = False
        if not self._ntp_ok:
            self.state = "ntp"
            host = self.cfg.get("ntp_host") or DEFAULT_NTP_HOST
            if not host:
                self._fail(now)
                return
            ok = self.ntp(host)
            if not ok:
                self._fail(now)
                return
            self._ntp_ok = True
        if not self._ntp_ok:
            return
        if self._subscribed:
            self.state = "ok"
            self._backoff = config.LINK_RETRY_MS
            return
        self.state = "tls"
        try:
            self._open_and_subscribe()
        except Exception:
            if self._need_pair:
                self._pair_fail(now)
                return
            raise
        self._subscribed = True
        self.state = "ok"
        self._backoff = config.LINK_RETRY_MS

    def _open_and_subscribe(self):
        host = self.cfg["bridge_host"]
        port_text = self.cfg.get("bridge_port") or DEFAULT_BRIDGE_PORT
        port = int(port_text)
        ca_file = self.cfg["bridge_ca_file"]
        if self.make_transport is not None:
            transport = self.make_transport(host, port, ca_file)
        else:
            transport = TcpTransport(
                host,
                port,
                ca_file=ca_file,
                server_hostname=host,
                timeout=config.LINK_TLS_TIMEOUT_S,
            )
        self.transport = transport
        if self._need_pair:
            self._pair_now(transport)
        client = BridgeClient(self.panel_id, self._key, self.counter, transport)
        ids = parse_ids(self.cfg.get("bridge_ids") or "")
        client.subscribe(ids, self._on_state)
        self.client = client

    def _pair_allowed(self):
        volts = self._volts
        if volts is None:
            return True
        try:
            return float(volts) >= 3.4
        except (TypeError, ValueError):
            return True

    def _pair_fail(self, now):
        self._drop_tls()
        self._wifi_started = False
        self._wifi_t0 = None
        self._subscribed = False
        self._refresh_from = None
        self.state = "pair fail"
        self._wait_from = now
        nxt = self._backoff * 2
        if nxt > config.LINK_BACKOFF_MAX_MS:
            nxt = config.LINK_BACKOFF_MAX_MS
        self._backoff = nxt

    def _pair_now(self, transport):
        from firmware.setup_ap import drop_pair_secret

        if not self._pair_allowed():
            raise ValueError("pair fail")
        try:
            loaded_id, key = load_key_file(self.key_path)
        except (OSError, ValueError):
            loaded_id = None
            key = None
        if loaded_id is not None:
            self.panel_id = loaded_id
            self._key = key
            self.counter = CounterStore(self.counter_path, battery_v=self.battery_v)
            if self.counter.corrupt:
                raise ValueError("pair fail")
            self._need_pair = False
            return
        secret = str((self.cfg or {}).get("pair_secret") or "").strip()
        if not secret:
            raise ValueError("pair fail")
        helper = BridgeClient(None, None, None, transport)
        panel_id, key_line = helper.pair(secret)
        parse_key_line(key_line)
        atomic_write(self.key_path, (key_line + "\n").encode())
        if not drop_pair_secret(self.site_path, battery_v=self.battery_v):
            raise ValueError("pair fail")
        loaded_id, key = load_key_file(self.key_path)
        if loaded_id != panel_id:
            raise ValueError("pair fail")
        self.panel_id = loaded_id
        self._key = key
        self.counter = CounterStore(self.counter_path, battery_v=self.battery_v)
        if self.counter.corrupt:
            raise ValueError("pair fail")
        if self.cfg is not None and "pair_secret" in self.cfg:
            del self.cfg["pair_secret"]
        self._need_pair = False

    def _on_state(self, entity_id, state):
        if not entity_id:
            return
        if isinstance(state, dict):
            self.states[entity_id] = state
        else:
            self.states[entity_id] = {"value": state}

    def _maybe_refresh(self, now):
        if self._refresh_from is None:
            self._refresh_from = now
            return
        if self._diff(now, self._refresh_from) < config.TILE_REFRESH_MS:
            return
        self._refresh_from = now
        if not self.refresh_states():
            self._fail(now)
