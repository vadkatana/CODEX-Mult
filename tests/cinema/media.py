"""Verify decoded motion and untouched picture/sound. Pass a revision or a
comparison directory after running scripts/motion_media.py.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from director import FF, PROBE, read


def pictures(path, length):
    data = json.loads(subprocess.check_output([PROBE,"-v","error","-select_streams","v",
                      "-show_entries","stream=r_frame_rate,avg_frame_rate,duration:frame=best_effort_timestamp_time",
                      "-of","json",path]))
    stream = data["streams"][0]
    assert stream["r_frame_rate"] == stream["avg_frame_rate"] == "30/1",stream
    assert abs(float(stream["duration"])-length/30)<.001
    assert len(data["frames"]) == length
    for i, frame in enumerate(data["frames"]):
        assert abs(float(frame["best_effort_timestamp_time"])-i/30)<.00001
    hashes = subprocess.check_output([FF,"-v","error","-xerror","-i",path,"-map","0:v:0",
                                      "-fps_mode","passthrough","-f","framemd5","-"],text=True)
    values = [line.split(",")[-1].strip() for line in hashes.splitlines() if not line.startswith("#")]
    assert len(values)==length
    print(path.name,length,"frames",len(set(values)),"distinct",flush=True)
    return values


def audio(path):
    return subprocess.check_output([FF,"-v","error","-xerror","-i",path,"-map","0:a:0",
                                    "-c:a","copy","-f","adts","-"])


job = Path(sys.argv[1])
folder = job/"review"
plan = read(job/"plan.json")
spec = read(ROOT/"tests/cinema/review.json")[plan["id"]]
count = sum(sc["length"] for sc in plan["scenes"])
if "reference" in spec:
    source = ROOT/spec["reference"]
    orig = pictures(source,count)
    after = pictures(folder/"after.mp4",count)
    changed = {i for a,b in spec["ranges"] for i in range(a,b+1)}
    assert len(set(after))==count
    assert {i for i,(l,r) in enumerate(zip(orig,after),1) if l!=r}==changed
    assert len(set(pictures(folder/"before_after.mp4",count)))==count
    assert len(set(pictures(folder/"motion_compare.mp4",len(changed))))==len(changed)
    assert audio(source)==audio(folder/"after.mp4")==audio(folder/"before_after.mp4")
    print("AAC identical. Original frames kept:",count-len(changed))
else:
    # Check before burning the counter. A unique HUD must not hide a held pose.
    raw = subprocess.check_output([FF,"-v","error","-xerror","-framerate","30","-start_number","1",
                                   "-i",job/"lab/%06d.png","-f","framemd5","-"],text=True)
    pixels = [v.split(",")[-1].strip() for v in raw.splitlines() if not v.startswith("#")]
    assert len(pixels)==count
    print("Unlabelled frames",len(pixels),"distinct",len(set(pixels)))
    master = pictures(folder/"animation_lab.mp4",count)
    assert len(set(master))==count
    for name,(a,b) in spec["clips"].items():
        assert len(set(pixels[a-1:b]))==b-a+1, name
        assert pictures(folder/(name+".mp4"),b-a+1)==master[a-1:b]
print("OK")
