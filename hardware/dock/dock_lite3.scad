// Pico Panel case v0, LITE3 desk dock: open skeleton version of the original dock.
// Same socket, key, lean, glued flush pogo window and tunnel, button reliefs. Changes (all parametric below):
//  LITE3: front block, socket, pogo, buttons and channel as lite2/original. Behind the front: ramp plate with house windows,
//  two side gussets with triangle windows, a rear bar, the cable ridge. No slab, no enclosed volume.
//  1) the solid wedge behind the ramp is gone: ramp plate (plate_t) + 2 side walls + floor slab + a central rib (ridge and web)
//  2) the base is trimmed behind (dock_y_trim) and the rear corners are rounded (trim_r)
//  3) no cover, no inserts, no bay recess, no feet: the bay is the open floor behind the ramp. The cable runs in a channel on the
//     desk face (the original groove, extended to the rear) with a press-in strain relief clamp at the rear.
// part = "dock" | "preview" (dock with handheld envelope) | "none" (include only)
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

// ---- lite2 parameters ---------------------------------------------------------------------------------------------
cable_d = 4.0;                     // cable jacket diameter (parametric, drives channel and clamp)
plate_t = 2.5;                     // ramp plate thickness, measured square to the ramp face
slab_t = 0;                        // no floor slab in lite3
rim = 5;                           // gusset rim width
rb_w = 6; rb_h = 3;                // rear bar (plan width in Y, height)
win_w = 19; win_x = [12.5, 37.5]; win_z0 = 19; win_z1 = 35;   // plate windows: rectangle then 45 deg gable
dock_y_trim = 44;                  // rear edge of the base (original 47)
trim_r = 10;                       // plan radius of the two rear corners
ridge_w = 16; ridge_h = 10;        // central rib that houses the cable channel and the clamp
web_t = 4;  web_y1 = 34;           // central web from the ridge up to the ramp plate (0 = none)
ch_w = cable_d + 2;                // cable channel width (original groove 6 for 4.0)
ch_h = cable_d + 1;                // straight height, then a 45 deg roof (original 5, apex 7.5)
cl_w = cable_d + 0.6;              // clamp channel width (snug)
cl_neck = cable_d - 0.6;           // press-in neck at the desk face, the cable is pushed through it from below
cl_lip = 1.2;                      // height of the neck
cl_y0 = 25;                        // clamp starts here, runs out of the rear face
cl_a = 2.2;                        // S-bend sideways offset
zb = -sd/2;                        // socket back face (dock frame Z)
zf = sd/2;

// dock frame to world
module place() { translate([0, 0, dock_lift]) rotate([a, 0, 0]) children(); }
function to_world(p) = [p[0], p[1]*cos(a) - p[2]*sin(a), p[1]*sin(a) + p[2]*cos(a) + dock_lift];

// handheld features in the dock frame
pogo_d = [pogo_x - cav_x/2, 0, z_pogo - hz];
// 2026-10-29: button relief pockets clear of the pogo tunnel (X or Z apart by 1.2)
assert(btn_xs[0] - btn_stem[0]/2 - btn_relief[1] - (pogo_x + pogo_len/2 + pogo_clr) >= 1.2 ||
       (btn_z - btn_stem[1]/2 - btn_relief[1]) - (z_pogo + pogo_body_w/2 + pogo_clr) >= 1.2, "button relief hits the pogo tunnel");

module socket_outer_parts() {
    // floor
    translate([-ow/2, -dock_floor, zb - dock_wall]) cube([ow, dock_floor, sd + 2*dock_wall]);
    // backrest
    translate([-ow/2, -dock_floor, zb - dock_wall]) cube([ow, dock_floor + dock_back_h, dock_wall]);
    // front lip
    translate([-ow/2, -dock_floor, zf]) cube([ow, dock_floor + dock_front_h, dock_wall]);
}


// where the pogo tunnel axis leaves the dock bottom (desk plane): the cable channel starts here
pw_d = (dock_lift + pogo_d[2]*cos(a))/sin(a);           // depth along the axis to the desk plane
pw = to_world(pogo_d + [0, -pw_d, 0]);

// ramp (backrest face) in world YZ. The frame void is everything behind the plate underside, above the floor slab.
ramp_p0 = to_world([0, 0, zb]);
ramp_p1 = to_world([0, dock_back_h, zb]);
ramp_u = (ramp_p1 - ramp_p0)/norm(ramp_p1 - ramp_p0);                 // along the ramp, [_, y, z]
ramp_n = [ramp_u[2], -ramp_u[1]];                                       // into the solid (rear, down), [y, z]
under_p = [ramp_p0[1] + plate_t*ramp_n[0], ramp_p0[2] + plate_t*ramp_n[1]];   // a point of the plate underside
function under_y(z) = under_p[0] + (z - under_p[1])*ramp_u[1]/ramp_u[2];      // plate underside Y at height z
function under_z(y) = under_p[1] + (y - under_p[0])*ramp_u[2]/ramp_u[1];
module frame_void() {
    translate([-sw/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(sw)
        polygon([[under_y(0), 0], [under_y(120), 120], [200, 120], [200, 0]]);
}
module trim_plan() {                // plan outline: original footprint, trimmed rear edge, rounded rear corners
    hull() {
        translate([-ow/2, dock_y_front - 1]) square([ow, 1]);
        for (s = [-1, 1]) translate([s*(ow/2 - trim_r), dock_y_trim - trim_r]) circle(r = trim_r, $fn = 64);
    }
}
module tent_post(w, h, z0 = -1) {            // axisymmetric channel post, 45 deg roof so it prints without support
    translate([0, 0, z0]) cylinder(d = w, h = h - z0, $fn = 32);
    translate([0, 0, h - eps]) cylinder(d1 = w, d2 = 1, h = (w - 1)/2 + eps, $fn = 32);
}
module sweep(path, w, h, z0 = -1) { for (i = [0 : len(path) - 2]) hull() { translate([path[i][0], path[i][1], 0]) tent_post(w, h, z0); translate([path[i+1][0], path[i+1][1], 0]) tent_post(w, h, z0); } }
module neck_sweep(path, w) { for (i = [0 : len(path) - 2]) hull() { for (q = [path[i], path[i+1]]) translate([q[0], q[1], -1]) cylinder(d = w, h = cl_lip + 1 + eps, $fn = 32); } }
y_end = dock_y_trim + 4;
path_front = [[0, pw[1]], [0, cl_y0]];
path_clamp = [[0, cl_y0], [0, cl_y0 + 2], [cl_a, cl_y0 + 5], [cl_a, cl_y0 + 8], [-cl_a, cl_y0 + 12], [-cl_a, cl_y0 + 15], [0, cl_y0 + 18], [0, y_end]];
module cable_channel() {
    sweep(path_front, ch_w, ch_h);
    sweep(path_clamp, cl_w, cl_lip + ch_h, cl_lip);              // snug part, above the neck
    neck_sweep(path_clamp, cl_neck);                               // press-in neck at the desk face
}

module dock_body() {
    intersection() {
        hull() {
            place() socket_outer_parts();
            translate([-ow/2, dock_y_front, 0]) cube([ow, dock_y_rear - dock_y_front, dock_base_t]);
            translate([-ow/2, bay_y0 - 6, 0]) cube([ow, dock_y_rear - bay_y0 + 6, dock_rear_h]);
        }
        translate([0, 0, -5]) linear_extrude(200) trim_plan();
    }
}

module central_rib() {                // ridge (houses the channel) and web up to the plate
    translate([-ridge_w/2, 14, 0]) cube([ridge_w, dock_y_trim - 14, ridge_h]);
    if (web_t > 0) translate([-web_t/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(web_t)
        polygon([[under_y(ridge_h) - 0.5, ridge_h - eps], [web_y1, ridge_h - eps], [web_y1, under_z(web_y1) + 0.5], [under_y(ridge_h) - 0.5, ridge_h + 0.5]]);
}


module gusset2d() { polygon([[under_y(0) - 1, 0], [dock_y_trim, 0], [under_y(44) + 0.5, 44]]); }
module side_gussets() {
    for (s = [-1, 1]) translate([s*(sw/2 + dock_wall/2) - dock_wall/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(dock_wall)
        difference() { gusset2d(); offset(delta = -rim) polygon([[under_y(0) - 1, 0], [dock_y_trim, 0], [under_y(44) + 0.5, 44]]); }
}
module rear_bar() { translate([-ow/2, dock_y_trim - rb_w, 0]) cube([ow, rb_w, rb_h]); }
module house(w, z0, z1) { translate([-w/2, 0]) polygon([[0, z0], [w, z0], [w, z1], [w/2, z1 + w/2], [0, z1]]); }
module plate_windows() {
    for (s = [-1, 1], x = win_x) translate([s*x, 0, 0]) rotate([90, 0, 0]) translate([0, 0, -80]) linear_extrude(80) house(win_w, win_z0, win_z1);
}

module dock() {
    difference() {
        union() {
            difference() { dock_body(); frame_void(); }
            intersection() { union() { central_rib(); side_gussets(); rear_bar(); } translate([0, 0, -5]) linear_extrude(200) trim_plan(); }
        }
        plate_windows();
        // socket: handheld envelope plus clearance, open upward
        place() translate([-sw/2, 0, zb]) cube([sw, 300, sd]);
        // male pogo (unchanged from the original): glued, face 0.2 proud of the socket floor, fitted from below with its wires soldered.
        place() translate(pogo_d) mirror([0, 1, 0]) pogo_mount_cuts(pogo_m_tunnel);
        // relief pocket in the socket floor under each push button (unchanged)
        place() for (x = btn_xs) translate([x - cav_x/2, 0, btn_z - hz])
            box([-btn_stem[0]/2 - btn_relief[1], -btn_relief[0], -btn_stem[1]/2 - btn_relief[1]], [btn_stem[0]/2 + btn_relief[1], 1, btn_stem[1]/2 + btn_relief[1]]);
        cable_channel();
    }
    // key (unchanged): fills the back-bottom corner so the handheld only seats screen-forward
    kl = key_c + dock_clr - dock_clr*sqrt(2);
    place() translate([-sw/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(sw)
        polygon([[-eps, zb - eps], [kl, zb - eps], [-eps, zb + kl]]);
}

if (part == "dock") dock();
else if (part == "none") { }
else {
    dock();
    %place() translate([-cav_x/2, wall, -hz]) hh_solid();
}
