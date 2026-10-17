# Pico Panel case v0 (handheld + desk dock)

Status: **draft, not printed, not fit-checked against real parts.** Every file compiles in OpenSCAD 2021.01 with no warnings. All numbers marked MEASURE are guesses: print `fit_coupon` first, then measure the real parts and update `params.scad`.

## Files

| File | What it is |
| --- | --- |
| `params.scad` | Every dimension, in one place. Tags: [WIKI] from the Waveshare drawing, [DS] from a datasheet, MEASURE for guesses |
| `lib.scad` | Shared modules (outline, teardrop holes, port cuts) |
| `handheld_front.scad` | Front bezel: display window with lip, 4 seam bosses with M2 inserts, LDR window |
| `handheld_back.scad` | `part="back"`: back shell with the cell pocket, the chin block (pogo socket + 2 magnets), ports, vents, BOOTSEL pinhole. `part="shelf"`: the 1.2 mm cell shelf with the 4 board standoffs |
| `dock.scad` | `part="dock"`: desk cradle. `part="cover"`: electronics bay cover. `part="preview"`: dock with the handheld envelope |
| `fit_coupon.scad` | Fit test coupon |
| `assembly.scad` | Preview only: whole stack with dummy board, LCD, Pico, cell and gauge, optional section cut |
| `render.sh` | Re-renders every STL and PNG |
| `stl/` | `handheld_front.stl`, `handheld_back.stl`, `handheld_shelf.stl`, `dock.stl`, `dock_cover.stl`, `fit_coupon.stl` (all in print orientation) |
| `png/` | One preview per STL, plus `assembly_section.png` and `dock_with_handheld.png` |

## Overall size (from the STLs)

- Handheld, assembled: **98.8 x 80.4 x 32.9 mm** (W x H x D).
- Dock: **105.8 x 72.0 x 51.6 mm** (W x D x H), handheld at 65 deg from horizontal.
- The cell costs **7.7 mm of depth** (6.5 mm pocket + 1.2 mm shelf). Without a cell the same stack is about 25.2 mm deep. That's arithmetic, not a modelled no-cell variant.
- The cell also costs height. The pouch (57 mm) is nearly as tall as the board (57.2 mm), and it would cover the Pico BOOTSEL button, so the pocket is shifted about 15 mm toward the dock edge. That's what sets the 18 mm chin under the board. The chin also holds the pogo, magnets and the reverse-block bay, so a no-cell build would still need about 11 mm of it, roughly 7 mm shorter overall.

## How it goes together

Stack from the front: bezel plate (2.0) / 0.5 mm foam on the LCD frame / LCD 3.6 / PCB 1.6 / Pico zone 15.0 + 0.5 air / shelf 1.2 / cell pocket 6.5 (pouch 4.9, so 1.6 mm air above it) / back wall 2.0.

- **The board is clamped, not screwed.** The Waveshare product photo shows the display module covering all 4 board holes from the front, so there's no way to drive a screw. The 4 shelf standoffs have 2 mm locating pins that go into the board holes from behind. The bezel presses the LCD frame through 0.5 mm foam tape. Load path: bezel, LCD, PCB, standoffs, shelf, then the solid end strips and rails of the back shell. `board_fix="insert"` puts M2 insert holes in the standoffs instead, if the holes turn out to be reachable.
- **The pouch carries no load.** It sits in its own 80 x 58 x 6.5 pocket with 0.5 mm per side and 1.6 mm above it. Nothing touches it from above except the shelf. The two bottom standoffs stand on the shelf just inside the pocket edge, about 1 to 4 mm in. Three 1.5 mm ribs on the shelf stiffen the span. The top two standoffs sit outside the pocket on pillars that go down to the back wall.
- The shelf is a separate plate because a 1.2 mm shelf spanning 80 x 58 can't be printed in one piece without supports. It drops in on the end strips, rails and pillars.
- **Seam:** 4 x M2 x 8 screws go in from the back through counterbores (about 20 mm deep, so use a long driver) into heat-set inserts in the bezel bosses. A 1.5 mm tongue on the back shell locates the bezel. The seam is at Z = -1.0, just behind the PCB.
- **Void stickers:** 9 mm round recess over the bottom-left seam screw. 14 x 10 mm recess over the BOOTSEL pinhole on the back. 15 x 8 mm recess on the top face over the Pico USB opening.
- **Ports:** board micro USB and Pico micro USB share one opening in the top edge. It's open down from the seam so the Pico USB, which sticks out about 2.4 mm, can drop in. Also on the top edge: microSD slot with a finger scoop, and the audio jack. Light sensor: a 3 mm front window plus a 6 x 4 mm side slot, right end. KEY1 and RESET: paperclip holes in the bottom edge with 6 mm guide sleeves (recessed, so the dock can't press them). BOOTSEL: 1.4 mm pinhole through the back wall, with a tube that bypasses the cell pocket.
- **Vents:** 13 slots in the back wall and the shelf, in the band above the Pico. That's outside the cell pocket.
- **Chin, left to right (front view):** magnet, pogo socket, magnet, then the reverse-block bay (20 x 12 mm, 7.1 mm clear height under the RESET sleeve). It sits on the shelf, so the shelf separates it from the pouch. Phase 0 it takes the 1N5822 (DO-201AD, 5.3 x 9.5 mm, lying flat with bent leads) plus the 5.1k/6.8k divider. In v1 the LM66100 board goes into the same bay. The diode sits between the pogo 5V rail and the board USB_5V, with the divider on the pogo side, so a USB cable in the board can't make the exposed pogo pads live. The MAX17048 bay (26 x 18.4) is on the shelf under the board's low-part zone, next to the battery header. A 16 x 3 mm lead slot in the shelf brings the cell lead up to the gauge.
- **Dock:** solid hull cradle with a 0.5 mm per side socket. A 45 deg key fills the back-bottom corner and matches a 4 mm chamfer on the handheld, so the handheld only seats screen-forward. Male pogo and 2 magnet pockets are in the socket floor. A vertical wire hole and a groove lead to a bottom-open bay (24 x 15 mm, 45 deg gable roof) for the micro USB breakout and wiring only (no diode in the dock). Micro USB input is on the rear face. A cover plate is held by 2 M2 screws into inserts, plus 4 recesses for 10 mm rubber feet.

## Parts list (per handheld + dock)

Printed: handheld_front, handheld_back, handheld_shelf, dock, dock_cover (fit_coupon first).

| Qty | Part |
| --- | --- |
| 6 | M2 heat-set insert, 3.5 mm OD, about 4 mm long (4 bezel, 2 dock cover) |
| 4 | M2 x 8 socket or pan head (seam) |
| 2 | M2 x 5 or 6 countersunk or pan head (dock cover) |
| 1 pair | NDE3D 5-way magnetic pogo, 2.8 mm pitch (female in the handheld, male in the dock), epoxy or 4 x M1.4 self tappers |
| 4 | 6 x 3 mm disc magnets (2 per side, opposite poles facing out), CA or epoxy |
| 1 | Adafruit MAX17048 #5580 + 2 short JST PH 2.0 leads |
| 1 | Reverse-block part in the handheld chin bay: 1N5822 for phase 0, LM66100 board for v1 (never both), plus the 5.1k/6.8k divider on the pogo side. Bay max 20 x 12 x 7 mm |
| 1 | micro USB breakout for the dock (max 16 x 14 mm) |
| - | 0.5 mm foam tape (LCD frame), 4 rubber feet 10 mm, void stickers |

## Print settings (PETG, 0.4 nozzle)

Typical values, so tune them to your printer and filament: nozzle 235 to 245 C, bed 75 to 85 C, 0.2 mm layers, 3 perimeters (4 helps the insert bosses), 4 top and 4 bottom layers, 15 to 20 % gyroid, fan 30 to 50 %. Use a textured PEI or glue stick so PETG doesn't fuse to smooth PEI. No supports anywhere.

| Part | Orientation | Notes | Slicer estimate* |
| --- | --- | --- | --- |
| fit_coupon | as exported | 4 islands, pogo wall stands up like in the shell | 32 min, 5 g |
| handheld_front | front face down | window chamfer and LDR hole on the bed, bosses up | 1 h 42, 17 g |
| handheld_back | back face down | port and pocket holes are teardrops or short flat bridges, counterbores open on the bed | 4 h 57, 50 g |
| handheld_shelf | flat, standoffs up | | 1 h 37, 13 g |
| dock | base down | inclined faces stay within 25 deg of vertical or face up, bay roof is 45 deg | 6 h 07, 85 g |
| dock_cover | flat | | 19 min, 3 g |

*PrusaSlicer 2.x with its default speeds and no printer profile, 3 perimeters, 15 % gyroid. A tuned modern printer will be faster. Treat these as relative sizes.

Heat-set inserts in PETG: iron at about **240 to 250 C** (start at 240), straight down with an insert tip, stop flush, hold flat for a few seconds, let it cool before loading. Bezel inserts go into the boss tops on the seam face.

## Fit coupon checks

1. Insert boss: insert goes in straight at 240 to 250 C, no bulging, an M2 x 8 pulls tight. Pin stub: does the 2.0 mm pin fit the board hole (`stand_pin_d`)?
2. Cell corner: put the pouch corner in, drop the shelf tab on top. It must not touch the pouch, and there should be about 1.6 mm above it.
3. Pogo wall: the female socket drops into the recess with its face about 0.3 mm below the wall face (`pogo_f_recess`). The magnet pushes in and sits flush. Mark the pole.

## MEASURE list (every guessed parameter)

| Parameter (params.scad) | Guess | Measure this |
| --- | --- | --- |
| `brd_hole_d` | 3.0 | board mounting hole diameter (sets `stand_pin_d`) |
| `pcb_t` | 1.6 | PCB thickness |
| `lcd_h` | 3.6 | PCB front face to touch glass top |
| `lcd_act_off` | [2.5, 0] | active area centre vs board centre, front view (from a product photo) |
| `hdr_f_h`, `pico_spacer` | 8.5, 2.5 | female header height; male header plastic under the Pico |
| `back_env` | 15.0 | PCB back to the tallest point of the Pico side (Pico USB top), with the Pico fitted |
| `usb_brd_x`, `usb_brd_z` | 66.55, -1.5 | board micro USB centre from the left edge (front view) and its height |
| `usb_pico_x` | 67.2 | Pico micro USB centre (front view); also how far it sticks out past the board edge (2.4 assumed) |
| `sd_z`, `sd_w`, `sd_h` | -1.2, 14, 3.4 | microSD slot height and opening |
| `jack_z`, `jack_d` | -2.6, 6.5 | jack centre height and the diameter of your plug body; also how far the jack sticks out past the board edge (must be under `gap_top` = 1.2) |
| `btn_z` | -1.8 | KEY1 and RESET actuator height |
| `ldr_y`, `ldr_z` | 12.95, 0.5 | LDR position on the right edge and which way it faces (front window vs side slot) |
| `bootsel_x`, `bootsel_y` | 70.6, 45.5 | Pico BOOTSEL centre in front-view board coords (from the Pico datasheet drawing + header position). The pinhole must hit it |
| `bat_hdr` | [30, 5.5] | JST PH header position and which way its opening faces (affects lead routing only) |
| `stand_d` | 6.0 | clearance from the bottom-left hole (front view) to the charger inductor; drop to 5.0 if it touches |
| `pogo_len` | 20 | NDE3D body length including the mount ears |
| `pogo_hole_dx` | 16 | mount hole spacing |
| `pogo_f_depth`, `pogo_m_depth` | 5, 6 | body depth of each half (face to back) |
| `pogo_stroke`, `pogo_m_face` | 1.0, 0 | pin travel; set `pogo_m_face` so the pins compress about half the stroke when seated |
| `pogo_body_w` | 4.0 | confirm 4 mm on both halves |
| `mag_d`, `mag_t` | 6, 3 | real magnet size |
| `max_brd` | 25.4 x 17.8 x 6 | MAX17048 board height with both JST PH plugs fitted |
| `usbin_brd` | 16 x 14 | the micro USB breakout you use |
| `diode`, `aux_bay` | 9.5 x 5.3, 20 x 12 | your 1N5822 body and bent-lead length, and the divider layout, fit the chin bay |
| cell leads | n/a | which edge of the pouch the leads leave from, and lead length (lead slot is at the gauge) |
| display holes | n/a | confirm the LCD module really covers the 4 board holes (if not, `board_fix="insert"`) |

## Unverified and known risks

- Nothing has been printed or offered up to a real board. Port positions come from the Waveshare drawing (dimensioned values) and from photo scaling (MEASURE values, +/- 1 mm).
- **Wi-Fi:** the pouch's aluminium laminate sits about 5 mm behind the Pico, including its antenna end. Expect some detuning. Compare RSSI with the cell fitted and with it out before committing.
- The charger inductor sits over the cell area (the board layout forces it). The vents are on the far band. Watch the cell temperature while it charges in the dock.
- **Charge path drop (one diode only):** the only reverse-block part in the path is the one in the handheld bay. With the phase 0 1N5822 it drops about 0.4 to 0.5 V at 1 A. Add pogo and cable losses and a 5.1 V dock supply can land under the charger's 4.53 V DPM, and the charge current folds back. Measure the voltage at USB_5V under charge. A 5.25 V supply fixes it for phase 0. The v1 LM66100 replaces the 1N5822 in the same bay and drops under 0.1 V. The 1N5822 also dissipates about 0.45 W in the chin while charging, so check it isn't warming the cell through the shelf.
- The paperclip holes for KEY1 and RESET have 6 mm guides and about 12 mm of free reach. Aim at the actuators is unverified.
- The pogo mount holes go through the body, so screw heads would sit on the mating face. Epoxy is the default and the pilots are optional.
- This v0 matches the current brief: M2 inserts, 79 x 57 x 4.9 pouch, 5-way pogo, 65 deg dock, handheld about 33 mm deep pending stack-up review.
- There's no inline battery switch in the model. HW notes recommend one; it would need a slot in the chin.

## Re-render

`./render.sh` (needs `openscad`; on a headless box also `xvfb-run`).
