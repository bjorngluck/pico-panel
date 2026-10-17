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

// sleeve guiding a paperclip toward a side button, profile is 45 deg on both faces
module pin_sleeve(x) {
    translate([x - sleeve_w/2, 0, 0]) rotate([90, 0, 90]) linear_extrude(sleeve_w)
        polygon([[-eps, btn_z - sleeve_h/2 - sleeve_len], [sleeve_len, btn_z - sleeve_h/2],
                 [sleeve_len, btn_z + sleeve_h/2], [-eps, btn_z + sleeve_h/2 + sleeve_len]]);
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
    // audio jack
    translate([bx0 + jack_x, cav_y + wall/2, jack_z]) teardrop_y(jack_d, wall + 3);
    // light sensor, side window in the right end wall
    box([cav_x - 1, by0 + ldr_y - 3, ldr_z - 2], [cav_x + wall_end + 1, by0 + ldr_y + 3, ldr_z + 2]);
    // KEY1 and RESET paperclip holes through the bottom wall
    for (x = [bx0 + key_x, bx0 + rst_x])
        translate([x, (sleeve_len - wall)/2, btn_z]) teardrop_y(pin_hole_d, sleeve_len + wall + 2);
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
