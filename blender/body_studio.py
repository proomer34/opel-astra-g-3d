"""Studio / verification renders for the body (Agent A, v2). Used by build_car.py --render and test scripts."""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'work', 'renders')


def setup(engine='EEVEE', res=(1200, 760), ground=True, sky=0.9):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if engine == 'EEVEE' else 'BLENDER_WORKBENCH'
    if engine == 'EEVEE':
        try:
            sc.eevee.use_raytracing = True
            sc.eevee.taa_render_samples = 48
        except Exception:
            pass
    else:
        sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.get('studio') or bpy.data.worlds.new('studio')
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_WORLD',):
            nt.nodes.remove(n)
    bg = nt.nodes.new('ShaderNodeBackground')
    grad = nt.nodes.new('ShaderNodeTexGradient'); grad.gradient_type = 'LINEAR'
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (0, -math.pi / 2, 0)
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.30, 0.31, 0.33, 1)
    ramp.color_ramp.elements[1].position = 0.6
    ramp.color_ramp.elements[1].color = (0.95, 0.96, 1.0, 1)
    nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], grad.inputs[0])
    nt.links.new(grad.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = sky
    nt.links.new(bg.outputs[0], nt.nodes['World Output'].inputs[0])
    sc.world = w
    if not bpy.data.objects.get('studio_sun'):
        sun = bpy.data.objects.new('studio_sun', bpy.data.lights.new('studio_sun', 'SUN'))
        sun.data.energy = 2.2; sun.data.angle = 0.2
        sun.rotation_euler = (0.65, 0.2, 2.5); sc.collection.objects.link(sun)
        for i, (loc, e) in enumerate((((-6, 4, 5), 300), ((6, -5, 4), 220), ((0, 8, 3), 120))):
            L = bpy.data.objects.new(f'studio_area{i}', bpy.data.lights.new(f'studio_area{i}', 'AREA'))
            L.data.energy = e; L.data.size = 5; L.location = loc
            L.rotation_euler = (Vector((0, 0, 0.6)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
            sc.collection.objects.link(L)
    if ground and not bpy.data.objects.get('studio_ground'):
        me = bpy.data.meshes.new('studio_ground')
        me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new('studio_ground', me); sc.collection.objects.link(g)
        gm = bpy.data.materials.new('studio_ground'); gm.use_nodes = True
        b = gm.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.32, 0.32, 0.33, 1); b.inputs["Roughness"].default_value = 0.6
        me.materials.append(gm)
    if not bpy.data.objects.get('studio_cam'):
        cam = bpy.data.objects.new('studio_cam', bpy.data.cameras.new('studio_cam'))
        sc.collection.objects.link(cam)
    sc.camera = bpy.data.objects['studio_cam']


def shot(path, pos, tgt, lens=35, ortho=None, res=None, shift=(0, 0), up=None):
    sc = bpy.context.scene
    cam = sc.camera
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    cam.location = pos
    cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    if up is not None:
        from mathutils import Matrix
        f = (Vector(tgt) - Vector(pos)).normalized(); u = Vector(up)
        u = (u - f * u.dot(f)).normalized(); r = f.cross(u)
        cam.rotation_euler = Matrix((r, u, -f)).transposed().to_euler()
    if ortho:
        cam.data.type = 'ORTHO'; cam.data.ortho_scale = ortho
    else:
        cam.data.type = 'PERSP'; cam.data.lens = lens
    cam.data.shift_x, cam.data.shift_y = shift
    cam.data.clip_end = 200
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def pose(state):
    for name in ('door_fl', 'door_fr', 'door_rl', 'door_rr', 'tailgate', 'hood', 'fuel_flap'):
        o = bpy.data.objects.get(name)
        if not o:
            continue
        o.rotation_mode = 'AXIS_ANGLE'
        ax = list(o.get('axis', [1, 0, 0]))
        ang = math.radians(o.get('open_deg', 0)) * state.get(name, 0)
        o.rotation_axis_angle = (ang, *ax)
