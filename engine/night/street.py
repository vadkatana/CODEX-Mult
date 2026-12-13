# Low cost hand-coloured facade, packed procedural asphalt map and pools of light.
import numpy as np
rng=random.Random(44)
lamps=[(-8.92,1.8,8.35),(6.36,8.22,8.85),(-3.27,10.4,7.8)]
def painter(name):
 m=b.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
 e=t.nodes.new('ShaderNodeEmission');e.location=(40,0)
 t.links.new(e.outputs[0],t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
 return m,t,e
mat,g,e=painter('Pigment')
val=g.nodes.new('ShaderNodeVertexColor');val.layer_name='Ink';g.links.new(val.outputs[0],e.inputs[0])
verts=[];polys=[];colors=[]
def panel(vv,color):
 n=len(verts);verts.extend(vv);polys.append(tuple(range(n,n+len(vv))));colors.extend([color]*len(vv))
def wall(t0,t1,zmax,fn):
 for row in range(int(zmax/.364)):
  z=.18+row*.364;t=t0
  while t<t1:
   w=min(t1-t,.43 if t==t0 and row%2 else .86+rng.uniform(-.06,.06))
   x,y,_=fn(t+w*.5,z)
   light=sum(exp(-sqrt(((x-a)**2+(y-bb)**2)*1.48+(.82*(z-h+.85))**2)*.58) for a,bb,h in lamps)
   blue=exp(-abs(x+3.1)*.52)*.38+.12*(z/13)
   k=rng.uniform(.72,1.33)*min(1,.48+z*.19)
   c=(k*(.015+.296*light+.014*blue),k*(.019+.097*light+.102*blue),k*(.048+.025*light+.218*blue),1)
   panel([fn(t,z),fn(t+w-.021,z),fn(t+w-.021,z+.341),fn(t,z+.341)],c)
   t+=w
for x in (-10.35,10.35):
 box('Warehouse',(x,3,9),(1,32,18),'16182a')
 wall(-12,19,17,lambda y,z:(x-copysign(.51,x),y,z))
 box('Kerb',(x-copysign(1,x),3,.131),(1.6,32,.26),'202238')
 for j in range(-9,15,2):box('Kerb cap',(x-copysign(1.71,x),j,.28),(.2,1.96,.07),'494763')
box('Warehouse',(4.01,10.07,9),(13.7,1,18),'151728')
wall(-2.81,10.2,17,lambda x,z:(x,9.55,z))
box('Riser',(4,9.17,.18),(13.8,1.47,.36),'27263c')
box('Rear wall',(-9.51,13,9),(5,.94,18),'15192a')
wall(-12,-7,16,lambda x,z:(x,12.51,z))
o=geo('Kiln fired brick',verts,polys,mat)
attr=o.data.color_attributes.new(name='Ink',type='FLOAT_COLOR',domain='POINT')
attr.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
# Distant city, strips of cyan and amber windows
s.world.node_tree.nodes.get('Background').inputs[0].default_value=col('486390')
for j in range(-8,8):
 x=j*3.35;h=rng.uniform(9,24)
 box('High rise',(x,26,h*.5),(3.3,4,h),rng.choice(['243252','28365c','354973']))
 for z in range(2,int(h),2):
  for xx in (-.94,.04,.94):
   if rng.random()<.66:box('Office',(x+xx,23.96,z),(.51,.035,.94),rng.choice(['7192ae','476399','c79377','3c5884']))
for x in [-8.52,-1.23,1.56,4.46,8.18]:
 y=12.4 if x<-4 else 9.41
 for z in [8.44,12.93,16.75]:
  box('Recess',(x,y,z),(2.14,.2,3),'111728')
  box('Sill',(x,y-.14,z-1.54),(2.42,.4,.14),'444159')
  for j in (-1,1):
   for k in (-1,1):
    box('Pane',(x+.482*j,y-.115,z+.667*k),(.883,.06,1.26),rng.choice(['202b43','2f3a5b','59434b','795249','1c2036']))
for x in [-9.72,9.72]:
 for y in (-7,-2,3,8):
  for z in (4.11,9.15,13.7):
   box('Lintel',(x,y,z),(.23,2.45,3.54),'0c1222')
   for j in (-1,1):
    for k in (-1,1):box('Glass',(x*.984,y+.524*j,z+.816*k),(.1,.98,1.47),rng.choice(['222944','343552','64404a','344565']))
   box('Apron',(x*.98,y,z-1.79),(.62,2.73,.19),'373747')
# Shutter and service entrance
box('Frame',(3.15,9.34,3.28),(5.45,.34,6.32),'0e1221')
for j in range(31):
 z=.53+j*.185
 box('Slat',(3.15,9.1,z),(5.04,.245,.173),['252940','303048','423343','553942'][int(j/8)])
 box('Edge',(3.15,8.96,z+.069),(5.04,.02,.021),'444359')
for x in (.46,5.84):
 box('Track',(x,9,3.23),(.19,.21,6.1),'13182a')
 for i in range(9):box('Rivet',(x,8.87,.63+i*.65),(.083,.064,.082),'72605b')
box('Door',(-1.32,9.37,3.03),(2.56,.32,5.62),'101423')
box('Steel',(-1.32,9.14,2.95),(2.23,.25,5.28),'1c283e')
for n in range(5):box('Vent',(-1.32,8.98,4.08+.15*n),(1.33,.143,.062),'0f1524')
box('Exit lamp',(-1.32,8.83,5.88),(1.75,.41,.29),'1c2234')
box('Cool white',(-1.32,8.61,5.83),(1.49,.045,.125),'86d9ff')
for x,y in [(-2.7,8.94),(6.13,8.92),(8.44,8.99),(-9.23,4.63),(9.31,-.5),(-9.3,-1.2)]:
 for dx,r in [(0,.13),(.36,.055)]:
  rod('Drain',(x+dx,y,.14),(x+dx,y,16),r,'12192a')
  rod('Glint',(x+dx-r*.47,y-r,.14),(x+dx-r*.47,y-r,16),r*.095,'62607a')
 for j in (1,3.2,6.78,10.2,13):rod('Collar',(x,y,j),(x,y,j+.17),.182,'434257')
for x,y in [(-8.52,.31),(8.03,7.36)]:
 box('Dumpster',(x,y,1.34),(3.28,1.7,2.11),'142230')
 box('Dumpster',(x,y-.86,1.39),(3.07,.06,1.84),'203848')
 for dx in [-1.23,-.68,0,.68,1.23]:
  box('Rib',(x+dx,y-.923,1.4),(.078,.08,1.53),'142336')
 for dx in (-1.25,1.25):rod('Wheel',(x+dx,y-.69,.28),(x+dx,y-.34,.28),.25,'0b1222')
 box('Lid',(x,y,2.47),(3.52,1.93,.19),'0f1621')
 box('Rim',(x,y-.95,2.55),(3.53,.1,.047),'556873')
 box('Tag',(x-.56,y-1,1.77),(.67,.05,.27),'ac7652')
for x,y,z in lamps:
 rod('Post',(x,y,0),(x,y,z),.099,'0c1424')
 rod('Base',(x,y,0),(x,y,1.23),.21,'121a29',10,.155)
 rod('Hook',(x,y,z),(x,y-.68,z+.37),.066,'101524')
 rod('Lantern',(x,y-.68,z-.55),(x,y-.68,z+.36),.245,'fff1ae',8,.314)
 rod('Lid',(x,y-.68,z+.29),(x,y-.68,z+.59),.515,'191727',8,.131)
 rod('Lip',(x,y-.68,z-.59),(x,y-.68,z-.49),.335,'282033')
 for dx in (-.19,.19):rod('Cage',(x+dx,y-.865,z-.55),(x+dx*1.3,y-.903,z+.36),.028,'773937')
for j in range(7):
 x1,x2=-10,10;y=3+j*1.34;z=11.4+(j%3)*1.28
 def cable(u):return (x1+(x2-x1)*u,y-3*u,z-(2.56+j%2)*sin(pi*u)+u*(j%3-1))
 for t in range(16):rod('Wire',cable(t/16),cable((t+1)/16),.024,'101426',5)
# Asphalt. Deterministic two-scale noise displaces the broken light trails.
H,W=1024,1536
yy,xx=np.mgrid[0:H,0:W];xx=xx/W*40-20;yy=yy/H*36-12
rngn=np.random.default_rng(42)
def field(nx,ny):
 v=rngn.standard_normal((ny+1,nx+1));x=np.arange(W)*nx/W;y=(np.arange(H)*ny/H)[:,None]
 i=x.astype(int);j=y.astype(int);u=x-i;w=y-j
 return ((1-u)*v[j,i]+u*v[j,i+1])*(1-w)+((1-u)*v[j+1,i]+u*v[j+1,i+1])*w
rock=field(126,185);rip=field(82,735);grain=field(723,919)
wet=field(27,65)+.38*field(108,410)+.1*grain
pool=wet>.0
a=np.zeros((H,W,3),dtype='float32')
def add(color,value):
 for i,c in enumerate(color):a[:,:,i]+=c*value
add((25,29,52),1+.106*rock+.096*grain+.23*pool)
add((21,35,51),np.exp(-.022*((xx+2)**2+(yy-1)**2)))
for x,y,ww,color in [(-8.72,1.8,1.2,(202,95,21)),(6.36,8.3,1.36,(217,98,28)),(-3.27,10.4,.74,(161,75,31)),(-1.31,9,1.9,(24,91,157)),(-5,12,2,(24,68,124))]:
 dx=xx-x+.34*rip+.1*grain
 amount=np.exp(-((dx/ww)**2+((yy-y+4)/9)**2))*((yy<y+.5)*(.11+pool*.76)*np.clip(.77+.21*rip+.22*grain,.16,1.77))
 add(color,amount)
 add((220,185,119),amount*(rip>1)*.64)
add((46,42,44),(np.abs(wet)<.052)*pool)
add((2,6,9),field(302,433))
rgba=np.ones((H,W,4),dtype='float32');rgba[:,:,:3]=np.clip(a/255,0,1)
img=b.data.images.new('Rain on asphalt',width=W,height=H,alpha=False)
img.pixels.foreach_set(rgba.ravel());img.update();img.pack()
ground,g,e=painter('Rain on asphalt')
tex=g.nodes.new('ShaderNodeTexImage');tex.image=img;g.links.new(tex.outputs[0],e.inputs[0])
street=geo('Street',[(-20,-12,0),(20,-12,0),(20,24,0),(-20,24,0)],[(0,1,2,3)],ground)
uv=street.data.uv_layers.new()
for j,p in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[j].uv=p
del a,xx,yy,rock,rip,grain,wet,rgba,pool
for i in range(38):
 x=rng.uniform(-8,8);y=rng.uniform(-3,9)
 if abs(x)<4 and y<3:continue
 box('Gravel',(x,y,.013),(rng.uniform(.046,.22),rng.uniform(.057,.12),.033),rng.choice(['141625','262138','a16c4a']))

