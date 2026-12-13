def radial(name,h,amount,add=True):
 m,t,e=painter(name);m.surface_render_method='BLENDED'
 e.inputs[0].default_value=col(h)
 uv=t.nodes.new('ShaderNodeTexCoord');dist=t.nodes.new('ShaderNodeVectorMath');dist.operation='DISTANCE'
 dist.inputs[1].default_value=(.5,.5,0);t.links.new(uv.outputs['UV'],dist.inputs[0])
 ramp=t.nodes.new('ShaderNodeValToRGB');r=ramp.color_ramp
 r.elements[0].color=(1,1,1,1);r.elements[-1].position=.5;r.elements[-1].color=(0,0,0,1)
 for pos,k in ([(.063,.67),(.19,.21),(.31,.065)] if add else [(.25,.97),(.4,.55)]):
  a=r.elements.new(pos);a.color=(k,k,k,1)
 t.links.new(dist.outputs['Value'],ramp.inputs[0])
 transparent=t.nodes.new('ShaderNodeBsdfTransparent')
 mix=t.nodes.new('ShaderNodeAddShader' if add else 'ShaderNodeMixShader')
 if add:
  e.inputs[0].default_value=tuple(x*amount for x in col(h)[:3])+(1,)
  t.links.new(ramp.outputs[0],e.inputs[1])
 else:t.links.new(ramp.outputs[0],mix.inputs[0])
 t.links.new(transparent.outputs[0],mix.inputs[-2]);t.links.new(e.outputs[0],mix.inputs[-1])
 t.links.new(mix.outputs[0],next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
 return m
def card(p,w,h,m,vertical=True):
 v=[(u*w,0,v*h) if vertical else (u*w,v*h,0) for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
 o=geo('Light card' if vertical else 'Contact shadow',v,[(0,1,2,3)],m);o.location=p
 uv=o.data.uv_layers.new()
 for j,t in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[j].uv=t
 return o
halo=radial('Sodium','ff8929',1.14)
for x,y,z in lamps:card((x,y-1.11,z),5.45,5.45,halo)
card((-1.32,8.48,5.81),5.2,3.8,radial('Ice','229be9',.61))
shadowmat=radial('Occlusion','090c19',1,False)
shadows=[[card((0,0,.014+.001*i),1,1,shadowmat,False) for i in range(3)] for a in actors]
def flash(p,scale):
 items=[card(p,3.7*scale,3.7*scale,radial('Impact','ff9226',1.26))]
 for j in range(22):
  t=j*2*pi/22+rng.uniform(-.07,.07)
  u=V((cos(t),0,sin(t)));v=V((-sin(t),0,cos(t)))
  r=rng.uniform(.28,.61);w=rng.uniform(.014,.064)
  if abs(u.z)<.26 and u.x<0:continue
  o=geo('Ink burst',[(u*r+v*w)*scale,(u*(r+rng.uniform(.34,1.42)))*scale,(u*r-v*w)*scale],[(0,1,2)],'fff7cb' if j%3 else 'ffa334')
  o.location=p;items.append(o)
 return items
fx=[(92,flash((-1.03,-.69,4.82),.73)),(180,flash((.82,-.79,4.79),.86))]
for frame,p in [(116,(-1.6,-1.34,.04)),(203,(5.66,1.38,.05))]:
 drops=[]
 for j in range(20):
  x=rng.uniform(-1.9,1.9);z=rng.uniform(.13,.62)
  ob=rod('Splash',(x*.82,0,z*.82),(x,0,z),.026,'829dbb',4,.007)
  ob.location=p;drops.append(ob)
 fx.append((frame,drops))
def detail(f,plans,poses):
 for i,a in enumerate(actors):
  marks=poses[i][1]
  l,r=marks['foot.L'],marks['foot.R']
  for j,o in enumerate(shadows[i]):
   p=[l,r,(l+r)*.5][j]
   o.location=(p.x,p.y-.075,.017+.002*j)
   o.scale=(.89,1.15,1) if j<2 else (2.34,1.15,1)
   if i==1 and j==2:
    u=E(f,192,204);o.location.x+=2.11*u;o.location.y+=.74*u
    o.scale.x+=3.8*u;o.scale.y+=.94*u;o.rotation_euler.z=.33*u;key(o,'rotation_euler')
   if i==0 and j==2:
    u=pulse(f,100,117,146,161);o.location.x+=.59*u;o.location.y-=.53*u;o.scale.y+=1.36*u
   key(o,'location','scale')
  def tri(t,w=2):return max(0,1-abs(f-t)/w)
  if i==0:
   pain=pulse(f,92,95,130,142)
   v={'blink':max(tri(47),pain,tri(172),tri(219)),'raise.L':.7*pulse(f,44,55,60,74),'smile':.56*E(f,210,239),'smirk':.45*E(f,208,238),'open':.52*pulse(f,93,96,108,119)+.31*pulse(f,173,179,187,197),'frown':.76*pulse(f,68,85,157,167),'lower.L':.62*pulse(f,130,144,195,223),'lower.R':.62*pulse(f,130,144,195,223),'right':.64*pulse(f,37,48,57,65)+.39*E(f,209,221)}
  elif i==1:
   v={'blink':max(tri(76),E(f,182,185)),'open':.53*pulse(f,63,69,71,76)+.56*pulse(f,81,89,95,106)+.7*pulse(f,179,185,198,205),'smile':.84*pulse(f,104,121,139,159),'smirk':.6*pulse(f,104,123,136,157),'lower.L':.61*(1-E(f,162,175)),'lower.R':.64*(1-E(f,162,175)),'raise.L':E(f,167,179),'raise.R':E(f,167,179),'wide':pulse(f,166,177,181,184)}
  else:
   shock=E(f,182+i,188+i)
   v={'blink':tri(73+i*12),'wide':shock,'raise.L':.98*shock,'raise.R':.81*shock,'smile':.82*pulse(f,49,76,151,177),'open':shock*(.89 if i==2 else .65)+.34*pulse(f,100,120,146,165),'left':(.5 if i==2 else .35)*pulse(f,187,201,218,237)}
  for k,x in v.items():a[k]=float(x);key(a,'["'+k+'"]')
  a.update_tag()
 for start,items in fx:
  if f in (1,start-1,start,start+1,start+2,start+3,start+4,start+5):
   step=f-start
   u=0 if step<0 or step>=4 else [.57,1,1.11,.63][step]
   if start==92 and step>=2:u=0
   for o in items:
    o.scale=(u,u,u);key(o,'scale')

