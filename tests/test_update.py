"""Diff-only Check for update downloads."""

import hashlib
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import update


CODE = "panel-code"
GATEWAY = "https://gateway.example.com:10444"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with open(path, "wb") as handle:
        handle.write(data)


def _wifi(tmp):
    _write(os.path.join(tmp, "wifi.json"), json.dumps({
        "ssid": "example",
        "gateway": GATEWAY,
        "code": CODE,
    }))


class UpdateDiffTests(unittest.TestCase):
    def test_unchanged_files_are_not_fetched(self):
        main_old = b"print('main-2')\n"
        ui_same = b"print('ui-same')\n"
        main_new = b"print('main-3')\n"
        files = {
            "main.py": main_new,
            "ui.py": ui_same,
        }
        manifest = {
            "version": "3",
            "core": True,
            "files": [
                {"path": name, "sha256": _sha(data), "size": len(data)}
                for name, data in files.items()
            ],
        }
        fetched = []

        def save(_gateway, _code, rel, dest):
            fetched.append(rel)
            with open(dest, "wb") as handle:
                handle.write(files[rel])
            return 200

        with tempfile.TemporaryDirectory() as tmp:
            _wifi(tmp)
            _write(os.path.join(tmp, "version.py"), 'VERSION = "2"\n')
            _write(os.path.join(tmp, "main.py"), main_old)
            _write(os.path.join(tmp, "ui.py"), ui_same)
            reset_calls = []
            result = update.run_button_update(
                tmp,
                fetch_manifest=lambda *_a: (200, json.dumps(manifest).encode("utf-8")),
                save_file=save,
                reset=lambda: reset_calls.append(1),
            )
            self.assertEqual(result[0], "Rebooting...")
            self.assertEqual(fetched, ["main.py"])
            self.assertEqual(reset_calls, [1])
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), main_new)
            with open(os.path.join(tmp, "ui.py"), "rb") as handle:
                self.assertEqual(handle.read(), ui_same)
            self.assertEqual(update.installed_version(tmp), "3")
            self.assertFalse(os.path.isfile(os.path.join(tmp, "ui.py.new")))

    def test_newer_manifest_with_no_file_changes_still_records_version(self):
        ui_same = b"print('ui-same')\n"
        manifest = {
            "version": "4",
            "core": True,
            "files": [
                {"path": "ui.py", "sha256": _sha(ui_same), "size": len(ui_same)},
            ],
        }
        fetched = []

        def save(_gateway, _code, rel, dest):
            fetched.append(rel)
            with open(dest, "wb") as handle:
                handle.write(ui_same)
            return 200

        with tempfile.TemporaryDirectory() as tmp:
            _wifi(tmp)
            _write(os.path.join(tmp, "version.py"), 'VERSION = "3"\n')
            _write(os.path.join(tmp, "ui.py"), ui_same)
            reset_calls = []
            result = update.run_button_update(
                tmp,
                fetch_manifest=lambda *_a: (200, json.dumps(manifest).encode("utf-8")),
                save_file=save,
                reset=lambda: reset_calls.append(1),
            )
            self.assertEqual(result[0], "Rebooting...")
            self.assertEqual(fetched, [])
            self.assertEqual(reset_calls, [1])
            self.assertEqual(update.installed_version(tmp), "4")
            with open(os.path.join(tmp, "ui.py"), "rb") as handle:
                self.assertEqual(handle.read(), ui_same)

    def test_hash_mismatch_on_changed_file_leaves_live_files(self):
        main_old = b"print('main-2')\n"
        ui_old = b"print('ui-2')\n"
        main_new = b"print('main-3')\n"
        ui_new = b"print('ui-3')\n"
        manifest = {
            "version": "3",
            "core": True,
            "files": [
                {"path": "main.py", "sha256": _sha(main_new), "size": len(main_new)},
                {"path": "ui.py", "sha256": _sha(ui_new), "size": len(ui_new)},
            ],
        }

        def save(_gateway, _code, rel, dest):
            data = b"nope" if rel == "ui.py" else main_new
            with open(dest, "wb") as handle:
                handle.write(data)
            return 200

        with tempfile.TemporaryDirectory() as tmp:
            _wifi(tmp)
            _write(os.path.join(tmp, "version.py"), 'VERSION = "2"\n')
            _write(os.path.join(tmp, "main.py"), main_old)
            _write(os.path.join(tmp, "ui.py"), ui_old)
            result = update.run_button_update(
                tmp,
                fetch_manifest=lambda *_a: (200, json.dumps(manifest).encode("utf-8")),
                save_file=save,
                reset=lambda: None,
            )
            self.assertEqual(result[0], "Update failed")
            self.assertIn("hash mismatch", result)
            with open(os.path.join(tmp, "main.py"), "rb") as handle:
                self.assertEqual(handle.read(), main_old)
            with open(os.path.join(tmp, "ui.py"), "rb") as handle:
                self.assertEqual(handle.read(), ui_old)
            self.assertEqual(update.installed_version(tmp), "2")
            self.assertFalse(os.path.isfile(os.path.join(tmp, "main.py.new")))
            self.assertFalse(os.path.isfile(os.path.join(tmp, "ui.py.new")))


if __name__ == "__main__":
    unittest.main()
