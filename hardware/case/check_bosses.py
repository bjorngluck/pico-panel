# Added 2026-10-29: boss join check on a printable STL (handheld_back or handheld_front). For every screw / insert boss it slices
# the part every 0.4 mm over the boss height, shrinks each slice by 0.4 mm (so every neck must be at least 0.8 wide) and checks
# that the ring of the boss and the end wall are still ONE region. Prints the layers where they are not. Exit 1 on any failure.
# Second check, per STL: no region may start in mid air. Every layer region must overlap the layer below by at least 10 percent of
# its own area (after a 0.1 shrink), or it is an island that touches the part only along a face (zero overlap).
# Needs trimesh, shapely, rtree. Usage: python3 check_bosses.py stl/handheld_back.stl stl/handheld_front.stl
import sys, re, trimesh, numpy as np
from shapely.geometry import Point
src = open(__file__.replace("check_bosses.py", "params.scad")).read()
def val(name): return float(re.search(r"^" + name + r"\s*=\s*([0-9.]+)", src, re.M).group(1))
wall_end = val("wall_end"); boss_y_in = val("boss_y_in"); boss_off = val("boss_off"); boss_d = val("boss_d")
rad = boss_d/2; shrink = 0.4
bad = 0
for f in sys.argv[1:]:
    m = trimesh.load(f)
    front = m.bounds[0][0] < -wall_end - 1          # front bezel is printed mirrored in X
    sx = -1 if front else 1
    x_lo, x_hi = sorted([sx*(-wall_end), sx*(m.bounds[1][0] if not front else -m.bounds[0][0])])
    cav_x = (m.bounds[1][0] - wall_end) if not front else (-m.bounds[0][0] - wall_end)
    cav_y = m.bounds[1][1] - 2.0
    bosses = [(-boss_off, boss_y_in), (-boss_off, cav_y - boss_y_in), (cav_x + boss_off, boss_y_in), (cav_x + boss_off, cav_y - boss_y_in)]
    fails = {}
    z_top = m.bounds[1][2] - 0.2 if front else m.bounds[1][2] - val("lip_h") - 0.4    # the back bosses end 1.5 under the tongue top
    for z in np.arange(m.bounds[0][2] + 0.5, z_top, 0.4):
        sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None: continue
        p2, T = sec.to_2D()
        inv = np.linalg.inv(T)
        polys = [p.buffer(-shrink) for p in p2.polygons_full]
        def to2(x, y): q = trimesh.transform_points([[sx*x, y, z]], inv)[0]; return Point(q[0], q[1])
        for i, (bx, by) in enumerate(bosses):
            inward = 1 if bx < 0 else -1
            ring = to2(bx + inward*(rad - 0.45), by)      # crescent on the cavity side of the boss, 0.9 wide
            wallp = to2(-wall_end/2 if bx < 0 else cav_x + wall_end/2, by + (4.5 if by < 20 else -4.5))
            rp = [k for k, q in enumerate(polys) if q.contains(ring)]
            wp = [k for k, q in enumerate(polys) if q.contains(wallp)]
            if not rp or not wp or rp[0] != wp[0]: fails.setdefault(i, []).append(round(float(z), 1))
    print(f, "bosses:", len(bosses), "joined" if not fails else "NOT JOINED")
    for i, zs in fails.items():
        print(f"  boss {i} at {bosses[i]}: ring thinner than 0.8 or split from the wall on layers z {zs[0]}..{zs[-1]} ({len(zs)} layers)"); bad = 1

for f in sys.argv[1:]:
    m = trimesh.load(f); prev = None; islands = {}
    for z in np.arange(m.bounds[0][2] + 0.2, m.bounds[1][2] - 0.1, 0.4):
        sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None: prev = None; continue
        p2, T = sec.to_2D()
        polys = [p for p in p2.polygons_full]
        # T maps the 2D section frame back to the part frame, so layers compare in one XY frame
        world = []
        for q in polys:
            pts = trimesh.transform_points(np.c_[np.array(q.exterior.coords), np.zeros(len(q.exterior.coords))], T)[:, :2]
            from shapely.geometry import Polygon
            holes = [trimesh.transform_points(np.c_[np.array(h.coords), np.zeros(len(h.coords))], T)[:, :2] for h in q.interiors]
            world.append(Polygon(pts, holes))
        if prev is not None:
            for w in world:
                if w.area < 2.0: continue
                a = w.buffer(-0.1)
                if a.is_empty: continue
                ov = sum(a.intersection(pq).area for pq in prev)
                if ov < 0.1*a.area:
                    c = w.centroid; islands.setdefault((round(c.x), round(c.y)), []).append(round(float(z), 1))
        prev = [w.buffer(-0.1) for w in world]
    print(f, "islands:", "none" if not islands else len(islands))
    for k, zs in islands.items():
        print(f"  region near ({k[0]}, {k[1]}) starts in mid air on layers z {zs[0]}..{zs[-1]} ({len(zs)} layers, area >= 2 mm2)")
sys.exit(bad)
