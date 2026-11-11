// preview only: dock_lite2 (or original) with a dummy pogo and cable laid in
use_orig = false;
cable_z = 2.9;
include <dock_lite3.scad>
module cab(path, z) { for (i=[0:len(path)-2]) hull() { for (q=[path[i],path[i+1]]) translate([q[0],q[1],z]) sphere(d=cable_d,$fn=16); } }
module pogo_asm() {
    color("goldenrod") place() translate(pogo_d) mirror([0,1,0]) translate([0,-pogo_m_face,0]) rotate([-90,0,0]) {
        pogo_dummy();
        pogo_wires(pw_d - pogo_f_depth + 1);
    }
}
module cab_all() {
    color("crimson") {
        { cab(path_front, cable_z); cab(path_clamp, cable_z); cab([[0,y_end],[0,y_end+30]], cable_z); }
    }
}
if (part == "none") {
    dock();
    pogo_asm();
    cab_all();
}
