"""The bot page's recorder (play_bot/rec_worker.js) gets a fixed list of the tools' files: are they all it imports? They
are copied alone into a folder and imported as play_bot/webrec.py does. A module missing from the list had stopped
recording there (ImportError). A second, no browser or Pyodide (tests/webrec_check.mjs is the whole test).

python tests/webrec_files.py"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
files = json.loads(re.search(r"const TOOLS = (\[[^;]*\]);", (ROOT / "play_bot" / "rec_worker.js").read_text(encoding="utf-8"))[1])
with tempfile.TemporaryDirectory(prefix="nhl94_webrec_") as tmp:
    for name in files:
        to = Path(tmp) / "tools" / name
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "tools" / name, to)
    webrec = (ROOT / "play_bot" / "webrec.py").read_text(encoding="utf-8")
    for there, here in (('"/h"', repr(tmp)), ('"/t/tools"', repr(str(Path(tmp) / "tools")))):
        assert there in webrec, f"webrec.py no longer has {there}"
        webrec = webrec.replace(there, here)
    (Path(tmp) / "webrec.py").write_text(webrec, encoding="utf-8")
    result = subprocess.run([sys.executable, "-c", "import webrec"], cwd=tmp, capture_output=True, text=True)
print("ok   the recorder's files are all there" if result.returncode == 0 else "FAIL " + result.stderr.strip().splitlines()[-1])
sys.exit(1 if result.returncode else 0)
