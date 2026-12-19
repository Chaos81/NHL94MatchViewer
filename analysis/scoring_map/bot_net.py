"""The scripted bot (bot.py) as a RetroArch netplay host (2026-12-16, the user: play the bot online, from a cheap cloud
instance launched by a Discord command; first step a local test on this PC).

The bot's own RetroArch copy (a separate program file, retroarch_bot.exe, so the helper never takes it for the
person's) hosts netplay with the game loaded; its retroarch.cfg comes from `config` below. What it must have, found in
the first local test (2026-12-16, the user on their own RetroArch as the client):
- sound on, muted, and vsync off. With no sound driver nothing paced it (null video with "Sync to Exact Content
  Framerate" ran 57 frames a second, unevenly), and with vsync on it could not catch up after a hiccup: either way the
  host fell behind and the client ran 6-7 frames ahead of it, at the limit, so every input change of the bot's became a
  7-8 frame rewind on the person's screen (18 a second: skaters jumping, a whistle shown and taken back) and the client
  stalled waiting for it. Paced by its muted sound, the two copies ran level and the client's rewinds were 2 frames deep,
  ordinary netplay, unseen. On Linux (the cloud host) a silent sound device's clock is not the player's: paced at the
  Genesis's 59.92 the host fell 4-9 frames behind a player whose copy runs at their monitor's 60.27 Hz (1,390-2,442
  rewinds in 2 minutes); unpaced, the player's copy fast-forwarded. Paced at 60.4 frames a second (video_refresh_rate
  60.4 with audio sync on a PulseAudio null sink), the host ran 2-9 frames ahead of the player and the player's copy
  rewound 3 times in 2 minutes: "much, much improved". The host makes the corrections (about 7 a second, unseen);
  netplay_linux.sh sets this host up;
- not announced and not relayed (netplay_public_announce, netplay_use_mitm_server, netplay_nat_traversal off), on a port
  of its own: on 55435, the netplay default, a router's forward for the person's own hosting let a stranger's lobby
  spectator in;
- every keyboard key unbound: a key press reaching it (its window, or none) reset the game;
- the video window minimised (its windowed size small).

This script:
- reads the game's memory from that process, as the helper reads RetroArch (tools/systems/genesis.py, by process
  name), and steps bot.py once per game frame, as bot_live.py does;
- presses the bot's buttons through RetroArch's Network RetroPad (network_remote_enable, user 1 at
  network_remote_base_port): 20-byte UDP messages (port, device, index, id as int32, state as uint16), Genesis Plus
  GX's defaults Y = A, B = B, A = C;
- follows netplay from the host's log (log_to_file): which port the bot holds and when the person steps on or off;
- moves ports with the command port's NETPLAY_GAME_WATCH (RetroArch's "i": play / spectate).

The port rule (the user's design; on the Genesis the port decides the team): the bot hosts as player 1 and never stays
a spectator. When the person steps off with "i", the bot moves to the port the person left: from player 1 it steps off
and waits until the person has taken player 1, then rejoins (player 2); from player 2 it steps off and rejoins at once
(player 1, the lowest free port), before the person comes back (player 2).

Netplay chat (2026-12-18, the user: RetroArch's chat key, then a line; the host logs it as "nickname: text"): the person
types a number from 0 to 100 for another difficulty at once, or a name (`gens3v3`, or `gens3v3 60`) for another ROM
of NHL94_NET_ROMS: RetroArch is started again with it, so they load the same ROM and reconnect (same address and
password); with the name of the ROM already being played only the difficulty changes. Only a whole line that is one of
these does anything; the bot can't answer in chat.

python bot_net.py RETROARCH_FOLDER [version]   (the folder holding retroarch_bot.exe, retroarch.cfg and logs/)
python bot_net.py serve RETROARCH_FOLDER RETROARCH CORE ROM [version]   (RetroArch started by this script, then run (the
    SNES bot when the core is Snes9x): on
    Linux a program may read only its own children's memory (Yama ptrace_scope 1), so the bot starts its host)
python bot_net.py config SOURCE_CFG OUT_CFG [NETPLAY_PORT]   (the bot's retroarch.cfg made from a RetroArch 1.17 one)
python bot_net.py rewinds EXE [EXE ...] [seconds]   (netplay rewinds in running Genesis copies, by their frame counter
    $B03E stepping back, how deep, and how many frames apart the copies run: memory read only)"""
import json
import re
import os
import socket
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from systems import genesis as GEN  # noqa: E402

import bot_live as BL  # noqa: E402
from bot import Bot  # noqa: E402
from bot_level import Leveled, clamp  # noqa: E402

EXE = os.environ.get("NHL94_NET_EXE", "retroarch_bot.exe" if sys.platform == "win32" else "retroarch")
DEBUG = os.environ.get("NHL94_NET_DEBUG") == "1"
# each new frame's wall-clock time, to line the host up with a client (NHL94_NET_FRAMELOG=path)
FRAMELOG = open(os.environ["NHL94_NET_FRAMELOG"], "w", buffering=1) if os.environ.get("NHL94_NET_FRAMELOG") else None
RETROPAD = {"B": 0, "Y": 1, "SELECT": 2, "START": 3, "UP": 4, "DOWN": 5, "LEFT": 6, "RIGHT": 7, "A": 8, "X": 9}
GENESIS = {"A": "Y", "B": "B", "C": "A", "UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT", "RIGHT": "RIGHT", "START": "START"}
SNES_PAD = {b: b for b in ("B", "Y", "SELECT", "START", "UP", "DOWN", "LEFT", "RIGHT", "A", "X")}   # the RetroPad is the SNES's


class Genesis:
    """GENS Bot (bot.py) on Genesis Plus GX: the team of a port from cont1team / cont2team (1 Home, 2 Away)."""
    name, pad, teams = "genesis", GENESIS, {1: 0xC328, 2: 0xC32A}
    target = None       # serve: its own RetroArch's pid (on Linux only a child can be read; another copy may run)

    def attach(self):
        return GEN.attach(self.target or EXE)

    def frame(self, emu):
        return BL.word(emu, BL.FRAME_COUNTER)

    def team_word(self, emu, a):
        return BL.word(emu, a)

    def live(self, emu):
        return BL.Live(emu)

    def in_play(self, emu, live):
        return BL.in_play(emu)

    def bot(self, team, version):
        return Bot(team, version)

    def label(self, version):
        return f"net {version}"


class Snes:
    """SNES Bot (snes_bot.py) on Snes9x, retail and the 2 MB / SA-1 builds (tools/systems/snes.py lays SA-1's moved RAM
    back): a port's team from the Player Select screen's cont1team / cont2team $1C84 / $1C86 (1 Home, 2 Away)."""
    name, pad, teams = "snes", SNES_PAD, {1: 0x1C84, 2: 0x1C86}
    target = None

    def __init__(self):
        import snes_bot_live as SBL
        from systems import snes as SNES
        self.SBL, self.SNES = SBL, SNES

    def attach(self):
        return self.SNES.attach(self.target or EXE)

    def frame(self, emu):
        w = emu.word(self.SBL.FRAME)
        if w is None:
            raise ConnectionError("RetroArch went away")
        return w

    def team_word(self, emu, a):
        return emu.word(a)

    def live(self, emu):
        return self.SBL.Live(emu)

    def in_play(self, emu, live):
        live.refresh()
        return self.SBL.in_play(live)

    def bot(self, team, version):
        from snes_bot import SnesBot
        return SnesBot(team)

    def label(self, version):
        return "net " + self.SBL.NAME

    PICKING, CONT = 0x0AD7, 0x1C84                    # mp5readall: $FFFF while Player Select runs; cont1team

    def menu(self, emu, mine, frame):
        """Player Select (PlayerSelect.asm): each new left / right press moves a pad's star one step, middle -> left
        to the visitors (2) or right to home (1), and back. The bot's star goes opposite the other pad's; with the
        other in the middle it stays in the middle. Taps: 3 frames down, 5 up."""
        if mine not in (1, 2) or emu.word(self.PICKING) != 0xFFFF:
            return []
        me, other = emu.word(self.CONT + 2 * (mine - 1)), emu.word(self.CONT + 2 * (2 - mine))
        target = 3 - other if other in (1, 2) else 0
        if me == target or me is None or frame % 8 >= 3:
            return []
        if me == 0:
            return ["LEFT"] if target == 2 else ["RIGHT"]
        return ["LEFT"] if me == 1 else ["RIGHT"]


def system_for(name):
    return Snes() if name == "snes" else Genesis()


def cfg_value(cfg, key, default=None):
    m = re.search(rf'^{key}\s*=\s*"([^"]*)"', cfg, re.M)
    return m.group(1) if m else default


class NetPad:
    """RetroArch's Network RetroPad for the host's user 1. RetroArch takes one UDP message a frame from it, and a message
    sets one button (2026-12-16: a message for every button every frame queued up, 52 s of presses played out late), so
    each frame at most one message goes: the most needed change first (the shot and pass buttons, then the d-pad), the
    rest on the frames after."""

    ORDER = ("C", "B", "A", "Y", "X", "UP", "DOWN", "LEFT", "RIGHT", "START", "SELECT")

    def __init__(self, port, pad=GENESIS):
        self.sock, self.addr = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), ("127.0.0.1", port)
        self.pad = pad
        self.ORDER = tuple(b for b in self.ORDER if b in pad)
        self.sent = {b: False for b in self.ORDER}     # what RetroArch has been told
        self.want = set()

    def _send(self, b, on):
        self.sock.sendto(struct.pack("<iiiiH2x", 0, 1, 0, RETROPAD[self.pad[b]], 1 if on else 0), self.addr)
        self.sent[b] = on

    MIN_HOLD = int(os.environ.get("NHL94_NET_HOLD", "1"))   # frames a button stays as it was set

    def hold(self, buttons):
        # netplay predicts the other side's input as unchanged, and corrects it when the real one arrives: each change
        # is a correction the person sees as a jump. The bot changed its input 31 times a second (B on and off every
        # frame), a person 6 (2026-12-16), so every button keeps its state at least MIN_HOLD frames.
        self.frame = getattr(self, "frame", 0) + 1
        if not hasattr(self, "since"):
            self.since = {}
        want = {b for b in buttons if b in self.sent}
        new = set()
        for b in self.sent:
            on = b in self.want
            if (b in want) != on and self.frame - self.since.get(b, -99) >= self.MIN_HOLD:
                on = not on
                self.since[b] = self.frame
            if on:
                new.add(b)
        self.want = new
        for b in self.ORDER:
            if self.sent[b] != (b in self.want):
                self._send(b, b in self.want)
                return

    def release(self):
        # at a stop or a memory move every held button is let go at once (hold sends one change a frame)
        for b in self.ORDER:
            if self.sent[b]:
                self._send(b, False)
        self.want = set()


class Command:
    def __init__(self, port):
        self.sock, self.addr = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), ("127.0.0.1", port)

    def send(self, text):
        self.sock.sendto(text.encode(), self.addr)


class NetLog:
    """The host's log, read as it grows: netplay's own lines about who plays where."""

    def __init__(self, path):
        self.path, self.pos = path, path.stat().st_size if path.exists() else 0

    def new_lines(self):
        if not self.path.exists():
            return []
        with open(self.path, "rb") as fh:
            fh.seek(self.pos)
            data = fh.read()
        data = data[:data.rfind(b"\n") + 1]            # whole lines only: the rest at the next look
        self.pos += len(data)
        return [l for l in data.decode("utf-8", "replace").splitlines() if "[Netplay]" in l or "netplay" in l.lower()]


class Ports:
    """Who holds which port, from the log; the swap the port rule asks for."""

    def __init__(self, cmd, person_first=False):
        self.cmd, self.mine, self.person, self.waiting = cmd, 1, None, None
        self.name = None                            # the person's nickname, as RetroArch logs it
        self.names = set()                          # everyone who has held a port: only they can chat
        self.person_first = person_first            # the SNES: only controller 1 works Game Setup, so the bot
                                                    # waits off its port and a person joining gets player 1

    def make_room(self):
        """The SNES at the start: off the port until a person has player 1."""
        if self.person_first and self.mine is not None and self.person is None:
            self.waiting = "person back"
            self.watch()
            return "the bot waits off its port for a person to take player 1"
        return None

    def watch(self):
        self.cmd.send("NETPLAY_GAME_WATCH")

    def chat(self, line):
        """(nickname, text) if the line is netplay chat, else None."""
        msg = line.split("] ", 2)[-1].strip()
        for n in self.names:
            if msg.startswith(n + ": "):
                return n, msg[len(n) + 2:].strip()
        return None

    def feed(self, line):
        msg = line.split("] ", 2)[-1].strip()           # without "[INFO] [Netplay] "
        if self.chat(line):                             # a person's words, whatever they look like
            return None
        m = re.match(r"You have joined as player (\d+)", msg)
        if m:
            self.mine = int(m.group(1))
            return f"the bot holds player {self.mine}"
        if re.match(r"You (have left|are now spectating|have become a spectator|are spectating)", msg):
            self.mine = None
            return "the bot is off its port"
        m = re.match(r"(.+) has joined as player (\d+)", msg)
        if m:
            self.names.add(m.group(1))
            if self.person is not None and m.group(1) != self.name:
                return f"a visitor holds player {m.group(2)}: nothing changes"
            self.name, self.person = m.group(1), int(m.group(2))
            if self.waiting == "person back" and self.mine is None:
                self.waiting = None
                self.watch()                    # the person has the port they wanted: the bot takes the free one
                return f"the person took player {self.person}; the bot rejoins"
            return f"the person holds player {self.person}"
        m = re.match(r'Player (.+) has left the game|"(.+)" has disconnected|(.+) (?:is now|has become).* spectat', msg)
        if m or re.match(r"A net-?play client has disconnected", msg):
            # only the person on the other controller counts: the port is open to anyone, and a bare connection (a port
            # scan, the launcher's own check), a wrong password or a spectator leaving once moved the bot off its port
            if self.person is None or not m or next(g for g in m.groups() if g) != self.name:
                return "a visitor left: nothing changes"
            left, self.person = self.person, None
            if self.person_first:
                if self.mine is not None:
                    self.watch()                # off again: the next person gets player 1
                self.waiting = "person back"
                return "the person left: the bot waits off its port for the next"
            if self.mine == 1:
                self.waiting = "person back"
                self.watch()                    # off player 1, for the person to take it
                return "the person stepped off: the bot leaves player 1 for them"
            if self.mine == 2:
                self.watch()                    # off player 2 and straight back on: player 1, the lowest free port
                time.sleep(0.2)
                self.watch()
                return "the person stepped off player 1: the bot moves to player 1"
            return f"the person stepped off (was player {left})"
        return None


def chat_command(text, roms):
    """("level", n), ("rom", name, n or None) or None. The whole line must be the command: a number from 0 to 100, a ROM's
    name, or both in either order, as on the online bot's Discord command; "level", "difficulty" or "rom" in front is fine."""
    w = text.strip().lower().lstrip("!/").split()
    if len(w) > 1 and (w[0] in ("level", "difficulty") and len(w) == 2 and w[1] not in roms
                       or w[0] == "rom" and any(x in roms for x in w[1:])):
        w = w[1:]
    names = [x for x in w if x in roms]
    numbers = [int(x) for x in w if x.isascii() and x.isdigit() and int(x) <= 100]
    if not w or len(names) > 1 or len(numbers) > 1 or len(names) + len(numbers) != len(w):
        return None
    number = numbers[0] if numbers else None
    return ("rom", names[0], number) if names else ("level", number)


def load_roms(path):
    """NHL94_NET_ROMS: {name: {"file": path, "system": "genesis" or "snes", "practice": true or false}}, names in lower
    case. A file may still be on its way (the launcher downloads them): looked for when it is asked for."""
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else {}


class Practice:
    """A moment to play over and over (2026-12-18, the user; NHL94_NET_PRACTICE=1, Genesis, for ROMs where A doesn't
    flip the puck): the person holds A half a second to save the moment, taps A to go back to it. The host saves and
    loads, through its command port: RetroArch sends a host's loaded state to every player, and drops a client that
    loads one itself. Real seconds, not frames: a load sets the game's counter back. The person's buttons are read from
    the game's memory, where a netplay rewind shows older frames for an instant, so A is up only once it has stayed up
    for UP; and after a load it must be up for REST before a press counts (the saved moment has A held)."""
    HOLD, TAP, UP, REST = 0.5, 0.35, 0.06, 0.25

    def __init__(self, cmd):
        self.cmd, self.who, self.saved = cmd, None, False
        self.down = self.last = None                    # the press's first and latest moment with A down
        self.blocked, self.clear = False, None          # no press counts until A has been up for REST

    def step(self, a, play, person, now):
        """a: A down in the person's controller word. Returns "save", "load" or None, the command sent."""
        if person != self.who:                          # another person (or port): the last one's moment is gone
            self.who, self.saved, self.down, self.blocked, self.clear = person, False, None, True, None
        if person is None:
            return None
        if self.blocked:
            if a:
                self.clear = None
            elif self.clear is None:
                self.clear = now
            elif now - self.clear >= self.REST:
                self.blocked = False
            return None
        if a:
            if self.down is None:
                self.down = now
            self.last = now
            if now - self.down >= self.HOLD:
                self.down, self.blocked, self.clear = None, True, None
                if play:
                    self.saved = True
                    self.cmd.send("SAVE_STATE")
                    return "save"
            return None
        if self.down is not None and now - self.last >= self.UP:
            tap, self.down = self.last - self.down <= self.TAP, None
            if tap and self.saved:
                self.blocked, self.clear = True, None
                self.cmd.send("LOAD_STATE")
                return "load"
        return None


def no_flips(rom):
    """Whether A doesn't flip the puck for a person on this ROM: NOSE4Web's hook, a jsr at setpassmode's start ($BC06,
    where the game has move.b facedir(a3),passdir) whose code tests sflags5 bit 3 ($C2F6), the A pass."""
    if not rom:
        return False
    d = Path(rom).read_bytes()
    at = int.from_bytes(d[0xBC08:0xBC0C], "big")
    return d[0xBC06:0xBC08] == b"\x4e\xb9" and d[at:at + 6] == bytes.fromhex("08380003c2f6")


class Newest:
    """Which looks at the frame counter are a frame the game has never played. Netplay goes back a few frames to correct a
    wrong guess of the other side's input and plays them again at once; the bot must neither see nor count those. Until
    2026-12-18 it did: online (the user's first AWS game) 90-107 steps a second against 60, so its timings ran fast, it
    decided on moments already over, and its presses (RetroArch takes one message a frame) queued up late.
    After LOST s (real) of frames moving without a new highest one, a state was loaded or the game was reset: go on from there."""
    LOST = 0.2
    DEEP = 15                                           # more frames back than a rewind goes

    def __init__(self):
        self.top, self.at = None, 0.0
        self.loading = False                            # a load was asked for: its jump back is taken at once

    def new(self, frame, now):
        """Whether `frame` is a new one (the caller has read it and it differs from the last look)."""
        d = (frame - self.top) & 0xFFFF if self.top is not None else 1
        if d == 0:
            return False
        if d >= 0x8000:
            if not (self.loading and 0x10000 - d > self.DEEP) and now - self.at < self.LOST:
                return False
            self.loading = False
        self.top, self.at = frame, now
        return True


def run(folder, version, system="genesis", host=None, rom=None, level=100, practise=False, roms=None):
    """host: serve's RetroArch (a Popen): attached to by its pid, and the bot stops if it exits; rom: its ROM's file;
    roms: load_roms' list. Returns (ROM name, level) when the person asks for another ROM, None when stopped."""
    roms = roms or {}
    folder = Path(folder)
    sysm = system_for(system)
    if host is not None:
        sysm.target = host.pid

    def find():
        e = sysm.attach()
        if e is None and host is not None and host.poll() is not None:
            raise SystemExit(f"RetroArch exited (code {host.returncode})")
        return e

    cfg = (folder / "retroarch.cfg").read_text(encoding="utf-8")
    pad = NetPad(int(cfg_value(cfg, "network_remote_base_port", "55400")), sysm.pad)
    cmd = Command(int(cfg_value(cfg, "network_cmd_port", "55355")))
    log = NetLog(folder / "logs" / "retroarch.log")
    ports = Ports(cmd, person_first=sysm.name == "snes")
    # started while netplay runs: which port the bot holds, from the log so far (no moves made for old lines)
    lp = folder / "logs" / "retroarch.log"
    if lp.exists():
        for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
            low = line.lower()
            m = re.search(r"you have joined as player (\d+)", low)
            if m:
                ports.mine = int(m.group(1))
            elif "you have left the game" in low:
                ports.mine = None
            m = re.match(r"(.+) has joined as player (\d+)", line.split("] ", 2)[-1].strip())
            if m:
                ports.name, ports.person = m.group(1), int(m.group(2))
                ports.names.add(m.group(1))
        print(f"from the log so far: the bot holds player {ports.mine}, the person player {ports.person}", flush=True)
    emu = None
    while emu is None:
        emu = find()
        if emu is None:
            print(f"waiting for {EXE} with a game loaded ...", flush=True)
            time.sleep(3)
    live = sysm.live(emu)
    print(f"attached to {EXE} (pid {emu.pid}); {sysm.name}, {sysm.label(version)}. Ctrl+C stops.", flush=True)
    BL.log_session("start", sysm.label(version))
    bot, team, last_frame, waiting = None, None, None, None
    pace, back, newest, stepped, logged = [], [0], Newest(), 0, 0
    old_steps = os.environ.get("NHL94_NET_OLDSTEPS") == "1"     # a test's: the bot stepping at replayed frames too
    practice = None
    if practise:
        if sysm.name == "genesis" and no_flips(rom):
            practice = Practice(cmd)
        else:
            print("no practice: on this ROM A flips the puck (or it isn't NHL '94 Genesis)", flush=True)
    print(f"difficulty {level} of 100", flush=True)
    if practice:
        print("practice: the person holds A to save a moment, taps A to go back to it", flush=True)
    seen_a = [False, time.perf_counter()]
    said = ports.make_room()
    if said:
        print("  " + said, flush=True)
    try:
        while True:
            for line in log.new_lines():
                said = ports.feed(line)
                chat = ports.chat(line)
                if chat:
                    do = chat_command(chat[1], roms) if chat[0] == ports.name else None
                    here = do and do[0] == "rom" and Path(roms[do[1]]["file"]).resolve() == Path(rom or "").resolve()
                    if here and do[2] is not None:      # the ROM being played and a number: no restart, the game goes on
                        do = ("level", do[2])
                    if do and do[0] == "level":
                        level = do[1]
                        if bot is not None:
                            bot.set_level(level)
                        said = f"difficulty {level} of 100 from now on"
                    elif here:
                        said = f"{do[1]} is the ROM already: nothing changes"
                    elif do and not Path(roms[do[1]]["file"]).is_file():
                        said = f"{do[1]} isn't here (yet): nothing changes"
                    elif do:
                        print(f"  the person asks for {do[1]}   <- {line.split('] ', 2)[-1][:120]}", flush=True)
                        return do[1], level if do[2] is None else do[2]
                elif "netplay_cmd_reset from client" in line.lower():
                    # RetroArch's host refuses a client's reset and drops the client (2026-12-16, the user pressed
                    # reset). A person who resets wants a new game: the host resets it, for them to rejoin
                    cmd.send("RESET")
                    said = "the person asked for a reset: the host resets the game"
                print(("  " + said + "   <- " if said else "  log: ") + line.split("] ", 2)[-1][:120], flush=True)
            try:
                frame = sysm.frame(emu)
                if practice:                            # at every look: the counter stands still on some screens
                    who = ports.person if ports.person in (1, 2) else None
                    a = who is not None and bool(BL.byte(emu, 0xBEEF + 2 * (who - 1)) & BL.BITS["A"])
                    if DEBUG:                           # every change of A as it is seen, and how late the look was
                        look = time.perf_counter()
                        if a != seen_a[0] or look - seen_a[1] > 0.05:
                            print(f"A {'down' if a else 'up'} at {time.time():.3f}, {1000 * (look - seen_a[1]):.0f} ms after "
                                  f"the last look; blocked {practice.blocked}, screen {BL.byte(emu, 0xFFF7):02X}", flush=True)
                        seen_a[:] = [a, look]
                    did = practice.step(a, waiting is None and bot is not None, who, time.perf_counter())
                    if did:
                        print(f"practice: {did} (clock {BL.word(emu, 0xC468)})", flush=True)
                    if did == "load":
                        bot = None                      # a fresh start for the bot too: no plan from the other moment
                        pad.release()
                        newest.loading = True
                if frame == last_frame:
                    time.sleep(0.001)
                    continue
                # the host's pacing: new frames' spacing and the counter's steps back (its own rewinds), every 30 s (real)
                now = time.perf_counter()
                step = (frame - last_frame) & 0xFFFF if last_frame is not None else 1
                new = newest.new(frame, now)
                if new:
                    pace.append(now)
                if 0xFFFF - 50 < step:
                    back[0] += 1
                if pace and now - pace[0] > 30:
                    g = sorted(1000 * (b - a) for a, b in zip(pace, pace[1:]))
                    if g:
                        print(f"host pace: {len(pace) / (now - pace[0]):.1f} new frames a second, gap median "
                              f"{g[len(g) // 2]:.1f} ms, 95% under {g[-max(1, len(g) // 20)]:.1f} ms, longest {g[-1]:.0f} ms;"
                              f" its own rewinds {back[0]}, the bot's steps {stepped}", flush=True)
                    pace.clear()
                    back[0] = stepped = 0
                last_frame = frame
                if not new and not old_steps:
                    continue
                if FRAMELOG:
                    FRAMELOG.write(f"{time.time():.4f} {frame}\n")
                t = None
                if ports.mine in sysm.teams:
                    t = {1: 0, 2: 1}.get(sysm.team_word(emu, sysm.teams[ports.mine]))
                play = sysm.in_play(emu, live)
                reason = ("off its port" if ports.mine is None else f"controller {ports.mine} has no team" if t is None
                          else None if play else "not in play")
                if reason:
                    menu = getattr(sysm, "menu", None)
                    pad.hold(menu(emu, ports.mine, frame) if menu and not play else [])
                    if reason != waiting:
                        print(f"waiting: {reason}", flush=True)
                        waiting = reason
                    continue
                if waiting:
                    print("playing", flush=True)
                    waiting = None
                if bot is None or t != team:
                    team, bot = t, Leveled(sysm.bot(t, version), level)
                    print(f"the bot plays {'Home' if t == 0 else 'Away'} on controller {ports.mine}", flush=True)
                live.refresh()
                if not old_steps and sysm.frame(emu) != frame:      # the game moved on (or back) while it was read
                    newest.top = (frame - 1) & 0xFFFF               # still to come, or the next one
                    last_frame = None
                    continue
                buttons = bot.step(live)
                stepped += 1
                pad.hold(buttons)
                if DEBUG:
                    for x in getattr(bot, "log", [])[logged if logged <= len(bot.log) else 0:]:
                        print(f"bot {x}", flush=True)
                    logged = len(getattr(bot, "log", []))
                if DEBUG and frame % 60 == 0:               # do the presses arrive? (NHL94_NET_DEBUG=1)
                    print(f"frame {frame}: pressing {' '.join(buttons) or '-'}; the game's pads $BEEF {BL.byte(emu, 0xBEEF):02X}"
                          f" $BEF1 {BL.byte(emu, 0xBEF1):02X}", flush=True)
            except ConnectionError:
                # a core reset or reload (netplay, a new content) moves the game's memory, at any read: find it again
                pad.release()
                emu = None
                while emu is None:
                    time.sleep(0.5)
                    emu = find()
                live = sysm.live(emu)
                print("the game's memory moved (a reset): attached again", flush=True)
    except KeyboardInterrupt:
        print("stopped", flush=True)
    finally:
        pad.release()
        BL.log_session("stop", sysm.label(version))


BOT_CFG = {
    "netplay_public_announce": "false", "netplay_use_mitm_server": "false", "netplay_nat_traversal": "false",
    "netplay_ip_port": "55437", "netplay_nickname": "NHL94 Bot", "netplay_input_latency_frames_min": "0",
    "netplay_input_latency_frames_range": "0", "netplay_start_as_spectator": "false",
    "network_cmd_enable": "true", "network_cmd_port": "55365",
    "network_remote_enable": "true", "network_remote_base_port": "55410", "network_remote_enable_user_p1": "true",
    "audio_enable": "true", "audio_sync": "true", "audio_mute_enable": "true", "audio_volume": "-80.000000",
    "video_vsync": "false", "video_hard_sync": "false", "vrr_runloop_enable": "false", "video_fullscreen": "false",
    # paced at 60.4 frames a second, just above players' 60 Hz monitors (the user's: 60.27), by its sound: a host slower
    # than its player falls behind and the bot's inputs reach the player late (STUDY_NOTES "Netplay rewinds")
    "video_refresh_rate": "60.400000", "audio_max_timing_skew": "0.050000", "audio_rate_control": "true",
    "video_window_save_positions": "true", "video_windowed_position_width": "320",
    "video_windowed_position_height": "240", "video_windowed_position_x": "0", "video_windowed_position_y": "0",
    "menu_driver": "null", "pause_nonactive": "false", "config_save_on_exit": "false",
    "log_to_file": "true", "log_to_file_timestamp": "false", "log_verbosity": "true", "cheevos_enable": "false",
    "input_autodetect_enable": "false", "input_menu_toggle": "nul",
    "input_joypad_driver": "null", "input_player1_joypad_index": "15",
}
KEEP_BOUND = re.compile(r"input_(driver|joypad_driver|max_users|libretro_device|analog|sensitivity|axis_threshold|turbo|"
                        r"bind_|poll|menu_|keyboard_layout|autodetect|remap|overlay|auto_game_focus|nowinkey|block|"
                        r"button_axis|duty|rumble|hotkey_block|touch|small|quit_gamepad|device_|split|"
                        r"game_focus_toggle_mode|player\d+_(analog_dpad|mouse|joypad|device))")


def make_config(src, out, port=None):
    """The bot's retroarch.cfg from a RetroArch 1.17 one: BOT_CFG's settings, every keyboard key unbound, passwords and
    a custom relay server blanked."""
    s = Path(src).read_text(encoding="utf-8")

    def unbind(m):
        return m.group(0) if KEEP_BOUND.match(m.group(1)) else f'{m.group(1)} = "nul"'
    s = re.sub(r'^(input_[a-z0-9_]+?)(?<!_btn)(?<!_axis)(?<!_mbtn)(?<!_index)(?<!_type)(?<!_mode)(?<!_driver)'
               r' = "(?!nul")[^"]*"$', unbind, s, flags=re.M)
    sets = dict(BOT_CFG, **({"netplay_ip_port": str(port)} if port else {}))
    for k in ("netplay_password", "netplay_spectate_password", "netplay_custom_mitm_server",
              "cheevos_password", "cheevos_token"):
        sets[k] = ""
    for k, v in sets.items():
        if re.search(rf"^{k} = ", s, flags=re.M):
            s = re.sub(rf"^{k} = .*$", lambda m: f'{k} = "{v}"', s, flags=re.M)
        else:
            s += f'{k} = "{v}"\n'
    Path(out).write_text(s, encoding="utf-8", newline="\n")
    print(f"wrote {out}: netplay port {sets['netplay_ip_port']}, not announced, keyboard unbound, muted sound, vsync off")


def rewinds(exes, seconds):
    emus = {}
    for x in exes:
        e = GEN.attach(x)
        if e is None:
            print(f"{x}: no Genesis game found")
            return
        emus[x] = e
    seen = {x: [] for x in emus}
    last = dict.fromkeys(emus)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        for x, e in emus.items():
            v = e.word(0xB03E)
            if v != last[x]:
                seen[x].append((time.perf_counter() - t0, v))
                last[x] = v
    for x, L in seen.items():
        depth = {}
        for (_, a), (_, b) in zip(L, L[1:]):
            d = (a - b) & 0xFFFF
            if 0 < d < 50:                              # a step back (larger ones are the game resetting its counter)
                depth[d] = depth.get(d, 0) + 1
        n = sum(depth.values())
        print(f"{x}: {n} rewinds in {seconds} s ({n / seconds:.1f} a second); frames back: {dict(sorted(depth.items()))}")
    if len(emus) == 2:
        (xa, A), (xb, B) = seen.items()
        for t in (seconds * 0.25, seconds * 0.5, seconds * 0.75):
            fa = [v for s_, v in A if s_ <= t][-1]
            fb = [v for s_, v in B if s_ <= t][-1]
            print(f"at {t:.0f} s: {xa} is {((fa - fb + 0x8000) & 0xFFFF) - 0x8000} frames ahead of {xb}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    if sys.argv[1] == "serve":
        import subprocess
        from bot import DEFAULT_VERSION
        folder, exe, core, rom = sys.argv[2:6]
        version = int(sys.argv[6]) if len(sys.argv) > 6 else DEFAULT_VERSION
        system = "snes" if "snes9x" in Path(core).name.lower() else "genesis"
        level = clamp(os.environ.get("NHL94_NET_LEVEL", "100"))
        practise = os.environ.get("NHL94_NET_PRACTICE") == "1"
        roms = load_roms(os.environ.get("NHL94_NET_ROMS"))
        import signal
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # a kill (systemd, timeout) stops RetroArch too
        switched = False
        while True:
            (Path(folder) / "logs").mkdir(exist_ok=True)
            (Path(folder) / "logs" / "retroarch.log").write_text("")
            out = open(Path(folder) / "logs" / "stdout.log", "w")
            host = subprocess.Popen([exe, "-L", core, rom, "--host", "--config", str(Path(folder) / "retroarch.cfg"),
                                     "--verbose"], cwd=folder, stdout=out, stderr=subprocess.STDOUT)
            print(f"started RetroArch (pid {host.pid}): {Path(rom).name}", flush=True)
            began = time.monotonic()
            try:
                then = run(folder, version, system, host, rom, level, practise, roms)
            except SystemExit as e:
                # after a switch, systemd's restart would bring back the first ROM: start this one again here, unless
                # it stops at once
                if not switched or host.poll() is None or time.monotonic() - began < 20:
                    raise
                print(f"{e}: starting it again", flush=True)
                continue
            finally:
                if host.poll() is None:
                    host.terminate()
                    try:
                        host.wait(8)
                    except subprocess.TimeoutExpired:
                        host.kill()                         # our own child: its port must be free for the next one
                        host.wait()
                out.close()
            if then is None:
                return
            name, level = then
            rom, system, practise = roms[name]["file"], roms[name]["system"], roms[name].get("practice") is True
            core = str(Path(core).with_name(("snes9x" if system == "snes" else "genesis_plus_gx") + Path(core).name[
                Path(core).name.index("_libretro"):]))
            switched = True
            print(f"switching to {name}", flush=True)
    if sys.argv[1] == "config":
        make_config(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
        return
    if sys.argv[1] == "rewinds":
        args = sys.argv[2:]
        secs = int(args.pop()) if args and args[-1].isdigit() else 60
        rewinds(args, secs)
        return
    from bot import DEFAULT_VERSION
    run(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_VERSION,
        os.environ.get("NHL94_NET_SYSTEM", "genesis"), level=clamp(os.environ.get("NHL94_NET_LEVEL", "100")))


if __name__ == "__main__":
    main()
