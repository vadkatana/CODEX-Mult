"""Synthetic release tests including a real two-reel encoding when FFmpeg is installed."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import captions, deliver, release, proof


class Tests(unittest.TestCase):
    def setUp(self):
        self.src = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.src / 'output folder'
        self.pack = dict(shots=[dict(first=1, last=30, frames=30), dict(first=31, last=60, frames=30)],
                         direction=dict(voices=False, reels=[[1, 1], [2, 2]]))
        for i in [1, 2]:
            (self.src / f'reel_{i:02}.blend').write_bytes(bytes([i]))
        self.mix = self.src / 'sound.wav'
        with wave.open(str(self.mix), 'wb') as audio:
            audio.setparams((2, 2, 48000, 0, 'NONE', 'uncompressed'))
            audio.writeframes(b'\x00' * (4 * 48000) + b'\x01' * (4 * 48000))
        (self.src / 'subtitles.srt').write_text('2')
        (self.src / 'subtitles.ass').write_text(captions.HEADER +
            'Dialogue: 0,0:00:01.00,0:00:02.00,Line,,0,0,43,,Sample\n', encoding='utf8')

    def make(self):
        deliver.write(self.src / 'pack.json', self.pack)
        return release.package(self.src, self.mix, self.folder, 'Sample_Scene')

    def test_release(self):
        manifest = self.make()
        self.assertEqual(deliver.verify(self.folder), manifest)
        self.assertTrue((self.folder / 'RENDER_Sample.cmd').is_file())
        self.assertFalse((self.folder / 'pack.json').exists())
        subprocess.run([sys.executable, '-I', '-B', self.folder / 'runtime/deliver.py',
                        self.folder, '--verify'], check=True)
        with self.assertRaises(FileExistsError):
            self.make()
        (self.folder / 'reel_01.blend').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            deliver.verify(self.folder)

    def test_frame_inventory(self):
        manifest = self.make()
        self.assertTrue((self.folder / 'CHECK_Sample.cmd').is_file())
        out = deliver.output_dir(self.folder)
        self.assertEqual(deliver.frame_inventory(self.folder, manifest), (0, list(range(1, 61)), []))
        self.assertFalse(out.exists())
        folder = out / "part_01" / "ultra"
        folder.mkdir(parents=True)
        (folder / "000002.png").write_bytes(b"partial frame")
        meta = dict(source=manifest["reels"][0]["sha256"], samples=16, size=[1280, 720], fps=30)
        deliver.write(folder / "source.json", meta)
        good, missing, invalid = deliver.frame_inventory(self.folder, manifest)
        self.assertEqual((good, len(missing), invalid), (0, 59, [2]))
        deliver.write(folder / "source.json", dict(meta, source="other"))
        with self.assertRaisesRegex(ValueError, "Mismatched cache"):
            deliver.frame_inventory(self.folder, manifest)

    def test_proof_limits(self):
        for windows in ([], [(1, 901)], [(10, 15), (15, 20)], [(12, 14), (3, 5)], [(0, 7)]):
            with self.assertRaises(ValueError):
                proof.timeline(windows, 1000)

    def test_gap(self):
        self.pack['direction']['reels'] = [[1, 1]]
        with self.assertRaises(ValueError):
            self.make()
        self.assertFalse(self.folder.exists())
        self.pack['direction']['reels'] = [[1, 2]]
        self.pack['shots'][1]['first'] = 32
        with self.assertRaises(ValueError):
            self.make()

    def test_short_mix(self):
        with wave.open(str(self.mix), 'wb') as audio:
            audio.setparams((2, 2, 48000, 0, 'NONE', 'uncompressed'))
            audio.writeframes(bytes(8))
        with self.assertRaises(ValueError):
            self.make()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg needed")
    def test_global_ass_time_and_stop(self):
        self.make()
        folder = self.folder
        deliver.preflight(folder, "ffmpeg", "ffprobe")
        png = folder / 'pic.png'
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=1280x720",
                        "-frames:v", "1", "-threads", "1", png], check=True)
        manifest = deliver.verify(folder)
        cache = deliver.output_dir(folder) / "part_02" / "ultra"
        cache.mkdir(parents=True)
        deliver.write(cache / "source.json", dict(source=manifest["reels"][1]["sha256"],
                      size=[1280, 720], fps=30, samples=16))
        shutil.copyfile(png, cache / "000031.png")
        good, missing, invalid = deliver.frame_inventory(folder, manifest)
        self.assertEqual((good, len(missing), invalid), (1, 59, []))
        images = {i: png for i in range(31, 37)}
        first = cache.parents[1] / 'part_01' / 'ultra'
        first.mkdir(parents=True)
        deliver.write(first / "source.json", dict(source=manifest["reels"][0]["sha256"],
                      size=[1280, 720], fps=30, samples=16))
        cut = folder / 'review.mp4'
        with self.assertRaisesRegex(ValueError, "Missing or incomplete"):
            proof.assemble(folder, cut, [(1, 6), (31, 36)])
        for k in range(6):
            shutil.copyfile(png, first / f'{k+1:06}.png')
            shutil.copyfile(png, cache / f'{k+31:06}.png')
        self.assertEqual(proof.assemble(folder, cut, [(1, 6), (31, 36)]), 12)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", cut,
                                       "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        self.assertLess(max(raw[:6*720*1280]), 8)
        self.assertGreater(max(raw[6*720*1280:]), 110)
        with self.assertRaises(ValueError):
            proof.assemble(folder, cut, [(1, 6)])
        movies = []
        for overlay in (False, True):
            dest = folder / f'clip_{overlay}.mp4'
            deliver.encode("ffmpeg", "ffprobe", folder, dest, images, 31, 36, overlay)
            movies.append(subprocess.check_output(["ffmpeg", "-v", "error", "-i", dest, "-frames:v",
                                                   "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"]))
        self.assertLess(max(movies[0]), 8)
        self.assertGreater(max(movies[1]), 110)
        (folder / "STOP").touch()
        with self.assertRaises(InterruptedError):
            deliver.encode("ffmpeg", "ffprobe", folder, folder / 'stop.mp4', images, 31, 36, True)
        self.assertFalse((folder / "stop.mp4").exists())


if __name__ == '__main__':
    unittest.main()
