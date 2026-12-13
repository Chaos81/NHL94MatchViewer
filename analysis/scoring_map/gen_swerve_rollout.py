"""The side-to-side move against the bot's goalie (2026-12-13, the user: skating across with the puck a short
distance from the goal, he scores easily once past the goalie, flipping into the open net; top people cut it off by
sliding the goalie across early, at the risk of a shot slipped in at the near post).

The attacker is a script on Away's pad (Sweep: to a spot off the middle on his own side, straight across, a tap of C
with the pad across and at the net once past the goalie), in the ATTACKS' shapes; the bot's own swerve (WISE114) scored
0 of 38 on its goalie in a first try and is no test. GENS Bot BASE plays itself; at each moment where Away's carrier
comes in 60-130 from the goal line, the game is kept in memory and played on WINDOW frames on SEEDS seed words for every attack and
every one of Home's VARIANTS. Counted: goals against, the move's shot taken and scored, whether Home's person was its goalie then.
States stay in memory; a line per moment goes to RUN/swerve_rollout.jsonl.

  python gen_swerve_rollout.py play RUN GAMES [FIRST]     (gentle mode; a second process: its own RUN and FIRST)
  python gen_swerve_rollout.py report RUN [RUN ...]

NHL94_SWERVE_VARIANTS / NHL94_SWERVE_ATTACKS: names separated by ; (default: all)."""
import json
import math
import os
import sys

import bot
import gen_def_rollout as D
from bot import Bot
from bot_run import C2PLAYER, CONT2TEAM, MAX_FRAMES, RETAIL, SCORE
from emu import Emu
from lowload import breathe, gentle
from paths import RUNS, WORK

BASE = D.BASE
WINDOW, SEEDS, COOL = 260, 3, 120
R = D.R
SWERVE = dict(bot.WISE114["swerve"])
ATTACKS = {    # the scripted move: to a spot "side" off the middle and "out" from the goal line on his own side, then
               # straight across; C (a tap, held "hold" frames, the pad across and at the net) once "past" the goalie
    "30 out, 8 past": {"out": 30, "past": 8},
    "30 out, 16 past": {"out": 30, "past": 16},
    "45 out, 8 past": {"out": 45, "past": 8},
    "45 out, 16 past": {"out": 45, "past": 16},
    "20 out, 12 past": {"out": 20, "past": 12},
}
SIDE, HOLD, FAR, ALONE = 45, 3, 34, 70      # ALONE: no Home skater within this of the carrier at the moment


class Sweep:
    """The user's side-to-side move on Away's pad; the bot's own play before the puck is his and after the shot."""

    def __init__(self, away, out, past):
        self.away, self.out, self.past = away, out, past
        self.phase, self.t, self.dir, self.shot = "go", 0, 0, None
        self.log = away.log

    def step(self, e):
        P, owner = self.away.read(e)
        me = next((k for k in range(6, 12) if P[k]["flags"] & 8), None)
        if self.phase == "done" or me is None or owner != me:
            if self.phase in ("across", "shoot"):
                self.phase = "done"                   # the puck lost on the way: the bot's play from here
            return self.away.step(e)
        self.away.frame += 1
        m = P[me]
        gk = next((k for k in range(6) if P[k]["pos"] == 0), None)
        ny = bot.NET_Y if (P[gk]["y"] if gk is not None else m["y"]) > 0 else -bot.NET_Y
        inw = 1 if ny > 0 else -1
        if self.phase == "go":
            if not self.dir:
                self.dir = -1 if m["x"] >= 0 else 1      # across, away from the side he is on
            tx, ty = -self.dir * SIDE, ny - inw * self.out
            self.t += 1
            # (reviewed 2026-12-13: waiting to be within 7 of the spot, he circled it and 72% of play-outs never left
            # this phase; now the depth reached is enough, wherever he is across)
            if abs(ny - m["y"]) > self.out + 5 and self.t < 240:
                return bot.pad(bot.dir_to(tx - m["x"], ty - m["y"]))
            self.dir = -1 if m["x"] >= 0 else 1
            self.phase, self.t = "across", 0
        if self.phase == "across":
            self.t += 1
            gx = P[gk]["x"] if gk is not None else 0
            if (m["x"] - gx) * self.dir >= self.past or m["x"] * self.dir >= FAR or self.t > 120:
                self.phase, self.t = "shoot", 0
                self.shot = dict(x=m["x"], gx=gx, out=abs(ny - m["y"]), mine=gk is not None and bool(P[gk]["flags"] & 8))
            else:
                return bot.pad(bot.dir_to(self.dir, 0))
        self.t += 1
        if self.t > HOLD:
            self.phase = "done"
            return bot.pad(bot.dir_to(self.dir, inw))
        return ["C"] + bot.pad(bot.dir_to(self.dir, inw))


VARIANTS = {
    "computer's goalie": {"gk112": False},
    "lead 6, sideways": {"gk_cfg": {"lead": 6, "lead_side": 0.8}},     # only a carrier skating mostly across
    "lead 12, sideways": {"gk_cfg": {"lead": 12, "lead_side": 0.8}},
    "lead 12, sideways, 90 out": {"gk_cfg": {"lead": 12, "lead_side": 0.8, "lead_out": 90}},
    "deeper": {"gk_cfg": {"depth": 8.0}},
    "lead 12, sideways, deeper": {"gk_cfg": {"lead": 12, "lead_side": 0.8, "depth": 8.0}},
}
for env, table in (("NHL94_SWERVE_VARIANTS", VARIANTS), ("NHL94_SWERVE_ATTACKS", ATTACKS)):
    if os.environ.get(env):
        keep = {k: table[k] for k in os.environ[env].split(";") if k != "none"}
        table.clear()
        table.update(keep)


def play_out(e, state, seed, home, away, attack):
    e.unserialize(state)
    e.setl(0xD066, seed)
    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
    ga, at = 0, None
    sw = Sweep(away, **attack)
    for f in range(WINDOW):
        if e.b(0xFFF7) != 0:
            e.run(1)
            continue
        e.run(1, hold=home.step(e), hold2=sw.step(e))
        s1 = (e.w(SCORE[0]), e.w(SCORE[1]))
        if s1 != s0:
            ga, at = s1[1] - s0[1], f
            break
    return dict(ga=ga, at=at, shot=sw.shot, phase=sw.phase)


def game(e, start, seed, fh):
    e.unserialize(start)
    e.setl(0xD066, seed)
    home, away = Bot(0, BASE), Bot(1, BASE)
    e.setw(CONT2TEAM, 2)
    k = next(k for k in range(6, 12) if e.b(R(k) + 0x35) == 4)
    e.setb(R(k) + 0x62, e.b(R(k) + 0x62) | 8)
    e.setw(C2PLAYER, k)
    f = quiet = still = n = 0
    clock, cool = None, 0
    while f < MAX_FRAMES:
        f += 1
        c, per = e.w(0xC468), e.w(0xC466)
        still = still + 1 if (per, c) == clock else 0
        clock = (per, c)
        tied = e.w(SCORE[0]) == e.w(SCORE[1])
        if per >= 3 and not tied or c == 0 and still > 120 and (per >= 3 or per == 2 and not tied):
            break
        if e.b(0xFFF7) != 0:
            quiet += 1
            e.run(1, hold=(["START"] if quiet % 90 < 4 else []))
            continue
        quiet = 0
        if still > 500:
            e.run(4, hold=["START"])
            still = 0
            continue
        cool -= 1
        o = D.owner(e)
        if cool <= 0 and o is not None and 6 <= o < 12 and e.b(R(o) + 0x62) & 8 and away.phase in ("carry", "free", "nn", "drive"):
            gk = next((q for q in range(6) if e.b(R(q) + 0x35) == 0), None)
            if gk is not None:
                ny = 264 if D.sw(e, R(gk) + 0x14) > 0 else -264
                y, x = D.sw(e, R(o) + 0x14), D.sw(e, R(o) + 0x00)
                vy = D.sw(e, R(o) + 0x2A) / 4096
                out = abs(ny - y)
                near = min(math.hypot(D.sw(e, R(q)) - x, D.sw(e, R(q) + 0x14) - y) for q in range(6)
                           if e.b(R(q) + 0x35) not in (0, 0xFF))
                if 60 <= out <= 130 and abs(x) <= 80 and vy * (1 if ny > 0 else -1) > 0.3 and near >= ALONE:
                    state = e.serialize()
                    rows = []
                    for j in range(SEEDS):
                        sd = (seed * 31 + f * 977 + j * 7919) & 0xFFFFFFFF
                        row = {}
                        for an, at in ATTACKS.items():
                            row[an] = dict(base=play_out(e, state, sd, D.fork(home), D.fork(away), at))
                            for name, ch in VARIANTS.items():
                                row[an][name] = play_out(e, state, sd, D.fork(home, **ch), D.fork(away), at)
                        rows.append(row)
                    fh.write(json.dumps(dict(seed=seed, f=f, period=per, clock=c, out=out, ax=abs(x), rows=rows)) + "\n")
                    fh.flush()
                    n += 1
                    cool = COOL
                    e.unserialize(state)
        e.run(1, hold=home.step(e), hold2=away.step(e))
        if f % 600 == 0:
            breathe()
    return n, (e.w(SCORE[0]), e.w(SCORE[1]))


def play(run, games, first=0):
    gentle()
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(RETAIL)
    start = (WORK / "bot_start.state").read_bytes()
    with open(out / "swerve_rollout.jsonl", "a") as fh:
        for g in range(first, games):
            seed = 0xC2B2AE35 * (g + 1) & 0xFFFFFFFF
            n, score = game(e, start, seed, fh)
            print(f"game {g + 1}: {score[0]}-{score[1]}, {n} moments", flush=True)


def report(runs):
    M = []
    for r in runs:
        p = RUNS / r / "swerve_rollout.jsonl"
        if p.exists():
            M += [json.loads(l) for l in open(p)]
    if not M:
        print("no moments")
        return
    print(f"{len(M)} moments (Away's carrier in at a post), {len(M) * len(M[0]['rows'])} play-outs a version and attack ({WINDOW} frames each)")
    for an in M[0]["rows"][0]:
        print(f" attack: {an}")
        for name in M[0]["rows"][0][an]:
            P = [r[an][name] for m in M for r in m["rows"]]
            n = len(P)
            sh = [p for p in P if p["shot"]]
            d = [sum(r[an][name]["ga"] - r[an]["base"]["ga"] for r in m["rows"]) / len(m["rows"]) for m in M]
            mean = sum(d) / len(d)
            se = (sum((x - mean) ** 2 for x in d) / max(1, len(d) - 1) / len(d)) ** 0.5
            gs = [p for p in sh if p["ga"] and p["at"] is not None]
            print(f"  {name:28s} goal against {100 * sum(p['ga'] for p in P) / n:5.1f}% of play-outs; the shot taken {100 * len(sh) / n:4.0f}%, "
                  f"scored {100 * len(gs) / max(1, len(sh)):5.1f}% ({len(sh)}); Home's person in goal {100 * sum(p['shot']['mine'] for p in sh) / max(1, len(sh)):3.0f}%"
                  + ("" if name == "base" else f"; against the base {100 * mean:+.1f} +- {100 * se:.1f} per 100"))


if __name__ == "__main__":
    if sys.argv[1] == "play":
        play(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    else:
        report(sys.argv[2:])
