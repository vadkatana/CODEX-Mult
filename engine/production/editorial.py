"""Optional editorial interchange. Keep native wheels out of Blender and Director imports."""
import importlib
from pathlib import Path
import sys


WHEELS = Path(__file__).resolve().parents[2] / ".local/otio-0.18.1" / sys.implementation.cache_tag


def runtime():
    if not WHEELS.is_dir():
        raise RuntimeError("Для экспорта OTIO запустите setup-studio-v2.ps1")
    sys.path.insert(0, str(WHEELS))
    try:
        otio = importlib.import_module("opentimelineio")
    finally:
        sys.path.remove(str(WHEELS))
    if otio.__version__ != "0.18.1" or not Path(otio.__file__).resolve().is_relative_to(WHEELS):
        raise RuntimeError("Конфликт версий OpenTimelineIO")
    return otio


def timeline(story, shots):
    """Validated Studio draft and Director's final picture cuts. No media or voice data."""
    if story["version"] != 2:
        raise ValueError("Для монтажной карты требуется Story V2")
    fps = story["fps"]
    events = []
    offset = 0
    for scene, sc in enumerate(story["scenes"], 1):
        for track in ("actions", "emotions", "dialogue", "audio", "effects", "vehicles"):
            for index, row in enumerate(sc.get(track, [])):
                start = row["at"]
                events.append(dict(scene=scene, track=track, index=index,
                                   first=offset + start, last=offset + row.get("end", start),
                                   actor=row.get("actor", ""),
                                   kind=row.get("do") or row.get("name") or row.get("type") or track))
        offset += sc["length"]
    last = 0
    for sh in shots:
        if sh["first"] != last + 1 or sh["last"] < sh["first"]:
            raise ValueError("Проверьте стык планов в сцене " + str(sh["scene"]))
        last = sh["last"]
    if last != offset:
        raise ValueError("Длина плана отличается от хронометража")
    return dict(id=story["id"], fps=fps, frames=offset, shots=shots,
                events=sorted(events, key=lambda e: e["first"]))


def export(plan):
    """One offline video track. Markers stay on the project clock across picture cuts."""
    o = runtime()
    fps = plan["fps"]

    def time(frames):
        return o.opentime.RationalTime(frames, fps)

    def span(first, last):
        return o.opentime.TimeRange(time(first - 1), time(last - first + 1))

    out = o.schema.Timeline(name=plan["id"], global_start_time=time(0))
    video = o.schema.Track(name="Director", kind=o.schema.TrackKind.Video)
    out.tracks.append(video)
    for i, shot in enumerate(plan["shots"], 1):
        clip = o.schema.Clip(name=f'SH{i:03d} {shot["type"]} {shot["actor"]}',
                             source_range=span(shot["first"], shot["last"]),
                             metadata={"toon": shot})
        video.append(clip)
    for event in plan["events"]:
        marker = o.schema.Marker(name=" ".join((event["track"], event["actor"], event["kind"])),
                                 marked_range=span(event["first"], event["last"]),
                                 metadata={"toon": event})
        video.markers.append(marker)
    return o.adapters.write_to_string(out, "otio_json")
