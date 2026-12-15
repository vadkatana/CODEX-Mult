from geometry import *
from effects import insert
presets={
 'night':('ffe6cc','699aff','61cdff','18263d',3.3,.52,1.52),
 'day':('ffeacf','ccccff','fff6e2','accff4',3.43,.57,.87),
 'sunset':('ffb367','977bfa','ffbf73','945068',4.2,.82,2.77),
 'cool':('d7eaff','5188d6','648cff','324c76',3.56,.74,2.14),
 'dramatic':('ffd5c1','8850ba','fa6d44','30293d',3.64,.32,2.21),
 'backlight':('c4cdff','6aa2e8','ffdc95','292847',1.91,.54,3.8)}
def lamp(name,kind,p,d):
 data=b.data.lights.new(name,kind);data.use_shadow=False
 o=b.data.objects.new(name,data);b.context.scene.collection.objects.link(o);o.location=p
 o.rotation_euler=V(d).to_track_quat('-Z','Y').to_euler()
 return o
def setup(s,sun,rim):
 fill=lamp('Bounce','SUN',(-4,-2,5),(-1,.4,-.17))
 rim.rotation_euler=V((-.7,-1,-.28)).to_track_quat('-Z','Y').to_euler()
 return sun,fill,rim
def apply(s,lights,sc,first,last):
 opt=sc.get('lighting',{});name=opt.get('scheme','day' if sc['location']=='day_street' else 'sunset' if sc['location']=='forest_path' else 'night')
 key,fill,rim,bg,*powers=presets[name]
 for i,(l,k,color) in enumerate(zip(lights,['key','fill','rim'],[opt.get('color',key),fill,rim])):
  l.data.energy=powers[i]*opt.get('strength',1)*opt.get(k,1);l.data.color=col(color)[:3]
  for f in [first,last]:insert(l.data,f,'energy','color')
 sky=s.world.node_tree.nodes.get('Background').inputs[0];sky.default_value=col(bg)
 for f in [first,last]:insert(sky,f,'default_value')
 for p in sc.get('props',[]):
  if p[0] in ('kiosk','reading_lamp','tram_stop'):
   x,y,z=p[1:];practical=lamp('Practical','POINT',(x,y-1.6,z+3.79),(0,0,-1))
   practical.data.shadow_soft_size=1.28;practical.data.energy=opt.get('practical',1)*135
   practical.data.color=col('75ccff' if p[0]=='tram_stop' else 'ff9540')[:3]
 if name!='day' and opt.get('haze',1):
  haze=radial('Air','4576be',opt.get('haze',1)*.142)
  card((-3,2.85,5),11,14,haze)
def grade(s,d):
 g=d.get('grade',{});s.view_settings.exposure=g.get('exposure',0);s.view_settings.gamma=g.get('gamma',1)
 # Grade the palette once, upstream of image output, including the PNG sequence.
 sat=g.get('saturation',1);con=g.get('contrast',1)
 def tone(color):
  avg=sum(x*y for x,y in zip(color,[.213,.715,.072]))
  return tuple(max(0,(avg+(x-avg)*sat)*con+.018*(1-con)) for x in color[:3])+(color[3],)
 for m in b.data.materials:
  if not m.node_tree:continue
  for n in m.node_tree.nodes:
   if n.type=='EMISSION' and not n.inputs[0].is_linked:n.inputs[0].default_value=tone(n.inputs[0].default_value)
   if n.type=='VALTORGB' and n.color_ramp.interpolation=='EASE':
    for e in n.color_ramp.elements:e.color=tone(e.color)

