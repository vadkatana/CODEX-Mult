"""Blender-only ingestion, separate from the Studio HTTP process. Use --disable-autoexec."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from engine.cinema import motion_bank as bank
from capture import extract, TAKES


def cmu(kind):
    name, a, b, c, lead, sha = TAKES[kind]
    link = bank.CMU + "data/0" + name[:2] + "/" + name
    return dict(name="CMU " + name[:-4], category=kind, source=link, rights=bank.CMU + "READMEFIRST.txt",
                license="CMU-BVH-2010", commercial=True, sha256=sha, reference=1, fps=120,
                start=a, middle=b, end=c, lead=lead)


def ingest(path, metadata):
    m = dict(metadata)
    bank.validate_manifest(m)
    if m["license"] == "CMU-BVH-2010" and (m["category"] not in TAKES or m != cmu(m["category"])):
        raise ValueError("Use the pinned CMU manifest")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != m["sha256"]:
            raise ValueError("Source SHA-256 mismatch")
    cycle = m["category"] in bank.GAITS
    if cycle:
        left = m["lead"]
        right = "R" if left == "L" else "L"
        m["contacts"] = [dict(joint="foot." + side, frame=f) for side, f in
                         ((left, m["start"]), (right, m["middle"]), (left, m["end"]))]
    preview = []
    clip = extract(path, bank.PARENTS, m["start"], m.get("middle") if cycle else None,
                   m["end"], m.get("lead"), mapping=m.get("mapping"), rate=m["fps"],
                   reference=m["reference"], action=m.get("action"), preview=preview)
    return bank.save(dict(schema=1, metadata=m, bones=list(bank.PARENTS), clip=clip,
                          root="residual" if cycle else "relative", preview=preview))


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--cmu", type=Path, help="Local folder of the three known CMU takes")
    parser.add_argument("--fetch-cmu", action="store_true", help="Download only the pinned CMU originals")
    parser.add_argument("--manifest", type=Path, help="Local authorised package, JSON list")
    args = parser.parse_args(argv)
    if sum(bool(x) for x in (args.cmu, args.fetch_cmu, args.manifest)) != 1:
        parser.error("Choose one source")
    if args.manifest:
        base = args.manifest.resolve().parent
        for entry in json.loads(args.manifest.read_text(encoding="utf-8-sig")):
            path = (base / entry.pop("file")).resolve()
            if not path.is_relative_to(base):
                raise ValueError("Source must be inside its local package")
            print(ingest(path, entry))
    else:
        folder = args.cmu.resolve() if args.cmu else ROOT / "temp/cmu"
        if args.fetch_cmu:
            folder.mkdir(parents=True, exist_ok=True)
        for kind, (name, *_) in TAKES.items():
            entry = cmu(kind)
            path = folder / name
            if args.fetch_cmu and not path.exists():
                url = entry["source"].replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
                with urllib.request.urlopen(url, timeout=30) as f:
                    data = f.read(1024**2)
                if bank.digest(data) != entry["sha256"]:
                    raise ValueError("Invalid CMU download")
                with path.open("xb") as f:
                    f.write(data)
            print(kind, ingest(path, entry))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
