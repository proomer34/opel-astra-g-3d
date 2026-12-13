"""Agent A v2 verification renders.
  Blender --background blender/astra.blend --python blender/body_verify.py -- [beauty] [photo] [ortho] [shot names...]
Outputs work/renders/body2_*.png
"""
import bpy, os, sys, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import body_studio as ST

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'work', 'renders'))
TMP = os.path.abspath(os.path.join(OUT, '..', 'bp2', 'r'))

BEAUTY = {
    'beauty_fl': ((-4.3, 4.9, 1.45), (0, 0.35, 0.62), 40),
    'beauty_rr': ((3.9, -5.0, 1.55), (0, -0.4, 0.66), 40),
    'beauty_side': ((-8.0, 0.0, 0.85), (0, 0.0, 0.70), 45),
    'beauty_fr_low': ((2.9, 4.4, 0.75), (0.1, 0.9, 0.62), 32),
}
# camera guesses matched to the user's photos (iPhone; 4606 is the 0.5x ultra-wide, 13 mm-equiv)
PHOTO = {
    '4606': ((-3.05, -3.55, 1.38), (-0.45, 0.25, 0.62), 13.0, (4, 3), 0.0),
    '4609': ((0.05, -4.70, 1.42), (0.0, -1.6, 0.82), 26.0, (3, 4), 0.0),
    '4612': ((1.52, -1.32, 1.06), (0.78, -1.62, 0.62), 26.0, (3, 4), 22.0),
    '4607': ((-1.62, 0.50, 1.22), (-0.82, 0.58, 0.72), 26.0, (4, 3), 0.0),
}


def _hide(names, flag):
    for n in names:
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = flag


MODELS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'public', 'models'))


def with_others():
    """import the other agents' GLBs (bay: headlamp units, radiator; interior; engine) for realistic views"""
    if bpy.data.objects.get('_others_loaded') or os.environ.get('NO_OTHERS'):
        return
    for g in ('bay.glb', 'interior.glb', 'engine.glb'):
        p = os.path.join(MODELS, g)
        if os.path.exists(p):
            bpy.ops.import_scene.gltf(filepath=p)
    for o in bpy.data.objects:      # interior C-pillar trims were fitted to the old body (reported)
        if o.name.startswith(('pillar_c_trim', 'pillar_a_trim', 'pillar_d_trim', 'part_washer_reservoir', 'part_horn',
                              'hose_washer_front', 'part_headliner')):
            o.hide_render = True
    bpy.data.objects.new('_others_loaded', None)


def beauty(only=None):
    with_others()
    ST.setup(res=(1400, 860))
    for n, (p, t, l) in BEAUTY.items():
        if only and n not in only:
            continue
        ST.shot(os.path.join(OUT, f'body2_{n}.png'), p, t, l)


def photos(only=None):
    """camera poses solved from point correspondences (work/bp2/pnp.py -> cam_<n>_sol.json) when available"""
    import json
    with_others()
    ST.setup(res=(1200, 900))
    cam = bpy.context.scene.camera
    for n, (p, t, l, asp, roll) in PHOTO.items():
        if only and n not in only:
            continue
        res = (1200, 900) if asp == (4, 3) else (900, 1200)
        sol = os.path.join(TMP, '..', f'cam_{n}_sol.json')
        up = None
        cam.data.sensor_fit = 'HORIZONTAL'; cam.data.sensor_width = 36
        if os.path.exists(sol):
            J = json.load(open(sol))
            p = Vector(J['pos']); t = p + Vector(J['f']); up = J['u']
            l = J['focal_px'] / J['W'] * 36
        else:
            cam.data.sensor_fit = 'HORIZONTAL' if asp == (4, 3) else 'VERTICAL'
            cam.data.sensor_height = 36
            f = (Vector(t) - Vector(p)).normalized(); r0 = f.cross(Vector((0, 0, 1))).normalized(); u0 = r0.cross(f)
            a = math.radians(roll); up = u0 * math.cos(a) + r0 * math.sin(a)
        ST.shot(os.path.join(TMP, f'photo_{n}.png'), p, t, l, res=res, up=up)
    cam.data.sensor_fit = 'AUTO'


def ortho(only=None):
    """Orthographic silhouettes for blueprint overlays: side (from -X), front (+Y), rear (-Y)."""
    sc = bpy.context.scene
    ST.setup(engine='WORKBENCH', res=(1600, 600), ground=False)
    sc.display.shading.light = 'STUDIO'
    _hide(['studio_ground'], True)
    views = {'side': ((-10, 0.0, 0.75), (0, 0.0, 0.75), 4.8, (1600, 600)),
             'front': ((0, 10, 0.75), (0, 0, 0.75), 2.0, (1000, 800)),
             'rear': ((0, -10, 0.75), (0, 0, 0.75), 2.0, (1000, 800))}
    for n, (p, t, s, res) in views.items():
        if only and n not in only:
            continue
        bpy.context.scene.render.film_transparent = True
        ST.shot(os.path.join(TMP, f'ortho_{n}.png'), p, t, ortho=s, res=res)
        bpy.context.scene.render.film_transparent = False


OPEN = {
    'open_doors': ((-4.2, 3.4, 2.4), (0, 0.0, 0.7), 32, {'door_fl': 1, 'door_rl': 1, 'door_fr': 1, 'door_rr': 1, 'hood': 1}),
    'open_rear': ((3.4, -4.9, 2.1), (0, -1.4, 0.8), 32, {'tailgate': 1, 'door_rr': 1, 'fuel_flap': 1}),
}


def opened(only=None):
    with_others()
    ST.setup(res=(1300, 820))
    for n, (p, t, l, st) in OPEN.items():
        if only and n not in only:
            continue
        ST.pose(st)
        ST.shot(os.path.join(OUT, f'body2_{n}.png'), p, t, l)
    ST.pose({})


def run_all():
    beauty(); photos(); opened(); ortho()


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    names = [a for a in args if a not in ('beauty', 'photo', 'ortho', 'open')] or None
    if 'open' in args:
        opened(names)
    if not args or 'beauty' in args:
        beauty(names)
    if not args or 'photo' in args:
        photos(names)
    if not args or 'ortho' in args:
        ortho(names)
