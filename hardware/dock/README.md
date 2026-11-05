# Desk dock (lite3)

OpenSCAD source for the current desk dock direction: original front kept, open skeleton behind, cable S-clamp, no cover.

## Files (source only)
- `dock_lite3.scad` : main dock model (`part = "dock" | "preview" | "none"`).
- `view_lite3.scad` : thin preview wrapper.
- `params.scad`, `lib.scad` : shared params and helpers (included by the model).
- `render_lite.sh` : local STL/PNG render helper. Do not commit `stl/` or `png/` outputs.

## Design notes
- Outer shape and footprint match the original dock (about 110.8 x 72.0 x 51.1 mm), 65 deg lean.
- Front block, socket, pogo, buttons and channel follow the prior lite2 / original front.
- Behind the front: ramp plate with open "house window" skeleton to cut plastic.
- Cable path uses an S-clamp; no separate cover part.
- Print with supports off (bench note, 2026-11-05).

## Render
```bash
./render_lite.sh
```
Needs OpenSCAD. PNG previews also need `xvfb-run`. Keep generated STLs and PNGs out of git.
