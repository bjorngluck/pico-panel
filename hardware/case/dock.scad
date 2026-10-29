// Pico Panel case v0: desk dock (cradle) and its bottom cover.
// part = "dock"  : print standing on its base (desk face on the bed), no supports.
// part = "cover" : bay cover plate, print flat.
// part = "preview": dock with the handheld envelope seated (not for printing).
// Dock frame ("d"): origin at the centre of the handheld bottom face, X across,
// Y up the handheld, Z toward the screen. World: desk is Z = 0, user sits at -Y.
include <params.scad>
include <lib.scad>

part = "dock";

a = dock_angle;
sw = hh_w + 2*dock_clr;            // socket inner width (X)
sd = hh_d + 2*dock_clr;            // socket inner depth (Z of the dock frame)
ow = sw + 2*dock_wall;
zb = -sd/2;                        // socket back face (dock frame Z)
zf = sd/2;

// dock frame to world
module place() { translate([0, 0, dock_lift]) rotate([a, 0, 0]) children(); }
function to_world(p) = [p[0], p[1]*cos(a) - p[2]*sin(a), p[1]*sin(a) + p[2]*cos(a) + dock_lift];

// handheld features in the dock frame
pogo_d = [pogo_x - cav_x/2, 0, z_pogo - hz];
// 2026-10-26: button relief pockets clear of the pogo countersinks in the floor (X or Z apart by 1.2)
assert(btn_xs[0] - btn_stem[0]/2 - btn_relief[1] - (pogo_x + pogo_scr_dx + pogo_csk_d/2) >= 1.2 ||
       (btn_z - btn_stem[1]/2 - btn_relief[1]) - (z_pogo + pogo_csk_d/2) >= 1.2, "button relief hits a pogo countersink");

module socket_outer_parts() {
    // floor
    translate([-ow/2, -dock_floor, zb - dock_wall]) cube([ow, dock_floor, sd + 2*dock_wall]);
    // backrest
    translate([-ow/2, -dock_floor, zb - dock_wall]) cube([ow, dock_floor + dock_back_h, dock_wall]);
    // front lip
    translate([-ow/2, -dock_floor, zf]) cube([ow, dock_floor + dock_front_h, dock_wall]);
}

module dock_body() {
    hull() {
        place() socket_outer_parts();
        translate([-ow/2, dock_y_front, 0]) cube([ow, dock_y_rear - dock_y_front, dock_base_t]);
        translate([-ow/2, bay_y0 - 6, 0]) cube([ow, dock_y_rear - bay_y0 + 6, dock_rear_h]);
    }
}

// bay outline (2D, world XY), also used for the cover
// round 5: where the pogo tunnel axis leaves the dock bottom (desk plane), the wire groove starts here
pw_d = (dock_lift + pogo_d[2]*cos(a))/sin(a);           // depth along the axis to the desk plane
pw = to_world(pogo_d + [0, -pw_d, 0]);
module bay2d() {
    translate([-bay_w/2, bay_y0]) square([bay_w, bay_y1 - bay_y0]);
    // groove from the pogo wire hole back to the bay
    translate([-3, pw[1] - 3]) square([6, bay_y0 - pw[1] + 3 + eps]);
}
cover_ins = [for (s = [-1, 1]) [s*(bay_w/2 + cover_rim/2), (bay_y0 + bay_y1)/2]];

module dock() {
    difference() {
        dock_body();
        // socket: handheld envelope plus clearance, open upward
        place() translate([-sw/2, 0, zb]) cube([sw, 300, sd]);
        // male pogo. round 5, 2026-10-24: same mount as the handheld, mirrored so its depth runs down the pogo axis (-Y here).
        // Face 0.2 proud of the socket floor, 2 M2 countersinks flush in the floor, tunnel and nut traps go down and out of
        // the dock bottom: fit the half from below (dock upside down, it drops face first into the window), drop the nuts in,
        // screw from the floor. The tunnel is the wire exit into the groove. (round 4: top fitted, M1.2, tail relief, 6 mm hole)
        place() translate(pogo_d) mirror([0, 1, 0]) pogo_mount_cuts(pogo_m_tunnel, pogo_m_tunnel);
        // measured 2026-10-24: no separate magnet pockets, the pogo halves carry their own magnets
        // 2026-10-26: relief pocket in the socket floor under each push button, so docking never presses them
        place() for (x = btn_xs) translate([x - cav_x/2, 0, btn_z - hz])
            box([-btn_stem[0]/2 - btn_relief[1], -btn_relief[0], -btn_stem[1]/2 - btn_relief[1]], [btn_stem[0]/2 + btn_relief[1], 1, btn_stem[1]/2 + btn_relief[1]]);
        // electronics bay (micro USB breakout and wiring only), open to the bottom, 45 deg gable roof
        hull() {
            translate([-bay_w/2, bay_y0, -1]) cube([bay_w, bay_y1 - bay_y0, bay_h + 1]);
            translate([-bay_w/2, (bay_y0 + bay_y1)/2 - 0.5, -1]) cube([bay_w, 1, bay_h + 1 + (bay_y1 - bay_y0)/2 - 0.5]);
        }
        // groove for the pogo wires, 45 deg roof
        hull() {
            translate([-3, pw[1] - 3, -1]) cube([6, bay_y0 - pw[1] + 4, 5]);
            translate([-0.5, pw[1] - 3, -1]) cube([1, bay_y0 - pw[1] + 4, 7.5]);
        }
        // micro USB input in the rear face
        translate([-usbin_port[0]/2, bay_y1 - 1, usbin_z - usbin_port[1]/2]) cube([usbin_port[0], dock_y_rear - bay_y1 + 2, usbin_port[1]]);
        // cover recess and its insert holes
        translate([0, 0, -1]) linear_extrude(1 + cover_recess) offset(r = cover_rim) bay2d();
        for (p = cover_ins) translate([p[0], p[1], cover_recess - eps]) cylinder(d = insert_hole, h = insert_hole_depth);
        // rubber feet
        for (x = [-ow/2 + 9, ow/2 - 9], y = [dock_y_front + 9, dock_y_rear - 9])
            translate([x, y, -1]) cylinder(d = foot_d, h = 1 + foot_depth);
    }
    // key: fills the back-bottom corner so the handheld only seats screen-forward
    kl = key_c + dock_clr - dock_clr*sqrt(2);
    place() translate([-sw/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(sw)
        polygon([[-eps, zb - eps], [kl, zb - eps], [-eps, zb + kl]]);
}

module cover() {
    difference() {
        linear_extrude(cover_t) offset(r = cover_rim - fit_clr) bay2d();
        for (p = cover_ins) translate([p[0], p[1], -1]) cylinder(d = screw_clear, h = cover_t + 2);
        for (p = cover_ins) translate([p[0], p[1], -eps]) cylinder(d1 = 4.4, d2 = screw_clear, h = 1.0);
    }
}

if (part == "dock") dock();
else if (part == "cover") cover();
else {
    dock();
    %place() translate([-cav_x/2, wall, -hz]) hh_solid();
}
