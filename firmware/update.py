# Copy the Python files from the gateway onto this panel.

import json


def _setup_ap():
    try:
        import setup_ap
        return setup_ap
    except ImportError:
        from firmware import setup_ap
        return setup_ap


def _tlsclient():
    try:
        import tlsclient
        return tlsclient
    except ImportError:
        from firmware import tlsclient
        return tlsclient


PATH = "/manifest.json"
SCRIPTS = (
    "boot.py",
    "guard.py",
    "setup_ap.py",
    "tlsclient.py",
    "update.py",
    "link.py",
    "log.py",
    "main.py",
    "config.py",
    "panel.py",
    "text.py",
    "backlight.py",
    "touch.py",
    "ui.py",
    "lights.py",
    "alarm.py",
    "power.py",
    "settings.py",
    "display_strip.py",
    "gauge.py",
    "isrgrootx1.pem",
    "isrgrootx2.pem",
)


def run(root="/", flash="/"):
    """Download the Python files and write them. The radio is off again when this returns."""
    try:
        return _copy_files(root, flash)
    finally:
        _setup_ap().radio_off()


def _copy_files(root, flash):
    setup_ap = _setup_ap()

    reason = _wait_joined(root, setup_ap)
    if reason:
        return [reason]
    if not _set_clock():
        return ["Clock not set"]
    gateway = _gateway(root)
    if not gateway.startswith("https://"):
        return ["No gateway saved"]
    written = 0
    for name in SCRIPTS:
        try:
            status, body = _fetch(gateway, name)
        except OSError as exc:
            errno = exc.args[0] if exc.args else ""
            return ["Gateway error %s" % errno]
        if status == 404:
            continue
        if status != 200 or not body:
            return ["Could not reach the gateway"]
        _write_bytes(_path(flash, name), body)
        written += 1
    if not written:
        return ["No files"]
    return ["Updated", str(written)]


def _set_clock():
    """Set the clock from a time server. The secure download needs the date."""
    try:
        import time
        if time.gmtime()[0] >= 2024:
            return True
    except Exception:
        pass
    import ntptime
    import time
    hosts = ("pool.ntp.org", "time.cloudflare.com")
    for host in hosts:
        ntptime.host = host
        tries = 0
        while tries < 3:
            try:
                ntptime.settime()
                return True
            except Exception:
                time.sleep(1)
            tries += 1
    return False


def _fetch(url, name):
    return _tlsclient().tls_get(url, "/files/" + name, {})


def _wait_joined(root, setup_ap):
    """Join only when the station is down. A live link is left as it is."""
    creds = _creds(root)
    if creds is None:
        return "Not joined"
    import network
    sta = network.WLAN(network.STA_IF)
    if sta.isconnected():
        return ""
    setup_ap.start_saved(creds[0], creds[1])
    if setup_ap.wait_saved(20):
        return ""
    return "Wi-Fi is not up yet"


def lines(root, up, connect, clock, fetch, version="0", details=False, paint=None):
    """Panel lines for one check. connect runs only when the station is down."""
    import gc
    gc.collect()
    if not up():
        creds = _creds(root)
        if creds is None:
            return _done(["Not joined"], details)
        reason = connect(creds[0], creds[1])
        if reason or not up():
            return _done([reason or "Not joined"], details)
    if paint is not None:
        try:
            paint(["Checking"])
        except Exception:
            pass
    try:
        clock()
    except Exception:
        return _done(["Clock not set", "Check skipped"], details)
    gateway = _gateway(root)
    if not gateway.startswith("https://"):
        return _done(["No gateway saved"], details)
    key = _secret(root)
    if key is None:
        return _done(["No code saved"], details)
    device = "panel"
    try:
        mac = _request_mac(key, PATH)
    except Exception:
        return _done(["Signing failed"], details)
    try:
        status, body = fetch(gateway, device, mac)
    except Exception:
        return _done(["Gateway not reached"], details, gateway=gateway, device=device, key=key)
    if status == 401:
        return _done(["Gateway refused the check"], details, gateway=gateway, device=device, key=key)
    if status == 404:
        return _done(["No update listed"], details, gateway=gateway, device=device, key=key)
    if status != 200 or not body:
        return _done(["Gateway not reached"], details, gateway=gateway, device=device, key=key)
    verdict, manifest = _verdict(body, key, version)
    return _done(verdict, details, manifest, gateway, device, key)


def _done(text, details, manifest=None, gateway="", device="", key=None):
    if details:
        return text, manifest, gateway, device, key
    return text


def canonical(manifest):
    """Same bytes as the gateway manifest signature, without the hmac field."""
    body = {}
    for key in manifest:
        if key != "hmac":
            body[key] = manifest[key]
    return _dump(_sort(body)).encode("utf-8")


def _verdict(body, key, version):
    """A newer version is an update. Each file hash is checked at install."""
    del key
    try:
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        manifest = json.loads(body)
    except (ValueError, UnicodeError, TypeError):
        return ["Bad update"], None
    if not isinstance(manifest, dict):
        return ["Bad update"], None
    found = manifest.get("version")
    try:
        if isinstance(found, bool) or not isinstance(found, (int, str)):
            raise ValueError("version")
        found_n = int(found)
        have_n = int(version)
    except (TypeError, ValueError):
        return ["Bad update"], None
    if found_n <= have_n:
        return ["Up to date"], manifest
    return ["Update found", str(found), "Not installed yet"], manifest


def _creds(root):
    return _setup_ap().wifi_credentials(_read(root, "wifi.json"), _read(root, "panel.json"))


def _gateway(root):
    wifi = _read(root, "wifi.json")
    if not isinstance(wifi, dict):
        return ""
    return str(wifi.get("gateway") or "").strip()


def _secret(root):
    """The code the user typed. It is the signature secret, as they wrote it."""
    wifi = _read(root, "wifi.json")
    if not isinstance(wifi, dict):
        return None
    text = str(wifi.get("code") or "").strip()
    if not text:
        return None
    return text.encode("utf-8")


def _path(root, name):
    if root.endswith("/"):
        return root + name
    return root + "/" + name


def _read(root, name):
    path = _path(root, name)
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        try:
            return json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()


def _hmac_sha256(key, msg):
    """HMAC-SHA256 hex. MicroPython has no hmac module."""
    import binascii
    import hashlib
    if isinstance(key, str):
        key = key.encode("utf-8")
    if isinstance(msg, str):
        msg = msg.encode("utf-8")
    if len(key) > 64:
        key = hashlib.sha256(key).digest()
    block = bytearray(64)
    i = 0
    while i < len(key):
        block[i] = key[i]
        i += 1
    ipad = bytearray(64)
    opad = bytearray(64)
    i = 0
    while i < 64:
        ipad[i] = block[i] ^ 0x36
        opad[i] = block[i] ^ 0x5c
        i += 1
    inner = hashlib.sha256(bytes(ipad) + msg).digest()
    outer = hashlib.sha256(bytes(opad) + inner).digest()
    return binascii.hexlify(outer).decode("ascii")


def _request_mac(key, path):
    msg = b"GET\n" + path.encode("utf-8") + b"\n"
    return _hmac_sha256(key, msg)


def _sort(value):
    if isinstance(value, dict):
        out = {}
        for key in sorted(value):
            out[key] = _sort(value[key])
        return out
    if isinstance(value, list):
        return [_sort(item) for item in value]
    return value


def _dump(value):
    if isinstance(value, dict):
        parts = []
        for key in value:
            parts.append(_dump(key) + ":" + _dump(value[key]))
        return "{" + ",".join(parts) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_dump(item) for item in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)
    raise ValueError("manifest")


CORE = {
    "boot.py",
    "update.py",
    "setup_ap.py",
    "tlsclient.py",
    "isrgrootx1.pem",
    "isrgrootx2.pem",
    "ca/isrg-root-x1.pem",
    "ca/isrg-root-x2.pem",
}
NEVER = {"wifi.json", "ap.json", "panel.json", "settings.json", "lights_cache.json", "alarm_cache.json"}


def install(sd, flash, manifest, fetch_file):
    """Write the update flag on flash. The next boot downloads the files."""
    del fetch_file
    planned, reason = _plan(manifest)
    if reason:
        return [reason]
    _write_json(_path(flash, "update.json"), {
        "version": str(manifest["version"]),
        "gateway": _gateway(sd),
        "files": planned,
    })
    return ["Installed", str(manifest["version"]), "Restarting"]


def boot(sd, flash):
    """Download a confirmed update onto flash, then reset into it."""
    flag = _read(flash, "update.json")
    if not isinstance(flag, dict):
        return ""
    reason = "error"
    fresh = []
    try:
        import gc
        files = flag["files"]
        needed = []
        for item in files:
            rel = item["path"]
            target = _path(flash, rel)
            new = target + ".new"
            digest = item["sha256"]
            size = item["size"]
            if _exists(target) and _file_sha256(target) == digest:
                _remove(new)
                _remove(new + ".tmp")
                gc.collect()
                continue
            ready = False
            if not isinstance(size, bool) and isinstance(size, int) and _exists(new):
                got, hashed = _file_measure(new)
                ready = got == size and hashed == digest
            if ready:
                fresh.append(rel)
                gc.collect()
                continue
            _remove(new)
            _remove(new + ".tmp")
            needed.append(item)
        if needed:
            setup_ap = _setup_ap()
            tlsclient = _tlsclient()
            gc.collect()
            if _wait_joined(sd, setup_ap) != "":
                reason = "wifi"
                raise OSError("wifi")
            if _set_clock() is not True:
                reason = "clock"
                raise OSError("clock")
            gateway = flag["gateway"]
            for item in needed:
                rel = item["path"]
                new = _path(flash, rel) + ".new"
                try:
                    status = tlsclient.tls_save(gateway, "/files/" + rel, {}, new)
                except Exception:
                    reason = "download"
                    raise
                if status != 200:
                    reason = "download"
                    raise OSError("download")
                size, digest = _file_measure(new)
                if size != item["size"] or digest != item["sha256"]:
                    reason = "hash"
                    raise OSError("hash")
                fresh.append(rel)
                gc.collect()
    except Exception:
        _abort_update(flash, flag, reason)
        return ""
    try:
        import os
        ordered = []
        tail = []
        for rel in fresh:
            target = _path(flash, rel)
            new = target + ".new"
            base = rel.replace("\\", "/").rsplit("/", 1)[-1]
            if base == "version.py":
                tail.append((target, new))
            else:
                ordered.append((target, new))
        for target, new in ordered + tail:
            os.rename(new, target)
            _remove(new + ".tmp")
        _remove(_path(flash, "update.json"))
        _setup_ap().radio_off()
        import machine
        machine.reset()
    except Exception:
        import machine
        machine.reset()
    return ""


def _abort_update(flash, flag, reason):
    """Drop a failed download and reset into the firmware that is already there."""
    files = []
    if isinstance(flag, dict) and isinstance(flag.get("files"), list):
        files = flag["files"]
    for item in files:
        if not isinstance(item, dict):
            continue
        rel = item.get("path")
        if isinstance(rel, str) and rel:
            _remove(_path(flash, rel) + ".new")
            _remove(_path(flash, rel) + ".new.tmp")
    _remove(_path(flash, "update.json"))
    try:
        _setup_ap().radio_off()
    except Exception:
        pass
    try:
        _setup_ap()._show(["Update failed: " + reason])
    except Exception:
        pass
    import time
    time.sleep(4)
    import machine
    machine.reset()


def _file_measure(path):
    """Size and sha256 of path, read in 1024 byte blocks."""
    import binascii
    import hashlib
    digest = hashlib.sha256()
    size = 0
    handle = open(path, "rb")
    try:
        while True:
            block = handle.read(1024)
            if not block:
                break
            digest.update(block)
            size += len(block)
    finally:
        handle.close()
    return size, binascii.hexlify(digest.digest()).decode()


def _file_sha256(path):
    _size, digest = _file_measure(path)
    return digest


def reset():
    import machine
    machine.reset()


def _plan(manifest):
    if not isinstance(manifest, dict):
        return None, "Bad update"
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        return None, "No files in the update"
    core = manifest.get("core") is True
    planned = []
    for item in files:
        if not isinstance(item, dict):
            return None, "Bad update"
        rel = item.get("path")
        digest = item.get("sha256")
        size = item.get("size")
        if not _safe_rel(rel) or not isinstance(digest, str) or isinstance(size, bool) or not isinstance(size, int):
            return None, "Bad update path"
        base = rel.replace("\\", "/").rsplit("/", 1)[-1]
        if rel in NEVER or base in NEVER:
            return None, "Refused a protected file"
        if rel in CORE or base in CORE:
            if not core:
                return None, "Refused a protected file"
        planned.append({"path": rel.replace("\\", "/"), "sha256": digest, "size": size})
    return planned, ""


def _safe_rel(rel):
    if not isinstance(rel, str) or not rel or rel.startswith("/"):
        return False
    parts = rel.replace("\\", "/").split("/")
    if ".." in parts or "." in parts:
        return False
    return True


def _write_json(path, obj):
    _write_bytes(path, json.dumps(obj).encode("utf-8"))


def _write_bytes(path, data):
    handle = open(path, "wb")
    try:
        handle.write(data)
    finally:
        handle.close()


def _exists(path):
    import os
    try:
        os.stat(path)
    except OSError:
        return False
    return True


def _remove(path):
    import os
    try:
        os.remove(path)
    except OSError:
        pass


def _link():
    try:
        import link
        return link
    except ImportError:
        from firmware import link
        return link


def installed_version(root="/"):
    """Installed marker from version.py. Missing or unreadable files count as 0."""
    path = _path(root, "version.py")
    try:
        handle = open(path, "rb")
    except OSError:
        return "0"
    try:
        text = handle.read().decode("utf-8")
    except UnicodeError:
        return "0"
    finally:
        handle.close()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("VERSION"):
            continue
        if "=" not in stripped:
            continue
        raw = stripped.split("=", 1)[1].strip().strip("\"'")
        if raw:
            return raw
    return "0"


def parse_manifest(body):
    """Manifest dict, or None when the body is not a usable update list."""
    try:
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        manifest = json.loads(body)
    except (ValueError, UnicodeError, TypeError):
        return None
    if not isinstance(manifest, dict):
        return None
    return manifest


def version_number(value):
    """Integer version, or None when the value is not a plain number."""
    try:
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def is_newer(found, have):
    """True when found is a higher integer than have."""
    found_n = version_number(found)
    have_n = version_number(have)
    if found_n is None or have_n is None:
        return False
    return found_n > have_n


def sha256_hex(data):
    import binascii
    import hashlib
    if isinstance(data, str):
        data = data.encode("utf-8")
    return binascii.hexlify(hashlib.sha256(data).digest()).decode()


def hashes_match(data, digest, size=None):
    """True when SHA-256 and optional size match the manifest."""
    if not isinstance(digest, str) or not digest:
        return False
    if size is not None:
        if isinstance(size, bool) or not isinstance(size, int):
            return False
        if len(data) != size:
            return False
    return sha256_hex(data) == digest.lower()


def _protected(rel):
    """True only for credential files. ui.py, main.py, config.py, and panel.py install."""
    if not isinstance(rel, str) or not rel:
        return True
    base = rel.replace("\\", "/").rsplit("/", 1)[-1]
    return rel in NEVER or base in NEVER


def _print_exception(exc):
    import sys
    write = getattr(sys, "print_exception", None)
    if write is not None:
        write(exc)
        return
    import traceback
    traceback.print_exception(type(exc), exc, getattr(exc, "__traceback__", None))


def stage_and_swap(root, planned, blobs):
    """Write verified files, then rename. wifi.json, ap.json, panel.json, settings.json, lights_cache.json, and alarm_cache.json stay."""
    import os
    staged = []
    try:
        for item in planned:
            rel = item["path"]
            if _protected(rel):
                continue
            data = blobs.get(rel)
            if data is None:
                _drop_staged(root, staged)
                return False, "missing file"
            if not hashes_match(data, item["sha256"], item.get("size")):
                _drop_staged(root, staged)
                return False, "hash mismatch"
            target = _path(root, rel)
            folder = target.rsplit("/", 1)[0] if "/" in target.replace("\\", "/") else ""
            if folder and folder not in (root, root.rstrip("/")):
                try:
                    os.makedirs(folder)
                except OSError:
                    pass
            new = target + ".new"
            _write_bytes(new, data)
            staged.append((target, new, rel))
        ordered = []
        tail = []
        for target, new, rel in staged:
            base = rel.replace("\\", "/").rsplit("/", 1)[-1]
            if base == "version.py":
                tail.append((target, new))
            else:
                ordered.append((target, new))
        for target, new in ordered + tail:
            os.rename(new, target)
        return True, ""
    except Exception:
        _drop_staged(root, staged)
        return False, "swap failed"


def _drop_staged(root, staged):
    for item in staged:
        if len(item) >= 2:
            _remove(item[1])
            _remove(item[1] + ".tmp")
    del root


def record_version(root, version):
    """Write version.py after a successful swap."""
    text = 'VERSION = "%s"\n' % str(version)
    _write_bytes(_path(root, "version.py"), text.encode("utf-8"))


def _code(root):
    wifi = _read(root, "wifi.json")
    if not isinstance(wifi, dict):
        return ""
    return str(wifi.get("code") or "").strip()


def _paint(paint, lines):
    if paint is None:
        return
    try:
        paint(lines)
    except Exception:
        pass


def _save_one(saver, gateway, code, rel, dest):
    """Write dest. Injected savers may return a status or (status, bytes)."""
    if saver is None:
        return _link().save_file(gateway, code, rel, dest)
    try:
        got = saver(gateway, code, rel, dest)
    except TypeError:
        got = saver(gateway, code, rel)
    if isinstance(got, tuple):
        status = got[0]
        data = got[1] if len(got) > 1 else None
        if status == 200 and data is not None:
            if isinstance(data, str):
                data = data.encode("utf-8")
            _write_bytes(dest, data)
        return status
    return got


def run_button_update(root="/", paint=None, fetch_manifest=None, save_file=None, reset=None):
    """One tap: fetch, compare, download, verify, swap, reboot. Never runs on boot."""
    files = []
    try:
        return _run_button_update(
            root, paint, fetch_manifest, save_file, reset, files)
    except Exception as exc:
        _print_exception(exc)
        _drop_named(root, files)
        _paint(paint, ["Update failed", "error"])
        return ["Update failed", "error"]


def _run_button_update(root, paint, fetch_manifest, save_file, reset, files):
    have = installed_version(root)
    gateway = _gateway(root)
    code = _code(root)
    if not gateway.startswith("https://"):
        _paint(paint, ["Update failed", "No gateway saved"])
        return ["Update failed", "No gateway saved"]
    if not code:
        _paint(paint, ["Update failed", "No code saved"])
        return ["Update failed", "No code saved"]
    try:
        if _set_clock() is not True:
            _paint(paint, ["Update failed", "Clock not set"])
            return ["Update failed", "Clock not set"]
    except Exception as exc:
        _print_exception(exc)
        _paint(paint, ["Update failed", "Clock not set"])
        return ["Update failed", "Clock not set"]
    getter = fetch_manifest
    if getter is None:
        getter = _link().fetch_manifest
    try:
        status, body = getter(gateway, code)
    except Exception as exc:
        _print_exception(exc)
        _paint(paint, ["Update failed", "Gateway not reached"])
        return ["Update failed", "Gateway not reached"]
    if status == 401:
        _paint(paint, ["Update failed", "Gateway refused"])
        return ["Update failed", "Gateway refused"]
    if status != 200 or not body:
        _paint(paint, ["Update failed", "Gateway not reached"])
        return ["Update failed", "Gateway not reached"]
    manifest = parse_manifest(body)
    if manifest is None:
        _paint(paint, ["Update failed", "Bad update"])
        return ["Update failed", "Bad update"]
    found = manifest.get("version")
    if version_number(found) is None:
        _paint(paint, ["Update failed", "Bad update"])
        return ["Update failed", "Bad update"]
    if not is_newer(found, have):
        _paint(paint, ["Up to date", "version " + str(have)])
        return ["Up to date", str(have)]
    planned, reason = _plan(manifest)
    if reason:
        _paint(paint, ["Update failed", reason])
        return ["Update failed", reason]
    files[:] = []
    for item in planned:
        if not _protected(item["path"]):
            files.append(item)
    if not files:
        _paint(paint, ["Update failed", "No files"])
        return ["Update failed", "No files"]
    _paint(paint, ["Updating v" + str(found)])
    saver = save_file
    needed = []
    for item in files:
        rel = item["path"]
        existing = _path(root, rel)
        matched = False
        if _exists(existing):
            try:
                size, digest = _file_measure(existing)
                want = item.get("sha256")
                if not isinstance(want, str):
                    want = ""
                matched = size == item.get("size") and digest == want.lower()
            except Exception:
                matched = False
        if not matched:
            needed.append(item)
    files[:] = needed
    total = len(needed)
    index = 0
    import gc
    for item in needed:
        gc.collect()
        index += 1
        _paint(paint, ["Updating v" + str(found), "Downloading %d/%d" % (index, total)])
        rel = item["path"]
        dest = _path(root, rel) + ".new"
        folder = dest.rsplit("/", 1)[0] if "/" in dest.replace("\\", "/") else ""
        if folder and folder not in (root, root.rstrip("/")):
            import os
            try:
                os.makedirs(folder)
            except OSError:
                pass
        try:
            status = _save_one(saver, gateway, code, rel, dest)
        except Exception as exc:
            _print_exception(exc)
            _drop_named(root, needed)
            _paint(paint, ["Update failed", "Download failed"])
            return ["Update failed", "Download failed"]
        if status != 200:
            _drop_named(root, needed)
            _paint(paint, ["Update failed", "Download failed"])
            return ["Update failed", "Download failed"]
    for item in needed:
        dest = _path(root, item["path"]) + ".new"
        try:
            size, digest = _file_measure(dest)
        except Exception as exc:
            _print_exception(exc)
            _drop_named(root, needed)
            _paint(paint, ["Update failed", "hash mismatch"])
            return ["Update failed", "hash mismatch"]
        want = item.get("sha256")
        if not isinstance(want, str):
            want = ""
        if size != item.get("size") or digest != want.lower():
            _drop_named(root, needed)
            _paint(paint, ["Update failed", "hash mismatch"])
            return ["Update failed", "hash mismatch"]
        gc.collect()
    try:
        import os
        ordered = []
        tail = []
        for item in needed:
            rel = item["path"]
            target = _path(root, rel)
            new = target + ".new"
            base = rel.replace("\\", "/").rsplit("/", 1)[-1]
            if base == "version.py":
                tail.append((target, new))
            else:
                ordered.append((target, new))
        for target, new in ordered + tail:
            os.rename(new, target)
            _remove(new + ".tmp")
    except Exception as exc:
        _print_exception(exc)
        _drop_named(root, needed)
        _paint(paint, ["Update failed", "swap failed"])
        return ["Update failed", "swap failed"]
    record_version(root, found)
    _paint(paint, ["Rebooting..."])
    if reset is None:
        import machine
        machine.reset()
    else:
        reset()
    return ["Rebooting..."]


def _drop_named(root, files):
    for item in files:
        rel = item.get("path") if isinstance(item, dict) else None
        if isinstance(rel, str) and rel:
            _remove(_path(root, rel) + ".new")
            _remove(_path(root, rel) + ".new.tmp")
