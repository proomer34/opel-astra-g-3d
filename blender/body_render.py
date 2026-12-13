"""Ajan A kontrol renderları: work/renders/agentA_*.png
Kullanım: Blender --background blender/astra.blend --python blender/body_render.py -- [eevee] [shot,...]
"""
import bpy, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'work', 'renders')

SHOTS = {
    'closed_fl': ((-4.4, 4.6, 2.0), (0, 0.3, 0.65), 35, {}),
    'closed_rr': ((3.9, -4.9, 2.0), (0, -0.4, 0.7), 35, {}),
    'side_left': ((-7.5, 0, 0.9), (0, 0, 0.72), 40, {}),
    'front': ((0.0, 6.5, 0.95), (0, 1.5, 0.7), 40, {}),
    'rear': ((0.0, -6.5, 1.0), (0, -1.5, 0.8), 40, {}),
    'doors_open': ((-4.0, 3.6, 2.6), (0, 0.0, 0.7), 32, {'door_fl': 1, 'door_rl': 1, 'door_fr': 1, 'door_rr': 1, 'hood': 1}),
    'doors_open_r': ((4.2, -2.5, 2.2), (0, -0.2, 0.7), 32, {'door_fl': 1, 'door_rl': 1, 'door_fr': 1, 'door_rr': 1, 'fuel_flap': 1}),
    'tailgate_open': ((2.8, -5.2, 2.1), (0, -1.6, 0.9), 35, {'tailgate': 1}),
    'hood_seams': ((1.3, 3.4, 1.55), (0.35, 1.55, 0.78), 35, {}),
    'hood_open': ((1.6, 3.9, 2.0), (0, 1.3, 0.8), 35, {'hood': 1}),
    'top': ((0.0, 0.0, 7.5), (0, 0.0, 0.5), 40, {}),
    'handle_rr': ((1.9, -1.2, 1.1), (0.8, -0.6, 0.8), 40, {}),
    'bumper_fl': ((-1.2, 3.2, 0.9), (-0.5, 1.9, 0.6), 40, {}),
}


def pose(state):
    for name in ('door_fl', 'door_fr', 'door_rl', 'door_rr', 'tailgate', 'hood', 'fuel_flap'):
        o = bpy.data.objects.get(name)
        if not o:
            continue
        o.rotation_mode = 'AXIS_ANGLE'
        ax = list(o.get('axis', [1, 0, 0]))
        ang = math.radians(o.get('open_deg', 0)) * state.get(name, 0)
        o.rotation_axis_angle = (ang, *ax)


def render_all(eevee=True, only=None):
    os.makedirs(OUT, exist_ok=True)
    sc = bpy.context.scene
    if eevee:
        sc.render.engine = 'BLENDER_EEVEE'
        try:
            sc.eevee.use_raytracing = True
        except Exception:
            pass
    else:
        sc.render.engine = 'BLENDER_WORKBENCH'
        sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
    sc.render.resolution_x, sc.render.resolution_y = 1100, 700
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    sky = w.node_tree.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'HOSEK_WILKIE'
    except Exception:
        pass
    w.node_tree.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.35
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.5; sun.rotation_euler = (0.75, 0.15, 2.4); sc.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    g = bpy.context.active_object
    gm = bpy.data.materials.new('ground'); gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.18, 0.19, 1)
    g.data.materials.append(gm)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    for n, (pos, tgt, lens, st) in SHOTS.items():
        if only and n not in only:
            continue
        pose(st)
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        sc.render.filepath = os.path.join(OUT, f'agentA_{n}.png')
        bpy.ops.render.render(write_still=True)
    pose({})


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    only = [a for a in args if a in SHOTS]
    render_all(eevee='wb' not in args, only=only or None)
