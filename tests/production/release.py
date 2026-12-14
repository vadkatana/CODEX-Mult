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
from engine.production import captions, deliver, release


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
        images = {i: png for i in range(31, 37)}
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
