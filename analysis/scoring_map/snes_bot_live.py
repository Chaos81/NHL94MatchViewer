"""The SNES bot (snes_bot.py: SNES Bot 5) playing in RetroArch against a person (2026-12-11, the user: games against
the bot to find where an expert beats it). bot_live.py's way on the SNES: the game's memory is read as the helper reads
it (read-only, tools/systems/snes.py; SA-1 builds too), and controller 2 is played by key presses sent to RetroArch
while it has the focus: no driver, nothing written to the emulator. Each new frame (FrameCount $0764 moves) the bot
gets work RAM $0000-$1FFF, as on the web page (play_bot), and the keys bound to port 2 are pressed or released to
match. Out of play (a menu, pause, a replay, the clock stopped before a faceoff is set, the break between periods:
play_bot's inPlaySnes) every key is let go. Ctrl+C stops it and lets every key go.

Setup (once, in RetroArch): Settings > Input > Port 2 Controls, the keypad: D-pad Up 8, Down 5, Left 4, Right 6, and
the RetroPad's Y keypad 7, B keypad 9, A keypad 0 (the same keys as bot_live.py's Genesis set-up: the SNES's Y / B / A
are the RetroPad's own). On the game's Player Select screen put controller 2's star under the bot's team yourself
(keypad 4 / 6 move it): this script never writes to the game.

python snes_bot_live.py watch   read only: print what the bot would press, every half second (no keys sent)
python snes_bot_live.py test    press each key for a moment and check controller 2's word ($0778) answers (in a game,
                                play running; it moves pad 2's skater a little)
python snes_bot_live.py play    the bot plays controller 2

Sessions are logged as bot_live.py's (bot_live_sessions.jsonl, version NAME, now "SNES 8"), so the helper's recordings of these
games are marked as the bot's and left out of people's analyses."""
import sys
import time
from pathlib import Path

import bot_live as BL

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from systems import snes as SNES  # noqa: E402

FRAME, PERIOD, CLOCK, CLOCKSTOP, SFLAGS, GMODE, CONT2TEAM, PAD2 = 0x0764, 0x1630, 0x1632, 0x15D6, 0x15D8, 0x15D4, 0x1C86, 0x0778
BLOCK = 0x2000
NAME = "SNES 8"
KEYS = {"UP": 0x48, "DOWN": 0x4C, "LEFT": 0x4B, "RIGHT": 0x4D, "Y": 0x47, "B": 0x49, "A": 0x52}
BITS = {"UP": 0x0800, "DOWN": 0x0400, "LEFT": 0x0200, "RIGHT": 0x0100, "A": 0x0080, "B": 0x8000, "Y": 0x4000}   # the pad word


class Keys(BL.Keys):
    def hold(self, buttons):
        want = {b for b in buttons if b in KEYS} if self.focused() else set()
        BL.send([KEYS[b] for b in self.down - want], up=True)
        BL.send([KEYS[b] for b in want - self.down], up=False)
        self.down = want

    def release(self):
        BL.send([KEYS[b] for b in self.down], up=True)
        self.down = set()


class Live:
    """snes_view's reads (w at SNES work-RAM addresses) over one frame's copy of $0000-$1FFF."""

    def __init__(self, emu):
        self.emu, self.block = emu, bytes(BLOCK)

    def refresh(self):
        b = self.emu.read(0, BLOCK)
        if b is None:
            raise ConnectionError("RetroArch went away")
        self.block = b

    def w(self, a):
        if not 0 <= a < BLOCK - 1:
            raise KeyError(f"${a:04X} is outside the block read")
        return self.block[a] | self.block[a + 1] << 8


RUN = {"period": -1, "clock": -1, "ran": False}


def in_play(live):
    """play_bot's inPlaySnes: not paused or a replay, not another game's highlight, the clock not at 0, the period's
    clock has run or its first faceoff is set up, and no presses with the clock stopped before a faceoff."""
    period, clock, sf = live.w(PERIOD), live.w(CLOCK), live.w(SFLAGS)
    if period != RUN["period"]:
        RUN.update(period=period, clock=clock, ran=False)
    elif clock != RUN["clock"]:
        if clock < RUN["clock"] and RUN["clock"] != 0:
            RUN["ran"] = True
        RUN["clock"] = clock
    if sf & 0x0801 or clock == 0 or period >= 4:
        return False
    if live.w(GMODE) & 0x0010:
        return False
    if sf & 0x0100:
        RUN["ran"] = True
    if live.w(CLOCKSTOP) and not sf & 0x0100:
        return False
    return RUN["ran"]


def attach():
    emu = SNES.attach()
    while emu is None:
        print("waiting for RetroArch with a SNES game loaded ...", flush=True)
        time.sleep(3)
        emu = SNES.attach()
    return emu


def run(mode):
    if mode == "play":
        BL.log_session("start", NAME)
    try:
        _run(mode)
    finally:
        if mode == "play":
            BL.log_session("stop", NAME)


def _run(mode):
    from snes_bot import SnesBot
    emu = attach()
    live, keys = Live(emu), Keys(emu.pid)
    BL.winmm.timeBeginPeriod(1)
    print(f"attached to RetroArch (pid {emu.pid}); mode {mode}, {NAME.replace(' ', ' Bot ')}. Ctrl+C stops.", flush=True)
    bot, team, last_frame, last_print, waiting, logs = None, None, None, 0.0, None, []
    steps, late, t_step = 0, 0, 0.0
    try:
        while True:
            frame = emu.word(FRAME)
            if frame is None:
                raise ConnectionError("RetroArch went away")
            if frame == last_frame:
                time.sleep(0.001)
                continue
            if last_frame is not None and (frame - last_frame) & 0xFFFF > 1:
                late += 1                                   # a frame went by unseen
            last_frame = frame
            live.refresh()
            t = {1: 0, 2: 1}.get(live.w(CONT2TEAM))
            play = in_play(live)
            reason = None if play and t is not None else ("controller 2 has no team" if t is None else "not in play")
            if reason:
                keys.release()
                if reason != waiting:
                    print(f"waiting: {reason}", flush=True)
                    waiting = reason
                continue
            if waiting:
                print("playing", flush=True)
                waiting = None
            if bot is None or t != team:
                if bot is not None:
                    logs.append({"team": team, "log": bot.log})
                team, bot = t, SnesBot(t)
                print(f"the bot plays {'Home' if t == 0 else 'Away'} on controller 2", flush=True)
            t0 = time.perf_counter()
            buttons = bot.step(live)
            t_step += time.perf_counter() - t0
            steps += 1
            if mode == "play":
                keys.hold(buttons)
            elif time.time() - last_print > 0.5:
                last_print = time.time()
                print(f"frame {frame:5}: phase {bot.phase:6} would press {' '.join(buttons) or '-'}", flush=True)
    except KeyboardInterrupt:
        print("stopped", flush=True)
    finally:
        keys.release()
        BL.winmm.timeEndPeriod(1)
        if steps:
            print(f"{steps} frames played, {late} seen late; {1000 * t_step / steps:.2f} ms a decision", flush=True)
        if mode == "play" and bot is not None:
            logs.append({"team": team, "log": bot.log})
        if mode == "play" and logs:
            import json
            from datetime import datetime
            d = BL.SESSIONS.parent / "bot_live_logs"
            d.mkdir(parents=True, exist_ok=True)
            f = d / f"{datetime.now():%Y-%m-%d_%H%M}_snes4.json"
            f.write_text(json.dumps(logs), encoding="utf-8")
            print(f"the bot's log: {f}", flush=True)


def test():
    """Each key held about a third of a second while RetroArch has the focus; controller 2's word must show it."""
    emu = attach()
    keys = Keys(emu.pid)
    print("Click into RetroArch (a game on the ice, play running) within 5 seconds ...", flush=True)
    time.sleep(5)
    ok = True
    try:
        for name in ("UP", "DOWN", "LEFT", "RIGHT", "Y", "B", "A"):
            if not keys.focused():
                print("RetroArch doesn't have the focus: test stopped (no keys sent)")
                return
            keys.hold([name])
            seen, end = False, time.time() + 0.35
            while time.time() < end:
                pad = emu.word(PAD2)
                if pad is not None and pad & BITS[name]:
                    seen = True
                time.sleep(0.005)
            keys.release()
            time.sleep(0.3)
            print(f"  {name:5} keypad scan ${KEYS[name]:02X}: {'seen on controller 2' if seen else 'NOT seen'}", flush=True)
            ok &= seen
    finally:
        keys.release()
    print("all keys work" if ok else "check the Port 2 bindings in RetroArch (this script's docstring)")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "watch"
    if mode == "test":
        test()
    elif mode in ("watch", "play"):
        run(mode)
    else:
        print(__doc__)
