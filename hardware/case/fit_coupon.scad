// Pico Panel case v0: fit test coupon. Prints flat as shown, no supports.
// Tests, left to right:
//  1. M2 heat-set insert boss (same hole as the seam bosses) plus a locating pin stub
//  2. one corner of the cell pocket (end strip, bottom rail, pocket depth) with a loose shelf tab
//  3. pogo socket recess + M1.4 pilots + one magnet pocket, in a vertical wall like the back shell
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
                cylinder(d1 = stand_pin_d, d2 = stand_pin_d - 0.6, h = 3 + stand_pin_h);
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

// 3. pogo + magnet wall, printed standing (bottom face of the handheld is the -Y face)
bw = 3 + (pogo_len + 2*pogo_clr)/2 + mag_dx + mag_d/2 + 3;
bh = 10;
bd = pogo_f_recess + pogo_f_depth + 3;
module t_pogo() {
    px = 3 + (pogo_len + 2*pogo_clr)/2;
    pz = bh/2;
    difference() {
        cube([bw, bd, bh]);
        translate([px - (pogo_len + 2*pogo_clr)/2, -1, pz - (pogo_body_w + 2*pogo_clr)/2])
            cube([pogo_len + 2*pogo_clr, 1 + pogo_f_recess + pogo_f_depth, pogo_body_w + 2*pogo_clr]);
        for (s = [-1, 1]) translate([px + s*pogo_hole_dx/2, pogo_f_recess + pogo_f_depth + pogo_pilot_depth/2 - eps, pz])
            rotate([90, 0, 0]) cylinder(d = pogo_pilot_d, h = pogo_pilot_depth, center = true);
        // wire slot out of the back
        translate([px - pogo_span/2 - 1, pogo_f_recess + pogo_f_depth - eps, pz - 1.25]) cube([pogo_span + 2, 10, 2.5]);
        // magnet pocket
        translate([px + mag_dx, (mag_t + mag_clr_t - 1)/2, pz]) teardrop_y(mag_d + mag_clr_d, mag_t + mag_clr_t + 1);
    }
}

t_insert();
translate([18, -5, 0]) t_pocket();
translate([-5, 20, 0]) t_pogo();
