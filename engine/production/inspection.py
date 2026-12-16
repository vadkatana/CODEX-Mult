"""Frame contracts for offline Production inspection. No Blender dependency."""

import math


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(cfg, first, last):
    """Absolute inclusive frame numbers. A jump belongs to the incoming shot."""
    require(
        isinstance(cfg, dict)
        and not cfg.keys()
        - {
            "shots",
            "roots",
            "units_per_meter",
            "contacts",
            "visibility",
            "deformations",
            "allowed",
            "axis",
            "max_step_mm",
            "max_turn_deg",
            "max_joint_deg",
        },
        "Unknown inspection option",
    )

    def scalar(n):
        return type(n) in (float, int) and math.isfinite(n) and n >= 0

    def name(n):
        return isinstance(n, str) and bool(n.strip())

    for k in ("units_per_meter", "max_step_mm", "max_turn_deg", "max_joint_deg"):
        require(scalar(cfg.get(k, 1)), k)
    require(cfg.get("units_per_meter", 1) > 0, "Invalid scale")
    for k in ("roots", "axis", "contacts", "visibility", "deformations", "allowed", "shots"):
        require(isinstance(cfg.get(k, []), list), k)
    for k in ("roots", "axis"):
        names = cfg.get(k, [])
        require(all(name(n) for n in names) and len(set(names)) == len(names), k)
    require(len(cfg.get("axis", [])) in (0, 2), "Expected two axis objects")

    def window(row, keys):
        require(
            isinstance(row, dict)
            and not row.keys() - {"first", "last"} - keys
            and all(type(row.get(k)) is int for k in ("first", "last"))
            and first <= row["first"] <= row["last"] <= last,
            "Invalid interval or field",
        )

    shots = cfg.get("shots", [dict(id="scene", first=first, last=last)])
    cursor = first
    ids = set()
    for shot in shots:
        window(shot, {"id", "jump"})
        require(
            name(shot.get("id"))
            and shot["id"] not in ids
            and shot["first"] == cursor
            and type(shot.get("jump", False)) is bool,
            "Overlapping, duplicate or missing shots",
        )
        cursor = shot["last"] + 1
        ids.add(shot["id"])
    require(cursor == last + 1, "Shots must cover the timeline")
    for row in cfg.get("contacts", []):
        window(row, {"id", "probe", "bone", "vertex", "target", "min_mm", "max_mm", "slip_mm"})
        require(
            all(name(row.get(k)) for k in ("id", "probe", "target"))
            and row["id"] not in ids
            and row["probe"] != row["target"],
            "Invalid contact ID or pair",
        )
        ids.add(row["id"])
        require(
            not ("vertex" in row and "bone" in row)
            and ("vertex" not in row or type(row["vertex"]) is int and row["vertex"] >= 0)
            and ("bone" not in row or name(row["bone"])),
            "Select a bone, vertex or origin",
        )
        require(
            all(scalar(row[k]) for k in ("min_mm", "max_mm", "slip_mm") if k in row)
            and ("min_mm" in row or "max_mm" in row)
            and row.get("min_mm", 0) <= row.get("max_mm", math.inf),
            "Invalid distance limits",
        )
    for row in cfg.get("deformations", []):
        window(row, {"object", "vertex", "reference", "min_mm", "max_mm"})
        require(
            name(row.get("object"))
            and type(row.get("reference")) is int
            and first <= row["reference"] <= row["first"]
            and type(row.get("vertex")) is int
            and row["vertex"] >= 0
            and scalar(row.get("min_mm"))
            and ("max_mm" not in row or scalar(row["max_mm"]) and row["max_mm"] >= row["min_mm"]),
            "Invalid deformation probe",
        )
    for row in cfg.get("visibility", []):
        window(row, {"object", "visible"})
        require(name(row.get("object")) and type(row.get("visible")) is bool, "Invalid visibility cue")
    for row in cfg.get("allowed", []):
        window(row, {"meshes"})
        pair = row.get("meshes")
        require(
            isinstance(pair, list) and len(pair) == 2 and all(map(name, pair)) and pair[0] != pair[1],
            "Name two exact mesh objects",
        )
    return shots


def excerpts(report, padding=6, budget=180):
    """Deduplicate overlapping issue windows. Preserve both sides of a cut."""
    require(
        type(padding) is int and 0 <= padding <= 90 and type(budget) is int and 1 <= budget <= 900,
        "Check padding or frame budget",
    )
    first, last = report["first"], report["last"]
    selected = set()
    missed = set()
    # Reserve the offending frames before distributing context around them.
    centers = sorted({x["frame"] for x in report["issues"]})
    require(all(type(f) is int and first <= f <= last for f in centers), "Issue outside timeline")
    landmarks = {s["first"] for s in report["shots"][1:]}
    for field in ("contacts", "visibility", "deformations"):
        for cue in report.get("contract", {}).get(field, []):
            landmarks.update((cue["first"], cue["last"]))
    centers.extend(sorted(landmarks - set(centers)))
    for distance in range(padding + 1):
        for f in centers:
            for n in (f - distance, f + distance):
                if first <= n <= last and len(selected) < budget:
                    selected.add(n)
    missed.update(set(centers) - selected)
    spans = []
    for i, shot in enumerate(report["shots"], 1):
        for f in sorted(selected):
            if not shot["first"] <= f <= shot["last"]:
                continue
            local = f - shot["first"] + 1
            if spans and spans[-1][0] == i and spans[-1][2] == local - 1:
                spans[-1][2] = local
            else:
                spans.append([i, local, local])
    return dict(frames=sorted(selected), missed=sorted(missed), samples={"attention": spans} if spans else {})


def plan(report, folder, profile="standard", padding=6, budget=180, pack=None):
    """Plan a quality.py pass. Never populate, repair or evict the cache."""
    import json
    import shutil

    from . import quality

    require(
        report.get("fps") == 30 and report["first"] >= 1,
        "Production preview requires 30 fps and positive frame IDs",
    )
    require(profile in quality.PROFILES, "Unknown quality profile")
    validate({"shots": report["shots"]}, report["first"], report["last"])
    result = excerpts(report, padding, budget)
    if pack is not None:
        # Editorial cuts can fall inside a single Production shot.
        shots = [{k: s[k] for k in ("first", "last", "id")} for s in pack["shots"]]
        validate({"shots": shots}, report["first"], report["last"])
        mapped = excerpts(
            dict(report, shots=shots, contract={}, issues=[dict(frame=f) for f in result["frames"]]),
            0,
            budget,
        )
        result["samples"] = mapped["samples"]
    target = folder / profile
    meta = target / "source.json"
    if meta.exists():
        source = json.loads(meta.read_text(encoding="utf-8"))
        require(
            source["source"] == report["scene_sha256"]
            and source["samples"] == quality.PROFILES[profile]
            and source["fps"] == 30
            and source["size"] == list(quality.SIZE),
            "Different scene or profile",
        )
    elif target.exists() and any(target.iterdir()):
        raise ValueError("Unidentified cache")
    pending = []
    for f in result["frames"]:
        path = target / f"{f:06}.png"
        if not quality.valid(path):
            pending.append(f)
    # Pass the full selection so quality.py also rechecks Blender/GPU identity.
    selected = result["frames"]
    frames = ",".join(map(str, selected))
    nearest = target.resolve()
    while not nearest.exists():
        nearest = nearest.parent
    free = shutil.disk_usage(nearest).free
    # Reserve the existing 2 GiB floor plus one valid file per pending frame.
    # A previous bad frame is copied to history during replacement.
    history = sum(p.stat().st_size for f in pending if (p := target / f"{f:06}.png").is_file())
    required = 2 * 1024**3 + len(pending) * 16 * 1024**2 + history
    result.update(
        pending=pending,
        frame_spec=frames,
        profile=profile,
        free_bytes=free,
        reserve_bytes=required,
        space_ok=free >= required,
        avoided_frames=report["last"] - report["first"] + 1 - len(selected),
    )
    return result


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    cli = argparse.ArgumentParser(description="Plan bounded Production review windows without a render")
    cli.add_argument("report", type=Path)
    cli.add_argument("folder", type=Path, help="Existing or prospective quality.py output root")
    cli.add_argument("--profile", choices=["standard", "ultra"], default="standard")
    cli.add_argument("--budget", type=int, default=180)
    cli.add_argument("--padding", type=int, default=6)
    cli.add_argument("--pack", type=Path)
    cli.add_argument("--samples", type=Path, help="New review.json for a matching Production pack")
    args = cli.parse_args()
    data = json.loads(args.report.read_text(encoding="utf-8-sig"))
    compiled = json.loads(args.pack.read_text(encoding="utf-8-sig")) if args.pack else None
    result = plan(data, args.folder, args.profile, args.padding, args.budget, compiled)
    if args.samples:
        require(compiled and result["samples"], "Supply --pack and a nonempty selection")
        with args.samples.open("x", encoding="utf-8") as fp:
            json.dump(result["samples"], fp)
    print(json.dumps(result, indent=2))
