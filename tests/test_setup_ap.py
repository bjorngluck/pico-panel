"""Host checks for phone Wi-Fi setup and the flash dry-run."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from firmware import setup_ap


def _write(path, text):
    handle = open(path, "w")
    try:
        handle.write(text)
    finally:
        handle.close()


def _read(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def _key_line():
    return "PHPK1.panel-example." + ("ab" * 32)


def _write_key(path):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.mkdir(folder)
    _write(path, _key_line() + "\n")


def _setup_body(
    name="example-net",
    password="secretpsk",
    host="bridge.example.invalid",
    key=None,
    extra="",
    pair_secret=None,
):
    body = (
        "ssid"
        + "="
        + name
        + "&password="
        + password
        + "&bridge_host="
        + host
    )
    secret = pair_secret if pair_secret is not None else key
    if secret is not None:
        body = body + "&pair_secret=" + secret
    if extra:
        body = body + extra
    return body


def test_need_setup_missing_unreadable_and_placeholder(tmp_path):
    missing = str(tmp_path / "missing-site")
    assert setup_ap.need_setup(missing) is True

    unread = tmp_path / "dir-site"
    unread.mkdir()
    assert setup_ap.need_setup(str(unread)) is True

    placeholder = tmp_path / "placeholder-site"
    _write(
        str(placeholder),
        "wifi_ssid" + "=" + "<wifi-ssid>\n" + "wifi_psk" + "=" + "<wifi-psk>\n",
    )
    assert setup_ap.need_setup(str(placeholder)) is True

    empty = tmp_path / "empty-site"
    _write(str(empty), "wifi_ssid" + "=" + "\n" + "wifi_psk" + "=" + "secretpsk\n")
    assert setup_ap.need_setup(str(empty)) is True

    ready = tmp_path / "ready-site"
    _write(
        str(ready),
        "wifi_ssid" + "=" + "example-net\n" + "wifi_psk" + "=" + "secretpsk\n",
    )
    assert setup_ap.need_setup(str(ready)) is False


def test_session_password_is_fresh_and_unambiguous():
    first = setup_ap.session_password(bytes([0, 1, 2, 3, 4, 5, 6, 7]))
    second = setup_ap.session_password(bytes([8, 9, 10, 11, 12, 13, 14, 15]))
    assert len(first) == 8
    assert len(second) == 8
    assert first != second
    alphabet = "abcdefghijkmnpqrstuvwxyz23456789"
    for char in first + second:
        assert char in alphabet
    banned = "01loIO"
    for char in first + second:
        assert char not in banned


def test_panel_lines_fit_the_setup_screen():
    lines = setup_ap.panel_lines("abcd2345", "bridge.example.invalid")
    text = "\n".join(lines)
    assert "pico-panel" in text
    assert "abcd2345" in text
    assert setup_ap.AP_IP in text
    assert "bridge.example.invalid" in text
    for line in lines:
        assert len(line) <= 40
    assert len(lines) <= 20


def test_parse_form_url_decoding():
    body = (
        "ssid"
        + "="
        + "example%20net&password=p%40ss%2Bword"
        "&bridge_host=bridge.example.invalid"
        "&ssid_other=plus%2Bname"
    )
    fields = setup_ap.parse_form(body)
    assert fields["ssid"] == "example net"
    assert fields["password"] == "p@ss+word"
    assert fields["ssid_other"] == "plus+name"
    plus = setup_ap.parse_form("ssid" + "=" + "plus+name&password=ab")
    assert plus["ssid"] == "plus name"


def test_get_form_and_post_save(tmp_path):
    path = str(tmp_path / "site.local")
    key_path = str(tmp_path / "local" / "panel.keys")
    status, html, saved = setup_ap.handle_request(
        "GET", "/", b"", site_path=path, key_path=key_path
    )
    assert status == 200
    assert saved is False
    assert "name=ssid" in html
    assert "name=password" in html
    assert "name=bridge_host" in html
    assert "name=pair_secret" in html
    assert "Pairing secret" in html
    assert "name=panel_key" not in html
    assert "Show password" in html
    assert "id=pw" in html
    assert "font-size:22px" in html
    assert "name=ntp_host" not in html
    assert "name=bridge_port" not in html
    assert "name=bridge_ca_file" not in html
    assert "name=bridge_ids" not in html
    assert "bridge.example.invalid" in html

    body = _setup_body(pair_secret="pair-once")
    status, html, saved = setup_ap.handle_request(
        "POST", "/", body.encode("utf-8"), site_path=path, key_path=key_path
    )
    assert status == 200
    assert saved is True
    assert "Saved" in html
    text = _read(path)
    assert ("wifi_ssid" + "=" + "example-net") in text
    assert ("wifi_psk" + "=" + "secretpsk") in text
    assert "bridge_host=bridge.example.invalid" in text
    assert "bridge_port=8443" in text
    assert "pair_secret=pair-once" in text
    assert "ntp_host=" not in text
    assert "bridge_ca_file=" not in text
    assert not os.path.exists(key_path)
    assert setup_ap.need_setup(path) is False


def test_post_rejects_empty_ssid_psk_and_bad_port(tmp_path):
    path = str(tmp_path / "site.local")
    key_path = str(tmp_path / "local" / "panel.keys")
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        ("ssid" + "=&password=secretpsk&bridge_host=bridge.example.invalid").encode(
            "utf-8"
        ),
        site_path=path,
        key_path=key_path,
    )
    assert saved is False
    assert status == 400
    assert not os.path.exists(path)

    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        ("ssid" + "=" + "example-net&password=&bridge_host=bridge.example.invalid").encode(
            "utf-8"
        ),
        site_path=path,
        key_path=key_path,
    )
    assert saved is False
    assert status == 400

    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body(host="bridge.example.invalid:nope", key=_key_line()).encode("utf-8"),
        site_path=path,
        key_path=key_path,
    )
    assert saved is False
    assert status == 400


def test_save_site_atomic_replace_keeps_live_file_until_swap(tmp_path):
    path = str(tmp_path / "site.local")
    _write(
        path,
        "keep=yes\n"
        + "wifi_ssid"
        + "="
        + "old-net\n"
        + "wifi_psk"
        + "="
        + "oldpsk12\n",
    )
    values = {
        "wifi_ssid": "example-net",
        "wifi_psk": "secretpsk",
        "ntp_host": "ntp.example.invalid",
        "bridge_host": "bridge.example.invalid",
        "bridge_port": "8443",
        "bridge_ca_file": "local/bench-ca.pem",
    }
    assert setup_ap.save_site(path, values) is True
    text = _read(path)
    assert "keep=yes" in text
    assert ("wifi_ssid" + "=" + "example-net") in text
    assert ("wifi_psk" + "=" + "secretpsk") in text
    assert not os.path.exists(path + ".tmp")
    source = _read(os.path.join(ROOT, "firmware", "setup_ap.py"))
    assert "os.remove" not in source
    assert ".tmp" in source


def test_save_site_refuses_below_3_4_v(tmp_path):
    path = str(tmp_path / "site.local")
    _write(
        path,
        "wifi_ssid" + "=" + "old-net\n" + "wifi_psk" + "=" + "oldpsk12\n",
    )
    values = {"wifi_ssid": "example-net", "wifi_psk": "secretpsk"}
    assert setup_ap.save_site(path, values, battery_v=lambda: 3.39) is False
    assert "old-net" in _read(path)
    assert setup_ap.save_site(path, values, battery_v=lambda: 3.4) is True
    assert "example-net" in _read(path)


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += float(seconds) if seconds else 1.0


class _FakeAP:
    def __init__(self):
        self.active_flag = False
        self.configs = []
        self.deinited = False

    def config(self, **kwargs):
        self.configs.append(kwargs)

    def active(self, flag=None):
        if flag is None:
            return self.active_flag
        self.active_flag = bool(flag)
        return self.active_flag

    def deinit(self):
        self.deinited = True
        self.active_flag = False


class _FakeSock:
    def __init__(self, clock, timeout_s):
        self.clock = clock
        self.timeout_s = timeout_s
        self.closed = False
        self.bound = None

    def setsockopt(self, *args):
        return None

    def bind(self, addr):
        self.bound = addr

    def listen(self, n):
        return None

    def settimeout(self, value):
        return None

    def accept(self):
        self.clock.now += 1.0
        raise OSError("timed out")

    def close(self):
        self.closed = True


def test_idle_timeout_turns_ap_off(tmp_path):
    clock = _Clock()
    radio = _FakeAP()
    sock = _FakeSock(clock, 5)
    result = setup_ap.run(
        path=str(tmp_path / "site.local"),
        timeout_s=5,
        random_bytes=bytes([1, 2, 3, 4, 5, 6, 7, 8]),
        ap=radio,
        sock=sock,
        clock=clock,
        sleeper=clock.sleep,
    )
    assert result == "timeout"
    assert radio.active_flag is False
    assert radio.deinited is True
    assert sock.closed is True
    assert sock.bound[1] == 80
    assert radio.configs
    assert radio.configs[0].get("essid") == "pico-panel"


def test_setup_ap_source_stays_micropython_safe():
    source = _read(os.path.join(ROOT, "firmware", "setup_ap.py"))
    assert "from __future__" not in source
    assert " from " not in "".join(
        line for line in source.splitlines() if line.strip().startswith("raise ")
    )
    assert "encoding=" not in source
    assert "dupterm" not in source
    assert "GP2" not in source
    assert "KEY1" not in source
    for line in source.splitlines():
        if "print(" in line:
            assert "wifi_psk" not in line
            assert "panel_key" not in line
            assert "pair_secret" not in line


def test_unconfigured_boot_runs_setup(tmp_path):
    from firmware import main as firmware_main

    path = str(tmp_path / "missing-site")
    calls = []
    drawn = []
    resets = []

    def runner(**kwargs):
        calls.append(kwargs)
        draw = kwargs.get("draw")
        if draw is not None:
            draw(setup_ap.panel_lines("abcd2345", "bridge.example.invalid"))
        return "timeout"

    outcome = firmware_main.run_setup_if_needed(
        site_path=path,
        draw=drawn.append,
        reset=lambda: resets.append("reset"),
        runner=runner,
    )
    assert outcome == "timeout"
    assert len(calls) == 1
    assert calls[0]["path"] == path
    assert drawn
    text = "\n".join(drawn[0])
    assert "pico-panel" in text
    assert setup_ap.AP_IP in text
    assert resets == []


def test_configured_boot_skips_setup(tmp_path):
    from firmware import main as firmware_main

    path = tmp_path / "ready-site"
    _write(
        str(path),
        "wifi_ssid" + "=" + "example-net\n" + "wifi_psk" + "=" + "secretpsk\n",
    )
    calls = []

    def runner(**kwargs):
        calls.append(kwargs)
        return "timeout"

    outcome = firmware_main.run_setup_if_needed(
        site_path=str(path),
        runner=runner,
        reset=lambda: calls.append("reset"),
    )
    assert outcome == "skip"
    assert calls == []


def test_setup_timeout_continues_base_loop(tmp_path):
    from firmware import main as firmware_main

    path = str(tmp_path / "missing-site")
    loops = []

    def start_loop():
        loops.append("loop")
        return "loop"

    outcome = firmware_main.run_setup_if_needed(
        site_path=path,
        runner=lambda **kwargs: "timeout",
        reset=lambda: loops.append("reset"),
    )
    result = firmware_main.continue_after_setup(outcome, start_loop)
    assert outcome == "timeout"
    assert result == "loop"
    assert loops == ["loop"]


def test_setup_save_resets_before_the_base_loop(tmp_path):
    from firmware import main as firmware_main

    path = str(tmp_path / "missing-site")
    events = []

    outcome = firmware_main.run_setup_if_needed(
        site_path=path,
        runner=lambda **kwargs: "saved",
        reset=lambda: events.append("reset"),
    )
    result = firmware_main.continue_after_setup(
        outcome, lambda: events.append("loop") or "loop"
    )
    assert outcome == "saved"
    assert result == "saved"
    assert events == ["reset"]


def test_main_keeps_machine_and_network_imports_guarded():
    import ast

    source = _read(os.path.join(ROOT, "firmware", "main.py"))
    tree = ast.parse(source)
    for node in tree.body:
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or "").split(".")[0]]
        assert "machine" not in names
        assert "network" not in names
    assert "KEY1" not in source
    assert "GP2" not in source
    host = __import__("firmware.main", fromlist=["main"])
    saved = list(sys.path)
    try:
        assert host.main() == 0
    finally:
        sys.path[:] = saved


def test_flash_dry_run_lists_firmware_and_excludes_secrets():
    script = os.path.join(ROOT, "flash.sh")
    proc = subprocess.run(
        ["sh", script, "--dry-run"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "main.py -> main.py" in out
    assert "firmware/setup_ap.py -> firmware/setup_ap.py" in out
    assert "firmware/panel.py -> firmware/panel.py" in out
    assert "tests/bench/gauge.py -> tests/bench/gauge.py" in out
    lowered = out.lower()
    assert "site.local" not in lowered
    assert "local/" not in lowered
    assert ".pem" not in lowered
    assert ".key" not in lowered


def test_network_names_ranks_and_deduplicates():
    names = setup_ap.network_names(
        [
            (b"Weak", b"", 1, -80),
            (b"Near", b"", 6, -40),
            (b"Far", b"", 11, -90),
            (b"Mid", b"", 3, -60),
            (b"Near", b"", 6, -55),
            (b"Also", b"", 2, -70),
            (b"Last", b"", 4, -85),
        ],
        limit=5,
    )
    assert names == ["Near", "Mid", "Also", "Weak", "Last"]
    assert "Far" not in names


def test_form_lists_scanned_ssids_and_typed_name_wins():
    html = setup_ap.form_html(["Near", "Mid"])
    assert "type=radio name=ssid" in html
    assert "value=\"Near\" checked" in html
    assert "Mid" in html
    assert "Or type a name" in html
    assert "name=ssid_other" in html
    assert "Show password" in html
    chosen = setup_ap.form_fields(
        {
            "ssid": "Home",
            "ssid_other": "Shed",
            "password": "secretpsk",
            "bridge_host": "bridge.example.invalid",
        }
    )
    assert chosen["wifi_ssid"] == "Shed"


def test_host_port_parsing_defaults_to_8443():
    host_only = setup_ap.split_bridge_host("bridge.example.invalid")
    assert host_only == ("bridge.example.invalid", "8443")
    with_port = setup_ap.split_bridge_host("bridge.example.invalid:9443")
    assert with_port == ("bridge.example.invalid", "9443")
    addr = setup_ap.split_bridge_host("192.0.2.10:8443")
    assert addr == ("192.0.2.10", "8443")
    assert setup_ap.split_bridge_host("bridge.example.invalid:nope") is None
    fields = setup_ap.form_fields(
        {
            "ssid": "example-net",
            "password": "secretpsk",
            "bridge_host": "bridge.example.invalid:9443",
        }
    )
    assert fields["bridge_host"] == "bridge.example.invalid"
    assert fields["bridge_port"] == "9443"


def test_pair_secret_save_and_blank_keeps_existing_key(tmp_path):
    path = str(tmp_path / "site.local")
    key_path = str(tmp_path / "local" / "panel.keys")
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body().encode("utf-8"),
        site_path=path,
        key_path=key_path,
    )
    assert saved is False
    assert status == 400
    assert "pairing secret" in html.lower()
    assert not os.path.exists(key_path)

    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body(pair_secret="pair-once").encode("utf-8"),
        site_path=path,
        key_path=key_path,
    )
    assert status == 200
    assert saved is True
    assert "pair_secret=pair-once" in _read(path)
    assert not os.path.exists(key_path)

    _write_key(key_path)
    _write(path, "wifi_ssid" + "=" + "old-net\n" + "wifi_psk" + "=" + "oldpsk12\n")
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body(name="example-net").encode("utf-8"),
        site_path=path,
        key_path=key_path,
    )
    assert status == 200
    assert saved is True
    assert _read(key_path).strip() == _key_line()
    assert "pair_secret=" not in _read(path)


def test_pair_secret_save_refuses_below_3_4_v(tmp_path):
    path = str(tmp_path / "site.local")
    key_path = str(tmp_path / "local" / "panel.keys")
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body(pair_secret="pair-once").encode("utf-8"),
        site_path=path,
        key_path=key_path,
        battery_v=lambda: 3.39,
    )
    assert saved is False
    assert status == 503
    assert not os.path.exists(path)
    assert not os.path.exists(key_path)
    assert setup_ap.save_panel_key(key_path, _key_line(), battery_v=lambda: 3.39) is False
    assert setup_ap.save_panel_key(key_path, _key_line(), battery_v=lambda: 3.4) is True
    assert _read(key_path).strip() == _key_line()


def test_post_preserves_extra_site_keys(tmp_path):
    path = str(tmp_path / "site.local")
    key_path = str(tmp_path / "local" / "panel.keys")
    _write_key(key_path)
    _write(
        path,
        "ntp_host=ntp.example.invalid\n"
        "bridge_ca_file=local/bench-ca.pem\n"
        "bridge_ids=light.example_1\n"
        "tile_labels=light.example_1:Lamp\n"
        "tile_actions=light.example_1:toggle_example_1\n",
    )
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        _setup_body().encode("utf-8"),
        site_path=path,
        key_path=key_path,
    )
    assert status == 200
    assert saved is True
    text = _read(path)
    assert "ntp_host=ntp.example.invalid" in text
    assert "bridge_ca_file=local/bench-ca.pem" in text
    assert "bridge_ids=light.example_1" in text
    assert "tile_labels=light.example_1:Lamp" in text
    assert "tile_actions=light.example_1:toggle_example_1" in text
    assert ("wifi_ssid" + "=" + "example-net") in text


def test_panel_lines_show_found_networks_when_space_allows():
    lines = setup_ap.panel_lines(
        "abcd2345",
        "bridge.example.invalid",
        ["Near", "Mid", "Also"],
    )
    text = "\n".join(lines)
    assert "found" in text
    assert "Near" in text
    assert "Mid" in text
    for line in lines:
        assert len(line) <= 40
    assert len(lines) <= 20


def test_scan_runs_before_the_access_point(tmp_path):
    clock = _Clock()
    radio = _FakeAP()
    sock = _FakeSock(clock, 5)
    order = []

    def scanner():
        order.append("scan")
        assert radio.active_flag is False
        return ["Near"]

    drawn = []

    def draw(lines):
        order.append("draw")
        drawn.append(lines)

    original = setup_ap.start_ap

    def start(password, ap=None):
        order.append("ap")
        return original(password, ap=ap)

    setup_ap.start_ap = start
    try:
        result = setup_ap.run(
            path=str(tmp_path / "site.local"),
            timeout_s=5,
            random_bytes=bytes([1, 2, 3, 4, 5, 6, 7, 8]),
            ap=radio,
            sock=sock,
            clock=clock,
            sleeper=clock.sleep,
            scanner=scanner,
            draw=draw,
        )
    finally:
        setup_ap.start_ap = original
    assert result == "timeout"
    assert order[:3] == ["scan", "draw", "ap"]
    assert "Near" in "\n".join(drawn[0])


def test_scan_networks_uses_station_rows():
    class _Sta:
        def scan(self):
            return [
                (b"Weak", b"", 1, -80),
                (b"Near", b"", 6, -40),
                (b"Near", b"", 6, -50),
            ]

    assert setup_ap.scan_networks(sta=_Sta()) == ["Near", "Weak"]
