"""High profile modifiers registered only for STANDARD and CINEMATIC."""
from pathlib import Path
import runpy,sys,json
import bpy
from bpy.app.handlers import persistent
here=Path(__file__).resolve().parents[1]
job=Path(sys.argv[-1]);d=json.loads((job/'plan.json').read_text(encoding='utf8'))
@persistent
def finish(*_):
 from geometry import box
 s=bpy.context.scene
 if s.get('cinema_quality'):return
 cine=d['profile']=='cinematic';s['cinema_quality']=d['profile']
 s.render.simplify_subdivision_render=3 if cine else 2
 s.render.image_settings.compression=32
 for o in list(s.objects):
  if o.type=='MESH':
   for mod in o.modifiers:
    if mod.type=='SUBSURF' and cine and any(k in o.name for k in ['_Head','_Palm','_Eye','_Vamp','_Arm']):
     mod.render_levels=3
   if o.name.startswith(('Kiosk','Steel mullion','Seat','Sign','Window seal','Counter','Steel','Taxi','Cast iron','Gutter','Enamel')):
    bevel=o.modifiers.new('Painted edge','BEVEL');bevel.width=.016;bevel.segments=2 if cine else 1
  if o.type=='LIGHT' and o.data.type=='SUN' and o.name not in ['Edge','Bounce']:
   o.data.use_shadow=True;o.data.angle=.088 if cine else .041
  if o.type=='LIGHT' and o.name.startswith('Practical'):
   o.data.use_shadow=cine;o.data.shadow_soft_size=1.03
 # Additional broad reflected light in the leather and rim of cotton.
 for m in bpy.data.materials:
  if not m.node_tree or m.name.split('.')[0] not in ('Oxford','Jersey','Cotton'):continue
  t=m.node_tree;output=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
  socket=output.inputs['Surface'];old=socket.links[0].from_socket
  gloss=t.nodes.new('ShaderNodeBsdfGlossy');gloss.inputs['Roughness'].default_value=.49
  gloss.inputs['Color'].default_value=(.24,.32,.49,1)
  mix=t.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.11 if m.name.startswith('Oxford') else .035
  t.links.new(old,mix.inputs[1]);t.links.new(gloss.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],socket)
 if cine:
  from effects import show
  # Local, thin scattering volumes only around practicals. No world volume.
  offset=0
  for sc in d['scenes']:
   hz=sc.get('lighting',{}).get('haze',1.)
   for kind,x,y,z in sc.get('props',[]):
    if not hz or kind not in ('tram_stop','kiosk','reading_lamp'):continue
    fog=bpy.data.materials.new('Practical mist');fog.use_nodes=True;t=fog.node_tree;t.nodes.clear()
    out=t.nodes.new('ShaderNodeOutputMaterial')
    scatter=t.nodes.new('ShaderNodeVolumeScatter');scatter.inputs['Density'].default_value=.006*hz
    scatter.inputs['Anisotropy'].default_value=.24;t.links.new(scatter.outputs[0],out.inputs['Volume'])
    o=box('Local haze',(x,y-1.42,z+4.3),(4.5,2.4,4.6),fog);o.display_type='WIRE'
    if len(d['scenes'])>1:show(o,offset+1,offset+sc['length'],s.frame_end)
   offset+=sc['length']
 print('TOON HIGH PROFILE',d['profile'],s.eevee.taa_render_samples,flush=True)
bpy.app.handlers.save_pre.append(finish)
runpy.run_path(str(here/'build.py'),run_name='__main__')
if bpy.context.scene.get('cinema_quality')!=d['profile']:
 (job/'scene.blend').rename(job/'incomplete_quality.blend')
 raise RuntimeError('Profile failed before saving. See build log.')

