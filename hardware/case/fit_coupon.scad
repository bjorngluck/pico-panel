// Pico Panel case v0: fit test coupon. Prints flat as shown, no supports.
// Tests, left to right:
//  1. M2 heat-set insert boss (same hole as the seam bosses) plus a locating pin stub
//  2. one corner of the cell pocket (end strip, bottom rail, pocket depth) with a loose shelf tab
//  3. round 5: pogo mount, a slice of the bottom wall plus the nut pad (window, shoulder, tunnel, 2 M2 countersinks, 2 nut traps)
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

// 3. round 5, 2026-10-24: pogo mount, same cuts as the back shell, printed the same way up (outer bottom face is the -Y
//    face, Z up). Test: pogo in from the inside, ears on the shoulder, 2 M2 nuts in the traps, 2 M2 x 6 countersunk from
//    the outside: heads flush, pogo face 0.2 proud, the pogo must not move when you push its pins. The dock uses the same cuts.
cb_floor = 3.0;                                    // material under the tunnel
cb_w = blk_x1 - blk_x0;                            // 35, same as the pad
cb_d = wall + blk_d;                               // 4.5, outer face to the pad face
cb_z0 = -(pogo_body_w/2 + pogo_clr + cb_floor);    // bed, local to the pogo centre
cb_z1 = blk_z_top - z_pogo;                        // pad top
foot = 8;                                          // inside foot so the slab stands up
module t_pogo() {
    translate([cb_w/2, 0, -cb_z0]) difference() {
        union() {
            translate([-cb_w/2, 0, cb_z0]) cube([cb_w, cb_d, cb_z1 - cb_z0]);
            translate([-cb_w/2, 0, cb_z0]) cube([cb_w, cb_d + foot, pad_t]);
        }
        pogo_mount_cuts(cb_d - pogo_shoulder + foot + 1, cb_d - pogo_nut_seat + 1);
    }
}

t_insert();
translate([18, -5, 0]) t_pocket();
translate([-5, 20, 0]) t_pogo();
