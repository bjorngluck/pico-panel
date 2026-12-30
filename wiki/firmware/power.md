# Power profiles

The panel picks a docked or battery profile from GP27 each loop. Settings live in `firmware/config.py`. `0` means never. `-1` means keep Wi-Fi on.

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
| `ACTIVE_PCT` | 100 | Active brightness percent when auto brightness is off |
| `BL_MIN` | 8000 | Lowest non-zero PWM duty |
| `BL_MAX` | 65535 | Full PWM duty |
| `WAKE_ON_TOUCH` | True | Touch wakes from dim or off |
| `WAKE_ON_MOTION` | True | Motion wakes from dim, and from off when this is true |
| `IMU_POLL_MS` | 250 | Motion sample period |
| `WAKE_ON_DOCK` | True | Docking wakes from off |
| `SWALLOW_WAKE_TAP` | True | The wake tap does not hit a tile |
| `OFF_LOOP_MS` | 50 | Loop sleep while the panel is off |
| `VOLT_WARN_V` | 3.40 | Warn and paint the battery text red |
| `VOLT_SHUTDOWN_V` | 3.30 | Protect: display and Wi-Fi off |
| `VOLT_WAKE_V` | 3.35 | Leave protect at this voltage |
| `VOLT_WINDOW` | 3 | Readings that must agree |
| `VOLT_SLEEP_MS` | 600000 | Protect sleep chunk |
| `LOW_BATT_CHIRP` | True | One chirp when warn starts |
| `STATUS_REFRESH_MS` | 60000 | Status and gauge refresh |

While the panel is off, the loop polls touch IRQ, dock sense, and the IMU. A firmware update still starts only from `Check for update`.
