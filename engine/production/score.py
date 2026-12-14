"""Deterministic short-form instrumental cues. Run with the bundled NumPy interpreter."""

import json
from pathlib import Path
import sys
import wave
import numpy as np

RATE = 48000
SPF = RATE // 30
BUS = {
    "pad": "music",
    "bell": "music",
    "air": "yard",
    "steel": "yard",
    "cloth": "foley",
    "drop": "foley",
    "grit": "foley",
    "pulse": "foley",
}


def synth(kind, t, hz, rng):
    phase = 2 * np.pi * t
    life = t / (t[-1] + 1 / RATE)

    def air(rate):
        # Difference of smoothed noise bands to avoid a white noise floor.
        step = RATE / rate
        knots = np.arange(int(len(t) / step) + 2)
        return np.interp(t * rate, knots, rng.normal(size=len(knots)))

    if kind == "pad":
        tone = sum(
            np.sin(phase * hz * r + 0.07 * np.sin(phase * 0.71)) * amp
            for r, amp in [(1, 0.52), (1.0043, 0.46), (2, 0.26), (3.001, 0.14), (4.013, 0.06)]
        )
        return tone * np.minimum(1, t / 0.32) * (0.79 + 0.21 * np.sin(phase * 0.29)) * (1 - life**4)
    if kind in ("bell", "steel"):
        ratios = (1, 2.013, 3.072, 5.38) if kind == "bell" else (1, 1.628, 2.709, 3.97)
        tone = sum(
            np.cos(phase * hz * r) * np.exp(-t * (0.94 + 0.72 * j)) / (1 + j) for j, r in enumerate(ratios)
        )
        return tone * (1 - np.exp(-t * 136))
    if kind == "air":
        return (air(152) * 0.72 + air(627) * 0.31 + air(3760) * 0.081) * (0.6 + 0.31 * np.sin(phase * 0.34))
    if kind == "cloth":
        return (
            (air(470) * 0.51 + air(2150) * 0.23 + air(8300) * 0.09)
            * np.sin(life * np.pi) ** 2
            * (0.64 + 0.26 * np.sin(phase * 11 + 0.3))
        )
    if kind == "pulse":
        return (
            np.sin(phase * hz + 2.1 * np.sin(phase * 1.78))
            + 0.29 * np.cos(phase * 2 * hz)
            + 0.19 * air(290)
        ) * np.sin(life * np.pi) ** 1.39
    if kind == "drop":
        return (
            (np.sin(phase * hz - 21 * np.exp(-41 * t)) + 0.34 * np.sin(phase * hz * 2.016))
            * np.exp(-5.41 * t)
            + 0.47 * air(910) * np.exp(-23 * t)
            + 0.25 * air(6720) * np.exp(-79 * t)
        )
    if kind == "grit":
        return (np.sin(phase * hz) + 0.72 * air(4500)) * np.exp(-81 * t)
    raise ValueError(kind)


def write(path, sound):
    with wave.open(str(path), "wb") as f:
        f.setparams((2, 2, RATE, 0, "NONE", "uncompressed"))
        f.writeframes((np.clip(sound, -1, 1) * 32766).astype("<i2").tobytes())


def compose(config, out):
    n = config["frames"]
    if type(n) is not int or not 1 <= n <= 900:
        raise ValueError("Expected 1..900 frames")
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(config.get("seed", 0))
    stems = {k: np.zeros((n * SPF, 2)) for k in sorted(set(BUS.values()))}
    for kind, at, duration, freq, gain, pan in config["cues"]:
        if not (
            1 <= at <= n and 1 <= duration <= n and 0 <= gain <= 1 and 0 <= freq <= 4000 and -1 <= pan <= 1
        ):
            raise ValueError("Invalid instrument cue")
        start = (at - 1) * SPF
        end = min(n * SPF, start + duration * SPF)
        t = np.arange(end - start) / RATE
        note = synth(kind, t, freq, rng)
        note *= np.minimum(1, np.minimum(t / 0.0018, t[::-1] / 0.048))
        stem = stems[BUS[kind]]
        stem[start:end] += note[:, None] * gain * np.sqrt([[1 - pan, 1 + pan]])
    for stem in stems.values():
        dry = stem.copy()
        for delay, amount in [(41, 0.135), (73, 0.11), (127, 0.075), (233, 0.057), (337, 0.034)]:
            j = int(RATE * delay / 1000)
            stem[j:] += amount * dry[:-j, ::-1]
        ramp = np.arange(len(stem))
        stem *= np.minimum(1, np.minimum(ramp / (RATE * 0.055), ramp[::-1] / (RATE * 0.14)))[:, None]
    mix = sum(stems.values())
    if not np.isfinite(mix).all() or not np.any(mix):
        raise ValueError("Silent or invalid score")
    gain = 0.79 / max(np.max(abs(mix)), *(np.max(abs(s)) for s in stems.values()))
    for name, audio in stems.items():
        write(out / (name + ".wav"), audio * gain)
    write(out / "mix.wav", mix * gain)


if __name__ == "__main__":
    compose(json.loads(Path(sys.argv[1]).read_text(encoding="utf8")), Path(sys.argv[2]))
