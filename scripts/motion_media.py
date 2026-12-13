"""Encode a three-view lab or compare re-baked intervals to a frozen movie.

Consumes test metadata, never synthesizes a performance or modifies the source.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from director import FF, PROBE, read

FPS = 30
H264 = ["-r","30","-fps_mode","cfr","-c:v","libx264","-crf","15","-pix_fmt","yuv420p","-movflags","+faststart"]
STATES = {"heel":"ПЯТКА", "flat":"ОПОРА", "toe":"НОСОК", "swing":"ПЕРЕНОС"}
INK, CYAN, GOLD, WHITE = "211509", "DBE84C", "5EC8FF", "F5F1EA"  # ASS BGR


def encode(folder, name, count, *args):
    out = folder/name
    temp = out.with_suffix(".pending.mp4")
    subprocess.run([FF,"-v","error","-xerror","-y",*args,temp],cwd=folder,check=True)
    data = json.loads(subprocess.check_output([PROBE,"-v","error","-select_streams","v",
                      "-show_entries","stream=nb_read_frames,r_frame_rate,duration",
                      "-count_frames","-of","json",temp]))["streams"][0]
    if data["r_frame_rate"] != "30/1" or int(data["nb_read_frames"]) != count or abs(float(data["duration"])-count/FPS) > .001:
        raise ValueError((name,data,count))
    temp.replace(out)
    print(out,count,"frames",flush=True)
    return out


def clock(frame):
    # Floor, not nearest: the cue must already be active at the frame's PTS.
    cs = frame*100//FPS
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"


def phases(job, marks, role, ranges):
    """Only call it flight when both evaluated soles have left the floor."""
    measured, flight = set(), set()
    for window, data in read(job/"support.json").items():
        actor, a, b = window.split(":")
        if actor == role:
            measured.update(range(int(a),int(b)+1))
            flight.update(data["flight"])
    for first, last in ranges:
        if not measured.issuperset(range(first,last+1)):
            raise ValueError(f"Run contacts.py for {role}:{first}:{last} before encoding")
    previous = set()
    for f, row in enumerate(marks,1):
        swing = {side for side in "LR" if row[role]["contact."+side] == "swing"}
        if f in flight:
            yield "ПОЛЁТ"
        elif f > 1 and previous - swing:
            yield "КАСАНИЕ"
        elif f > 1 and swing - previous:
            yield "ОТРЫВ"
        else:
            yield ""
        previous = swing


def overlay(folder, marks, role, width, height, lab, events):
    lines = ["[Script Info]","ScriptType: v4.00+",f"PlayResX: {width}",f"PlayResY: {height}",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             f"Style: Info,Arial,16,&H00{WHITE},&H00FFFFFF,&H00{INK},&H00{INK},-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1",
             "[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]

    def label(x,y,size,color,text,start=0,end=len(marks)):
        style = rf"{{\pos({x},{y})\fs{size}\c&H{color}&}}"
        lines.append(f"Dialogue: 0,{clock(start)},{clock(end)},Info,,0,0,0,,{style}{text}")

    if lab:
        for i, name in enumerate(("АНФАС","ПРОФИЛЬ","ТРИ ЧЕТВЕРТИ")):
            label((2*i+1)*width//6,17,15,CYAN,name)
    else:
        label(width//4,20,22,GOLD,"BEFORE    /    v0.4.0")
        label(width*3//4,20,22,CYAN,"AFTER    /    PHASE 4.1")
    for i, (m, event) in enumerate(zip(marks,events,strict=True)):
        left,right = [m[role]["contact."+side] for side in "LR"]
        def caption(x, color, text):
            label(round(x*width),height-14,15 if lab else 18,color,text,i,i+1)
        caption(.10, WHITE, f"F  {i+1:03d}")
        if not lab:
            caption(.37, WHITE, "30 FPS")
            caption(.59, CYAN, "L   "+STATES[left])
            caption(.74, GOLD, "R   "+STATES[right])
            caption(.91, WHITE, event or "МАКС")
            continue
        caption(.32, CYAN, "L   "+STATES[left])
        caption(.62, GOLD, "R   "+STATES[right])
        caption(.9, WHITE, event or "30 FPS")
    (folder/"labels.ass").write_text("\n".join(lines)+"\n",encoding="utf-8-sig")


def sequence(path, first=1):
    return ["-framerate",str(FPS),"-start_number",str(first),"-i",path/"%06d.png"]


def lab(job, folder, marks, spec):
    events = phases(job,marks,spec["actor"],[(1,len(marks))])
    overlay(folder,marks,spec["actor"],640,360,True,events)
    filters = ("drawbox=0:0:iw:34:0x091521:t=fill,drawbox=0:332:iw:28:0x091521:t=fill,"
               "drawbox=213:0:1:332:0x63849b@0.45:t=fill,drawbox=426:0:1:332:0x63849b@0.45:t=fill,"
               "ass=labels.ass")
    # GOP boundaries at all clip starts, no reordered frames across a trim.
    keys = ",".join(str((a-1)/FPS) for a,b in sorted(spec["clips"].values()))
    master = encode(folder,"animation_lab.mp4",len(marks),*sequence(job/"lab"),"-vf",filters,
                    "-force_key_frames",keys,"-bf","0",*H264)
    for name,(a,b) in spec["clips"].items():
        encode(folder,name+".mp4",b-a+1,"-ss",str((a-1)/FPS),"-i",master,
               "-frames:v",str(b-a+1),"-c:v","copy","-movflags","+faststart")


def comparison(job, folder, marks, spec):
    events = list(phases(job,marks,spec["actor"],spec["ranges"]))
    before = ROOT/spec["reference"]
    inputs = ["-i",before]
    filters = []
    first = 1
    for index,(a,b) in enumerate(spec["ranges"],1):
        inputs.extend(sequence(job/"frames",a))
        if a>first:
            filters.append(f"[0:v]trim=start_frame={first-1}:end_frame={a-1}")
        filters.append(f"[{index}:v]trim=end_frame={b-a+1}")
        first = b+1
    if first<=len(marks):
        filters.append(f"[0:v]trim=start_frame={first-1}")
    streams = "".join(f"[v{i}]" for i in range(len(filters)))
    cmd = "".join(f"{line},format=yuv420p,setpts=PTS-STARTPTS[v{i}];" for i,line in enumerate(filters))
    # Lossless H.264 keeps *decoded* untouched reference frames identical.
    after = encode(folder,"after.mp4",len(marks),*inputs,"-filter_complex",
                   cmd+streams+f"concat=n={len(filters)}:v=1:a=0,settb=1/30,setpts=N[v]","-map","[v]","-map","0:a:0",
                   "-c:v","libx264","-qp","0","-r","30","-fps_mode","cfr","-c:a","copy","-movflags","+faststart")
    overlay(folder,marks,spec["actor"],1280,428,False,events)
    graph = "[0:v]settb=1/30,setpts=N[a];[1:v]settb=1/30,setpts=N[b];[a][b]hstack=shortest=1,pad=1280:428:0:40:0x091521,ass=labels.ass"
    encode(folder,"before_after.mp4",len(marks),"-i",before,"-i",after,"-filter_complex",
           graph+"[v]","-map","[v]","-map","0:a:0","-c:a","copy",*H264)
    match = "+".join(f"between(n,{a-1},{b-1})" for a,b in spec["ranges"])
    length = sum(b-a+1 for a,b in spec["ranges"])
    # Silent cut for the PR, no mid-syllable audio edits.
    encode(folder,"motion_compare.mp4",length,"-i",before,"-i",after,"-filter_complex",
           graph+f",select='{match}',setpts=N/({FPS}*TB)[v]","-map","[v]",*H264)


if __name__ == "__main__":
    job = Path(sys.argv[1]).resolve()
    story = read(job/"plan.json")
    marks = read(job/"marks.json")
    spec = read(ROOT/"tests/cinema/review.json")[story["id"]]
    if story["fps"] != FPS or story["resolution"] != [640,360] or len(marks) != round(FPS*story["duration"]):
        raise ValueError("Expected complete 30 Hz FAST landscape animation")
    folder = job/"review"
    folder.mkdir(exist_ok=True)
    (comparison if "reference" in spec else lab)(job,folder,marks,spec)
