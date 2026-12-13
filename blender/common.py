"""Ortak Blender yardımcıları — TÜM alt sistem betikleri bunu kullanır.

Koordinat sistemi (Blender, metre):
  +X = aracın SAĞI (yolcu tarafı, sol direksiyonlu araçta), -X = SOL (sürücü)
  +Y = İLERİ (ön), -Y = geri
  +Z = yukarı, Z=0 zemin
  Orijin: dingil mesafesinin ortası, zemin seviyesi.
  Ön aks y=+1.3055, arka aks y=-1.3055. Tekerlek merkezi z=0.3075.

glTF'e aktarımda (+Y up) three.js koordinatı: (x, z, -y).

Kullanım (alt sistem betiğinde):
    import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from common import *
    reset_scene()
    col = new_collection("engine")
    ...
    export_glb(col, "engine.glb")
"""
import bpy, bmesh, math, os, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
MODELS = os.path.join(ROOT, "app", "public", "models")
RENDERS = os.path.join(ROOT, "work", "renders")

# --- Araç sabitleri (docs/03-kaynaklar.md) ---
LENGTH, WIDTH, HEIGHT = 4.288, 1.709, 1.465
WHEELBASE = 2.611
TRACK_F, TRACK_R = 1.464, 1.452
AXLE_F_Y, AXLE_R_Y = WHEELBASE / 2, -WHEELBASE / 2
WHEEL_R = 0.3075
HOOD_HINGE = Vector((0.0, 1.000, 0.945))   # body-v2 (09.10)

# ---------------------------------------------------------------- sahne
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()


def new_collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# ---------------------------------------------------------------- malzemeler
# Ortak malzeme paleti: aynı isim = aynı görünüm, tüm GLB'lerde.
PALETTE = {
    "paint_4AU":      ((0.24, 0.31, 0.44), 0.6, 0.33),    # gümüş-mavi metalik, foto 4606/4609 ölçümü
    "black_plastic":  ((0.035, 0.035, 0.038), 0.0, 0.65),
    "grey_plastic":   ((0.18, 0.18, 0.19), 0.0, 0.6),
    "textured_black": ((0.05, 0.05, 0.055), 0.0, 0.85),
    "rubber":         ((0.025, 0.025, 0.025), 0.0, 0.9),
    "aluminium":      ((0.62, 0.63, 0.64), 0.9, 0.45),
    "cast_alu":       ((0.52, 0.52, 0.50), 0.8, 0.6),
    "cast_iron":      ((0.22, 0.21, 0.20), 0.7, 0.7),
    "steel":          ((0.55, 0.56, 0.58), 0.95, 0.35),
    "chrome":         ((0.85, 0.86, 0.88), 1.0, 0.08),
    "copper":         ((0.72, 0.42, 0.22), 1.0, 0.35),
    "yellow_cap":     ((0.95, 0.75, 0.05), 0.0, 0.45),
    "translucent_white": ((0.92, 0.90, 0.82), 0.0, 0.3),   # rezervuarlar (alpha ayrı)
    "glass":          ((0.04, 0.05, 0.06), 0.2, 0.05),
    "lens_clear":     ((0.85, 0.88, 0.9), 0.0, 0.05),
    "lens_red":       ((0.6, 0.02, 0.02), 0.0, 0.1),
    "lens_amber":     ((0.95, 0.45, 0.02), 0.0, 0.1),
    "reflector":      ((0.9, 0.9, 0.9), 1.0, 0.1),
    "battery_case":   ((0.06, 0.06, 0.065), 0.0, 0.5),
    "label_red":      ((0.75, 0.05, 0.05), 0.0, 0.5),
    "wire_red":       ((0.7, 0.05, 0.04), 0.0, 0.5),
    "wire_black":     ((0.03, 0.03, 0.03), 0.0, 0.5),
    "wire_brown":     ((0.30, 0.17, 0.08), 0.0, 0.5),
    "hose_black":     ((0.04, 0.04, 0.04), 0.0, 0.75),
    "pcb_green":      ((0.05, 0.25, 0.08), 0.0, 0.6),
    "solder":         ((0.75, 0.76, 0.78), 1.0, 0.3),
    "dash_grey":      ((0.11, 0.11, 0.12), 0.0, 0.7),
    "fabric_grey":    ((0.20, 0.21, 0.23), 0.0, 0.95),
    "leather_black":  ((0.03, 0.03, 0.03), 0.0, 0.55),
    "display_lcd":    ((0.02, 0.03, 0.02), 0.0, 0.2),
    "emissive_amber": ((1.0, 0.55, 0.1), 0.0, 0.4),
    "emissive_red":   ((1.0, 0.1, 0.05), 0.0, 0.4),
    "emissive_green": ((0.2, 1.0, 0.3), 0.0, 0.4),
    "bay_dark":       ((0.07, 0.07, 0.08), 0.3, 0.75),
}
_MATS = {}
TRANSLUCENT = {"translucent_white": 0.55, "glass": 0.75, "lens_clear": 0.35}


def M(name):
    """Paletten malzeme getir (yoksa oluştur)."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    rgb, metal, rough = PALETTE.get(name, ((0.5, 0.5, 0.5), 0.0, 0.5))
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if name.startswith("emissive_"):
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = 0.0   # web tarafı yakar
    if name in TRANSLUCENT:
        b.inputs["Alpha"].default_value = TRANSLUCENT[name]
        m.surface_render_method = 'BLENDED'
    _MATS[name] = m
    return m


def set_mat(obj, name):
    obj.data.materials.clear()
    obj.data.materials.append(M(name))
    return obj


# ---------------------------------------------------------------- primitifler
def _finish(obj, name, mat, col, smooth=True):
    obj.name = name
    if obj.data:
        obj.data.name = name
    if mat:
        set_mat(obj, mat)
    if smooth and obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True
    if col:
        link(obj, col)
    return obj


def box(name, size, loc, mat=None, col=None, rot=(0, 0, 0), bevel=0.0):
    """size=(sx,sy,sz) tam boyut; loc=merkez."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        mod = o.modifiers.new("bev", 'BEVEL'); mod.width = bevel; mod.segments = 3
        bpy.ops.object.modifier_apply(modifier="bev")
    return _finish(o, name, mat, col, smooth=bevel > 0)


def cyl(name, r, depth, loc, mat=None, col=None, rot=(0, 0, 0), verts=32, bevel=0.0):
    """Varsayılan eksen Z. rot ile çevir (ör. X ekseni için rot=(0, pi/2, 0))."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    if bevel > 0:
        mod = o.modifiers.new("bev", 'BEVEL'); mod.width = bevel; mod.segments = 2
        bpy.ops.object.modifier_apply(modifier="bev")
    return _finish(o, name, mat, col)


def cyl_between(name, p0, p1, r, mat=None, col=None, verts=24):
    """İki nokta arasında silindir (cıvata, çubuk, boru düz parçası)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    o = cyl(name, r, d.length, (p0 + p1) / 2, mat, col, verts=verts)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    return o


def sphere(name, r, loc, mat=None, col=None, segs=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=segs, ring_count=segs // 2)
    return _finish(bpy.context.active_object, name, mat, col)


def tube(name, points, r, mat="hose_black", col=None, res=8, smooth_path=True):
    """Noktalar boyunca boru/hortum/kablo (mesh'e çevrilir).
    points: [(x,y,z), ...] Blender koordinatı."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER' if smooth_path else 'POLY')
    if smooth_path:
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    else:
        sp.points.add(len(points) - 1)
        for pt, p in zip(sp.points, points):
            pt.co = (*p, 1)
    cu.bevel_depth = r; cu.bevel_resolution = max(1, res // 4); cu.resolution_u = 8
    cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    for ob in bpy.context.selected_objects: ob.select_set(False)
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object
    return _finish(o, name, mat, col)


def join(name, objs, col=None):
    """Birden çok mesh'i tek parça yap (bir 'part_' mesh'i birden fazla malzeme taşıyabilir)."""
    for ob in bpy.context.selected_objects: ob.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name; o.data.name = name
    if col: link(o, col)
    return o


def group(name, children, col=None, pivot=(0, 0, 0)):
    """Boş (empty) altında grupla. Animasyonlu parçalar (kapı, kaput, düğme) için pivot = dönme noktası."""
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    e.location = pivot
    (col or bpy.context.scene.collection).objects.link(e)
    bpy.context.view_layer.update()
    for c in children:
        mw = c.matrix_world.copy()
        c.parent = e
        c.matrix_world = mw
    return e


def anchor(part_id, port, loc, col=None):
    """Akış/sinyal yolları için bağlantı noktası. İsim: anchor__<part_id>__<port>"""
    e = bpy.data.objects.new(f"anchor__{part_id}__{port}", None)
    e.empty_display_size = 0.01
    e.location = loc
    (col or bpy.context.scene.collection).objects.link(e)
    return e


def bolt(name, loc, axis=(0, 0, 1), d=0.008, head=0.013, length=0.02, col=None):
    """Görünür cıvata başı (altıgen). Söküm animasyonunda yanacak: isim 'fastener_<part>_<n>'."""
    axis = Vector(axis).normalized()
    o = cyl(name, head / 2, head * 0.55, Vector(loc) + axis * head * 0.27, "steel", col, verts=6)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = axis.to_track_quat('Z', 'Y')
    return o


# ---------------------------------------------------------------- dışa aktarma / render
def export_glb(col, filename):
    os.makedirs(MODELS, exist_ok=True)
    for ob in bpy.context.selected_objects: ob.select_set(False)
    names = []
    for o in col.all_objects:
        o.select_set(True); names.append(o.name)
    path = os.path.join(MODELS, filename)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_yup=True, export_apply=True, export_extras=True)
    print(f"EXPORTED {path} objects={len(names)}")
    return path


def render_views(prefix, target=(0, 1.3, 0.7), views=None, res=(900, 560), extra_glbs=()):
    """Kontrol renderları: work/renders/<prefix>_<view>.png (+ birleşik sayfa)."""
    os.makedirs(RENDERS, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.57, 0.6, 1); sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3; sun.rotation_euler = (0.6, 0.2, 0.9); sc.collection.objects.link(sun)
    for g in extra_glbs:
        bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, g))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam)
    sc.camera = cam
    views = views or {"top": (0.01, 1.3, 3.0), "front_left": (-1.6, 3.2, 1.9), "front_right": (1.6, 3.2, 1.9)}
    t = Vector(target); out = []
    for n, pos in views.items():
        cam.location = pos
        cam.rotation_euler = (t - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = 35
        sc.render.filepath = os.path.join(RENDERS, f"{prefix}_{n}.png")
        bpy.ops.render.render(write_still=True); out.append(sc.render.filepath)
    return out


def write_manifest(col, filename):
    """GLB'deki nesne isimlerini ve dünya konumlarını JSON'a yaz (diğer ajanlar/web için)."""
    data = {}
    for o in col.all_objects:
        mw = o.matrix_world
        if o.type == 'MESH' and len(o.data.vertices):
            ws = [mw @ v.co for v in o.data.vertices]
            mn = [round(min(p[i] for p in ws), 4) for i in range(3)]
            mx = [round(max(p[i] for p in ws), 4) for i in range(3)]
            data[o.name] = {"type": "mesh", "min": mn, "max": mx}
        else:
            data[o.name] = {"type": o.type.lower(), "loc": [round(v, 4) for v in mw.translation]}
    p = os.path.join(ROOT, "data", "manifest", filename)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, ensure_ascii=False)
    print("MANIFEST", p, len(data))
