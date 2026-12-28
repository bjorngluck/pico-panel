"""Board entry for the base loop.

After a deep-sleep wake the cell voltage is read before the display or the
radio. The front buttons are not read here and start no boot action.
When site.local has no Wi-Fi name or password, boot shows the setup AP
and waits for a phone save or an idle timeout.
"""

import sys


def install_path():
    """Repo root and the bench folder, so the gauge module imports on device.

    tests/bench is inserted at index 0. A leftover gauge.py on the board
    root then cannot shadow it.
    """
    here = __file__.replace("\\", "/")
    marker = "/firmware/main.py"
    if here.endswith(marker):
        root = here[: -len(marker)]
    elif here.endswith("firmware/main.py"):
        root = here[: -len("firmware/main.py")].rstrip("/")
    else:
        root = ""
    if not root:
        root = "."
    bench = root + "/tests/bench"
    if root not in sys.path:
        sys.path.insert(0, root)
    while bench in sys.path:
        sys.path.remove(bench)
    sys.path.insert(0, bench)
    return root


def start_panel(machine, read_v, start_display, start_wifi):
    """Voltage gate first. Display and Wi-Fi start only when the cell allows it."""
    import gauge

    from firmware import config

    decision = gauge.boot_gate(
        machine, read_v, config.VOLT_WAKE_V, config.VOLT_SLEEP_MS
    )
    if decision != "boot":
        return decision
    start_display()
    start_wifi()
    return "boot"


def run_setup_if_needed(
    site_path="site.local",
    draw=None,
    reset=None,
    runner=None,
    battery_v=None,
):
    """Run the setup AP only when Wi-Fi keys are missing.

    Returns "skip" when site.local already has a Wi-Fi name and password.
    Returns "saved" after a successful save, and calls reset when given.
    Returns "timeout" after the idle timeout so the base loop can start.
    """
    from firmware import setup_ap

    if not setup_ap.need_setup(site_path):
        return "skip"
    run = setup_ap.run if runner is None else runner
    result = run(path=site_path, draw=draw, battery_v=battery_v)
    if result == "saved":
        if reset is not None:
            reset()
        return "saved"
    return "timeout"


def continue_after_setup(outcome, start_loop):
    """Start the base loop unless setup saved and asked for a reset."""
    if outcome == "saved":
        return "saved"
    return start_loop()


def _on_device():
    try:
        import machine
    except ImportError:
        return False
    return hasattr(machine, "Pin")


def main():
    install_path()
    if not _on_device():
        print("INFO host has no panel bus")
        return 0
    import machine

    return _run_device(machine)


def _run_device(machine):
    from machine import ADC, I2C, Pin, PWM, SPI
    import network
    import time

    import gauge

    from firmware import config
    from firmware import setup_ap
    from firmware.imu import init_imu, read_accel as read_imu
    from firmware.panel import draw_empty as paint_empty
    from firmware.panel import draw_status as paint_status, init_display
    from firmware.panel import draw_status_bar as paint_status_bar
    from firmware.panel import draw_tile as paint_tile
    from firmware.panel import draw_tile_page as paint_tile_page
    from firmware.link import Link
    from firmware.ota import Ota
    from firmware.runtime import run
    from firmware.touch import load_cal, read_point as read_touch

    def read_v():
        try:
            bus = I2C(
                1,
                sda=Pin(config.I2C_SDA),
                scl=Pin(config.I2C_SCL),
                freq=config.I2C_FREQ,
            )
            return gauge.read_vcell(bus)
        except Exception:
            return None

    started = {}

    def start_display():
        # Backlight defaults on. Drive it low before PWM takes the pin.
        pin = Pin(config.BL_PIN, Pin.OUT)
        pin.value(0)
        pwm = PWM(Pin(config.BL_PIN))
        pwm.freq(config.BL_FREQ_HZ)
        pwm.duty_u16(0)
        started["pwm"] = pwm
        tp_cs = Pin(config.TOUCH_CS, Pin.OUT, value=1)
        cs = Pin(config.SPI_LCD_CS, Pin.OUT, value=1)
        dc = Pin(config.SPI_DC, Pin.OUT, value=1)
        rst = Pin(config.SPI_RST, Pin.OUT, value=1)
        spi = SPI(
            1,
            baudrate=config.SPI_BAUD,
            sck=Pin(config.SPI_SCK),
            mosi=Pin(config.SPI_MOSI),
            miso=Pin(config.SPI_MISO),
        )
        init_display(spi, dc, cs, rst, time.sleep_ms)
        tp_cs.value(1)
        started["spi"] = spi
        started["dc"] = dc
        started["cs"] = cs
        started["tp_cs"] = tp_cs

    def start_wifi():
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        started["wlan"] = wlan

    decision = start_panel(machine, read_v, start_display, start_wifi)
    if decision != "boot":
        return 0

    ota = Ota(reset=machine.reset, battery_v=read_v)
    recovered = ota.recover_on_boot()
    if recovered == "rolled back":
        return 0

    def draw_setup(lines):
        started["pwm"].duty_u16(config.BL_MAX)
        setup_ap.draw_lines(
            started["spi"], started["dc"], started["cs"], lines
        )

    outcome = run_setup_if_needed(
        draw=draw_setup,
        reset=machine.reset,
        battery_v=read_v,
    )
    if outcome == "saved":
        return 0
    if outcome == "timeout":
        wlan = started.get("wlan")
        if wlan is not None:
            try:
                wlan.active(True)
            except Exception:
                pass

    i2c = I2C(
        1,
        sda=Pin(config.I2C_SDA),
        scl=Pin(config.I2C_SCL),
        freq=config.I2C_FREQ,
    )
    try:
        init_imu(i2c, time.sleep_ms)
    except Exception:
        pass
    adc = ADC(Pin(config.LIGHT_PIN))
    buzzer = Pin(config.BUZZER_PIN, Pin.OUT, value=0)
    coeff = load_cal()
    cache = {}

    class Board:
        def __init__(self):
            self.wlan = started["wlan"]

        def now(self):
            return time.ticks_ms()

        def ticks_diff(self, later, earlier):
            return time.ticks_diff(later, earlier)

        def sleep(self, ms):
            time.sleep_ms(ms)

        def read_light(self):
            return adc.read_u16()

        def read_gauge(self):
            try:
                return gauge.read_sample(i2c, time.ticks_ms(), "cell")
            except Exception:
                return None

        def read_accel(self):
            return read_imu(i2c)

        def read_point(self):
            try:
                return read_touch(started["spi"], started["tp_cs"])
            except Exception:
                return None

        def set_duty(self, duty):
            started["pwm"].duty_u16(duty)

        def chirp(self):
            buzzer.value(1)
            time.sleep_ms(config.CHIRP_MS)
            buzzer.value(0)

        def write_log(self, line):
            handle = open(config.LOG_PATH, "a")
            try:
                handle.write(line)
                handle.flush()
            finally:
                handle.close()

        def draw_empty(self):
            paint_empty(
                started["spi"], started["dc"], started["cs"], time.sleep_ms
            )

        def backlight_off(self):
            started["pwm"].duty_u16(0)

        def deepsleep(self, ms):
            machine.deepsleep(ms)

        def draw_status(self, changed, lines):
            paint_status(
                started["spi"], started["dc"], started["cs"], changed, lines, cache
            )

        def draw_status_bar(self, text):
            paint_status_bar(started["spi"], started["dc"], started["cs"], text)

        def draw_tile(self, tile):
            paint_tile(started["spi"], started["dc"], started["cs"], tile)

        def draw_tile_page(self, grid):
            paint_tile_page(started["spi"], started["dc"], started["cs"], grid)

    link = None
    try:
        link = Link(wlan=started.get("wlan"), ticks_diff=time.ticks_diff)
    except Exception:
        link = None
    ota.link = link
    ota.battery_v = read_v

    try:
        return run(Board(), coeff=coeff, link=link, ota=ota)
    except KeyboardInterrupt:
        print("INFO stopped")
        return 0
