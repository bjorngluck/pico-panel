"""Host publish refuses an ungated tree and writes manifest.json plus files/."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PUBLISH = os.path.join(ROOT, "tools", "publish.py")
GATE = os.path.join(ROOT, "gate")

sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import treehash


def _write(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


def _run(argv):
    return subprocess.run(
        [sys.executable, PUBLISH] + argv,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


class PublishTests(unittest.TestCase):
    def test_skip_flag_is_refused(self):
        proc = _run(["--skip-gate", "--src", "firmware", "--dest", "unused", "--key", "unused"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("there is no skip flag", proc.stdout)

    def test_publish_refuses_without_gate_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "firmware")
            dest = os.path.join(tmp, "releases")
            key = os.path.join(tmp, "code")
            os.makedirs(src)
            _write(os.path.join(src, "main.py"), b"print('panel')\n")
            _write(key, b"ab" * 16)
            digest = treehash.firmware_tree_hash(src)
            record = os.path.join(GATE, digest + ".json")
            if os.path.isfile(record):
                os.remove(record)
            proc = _run(["--src", src, "--dest", dest, "--key", key, "--channel", "dev"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("no gate record for this firmware tree", proc.stdout)
            self.assertFalse(os.path.isfile(os.path.join(dest, "manifest.json")))

    def test_publish_writes_manifest_and_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "firmware")
            dest = os.path.join(tmp, "releases")
            key = os.path.join(tmp, "code")
            os.makedirs(os.path.join(src, "certs"))
            _write(os.path.join(src, "main.py"), b"print('panel')\n")
            _write(os.path.join(src, "boot.py"), b"print('boot')\n")
            _write(os.path.join(src, "certs", "isrgrootx1.pem"), b"-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
            _write(key, b"cd" * 16)
            digest = treehash.firmware_tree_hash(src)
            os.makedirs(GATE, exist_ok=True)
            record = os.path.join(GATE, digest + ".json")
            with open(record, "w", encoding="utf-8") as handle:
                json.dump({"tree": digest, "passed": True}, handle)
                handle.write("\n")
            try:
                proc = _run([
                    "--src", src, "--dest", dest, "--key", key,
                    "--channel", "dev", "--version", "3",
                ])
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                manifest_path = os.path.join(dest, "manifest.json")
                files_dir = os.path.join(dest, "files")
                self.assertTrue(os.path.isfile(manifest_path))
                self.assertTrue(os.path.isdir(files_dir))
                with open(manifest_path, encoding="utf-8") as handle:
                    manifest = json.load(handle)
                self.assertEqual(manifest["version"], "3")
                self.assertEqual(manifest["channel"], "dev")
                names = [item["path"] for item in manifest["files"]]
                self.assertIn("main.py", names)
                self.assertIn("boot.py", names)
                self.assertIn("isrgrootx1.pem", names)
                self.assertIn("version.py", names)
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "main.py")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "boot.py")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "isrgrootx1.pem")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "version.py")))
            finally:
                if os.path.isfile(record):
                    os.remove(record)

    def test_failed_gate_record_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "firmware")
            dest = os.path.join(tmp, "releases")
            key = os.path.join(tmp, "code")
            os.makedirs(src)
            _write(os.path.join(src, "main.py"), b"print('panel')\n")
            _write(key, b"ef" * 16)
            digest = treehash.firmware_tree_hash(src)
            os.makedirs(GATE, exist_ok=True)
            record = os.path.join(GATE, digest + ".json")
            with open(record, "w", encoding="utf-8") as handle:
                json.dump({"tree": digest, "passed": False}, handle)
                handle.write("\n")
            try:
                proc = _run(["--src", src, "--dest", dest, "--key", key, "--channel", "dev"])
                self.assertEqual(proc.returncode, 1)
                self.assertIn("gate record did not pass", proc.stdout)
                self.assertFalse(os.path.isfile(os.path.join(dest, "manifest.json")))
            finally:
                if os.path.isfile(record):
                    os.remove(record)

    def test_firmware_publish_includes_bench_scripts(self):
        src = os.path.join(ROOT, "firmware")
        digest = treehash.firmware_tree_hash(src)
        os.makedirs(GATE, exist_ok=True)
        record = os.path.join(GATE, digest + ".json")
        previous = None
        if os.path.isfile(record):
            with open(record, encoding="utf-8") as handle:
                previous = handle.read()
        with open(record, "w", encoding="utf-8") as handle:
            json.dump({"tree": digest, "passed": True}, handle)
            handle.write("\n")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                dest = os.path.join(tmp, "releases")
                key = os.path.join(tmp, "code")
                _write(key, b"11" * 16)
                proc = _run([
                    "--src", src, "--dest", dest, "--key", key,
                    "--channel", "dev", "--version", "1",
                ])
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                files_dir = os.path.join(dest, "files")
                self.assertTrue(os.path.isfile(os.path.join(dest, "manifest.json")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "main.py")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "display_strip.py")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "gauge.py")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "isrgrootx1.pem")))
                self.assertTrue(os.path.isfile(os.path.join(files_dir, "isrgrootx2.pem")))
        finally:
            if previous is None:
                if os.path.isfile(record):
                    os.remove(record)
            else:
                with open(record, "w", encoding="utf-8") as handle:
                    handle.write(previous)


if __name__ == "__main__":
    unittest.main()
