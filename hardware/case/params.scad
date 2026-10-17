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
pcb_t = 1.6;             // MEASURE (standard FR4 assumed)

// display module on the front of the PCB
lcd_h = 3.6;             // MEASURE PCB front face to touch glass top
lcd_foam = 0.5;          // thin foam tape between glass frame and bezel
lcd_act = [73.44, 48.96];// [WIKI] active area
lcd_act_off = [2.5, 0.0];// MEASURE active area centre minus board centre, front view (photo estimate)
win_margin = 0.6;        // window larger than the active area, each side
win_chamfer = 1.2;       // 45 deg chamfer on the window, front face

// stack below the PCB (Pico side)
hdr_f_h = 8.5;           // MEASURE female header height on the eval board
pico_spacer = 2.5;       // MEASURE male header plastic under the Pico
pico_t = 1.0;            // [DS] Pico 2 W PCB
back_env = 15.0;         // MEASURE tallest part below PCB back (Pico USB top), from PCB back
stand_gap = 0.5;         // air between that envelope and the shelf

// feature positions in board front-view coordinates [x, y] (y from board bottom)
usb_brd_x  = brd_x - 19.45;          // MEASURE board micro USB ("USB TO UART") centre
usb_pico_x = brd_x - 18.8;           // MEASURE Pico micro USB centre
sd_x       = brd_x - (62.96+78.85)/2;// [WIKI] microSD socket centre
jack_x     = brd_x - (47.64+56.62)/2;// [WIKI] audio jack centre
key_x      = brd_x - (20.18+29.15)/2;// [WIKI] KEY1 (user button, GP2)
rst_x      = brd_x - (8.28+17.25)/2; // [WIKI] RESET (RUN)
ldr_y      = brd_y - 44.25;          // MEASURE LDR centre, it sits on the right edge (front view)
bootsel_x  = brd_x - 15.4;           // MEASURE Pico BOOTSEL (from Pico DS drawing + header position)
bootsel_y  = brd_y - 11.7;           // MEASURE
bat_hdr    = [brd_x - 56, 5.5];      // MEASURE JST PH battery header centre (front view)
pico_x0    = brd_x - 29.3;           // MEASURE Pico outline, front view
pico_x1    = brd_x - 8.3;

// feature heights (Z, PCB back = 0, negative toward the back)
usb_brd_z  = -1.5;                   // MEASURE board micro USB centre
pico_usb_z = -(hdr_f_h + pico_spacer + pico_t) - 1.3; // receptacle centre, about -13.3
sd_z = -1.2;  sd_w = 14.0;  sd_h = 3.4;   // MEASURE card slot centre and opening
jack_z = -2.6; jack_d = 6.5;              // MEASURE jack centre and opening
btn_z = -1.8;                             // MEASURE side buttons actuator centre
ldr_z = 0.5;                              // MEASURE

// ---------------------------------------------------------------- handheld shell
wall = 2.0;              // side, top, bottom and back walls
wall_end = 3.4;          // left and right end walls (carry the seam bosses)
fit_clr = 0.2;           // general fit clearance (per side)
gap_top = 1.2;           // board top edge to inner top wall. MEASURE jack overhang (must be less)
end_gap = 3.0;           // board left/right edge to inner end wall
chin = 18.0;             // inner bottom wall to board bottom edge (room for pogo, magnets, gauge)
case_r = 4.0;            // outline corner radius
front_chamfer = 0.8;

cav_x = brd_x + 2*end_gap;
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
cell = [79, 57, 4.9];          // LiPo pouch as ordered
cell_pocket = [80, 58, 6.5];   // pocket, gives 1.6 mm above the pouch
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
insert_hole_depth = 4.5;
boss_d = 6.0;
boss_off = 0.4;                // boss centre sits this far INTO the end wall
boss_y_in = 9.0;
boss_pos = [[-boss_off, boss_y_in], [-boss_off, cav_y - boss_y_in],
            [cav_x + boss_off, boss_y_in], [cav_x + boss_off, cav_y - boss_y_in]];
screw_clear = 2.4;
screw_head_d = 4.2;            // counterbore for M2 socket or pan head (3.8 mm)
screw_len = 8;                 // M2 x 8
screw_grip = 4.0;              // back shell material under the head

// board standoffs on the shelf
stand_d = 6.0;                 // MEASURE: may need 5.0 near the charger inductor
stand_pin_d = 2.0;             // locating pin into the board hole
stand_pin_h = 1.2;
board_fix = "pin";             // "pin" (clamped by the bezel) or "insert"
// The display module covers the board mounting holes from the front (product photo),
// so the board cannot be screwed down from the front. Default is locating pins plus clamp.
brd_holes = [for (i = [0, 1], j = [0, 1])
    [bx0 + brd_hole_edge + i*brd_hole_dx, by0 + brd_hole_edge + j*brd_hole_dy]];

// shelf stiffening ribs (board side, low enough to clear the Pico)
rib_h = 1.5; rib_t = 1.2;
rib_y = [27, 40, 53];

// ---------------------------------------------------------------- pogo and magnets
pogo_pitch = 2.8;
pogo_span = 4*pogo_pitch;      // 11.2, end pin to end pin
pogo_body_w = 4.0;             // [shop] body width
pogo_len = 20.0;               // MEASURE body length including mount ears
pogo_hole_d = 1.5;             // [shop]
pogo_hole_dx = 16.0;           // MEASURE mount hole spacing
pogo_f_depth = 5.0;            // MEASURE female body depth (front face to back)
pogo_f_recess = 0.3;           // female face sits this far inside the bottom face
pogo_m_depth = 6.0;            // MEASURE male body depth without the pins
pogo_stroke = 1.0;             // MEASURE pin travel
pogo_m_face = 0.0;             // male body face above the dock floor; set so pins compress about half stroke
pogo_clr = 0.15;
pogo_pilot_d = 1.1;            // M1.4 self tapping pilot
pogo_pilot_depth = 5.0;
pogo_x = cav_x/2;
z_pogo = -8.0;

mag_d = 6.0; mag_t = 3.0;      // alignment magnets (discs), default 6 x 3
mag_clr_d = 0.3; mag_clr_t = 0.2;
mag_dx = 15.0;                 // magnet centre from pogo centre, both sides (clears the pogo body)

// block in the chin that carries pogo and magnets
blk_d = 9.0;
blk_z_top = -3.0;
blk_side = 1.4;
blk_x0 = pogo_x - mag_dx - (mag_d + mag_clr_d)/2 - blk_side;
blk_x1 = pogo_x + mag_dx + (mag_d + mag_clr_d)/2 + blk_side;

// KEY1 and RESET pin access through the bottom wall (paperclip)
pin_hole_d = 1.6;
sleeve_len = 6.0;
sleeve_w = 4.0;
sleeve_h = 4.0;

// bays on the shelf top, in the chin
max_brd = [25.4, 17.8, 6.0];   // Adafruit MAX17048 (#5580) incl. JST PH, MEASURE height
// fuel gauge sits on the shelf under the board's low-part zone (SOIC logic, FPC), next to the battery header
max_bay = [bx0 + 5, by0 + 12, max_brd[0] + 0.6, max_brd[1] + 0.6]; // x0, y0, w, h
// reverse-block bay in the chin, on the shelf above the cell pocket (shelf separates it from the pouch).
// Sits between the pogo 5V rail and the board USB_5V; the 5.1k/6.8k dock-sense divider sits on the pogo side.
// Phase 0: 1N5822 (DO-201AD) lying flat plus the two divider resistors. v1: LM66100 board in the same bay.
// Only ONE reverse-block part is ever fitted.
diode = [9.5, 5.3];            // 1N5822 DO-201AD body length and diameter
aux_bay = [blk_x1 + 1.5, 1.4, 20, 12];   // x0, y0, w, h: diode body + bent leads along X, divider beside it
// height budget: shelf top up to the underside of the RESET pin sleeve at the bay's wall-side edge
aux_bay_h = (btn_z - sleeve_h/2 - sleeve_len + aux_bay[1]) - z_shelf_top;
assert(aux_bay_h >= diode[1] + 0.8, "chin bay too low for the 1N5822");
fence_h = 1.5; fence_t = 1.0;
lead_slot = [max_bay[0] + 4, max_bay[1] - fence_t - 3.5, 16, 3.0]; // x0, y0, w, h: cell lead up through the shelf

// vents (back wall and shelf, above the Pico area, away from the cell)
vent_w = 1.8; vent_pitch = 4.5;
vent_x0 = 12; vent_x1 = 66;
vent_y0 = pocket_y1 + top_rail + 1.5;
vent_y1 = cav_y - 2 - 1.5;

// tamper-evident void stickers
sticker_d = 9.0;
sticker_depth = 0.3;
bootsel_sticker = [14, 10];
bootsel_pin_d = 1.4;
bootsel_tube_d = 4.0;

// dock key: 45 deg chamfer on the back-bottom edge of the handheld
key_c = 4.0;

// ---------------------------------------------------------------- handheld outer
hh_w = cav_x + 2*wall_end;     // overall width (X)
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
