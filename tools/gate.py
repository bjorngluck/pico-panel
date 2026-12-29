# Writes gate/<candidate firmware tree hash>.json.
# There is no skip flag.

import importlib.util
import json
import os
import py_compile
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIRMWARE = os.path.join(ROOT, "firmware")
DUPTERM = os.path.join(ROOT, "scripts", "check_no_dupterm.sh")


def _treehash():
    path = os.path.join(os.path.dirname(__file__), "treehash.py")
    spec = importlib.util.spec_from_file_location("pico_panel_treehash", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.firmware_tree_hash


def _run(argv, timeout):
    try:
        proc = subprocess.run(
            argv,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, "timed out"
    except OSError as exc:
        return False, exc.__class__.__name__
    detail = (proc.stdout + proc.stderr).strip()
    detail = detail.replace(ROOT, ".")
    if len(detail) > 4000:
        detail = detail[-4000:]
    return proc.returncode == 0, detail


def _pytest_available():
    try:
        proc = subprocess.run(
            [sys.executable, "-c", "import pytest"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def _pytest_argv():
    if _pytest_available():
        return [sys.executable, "-m", "pytest", "tests"]
    venv_pytest = os.path.join(ROOT, ".venv", "bin", "pytest")
    if os.path.isfile(venv_pytest) and os.access(venv_pytest, os.X_OK):
        return [venv_pytest, "tests"]
    found = shutil.which("pytest")
    if found:
        return [found, "tests"]
    return [sys.executable, "-m", "pytest", "tests"]


def _unit_tests():
    ok, detail = _run(_pytest_argv(), 180)
    return {"passed": ok, "detail": detail}


def _dupterm():
    ok, detail = _run(["sh", DUPTERM], 30)
    return {"passed": ok, "detail": detail or "firmware/ has no interactive console attach"}


def _compile_firmware():
    failed = []
    files = []
    for dirpath, dirnames, names in os.walk(FIRMWARE):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in names:
            if name.endswith(".py"):
                files.append(os.path.join(dirpath, name))
    for path in sorted(files):
        try:
            py_compile.compile(path, doraise=True)
        except py_compile.PyCompileError as exc:
            failed.append(os.path.relpath(path, ROOT) + " " + str(exc))
    return {"passed": not failed, "detail": "\n".join(failed)}


def main():
    tree = _treehash()(FIRMWARE)
    steps = {
        "unit_tests": _unit_tests(),
        "dupterm": _dupterm(),
        "compile": _compile_firmware(),
    }
    passed = all(step.get("passed") for step in steps.values())
    record = {
        "tree": tree,
        "version": None,
        "steps": steps,
        "passed": passed,
        "tools": {
            "python": sys.version.split()[0],
        },
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    out_dir = os.path.join(ROOT, "gate")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, tree + ".json")
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print("gate %s passed=%s" % (os.path.relpath(out_path, ROOT), passed))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
