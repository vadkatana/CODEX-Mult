controls={}
def faceY(x,z):return -.658*sqrt(max(.03,1-(x/.677)**2-((z-5.4)/.655)**2))
def key(o,name,fn):
 if not o.data.shape_keys:o.shape_key_add(name='Basis')
 k=o.shape_key_add(name=name,from_mix=False)
 for a in k.data:
  x,y,z=a.co;X,Z=fn(x,z);a.co=(X,y+faceY(X,Z)-faceY(x,z),Z)
 controls[name]=0.
for d,L in [(1,'.L'),(-1,'.R')]:
 eye=oval('Eye'+L,.218*d,-.614,5.363,.045,.04,.119,black,'head',0)
 key(eye,'blink',lambda x,z:(x,5.36+.08*(z-5.36)))
 key(eye,'left',lambda x,z:(x+.081,z))
 key(eye,'right',lambda x,z:(x-.081,z))
 key(eye,'wide',lambda x,z:(x,5.36+1.33*(z-5.36)))
 pts=[]
 for i in range(10):
  x=d*(.075+.037*i);z=5.466+.014*i
  pts.append((x,faceY(x,z)-.014,z,.044-.0012*i))
 brow=line('Brow'+L,pts,black,'head')
 key(brow,'raise'+L,lambda x,z:(x,z+.161))
 key(brow,'worry'+L,lambda x,z:(x,z+.199-(abs(x)-.075)*.75))
 key(brow,'lower'+L,lambda x,z:(x,z-.063))
mouth=line('Mouth',[(x,faceY(x,5.136)-.026,5.136,.014) for x in [(i-8)*.018 for i in range(17)]],black,'head')
key(mouth,'smile',lambda x,z:(x*1.14,z+.081*(x/.168)**2-.02))
key(mouth,'frown',lambda x,z:(x,z-.07*(x/.168)**2+.02))
key(mouth,'smirk',lambda x,z:(x,z+.21*x))
key(mouth,'open',lambda x,z:(x,z+(z-5.136)*9*sqrt(max(0,1-(x/.145)**2))))
presets={'neutral':{},'smile':{'smile':1,'raise.L':.4,'raise.R':.4},'anger':{'lower.L':.85,'lower.R':.85,'open':.54,'frown':.7},'surprise':{'open':1,'wide':1,'raise.R':1,'raise.L':1},'fear':{'worry.L':1,'worry.R':1,'wide':1,'open':.66,'frown':.6},'sad':{'worry.R':.86,'worry.L':.86,'frown':1},'confident':{'smile':.56,'smirk':.74},'doubt':{'raise.L':.87,'right':.52,'smirk':.55},'squint':{'blink':.72,'lower.R':.65,'lower.L':.65},'blink':{'blink':1}}




