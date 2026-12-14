"""Windows PDH sampler, run outside Blender so it can observe blocking EEVEE calls."""

import csv
import ctypes as c
import os
from pathlib import Path
import subprocess
import sys
import time


class Value(c.Structure):
    _fields_ = [("status", c.c_uint32), ("reading", c.c_double)]


class Item(c.Structure):
    _fields_ = [("name", c.c_wchar_p), ("value", Value)]


class Memory(c.Structure):
    _fields_ = [
        ("length", c.c_uint32),
        ("load", c.c_uint32),
        ("total", c.c_uint64),
        ("free", c.c_uint64),
        ("other", c.c_uint64 * 5),
    ]


def memory():
    if os.name != "nt":
        return None, None
    status = Memory()
    status.length = c.sizeof(Memory)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)):
        return None, None
    return (status.total - status.free) >> 20, status.free >> 20


class Monitor:
    def __init__(self):
        self.pdh = c.windll.pdh
        self.query = c.c_void_p()
        if self.pdh.PdhOpenQueryW(None, 0, c.byref(self.query)):
            raise OSError("PDH open failed")
        self.handles = {}
        for label, path in {
            "system_cpu": r"\Processor(_Total)\% Processor Time",
            "gpu": r"\GPU Engine(*)\Utilization Percentage",
            "video": r"\GPU Adapter Memory(*)\Dedicated Usage",
            "vram": r"\GPU Process Memory(*)\Dedicated Usage",
            "ram": r"\Process(*)\Working Set - Private",
            "pid": r"\Process(*)\ID Process",
            "cpu": r"\Process(*)\% Processor Time",
        }.items():
            handle = c.c_void_p()
            if not self.pdh.PdhAddEnglishCounterW(self.query, path, 0, c.byref(handle)):
                self.handles[label] = handle
        self.pdh.PdhCollectQueryData(self.query)

    def close(self):
        self.pdh.PdhCloseQuery(self.query)

    def values(self, name):
        if name not in self.handles:
            return {}
        size, count = c.c_uint32(), c.c_uint32()
        args = self.handles[name], 0x8200, c.byref(size), c.byref(count)
        self.pdh.PdhGetFormattedCounterArrayW(*args, None)
        if not size.value:
            return {}
        data = c.create_string_buffer(size.value)
        if self.pdh.PdhGetFormattedCounterArrayW(*args, data):
            return {}
        items = c.cast(data, c.POINTER(Item))
        return {
            items[i].name: items[i].value.reading
            for i in range(count.value)
            if items[i].value.status in (0, 1)
        }

    def sample(self, pid):
        self.pdh.PdhCollectQueryData(self.query)
        name = next((k for k, v in self.values("pid").items() if v == pid), None)
        first = "pid_%d_" % pid
        engines = {k: v for k, v in self.values("gpu").items() if k.startswith(first)}
        peak = max(engines, key=engines.get, default="")
        vram = [v for k, v in self.values("vram").items() if k.startswith(first)]
        used, free = memory()
        cpu = self.values("cpu").get(name)
        return dict(
            timestamp=time.time(),
            pid=pid,
            cpu_pct=self.values("system_cpu").get("_Total"),
            blender_cpu_pct=None if cpu is None else cpu / (os.cpu_count() or 1),
            gpu_busy_pct=engines.get(peak),
            engine=peak.split("engtype_")[-1],
            blender_vram_mb=max(vram) / 2**20 if vram else None,
            adapter_vram_mb=max(self.values("video").values(), default=0) / 2**20 or None,
            ram_used_mb=used,
            ram_free_mb=free,
            blender_private_mb=self.values("ram").get(name, 0) / 2**20 or None,
        )


def observe(log, argv, budget_mib):
    """Observe one process. A pressure flag asks the renderer to stop between frames."""
    mon = Monitor()
    flag = log.with_suffix(".pressure")
    if flag.exists():
        raise RuntimeError("Check previous memory pressure before resuming")
    try:
        with log.open("x", newline="", encoding="utf8") as stream:
            proc = subprocess.Popen(argv, env={**os.environ, "TF_PRESSURE": str(flag.resolve())})
            writer = None
            while proc.poll() is None:
                time.sleep(0.65)
                row = mon.sample(proc.pid)
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=row)
                    writer.writeheader()
                writer.writerow(row)
                stream.flush()
                if (row["ram_free_mb"] is not None and row["ram_free_mb"] < 1536) or (
                    budget_mib and (row["adapter_vram_mb"] or 0) > budget_mib * 0.9
                ):
                    flag.touch()
            return proc.returncode
    finally:
        mon.close()


if __name__ == "__main__":
    raise SystemExit(observe(Path(sys.argv[1]), sys.argv[3:], int(sys.argv[2])))
