"""Dev-image OTA: manifest pages, hash checks, staging, battery skip, rollback."""

from __future__ import annotations

import hashlib
import json
import os

from bridge.config import load_public_data
from bridge.ota import OtaStore, collect_files, path_allowed, write_bundle
from bridge.protocol import MAX_LINE, CounterLog, PanelProtocol, sign
from firmware.ota import Ota, parse_manifest_page
from firmware.sources.hmacutil import hmac_sha256, to_hex
from tests.bridge_lab import public_example
from tests.test_bridge_protocol import FakeSource


PANEL_ID = "panel-example"
KEY = bytes.fromhex("ab" * 32)


class ProtoTransport:
    def __init__(self, protocol):
        self.protocol = protocol
        self.calls = []

    def request(self, payload):
        self.calls.append(payload)
        reply = self.protocol.handle(payload)
        line = json.dumps(reply).encode("utf-8") + b"\n"
        assert len(line) <= MAX_LINE
        return reply


def _sign_panel(message):
    return to_hex(hmac_sha256(KEY, message))


def _write(path, data):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    handle = open(path, "wb")
    try:
        handle.write(data)
    finally:
        handle.close()


def _read(path):
    handle = open(path, "rb")
    try:
        return handle.read()
    finally:
        handle.close()


def _bundle(tmp, files, version="dev-1"):
    root = tmp / "bundle"
    root.mkdir()
    for rel, data in files.items():
        _write(str(root / rel), data)
    store = OtaStore(str(root))
    manifest = store.manifest()
    if version is not None:
        manifest = {"version": version, "files": manifest["files"]}
        # Serve the requested version by writing a sidecar the store ignores.
        # Tests that need a fixed version wrap the store.
    return store, manifest


class FixedStore:
    def __init__(self, inner, version):
        self.inner = inner
        self.version = version

    def manifest(self):
        data = self.inner.manifest()
        data["version"] = self.version
        return data

    def read_chunk(self, path, offset):
        return self.inner.read_chunk(path, offset)


def _protocol(tmp_path, store):
    policy = load_public_data(public_example())
    return PanelProtocol(
        {PANEL_ID: KEY},
        policy,
        CounterLog(str(tmp_path / "counters.json")),
        FakeSource(),
        ota=store,
    )


def _live_tree(tmp):
    live = tmp / "live"
    live.mkdir()
    _write(str(live / "main.py"), b"print('old')\n")
    _write(str(live / "firmware" / "main.py"), b"OLD = 1\n")
    _write(str(live / "site.local"), b"keep-site\n")
    _write(str(live / "local" / "counter"), b"9\n")
    _write(str(live / "local" / "panel.keys"), b"PHPK1.panel-example." + (b"ab" * 32) + b"\n")
    return live


def test_path_allowed_excludes_secrets():
    assert path_allowed("main.py")
    assert path_allowed("firmware/ota.py")
    assert path_allowed("firmware/sources/bridge.py")
    assert path_allowed("tests/bench/gauge.py")
    assert not path_allowed("site.local")
    assert not path_allowed("local/panel.keys")
    assert not path_allowed("local/counter")
    assert not path_allowed("firmware/../site.local")
    assert not path_allowed("/etc/passwd")
    assert not path_allowed("firmware/PLAN_v0.md")


def test_collect_files_skips_secrets(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _write(str(src / "main.py"), b"print(1)\n")
    _write(str(src / "firmware" / "ota.py"), b"OTA = 1\n")
    _write(str(src / "site.local"), b"keep-site\n")
    _write(str(src / "local" / "panel.keys"), b"secret-key\n")
    _write(str(src / "local" / "counter"), b"3\n")
    files = collect_files(str(src))
    paths = [item["path"] for item in files]
    assert "main.py" in paths
    assert "firmware/ota.py" in paths
    assert "site.local" not in paths
    assert "local/panel.keys" not in paths
    assert "local/counter" not in paths


def test_manifest_parse_and_reject_bad_path():
    good = {
        "ok": True,
        "version": "dev-1",
        "page": 0,
        "pages": 1,
        "files": [
            {
                "path": "firmware/main.py",
                "size": 4,
                "sha256": "a" * 64,
            }
        ],
    }
    version, page, pages, files = parse_manifest_page(good)
    assert version == "dev-1"
    assert page == 0
    assert pages == 1
    assert files[0]["path"] == "firmware/main.py"
    bad = dict(good)
    bad["files"] = [{"path": "local/counter", "size": 1, "sha256": "b" * 64}]
    try:
        parse_manifest_page(bad)
        raised = False
    except ValueError:
        raised = True
    assert raised


def test_manifest_pages_fit_line_cap(tmp_path):
    store, _manifest = _bundle(
        tmp_path,
        {
            "main.py": b"print('new')\n",
            "firmware/main.py": b"NEW = 1\n",
            "firmware/ota.py": b"OTA = 2\n",
        },
        version="dev-2",
    )
    protocol = _protocol(tmp_path, FixedStore(store, "dev-2"))
    page = 0
    pages = 1
    seen = []
    while page < pages:
        message = ("%s|ota_manifest|%s" % (PANEL_ID, page)).encode("utf-8")
        reply = protocol.handle(
            {
                "op": "ota_manifest",
                "panel_id": PANEL_ID,
                "page": page,
                "sig": sign(KEY, message).hex(),
            }
        )
        assert reply["ok"] is True
        line = json.dumps(reply).encode("utf-8") + b"\n"
        assert len(line) <= MAX_LINE
        pages = reply["pages"]
        seen.extend(reply["files"])
        page += 1
    paths = [item["path"] for item in seen]
    assert "main.py" in paths
    assert "firmware/ota.py" in paths


def test_repo_bundle_pages_fit_line_cap():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    store = OtaStore(root)
    protocol_files = store.manifest()["files"]
    assert protocol_files
    from bridge.ota import manifest_pages

    pages = manifest_pages(store.manifest())
    version = store.manifest()["version"]
    index = 0
    while index < len(pages):
        reply = {
            "ok": True,
            "version": version,
            "page": index,
            "pages": len(pages),
            "files": pages[index],
        }
        line = json.dumps(reply).encode("utf-8") + b"\n"
        assert len(line) <= MAX_LINE
        index += 1
    paths = [item["path"] for item in protocol_files]
    assert "site.local" not in paths
    assert "firmware/ota.py" in paths
    blob = json.dumps(protocol_files)
    assert "panel.keys" not in blob
    assert "local/counter" not in blob


def test_chunk_refuses_secret_path(tmp_path):
    store, _manifest = _bundle(tmp_path, {"main.py": b"print(1)\n"})
    protocol = _protocol(tmp_path, store)
    path = "local/counter"
    message = ("%s|ota_chunk|%s|%s" % (PANEL_ID, path, 0)).encode("utf-8")
    reply = protocol.handle(
        {
            "op": "ota_chunk",
            "panel_id": PANEL_ID,
            "path": path,
            "offset": 0,
            "sig": sign(KEY, message).hex(),
        }
    )
    assert reply["ok"] is False
    assert reply["error"] == "unknown_file"


def test_hash_mismatch_rejects_and_leaves_live_files(tmp_path):
    live = _live_tree(tmp_path)
    store, _manifest = _bundle(
        tmp_path,
        {"main.py": b"print('new')\n", "firmware/main.py": b"NEW = 1\n"},
    )
    protocol = _protocol(tmp_path, FixedStore(store, "dev-hash"))
    transport = ProtoTransport(protocol)

    class Tamper(ProtoTransport):
        def request(self, payload):
            reply = ProtoTransport.request(self, payload)
            if payload.get("op") == "ota_manifest" and reply.get("ok"):
                files = []
                for item in reply["files"]:
                    copy = dict(item)
                    copy["sha256"] = "0" * 64
                    files.append(copy)
                reply = dict(reply)
                reply["files"] = files
            return reply

    resets = []
    ota = Ota(
        root=str(live),
        reset=lambda: resets.append(1),
        battery_v=lambda: 3.9,
        transport=Tamper(protocol),
        panel_id=PANEL_ID,
        key=KEY,
    )
    outcome = ota.apply()
    assert outcome == "failed"
    assert ota.state == "failed"
    assert ota.reason == "hash"
    assert _read(str(live / "main.py")) == b"print('old')\n"
    assert _read(str(live / "firmware" / "main.py")) == b"OLD = 1\n"
    assert _read(str(live / "site.local")) == b"keep-site\n"
    assert _read(str(live / "local" / "counter")) == b"9\n"
    assert resets == []


def test_partial_download_leaves_live_files(tmp_path):
    live = _live_tree(tmp_path)
    store, _manifest = _bundle(
        tmp_path,
        {"main.py": b"print('new')\n", "firmware/main.py": b"NEW = 1\n"},
    )
    protocol = _protocol(tmp_path, FixedStore(store, "dev-partial"))

    class FailSecond(ProtoTransport):
        def __init__(self, protocol):
            ProtoTransport.__init__(self, protocol)
            self.chunks = 0

        def request(self, payload):
            if payload.get("op") == "ota_chunk":
                self.chunks += 1
                if self.chunks > 1:
                    raise OSError("cut")
            return ProtoTransport.request(self, payload)

    ota = Ota(
        root=str(live),
        reset=lambda: None,
        battery_v=lambda: 3.9,
        transport=FailSecond(protocol),
        panel_id=PANEL_ID,
        key=KEY,
    )
    outcome = ota.apply()
    assert outcome == "failed"
    assert _read(str(live / "main.py")) == b"print('old')\n"
    assert _read(str(live / "firmware" / "main.py")) == b"OLD = 1\n"
    assert _read(str(live / "site.local")) == b"keep-site\n"


def test_low_battery_skips_download(tmp_path):
    live = _live_tree(tmp_path)
    store, _manifest = _bundle(tmp_path, {"main.py": b"print('new')\n"})
    protocol = _protocol(tmp_path, FixedStore(store, "dev-batt"))
    transport = ProtoTransport(protocol)
    ota = Ota(
        root=str(live),
        reset=lambda: None,
        battery_v=lambda: 3.3,
        transport=transport,
        panel_id=PANEL_ID,
        key=KEY,
    )
    outcome = ota.apply()
    assert outcome == "battery"
    assert transport.calls == []
    assert _read(str(live / "main.py")) == b"print('old')\n"


def test_successful_swap_and_rollback(tmp_path):
    live = _live_tree(tmp_path)
    new_main = b"print('new')\n"
    new_fw = b"NEW = 1\n"
    store, _manifest = _bundle(
        tmp_path,
        {"main.py": new_main, "firmware/main.py": new_fw},
    )
    protocol = _protocol(tmp_path, FixedStore(store, "dev-ok"))
    resets = []
    ota = Ota(
        root=str(live),
        reset=lambda: resets.append(1),
        battery_v=lambda: 3.9,
        transport=ProtoTransport(protocol),
        panel_id=PANEL_ID,
        key=KEY,
    )
    outcome = ota.apply()
    assert outcome == "reset"
    assert resets == [1]
    assert _read(str(live / "main.py")) == new_main
    assert _read(str(live / "firmware" / "main.py")) == new_fw
    assert _read(str(live / "site.local")) == b"keep-site\n"
    assert _read(str(live / "local" / "counter")) == b"9\n"
    assert ota.boot_marker() == "pending"
    assert ota.current_version() == "dev-ok"

    first = Ota(root=str(live), reset=lambda: resets.append(2), battery_v=lambda: 3.9)
    assert first.recover_on_boot() == "pending"
    assert first.boot_marker() == "pending"

    second = Ota(root=str(live), reset=lambda: resets.append(3), battery_v=lambda: 3.9)
    assert second.recover_on_boot() == "rolled back"
    assert _read(str(live / "main.py")) == b"print('old')\n"
    assert _read(str(live / "firmware" / "main.py")) == b"OLD = 1\n"
    assert _read(str(live / "site.local")) == b"keep-site\n"
    assert _read(str(live / "local" / "panel.keys")).startswith(b"PHPK1.panel-example.")
    assert second.state == "rolled back"
    assert resets[-1] == 3


def test_mark_good_stops_rollback(tmp_path):
    live = _live_tree(tmp_path)
    ota = Ota(root=str(live), reset=lambda: None)
    _write(str(live / "ota" / "boot"), b"pending")
    ota.mark_good()
    assert ota.boot_marker() == "good"
    again = Ota(root=str(live), reset=lambda: None)
    assert again.recover_on_boot() == "ok"


def test_same_version_skips(tmp_path):
    live = _live_tree(tmp_path)
    store, _manifest = _bundle(tmp_path, {"main.py": b"print('new')\n"})
    protocol = _protocol(tmp_path, FixedStore(store, "dev-same"))
    ota = Ota(
        root=str(live),
        reset=lambda: None,
        battery_v=lambda: 3.9,
        transport=ProtoTransport(protocol),
        panel_id=PANEL_ID,
        key=KEY,
    )
    _write(str(live / "ota" / "version"), b"dev-same")
    assert ota.apply() == "same"
    assert _read(str(live / "main.py")) == b"print('old')\n"


def test_status_ota_words():
    from firmware.status import status_lines

    reading = {"vcell_v": 3.84, "soc_pct": 80.0}
    lines = status_lines(1, reading, (0, 0, 0), False, "ok", "ota idle")
    assert lines[3] == "ota idle"
    lines = status_lines(1, reading, (0, 0, 0), False, "ok", "ota 2/5")
    assert lines[3] == "ota 2/5"
    lines = status_lines(1, reading, (0, 0, 0), True, "ok", "ota fail hash")
    assert lines[3] == "charge me"


def test_write_bundle_script_layout(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _write(str(src / "main.py"), b"print(1)\n")
    _write(str(src / "firmware" / "ota.py"), b"x=1\n")
    _write(str(src / "site.local"), b"nope\n")
    out = tmp_path / "out"
    manifest = write_bundle(str(src), str(out), version="dev-script")
    assert manifest["version"] == "dev-script"
    assert (out / "manifest.json").is_file()
    assert (out / "main.py").is_file()
    assert not (out / "site.local").exists()
    digest = hashlib.sha256(b"print(1)\n").hexdigest()
    paths = {item["path"]: item for item in manifest["files"]}
    assert paths["main.py"]["sha256"] == digest


def test_ota_off_without_dir(tmp_path):
    protocol = _protocol(tmp_path, None)
    message = ("%s|ota_manifest|%s" % (PANEL_ID, 0)).encode("utf-8")
    reply = protocol.handle(
        {
            "op": "ota_manifest",
            "panel_id": PANEL_ID,
            "page": 0,
            "sig": sign(KEY, message).hex(),
        }
    )
    assert reply["error"] == "ota_off"
