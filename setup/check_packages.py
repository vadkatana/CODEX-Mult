from pathlib import Path
from importlib.metadata import version,PackageNotFoundError
import sys
if sys.version_info[:3] != (3,11,9):sys.exit(2)
for line in Path(__file__).with_name('python.lock').read_text(encoding='utf8').splitlines():
    name,wanted=line.split()[0].split('==')
    try:
        if version(name)!=wanted:sys.exit(1)
    except PackageNotFoundError:sys.exit(1)
