"""One editable, camera-ready character file per library identity."""

import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "cinema"), str(here.parent / "studio"), str(here.parents[1])]
from story import *
from geometry import *
import acting, wardrobe, portrait, lighting, effects
from skeleton import rz

job = Path(sys.argv[sys.argv.index("--") + 1])
pack = read(job / "pack.json")
if (job / "designs.json").is_file():
    pack["designs"] = read(job / "designs.json")
only = sys.argv[sys.argv.index("--") + 2 :]
for who, identity in pack["identities"].items():
    if only and who not in only:
        continue
    out = job / "lab" / identity
    out.mkdir(exist_ok=True, parents=True)
    b.ops.wm.open_mainfile(filepath=str(ROOT / C["characters"]["hero"]["model"]))
    s = b.context.scene
    src = b.data.objects["Hero"]
    cam = s.camera
    sun = next(o for o in s.objects if o.type == "LIGHT")
    a, c, keys = wardrobe.create(src, who, pack)
    for o in [*src.children, b.data.objects["Contact"], src]:
        b.data.objects.remove(o, do_unlink=True)
    portrait.paint()
    s.render.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = 8
    s.render.fps = 30
    s.render.fps_base = 1
    s.render.resolution_x = 1280
    s.render.resolution_y = 720
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.frame_start = 1
    s.frame_end = 120
    s.render.filepath = "//frames/"
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 2
    sun.rotation_euler = V((0.74, 0.53, -0.76)).to_track_quat("-Z", "Y").to_euler()
    rim = lighting.lamp("Edge", "SUN", (1, 4, 8), (-0.7, -1, -0.1))
    lights = lighting.setup(s, sun, rim)
    lighting.apply(
        s, lights, {"location": "empty", "lighting": {"scheme": "day", "fill": 0.72, "rim": 1.26}}, 1, 120
    )
    sky = s.world.node_tree.nodes.get("Background").inputs[0]
    for frame in (1, 120):
        sky.default_value = col("788699")
        sky.keyframe_insert(data_path="default_value", frame=frame)
    cam.data.type = "ORTHO"
    cam.data.dof.use_dof = False
    # Turntable uses a stationary rig and an orbiting portrait camera.
    stage = lathe(
        "Stage", [(0, 0, -0.168, 4.52, 4.52), (0, 0, -0.026, 4.52, 4.52)], "4c5a70", n=96, outline=0
    )
    lathe(
        "Stage line", [(0, 0, -0.114, 4.541, 4.541), (0, 0, -0.081, 4.541, 4.541)], "dfb376", n=96, outline=0
    )
    shad = effects.contacts([who])
    sc = dict(
        cast={who: [0, 0, 0]},
        length=120,
        locomotion={},
        emotions=[
            dict(actor=who, at=i, end=i + 8, name=emotion, blend=2)
            for i, emotion in [(17, "doubt"), (26, "anger"), (35, "fear"), (44, "smile")]
        ],
        actions=[
            dict(actor=who, do="walk", at=55, end=90, to=[0, -2.16]),
            dict(actor=who, do="turn", at=91, end=109, angle=44),
            dict(actor=who, do="cross", at=97, end=120, blend=6),
        ],
    )
    people = {who: a}
    profiles_ = {who: c}
    paths = acting.tracks(people, sc, profiles_, 30)
    poses = {
        1: "Front",
        5: "Three quarter",
        9: "Side",
        13: "Rear",
        21: "Doubt",
        30: "Anger",
        39: "Fear",
        48: "Smile",
        69: "Walk",
        114: "Fold",
    }
    for f, key in poses.items():
        s.timeline_markers.new(key, frame=f)
    for f in range(1, 121):
        marks = acting.act(people, sc, f, profiles_, {}, {who: keys}, 0, 30, paths)
        effects.feet(shad, marks, f)
        wardrobe.wind(a, f, f, 0.19 if f >= 54 else 0.0)
        close = 17 <= f <= 52
        point = marks[who]["face"].copy() if close else V((0, a.location.y * 0.76, 3.15 * c["height"]))
        angle = 0 if f < 5 else 43 if f < 9 else 90 if f < 13 else 180 if f < 17 else 9 if close else -18
        cam.location = point + rz(angle) @ V((0, -15, 0.52 if not close else 0))
        cam.rotation_euler = (point - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = 4.85 * c["height"] if close else 13.41 * c["height"]
        effects.insert(cam, f, "location", "rotation_euler")
        effects.insert(cam.data, f, "ortho_scale")
    s.render.use_file_extension = True
    s.frame_set(5)
    b.context.view_layer.objects.active = a
    b.ops.wm.save_as_mainfile(filepath=str(out / (identity + ".blend")))
    for f, key in poses.items():
        s.frame_set(f)
        s.render.filepath = str(out / (key + ".png"))
        b.ops.render.render(write_still=True)
        print(identity, key, flush=True)
