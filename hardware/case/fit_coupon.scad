// Pico Panel case v0: fit test coupon. Prints flat as shown, no supports.
// Tests, left to right:
//  1. M2 heat-set insert boss (same hole as the seam bosses) plus a locating pin stub
//  2. one corner of the cell pocket (end strip, bottom rail, pocket depth) with a loose shelf tab
//  3. 2026-10-29: glued pogo mount, a slice of the bottom wall (snug window, land, wire tunnel)
include <params.scad>
include <lib.scad>

gap = 4;
pad_t = 1.2;

// 1. insert boss and pin stub
module t_insert() {
    difference() {
        union() {
            translate([-5, -5, 0]) cube([18, 10, pad_t]);
            cylinder(d = boss_d, h = 8);
            translate([8, 0, 0]) {
                cylinder(d = stand_d, h = 3);
                // round 3: same straight pin with tip chamfer as the shelf, for the 5.5 OD female M2.5 standoff
                translate([0, 0, 3 - eps]) cylinder(d = stand_pin_d, h = stand_pin_h - stand_pin_tip + eps);
                translate([0, 0, 3 + stand_pin_h - stand_pin_tip]) cylinder(d1 = stand_pin_d, d2 = stand_pin_d - 2*stand_pin_tip, h = stand_pin_tip);
            }
        }
        translate([0, 0, 8 - insert_hole_depth]) cylinder(d = insert_hole, h = insert_hole_depth + 1);
    }
}

// 2. cell pocket corner: back wall, end strip and bottom rail at real widths and pocket depth
cs = 16;
module t_pocket() {
    union() {
        cube([cs, cs, wall]);
        translate([0, 0, wall - eps]) cube([pocket_x0, cs, cell_pocket[2] + eps]);
        translate([0, 0, wall - eps]) cube([cs, pocket_y0, cell_pocket[2] + eps]);
    }
    // loose shelf tab with one rib, sits on the corner to check pouch clearance
    translate([cs + gap, 0, 0]) {
        cube([cs, cs, shelf_t]);
        translate([3, cs/2 - rib_t/2, shelf_t - eps]) cube([cs - 6, rib_t, rib_h]);
    }
}

// 3. 2026-10-29: glued pogo mount, same cuts as the back shell, printed the same way up (outer bottom face is the -Y
//    face, Z up). Test: pogo in from the inside, snug window (0.15 per side), the face flush with the outer face, 0.7 glue gap
//    in front of the ears, wires out of the tunnel. Glue it with the face pressed on a flat table. The dock uses the same cuts.
cb_floor = 3.0;                                    // material under the tunnel
cb_w = 34;                                         // slab length along the pogo
cb_d = wall;                                       // bottom wall thickness
cb_z0 = -(pogo_body_w/2 + pogo_clr + cb_floor);    // bed, local to the pogo centre
cb_z1 = pogo_body_w/2 + pogo_clr + cb_floor;
foot = 8;                                          // inside foot so the slab stands up
module t_pogo() {
    translate([cb_w/2, 0, -cb_z0]) difference() {
        union() {
            translate([-cb_w/2, 0, cb_z0]) cube([cb_w, cb_d, cb_z1 - cb_z0]);
            translate([-cb_w/2, 0, cb_z0]) cube([cb_w, cb_d + foot, pad_t]);
        }
        pogo_mount_cuts(cb_d - pogo_land + foot + 1);
    }
}

t_insert();
translate([18, -5, 0]) t_pocket();
translate([-5, 20, 0]) t_pogo();
