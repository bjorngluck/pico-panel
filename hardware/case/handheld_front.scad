// Pico Panel case v0: handheld front bezel.
// Print: front face DOWN on the bed (display window on the bed), bosses up, no supports.
include <params.scad>
include <lib.scad>

module bezel_body() {
    // outer body with a 45 deg chamfer on the front edge
    union() {
        translate([0, 0, z_seam]) linear_extrude(z_front - front_chamfer - z_seam) hh_outline2d();
        hull() {
            translate([0, 0, z_front - front_chamfer - eps]) linear_extrude(eps) hh_outline2d();
            translate([0, 0, z_front - eps]) linear_extrude(eps) hh_outline2d(front_chamfer);
        }
    }
}

module front_bezel() {
    win_c = bp([brd_x/2 + lcd_act_off[0], brd_y/2 + lcd_act_off[1]]);
    win = [lcd_act[0] + 2*win_margin, lcd_act[1] + 2*win_margin];
    ldr = bp([brd_x + 0.6, ldr_y]);
    difference() {
        union() {
            difference() {
                bezel_body();
                // cavity up to the inner face of the plate
                translate([0, 0, z_seam - 1]) cube([cav_x, cav_y, z_plate_in - z_seam + 1]);
                // rabbet that takes the back shell tongue
                translate([0, 0, z_seam - 1]) linear_extrude(1 + lip_h + fit_clr) difference() {
                    offset(delta = lip_w + fit_clr/2) square([cav_x, cav_y]);
                    square([cav_x, cav_y]);
                }
            }
            // seam bosses with heat-set inserts, clipped to the outline
            intersection() {
                for (p = boss_pos) translate([p[0], p[1], z_seam]) cylinder(d = boss_d, h = z_plate_in - z_seam + eps);
                translate([0, 0, z_seam]) linear_extrude(z_plate_in - z_seam + eps) hh_outline2d();
            }
            // upper half of the paperclip sleeves
            intersection() {
                union() for (x = [bx0 + key_x, bx0 + rst_x]) pin_sleeve(x);
                box([-10, -1, z_seam], [cav_x + 10, 20, z_plate_in + eps]);
            }
        }
        // insert holes
        for (p = boss_pos) translate([p[0], p[1], z_seam - 1]) cylinder(d = insert_hole, h = insert_hole_depth + 1);
        // display window with a 45 deg chamfer toward the front face
        translate([win_c[0], win_c[1], 0]) {
            translate([-win[0]/2, -win[1]/2, z_plate_in - 1]) cube([win[0], win[1], wall + 2]);
            hull() {
                translate([-win[0]/2, -win[1]/2, z_front - win_chamfer]) cube([win[0], win[1], eps]);
                translate([-win[0]/2 - win_chamfer - 0.5, -win[1]/2 - win_chamfer - 0.5, z_front + 0.5])
                    cube([win[0] + 2*win_chamfer + 1, win[1] + 2*win_chamfer + 1, eps]);
            }
        }
        // light sensor window in the front plate (the LDR pokes out past the board's right edge)
        translate([ldr[0], ldr[1], z_plate_in - 1]) cylinder(d = 3.0, h = wall + 2);
        translate([ldr[0], ldr[1], z_front - 0.8]) cylinder(d1 = 3.0, d2 = 4.8, h = 0.8 + eps);
        shared_port_cuts();
    }
}

// part = "print": print orientation, flipped 180 deg about Y so the front face is on the bed
// part = "place": in the assembly frame
part = "print";
if (part == "print") translate([0, 0, z_front]) rotate([0, 180, 0]) front_bezel();
else front_bezel();
