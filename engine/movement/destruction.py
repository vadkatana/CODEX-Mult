"""Editable stage damage, in arbitrary world units. No live physics cache needed at playback."""

import math
from random import Random
import bpy
import bmesh
from mathutils import Vector as V, Quaternion
from .fracture import scatter, tessellate, dent


def key(obj, field, f, val):
    setattr(obj, field, val)
    obj.keyframe_insert(data_path=field, frame=f)


def mesh(label, vertices, faces, material, group):
    data = bpy.data.meshes.new(label)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.materials.append(material)
    obj = bpy.data.objects.new(label, data)
    group.objects.link(obj)
    return obj


def hide_until(obj, first):
    for attr in ("hide_render", "hide_viewport"):
        key(obj, attr, first - 1, True)
        key(obj, attr, first, False)


def panel(
    group,
    base,
    width,
    height,
    thickness,
    faces,
    edge,
    impact,
    at,
    gravity,
    seed=19,
    cols=9,
    rows=9,
    yaw=0.0,
    speed=1.0,
    fps=30,
):
    """Build a tessellated wall in local YZ. Local -X is the exit direction."""
    if not faces or thickness <= 0 or fps < 1:
        raise ValueError("Check panel")
    rng = Random(seed)
    q = Quaternion((0, 0, 1), yaw)
    out = []
    for (u, v), ring in tessellate(width, height, cols, rows, seed):
        radius = math.hypot((u - impact[0]) / (width * 0.49), (v - impact[1]) / (height * 0.53))
        n = len(ring)
        vertices = [
            (x, (a - u) * 0.997, (b - v) * 0.997) for x in (-thickness / 2, thickness / 2) for a, b in ring
        ]
        sides = [tuple(reversed(range(n))), tuple(range(n, n * 2))]
        sides += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        obj = mesh("Fracture", vertices, sides, rng.choice(faces), group)
        obj.data.materials.append(edge)
        for p in list(obj.data.polygons)[2:]:
            p.material_index = 1
        mod = obj.modifiers.new("Chipped rim", "BEVEL")
        mod.width = 0.022 * thickness
        mod.segments = 1
        obj.location = V(base) + q @ V((0, u, v))
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = q
        if radius > rng.uniform(0.91, 1.08):
            continue
        launch = at + int(2.9 * radius)
        power = math.sqrt(height * gravity) * speed
        kick = (
            V(
                (
                    -rng.uniform(0.39, 1.01) * (1.26 - 0.6 * radius),
                    math.copysign(rng.uniform(0.25, 0.68), u - impact[0]),
                    rng.uniform(0.025, 0.43) + 0.29 * (v - impact[1]) / height,
                )
            )
            * power
        )
        points = scatter(
            obj.location, q @ kick, gravity, 1 / fps, int(fps * 3.4), base[2] + thickness * 0.5
        )
        spin = rng.uniform(-7.0, 7.0)
        offset = rng.uniform(-1, 1)
        down = False
        for i, (pt, rest) in enumerate(points):
            if not rest:
                angle = spin * i / fps
                rot = (
                    q
                    @ Quaternion((1, 0, 0), angle)
                    @ Quaternion((0, 1, 0), min(1, i / (0.56 * fps)) * math.pi / 2)
                )
                if i == 0:
                    rot = q
            elif not down:
                down = i
                initial = rot
                final = q @ Quaternion((0, 0, 1), offset + angle) @ Quaternion((0, 1, 0), math.pi / 2)
            if rest:
                rot = initial.slerp(final, min(1, (i - down) / 4))
            pos = V(pt)
            # Do not let a rotating corner disappear below the concrete.
            pos.z = max(pos.z, base[2] - min((rot @ V(c)).z for c in vertices))
            key(obj, "location", launch + i, pos)
            key(obj, "rotation_quaternion", launch + i, rot)
            if rest and i - down >= 14:
                break
        out.append(obj)
    return out


def crumple(root, center, radii, depth, at, rise=8, cuts=10):
    """Stamp a persistent local-space shape key across a multipart vehicle."""
    bpy.context.view_layer.update()
    inv = root.matrix_world.inverted()
    damaged = []
    for obj in root.children_recursive:
        if obj.type != "MESH" or obj.name.startswith("Wheel"):
            continue
        if obj.data.shape_keys:
            raise ValueError("Use a fresh damage layer on an unkeyed mesh")
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        local = inv @ obj.matrix_world
        back = local.to_3x3().inverted()
        if max(obj.dimensions) > 0.45 * max(radii):
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
        shifts = [back @ V(dent(local @ v.co, center, radii, depth)) for v in obj.data.vertices]
        if max(v.length for v in shifts) < 1e-4:
            continue
        obj.shape_key_add(name="Rest")
        block = obj.shape_key_add(name="Impact fold")
        for p, delta in zip(block.data, shifts):
            p.co += delta
        for f, v in [
            (at - 1, 0),
            (at + rise // 2, 0.73),
            (at + rise, 1.0),
            (at + rise + 5, 0.85),
            (at + rise + 10, 0.91),
        ]:
            key(block, "value", f, v)
        damaged.append(obj)
    if not damaged:
        raise ValueError("Dent missed target")
    return damaged


def burst(
    group, origin, at, materials, size=1.0, seed=77, sparks=18, grit=20, fps=30, gravity=32.0, normal=1
):
    """Draw ballistic chips, short hot streaks and a broken expanding pressure ring."""
    rng = Random(seed)
    for i in range(sparks + grit):
        hot = i < sparks
        v = V((normal * rng.uniform(2, 15), rng.uniform(-8, 8), rng.uniform(-4, 12))) * size
        p = V(origin) + V([rng.uniform(-0.45, 0.45) for _ in range(3)]) * size
        obj = mesh(
            "Streak" if hot else "Chip",
            [(0, 0, -1), (-1, 0, 0), (0.2, 1, 0.1), (0.8, -0.4, 0.15), (0, 0, 1)],
            [(0, 2, 1), (0, 3, 2), (0, 1, 3), (4, 1, 2), (4, 2, 3), (4, 3, 1)],
            materials[0 if hot else 1],
            group,
        )
        obj.rotation_mode = "QUATERNION"
        start = at + rng.randrange(5)
        hide_until(obj, start)
        r = rng.uniform(0.012, 0.036) * size if hot else rng.uniform(0.06, 0.19) * size
        life = rng.randint(6, 16) if hot else 48
        for j, (pos, rest) in enumerate(scatter(p, v, gravity, 1 / fps, life, floor=r)):
            key(obj, "location", start + j, pos)
            direction = v - V((0, 0, gravity * j / fps))
            key(obj, "rotation_quaternion", start + j, direction.to_track_quat("Z", "Y"))
            key(obj, "scale", start + j, (r, r, r * (rng.uniform(6, 12) if hot else 1.4)))
            if rest:
                break
        key(obj, "scale", start + j + 1, (0, 0, 0))
    for k in range(6):
        a = k * math.pi / 3 + rng.random() * 0.15
        pts = []
        for j in range(15):
            phase = a + j * 0.047
            for radius in (1, 1 + 0.023 * math.sin(math.pi * j / 14)):
                pts.append(
                    (radius * math.cos(phase), -0.06 * math.sin(phase * 4), radius * math.sin(phase))
                )
        arc = mesh(
            "Pressure arc", pts, [(i, i + 1, i + 3, i + 2) for i in range(0, 28, 2)], materials[2], group
        )
        arc.location = origin
        hide_until(arc, at)
        for t, r in [(0, 0.38), (2, 1.5), (5, 2.4), (6, 0)]:
            key(arc, "scale", at + t, (r * size,) * 3)


def plume(origin, at, material, make_card, scale, seed=71, amount=14, direction=1):
    """Layer pre-shaded translucent puffs with distinct onset and drift."""
    rng = Random(seed)
    for i in range(amount):
        obj = make_card(origin, 1.0, 1.0, material)
        obj.name = "Suspended grit"
        start = at + rng.randrange(12)
        hide_until(obj, start)
        radial = rng.uniform(-1.0, 1.0)
        p = V(origin) + V((radial * 0.5, rng.uniform(-1.6, 1.2), rng.uniform(-1.0, 1.0))) * scale
        vel = V((radial * 3 + direction * 1.1, rng.uniform(-1, 1), rng.uniform(0.3, 2.3))) * scale
        obj.rotation_euler.y = rng.random() * 6
        for t, r, k in [(0, 0, 0), (9, 2.5, 0.39), (25, 4, 0.72), (49, 3.8, 0.93), (72, 0, 1.18)]:
            key(obj, "location", start + t, p + vel * k)
            key(obj, "scale", start + t, (r * scale,) * 3)
