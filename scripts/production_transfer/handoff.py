"""Private Production hand-off. Python 3.11+, stdlib. No network or Git operations."""
import argparse
import datetime
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
LIMIT = 29 * 1024**2
CHUNK = LIMIT - 8192
DOCS = set(".json .md .txt .csv .srt .ass .vtt .pdf .docx .odt .xlsx .ods .yaml .yml".split())
PICTURES = set(".png .jpg .jpeg .webp .tga .tif .tiff .bmp .psd .ora .kra .svg .avif".split())
MODELS = set(".blend .glb .fbx .bvh .obj .mtl .gltf .abc .usd .usda .usdc .usdz".split())
LINKS = PICTURES | MODELS | set(".hdr .exr .dds .otf .ttf .woff .woff2 .vdb .wav .flac .ogg .mp3 .m4a .mp4 .mov .webm .mkv .ies .lut .cube .osl .oso .bin".split())
SKIP = set("""backup backups cache caches temp tmp old archived archive history previews preview
render renders autosave frames sequence sequences logs samples compare warmup proof __pycache__
test tests proxies proxy черновики архив кэш рендеры кадры""".split())
OLD = re.compile(r"(?:^|[_. -])(old|backup|bak|temp|pending|proxy|prev|draft|obsolete|autosave|copy)(?:$|[_. -])", re.I)
REV = re.compile(r"(?i)(?:^|[._ -])(?:v|ver|rev|version)(\d+)(?=$|[._ -])")
PRIVATE = re.compile(r"(?i)(?:^|[. _-])(secrets?|tokens?|credentials?|passwords?|passwd|oauth|private.key|runtime|cookies)([. _-]|$)")
PACK = re.compile(r"([a-zA-Z][a-zA-Z0-9_]*)_ep(\d+)_sc(\d+)", re.I)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def linked(path):
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def safe(root, path):
    """No junctions, symbolic links, network paths or directories outside this checkout."""
    if not path.is_relative_to(root) or ".." in path.parts:
        return False
    current = root
    for name in path.relative_to(root).parts:
        if ":" in name or name.startswith(".") and name != ".production" or PRIVATE.search(name):
            return False
        current = current / name
        if not current.exists() or linked(current):
            return False
    return current.resolve() == current


def executable(root):
    settings = root / "tools/runtime.json"
    values = [os.getenv("TOON_BLENDER"), read(settings).get("blender") if settings.exists() else None,
              "tools/blender/blender.exe", shutil.which("blender"),
              Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation/Blender 5.2/blender.exe"]
    return next((root / p for p in values if p and (root / p).is_file()), None)


def candidates(directory):
    """Yield names without following junctions. Discard dated screenshots only in art dirs."""
    for child in sorted(directory.iterdir()):
        key = child.name.lower()
        if key.startswith(".") or key in SKIP or linked(child) or OLD.search(child.stem) or PRIVATE.search(key):
            continue
        if child.is_dir():
            if not key.startswith(("blendcache_", "quality_", "render_", "frames_", "preview_")):
                yield from candidates(child)
        elif child.is_file():
            yield child


def current_files(paths):
    """Compare explicit v/rev suffixes of the same asset, never unrelated roles by mtime."""
    groups = {}
    for path in paths:
        name = path.as_posix().casefold()
        versions = tuple(int(v) for v in REV.findall(name))
        key = REV.sub("", name)
        groups.setdefault(key, []).append((versions, path))
    for group in groups.values():
        latest = max(v for v, _ in group)
        for version, path in group:
            if version == latest:
                yield path


def numbered(path):
    return re.search(r"(?<!\d)\d{4,}$", path.stem) is not None


class Collection:
    def __init__(self, root, spec, out):
        self.root, self.spec, self.out = root, spec, out
        self.files, self.probes, self.missing, self.notes = {}, {}, [], []
        self.pending = []
        self.blender = executable(root)
        self.name = spec["pack"]
        match = PACK.fullmatch(self.name)
        if not match:
            raise ValueError("Expected PROJECT_EPnn_SCnn")
        self.project = match[1]
        self.base = root / "production" / self.name
        self.art = root / "projects/.production/art"
        self.timeline = []

    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def add(self, path, reason, *, optional=False, dependency=False):
        if dependency and path.is_relative_to(self.root):
            relative = path.relative_to(self.root)
            if (not relative.parts or relative.parts[0].lower() not in
                    {"production", "projects", "assets", "references", "scenes", "catalog", "animations", "textures", "materials"}
                    or any(p.lower() in SKIP for p in relative.parts[:-1])):
                self.missing.append(f"{reason} — зависимость в исключённом каталоге {self.rel(path)}")
                return False
        if path in self.files:
            return True
        ext = path.suffix.lower()
        allowed = LINKS if dependency else DOCS | PICTURES | MODELS | {".mp4"}
        if not (ext in allowed and safe(self.root, path) and path.is_file() and path.stat().st_size):
            if not optional:
                name = self.rel(path) if path.is_relative_to(self.root) else path.name
                self.missing.append(f"{reason} — {name} (нет файла, пустой или вне разрешённой области)")
            return False
        self.files[path] = reason
        if ext == ".blend":
            self.pending.append(path)
        return True

    def scan(self, folder, kind):
        if not safe(self.root, folder) or not folder.is_dir():
            self.missing.append("Нет каталога " + self.rel(folder))
            return
        pool = list(candidates(folder))
        sequence_keys = collections.Counter(
            (p.parent, re.sub(r"\d+$", "", p.stem)) for p in pool
            if p.suffix.lower() == ".png" and numbered(p)
        )
        for path in current_files(pool):
            ext = path.suffix.lower()
            if kind in {"ultra", "v2"} and (1 in [int(v) for v in REV.findall(path.relative_to(folder).as_posix())]):
                continue
            if ext in PICTURES:
                seq = sequence_keys[(path.parent, re.sub(r"\d+$", "", path.stem))]
                if (numbered(path) and seq >= 4
                        and not re.search(r"sheet|board|reference|эскиз|раскадр", self.rel(path), re.I)):
                    continue
                if numbered(path) and kind != "author":
                    continue
                # Preserve author boards and model sheets even if numbered.
                if kind != "author" and not re.search(
                    r"(?i)textures?|materials?|maps?|reference|concept|design|sheet|board|palette|план|эскиз|текстур", self.rel(path)
                ):
                    continue
            elif ext == ".blend":
                if re.search(r"(?i)\.(?:standard|ultra)[._-](?:8|32|64)$", path.stem):
                    continue
                if kind == "ultra" and re.search(r"(?i)\.ultra$", path.stem) and path.with_suffix(".16.blend").exists():
                    continue
            elif ext in {".hdr", ".exr", ".ies", ".cube", ".dds"} and not numbered(path):
                self.add(path, kind, dependency=True)
                continue
            elif ext not in DOCS | MODELS:
                continue
            self.add(path, kind)

    def json(self, file, reason):
        if self.add(file, reason):
            try:
                content = read(file)
                if isinstance(content, dict):
                    return content
            except (ValueError, OSError):
                pass
            self.missing.append("Не читается JSON " + self.rel(file))
        return {}

    def scene(self):
        src = self.json(self.base / "scene.json", "cut")
        cast = self.json(self.base / "characters.json", "cast")
        env = self.json(self.base / "environment.json", "environment")
        shots = src.get("shots", [])
        fps = src.get("fps")
        if not (env.get("zones") and "anchors" in env):
            self.missing.append("Нет зон или якорей")
        if not cast.get("characters"):
            self.missing.append("Нет списка персонажей")
        last = 0
        for index, row in enumerate(shots, 1):
            a, b = row.get("frame_start"), row.get("frame_end_exclusive")
            if not (type(fps) is int and fps > 0 and type(a) is int and type(b) is int
                    and a == last and b > a and a*30 % fps == b*30 % fps == 0
                    and row.get("zone") in env.get("zones", {})
                    and all(k in row for k in ("camera_ru", "action_ru", "audio_ru", "dialogue_ru"))):
                self.missing.append(f"Проблема монтажной карты, план {index}")
                break
            self.timeline.append([row["id"], 1 + a*30//fps, b*30//fps])
            last = b
        if not self.timeline or last != src.get("frame_range", {}).get("end_exclusive"):
            self.missing.append("Не совпадают границы сцены")
        if self.spec.get("parts"):
            pos = 0
            for count, end in self.spec["parts"]:
                pos += count
                if pos > len(self.timeline) or self.timeline[pos-1][2] != end:
                    self.missing.append(f"Проверить конец плана {pos} на кадре {end}")
            if pos != len(shots):
                self.missing.append(f"Ожидалось {pos} планов, получено {len(shots)}")
        if cast.get("style_reference"):
            self.add(self.base / cast["style_reference"], "style")
        self.scan(self.base, "author")
        for role in cast.get("characters", []):
            actor = role["id"]
            if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", actor):
                self.missing.append("Неверный ID роли")
                continue
            ref = role.get("reference", "")
            if not ref.startswith("references/"):
                self.missing.append("Некорректный путь к эскизу " + actor)
            else:
                self.add(self.base / ref, "model sheet " + actor)
            folder = self.root / "production/library" / (self.project + "." + actor.capitalize())
            if not safe(self.root, folder):
                self.notes.append(f"{actor} — нет собственной записи в production/library, проверьте сцены")
                continue
            config = self.json(folder / "design.json", "design " + actor) if (folder / "design.json").exists() else {}
            key = config.get("approved_model")
            if key:
                if not re.fullmatch("[0-9a-f]{64}", key):
                    self.missing.append("Некорректная ссылка approved_model " + actor)
                    continue
                model = folder / "models" / (key + ".blend")
                if self.add(model, "approved " + actor) and sha(model) != key:
                    self.missing.append("Не совпадает SHA-256 модели " + actor)
                self.add(model.with_suffix(".json"), "intake", optional=True)
            else:
                self.notes.append(f"{actor} — нет approved_model, проверьте модель в художественном пакете")
            for path in current_files(candidates(folder)):
                if "models" in path.relative_to(folder).parts or re.fullmatch("[a-f0-9]{16,64}", path.stem):
                    continue
                if path.suffix.lower() in MODELS | DOCS and not (key and path.suffix.lower() in MODELS):
                    self.add(path, "library " + actor)

    def discover(self):
        self.scene()
        for section in ("direction", "soundtracks"):
            path = self.root / "production" / section / (self.name.lower() + ".json")
            if section == "direction" or path.exists():
                sidecar = self.json(path, section)
                if section == "direction":
                    missing = [k for k, _, _ in self.timeline if k not in sidecar.get("shots", {})]
                    if missing:
                        self.notes.append("Нет постановки в direction для " + ", ".join(missing))
        current = self.root / "projects/.production" / self.name.lower() / "current.json"
        if safe(self.root, current):
            key = self.json(current, "revision").get("revision", "")
            if re.fullmatch("[a-f0-9]{16}", key):
                for name in ("pack", "designs", "shots", "overrides", "notes", "review", "delivery"):
                    self.add(current.parent / key / (name + ".json"), "revision", optional=True)
        for label in ("v2", "ultra"):
            folder = self.art / (self.project + "_" + label)
            self.scan(folder, label)
            if not any(path.is_relative_to(folder) and path.suffix.lower() in MODELS for path in self.files):
                self.missing.append("Нет моделей или сцен в " + self.rel(folder))
        for name in self.spec.get("required", []):
            self.add(self.root / name, "required")
        for name in self.spec.get("optional", []):
            self.add(self.root / name, "optional", optional=True)
        if not self.pending:
            self.missing.append("Нет редактируемых Blender-сцен")
        if not self.blender:
            self.missing.append("Blender недоступен. Проверка связей не выполнена.")
            return
        while self.pending:
            self.inspect(self.pending.pop())
        for check in self.spec.get("character_checks", []):
            words = [value.casefold() for value in check["match"]]
            evidence = [name for name, info in self.probes.items() if info.get("meshes") and
                        any(w in (name + " " + str(info["armatures"])).casefold() for w in words)]
            if not evidence:
                self.notes.append(check["name"] + " — не подтверждён по именам моделей и арматур")

    def inspect(self, source):
        index = len(self.probes) + 1
        report = self.out / f"scan-{index}.json"
        name = self.rel(source)
        print(f"Blender {index}  {name}", flush=True)
        self.probes[name] = {}
        argv = [self.blender, "-b", "-t", "2", "--factory-startup", "--disable-autoexec",
                "--python-exit-code", "1", "-P", HERE / "inspect_blend.py", "--", source, report]
        try:
            with (self.out / "local-blender.log").open("ab") as log:
                subprocess.run(argv, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=600,
                               cwd=self.root, env={**os.environ, "TEMP": str(self.out), "TMP": str(self.out)})
            row = read(report)
        except (OSError, ValueError, subprocess.SubprocessError):
            self.missing.append("Blender не проверил " + name)
            return
        report.unlink()
        deps = row.pop("paths")
        if row.pop("absolute"):
            self.notes.append(name + " — есть абсолютные пути, при переносе потребуется перепривязка")
        for issue in row["errors"] + row["missing_ids"]:
            self.missing.append(name + " — " + issue)
        if name == self.spec.get("hero_scene") and (
                row["engine"] != "BLENDER_EEVEE" or row["size"] != [1280, 720, 100]
                or row["fps"] != 30 or not row["meshes"] or not row["materials"]):
            self.missing.append("Проверить профиль, геометрию и материалы " + name)
        row["dependencies"] = []
        for raw in deps:
            if raw.startswith(("//", "\\\\")):
                self.missing.append(name + " — недоступная внешняя зависимость")
                continue
            path = Path(os.path.normpath(raw))
            if self.add(path, "linked by " + name, dependency=True):
                row["dependencies"].append(self.rel(path))
        self.probes[name] = row
        if name == self.spec.get("hero_scene") and row["samples"] != 16:
            self.notes.append(f"{name} — в сцене {row['samples']} сэмплов, при рендере задать ULTRA 16")
        if self.files[source].startswith("approved "):
            if not row["meshes"] or not row["armatures"]:
                self.missing.append("Нет геометрии или скелета " + name)


def split(source, dest):
    """Wrap each raw segment in a ZIP for chat. Reserve space for its header and hashes."""
    digest = sha(source)
    count = (source.stat().st_size + CHUNK - 1) // CHUNK
    dest.mkdir()
    with source.open("rb") as src:
        for i in range(1, count + 1):
            chunk = src.read(CHUNK)
            info = dict(sha256=digest, segment=hashlib.sha256(chunk).hexdigest(), index=i, count=count)
            part = dest / f"Production_{digest[:12]}_{i:04}_of_{count:04}.zip"
            with zipfile.ZipFile(part, "x", zipfile.ZIP_STORED) as z:
                z.writestr("part.json", json.dumps(info))
                z.writestr("payload.part", chunk)
            if part.stat().st_size > LIMIT:
                raise RuntimeError("Part size overflow")
            print(part.name, part.stat().st_size, flush=True)
    return digest


def join(folder, target=None, expected=None):
    """Re-read complete segments in index order. Optional assembly, never extract to the checkout."""
    files = sorted(folder.glob("Production_*_of_*.zip"))
    if not files:
        raise ValueError("Нет частей")
    digest = hashlib.sha256()
    if target is not None and target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryFile(dir=folder.parent) as tmp:
        for index, file in enumerate(files, 1):
            if linked(file) or file.stat().st_size > LIMIT:
                raise ValueError("Некорректная часть " + file.name)
            with zipfile.ZipFile(file) as z:
                if (sorted(z.namelist()) != ["part.json", "payload.part"]
                        or z.getinfo("part.json").file_size > 2048
                        or not 0 < z.getinfo("payload.part").file_size <= CHUNK):
                    raise ValueError("Неправильный формат")
                info, data = json.loads(z.read("part.json")), z.read("payload.part")
            expected = expected or info["sha256"]
            if (info["sha256"] != expected or info["count"] != len(files) or info["index"] != index
                    or hashlib.sha256(data).hexdigest() != info["segment"]):
                raise ValueError("Пропуск, смешаны комплекты или повреждена часть " + file.name)
            digest.update(data)
            tmp.write(data)
        if digest.hexdigest() != expected:
            raise ValueError("Не совпадает SHA-256 архива")
        with zipfile.ZipFile(tmp) as z:
            if len(set(z.namelist())) != len(z.infolist()):
                raise ValueError("Повтор имён в ZIP")
            report = json.loads(z.read("HANDOFF.json"))
            if set(z.namelist()) != {"HANDOFF.json", *report["files"]}:
                raise ValueError("Не совпадает состав архива")
            for name, row in report["files"].items():
                if ("\\" in name or ":" in name or ".." in name.split("/") or name.startswith("/")
                        or z.getinfo(name).file_size != row["size"]):
                    raise ValueError("Неверное имя или размер " + name)
                with z.open(name) as src:
                    if hashlib.file_digest(src, "sha256").hexdigest() != row["sha256"]:
                        raise ValueError("Не совпадает хеш " + name)
        if target is not None:
            tmp.seek(0)
            with target.open("xb") as out:
                shutil.copyfileobj(tmp, out, length=1024**2)
    return digest.hexdigest()


def collect(root, spec):
    temp = root / "temp"
    temp.mkdir(exist_ok=True)
    if not safe(root, temp):
        raise ValueError("Недопустимый каталог temp")
    out = Path(tempfile.mkdtemp(prefix="Production_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S_"), dir=temp))
    print("Результат:", out, flush=True)
    contents = Collection(root, spec, out)
    contents.discover()
    files = {}
    total = sum(path.stat().st_size for path in contents.files)
    if shutil.disk_usage(out).free < total * 3.1 + (2 << 30):
        raise OSError("Недостаточно места для архива, частей и контрольной сборки")
    print(f"Проверяю {len(contents.files)} файлов, {total / 1024**2:.1f} МиБ", flush=True)
    for path, reason in contents.files.items():
        files[contents.rel(path)] = dict(reason=reason, size=path.stat().st_size, sha256=sha(path))
    status = "INCOMPLETE" if contents.missing else ("REVIEW" if contents.notes else "OK")
    manifest = dict(status=status, pack=contents.name, missing=contents.missing,
                    review=contents.notes, timeline=contents.timeline, blender=contents.probes, files=files)
    dump(out / "HANDOFF.json", manifest)
    lines = [contents.name, status, f"Файлов {len(files)} · планов {len(contents.timeline)}",
             "", "Проблемы", *(contents.missing or ["Нет"]), "", "Нужна проверка",
             *(contents.notes or ["Нет"]), "", "Состав", *files]
    report = out / "REPORT.txt"
    report.write_text("\n".join(lines), encoding="utf-8-sig")
    for line in lines[:9 + len(contents.missing) + len(contents.notes)]:
        print(line)
    if not contents.files:
        raise ValueError("Не найдено ни одного исходного файла")
    source = out / "building.zip"
    with zipfile.ZipFile(source, "x", zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True) as z:
        z.write(out / "HANDOFF.json", "HANDOFF.json")
        for path in contents.files:
            z.write(path, contents.rel(path))
    pending = out / "checking"
    digest = split(source, pending)
    join(pending, expected=digest)
    source.unlink()  # only this run's new intermediate; parts are verified
    parts = out / ("PARTS_" + status)
    pending.rename(parts)
    with report.open("a", encoding="utf-8") as file:
        print(f"\n\nZIP SHA-256 {digest}\nПроверено частей {len(list(parts.iterdir()))}", file=file)
    print("Проверены все части и содержимое. SHA-256", digest)
    print("Перед передачей проверьте REPORT.txt. Ничего не отправлено.\n", parts)
    if os.name == "nt":
        os.startfile(str(out))
    return out, status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("collect")
    create.add_argument("root", type=Path)
    create.add_argument("--pack")
    create.add_argument("--request", type=Path, default=HERE / "request.json")
    restore = commands.add_parser("join")
    restore.add_argument("folder", type=Path)
    restore.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.action == "join":
        print(join(args.folder, args.target))
        return 0
    root = args.root.resolve(strict=True)
    if args.pack:
        spec = {"pack": args.pack}
    elif args.request.exists():
        spec = read(args.request)
    else:
        matches = [p.parent.name for p in (root / "production").glob("*/scene.json")
                   if PACK.fullmatch(p.parent.name)]
        if len(matches) != 1:
            raise ValueError("Укажите пакет через --pack или request.json")
        spec = {"pack": matches[0]}
    _, status = collect(root, spec)
    return 2 if status == "INCOMPLETE" else 0


if __name__ == "__main__":
    sys.exit(main())
