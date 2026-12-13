import bpy as b, sys, numpy as np
from mathutils.bvhtree import BVHTree
s=b.context.scene;deps=b.context.evaluated_depsgraph_get()
actors=[b.data.objects[n] for n in ('Hero','Rook','Ash','Wire')]
def points(o):
 o=o.evaluated_get(deps)
 v=np.empty(len(o.data.vertices)*3,dtype=np.float32);o.data.vertices.foreach_get('co',v)
 M=np.array(o.matrix_world)
 return v.reshape(-1,3)@M[:3,:3].T+M[:3,3]
def hull(o):
 ob=o.evaluated_get(deps)
 return BVHTree.FromPolygons(points(o),[p.vertices[:] for p in ob.data.polygons])
def floor(a):
 hits={}
 for o in a.children:
  if o.type!='MESH':continue
  z=points(o)[:,2].min()
  if z<-.015:hits[o.name]=round(float(z),3)
 return hits
for f in [1,11,30,44,55,64,78,87,89,90,91,92,93,94,95,101,108,113,116,118,123,128,134,145,151,157,164,170,174,176,178,179,180,181,182,183,184,185,188,194,199,202,203,205,209,215,240]:
 s.frame_set(f)
 a=actors[0 if f<185 else 1]
 hits=floor(a)
 if hits: print('floor',f,hits)
 if 86<f<99 or 175<f<189:
  i=0 if f<100 else 1;L='.L' if not i else '.R'
  h=b.data.objects[('Head','Rook_Head')[i]];hv=hull(h)
  punch=[o for o in actors[1-i].children if any(t in o.name for t in ('Palm','Knuckle','Thumb','Arm')) and L in o.name]
  vv=np.vstack([points(o) for o in punch])
  ctr=points(h).mean(axis=0)
  print(f,'head center distance',round(float(np.linalg.norm(vv-ctr,axis=1).min()),3),'contact',[o.name for o in punch if hv.overlap(hull(o))])
print('camera',s.camera.name,'duration',s.frame_end,'packed',bool(b.data.images.get('Rain on asphalt').packed_file))

