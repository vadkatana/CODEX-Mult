for k in controls:
 rig[k]=0.;rig.id_properties_ui(k).update(min=0.,max=1.)
for o in parts:
 if o.data.shape_keys:
  for k in list(o.data.shape_keys.key_blocks)[1:]:
   dr=k.driver_add('value').driver;dr.type='AVERAGE';v=dr.variables.new();v.type='SINGLE_PROP';v.targets[0].id=rig;v.targets[0].data_path='["'+k.name+'"]'
def expression(name):
 for k in controls:rig[k]=float(presets[name].get(k,0))
 rig.update_tag()
b.ops.object.light_add(type='SUN',location=(4,-6,9))
sun=b.context.object;sun.data.energy=3.6;sun.data.use_shadow=False
sun.rotation_euler=Vector((-4,5,-6)).to_track_quat('-Z','Y').to_euler()
b.ops.object.camera_add()
cam=s.camera=b.context.object;cam.data.type='ORTHO'
oval('Contact',0,0,.001,1.05,.48,.012,material('Ground','c6bcb9'),None,0)
def view(angle=0,close=False):
 s.render.resolution_x,s.render.resolution_y=(720,540) if close else (540,960)
 cam.data.ortho_scale=2.24 if close else 6.79
 z=5.31 if close else 3.03
 cam.location=(12*sin(angle),-12*cos(angle),z+.85)
 cam.rotation_euler=(Vector((0,0,z))-cam.location).to_track_quat('-Z','Y').to_euler()
def render(name):
 t=time.perf_counter();s.render.filepath=str(root/'renders/character'/(name+'.png'))
 b.ops.render.render(write_still=True)
 print(name,time.perf_counter()-t,flush=True)
view();expression('confident')
print('setup',time.perf_counter()-start,flush=True)
if mode=='front':render('front')
elif mode=='clean':render('clean')

elif mode in ('poses','all'):
 if mode=='all':
  s.eevee.taa_render_samples=12
  b.ops.wm.save_as_mainfile(filepath=str(root/'assets/characters/character.blend'))
  for label,a in [('front',0),('threequarter',.77),('side',pi/2),('back',pi)]:
   view(a);render(label)
  view(.24,True);render('face')
  view(0,True)
  for label in presets:
   expression(label);render('emo_'+label)
 for label,a in [('cross',.245),('action',-.38)]:
  view(a);pose(label);expression('confident' if label=='cross' else 'anger');render(label)
elif mode=='express':
 view(0,True)
 for label in ('anger','sad','surprise','neutral'):
  expression(label);render(label)
  for o in parts:
   if o.name in ('Mouth','Brow.L'):print([(k.name,round(k.value,2)) for k in o.data.shape_keys.key_blocks])
elif mode in ('sample','take','debug'):exec((root/'engine/animation/take.py').read_text(encoding='utf-8-sig'))

