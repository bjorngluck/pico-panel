"""Host checks for the cell-voltage guard. Fuel gauge and machine are fakes."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "bench"))
sys.path.insert(0, ROOT)

import gauge

from firmware import config
from firmware.main import start_panel
from firmware.status import CHARGE_ME, empty_log_line


def _guard():
    return gauge.VoltageGuard(
        config.VOLT_WARN_V,
        config.VOLT_CLEAR_V,
        config.VOLT_SHUTDOWN_V,
        config.VOLT_WINDOW,
    )


class Chip:
    """MAX17048 stand-in. One VCELL register."""

    def __init__(self, hi, lo):
        self.hi = hi
        self.lo = lo
        self.reads = 0
        self.regs = []

    def readfrom_mem(self, addr, memaddr, nbytes):
        self.reads += 1
        self.regs.append((addr, memaddr, nbytes))
        assert addr == gauge.ADDR
        assert memaddr == gauge.REG_VCELL
        assert nbytes == 2
        return bytes((self.hi, self.lo))


class Machine:
    DEEPSLEEP_RESET = 7
    PWRON_RESET = 1

    def __init__(self, cause):
        self.cause = cause
        self.sleeps = []

    def reset_cause(self):
        return self.cause

    def deepsleep(self, ms):
        self.sleeps.append(ms)


def test_thresholds_live_in_one_config():
    assert config.VOLT_WINDOW == 3
    assert config.VOLT_WARN_V == 3.40
    assert config.VOLT_CLEAR_V == 3.45
    assert config.VOLT_SHUTDOWN_V == 3.30
    assert config.VOLT_WAKE_V == 3.35
    assert config.VOLT_SLEEP_MS == 600000
    assert config.GAUGE_SAMPLE_MS == 60 * 1000


def test_gauge_tick_matches_battery_run():
    import battery_run

    assert config.GAUGE_SAMPLE_MS == battery_run.INTERVAL_MS


def test_vcell_decode_from_mock_gauge():
    # 0xAA00 is 3.40 V. 0xA500 is 3.30 V. 0xA700 is 3.34 V. 0xA780 is 3.35 V.
    assert gauge.read_vcell(Chip(0xAA, 0x00)) == 3.40
    assert gauge.read_vcell(Chip(0xA5, 0x00)) == 3.30
    assert gauge.read_vcell(Chip(0xA7, 0x00)) == 3.34
    assert gauge.read_vcell(Chip(0xA7, 0x80)) == 3.35
    assert gauge.read_vcell(Chip(0xC0, 0x00)) == 3.84


def test_warn_needs_three_in_a_row_and_keeps_last_three():
    guard = _guard()
    chip = Chip(0xAA, 0x00)
    first = guard.push(gauge.read_vcell(chip))
    second = guard.push(gauge.read_vcell(chip))
    assert first.warning is False
    assert first.chirp is False
    assert second.warning is False
    assert chip.reads == 2
    third = guard.push(gauge.read_vcell(chip))
    assert third.warning is True
    assert third.chirp is True
    assert third.shutdown is False
    assert chip.reads == 3
    assert guard.readings == [3.40, 3.40, 3.40]
    guard.push(3.41)
    guard.push(3.39)
    assert guard.readings == [3.40, 3.41, 3.39]
    assert len(guard.readings) == config.VOLT_WINDOW


def test_single_dip_is_ignored():
    guard = _guard()
    assert guard.push(config.VOLT_SHUTDOWN_V).shutdown is False
    assert guard.push(3.80).warning is False
    outcome = guard.push(3.80)
    assert outcome.warning is False
    assert outcome.shutdown is False
    assert outcome.chirp is False
    guard = _guard()
    guard.push(config.VOLT_WARN_V)
    guard.push(config.VOLT_WARN_V)
    outcome = guard.push(config.VOLT_WARN_V + 0.01)
    assert outcome.warning is False
    assert outcome.chirp is False


def test_hysteresis_clear_and_one_chirp():
    guard = _guard()
    assert guard.push(config.VOLT_WARN_V).chirp is False
    assert guard.push(config.VOLT_WARN_V).chirp is False
    assert guard.push(config.VOLT_WARN_V).chirp is True
    assert guard.push(config.VOLT_WARN_V).chirp is False
    assert guard.push(3.39).chirp is False
    assert guard.warning is True
    # 3.44 is above the warn line and below the clear line.
    assert guard.push(3.44).warning is True
    assert guard.push(3.44).warning is True
    held = guard.push(3.44)
    assert held.warning is True
    assert held.chirp is False
    assert guard.push(config.VOLT_CLEAR_V).warning is True
    assert guard.push(config.VOLT_CLEAR_V).warning is True
    cleared = guard.push(config.VOLT_CLEAR_V)
    assert cleared.warning is False
    assert cleared.chirp is False
    guard.push(config.VOLT_WARN_V)
    guard.push(config.VOLT_WARN_V)
    again = guard.push(config.VOLT_WARN_V)
    assert again.warning is True
    assert again.chirp is True


def test_shutdown_sequence_order():
    order = []

    class Wlan:
        def active(self, flag):
            order.append(("wifi", flag))

    guard = _guard()
    chip = Chip(0xA5, 0x00)
    assert guard.push(gauge.read_vcell(chip)).shutdown is False
    assert guard.push(gauge.read_vcell(chip)).shutdown is False
    outcome = guard.push(gauge.read_vcell(chip))
    assert outcome.shutdown is True
    assert outcome.chirp is False
    assert chip.reads == 3

    def log_write(line):
        order.append(("log", line))

    gauge.shutdown_cell(
        log_write,
        lambda: order.append("screen"),
        lambda: order.append("backlight"),
        Wlan(),
        lambda ms: order.append(("sleep", ms)),
        config.VOLT_SLEEP_MS,
        empty_log_line(gauge.read_vcell(Chip(0xA5, 0x00))),
    )
    assert [item[0] if isinstance(item, tuple) else item for item in order] == [
        "log",
        "screen",
        "backlight",
        "wifi",
        "sleep",
    ]
    assert "battery empty" in order[0][1]
    assert "3.30" in order[0][1]
    assert order[3] == ("wifi", False)
    assert order[4] == ("sleep", 600000)
    assert CHARGE_ME not in order[0][1]


def _panel(cause, chip):
    order = []
    machine = Machine(cause)

    def read_v():
        order.append("voltage")
        return gauge.read_vcell(chip)

    def start_display():
        order.append("display")

    def start_wifi():
        order.append("wifi")

    decision = start_panel(machine, read_v, start_display, start_wifi)
    return decision, order, machine, chip


def test_wake_below_3_35_sleeps_without_display_or_wifi():
    decision, order, machine, chip = _panel(Machine.DEEPSLEEP_RESET, Chip(0xA7, 0x00))
    assert decision == "sleep"
    assert order == ["voltage"]
    assert machine.sleeps == [config.VOLT_SLEEP_MS]
    assert chip.reads == 1


def test_wake_at_and_above_3_35_boots():
    at, order, machine, chip = _panel(Machine.DEEPSLEEP_RESET, Chip(0xA7, 0x80))
    assert at == "boot"
    assert order == ["voltage", "display", "wifi"]
    assert machine.sleeps == []
    assert chip.reads == 1

    above, order, machine, chip = _panel(Machine.DEEPSLEEP_RESET, Chip(0xA8, 0x00))
    assert above == "boot"
    assert gauge.read_vcell(chip) == 3.36
    assert order == ["voltage", "display", "wifi"]
    assert machine.sleeps == []


def test_cold_boot_does_not_read_the_gauge_first():
    decision, order, machine, chip = _panel(Machine.PWRON_RESET, Chip(0xA7, 0x00))
    assert decision == "boot"
    assert order == ["display", "wifi"]
    assert machine.sleeps == []
    assert chip.reads == 0


def test_boot_gate_without_deepsleep_reset_uses_the_voltage_gate():
    import types

    board = types.ModuleType("machine")
    sleeps = []

    def reset_cause():
        raise AssertionError("reset cause is not available")

    def deepsleep(ms):
        sleeps.append(ms)

    board.reset_cause = reset_cause
    board.deepsleep = deepsleep
    assert getattr(board, "DEEPSLEEP_RESET", None) is None

    low = gauge.boot_gate(board, lambda: 3.34, config.VOLT_WAKE_V, config.VOLT_SLEEP_MS)
    assert low == "sleep"
    assert sleeps == [config.VOLT_SLEEP_MS]

    at = gauge.boot_gate(
        board, lambda: config.VOLT_WAKE_V, config.VOLT_WAKE_V, config.VOLT_SLEEP_MS
    )
    assert at == "boot"
    above = gauge.boot_gate(board, lambda: 3.36, config.VOLT_WAKE_V, config.VOLT_SLEEP_MS)
    assert above == "boot"
    assert sleeps == [config.VOLT_SLEEP_MS]


def test_install_path_puts_bench_ahead_of_root():
    from firmware.main import install_path

    saved = list(sys.path)
    try:
        root = install_path()
        bench = root + "/tests/bench"
        sys.path[:] = [entry for entry in saved if entry not in (root, bench)]
        sys.path.insert(0, root)
        assert install_path() == root
        assert sys.path[0] == bench
        assert sys.path.index(bench) < sys.path.index(root)
        assert install_path() == root
        assert sys.path[0] == bench
        assert sys.path.count(bench) == 1
    finally:
        sys.path[:] = saved


def test_board_methods_do_not_call_their_own_names():
    import ast

    path = os.path.join(ROOT, "firmware", "main.py")
    tree = ast.parse(open(path).read())
    found = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef) or node.name != "Board":
            continue
        found = True
        for method in node.body:
            if not isinstance(method, ast.FunctionDef):
                continue
            for child in ast.walk(method):
                if not isinstance(child, ast.Call) or not isinstance(child.func, ast.Name):
                    continue
                assert child.func.id != method.name
    assert found


def test_boot_files_do_not_arm_key1_or_reset():
    from tests.test_firmware_boot_pins import privileged_boot_branch

    firmware = os.path.join(ROOT, "firmware")
    for name in os.listdir(firmware):
        if not name.endswith(".py"):
            continue
        text = open(os.path.join(firmware, name)).read()
        assert "GP2" not in text
        assert "KEY1" not in text
        assert "Pin(2" not in text
    main_text = open(os.path.join(firmware, "main.py")).read()
    assert not privileged_boot_branch(main_text)
