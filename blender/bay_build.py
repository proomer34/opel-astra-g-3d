"""Ajan B2 ana betiği: motor bölmesi yapısı ve aksesuarları -> app/public/models/bay.glb
Çalıştır: /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/bay_build.py [-- render|render_car]
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib
import bay_lib; importlib.reload(bay_lib)
from bay_lib import *
import bay_structure, bay_electrical, bay_fluids, bay_lamps, bay_trans, bay_data
for m in (bay_structure, bay_electrical, bay_fluids, bay_lamps, bay_trans, bay_data):
    importlib.reload(m)

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

reset_scene()
col = new_collection("bay")
bay_structure.build(col)
bay_electrical.build(col)
bay_fluids.build(col)
bay_lamps.build(col)
bay_structure.build_front_panel(col)   # far gövdelerinin üstünü örter (denetim 08)
bay_trans.build(col)

# her şey 'bay' koleksiyonunda olsun
for o in list(bpy.context.scene.collection.objects):
    link(o, col)
bpy.context.view_layer.update()

path = export_glb(col, "bay.glb")
write_manifest(col, "bay.json")
data = bay_data.write(ROOT)

# tutarlılık kontrolü
names = {o.name for o in col.all_objects}
missing = [d["mesh"] for d in data if d["mesh"] not in names]
parts = sorted(n for n in names if n.startswith("part_"))
nodata = [n for n in parts if n[5:] not in {d["id"] for d in data}]
print("PARTS_IN_GLB", len(parts), "MISSING_MESH", missing)
print("PART_WITHOUT_DATA", nodata)
print("ANCHORS", len([n for n in names if n.startswith("anchor__")]), "FASTENERS", len([n for n in names if n.startswith("fastener_")]))
nv = sum(len(o.data.vertices) for o in col.all_objects if o.type == 'MESH')
print("VERTS", nv, "SIZE_MB", round(os.path.getsize(path) / 1e6, 2))

if "render" in args or "render_car" in args:
    views = {"top": (0.0, 1.40, 2.6), "front_left": (-1.4, 2.9, 1.8), "front_right": (1.4, 2.9, 1.8),
             "left_side": (-1.5, 1.30, 1.3), "front": (0.0, 2.9, 1.5)}
    pre = "agentB2"
    if "render_car" in args:
        pre = "agentB2_car"
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, "astra.glb"))
        if os.path.exists(os.path.join(MODELS, "engine.glb")):
            bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, "engine.glb"))
        for o in list(bpy.data.objects):
            if o in before: continue
            if "hood" in o.name or o.name.startswith("engine_bay"):
                o.hide_render = True
    for v in [a for a in args if a.startswith("view=")]:
        k, x, y, z = v[5:].split(",")
        views = {k: (float(x), float(y), float(z))}
    tgt = (0, 1.40, 0.60)
    for v in [a for a in args if a.startswith("target=")]:
        tgt = tuple(float(c) for c in v[7:].split(","))
    render_views(pre, target=tgt, views=views)
