# Section PNGs from the finished STLs (run after render.sh exports them): pogo mounts and seam boss feet.
import os
import trimesh, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def sl(f, o, n):
    m = trimesh.load(f)
    p2, T = m.section(plane_origin=o, plane_normal=n).to_2D()
    out = []
    for p in p2.polygons_full:
        x, y = p.exterior.xy
        ext = trimesh.transform_points(np.c_[x, y, np.zeros(len(x))], T)
        holes = [trimesh.transform_points(np.c_[h.xy[0], h.xy[1], np.zeros(len(h.xy[0]))], T) for h in p.interiors]
        out.append((ext, holes))
    return out

def fill(ax, polys, i, j):
    for ext, holes in polys:
        ax.fill(ext[:, i], ext[:, j], color='#2a7f80')
        for h in holes: ax.fill(h[:, i], h[:, j], 'w')

fig, axs = plt.subplots(2, 1, figsize=(9, 11), gridspec_kw={'height_ratios': [1, 1.6]})
fill(axs[0], sl('stl/handheld_back.stl', [0, 0, 17.6], [0, 0, 1]), 0, 1)
axs[0].set_xlim(28, 64); axs[0].set_ylim(-3, 5)
axs[0].set_title('Handheld, plan section along the pogo axis. Outer face y=-2 (bottom).\nBody window 20.5 wide, 1.2 deep (glue land), then 26.2 wide tunnel for the ears and wires', fontsize=9)
fill(axs[1], sl('stl/dock.stl', [-2.5, 0, 0], [1, 0, 0]), 1, 2)
axs[1].set_xlim(-12, 12); axs[1].set_ylim(0, 26)
axs[1].set_title('Dock, section through the pogo axis (dock is tilted). The slanted gap is the glue-in tunnel', fontsize=9)
for a in axs: a.set_aspect('equal'); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig('png/fit2_pogo_section.png', dpi=70); plt.close()

fig, axs = plt.subplots(1, 3, figsize=(15, 6))
for ax, f, xl, yl, t in [(axs[0], os.environ.get('OLD_BACK_STL', 'stl/handheld_back.stl'), (86, 102), (-3, 20), 'OLD (round 5) back, z=15 slice'),
                         (axs[1], 'stl/handheld_back.stl', (86, 102), (-3, 20), 'NEW back, z=15: flared foot'),
                         (axs[2], 'stl/handheld_back.stl', (86, 102), (58, 80), 'NEW back, z=15, top right boss')]:
    try: fill(ax, sl(f, [0, 0, 15], [0, 0, 1]), 0, 1)
    except Exception as e: ax.text(0.1, 0.5, 'old STL not available')
    ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_aspect('equal'); ax.set_title(t)
plt.tight_layout(); plt.savefig('png/fit2_boss_section.png', dpi=70)
