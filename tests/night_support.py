"""Verify independent world-space support contacts in a reopened scene."""
import bpy as b
from pathlib import Path
from mathutils import Vector
from math import *
s=b.context.scene
actors=[b.data.objects[n] for n in ('Hero','Rook','Ash','Wire')]
# Constant planted phases derived from step boundaries, excluding transfers to toe.
windows=[
 [('L',1,7),('R',8,19),('L',20,31),('R',32,94),('L',44,102),('L',112,166),('R',167,240),('L',179,240)],
 [('L',1,28),('R',1,38),('L',39,48),('R',49,58),('L',59,187),('R',69,85),('R',92,187)],
 [('L',1,34),('R',1,22),('R',35,47),('L',48,60),('R',61,240),('L',73,240)],
 [('L',1,33),('R',1,44),('L',45,55),('R',56,66),('L',67,240),('R',78,240)]]
track={};min_sep=100;peak={}
for f in range(1,241):
 s.frame_set(f)
 for i,a in enumerate(actors):
  for side,start,end in windows[i]:
   if start<=f<=end:
    p=a.pose.bones['foot.'+side]
    pts=(a.matrix_world@p.head,a.matrix_world@p.tail)
    k=a.name,side,start,end
    if f==start:track[k]=pts
    drift=max((pos-base).length for pos,base in zip(pts,track[k]))
    if k not in peak or drift>peak[k][0]:peak[k]=drift,f
 for i in range(len(actors)):
  for j in range(i):
   a=actors[i];c=actors[j]
   def center(ob):
    p=ob.pose.bones['head']
    return ob.matrix_world@p.center
   l=(center(a)-center(c)).length
   if l<min_sep:min_sep=l;pair=(a.name,c.name,f)
print('Closest head centers',pair,min_sep)
for k,v in peak.items():print(*k,'drift',*v)
print('Peak',max(peak.values()),'windows',len(peak))

