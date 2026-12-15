"""Serial cross-platform review on public data. Never requests rendering or speech."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TEMP = ROOT / "temp"
PYTHON = (
    "setup/verify", "tests/cinema/contracts", "tests/cinema/video_pipeline", "tests/production/contracts",
    "tests/production/arrange", "tests/production/release", "tests/production/launchers",
    "tests/production/editorial_runtime", "tests/production/editorial",
    "tests/production/interaction", "tests/production/drop",
    "tests/production/continuity", "tests/production/combined", "tests/web/notes", "tests/web/screenplay", "tests/web/test_backend",
)
BLENDER = {
    "tests/cinema/capture_formats": ["--", "temp/cmu"],
    "tests/cinema/bank_formats": ["--", "temp/cmu"],
    "tests/cinema/bank_apply": [],
    "tests/cinema/bank_extended": [],
    "tests/cinema/capture_layers": [],
    "tests/cinema/expression_map": [],
    "tests/cinema/contact_review": [],
    "tests/cinema/locomotion": [],
    "tests/production/contact_ik": [],
    "tests/production/set_assets": [],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blender", required=True, type=Path)
    parser.add_argument("--phase2",action="store_true",help="Include the extended CMU and CC0 integrations")
    args = parser.parse_args()
    exe = args.blender.resolve(strict=True)
    python = list(PYTHON)
    blender = dict(BLENDER)
    if args.phase2:
        python.extend(["tests/cinema/library2","tests/production/sequence"])
        blender["tests/cinema/sets2"] = []
    env = dict(os.environ, TOON_BLENDER=str(exe), TEMP=str(TEMP), TMP=str(TEMP), TMPDIR=str(TEMP),
               OPENBLAS_NUM_THREADS="1", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    TEMP.mkdir(exist_ok=True)
    report = TEMP / "review-v2.json"
    logs = TEMP / "review-v2"
    logs.mkdir(exist_ok=True)
    results = []
    for path in [*python, *blender]:
        args = [sys.executable, "-B", path+".py"]
        if path in blender:
            args = [str(exe), "-b", "--factory-startup", "--disable-autoexec",
                    "--python-exit-code", "1", "-P", str(ROOT/(path+".py")), *blender[path]]
        log = logs / (path.replace("/", "-")+".log")
        start = time.monotonic()
        with log.open("wb") as stream:
            try:
                status = subprocess.run(args, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                        timeout=240, check=False).returncode
            except subprocess.TimeoutExpired:
                status = -1
        raw = log.read_text(encoding="utf-8", errors="replace")
        passed = status == 0 and "skipped=" not in raw
        results.append(dict(test=path, passed=passed, exit=status,
                            seconds=round(time.monotonic()-start, 2), log=log.name))
        report.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print("PASS" if passed else "FAIL", path, flush=True)
        if not passed:
            print(raw[-1000:], flush=True)
    return 0 if all(row["passed"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
