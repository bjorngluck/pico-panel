# Power profiles

The panel picks a docked or battery profile from GP27. Dock sense is read at most every 500 ms. Settings live in `firmware/config.py`. Overrides saved from the panel live in `settings.json` on flash root. `flash.sh` and Check for update leave that file alone, same as `wifi.json`. `0` means never. `-1` means keep Wi-Fi on.

On Settings, tap `Adjust` to change these values on the panel. Each row has `-` and `+`. Booleans toggle. Changes apply at once. The panel writes `settings.json` at most once per second, and again on Back. `Reset defaults` needs a second confirm tap.

## Docked

| Name | Default | Meaning |
| --- | --- | --- |
| `DOCK_DIM_S` | 60 | Idle seconds before dim |
| `DOCK_DIM_PCT` | 20 | Dim brightness percent |
| `DOCK_OFF_S` | 300 | Idle seconds before the panel sleeps. `0` never sleeps |
| `DOCK_WIFI_ALWAYS_ON` | True | Keep Wi-Fi up while docked |

## Battery

| Name | Default | Meaning |
| --- | --- | --- |
| `BATT_DIM_S` | 30 | Idle seconds before dim |
| `BATT_DIM_PCT` | 20 | Dim brightness percent |
| `BATT_OFF_S` | 120 | Idle seconds before the panel sleeps. `0` never sleeps |
| `BATT_WIFI_OFF_GRACE_S` | 30 | Seconds after sleep before Wi-Fi turns off. `-1` keeps Wi-Fi on |
| `BATT_WIFI_WAKE_MIN` | 0 | Minutes between Wi-Fi wakes to report battery. `0` never wakes |

## Brightness, wake, and low battery

| Name | Default | Meaning |
| --- | --- | --- |
| `AUTO_BRIGHTNESS` | True | Map the light sensor to backlight duty |
| `AUTO_GAIN` | 2 | Light-to-duty gain. The sensor sits inside the case and reads low |
| `ACTIVE_PCT` | 100 | Active brightness percent when auto brightness is off |
| `BL_MIN` | 16000 | Lowest non-zero PWM duty |
| `BL_MAX` | 65535 | Full PWM duty |
| `WAKE_ON_TOUCH` | True | Touch wakes from dim or off |
| `WAKE_ON_MOTION` | True | Motion wakes from dim, and from off when this is true |
| `IMU_POLL_MS` | 250 | Motion sample period while dim or off |
| `WAKE_ON_DOCK` | True | Docking wakes from off |
| `SWALLOW_WAKE_TAP` | True | The wake tap does not hit a tile |
| `OFF_LOOP_MS` | 50 | Loop sleep while the panel is off |
| `VOLT_WARN_V` | 3.40 | Warn and paint the battery text red |
| `VOLT_CLEAR_V` | 3.45 | Clear the warn state |
| `VOLT_SHUTDOWN_V` | 3.30 | Protect: display and Wi-Fi off |
| `VOLT_WAKE_V` | 3.35 | Leave protect at this voltage |
| `VOLT_WINDOW` | 3 | Readings that must agree |
| `VOLT_SLEEP_MS` | 600000 | Protect sleep chunk |
| `LOW_BATT_CHIRP` | True | One chirp when warn starts |
| `STATUS_REFRESH_MS` | 60000 | Status and gauge refresh |

While the panel is active, the loop reads touch and cheap timers. The IMU is sampled only while dim or off. The light sensor is read on `LIGHT_PERIOD_MS`. While the panel is off, the loop polls touch IRQ, dock sense, and the IMU. A firmware update still starts only from `Check for update`.
