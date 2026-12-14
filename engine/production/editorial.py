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
