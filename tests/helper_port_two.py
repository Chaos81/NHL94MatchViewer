"""Test of the helper with Port Two (tools/systems/chaos.py) that needs no Port Two, recording or ROM: a stand-in for
the app serves a made-up Genesis game over the same WebSocket messages, as a spectator's app, a replay and so on, and
what the helper records is compared with what was sent. About two minutes; nothing is converted. Exit code 1 if a check
fails.

python tests/helper_port_two.py
python tests/helper_port_two.py captures/<name> ROM.bin    the same with a Genesis recording in place of the made-up game"""
import base64
import gzip
import hashlib
import json
import os
import re
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(tempfile.mkdtemp(prefix="nhl94_port_two_"))
free = socket.socket()
free.bind(("127.0.0.1", 0))
PORT = free.getsockname()[1]
free.close()
os.environ.update(NHL94_HOME=str(HOME), NHL94_CHAOS_PORT=str(PORT))
for sub in ("matches", "captures", "sprites", "roms", "shared", "sounds"):
    (HOME / sub).mkdir()
sys.path.insert(0, str(ROOT / "tools"))
import nhl94_helper as H  # noqa: E402
from systems import chaos, genesis, snes  # noqa: E402

retroarch = None                                # the stand-in for RetroArch, where a check has one
genesis.attach = lambda: retroarch if retroarch and not retroarch.closed else None     # a real one stays out of it
snes.attach = lambda: None
failed = 0


def check(ok, what):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", what, flush=True)


# ------------------------------------------------------------------------------------------------------- the game
def made_up_game(seconds=70, differs_at=None):
    """Work RAM, host order, for every frame of the first period's first `seconds` game seconds (24 frames each), with
    a "puck" that moves every frame. differs_at: from that frame on it is somewhere else. Ten-minute periods, as in
    some ROMs: 290 on the clock isn't the opening faceoff."""
    frames = []
    for i in range(seconds * 24):
        ram = bytearray(0x10000)
        struct.pack_into("<H", ram, genesis.CLOCK, 600 - i // 24)
        ram[genesis.HOME_TEAM_ID ^ 1], ram[genesis.AWAY_TEAM_ID ^ 1] = 1, 2
        struct.pack_into("<H", ram, 0xB800, i * 7 + (1 if differs_at is not None and i >= differs_at else 0) & 0xFFFF)
        frames.append(bytes(ram))
    return frames


def recorded_game(folder, seconds=100):
    """The same from the start of a recording of the helper's."""
    blocks = json.loads((folder / "capture.json").read_text())["blocks"]
    data, size, frames = gzip.decompress((folder / "fast.bin.gz").read_bytes()), 8 + sum(n for _, n in blocks), []
    for i in range(min(len(data) // size, seconds * 24)):
        ram, at = bytearray(0x10000), i * size + 8
        for start, length in blocks:
            ram[start:start + length] = data[at:at + length]
            at += length
        frames.append(bytes(ram))
    return frames


def menus(n=30):
    ram = bytearray(0x10000)
    ram[genesis.SCREEN ^ 1] = 15
    return [bytes(ram)] * n


if len(sys.argv) > 2:
    GAME, ROM = recorded_game(Path(sys.argv[1])), Path(sys.argv[2]).read_bytes()
    OTHER = [bytes(f[:0xB800]) + bytes([f[0xB800] ^ 1]) + f[0xB801:] if i >= 400 else f for i, f in enumerate(GAME)]
else:
    GAME, OTHER = made_up_game(), made_up_game(differs_at=400)
    rom = bytearray(0x100000)
    rom[0x100:0x104] = b"SEGA"
    struct.pack_into(">II", rom, 0x1A0, 0, len(rom) - 1)
    struct.pack_into(">28I", rom, genesis.TEAM_TABLE, *range(0x1000, 0x1000 + 28 * 0x400, 0x400))   # what tells NHL '94 (is_nhl94)
    ROM = bytes(rom)


# ------------------------------------------------------------------------------------------------ the app's stand-in
class App:
    """Answers one connection at a time as docs/ram-api.md of Port Two says, and sends the whole game, then its end,
    as soon as it is subscribed to."""

    def __init__(self, frames, mode, skip=(), first=0, then=(), **info):
        """frames: the first session's, numbered from `first` (above 0, the rest went unseen), without the ones in
        `skip`; then: the next session's. info: more for the app's info message; what is in `late` comes after the
        frames, and what is in `next` with the next session. stay: no end, the app stays open, paused at the last
        frame. pause: (frame, function): the function is called before that frame is sent."""
        self.stay, self.pause = info.pop("stay", False), info.pop("pause", None)
        self.first, self.late, self.next = first, info.pop("late", None), info.pop("next", {})
        self.frames, self.then, self.skip = [chaos.swap(f) for f in frames], [chaos.swap(f) for f in then], set(skip)
        self.info = {"type": "info", "id": 0, "frame": 0, "api": 1, "app": "Port Two", "version": "test", "system": "Genesis",
                     "rom": "made up.bin", "crc": "00000000", "mode": mode, "readable": mode != "play", "session": 1,
                     "ended": False, "fps": 59.9227, "ramSize": 0x10000, "romSize": len(ROM), "bwramSize": 0,
                     "play_desync": False, "desync_frame": -1, "played_at": None,
                     "start_reason": "start" if mode == "watch" else None, "last_desync": None, **info}
        self.sending = threading.Lock()
        self.asked = []                                       # every message the helper sent
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", PORT))
        self.server.listen(4)
        self.sock = None
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            while True:
                self.sock, _ = self.server.accept()
                try:
                    self.serve()
                except (ConnectionError, OSError):
                    pass
        except OSError:
            pass                                              # closed

    def take(self, n):
        out = b""
        while len(out) < n:
            part = self.sock.recv(n - len(out))
            if not part:
                raise ConnectionError
            out += part
        return out

    def send(self, message):
        data = message if isinstance(message, bytes) else json.dumps(message).encode()
        head = bytes([0x82 if isinstance(message, bytes) else 0x81])
        n = len(data)
        head += bytes([n]) if n < 126 else b"\x7e" + struct.pack(">H", n) if n < 65536 else b"\x7f" + struct.pack(">Q", n)
        with self.sending:
            self.sock.sendall(head + data)

    def serve(self):
        head = b""
        while b"\r\n\r\n" not in head:
            head += self.take(1)
        key = re.search(rb"Sec-WebSocket-Key: (\S+)", head)[1]
        accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        self.sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "
                          + accept + b"\r\n\r\n")
        self.send(self.info)
        while True:
            op, n = self.take(2)
            n &= 127
            if n == 126:
                n = struct.unpack(">H", self.take(2))[0]
            mask, data = self.take(4), self.take(n)
            if op & 15 == 1:
                self.answer(json.loads(bytes(c ^ mask[i & 3] for i, c in enumerate(data))))

    def answer(self, m):
        self.asked.append(m)
        ranges = [(r, int(a, 16), int(n, 16)) for r, a, n in re.findall(r"(\w+):(\w+)\+(\w+)", m.get("ranges", ""))]
        if m["cmd"] == "read":
            region, a, n = ranges[0]
            data = (ROM if region == "rom" else self.frames[-1])[a:a + n]
            self.send({"type": "data", "id": m["id"], "session": 1, "frame": 0, "data": data.hex()})
        elif m["cmd"] == "subscribe":
            self.send({"type": "subscribed", "id": m["id"], "size": sum(n for _, _, n in ranges)})
            if self.info["readable"]:                         # in a thread: reads are answered meanwhile
                threading.Thread(target=self.send_game, args=(m, ranges), daemon=True).start()

    def send_game(self, m, ranges):
        try:
            for i, f in enumerate(self.frames):
                if self.pause and i == self.pause[0]:
                    self.pause[1]()
                if i not in self.skip:
                    self.send(b"RAM1" + struct.pack("<III", m["id"], 1, self.first + i) + b"".join(f[a:a + n] for _, a, n in ranges))
            if self.late:
                self.info.update(self.late)
                self.send(self.info)
            if self.then:
                self.info.update(session=2, play_desync=False, desync_frame=-1, **self.next)
                self.send(self.info)
                for i, f in enumerate(self.then):
                    self.send(b"RAM1" + struct.pack("<III", m["id"], 2, i) + b"".join(f[a:a + n] for _, a, n in ranges))
            if self.stay:                                     # whoever connects again finds it at the last frame
                self.first, self.frames, self.pause = self.first + len(self.frames), self.frames[-1:] * 400, None
            else:
                self.send({**self.info, "ended": True})
        except OSError:
            pass                                              # closed

    def close(self):
        self.server.close()
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()


class RetroArch:
    """What the helper asks of RetroArch: the memory as it is now. At the menus first, then the game (GAME) as time passes."""
    system = genesis.NAME

    def __init__(self, menus_s, game=None):
        self.game, self.other = game or GAME, False            # other: another ROM was loaded into it
        self.start, self.closed = time.perf_counter() + menus_s, False

    def read(self, offset, size):
        if self.closed:
            return None
        i = int((time.perf_counter() - self.start) * 24)
        return (menus(1)[0] if i < 0 else self.game[min(i, len(self.game) - 1)])[offset:offset + size]

    def same_game(self):
        return not self.other

    def dump_rom(self):
        return None, ["00000000", "00000000"]


# ------------------------------------------------------------------------------------------------------- the checks
# (the limit is 1 s, where about 0.25 is expected, for a busy computer)
def longest_attach(calls=3):
    """The longest that looking for a game held its caller up, in seconds."""
    longest = 0
    for _ in range(calls):
        t = time.perf_counter()
        H.systems.attach()
        longest = max(longest, time.perf_counter() - t)
    return longest


t = longest_attach()
check(t < 1, f"no Port Two: RetroArch's turn comes again after {t:.2f} s at most")
silent = socket.socket()
silent.bind(("127.0.0.1", PORT))
silent.listen(4)
t = longest_attach()
check(t < 1, f"a program that never answers on its port: {t:.2f} s")
silent.close()
if chaos.search:
    chaos.search.join(10)

done = []


def keep(rec, why):
    """In place of the conversion: what was recorded."""
    data, size = gzip.decompress((rec.folder / "fast.bin.gz").read_bytes()), rec.record_size
    done.append((json.loads((rec.folder / "capture.json").read_text()), [data[i + 8:i + size] for i in range(0, len(data), size)]))


H.convert = keep
threading.Thread(target=H.watch, daemon=True).start()


def play(frames, mode, recordings=1, seconds=20, **about):
    """(capture.json, samples) of what the helper makes of it, or (None, None), and the app's stand-in. With more
    recordings expected: the list of them."""
    done.clear()
    app = App(frames, mode, **about)
    end = time.time() + seconds
    while len(done) < recordings and time.time() < end:
        time.sleep(0.05)
    app.close()
    return list(done) if recordings > 1 else (*(done[0] if done else (None, None)), app)


def samples_of(frames):
    """What should be recorded: the blocks of every frame that differs from the one before, after the first (the
    helper starts a recording on seeing it)."""
    out = []
    for f in frames[1:]:
        s = b"".join(f[a:a + n] for a, n in genesis.BLOCKS)
        if not out or s != out[-1]:
            out.append(s)
    return out


watched, samples, app = play(menus() + GAME, "watch", played_at="2026-12-19T23:30:00Z")
check(samples == samples_of(GAME), f"a spectator's game: every frame recorded as it was sent ({len(samples or [])} samples)")
check(watched and watched.get("played_at", "")[:18] == "2026-12-19T23:30:0", f"dated when it was played ({watched and watched.get('played_at')})")
check(watched and "unreliable" not in watched, "nothing wrong with it")
check(watched and watched.get("source") == {"emulator": "Port Two", "version": "test", "mode": "watch"}, "marked as Port Two, with its version")
check(bool(watched and watched.get("match_id")), f"it has a match ID ({watched and watched.get('match_id')})")
check({m["cmd"] for m in app.asked} <= {"info", "read", "subscribe", "unsubscribe"}, "nothing but reading was asked for")
replay, again, _ = play(menus() + GAME, "replay")
check(bool(replay) and again == samples and replay["source"]["mode"] == "replay", "its replay: the same samples")
check(bool(replay and watched) and replay.get("match_id") == watched.get("match_id"), "and the same match ID")
check(bool(replay) and "played_at" not in replay, "one that doesn't say when it was played: nothing made up")
other, _, _ = play(menus() + OTHER, "replay")
check(bool(other and watched and other.get("match_id")) and other["match_id"] != watched["match_id"], "another match has another ID")
late, _, _ = play(GAME[200:], "watch", first=200)
check(bool(late) and "match_id" not in late, "a recording from part-way through has none")
gaps, _, _ = play(menus() + GAME, "watch", skip=range(300, 310))
check(bool(gaps) and "match_id" not in gaps, "nor one with frames missing")

n = len(menus() + GAME)
bad, _, _ = play(menus() + GAME, "replay", late={"play_desync": True, "desync_frame": 960})
check(bool(bad) and "stopped matching" in bad.get("unreliable", ""), f"a replay that stops matching: {bad and bad.get('unreliable')}")
good, _, _ = play(menus() + GAME, "replay", late={"play_desync": True, "desync_frame": n + 500})
check(bool(good) and "unreliable" not in good, "one that did so only after this game: this game is fine")
half = len(GAME) // 2
both, all_samples, _ = play(menus() + GAME[:half], "watch", then=GAME[half:], late={"play_desync": True, "desync_frame": half},
                            next={"start_reason": "resync", "last_desync": {"session": 1, "frame": half}})
check(bool(both) and all_samples == samples and bool(both.get("unreliable")), "a resync: one recording with all of the game, marked unreliable")
together, all_samples, _ = play(menus() + GAME[:half], "watch", then=GAME[half:],
                                next={"start_reason": "resync", "last_desync": {"session": 1, "frame": half}})
check(bool(together) and all_samples == samples and "no longer matched" in together.get("unreliable", ""),
      f"the desync told of only with the resync: marked all the same ({together and together.get('unreliable')})")
unheard, _, _ = play(menus() + GAME[:half], "watch", then=GAME[half:],
                     next={"start_reason": "resync", "last_desync": {"session": 1, "frame": -1}})
check(bool(unheard) and bool(unheard.get("unreliable")), "a resync after a desync at an unknown frame: marked")
apart = play(menus() + GAME, "watch", recordings=2, then=menus() + OTHER,
             next={"start_reason": "start", "last_desync": {"session": 1, "frame": len(GAME) - 60}})
check(len(apart) == 2 and bool(apart[0][0].get("unreliable")) and "unreliable" not in apart[1][0],
      "a desync told of with a restart: the first recording marked, not the second")
early, _, _ = play(menus() + GAME, "watch", played_at="2026-12-19T23:30:00Z", late={"played_at": "2026-12-19T23:20:00Z"})
check(bool(early) and early.get("played_at", "")[:18] == "2026-12-19T23:20:0", f"a start time that moves earlier: the latest counts ({early and early.get('played_at')})")
state, _, _ = play(menus() + GAME[:half], "watch", then=GAME[half:], next={"start_reason": "state"})
check(bool(state) and "save state" in state.get("unreliable", ""), "a state loaded from the same moment: one recording, marked")
alone, all_samples, _ = play(menus() + GAME[:half], "watch", then=GAME[half:], played_at="2026-12-19T23:30:00Z",
                             next={"start_reason": None, "mode": "local", "played_at": None})
check(bool(alone) and all_samples == samples and "unreliable" not in alone and alone.get("played_at", "")[:10] == "2026-12-19" and alone["played_at"][11:16] == "23:30",
      "netplay ends and its host plays on: one recording, nothing wrong with it, dated by the match")
two = play(menus() + GAME, "watch", recordings=2, then=menus() + OTHER)
check(len(two) == 2 and "unreliable" not in two[0][0] and two[0][0].get("match_id") == watched["match_id"]
      and two[1][0].get("match_id") == (other or {}).get("match_id"), "a player joins and the game restarts: two recordings, each with its own ID")
loaded = play(menus() + GAME[:half], "watch", recordings=2, then=GAME[:half], next={"start_reason": "state"})
check(len(loaded) == 2 and "match_id" not in loaded[1][0], "a state loaded from earlier in the game: two recordings, no ID for the second")


def beside(frames, what, recordings=0):
    """With Port Two left open at the last of these frames (`recordings` made by then), a game started in RetroArch:
    what is recorded."""
    global retroarch
    done.clear()
    app = App(frames, "watch", stay=True)
    end = time.time() + 20
    while not (chaos.last and chaos.last.frame and chaos.last.frame[2] == len(frames) - 1
               and len(done) == recordings) and time.time() < end:
        time.sleep(0.05)
    before = recordings
    retroarch = RetroArch(3)
    time.sleep(2.5)
    check(chaos.last is not None and len(done) == before, f"{what}, RetroArch at its menus: Port Two is kept")
    time.sleep(3.5)                                           # its game has been on for 3 s
    rec, let_go = H.status.game, chaos.feed is None
    retroarch.closed = True
    while len(done) == before and time.time() < end:
        time.sleep(0.05)
    got = done[before] if len(done) > before else (None, [])
    top = struct.unpack_from("<H", got[1][0], 0x1000 + genesis.CLOCK - 0xC400)[0] if got[1] else 0
    check(bool(got[0]) and "source" not in got[0] and bool(rec) and let_go, f"{what}: a game started in RetroArch is recorded")
    check(top >= struct.unpack_from("<H", GAME[24], genesis.CLOCK)[0], f"{what}: from its first second (the clock at {top})")
    retroarch = None
    time.sleep(2.5)
    check(chaos.last is not None, f"{what}: and with RetroArch closed, Port Two is found again")
    check(len(done) == before + 1, f"{what}: and nothing is recorded twice")
    app.close()
    time.sleep(0.5)


def final():
    """The end of a game: the third period's last seconds, 1-0, and the final horn."""
    frames = []
    for i in range(24 * 20):
        ram = bytearray(GAME[i % len(GAME)])
        struct.pack_into("<H", ram, genesis.CLOCK, max(0, 10 - i // 24))
        struct.pack_into("<H", ram, genesis.PERIOD, 2 if i < 24 * 9 else 3)
        struct.pack_into("<H", ram, genesis.HOME_SCORE, 1)
        struct.pack_into("<H", ram, genesis.AWAY_SCORE, 0)
        frames.append(bytes(ram))
    return frames


beside(menus(), "Port Two at its menus")
beside(menus() + final(), "Port Two after a final horn", recordings=1)


def retroarch_starts():
    global retroarch
    while H.status.state != "recording":                      # the frames so far are read first
        time.sleep(0.05)
    retroarch = RetroArch(0)
    time.sleep(5)


def other_way(what, recordings, at_menus_s, game=None):
    """With RetroArch left open and idle (`recordings` made by then), a game in Port Two: it is recorded in full, and
    nothing more afterwards."""
    global retroarch
    done.clear()
    retroarch = RetroArch(at_menus_s, game)
    end = time.time() + 30
    while len(done) < recordings and time.time() < end:
        time.sleep(0.05)
    time.sleep(3)
    check(len(done) == recordings, f"{what}: idle")
    app = App(menus() + GAME, "watch")
    while len(done) <= recordings and time.time() < end:
        time.sleep(0.05)
    got = done[recordings] if len(done) > recordings else ({}, [])
    check("source" in got[0] and got[1] == samples and got[0].get("match_id") == watched["match_id"],
          f"{what}: a game in Port Two is recorded, every frame of it, with its match ID")
    time.sleep(5)
    check(len(done) == recordings + 1, f"{what}: and nothing twice")
    app.close()
    retroarch.closed, retroarch = True, None
    time.sleep(2.5)


other_way("RetroArch at its menus", 0, 1000)
other_way("RetroArch after a final horn", 1, 1, final()[24 * 7:])
done.clear()
retroarch = RetroArch(1, final()[24 * 7:])
H.status.set("waiting", say=False)
while H.status.state != "recording":                          # one game at a time: Port Two's comes after it
    time.sleep(0.05)
time.sleep(0.5)                                               # (a look for it under way has ended)
app = App(menus() + final(), "watch", stay=True)
time.sleep(20)
check(sorted("source" in d[0] for d in done) == [False, True], f"both left at a final score: each game recorded once ({len(done)} recordings)")
app.close()
retroarch.closed, retroarch = True, None
time.sleep(2.5)
done.clear()
retroarch = RetroArch(0)
while H.status.state != "recording":
    time.sleep(0.05)
app = App(menus() + GAME, "watch", stay=True)
time.sleep(5)
check(not done and chaos.feed is None and H.status.state == "recording", "a game being recorded in RetroArch: Port Two is left alone")
app.close()
retroarch.closed, retroarch = True, None
time.sleep(2.5)

done.clear()
app = App(menus(), "watch", stay=True)
while not (chaos.last and chaos.last.frame):
    time.sleep(0.05)
connected, retroarch = chaos.feed, RetroArch(3)
time.sleep(2.5)                                               # found at its menus
retroarch.other = True
time.sleep(4)
check(not done and chaos.feed is connected and H.status.state != "recording", "another game loaded into RetroArch: Port Two is kept")
app.close()
retroarch.closed, retroarch = True, None
time.sleep(2.5)

kept, all_samples, _ = play(menus() + GAME, "watch", pause=(len(GAME) // 2, retroarch_starts))
check(bool(kept) and all_samples == samples and "source" in kept, "a game paused while it is recorded: RetroArch doesn't cut it short")
retroarch.closed, retroarch = True, None
time.sleep(1)
nhl94, ROM = ROM, ROM[:genesis.TEAM_TABLE] + bytes(4 * 28) + ROM[genesis.TEAM_TABLE + 4 * 28:]
none, _, _ = play(menus() + GAME, "watch", seconds=5, rom="another.bin", crc="11111111")
check(none is None, "another Genesis game is not recorded")
ROM = nhl94
none, _, _ = play(GAME, "play", seconds=5)
check(none is None, "a netplay player's game is not recorded")

shutil.rmtree(HOME, ignore_errors=True)
print(f"{failed} failed" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
