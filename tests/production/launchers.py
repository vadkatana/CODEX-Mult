"""Exercise the stand-alone PowerShell launchers without touching a real installation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SHELL = shutil.which("pwsh") or shutil.which("powershell.exe")


@unittest.skipUnless(SHELL, "Requires PowerShell")
class Launchers(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp")))
        self.root = sandbox / "Проект с пробелами"
        (self.root / "production").mkdir(parents=True)
        (self.root / "tools/bin").mkdir(parents=True)
        for exe in ("ffmpeg.exe", "ffprobe.exe"):
            (self.root / "tools/bin" / exe).touch()
        (self.root / "tools/runtime.json").write_text(json.dumps({
            "python": sys.executable, "blender": sys.executable
        }), encoding="utf-8")
        self.env = os.environ.copy()
        self.env.pop("TF_TRANSFER_ROOT", None)
        self.env["EXPECTED_ROOT"] = str(self.root)

    def invoke(self, script, *args):
        process = subprocess.run([SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                  "Bypass", "-File", script, *args], env=self.env,
                                 cwd=self.root.parent, capture_output=True, timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn(b"checked arguments", process.stdout)

    def test_release(self):
        folder = self.root / "projects/.production/Test/runtime"
        folder.mkdir(parents=True)
        script = folder / "start.ps1"
        shutil.copyfile(ROOT / "scripts/production_release/start.ps1", script)
        (folder / "deliver.py").write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "assert Path(sys.argv[1]) == Path(__file__).parents[1]\n"
            "assert Path(sys.argv[sys.argv.index('--project')+1]) == Path(os.environ['EXPECTED_ROOT'])\n"
            "assert '--check-frames' in sys.argv\nprint('checked arguments')\n", encoding="utf-8")
        self.invoke(script, "-CheckFrames")
        self.invoke(script, "-CheckFrames", "-RootPath", self.root)

    def test_transfer(self):
        folder = self.root / "scripts/production_transfer"
        folder.mkdir(parents=True)
        script = folder / "launch.ps1"
        shutil.copyfile(ROOT / "scripts/production_transfer/launch.ps1", script)
        (folder / "handoff.py").write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "assert sys.argv[1] == 'collect'\n"
            "assert Path(sys.argv[2]) == Path(os.environ['EXPECTED_ROOT'])\n"
            "print('checked arguments')\n", encoding="utf-8")
        self.invoke(script)
        alternate = self.root.parent / "Вторая копия"
        shutil.copytree(self.root, alternate)
        self.env.update(TF_TRANSFER_ROOT=str(alternate), EXPECTED_ROOT=str(alternate))
        self.invoke(script)


if __name__ == "__main__":
    unittest.main()
