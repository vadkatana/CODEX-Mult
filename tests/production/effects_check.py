"""Small offline Blender smoke test. No production pack or author assets."""

from pathlib import Path
import sys
import tempfile

import bpy
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from engine.production import atmosphere as fx, quality, score  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'BLENDER_EEVEE'
s.render.fps = 30
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1280, 720, 100
s.frame_start, s.frame_end = 1, 3
bpy.ops.object.camera_add(location=(0, 0, 5))
s.camera = bpy.context.object
fx.optics(s, 36., 2.8, .2)
fx.spot(s, 'Fixture', (2, 1, 3), (0, 0, 0), (1, .6, .2), 80, 46)
fx.haze(s, (0, 0, 0), (6, 6, 6), (.5, .5, .5, 1), .01)
fx.finish(s)
mat = bpy.data.materials.new('Ink')
mat.use_nodes = True
g = mat.node_tree
em = g.nodes.new('ShaderNodeEmission')
rgb = g.nodes.new('ShaderNodeRGB')
g.links.new(rgb.outputs[0], em.inputs[0])
g.links.new(em.outputs[0], g.nodes.get('Material Output').inputs[0])
fx.fabric(mat, .45, 70, (.3, .2, .4, 1), (.12, .1, .05, 1), (1, .1, .5))
pool = {}
one, two = [fx.fleck(s, pool, mat) for _ in range(2)]
assert one.data == two.data
two.location.x = 2.
x, y = np.mgrid[:4, :4]
assert fx.wet_streaks(x, y, x * .2, 1, [(0, .3, 1, .7)]).shape == (4, 4, 4)
(root / 'temp').mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root / 'temp') as work:
    folder = Path(work)
    score.compose(dict(frames=3, cues=[['pad', 1, 3, 55, .28, 0]]), folder)
    assert (folder / 'mix.wav').stat().st_size == 44 + 4800 * 4
    src = folder / 'source.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(src))
    params = [str(src), str(folder / 'test'), 'ultra', '1']
    quality.main(params)
    quality.main(params)
    result = folder / 'test' / 'ultra'
    assert quality.valid(result / '000001.png')
    assert len((result / 'times.jsonl').read_text().splitlines()) == 1
    (folder / 'test' / 'cancel').touch()
    quality.main([*params[:-1], '2'])
    assert not (result / '000002.png').exists()
    bpy.ops.wm.read_factory_settings(use_empty=True)
print('PASS material, optics, score, render, resume, stop')
