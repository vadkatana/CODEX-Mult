"""Extended optional review in Blender with all nineteen verified GLB files installed."""
from pathlib import Path
import sys
import bpy
root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"),str(root/"engine/studio"),str(root)]
from engine.cinema import contract
from engine.production import set_assets
import district

bpy.ops.wm.open_mainfile(filepath=str(root/"assets/characters/character.blend"),load_ui=False,use_scripts=False)
s = bpy.context.scene
camera = s.camera
before = set(s.objects)
props = [[k,i*2,3,0] for i,k in enumerate(set_assets.ASSETS)]
district.make(dict(location="forest_path",props=props,lighting={"scheme":"sunset"}),contract.C["props"])
assets = set(s.objects)-before
assert s.camera==camera
assert {o.get("source_sha256") for o in assets if o.get("license")=="CC0-1.0"}=={
    v[1] for v in set_assets.ASSETS.values()}
assert sum(o.name.startswith("Foliage") for o in assets)>120
assert len({o.data for o in assets if o.name.startswith("Foliage")})==5
assert all(max(img.size)<=1024 and img.packed_file for img in bpy.data.images
           if img.source=="FILE" and img.users and img.size[0])
print("Forest, camera and nineteen GLB props passed")
