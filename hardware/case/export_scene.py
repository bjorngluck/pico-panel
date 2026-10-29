# Added 2026-10-24: export the assembly and the exploded view as multi-body STL, coloured GLB and 3MF for Blender/Cura.
import subprocess, trimesh, numpy as np, os, sys
C = {"front": "#d3d3d3", "back": "#008080", "shelf": "#ffa500", "gauge": "#800080", "perfboard": "#bdb76b", "cell": "#0000ff",
     "board": "#008000", "display": "#000000", "standoffs": "#ffd700", "headers": "#696969", "pico": "#006400",
     "pico_usb": "#c0c0c0", "inserts": "#daa520", "screws": "#c0c0c0", "pogo_f": "#696969", "pogo_m": "#202020",
     "pogo_wires": "#ff0000", "buttons": "#f5f5f5"}
os.makedirs("stl/scene", exist_ok=True)
for mode in ["assembly", "exploded"]:
    names = [n for n in C if not (mode == "assembly" and n == "pogo_m")]
    scene = trimesh.Scene(); parts = []
    for n in names:
        f = f"stl/scene/{mode}_{n}.stl"
        r = subprocess.run(["openscad", "-o", f, "-D", f'comp="{n}"', "-D", f"exploded={str(mode == 'exploded').lower()}", "scene.scad"], capture_output=True, text=True)
        if "WARNING" in r.stderr or "ERROR" in r.stderr or r.returncode: print(n, r.stderr[-400:]); sys.exit(1)
        m = trimesh.load(f, force="mesh")
        rgb = [int(C[n][i:i+2], 16) for i in (1, 3, 5)] + [255]
        m.visual.face_colors = rgb
        print(mode, n, "watertight" if m.is_watertight else "NOT WATERTIGHT")
        scene.add_geometry(m, node_name=n, geom_name=n); parts.append(m)
    trimesh.util.concatenate(parts).export(f"stl/{mode}.stl")
    scene.export(f"stl/{mode}.glb")
    try:
        scene.export(f"stl/{mode}.3mf"); print(mode, "3mf ok")
    except Exception as ex: print(mode, "3mf failed", ex)
