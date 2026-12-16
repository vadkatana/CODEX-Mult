"""Convert authored, half-open production intervals into native one-based Story V2."""

import hashlib, json, re, math
from fractions import Fraction
import director as api

ROOT = api.ROOT
BASE = ROOT / "projects/.production"
PROFILE = "standard"
FPS = 30
M = 3.35
valid_id = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,40}\Z")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def local(parent, name):
    check(isinstance(name, str) and not re.search(r"[:\\]|(?:^|/)\.\.?(?:/|$)", name), "Bad relative path")
    path = parent / name
    check(path.resolve() == path and path.is_relative_to(parent), "Outside pack")
    return path


def discover():
    return [
        p
        for d in (ROOT / "production", ROOT)
        if d.is_dir()
        for p in d.iterdir()
        if valid_id.fullmatch(p.name)
        and not p.is_symlink()
        and p.resolve() == p
        and (p / "scene.json").is_file()
    ]


def load(path):
    def get(name):
        p = local(path, name)
        check(p.is_file() and p.stat().st_size <= 4_000_000, "Missing or large " + name)
        return api.read(p)

    src, cast, env = [get(x + ".json") for x in ("scene", "characters", "environment")]
    check(
        src["schema_version"] == "1.0-draft" and valid_id.fullmatch(src["project"]), "Pack schema / project"
    )
    check(
        all(type(src[k]) == int and src[k] >= 0 for k in ("episode", "scene", "fps")) and src["fps"] > 0,
        "Invalid timebase or scene number",
    )
    key = f"{src['project'].lower()}_ep{src['episode']:02d}_sc{src['scene']:02d}"
    api.slug(key, "project")
    refs = set()
    actors = {}
    for char in cast["characters"]:
        k = char["id"]
        api.slug(k, "actor")
        check(k not in actors and char["name"] and 0.25 <= char["height_m"] <= 5, "Actor identity / scale")
        actors[k] = char
        refs.add(char["reference"])
    check(0 < len(actors) <= 12, "Cast size")
    if "style_reference" in cast:
        refs.add(cast["style_reference"])
    for p in local(path, "references").iterdir():
        if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
            refs.add("references/" + p.name)
    files = {}
    for ref in sorted(refs):
        p = local(path, ref)
        check(
            ref.startswith("references/") and p.is_file() and p.stat().st_size < 32 * 1024**2,
            "Missing image " + ref,
        )
        content = p.read_bytes()
        check(
            (p.suffix.lower() in (".jpg", ".jpeg") and content.startswith(b"\xff\xd8\xff"))
            or (p.suffix.lower() == ".png" and content.startswith(b"\x89PNG\r\n\x1a\n")),
            "Invalid image " + ref,
        )
        files[ref] = hashlib.sha256(content).hexdigest()
    for pos in env["anchors"].values():
        api.vec(pos, 3, "anchor")
    for zone in env["zones"].values():
        api.vec(zone["bounds_xy"], 4, "bounds")
    fps = src["fps"]
    end = src["frame_range"]["start"]
    ids = set()
    check(end == 0 and 1 <= len(src["shots"]) <= 1000, "Expected complete timeline")
    for sh in src["shots"]:
        k = sh["id"]
        check(valid_id.fullmatch(k) and k.lower() not in ids, "Shot IDs")
        ids.add(k.lower())
        a, b = sh["frame_start"], sh["frame_end_exclusive"]
        check(
            type(a) == type(b) == int
            and a == end
            and b > a
            and Fraction(str(sh["start_s"])) * fps == a
            and Fraction(str(sh["end_s"])) * fps == b,
            k + " discontinuity",
        )
        check(a * FPS % fps == b * FPS % fps == 0, k + " boundaries not representable at target fps")
        check(
            sh["zone"] in env["zones"]
            and all(isinstance(sh[key], str) for key in ("action_ru", "camera_ru", "audio_ru"))
            and isinstance(sh["dialogue_ru"], list)
            and all(isinstance(x, str) for x in sh["dialogue_ru"]),
            k + " content",
        )
        end = b
    check(
        end == src["frame_range"]["end_exclusive"] == Fraction(str(src["duration_seconds"])) * fps, "Length"
    )
    return key, src, actors, env, files


def validate_staging(src, actors, style):
    # Reject misspelled tracks and references here, before Blender starts.
    check(type(style.get("voices", True)) is bool, "voices must be boolean")
    rules = style.get("shots", {})
    known = {shot["id"] for shot in src["shots"]}
    check(not set(rules) - known, "Unknown staging shots")
    check(not set(style.get("roles", {})) - actors.keys(), "Unknown role")
    for role in style.get("roles", {}).values():
        check(role.get("costume", "base") in ("base", "field", "mantle"), "Unknown costume")
    cars = style.get("stage", {}).get("vehicles", {})
    for k, pos in cars.items():
        check(valid_id.fullmatch(k), "Vehicle id")
        api.vec(pos, 3, "vehicle")
    for shot in src["shots"]:
        k = shot["id"]
        r = rules.get(k, {})
        n = (shot["frame_end_exclusive"] - shot["frame_start"]) * FPS // src["fps"]

        if any(key in r for key in ("cuts","acting","air")):
            from . import drama
            drama.validate(r, actors, n)
        if "axis" in r:
            pair = r["axis"]
            check(isinstance(pair, list) and len(pair) == 2 and pair[0] != pair[1]
                  and all(a in actors for a in pair), k + " axis")
        if "contacts" in r:
            from engine.production import interaction
            interaction.validate(r, actors, n)

        def frame(f):
            return type(f) == int and 1 <= f <= n

        def track(keys, count):
            check(keys and all(len(q) == count + 1 and frame(q[0]) for q in keys), k + " keyframe")
            check(all(a[0] < b[0] for a, b in zip(keys, keys[1:])), k + " unordered keyframes")
            for q in keys:
                check(all(type(x) in (float, int) and math.isfinite(x) for x in q), k + " nonfinite value")

        for field in ("eye", "aim", "eye2", "aim2", "locked", "portrait", "grip"):
            if field in r:
                api.vec(r[field], 3, k + " " + field)
        for field in ("eye_track", "aim_track"):
            if field in r:
                track(r[field], 3)
        if "insert" in r:
            at, eye, aim = r["insert"]
            check(frame(at), k + " insert timing")
            api.vec(eye, 3, k)
            api.vec(aim, 3, k)
        if "follow" in r:
            check(r["follow"] in actors, k + " follow")
        for a, pose in r.get("poses", {}).items():
            check(
                a in actors
                and pose
                in "hover fly guard strike recoil wave hood cover lift throw kneel whisper sink down slide tumble loom finish shock silence".split(),
                k + " pose",
            )
        for a, path in r.get("paths", {}).items():
            check(a in actors, k + " actor")
            track(path, 4)
        for a, path in r.get("objects", {}).items():
            check(a in cars, k + " unknown vehicle")
            track(path, 4)
        for a, b, t in r.get("pairs", []) + ([r["pair"]] if "pair" in r else []):
            check(a in actors and b in actors and a != b and frame(t), k + " interaction")
        for e in r.get("events", []):
            check(frame(e["at"]) and valid_id.fullmatch(e["object"]), k + " event")
            check(e["state"] in ("intact", "held", "airborne", "damaged", "crushed", "debris"), k + " state")
            if e["state"] in ("damaged", "crushed", "debris"):
                api.vec(e["point"], 3, k + " point")
        for i, (lo, hi) in r.get("lines", {}).items():
            check(
                i.isdecimal() and int(i) < len(shot["dialogue_ru"]) and frame(lo) and frame(hi) and lo <= hi,
                k + " dialogue cue",
            )
    for name, spans in style.get("samples", {}).items():
        check(
            valid_id.fullmatch(name) and name != "all_tests" and not name.startswith("take_") and spans,
            "Excerpt name",
        )
        for i, lo, hi in spans:
            check(all(type(x) == int for x in (i, lo, hi)) and 1 <= i <= len(src["shots"]), "Excerpt index")
            row = src["shots"][i - 1]
            check(
                1 <= lo <= hi <= (row["frame_end_exclusive"] - row["frame_start"]) * FPS // src["fps"],
                "Excerpt range",
            )
    check(
        sum(hi - lo + 1 for spans in style.get("samples", {}).values() for i, lo, hi in spans) <= 900,
        "Short excerpts only",
    )


def compile_pack(path, style=None):
    key, src, actors, env, files = load(path)
    style = style or {}
    roles = style.get("roles", {})
    rules = style.get("shots", {})
    validate_staging(src, actors, style)
    props = style.get("stage", {}).get("props", {})
    assets = {}
    if props:
        from . import set_assets
        assets = set_assets.validate(props)
        from .drop import solve
        for item in props.values():
            if "drop" in item:
                solve(item, src["duration_seconds"] * FPS)
        for name in assets:
            set_assets.source(name)
    identity = {a: src["project"] + "." + a.capitalize() for a in actors}
    people = {
        a: {
            "preset": roles.get(a, {}).get("preset", "hero"),
            "voice": roles.get(a, {}).get("voice", "ru_roman"),
        }
        for a in actors
    }
    names = {c["name"].split("/")[0].strip(): k for k, c in actors.items()}
    scenes = []
    audit = []
    state = {}
    positions = {k: [i * 1.6, 0, 0, 0] for i, k in enumerate(people)}
    for sh in src["shots"]:
        k = sh["id"]
        rule = rules.get(k, {})
        first = sh["frame_start"] * FPS // src["fps"] + 1
        last = sh["frame_end_exclusive"] * FPS // src["fps"]
        n = last - first + 1
        cast = {**positions, **rule.get("cast", {})}
        for a, p in cast.items():
            check(a in people, k + " unknown actor")
            api.vec(p, 4, k)
        if "beats" in rule:
            from .sequence import prepare
            rule = prepare(rule, cast, n)
        lead = rule.get("lead", next(iter(people)))
        cam = {"type": rule.get("type", "wide"), "actor": lead, "at": 1, "lens": rule.get("lens", 35)}
        actions = rule.get("actions", []).copy()
        scene = dict(
            length=n,
            location=rule.get("location", "warehouse"),
            cast={a: [p[0] * M, p[1] * M, p[3]] for a, p in cast.items()},
            dialogue=[],
            actions=actions,
            emotions=rule.get("emotions", []),
            audio=rule.get("audio", []).copy(),
            lighting={"scheme": "night"},
            cameras=[dict(type=c["type"],actor=c["actor"],at=c["at"],lens=c["lens"])
                     for c in rule.get("cuts",[])] or [cam],
        )
        if rule.get("gait") or rule.get("beats") or rule.get("contacts") or "locomotion" in rule:
            scene["locomotion"] = rule.get("locomotion", {})
        lines = sh["dialogue_ru"]
        for j, text in enumerate(lines):
            name, sep, words = text.partition(":")
            who = names.get(name.split("(")[0].strip())
            check(sep and who, k + " unknown speaker")
            t0, t1 = rule.get("lines", {}).get(str(j), [1 + n * j // len(lines), n * (j + 1) // len(lines)])
            line = dict(
                actor=who,
                id=f"{k.lower()}_{j}",
                at=t0,
                end=t1,
                text=words.strip(),
                stress=style.get("stress", {}),
            )
            if "(" in name:
                line.pop("actor")
                line["type"] = "narrator"
                line["voice"] = people[who]["voice"]
                scene["audio"].append(line)
            else:
                scene["dialogue"].append(line)
        before = dict(state)
        for event in rule.get("events", []):
            check(1 <= event["at"] <= n, k + " event time")
            if "object" in event and "state" in event:
                state[event["object"]] = event["state"]
        row = dict(
            sh,
            first=first,
            last=last,
            frames=n,
            cast=cast,
            start_state=before,
            end_state=dict(state),
            staging=rule,
            coverage=rule.get("coverage", "Не поставлен"),
            status="PROXY" if rule else "unmapped",
        )
        audit.append(row)
        scenes.append(scene)
        positions = dict(cast)
        for a, track in rule.get("paths", {}).items():
            positions[a] = track[-1][1:]
    story = dict(
        version=2,
        id=key,
        title=f"{src['project']} / EP{src['episode']:02d} / SC{src['scene']:02d} · {src['title_ru']}",
        duration=src["duration_seconds"],
        fps=FPS,
        profile=PROFILE,
        orientation="landscape",
        auto=False,
        characters=people,
        scenes=scenes,
    )
    check(api.validate(story) == audit[-1]["last"], "Director frame count")
    return dict(
        id=key,
        pipeline=2,
        delivery=dict(
            engine="BLENDER_EEVEE",
            samples=8,
            format="MP4",
            video="H.264",
            audio="AAC",
            aspect="16:9",
            resolution=story["resolution"],
            fps=FPS,
            profile=PROFILE,
            master=[1920, 1080],
        ),
        story=story,
        shots=audit,
        actors=actors,
        identities=identity,
        environment=env,
        images=files,
        source=src,
        direction=style,
        **({"asset_hashes": assets} if assets else {}),
    )


def load_designs(identities):
    """Read approved local designs without activating a Production revision."""
    designs = {}
    for actor, identity in identities.items():
        design = local(ROOT / "production/library", identity + "/design.json")
        if not design.exists():
            continue
        check(design.is_file() and design.stat().st_size <= 128_000, "Design file size")
        item = api.read(design)
        check(isinstance(item, dict) and len(item.get("locks", [])) <= 64, "Design data")
        if "approved_model" in item:
            from .library import asset_file
            asset_file(identity, item["approved_model"])
        for strand in item.get("locks", []):
            check(2 <= len(strand) <= 32, "Hair curve")
            for pt in strand:
                api.vec(pt, 4, "profile")
        designs[actor] = item
    return designs


def ingest(path, *, activate=True, direction=None):
    from studio import store

    key = load(path)[0]
    sidecar = local(ROOT / "production/direction", key + ".json")
    style = direction if direction is not None else (api.read(sidecar) if sidecar.exists() else {})
    sound = local(ROOT / "production/soundtracks", key + ".json")
    if sound.is_file():
        cfg = api.read(sound)
        check(isinstance(cfg, dict) and set(cfg) == {"voices"}, "Soundtrack config")
        style["voices"] = cfg["voices"]
    pack = compile_pack(path, style)
    designs = load_designs(pack["identities"])

    def fingerprint(data):
        return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]

    rev = fingerprint([pack, designs])
    folder = local(BASE, key)
    job = folder / rev
    job.mkdir(exist_ok=True, parents=True)
    if not (job / "designs.json").exists():
        api.save(job / "designs.json", designs)
    (job / "logs").mkdir(exist_ok=True)
    for name, value in [
        ("pack", pack),
        ("delivery", pack["delivery"]),
        ("story", pack["story"]),
        ("plan", api.contract.compile_story(pack["story"])),
        ("shots", pack["shots"]),
    ]:
        if not (job / (name + ".json")).exists():
            api.save(job / (name + ".json"), value)
    from .audit import audit

    audit(job, pack)
    if not activate:
        return job
    store.initialize()
    with store.db(write=True) as db:
        origin = "production:" + key
        row = db.execute("SELECT id FROM projects WHERE origin=?", (origin,)).fetchone()
        pid = row["id"] if row else store.create(db, pack["story"], "Production · " + key, origin)
    api.save(
        job.parent / "current.json", dict(revision=rev, project=pid, path=path.relative_to(ROOT).as_posix())
    )
    return job
