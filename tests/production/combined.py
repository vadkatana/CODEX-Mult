"""Private temporary two-shot roundtrip of the pack compiler and editable Blender bake."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root/"tests/production")]
from contracts import fixture
from engine.production import pack, arrange
import director

with tempfile.TemporaryDirectory(dir=root / "temp") as temp:
    folder = Path(temp)
    source = folder / "Demo"
    style = fixture(source)
    chars = source / "characters.json"
    actors = json.loads(chars.read_text(encoding="utf-8"))
    actors["characters"].append(dict(id="other", name="Друг", height_m=1.69, reference="references/style.png"))
    chars.write_text(json.dumps(actors), encoding="utf-8")
    style["voices"] = False
    style["stage"] = dict(props=dict(bottle=dict(asset="WaterBottle", height=.25, point=[1,1,1.3],
                                                 drop=dict(at=20, floor=.1, bounce=.32, dust=True))))
    style["shots"]["Open"] = dict(
        cast={"host":[-.47,0,0,90], "other":[.47,0,0,-90]}, eye=[0,-3,1.4], aim=[0,0,1.3],
        contacts=[dict(hands=dict(host="R", other="L"), at=16, hold=4, point=[0,-.19,1.24], sound="cloth")])
    style["shots"]["Reply"].update(eye=[0,3,1.4], aim=[0,0,1.3])
    data = pack.compile_pack(source, style)
    (folder/"pack.json").write_text(json.dumps(data),encoding="utf-8")
    subprocess.run([director.BLENDER, "-b", "--factory-startup", "--disable-autoexec",
                    "--python-exit-code", "1", "-P", root/"engine/production/build.py",
                    "--",folder,"--probe"], cwd=root, check=True, timeout=180)
    assert (folder / "probe.blend").stat().st_size > 10000
    contacts = json.loads((folder/"probe.contacts.json").read_text())
    axis = json.loads((folder/"probe.axis.json").read_text())
    assert [r["frame"] for r in contacts] == [16,17,18,19], contacts
    assert [r["frame"] for r in axis["warnings"]] == [46], axis
    score = arrange.with_contacts(dict(frames=120,cues=[]),data)
    assert [c[2] for c in score["cues"]] == [16,35,44,47]
    print("Combined editable bake, contact, axis and audio marks OK")
