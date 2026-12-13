import bpy, math, sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath="/path/to/local/opel astra 2003/blender/astra.blend")
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'
sc.render.resolution_x=800; sc.render.resolution_y=500
w=bpy.data.worlds.new('w'); w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.6,0.62,0.65,1); sc.world=w
sun=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); sun.data.energy=3; sun.rotation_euler=(0.7,0.2,0.8); sc.collection.objects.link(sun)
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam
hood=bpy.data.objects['hood']; print('hood loc',hood.location[:])
shots=[('closed_fl',0,(-4.5,4.8,2.3)),('open_fl',55,(-4.0,4.6,2.6)),('open_top',55,(0.01,2.2,5.5)),('side',0,(-7,0,1.0))]
for n,ang,pos in shots:
    hood.rotation_euler=(math.radians(ang),0,0)
    cam.location=pos; tgt=Vector((0,0.9 if 'open' in n else 0,0.7))
    cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=35 if n!='side' else 50
    sc.render.filepath=f"/path/to/local/opel astra 2003/work/blender/chk_{n}.png"; bpy.ops.render.render(write_still=True)
