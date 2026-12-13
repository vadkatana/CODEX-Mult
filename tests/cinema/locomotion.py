"""Run in Blender 5.2, factory startup. No audio models or rendering."""
from copy import deepcopy
from math import cos, radians
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"),str(root/"engine/studio"),str(root)]
import director
from acting import animate, tracks
from skeleton import V, X, Z, rz
from support import constrained
from stride import capture, DATA, roll

lab = director.load_story(root/"stories/animation_lab.json")
original = director.load_story(root/"stories/tram_v2.json")
change = director.load_story(root/"stories/tram_41.json")
raw = deepcopy(change)
raw["scenes"][0].pop("locomotion")
raw["id"] = original["id"]
assert raw == original
reference = director.read(root/"docs/media/plan.json")
assert director.contract.compile_story(original) == reference
assert director.contract.compile_story(change)["scenes"][0]["cameras"] == reference["scenes"][0]["cameras"]
for invalid in [True, {"brake":0}, {"change":-1}, {"start":3.5}, {"turn":"5"}, {"through":1}, {"blend":True}]:
    bad = deepcopy(lab)
    bad["scenes"][0]["locomotion"] = invalid
    try:
        director.validate(bad)
    except ValueError:
        continue
    raise AssertionError(invalid)
for kind in ("walk","run","sprint"):
    p0,q0 = capture(kind, 0)
    p1,q1 = capture(kind, 2-1e-5)
    assert (p1-p0).length < .001
    assert min(abs(q0[k].normalized().dot(q1[k].normalized())) for k in q0) > .9999
    assert len(DATA[kind]["knots"]) >= 20
    # In T-space, at left impact the left arm trails and the left thigh leads.
    assert (q0["upper_arm.L"] @ X).y > 0 and (q0["thigh.L"] @ -Z).y < 0

bpy.ops.wm.open_mainfile(filepath=str(root/"assets/characters/character_v2.blend"),
                         load_ui=False,use_scripts=False)
rig = bpy.data.objects["Cast.max"]
profile = lab["characters"]["max"]
assert not tracks({"max":rig},original["scenes"][0],{"max":profile},30)


def samples(events, length, **options):
    scene = dict(cast={"max":[0,0,0]},length=length,locomotion=options,
                 actions=[dict(actor="max",**a) for a in events])
    track = tracks({"max":rig},scene,{"max":profile},30)["max"]
    for f in range(1,length+1):
        args = animate("max",rig,scene,f,profile,{},0,30,track)[0]
        basis, marks = constrained(rig,**args)
        assert max(marks["error.L"],marks["error.R"]) < .001, (f,marks)
        yield args, basis, marks


for angle in (45,-45,90,-90,180,-180):
    prev = None
    for args, basis, marks in samples([dict(do="turn",at=1,end=37,angle=angle)],37):
        pos, rot = args["info"][:2]
        assert "flat" in args["contacts"].values()
        if prev is not None:
            old, before, previous = prev
            assert abs(old["info"][1].dot(rot)) > cos(radians(5))
            for sign, side in ((1,".L"),(-1,".R")):
                if args["contacts"][sign] == old["contacts"][sign] == "flat":
                    assert (marks["foot"+side]-previous["foot"+side]).length < .0001
                    assert abs((rot@args["soles"][sign]).dot(old["info"][1]@old["soles"][sign])) > .99999
                assert abs(before["shin"+side].dot(basis["shin"+side])) > .98
        prev = args,basis,marks
    assert abs(rz(angle).dot(rot)) > .99999
    print("planted turn",angle)

for kind, distance in (("walk",5.),("brisk",7.),("run",12.),("sprint",16.)):
    event = dict(do=kind,at=1,end=61,to=[0,-distance])
    frames = list(samples([event],61,through=True))
    contacts = [r[0]["contacts"] for r in frames]
    if kind in ("run","sprint"):
        assert all("swing" in x.values() for x in contacts[5:-5])
    flight = sum(all(v == "swing" for v in x.values()) for x in contacts)
    assert bool(flight) == (kind in ("run","sprint"))
    roots = [r[0]["info"][0] for r in frames]
    assert roots[-2].y-roots[-1].y > distance/120
    assert abs(roots[-1].y+distance) < .1
    print(kind,"through cut",flight)
    stop = list(samples([event],67,through=False))
    assert abs(stop[-1][0]["info"][0].y+distance)<.001
    assert set(stop[-1][0]["contacts"].values()) == {"flat"}
    roots = [r[0]["info"][0] for r in stop]
    accel = max((x-2*y+z).length for x,y,z in zip(roots,roots[1:],roots[2:]))
    print(kind,"brake",accel)
    assert accel < .17
idle = list(samples([dict(do="walk",at=1,end=60,to=[0,0])],60))
assert all(set(a["contacts"].values())=={"flat"} for a,_,_ in idle)
kneel = list(samples([dict(do="fall",at=7,end=26),dict(do="rise",at=34,end=58)],60))
for i, (args, _, marks) in enumerate(kneel,1):
    assert args["contacts"][1] == "flat"
    if 7 < i < 26 or 34 < i < 58:
        # A freed shoe can still drag if only the ankle is lifted.
        height = marks["foot.R"].z - roll(args["rock"], 1).z
        assert args["contacts"][-1] == "swing" and height > .002, (i,height)
    if 26 <= i <= 34:
        assert args["contacts"][-1] == "toe"
        assert (marks["foot.R"]-kneel[25][2]["foot.R"]).length < .0001
reach = dict(do="reach",at=1,end=30,point=[-1.42,-1.34,4.35],blend=6)
poses = list(samples([reach],30))
assert max((m["hand.R"]-V(reach["point"])).length for _,_,m in poses[6:-6]) < .001
print("OK: clips, planted turns, gait, stop, cut, kneel, stationary path and hand contact")
