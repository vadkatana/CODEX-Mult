"""One continuous set in metres. Painted set pieces, procedural wet floor, practicals and prepared breaks."""

from geometry import *
import numpy as np, random
import lighting

M = 3.35


def W(p):
    return V(p) * M


def B(label, pos, dims, mat, parent=None):
    obj = box(label, (0, 0, 0), W(dims), mat)
    obj.location = W(pos)
    if parent:
        obj.parent = parent
    return obj


def R(label, a, c, r, mat):
    return rod(label, W(a), W(c), r * M, mat, 8)


def halo(p, w, h, mat, power, vert=True):
    return card(W(p), M * w, M * h, radial("Atmosphere", mat, power), vert)


def floor(practicals):
    rng = np.random.default_rng(59)
    h, w = 768, 1024
    y, x = np.mgrid[:h, :w]
    x = x / w * 54 - 18
    y = y / h * 53 - 18

    def noise(hh, ww):
        return np.repeat(np.repeat(rng.normal(size=(h // hh, w // ww)), hh, 0), ww, 1)

    film = noise(6, 16) * 0.12 + noise(3, 8) * 0.16 + noise(1, 2) * 0.07
    sheen = noise(1, 8) * 0.19 + noise(1, 4) * 0.1
    val = (0.69 + film + sheen).clip(0.32, 1.21)
    a = np.stack([val * 34, val * 44, val * 62], axis=2)
    for u, v, colour in practicals:
        amt = np.exp(-(((x - u + sheen * 1.6) / 1.21) ** 2) - ((y - v + 2) / 6) ** 2)
        a += amt[:, :, None] * np.maximum(0.05, val + sheen - 0.26)[:, :, None] * np.array(colour)
    a[(x % 3 < 0.037) | (y % 3 < 0.037)] *= 0.58
    arr = np.ones((h, w, 4), "f")
    arr[:, :, :3] = np.clip(a / 255, 0, 1)
    img = b.data.images.new("Wet concrete", width=w, height=h, alpha=False)
    img.pixels.foreach_set(arr.ravel())
    img.update()
    img.pack()
    m, g, e = painter("Puddles")
    t = g.nodes.new("ShaderNodeTexImage")
    t.image = img
    g.links.new(t.outputs[0], e.inputs[0])
    o = geo(
        "Continuous slab",
        [W(p) for p in [(-18, -18, 0), (36, -18, 0), (36, 35, 0), (-18, 35, 0)]],
        [(0, 1, 2, 3)],
        m,
    )
    uv = o.data.uv_layers.new()
    for i, pt in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = pt


def vehicle(pos):
    root = b.data.objects.new("Vehicle", None)
    b.context.scene.collection.objects.link(root)
    root.location = W(pos)
    navy = toon("Car paint", "151b29", "36455d", "687e98")
    rim = "45536c"
    dark = "0d1222"

    def part(p, sz, m, r=0):
        obj = B("Coachwork", p, sz, m, root)
        if r:
            bevel = obj.modifiers.new("Stamped", "BEVEL")
            bevel.width = r * M
            bevel.segments = 2
        return obj

    part((0, 0, 0.62), (4.1, 1.81, 0.68), navy, 0.127)
    part((0, 0, 0.37), (4.18, 1.815, 0.17), dark, 0.052)
    part((0, 0, 0.42), (3.3, 1.2, 0.43), dark)
    # Tapered cabin with slanted glazing.
    vertices = [
        W((u * w + x, v * r, z))
        for z, w, r, x in [(0.94, 1.42, 0.854, 0.06), (1.54, 0.87, 0.684, 0.14)]
        for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]
    o = geo(
        "Tinted glazing",
        vertices,
        [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)],
        "142236",
    )
    o.parent = root
    for i in range(4):
        o = rod("Pillar", vertices[i], vertices[i + 4], 0.044 * M, rim)
        o.parent = root
    part((0.14, 0, 1.55), (1.89, 1.49, 0.136), navy, 0.054)
    for d in (-1, 1):
        for x in (-1.295, 1.295):
            for r, tone, offset in [
                (0.371, dark, 0.936),
                (0.23, rim, 0.967),
                (0.145, "192433", 0.979),
                (0.081, "7886a0", 0.986),
            ]:
                o = rod(
                    "Wheel", W((x, d * (offset - 0.225), 0.37)), W((x, d * offset, 0.37)), M * r, tone, 20
                )
                o.parent = root
        for x in (-2.03, 2.03):
            part((x, d * 0.583, 0.74), (0.083, 0.46, 0.159), "ffe2b0" if x < 0 else "df4e34")
        part((0, d * 0.904, 0.56), (3.98, 0.034, 0.054), "1a2339")
        part((0, d * 0.919, 0.95), (3.64, 0.025, 0.02), "96b4d7")
        for u in (-0.6, 0.6):
            part((u, d * 0.929, 0.816), (0.224, 0.018, 0.036), "192234")
        o = rod("Division", W((0.16, 0.863 * d, 0.936)), W((0.16, 0.7 * d, 1.55)), M * 0.033, navy)
        o.parent = root
    for x in (-2.09, 2.09):
        part((x, 0, 0.685), (0.041, 0.83, 0.234), dark)
    return root


def fragment(point, seed, count=19):
    rng = random.Random(seed)
    chunks = []
    for i in range(count):
        size = rng.uniform(0.049, 0.34)
        o = B(
            "Prepared fragment",
            point,
            [size, rng.uniform(0.3, 1) * size, rng.uniform(0.47, 1.7) * size],
            rng.choice(["343b50", "152333", "171e2b", "576476", "93929c"]),
        )
        o.rotation_euler = [rng.random() * 5 for _ in range(3)]
        chunks.append((o, V((rng.uniform(-4, 4), rng.uniform(-3, 4), rng.uniform(0.8, 4))), size))
    return chunks


def make(stage):
    rng = random.Random(44)
    dark = "11192a"
    steel = "303e58"
    mid = "29354a"
    gold = "ffe09c"
    ice = "5980b6"
    practicals = [(-5, 3), (4, 7), (16, 8), (25, 9), (11, 24), (24, 26), (13.45, 29)]
    floor(
        [(x, y, (141, 68, 22)) for x, y in practicals]
        + [(12, 5, (50, 94, 163)), (25, 1, (58, 85, 157)), (19, 22, (35, 73, 137))]
    )
    # Distant blocks and lit windows wrap the yard.
    for i in range(-4, 10):
        for side in (-1, 1):
            x = i * 6
            y = 35 if side == 1 else -18
            h = rng.randrange(9, 28)
            B("Factory", (x, y, h / 2), (5.93, 2, h), rng.choice(["161f34", "1b2840", "222842"]))
            for n in range(4):
                for j in range(3):
                    B(
                        "Window",
                        (x - 1.6 + j * 1.59, y - side * 1.07, h - 2 - n * 2),
                        (0.82, 0.09, 0.92),
                        rng.choice([steel, steel, "3b4e71", "785550", "db8851"]),
                    )
    # Simulated distant moon, stripes of cloud and a gantry.
    R("Moon", (12, 36, 26), (12, 36.1, 26), 2, "e6eeff")
    halo((12, 35.8, 26), 14, 14, "779bff", 0.78)
    for x in [-10, 2, 12, 24, 31]:
        for u in (x, x + 0.72):
            R("Frame", (u, 11.3, 0), (u, 11.3, 14), 0.087, dark)
        for z in range(1, 14):
            R("Truss", (x, 11.3, z), (x + 0.72, 11.3, z + 1), 0.064, dark)
    for z in [8, 8.6, 13.21]:
        R("Gantry", (-11, 11.3, z), (31, 11.3, z), 0.087, steel)
    for i in range(-10, 30):
        R("Brace", (i, 11.3, 8), (i + 1, 11.3, 8.6), 0.055, dark)
    # Masonry as one small vertex-colour mesh rather than thousands of objects.
    verts = []
    faces = []
    tones = []
    for x, y, w, h in [(-15, 3.8, 15, 7), (0, 10, 3, 7), (10, 12.38, 18, 4)]:
        B("Masonry", (x + w / 2, y, h / 2), (w, 0.24, h), "182437")
        for i in range(int(h / 0.283)):
            for j in range(int(w / 0.657)):
                a = x + j * 0.657 + (i % 2) * 0.301
                z = i * 0.283
                k = len(verts)
                verts.extend(
                    [
                        W((a + u, y - 0.139, z + v))
                        for u, v in [(0, 0), (0.639, 0), (0.639, 0.261), (0, 0.261)]
                    ]
                )
                faces.append((k, k + 1, k + 2, k + 3))
                tones.extend([col(rng.choice(["2e3549", "30374b", "2f3a4d", "273047", "233045"]))] * 4)
    m, g, e = painter("Masonry")
    c = g.nodes.new("ShaderNodeVertexColor")
    c.layer_name = "Clay"
    g.links.new(c.outputs[0], e.inputs[0])
    o = geo("Brick joints", verts, faces, m)
    att = o.data.color_attributes.new(name="Clay", type="BYTE_COLOR", domain="POINT")
    for v, t in zip(att.data, tones):
        v.color = t
    for x in [-9, -3]:
        B("Waste bin", (x, 2.1, 0.65), (2, 1.14, 1.3), "1b3842")
        B("Lid", (x, 2.1, 1.36), (2.12, 1.26, 0.14), dark)
    for x in [6, 10, 14, 18, 22, 26, 28]:
        B("I-beam", (x, 30.4, 6), (0.27, 0.65, 12), dark)
        if x not in (6, 28):
            B("Column", (x, 12.5, 6), (0.25, 0.33, 12), steel)
    for x in (6, 28):
        B("Warehouse side", (x, 22, 5), (0.25, 15, 10), mid)
        for y in range(16, 30, 3):
            B("Window frame", (x + (0.17 if x == 6 else -0.17), y, 6), (0.14, 2.71, 3.2), dark)
            for i in range(3):
                for j in range(4):
                    B(
                        "Pane",
                        (x + (0.247 if x == 6 else -0.247), y - 0.84 + 0.84 * i, 4.91 + 0.714 * j),
                        (0.08, 0.78, 0.67),
                        rng.choice([steel, ice, "556788", "202a40"]),
                    )
    for y in [13, 16, 24, 27, 29]:
        for z in (10.4, 11.6):
            B("Rafter", (17, y, z), (22, 0.24, 0.21), steel)
        for i in range(7, 28, 2):
            R("Brace", (i - 1, y, 10.4), (i + 1, y, 11.6), 0.08, dark)
    # Sky plate above the set. Actual elevated moon, roof beams and cut metal silhouette.
    B("Sky vault", (17, 20, 45), (104, 104, 0.09), "192742")
    halo((19, 20, 44.5), 43, 35, "477bc5", 0.95, False)
    R("High moon", (21, 23, 43.9), (21, 23, 44), 3.12, "f1eee0")
    halo((21, 23, 43.8), 18, 18, "a9d0ff", 0.53, False)
    for i in range(70):
        B("Distant stars", (rng.uniform(1, 38), rng.uniform(2, 39), 43.72), (0.058, 0.058, 0.02), "b0c9ff")
    for i in range(18):
        x = rng.choice([16, 21])
        y = rng.uniform(17, 23)
        B("Roof seam", (x, y, 11.72), (rng.uniform(0.4, 1.42), 0.134, 0.112), steel)
    for x, y in [(15, 10.8), (21, 10.8), (27, 9), (16, 27)]:
        halo((x, y, 4.27), 15, 11, "4376b5", 0.22)
    solid = {}
    for x, y, w, h in [(11, 21, 10, 18), (24.5, 21, 7, 18), (18.5, 14.5, 5, 5), (18.5, 26.5, 5, 7)]:
        B("Roof", (x, y, 12), (w, h, 0.22), mid)
    solid["roof"] = B("Breakaway roof", stage.get("break", [19, 20, 12]), (5, 6, 0.24), steel)
    solid["wall"] = B("Breakaway wall", stage.get("wall", [5, 9, 0]), (4, 0.25, 7), steel)
    solid["wall"].location.z += M * 3.5
    for x, y in practicals:
        R("Pipe", (x, y, 0), (x, y, 7.7), 0.12, "142036")
        for z in (1, 3.3, 6.11):
            R("Joint", (x, y, z), (x, y, z + 0.13), 0.162, "4e5e70")
        B("Lamp", (x, y - 0.234, 4.87), (1.33, 0.38, 0.244), dark)
        B("Lamp lens", (x, y - 0.451, 4.83), (1.1, 0.068, 0.092), gold)
        halo((x, y - 0.56, 4.7), 5.41, 4.7, "ff994e", 1.8)
        halo((x, y - 0.74, 3.7), 4.8, 7.2, "ff8f46", 0.42)
    for x, y in stage.get("barriers", [(3.7, -4.5), (8.9, 12.41), (24, 8), (11, 6)]):
        B("Barrier", (x, y, 0.54), (2.3, 0.46, 1.08), "3f4d5e")
        B("Wet rim", (x, y, 1.08), (2.31, 0.5, 0.061), "77849a")
        B("Foot", (x, y, 0.11), (2.47, 0.85, 0.23), mid)
        for d in (-1, 1):
            B("Warning", (x + d * 0.7, y - 0.25, 0.76), (0.34, 0.04, 0.144), "c07840")
    for i in range(36):
        x = rng.choice([9, 18, 22]) + rng.uniform(-1.6, 1.6)
        y = rng.choice([18, 25, 26]) + rng.random()
        o = B("Rubble", (x, y, 0.09), (0.32, 0.43, 0.27), rng.choice([dark, steel, "525d76"]))
        o.rotation_euler.z = i
    for x, y in [(10, 21), (11, 21), (24, 6), (24, 7)]:
        R("Barrel", (x, y, 0), (x, y, 1.19), 0.41, "693f36")
        for z in [0.17, 0.95]:
            R("Band", (x, y, z), (x, y, z + 0.067), 0.428, dark)
    # A real diffuse screen catches the posed meshes in the light cone.
    m = b.data.materials.new("Projection concrete")
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.54, 0.482, 0.398, 1)
    bs.inputs["Roughness"].default_value = 1
    B("Shadow screen", (18.7, 29.8, 4.22), (22, 0.22, 8.44), m)
    light = lighting.lamp("Projection", "POINT", W(stage.get("light", [19, 16, 1.13])), (0, 1, 0))
    light.location.z = M * 0.68
    light.data.color = (1, 0.55, 0.239)
    light.data.shadow_soft_size = 0.087
    light.data.use_shadow = True
    cars = {k: vehicle(p) for k, p in stage.get("vehicles", {}).items()}
    return cars, solid, light
