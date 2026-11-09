"""The gitleaks rule matches the panel key fixture and the path is git-ignored."""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _rule():
    text = open(os.path.join(ROOT, ".gitleaks.toml"), encoding="utf-8").read()
    match = re.search(
        r'id = "panel-bridge-key".*?regex = \'\'\'(.+?)\'\'\'',
        text,
        re.S,
    )
    assert match
    return re.compile(match.group(1))


def test_rule_catches_fixture_and_ignores_config():
    rule = _rule()
    fixture = open(
        os.path.join(ROOT, "tests", "fixtures", "spikes", "panel_key_sample.txt"),
        encoding="utf-8",
    ).read()
    assert rule.search(fixture)
    config = open(os.path.join(ROOT, "spikes", "config.json"), encoding="utf-8").read()
    readme = open(os.path.join(ROOT, "spikes", "README.md"), encoding="utf-8").read()
    assert rule.search(config) is None
    assert rule.search(readme) is None
    base = os.path.join(ROOT, "spikes")
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            if not name.endswith(".py"):
                continue
            body = open(os.path.join(dirpath, name), encoding="utf-8").read()
            assert rule.search(body) is None


def test_panel_key_path_is_gitignored():
    text = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    assert "spikes/local/panel.key" in text
    assert "spikes/local/" in text
