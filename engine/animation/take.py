from mathutils import Quaternion
def ease(t):
 t=max(0,min(1,t));return t*t*(3-2*t)
def snap():return {p.name:p.rotation_quaternion.copy() for p in P}
pose('cross');end=snap();pose('')
for d,l in [(1,'.L'),(-1,'.R')]:
 aim('upper_arm'+l,(d*.22,-.35,-.84));aim('forearm'+l,(-d*.41,-.66,.25 if d>0 else -.24))
mid=snap()
view(.54);s.render.resolution_x=960;s.render.resolution_y=540
s.frame_start=1;s.frame_end=120
s.eevee.taa_render_samples=8
shadow=b.data.objects['Contact']
floor=material('Studio','e4dad2')
seam=material('Joint','d4c9c4')
def quad(name,x,y,w,h,z,m):
 mesh(name,[(x,y,z),(x+w,y,z),(x+w,y+h,z),(x,y+h,z)],[(0,1,2,3)],m,None,0,0)
quad('Stage',-25,-25,50,37,-.008,floor)
for i in range(-5,6):
 quad('Joint',i*2,-20,.025,32,-.006,seam)
 quad('Joint',-20,i*2,40,.024,-.006,seam)
def frame(f):
 s.frame_set(f)
 t=f-1;pose('')
 travel=2.1*(1-ease(t/48))
 # Alternate planted feet, with a shorter gathering step.
 stride=sin(pi*t/16)*float(t<48)
 rig.location=(.061*stride,travel,-.078-.046*abs(stride))
 shadow.location.y=travel
 b.context.view_layer.update()
 for d,l in [(1,'.L'),(-1,'.R')]:
  u=t/16
  y=2.1-1.05*(ease(u)+ease(u-2)) if d>0 else 2.1-2.1*ease(u-1)
  lift=.24*sin(pi*u)**2 if (0<u<1 or 2<u<3 if d>0 else 1<u<2) else 0
  a=P['thigh'+l];c=P['shin'+l]
  ankle=Vector((.532*d,y,.336+lift))-rig.location
  v=ankle-a.head;dist=v.length;v.normalize()
  h=(a.length**2-c.length**2+dist**2)/(2*dist)
  pole=Vector((d*.25,-1,0));pole=(pole-v*pole.dot(v)).normalized()
  knee=a.head+h*v+sqrt(max(0,a.length**2-h*h))*pole
  aim(a.name,knee-a.head);aim(c.name,ankle-c.head)
  foot=P['foot'+l];mat=foot.bone.matrix_local.copy();mat.translation=foot.head;foot.matrix=mat
  swing=d*(y-travel)*.56
  aim('upper_arm'+l,(d*.21,-swing,-.86))
  aim('forearm'+l,(d*.12,-.14-swing,-.67))
  for k in ('clavicle','upper_arm','forearm','hand'):
   p=P[k+l];q=p.rotation_quaternion.copy()
   delay=3 if d>0 else 0
   p.rotation_quaternion=q.slerp(mid[p.name],ease((t-73-delay)/15)).slerp(end[p.name],ease((t-88-delay)/19))
 P['head'].rotation_quaternion=Quaternion((0,1,0),.54*ease((t-45)/20))@Quaternion((1,0,0),.054*sin(t*pi/16)*float(t<48))
 expression('neutral')
 rig['blink']=max(0,1-abs(t-54)/3,1-abs(t-91)/2)
 rig['smile']=.56*ease((t-61)/12);rig['smirk']=.74*ease((t-61)/12)
 rig['raise.L']=.62*ease((t-55)/9)*(1-ease((t-70)/12))
 rig.update_tag()
 a=.54;z=3.0+1.35*ease((t-38)/81)
 cam.location=(12*sin(a),-12*cos(a)+travel,z+.98)
 cam.rotation_euler=(Vector((0,travel,z))-cam.location).to_track_quat('-Z','Y').to_euler()
 cam.data.ortho_scale=12.45-5.3*ease((t-38)/81)
 b.context.view_layer.update()
 for obj,channels in [(rig,['location']+['["'+k+'"]' for k in controls]),(cam,['location']),(cam.data,['ortho_scale']),(shadow,['location'])]+[(p,['rotation_quaternion']) for p in P]:
  for channel in channels:obj.keyframe_insert(data_path=channel,frame=f)
for f in (1,9) if mode=='debug' else ((1,9,25,40,59,80,92,102,120) if mode=='sample' else range(1,121)):
 frame(f)
 path=root/'renders/animation'/('%04d.png'%f)
 if mode=='sample' and f in (1,9,25,40,59,80,92,102,120):render('sample%03d'%f)
 if mode=='take' and not path.exists():
  s.render.filepath=str(path);b.ops.render.render(write_still=True)
if mode=='take':
 s.frame_set(1);s.render.filepath=str(root/'renders/animation')+'/'
 b.ops.wm.save_as_mainfile(filepath=str(root/'scenes/take.blend'))




