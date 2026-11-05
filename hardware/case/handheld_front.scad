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
    // measured 2026-10-24: glass outline and the flex tab relief (cavity frame)
    g0 = bp(glass_off);
    gt = g0[1] + glass[1];   // glass top edge
    fr = [gt - (flex_tab[0] + flex_tab[1])/2 - flex_relief[0]/2, gt - (flex_tab[0] + flex_tab[1])/2 + flex_relief[0]/2];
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
                translate([0, 0, z_seam]) linear_extrude(z_plate_in - z_seam + 0.6) for (p = boss_pos) boss_foot2d(p);   // 2026-10-29: 0.6 into the plate (was 0.01), flared foot
                translate([0, 0, z_seam]) linear_extrude(z_plate_in - z_seam + 0.6) hh_outline2d();
            }
            // measured 2026-10-24: locating rim around the touch glass, 0.3 clearance, gap at the flex tab
            difference() {
                translate([0, 0, z_plate_in - glass_rim_h]) linear_extrude(glass_rim_h + 0.6) difference() {   // 2026-10-29: 0.6 into the plate
                    translate([g0[0] - glass_clr - glass_rim_t, g0[1] - glass_clr_y - glass_rim_t])
                        square([glass[0] + 2*(glass_clr + glass_rim_t), glass[1] + 2*(glass_clr_y + glass_rim_t)]);
                    translate([g0[0] - glass_clr, g0[1] - glass_clr_y]) square([glass[0] + 2*glass_clr, glass[1] + 2*glass_clr_y]);
                }
                box([g0[0] - flex_edge[0] - glass_clr - glass_rim_t - 1, g0[1] - flex_edge[3], z_plate_in - glass_rim_h - 1], [g0[0] + flex_edge[1], gt + flex_edge[3], z_plate_in + 1]);   // 2026-10-31: no rim on the whole left (flex) edge
            }
            // added 2026-10-24: upper half of the LDR light channel. 2026-11-05: starts ldr_ch_seam_gap/2 above the seam
            ldr_channel(z_seam + ldr_ch_seam_gap/2, z_plate_in + 0.6);   // 2026-10-29: 0.6 into the plate; 2026-11-05 seam clearance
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
        // measured 2026-10-24: front LDR window removed, the LDR sits inside the board outline on the back
        // and faces out the right end (front view), so it only gets the side slot in shared_port_cuts()
        // flex tab relief: pocket in the plate inner face so nothing touches the tab
        box([g0[0] - flex_edge[0], g0[1] - flex_edge[3], z_plate_in - 1], [g0[0] + flex_edge[1], gt + flex_edge[3], z_plate_in + flex_edge[2]]);   // 2026-10-31: full length, 4.5 in over the glass
        shared_port_cuts();
    }
}

// part = "print": print orientation, flipped 180 deg about Y so the front face is on the bed
// part = "place": in the assembly frame
part = "print";
if (part == "print") translate([0, 0, z_front]) rotate([0, 180, 0]) front_bezel();
else front_bezel();
