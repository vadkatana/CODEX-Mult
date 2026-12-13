"""Create a standalone editable turntable source from the compiled hero collection."""
import bpy as b, sys
from pathlib import Path
from mathutils import Vector
job=(Path(__file__).resolve().parents[1]/sys.argv[-1]).resolve();dst=job/'character_v2.blend'
if dst.exists():raise FileExistsError(dst)
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene;s.name='Toon Factory • Character V2'
with b.data.libraries.load(str(job/'hero_library.blend'),link=False) as (src,local):
 local.collections=['Hero V2']
s.collection.children.link(local.collections[0])
for o in local.collections[0].objects:
 if o.name.endswith('.Viseme'):
  for key in o.data.shape_keys.key_blocks:key.value=0.
 if o.type=='ARMATURE':
  for k in o.keys():
   if type(o[k])==float:o[k]=0.
  for p in o.pose.bones:p.matrix_basis.identity()
b.context.view_layer.update()
s.world=b.data.worlds.new('Studio');s.world.color=(.111,.144,.23)
s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=6
s.render.resolution_x=540;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.fps=30;s.view_settings.view_transform='Standard'
cam=b.data.objects.new('Portrait',b.data.cameras.new('Portrait'))
cam.data.type='ORTHO';cam.data.ortho_scale=7;cam.location=(2,-14,3.35)
cam.rotation_euler=(Vector((0,0,3.08))-cam.location).to_track_quat('-Z','Y').to_euler()
s.collection.objects.link(cam);s.camera=cam
for name,energy,vec in [('Key',3.3,(.66,.47,-.82)),('Fill',.44,(-1,.4,-.17)),('Rim',1.25,(-.7,-1,-.28))]:
 o=b.data.objects.new(name,b.data.lights.new(name,'SUN'));s.collection.objects.link(o)
 o.data.energy=energy;o.data.use_shadow=False;o.rotation_euler=Vector(vec).to_track_quat('-Z','Y').to_euler()
for screen in b.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
s.render.filepath='//character_v2.png'
b.ops.wm.save_as_mainfile(filepath=str(dst))
b.ops.render.render(write_still=True)
