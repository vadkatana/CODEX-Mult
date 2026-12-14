"""Frame-exact local review cuts. No interpolation or tempo changes."""

from pathlib import Path
import os, subprocess, json, wave
from .pack import api, check, valid_id, FPS, ROOT
from .captions import overlay


def board(job, pack):
    frames = []
    for shot in pack["shots"]:
        picks = sorted(
            f
            for f in (job / "board").glob("??????.png")
            if f.stem.isdigit() and shot["first"] <= int(f.stem) <= shot["last"]
        )
        frames.append(int(picks[0].stem) if picks else (shot["first"] + shot["last"]) // 2)
    return frames


def samples(job, pack):
    cfg = job / "review.json"
    parts = api.read(cfg) if cfg.exists() else pack["direction"].get("samples", {})
    result = {}
    for name, spans in parts.items():
        check(
            valid_id.fullmatch(name) and name != "all_tests" and not name.startswith("take_") and spans,
            "Invalid clip name or spans",
        )
        cut = []
        for i, a, b in spans:
            check(1 <= i <= len(pack["shots"]), "Shot number")
            shot = pack["shots"][i - 1]
            check(1 <= a <= b <= shot["frames"], "Excerpt outside " + shot["id"])
            cut.extend(range(shot["first"] + a - 1, shot["first"] + b))
        result[name] = cut
    check(sum(map(len, result.values())) <= 900, "Short excerpts only")
    return result


def encode(job, folder, name, frames):
    check(
        (valid_id.fullmatch(name) or (name.startswith("take_") and valid_id.fullmatch(name[5:])))
        and 0 < len(frames) <= 900,
        "Invalid excerpt",
    )
    out = job / "review"
    out.mkdir(exist_ok=True)
    inputs = out / (name + ".ffconcat")
    inputs.write_text("".join(f"file '../{folder}/{f:06}.png'\n" for f in frames), encoding="ascii")
    wav = out / (name + ".wav")
    with wave.open(str(job / "mix.wav"), "rb") as src, wave.open(str(wav), "wb") as dst:
        n, rem = divmod(src.getframerate(), FPS)
        check(not rem, "Sound sample rate")
        dst.setparams(src.getparams())
        for f in frames:
            check(
                0 < f <= src.getnframes() // n and (job / folder / f"{f:06}.png").is_file(),
                f"Missing frame {f}",
            )
            src.setpos((f - 1) * n)
            dst.writeframesraw(src.readframes(n))
    path = out / (name + ".pending.mp4")
    overlay_filter = overlay(ROOT, api.read(job / "pack.json"), frames, out / name)
    api.child(
        [
            api.FF,
            "-v",
            "error",
            "-y",
            "-r",
            FPS,
            "-f",
            "concat",
            "-safe",
            0,
            "-i",
            inputs,
            "-i",
            wav,
            "-map",
            "0:v",
            "-map",
            "1:a",
            *(["-vf", overlay_filter] if overlay_filter else []),
            "-c:v",
            "libx264",
            "-threads",
            3,
            "-crf",
            16,
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            path,
        ],
        job,
        "encode.log",
    )
    info = json.loads(
        subprocess.check_output([api.PROBE, "-v", "error", "-show_streams", "-of", "json", path])
    )
    v, a = info["streams"]
    check(
        (v["codec_name"], v["width"], v["height"], v["avg_frame_rate"], int(v["nb_frames"]))
        == ("h264", 1280, 720, "30/1", len(frames))
        and abs(float(a["duration"]) - len(frames) / FPS) < 0.025,
        "Review format",
    )
    api.save(out / (name + ".json"), dict(frames=frames, video=v, audio=a))
    os.replace(path, out / (name + ".mp4"))


def sheet(job, identity):
    """Assemble a 720p character contact sheet from the ten full-size lab views."""
    root = job / "lab" / identity
    font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arialbd.ttf"
    if not font.is_file():
        font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    face = font.as_posix().replace(":", r"\:")

    def text(x, y, label, size=16, color="c1cbd9"):
        if not font.is_file():
            return ""
        return f",drawtext=fontfile='{face}':text='{label}':fontsize={size}:fontcolor=0x{color}:x={x}:y={y}"

    cmd = [api.FF, "-v", "error", "-y", "-filter_complex_threads", 2]
    graph = []
    for i, name in enumerate(
        ["Front", "Three quarter", "Side", "Rear", "Doubt", "Anger", "Fear", "Smile", "Walk", "Fold"]
    ):
        cmd += ["-i", root / (name + ".png")]
        if i < 4:
            crop = "crop=544:720,scale=310:410"
        else:
            crop = "crop=720:720,scale=202:202"
        graph.append(f"[{i}:v]{crop},setsar=1[v{i}]")
    grid = "".join(f"[v{i}]" for i in range(10))
    layout = "|".join([f"{14 + i * 314}_56" for i in range(4)] + [f"{14 + i * 210}_491" for i in range(6)])
    grid += "xstack=inputs=10:layout=" + layout + ":fill=0x141923,pad=1280:720:0:0:color=0x141923"
    grid += text(16, 14, identity, 26, "ffffff") + text(974, 20, "CHARACTER LAB    /    PROXY", 18, "ffc45c")
    for i, label in enumerate(["FRONT", "THREE QUARTER", "PROFILE", "REAR"]):
        grid += text(18 + i * 314, 471, label, 12)
    for i, label in enumerate(["DOUBT", "ANGER", "FEAR", "SMILE", "WALK", "FOLD"]):
        grid += text(18 + i * 210, 701, label, 12)
    graph.append(grid + "[sheet]")
    api.child(
        [
            *cmd,
            "-filter_complex",
            ";".join(graph),
            "-map",
            "[sheet]",
            "-frames:v",
            1,
            "-threads",
            2,
            root / "Sheet.png",
        ],
        job,
        "sheets.log",
    )
