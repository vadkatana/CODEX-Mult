"""Modular clothing on the studio humanoid rest skeleton. No linked textures."""

from geometry import *
import cast, portrait


def band(a, name, bone, x, y, z, w, depth, h, m, r=0.95, edge=0.014):
    return lathe(
        name,
        [
            (x, y, z, w * r, depth * r),
            (x, y, z + h * 0.15, w, depth),
            (x, y, z + h * 0.91, w, depth),
            (x, y, z + h, w * 0.97, depth * 0.97),
        ],
        m,
        a,
        bone,
        32,
        edge,
    )


def ink(o, t=0.015):
    o.data.materials.append(b.data.materials["India"])
    mod = o.modifiers.new("Drawn edge", "SOLIDIFY")
    mod.thickness = t
    mod.offset = 1
    mod.use_flip_normals = True
    mod.material_offset = 1
    return o


def strip(a, name, bone, pts, m, edge=0.012, flat=0.76):
    # Tapered cross sections follow a smooth, authored centreline.
    rings = []
    faces = []
    n = 12
    for i, (x, y, z, r) in enumerate(pts):
        tangent = V(pts[min(i + 1, len(pts) - 1)][:3]) - V(pts[max(0, i - 1)][:3])
        tangent.normalize()
        normal = tangent.cross(V((0, 1, 0)))
        if normal.length < 0.05:
            normal = tangent.orthogonal()
        normal.normalize()
        depth = tangent.cross(normal)
        for j in range(n):
            angle = 2 * pi * j / n
            rings.append(V((x, y, z)) + r * (normal * cos(angle) + flat * depth * sin(angle)))
            p = i * n + j
            q = i * n + (j + 1) % n
            if i:
                faces.append((p - n, q - n, q, p))
    faces.extend([tuple(reversed(range(n))), tuple(range(len(rings) - n, len(rings)))])
    o = bind(geo(name, rings, faces, m), a, bone)
    for poly in o.data.polygons:
        poly.use_smooth = True
    sub = o.modifiers.new("Silk", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    if edge:
        ink(o, edge)
    return o


def leather(a, c):
    boot = toon("Boot leather", "10101c", "211f2d", "363440")
    belt = toon("Webbing", "100f18", "272633", "464251")
    alloy = toon("Gunmetal", "292735", "777482", "cec1b6")
    band(a, "Waist belt", "hips", 0, 0, 2.875, 0.606, 0.434, 0.248, belt)
    bind(box("Clasp", (0, -0.441, 3.015), (0.347, 0.085, 0.259), alloy), a, "hips")
    bind(box("Inset", (0, -0.49, 3.015), (0.241, 0.03, 0.164), "242130"), a, "hips")
    for d, l in ((1, ".L"), (-1, ".R")):
        for h in (0.48, 0.69, 0.97):
            band(a, "Boot cuff", "shin" + l, d * 0.504, 0, h, 0.308, 0.32, 0.115, boot)
        band(a, "High boot", "shin" + l, d * 0.50, 0, 0.285, 0.289, 0.294, 0.742, boot)
        if c == "field":
            pouch = ink(
                bind(box("Field pocket", (d * 0.625, -0.081, 2.81), (0.28, 0.44, 0.456), belt), a, "hips")
            )
            bev = pouch.modifiers.new("Corners", "BEVEL")
            bev.width = 0.053
            bev.segments = 2
            bind(box("Snap", (d * 0.625, -0.309, 2.92), (0.12, 0.033, 0.07), alloy), a, "hips")
            band(a, "Thigh webbing", "thigh" + l, d * 0.329, 0, 2.22, 0.288, 0.344, 0.14, belt)
            band(a, "Glove", "hand" + l, d * 0.974, -0.142, 2.461, 0.174, 0.198, 0.292, boot)
            band(a, "Wrist trim", "forearm" + l, d * 0.956, -0.111, 2.717, 0.161, 0.175, 0.184, belt)
    if c == "field":
        band(a, "Armoured placket", "chest", 0, -0.018, 3.8, 0.644, 0.423, 0.172, boot)
        band(a, "Stand collar", "neck", 0, 0, 4.413, 0.31, 0.304, 0.294, belt)
        strip(
            a,
            "Zipper",
            "chest",
            [
                (0, -0.302, 4.552, 0.028),
                (0, -0.369, 4.348, 0.028),
                (0, -0.466, 4.09, 0.025),
                (0, -0.425, 3.84, 0.022),
                (0, -0.38, 3.51, 0.018),
            ],
            alloy,
            0.004,
        )
        bind(box("Zip pull", (0, -0.406, 4.388), (0.069, 0.06, 0.133), alloy), a, "chest")
        for d in (-1, 1):
            strip(
                a,
                "Tailored seam",
                "chest",
                [
                    (d * 0.404, -0.302, 4.34, 0.012),
                    (d * 0.52, -0.349, 4.04, 0.056),
                    (d * 0.392, -0.346, 3.84, 0.055),
                    (d * 0.3, -0.331, 3.55, 0.018),
                ],
                belt,
                0.004,
            )


def crop(a, design):
    frost = toon("Silver", "766f93", "c0b9dc", "fff9ec")
    light = toon("Pearl", "9888a5", "d6cbe2", "fffdf3")
    dusk = toon("Nape", "5a5378", "938eae", "c7bad6")
    lathe(
        "Short bob",
        [
            (0, 0.31, 4.968, 0.39, 0.245),
            (0, 0.31, 5.24, 0.62, 0.398),
            (0, 0.26, 5.63, 0.69, 0.496),
            (0, 0.056, 5.848, 0.697, 0.614),
            (0, 0, 6.077, 0.423, 0.465),
            (0, -0.041, 6.149, 0.135, 0.187),
        ],
        dusk,
        a,
        "head",
        32,
        0.017,
    )
    locks = design.get("locks", [])
    for i, points in enumerate(locks):
        strip(
            a,
            "Swept lock %02d" % i,
            "head",
            points,
            [dusk, dusk, dusk, frost, frost, frost, light, light][min(7, i)],
            0.014,
            0.91,
        )
    if locks:
        strip(
            a,
            "Glint",
            "head",
            [(0.1, -0.671, 6.044, 0.002), (-0.128, -0.754, 5.95, 0.024), (-0.377, -0.747, 5.742, 0.004)],
            "fff1da",
            0,
        )


def cloak(a, design):
    shell = toon("Midnight twill", "0d0e17", "262330", "423947")
    layer = toon("Fold", "090a11", "1e1c29", "342f40")
    steel = toon("Forged iron", "484452", "91848a", "e9d1ba")
    for o in a.children:
        if "_Arm" in o.name:
            o.data.materials[0] = layer
        if "_Eye" in o.name or "_Brow" in o.name:
            o.hide_render = True
            o.hide_viewport = True
    # Hood: closed back, asymmetric overhang at the brow, a recessed face and contrasting piping.
    vv = []
    ff = []
    n = 36
    for j, (z, x, y, w, r, opening) in enumerate(
        [
            (4.59, 0, 0.02, 0.51, 0.51, 0.61),
            (4.86, 0, 0, 0.702, 0.708, 0.77),
            (5.16, 0, 0, 0.837, 0.824, 0.755),
            (5.508, 0, 0, 0.872, 0.94, 0.642),
            (5.768, 0, 0.02, 0.793, 0.942, 0.495),
            (5.953, 0.014, 0.078, 0.711, 0.946, 0.28),
            (6.136, 0.056, 0.12, 0.513, 0.914, 0),
            (6.314, 0.071, 0.129, 0.312, 0.57, 0),
            (6.429, 0.088, 0.153, 0.022, 0.039, 0),
        ]
    ):
        for i in range(n + 1):
            u = opening + (2 * pi - 2 * opening) * i / n
            vv.append((x + w * sin(u), y - r * cos(u), z - 0.07 * cos(u)))
            p = len(vv) - 1
            if i and j:
                ff.append((p - n - 2, p - n - 1, p, p - 1))
    o = ink(bind(geo("Deep hood", vv, ff, shell), a, "head"), 0.024)
    for p in o.data.polygons:
        p.use_smooth = True
    for side in [0, n]:
        strip(
            a,
            "Hood rim",
            "head",
            [(*vv[j * (n + 1) + side], 0.047 if j < 6 else 0.018) for j in range(7)],
            layer,
        )
    # A shaped dark visor leaves the mouth and chin visible.
    vv = []
    ff = []
    for i in range(29):
        x = (i - 14) / 14
        for j in range(3):
            vv.append((x * (0.58 - 0.088 * j), -0.694 + 0.19 * x * x, 5.26 - 0.064 * x + 0.368 * j))
            p = len(vv) - 1
            if i and j:
                ff.append((p - 4, p - 1, p, p - 3))
    mask = bind(geo("Cowl shadow", vv, ff, "080812"), a, "head")
    mask.shape_key_add(name="Basis")
    key = mask.shape_key_add(name="Reveal", from_mix=False)
    key.value = 0.0
    for i, pt in enumerate(key.data):
        if i % 3 == 0:
            pt.co.z += 0.122
    if design.get("facial_hair"):
        strip(
            a,
            "Chin",
            "head",
            [(-0.244, -0.375, 4.925, 0.042), (0, -0.472, 4.885, 0.094), (0.244, -0.375, 4.925, 0.042)],
            "17141e",
            0.01,
        )
        bind(box("Beard", (0, -0.546, 4.986), (0.078, 0.08, 0.105), "1d1922"), a, "head")
    for d, l in [(1, ".L"), (-1, ".R")]:
        strip(
            a,
            "Mantle fold",
            "chest",
            [
                (d * 1, 0.05, 4.011, 0.094),
                (d * 0.83, -0.182, 4.441, 0.245),
                (d * 0.561, -0.37, 4.546, 0.183),
                (d * 0.074, -0.551, 4.379, 0.121),
                (-d * 0.548, -0.403, 4.064, 0.006),
            ],
            shell if d > 0 else layer,
            0.019,
        )
        bone = "forearm" + l
        band(a, "Iron cuff" + l, bone, d * 0.958, -0.097, 2.678, 0.238, 0.254, 0.334, steel, 1, 0.024)
        for z in [2.67, 2.972]:
            band(a, "Rolled edge", bone, d * 0.958, -0.097, z, 0.247, 0.262, 0.043, "b8a9a2", 1, 0.009)
        for j in range(6):
            v = V((cos(pi * j / 3), sin(pi * j / 3), 0))
            pos = V((d * 0.958, -0.097, 2.831))
            bind(rod("Rivet", pos + v * 0.235, pos + v * 0.274, 0.058, steel, 12, 0.048), a, bone)
        if d == design.get("marked_cuff"):
            for t in [-pi * 0.5, 0]:
                line = [
                    (d * 0.958 + 0.266 * cos(t + w), -0.097 + 0.273 * sin(t + w), z)
                    for w, z in [(-0.28, 3.01), (0.12, 2.91), (-0.16, 2.81), (0.16, 2.698)]
                ]
                for x, y in zip(line, line[1:]):
                    bind(rod("Fissure", x, y, 0.017, "19131c", 6), a, bone)
    vv = []
    ff = []
    n = 38
    for j in range(16):
        t = j / 15
        for i in range(n + 1):
            u = 2 * i / n - 1
            fold = cos(6 * pi * u + t) * (0.064 + 0.06 * t)
            vv.append(
                (
                    u * (0.87 + 0.51 * t),
                    0.46 + 0.539 * t + fold - (0.48 + 0.38 * t) * abs(u) ** 3,
                    4.644 - 4.303 * t - 0.245 * abs(u) * (1 - t) + 0.128 * sin(9 * u) * t,
                )
            )
            p = len(vv) - 1
            if i and j:
                ff.append((p - n - 2, p - n - 1, p, p - 1))
    cape = bind(geo("Pleated cape", vv, ff, shell), a, "chest")
    cape.data.materials.append(layer)
    for p in cape.data.polygons:
        p.material_index = int((p.index % n) % 6 in [2, 3])
    ink(cape, 0.018)
    cape.shape_key_add(name="Rest")
    for name in ["Wind", "Lift"]:
        key = cape.shape_key_add(name=name, from_mix=False)
        key.value = 0.0
        for pt in key.data:
            x, y, z = pt.co
            t = max(0, (4.644 - z) / 4.3)
            if name == "Lift":
                pt.co = (x * (1 + 0.29 * t), y + 2.49 * t * t, z + 1.24 * t * t)
            else:
                pt.co = (
                    x + 0.72 * t * t,
                    y + t * (0.23 + 0.31 * sin(x * 5 - z)),
                    z + t * 0.22 * sin(x * 3 + z),
                )


def create(src, who, pack):
    c = pack["direction"].get("roles", {}).get(who, {})
    suit = c.get("costume", "base")
    cfg = dict(
        preset="hero" if suit == "base" else "scout",
        clothes="tank",
        accessory="none",
        height=pack["actors"][who]["height_m"] * 3.35 / 6.09,
    )
    cfg.update({k: v for k, v in c.items() if k in ("skin", "shirt", "pants", "shoes", "accent")})
    design = pack.get("designs", {}).get(who, {})
    if design.get("approved_model"):
        from engine.production.library import asset_file, load_rig
        identity = pack["identities"][who]
        a = load_rig(asset_file(identity, design["approved_model"]), identity, src)
        native = float(a.get("tf_height", 0))
        if native <= 0:
            raise ValueError("Set tf_height to the native rest height before approval")
        a.scale = (pack["actors"][who]["height_m"] * 3.35 / native,) * 3
        a.name = "Cast." + who
        a["production_status"] = "APPROVED"
        # Foreign rigs must explicitly identify the existing speech mesh.
        mouths = [o.data.shape_keys.key_blocks for o in a.children_recursive
                  if o.type == "MESH" and o.get("tf_visemes") and o.data.shape_keys]
        if len(mouths) != 1:
            raise ValueError("Expected one tagged tf_visemes mesh")
        return a, cfg, mouths[0]
    a = cast.create(src, who, cfg)
    a.rotation_mode = "QUATERNION"
    a["identity"] = pack["identities"][who]
    a["production_status"] = "PROXY"
    keys = portrait.finish(a, cfg)
    for key in list(keys)[1:]:
        key.value = 0.0
    if suit != "base":
        leather(a, suit)
    if suit == "field":
        crop(a, design)
    if suit == "mantle":
        cloak(a, design)
    return a, cfg, keys


def wind(a, f, phase, lift=0.0, reveal=0.0):
    for o in a.children:
        if o.type != "MESH" or not o.data.shape_keys:
            continue
        keys = o.data.shape_keys.key_blocks
        for name, val in [("Wind", 0.35 + 0.32 * sin(phase * 0.108)), ("Lift", lift), ("Reveal", reveal)]:
            if name in keys:
                keys[name].value = val
                keys[name].keyframe_insert(data_path="value", frame=f)
