// Pico Panel case v0: handheld back shell and the cell shelf plate.
// part = "back"  : back shell. Print back face down on the bed, no supports.
// part = "shelf" : shelf plate with board standoffs. Print flat, standoffs up, no supports.
// part = "both"  : preview of both in place (not for printing).
include <params.scad>
include <lib.scad>

part = "back";

module back_shell() {
    usb_c = bx0 + (usb_brd_x + usb_pico_x)/2;
    bs = bp([bootsel_x, bootsel_y]);
    difference() {
        union() {
            // walls and back
            difference() {
                translate([0, 0, z_back]) linear_extrude(z_seam - z_back) hh_outline2d();
                translate([0, 0, z_back + wall]) cube([cav_x, cav_y, 100]);
            }
            // tongue on the inner half of the wall
            translate([0, 0, z_seam - eps]) linear_extrude(lip_h + eps) difference() {
                offset(delta = lip_w - fit_clr/2) square([cav_x, cav_y]);
                square([cav_x, cav_y]);
                for (p = boss_pos) translate(p) circle(d = boss_d + 2*fit_clr);
            }
            // below the shelf: end strips, bottom rail, top rail and top ledge around the cell pocket
            translate([0, 0, z_back + wall - eps]) linear_extrude(z_shelf_bot - z_back - wall + eps) {
                square([pocket_x0, cav_y]);
                translate([pocket_x0 + cell_pocket[0], 0]) square([cav_x - pocket_x0 - cell_pocket[0], cav_y]);
                square([cav_x, pocket_y0]);
                translate([0, pocket_y1]) square([cav_x, top_rail]);
                translate([0, cav_y - 2]) square([cav_x, 2]);
                // pillars under the two top standoffs (outside the cell pocket)
                for (h = brd_holes) if (h[1] > pocket_y1) translate(h) circle(d = stand_d);
                // BOOTSEL pin tube
                translate(bs) circle(d = bootsel_tube_d);
            }
            // seam boss columns, clipped to the outline
            intersection() {
                for (p = boss_pos) translate([p[0], p[1], z_back]) cylinder(d = boss_d, h = z_seam - z_back);
                translate([0, 0, z_back]) linear_extrude(z_seam - z_back) hh_outline2d();
            }
            // chin block carrying the pogo socket and magnets, 45 deg underside
            translate([blk_x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(blk_x1 - blk_x0)
                polygon([[-eps, z_shelf_bot], [pocket_y0, z_shelf_bot],
                         [blk_d, z_shelf_bot + blk_d - pocket_y0], [blk_d, blk_z_top], [-eps, blk_z_top]]);
            // paperclip sleeves for KEY1 and RESET, clipped below the seam
            intersection() {
                union() for (x = [bx0 + key_x, bx0 + rst_x]) pin_sleeve(x);
                box([-10, -1, z_shelf_top + 1], [cav_x + 10, 20, z_seam]);
            }
        }
        // counterbores and clearance holes for the seam screws
        for (p = boss_pos) translate([p[0], p[1], 0]) {
            translate([0, 0, z_back - 1]) cylinder(d = screw_head_d, h = (z_seam - screw_grip) - z_back + 1);
            translate([0, 0, z_back - 1]) cylinder(d = screw_clear, h = z_seam - z_back + lip_h + 2);
        }
        // void sticker recess over the bottom left seam screw
        translate([boss_pos[0][0], boss_pos[0][1], z_back - 1]) cylinder(d = sticker_d, h = 1 + sticker_depth);
        // Pico USB: open notch from below the receptacle up to the seam (lets the board drop in)
        box([usb_c - 4.5, cav_y - 1, pico_usb_z - 2.0], [usb_c + 4.5, cav_y + wall + 1, z_seam + lip_h + 1]);
        // void sticker recess on the top face over the Pico USB (lower part of the notch)
        box([usb_c - 7.5, cav_y + wall - sticker_depth, pico_usb_z - 4.5], [usb_c + 7.5, cav_y + wall + 1, pico_usb_z + 3.5]);
        shared_port_cuts();
        // BOOTSEL pinhole and its sticker recess
        translate([bs[0], bs[1], z_back - 1]) cylinder(d = bootsel_pin_d, h = z_shelf_bot - z_back + 2);
        translate([bs[0] - bootsel_sticker[0]/2, bs[1] - bootsel_sticker[1]/2, z_back - 1])
            cube([bootsel_sticker[0], bootsel_sticker[1], 1 + sticker_depth]);
        // vents in the back wall, above the Pico area, outside the cell pocket
        for (x = [vent_x0 : vent_pitch : vent_x1])
            translate([x - vent_w/2, vent_y0, z_back - 1]) cube([vent_w, vent_y1 - vent_y0, wall + 2]);
        // pogo socket (female) recess, mount pilots and wire slot
        box([pogo_x - (pogo_len + 2*pogo_clr)/2, -wall - 1, z_pogo - (pogo_body_w + 2*pogo_clr)/2],
            [pogo_x + (pogo_len + 2*pogo_clr)/2, -wall + pogo_f_recess + pogo_f_depth, z_pogo + (pogo_body_w + 2*pogo_clr)/2]);
        for (s = [-1, 1]) translate([pogo_x + s*pogo_hole_dx/2, -wall + pogo_f_recess + pogo_f_depth + pogo_pilot_depth/2 - eps, z_pogo])
            rotate([90, 0, 0]) cylinder(d = pogo_pilot_d, h = pogo_pilot_depth, center = true);
        box([pogo_x - pogo_span/2 - 1, -wall + 1, z_pogo - 1.25], [pogo_x + pogo_span/2 + 1, blk_d + 1, z_pogo + 1.25]);
        // alignment magnet pockets (open on the bottom face, glue the magnets)
        for (s = [-1, 1]) translate([pogo_x + s*mag_dx, -wall + (mag_t + mag_clr_t - 1)/2, z_pogo])
            teardrop_y(mag_d + mag_clr_d, mag_t + mag_clr_t + 1);
        // dock key chamfer on the back-bottom edge
        translate([-wall_end - 1, 0, 0]) rotate([90, 0, 90]) linear_extrude(hh_w + 2)
            polygon([[-wall - 5, z_back + key_c + 5], [-wall - 5, z_back - 5], [-wall + key_c + 5, z_back - 5]]);
    }
}

module shelf_plate() {
    bs = bp([bootsel_x, bootsel_y]);
    difference() {
        union() {
            translate([fit_clr, fit_clr, z_shelf_bot]) cube([cav_x - 2*fit_clr, cav_y - 2*fit_clr, shelf_t]);
            // board standoffs with locating pins
            for (h = brd_holes) translate([h[0], h[1], z_shelf_top - eps]) {
                cylinder(d = stand_d, h = z_pcb_back - z_shelf_top + eps);
                if (board_fix == "pin")
                    cylinder(d1 = stand_pin_d, d2 = stand_pin_d - 0.6, h = z_pcb_back - z_shelf_top + stand_pin_h);
            }
            // stiffening ribs across the cell pocket span
            difference() {
                for (y = rib_y) translate([pocket_x0 + 4, y - rib_t/2, z_shelf_top - eps]) cube([cell_pocket[0] - 8, rib_t, rib_h]);
                for (b = [max_bay, aux_bay]) translate([b[0] - fence_t - 1, b[1] - fence_t - 1, z_shelf_top - 1])
                    cube([b[2] + 2*fence_t + 2, b[3] + 2*fence_t + 2, rib_h + 2]);
            }
            // low fences for the fuel gauge bay and the reverse-block bay (1N5822 now, LM66100 in v1)
            for (b = [max_bay, aux_bay]) translate([0, 0, z_shelf_top - eps]) linear_extrude(fence_h) difference() {
                translate([b[0] - fence_t, b[1] - fence_t]) square([b[2] + 2*fence_t, b[3] + 2*fence_t]);
                translate([b[0], b[1]]) square([b[2], b[3]]);
                // open ends for the leads
                translate([b[0] + 3, b[1] - 5]) square([b[2] - 6, b[3] + 10]);
            }
        }
        // notches around the seam bosses
        for (p = boss_pos) translate([p[0], p[1], z_shelf_bot - 1]) cylinder(d = boss_d + 2*fit_clr, h = shelf_t + fence_h + 2);
        // notch around the chin block underside
        box([blk_x0 - fit_clr, -1, z_shelf_bot - 1], [blk_x1 + fit_clr, pocket_y0 + shelf_t + 0.3, z_shelf_top + fence_h + 1]);
        // BOOTSEL pin passes through
        translate([bs[0], bs[1], z_shelf_bot - 1]) cylinder(d = 2.2, h = shelf_t + 2);
        // vents above the top region
        for (x = [vent_x0 : vent_pitch : vent_x1])
            translate([x - vent_w/2, vent_y0, z_shelf_bot - 1]) cube([vent_w, vent_y1 - vent_y0, shelf_t + 2]);
        // cell lead slot
        translate([lead_slot[0], lead_slot[1], z_shelf_bot - 1]) cube([lead_slot[2], lead_slot[3], shelf_t + 2]);
        // optional insert holes in the standoffs
        if (board_fix == "insert")
            for (h = brd_holes) translate([h[0], h[1], z_pcb_back - insert_hole_depth]) cylinder(d = insert_hole, h = insert_hole_depth + 1);
    }
}

if (part == "back") translate([0, 0, -z_back]) back_shell();
else if (part == "shelf") translate([0, 0, -z_shelf_bot]) shelf_plate();
else { back_shell(); color("orange") shelf_plate(); }
