# Case and dock

OpenSCAD source is in `hardware/case/` and `hardware/dock/`. Generated STLs and most PNGs stay out of git. The committed renders are `hardware/case/png/dock_with_handheld.png` and `hardware/case/png/exploded_panel.png`.

<figure class="ph-figure" markdown>
  ![Pico Panel handheld seated in the desk dock, front three-quarter view](../assets/dock_with_handheld.png)
  <figcaption>Desk dock with the handheld seated.</figcaption>
</figure>

<figure class="ph-figure" markdown>
  ![Pico Panel handheld closed view](../assets/handheld_closed.png)
  <figcaption>Assembled Pico Panel handheld.</figcaption>
</figure>

<figure class="ph-figure" markdown>
  ![Pico Panel exploded assembly](../assets/exploded_panel.png)
  <figcaption>Exploded stack of the Pico Panel handheld.</figcaption>
</figure>

## Case v0

Notes: [hardware/case/README.md](https://github.com/bjorngluck/pico-panel/blob/main/hardware/case/README.md). OpenSCAD v0 with bench fit history in that README. Print `fit_coupon` and verify dimensions on your parts before a production run.

- Handheld, assembled: about 103.8 x 81.2 x 35.2 mm
- Dock: about 110.8 x 72.0 x 51.1 mm, handheld at 65 degrees
- Cell pocket under a 1.2 mm printed shelf. The pouch takes no screw load
- Print PETG, 0.4 mm nozzle, supports off
- Print `fit_coupon` first, then measure real parts

```
cd hardware/case
./render.sh
```

`render.sh` needs OpenSCAD. On a headless box also use `xvfb-run`.

## Desk dock (lite3)

Notes: [hardware/dock/README.md](https://github.com/bjorngluck/pico-panel/blob/main/hardware/dock/README.md).

The current dock direction keeps the original front, opens the skeleton behind, and uses a cable S-clamp with no cover.

```
cd hardware/dock
./render_lite.sh
```

Dock 5 V comes in on the pogo (GND, 5V, NC, 5V, GND), through the reverse-block diode, into the board USB_5V net.
