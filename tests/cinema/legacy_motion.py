"""Re-bake v0.4.0 controls in memory and compare every frame. Run in Blender."""
from pathlib import Path
import sys

import bpy
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"), str(root/"engine/studio"), str(root)]
import director
from acting import act, tracks
from story import profiles

story = director.contract.compile_story(director.load_story(root/"stories/tram_v2.json"))
scene, = story["scenes"]
cfg = profiles(story)
bpy.ops.wm.open_mainfile(filepath=str(root/"assets/animations/tram_v2.blend"),
                         load_ui=False, use_scripts=False)
s = bpy.context.scene
cast = {role:bpy.data.objects["Cast."+role] for role in scene["cast"]}
assert not tracks(cast, scene, cfg, story["fps"])
assert s.frame_end == scene["length"] == 300


def controls():
    values = []
    for obj in cast.values():
        values.extend(obj.location)
        values.extend(obj.rotation_quaternion)
        for bone in obj.pose.bones:
            values.extend(bone.rotation_quaternion)
            values.extend(bone.scale)
    return np.array(values)


reference = []
for f in range(1, s.frame_end+1):
    s.frame_set(f)
    reference.append(controls())
s.frame_set(1)
peak = 0.
for f, expected in enumerate(reference, 1):
    act(cast, scene, f, cfg, {}, None, 0, story["fps"])
    delta = np.max(np.abs(expected-controls()))
    assert delta < 1e-5, (f, delta)
    peak = max(peak, delta)
print("OK", len(reference), "frames", len(expected), "controls per frame, max difference", peak)
