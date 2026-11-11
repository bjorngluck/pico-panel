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

// 2026-10-29: seam boss footprint = the round boss plus a flared foot that runs 0.5 into the end wall and 0.6 along its inner face,
// 1.2 past the boss on both sides. The crescent of material left beside the counterbore now joins the wall over a wide foot, not
// at a 0.9 mm neck. Use offset(delta = fit_clr) of it for every clearance cut around a boss.
module boss_foot2d(p) {
    s = p[0] < 0 ? 1 : -1;                         // +1 = cavity lies in +X
    wx = p[0] < 0 ? 0 : cav_x;                     // inner face of the end wall
    x0 = min(wx - s*0.5, wx + s*0.6);
    hull() {
        translate(p) circle(d = boss_d);
        translate([x0, p[1] - boss_d/2 - 1.2]) square([1.1, boss_d + 2.4]);
    }
}

// 2026-10-26: push button guide boss on the inner face of the bottom wall (replaces the paperclip sleeve).
// Flat top (prints as a 4.4 bridge), 45 deg underside down to the wall, so it prints back face down without support.
module btn_boss(x) {
    translate([x - btn_boss[0]/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(btn_boss[0])
        polygon([[-0.6, btn_boss_z0 - btn_guide - 0.6], [btn_guide, btn_boss_z0],      // 2026-10-29: 0.6 into the bottom wall (was 0.01)
                 [btn_guide, btn_boss_z0 + btn_boss[1]], [-0.6, btn_boss_z0 + btn_boss[1]]]);
}
// guide channel through the bottom wall and the boss (cut from both shells, it crosses the seam by 0.5)
module btn_channel(x) {
    box([x - btn_ch[0]/2, -wall - 1, btn_z - btn_ch[1]/2], [x + btn_ch[0]/2, btn_guide + 1, btn_z + btn_ch[1]/2]);
}
// plunger, local frame: Y = 0 is the outer face, Y = btn_len the tip, centred on X and Z. Same part for KEY1 and RESET.
module btn_plunger() {
    c = 0.4;   // 2026-10-31b: 0.4 chamfer on the bed face edges (local -Z) and both ends, flange edges chamfered too
    w = btn_pl[0]; t = btn_pl[1];
    // stem: section chamfered on the two bed side edges, ends chamfered
    hull() {
        translate([-w/2 + c, 0, -t/2 + c]) cube([w - 2*c, btn_len, t - 2*c]);
        translate([-w/2 + c, c, -t/2]) cube([w - 2*c, btn_len - 2*c, t]);
        translate([-w/2, c, -t/2 + c]) cube([w, btn_len - 2*c, t - c]);
    }
    // tip pad: broader and taller than the stem, grows up from the bed face only (prints flat, no supports)
    hull() {
        translate([-btn_pad[0]/2 + c, btn_len - btn_pad[1], -t/2]) cube([btn_pad[0] - 2*c, btn_pad[1] - c, t + btn_pad[2]]);
        translate([-btn_pad[0]/2, btn_len - btn_pad[1], -t/2 + c]) cube([btn_pad[0], btn_pad[1] - c, t + btn_pad[2] - c]);
        translate([-btn_pad[0]/2 + c, btn_len - btn_pad[1], -t/2 + c]) cube([btn_pad[0] - 2*c, btn_pad[1], t + btn_pad[2] - 2*c]);
    }
    // flange, same depth as the stem, bed edges and side edges chamfered
    hull() {
        translate([-btn_flange[0]/2 + c, btn_fl_y, -t/2]) cube([btn_flange[0] - 2*c, btn_flange[1], t]);
        translate([-btn_flange[0]/2, btn_fl_y, -t/2 + c]) cube([btn_flange[0], btn_flange[1], t - c]);
    }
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
    ov = 0.6;   // 2026-10-29: tube and gusset run 0.6 into the end wall (was 0.01), so they are fused, not touching
    intersection() {
        hull() {
            translate([ldr_ch_x0, ldr_ch_c[0], ldr_ch_c[1]]) rotate([0, 90, 0]) cylinder(r = ldr_ch_r, h = L + ov);
            translate([cav_x + ov - eps, ldr_ch_c[0] - ldr_ch_r, ldr_ch_c[1] - ldr_ch_r - L]) cube([eps, 2*ldr_ch_r, 2*(ldr_ch_r + L)]);
        }
        box([ldr_ch_x0 - 1, ldr_ch_c[0] - ldr_ch_r - 1, z0], [cav_x + ov, ldr_ch_c[0] + ldr_ch_r + 1, z1]);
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
    px = max_bay[0] + max_clr; y0 = max_bay[1] + max_clr; z0 = z_shelf_top + max_rest;   // px = PCB left edge
    x0 = px - max_plug_over;                                                             // left plug end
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

// ---------------------------------------------------------------- 2026-10-29: glued pogo mount (handheld and dock)
// Local frame: origin at the pogo centre on the OUTER surface, X along the pogo, Y = depth into the part, Z across the pogo.
// Snug window for the raised body (0.15 per side) from the outer surface to the land (pogo_land deep), then a straight stadium
// tunnel for the ears and the wires: insertion path from the inside, wire exit, and the glue pocket in front of the ears.
// No screws, no nut traps. tunnel_len: tunnel length from the land inward.
module pogo_mount_cuts(tunnel_len) {
    translate([0, -1, 0]) rotate([-90, 0, 0]) linear_extrude(pogo_land + 1 + eps) stadium(pogo_body_len + 2*pogo_clr, pogo_body_w + 2*pogo_clr);
    translate([0, pogo_land, 0]) rotate([-90, 0, 0]) linear_extrude(tunnel_len) stadium(pogo_len + 2*pogo_clr, pogo_body_w + 2*pogo_clr);
}
// dummy wires on the 4 used tails (5V at +-2.8, GND at +-5.6, middle NC), local frame of pogo_dummy (Z = depth)
module pogo_wires(len = 8) {
    for (x = [-2, -1, 1, 2]) translate([x*pogo_pitch, 0, pogo_f_depth]) {
        cylinder(d = 0.6, h = pogo_tail, $fn = 8);
        translate([0, 0, pogo_tail - 0.3]) cylinder(d = pogo_wire_od, h = len, $fn = 12);
    }
}
