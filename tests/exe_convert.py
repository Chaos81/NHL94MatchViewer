"""Does the packaged helper convert games? Each recording is copied to a temporary folder and converted twice, by the
.exe (its --convert) and by tools/nhl94_helper.py from the source, and the two match files must be the same. Run it on
every new build, on a Genesis game, a SNES game and one on an edited SNES ROM (2 MB / SA-1): the .exe has no source
files and only the data files build_helper.bat gives it. (2026-12-19: every .exe since 2026-11-08, the public 0.1.0
among them, recorded games but could not convert one.)

python tests/exe_convert.py "dist/NHL94 Helper.exe" CAPTURE_FOLDER ...   (the ROMs: the roms folder beside each captures folder)"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
exe, failed = Path(sys.argv[1]).resolve(), 0
for capture in map(Path, sys.argv[2:]):
    capture = capture.resolve()
    with tempfile.TemporaryDirectory(prefix="nhl94_exe_convert_") as tmp:
        runs = []
        for who, command in (("exe", [str(exe)]), ("source", [sys.executable, str(ROOT / "tools" / "nhl94_helper.py")])):
            home = Path(tmp) / who
            for sub in ("captures", "matches", "sprites", "shared", "sounds"):
                (home / sub).mkdir(parents=True)
            shutil.copytree(capture, home / "captures" / capture.name, ignore=shutil.ignore_patterns("read_cache.json.gz"))
            shutil.copytree(capture.parent.parent / "roms", home / "roms")
            with open(home / "out.txt", "wb") as out:
                runs.append((who, home, subprocess.Popen(command + ["--convert", str(home / "captures" / capture.name)], stdin=subprocess.DEVNULL,
                                                         stdout=out, stderr=subprocess.STDOUT, env={**os.environ, "NHL94_HOME": str(home)})))
        made = {}
        for who, home, process in runs:
            code, match = process.wait(), home / "matches" / f"{capture.name}.js"
            made[who] = match.read_bytes() if code == 0 and match.exists() else None
            if made[who] is None:
                print(f"  {who}: exit code {code}: " + (home / "out.txt").read_text(encoding="utf-8", errors="replace").strip()[-600:])
        ok = made["exe"] is not None and made["exe"] == made["source"]
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {capture.name}: " + ("the same match file from both" if ok else "not the same from both"), flush=True)
print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)
