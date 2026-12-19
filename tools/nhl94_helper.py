"""NHL '94 Helper: records games played in RetroArch on its own, converts them, and lists them on a local page. Games
in Port Two too (systems/chaos.py), which also works on macOS and Linux.

Start it by hand (python tools/nhl94_helper.py, or the shortcut) and leave it running while you play. It
- waits for RetroArch with NHL '94 loaded (Genesis Plus GX core);
- starts recording at a game's opening faceoff, records only live play (the game's screen value, $FFF7, is 0: not the
  menus, the pause menu or the instant replay, which animates the players' frames without moving them), and stops at
  the final horn (the period index past the third with the clock at 0), when the game goes back to the menus, or
  when RetroArch closes;
- converts the game (tools/export_match.py), named by date, time and teams, and makes a shareable game file if that
  setting is on;
- serves this folder at http://localhost:9494/ (only to this computer): helper.html lists the games, with the viewer.

Recordings are gzipped (fast.bin.gz, full.bin.gz), with pauses left out of the timeline. The ROM is copied out of the
emulator into roms/ (named by its fingerprint) for the converter, so no ROM folder needs setting up.
See docs/PROJECT_NOTES.md, "Game states (for the helper)".
"""
import datetime
import gzip
import hashlib
import http.server
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import systems  # noqa: E402

# Where games, replays, sprites and settings live: the project folder, or NHL94_HOME (the packaged helper sets it to
# a folder in Documents, since a single .exe cannot write beside its own files).
ROOT = Path(os.environ["NHL94_HOME"]) if os.environ.get("NHL94_HOME") else Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("NHL94_PORT") or 9494)  # NHL94_PORT: another port, e.g. for testing beside a running helper
SETTINGS_FILE = ROOT / "helper_settings.json"
INDEX_FILE = ROOT / "matches" / "games.json"

# What to record, and how to read the screen, clock, score and teams, come from the system module of the emulator
# found (tools/systems/: BLOCKS, View).
# full.bin.gz holds all of RAM now and then, for research only: the converter does not need it (converting
# 2026-10-14_1540_CGY-BOS without it gives an identical match), so every 10 s rather than every second.
SAMPLE_S, FULL_EVERY_S = 0.015, 10.0
MIN_GAME_S = 45          # shorter recordings (a few seconds of play, then back to the menus) are not kept
BESIDE_S = 2.0           # while RetroArch or Port Two is open and idle, look for a game in the other this often
FINAL_WAIT_S = 3.0       # keep recording this long after the final horn
LIVE_FLUSH_S = 2.0       # make the recording readable this often: for the live broadcast (tools/live_broadcast.py), and
                         # so a recording cut off by the helper closing mid-game loses only its last seconds
UNFINISHED = "unconverted"  # a file in a recording's folder until it is converted: the next start converts it
broadcaster = None       # a live_broadcast.Broadcaster with --broadcast

try:  # Windows sleeps in 15.6 ms steps unless asked for 1 ms
    import ctypes
    ctypes.windll.winmm.timeBeginPeriod(1)
except Exception:
    pass


# ---------------------------------------------------------------------------------------------------------- settings
def load_settings():
    settings = {"open_browser": True}
    try:
        settings.update(json.loads(SETTINGS_FILE.read_text()))
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2))


# ------------------------------------------------------------------------------------------------------------ index
index_lock = threading.Lock()


def load_index():
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_index(games):
    INDEX_FILE.parent.mkdir(exist_ok=True)
    INDEX_FILE.write_text(json.dumps(sorted(games, key=lambda g: g.get("date", ""), reverse=True), indent=1), encoding="utf-8")


def capture_says(name, key):
    """A field of a recording's capture.json, or None."""
    try:
        return json.loads((ROOT / "captures" / name / "capture.json").read_text(encoding="utf-8")).get(key)
    except (OSError, ValueError):
        return None


def game_entry(name, date=None):
    """What the game list shows about a converted match, read from matches/<name>.js."""
    path = ROOT / "matches" / f"{name}.js"
    text = path.read_text(encoding="utf-8")
    m = json.loads(text[text.index("{"):text.rindex("}") + 1])
    score = m.get("score", [0, 0])
    shared = sorted((ROOT / "shared").glob(f"*{name}.html")) if (ROOT / "shared").exists() else []
    return {
        "name": name,
        "date": date or datetime.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes"),
        "home": m.get("team1"), "away": m.get("team2"), "abbr": m.get("abbr"),
        "score": list((m.get("shootout") or {}).get("final") or ([score[-2], score[-1]] if len(score) >= 2 else [0, 0])),
        **({"shootout": True} if m.get("shootout") else {}),
        "periods": max(m.get("period", [0])) + 1 if m.get("period") else 0,
        "seconds": round((m["t"][-1] - m["t"][0]) / 1000) if m.get("t") else 0,
        "gameFile": shared[-1].name if shared else None,
        **({"unreliable": why} if (why := capture_says(name, "unreliable")) else {}),
    }


def refresh_index():
    """Add any match files the list does not know yet (older recordings, ones converted by hand)."""
    with index_lock:
        games = {g["name"]: g for g in load_index()}
        for path in sorted((ROOT / "matches").glob("*.js")):
            if path.stem not in games and path.name != "season.js" and not path.name.startswith("_"):  # "_": live tests
                try:
                    games[path.stem] = game_entry(path.stem)
                except Exception:
                    continue
        for name in list(games):
            if not (ROOT / "matches" / f"{name}.js").exists():
                del games[name]
        save_index(list(games.values()))


def update_season():
    """Rewrite matches/season.js (every game's summary, for season.html opened from the folder) after a change, and mark
    in the game list ("sameMatch") the recordings left out because another one of the same match counts; returns those."""
    try:
        import season
        same = season.write_season_file()["sameMatch"]
        with index_lock:
            games = load_index()
            if any(g.get("sameMatch") != same.get(g["name"]) for g in games):
                for g in games:
                    g.pop("sameMatch", None)
                    if g["name"] in same:
                        g["sameMatch"] = same[g["name"]]
                save_index(games)
        return same
    except Exception:
        traceback.print_exc()
        return {}


# --------------------------------------------------------------------------------------------------------- the state

class Status:
    def __init__(self):
        self.lock = threading.Lock()
        self.state, self.detail, self.game = "starting", "", None
        self.log = []

    def set(self, state, detail="", game=None, say=True):
        with self.lock:
            changed = (state, detail) != (self.state, self.detail)
            self.state, self.detail, self.game = state, detail, game
            if changed and say:
                line = f"{datetime.datetime.now():%H:%M:%S}  {detail or state}"
                print(line, flush=True)
                self.log = (self.log + [line])[-40:]

    def note(self, line):
        """A line in the activity log that leaves the state as it is (a game may be recording)."""
        with self.lock:
            line = f"{datetime.datetime.now():%H:%M:%S}  {line}"
            print(line, flush=True)
            self.log = (self.log + [line])[-40:]

    def snapshot(self):
        with self.lock:
            return {"state": self.state, "detail": self.detail, "game": self.game, "log": self.log[-12:]}


status = Status()


# --------------------------------------------------------------------------------------------------------------- ROM
team_cache = {}


def team_abbreviations(system, rom_path, home, away):
    """('BOS', 'STL') for the team indices, from the ROM; falls back to the numbers."""
    try:
        if rom_path not in team_cache:
            team_cache[rom_path] = system.read_teams(rom_path)
        teams = team_cache[rom_path]
        return [teams[i].get("abbr") or teams[i]["name"] for i in (home, away)]
    except Exception:
        return [f"T{home}", f"T{away}"]


# ---------------------------------------------------------------------------------------------- tonight's rolls
TONIGHT_S = 2.0          # how often the "Tonight's rolls" panel is read again (line edits show within that)
SLOTS = ("G", "LD", "RD", "LW", "C", "RW", "X")
SNES_SHOWN = ((2, "SPD"), (1, "AGL"), (5, "SHP"), (9, "SHA"), (6, "CHK"), (8, "STK"), (12, "PAS"))
tonight_cache = {"at": 0.0, "panel": None}


def tonight_text(p):
    """One player of the panel as text: 'Gill LD (SHA CHK PAS) BOBBLE RISK STK 6', or 'Gilmour C +2'."""
    name = f"{p['name'].split()[-1]} {p['slot']}"
    if "maxed" in p:
        return (name + (f" ({' '.join(p['maxed'])})" if p["maxed"] else "")
                + (f" BOBBLE RISK STK {p['stk']}" if p.get("risk") else ""))
    hc = p.get("hc")
    return f"{name} {'per rating' if isinstance(hc, list) else f'{hc:+d}' if hc else '0'}"


def tonight_panel(emu, system, rom_path, ids, phase="play"):
    """Each team's line 1 with the hot / cold the game rolled for tonight (docs: SNES_MECHANICS 2.2, GENESIS_MECHANICS
    2.2): on the SNES the ratings the sign bug maxed and the receivers whose Stick Handling is 9 or less tonight (they
    bobble about one pass in eight: RATING_VALUES); on the Genesis each player's one value. None when it can't be read.
    phase: "pregame" (before a game: its menus and scouting screen), "play" (a game under way, not paused) or
    "paused"; it decides what is printed (announce_tonight)."""
    now = time.monotonic()
    if now - tonight_cache["at"] < TONIGHT_S:
        return tonight_cache["panel"]
    tonight_cache["at"] = now
    try:
        if rom_path not in team_cache:
            team_cache[rom_path] = system.read_teams(rom_path)
        teams = team_cache[rom_path]
        if emu.system == "genesis":
            from systems import genesis_settings
            modes = tonight_cache.setdefault("modes", {})
            if rom_path not in modes:
                modes[rom_path] = genesis_settings.rom_settings(Path(rom_path).read_bytes()).get("bonusesOnIce", "one value per player")
            mode = modes[rom_path]
            if mode == "none":
                tonight_cache["panel"] = None
                return None
            raw = system.tonight(emu, mode)
        else:
            raw = system.tonight(emu)
        if raw is None:
            raise ValueError("its memory could not be read")
        out = []
        for side in (0, 1):
            team = teams[ids[side]]
            roster, players = team["players"], []
            for slot, place in zip(SLOTS, raw[side]["line"]):
                if not 1 <= place <= len(roster):
                    continue
                p, h = roster[place - 1], raw[side]["hot"].get(place)
                e = {"slot": slot, "name": p["name"]}
                if emu.system == "snes":
                    shown = SNES_SHOWN if not p["g"] else ((1, "AGL"),)
                    e["maxed"] = [label for i, label in shown if h and h[i] == "max"]
                    if not p["g"]:
                        stk = 15 if h and h[8] == "max" else min(15, p["a"][8] * 5 // 2 + (h[8] if h else 0))
                        e["stk"], e["risk"] = stk, stk <= 9
                else:
                    e["hc"] = h
                players.append(e)
            out.append({"team": team.get("abbr") or team["name"], "players": players})
        # nothing until the lines are loaded (an SA-1 build loads them after its scouting screen)
        tonight_cache["panel"] = {"system": emu.system, "teams": out} if any(t["players"] for t in out) else None
        panel = tonight_cache["panel"]
        announce_tonight(panel, phase)
    except Exception as ex:                  # the panel is a help, never a reason to stop recording: say it once
        if not tonight_cache.get("said"):
            tonight_cache["said"] = True
            status.note(f"Tonight's rolls can't be read on this ROM ({type(ex).__name__}: {ex})")
        tonight_cache["panel"] = None
    return tonight_cache["panel"]


def announce_tonight(panel, phase):
    """Tonight's rolls in the helper's window and activity log: in full once a game, as soon as they read the same twice
    in a row (the menus show other lines for a moment), before the game or at its start; after that only line 1's
    changes, one short line a team, printed once play goes on again, so the steps of a line edit in the pause menu
    never print (2026-11-18, the user: the rolls printed again at every pause; the log showed each was a step of a line
    edit, one half-made with the same player twice). A panel equal to the last game's (its final screen, before the
    next game's rolls are made) is not this game's."""
    key = json.dumps(panel) if panel else None
    steady = key is not None and key == tonight_cache.get("last_read")
    tonight_cache["last_read"] = key
    if not steady or key == tonight_cache.get("last_game"):
        return
    shown = tonight_cache.get("announced")
    if shown is None:
        if phase == "paused":
            return
        tonight_cache["announced"] = panel
        status.note("Tonight's rolls (line 1):" + "".join("\n  " + t["team"] + "  " + " | ".join(tonight_text(p) for p in t["players"])
                                                         for t in panel["teams"]))
        return
    if phase != "play" or key == json.dumps(shown):
        return
    changes = []
    for old, new in zip(shown["teams"], panel["teams"]):
        before = {p["slot"]: p for p in old["players"]}
        moved = [tonight_text(p) + (f" (was {before[p['slot']]['name'].split()[-1]})" if p["slot"] in before else "")
                 for p in new["players"] if before.get(p["slot"], {}).get("name") != p["name"]]
        if moved:
            changes.append(f"{new['team']}  " + " | ".join(moved))
    tonight_cache["announced"] = panel
    if changes:
        status.note("Line 1 changed:" + "".join("\n  " + c for c in changes))


def tonight_new_game():
    """A game has ended: the next one's rolls are printed in full again, and a panel equal to this game's isn't taken
    for the next one's."""
    tonight_cache["last_game"] = tonight_cache.get("last_read") or (json.dumps(tonight_cache["announced"]) if tonight_cache.get("announced") else None)
    tonight_cache["announced"] = None
    tonight_cache["last_read"] = None


# --------------------------------------------------------------------------------------------------------- recording
def look(emu, View):
    """What the game is doing now. Some emulators (systems/chaos.py) hand over every frame in turn, waiting for each:
    this is the next one, and rest() has nothing to wait for."""
    if not hasattr(emu, "advance"):
        return View(emu)
    emu.advance()
    view = View(emu)
    if view.in_menus:
        emu.unbroken = True
    return view


def rest(emu, seconds):
    if not hasattr(emu, "advance"):
        time.sleep(max(0.0, seconds))


def seconds_now(emu):
    """The recording's clock: the emulated time where the emulator gives it, else the computer's."""
    return emu.game_time() if hasattr(emu, "game_time") else time.perf_counter()


RESYNC_S = 10            # game seconds the clock may move in a netplay resync, for it to be the same game
MATCH_ID_S = 60          # game seconds of the first period that a match ID is made from


def local_date(utc):
    """"2026-12-19T19:04:13Z" as the games list has dates: this computer's time, to the minute."""
    at = datetime.datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    return at.astimezone().replace(tzinfo=None).isoformat(timespec="minutes")


class Recording:
    def __init__(self, emu, view, rom_path, fingerprint):
        self.emu, self.rom_path, self.system = emu, rom_path, systems.get(emu.system)
        when = datetime.datetime.now()
        abbr = team_abbreviations(self.system, rom_path, *view.teams) if rom_path else [f"T{t}" for t in view.teams]
        self.teams = self.named = abbr
        # Two games of the same teams begun in one minute (a spectator catching up after a restart): the next free one
        while (ROOT / "captures" / f"{when:%Y-%m-%d_%H%M}_{abbr[0]}-{abbr[1]}".replace(" ", "") / "fast.bin.gz").exists():
            when += datetime.timedelta(minutes=1)
        self.name = f"{when:%Y-%m-%d_%H%M}_{abbr[0]}-{abbr[1]}".replace(" ", "")
        self.date = when.isoformat(timespec="minutes")
        self.folder = ROOT / "captures" / self.name
        self.folder.mkdir(parents=True, exist_ok=True)
        layout = {"blocks": [list(b) for b in self.system.BLOCKS], "recorded_by": "nhl94_helper", "system": self.system.NAME}
        if fingerprint:
            layout["rom_crc32"] = fingerprint
        self.began = self.unreliable = None
        if hasattr(emu, "session"):
            layout["source"], self.began = emu.source, (emu.session, emu.frame[2], emu.played_at(emu.session, emu.frame[2]))
        self.layout, self.seen = layout, emu.frame[1:3] if self.began else None    # the last session and frame
        (self.folder / "capture.json").write_text(json.dumps(layout))
        (self.folder / UNFINISHED).write_text("recorded by the helper, not converted yet")
        self.fast = gzip.open(self.folder / "fast.bin.gz", "wb", compresslevel=3)
        self.full = gzip.open(self.folder / "full.bin.gz", "wb", compresslevel=3)
        self.live_ms, self.last_wall, self.last_full = 0.0, seconds_now(emu), -1e9
        self.last_flush = seconds_now(emu)
        self.record_size = 8 + sum(b[1] for b in self.system.BLOCKS)
        self.previous, self.samples = None, 0
        self.view, self.final_since, self.menu_since, self.joined_mid_game = view, None, None, not (view.period == 0 and view.clock >= 290)
        self.top_clock = view.clock  # the period length, as far as seen: a new game starts with its clock near it
        # The match ID in the making: only where every frame is seen, in a game recorded from its start (which such an
        # emulator knows; the clock's 290 above is for 5-minute periods)
        self.match_hash = None
        if hasattr(emu, "unbroken"):
            self.joined_mid_game = not (view.period == 0 and emu.unbroken)
            if not self.joined_mid_game:
                self.match_hash = hashlib.sha1(json.dumps([self.system.NAME, fingerprint]).encode())

    def match_id(self, view, old, data):
        """The same match gets the same "match_id" in capture.json however often it is recorded: live as a spectator,
        and from its replay on any computer. It is made from the recorded memory at each tick of the clock through the
        first minute, which is the same to the byte each time, as the emulated frames are; two matches would need the
        same buttons on the same frames for all of it. RetroArch, sampled by the computer's clock, can't have one."""
        if not self.emu.unbroken or view.period != 0:
            self.match_hash = None
            return
        if view.clock != old.clock:
            self.match_hash.update(data)
            if view.clock <= self.top_clock - MATCH_ID_S:
                self.layout["match_id"], self.match_hash = self.match_hash.hexdigest()[:20], None
                (self.folder / "capture.json").write_text(json.dumps(self.layout))

    def shootout_attempt(self, view):
        """The shootout's attempts, one per turn (view.shootout_turn: round, team, shooter, goalie), opened when a turn
        starts and closed when the next one does or the shootout ends (view None); each keeps the shootout score after
        it. A rise in a team's shootout score is that team's goal: its open turn's, or, when the turn has already
        moved on (the Genesis counts the goal after shootoutteam flips), its last attempt's."""
        attempts = self.so_attempts = getattr(self, "so_attempts", [])
        cur = getattr(self, "so_turn", None)
        if view is not None:
            prev = getattr(self, "so_score", None) or tuple(view.score)
            for t in (0, 1):
                if view.score[t] > prev[t]:
                    if cur and cur["attempt"]["team"] == t:
                        cur["attempt"]["goal"], cur["last"] = True, tuple(view.score)
                    else:
                        last = next((a for a in reversed(attempts) if a["team"] == t), None)
                        if last is not None:
                            last["goal"], last["score"] = True, list(view.score)
            self.so_score = tuple(view.score)
        turn = getattr(view, "shootout_turn", None) if view is not None else None
        if cur and (view is None or (turn and turn[:2] != cur["key"])):
            cur["attempt"]["score"] = list(cur["last"])
            attempts.append(cur["attempt"])
            self.so_turn = cur = None
        if view is None:
            return
        if turn and not cur:
            self.so_turn = cur = {"key": turn[:2], "last": tuple(view.score), "attempt":
                                  {"round": turn[0], "team": turn[1], "shooter": turn[2], "goalie": turn[3], "goal": False}}
        if cur:
            cur["last"] = tuple(view.score)
            if turn and turn[:2] == cur["key"] and turn[2] is not None:   # the Genesis sets the shooter up as the
                cur["attempt"].update(shooter=turn[2], goalie=turn[3])           # turn starts: the latest

    def step(self, view):
        """One sample. Returns why it ended ('final', 'menus', 'new game') or None to carry on."""
        now = seconds_now(self.emu)
        elapsed, self.last_wall = (now - self.last_wall) * 1000, now
        old = self.view
        # The game started over, or carries on from a save state (Port Two's netplay; systems/chaos.py). After a resync
        # it is the same game a moment later: one recording, marked, as the sides' games had come apart. Anything else
        # (a player joined and everyone restarted, another state) is another game.
        if self.began and self.emu.session != self.seen[0]:
            if not (view.teams == old.teams and view.period == old.period and view.score == old.score
                    and abs(view.clock - old.clock) <= RESYNC_S) or self.emu.start_reason == "start":
                return "started over"
            self.check_desync()
            if self.emu.start_reason == "resync":
                self.unreliable = self.unreliable or "netplay was resynced during the game"
            elif not (self.layout["source"]["mode"] == "watch" and self.emu.source["mode"] == "local"):
                self.unreliable = self.unreliable or "the game went on from a save state"
            # else netplay ended, and its host plays the same game on alone
        if self.began:
            self.seen = self.emu.frame[1:3]
            self.check_desync()
        # A shootout after a tied game (SNES, NOSE4Web's season shootout): the game is cleared while it plays and comes
        # back with the winners' goal. Nothing recorded, no new game; the final result is kept for the converter.
        if getattr(view, "shootout", False):
            self.shootout_seen = True
            self.shootout_attempt(view)
            return None
        self.shootout_attempt(None)                         # the shootout over: its last attempt
        if view.in_menus:
            self.menu_since = self.menu_since or now
            if now - self.menu_since > 3:
                return "menus"
            return None
        self.menu_since = None
        # Other teams once this game is under way: between periods the Genesis sometimes shows highlights of another game
        # (2026-10-21: a WSH-FLA game at 5-4 in the third period, during a long BOS-NYI intermission, split the recording
        # and named it WSH-FLA). Not recorded and not compared against, however long; only a new game's opening faceoff
        # (first period, 0-0, the clock at the start) with other teams ends this recording.
        if view.live and self.samples and view.teams != old.teams:
            if view.period == 0 and view.score == (0, 0) and view.clock >= min(290, self.top_clock - 10):
                return "new game"
            return None
        # A new game started without the old one finishing (the clock going back up within a period, other than to
        # start a period).
        if view.live and not getattr(self, "shootout_seen", False) and (
                view.period < old.period or (view.period == old.period == 0 and view.clock > old.clock + 5 and old.clock != 0)):
            return "new game"
        # The final horn: past the third period with the clock at 0 (and not tied, or later still). Checked whatever
        # the screen shows, in case the game takes the players off at the horn.
        if view.in_game:
            if over(view):
                self.view = view
                self.final_since = self.final_since or now
                if now - self.final_since >= FINAL_WAIT_S:
                    if getattr(self, "shootout_seen", False):   # the result after the shootout, for the converter
                        (self.folder / "shootout.json").write_text(json.dumps(
                            {"final": list(view.score), "attempts": getattr(self, "so_attempts", [])}))
                    return "final"
            else:
                self.final_since = None
        if not view.live:
            return None  # paused, instant replay, or between screens: not recorded, and not counted as game time
        self.live_ms += elapsed
        self.top_clock = max(self.top_clock, view.clock)
        if view.teams != old.teams and not self.samples:  # the teams picked after the recording began (it began on a menu screen)
            self.teams = team_abbreviations(self.system, self.rom_path, *view.teams) if self.rom_path else [f"T{t}" for t in view.teams]
        self.view = view
        data = b"".join(view.blocks)
        if self.match_hash:
            self.match_id(view, old, data)
        if data != self.previous:
            self.fast.write(struct.pack("<q", round(self.live_ms)) + data)
            self.previous, self.samples = data, self.samples + 1
        if now - self.last_flush >= LIVE_FLUSH_S:
            self.fast.flush(zlib.Z_SYNC_FLUSH)  # readable so far: by the live broadcast, and if the helper is closed now
            self.full.flush(zlib.Z_SYNC_FLUSH)
            self.last_flush = now
        if now - self.last_full >= FULL_EVERY_S:
            full = self.emu.read(0, self.system.RAM_SIZE)
            if full:
                self.full.write(struct.pack("<q", round(self.live_ms)) + full)
            self.last_full = now
        return None

    def check_desync(self):
        if not self.unreliable and self.emu.desynced(*self.seen):
            self.unreliable = ("the replay stopped matching its recording" if self.layout["source"]["mode"] == "replay"
                               else "the netplay sides' games no longer matched")

    def finish_layout(self):
        """What is only known at the end, into capture.json: when the game was played (a spectator's app works it out
        as the inputs arrive), and whether the recording can be trusted."""
        session, frame, now = self.began
        mode = self.layout["source"]["mode"]
        played = now if mode == "local" else self.emu.played_at(session, frame)
        if played:
            self.layout["played_at"] = played.strftime("%Y-%m-%dT%H:%M:%SZ")
            if mode == "replay":                            # listed by the day of the game, not of watching its replay
                self.date = local_date(self.layout["played_at"])
        self.check_desync()
        if self.unreliable:
            self.layout["unreliable"] = self.unreliable
        (self.folder / "capture.json").write_text(json.dumps(self.layout))

    def close(self):
        self.fast.close()
        self.full.close()
        if self.began:
            self.finish_layout()
        # Named after the teams that played: the recording may have begun on a screen still showing others.
        if self.teams != self.named:
            name = f"{self.name[:15]}_{self.teams[0]}-{self.teams[1]}".replace(" ", "")
            if not (ROOT / "captures" / name).exists():
                try:
                    self.folder = self.folder.rename(ROOT / "captures" / name)
                    self.name = name
                except OSError:
                    pass  # keeps the first name


MEMORY_RETRIES = (60, 180)  # seconds to wait before each new try after running out of memory


def run_converter(args):
    """Convert one recording: None when it worked, else the error's last line."""
    if getattr(sys, "frozen", False):
        # The packaged helper has no Python to run the converter with: run it here.
        import export_match
        try:
            export_match.main(args)
        except SystemExit as e:
            if e.code:
                return str(e.code)
        except MemoryError as e:
            return f"MemoryError: {e}"
        return None
    command = [sys.executable, str(Path(__file__).resolve().parent / "export_match.py")] + args
    result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        lines = (result.stderr or result.stdout).strip().splitlines()
        return lines[-1] if lines else f"exit code {result.returncode}"
    return None


def convert(rec, why):
    """Convert a finished recording (in the background) and add it to the list. Out of memory, it waits and tries again
    (MEMORY_RETRIES); if every try fails the recording keeps its UNFINISHED file and the next start converts it."""
    try:
        if rec.live_ms / 1000 < MIN_GAME_S and rec.view.score == (0, 0):
            shutil.rmtree(rec.folder, ignore_errors=True)
            status.set("idle", f"Discarded a short recording ({rec.live_ms / 1000:.0f} s of play)")
            return
        status.set("converting", f"Converting {rec.name} ({why})")
        args = [str(rec.folder)] + (["--rom", str(rec.rom_path)] if rec.rom_path else [])
        for attempt, wait in enumerate(MEMORY_RETRIES + (None,)):
            error = run_converter(args)
            if error is None:
                break
            if wait is None or "MemoryError" not in error:
                status.set("idle", f"Could not convert {rec.name}: {error}")
                return
            # 2026-12-01: a conversion needs about 1.5 GB; with the computer's memory taken by other programs it
            # failed ("MemoryError: Unable to allocate output buffer"). Memory usually frees up: try again later.
            status.set("converting", f"Not enough memory to convert {rec.name}: trying again in {wait // 60} min")
            import gc
            gc.collect()
            time.sleep(wait)
            status.set("converting", f"Converting {rec.name} ({why}, try {attempt + 2})")
        try:
            (rec.folder / UNFINISHED).unlink()
        except OSError:
            pass
        with index_lock:
            games = [g for g in load_index() if g["name"] != rec.name]
            games.append(game_entry(rec.name, rec.date))
            save_index(games)
        same = update_season()
        s = rec.view.score
        status.set("idle", f"Saved {rec.name}: {rec.teams[0]} {s[0]}-{s[1]} {rec.teams[1]}"
                   + (f" (left out of the season: {rec.unreliable})" if rec.unreliable else "")
                   + (f" (the same match as {same[rec.name]}, which counts in the season)" if rec.name in same else ""))
    except Exception as e:
        status.set("idle", f"Could not convert {rec.name}: {e}")
        traceback.print_exc()
    finally:
        if broadcaster:
            broadcaster.end(ROOT / "matches" / f"{rec.name}.js", rec.live_name)  # the whole game, as converted


def over(view):
    """The game is over: past the third period with the clock at 0 (and not tied, or later still)."""
    return view.clock == 0 and (view.period >= 4 or (view.period >= 3 and view.score[0] != view.score[1]))


class Beside:
    """The other emulator, looked for every BESIDE_S while nothing is being recorded: RetroArch while Port Two is
    attached, Port Two while RetroArch is. One left at its menus, before a game or at a final score must not keep a
    game in the other from being recorded."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.emu, self.seen, self.next = None, None, 0.0

    def game(self, emu):
        """(the other emulator, its view) once a game is on there, else None. Not before: while neither has a game on,
        the next one may be in the one attached. Once found it is read often, so as not to miss the opening faceoff."""
        if time.perf_counter() < self.next:
            return None
        port_two, on = getattr(emu, "program", None) == systems.chaos.Game.program, None
        try:
            self.emu = self.emu or (systems.attach_retroarch() if port_two else systems.chaos.attach(0))
            if self.emu and port_two:
                on = self.on(look(self.emu, systems.get(self.emu.system).View))
            while self.emu and not port_two and not on and systems.chaos.pending(self.emu):    # every frame that came
                on = self.on(look(self.emu, systems.get(self.emu.system).View))
            if on and hasattr(self.emu, "same_game") and not self.emu.same_game():
                raise ConnectionError("another ROM was loaded meanwhile")
        except ConnectionError:                             # closed since
            self.emu = self.seen = on = None
        self.next = time.perf_counter() + (SAMPLE_S if self.emu else BESIDE_S)
        if not on:
            return None
        found = self.emu, on
        self.clear()
        if port_two:
            systems.chaos.leave()
        return found

    def on(self, view):
        """The view if a game is on in it: not over, and not standing still (the emulator paused, in a game left)."""
        before, self.seen = self.seen, view.blocks
        return view if view.live and not over(view) and before and before != view.blocks else None

    def recording(self, emu):
        """A game is recorded in `emu`: the other one is let go of."""
        self.clear()
        if getattr(emu, "program", None) != systems.chaos.Game.program:
            systems.chaos.leave()


def watch():
    """The main loop: wait for the emulator and a game, record it, hand it over, and again."""
    emu, beside, found = None, Beside(), None
    while True:
        try:
            if emu is None:
                (emu, view), found = found or (systems.attach(), None), None
                if emu is None:
                    status.set("waiting", systems.chaos.waiting() or "Waiting for RetroArch or Port Two with NHL '94 loaded")
                    time.sleep(2)
                    continue
                rom_path, fingerprint = emu.dump_rom()
                import romnames
                if getattr(emu, 'name', None):                         # the ROM's file name, for the season page
                    romnames.note_name(emu.name, emu.system, rom_path)
                else:
                    romnames.note_loaded(getattr(emu, 'pid', None), emu.system, rom_path)
                View = systems.get(emu.system).View
            view = view or look(emu, View)                  # the view a game was found on in the other emulator
            if not view.live or over(view):                # over: a finished game, come back to from the other emulator
                # the scouting screen and the first faceoff: the rolls are made before the scouting screen
                panel = tonight_panel(emu, systems.get(emu.system), rom_path, view.teams, "pregame") if not view.in_menus else None
                status.set("ready", "NHL '94 is running; waiting for a game to start", {"tonight": panel} if panel else None)
                found = beside.game(emu)
                if found:
                    emu = None
                    continue
                rest(emu, 0.25)
                view = None
                continue
            if hasattr(emu, "same_game") and not emu.same_game():     # another ROM was loaded meanwhile
                emu = None
                continue
            beside.recording(emu)
            rec = Recording(emu, view, rom_path, fingerprint)
            if broadcaster:
                broadcaster.rom_path = rom_path
                broadcaster.begin(rec, rec.record_size)
            rec.live_name = rec.name
            status.set("recording", f"Recording {rec.teams[0]} vs {rec.teams[1]}" + (" (joined during the game)" if rec.joined_mid_game else ""),
                       {"name": rec.name, "teams": rec.teams})
            why, playing, lost = None, emu, getattr(emu, "lost", 0)
            try:
                next_sample = time.perf_counter()
                while why is None:
                    view = look(emu, View)
                    why = rec.step(view)
                    status.set("recording", f"Recording {rec.teams[0]} vs {rec.teams[1]}", {
                        "name": rec.name, "teams": rec.teams, "score": list(rec.view.score), "clock": rec.view.describe(),
                        "seconds": round(rec.live_ms / 1000), "paused": not view.in_game,
                        "tonight": tonight_panel(emu, rec.system, rom_path, view.teams, "play" if view.in_game else "paused")}, say=False)
                    next_sample += SAMPLE_S
                    rest(emu, next_sample - time.perf_counter())
            except ConnectionError:
                why = f"{getattr(playing, 'program', 'RetroArch')} closed the game"
                emu = None
            finally:
                if broadcaster and broadcaster.game == rec.live_name:
                    broadcaster.stop.set()  # before close(), which may rename the recording's folder
                rec.close()
            if getattr(playing, "lost", 0) > lost:
                status.note(f"{playing.lost - lost} frames of {rec.name} were missed (the computer was busy)")
            threading.Thread(target=convert, args=(rec, why), daemon=True).start()
            tonight_new_game()
            if why == "final":
                # Wait for this game to be left behind (the menus, or a new game) before looking for the next one.
                while emu is not None:
                    try:
                        v = look(emu, View)
                    except ConnectionError:
                        emu = None
                        break
                    if v.in_menus or (v.live and v.period == 0 and v.clock > 0 and v.score == (0, 0)):
                        break
                    # a rematch straight from the final screen never passes the menus: the next game's rolls are
                    # read here, before its first faceoff (they had shown only after it, 2026-11-17)
                    tonight_panel(emu, rec.system, rom_path, v.teams, "pregame")
                    found = beside.game(emu)
                    if found:
                        emu = None
                        break
                    rest(emu, 0.5)
            view = None
        except ConnectionError:
            emu = None
        except Exception:
            traceback.print_exc()
            emu = None
            time.sleep(2)


# -------------------------------------------------------------------------------------------------------- web page
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, *args):
        pass  # quiet

    def send_json(self, data, code=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def trusted(self, post=False):
        """Only this computer's pages may use the helper. The Host header must name the helper itself (a website that
        points its own name at 127.0.0.1, "DNS rebinding", would otherwise read the games and the ROM copies), and a
        change (POST) must carry the X-NHL94 header, which another website's page cannot send without the helper's
        leave (a cross-site request with a custom header needs a CORS preflight the helper never grants), and come
        from the helper's own origin if the browser says where it came from."""
        hosts = {f"localhost:{PORT}", f"127.0.0.1:{PORT}", f"[::1]:{PORT}"}
        if (self.headers.get("Host") or "").lower() not in hosts:
            return False
        if post:
            origin = self.headers.get("Origin")
            if self.headers.get("X-NHL94") != "1" or (origin and origin.lower() not in {"http://" + h for h in hosts}):
                return False
        return True

    def refuse(self):
        self.send_json({"error": "not allowed"}, 403)

    def do_GET(self):
        if not self.trusted():
            return self.refuse()
        url = urllib.parse.urlparse(self.path)
        if url.path in ("/", ""):
            self.send_response(302)
            self.send_header("Location", "/helper.html")
            self.end_headers()
        elif url.path == "/api/state":
            self.send_json({**status.snapshot(), "settings": load_settings(), "games": load_index()})
        elif url.path == "/api/season":
            import season
            self.send_json(season.season())
        else:
            super().do_GET()

    def do_HEAD(self):
        if not self.trusted():
            return self.refuse()
        super().do_HEAD()

    def do_POST(self):
        if not self.trusted(post=True):
            return self.refuse()
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        name = (query.get("name") or [""])[0]
        if name and not all(ch.isalnum() or ch in "_-" for ch in name):
            return self.send_json({"error": "bad name"}, 400)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            return self.send_json({"error": "bad request"}, 400)
        if length > 5_000_000:
            return self.send_json({"error": "too large"}, 413)
        try:
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
        except ValueError:
            return self.send_json({"error": "bad request"}, 400)
        if not isinstance(body, dict):
            return self.send_json({"error": "bad request"}, 400)
        if url.path == "/api/settings":
            settings = load_settings()
            settings.update({k: bool(v) for k, v in body.items() if k in ("open_browser",)})
            save_settings(settings)
            return self.send_json(settings)
        if url.path == "/api/seasons":
            import season
            if not isinstance(body.get("seasons"), list):  # never clear the seasons on a malformed request
                return self.send_json({"error": "bad request"}, 400)
            saved = season.save_seasons(body.get("seasons"))
            update_season()
            return self.send_json({"seasons": saved})
        if url.path == "/api/game-file" and name:
            import share_game
            if not (ROOT / "matches" / f"{name}.js").exists():
                return self.send_json({"error": "no such game"}, 404)
            try:
                path = share_game.make_game_file(name)
            except Exception as e:
                traceback.print_exc()
                return self.send_json({"error": f"could not make the game file: {e}"}, 500)
            with index_lock:
                games = load_index()
                for g in games:
                    if g["name"] == name:
                        g["gameFile"] = path.name
                save_index(games)
            return self.send_json({"file": "shared/" + path.name})
        if url.path == "/api/game-set":
            names = body.get("names")
            if not isinstance(names, list) or not names or len(names) > 500 or not all(
                    isinstance(n, str) and n and all(ch.isalnum() or ch in "_-" for ch in n) for n in names):
                return self.send_json({"error": "bad request"}, 400)
            missing = [n for n in names if not (ROOT / "matches" / f"{n}.js").exists()]
            if missing:
                return self.send_json({"error": "no such game: " + ", ".join(missing)}, 404)
            import share_season
            try:
                with share_lock:
                    archive = share_season.make_share(ROOT / "shared" / set_name(names), sorted(set(names)), ROOT)
            except Exception as e:
                traceback.print_exc()
                return self.send_json({"error": f"could not make the ZIP: {e}"}, 500)
            status.note(f"Exported {len(set(names))} game{'s' if len(set(names)) > 1 else ''} to shared/{archive.name}")
            return self.send_json({"file": "shared/" + archive.name})
        if url.path == "/api/delete" and name:
            with index_lock:
                save_index([g for g in load_index() if g["name"] != name])
            shutil.rmtree(ROOT / "captures" / name, ignore_errors=True)
            for path in [ROOT / "matches" / f"{name}.js", ROOT / "matches" / f"{name}.summary.json",
                         ROOT / "matches" / "heat" / f"{name}.js",
                         *((ROOT / "shared").glob(f"*{name}.html") if (ROOT / "shared").exists() else [])]:
                try:
                    path.unlink()
                except OSError:
                    pass
            update_season()
            return self.send_json({"deleted": name})
        self.send_json({"error": "unknown"}, 404)


share_lock = threading.Lock()


def set_name(names):
    """The folder (and zip) name for a set of games: the matchups and the dates, e.g. "NHL94 BUF-TOR 2026-10-27"."""
    pairs, days = set(), sorted(n[:10] for n in names)
    for n in names:
        tail = n.rsplit("_", 1)[-1]
        teams = tail.split("-")
        pairs.add("-".join(sorted(teams)) if len(teams) == 2 and all(t.isalpha() for t in teams) else None)
    pairs.discard(None)
    games = f"{len(names)} games" if len(names) > 1 else "1 game"
    who = ", ".join(sorted(pairs)) if pairs and len(pairs) <= 3 else games
    when = days[0] if days[0] == days[-1] else f"{days[0]} to {days[-1]}"
    label = f"NHL94 {who} {when}" + (f" ({games})" if who != games else "")
    return "".join(ch for ch in label if ch.isalnum() or ch in " ,()-_")


def convert_leftovers():
    """Convert recordings the helper made but never converted: it was closed (or the computer stopped) while a game was
    being recorded or converted. Each still has the UNFINISHED file; it is removed whether or not the conversion works,
    so a recording that cannot be read is tried once, not at every start."""
    for folder in sorted((ROOT / "captures").glob(f"*/{UNFINISHED}")):
        folder = folder.parent
        status.set("converting", f"Converting {folder.name}, left unconverted last time")
        try:
            convert_folder(folder)
            status.set("idle", f"Saved {folder.name}")
        except BaseException as e:  # SystemExit from the converter too
            status.set("idle", f"Could not convert {folder.name}: {e}")
        try:
            (folder / UNFINISHED).unlink()
        except OSError:
            pass


def convert_folder(folder):
    """Convert a recording folder by hand (--convert <folder>): for re-converting after an update, and for testing the
    packaged helper's built-in converter."""
    import export_match
    folder = Path(folder).resolve()
    export_match.main([str(folder)])
    with index_lock:
        old = next((g for g in load_index() if g["name"] == folder.name), None)  # keep when it was played
        games = [g for g in load_index() if g["name"] != folder.name]
        date = old and old.get("date")
        if not date and (capture_says(folder.name, "source") or {}).get("mode") == "replay" and capture_says(folder.name, "played_at"):
            date = local_date(capture_says(folder.name, "played_at"))
        if not date:  # when it was played, from the name the helper gave it (2026-10-21_1137_...)
            try:
                date = datetime.datetime.strptime(folder.name[:15], "%Y-%m-%d_%H%M").isoformat(timespec="minutes")
            except ValueError:
                pass
        games.append(game_entry(folder.name, date))
        save_index(games)
    update_season()
    print(f"Converted {folder.name}")


class Server(http.server.ThreadingHTTPServer):
    """Claims the port for itself: by default Windows lets a second helper listen on the same port, and the page then
    reaches whichever it likes."""
    allow_reuse_address = False

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Server6(Server):
    """The same on IPv6's loopback (::1): Windows resolves "localhost" to ::1 first, and with nothing there each request
    waited about 2 s before the browser tried 127.0.0.1, or gave up and said it could not connect."""
    import socket
    address_family = socket.AF_INET6


class Tee:
    """Writes what the window shows to helper_log.txt too, so a tester can send it back."""
    def __init__(self, stream, log):
        self.stream, self.log = stream, log

    def write(self, text):
        self.log.write(text)
        self.log.flush()
        return self.stream.write(text) if self.stream else len(text)

    def flush(self):
        if self.stream:
            self.stream.flush()


def keep_log():
    path = ROOT / "helper_log.txt"
    try:
        if path.exists() and path.stat().st_size > 2_000_000:
            path.unlink()  # start afresh rather than grow forever
        log = open(path, "a", encoding="utf-8")
    except OSError:
        return
    log.write(f"\n==== {datetime.datetime.now():%Y-%m-%d %H:%M:%S}, {platform.system()} {platform.version()}, Python {sys.version.split()[0]}"
              f"{' (packaged)' if getattr(sys, 'frozen', False) else ''}\n")
    sys.stdout, sys.stderr = Tee(sys.stdout, log), Tee(sys.stderr, log)


def exit_with_console():
    """Exit when the helper's window is closed. Closing a Windows Terminal tab (Windows 11 opens console programs
    there) takes the console away without stopping the program: the packaged helper's two processes (PyInstaller's
    launcher and the helper it starts) were left running, holding the port and the exe, so the exe could not be
    rebuilt (the user found them in Task Manager every time). Windows reports no console processes once the console is
    gone, so a thread checks every 2 s and ends the helper; the launcher, waiting for it, ends too."""
    if os.name != "nt":
        return
    import ctypes
    kernel32 = ctypes.windll.kernel32
    attached = lambda: kernel32.GetConsoleProcessList((ctypes.c_uint * 4)(), 4) > 0
    if not attached():  # started without a console: nothing to watch
        return

    def watch_console():
        while attached():
            time.sleep(2)
        os._exit(0)
    threading.Thread(target=watch_console, daemon=True).start()


def start_broadcast():
    """--broadcast [CHANNEL] --bucket NAME: send each game live to s3://<bucket>/live/<channel>/ (live_broadcast.py)."""
    global broadcaster
    try:
        import live_broadcast
        import live_s3                                       # left out of the packaged helper (build_helper.bat)
    except ImportError:
        print("Live broadcast isn't part of this build of the helper.", flush=True)
        return
    i = sys.argv.index("--broadcast")
    channel = sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else "game"
    if "--bucket" not in sys.argv:
        print("Live broadcast is OFF: say which S3 bucket to use (--bucket NAME).", flush=True)
        return
    bucket = sys.argv[sys.argv.index("--bucket") + 1]
    target = live_s3.S3Target(bucket, f"live/{channel}")
    b = live_broadcast.Broadcaster(target)
    try:
        print("Live broadcast: putting the page up\u2026", flush=True)
        b.publish_page()
    except Exception as e:
        print(f"Live broadcast is OFF: could not upload to s3://{bucket} ({e}).", flush=True)
        print("  Sign in to AWS (run 'aws login' in a command window), then start the helper again.", flush=True)
        return
    broadcaster = b
    print(f"Live broadcast ON. Send your viewers this link: {target.url}", flush=True)


def start_local_live():
    """--live-local: the live pipeline kept on this computer, for a stream overlay (OBS). Each game is converted as it
    is played into <home>/live (the live viewer at /live/index.html), and live_overlay writes live/stats.json (for
    overlay.html, an OBS Browser Source) and live/obs/*.txt (for OBS Text sources) after every update."""
    global broadcaster
    try:
        import live_broadcast
        import live_overlay
    except ImportError:
        print("The local live mode isn't part of this build of the helper.", flush=True)
        return
    folder = ROOT / "live"
    target = live_broadcast.FolderTarget(folder)
    b = live_broadcast.Broadcaster(target)
    b.after_send = lambda match, status: live_overlay.write(folder, match, status)
    start_game = b.start_game

    def start_and_tidy(name):
        """A new game: the last games' live data (about 20 MB a game, written for the live viewer) is deleted, so a
        series doesn't fill the folder; the recordings themselves are elsewhere (captures)."""
        data = (folder / "data").resolve()
        if data.is_dir() and data.parent == folder.resolve():
            for old in data.iterdir():
                if old.is_dir() and old.name != name and old.parent == data:
                    shutil.rmtree(old, ignore_errors=True)
        start_game(name)
    b.start_game = start_and_tidy
    b.publish_page()
    broadcaster = b
    print(f"Local live mode ON. In OBS add a Browser Source: http://localhost:{PORT}/overlay.html", flush=True)
    print(f"  or Text sources reading the files in {folder / 'obs'}", flush=True)


def main():
    if "--convert" in sys.argv:
        return convert_folder(sys.argv[sys.argv.index("--convert") + 1])
    if "--season" in sys.argv:  # the packaged helper making a share's season data (share_season.season_command)
        import season
        return season.write_season_file()
    if "--export" in sys.argv:  # the packaged helper running the converter as its own process (the live broadcast)
        import export_match
        return export_match.main(sys.argv[sys.argv.index("--export") + 1:])
    print("NHL '94 Helper. Leave this window open while you play; close it to stop.", flush=True)
    refresh_index()
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"The helper is already running (port {PORT} is taken). Use that window, or close it and start again.", flush=True)
        try:
            input("Press Enter to close.")
        except EOFError:
            pass
        return
    keep_log()
    exit_with_console()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        threading.Thread(target=Server6(("::1", PORT), Handler).serve_forever, daemon=True).start()
    except OSError as e:  # IPv6 turned off, or ::1 taken: 127.0.0.1 still serves
        print(f"(Not listening on ::1: {e})", flush=True)
    if "--broadcast" in sys.argv:
        start_broadcast()
    elif "--live-local" in sys.argv:
        start_local_live()
    if (ROOT / "captures").exists():
        threading.Thread(target=convert_leftovers, daemon=True).start()
    page = f"http://localhost:{PORT}/helper.html"
    print(f"Your games: {page}", flush=True)
    if load_settings().get("open_browser", True) and "--no-browser" not in sys.argv:
        webbrowser.open(page)
    try:
        watch()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
