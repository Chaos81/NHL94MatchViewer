"""NHL '94 in Port Two, an emulator that offers its memory to other
programs on the same computer: no reading another program's memory, so it works on Windows, macOS and Linux alike.

The app must have Options > Companion apps turned on. It then listens on ws://127.0.0.1:8095 (or the next free port up
to 8099; NHL94_CHAOS_PORT names another) and sends the memory asked for after every frame. Read-only: nothing sent to
it can change the game. It can be read while playing alone, watching a replay and watching netplay (Watch), but not
while playing netplay: a player's game runs ahead on guessed inputs and corrects itself. Record such a game afterwards
from its replay.

Where RetroArch is sampled, this is a queue of whole frames: `advance()` moves on to the next one, every read until the
next call is from that frame, and `game_time()` is the emulated time, so a recording has every frame at its exact time
even when the app runs many at once (a spectator catching up with a game in progress).

Genesis: the same core as RetroArch's (Genesis Plus GX); the bytes arrive in the console's order and are swapped here to
the host order the rest of the tools read. SNES: Snes9x, plain bytes; an SA-1 cartridge's BW-RAM is a region of its own.

python tools/systems/chaos.py    finds the game and prints what it is doing, for 10 seconds"""
import base64
import collections
import datetime
import json
import os
import socket
import struct
import sys
import threading
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from systems import genesis, snes  # noqa: E402

PORTS = [int(os.environ["NHL94_CHAOS_PORT"])] if os.environ.get("NHL94_CHAOS_PORT") else list(range(8095, 8100))
QUEUE_MAX = 96 * 1024 * 1024     # frames waiting to be read, in bytes: past this the oldest go
READ_MAX = 0x10000               # the most one `read` request returns
BANK = 0x10000
WAIT_S = 0.05                    # advance() waits this long for a frame (none come while the game is paused)
ANSWER_S = 5.0
# Made-up addresses for raw(), far apart: this game's memory has no addresses in another program
BASE_OF = {"ram": 1 << 32, "rom": 2 << 32, "bwram": 3 << 32}
END = object()                   # in the queue: the game before it is gone (closed, another ROM, a replay's end)
CHECK_FRAMES = 120               # the app checks this often that a replay, or the other side of netplay, still matches
SYSTEM_OF = {"Genesis": genesis.NAME, "SNES": snes.NAME}


def swap(data):
    """The two bytes of each 16-bit word exchanged."""
    out = bytearray(len(data))
    out[0::2], out[1::2] = data[1::2], data[0::2]
    return bytes(out)


def wanted(system, bwram):
    """What to be sent every frame: (region, address, length), addresses and lengths even. Everything a View reads, so
    a sample never mixes two frames."""
    if system == genesis.NAME:
        return [("ram", a, n) for a, n in genesis.BLOCKS] + [
            ("ram", genesis.SCREEN & ~1, 2), ("ram", genesis.SO_FLAG & ~1, 2), ("ram", genesis.SO_GOALS, 0x24)]
    return [("ram", a, n) for a, n in snes.BLOCKS] + (
        [("bwram", to, hi - lo) for lo, hi, to in snes.SA1_MOVED] if bwram else [])


class Connection:
    """A WebSocket to the app, just enough of one: short masked text out, whole messages in."""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=0.3)
        try:
            self.sock.settimeout(ANSWER_S)
            key = base64.b64encode(os.urandom(16)).decode()
            self.sock.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            self.buffer = b""
            while b"\r\n\r\n" not in self.buffer:
                self.more()
                if len(self.buffer) > 65536:
                    raise ConnectionError("not the app")
            head, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
            if b" 101 " not in head.split(b"\r\n", 1)[0] + b" ":
                raise ConnectionError("not the app")
            self.sock.settimeout(None)
        except BaseException:
            self.sock.close()
            raise

    def more(self):
        data = self.sock.recv(1 << 18)
        if not data:
            raise ConnectionError("the app closed the connection")
        self.buffer += data

    def take(self, n):
        if len(self.buffer) < n:
            parts, have = [self.buffer], len(self.buffer)
            while have < n:
                data = self.sock.recv(1 << 18)
                if not data:
                    raise ConnectionError("the app closed the connection")
                parts.append(data)
                have += len(data)
            self.buffer = b"".join(parts)
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out

    def receive(self):
        """(opcode, message)."""
        a, b = self.take(2)
        n = b & 127
        if n == 126:
            n = struct.unpack(">H", self.take(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self.take(8))[0]
        return a & 15, self.take(n)

    def send(self, message):
        data = json.dumps(message, separators=(",", ":")).encode()
        mask = os.urandom(4)
        head = bytes([0x81, 0x80 | len(data)]) if len(data) < 126 else b"\x81\xfe" + struct.pack(">H", len(data))
        self.sock.sendall(head + mask + bytes(c ^ mask[i & 3] for i, c in enumerate(data)))

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)   # wakes the thread waiting in recv
        except OSError:
            pass
        self.sock.close()


class Feed:
    """The connection and what came over it. It stays connected from game to game, and asks for a game's memory as soon
    as it is told of one, so the frames a spectator's app runs while catching up are all here by the time the helper
    looks."""

    def __init__(self, port):
        self.conn = Connection(port)
        self.port, self.info, self.closed = port, None, False
        self.queue, self.queued, self.dropped = collections.deque(), 0, 0
        self.sessions = {}                                   # the latest info of each session: frames wait in the queue
        self.desyncs = {}                                    # the sessions known to have come apart: the failed check's
        self.ready = threading.Condition()                   # frame, or -1 if that isn't known
        self.answers, self.next_id, self.sub, self.subs, self.ranges = {}, 100, 0, 0, {}
        self.sending = threading.Lock()
        threading.Thread(target=self.run, daemon=True).start()

    def ask(self, message):
        with self.sending:
            self.conn.send(message)

    def run(self):
        try:
            while True:
                op, data = self.conn.receive()
                if op == 2 and data[:4] == b"RAM1":
                    sub, session, frame = struct.unpack_from("<III", data, 4)
                    with self.ready:
                        if sub != self.sub:
                            continue                         # asked for before the game changed
                        self.queue.append((sub, session, frame, data))
                        self.queued += len(data)
                        while self.queued > QUEUE_MAX:       # nobody is reading
                            self.drop_first()
                            self.dropped += 1
                        self.ready.notify_all()
                elif op == 1:
                    m = json.loads(data)
                    if m.get("type") == "info":
                        self.told(m)
                    elif m.get("id") in self.answers:
                        with self.ready:
                            self.answers[m["id"]] = m
                            self.ready.notify_all()
                elif op == 8:
                    break
        except (OSError, ValueError, struct.error):
            pass
        with self.ready:
            self.closed = True
            self.queue.append(END)
            self.ready.notify_all()
        self.conn.close()

    def drop_first(self):
        first = self.queue.popleft()
        if first is not END:
            self.queued -= len(first[3])

    def told(self, info):
        """The game, or what can be done with it, changed."""
        game = lambda i: i and (i["system"], i["crc"], i["bwramSize"] if "bwramSize" in i else 0)
        with self.ready:
            old, self.info = self.info, info
            self.sessions[info["session"]] = info
            if info.get("desync_frame", -1) >= 0:
                self.desyncs[info["session"]] = info["desync_frame"]
            # Told of it only once the next session is on: the resync can come in the same breath as the desync
            last = info.get("last_desync")
            if last and self.desyncs.get(last["session"], -1) < 0:
                self.desyncs[last["session"]] = last["frame"]
            for kept in self.sessions, self.desyncs:
                while len(kept) > 50:
                    del kept[min(kept)]
            if old and (game(old) != game(info) or old["readable"] and not info["readable"] or info.get("ended") and not old.get("ended")):
                self.queue.append(END)
            subscribe = not old or game(old) != game(info)
            system = SYSTEM_OF.get(info["system"])
            if subscribe:
                before = self.sub
                self.subs += 1 if system else 0
                self.sub = self.subs if system else 0              # 0: nothing asked for
                ranges = wanted(system, info.get("bwramSize", 0)) if system else []
                at, table = 16, []
                for region, address, length in ranges:
                    table.append((region, address, length, at))
                    at += length
                if system:
                    self.ranges[self.sub] = table
            self.ready.notify_all()
        if subscribe:
            if before:
                self.ask({"cmd": "unsubscribe", "id": before})
            if system:
                self.ask({"cmd": "subscribe", "id": self.sub, "ranges": " ".join(f"{r}:{a:X}+{n:X}" for r, a, n, _ in table)})

    def read(self, region, pieces):
        """Memory as it is now: the bytes of each (address, length), or None. Asked for all at once."""
        ids = []
        with self.ready:
            for _ in pieces:
                self.next_id += 1
                self.answers[self.next_id] = None
                ids.append(self.next_id)
        try:
            for i, (address, length) in zip(ids, pieces):
                self.ask({"cmd": "read", "id": i, "ranges": f"{region}:{address:X}+{length:X}"})
            with self.ready:
                self.ready.wait_for(lambda: self.closed or all(self.answers[i] for i in ids), ANSWER_S)
                got = [self.answers[i] for i in ids]
        except OSError:
            return None
        finally:
            with self.ready:
                for i in ids:
                    self.answers.pop(i, None)
        if any(not g or g.get("type") != "data" for g in got):
            return None
        return b"".join(bytes.fromhex(g["data"]) for g in got)

    def span(self, region, address, length):
        return self.read(region, [(a, min(READ_MAX, address + length - a)) for a in range(address, address + length, READ_MAX)])

    def close(self):
        self.conn.close()


class Game:
    """One game in the app: what process.Attached is for a game in RetroArch (raw, read, word, ram, rom, close)."""
    program = "Port Two"
    pid = None

    def __init__(self, feed, system):
        self.feed, self.name, self.system = feed, feed.info["rom"], system
        self.swapped = system == genesis.NAME
        self.fps = feed.info["fps"] or 60.0
        self.sizes = {"ram": feed.info["ramSize"], "rom": feed.info["romSize"], "bwram": feed.info.get("bwramSize", 0)}
        self.frame, self.clock, self.banks, self.gone, self.lost = None, 1000.0, {}, False, 0
        # Every frame seen since the menus (the helper's look() says so then): a game that begins now is recorded from
        # its opening faceoff, whatever its periods' length
        self.unbroken = False
        self.ram, self.rom, self.bwram = BASE_OF["ram"], BASE_OF["rom"], BASE_OF["bwram"] if self.sizes["bwram"] else None
        data = feed.span("rom", 0, self.sizes["rom"])
        if data is None:
            raise ConnectionError("the cartridge could not be read")
        self.cartridge = swap(data) if self.swapped else data

    def advance(self):
        """On to the next frame, waiting a moment for one; the same frame again if none comes (the game is paused).
        ConnectionError once the game is gone and its last frame has been read."""
        feed = self.feed
        with feed.ready:
            if not self.gone and not feed.queue:
                feed.ready.wait(WAIT_S)
            if self.gone or (feed.queue and feed.queue[0] is END):
                if not self.gone:
                    feed.queue.popleft()
                self.gone = True
                raise ConnectionError("the game ended in Port Two")
            self.banks = {}
            if not feed.queue:
                return
            old, self.frame = self.frame, feed.queue[0]
            feed.drop_first()
        sub, session, frame, data = self.frame
        if old and (session != old[1] or frame > old[2] + 1):
            self.unbroken = False
        if old:                                               # a new session (a reset, a loaded state) counts from 0 again
            steps = frame - old[2] if session == old[1] else 1
            self.clock += max(1, steps) / self.fps
            self.lost += max(0, steps - 1)                    # this computer couldn't keep up
        self.ranges = feed.ranges[sub]
        if self.swapped:
            self.frame = (sub, session, frame, data[:16] + swap(data[16:]))

    @property
    def session(self):
        """Changes when the game starts over (a reset, a player joining netplay) or carries on from a save state (one
        loaded, a resync after a desync)."""
        return self.frame[1] if self.frame else None

    @property
    def session_info(self):
        return self.feed.sessions.get(self.session) or self.feed.info

    @property
    def source(self):
        """Where a recording comes from, for its capture.json."""
        info = self.session_info
        return {"emulator": self.program, "version": info.get("version"), "mode": info["mode"]}

    def played_at(self, session, frame):
        """When a frame was played, in UTC: from the replay or the netplay session, or now for a game played here.
        None for a replay that doesn't say."""
        info = self.feed.sessions.get(session) or self.feed.info    # the latest: for a netplay session it can still change
        if info.get("played_at"):
            start = datetime.datetime.strptime(info["played_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
            return start + datetime.timedelta(seconds=frame / self.fps)
        return datetime.datetime.now(datetime.timezone.utc) if info["mode"] == "local" else None

    def desynced(self, session, frame):
        """Whether what was read of a session, up to this frame, may not be the game that was played: a replay that
        stopped matching its recording, or netplay sides that differ."""
        at = self.feed.desyncs.get(session)
        return at is not None and (at < 0 or frame > at - CHECK_FRAMES)

    @property
    def start_reason(self):
        """How the session began: "start", "state" (from a save state) or "resync" (after a desync) in netplay, else
        None. The first versions with this interface don't say: "resync", the one that matters."""
        return self.session_info.get("start_reason", "resync" if self.source["mode"] == "watch" else None)

    def game_time(self):
        """Seconds of emulated time, up to this frame."""
        return self.clock

    def memory(self, region, address, size):
        if self.frame:
            for r, start, length, at in self.ranges:
                if r == region and start <= address and address + size <= start + length:
                    at += address - start
                    return self.frame[3][at:at + size]
        # Not sent every frame (the rolls, the whole-memory copies): as it is now, kept until the next frame
        if address < 0 or address + size > self.sizes[region]:
            return None
        out = b""
        for bank in range(address // BANK, (address + size - 1) // BANK + 1):
            key = region, bank
            if key not in self.banks:
                data = self.feed.span(region, bank * BANK, min(BANK, self.sizes[region] - bank * BANK))
                if data is None:
                    return None
                self.banks[key] = swap(data) if self.swapped else data
            out += self.banks[key][max(0, address - bank * BANK):address + size - bank * BANK]
        return out

    def raw(self, address, size):
        region = {v: k for k, v in BASE_OF.items()}.get(address >> 32 << 32)
        if not region:
            return None
        offset = address & 0xFFFFFFFF
        if region == "rom":                                   # past its end: 0, as in RetroArch
            data = self.cartridge[offset:offset + size]
            return data + bytes(size - len(data))
        return self.memory(region, offset, size)

    def read(self, offset, size):
        return self.memory("ram", offset, size)

    def word(self, offset):
        data = self.read(offset, 2)
        return struct.unpack("<H", data)[0] if data else None

    def alive(self):
        return not self.gone and not self.feed.closed

    def close(self):
        """Nothing to close: the connection is kept for the next game."""


class GenesisEmulator(Game, genesis.Emulator):
    """genesis.Emulator's byte, rom_fingerprint and dump_rom over this game's memory."""


class SnesEmulator(snes.Emulator):
    program = "Port Two"

    def __init__(self, game):
        super().__init__(game)
        self.name, self.advance, self.game_time, self.played_at = game.name, game.advance, game.game_time, game.played_at
        self.desynced = game.desynced

    @property
    def gone(self):
        return self.p.gone

    @property
    def lost(self):
        return self.p.lost

    @property
    def frame(self):
        return self.p.frame

    @property
    def session(self):
        return self.p.session

    @property
    def source(self):
        return self.p.source

    @property
    def start_reason(self):
        return self.p.start_reason

    @property
    def unbroken(self):
        return self.p.unbroken

    @unbroken.setter
    def unbroken(self, value):
        self.p.unbroken = value


feed = None
last = None                     # the game attached: again, if asked while it is still there
refused = None                  # (feed, rom, crc) of a loaded game that isn't NHL '94: not read again every time
search, found = None, []        # the thread looking for a game, and what it found
asked = 0.0                     # when attach() was last called: the thread stops once nobody asks any more
left, leaving = False, threading.Lock()     # leave() was called while the thread was at it: it lets go itself


def find_feed():
    global feed
    if feed and not feed.closed:
        return feed
    feed = None
    for port in PORTS:
        try:
            feed = Feed(port)
        except (OSError, ValueError):
            continue
        with feed.ready:
            feed.ready.wait_for(lambda: feed.info or feed.closed, 1.0)
        if feed.info:
            return feed
        feed.close()
        feed = None
    return None


def attach(wait=0.25):
    """The game running in Port Two, or None. The looking is done by a thread of its own, and waited for this long at
    most: where nothing listens on a port Windows takes its time to say so, and RetroArch, which is looked for
    between two calls, must not be found later for it. What the thread finds after that is the next call's answer."""
    global search, asked, left
    if left and search and search.is_alive():
        return None
    asked = time.monotonic()
    if left:
        search, left = None, False
    if not search:
        search = threading.Thread(target=look, daemon=True)
        search.start()
    search.join(wait)
    if search.is_alive():
        return None
    search = None
    emu = found.pop() if found else None
    return emu if emu and not emu.gone else None


def look():
    emu = look_for_game()
    with leaving:
        if left:
            close_feed()
        else:
            found.append(emu)


def look_for_game():
    global last, refused
    # Looked for all the time, not only when asked (the helper asks every 2 s): a spectator's app catches up with a
    # game within seconds of being started, and only what it runs once it is connected to is seen
    f = find_feed()
    while not f:
        time.sleep(0.1)
        if time.monotonic() - asked >= 3:                     # nobody asks any more, or leave() was called
            break
        f = find_feed()
    if not f:
        last = None
        return None
    if last and last.p_feed is f and not last.gone and last.alive_now():
        return last
    last = None
    with f.ready:
        while END in f.queue:                                # games that came and went unseen
            f.drop_first()
        info = f.info
    system = SYSTEM_OF.get(info["system"])
    if not system or not info["readable"] or info.get("ended") or refused == (f, info["rom"], info["crc"]):
        return None
    try:
        game = (GenesisEmulator if system == genesis.NAME else Game)(f, system)
    except ConnectionError:
        return None
    if system == snes.NAME:
        head = game.raw(game.rom + 0x7FC0, 0x40)
        if b"NHL" not in head[:21]:
            refused = f, info["rom"], info["crc"]
            return None
        if head[0x15] != 0x23:                                # only an SA-1 cartridge has BW-RAM to copy from
            game.bwram = None
        game.big = head[0x17] >= 11
        emu = SnesEmulator(game)
    else:
        if game.raw(game.rom + 0x100, 4) != b"ESAG" or not genesis.is_nhl94(game.raw, game.rom):
            refused = f, info["rom"], info["crc"]
            return None
        emu = game
    emu.p_feed, emu.alive_now = f, game.alive
    last = emu
    return emu


def pending(emu):
    """Whether frames wait to be read (advance() has one at once)."""
    return bool(emu.p_feed.queue)


def leave():
    """Done with the app for now, for a game in RetroArch: the connection is closed, so its frames don't pile up unread
    and none from long ago are recorded as a game later. attach() connects again."""
    global asked, left
    with leaving:
        looking = search and search.is_alive() and not found
        found.clear()
        if looking:
            left, asked = True, float("-inf")
        else:
            close_feed()


def close_feed():
    global feed, last
    if feed:
        feed.close()
    feed = last = None


def waiting():
    """Why a game in the app can't be read, for the helper's status line, or None."""
    info = feed.info if feed and not feed.closed else None
    if info and info["mode"] == "play":
        return "Port Two is in a netplay game, which can't be read while playing: play its replay afterwards to record it"
    if info and info.get("ended"):
        return "The replay has ended"
    return None


def main():
    emu = attach(30)
    if not emu:
        print(waiting() or "Port Two with NHL '94 loaded and Options > Companion apps turned on was not found")
        return
    view_of = genesis.View if emu.system == genesis.NAME else snes.View
    print(f"{emu.system}: {emu.name}, cartridge {emu.rom_fingerprint()}")
    start, n, first = time.time(), 0, None
    while time.time() - start < 10:
        try:
            emu.advance()
            view = view_of(emu)
        except ConnectionError as e:
            print(e)
            return
        first = first or emu.game_time()
        n += 1
        if n % 120 == 1:
            print(f"  screen {view.screen:02X} teams {view.teams} {view.describe()} live {view.live}", flush=True)
    print(f"{n} reads and {emu.game_time() - first:.1f} s of the game in 10 s")


if __name__ == "__main__":
    main()
