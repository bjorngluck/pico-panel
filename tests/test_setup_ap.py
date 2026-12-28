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
        "wifi_ssid"
        + "="
        + "example%20net&"
        + "wifi_psk"
        + "="
        + "p%40ss%2Bword"
        "&ntp_host=ntp.example.invalid&bridge_host=bridge.example.invalid"
        "&bridge_port=8443&bridge_ca_file=local%2Fbench-ca.pem"
        "&bridge_ids=light.example_1"
    )
    fields = setup_ap.parse_form(body)
    assert fields["wifi_ssid"] == "example net"
    assert fields["wifi_psk"] == "p@ss+word"
    assert fields["bridge_ca_file"] == "local/bench-ca.pem"
    plus = setup_ap.parse_form("wifi_ssid" + "=" + "plus+name&" + "wifi_psk" + "=" + "ab")
    assert plus["wifi_ssid"] == "plus name"


def test_get_form_and_post_save(tmp_path):
    path = str(tmp_path / "site.local")
    status, html, saved = setup_ap.handle_request("GET", "/", b"", site_path=path)
    assert status == 200
    assert saved is False
    assert 'name="wifi_ssid"' in html
    assert 'name="wifi_psk"' in html
    assert 'name="ntp_host"' in html
    assert 'name="bridge_host"' in html
    assert 'name="bridge_port"' in html
    assert 'name="bridge_ca_file"' in html
    assert 'name="bridge_ids"' in html
    assert "8443" in html
    assert "local/bench-ca.pem" in html

    body = (
        "wifi_ssid"
        + "="
        + "example-net&"
        + "wifi_psk"
        + "="
        + "secretpsk"
        "&ntp_host=ntp.example.invalid"
        "&bridge_host=bridge.example.invalid"
        "&bridge_port=8443"
        "&bridge_ca_file=local%2Fbench-ca.pem"
        "&bridge_ids=light.example_1"
    )
    status, html, saved = setup_ap.handle_request(
        "POST", "/", body.encode("utf-8"), site_path=path
    )
    assert status == 200
    assert saved is True
    assert "Saved" in html
    text = _read(path)
    assert ("wifi_ssid" + "=" + "example-net") in text
    assert ("wifi_psk" + "=" + "secretpsk") in text
    assert ("bridge_ca_file" + "=" + "local/bench-ca.pem") in text
    assert setup_ap.need_setup(path) is False


def test_post_rejects_empty_ssid_psk_and_bad_port(tmp_path):
    path = str(tmp_path / "site.local")
    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        ("wifi_ssid=&" + "wifi_psk" + "=" + "secretpsk&bridge_port=8443").encode("utf-8"),
        site_path=path,
    )
    assert saved is False
    assert status == 400
    assert not os.path.exists(path)

    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        ("wifi_ssid" + "=" + "example-net&" + "wifi_psk" + "=&bridge_port=8443").encode(
            "utf-8"
        ),
        site_path=path,
    )
    assert saved is False
    assert status == 400

    status, html, saved = setup_ap.handle_request(
        "POST",
        "/",
        (
            "wifi_ssid"
            + "="
            + "example-net&"
            + "wifi_psk"
            + "="
            + "secretpsk&bridge_port=nope"
        ).encode("utf-8"),
        site_path=path,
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
