"""Repo rules: compose project name, gateway port, and no em dashes."""

import os
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PORT_ALLOW = {
    "AGENTS.md",
    "CONVENTIONS.md",
}
RULES_PREFIX = ".cursor/rules/"
READER_PORT = "1044" + "3"
EM_DASH = "\u2014"


def _tracked():
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = []
    for raw in out.split(b"\0"):
        if raw:
            names.append(raw.decode("utf-8"))
    return names


def _text(rel):
    path = os.path.join(ROOT, rel)
    try:
        data = open(path, "rb").read()
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


class RepoRulesTests(unittest.TestCase):
    def test_compose_project_name(self):
        path = os.path.join(ROOT, "gateway", "deploy", "compose.yaml")
        text = open(path, encoding="utf-8").read()
        self.assertIn("name: pico-panel", text.splitlines()[0])

    def test_tracked_files_do_not_use_pi_reader_port(self):
        hits = []
        for rel in _tracked():
            if rel in PORT_ALLOW or rel.startswith(RULES_PREFIX):
                continue
            text = _text(rel)
            if text is None:
                continue
            if READER_PORT in text:
                hits.append(rel)
        self.assertEqual(hits, [])

    def test_tracked_text_files_have_no_em_dash(self):
        hits = []
        for rel in _tracked():
            text = _text(rel)
            if text is None:
                continue
            if EM_DASH in text:
                hits.append(rel)
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
