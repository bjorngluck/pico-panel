# Alarm

Tile 4 opens the Alarm screen. The panel never holds the Home Assistant token or the alarm code. Those stay in `gateway/deploy/local/config`.

Copy the example, then fill in the real entity ids on the host only:

```
cp gateway/alarm.example.json gateway/deploy/local/config/alarm.json
```

`alarm.json` is gitignored with the rest of `gateway/deploy/local/`. Missing file returns 503 `{"error": "alarm not configured"}`.

## Fields the owner fills in

| Field | What to put there |
| --- | --- |
| `panel` | Home Assistant alarm panel entity, for example `alarm_control_panel.example` |
| `code` | Alarm code if the panel requires one. Leave `""` when no code is needed. The gateway never returns this value and never writes it to logs |
| `zones[].id` | Short id used in `/alarm/zones/<id>/bypass` |
| `zones[].name` | Label shown on the Open zones list |
| `zones[].sensor` | Zone sensor entity. `on` means open |
| `zones[].bypass` | `{service, entity_id, data?}` used to bypass that zone |
| `zones[].unbypass` | `{service, entity_id, data?}` used to clear the bypass |
| `zones[].bypassed_entity` | Entity whose `on` state means the zone is bypassed |
| `panic.service` | Service called after the panel double-confirms panic |
| `panic.entity_id` | Entity passed to that panic service |
| `panic.data` | Optional extra service data. Do not put the alarm code here |

Actions are generic `{service, entity_id, data?}`, so any integration can sit behind a zone or panic button.

Example with placeholders only:

```
{
  "panel": "alarm_control_panel.example",
  "code": "",
  "zones": [
    {
      "id": "z1",
      "name": "Front Door",
      "sensor": "binary_sensor.example_zone_1",
      "bypass": {"service": "switch.turn_on", "entity_id": "switch.example_zone_1_bypass"},
      "unbypass": {"service": "switch.turn_off", "entity_id": "switch.example_zone_1_bypass"},
      "bypassed_entity": "switch.example_zone_1_bypass"
    }
  ],
  "panic": {"service": "button.press", "entity_id": "button.example_panic"}
}
```

## Gateway

All alarm paths need `X-Code`.

- `GET /alarm` returns `{state, ready, zones:[{id,name,open,bypassed}], stale, age_ms}` from the same Home Assistant cache as lights. Alarm entities are added to that subscription.
- `POST /alarm/disarm`, `POST /alarm/arm` (`alarm_arm_away`), and `POST /alarm/stay` (`alarm_arm_home`) pass `code` when it is set, then update the cache.
- `POST /alarm/zones/<id>/bypass` with `{"bypass": true}` or `{"bypass": false}` calls the configured bypass or unbypass action.
- `POST /alarm/panic` needs `{"confirm": "PANIC"}`. Any other body is 400. Panic is limited to once per 30 s.

Each alarm action is logged to `gateway/deploy/local/logs/alarm.jsonl` without the code.

After changing gateway code, rebuild from `gateway/deploy`:

```
docker compose -p pico-panel up -d --build
```

## Panel

The Alarm screen is a 3x2 grid. Row 1 is Disarm, Arm, and Stay. Row 2 is Open zones, Panic, and Back. The top bar shows Disarmed, Armed away, Armed home, Arming, Triggered, Not ready, or Unknown.

Disarm, Arm, and Stay need a second tap within 3 s. Panic needs two confirm screens, and each step cancels after 5 s. The second confirm button is in a different place from the first.

Open zones lists open zones, and bypassed zones marked as bypassed, with a Bypass or Unbypass button. Five rows fit on a page. An empty list shows `All zones closed`.

The panel draws the last cached alarm state at once, then refreshes. `alarm_cache.json` stays on flash and is left alone by `flash.sh` and Check for update.
