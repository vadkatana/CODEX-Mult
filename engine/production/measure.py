"""Compare completed matched PNG samples against the highest sample count."""

import json
from collections import Counter
from pathlib import Path
import statistics
import subprocess
import sys

from .quality import SAMPLES, SIZE, valid


def luma(ffmpeg, path):
    return subprocess.check_output(
        [ffmpeg, "-v", "error", "-threads", "1", "-i", path, "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    )


def compare(folder, ffmpeg):
    runs = {}
    meta = None
    for n in SAMPLES:
        leaf = folder / ("s%d" % n)
        config = json.loads((leaf / "source.json").read_text())
        if config.pop("samples") != n or (meta is not None and config != meta):
            raise ValueError("Different source or GPU")
        meta = config
        rows = [json.loads(row) for row in (leaf / "times.jsonl").read_text().splitlines()]
        runs[n] = {row["frame"]: row["seconds"] for row in rows}
    keys = sorted(runs[SAMPLES[0]])
    if not keys or any(sorted(t) != keys for t in runs.values()):
        raise ValueError("Missing matched frames")
    diffs = {n: Counter() for n in runs}
    for frame in keys:
        values = {}
        for n in runs:
            path = folder / f"s{n}" / f"{frame:06}.png"
            if not valid(path):
                raise ValueError(path)
            values[n] = luma(ffmpeg, path)
        ref = values[max(runs)]
        for n in runs:
            diffs[n].update(abs(x - y) for x, y in zip(values[n], ref))
    total = SIZE[0] * SIZE[1] * len(keys)
    return {
        n: dict(
            mean_s=round(statistics.mean(times.values()), 3),
            median_s=round(statistics.median(times.values()), 3),
            mae=round(sum(k * v for k, v in diffs[n].items()) / total, 4),
            pct_above_3=round(100 * sum(v for k, v in diffs[n].items() if k > 3) / total, 4),
            frame_s={k: round(v, 3) for k, v in times.items()},
        )
        for n, times in runs.items()
    }


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), sys.argv[2]), indent=2))
