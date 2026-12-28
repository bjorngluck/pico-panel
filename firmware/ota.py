"""Dev-image OTA. Pull the app bundle from the bridge, verify, swap, roll back.

Production images stay BOOTSEL-only. This module never reads or writes
site.local, local/, keys, or counter files. The manifest is unsigned.
"""

import hashlib
import json
import os

from firmware import config
from firmware.sources.hmacutil import hmac_sha256, to_hex

MAX_LINE = 1024
LOW_CELL_V = config.OTA_LOW_CELL_V

ALLOWED_EXACT = (
    "main.py",
    "tests/bench/gauge.py",
    "tests/bench/display_strip.py",
)


def path_allowed(path):
    if not isinstance(path, str) or not path:
        return False
    if path[0] == "/" or "\\" in path or ".." in path:
        return False
    if path == "site.local" or path.startswith("site.local."):
        return False
    if path == "local" or path.startswith("local/"):
        return False
    parts = path.split("/")
    i = 0
    while i < len(parts):
        if parts[i] == "local" or parts[i] == "__pycache__":
            return False
        i += 1
    for item in ALLOWED_EXACT:
        if path == item:
            return True
    if path.startswith("firmware/") and path.endswith(".py"):
        return True
    return False


def _b64decode(text):
    try:
        import binascii

        return binascii.a2b_base64(text)
    except ImportError:
        import ubinascii

        return ubinascii.a2b_base64(text)


def _join(root, rel):
    if not root:
        return rel
    if root.endswith("/"):
        return root + rel
    return root + "/" + rel


def _dirname(path):
    slash = path.rfind("/")
    if slash <= 0:
        return ""
    return path[:slash]


def _mkdir_p(path):
    if not path or path == "/":
        return
    parts = path.split("/")
    acc = ""
    i = 0
    if path[0] == "/":
        acc = ""
        i = 1
    while i < len(parts):
        part = parts[i]
        i += 1
        if not part:
            continue
        if acc == "":
            acc = "/" + part if path[0] == "/" else part
        else:
            acc = acc + "/" + part
        try:
            os.mkdir(acc)
        except OSError:
            pass


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _read_text(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def _write_text(path, text):
    parent = _dirname(path)
    if parent:
        _mkdir_p(parent)
    handle = open(path, "w")
    try:
        handle.write(text)
        handle.flush()
    finally:
        handle.close()


def _read_bytes(path):
    handle = open(path, "rb")
    try:
        return handle.read()
    finally:
        handle.close()


def _write_bytes(path, data):
    parent = _dirname(path)
    if parent:
        _mkdir_p(parent)
    handle = open(path, "wb")
    try:
        handle.write(data)
        handle.flush()
    finally:
        handle.close()


def _sha256_file(path):
    digest = hashlib.sha256()
    handle = open(path, "rb")
    try:
        while True:
            chunk = handle.read(256)
            if not chunk:
                break
            digest.update(chunk)
    finally:
        handle.close()
    return to_hex(digest.digest())


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _rename(src, dest):
    parent = _dirname(dest)
    if parent:
        _mkdir_p(parent)
    os.rename(src, dest)


def parse_manifest_page(reply):
    """Return (version, page, pages, files) or raise ValueError."""
    if not isinstance(reply, dict) or reply.get("ok") is not True:
        raise ValueError("manifest")
    version = reply.get("version")
    page = reply.get("page")
    pages = reply.get("pages")
    files = reply.get("files")
    if not isinstance(version, str) or not version:
        raise ValueError("version")
    if not isinstance(page, int) or isinstance(page, bool) or page < 0:
        raise ValueError("page")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 1:
        raise ValueError("pages")
    if not isinstance(files, list):
        raise ValueError("files")
    clean = []
    i = 0
    while i < len(files):
        item = files[i]
        i += 1
        if not isinstance(item, dict):
            raise ValueError("file")
        path = item.get("path")
        size = item.get("size")
        sha = item.get("sha256")
        if not path_allowed(path):
            raise ValueError("path")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ValueError("size")
        if not isinstance(sha, str) or len(sha) != 64:
            raise ValueError("sha256")
        clean.append({"path": path, "size": size, "sha256": sha})
    return version, page, pages, clean


class Ota:
    def __init__(
        self,
        link=None,
        root="",
        reset=None,
        battery_v=None,
        transport=None,
        panel_id=None,
        key=None,
    ):
        self.link = link
        self.root = root
        self.reset = reset
        self.battery_v = battery_v
        self.transport = transport
        self.panel_id = panel_id
        self._key = key
        self.state = "idle"
        self.reason = ""
        self.done = 0
        self.total = 0
        self._checked = False
        self._want = False
        self._boot_ms = None
        self._marked_good = False
        self._files = None
        self._version = None
        self._index = 0

    def ota_path(self, *parts):
        rel = "ota"
        i = 0
        while i < len(parts):
            rel = rel + "/" + parts[i]
            i += 1
        if self.root:
            return _join(self.root, rel)
        return "/" + rel

    def live_path(self, rel):
        if self.root:
            return _join(self.root, rel)
        return rel

    def state_text(self):
        if self.state == "downloading":
            return "ota %d/%d" % (self.done, self.total)
        if self.state == "failed":
            if self.reason:
                return "ota fail " + self.reason
            return "ota fail"
        if self.state == "rolled back":
            return "ota rolled back"
        if self.state == "checking":
            return "ota checking"
        return "ota idle"

    def request(self):
        self._want = True

    def _volts(self):
        if self.battery_v is not None:
            try:
                return self.battery_v()
            except Exception:
                return None
        if self.link is not None:
            fn = getattr(self.link, "battery_v", None)
            if fn is not None:
                try:
                    return fn()
                except Exception:
                    return None
        return None

    def _low_battery(self):
        volts = self._volts()
        if volts is None:
            return False
        try:
            return float(volts) < LOW_CELL_V
        except (TypeError, ValueError):
            return False

    def _transport(self):
        if self.transport is not None:
            return self.transport
        if self.link is not None:
            return getattr(self.link, "transport", None)
        return None

    def _ids(self):
        panel_id = self.panel_id
        key = self._key
        if self.link is not None:
            if not panel_id:
                panel_id = getattr(self.link, "panel_id", None)
            if key is None:
                key = getattr(self.link, "_key", None)
        return panel_id, key

    def _sign(self, message):
        _panel, key = self._ids()
        return to_hex(hmac_sha256(key, message))

    def _request(self, payload):
        transport = self._transport()
        if transport is None:
            raise OSError("no link")
        reply = transport.request(payload)
        line = json.dumps(reply).encode() + b"\n"
        if len(line) > MAX_LINE:
            raise ValueError("reply line too long")
        return reply

    def current_version(self):
        path = self.ota_path("version")
        if not _exists(path):
            return ""
        try:
            return _read_text(path).strip()
        except OSError:
            return ""

    def boot_marker(self):
        path = self.ota_path("boot")
        if not _exists(path):
            return ""
        try:
            return _read_text(path).strip()
        except OSError:
            return ""

    def _pending_count(self):
        path = self.ota_path("pending_count")
        if not _exists(path):
            return 0
        try:
            return int(_read_text(path).strip() or "0")
        except (OSError, ValueError):
            return 0

    def recover_on_boot(self):
        """If the last swap never marked good, count the boot and maybe roll back."""
        marker = self.boot_marker()
        if marker != "pending":
            return "ok"
        count = self._pending_count() + 1
        _write_text(self.ota_path("pending_count"), "%d" % count)
        if count >= 2:
            self.rollback()
            return "rolled back"
        return "pending"

    def mark_good(self):
        if self.boot_marker() != "pending":
            self._marked_good = True
            return
        _write_text(self.ota_path("boot"), "good")
        _write_text(self.ota_path("pending_count"), "0")
        self._marked_good = True
        if self.state == "idle":
            return
        self.state = "idle"

    def rollback(self):
        prev = self.ota_path("prev")
        listing = self.ota_path("prev_list")
        paths = []
        if _exists(listing):
            try:
                text = _read_text(listing)
            except OSError:
                text = ""
            for line in text.split("\n"):
                item = line.strip()
                if item and path_allowed(item):
                    paths.append(item)
        i = 0
        while i < len(paths):
            rel = paths[i]
            i += 1
            src = _join(prev, rel)
            dest = self.live_path(rel)
            if _exists(src):
                _rename(src, dest)
        old_version = self.ota_path("prev_version")
        if _exists(old_version):
            try:
                _write_text(self.ota_path("version"), _read_text(old_version).strip())
            except OSError:
                pass
        _write_text(self.ota_path("boot"), "good")
        _write_text(self.ota_path("pending_count"), "0")
        self.state = "rolled back"
        self.reason = ""
        if self.reset is not None:
            self.reset()

    def _fail(self, reason):
        self.state = "failed"
        self.reason = reason

    def fetch_manifest(self):
        panel_id, key = self._ids()
        if not panel_id or key is None:
            raise ValueError("no key")
        files = []
        version = None
        page = 0
        pages = 1
        while page < pages:
            message = ("%s|ota_manifest|%s" % (panel_id, page)).encode()
            payload = {
                "op": "ota_manifest",
                "panel_id": panel_id,
                "page": page,
                "sig": self._sign(message),
            }
            reply = self._request(payload)
            got_version, got_page, pages, chunk = parse_manifest_page(reply)
            if got_page != page:
                raise ValueError("page")
            if version is None:
                version = got_version
            elif got_version != version:
                raise ValueError("version")
            i = 0
            while i < len(chunk):
                files.append(chunk[i])
                i += 1
            page += 1
        return {"version": version, "files": files}

    def _download_file(self, item):
        panel_id, _key = self._ids()
        path = item["path"]
        size = item["size"]
        stage = _join(self.ota_path("stage"), path)
        parent = _dirname(stage)
        if parent:
            _mkdir_p(parent)
        handle = open(stage, "wb")
        offset = 0
        try:
            while True:
                message = ("%s|ota_chunk|%s|%s" % (panel_id, path, offset)).encode()
                payload = {
                    "op": "ota_chunk",
                    "panel_id": panel_id,
                    "path": path,
                    "offset": offset,
                    "sig": self._sign(message),
                }
                reply = self._request(payload)
                if not isinstance(reply, dict) or reply.get("ok") is not True:
                    raise ValueError("chunk")
                if reply.get("path") != path or reply.get("offset") != offset:
                    raise ValueError("chunk")
                data = _b64decode(reply.get("data") or "")
                handle.write(data)
                offset += len(data)
                if reply.get("eof"):
                    break
                if not data:
                    raise ValueError("chunk")
                if offset > size:
                    raise ValueError("size")
        finally:
            handle.close()
        if offset != size:
            raise ValueError("size")
        got = _sha256_file(stage)
        if got != item["sha256"]:
            raise ValueError("hash")

    def _swap(self, files, version):
        prev = self.ota_path("prev")
        stage = self.ota_path("stage")
        _mkdir_p(prev)
        listing = []
        i = 0
        while i < len(files):
            rel = files[i]["path"]
            i += 1
            live = self.live_path(rel)
            if _exists(live):
                dest = _join(prev, rel)
                parent = _dirname(dest)
                if parent:
                    _mkdir_p(parent)
                if _exists(dest):
                    _remove(dest)
                _rename(live, dest)
                listing.append(rel)
        _write_text(self.ota_path("prev_list"), "\n".join(listing) + "\n")
        _write_text(self.ota_path("prev_version"), self.current_version())
        i = 0
        while i < len(files):
            rel = files[i]["path"]
            i += 1
            src = _join(stage, rel)
            dest = self.live_path(rel)
            _rename(src, dest)
        _write_text(self.ota_path("version"), version)
        _write_text(self.ota_path("boot"), "pending")
        _write_text(self.ota_path("pending_count"), "0")

    def begin(self):
        """Fetch the manifest and start a download when the version is new."""
        if not config.OTA_DEV:
            self.state = "idle"
            return "off"
        if self._low_battery():
            self.state = "idle"
            self.reason = "battery"
            return "battery"
        self.state = "checking"
        self.reason = ""
        try:
            manifest = self.fetch_manifest()
        except Exception:
            self._fail("manifest")
            return "failed"
        version = manifest["version"]
        files = manifest["files"]
        if version == self.current_version():
            self.state = "idle"
            return "same"
        self._files = files
        self._version = version
        self._index = 0
        self.total = len(files)
        self.done = 0
        self.state = "downloading"
        return "downloading"

    def step_download(self):
        """Download the next staged file. Swap and reset after the last one."""
        files = self._files
        if not files or self.state != "downloading":
            return self.state
        if self._low_battery():
            self.state = "idle"
            self.reason = "battery"
            return "battery"
        try:
            self._download_file(files[self._index])
        except ValueError as exc:
            reason = str(exc) or "download"
            if reason == "hash":
                self._fail("hash")
            else:
                self._fail("download")
            self._files = None
            return "failed"
        except Exception:
            self._fail("download")
            self._files = None
            return "failed"
        self._index += 1
        self.done = self._index
        if self._index < len(files):
            return "downloading"
        try:
            self._swap(files, self._version)
        except Exception:
            self._fail("swap")
            self._files = None
            return "failed"
        self._files = None
        if self.reset is not None:
            self.reset()
        return "reset"

    def apply(self):
        """Check the manifest, download, verify, swap, and reset."""
        started = self.begin()
        if started != "downloading":
            return started
        while self.state == "downloading":
            outcome = self.step_download()
            if outcome != "downloading":
                return outcome
        return self.state

    def tick(self, now, link_ok, boot_ms=None):
        if boot_ms is not None and self._boot_ms is None:
            self._boot_ms = boot_ms
        if (
            self.boot_marker() == "pending"
            and not self._marked_good
            and self._boot_ms is not None
        ):
            diff = now - self._boot_ms
            if diff >= config.OTA_GOOD_MS:
                # The main loop stayed up for the good window.
                self.mark_good()
        if self.state == "downloading":
            self.step_download()
            return
        if not link_ok:
            return
        if self._want or not self._checked:
            self._want = False
            self._checked = True
            self.begin()
