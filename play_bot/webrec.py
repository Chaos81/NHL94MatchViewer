"""Recording a game on the bot's page (play_bot/index.html), and playing a recording back (2026-12-14, the user: so
that someone else can record a game the way the helper does, and watch it).

Runs in Pyodide inside a web worker (play_bot/rec_worker.js), apart from the page's own Python (the bot), so the game
never waits for it. The worker puts the project's tools at /t/tools, the page's viewer files at /h and the player's ROM
in /h/roms; the page sends the game's work RAM after every emulated frame. From there on it is the helper's own code:
tools/nhl94_helper.py's Recording decides what is play and writes captures/<name>/ (capture.json, fast.bin.gz,
full.bin.gz) exactly as the helper does from RetroArch, tools/export_match.py converts it, tools/share_game.py makes
the one-file game page the viewer opens. Nothing leaves the browser: the files live in the worker's memory until the
page hands them to the person (a download, or a tab).

The helper reads another program's memory through tools/systems/process.py (Windows only); here the memory arrives as
bytes, so that module is replaced by an empty one before anything imports it, and the helper's clock is the page's
(the time stamp sent with each frame), so a slow worker does not stretch the game's timeline."""
import io
import json
import os
import shutil
import sys
import time as real_time
import types
import zipfile
import zlib
from pathlib import Path

HOME = Path("/h")
os.environ["NHL94_HOME"] = str(HOME)
sys.path.insert(0, "/t/tools")

_process = types.ModuleType("systems.process")
_process.Attached = type("Attached", (), {})
sys.modules["systems.process"] = _process

import export_match  # noqa: E402
import nhl94_helper as helper  # noqa: E402
import share_game  # noqa: E402
import systems  # noqa: E402
from systems import snes  # noqa: E402


class Clock:
    """The helper's `time`, with perf_counter the page's clock (seconds)."""
    now = 0.0

    def perf_counter(self):
        return Clock.now

    def __getattr__(self, name):
        return getattr(real_time, name)


helper.time = Clock()


class Emu:
    """What the helper's View and Recording ask of an emulator, over the frame's copy of work RAM (Genesis: 64 KB in
    the core's word order; SNES: banks $7E-$7F, an SA-1 build's moved ranges already laid back by the page)."""

    def __init__(self, system, teams=28):
        self.system, self.teams, self.ram = system, teams, b""

    def read(self, offset, size):
        data = self.ram[offset:offset + size]
        return data if len(data) == size else None


state = {"emu": None, "rec": None, "rom": None, "fp": None, "after_final": False, "meta": {}, "last": 0.0, "done": None}


def fingerprint(system, data):
    """As the helper's Emulator.rom_fingerprint: Genesis the first and second megabytes' CRC-32, SNES the first
    megabyte's without a copier header."""
    if system == "snes":
        return f"{zlib.crc32(snes.strip_header(data)[:0x100000]):08x}"
    return [f"{zlib.crc32(data[:0x100000]):08x}", f"{zlib.crc32(data[0x100000:0x200000]):08x}"]


def load_rom(system, data):
    """The player's ROM (bytes), kept for the converter as the helper keeps its copy: roms/<fingerprint>."""
    data = bytes(data.to_py()) if hasattr(data, "to_py") else bytes(data)
    fp = fingerprint(system, data)
    if system == "snes":
        data = snes.strip_header(data)
        path, teams = HOME / "roms" / f"{fp}.smc", 28
        try:
            from systems.snes_layout import layout
            teams = layout(data).team_count or (32 if len(data) > 0x100000 else 28)
        except Exception:  # noqa: BLE001
            teams = 32 if len(data) > 0x100000 else 28
    else:
        path, teams = HOME / "roms" / f"{fp[0]}_{fp[1]}.bin", 28
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    state.update(emu=Emu(system, teams), rom=path, fp=fp, rec=None, after_final=False)
    return json.dumps({"fingerprint": fp})


def set_meta(text):
    """What the page knows and the game's memory doesn't: the bot's side and name, the sliders. Kept in capture.json
    ("bot": tools/season.py marks that side as the bot's, not a person's)."""
    state["meta"] = json.loads(text)
    if state["rec"]:
        note(state["rec"])


def note(rec):
    path = rec.folder / "capture.json"
    layout = json.loads(path.read_text())
    layout["recorded_by"] = "play_bot"
    layout.update(state["meta"])
    path.write_text(json.dumps(layout))


def frame(t_ms, ram):
    """One emulated frame's work RAM. Returns None, or JSON for the page: {"event": "recording" | "status" | "ended"}.
    After "ended" with keep true, the page calls convert()."""
    emu = state["emu"]
    if emu is None:
        return None
    Clock.now = t_ms / 1000
    emu.ram = bytes(ram.to_py()) if hasattr(ram, "to_py") else bytes(ram)
    view = systems.get(emu.system).View(emu)
    rec = state["rec"]
    if rec is None:
        if state["after_final"]:          # the finished game still on the screen: wait for the menus or a new game
            if view.in_menus or (view.live and view.period == 0 and view.clock > 0 and view.score == (0, 0)):
                state["after_final"] = False
            else:
                return None
        if not view.live:
            return None
        rec = state["rec"] = helper.Recording(emu, view, state["rom"], state["fp"])
        note(rec)
        rec.step(view)                    # this frame is the first sample (the helper reads the emulator again at once)
        return json.dumps({"event": "recording", "name": rec.name, "teams": rec.teams})
    why = rec.step(view)
    if why:
        return end(why)
    if Clock.now - state["last"] >= 1:
        state["last"] = Clock.now
        return json.dumps({"event": "status", "name": rec.name, "teams": rec.teams, "score": list(rec.view.score),
                           "clock": rec.view.describe(), "seconds": round(rec.live_ms / 1000)})
    return None


def end(why):
    """Close the recording under way (why: the helper's 'final', 'menus', 'new game', or the page's 'stopped')."""
    rec = state["rec"]
    if rec is None:
        return None
    state["rec"] = None
    # after the final horn, and after the page's own stop (Reset game: the old game's memory stands for a while),
    # the next recording waits for the menus or a new game's start
    state["after_final"] = why in ("final", "stopped")
    rec.close()
    note(rec)
    keep = not (rec.live_ms / 1000 < helper.MIN_GAME_S and rec.view.score == (0, 0))   # the helper's rule
    if not keep:
        shutil.rmtree(rec.folder, ignore_errors=True)
    state["done"] = rec if keep else None
    return json.dumps({"event": "ended", "why": why, "keep": keep, "name": rec.name, "teams": rec.teams,
                       "score": list(rec.view.score), "seconds": round(rec.live_ms / 1000)})


def hold():
    """The page is replaying a game in the emulator: what the emulator shows next isn't a game being played. The next
    recording waits for the menus or a new game's start, as after a final horn."""
    state["after_final"] = True


def run_converter(folder, name):
    try:
        export_match.main([str(folder), "--rom", str(state["rom"]), "--name", name, "--no-cache"])
    except SystemExit as e:
        if e.code:
            raise RuntimeError(str(e.code)) from None
    return share_game.make_game_file(name, HOME / "shared")


def zipped(folder):
    """The recording as one file: the helper's folder (captures/<name>/...), stored (its parts are gzipped already),
    with the page's emulator replay in emu/ (save states, inputs, checksums: index.html's "the emulator replay")."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for f in sorted(folder.iterdir()):
            if f.name in ("capture.json", "fast.bin.gz", "full.bin.gz", "shootout.json"):
                z.write(f, f"{folder.name}/{f.name}")
        if (folder / "emu").is_dir():
            for f in sorted((folder / "emu").iterdir()):
                z.write(f, f"{folder.name}/emu/{f.name}")
    return buf.getvalue()


def emu_folder():
    """Where the page's emulator replay files for the recording that just ended go (the worker writes them)."""
    rec = state["done"]
    if rec is None:
        return ""
    (rec.folder / "emu").mkdir(exist_ok=True)
    return str(rec.folder / "emu")


def hand_over(folder, name, page, extra):
    """The files for the page (paths in the worker's memory: the worker reads them and clears them away)."""
    zip_path = HOME / "shared" / f"{name}.zip"
    zip_path.write_bytes(zipped(folder))
    match = json.loads(share_game.load_js_object(HOME / "matches" / f"{name}.js"))
    score = match.get("score") or []
    out = {"event": "converted", "name": name, "page": str(page), "zip": str(zip_path), "emu": (folder / "emu").is_dir(),
           "title": f"{match.get('team1', 'Home')} {score[-2] if len(score) > 1 else ''}-{score[-1] if score else ''} {match.get('team2', 'Away')}",
           "clear": [str(folder), str(HOME / "matches" / f"{name}.js")]}
    out.update(extra)
    return json.dumps(out)


def convert():
    """Convert the recording that just ended: the match, then the one-file game page and the recording's zip."""
    rec, state["done"] = state["done"], None
    if rec is None:
        return json.dumps({"event": "error", "error": "no recording to convert"})
    try:
        page = run_converter(rec.folder, rec.name)
        unfinished = rec.folder / helper.UNFINISHED
        if unfinished.exists():
            unfinished.unlink()
        return hand_over(rec.folder, rec.name, page, {})
    except Exception as e:  # noqa: BLE001  (the page shows it; the recording's zip is still offered)
        zip_path = HOME / "shared" / f"{rec.name}.zip"
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        zip_path.write_bytes(zipped(rec.folder))
        return json.dumps({"event": "error", "error": f"{type(e).__name__}: {e}", "name": rec.name,
                           "zip": str(zip_path), "clear": [str(rec.folder)]})


def same_rom(info):
    """Whether the loaded ROM is the one a recording's capture.json names: None, or why not."""
    system = info.get("system") or "genesis"
    if state["emu"] is None or state["emu"].system != system:
        return f"this is a {'SNES' if system == 'snes' else 'Genesis'} recording: load that game's ROM first"
    want, have = info.get("rom_crc32"), state["fp"]
    same = want is None or (want == have if system == "snes" else want[0] == have[0] and (state["rom"].stat().st_size <= 0x100000 or want[1] == have[1]))
    return None if same else "this game was recorded on another ROM than the one loaded (Change ROM, then try again)"


def open_recording(data):
    """A recording's zip (this page's, or a helper's capture folder zipped), checked against the loaded ROM and laid
    out as captures/<name>/. Returns {"event": "opened", name, emu: [paths of its emulator replay files]} or an error."""
    data = bytes(data.to_py()) if hasattr(data, "to_py") else bytes(data)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        keep = ("capture.json", "fast.bin.gz", "full.bin.gz", "shootout.json", "fast.bin", "full.bin")
        names = [n for n in z.namelist() if n.rsplit("/", 1)[-1] in keep and "/emu/" not in n]
        layout = next((n for n in names if n.endswith("capture.json")), None)
        if not layout or not any(n.rsplit("/", 1)[-1].startswith("fast.bin") for n in names):
            return json.dumps({"event": "error", "error": "this zip is not a recording (no capture.json and fast.bin.gz in it)"})
        why = same_rom(json.loads(z.read(layout)))
        if why:
            return json.dumps({"event": "error", "error": why})
        name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (layout.rsplit("/", 2)[-2] if "/" in layout else "recording"))[:60] or "recording"
        folder = HOME / "captures" / name
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
        (folder / "emu").mkdir(parents=True, exist_ok=True)
        for n in names:
            (folder / n.rsplit("/", 1)[-1]).write_bytes(z.read(n))
        emu = []
        for n in z.namelist():
            if "/emu/" in n and not n.endswith("/"):
                p = folder / "emu" / n.rsplit("/", 1)[-1]
                p.write_bytes(z.read(n))
                emu.append(str(p))
        return json.dumps({"event": "opened", "name": name, "emu": emu})
    except Exception as e:  # noqa: BLE001
        return json.dumps({"event": "error", "error": f"{type(e).__name__}: {e}"})


def convert_opened(name):
    """The opened recording converted for the Match Viewer."""
    try:
        folder = HOME / "captures" / name
        page = run_converter(folder, name)
        return hand_over(folder, name, page, {"played_back": True})
    except Exception as e:  # noqa: BLE001
        return json.dumps({"event": "error", "error": f"{type(e).__name__}: {e}", "name": name})


def play_back(data):
    """open_recording, then convert_opened (the Node test's one call)."""
    o = json.loads(open_recording(data))
    return convert_opened(o["name"]) if o["event"] == "opened" else json.dumps(o)


def clear(paths):
    """Take the handed-over files out of the worker's memory (the ROM, sprites and sounds stay for the next game)."""
    for p in json.loads(paths):
        p = Path(p)
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()
