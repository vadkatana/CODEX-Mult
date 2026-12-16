"""Optional factory-startup GPU context check. No scene open or render."""

import json

import gpu

gpu.init()
print(
    "TOON_GPU "
    + json.dumps(dict(renderer=gpu.platform.renderer_get(), backend=gpu.platform.backend_type_get()))
)
