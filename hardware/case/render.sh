#!/bin/sh
# Render every printable part to STL and a PNG preview. Needs openscad (and xvfb-run on a headless box).
# Updated 2026-10-24: all PNGs 1200x900, production back shell, review views, exploded view.
# Updated 2026-10-26: push button plungers (handheld_buttons.stl) and their close ups.
set -e
cd "$(dirname "$0")"
mkdir -p stl png
X="xvfb-run -a"
command -v xvfb-run >/dev/null 2>&1 || X=""
S=1200,900
run() { # name file defines camera
    openscad -o "stl/$1.stl" $3 "$2"
    $X openscad --render -o "png/$1.png" --imgsize=$S --colorscheme=Tomorrow --camera=$4 --viewall --autocenter $3 "$2"
}
run handheld_front   handheld_front.scad ""                  0,0,0,35,0,25,0
run handheld_back    handheld_back.scad  "-D part=\"back\""  0,0,0,40,0,210,0
run handheld_back_production handheld_back.scad "-D part=\"back\" -D bench_build=false" 0,0,0,40,0,210,0
run handheld_shelf   handheld_back.scad  "-D part=\"shelf\"" 0,0,0,40,0,25,0
run dock             dock.scad           "-D part=\"dock\""  0,0,0,60,0,35,0
run dock_cover       dock.scad           "-D part=\"cover\"" 0,0,0,40,0,25,0
run fit_coupon       fit_coupon.scad     ""                  0,0,0,55,0,25,0
run handheld_buttons handheld_back.scad  "-D part=\"buttons\"" 0,0,0,40,0,25,0
# previews (not print files)
P="$X openscad --preview --imgsize=$S --colorscheme=Tomorrow"
$P -o png/assembly_section.png --camera=60,38,-9,90,0,270,170 -D section=true -D cut_x=60 assembly.scad
$P -o png/dock_with_handheld.png --camera=0,10,30,65,0,210,330 -D 'part="preview"' dock.scad
$P -o png/review_1_handheld_front.png --camera=48.5,38,0,30,0,15,260 assembly.scad
$P -o png/review_2_handheld_back_open.png --camera=48.5,38,-10,25,0,10,240 -D show_bezel=false -D show_board=false -D show_shelf=false assembly.scad
$P -o png/review_3_handheld_open_board.png --camera=48.5,38,-10,25,0,10,240 -D show_bezel=false assembly.scad
$P -o png/review_4_handheld_back_face.png --camera=48.5,38,0,145,0,200,260 assembly.scad
$P -o png/review_5_dock_with_handheld.png --camera=0,10,30,65,0,210,330 -D 'part="preview"' dock.scad
$P -o png/review_6_exploded.png --camera=46,0,30,62,0,20,400 exploded.scad
$P -o png/review_7_section.png --camera=0,0,0,90,0,270,0 --viewall --autocenter -D section=true -D cut_x=60 assembly.scad
# 2026-10-24: pogo pocket close up, back shell chin seen from below (bottom face), plus the coupon wall
$X openscad --render -o png/pogo_pocket_closeup.png --imgsize=$S --colorscheme=Tomorrow --camera=46,-2,17.6,70,0,0,75 -D 'part="back"' handheld_back.scad
$X openscad --render -o png/pogo_pocket_coupon.png --imgsize=$S --colorscheme=Tomorrow --camera=12,15,5,70,0,0,70 fit_coupon.scad
# 2026-10-24: straight-on front view (ortho), checks the window is centred left to right
$P -o png/front_view_ortho.png --projection=o --camera=0,0,0,0,0,0,0 --viewall --autocenter assembly.scad
# 2026-10-24: LDR light channel close ups: lower half in the back shell with the board fitted, and the upper half on the bezel
$P -o png/ldr_channel_section.png --projection=o --camera=92,0,-3,90,0,180,60 ldr_closeup.scad
# 2026-10-24 round 3: gauge bay and chin perfboard pocket, plus the top edge ports (SD 3.5 tall, jack 7.5 with chamfer)
$P -o png/r3_shelf_electronics.png --camera=48,30,-14,40,0,15,170 shelf_closeup.scad
$X openscad --render --imgsize=$S --colorscheme=Tomorrow -o png/r3_perfboard_pocket_section.png --projection=o --camera=79.5,0,-12,90,0,0,80 -D 'view="pb_section"' shelf_closeup.scad
$X openscad --render --imgsize=$S --colorscheme=Tomorrow -o png/r3_gauge_bay_section.png --projection=o --camera=39.5,0,-11,90,0,0,95 -D 'view="gauge_section"' shelf_closeup.scad
$P -o png/r3_top_edge_ports.png --camera=48.5,330,-3,48.5,77,-3 assembly.scad
# 2026-10-24 round 5: simple pogo mount, outside (flush M2 heads) and inside (nut traps, wire exit), handheld and dock
mkdir -p stl/closeup
rm -f stl/closeup/*.stl
for c in hh_out hh_in dk_out dk_in hh_pogo dk_pogo wires screws nuts; do
    openscad -o stl/closeup/$c.stl -D "comp=\"$c\"" pogo_closeup.scad
done
$P -o png/r5_pogo_outside.png --camera=0,0,-4,78,0,-6,190 -D 'view="outside"' pogo_closeup.scad
$P -o png/r5_pogo_inside.png --camera=0,4,-4,62,0,180,190 -D 'view="inside"' pogo_closeup.scad
# 2026-10-26: push buttons. Section through KEY1 and RESET (cross section at the button centre: Z across, Y up), bottom edge from below
$P -o png/btn_section_key1.png --projection=o --camera=0,0,0,0,0,0,0 --viewall --autocenter -D 'view="section"' -D btn=0 buttons_closeup.scad
$P -o png/btn_section_reset.png --projection=o --camera=0,0,0,0,0,0,0 --viewall --autocenter -D 'view="section"' -D btn=1 buttons_closeup.scad
$P -o png/btn_bottom_edge.png --camera=66,-2,-6,100,0,0,75 -D 'view="outside"' buttons_closeup.scad
$P -o png/btn_dock_relief.png --camera=0,10,30,40,0,200,170 -D 'part="dock"' dock.scad
