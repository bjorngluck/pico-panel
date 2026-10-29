// Pico Panel case v0: shared modules. Include after params.scad.

// 2D rounded rectangle with its lower left corner at [x, y]
module rrect(x, y, w, h, r) {
    translate([x + r, y + r]) offset(r = r) square([w - 2*r, h - 2*r]);
}

// handheld outer outline in the cavity frame, optional inset
module hh_outline2d(inset = 0) {
    rrect(-wall_end + inset, -wall + inset, hh_w - 2*inset, hh_h - 2*inset, max(0.5, case_r - inset));
}

// teardrop hole along Y, centred at the origin, tip toward +Z (prints without support
// when the part is printed with +Z up)
module teardrop2d(d) {
    r = d/2;
    union() {
        circle(d = d);
        polygon([[-r*cos(45), r*sin(45)], [0, r*sqrt(2)], [r*cos(45), r*sin(45)]]);
    }
}
module teardrop_y(d, l, tip_up = true) {
    rotate([90, 0, 0]) linear_extrude(height = l, center = true)
        mirror([0, tip_up ? 0 : 1]) teardrop2d(d);
}

// box from two corners
module box(p0, p1) {
    translate(p0) cube([p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]]);
}

// board point (front view) to cavity frame
function bp(p) = [bx0 + p[0], by0 + p[1]];

// 2026-10-26: push button guide boss on the inner face of the bottom wall (replaces the paperclip sleeve).
// Flat top (prints as a 4.4 bridge), 45 deg underside down to the wall, so it prints back face down without support.
module btn_boss(x) {
    translate([x - btn_boss[0]/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(btn_boss[0])
        polygon([[-eps, btn_boss_z0 - btn_guide], [btn_guide, btn_boss_z0],
                 [btn_guide, btn_boss_z0 + btn_boss[1]], [-eps, btn_boss_z0 + btn_boss[1]]]);
}
// guide channel through the bottom wall and the boss (cut from both shells, it crosses the seam by 0.5)
module btn_channel(x) {
    box([x - btn_ch[0]/2, -wall - 1, btn_z - btn_ch[1]/2], [x + btn_ch[0]/2, btn_guide + 1, btn_z + btn_ch[1]/2]);
}
// plunger, local frame: Y = 0 is the outer face, Y = btn_len the tip, centred on X and Z. Same part for KEY1 and RESET.
module btn_plunger() {
    c = 0.3;   // chamfer on the outer face edges and the tip
    hull() {
        translate([-btn_stem[0]/2 + c, 0, -btn_stem[1]/2]) cube([btn_stem[0] - 2*c, eps, btn_stem[1]]);
        translate([-btn_stem[0]/2, c, -btn_stem[1]/2]) cube([btn_stem[0], btn_len - 2*c, btn_stem[1]]);
        translate([-btn_stem[0]/2 + c, btn_len - eps, -btn_stem[1]/2]) cube([btn_stem[0] - 2*c, eps, btn_stem[1]]);
    }
    translate([-btn_flange[0]/2, btn_fl_y, -btn_stem[1]/2]) cube([btn_flange[0], btn_flange[1], btn_stem[1]]);
}

// cuts shared by the front bezel and the back shell (anything that straddles the seam)
module shared_port_cuts() {
    usb_c = bx0 + (usb_brd_x + usb_pico_x)/2;
    // board micro USB: room for the plug overmold
    box([usb_c - 5.5, cav_y - 1, usb_brd_z - 3.9], [usb_c + 5.5, cav_y + wall + 1, usb_brd_z + 3.9]);
    // microSD slot
    box([bx0 + sd_x - sd_w/2, cav_y - 1, sd_z - sd_h/2], [bx0 + sd_x + sd_w/2, cav_y + wall + 1, sd_z + sd_h/2]);
    // finger scoop for the card, outer face only
    translate([bx0 + sd_x, cav_y + wall + 2.2, sd_z]) rotate([0, 90, 0]) cylinder(r = 3.0, h = sd_w, center = true);
    // audio jack (2026-10-26: off by default, jack dropped in v1 because GP27 is used for dock sense)
    if (audio_jack) {
        translate([bx0 + jack_x, cav_y + wall/2, jack_z]) teardrop_y(jack_d, wall + 3);
        // round 3: 0.8 x 45 deg chamfer on the outer face of the jack hole
        translate([bx0 + jack_x, cav_y + wall - jack_chamfer, jack_z]) rotate([-90, 0, 0])
            cylinder(d1 = jack_d, d2 = jack_d + 2*(jack_chamfer + 1), h = jack_chamfer + 1);
    }
    // changed 2026-10-24: LDR light channel bore (was a 6 x 4 side slot), through the end wall and the tube
    translate([ldr_ch_x0 - 1, ldr_ch_c[0], ldr_ch_c[1]]) rotate([0, 90, 0]) cylinder(d = ldr_ch_d, h = cav_x - ldr_ch_x0 + wall_end + 2);
    // 2026-10-26: KEY1 and RESET push button channels (were paperclip holes)
    for (x = btn_xs) btn_channel(x);
}

// assembled handheld outer, used by the dock and previews (simple solid, no details)
module hh_solid() {
    difference() {
        translate([0, 0, z_back]) linear_extrude(hh_d) hh_outline2d();
        // dock key chamfer on the back-bottom edge
        translate([-wall_end - 1, 0, 0]) rotate([90, 0, 90]) linear_extrude(hh_w + 2)
            polygon([[-wall - 5, z_back + key_c + 5], [-wall - 5, z_back - 5], [-wall + key_c + 5, z_back - 5]]);
    }
}

// ---------------------------------------------------------------- LDR channel (added 2026-10-24)
// tube from the right end wall to 0.5 short of the LDR bead, with 45 deg gussets to the wall above and below,
// so each half prints without supports. Split at the seam: lower half on the back shell, upper half on the bezel.
// z0..z1 clips it to one part. The bore is cut by shared_port_cuts().
module ldr_channel(z0, z1) {
    L = cav_x - ldr_ch_x0;
    intersection() {
        hull() {
            translate([ldr_ch_x0, ldr_ch_c[0], ldr_ch_c[1]]) rotate([0, 90, 0]) cylinder(r = ldr_ch_r, h = L + eps);
            translate([cav_x - eps, ldr_ch_c[0] - ldr_ch_r, ldr_ch_c[1] - ldr_ch_r - L]) cube([eps, 2*ldr_ch_r, 2*(ldr_ch_r + L)]);
        }
        box([ldr_ch_x0 - 1, ldr_ch_c[0] - ldr_ch_r - 1, z0], [cav_x + eps, ldr_ch_c[0] + ldr_ch_r + 1, z1]);
    }
}

// ---------------------------------------------------------------- pogo (added 2026-10-24, rounded to match the part)
// 2D stadium along X, centred: hull of two circles, end radius = w/2
module stadium(len, w) { hull() for (s = [-1, 1]) translate([s*(len - w)/2, 0]) circle(d = w); }
// pogo half dummy: X along the part, Y across, Z = depth from the mating face (Z = 0)
module pogo_dummy() {
    linear_extrude(pogo_face_h) stadium(pogo_body_len, pogo_body_w);
    translate([0, 0, pogo_face_h]) linear_extrude(pogo_plate_t) difference() {
        union() { stadium(pogo_body_len, pogo_body_w); stadium(pogo_len, 2*pogo_ear_r); }
        for (s = [-1, 1]) translate([s*pogo_hole_dx/2, 0]) circle(d = pogo_hole_d);
    }
    translate([0, 0, pogo_plate_depth]) linear_extrude(pogo_f_depth - pogo_plate_depth) stadium(pogo_body_len, pogo_body_w);
}

// ---------------------------------------------------------------- shelf electronics dummies (added 2026-10-24 round 3)
// MAX17048 gauge, in the cavity frame, sitting in max_bay on its rails
module gauge_dummy() {
    x0 = max_bay[0] + max_clr; y0 = max_bay[1] + max_clr; z0 = z_shelf_top + max_rest;
    px = x0 + (max_brd[0] - max_pcb_x)/2;
    color("purple") translate([px, y0, z0]) cube([max_pcb_x, max_brd[1], 1.6]);
    // JST PH plugs on both ends, one in from the cell, one out to the board
    color("white") for (x = [x0, x0 + max_brd[0] - 6.0]) translate([x, y0 + max_brd[1]/2 - 3.5, z0 + 1.6]) cube([6.0, 7.0, max_brd[2] - 1.6]);
    color("black") translate([px + 5, y0 + 5, z0 + 1.6]) cube([3, 3, 1.0]);
}
// perfboard with the 1N5822 and the divider, in the cavity frame
module perfboard_dummy() {
    color("darkkhaki") translate([pb_x0, pb_y0, pb_z0]) cube(pb);
    // diode lying flat along X on the upper half (tall parts stay above pb_tall_y)
    color("dimgrey") translate([pb_x0 + (pb[0] - diode[0])/2, pb_y0 + 10.5, pb_z0 + pb[2] + diode[1]/2 - 0.2]) rotate([0, 90, 0]) cylinder(d = diode[1], h = diode[0]);
    color("tan") for (i = [0, 1]) translate([pb_x0 + 6 + i*8, pb_y0 + 5.0, pb_z0 + pb[2] + 1.0]) rotate([0, 90, 0]) cylinder(d = 2.4, h = 6.3);
}

// ---------------------------------------------------------------- round 5, 2026-10-24: simple pogo mount (handheld and dock)
// Local frame: origin at the pogo centre on the OUTER surface, X along the pogo, Y = depth into the part, Z across the pogo.
// The pogo goes in from the inside with its wires soldered: a straight stadium tunnel, the ears seat on a 1.7 shoulder
// behind a body sized window (magnet pull goes into the wall). Two M2 countersunk screws from the outside, flush, just past
// each ear tip, into M2 nuts in hex traps; each nut overlaps its ear tip and clamps it against the shoulder. No drilling.
// tunnel_len: tunnel length from the shoulder inward. nut_len: hex trap length from the nut seat inward (open end).
module pogo_mount_cuts(tunnel_len, nut_len) {
    yb = pogo_shoulder + pogo_plate_t;   // ear back face = nut seat
    // body window through the shoulder, the face block sits 0.2 proud
    translate([0, -1, 0]) rotate([-90, 0, 0]) linear_extrude(pogo_shoulder + 1 + eps) stadium(pogo_body_len + 2*pogo_clr, pogo_body_w + 2*pogo_clr);
    // ear level and the tunnel behind it, same stadium as the part outline: insertion path and wire exit
    translate([0, pogo_shoulder, 0]) rotate([-90, 0, 0]) linear_extrude(tunnel_len) stadium(pogo_len + 2*pogo_clr, pogo_body_w + 2*pogo_clr);
    for (s = [-1, 1]) translate([s*pogo_scr_dx, 0, 0]) {
        // hex nut trap, a corner points along Z (prints without support when Z is up), flats face the pogo
        translate([0, yb, 0]) rotate([-90, 0, 0]) linear_extrude(nut_len) rotate(90) circle(r = (nut_af + nut_clr)/sqrt(3), $fn = 6);
        // M2 clearance and the 90 deg countersink, flush with the outer surface
        translate([0, -1, 0]) rotate([-90, 0, 0]) cylinder(d = pogo_scr_clear, h = yb + 1 + eps, $fn = 24);
        translate([0, -1, 0]) rotate([-90, 0, 0]) cylinder(d = pogo_csk_d, h = 1 + eps, $fn = 32);
        rotate([-90, 0, 0]) cylinder(d1 = pogo_csk_d, d2 = pogo_scr_clear, h = (pogo_csk_d - pogo_scr_clear)/2, $fn = 32);
    }
}
// hardware dummies in the same local frame, fitted: M2 countersunk screw (head top 0.1 under the surface) and the nuts
module pogo_mount_hw(scr = true, nut = true) {
    yb = pogo_shoulder + pogo_plate_t;
    for (s = [-1, 1]) translate([s*pogo_scr_dx, 0, 0]) rotate([-90, 0, 0]) {
        if (scr) translate([0, 0, 0.1]) difference() {
            union() { cylinder(d1 = 3.8, d2 = 2.0, h = 0.9, $fn = 24); cylinder(d = 2.0, h = pogo_scr_len - 0.1, $fn = 16); }
            for (r = [0, 90]) rotate(r) translate([-1.2, -0.3, -1]) cube([2.4, 0.6, 1.6]); // cross recess
        }
        if (nut) translate([0, 0, yb]) rotate(90) m2_nut();
    }
}
module m2_nut() difference() { cylinder(r = nut_af/sqrt(3), h = nut_t, $fn = 6); translate([0, 0, -1]) cylinder(d = 2.0, h = nut_t + 2, $fn = 16); }
// dummy wires on the 4 used tails (5V at +-2.8, GND at +-5.6, middle NC), local frame of pogo_dummy (Z = depth)
module pogo_wires(len = 8) {
    for (x = [-2, -1, 1, 2]) translate([x*pogo_pitch, 0, pogo_f_depth]) {
        cylinder(d = 0.6, h = pogo_tail, $fn = 8);
        translate([0, 0, pogo_tail - 0.3]) cylinder(d = pogo_wire_od, h = len, $fn = 12);
    }
}
