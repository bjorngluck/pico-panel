#!/bin/bash
# Renders dock_lite3 STL (and optional preview PNG). Needs openscad; xvfb-run for PNG.
# Source only: no STLs or PNGs are committed.
set -e
cd "$(dirname "$0")"
mkdir -p stl png /tmp/lraw
openscad -o stl/dock_lite3.stl dock_lite3.scad
if command -v xvfb-run >/dev/null 2>&1; then
  R() { xvfb-run -a openscad --preview -o "$1" --imgsize=${SIZE:-1200,800} --colorscheme=Tomorrow --camera=$2 -D clip_eps=0.01 "$3"; }
  SIZE=1200,800 R /tmp/lraw/lite3_3q.png 0,20,25,62,0,335,430 dock_lite3.scad
  # Cutaway at the pogo / wire path (x = -2.5)
  cat > /tmp/lraw/cut.scad <<'SCAD'
include <dock_lite3.scad>
difference() { dock(); translate([-2.5, -100, -10]) cube([100, 300, 200]); }
SCAD
  xvfb-run -a openscad --preview -o /tmp/lraw/lite3_cut.png --imgsize=1200,800 --colorscheme=Tomorrow --camera=-2.5,20,22,62,0,115,330 -D 'part="none"' /tmp/lraw/cut.scad
fi
echo "Wrote stl/dock_lite3.stl (local only; do not commit)."
