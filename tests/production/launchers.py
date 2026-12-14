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


    def test_pinned_worktree(self):
        def git(*args):
            return subprocess.check_output(["git","-C",self.root,*args]).strip()
        git("init","-q")
        tracked = self.root / "source.txt"
        tracked.write_text("published")
        git("add", "source.txt")
        git("-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","fixture")
        sha = git("rev-parse","HEAD").decode()
        tracked.write_text("uncommitted")
        before = git("status","--porcelain")
        command = [SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-File", ROOT/"setup/checkout-review.ps1", "-SourceRoot", self.root,
                   "-Commit",sha,"-CheckoutOnly"]
        for _ in range(2):
            process = subprocess.run(command, capture_output=True, timeout=30)
            self.assertEqual(process.returncode,0,process.stderr)
        other = self.root.parent / ("Toon-review-"+sha[:10]) / "source.txt"
        self.assertEqual(other.read_text(),"published")
        other.write_text("local edits")
        self.assertNotEqual(subprocess.run(command,capture_output=True,timeout=30).returncode,0)
        self.assertEqual(other.read_text(),"local edits")
        self.assertEqual(git("status","--porcelain"),before)
        self.assertEqual(tracked.read_text(),"uncommitted")

    def test_isolated_review(self):
        review = self.root.parent / "Обзор студии"
        review.mkdir()
        script = review / "review-studio-v2.ps1"
        shutil.copyfile(ROOT / script.name, script)
        settings = self.root / "tools/runtime.json"
        data = json.loads(settings.read_text())
        data["pwsh"] = SHELL
        data["blender"] = "tools/bin/ffmpeg.exe"
        settings.write_text(json.dumps(data))
        command = [SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-File", script, "-SourceRoot", self.root, "-PrepareOnly"]
        for _ in range(2):
            p = subprocess.run(command, cwd=self.root, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
        runtime = json.loads((review/"tools/runtime.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(Path(runtime["blender"]), self.root / data["blender"])
        self.assertEqual(json.loads(settings.read_text()), data)
        existing = review / "tools/bin/ffmpeg.exe"
        existing.write_bytes(b"keep")
        self.assertNotEqual(subprocess.run(command, capture_output=True, timeout=30).returncode, 0)
        self.assertEqual(existing.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
