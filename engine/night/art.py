random.seed(47)
# Existing Eevee shader family, recoloured with a cool fill and warm lit edge.
def palette(name,base,tones):
 m=b.data.materials[base].copy();m.name=name
 ramp=next(n for n in m.node_tree.nodes if n.type=='VALTORGB').color_ramp
 for e,h,t in zip(ramp.elements,tones,[0,.25,.61]):e.color=col(h);e.position=t
 m.diffuse_color=col(tones[-1]);return m
def toon(name,*tones):return palette(name,'Porcelain',tones)
def bind(o,a,k):
 o.parent=a;vg=o.vertex_groups.new(name=k);vg.add(list(range(len(o.data.vertices))),1,'REPLACE')
 o.modifiers.new('Fit','ARMATURE').object=a
 return o
def lathe(name,rows,mat,actor=None,bone='head',n=20,outline=.018):
 v=[];faces=[]
 for j,(x,y,z,rx,ry,*extra) in enumerate(rows):
  for i in range(n):
   t=2*pi*i/n;v.append((x+rx*cos(t),y+ry*sin(t),z+(extra[0] if extra else 0)*sin(t)))
   p=j*n+i;q=j*n+(i+1)%n
   if j:faces.append((p-n,q-n,q,p))
 faces.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
 o=geo(name,v,faces,mat)
 if actor:bind(o,actor,bone)
 for p in list(o.data.polygons)[:-2]:p.use_smooth=True
 if outline:
  o.data.materials.append(b.data.materials['India']);u=o.modifiers.new('Ink','SOLIDIFY');u.thickness=outline;u.offset=1;u.use_flip_normals=True;u.material_offset=1
 return o
def rod(name,p1,p2,r,m,n=8,r2=None):
 p1,p2=V(p1),V(p2);axis=(p2-p1).normalized();u=axis.orthogonal().normalized();w=axis.cross(u)
 verts=[p+(u*cos(i*2*pi/n)+w*sin(i*2*pi/n))*radius for p,radius in [(p1,r),(p2,r if r2 is None else r2)] for i in range(n)]
 return geo(name,verts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(reversed(range(n))),tuple(range(n,2*n))],m)
sun=next(o for o in s.objects if o.type=='LIGHT')
sun.rotation_euler=V((.65,.42,-.8)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.45
b.ops.object.light_add(type='SUN');rim=b.context.object;rim.data.energy=1.35;rim.data.use_shadow=False
rim.rotation_euler=V((-.7,-1,-.12)).to_track_quat('-Z','Y').to_euler()
sky=toon('Ivory','9296b9','c4cce5','fff6e9')
jersey=toon('Onyx','0d0e19','191b2b','333448')
slacks=toon('Smoke','24233a','494965','7d7883')
trim=toon('Binding night','0c0e18','1c2033','323449')
for o in original:
 m=o.data.materials[0]
 if m.name in ('Porcelain','Jersey','Graphite'):o.data.materials[0]={'Porcelain':sky,'Jersey':jersey,'Graphite':slacks}[m.name]
# Build the other actors from independent rigs, keeping facial drivers local.
for i,a in enumerate(actors[1:],1):
 coat=toon('Outerwear'+str(i),*([('281628','532031','a63937'),('0b1725','15343d','28545b'),('111629','24294a','414967')][i-1]))
 skin=toon('Skin'+str(i),*([('654352','aa6660','e6a678'),('4b3648','805455','c98660'),('715662','ae7a71','f2bd92')][i-1]))
 pants=toon('Denim'+str(i),'101323','1e2339',['3e3845','344353','343246'][i-1])
 cuff=[None,'df9858','94b7a3','8584c0'][i]
 for o in list(a.children):
  k=o.name[len(a.name)+1:];m=o.data.materials[0].name
  if m=='Graphite':o.data.materials[0]=pants
  if m=='Jersey':o.data.materials[0]=coat
  if m=='Porcelain':o.data.materials[0]=coat if k.startswith('Arm') else skin
  if k.startswith('Arm'):
   for v in o.data.vertices:
    sign=1 if v.co.x>0 else -1
    x=(.96-.19*(v.co.z-2.8))*sign
    v.co.x+=(v.co.x-x)*(.22 if i!=3 else .09)
    v.co.y*=1.17
  if k=='Head':
   for v in o.data.vertices:
    z=v.co.z
    if z<5.32:
     v.co.x*=1+.18*min(1,(5.32-z)*3)
     if z<4.96:v.co.z=4.96+(z-4.96)*.69
  if k.startswith(('Eye','Mouth','Brow')):
   for keyblock in o.data.shape_keys.key_blocks:
    for pt in keyblock.data:pt.co.y-=.012
  if k=='Tank':
   for v in o.data.vertices:v.co.x*=1.1 if i==1 else 1.01
 for d,L in [(1,'.L'),(-1,'.R')]:
  for z,h,m in [(2.718,.125,trim),(2.81,.043,cuff)]:
   lathe('Wristband',[(d*.953,-.1,t,.147,.162) for t in (z,z+h)],m,a,'forearm'+L,14,.01)
  if i==1:
   lathe('Shoulder flash',[(d*(.74-.32*(t-4)),0,t,.256,.295) for t in (4.018,4.075)],cuff,a,'upper_arm'+L,16,.008)
  if i==3:
   bind(rod('Cord',(d*.18,-.34,4.42),(d*.21,-.477,3.98),.016,cuff),a,'chest')
 lathe('Collar',[(0,0,4.23,.54,.408,.09),(0,0,4.52,.46,.358,-.094),(0,.03,4.68,.37,.31,-.113)],trim,a,'chest')
 if i==1:
  # Raised collar, warm jacket, razored hair and sideburns.
  lathe('Crop',[(0,.018,5.51,.678,.672,-.155),(0,.018,5.89,.667,.63,-.048),(.024,.03,6.11,.46,.46),(.09,.03,6.16,.22,.21)],trim,a)
  for j in range(-3,4):
   x=j*.16
   bind(rod('Locks',(x,-.21,5.94),(x+.19,-.49,6.24-.015*j*j),.18,trim,6,.02),a,'head')
  for d in (-1,1):
   bind(rod('Sideburn',(d*.624,-.18,5.69),(d*.635,-.144,5.24),.108,trim,6,.03),a,'head')
   bind(rod('Lapels',(d*.43,-.252,4.46),(d*.075,-.45,3.92),.076,'e6a766',6,.018),a,'chest')
 elif i==2:
  # Hood open at the front
  rows=[(4.62,.49,.5),(4.97,.736,.76),(5.43,.816,.84),(5.88,.742,.72),(6.13,.512,.59),(6.27,.1,.24)]
  vv=[];ff=[]
  for j,(z,r,h) in enumerate(rows):
   for t in range(19):
    angle=-1.05+t*(pi+2.10)/18
    vv.append((r*cos(angle),.07+h*sin(angle),z))
    p=j*19+t
    if j and t:ff.append((p-20,p-19,p,p-1))
  o=bind(geo('Cowl',vv,ff,coat),a,'head');o.data.materials.append(trim)
  u=o.modifiers.new('Lining','SOLIDIFY');u.thickness=.06;u.material_offset=1
  for j in (0,18):
   for k in range(5):bind(rod('Hood rim',vv[k*19+j],vv[(k+1)*19+j],.047,trim),a,'head')
  lathe('Scarf',[(0,0,4.58,.41,.42),(0,-.045,5.18,.625,.628)],trim,a)
 else:
  cap=toon('Knit','312040','59385a','915973')
  lathe('Beanie',[(0,.02,5.72,.673,.632),(0,.02,5.99,.64,.59),(0,.12,6.26,.41,.445),(0,.24,6.39,.16,.19)],cap,a)
  lathe('Hem',[(0,0,5.64,.698,.68,-.06),(0,0,5.866,.703,.657,-.06)],trim,a)
  lathe('Stripe',[(0,0,z,.708,.682,-.06) for z in [5.732,5.771]],'b26d66',a,outline=0)
# Each antagonist steps out of a dark zone. Ramp emission as the character clears the wall.
for index,(start,end) in enumerate([(31,59),(20,48),(36,68)],1):
 for mat in (b.data.materials[name+str(index)] for name in ['Outerwear','Skin','Denim']):
  power=next(n for n in mat.node_tree.nodes if n.type=='EMISSION').inputs[1]
  for frame,k in [(1,.083),(start,.083),(end,.92)]:
   power.default_value=k;power.keyframe_insert(data_path='default_value',frame=frame)
run('street')
run('effects')

