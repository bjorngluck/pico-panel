# Status and roadmap

| Piece | State |
| --- | --- |
| ILI9488 display drivers | In tree: `firmware/panel.py`, `firmware/text.py`, `firmware/config.py` |
| Phone Wi-Fi setup | In tree: `firmware/setup_ap.py` |
| Gateway check | `GET /status` with `X-Code` |
| Tile UI shell | Status bar, configurable grid (3x2 default), Lights from the gateway, local tile toggle, Settings |
| Power profiles | Docked and battery dim, sleep, Wi-Fi grace, wake, and low-battery protect |
| Manual update | Settings `Check for update`. Boot does not install a release |
| USB flash | `./flash.sh` |

The panel never holds a Home Assistant token. Lights go through `GET /lights` and `POST /lights/<id>/toggle` on the gateway. Alarm goes through `GET /alarm` and the `/alarm` POST paths.
