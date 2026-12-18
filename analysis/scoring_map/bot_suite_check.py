"""The bots on a ROM suite (2026-12-16, for NOSE4Web's ROM suite for the online bot): one whole game of the scripted bot
from power-on on a ROM, recorded as the helper records people's games and converted, with the checks NOSE4Web asked
for. Genesis (.bin): bot.py's default version on pad 1; SNES (.smc / .sfc): snes_bot's default (SNES Bot 9) on pad 1,
any build (the SA-1 build's moved RAM laid back as the helper does). The matchup is cvc_record.teams_for(SEED).

Each frame in play (the clock running, no pause or screen): each team's skaters and goalies on the ice (Genesis:
position +$35 1-6 skaters, 0 the goalie, $FF off; SNES: position $0F43 signed, > 0 skaters, 0 the goalie, < 0 off),
logged whenever the counts change, with the shootout flag (Genesis gmode2 $C2FA bit 0; SNES shootoutmode $1D81).
Fights: Genesis fighting majors in the penalty summary ($C5DC: rules $26 / $28); SNES pflags bit $0400 rising (with
penalties Off nothing is listed). A hang: the clock, the screen and the period standing still for 3 minutes (real)
despite START taps, or 100,000 frames without the game's end (gsp 4).

CASE: `menu` (the ROM's own Game Setup, START through it; nothing set), `pen` (penalties On, except offsides on the
Genesis (OptPen $D056 = 2), On on the SNES ($34C4 = 2); line changes off on the Genesis), `fight` (pen, and Fighting
On: Genesis $FFF080 = 1 and every player's fighting rating +$74 held at 14, gen_fight_check --hot; SNES OptFights
$E708 = 0 where the build has it), `tie` (pen, and at 3 s left in the third period the score evened: overtime and a
shootout on builds that have one), `shootout` (tie, and the overtime's clock cut to 3 s at its start: a scoreless
overtime, so the shootout comes), SNES `fighters` / `fighters_off` (penalties On / the menu's, every skater's fighting
rating $1463 held at 14: McMarkis's 1 MB fights; `whistle` / `whistle_off` also pad 1's skater run into the nearest
opponent, checking, after every whistle); Genesis `somode` (Play Mode 4, the game's own Shootout mode from Game Setup), Genesis `psforce` (pen, and every
skater's breakaway flag (pflags3 +$64 bit 1) held on, so a foul that has a penalty shot (PenShotPenalties) gives one;
each penalty shot logged: BA_PS_flags $C2F2, team, skater and goalie SCnum, the score before and after).
In a shootout each attempt's shooter is logged (`so_attempts`: round, the puck's carriers by record, position and roster
place, and the skaters on the ice). 5-minute periods on the SNES are forced (clock held at 300 in periods 1-3, as
cvc_record does); on the Genesis 5-minute periods (Optperlen $D050 = 0) in pen / fight / tie, the ROM's own in menu.

Writes OUT/captures/<label>/ (the recording), OUT/matches/<label>.js and OUT/<label>.json (the checks).

python bot_suite_check.py ROM OUT CASE [SEED]
python bot_suite_check.py batch OUT ROM:CASE[:SEED] ...    (one process a game, in turn; gentle)"""
import gzip
import json
import os
import struct
import subprocess
import sys
import traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import lowload  # noqa: E402

FPS = 60
LIMIT = int(os.environ.get("NHL94_SUITE_LIMIT", 100000))   # frames a game may run
HANG = 3 * 60 * FPS


class Watch:
    """Counts on the ice, logged at each change; fights; hang detection."""

    def __init__(self):
        self.log, self.counts, self.fights, self.pens = [], Counter(), [], []
        self.last, self.frame = None, 0

    def see(self, frame, period, clock, counts, shootout):
        key = (shootout,) + counts
        self.counts["%s %d-%d skaters, goalies %d-%d" % ((("shootout" if shootout else "play"),) + counts)] += 1
        if key != self.last and len(self.log) < 600:
            self.log.append(dict(f=frame, period=period, clock=clock, shootout=shootout, skaters=counts[:2],
                                 goalies=counts[2:]))
        self.last = key


def so_log(info, rnd, team, car, sk, frame, goalies=None, goals=None):
    """A shootout attempt's shooter: per (round, shooting team), every puck carrier seen and the skaters on the ice
    (and on the Genesis the goalies in play and the shootout goals as it started and last seen)."""
    att = info.setdefault("so_attempts", [])
    if not att or (att[-1]["round"], att[-1]["team"]) != (rnd, team):
        if len(att) >= 120:
            return
        att.append(dict(round=rnd, team=team, f=frame, carriers=[], skaters=[], goalies=[], goals_at_start=goals))
    a = att[-1]
    a["goals_last"] = goals
    for x in goalies or []:
        if x not in a["goalies"] and len(a["goalies"]) < 6:
            a["goalies"].append(x)
    if car and car not in a["carriers"]:
        a["carriers"].append(car)
    for x in sk:
        if x not in a["skaters"] and len(a["skaters"]) < 12:
            a["skaters"].append(x)


def genesis_game(rom, case, seed, folder, fast, full, w):
    import gen_ot_check as G
    from bot import DEFAULT_VERSION, Bot
    from cvc_record import teams_for
    from emu import Emu
    from systems import genesis
    e = Emu(rom)
    G.to_setup(e, folder)
    opts = {k: e.w(a) for k, a in (("playmode", 0xD048), ("perlen", 0xD050), ("pen", 0xD056), ("lines", 0xD058),
                                    ("fight_F080", 0xF080))}
    h, a = teams_for(seed)
    e.setw(0xC330, h)
    e.setw(0xC332, a)
    if case in ("pen", "fight", "tie", "shootout", "psforce"):
        e.setw(0xD056, 2)
        e.setw(0xD058, 1)
        e.setw(0xD050, 0)                        # 5-minute periods (the fixed builds start at 10)
    if case == "fight":
        e.setw(0xF080, 1)
    if case == "somode":
        e.setw(0xD048, 4)                        # Shootout mode: no clock runs, so no into_play
    elif not G.into_play(e):
        return dict(error="never reached play", options=opts)
    e.setl(0xD066, (0x2545F491 * (seed + 1)) & 0xFFFFFFFF or 1)
    info = dict(options=opts, teams=[h, a], pad1_team=e.w(0xC328), first_clock=e.w(0xC468),
                in_play_options={k: e.w(a) for k, a in (("pen", 0xD056), ("lines", 0xD058), ("fight_F080", 0xF080))})
    bot = Bot(0 if e.w(0xC328) != 2 else 1, DEFAULT_VERSION)
    ram = memoryview(e.ram)
    frame, quiet, still, last, mark, evened, majors = 0, 0, 0, None, 0, False, 0
    R = lambda k: 0xB04A + 0x80 * k
    while frame < LIMIT:
        scr, c, gsp = e.b(0xFFF7), e.w(0xC468), e.w(0xC466)
        state = (scr, c, gsp, e.w(0xD578), e.w(0xD574), e.w(0xD576), e.w(0xB04A + 14 * 0x80), e.w(0xB04A + 14 * 0x80 + 0x14))
        # (the shootout's round and goals and the puck's place: the shootout runs with the clock and period still)
        still = still + 1 if (gsp, c) == last else 0
        mark = 0 if state != getattr(w, "state", None) else mark + 1
        w.state = state
        last = (gsp, c)
        if mark > HANG:
            info["hang"] = dict(f=frame, screen=scr, clock=c, period=gsp)
            break
        so = bool(e.b(0xC2FA) & 1) or bool(e.w(0xF082))       # gmode2 bit 0, the build's shootout flag
        if so:
            info.setdefault("shootout_first", dict(f=frame, period=gsp))
            info["shootout_last"] = frame
            info["shootout_goals"] = [e.w(0xD574), e.w(0xD576)]
            info["shootout_round"] = e.w(0xD578)
            if frame % 120 == 0 and frame - info["shootout_first"]["f"] < 120 * 60:
                e.screenshot(folder / f"so_{frame}.png")
            if frame % 10 == 0 and scr == 0:
                rec = e.b(R(14) + 0x61) if e.b(R(14) + 0x60) == 0 else None
                car = [rec, e.b(R(rec) + 0x35), e.b(R(rec) + 0x66)] if rec is not None and rec < 12 else None
                sk = [[k, e.b(R(k) + 0x35), e.b(R(k) + 0x66)] for k in range(12) if 1 <= e.b(R(k) + 0x35) <= 6]
                gl = [[k, e.b(R(k) + 0x66)] for k in range(12) if e.b(R(k) + 0x35) == 0 and e.b(R(k) + 0x66) != 0xFF]
                so_log(info, e.w(0xD578), e.w(0xD594), car, sk, frame, gl, [e.w(0xD574), e.w(0xD576)])
        elif case == "somode" and "shootout_first" in info:
            info.setdefault("so_off_f", frame)    # Shootout mode over (to the title): on 15 s (real), then stop
            if frame % 120 == 0:
                e.screenshot(folder / f"after_{frame}.png")
            if frame - info["so_off_f"] > 900:
                break
        if "so_off_f" in info and frame - info["so_off_f"] > 900:
            break                                # Shootout mode over: not on into another
        if gsp >= 4:                             # the game over, or a shootout after it: on until 15 s (real) quiet
            info.setdefault("over_f", frame)
            if frame - max(info["over_f"], info.get("shootout_last", 0)) > 900:
                break
            if case in ("tie", "shootout") and frame % 120 == 0:
                e.screenshot(folder / f"after_{frame}.png")
        elif "over_f" in info:                   # START went on into a new game
            info["new_game_f"] = frame
            break
        hold = []
        if so and scr == 0 and mark > 300:      # the shootout's menus ("Start Shootout") count as play: when nothing
            hold = [("START", "C", "A")[(mark // 300) % 3]] if mark % 120 < 4 else []   # moves, a press
        elif so and scr == 0:                    # the shootout: the bot shoots (no START, which would pause)
            quiet = 0
            if bot:
                try:
                    hold = bot.step(e)
                except Exception:
                    info["bot_error"] = dict(f=frame, trace=traceback.format_exc()[-1500:])
                    bot = None
        elif scr != 0:
            quiet += 1
            hold = ["START"] if quiet % 90 < 4 else []
        elif still > 500:
            hold = ["START"] if still % 120 < 4 else []
            quiet = 0
        else:
            quiet = 0
            if bot:
                try:
                    hold = bot.step(e)
                except Exception:
                    info["bot_error"] = dict(f=frame, trace=traceback.format_exc()[-1500:])
                    bot = None
        if case == "fight":
            for k in range(12):
                e.setb(R(k) + 0x74, 14)
        if case == "psforce":
            for k in range(12):
                if 1 <= e.b(R(k) + 0x35) <= 6:
                    e.setb(R(k) + 0x64, e.b(R(k) + 0x64) | 2)
            psf = e.w(0xC2F2)
            pss = info.setdefault("penalty_shots", [])
            if psf & 0x0400 and not getattr(w, "ps_on", False) and len(pss) < 40:
                sk_, gk_ = e.w(0xD406), e.w(0xD408)
                pss.append(dict(f=frame, period=gsp, clock=c, flags=psf, team=e.w(0xD404), skater=sk_, goalie=gk_,
                                skater_pos_roster=[e.b(R(sk_) + 0x35), e.b(R(sk_) + 0x66)] if sk_ < 12 else None,
                                goalie_pos_roster=[e.b(R(gk_) + 0x35), e.b(R(gk_) + 0x66)] if gk_ < 12 else None,
                                score_before=[e.w(0xC6DA), e.w(0xCA3E)]))
                e.screenshot(folder / f"ps_{frame}.png")
            if pss and getattr(w, "ps_on", False) and not psf & 0x0400:
                pss[-1].update(end_f=frame, score_after=[e.w(0xC6DA), e.w(0xCA3E)])
            if pss and psf & 0x0400 and frame - pss[-1]["f"] in (120, 300):
                e.screenshot(folder / f"ps_{frame}.png")
            w.ps_on = bool(psf & 0x0400)
        if case == "shootout" and gsp == 3:
            info["ot_first"] = max(c, info.get("ot_first", 0))   # the overtime's clock at its top (set again at the faceoff)
        if case == "shootout" and evened and not info.get("ot_cut") and gsp == 3 and scr == 0 and 3 < c < info.get("ot_first", 0) - 1:
            e.setw(0xC468, 3)                    # the overtime held scoreless: its clock cut to 3 s at its start
            info["ot_cut"] = dict(f=frame, clock=c)
        if case in ("tie", "shootout") and not evened and gsp == 2 and 0 < c <= 3 and scr == 0:
            hs, as_ = e.w(0xC6DA), e.w(0xCA3E)
            e.setw(0xC6DA, max(hs, as_))
            e.setw(0xCA3E, max(hs, as_))
            evened = True
            info["evened"] = dict(f=frame, before=[hs, as_])
        e.run(1, hold=hold)
        frame += 1
        ms = frame * 1000 // FPS
        fast.write(struct.pack("<q", ms) + b"".join(bytes(ram[s:s + k]) for s, k in genesis.BLOCKS))
        if frame % (10 * FPS) == 0:
            full.write(struct.pack("<q", ms) + bytes(ram[:genesis.RAM_SIZE]))
            lowload.breathe()
        if e.b(0xFFF7) == 0 and (still < 24 and e.w(0xC466) < 4 or so and frame % 30 == 0):   # every frame the clock runs
            pos = [e.b(R(k) + 0x35) for k in range(12)]
            sk = tuple(sum(1 <= pos[k] <= 6 for k in range(t * 6, t * 6 + 6)) for t in (0, 1))
            gk = tuple(sum(pos[k] == 0 for k in range(t * 6, t * 6 + 6)) for t in (0, 1))
            w.see(frame, e.w(0xC466), e.w(0xC468), sk + gk, so)
        n = e.w(0xC5DC) // 4
        while majors < min(n, 60):
            at = 0xC5DC + 2 + 4 * majors
            code = e.b(at + 2)
            w.pens.append(dict(f=frame, team=code >> 7, rule=code & 0x7F, roster=e.b(at + 3), period=e.w(0xC466),
                               clock=e.w(0xC468)))
            if code & 0x7F in (0x26, 0x28):
                w.fights.append(dict(f=frame, team=code >> 7, rule=code & 0x7F, roster=e.b(at + 3), period=e.w(0xC466)))
            majors += 1
    full.write(struct.pack("<q", frame * 1000 // FPS) + bytes(ram[:genesis.RAM_SIZE]))
    info.update(frames=frame, done=e.w(0xC466) >= 4, score=[e.w(0xC6DA), e.w(0xCA3E)], shots=[e.w(0xC6CE), e.w(0xCA32)],
                penalties=[e.w(0xC6CE + 6), e.w(0xCA32 + 6)], bot_version=DEFAULT_VERSION)
    return info, genesis


def snes_game(rom, case, seed, folder, fast, full, w):
    import menu_shots as M
    from cvc_record import teams_for
    from faceoff_fix_test import Snes
    from snes_60fps_cvc import CLOCK, CLOCKSTOP, CONT1TEAM, GOALS_P, GSP, OPTPEN, SEED, SHOTS_P, Mem
    from snes_bot import SnesBot
    from bot import SNES_VERSION
    from systems import snes
    SFLAGS, POS, PFLAGS, SHOOT = 0x15D8, 0x0F43, 0x1283, 0x1D81
    e = M.emulator(rom)
    m = Mem(e, rom)
    h, a = teams_for(seed)
    M.play(e, (f"w{1800 + 40 * (seed % 5)} DOWN w20" if m.sa1 else f"w{1500 + 40 * (seed % 5)} START w240 START w240 DOWN w20"), folder)
    for addr, team in ((0x1C98, h), (0x1C9A, a)):
        for _ in range(40):
            if m.w(addr) == team:
                break
            M.play(e, "RIGHT w20", folder)
        M.play(e, "DOWN w20", folder)
    opts = dict(pen=m.w(OPTPEN), fights_E708=m.w(0xE708) if m.sa1 else None, sa1=m.sa1)
    teams_set = (m.w(0x1C98), m.w(0x1C9A)) == (h, a)      # if not (a build whose menu the presses miss), the defaults
    if case in ("pen", "fight", "tie", "shootout", "fighters", "whistle"):
        m.setw(OPTPEN, 2)
    if case == "fight" and m.sa1:
        m.setw(0xE708, 0)
    M.play(e, "START w240 START w200 w2400", folder)
    for _ in range(12):
        c = m.w(CLOCK)
        e.run(240)
        if m.w(CLOCK) != c and m.w(CLOCKSTOP) == 0:
            break
        e.run(4, hold=["START"])
        e.run(60)
    if case in ("pen", "fight", "tie", "shootout", "fighters", "whistle"):
        m.setw(OPTPEN, 2)
    m.setw(SEED, (0x9E37 * (seed + 1)) & 0xFFFF or 1)
    m.setw(SEED + 2, (0x7F4A * (seed + 3)) & 0xFFFF or 1)
    team = 0 if m.w(CONT1TEAM) != 2 else 1
    info = dict(options=opts, teams=[h, a], teams_set=teams_set, pad1_team=m.w(CONT1TEAM), first_clock=m.w(CLOCK),
                in_play_options=dict(pen=m.w(OPTPEN), fights_E708=m.w(0xE708) if m.sa1 else None), bot_version=SNES_VERSION)
    bot = SnesBot(team, SNES_VERSION)
    ram = memoryview(e.ram)
    if m.sa1:
        class Overlay:
            def __getitem__(self, sl):
                sl = slice(sl.start or 0, sl.stop)
                out = bytearray(e.ram[sl])
                for lo, hi, to in Snes.MOVED:
                    x, y = max(lo, sl.start), min(hi, sl.stop)
                    if x < y:
                        out[x - sl.start:y - sl.start] = bytes(m.bw[to + x - lo:to + y - lo])
                return bytes(out)
        ram = Overlay()
    s16 = lambda v: v - 0x10000 if v & 0x8000 else v
    frame, stopped, still, mark, evened, fighting = 0, 0, 0, 0, False, set()
    open_calls = set()
    while frame < LIMIT:
        c, gsp, sf = m.w(CLOCK), m.w(GSP), m.w(SFLAGS)
        state = (c, gsp, sf & 0x0801, m.w(0x1D85), m.w(0x0D55 + 28), m.w(0x0DB7 + 28))   # + the shootout round, the puck
        mark = 0 if state != getattr(w, "state", None) else mark + 1
        w.state = state
        if mark > HANG:
            info["hang"] = dict(f=frame, clock=c, period=gsp, sflags=sf)
            break
        so = bool(m.w(SHOOT) & 0xFF)
        if so:
            info.setdefault("shootout_first", dict(f=frame, period=gsp))
            info["shootout_last"] = frame
            info["shootout_round"] = m.w(0x1D85)
            if frame % 120 == 0 and frame - info["shootout_first"]["f"] < 120 * 60:
                e.screenshot(folder / f"so_{frame}.png")
            if frame % 10 == 0 and not sf & 0x0801:
                rec = m.w(0x0AE7) & 0xFF
                car = [rec, s16(m.w(POS + 2 * rec)), m.w(0x12A3 + 2 * rec) & 0xFF] if rec < 12 else None
                sk = [[k, s16(m.w(POS + 2 * k)), m.w(0x12A3 + 2 * k) & 0xFF] for k in range(12) if s16(m.w(POS + 2 * k)) > 0]
                so_log(info, m.w(0x1D85), sk[0][0] // 6 if sk else None, car, sk, frame)   # the shooter's team
        if gsp >= 4:                             # the game over, or a shootout after it: on until 15 s (real) quiet
            info.setdefault("over_f", frame)
            if frame - max(info["over_f"], info.get("shootout_last", 0)) > 900:
                break
            if case in ("tie", "shootout") and frame % 120 == 0:
                e.screenshot(folder / f"after_{frame}.png")
        elif "over_f" in info:
            info["new_game_f"] = frame
            break
        play = not sf & 0x0801 and (m.w(CLOCKSTOP) == 0 or sf & 0x0100 or so)
        hold = []
        if so and mark > 300:                    # a shootout menu or wait: when nothing moves, a press
            play = False
            hold = [("START", "B", "A")[(mark // 300) % 3]] if mark % 120 < 4 else []
        if case.startswith("whistle") and m.w(CLOCKSTOP) and not sf & 0x0801 and gsp < 3:
            # after a whistle, NOSE4Web's way to a 1 MB fight: pad 1's skater run into the nearest opponent, checking
            from bot import dir_to, pad as gpad
            xy = lambda k: (s16(m.w(0x0D55 + 2 * k)), s16(m.w(0x0DB7 + 2 * k)))
            mine = range(6) if team == 0 else range(6, 12)
            me = next((k for k in mine if m.w(PFLAGS + 2 * k) & 8), None)
            them = [k for k in range(12) if k not in mine and s16(m.w(POS + 2 * k)) > 0]
            if me is not None and them:
                k = min(them, key=lambda k: (xy(k)[0] - xy(me)[0]) ** 2 + (xy(k)[1] - xy(me)[1]) ** 2)
                hold = gpad(dir_to(xy(k)[0] - xy(me)[0], xy(k)[1] - xy(me)[1])) + (["A"] if frame % 12 < 3 else [])
                info["whistle_runs"] = info.get("whistle_runs", 0) + 1
        if bot and play:
            try:
                hold = bot.step(m)
            except Exception:
                info["bot_error"] = dict(f=frame, trace=traceback.format_exc()[-1500:])
                bot = None
        if case == "shootout" and gsp == 3:
            info["ot_first"] = max(c, info.get("ot_first", 0))
        if case == "shootout" and evened and not info.get("ot_cut") and gsp == 3 and not m.w(CLOCKSTOP) and 3 < c < info.get("ot_first", 0) - 1:
            m.setw(CLOCK, 3)
            info["ot_cut"] = dict(f=frame, clock=c)
        if case in ("fighters", "fighters_off", "whistle", "whistle_off"):   # every skater's fighting rating ($1463)
            for k in range(12):                  # held at 14 (fight_time_check --fighters: McMarkis's 1 MB fights come
                m.setw(0x1463 + 2 * k, 14)       # from checks in play that knock a player down; 9 brought none)
        if case in ("tie", "shootout") and not evened and gsp == 2 and 0 < c <= 3 and not m.w(CLOCKSTOP):
            g = [sum(m.w(GOALS_P + 4 * p + 2 * t) for p in range(3)) for t in (0, 1)]
            lo = 0 if g[0] < g[1] else 1
            m.setw(GOALS_P + 8 + 2 * lo, m.w(GOALS_P + 8 + 2 * lo) + abs(g[0] - g[1]))
            m.setw(0x178E + 2 * lo, m.w(0x178E + 2 * lo) + abs(g[0] - g[1]))     # the team-stat goals the game ends on
            evened = True
            info["evened"] = dict(f=frame, before=g)
        e.run(1, hold=hold)
        frame += 1
        if m.w(CLOCK) > 300 and m.w(GSP) < 3:
            m.setw(CLOCK, 300)
        still = still + 1 if m.w(CLOCK) == c else 0
        if still >= 900 and not (so and not m.w(SFLAGS) & 0x0801):
            e.run(4, hold=["START"])
            still = 0
        ms = frame * 1000 // FPS
        fast.write(struct.pack("<q", ms) + b"".join(bytes(ram[s:s + k]) for s, k in snes.BLOCKS))
        if frame % (10 * FPS) == 0:
            full.write(struct.pack("<q", ms) + bytes(ram[:snes.RAM_SIZE]))
            lowload.breathe()
        if not m.w(SFLAGS) & 0x0801 and (not m.w(CLOCKSTOP) and m.w(GSP) < 4 or so and frame % 30 == 0):
            pos = [s16(m.w(POS + 2 * k)) for k in range(12)]
            sk = tuple(sum(pos[k] > 0 for k in range(t * 6, t * 6 + 6)) for t in (0, 1))
            gk = tuple(sum(pos[k] == 0 for k in range(t * 6, t * 6 + 6)) for t in (0, 1))
            w.see(frame, m.w(GSP), m.w(CLOCK), sk + gk, so)
        if frame % 2 == 0:                          # penalty calls: each new (slot, number, object) in $15DE's buffer
            seen = set()
            for slot in range(0, 64, 2):
                pair = m.w(0x15DE + slot)
                code, obj = pair & 0xFF, (pair >> 8) & 0x7F
                if code and obj < 12:
                    seen.add((slot, code, obj))
                    if (slot, code, obj) not in open_calls:
                        w.pens.append(dict(f=frame, team=0 if obj < 6 else 1, rule=code, obj=obj, period=m.w(GSP),
                                           clock=m.w(CLOCK)))
            open_calls = seen
        now = {k for k in range(12) if m.w(PFLAGS + 2 * k) & 0x0400}
        for k in now - fighting:
            w.fights.append(dict(f=frame, team=0 if k < 6 else 1, obj=k, period=m.w(GSP), clock=m.w(CLOCK)))
        fighting = now
    per = lambda base, t: sum(m.w(base + 4 * p + 2 * t) for p in range(4))
    info.update(frames=frame, done=m.w(GSP) >= 4, score=[per(GOALS_P, t) for t in (0, 1)],
                shots=[per(SHOTS_P, t) for t in (0, 1)])
    return info, snes


def one(rom, out, case, seed):
    system = "genesis" if rom.lower().endswith((".bin", ".md", ".gen")) else "snes"
    label = f"{Path(rom).stem}_{case}_{seed}"
    folder = out / "captures" / label
    folder.mkdir(parents=True, exist_ok=True)
    w = Watch()
    with gzip.open(folder / "fast.bin.gz", "wb", compresslevel=3) as fast, \
            gzip.open(folder / "full.bin.gz", "wb", compresslevel=3) as full:
        got = (genesis_game if system == "genesis" else snes_game)(rom, case, seed, folder, fast, full, w)
    if isinstance(got, dict):
        info, mod = got, None
    else:
        info, mod = got
        (folder / "capture.json").write_text(json.dumps({"blocks": [list(b) for b in mod.BLOCKS],
                                                         "recorded_by": "bot_suite_check", "system": mod.NAME}))
    info.update(rom=Path(rom).name, system=system, case=case, seed=seed, label=label,
                on_ice=dict(w.counts.most_common()), changes=w.log, fights=w.fights, penalties=w.pens)
    n = next((k for k in (1, 2, 3) if f"{k}v{k}" in Path(rom).name), 5)     # the build's skaters
    info["over"] = [c for c in w.log if any(s_ > n and g for s_, g in zip(c["skaters"], c["goalies"]))]
    (out / f"{label}.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({"label": label, "folder": str(folder) if mod else None}))


def summarise(out, label, rom):
    """The converted match against the game's own counts."""
    info = json.loads((out / f"{label}.json").read_text())
    js = out / "matches" / f"{label}.js"
    if js.exists():
        text = js.read_text(encoding="utf-8")
        d = json.loads(text[text.index("{"):text.rstrip().rstrip(";").rindex("}") + 1])
        goals = Counter(g.get("team") for g in d.get("goals", []))
        info["converted"] = dict(goals=[goals.get(0, 0) + goals.get("home", 0), goals.get(1, 0) + goals.get("away", 0)],
                                 goal_teams=sorted({str(g.get("team")) for g in d.get("goals", [])}),
                                 last_score=d["samples"][-1].get("score") if d.get("samples") else None,
                                 last_shots=d["samples"][-1].get("shots") if d.get("samples") else None,
                                 penalties=dict(Counter(str(p.get("type") or p.get("name") or p.get("rule"))
                                                        for p in d.get("penalties", []))),
                                 fights=len(d.get("fights", []) or []),
                                 shots_counted=[sum(1 for s in d.get("shotList", []) if s.get("counted") and s.get("team") == t)
                                                for t in (0, 1)])
    (out / f"{label}.json").write_text(json.dumps(info, indent=1))
    return info


def batch(out, jobs):
    lowload.gentle()
    (out / "matches").mkdir(parents=True, exist_ok=True)
    for job in jobs:
        parts = job.rsplit(":", 2)
        if len(parts) == 3 and parts[2].isdigit():
            rom, case, seed = parts[0], parts[1], int(parts[2])
        else:
            rom, case = job.rsplit(":", 1)
            seed = 0
        r = subprocess.run([sys.executable, __file__, rom, str(out), case, str(seed)], capture_output=True, text=True,
                           cwd=str(HERE))
        lines = [x for x in r.stdout.splitlines() if x.startswith("{")]
        res = json.loads(lines[-1]) if lines else {"job": job, "error": r.stderr[-800:]}
        print(json.dumps(res), flush=True)
        if res.get("folder"):
            c = subprocess.run([sys.executable, str(ROOT / "tools" / "export_match.py"), res["folder"], "--rom", rom,
                                "--out", str(out / "matches")], capture_output=True, text=True)
            print("  converted:", (c.stdout.strip().splitlines() or [c.stderr[-400:]])[-1], flush=True)
            info = summarise(out, res["label"], rom)
            print("  ", json.dumps({k: info.get(k) for k in ("done", "frames", "score", "shots", "hang", "bot_error",
                                                             "converted", "fights", "on_ice")})[:1500], flush=True)
        lowload.breathe()


if __name__ == "__main__":
    if sys.argv[1] == "batch":
        batch(Path(sys.argv[2]), sys.argv[3:])
    else:
        lowload.gentle()
        one(sys.argv[1], Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
