"""Compile a private cast manifest into inspectable Blender actions and fast playblasts."""

import argparse, json, sys, os, shutil
from pathlib import Path
import bpy as b

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "engine/studio"), str(ROOT / "engine/cinema")]
from engine.production import library
from engine.movement.body import Skeleton
from engine.movement.ground import constrain_train
from engine.movement.gait import locomotion, WALL, distance
from engine.movement.timing import ramp
from skeleton import V
from stride import SIDES

TESTS = {
    "walk": (98, ["walker"]),
    "brake": (114, ["walker"]),
    "exchange": (132, ["lead", "partner"]),
    "impact": (99, ["lead", "partner"]),
    "flight": (114, ["partner"]),
}


def mat(name, rgb):
    m = b.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    node = m.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*rgb, 1)
    node.inputs["Roughness"].default_value = 1
    return m


def block(name, xyz, size, material):
    b.ops.mesh.primitive_cube_add(size=1, location=xyz)
    ob = b.context.object
    ob.name = name
    ob.dimensions = size
    ob.data.materials.append(material)
    return ob


def stage(test, n):
    s = b.context.scene
    s.frame_start = 1
    s.frame_end = n
    s.world = b.data.worlds.new("Slate")
    s.world.color = (0.24, 0.27, 0.39)
    s.view_settings.view_transform = "Standard"
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x = 640
    s.render.resolution_y = 360
    s.render.resolution_percentage = 100
    s.render.fps = 30
    s.render.fps_base = 1
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.compression = 11
    s.render.use_persistent_data = True
    s.eevee.taa_render_samples = 3
    s.eevee.use_shadows = False
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 1
    b.ops.object.camera_add()
    s.camera = b.context.object
    s.camera.data.type = "ORTHO"
    s.camera.rotation_mode = "QUATERNION"
    b.ops.object.light_add(type="SUN", location=(1, -5, 9), rotation=(0.76, -0.55, -0.3))
    b.context.object.data.energy = 2.65
    b.context.object.data.use_shadow = False
    floor = mat("Floor", (0.21, 0.26, 0.33))
    ruler = mat("Divisions", (0.068, 0.095, 0.15))
    stripe = mat("Marks", (0.8, 0.52, 0.21))
    edge = mat("Edge", (0.28, 0.35, 0.47))
    block("Deck", (0, 0, -0.106), (380, 380, 0.2), floor)
    for i in range(-28, 29, 2):
        block("Division", (i, 0, -0.001), (0.019, 74, 0.006), ruler)
        block("Measure", (i, -2.62, 0.002), (0.06, 0.32, 0.007), stripe)
    for i in [-6, -2.36, 2.36, 6, 10, 14, 18, 22, 26]:
        block("Line", (0, i, -0.001), (73, 0.024, 0.006), ruler)
    if test == "brake":
        block("Cover", (WALL + 0.4, 0.99, 2.33), (0.8, 3.8, 4.66), ruler)
        block("Cap", (WALL + 0.4, 0.99, 4.71), (0.8, 3.8, 0.1), edge)
        block("Band", (WALL + 0.4, -0.92, 3.67), (0.8, 0.025, 0.17), stripe)
    return s


def shade(rigs):
    base = mat("Support", (0.049, 0.064, 0.092))
    shades = {}
    for role in rigs:
        for _, side in SIDES:
            b.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=8)
            o = b.context.object
            o.name = "Support " + role + side
            o.data.materials.append(base)
            shades[role, side] = o
    return shades


def frame_camera(cam, test, f, actors):
    if test in ("walk", "brake"):
        run = test == "brake"
        x = distance(f, run)
        focus = V((x + (0.66 if run else 0.28), 0, 3.05 - 0.68 * ramp(f, 56, 85) * run))
        offset = V((9.6 if not run else 7 - 4 * ramp(f, 41, 90), -19, 4.25))
        width = 13.7 if not run else 15.6 - 2.85 * ramp(f, 46, 87)
    else:
        from engine.movement.stunts import framing

        focus, offset, width = framing(test, f, actors)
    cam.location = focus + offset
    q = (-offset).to_track_quat("-Z", "Y")
    if cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.rotation_quaternion = q
    cam.data.ortho_scale = width
    for key in ["location", "rotation_quaternion"]:
        cam.keyframe_insert(data_path=key, frame=f)
    cam.data.keyframe_insert(data_path="ortho_scale", frame=f)


def compile_test(cast, job, name, integrated=False):
    n, roles = TESTS[name]
    b.ops.wm.read_factory_settings(use_empty=True)
    s = stage(name, n)
    rigs = {}
    for role in roles:
        item = cast[role]
        identity = item["identity"]
        rigs[role] = Skeleton(library.load_rig(library.asset_file(identity, item["model"]), identity))
        rigs[role].rig["motion_role"] = role
    for sk in rigs.values():
        constrain_train(sk.rig)
    shades = shade(rigs)
    if name not in ("walk", "brake"):
        from engine.movement.stunts import choreograph
    plan = None
    if integrated:
        from engine.movement.performance import Performance

        plan = Performance(name, n, rigs)
    events = []
    frames = []
    for f in range(1, n + 1):
        if name in ("walk", "brake"):
            poses = {"walker": locomotion(f, name == "brake", plan)}
        else:
            poses = choreograph(name, f, rigs, events)
        if plan:
            plan.apply(f, poses)
        marks = {role: sk.bake(poses[role], f) for role, sk in rigs.items()}
        if plan:
            plan.record(f, marks)
        for (role, side), o in shades.items():
            pos = marks[role]["foot" + side]
            o.location = pos.copy()
            o.location.z = 0.014
            w = max(0.001, 1 - max(0, pos.z - rigs[role].sole) * 1.13)
            o.scale = (0.63 * w, 0.34 * w, 0.008)
            o.keyframe_insert(data_path="scale", frame=f)
            o.keyframe_insert(data_path="location", frame=f)
        frame_camera(s.camera, name, f, marks)
        frames.append(
            {k: {a: list(v) if isinstance(v, V) else v for a, v in m.items()} for k, m in marks.items()}
        )
    for f, label in events:
        s.timeline_markers.new(label, frame=f)
    for a in b.data.actions:
        for layer in a.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for k in fc.keyframe_points:
                            k.interpolation = "LINEAR"
    s.frame_set(1)
    s.render.filepath = "//" + name + "/"
    s["movement_test"] = name
    (job / (name + ".json")).write_text(
        json.dumps(dict(events=events, frames=frames, performance=plan.report if plan else None)),
        encoding="utf-8",
    )
    b.ops.wm.save_as_mainfile(filepath=str(job / (name + ".blend")), compress=True)
    print("BAKED", name, n, flush=True)


def render(job, name):
    b.ops.wm.open_mainfile(filepath=str(job / (name + ".blend")), load_ui=False, use_scripts=False)
    s = b.context.scene
    assert s["movement_test"] == name
    out = job / name
    out.mkdir(exist_ok=True)
    s.render.filepath = str(out) + "/"
    s.render.use_overwrite = False

    def guard(scene, *_):
        flag = os.getenv("TF_PRESSURE")
        if (
            (job / "STOP").exists()
            or (flag and Path(flag).exists())
            or shutil.disk_usage(out).free < 2 * 1024**3
        ):
            print("Interrupted between frames", flush=True)
            os._exit(2)

    b.app.handlers.render_pre.append(guard)
    b.ops.render.render(animation=True)
    b.app.handlers.render_pre.remove(guard)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cast", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("tests", nargs="+", choices=TESTS)
    parser.add_argument(
        "--integrated", action="store_true", help="Use local motion bank and contact layers"
    )
    parser.add_argument("--mode", choices=("compile", "preview", "both"), default="both")
    cli = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    cast = json.loads(cli.cast.read_text(encoding="utf-8-sig"))
    job = cli.folder.resolve()
    job.mkdir(exist_ok=True, parents=True)
    for test in cli.tests:
        if cli.mode != "preview":
            if (job / (test + ".blend")).exists() or (job / test).exists():
                raise FileExistsError("Use a new revision")
            compile_test(cast, job, test, cli.integrated)
        if cli.mode != "compile":
            render(job, test)


if __name__ == "__main__":
    main()
