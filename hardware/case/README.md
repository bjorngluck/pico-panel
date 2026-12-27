# Pico Panel case v0 (handheld + desk dock)

Status: **OpenSCAD v0 source in repo.** Early bench fit prints through 2026-10-29 informed the changelog in this file. Treat dimensions marked MEASURE as provisional until you verify on your printer and parts. Every file compiles in OpenSCAD 2021.01 with no warnings. Print `fit_coupon` first, then measure the real parts and update `params.scad`.

## Files

| File | What it is |
| --- | --- |
| `params.scad` | Every dimension, in one place. Tags: [WIKI] from the Waveshare drawing, [DS] from a datasheet, MEASURE for guesses |
| `lib.scad` | Shared modules (outline, teardrop holes, port cuts) |
| `handheld_front.scad` | Front bezel: display window with lip, 4 seam bosses with M2 inserts, LDR window |
| `handheld_back.scad` | `part="back"`: back shell with the cell pocket, the chin (glued pogo window and wire tunnel, no screws), ports, vents with vent windows in the cell divider, BOOTSEL pinhole. `part="shelf"`: the 1.2 mm cell shelf with the 4 board standoffs |
| `dock.scad` | `part="dock"`: desk cradle. `part="cover"`: electronics bay cover. `part="preview"`: dock with the handheld envelope |
| `fit_coupon.scad` | Fit test coupon |
| `shelf_closeup.scad` | Preview only: round 3 close ups of the gauge bay and the chin perfboard pocket |
| `assembly.scad` | Preview only: whole stack with dummy board, LCD, Pico, cell and gauge, optional section cut |
| `render.sh` | Re-renders every STL and PNG |
| `stl/` | `handheld_front.stl`, `handheld_back.stl`, `handheld_shelf.stl`, `handheld_buttons.stl`, `dock.stl`, `dock_cover.stl`, `fit_coupon.stl` (all in print orientation) |
| `buttons_closeup.scad` | Preview only: push button cross sections and the bottom edge from outside (2026-10-26) |
| `check_insertion.scad` | Preview only (2026-10-29): sweeps the shelf (dropped along -Z) and a plunger (pushed in along -Y) through the back shell. Both must render empty. `render.sh` runs it |
| `check_bosses.py` | 2026-10-29: slices the back and front STLs and fails if a seam boss ring is thinner than 0.8 mm, split from its wall, or any region starts in mid air. `render.sh` runs it (needs trimesh, shapely, rtree) |
| `section_pngs.py` | 2026-10-29: draws `png/fit2_pogo_section.png` and `png/fit2_boss_section.png` from the exported STLs (needs trimesh, shapely, matplotlib). `render.sh` runs it last |
| `png/` | One preview per STL, plus `assembly_section.png` and `dock_with_handheld.png` |

## Overall size (from the STLs)

- Handheld, assembled: **103.8 x 81.2 x 35.2 mm** (W x H x D). Was 98.8 x 80.4 x 32.9 before the 2026-10-24 caliper pass (glass 5.5 not 3.6, Pico zone 15.4 not 15.0, top gap 2.0 not 1.2).
- Dock: **110.8 x 72.0 x 51.1 mm** (W x D x H), handheld at 65 deg from horizontal.
- The cell costs **7.7 mm of depth** (6.5 mm pocket + 1.2 mm shelf). Without a cell the same stack is about 25.2 mm deep. That's arithmetic, not a modelled no-cell variant.
- The cell also costs height. The pouch (57 mm) is nearly as tall as the board (57.2 mm), and it would cover the Pico BOOTSEL button, so the pocket is shifted about 15 mm toward the dock edge. That's what sets the 18 mm chin under the board. The chin also holds the pogo and the reverse-block bay, so a no-cell build would still need about 11 mm of it, roughly 7 mm shorter overall.

## How it goes together

Stack from the front: bezel plate (2.0) / 0.5 mm foam on the LCD frame / LCD 3.6 / PCB 1.6 / Pico zone 15.0 + 0.5 air / shelf 1.2 / cell pocket 6.5 (pouch 4.9, so 1.6 mm air above it) / back wall 2.0.

- **The board is clamped, not screwed.** The Waveshare product photo shows the display module covering all 4 board holes from the front, so there's no way to drive a screw. The 4 shelf standoffs have 2 mm locating pins that go into the board holes from behind. The bezel presses the LCD frame through 0.5 mm foam tape. Load path: bezel, LCD, PCB, standoffs, shelf, then the solid end strips and rails of the back shell. `board_fix="insert"` puts M2 insert holes in the standoffs instead, if the holes turn out to be reachable.
- **The pouch carries no load.** It sits in its own 80 x 58 x 6.5 pocket with 0.5 mm per side and 1.6 mm above it. Nothing touches it from above except the shelf. The two bottom standoffs stand on the shelf just inside the pocket edge, about 1 to 4 mm in. Three 1.5 mm ribs on the shelf stiffen the span. The top two standoffs sit outside the pocket on pillars that go down to the back wall.
- The shelf is a separate plate because a 1.2 mm shelf spanning 80 x 58 can't be printed in one piece without supports. It drops in on the end strips, rails and pillars.
- **Seam:** 4 x M2 x 8 screws go in from the back through counterbores (about 20 mm deep, so use a long driver) into heat-set inserts in the bezel bosses. A 1.5 mm tongue on the back shell locates the bezel. The seam is at Z = -1.0, just behind the PCB.
- **Void stickers:** 9 mm round recess over the bottom-left seam screw. 9 mm round recess over the BOOTSEL pinhole on the back (2026-10-29: was 14 x 10). 15 x 8 mm recess on the top face over the Pico USB opening.
- **Ports:** board micro USB and Pico micro USB share one opening in the top edge. It's open down from the seam so the Pico USB, which sticks out about 2.4 mm, can drop in. Also on the top edge: microSD slot with a finger scoop. The audio jack hole is closed (`audio_jack = false`, audio dropped in v1). Light sensor: a light channel through the right end wall. KEY1 and RESET: printed push buttons in the bottom edge, about flush, with relief pockets in the dock floor so docking never presses them (see Changed 2026-10-26). BOOTSEL: 2.4 mm pinhole through the back wall and the shelf, with a plain tube on the divider that bypasses the cell pocket.
- **`bench_build` (params.scad, default true):** the BOOTSEL pinhole, its sticker and the open Pico USB notch exist only in the bench build. Production shell (`bench_build=false`): no external BOOTSEL or USB access. Recovery means opening the 4 seam screws. The Pico USB notch becomes a blind pocket with a 0.8 mm outer skin (`prod_usb_skin`, check against the measured receptacle overhang). The board micro USB stays open in both builds because it is the charging input.
- **Vents:** 13 slots in the back wall and the shelf, in the band above the Pico. That's outside the cell pocket.
- **Chin, left to right (front view):** pogo socket (magnets are built into the pogo halves), then the reverse-block bay (20 x 12 mm). The RESET plunger passes over it: parts up to 7 mm, except within 3.5 mm of the perfboard's lower edge under RESET, where they must stay under 3.5 mm (the guide boss is above them). It sits on the shelf, so the shelf separates it from the pouch. Phase 0 it takes the 1N5822 (DO-201AD, 5.3 x 9.5 mm, lying flat with bent leads) plus the 5.1k/6.8k divider. In v1 the LM66100 board goes into the same bay. The diode sits between the pogo 5V rail and the board USB_5V, with the divider on the pogo side, so a USB cable in the board can't make the exposed pogo pads live. The MAX17048 bay is on the shelf under the board's low-part zone (see Changed 2026-10-24 round 3). A 6 x 14 mm lead slot in the shelf, over the lead end of the cell pocket, brings the cell lead up.
- **Dock:** solid hull cradle with a 0.5 mm per side socket. A 45 deg key fills the back-bottom corner and matches a 4 mm chamfer on the handheld, so the handheld only seats screen-forward. The male pogo sits in the socket floor and uses the same glued mount as the handheld: it goes in from below through a straight stadium tunnel that runs along the pogo axis out of the dock bottom, so the half goes in with its wires already soldered and the tunnel is the wire exit. It is glued, no screws or nuts. A vertical wire hole and a groove lead to a bottom-open bay (24 x 15 mm, 45 deg gable roof) for the micro USB breakout and wiring only (no diode in the dock). Micro USB input is on the rear face. A cover plate is held by 2 M2 screws into inserts, plus 4 recesses for 10 mm rubber feet.

## Parts list (per handheld + dock)

Printed: handheld_front, handheld_back, handheld_shelf, handheld_buttons (2 plungers), dock, dock_cover (fit_coupon first).

| Qty | Part |
| --- | --- |
| 6 | M2 heat-set insert, 3.5 mm OD, about 4 mm long (4 bezel, 2 dock cover) |
| 4 | M2 x 8 socket or pan head (seam) |
| 2 | M2 x 5 or 6 countersunk or pan head (dock cover) |
| 1 pair | NDE3D 5-way magnetic pogo, 2.8 mm pitch (female in the handheld, male in the dock), magnets built in |
| 1 | Glue for the 2 pogo halves: cyanoacrylate gel or 2-part epoxy (not a solvent type, it attacks the plastic body of the pogo). Epoxy fills the 0.5 to 0.7 mm gap better, CA gel is quicker |
| 1 | Adafruit MAX17048 #5580 + 2 short JST PH 2.0 leads |
| 1 | Reverse-block part in the handheld chin bay: 1N5822 for phase 0, LM66100 board for v1 (never both), plus the 5.1k/6.8k divider on the pogo side. Bay max 20 x 12 x 7 mm |
| 1 | micro USB breakout for the dock (max 16 x 14 mm) |
| - | 0.5 mm foam tape (LCD frame), 4 rubber feet 10 mm, void stickers |

## Print settings (PETG, 0.4 nozzle)

Typical values, so tune them to your printer and filament: nozzle 235 to 245 C, bed 75 to 85 C, 0.2 mm layers, 3 perimeters (4 helps the insert bosses), 4 top and 4 bottom layers, 15 to 20 % gyroid, fan 30 to 50 %. Use a textured PEI or glue stick so PETG doesn't fuse to smooth PEI. No supports anywhere.

| Part | Orientation | Notes | Slicer estimate* |
| --- | --- | --- | --- |
| fit_coupon | as exported | 4 islands, pogo wall stands up like in the shell (2026-10-29: glued pogo window, no nut pad) | 32 min, 5 g |
| handheld_front | front face down | window chamfer and LDR hole on the bed, bosses up | 1 h 42, 17 g |
| handheld_back | back face down | port and pocket holes are teardrops or short flat bridges, counterbores open on the bed | 4 h 57, 50 g |
| handheld_shelf | flat, standoffs up | | 1 h 37, 13 g |
| handheld_buttons | flat, as exported | 2 plungers, 2.2 mm tall, no supports. Use a brim or slow first layer, they are small | not sliced |
| dock | base down | inclined faces stay within 25 deg of vertical or face up, bay roof is 45 deg | 6 h 07, 85 g |
| dock_cover | flat | | 19 min, 3 g |

*PrusaSlicer 2.x with its default speeds and no printer profile, 3 perimeters, 15 % gyroid. A tuned modern printer will be faster. Treat these as relative sizes.

Heat-set inserts in PETG: iron at about **240 to 250 C** (start at 240), straight down with an insert tip, stop flush, hold flat for a few seconds, let it cool before loading. Bezel inserts go into the boss tops on the seam face.

## Fit coupon checks

1. Insert boss: insert goes in straight at 240 to 250 C, no bulging, an M2 x 8 pulls tight. Pin stub: does the 2.0 mm pin fit the board hole (`stand_pin_d`)?
2. Cell corner: put the pouch corner in, drop the shelf tab on top. It must not touch the pouch, and there should be about 1.6 mm above it.
3. Pogo mount (2026-10-29, glued): solder 4 wires to a female pogo first, push it face first into the window from the inside. It should go in with finger pressure and no wobble (0.15 mm per side). Put the coupon outer face down on a flat table, push the pogo face flat onto the table, then glue it (see Changed 2026-10-29). Check: the face is flush with the outer face, the wires leave straight through the tunnel, and the pogo does not move when you push on the pins.

## Measured 2026-10-24

Board, screen, cell and pogo were measured with calipers on 2026-10-24 (local measurements only; not committed). Every changed line in `params.scad` is tagged `measured 2026-10-24`. Magnets are built into the pogo halves, so the separate disc magnets and their pockets are gone. The shelf standoffs now stop on the board's own 4.2 mm M2.5 standoffs. The bezel has a glass locating rim with a flex tab relief, and the front LDR window is gone (the LDR faces out the side slot). Still open: gauge board with plugs, diode and leads, pogo ear width, board standoff outer size, SD opening height, plug diameter for the jack.

## MEASURE list (original guesses, see above for what is now measured)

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
| `btn_tip_out` | 0.0 | KEY1 and RESET actuator tip past the board bottom edge (2026-10-26, plunger length depends on it) |
| `ldr_y`, `ldr_z` | 12.95, 0.5 | LDR position on the right edge and which way it faces (front window vs side slot) |
| `bootsel_x`, `bootsel_y` | 70.6, 45.5 | Pico BOOTSEL centre in front-view board coords (from the Pico datasheet drawing + header position). The pinhole must hit it |
| `bat_hdr` | [30, 5.5] | JST PH header position and which way its opening faces (affects lead routing only) |
| `stand_d` | 6.0 | clearance from the bottom-left hole (front view) to the charger inductor; drop to 5.0 if it touches |
| `pogo_len` | 20 | NDE3D body length including the mount ears |
| `pogo_hole_dx` | 16 | mount hole spacing |
| `pogo_f_depth`, `pogo_m_depth` | 5, 6 | body depth of each half (face to back) |
| `pogo_stroke`, `pogo_m_face` | 1.0, 0 | pin travel; set `pogo_m_face` so the pins compress about half the stroke when seated |
| `pogo_body_w` | 4.0 | confirm 4 mm on both halves |
| `mag_d`, `mag_t` | 6, 3 | unused since the magnets are built into the pogo halves |
| `max_brd` | 25.4 x 17.8 x 6 | MAX17048 board height with both JST PH plugs fitted |
| `usbin_brd` | 16 x 14 | the micro USB breakout you use |
| `diode`, `aux_bay` | 9.5 x 5.3, 20 x 12 | your 1N5822 body and bent-lead length, and the divider layout, fit the chin bay |
| cell leads | n/a | which edge of the pouch the leads leave from, and lead length (lead slot is at the gauge) |
| display holes | n/a | confirm the LCD module really covers the 4 board holes (if not, `board_fix="insert"`) |

## Unverified and known risks

- Bench fit prints through 2026-10-29 are recorded below. Your printer and parts may still differ. Port positions come from the Waveshare drawing (dimensioned values) and from photo scaling (MEASURE values, +/- 1 mm).
- **Wi-Fi:** the pouch's aluminium laminate sits about 5 mm behind the Pico, including its antenna end. Expect some detuning. Compare RSSI with the cell fitted and with it out before committing.
- The charger inductor sits over the cell area (the board layout forces it). The vents are on the far band. Watch the cell temperature while it charges in the dock.
- **Charge path drop (one diode only):** the only reverse-block part in the path is the one in the handheld bay. With the phase 0 1N5822 it drops about 0.4 to 0.5 V at 1 A. Add pogo and cable losses and a 5.1 V dock supply can land under the charger's 4.53 V DPM, and the charge current folds back. Measure the voltage at USB_5V under charge. A 5.25 V supply fixes it for phase 0. The v1 LM66100 replaces the 1N5822 in the same bay and drops under 0.1 V. The 1N5822 also dissipates about 0.45 W in the chin while charging, so check it isn't warming the cell through the shelf.
- Push buttons: the actuator tip position along the board edge (`btn_tip_out`) is assumed flush with the board edge from the photo. If it sticks out, the plungers are pre-pressed (RESET held = board dead). Measure it before printing the back. Plungers rattle about 0.2 mm along their axis when the handheld is off the dock.
- Pogo mount (both halves, 2026-10-29): glued only. The real thickness of the face block, plate and ears is still not measured to better than about 0.2 mm, so the glue gap in front of the ears (0.7 handheld, 0.5 dock) is a margin, not a measured value. The face height is set by the jig (face pressed on a flat table), not by a printed stop. The handheld tunnel roof bridges about 26 mm in X; print the coupon first. The tunnel opening in the dock bottom is only partly under the cover plate.
- Gauge hooks: the lip is only 0.2 mm over the PCB (a longer lip would break in PETG), so the hooks plus the 2 corner fences are the hold-down. Add a strip of tape if the board lifts. The edge where the 4 wires leave the board is not measured.
- Shelf slots: the shelf now has a 7.4 mm wide notch at each of the 2 button bosses and a corner notch at the LDR channel. Nothing may sit in those 3 places on the shelf.
- Docs mismatch: REQUIREMENTS_v1 still says M2.5 inserts, a 103450 cell beside the Pico, 3 pogo contacts and a 20 deg dock. This v0 follows the current brief: M2 inserts, 79 x 57 x 4.9 pouch, 5-way pogo, 65 deg.
- There's no inline battery switch in the model. HW notes recommend one; it would need a slot in the chin.

## Re-render

`./render.sh` (needs `openscad`; on a headless box also `xvfb-run`).

## Changed 2026-10-24
- Screen window centred left to right in the shell: board 3.0 from the left inner wall, 8.0 from the right (end_gap_r), outer width 98.8 to 103.8. Assert in params.scad checks the centring.
- Pogo ears are the full 4.0 body width (measured): outline is one 25.9 x 4.0 stadium. Body length 20.2 is still an estimate.

## Changed 2026-10-24 (round 3 measurements)
- Pogo body length measured 20.1, model keeps 20.2.
- Board standoffs measured 5.5 OD with a female back end. The shelf standoffs are 5.5 to match. The locating pin is now a straight 1.9 mm pin with a 0.3 mm tip chamfer (it used to taper over the whole column and was only about 1.36 mm at the standoff face).
- Pico header top end is flush with the PCB top edge, so the Pico top edge sits 0.1 past the board edge (was 0.5). BOOTSEL pinhole and the cell pocket moved 0.4 toward the dock edge. The Pico USB tip stays at the measured 1.8.
- microSD opening 3.5 tall, centred on the measured 2.5 slot.
- Audio jack hole 7.5 round with a 0.8 x 45 deg chamfer on the outside.
- MAX17048 gauge bay, measured 22.19 x 25.53 x 7.18 with both plugs: 0.5 clearance per side, 6 mm cable bend room past each plug end, two 1.2 mm rails under the PCB so the 4 wire joints clear the shelf, and corner fences. It sits on the shelf under the board, between the cell PCM end and the Pico. Top of the gauge is 3.3 mm under the lowest board parts. Hold it with foam tape on the rails.
- Reverse-block perfboard (15 x 25 x 1.6, 1N5822 5.0 x 8.88 plus the divider) gets a pocket in the chin, right of the pogo block: a slot wall at the left end, a ledge plus a snap clip at the right end, side tabs. Board sits 3.0 above the shelf. Tilt the left end into the slot, press the right end past the clip. Keep the outer hole column at each short end free of solder, and keep the tall parts above the first hole row near the RESET sleeve (now the RESET guide boss, see Changed 2026-10-26).
- Cell lead slot moved to the lead end of the pocket with a relief in the end strip, so the leads bend straight up. Default lead end is LEFT (front view), set by `cell_lead_end`.
- Case size unchanged.

## Changed 2026-10-24 (round 4: pogo fitting order)
- The handheld pogo now goes in from the inside with its 4 wires already soldered. The outer wall keeps a window the size of the pogo body, and the ears seat on a 1.7 mm shoulder behind it, so the magnet pull goes into the wall. The pogo drops into a slot open at the top of the chin block, slides out into the window, and a printed clamp (`part="clamp"`, `stl/pogo_clamp.stl`) goes over it with 2 M1.4 x 6 self tappers into the block cheeks. The clamp legs press on the ears, and the gap between them is the wire channel, so the wires leave toward the perfboard without being pinched.
- The old outside pocket, its M1.2 pilots and the 2.5 mm wire slot are gone from the handheld.
- Dock: the male half stays top fitted, but the pocket now has a tail relief (15.2 x 4.3 x 3) and the wire hole is 6 mm (was 5). Pre-soldered tails used to hit the pocket floor. Thread the free wire ends down the hole into the bay, seat the pogo, screw it, then solder the other ends at the micro USB breakout in the bay. No soldering happens at the pogo inside the dock.
- Fit coupon pogo test is now the inside slot plus a real clamp.
- New `pogo_closeup.scad` and `png/r4_*.png` close ups. Outer case size unchanged.

## Changed 2026-10-24 (round 5: simple 2 screw pogo mount)
- Same mount in the handheld and the dock: a plain stadium window with the face 0.2 proud, a 1.7 shoulder for the ears, and a straight stadium tunnel behind it that the pogo goes in through, wires already soldered. The tunnel is also the wire exit.
- Fixing: 2 M2 x 6 countersunk screws, heads flush on the outside, into M2 hex nuts in traps on the inside. Countersink 4.0 at 90 deg over a 2.4 clearance hole, head about 0.1 under the surface. Hex trap 4.2 across flats (4.0 + 0.2), 1.8 deep (1.6 + 0.2), corner along the print Z so it needs no support.
- The screws do not go through the ears. The ear holes are 23.42 apart, so each centre is only 1.61 from the body end: an M2 head or nut (3.8 to 4.0) would hit the body by about 0.4 mm, and a 2.1 mm hole leaves about 0.2 mm at the ear tip. The screws sit 14.1 from the pogo centre instead, just past each ear tip, and each nut overlaps its ear tip by about 0.85 mm and clamps it against the shoulder. No drilling.
- Removed: the printed clamp (`part="clamp"`, `stl/pogo_clamp.stl`), the top-open slot, the M1.4 and M1.2 screws, the dock tail relief and the separate 6 mm dock wire hole (the dock tunnel replaces both: it is the pogo outline plus clearance, so the soldered wires follow the body straight out). The dock pogo is now fitted from below.
- Walls: countersink to window 1.85, countersink to nut trap 1.9, trap to pad top 2.58, pad side 1.3, nut to pogo body back 1.9. No clash with the perfboard, the gauge or the cell (checked with CGAL intersections).
- Fit coupon pogo test is the same window, tunnel, countersinks and nut traps. New close ups: `png/r5_pogo_outside.png`, `png/r5_pogo_inside.png`. Outer case size unchanged.

## Changed 2026-10-26 (push buttons for KEY1 and RESET)
- The paperclip holes and the 6 mm guide sleeves are gone. KEY1 (GP2) and RESET (RUN) now each get a printed plunger (`handheld_buttons.stl`, 2 identical parts, `part="buttons"` in `handheld_back.scad`).
- Plunger: 4.0 x 2.2 mm stem, 19.3 mm long, with a 6.0 x 1.0 mm flange 7.5 mm from the outer face. The stem slides in a 4.4 x 2.6 mm channel (0.2 mm per side) through the bottom wall and a 6 mm guide boss on its inner face, so it is guided for 7.5 mm. Boss walls 1.2 mm, flat top (4.4 mm bridge), 45 deg underside, prints back face down with no supports.
- At rest the flange sits on the boss, the outer face is 0.5 mm inside the bottom face and the tip is 0.2 mm short of the switch. Press the face flush: 0.2 mm free, then 0.3 mm into the switch.
- Fitting: drop each plunger into the open back shell outer end first and slide it out through its channel, flange inside. Pull both out to the flange before the board goes in, so the board can't land on a tip.
- The channel crosses the seam by 0.5 mm, so the bezel bottom wall has a small notch over each button.
- Dock: a 1.0 mm deep relief pocket in the socket floor under each button (stem plus 1.0 mm each side), so docking never presses them.
- Clearances: KEY guide wall is 1.27 mm above the right pogo nut trap. The nut traps now run on past the KEY boss, so the nuts still drop in straight. RESET stem 1.4 mm over the perfboard 7 mm parts envelope. Under the RESET boss, the first 3.5 mm of the perfboard takes parts up to 3.5 mm tall, which is fine for the divider resistors. Asserts in `params.scad` and `dock.scad` check all of this.
- Measure first: `btn_tip_out`, the actuator tip relative to the board edge (assumed flush).
- New close ups: `png/btn_section_key1.png`, `png/btn_section_reset.png`, `png/btn_bottom_edge.png`, `png/btn_dock_relief.png`.
- Top edge text fixed: the audio jack hole is closed (`audio_jack = false`).
- Outer case size unchanged.

## Changed 2026-10-29 (fit test round 2)
Bench printed `handheld_back` and fit tested it. Changes, with the STL that needs reprinting.
- **Gauge pocket** (`handheld_back`, `handheld_shelf`): measured board 25.5 x 20.26. The pocket is now 25.93 x 20.66 (0.2 per side, `max_clr`). Two snap hooks hold the PCB edges, one on each long edge, diagonal, each beside a plug: a 0.8 thick arm outside the edge with a 0.2 lip 0.1 over the PCB and a 45 deg lead-in. Press the board straight down between them. The 4 wires and the 2 JST sockets keep their room (the plugs overhang the pocket ends, nothing is in their way). Strain on the arm is asserted below 0.04. `png/fit2_gauge_clips.png`, `png/fit2_gauge_hook_section.png`. 2026-10-29 round 2b: the left hook fouled the battery plug, so it moved onto the edge facing the vents, from just past the left corner fence to about 2.3 short of the middle (4.0 wide, kept left of the STEMMA socket). The right hook is unchanged. `png/fit2b_gauge_clips.png`.
- **Shelf insertion** (`handheld_back`, `handheld_shelf`): the shelf drops in along -Z, and the KEY1 and RESET guide bosses (and the LDR channel tube on the right) stood in its path. The shelf now has a 7.4 x 6.3 slot around each guide boss, open to the bottom edge, and a corner notch around the LDR tube. `check_insertion.scad` sweeps the whole shelf footprint down and a plunger in from the inside: both come out empty. The old files fail that check. Order: shelf, then plungers (outer end first, from the inside), then the board. Cell pocket unchanged. `png/fit2_shelf_slots.png`.
- **Pogo is glued now** (`handheld_back`, `dock`, `fit_coupon`): the 2 M2 countersunk holes, the nut traps, the pad, the shoulder and all their params are gone. Each mount is a snug window (body plus 0.15 per side) 1.2 deep, then the straight stadium tunnel for the ears and wires. The handheld face is flush with the outer face (`pogo_f_recess` = 0), the dock face stays 0.2 proud (`pogo_m_face`). There is a 0.7 (handheld) or 0.5 (dock) glue gap in front of the ears. The 1.2 mm of window wall is the glue land. `png/fit2_pogo_section.png` (handheld above, dock below), `png/fit2_pogo_outside.png`, `png/fit2_pogo_inside.png`.
  - Gluing: solder the wires first. Handheld: lay the back shell outer bottom face down on a flat, clean table, push the pogo face first into the window from the inside until the face touches the table, put a small drop of glue on the body sides where they meet the window wall (not on the pins), hold until set. Dock: dock upside down, put 2 strips of 0.2 mm shim (paper) on the socket floor beside the window, lay a flat steel rule on them, push the pogo up from the tunnel until its face touches the rule, glue. Keep glue off the pin tips and the spring parts, and clean any squeeze out before it sets.
- **Vents in the cell divider** (`handheld_back`): 13 closed windows through the divider wall between the cell pocket and the slotted vent section, same X pitch as the back face slots. Rib 2.7, sill 1.2, lintel 1.2, window height 4.1 (bridge 1.8, no supports). The divider stays a full wall between the windows, so the cell is still located. `png/fit2_divider_vents.png`.
- **BOOTSEL pinhole** (`handheld_back`, `handheld_shelf`; the production shell has no external BOOTSEL hole): hole is 2.4 (was 1.4, it closed up) in the back shell and the shelf. Vertical, so no teardrop is needed. The tube is a plain ring (hole + 2 x 1.2) fused to the divider and standing 0.5 inside the back wall. The sticker recess is a 9 mm round recess like the screw one (was a 14 x 10 box that printed as a separate blob). `png/fit2_bootsel.png`, `png/fit2_bootsel_back_face.png`.
- **Seam bosses and joins** (`handheld_back`, `handheld_front`): bosses, the LDR tube and gusset, the tongue, the rim and the guide bosses now run at least 0.5 mm into their walls (they used to touch with 0.01). Each seam boss has a flared foot that widens the join from about 0.9 mm to the full foot, because the thin crescent beside the counterbore (about 0.9 mm, 19 mm tall) was the weak spot. `check_bosses.py` fails if a boss ring is under 0.8 mm or any region starts in mid air. It could not reproduce the loose boss on the old STL, so the foot is a precaution, not a proven fix. `png/fit2_boss_section.png`, `png/fit2_boss_feet.png`.
- Fit coupon: pogo test is the glued window and tunnel. Removed: `png/r5_pogo_*.png`.
- Assembly order: seam bosses and shelf in the back shell, plungers, gauge and perfboard on the shelf, wires to the pogo, then board and bezel.
- Print notes: reprint `handheld_back` (and `handheld_back_production`), `handheld_shelf`, `dock`, `fit_coupon`. `handheld_front` changes only in the join overlaps and boss feet. The plungers and `dock_cover` are unchanged.

- **2026-10-29 round 2b, bed face** (`handheld_back`, `handheld_back_production`): the 0.3 mm void sticker recesses (BOOTSEL and the seam screw) were on the face that sits on the bed. Each became an unsupported ring that printed as a blob and closed the BOOTSEL hole. `sticker_depth = 0`: the bed face is flat, and stickers go on flat. The remaining overhangs are short bridges (the 1.8 divider windows and the pogo tunnel roof), so leave supports off.

## 2026-10-31 push button fit fix (buttons only, handheld_back and dock unchanged)
- Plunger outer face now flush with the bottom face (`btn_recess` 0.5 -> 0.0). The 1.0 deep dock floor pocket keeps the dock off it.
- Tip gap at rest `btn_gap` 0.2 -> 0.3. Plunger length 19.3 -> 19.7.
- Stem 4.0 x 2.2 -> 3.6 x 1.8 (`btn_clear` = 0.2 extra per side). Channel unchanged at 4.4 x 2.6, so clearance per side 0.2 -> 0.4.
- `btn_extra` adds spare length for a fit test: `handheld_buttons_plus0.6.stl`, `handheld_buttons_plus1.2.stl`.
- Print each plunger lying on its wide side, stem along the bed, no supports. The bed face is flat.
