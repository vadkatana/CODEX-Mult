"""Frame-indexed instrumental stems for long Production cuts, without a speech path."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import wave

import numpy as np

from . import score

FPS = 30
SPF = score.SPF
RATE = score.RATE
STEMS = ("music", "wind", "industry", "steps", "impacts", "heartbeat")
INSTRUMENTS = set(score.BUS) | {"felt", "bow", "thrum", "heart", "shoe", "scrape", "rush", "rubble"}
BLOCK = 4 * RATE
ROOM = ((29, .103), (49, .067), (89, .089), (131, .053), (197, .049),
        (307, .032), (433, .023), (569, .019), (811, .014), (1019, .009))


def timbre(kind, t, hz, rng):
    if kind in score.BUS:
        return score.synth(kind, t, hz, rng)
    phase = 2 * np.pi * t
    u = t / (t[-1] + 1 / RATE)

    def noise(band):
        knots = rng.standard_normal(int(t[-1] * band) + 2)
        return np.interp(t * band, np.arange(len(knots)), knots)

    if kind == "felt":
        tone = np.zeros_like(phase)
        for k, amp in enumerate((.76, .35, .29, .105, .062, .09, .024, .012), 1):
            partial = phase * hz * k * (1 + .00012 * k * k)
            tone += (np.sin(partial) + .36 * np.sin(partial * 1.0018)) * amp * np.exp(-t * (.68 + .23 * k))
        return tone * (1 - np.exp(-t * 113)) + noise(830) * np.exp(-t * 70) * .085
    if kind == "bow":
        tone = np.zeros_like(phase)
        for ratio in (.995, 1, 1.003):
            v = rng.uniform(0, 6)
            a = (phase * hz * ratio + v + .079 * np.sin(phase * rng.uniform(4.6, 5.3) + v)
                 + .51 * np.sin(phase * .27 + v))
            for k, amp in enumerate((.47, .24, .085, .09, .043, .035, .026, .014), 1):
                tone += amp * np.sin(a * k)
        return (tone + .013 * noise(2860)) * np.sin(np.pi * u) ** .94
    if kind == "thrum":
        return (np.sin(phase * hz - 6 * np.exp(-23 * t)) + .33 * np.sin(phase * hz * 2.003)
                + .19 * noise(230)) * np.exp(-t * 6.1)
    if kind == "heart":
        return (np.sin(phase * hz - 1.6 * np.exp(-28 * t)) + .16 * noise(173)) * u * 22 * np.exp(-u * 9)
    if kind == "shoe":
        return ((np.sin(phase * hz - 8 * np.exp(-55 * t)) + .69 * noise(383)) * np.exp(-25 * t)
                + noise(1980) * .41 * np.exp(-12 * t)
                + noise(6210) * .22 * np.exp(-abs(t - .086) * 55))
    if kind == "scrape":
        return (np.sin(phase * hz + 1.5 * np.sin(phase * 9.1) + noise(277) * .31)
                * (.28 + .11 * noise(37)) + noise(5760) * .19 + noise(1060) * .29) * np.sin(np.pi * u)
    if kind == "rush":
        return (noise(193) + .38 * noise(1160) + .09 * noise(7480)
                + .46 * np.sin(phase * hz * (1.42 - .41 * u))) * np.sin(np.pi * u) ** 3
    if kind == "rubble":
        return (noise(370) + noise(3800) * .37 + noise(116) * .71) * np.exp(-3.2 * u) * (.8 + .32 * noise(17))
    raise ValueError(f"Unknown sound {kind}")


def arrange(config, folder):
    frames, cues = config["frames"], config["cues"]
    if type(frames) is not int or not 1 <= frames <= 54000 or not cues:
        raise ValueError("Invalid timeline")
    for bus, kind, at, length, hz, gain, pan in cues:
        if not (bus in STEMS and kind in INSTRUMENTS and type(at) is int and type(length) is int
                and 1 <= at <= frames and 1 <= length <= 900 and at + length - 1 <= frames
                and 0 < hz <= 1800 and 0 <= gain <= 1 and -1 <= pan <= 1):
            raise ValueError(f"Invalid event {bus} {kind} {at}")
    for bus, windows in config.get("silence", {}).items():
        if bus not in STEMS or any(not 1 <= a <= b <= frames for a, b in windows):
            raise ValueError("Invalid mute range")
    folder.mkdir(parents=True, exist_ok=False)
    n = frames * SPF
    buses = [bus for bus in STEMS if any(row[0] == bus for row in cues)]
    with tempfile.TemporaryDirectory(dir=folder) as temp, ExitStack() as cleanup:
        buffers = {}
        peak = 0
        for bus in buses:
            sound = np.memmap(Path(temp) / bus, dtype="<f4", mode="w+", shape=(n, 2))
            # Windows cannot unlink a mapped file while an exception holds a reference.
            cleanup.callback(sound._mmap.close)
            buffers[bus] = sound
            for index, (track, kind, at, length, hz, gain, pan) in enumerate(cues):
                if track != bus:
                    continue
                rng = np.random.default_rng([config.get("seed", 0), index])
                offset = (at - 1) * SPF
                t = np.arange(length * SPF) / RATE
                note = timbre(kind, t, hz, rng)
                note *= np.minimum(1, np.minimum(t / .003, t[::-1] / .095))
                stereo = note[:, None] * gain * np.sqrt([[1 - pan, 1 + pan]])
                sound[offset:offset+len(t)] += stereo
                room = {"heartbeat": .05, "steps": .58, "wind": .1}.get(bus, 1)
                for delay, amount in ROOM:
                    start = offset + RATE * delay // 1000
                    count = min(n - start, len(t))
                    if count > 0:
                        sound[start:start+count] += stereo[:count, ::-1] * (room * amount)
            # Fade room tails too, so scheduled silence is sample-accurate.
            for a, b in [(1, 0), *config.get("silence", {}).get(bus, []), (frames+1, frames)]:
                left, right = (a - 1) * SPF, b * SPF
                sound[left:right] = 0
                before, after = min(left, RATE // 4), min(n-right, RATE // 4)
                sound[left-before:left] *= np.linspace(1, 0, before)[:, None]
                sound[right:right+after] *= np.linspace(0, 1, after)[:, None]
            peak = max(peak, float(np.max(np.abs(sound))))
        for i in range(0, n, BLOCK):
            mix = sum(buf[i:i+BLOCK] for buf in buffers.values())
            if not np.isfinite(mix).all():
                raise ValueError("Invalid audio")
            peak = max(peak, float(np.max(np.abs(mix))))
        if not peak:
            raise ValueError("Silent timeline")
        scale = .84 * 32767 / peak
        for bus in [*buses, "mix"]:
            with wave.open(str(folder / (bus + ".wav")), "wb") as stream:
                stream.setparams((2, 2, RATE, 0, "NONE", "uncompressed"))
                for i in range(0, n, BLOCK):
                    data = (sum(buf[i:i+BLOCK] for buf in buffers.values())
                            if bus == "mix" else buffers[bus][i:i+BLOCK])
                    stream.writeframesraw(np.rint(data * scale).astype("<i2").tobytes())
        del data, sound
        buffers.clear()
    (folder / "cues.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")


def with_contacts(config, pack):
    from .interaction import sound_cues
    if config["frames"] != pack["shots"][-1]["last"]:
        raise ValueError("Contact cues and score need the same duration")
    from .drop import cues
    items = pack.get("direction", {}).get("stage", {}).get("props", {})
    return dict(config, cues=[*config["cues"], *sound_cues(pack["shots"]), *cues(items, config["frames"])])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--contacts", type=Path, help="Compiled local Production pack.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    if args.contacts:
        config = with_contacts(config, json.loads(args.contacts.read_text(encoding="utf-8-sig")))
    arrange(config, args.output)
