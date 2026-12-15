"""Compile reusable 3D tracks to a native editable Blender timeline. Never render implicitly."""

import sys, json, os
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "cinema"), str(here.parent / "studio"), str(here.parents[1])]
from story import *
from geometry import *
import acting, wardrobe, portrait, lighting, effects, lot, blocking, camera
from effects import insert
from skeleton import smooth
from lot import W, M

job = Path(sys.argv[sys.argv.index("--") + 1])
pack = read(job / "pack.json")
if (job / "designs.json").is_file():
    pack["designs"] = read(job / "designs.json")
test = "--probe" in sys.argv
single = next((x for x in sys.argv[sys.argv.index("--") + 2 :] if not x.startswith("--")), None)
notes = read(job / "overrides.json") if (job / "overrides.json").exists() else {}
rows = pack["shots"]
d = pack["story"]
total = rows[-1]["last"]
style = pack["direction"]
cues = read(job / "visemes.json") if (job / "visemes.json").exists() else {}
number = next((int(x[7:]) for x in sys.argv if x.startswith("--reel=")), None)
if number is not None:
    import reel
    s, reel_start, reel_end = reel.open_set(job, ROOT / C["characters"]["hero"]["model"], pack, number)
    actors, cfg, keys = {}, {}, {}
    for who in pack["actors"]:
        actors[who], cfg[who], keys[who] = wardrobe.create(None, who, pack)
    cam = s.camera
    lights = [o for o in s.objects if o.type == "LIGHT"]
    power = [o.data.energy for o in lights]
else:
    b.ops.wm.open_mainfile(filepath=str(ROOT / C["characters"]["hero"]["model"]))
    s = b.context.scene
    src = b.data.objects["Hero"]
    cam = s.camera
    sun = next(o for o in s.objects if o.type == "LIGHT")
    actors = {}
    cfg = {}
    keys = {}
    for who in pack["actors"]:
        actors[who], cfg[who], keys[who] = wardrobe.create(src, who, pack)
    for o in [*src.children, b.data.objects["Contact"], src]:
        b.data.objects.remove(o, do_unlink=True)
    portrait.paint()
    s.render.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = 8
    s.render.fps = 30
    s.render.fps_base = 1
    s.render.resolution_x, s.render.resolution_y = d["resolution"]
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.compression = 12
    s.frame_start = 1
    s.frame_end = total
    s.render.filepath = "//frames/"
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 2
    cam.data.type = "PERSP"
    cam.data.clip_end = 560
    cam.data.clip_start = 0.07
    cam.data.dof.use_dof = True
    sun.rotation_euler = V((0.66, 0.47, -0.82)).to_track_quat("-Z", "Y").to_euler()
    sun.data.use_shadow = False
    rim = lighting.lamp("Edge", "SUN", (1, 4, 8), (-0.7, -1, -0.1))
    lights = lighting.setup(s, sun, rim)
    lighting.apply(
        s,
        lights,
        {
            "location": "night_street",
            "lighting": {"scheme": "night", "key": 1.26, "fill": 1.68, "rim": 1.52, "haze": 0},
        },
        1,
        total,
    )
    power = [o.data.energy for o in lights]
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.36
prev = set(s.objects)
cars, solid, projector = lot.make(style.get("stage", {}))
if style.get("stage", {}).get("props"):
    from engine.production import set_assets
    props = style["stage"]["props"]
    if set_assets.validate(props) != pack.get("asset_hashes"):
        raise ValueError("Set asset versions changed, recompile the pack")
    placed, usage = set_assets.place(props, M)
    from math import sqrt
    from engine.production import drop
    for name, item in props.items():
        if "drop" not in item:
            continue
        impulses = drop.bake(placed[name], item, total, M)
        if style.get("reveal_drops"):
            for child in placed[name].children_recursive:
                effects.show(child, item["drop"]["at"], total, total)
        if item["drop"].get("dust"):
            at = impulses[0]["frame"]
            x, y = item["point"][:2]
            floor = item["drop"].get("floor", 0)
            radius = min(.8, .12 + .06 * sqrt(impulses[0]["impulse"]))
            for side in (-1, 1):
                puff = lot.halo((x, y, floor), radius, radius*.45, "978373", .23, True)
                effects.show(puff, at, at+13, total)
                for i, size in ((0, .03), (4, 1), (10, .65), (14, .01)):
                    puff.location = W((x+side*radius*i/12, y, floor+radius*(.07+i/36)))
                    puff.scale = (size,)*3
                    insert(puff, at+i, "location", "scale")
    print("SET", usage, flush=True)
b.context.view_layer.update()
tree = camera.obstacles(
    [o for o in set(s.objects) - prev if not o.parent and o.name not in ["Breakaway roof", "Breakaway wall"]]
)
shadows = effects.contacts(actors)
if number is not None and style.get("shadow_stage"):
    shadow_rows = [row for row in rows if row["staging"].get("shadow")]
    if shadow_rows and s.frame_start <= shadow_rows[-1]["last"] and s.frame_end >= shadow_rows[0]["first"]:
        reel.shadow_stage(actors, style["shadow_stage"], shadow_rows[0]["first"], shadow_rows[-1]["last"], total)
contact_report = []
contact_rows = []
axis_samples = []
event_list = []
for shot in rows:
    for event in shot["staging"].get("events", []):
        F = shot["first"] + event["at"] - 1
        name = event["object"]
        event_list.append((F, event))
        if event["state"] == "debris" and name in solid:
            effects.show(solid[name], 1, F - 1, total)
        if event["state"] not in ("debris", "damaged", "crushed"):
            continue
        p = event["point"]
        for o, vel, radius in lot.fragment(p, F, 31 if event["state"] == "debris" else 11):
            effects.show(o, F, total, total)
            for step in (0, 5, 11, 17, 25, 32, 41, 59, 86):
                u = step / 30
                z = max(radius * 0.55, p[2] + vel.z * u - 5.7 * u * u)
                o.location = W((p[0] + vel.x * min(u, 1.42), p[1] + vel.y * min(u, 1.42), z))
                o.rotation_euler.x += 0.43 if z > radius else 0
                insert(o, F + step, "location", "rotation_euler")
        if name in cars and event["state"] == "debris":
            for i in range(3):
                b.ops.mesh.primitive_torus_add(
                    major_radius=M, minor_radius=0.049 * M, major_segments=56, minor_segments=6
                )
                torus = b.context.object
                torus.name = "Pressure front"
                torus.data.materials.append(emit(["b3deff", "f9eacf", "649ccf"][i]))
                torus.rotation_euler.y = pi / 2
                torus.location = W(p)
                effects.show(torus, F + i * 2, F + 13 + i * 2, total)
                for j in [0, 5, 13]:
                    torus.scale = (0.95, 0.27 + j * 0.169, 0.27 + j * 0.169)
                    torus.location.x = M * (p[0] + j * 0.115 - 0.7 + i * 0.26)
                    insert(torus, F + j + i * 2, "location", "scale")
        for i in range(3):
            puff = lot.halo((p[0] + i * 0.47, p[1], p[2]), 3, 2, "a58a69", 0.38, True)
            effects.show(puff, F, F + 37, total)
            for dt, scal in [(0, 0.02), (10, 1.15), (36, 0.001)]:
                puff.scale = (scal,) * 3
                puff.location.z = M * (p[2] + dt * 0.052)
                insert(puff, F + dt, "scale", "location")
print("SET ready", len(s.objects), flush=True)
continuous = {}
checks = []
carpos = {k: list(o.location / M) + [0] for k, o in cars.items()}
for ix, (row, sc) in enumerate(zip(rows, d["scenes"])):
    k = row["id"]
    start = row["first"]
    pair = sorted(row["staging"].get("axis", list(actors) if len(actors)==2 else []))
    n = row["frames"]
    r = row["staging"]
    if (single and single != k) or (number is not None and not reel_start <= ix + 1 <= reel_end):
        for name, path in r.get("objects", {}).items():
            carpos[name] = path[-1][1:]
        continuous = r.get("poses", {})
        continue
    if (job / "cancel").exists():
        sys.exit(0)
    print("BAKE", k, flush=True)
    s.timeline_markers.new(k + " · " + row["zone"], frame=start)
    walk = acting.tracks(actors, sc, cfg, 30)
    frames = {1, n, (n + 1) // 2}
    if r.get("cuts") or r.get("acting") or r.get("air"):
        frames.update(range(1,n+1))
        for cut in r.get("cuts",[]):
            s.timeline_markers.new(cut.get("reason", "Cut"),frame=start+cut["at"]-1)
    for beat in r.get("beats", []):
        from engine.production.sequence import window
        lo, hi = window(beat)
        frames.update(range(lo, hi+1))
        s.timeline_markers.new(beat["kind"], frame=start+beat["at"]-1)
    if r.get("contacts"):
        contact_rows.append(row)
        from engine.production import interaction
        for contact in r["contacts"]:
            hit, before, hold, after = interaction.timing(contact)
            frames.update(range(hit - before, hit + hold + after))
    if r.get("fade"):
        frames.add(n - r["fade"])
    if "insert" in r:
        frames.update([r["insert"][0] - 1, r["insert"][0]])
    for event in r.get("events", []):
        frames.update([max(1, event["at"] - 1), event["at"], min(n, event["at"] + 7)])
    if not test:
        frames.update(range(1, n + 1, 3))
        for line in sc["dialogue"]:
            frames.update(range(max(1, line["at"] - 1), min(n, line["end"] + 1) + 1))
        for e in r.get("objects", {}).values():
            frames.update(v[0] for v in e)
        for field in ("aim_track", "eye_track"):
            frames.update(v[0] for v in r.get(field, []))
        for e in r.get("paths", {}).values():
            frames.update(v[0] for v in e)
        for part in style.get("samples", {}).values():
            for num, lo, hi in part:
                if num == ix + 1:
                    frames.update(range(lo, hi + 1))
    if number is not None:
        take = reel.source_take(job, r)
        for seg in r.get("framing", []):
            frames.update([max(1, seg["at"] - 1), seg["at"]])
        if not test:
            frames.update(range(1, n + 1))
        elif r.get("take"):
            frames.update(range(1, n + 1, 15))
    for f in sorted(frames):
        F = start + f - 1
        shadow = r.get("shadow", False)
        marks = blocking.drive(actors, cfg, keys, cues, sc, row, f, F, walk, continuous)
        if r.get("contacts"):
            from engine.production import interaction
            contact_report.extend(interaction.inspect(row, f, marks, M))
        effects.feet(shadows, marks, F)
        for person, group in shadows.items():
            for o in group:
                o.hide_render = marks[person]["foot.L"].z > 1.82 or shadow
                insert(o, F, "hide_render")
        pos, focus = blocking.aim(cam, row, f, F, marks, notes)
        if number is not None:
            if take:
                pos, focus = reel.replay(cam, actors, marks, r, take, f, F)
            else:
                pos, focus = reel.picture(cam, r, marks, f, F) or (pos, focus)
            for actor, channels in r.get("controls", {}).items():
                reel.act(actors[actor], channels, f, F)
        if pair and f in (1, n):
            from engine.production import continuity
            axis_samples.append(continuity.sample(pair, marks, pos, F, k))
        for name, car in cars.items():
            path = r.get("objects", {}).get(name)
            x, y, z, rot = blocking.curve(path, f, carpos[name])
            state = row["start_state"].get(name, "intact")
            for e in r.get("events", []):
                if e["object"] == name and f >= e["at"]:
                    state = e["state"]
            if state in ("damaged", "crushed"):
                rot = 6
                z = max(0.13, z)
            car.location = W((x, y, z))
            car.rotation_euler.y = radians(rot)
            for who, pose in r.get("poses", {}).items():
                if state == "held" and pose in ("lift", "throw"):
                    hand = marks[who]["hand.L"]
                    offset = blocking.curve(r.get("grip_track"), f, r.get("grip", [1.88, 0.07, -0.231]))
                    grip = hand + W(offset)
                    alpha = smooth((f - 31) / 16) if pose == "lift" else 1 - smooth((f - 44) / 26)
                    car.location = car.location.lerp(grip, alpha)
            car.scale = {
                "debris": (0.0001,) * 3,
                "damaged": (0.91, 1, 0.88),
                "crushed": (0.79, 1.14, 0.49),
            }.get(state, (1, 1, 1))
            insert(car, F, "location", "rotation_euler", "scale")
        if f in (1, n):
            projector.data.energy = 129000 if shadow else 0
            insert(projector.data, F, "energy")
            for lamp, energy in zip(lights, power):
                lamp.data.energy = 0 if shadow else energy
                insert(lamp.data, F, "energy")
        fade = r.get("fade", 0)
        base_exposure = r.get("exposure", -0.08) if number is not None else 0.09
        fade_weight = smooth(1 - (n - f) / fade) if fade else 0
        if number is not None:
            s.view_settings.exposure = base_exposure - 15 * fade_weight
        else:
            s.view_settings.exposure = -9 * fade_weight if fade else base_exposure
        if f in (1, n) or fade:
            insert(s.view_settings, F, "exposure")
        if (f in (1, n, (n + 1) // 2) or f % 15 == 0) and tree:
            ray = focus - pos
            if tree.find_nearest(pos, 0.14)[0] is not None:
                checks.append([k, f, "camera near set"])
            if tree.ray_cast(pos, ray.normalized(), max(0, ray.length - 0.74))[0] is not None:
                checks.append([k, f, "line of sight"])
    continuous = r.get("poses", {})
    for name, path in r.get("objects", {}).items():
        carpos[name] = path[-1][1:]
if single:
    seg = next(sh for sh in rows if sh["id"] == single)
    s.frame_start = seg["first"]
    s.frame_end = seg["last"]
s.frame_set(s.frame_start)
for screen in b.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
dest = "take_" + single if single else "stage"
if test:
    dest = "probe_" + single if single else "probe"
if number is not None:
    if not test:
        dest = f"reel_{number:02}"
    for collection in (b.data.meshes, b.data.armatures, b.data.materials):
        for block in collection:
            if block.library_weak_reference:
                block.library_weak_reference.filepath = ""
    b.data.orphans_purge(do_recursive=True)
if "--full-hd" in sys.argv:
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    dest = "master_1080"
s.render.pixel_aspect_x = s.render.pixel_aspect_y = 1
if axis_samples:
    (job / (dest + ".axis.json")).write_text(json.dumps(dict(samples=axis_samples,
        warnings=continuity.audit(axis_samples)), indent=2), encoding="utf8")
if contact_report:
    (job / (dest + ".contacts.json")).write_text(json.dumps(contact_report, indent=2), encoding="utf8")
    for contact in contact_report:
        if max(contact["relative_error_mm"], contact["target_mm"]) > 15:
            raise ValueError("Shared contact missed by more than 15 mm: " + str(contact))
(job / (dest + ".checks.json")).write_text(json.dumps(checks, indent=2), encoding="utf8")
if style.get("acting_layers") and number is None:
    from engine.production.drama import layers
    layers(s, actors, job, style.get("captures", {}))
b.ops.wm.save_as_mainfile(filepath=str(job / (dest + ".pending.blend")), compress=True)
pending = job / (dest + ".pending.blend")
if contact_rows:
    from engine.production.hand_review import review
    evaluated = review(pending, contact_rows, M)
    keyed = sorted((r["shot"], r["frame"]) for r in evaluated if r["phase"] == "hold")
    if not keyed or keyed != sorted((r["shot"], r["frame"]) for r in contact_report):
        raise ValueError("Saved contact intervals differ from bake")
    for record in evaluated:
        if record["phase"] == "hold" and max(record["relative_error_mm"], record["target_mm"]) > 15:
            raise ValueError("Saved contact missed by more than 15 mm: " + str(record))
    report = dict(scene_mtime_ns=pending.stat().st_mtime_ns, frames=evaluated)
    (job / (dest + ".pending.hands.json")).write_text(json.dumps(report, indent=2), encoding="utf8")
os.replace(pending, job / (dest + ".blend"))
if contact_rows:
    os.replace(job / (dest + ".pending.hands.json"), job / (dest + ".hands.json"))
