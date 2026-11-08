"""Host check for KEY1 (GP2) in firmware boot files.

Wake setup and a resume to the normal app are allowed. An if or while
that reads GP2, or a wake reason, and then calls a privileged action
fails. A later elif or else in that chain stays dependent, and so does
a nested if inside one of those branches. The check uses the AST. It
resolves Pin(2), Pin(2, Pin.IN), Pin( 2 ), Pin("GP2"), Pin(id=2), and
names bound to those.
"""

import ast
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRMWARE = os.path.join(ROOT, "firmware")

PIN = "pin"
STATE = "state"
WAKE = "wake"

SPELLINGS = (
    "Pin(2)",
    "Pin(2, Pin.IN)",
    "Pin( 2 )",
    'Pin("GP2")',
    "Pin(id=2)",
)


def _const(node):
    if isinstance(node, ast.Constant):
        return node.value
    return None


def _is_pin_ctor(node, env):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        ctor = func.id == "Pin" or env.get(func.id) == "Pin"
    elif isinstance(func, ast.Attribute):
        ctor = func.attr == "Pin"
    else:
        return False
    if not ctor:
        return False
    if node.args:
        val = _const(node.args[0])
        if val == 2 or val == "GP2":
            return True
    for kw in node.keywords:
        if kw.arg == "id":
            val = _const(kw.value)
            if val == 2 or val == "GP2":
                return True
    return False


def _is_wake_call(node, env):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "wake_reason" or env.get(func.id) == "machine.wake_reason"
    if isinstance(func, ast.Attribute):
        return func.attr == "wake_reason"
    return False


def _is_value_call(node):
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "value"
    )


def _binding(node, env):
    if isinstance(node, ast.Name):
        kind = env.get(node.id)
        if kind in (PIN, STATE, WAKE):
            return kind
        return None
    if isinstance(node, ast.Call):
        if _is_pin_ctor(node, env):
            return PIN
        if _is_wake_call(node, env):
            return WAKE
        if _is_value_call(node):
            base = _binding(node.func.value, env)
            if base in (PIN, STATE):
                return STATE
        return None
    if isinstance(node, ast.Attribute) and node.attr == "value":
        base = _binding(node.value, env)
        if base in (PIN, STATE):
            return STATE
    return None


def _condition_reads_pin_or_wake(node, env):
    for sub in ast.walk(node):
        if _binding(sub, env) in (PIN, STATE, WAKE):
            return True
        if isinstance(sub, ast.Name) and sub.id in ("GP2", "KEY1"):
            return True
    return False


def _module_name(node, env, module):
    return isinstance(node, ast.Name) and (
        node.id == module or env.get(node.id) == module
    )


def _privileged_name(name):
    low = name.lower()
    if low in ("reset_cause", "wake_reason", "value"):
        return False
    if "recover" in low or "factory" in low or "pair" in low or "safe" in low:
        return True
    if "repl" in low:
        return True
    return False


def _banned_call(node, env):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        mapped = env.get(func.id)
        if mapped in (
            "machine.reset",
            "machine.soft_reset",
            "os.remove",
            "os.rename",
            "os.dupterm",
            "sys.exit",
        ):
            return True
        if func.id in ("reset", "soft_reset", "dupterm", "exit"):
            return True
        return _privileged_name(func.id)
    if isinstance(func, ast.Attribute):
        attr = func.attr
        if attr in ("reset_cause", "wake_reason"):
            return False
        if attr in ("reset", "soft_reset", "dupterm"):
            return True
        if attr == "exit" and _module_name(func.value, env, "sys"):
            return True
        if attr in ("remove", "rename") and _module_name(func.value, env, "os"):
            return True
        return _privileged_name(attr)
    return False


def _bind_name(env, name, kind):
    if kind in (PIN, STATE, WAKE):
        env[name] = kind
    else:
        env.pop(name, None)


def _bind_assign(targets, value, env):
    if (
        len(targets) == 1
        and isinstance(targets[0], (ast.Tuple, ast.List))
        and isinstance(value, ast.Tuple)
        and len(targets[0].elts) == len(value.elts)
    ):
        for elt, val in zip(targets[0].elts, value.elts):
            _bind_assign([elt], val, env)
        return
    kind = _binding(value, env)
    for target in targets:
        if isinstance(target, ast.Name):
            _bind_name(env, target.id, kind)
        elif (
            isinstance(target, (ast.Tuple, ast.List))
            and isinstance(value, ast.Tuple)
            and len(target.elts) == len(value.elts)
        ):
            for elt, val in zip(target.elts, value.elts):
                _bind_assign([elt], val, env)


def _bind_stmt(stmt, env):
    if isinstance(stmt, ast.Import):
        for alias in stmt.names:
            root = alias.name.split(".")[0]
            local = alias.asname or root
            if root in ("os", "machine", "sys"):
                env[local] = root
        return
    if isinstance(stmt, ast.ImportFrom):
        module = stmt.module or ""
        for alias in stmt.names:
            local = alias.asname or alias.name
            if module == "os" and alias.name in ("remove", "rename", "dupterm"):
                env[local] = "os." + alias.name
            elif module == "machine" and alias.name == "Pin":
                env[local] = "Pin"
            elif module == "machine" and alias.name in (
                "reset",
                "soft_reset",
                "dupterm",
                "wake_reason",
            ):
                env[local] = "machine." + alias.name
            elif module == "sys" and alias.name == "exit":
                env[local] = "sys.exit"
        return
    if isinstance(stmt, ast.Assign):
        _bind_assign(stmt.targets, stmt.value, env)
        return
    if (
        isinstance(stmt, ast.AnnAssign)
        and stmt.value is not None
        and isinstance(stmt.target, ast.Name)
    ):
        _bind_name(env, stmt.target.id, _binding(stmt.value, env))


def _block_calls_banned(stmts, env):
    env = dict(env)
    for stmt in stmts:
        for node in ast.walk(stmt):
            if _banned_call(node, env):
                return True
        _bind_stmt(stmt, env)
    return False


def _scan_if(stmt, env, dependent=False):
    # dependent stays set for the rest of this chain: this condition, an
    # ancestor, or an earlier if/elif already read GP2 or a wake reason.
    reads = dependent or _condition_reads_pin_or_wake(stmt.test, env)
    if reads and _block_calls_banned(stmt.body, env):
        return True
    if _scan_block(stmt.body, env, reads):
        return True
    if not stmt.orelse:
        return False
    if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If):
        return _scan_if(stmt.orelse[0], env, reads)
    if reads and _block_calls_banned(stmt.orelse, env):
        return True
    return _scan_block(stmt.orelse, env, reads)


def _scan_while(stmt, env, dependent=False):
    reads = dependent or _condition_reads_pin_or_wake(stmt.test, env)
    if reads and _block_calls_banned(stmt.body, env):
        return True
    if reads and _block_calls_banned(stmt.orelse, env):
        return True
    if _scan_block(stmt.body, env, reads):
        return True
    return _scan_block(stmt.orelse, env, reads)


def _scan_block(stmts, env, dependent=False):
    env = dict(env)
    for stmt in stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if _scan_block(stmt.body, env, dependent):
                return True
            continue
        if isinstance(stmt, ast.If):
            if _scan_if(stmt, env, dependent):
                return True
            continue
        if isinstance(stmt, ast.While):
            if _scan_while(stmt, env, dependent):
                return True
            continue
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.With, ast.AsyncWith)):
            if _scan_block(stmt.body, env, dependent):
                return True
            if _scan_block(getattr(stmt, "orelse", []), env, dependent):
                return True
            continue
        if isinstance(stmt, ast.Try):
            blocks = [stmt.body, stmt.orelse, stmt.finalbody]
            blocks.extend(handler.body for handler in stmt.handlers)
            for block in blocks:
                if _scan_block(block, env, dependent):
                    return True
            continue
        _bind_stmt(stmt, env)
    return False


def privileged_boot_branch(source):
    """True when an if or while on GP2 or a wake reason calls a privileged action."""
    tree = ast.parse(source)
    return _scan_block(tree.body, {})


def _boot_files():
    found = []
    for dirpath, dirs, files in os.walk(FIRMWARE):
        dirs[:] = [name for name in dirs if name != "__pycache__"]
        for name in files:
            if name in ("boot.py", "main.py"):
                found.append(os.path.join(dirpath, name))
    return found


def test_firmware_boot_files_keep_normal_app_path():
    for path in _boot_files():
        text = open(path, "r").read()
        assert not privileged_boot_branch(text), path


@pytest.mark.parametrize("ctor", SPELLINGS)
def test_each_spelling_in_an_if_fails(ctor, tmp_path):
    path = tmp_path / "boot.py"
    path.write_text("if %s.value():\n    reset()\n" % ctor)
    assert privileged_boot_branch(path.read_text())


@pytest.mark.parametrize("ctor", SPELLINGS)
def test_each_bound_name_fails(ctor, tmp_path):
    path = tmp_path / "main.py"
    path.write_text("key = %s\nalias = key\nif alias.value():\n    recovery()\n" % ctor)
    assert privileged_boot_branch(path.read_text())


def test_wake_setup_and_resume_pass(tmp_path):
    path = tmp_path / "boot.py"
    path.write_text(
        "from machine import Pin\n"
        "import machine\n"
        "key1 = Pin(2, Pin.IN, Pin.PULL_UP)\n"
        "key1.irq(trigger=Pin.IRQ_FALLING, wake=machine.DEEPSLEEP)\n"
        "reason = machine.wake_reason()\n"
        "if key1.value():\n"
        "    run_app()\n"
        "if reason:\n"
        "    run_app()\n"
        "else:\n"
        "    run_app()\n"
    )
    assert not privileged_boot_branch(path.read_text())


def test_other_pin_and_top_level_reset_pass(tmp_path):
    path = tmp_path / "main.py"
    path.write_text(
        "other = Pin(3)\n"
        "if other.value():\n"
        "    reset()\n"
        "reset()\n"
        "import machine\n"
        "machine.reset_cause()\n"
        "machine.wake_reason()\n"
    )
    assert not privileged_boot_branch(path.read_text())


def test_privileged_actions_fail(tmp_path):
    bodies = (
        "reset()",
        "soft_reset()",
        "machine.reset()",
        "machine.soft_reset()",
        "import os\nos.remove('cfg')",
        "import os\nos.rename('a', 'b')",
        "from os import remove\nremove('cfg')",
        "dupterm(uart)",
        "recovery()",
        "factory_reset()",
        "start_pairing()",
        "enter_safe_mode()",
        "import sys\nsys.exit(0)",
    )
    for body in bodies:
        src = "from machine import Pin\nkey = Pin(2)\nif key.value():\n"
        for line in body.splitlines():
            src += "    %s\n" % line
        path = tmp_path / "main.py"
        path.write_text(src)
        assert privileged_boot_branch(path.read_text()), body


def test_elif_after_gp2_read_fails(tmp_path):
    path = tmp_path / "boot.py"
    path.write_text(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "elif ready:\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())


def test_else_after_gp2_read_fails(tmp_path):
    path = tmp_path / "main.py"
    path.write_text(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "else:\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())


def test_nested_if_inside_else_fails(tmp_path):
    path = tmp_path / "boot.py"
    path.write_text(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "else:\n"
        "    if ready:\n"
        "        factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())
    path.write_text(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "else:\n"
        "    ready = 1\n"
        "    if ready:\n"
        "        run_app()\n"
        "    else:\n"
        "        factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())


def test_later_else_stays_dependent(tmp_path):
    path = tmp_path / "main.py"
    path.write_text(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "elif ready:\n"
        "    run_app()\n"
        "else:\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())


def test_branch_before_gp2_read_passes(tmp_path):
    path = tmp_path / "boot.py"
    path.write_text(
        "key = Pin(2)\n"
        "if ready:\n"
        "    factory_reset()\n"
        "elif key.value():\n"
        "    run_app()\n"
    )
    assert not privileged_boot_branch(path.read_text())


def test_while_on_wake_reason_fails(tmp_path):
    path = tmp_path / "boot.py"
    path.write_text(
        "import machine\n"
        "while machine.wake_reason():\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(path.read_text())


if __name__ == "__main__":
    test_firmware_boot_files_keep_normal_app_path()
    for ctor in SPELLINGS:
        assert privileged_boot_branch("if %s.value():\n    reset()\n" % ctor)
        assert privileged_boot_branch(
            "key = %s\nalias = key\nif alias.value():\n    recovery()\n" % ctor
        )
    assert not privileged_boot_branch(
        "from machine import Pin\n"
        "import machine\n"
        "key1 = Pin(2, Pin.IN, Pin.PULL_UP)\n"
        "key1.irq(trigger=Pin.IRQ_FALLING, wake=machine.DEEPSLEEP)\n"
        "reason = machine.wake_reason()\n"
        "if reason:\n"
        "    run_app()\n"
    )
    assert privileged_boot_branch(
        "import machine\nwhile machine.wake_reason():\n    soft_reset()\n"
    )
    assert privileged_boot_branch(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "elif ready:\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "else:\n"
        "    factory_reset()\n"
    )
    assert privileged_boot_branch(
        "key = Pin(2)\n"
        "if key.value():\n"
        "    run_app()\n"
        "else:\n"
        "    if ready:\n"
        "        factory_reset()\n"
    )
    assert not privileged_boot_branch(
        "key = Pin(2)\n"
        "if ready:\n"
        "    factory_reset()\n"
        "elif key.value():\n"
        "    run_app()\n"
    )
    print("PASS")
