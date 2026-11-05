// Pico Panel case v0: shared parameters. Units: mm, degrees.
// Frame used everywhere (the "cavity frame"), seen from the FRONT (screen side):
//   X to the right, Y up (Y = 0 is the inner face of the bottom wall, the dock
//   side), Z toward the viewer. Z = 0 is the BACK surface of the eval PCB.
//   Cavity spans X 0..cav_x, Y 0..cav_y.
// Board coordinates (front view) start at the board's bottom left corner.
// Back view (Waveshare drawing) to front view: x_front = brd_x - x_back,
// y_front = brd_y - y_from_top.
// Every value tagged MEASURE is a guess. Check it with calipers before the full print.

$fn = 40;
eps = 0.01;

// ---------------------------------------------------------------- board
brd_x = 86.00;           // [WIKI]
brd_y = 57.20;           // [WIKI]
brd_hole_edge = 4.10;    // [WIKI] hole centre from each edge
brd_hole_dx = 77.80;     // [WIKI]
brd_hole_dy = 49.00;     // [WIKI]
brd_hole_d = 3.0;        // MEASURE board mounting hole diameter
pcb_t = 1.6;             // measured 2026-10-24

// display module on the front of the PCB
lcd_h = 5.5;             // measured 2026-10-24: glass face down, table to PCB back 7.1 minus pcb_t
lcd_foam = 0.5;          // thin foam tape between glass frame and bezel
lcd_act = [73.2, 51.0];  // measured 2026-10-24: lit area, glass minus insets L6.3 R3.0 T1.8 B1.6 (was [WIKI] 73.44 x 48.96)
lcd_act_off = [2.5, -0.5];// measured 2026-10-24: lit area centre minus board centre, front view (lit x 8.9..82.1, y 2.5..53.5)
// touch glass, front view (measured 2026-10-24). Board to glass gaps were rough (L3 R1 T2 B1), scaled to fit
glass = [82.5, 54.4];
glass_off = [2.6, 0.9];  // glass lower left corner from board lower left (gaps L2.6 R0.9 T1.9 B0.9)
glass_clr = 0.3;         // locating rim clearance per side (left, right)
glass_clr_y = glass_clr + 0.4; // 2026-10-31: top and bottom get 0.4 more (0.7 per side)
glass_rim_t = 1.0; glass_rim_h = 1.5; // rim on the bezel plate inner face, hangs down around the glass edge
// display flex tab on the LEFT glass edge (front view): sticks out 1.7, spans 7.7..17 below the glass top. no bezel contact
flex_tab = [7.7, 17.0];  // from glass top edge
flex_relief = [11.0, 2.5, 0.8]; // old local pocket, replaced 2026-10-31 by flex_edge (cracked the glass at the ribbon)
flex_edge = [3.0, 4.5, 1.0, 2.0]; // 2026-10-31: full left edge relief. out past the glass edge, in over the glass (stops short of the window), plate pocket depth, past each glass end // length along the edge, depth out from the glass edge, plate pocket depth
win_margin = 0.6;        // window larger than the active area, each side
win_chamfer = 1.2;       // 45 deg chamfer on the window, front face

// stack below the PCB (Pico side)
hdr_f_h = 8.8;           // measured 2026-10-24 female header top above PCB back
pico_usb_h = 2.6;        // [DS] estimate, Pico micro USB height above the Pico PCB
pico_spacer = 15.4 - hdr_f_h - 1.0 - pico_usb_h; // derived 2026-10-24 from back_env, about 3.0 (was guess 2.5)
pico_t = 1.0;            // [DS] Pico 2 W PCB
back_env = 15.4;         // measured 2026-10-24 Pico USB top above PCB back
stand_gap = 0.5;         // air between that envelope and the shelf

// feature positions in board front-view coordinates [x, y] (y from board bottom)
// Pico position: left header (back view) outer side 9.14 from the LDR edge, so the near pin row is at 10.41;
// [DS] Pico pin rows are 1.61 in from its long edges -> Pico back-view x 8.8..29.8, centre 19.3 (matches the UART USB)
pico_c_back = 9.14 + 1.27 - 1.61 + 10.5;
// measured 2026-10-24 values below were taken in BACK view (x from the LDR edge), so x_front = brd_x - x_back
usb_brd_x  = brd_x - (15.45+23.15)/2;// measured 2026-10-24 board micro USB ("USB TO UART") centre, 66.7 (was 66.55)
usb_pico_x = brd_x - pico_c_back;    // Pico micro USB centre = Pico centre, 66.7 (was 67.2)
sd_x       = brd_x - (62.6+77.45)/2; // measured 2026-10-24 microSD opening centre, 15.97 (was [WIKI] 15.1)
jack_x     = brd_x - (49.36+54.20)/2;// measured 2026-10-24 audio jack centre, 34.22 (was [WIKI] 33.87)
key_x      = brd_x - (21.0+28.0)/2;  // measured 2026-10-24 KEY1 (user button, GP2), 61.5
rst_x      = brd_x - (9.2+16.2)/2;   // measured 2026-10-24 RESET (RUN), 73.3
ldr_y      = (9.4+14.52)/2;          // measured 2026-10-24 LDR centre from the bottom edge, 11.96 (was 12.95). right edge, front view, faces out sideways
// measured 2026-10-24 round 3: the female header's top end is flush with the PCB top edge. A 20 pin header ends 1.27
// past its first pin, and [DS] the Pico's first pin is 1.37 from its end, so the Pico top edge sits 0.1 past the board edge
pico_top_out = 1.37 - 1.27;          // 0.1 (was 0.5 from the USB overhang estimate). Pico USB tip stays at the measured 1.8
// [DS] Pico 2 W BOOTSEL centre: 7.0 from the Pico edge (pin 1 side, back view left), 12.0 below the Pico top edge
bootsel_x  = brd_x - (pico_c_back - 10.5 + 7.0); // 70.2 (was 70.6)
bootsel_y  = brd_y + pico_top_out - 12.0;        // 45.7 (was 45.5)
bat_hdr    = [brd_x - (52.35+59.8)/2, 1.55 + 3.0]; // measured 2026-10-24 x 29.9, near side 1.55 from bottom edge (body depth 6 assumed)
// battery JST is side entry: plug comes in along the PCB from +X (front view), keep x 33.7..43.7 clear for plug and lead bend
pico_x0    = brd_x - (pico_c_back + 10.5); // Pico outline, front view, 56.2..77.2
pico_x1    = brd_x - (pico_c_back - 10.5);

// feature heights (Z, PCB back = 0, negative toward the back)
usb_brd_z  = -2.1/2;                 // measured 2026-10-24 shell top 2.1 above PCB, sticks out about 1.0 past the top edge
pico_usb_z = -(hdr_f_h + pico_spacer + pico_t) - pico_usb_h/2; // receptacle centre, about -14.1
sd_slot_h = 2.5;                           // measured 2026-10-24 round 3: board surface to the top of the metal lip
sd_z = -sd_slot_h/2;  sd_w = 15.0;  sd_h = sd_slot_h + 1.0; // opening 3.5 tall centred on the slot, 14.85 wide measured (was 3.4 on a guessed centre)
jack_z = -3.31; jack_d = 7.5;              // measured 2026-10-24 hole centre 3.31 above PCB, body 6.6 x 14, top 4.93. round 3: 7.5 round hole fits most slim plugs (was 6.5)
audio_jack = false;                       // 2026-10-26: jack hole closed (audio dropped in v1, GP27 is dock sense)
jack_chamfer = 0.8;                        // round 3: 45 deg chamfer on the outer face of the jack hole
btn_z = -3.6/2;                            // measured 2026-10-24 actuator top 3.6 above PCB
ldr_z = -2.6/2;                            // measured 2026-10-24 bead top 2.6 above PCB, inside the board outline
// added 2026-10-24: LDR light channel through the right end wall (front view), replaces the plain side slot.
// A printed tube shields the 8 mm gap left by the screen centring; it takes an optional 5 mm clear acrylic rod.
ldr_bead_x = brd_x;          // bead face at the board right edge (inside the outline, no overhang, measured 2026-10-24)
ldr_ch_d = 5.2;              // bore, push fit for a 5 mm rod (printed holes shrink about 0.1)
ldr_ch_t = 1.2;              // tube wall
ldr_ch_gap = 0.5;            // tube end to the LDR bead
ldr_ch_seam_gap = 2.0;      // 2026-11-05: clearance between tunnel halves at the seam (was 0.1 on front only)
brd_stand_h = 4.2;                         // measured 2026-10-24 board's own M2.5 corner standoffs, length above PCB back
brd_stand_od = 5.5;                        // measured 2026-10-24 round 3: 5.5 wide, back end is a FEMALE thread (was 5.0 guess)

// ---------------------------------------------------------------- handheld shell
// bench_build = true: phase 0 bench shell, BOOTSEL pinhole and open Pico USB notch.
// false: production shell, no external BOOTSEL or Pico USB; recovery means opening the 4 seam screws.
bench_build = true;
prod_usb_skin = 0.8;     // production: outer skin left over the Pico USB blind pocket. MEASURE receptacle overhang first
wall = 2.0;              // side, top, bottom and back walls
wall_end = 3.4;          // left and right end walls (carry the seam bosses)
fit_clr = 0.2;           // general fit clearance (per side)
gap_top = 2.0;           // measured 2026-10-24: jack overhang 1.4, Pico USB 1.8, board USB about 1.0 (must all be less) (was 1.2)
end_gap = 3.0;           // board LEFT edge to inner end wall (front view); boss clearance sets this
// changed 2026-10-24: lit area sits 2.5 right of the board centre (measured), so the right gap grows by 2*2.5
// to put the screen window on the shell centreline. Outer width +5.0 (left side cannot shrink: seam bosses)
end_gap_r = end_gap + 2*lcd_act_off[0]; // 8.0, board RIGHT edge to inner end wall
chin = 18.0;             // inner bottom wall to board bottom edge (room for pogo, magnets, gauge)
case_r = 4.0;            // outline corner radius
front_chamfer = 0.8;

cav_x = brd_x + end_gap + end_gap_r; // changed 2026-10-24 (was brd_x + 2*end_gap)
cav_y = chin + brd_y + gap_top;
bx0 = end_gap;           // board origin in the cavity frame
by0 = chin;

// Z levels
z_pcb_back = 0;
z_pcb_front = pcb_t;
z_lcd_top = pcb_t + lcd_h;
z_plate_in = z_lcd_top + lcd_foam;
z_front = z_plate_in + wall;
shelf_t = 1.2;
z_shelf_top = -(back_env + stand_gap);
z_shelf_bot = z_shelf_top - shelf_t;

// cell
cell = [80.41, 56.23, 5.05];   // measured 2026-10-24 incl PCM and kapton
cell_pocket = [82, 58, 6.5];   // 0.8 mm per side on length, 1.45 mm above the pouch
z_pocket_floor = z_shelf_bot - cell_pocket[2];
z_back = z_pocket_floor - wall;

// seam between front bezel and back shell
z_seam = -1.0;
lip_h = 1.5;                   // tongue on the back shell, inner half of the wall
lip_w = wall/2;

// cell pocket position: kept clear of the BOOTSEL pinhole
bootsel_clear = 2.5;
pocket_x0 = (cav_x - cell_pocket[0])/2;
pocket_y1 = by0 + bootsel_y - bootsel_clear;
pocket_y0 = pocket_y1 - cell_pocket[1];
top_rail = 1.6;
assert(pocket_y0 >= 2.5, "chin too small: cell pocket would hit the bottom wall");

// inserts and screws (M2 heat-set, 3.5 mm OD)
insert_hole = 3.2;
insert_depth = 4.0;
insert_hole_depth = 6.5;   // 2026-10-31: was 4.5, deeper per fit test (4.1 of solid left under the front face)
boss_d = 6.0;
boss_off = 0.4;                // boss centre sits this far INTO the end wall
boss_y_in = 9.0;
boss_pos = [[-boss_off, boss_y_in], [-boss_off, cav_y - boss_y_in],
            [cav_x + boss_off, boss_y_in], [cav_x + boss_off, cav_y - boss_y_in]];
screw_clear = 2.4;
screw_head_d = 4.2;            // counterbore for M2 socket or pan head (3.8 mm)
// 2026-10-29: boss joins. The crescent left on the cavity side of the counterbore must print as 2 perimeters (check_bosses.py checks the STL)
assert((boss_d - screw_head_d)/2 >= 0.8, "seam boss ring thinner than 0.8 around the counterbore");
screw_len = 8;                 // M2 x 8
screw_grip = 4.0;              // back shell material under the head

// board standoffs on the shelf
stand_d = 5.5;                 // measured 2026-10-24: 2R2 inductor is 3.6 from the hole centre, 5.5 clears it by 0.85 (was 6.0). round 3: matches the 5.5 brass standoff face
stand_top = -brd_stand_h;      // measured 2026-10-24: shelf standoffs stop on the board's own 4.2 mm standoffs
stand_pin_d = 1.9;             // locating pin into the M2.5 female standoff bore (thread minor about 2.0), confirmed female round 3
stand_pin_h = 1.2;             // round 3: straight 1.9 pin with a 0.3 lead-in chamfer at the tip (was tapered over the whole column, so only 1.36 at the face)
stand_pin_tip = 0.3;
board_fix = "pin";             // "pin" (clamped by the bezel) or "insert"
// The display module covers the board mounting holes from the front (product photo),
// so the board cannot be screwed down from the front. Default is locating pins plus clamp.
brd_holes = [for (i = [0, 1], j = [0, 1])
    [bx0 + brd_hole_edge + i*brd_hole_dx, by0 + brd_hole_edge + j*brd_hole_dy]];

// shelf stiffening ribs (board side, low enough to clear the Pico)
rib_h = 1.5; rib_t = 1.2;
rib_y = [27, 40, 53];

// ---------------------------------------------------------------- pogo (magnets built in)
pogo_pitch = 2.8;
pogo_span = 4*pogo_pitch;      // 11.2, end pin to end pin
pogo_body_w = 4.0;             // measured 2026-10-24 block, plate and ear width
pogo_len = 25.9;               // measured 2026-10-24 overall incl. mount ears (was 20)
pogo_hole_d = 1.34;            // measured 2026-10-24 (was 1.5)
pogo_hole_dx = 23.42;          // measured 2026-10-24 mount hole centres (was 16). round 5: not used, the ears stay undrilled
// each half: plate 1.0 with ears, block 1.9 above it (mating face) and 1.1 below (back), tails 1.5 out the back
pogo_f_depth = 4.0;            // measured 2026-10-24 female half, face to back (was 5)
pogo_f_recess = 0.0;            // 2026-10-29: face flush with the bottom face (was -0.2 proud). Same as pogo_face_out
pogo_m_depth = 4.0;            // measured 2026-10-24 male half without the pins (was 6)
pogo_stroke = 1.2;             // measured 2026-10-24 pin tips 1.2 proud, push flush (was 1.0)
pogo_m_face = 0.2;             // male face 0.2 proud of the dock floor: faces meet, pins at full stroke by design (was 0)
pogo_clr = 0.15;
// measured 2026-10-24: both halves are rounded (stadium) shapes, magnets sit in the rounded body ends
pogo_face_h = 1.9;             // measured 2026-10-24 block height above the plate, mating face side
pogo_plate_t = 1.0;            // measured 2026-10-24 flange plate with the ears
pogo_body_len = 20.2;          // measured 2026-10-24 round 3: 20.1 by calipers, kept at 20.2 (0.1 extra room). raised body length, end radius = pogo_body_w/2
pogo_ear_r = pogo_body_w/2;    // measured 2026-10-24: ears are the full 4.0 body width, so the outline is one 4.0 x 25.9 stadium (was estimate 1.24)
pogo_plate_depth = pogo_face_h + pogo_plate_t; // 2.9, mating face to the back of the plate
pogo_x = bx0 + brd_x/2;        // changed 2026-10-24: stays under the board centre (was cav_x/2, same place before the window centring), keeps the chin layout
z_pogo = -8.0;
// measured 2026-10-24: magnets are built into both pogo halves, the separate 6 x 3 disc magnets are gone

// ---- 2026-10-29: glued pogo mount, same idea in the handheld and the dock (replaces the round 5 shoulder, 2 M2 screws and nut traps)
// The half goes in from the inside (handheld) or from below (dock) with its wires soldered, through a straight stadium tunnel,
// and is glued. A snug window (0.15 per side) takes the raised face block; the land behind it is a thin wall (pogo_land) the
// ear tips can sit against. With the face at the wanted height the ears stop short of the land: that gap is the glue pocket.
// The face is NOT set by the land: stand the part face down on a flat table (dock: lay a flat plate on the floor, 0.2 shim
// under it) and glue with the pogo face pressed to it. This works whatever the real ear thickness is.
pogo_face_out = -pogo_f_recess; // handheld face height past the outer surface, 0 = flush. The dock uses pogo_m_face
pogo_land = 1.2;               // outer surface to the land, also the depth of the snug window. wall in front of the ears
pogo_glue_gap = pogo_face_h - pogo_face_out - pogo_land;   // 0.7 handheld, ear front to land (glue pocket)
pogo_glue_gap_m = pogo_face_h - pogo_m_face - pogo_land;   // 0.5 dock
pogo_m_tunnel = 40;            // dock: long enough to break out of the bottom face
pogo_wire_od = 1.5;            // measured 2026-10-24: wire OD with insulation
pogo_tail = 1.5;               // solder tail length past the body back
assert(pogo_land >= 1.2, "pogo land (wall in front of the ears) under 1.2");
assert(pogo_land <= wall - 0.4, "pogo land leaves no tunnel in the wall");
assert(pogo_glue_gap_m >= 0.3, "pogo glue gap too small (dock)");
assert(pogo_glue_gap >= 0.3, "pogo glue gap too small (handheld)");

// ---- 2026-10-26: KEY1 and RESET printed push buttons in the bottom edge (replace the paperclip holes and 6 mm sleeves)
// Both switches face down into the chin, actuator centre at btn_z. Each gets a plunger: a straight 4.0 x 2.2 stem in a
// guide channel through the bottom wall plus a boss on its inner face, with a flange on the inner end so it can't fall
// out. Fitted from the inside before the board. Both plungers are the same part (part="buttons" in handheld_back.scad).
btn_xs = [bx0 + key_x, bx0 + rst_x];   // cavity X of KEY1 and RESET
btn_tip_out = 0.0;             // MEASURE actuator tip past the board bottom edge (photo: about flush). Plus moves it out (-Y)
btn_stem = [4.0, 2.2];         // stem X (across) x Z (depth), centred on the actuator
btn_clr = 0.2;                 // guide clearance per side
btn_gap = 0.3;                 // plunger tip to actuator at rest (2026-10-31: was 0.2)
btn_recess = -2.0;             // 2026-10-31g: outer face 2.0 proud of the bottom face at rest (outer end 10.0, was 10.8, trimmed 0.8 per fit test)
btn_clear = 0.4;               // 2026-10-31: extra print clearance per side on the plunger stem (PETG swells), on top of btn_clr. Plunger only, the case is unchanged
// printed plunger stem, smaller than btn_stem (which still sizes the channel, the boss and the dock pocket)
btn_pl = [3.8, 2.0];   // 2026-10-31d: set by hand from the real fit (width x thickness)
btn_pad = [5.0, 2.0, 2.0];   // 2026-10-31f: tip pad width X, length Y, rise above the stem toward the board. Double the stem height (4.0 total), set by fit test: the pcb has a cutout at the switch so the pad reaches into it
btn_wall = 1.2;                // guide channel wall
btn_guide = 6.0;               // guide boss length past the inner face of the bottom wall (guide total wall + 6.0)
btn_flange = [6.0, 1.0];       // flange width X (1.0 past the stem each side) x thickness along the stem
btn_relief = [1.0, 1.0];       // dock floor pocket under each button: depth, margin past the stem face per side
btn_ch = [btn_stem[0] + 2*btn_clr, btn_stem[1] + 2*btn_clr];   // channel 4.4 x 2.6
btn_boss = [btn_ch[0] + 2*btn_wall, btn_ch[1] + 2*btn_wall];   // boss 6.8 x 5.0
btn_boss_z0 = btn_z - btn_boss[1]/2;  // boss bottom at its inner end, the underside runs down to the wall at 45 deg
btn_y_out = -wall + btn_recess;       // outer face at rest (flange on the boss)
btn_y_tip = by0 - btn_tip_out - btn_gap;
btn_extra = 0.0;                      // 2026-10-31: spare length for a fit test if the real actuator sits deeper than btn_tip_out says (set via -D btn_extra=0.6)
btn_fl_tip = 11.5;                   // 2026-10-31d: flange (outer side) to tip, set by hand from the real fit
btn_len = btn_guide - btn_y_out + btn_fl_tip + btn_extra;   // plunger length, 22.3
btn_fl_y = btn_guide - btn_y_out;     // flange position from the outer face, 7.5 (= guided length at rest)
btn_travel = btn_gap;               // flush at rest: the face moves in this far before it touches the switch
assert(btn_flange[0] >= btn_ch[0] + 1.0, "button flange can pass the channel");
// 2026-10-31b: real print sat 1 to 2 mm recessed, so the outer face is modelled 1.5 proud (btn_recess negative). File to flush.
assert(btn_recess > -3.5 && btn_recess <= 0.3, "button: outer face protrusion out of range");
assert(btn_flange[0] >= btn_pl[0] + 2*btn_clear + 1.0, "button flange can pass the channel (plunger)");
assert(btn_z - btn_stem[1]/2 > -3.6 - 0.1 && btn_z + btn_stem[1]/2 < 0, "button stem outside the switch body height");
// pogo tunnel (X) clear of the KEY channel
assert(btn_xs[0] - btn_ch[0]/2 - (pogo_x + pogo_len/2 + pogo_clr) >= 1.2, "KEY channel hits the pogo tunnel");

// bays on the shelf top
// cell leads and PCM: on one short edge. Default LEFT (front view), next to the board battery JST and the charger.
// MEASURE: confirm which end your leads come out. "right" mirrors the lead slot; the gauge is off both ends anyway.
cell_lead_end = "left";
cell_pcm_len = 8.0;            // MEASURE PCM strip length along the cell (typical 5 to 8)
cell_x0 = pocket_x0 + (cell_pocket[0] - cell[0])/2;   // cell left end in the pocket
cell_x1 = cell_x0 + cell[0];
pcm_keep = 4.0;                // gauge envelope stays this far past the PCM strip
// ---- MAX17048 fuel gauge (Adafruit #5580), measured 2026-10-24 round 3
// board 20.26 along the JST PH axis x 25.53, both plugs in 22.19 (excl cable), 7.18 at the highest point.
// 4 thin wires soldered straight into VIN/GND/SDA/SCL, no header pins. Plug axis runs along X (front view).
max_brd = [22.19, 25.53, 7.18];   // envelope with both plugs fitted
max_pcb_x = 20.26;
max_clr = 0.2;                 // PCB to pocket, per side (2026-10-29 fit test: 25.5 x 20.26 board, pocket was far too big)
max_plug_over = (max_brd[0] - max_pcb_x)/2;   // each JST plug sticks out past the PCB end, 0.97
max_bend = 6.0;                // cable bend room past each plug end (along X), kept clear of fences and the Pico
max_rest = 1.2;                // two rails under the PCB: solder joints of the 4 wires clear the shelf
max_fence_h = max_rest + 1.6 + 0.6; // fences stop 0.6 above the gauge PCB top, below the parts
max_pocket = [max_pcb_x + 2*max_clr, max_brd[1] + 2*max_clr];   // the PCB only: 20.66 x 25.93. The plugs and wires overhang the X and Y ends
// 2026-10-29: two snap hooks hold the PCB, one on each X edge, diagonal (each beside a plug, not in front of it). Same idea
// as the perfboard clip: a thin arm outside the edge flexes out, the hook lip sits 0.1 over the PCB top. 2 perimeters thick.
gclip_t = 0.8; gclip_w = 4.0; gclip_hook = 0.2;   // arm thickness, width along the edge, lip overhang past the PCB edge
gclip_dy = 6.8;                // hook centre from the PCB centre line along Y (plug is +-3.5, corner fences start at 9.5)
gclip_arm_h = max_rest + 1.6 + 1.0;   // arm top: lip underside 0.1 over the PCB, lip 0.2 thick, then the 45 deg lead-in up to the arm
gclip_strain = 1.5*gclip_t*(gclip_hook + 0.05)/pow(max_rest + 1.6 + 0.1, 2);   // cantilever bending strain while the PCB snaps in
assert(gclip_strain < 0.04, "gauge hook strain too high for PETG");
assert(gclip_dy - gclip_w/2 >= 3.5 + 1.0, "gauge hook too close to the JST plug");
assert(gclip_dy + gclip_w/2 + 0.5 <= max_brd[1]/2 + max_clr - 3.5, "gauge hook runs into the corner fence");
// 2026-10-29 round 2b: left hook moved to the +Y edge (vent side), from past the left corner fence to the middle
gclip2_x0 = 3.5 + 0.5;                 // from the pocket left edge: corner fence leg 3.5 plus a 0.5 gap (arm stays free to flex)
gclip2_w = 4.0;                        // 2026-10-29: shifted left, ends about 2.3 short of the middle, clear of the STEMMA socket
assert(gclip2_w >= 4, "+Y gauge hook too narrow");
// placed on the shelf under the board's low-part zone, between the PCM keep-out and the Pico
max_zone = [cell_x0 + cell_pcm_len + pcm_keep, bx0 + pico_x0 - 0.5];   // usable X span incl the bend room
max_bay = [(max_zone[0] + max_zone[1])/2 - max_pocket[0]/2, by0 + 0.5, max_pocket[0], max_pocket[1]]; // x0, y0, w, h
assert(max_bay[0] + max_clr - max_plug_over - max_bend >= max_zone[0], "gauge bend room runs onto the cell PCM end");
assert(max_bay[0] + max_bay[2] - max_clr + max_plug_over + max_bend <= max_zone[1], "gauge bend room runs under the Pico");
assert(cell_lead_end == "right" || max_bay[0] + max_clr - max_plug_over - max_bend > cell_x0 + cell_pcm_len, "gauge sits over the PCM end");
assert(max_bay[0] + max_bay[2] - max_clr + max_plug_over + max_bend < cell_x1 - cell_pcm_len, "gauge sits over the PCM end (right)");
// height: top of the gauge vs the board's back side parts (all within brd_stand_h, battery JST 5.5 but outside the bay)
z_max_top = z_shelf_top + max_rest + max_brd[2];
assert(z_max_top < -brd_stand_h - 1.0, "gauge too tall under the board");
// ---- reverse block + dock-sense divider on a perfboard, chin bay (right of the pogo block), measured 2026-10-24 round 3
// 1N5822 body 5.0 dia x 8.88 lying flat, 5.1k/6.8k divider beside it. Phase 0 only; v1 LM66100 board uses the same pocket.
diode = [8.88, 5.0];           // measured 2026-10-24 round 3 (was [9.5, 5.3] from the DO-201AD drawing)
pb = [25.0, 15.0, 1.6];        // perfboard, cut to size (6 x 10 holes)
pb_parts_h = 7.0;              // tallest part above the perfboard (diode 5.0 plus bent leads and joints)
pb_rest = 3.0;                 // perfboard underside above the shelf: solder joints and lead stubs, and it lengthens the snap clip arm
pb_clr = [0.3, 0.5];           // X (ends, slot and clip) and Y (sides)
pb_e = 1.0;                    // slot and clip ledge engagement under or into each short end (keep the end hole columns unsoldered)
pb_x0 = 66.6;                  // perfboard left edge (front view). round 5: fixed at the round 4 value (was blk_x1 + 4.5)
pb_y0 = 3.0;                   // perfboard bottom edge (top edge 18.0 = board bottom edge, the buttons stay clear)
pb_z0 = z_shelf_top + pb_rest;
clip_t = 0.8; clip_w = 7.0; clip_hook = 0.35; // snap clip at the right end, flexes outward. 2 perimeters thick
clip_strain = 1.5*clip_t*(pb_clr[0] + clip_hook)/pow(pb_rest + pb[2] + 0.1, 2); // cantilever bending strain on assembly
assert(clip_strain < 0.04, "perfboard clip strain too high for PETG");
aux_bay = [pb_x0 - pb_clr[0], pb_y0 - pb_clr[1], pb[0] + 2*pb_clr[0], pb[1] + 2*pb_clr[1]]; // pocket x0, y0, w, h (kept for the rib cut)
z_pb_top = pb_z0 + pb[2] + pb_parts_h;
assert(aux_bay[0] + aux_bay[2] + pb_clr[0] + clip_t + 0.3 < boss_pos[2][0] - boss_d/2 - fit_clr, "perfboard clip hits the right seam boss");
assert(pb_y0 + pb[1] + pb_clr[1] < brd_holes[2][1] - stand_d/2 - 0.3, "perfboard hits the lower right standoff");
fence_h = 1.5; fence_t = 1.0;
// 2026-10-26: plungers over the perfboard. Past the boss end only the stem and flange pass, above the 7 mm parts envelope.
// Under the RESET boss (its underside slopes 45 deg down to the wall) the first pb_low_y of the perfboard is height limited.
assert(btn_z - btn_stem[1]/2 - z_pb_top >= 1.0, "button stem or flange hits the perfboard parts");
pb_low_y = btn_guide - pb_y0 + 0.5;  // 3.5, band along the perfboard lower edge under the RESET boss
pb_low_h = btn_boss_z0 - (btn_guide - pb_y0) - (pb_z0 + pb[2]) - 0.5; // max part height above the perfboard in that band, 3.5
assert(pb_low_h >= 2.5, "RESET boss too low over the perfboard edge");
// 2026-10-29: the shelf has to pass the two bosses on its way in (it drops in along -Z). A slot per boss in the shelf, open to the
// bottom edge, takes the boss footprint (boss width, guide length) plus a clearance. The perfboard wall-side tab moved clear of it.
shelf_slot_clr = 0.3;
shelf_slot_w = btn_boss[0] + 2*shelf_slot_clr;   // 7.4
shelf_slot_l = btn_guide + shelf_slot_clr;       // 6.3 from the inner face of the bottom wall
pb_tab_x = [pb_x0 + 2.6, pb_x0 + pb[0] - 7];     // wall-side tabs
assert(btn_xs[1] - shelf_slot_w/2 - (pb_tab_x[0] + 3) >= 0.3, "perfboard tab runs into the RESET shelf slot");
assert(pb_tab_x[0] - (btn_xs[0] + shelf_slot_w/2) >= 0.3, "perfboard tab runs into the KEY shelf slot");
assert(pb_tab_x[1] - (btn_xs[1] + shelf_slot_w/2) >= 0.3, "perfboard tab runs into the RESET shelf slot (right)");
assert(btn_boss_z0 - btn_guide - (z_shelf_top + fence_h) >= 1.2, "button boss hits the shelf");
assert(pb_y0 + pb[1]/2 - 4.5 >= btn_guide || btn_boss_z0 - (z_shelf_top + pb_rest + pb[2] + 1.4) >= 1.2, "KEY boss hits the perfboard slot wall");
// cell lead slot through the shelf, right over the lead end of the pocket (lead bends straight up)
lead_slot_y = [26, 40];
lead_slot = [cell_lead_end == "left" ? pocket_x0 - 3.0 : pocket_x0 + cell_pocket[0] - 3.0, lead_slot_y[0], 6.0, lead_slot_y[1] - lead_slot_y[0]]; // x0, y0, w, h
assert(lead_slot[1] > brd_holes[0][1] + stand_d/2 + 0.5, "lead slot hits the lower standoff");

// vents (back wall and shelf, above the Pico area, away from the cell)
vent_w = 1.8; vent_pitch = 4.5;
vent_x0 = 12; vent_x1 = 66;
vent_y0 = pocket_y1 + top_rail + 1.5;
vent_y1 = cav_y - 2 - 1.5;
// 2026-10-29: vent windows through the divider rail between the cell pocket and the vent section (the rail at pocket_y1, top_rail thick).
// Same X slots as the back face vents. A sill below and a lintel above each window keep it a closed comb: ribs vent_pitch - vent_w
// wide, 1.2 sill, 1.2 lintel (bridges 1.8). Cell locating stays: the rail is still a full height wall between the windows.
sticker_d = 9.0;
sticker_depth = 0;            // 2026-10-29: no recesses on the bed face. A 0.3 recess there is an unsupported ring that prints as a blob. Stickers go on flat.
// 2026-10-29: BOOTSEL pinhole 2.4 (the 1.4 hole closed up in print), same in the shell and the shelf. Vertical = print axis, no teardrop
// needed. Plain tube (hole + 2 x 1.2 wall) fused to the divider rail, round sticker recess like the screw ones (was 14 x 10).
bootsel_pin_d = 2.4;
bootsel_tube_d = bootsel_pin_d + 2*1.2;
bootsel_sticker_d = sticker_d;
div_sill = 1.2; div_lintel = 1.2;
div_z0 = z_pocket_floor + div_sill;
div_z1 = z_shelf_bot - div_lintel;
assert(vent_pitch - vent_w >= 1.2, "divider rib under 1.2");
assert(div_z1 - div_z0 >= 2.5, "divider window too short");
assert(bx0 + bootsel_x - bootsel_tube_d/2 - (vent_x1 + vent_w/2) >= 1.2, "divider window next to the BOOTSEL tube under 1.2");
assert(vent_x0 - vent_w/2 - pocket_x0 >= 1.2, "divider window next to the end strip under 1.2");

// tamper-evident void stickers

// dock key: 45 deg chamfer on the back-bottom edge of the handheld
key_c = 4.0;

// ---------------------------------------------------------------- handheld outer
hh_w = cav_x + 2*wall_end;     // overall width (X)
// added 2026-10-24: LDR channel geometry in the cavity frame, and clash checks
ldr_ch_x0 = bx0 + ldr_bead_x + ldr_ch_gap;           // tube inner end
ldr_ch_r = ldr_ch_d/2 + ldr_ch_t;                    // tube outer radius 3.8
ldr_ch_c = [by0 + ldr_y, ldr_z];                     // tube axis [y, z]
assert(ldr_ch_x0 > bx0 + brd_x, "LDR channel hits the board edge");
assert(ldr_ch_c[1] - ldr_ch_r - (cav_x - ldr_ch_x0) > z_shelf_top + 1, "LDR channel gusset hits the shelf");
assert(abs(ldr_ch_c[0] - boss_y_in) > ldr_ch_r + boss_d/2 + 1 && abs(ldr_ch_c[0] - (cav_y - boss_y_in)) > ldr_ch_r + boss_d/2 + 1, "LDR channel hits a seam boss");
assert(ldr_ch_c[0] - ldr_ch_r > brd_holes[0][1] + stand_d/2 + 0.5, "LDR channel hits the lower right standoff");
assert(ldr_ch_c[1] + ldr_ch_r + (cav_x - ldr_ch_x0) > z_plate_in, "LDR gusset must reach the bezel plate");
// added 2026-10-24: screen window centred left to right in the shell
win_cx = bx0 + brd_x/2 + lcd_act_off[0];
assert(abs(win_cx - cav_x/2) < 0.1, "screen window not centred in the shell");
hh_h = cav_y + 2*wall;         // overall height (Y)
hh_d = z_front - z_back;       // overall depth (Z)
hz = (z_front + z_back)/2;     // depth centre

// ---------------------------------------------------------------- dock
dock_angle = 65;               // handheld long axis, degrees from horizontal
dock_clr = 0.5;                // per side, socket around the handheld
dock_wall = 3.0;
dock_floor = 6.0;
dock_back_h = 45;              // backrest height above the socket floor
dock_front_h = 8;              // front lip height (keeps the screen clear)
dock_lift = 18;                // raises the socket so the floor clears the desk
dock_base_t = 4;
dock_y_front = -25;            // base slab front edge (world Y, user side is -Y)
dock_y_rear = 47;              // base slab rear edge
dock_rear_h = 16;              // rear block height (houses the electronics bay)
// electronics bay, open to the bottom, closed by the cover plate
bay_w = 24;                    // micro USB breakout (16 wide) plus wiring room
bay_y0 = 24.5; bay_y1 = 39.5;
bay_h = 10;                    // straight part, then a 45 deg gable roof
usbin_port = [11, 7.5];        // micro USB plug opening in the rear face
usbin_z = 4.5;                 // opening centre height
usbin_brd = [16, 14, 1.6];     // MEASURE micro USB breakout board
cover_rim = 5.5;
cover_t = 1.4;
cover_recess = 1.6;
foot_d = 10; foot_depth = 1.0; // stick-on rubber feet
// 2026-10-31: flex pocket must stay outside the window cut (lit area inset 6.3 from the glass left edge, window margin 0.6, chamfer 1.2)
assert(flex_edge[1] <= 6.3 - win_margin - 0.5, "flex pocket runs into the screen window");
