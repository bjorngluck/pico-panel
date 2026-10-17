#!/bin/sh
# Render every printable part to STL and a PNG preview. Needs openscad (and xvfb-run on a headless box).
set -e
cd "$(dirname "$0")"
mkdir -p stl png
X="xvfb-run -a"
command -v xvfb-run >/dev/null 2>&1 || X=""
run() { # name file defines camera
    openscad -o "stl/$1.stl" $3 "$2"
    $X openscad --render -o "png/$1.png" --imgsize=1200,900 --colorscheme=Tomorrow --camera=$4 --viewall --autocenter $3 "$2"
}
run handheld_front   handheld_front.scad ""                  0,0,0,35,0,25,0
run handheld_back    handheld_back.scad  "-D part=\"back\""  0,0,0,40,0,210,0
run handheld_shelf   handheld_back.scad  "-D part=\"shelf\"" 0,0,0,40,0,25,0
run dock             dock.scad           "-D part=\"dock\""  0,0,0,60,0,35,0
run dock_cover       dock.scad           "-D part=\"cover\"" 0,0,0,40,0,25,0
run fit_coupon       fit_coupon.scad     ""                  0,0,0,55,0,25,0
# previews (not print files)
$X openscad --preview -o png/assembly_section.png --imgsize=1400,900 --camera=60,38,-9,90,0,270,150 -D section=true -D cut_x=60 assembly.scad
$X openscad --preview -o png/dock_with_handheld.png --imgsize=1200,900 --camera=0,10,30,65,0,210,330 -D 'part="preview"' dock.scad
