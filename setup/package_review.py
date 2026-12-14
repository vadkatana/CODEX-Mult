"""Package the review launcher of a specific commit. No working tree payloads."""
from pathlib import Path
import subprocess
import sys
import zipfile


def package(destination):
    root = Path(__file__).resolve().parents[1]
    def git(*args):
        return subprocess.check_output(["git", *args],cwd=root)

    sha = git("rev-parse","--verify","HEAD").decode("ascii").strip()
    if len(sha) != 40 or not all(c in "0123456789abcdef" for c in sha):
        raise ValueError("Expected SHA-1 object ID")
    launcher = f'''@echo off
setlocal
if "%~1"=="" (
  powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File "%~dp0checkout-review.ps1" -Commit {sha}
) else (
  powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File "%~dp0checkout-review.ps1" -Commit {sha} -SourceRoot "%~1"
)
if errorlevel 1 (
  echo Review stopped. See the first error above.
  pause
  exit /b 1
)
'''
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr("START_REVIEW.cmd", launcher.replace("\n","\r\n").encode("ascii"))
        for name in ("setup/checkout-review.ps1","docs/coordination/HANDOFF.md"):
            out.writestr(Path(name).name, git("show",sha+":"+name))
        out.writestr("COMMIT.txt", sha+"\n")
    print(sha,destination)


if __name__ == "__main__":
    package(Path(sys.argv[1]))
