"""The bench CA script refuses to write inside the repo, outside local/."""

from __future__ import annotations

import shutil
import subprocess

from tests.bridge_lab import ROOT


def _run(out):
    return subprocess.run(
        ["sh", str(ROOT / "scripts" / "make_bench_ca.sh"), "bridge.example.invalid", str(out)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )


def test_out_dir_guard(tmp_path):
    inside = ROOT / "bridge"
    refused = _run(inside)
    assert refused.returncode != 0
    assert "refusing to write outside local/" in refused.stderr
    assert not (inside / "bench-ca.pem").exists()

    allowed = ROOT / "local" / "ca-out"
    try:
        accepted = _run(allowed)
        assert accepted.returncode == 0, accepted.stderr
        assert (allowed / "bench-ca.pem").is_file()
        assert (allowed / "bench-server.pem").is_file()
    finally:
        shutil.rmtree(allowed, ignore_errors=True)

    outside = _run(tmp_path)
    assert outside.returncode == 0, outside.stderr
    assert (tmp_path / "bench-ca.pem").is_file()
