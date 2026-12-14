"""Non-vocal Production audio and frame-indexed author captions for arbitrary cut lists."""

from pathlib import Path
import copy
import re
import textwrap

FPS = 30


def music_only(story):
    """Keep author dialogue in the editing document but never send it to a speaker."""
    result = copy.deepcopy(story)
    for scene in result["scenes"]:
        scene["dialogue"] = []
        events = [e for e in scene.get("audio", []) if e["type"] != "narrator"]
        if any(e["type"] == "wav" for e in events):
            raise ValueError("Check external WAV for speech before using an instrumental mix")
        scene["audio"] = events
    return result


def spans(pack, frames):
    """One-based inclusive source time, zero-based half-open output time."""
    words = {}
    for shot, scene in zip(pack["shots"], pack["story"]["scenes"], strict=True):
        lines = scene["dialogue"] + [e for e in scene.get("audio", []) if e["type"] == "narrator"]
        for line in lines:
            index = int(line["id"].rsplit("_", 1)[1])
            speaker = shot["dialogue_ru"][index].split(":", 1)[0].strip()
            for f in range(shot["first"] + line["at"] - 1, shot["first"] + line["end"]):
                words.setdefault(f, []).append((speaker, line["text"]))
    active, start = (), 0
    for i, frame in enumerate([*frames, None]):
        current = tuple(words.get(frame, []))
        if current != active:
            if active:
                yield start, i, active
            active, start = current, i


def stamp(f, base):
    ticks = f * base // FPS if base == 100 else round(f * base / FPS)
    sec, sub = divmod(ticks, base)
    minute, sec = divmod(sec, 60)
    hour, minute = divmod(minute, 60)
    if base == 100:
        return f"{hour}:{minute:02}:{sec:02}.{sub:02}"
    return f"{hour:02}:{minute:02}:{sec:02},{sub:03}"


def escaped(s):
    # Prevent control escapes and override tags from being interpreted by libass.
    return " ".join(s.split()).translate(str.maketrans({"\\": "＼", "{": "｛", "}": "｝"}))


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Line,Arial,33,&H00F4F7FF,&H00FFFFFF,&H00130E0A,&H8F0B0705,-1,0,0,0,100,100,0,0,1,1.9,1.2,1,53,53,43,1
Style: Name,Arial,21,&H008FD2FF,&H00FFFFFF,&H00130E0A,&H800B0705,-1,0,0,0,100,100,3,0,1,1.5,1,1,53,53,43,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def write(pack, frames, dest):
    """Write sidecars without altering source text or audio."""
    ass, srt = [HEADER], []
    for index, (a, b, lines) in enumerate(spans(pack, frames), 1):
        srt += [str(index), f"{stamp(a, 1000)} --> {stamp(b, 1000)}"]
        srt += [f"{name}: {text}" for name, text in lines] + [""]
        left, right = stamp(a, 100), stamp(b, 100)
        offset = 43
        for name, text in reversed(lines):
            phrase = escaped(text)
            parts = re.split(r"(?<=[.!?…]) +", phrase) if len(phrase) > 29 else [phrase]
            rows = []
            for sentence in parts:
                width = 32 if len(sentence) <= 32 else 29
                rows.extend(textwrap.wrap(sentence, width=width, break_long_words=False))
            for style, value in [("Line", r"\N".join(rows)), ("Name", escaped(name).upper())]:
                ass.append(f"Dialogue: 0,{left},{right},{style},,0,0,{offset},,{value}")
                offset += len(rows) * 34 + 4 if style == "Line" else 29
    dest.with_suffix(".ass").write_text("\n".join(ass) + "\n", encoding="utf8")
    dest.with_suffix(".srt").write_text("\n".join(srt) + "\n", encoding="utf8")
    return bool(srt)


def overlay(root, pack, frames, dest):
    if pack["direction"].get("voices", True):
        return None
    if not write(pack, frames, dest):
        return None
    name = dest.with_suffix(".ass").resolve().relative_to(Path(root).resolve()).as_posix()
    if not re.fullmatch(r"[a-zA-Z0-9_./-]+", name):
        raise ValueError("Use simple relative production paths")
    return "ass=filename=" + name
