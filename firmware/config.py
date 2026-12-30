"""Panel constants. Thresholds, counts, and timings live here."""

# Cell voltage guard. WINDOW readings in a row, compared on the gauge sample tick.
VOLT_WINDOW = 3
# Warn when the window stays at or below this cell voltage.
VOLT_WARN_V = 3.40
# Clear the warn state when the window stays at or above this voltage.
VOLT_CLEAR_V = 3.45
# Protect and sleep when the window stays at or below this voltage.
VOLT_SHUTDOWN_V = 3.30
# Leave protect when the cell recovers to this voltage.
VOLT_WAKE_V = 3.35
# Protect sleep chunk while waiting for recovery or dock.
VOLT_SLEEP_MS = 600000

# Same period as the cell battery run sample tick.
GAUGE_SAMPLE_MS = 60 * 1000

# Backlight PWM on GP13. Brightness is clamp(map(light), BL_MIN, BL_MAX).
BL_PIN = 13
BL_FREQ_HZ = 1000
BL_MIN = 16000
BL_MAX = 65535
BL_SMOOTH = 4
# Light-to-duty gain. The sensor sits inside the case and reads low.
AUTO_GAIN = 2
LIGHT_PERIOD_MS = 1000
LIGHT_PIN = 26
ADC_FULL = 65535
# Dock sense is read at most this often.
DOCK_POLL_MS = 500

# Time base. Power timings below are seconds unless the name ends in _MS.
MS_PER_S = 1000
SEC_PER_MIN = 60

# Dock sense on GP27. High is docked, pull-down, same pin as tests/bench/dock_sense.py.
DOCK_PIN = 27
# Docked idle: dim after this many seconds.
DOCK_DIM_S = 60
# Docked dim brightness as a percent of full duty.
DOCK_DIM_PCT = 20
# Docked idle: sleep the panel after this many seconds. 0 means never.
DOCK_OFF_S = 300
# Docked: keep Wi-Fi up even after the panel sleeps.
DOCK_WIFI_ALWAYS_ON = True

# Battery idle: dim after this many seconds.
BATT_DIM_S = 30
# Battery dim brightness as a percent of full duty.
BATT_DIM_PCT = 20
# Battery idle: sleep the panel after this many seconds. 0 means never.
BATT_OFF_S = 120
# Battery: seconds after panel sleep before Wi-Fi turns off. -1 keeps Wi-Fi on.
BATT_WIFI_OFF_GRACE_S = 30
# Battery: wake Wi-Fi every N minutes to report, then off again. 0 means no wake.
BATT_WIFI_WAKE_MIN = 0

# Auto brightness from the light sensor. When off, ACTIVE_PCT is used.
AUTO_BRIGHTNESS = True
# Active brightness percent when auto brightness is off.
ACTIVE_PCT = 100
# Full-scale percent for brightness math.
PCT_MAX = 100
# Backlight duty when the panel is asleep.
OFF_PCT = 0

# Touch wakes the panel from dim or off.
WAKE_ON_TOUCH = True
# Motion wakes the panel. From off only when this is true.
WAKE_ON_MOTION = True
# IMU sample period while watching for motion.
IMU_POLL_MS = 250
# Docking wakes the panel from off.
WAKE_ON_DOCK = True
# The tap that wakes from dim or off does not hit a tile.
SWALLOW_WAKE_TAP = True
# Loop sleep while the panel is off, longer than LOOP_MS.
OFF_LOOP_MS = 50
# ILI9488 sleep-in and sleep-out commands.
LCD_SLPIN = 0x10
LCD_SLPOUT = 0x11
# Wait after SLPOUT before drawing.
SLPOUT_WAIT_MS = 120

# One chirp when the low-battery warn state is entered.
LOW_BATT_CHIRP = True

# XPT2046. Calibration file is gitignored with the rest of local/.
TOUCH_DEBOUNCE_MS = 15
TOUCH_Z_MIN = 150
TOUCH_CAL_PATH = "local/touch_cal"
TOUCH_CMD_X = 0xD0
TOUCH_CMD_Y = 0x90
TOUCH_CMD_Z = 0xB0
TOUCH_CS = 16
TOUCH_IRQ = 17
TOUCH_BAUD = 2000000
SCREEN_W = 480
SCREEN_H = 320
RAW_FULL = 4096.0

# Tile grid. Defaults are 3x2. Raise GRID_COLS or GRID_ROWS to grow the grid.
GRID_COLS = 3
GRID_ROWS = 2
TZ_OFFSET_MIN = 120
STATUS_BAR_H = 24
TILE_PAD = 8
STATUS_REFRESH_MS = 60000
NTP_TIMEOUT_S = 3

# ICM-20948 accel. Sum of absolute axis deltas, about a quarter g at +/-2 g.
IMU_ADDR = 0x68
IMU_WAKE_DELTA = 4000
# ICM-20948 register bank select.
IMU_REG_BANK = 0x7F
# Bank 0 holds the accel output registers.
IMU_BANK_0 = 0x00
# Power management. 0x01 leaves the clock on and clears sleep.
IMU_PWR_MGMT_1 = 0x06
IMU_WAKE = 0x01
# Accel X high byte. Six bytes cover X, Y, and Z.
IMU_ACCEL_XOUT = 0x2D
IMU_ACCEL_BYTES = 6
IMU_AXES = 3

# Buzzer on GP14. One short chirp when the warn state is entered.
BUZZER_PIN = 14
CHIRP_MS = 40

# I2C1, MAX17048 and ICM-20948.
I2C_SDA = 6
I2C_SCL = 7
I2C_FREQ = 100000
GAUGE_ADDR = 0x36

# Display SPI. Shared with the touch controller, separate chip selects.
SPI_SCK = 10
SPI_MOSI = 11
SPI_MISO = 12
SPI_DC = 8
SPI_LCD_CS = 9
SPI_RST = 15
SPI_BAUD = 40000000

LOOP_MS = 10
LOG_PATH = "/log_battery.jsonl"
EMPTY_HOLD_MS = 2000
STATUS_LINES = 4
LINE_H = 16

# Bridge link. Wi-Fi wait is polled from the base loop. NTP uses ntp_host only.
LINK_WIFI_TIMEOUT_MS = 15000
LINK_RETRY_MS = 1000
LINK_BACKOFF_MAX_MS = 16000
LINK_TLS_TIMEOUT_S = 5
LINK_NTP_TIMEOUT_MS = 5000

# Dev-image OTA. Production images leave this off and stay BOOTSEL-only.
OTA_DEV = True
OTA_LOW_CELL_V = 3.4
OTA_GOOD_MS = 15000
OTA_ROOT = "/ota"

# Tile grid. 3x2 under the status line. No full framebuffer.
TILE_COLS = GRID_COLS
TILE_ROWS = GRID_ROWS
TILE_STATUS_H = STATUS_BAR_H
TILE_DOTS_H = 12
TILE_MARGIN = TILE_PAD
TILE_GAP = 8
TILE_EDGE = 28
TILE_SWIPE_MIN = 60
TILE_BAND_H = 32
TILE_REFRESH_MS = 2000
TILE_PENDING_MS = 4000

# Settings editor. Rows and buttons stay large enough to tap.
LIGHTS_CACHE_PATH = "lights_cache.json"
LIGHTS_CACHE_SAVE_MS = 60000
ALARM_CACHE_PATH = "alarm_cache.json"
ALARM_CACHE_SAVE_MS = 60000
ALARM_CONFIRM_MS = 3000
ALARM_PANIC_MS = 5000
ALARM_ZONE_ROWS = 5
SETTINGS_PATH = "settings.json"
SETTINGS_SAVE_MS = 1000
SETTINGS_ROWS = 4
SETTINGS_ROW_H = 48
SETTINGS_ROW_GAP = 4
SETTINGS_ROW_TOP = 28
SETTINGS_BTN_W = 56
SETTINGS_BTN_H = 48
SETTINGS_NAV_H = 48
SETTINGS_NAV_Y = 264
