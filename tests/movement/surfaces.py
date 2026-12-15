"""Broad-phase AABB and triangle intersections between distinct performers or cover.
A surface intersection is a candidate for review. It does not measure force or depth.
"""
from pathlib import Path
import sys
import json
from itertools import combinations
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.cinema.contact_review import mesh


def candidates(scene,objects,frame):
    scene.frame_set(frame)
    deps=bpy.context.evaluated_depsgraph_get()
    groups={}
    cache={}
    def tree(obj,xyz):
        if obj not in cache:
            faces=[p.vertices[:] for p in obj.evaluated_get(deps).data.polygons]
            cache[obj]=BVHTree.FromPolygons(xyz.tolist(),faces)
        return cache[obj]
    for role,children in objects.items():
        patches=[]
        for o in children:
            if not len(o.evaluated_get(deps).data.polygons):continue
            pts=mesh(o,deps)
            patches.append((o,pts,pts.min(axis=0),pts.max(axis=0)))
        if patches: groups[role]=patches
    for a,b in combinations(groups,2):
        boxes=groups[b]
        bottom=np.stack([entry[2] for entry in boxes])
        top=np.stack([entry[3] for entry in boxes])
        for obj,xyz,lo,hi in groups[a]:
            for i in np.flatnonzero(((lo<=top)&(bottom<=hi)).all(axis=1)):
                other,points,*_=boxes[i]
                hits=tree(obj,xyz).overlap(tree(other,points))
                if hits:
                    yield [frame,obj.name,other.name,len(hits)]


def audit(path,start,end,dest):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    if not s.frame_start<=start<=end<=s.frame_end:raise ValueError("Check frame limits")
    groups={rig["motion_role"]:[o for o in rig.children_recursive if o.type=="MESH" and not o.hide_render]
            for rig in s.objects if rig.type=="ARMATURE" and "motion_role" in rig}
    if "Cover" in s.objects: groups["set"]=[s.objects["Cover"]]
    if len(groups)<2:raise ValueError("Need a pair or cover")
    with dest.open('x',encoding='utf8') as fp:
        rows=[item for f in range(start,end+1) for item in candidates(s,groups,f)]
        json.dump(rows,fp)
    print(path.stem,len(rows),flush=True)

if __name__=="__main__":
    args=sys.argv[sys.argv.index('--')+1:]
    for i in range(0,len(args),4):
        path,lo,hi,dest=args[i:i+4]
        audit(Path(path),int(lo),int(hi),Path(dest))
