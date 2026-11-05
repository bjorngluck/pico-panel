// Pico Panel case v0: handheld back shell and the cell shelf plate.
// part = "back"  : back shell. Print back face down on the bed, no supports.
// part = "shelf" : shelf plate with board standoffs. Print flat, standoffs up, no supports.
// part = "buttons": 2026-10-26, the two push button plungers (KEY1, RESET; same part). Print flat, no supports.
// part = "both"  : preview of both in place (not for printing).
include <params.scad>
include <lib.scad>

part = "back";

module back_shell() {
    usb_c = bx0 + (usb_brd_x + usb_pico_x)/2;
    bs = bp([bootsel_x, bootsel_y]);
    difference() {
        union() {
            // added 2026-10-24: lower half of the LDR light channel. 2026-11-05: stops ldr_ch_seam_gap/2 below the seam
            ldr_channel(z_back + wall - 0.5, z_seam - ldr_ch_seam_gap/2);   // 2026-10-29: starts 0.5 inside the back wall; 2026-11-05 seam clearance
            // walls and back
            difference() {
                translate([0, 0, z_back]) linear_extrude(z_seam - z_back) hh_outline2d();
                translate([0, 0, z_back + wall]) cube([cav_x, cav_y, 100]);
            }
            // tongue on the inner half of the wall
            translate([0, 0, z_seam - 0.5]) linear_extrude(lip_h + 0.5) difference() {   // 2026-10-29: base 0.5 inside the wall
                offset(delta = lip_w - fit_clr/2) square([cav_x, cav_y]);
                square([cav_x, cav_y]);
                for (p = boss_pos) offset(delta = fit_clr) boss_foot2d(p);
            }
            // below the shelf: end strips, bottom rail, top rail and top ledge around the cell pocket
            translate([0, 0, z_back + wall - 0.5]) linear_extrude(z_shelf_bot - z_back - wall + 0.5) {   // 2026-10-29: base 0.5 inside the back wall
                square([pocket_x0, cav_y]);
                translate([pocket_x0 + cell_pocket[0], 0]) square([cav_x - pocket_x0 - cell_pocket[0], cav_y]);
                square([cav_x, pocket_y0]);
                translate([0, pocket_y1]) square([cav_x, top_rail]);
                translate([0, cav_y - 2]) square([cav_x, 2]);
                // pillars under the two top standoffs (outside the cell pocket)
                for (h = brd_holes) if (h[1] > pocket_y1) translate(h) circle(d = stand_d);
                // BOOTSEL pin tube: plain ring, overlaps the divider rail by 1.6, so it is one piece with the wall and the rail
                translate(bs) circle(d = bootsel_tube_d);
            }
            // seam boss columns, clipped to the outline
            intersection() {
                translate([0, 0, z_back]) linear_extrude(z_seam - z_back) for (p = boss_pos) boss_foot2d(p);
                translate([0, 0, z_back]) linear_extrude(z_seam - z_back) hh_outline2d();
            }
            // 2026-10-26: guide bosses for the KEY1 and RESET push buttons (were paperclip sleeves)
            for (x = btn_xs) btn_boss(x);
        }
        // counterbores and clearance holes for the seam screws
        for (p = boss_pos) translate([p[0], p[1], 0]) {
            translate([0, 0, z_back - 1]) cylinder(d = screw_head_d, h = (z_seam - screw_grip) - z_back + 1);
            translate([0, 0, z_back - 1]) cylinder(d = screw_clear, h = z_seam - z_back + lip_h + 2);
        }
        // void sticker recess over the bottom left seam screw
        translate([boss_pos[0][0], boss_pos[0][1], z_back - 1]) cylinder(d = sticker_d, h = 1 + sticker_depth);
        if (bench_build) {
            // Pico USB: open notch from below the receptacle up to the seam (lets the board drop in)
            box([usb_c - 4.5, cav_y - 1, pico_usb_z - 2.0], [usb_c + 4.5, cav_y + wall + 1, z_seam + lip_h + 1]);
            // void sticker recess on the top face over the Pico USB (lower part of the notch)
            box([usb_c - 7.5, cav_y + wall - sticker_depth, pico_usb_z - 4.5], [usb_c + 7.5, cav_y + wall + 1, pico_usb_z + 3.5]);
        } else {
            // production: blind pocket from the inside, outer skin stays (board still drops in if overhang fits)
            box([usb_c - 4.5, cav_y - 1, pico_usb_z - 2.0], [usb_c + 4.5, cav_y + wall - prod_usb_skin, z_seam + lip_h + 1]);
        }
        shared_port_cuts();
        if (bench_build) {
            // BOOTSEL pinhole and its sticker recess
            translate([bs[0], bs[1], z_back - 1]) cylinder(d = bootsel_pin_d, h = z_shelf_bot - z_back + 2);   // vertical = print axis, round holes print clean
            translate([bs[0], bs[1], z_back - 1]) cylinder(d = bootsel_sticker_d, h = 1 + sticker_depth);
        }
        // round 3: cell lead relief in the end strip at the lead end, so the leads bend straight up into the shelf slot
        box([lead_slot[0], lead_slot[1], z_back + wall], [lead_slot[0] + lead_slot[2], lead_slot[1] + lead_slot[3], z_shelf_bot + eps]);
        // vents in the back wall, above the Pico area, outside the cell pocket
        for (x = [vent_x0 : vent_pitch : vent_x1])
            translate([x - vent_w/2, vent_y0, z_back - 1]) cube([vent_w, vent_y1 - vent_y0, wall + 2]);
        // 2026-10-29: vent windows through the divider rail between the cell pocket and the vent section. Closed windows (sill and
        // lintel 1.2, ribs vent_pitch - vent_w), bridge 1.8, no supports
        for (x = [vent_x0 : vent_pitch : vent_x1])
            box([x - vent_w/2, pocket_y1 - 1, div_z0], [x + vent_w/2, pocket_y1 + top_rail + 1, div_z1]);
        // pogo socket (female), 2026-10-29: glued in. Snug window (0.15 per side) from the bottom face to the land, then the
        // straight stadium tunnel from the inside for the ears and the wires. No screws or nut traps.
        translate([pogo_x, -wall, z_pogo]) pogo_mount_cuts(wall - pogo_land + 1);
        // measured 2026-10-24: no separate magnet pockets, the pogo halves carry their own magnets
        // dock key chamfer on the back-bottom edge
        translate([-wall_end - 1, 0, 0]) rotate([90, 0, 90]) linear_extrude(hh_w + 2)
            polygon([[-wall - 5, z_back + key_c + 5], [-wall - 5, z_back - 5], [-wall + key_c + 5, z_back - 5]]);
    }
}

// round 3: MAX17048 bay. Two rails along Y under the PCB ends (the JST PH sides) lift it max_rest so the 4 wire
// joints clear the shelf. Four corner fences locate it with 0.5 clearance; plug ends and wire edges stay open.
// Origin at the shelf top. Hold it with a dab of foam tape on the rails.
module gauge_bay() {
    x0 = max_bay[0]; y0 = max_bay[1]; w = max_bay[2]; h = max_bay[3];
    px0 = x0 + max_clr;                                  // PCB left edge
    ov = 0.5;                                            // 2026-10-29: everything starts 0.5 inside the shelf plate
    for (x = [px0 + 0.3, px0 + max_pcb_x - 1.8]) translate([x, y0 + 3, -ov]) cube([1.5, h - 6, max_rest + ov + eps]);
    leg = 3.5;
    for (i = [0, 1], j = [0, 1]) translate([x0 + i*w, y0 + j*h, -ov]) mirror([i, 0, 0]) mirror([0, j, 0])
        linear_extrude(max_fence_h + ov) difference() {
            translate([-fence_t, -fence_t]) square([leg + fence_t, leg + fence_t]);
            square([leg + 1, leg + 1]);
        }
    // 2026-10-29: two snap hooks hold the PCB edges, one on each X edge, diagonal, each beside a plug. Thin arm outside the edge
    // (0.2 clearance) flexes outward, the lip sits 0.1 over the PCB top, 45 deg lead-in. Press the PCB straight down between them.
    zt = max_rest + 1.6;                                 // PCB top above the shelf top
    // right X edge hook (below the centre line)
    for (i = [1]) {
        yc = y0 + h/2 + (i == 0 ? gclip_dy : -gclip_dy);
        xe = i == 0 ? px0 - max_clr : px0 + max_pcb_x + max_clr;     // inner face of the arm
        sgn = i == 0 ? -1 : 1;                                       // arm lies outside the PCB edge
        translate([sgn < 0 ? xe - gclip_t : xe, yc - gclip_w/2, -ov]) cube([gclip_t, gclip_w, gclip_arm_h + ov]);
        // lip: flat underside 0.1 over the PCB, overhang gclip_hook past the PCB edge (arm inner face is max_clr from the edge)
        translate([0, yc + gclip_w/2, 0]) rotate([90, 0, 0]) linear_extrude(gclip_w)
            polygon([[xe + sgn*0.3, zt + 0.1], [xe - sgn*(max_clr + gclip_hook), zt + 0.1], [xe - sgn*(max_clr + gclip_hook), zt + 0.3],
                     [xe + sgn*0.3, zt + 0.3 + max_clr + gclip_hook + 0.3]]);
    }
}
// 2026-10-29 fit round 2b: the left hook moved off the left X edge (it fouled the battery plug and lead) onto the +Y edge,
// the side facing the vents, from just past the left corner fence toward the middle. Arm outside the edge flexes in +Y.
module gauge_hook_y() {
    x0 = max_bay[0]; y0 = max_bay[1]; h = max_bay[3];
    ov = 0.5; zt = max_rest + 1.6;
    ye = y0 + h;                                         // arm inner face, max_clr off the PCB +Y edge
    xa = x0 + gclip2_x0; wa = gclip2_w;
    translate([xa, ye, -ov]) cube([wa, gclip_t, gclip_arm_h + ov]);
    translate([xa, 0, 0]) rotate([90, 0, 90]) linear_extrude(wa)
        polygon([[ye + 0.3, zt + 0.1], [ye - (max_clr + gclip_hook), zt + 0.1], [ye - (max_clr + gclip_hook), zt + 0.3],
                 [ye + 0.3, zt + 0.3 + max_clr + gclip_hook + 0.3]]);
}
// round 3: perfboard pocket in the chin. Left end: fixed wall with a slot the board end tilts into.
// Right end: ledge under the board plus a snap clip that flexes outward. Side tabs locate it in Y.
// Origin at the shelf top. Fit: tilt the left end into the slot, press the right end down past the clip.
module perfboard_pocket() {
    x1 = pb_x0 + pb[0];
    yc = pb_y0 + pb[1]/2;
    zb = pb_rest; zt = pb_rest + pb[2];
    // left slot wall
    xi = pb_x0 + pb_e;
    difference() {
        translate([xi - pb_e - pb_clr[0] - 1.5, yc - 4.5, 0]) cube([1.5 + pb_e + pb_clr[0], 9, zt + 0.4 + 1.0]);
        translate([pb_x0 - pb_clr[0], yc - 5, zb]) cube([pb_e + pb_clr[0] + 1, 10, pb[2] + 0.4]);
    }
    // right ledge, ends 0.2 short of the board edge so the clip arm stays free
    translate([x1 - pb_e, yc - 4.5, 0]) cube([pb_e - 0.2, 9, zb]);
    // snap clip: arm plus hook, flat underside 0.1 over the board top, 45 deg lead-in
    xa = x1 + pb_clr[0];
    translate([xa, yc - clip_w/2, 0]) cube([clip_t, clip_w, zt + 0.1 + clip_hook + pb_clr[0] + 0.8]);
    translate([0, yc + clip_w/2, 0]) rotate([90, 0, 0]) linear_extrude(clip_w)
        polygon([[xa + eps, zt + 0.1], [x1 - clip_hook, zt + 0.1], [x1 - clip_hook, zt + 0.3], [xa + eps, zt + 0.3 + clip_hook + pb_clr[0] + 0.5]]);
    // side tabs, up to the board top: two on the wall side, one on the board side (clear of the lower right standoff)
    for (x = pb_tab_x) translate([x, pb_y0 - pb_clr[1] - fence_t, 0]) cube([3, fence_t, zt]);
    translate([pb_x0 + 5, pb_y0 + pb[1] + pb_clr[1], 0]) cube([3, fence_t, zt]);
}

module shelf_plate() {
    bs = bp([bootsel_x, bootsel_y]);
    difference() {
        union() {
            translate([fit_clr, fit_clr, z_shelf_bot]) cube([cav_x - 2*fit_clr, cav_y - 2*fit_clr, shelf_t]);
            // board standoffs with locating pins
            // measured 2026-10-24: standoffs stop on the board's own 4.2 mm M2.5 standoffs (5.5 OD, female back end),
            // round 3: straight 1.9 pin with a tip chamfer goes into the female bore (was tapered over the whole column)
            for (h = brd_holes) translate([h[0], h[1], z_shelf_top - eps]) {
                cylinder(d = stand_d, h = stand_top - z_shelf_top + eps);
                if (board_fix == "pin") translate([0, 0, stand_top - z_shelf_top]) {
                    cylinder(d = stand_pin_d, h = stand_pin_h - stand_pin_tip + eps);
                    translate([0, 0, stand_pin_h - stand_pin_tip]) cylinder(d1 = stand_pin_d, d2 = stand_pin_d - 2*stand_pin_tip, h = stand_pin_tip);
                }
            }
            // stiffening ribs across the cell pocket span, cut around the gauge bay and the perfboard pocket
            difference() {
                for (y = rib_y) translate([pocket_x0 + 4, y - rib_t/2, z_shelf_top - eps]) cube([cell_pocket[0] - 8, rib_t, rib_h]);
                for (b = [max_bay, aux_bay]) translate([b[0] - max_bend, b[1] - fence_t - 1, z_shelf_top - 1])
                    cube([b[2] + 2*max_bend, b[3] + 2*fence_t + 2, rib_h + 2]);
            }
            translate([0, 0, z_shelf_top - eps]) { gauge_bay(); gauge_hook_y(); }
            translate([0, 0, z_shelf_top - eps]) perfboard_pocket();
        }
        // notches around the seam bosses
        translate([0, 0, z_shelf_bot - 1]) linear_extrude(shelf_t + fence_h + 2) for (p = boss_pos) offset(delta = fit_clr) boss_foot2d(p);
        // 2026-10-29: slot around each KEY1 / RESET guide boss, open to the bottom edge: the shelf drops in along -Z past the bosses
        for (x = btn_xs) box([x - shelf_slot_w/2, -1, z_shelf_bot - 1], [x + shelf_slot_w/2, shelf_slot_l, z_shelf_top + 10]);
        // 2026-10-29: corner notch for the LDR light channel tube and its gusset (they stand above the shelf, the shelf drops past them)
        box([ldr_ch_x0 - shelf_slot_clr, ldr_ch_c[0] - ldr_ch_r - shelf_slot_clr, z_shelf_bot - 1], [cav_x + 1, ldr_ch_c[0] + ldr_ch_r + shelf_slot_clr, z_shelf_top + 10]);
        // BOOTSEL pin passes through
        translate([bs[0], bs[1], z_shelf_bot - 1]) cylinder(d = bootsel_pin_d, h = shelf_t + 2);
        // vents above the top region
        for (x = [vent_x0 : vent_pitch : vent_x1])
            translate([x - vent_w/2, vent_y0, z_shelf_bot - 1]) cube([vent_w, vent_y1 - vent_y0, shelf_t + 2]);
        // cell lead slot
        translate([lead_slot[0], lead_slot[1], z_shelf_bot - 1]) cube([lead_slot[2], lead_slot[3], shelf_t + 2]);
        // optional insert holes in the standoffs
        if (board_fix == "insert")
            for (h = brd_holes) translate([h[0], h[1], stand_top - insert_hole_depth]) cylinder(d = insert_hole, h = insert_hole_depth + 1);
    }
}

// 2026-10-26: push button plungers in place (outer face at rest, flange on the boss)
module buttons_in_place() for (x = btn_xs) translate([x, btn_y_out, btn_z]) btn_plunger();
// print layout: both lying flat on their 4.0 wide face, 10 mm apart
module buttons_print() for (i = [0, 1]) translate([i*10, 0, btn_pl[1]/2]) btn_plunger();

if (part == "back") translate([0, 0, -z_back]) back_shell();
else if (part == "buttons") buttons_print();
else if (part == "shelf") translate([0, 0, -z_shelf_bot]) shelf_plate();
else { back_shell(); color("orange") shelf_plate(); color("white") buttons_in_place(); }
