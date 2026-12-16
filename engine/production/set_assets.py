"""Verified optional set dressing. Only declared resources are fetched, never during a bake."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "projects/.production/props"
REVISION = "6927e3f720516e33929f0361d564a2c075f4b3d2"
ASSETS = {
    "SheenChair": ("Кресло", "f0af2a2b102d28d540236306ae19f8fb36842df76bd38cf76f063f9bd2853399"),
    "GlassVaseFlowers": ("Ваза с цветами", "faa2e19329961652b585cc62132ef50b1d95dca8a6a2fd63409158e680563761"),
    "ToyCar": ("Игрушечный автомобиль", "01a60862de55cd4b9f3acfab0b0def86451800f9c42467fcd61052c16cb9838c"),
    "Lantern": ("Уличный фонарь", "a79458c4b02d695187a952f23a63b8bf278e7bc3d316a3c2a314f2d6974181f1"),
    "WaterBottle": ("Бутылка", "b337e526fd6a162013c2984aeec163f5fbb4f717252724dfc3f3458bd51df94b"),
    "BoomBox": ("Магнитола", "f8b918445ebdd006768232205a62f5182d2208ca57f84c6ccc084943c0bc8f15"),
}


CITY = json.loads((ROOT / "catalog/city.json").read_text(encoding="utf-8"))
ASSETS.update({k: (v["name"],v["sha256"]) for k,v in CITY.items()})


def resources(name):
    if name not in ASSETS:
        raise ValueError("Unknown prop")
    sha = ASSETS[name][1]
    if name in CITY:
        item = CITY[name]
        url = item["url"]
        palette = item["palette"]
        base = STORE / palette
        yield base/"Textures/colormap.png", palette, url.rsplit("/", 1)[0]+"/Textures/colormap.png"
    else:
        base = STORE
        url = (f"https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/{REVISION}/"
               f"Models/{name}/glTF-Binary/{name}.glb")
    yield base/(sha+".glb"), sha, url


def installed(name):
    return all(path.is_file() for path, _, _ in resources(name))


def source(name, fetch=False):
    for path, sha, url in resources(name):
        verify(path, sha, url, name, fetch)
    return path


def verify(path, sha, url, name, fetch):
    if path.resolve() != path:
        raise ValueError("Linked asset")
    if fetch and not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(16 * 1024**2)
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError("Unexpected GLB")
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(path)
    if not path.is_file():
        raise ValueError("Install with python -m engine.production.set_assets --fetch " + name)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError("Corrupt prop " + name)


def validate(items):
    if not isinstance(items, dict) or len(items) > 256:
        raise ValueError("Set dressing must be keyed by unique instance names (max 256)")
    for name, row in items.items():
        if (not name.isidentifier() or len(name) > 40 or not isinstance(row, dict)
                or set(row) - {"asset", "point", "height", "yaw", "tint", "drop", "detached"} or row.get("asset") not in ASSETS):
            raise ValueError("Invalid prop " + name)
        if "detached" in row and (row["asset"]!="Lantern" or type(row["detached"]) is not bool):
            raise ValueError("Only the Lantern has a detachable lamp")
        point, tint = row.get("point"), row.get("tint", [1,1,1])
        if (not isinstance(point, list) or not isinstance(tint, list) or len(point) != 3 or len(tint) != 3
                or not all(type(v) in (float,int) and math.isfinite(v)
                           for v in [*point, *tint, row.get("height"), row.get("yaw", 0)])
                or not .01 <= row["height"] <= 30 or not all(0 <= v <= 1 for v in tint)):
            raise ValueError("Invalid size, tint or position for " + name)
    return {k: ASSETS[k][1] for k in sorted({r["asset"] for r in items.values()})}


def place(items, scale, texture_limit=1024):
    import bpy
    import addon_utils
    from mathutils import Vector

    validate(items)
    addon_utils.enable("io_scene_gltf2")
    prototypes, colors, placed = {}, {}, {}
    camera = bpy.context.scene.camera
    pixels = 0
    for name, row in items.items():
        asset = row["asset"]
        if asset not in prototypes:
            before = set(bpy.data.objects)
            prior = set(bpy.data.images)
            bpy.ops.import_scene.gltf(filepath=str(source(asset)))
            bpy.context.scene.camera = camera
            bpy.context.view_layer.update()
            objects = sorted(set(bpy.data.objects)-before, key=lambda x:x.name)
            meshes = [(o.data, o.matrix_world.copy()) for o in objects if o.type == "MESH"]
            points = [o.matrix_world @ Vector(v) for o in objects if o.type == "MESH" for v in o.bound_box]
            low = Vector([min(p[k] for p in points) for k in range(3)])
            high = Vector([max(p[k] for p in points) for k in range(3)])
            origin = (high+low)*.5
            origin.z = low.z
            prototypes[asset] = (meshes, origin, high.z-low.z)
            for image in set(bpy.data.images)-prior:
                if not max(image.size):
                    raise ValueError("Missing texture for "+asset)
                ratio = min(1., texture_limit/max(image.size))
                if ratio < 1:
                    image.scale(*(max(1, round(n*ratio)) for n in image.size))
                # GLB textures may already carry the *original* bytes. Without a
                # repack the smaller buffer is discarded on reopening the blend.
                if ratio < 1 or not image.packed_file:
                    image.pack()
                pixels += image.size[0]*image.size[1]
            for obj in objects:
                bpy.data.objects.remove(obj, do_unlink=True)
        meshes, origin, height = prototypes[asset]
        if row.get("detached"):
            meshes = [(m,t) for m,t in meshes if m.name.split(".")[0]=="LanternPole_Lantern"]
            if len(meshes)!=1:
                raise ValueError("Missing detachable lamp")
            points = [t @ v.co for m,t in meshes for v in m.vertices]
            low = Vector([min(p[k] for p in points) for k in range(3)])
            high = Vector([max(p[k] for p in points) for k in range(3)])
            origin = (high+low)*.5
            origin.z = low.z
            height = high.z-low.z
        parent = bpy.data.objects.new("Prop." + name, None)
        bpy.context.scene.collection.objects.link(parent)
        parent.location = Vector(row["point"]) * scale
        parent.rotation_euler.z = math.radians(row.get("yaw", 0))
        parent.scale = (scale*row["height"]/height,)*3
        parent["source_sha256"] = ASSETS[asset][1]
        parent["license"] = "CC0-1.0"
        for mesh, matrix in meshes:
            obj = bpy.data.objects.new(name + "." + mesh.name, mesh)
            bpy.context.scene.collection.objects.link(obj)
            obj.parent = parent
            obj.matrix_local = matrix
            obj.location -= origin
            if "tint" in row:
                for slot in obj.material_slots:
                    material = slot.material
                    key = (material, tuple(row["tint"]))
                    if key not in colors:
                        tinted = material.copy()
                        tree = tinted.node_tree
                        shader = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"),None)
                        if not shader:
                            continue
                        base = shader.inputs["Base Color"]
                        mix = tree.nodes.new("ShaderNodeMixRGB")
                        mix.blend_type = "MULTIPLY"
                        mix.inputs[0].default_value = 1
                        if base.links:
                            tree.links.new(base.links[0].from_socket, mix.inputs[1])
                        else:
                            mix.inputs[1].default_value = base.default_value
                        mix.inputs[2].default_value = [*row["tint"], 1]
                        tree.links.new(mix.outputs[0], base)
                        colors[key] = tinted
                    slot.link = "OBJECT"
                    slot.material = colors[key]
        placed[name] = parent
    bpy.context.view_layer.update()
    return placed, dict(instances=len(placed), unique=len(prototypes), rgba8_bytes=4*pixels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--find", default="")
    parser.add_argument("--fetch", nargs="+", choices=list(ASSETS))
    parser.add_argument("--city", action="store_true", help="Fetch the Kenney CC0 street library")
    args = parser.parse_args()
    for name, (label, digest) in ASSETS.items():
        if (args.fetch and name in args.fetch) or (args.city and name in CITY):
            source(name, fetch=True)
        if args.find.casefold() in (name+" "+label).casefold():
            print(name, label, "CC0-1.0", digest[:12], installed(name))
