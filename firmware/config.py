"""Panel constants. Thresholds, counts, and timings live here."""

# Cell voltage guard. WINDOW readings in a row, compared on the gauge sample tick.
VOLT_WINDOW = 3
VOLT_WARN_V = 3.40
VOLT_CLEAR_V = 3.45
VOLT_SHUTDOWN_V = 3.30
VOLT_WAKE_V = 3.35
VOLT_SLEEP_MS = 600000

# Same period as the cell battery run sample tick.
GAUGE_SAMPLE_MS = 60 * 1000

# Backlight PWM on GP13. Brightness is clamp(map(light), BL_MIN, BL_MAX).
BL_PIN = 13
BL_FREQ_HZ = 1000
BL_MIN = 8000
BL_MAX = 65535
BL_SMOOTH = 4
LIGHT_PERIOD_MS = 1000
LIGHT_PIN = 26
ADC_FULL = 65535

# Idle, measured from the last touch or motion.
IDLE_DIM_S = 30
IDLE_OFF_S = 120

# XPT2046. Calibration file is gitignored with the rest of local/.
TOUCH_DEBOUNCE_MS = 30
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
STATUS_BAR_H = 36
TILE_PAD = 8
STATUS_REFRESH_MS = 60000
NTP_TIMEOUT_S = 3

# ICM-20948 accel. Sum of absolute axis deltas, about a quarter g at +/-2 g.
IMU_ADDR = 0x68
IMU_WAKE_DELTA = 4000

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
SPI_BAUD = 24000000

LOOP_MS = 20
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
TILE_BAND_H = 16
TILE_REFRESH_MS = 2000
TILE_PENDING_MS = 4000
