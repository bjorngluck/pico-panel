# Dev OTA bench

Dev image only, unsigned, harden later. Production images stay BOOTSEL-only. The panel pulls. It opens no listening port.

The app bundle is `main.py`, `firmware/**/*.py`, `tests/bench/gauge.py`, and `tests/bench/display_strip.py`. The bridge never serves `site.local`, `local/`, keys, or counter files. The panel never writes those paths during OTA.

Placeholders: `bridge.example.invalid`, `192.0.2.10`.

## 1. Build the bundle

From the repo root on the bridge host:

```
python scripts/build_ota_bundle.py --out local/ota
```

That writes the allowed `.py` files and `manifest.json` into `local/ota`. The version is a hash of the file list. The same bytes keep the same version, and the panel skips a matching version.

## 2. Point the bridge at the bundle

In the gitignored local config (`local/bridge.json` on a deploy host, or the file you pass to `python -m bridge`):

```
"ota_dir": "local/ota"
```

Restart the bridge. Leave `ota_dir` unset to keep OTA off. Example listen address: `192.0.2.10`.

The local config still holds the HA URL and secret paths. Do not put tokens in the OTA bundle.

## 3. Flash the dev image once over USB

OTA can replace the app only after the board already runs firmware that contains `firmware/ota.py`. First install stays `mpremote` or `./flash.sh`.

```
./flash.sh
```

Confirm `site.local` and `local/` are already on the board from the earlier bench setup. `flash.sh` does not copy those files.

## 4. Boot and watch the status page

Reset the board. After the link is up, the last status line shows OTA state:

- `ota idle`
- `ota checking`
- `ota 3/22` while files download (`x/y`)
- `ota fail hash` or another `ota fail` reason
- `ota rolled back`

A cell below 3.4 V skips the download. Charge the panel and reset, or wait for the next check.

On a new version the panel writes files under `/ota/stage/`, checks SHA-256, moves the live app files to `/ota/prev/`, swaps the staged files into place, writes the version marker, and resets.

## 5. Confirm rollback

The boot marker is `pending` after a swap. The main loop marks `good` after 15 seconds. If the next boot still finds `pending`, the panel restores `/ota/prev/` and resets. `site.local` and `local/` stay in place.

To force that path on the bench, interrupt power during the first seconds after the OTA reset, then power the board again.

## 6. Push a second revision

Edit a firmware file, rebuild the bundle, restart the bridge if it caches nothing (this build reads the directory on each request), and reset the panel or wait for the boot check.

```
python scripts/build_ota_bundle.py --out local/ota
```

USB `mpremote` remains the recovery path if the staged image cannot boot far enough to roll back.
