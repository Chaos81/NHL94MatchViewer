"""The Genesis bot at a penalty shot (2026-12-12, the user: "the bot doesn't know how to handle a defensive penalty
shot"). Penalty shots awarded as ps_fixes_test.py does (a breakaway foul in live play); from the award the same
moment is played once per variant with the same seed words:
- defend (the Home computer shoots, pad 2 has Away): "bot" the bot on pad 2, "idle" pad 2 never pressed, "cpu" no pad
  on Away (the computer's goalie);
"old" is the bot with PENSHOT off.
- shoot (Home shoots at the Away computer's goalie): "bot" the bot on pad 1, "cpu" the computer's shooter.
Per play-out: a goal or not, how long the attempt ran, which record pad 2 had, the goalie's farthest place from his
net's middle, the bot's phases and presses; the first trials' goalie traced.

python gen_bot_penshot_test.py RUN N [VERSION]   -> paths.RUNS / RUN / trials.jsonl   |   report RUN"""
import json
import math
import random
import sys
from collections import Counter

import bot as B
import ps_fixes_test as F
import ps_table_test as P
from bot import Bot, DEFAULT_VERSION, rec
from bot_scenario import live_state, LIVE_STATES, CONT_TEAMS, C2PLAYER
from emu import Emu
from lowload import breathe, gentle
from paths import RUNS, WORK

SCORE = (0xC6DA, 0xCA3E)
SEED = 0xD066


def play(e, st0, case, variant, shooter_team, version, seed, trace=False):
    e.unserialize(st0)
    shoot = case == "shoot"                           # the bot shoots: pad 1 on Home; it defends: pad 2 on Away
    e.setw(CONT_TEAMS[0], 1 if shoot and variant != "cpu" else 0)
    e.setw(CONT_TEAMS[1], 2 if not shoot and variant != "cpu" else 0)
    if F.run_until(e, lambda: e.w(P.BA_PS_FLAGS) & F.UNDERWAY, 3000) is None:
        return dict(res="no attempt")
    e.setl(SEED, seed)
    bot = Bot(0 if shoot else 1, int(variant[3:] or version)) if variant.startswith("bot") else Bot(0 if shoot else 1, version) if variant == "old" else None   # "bot103": that version; "old": without PENSHOT
    B.PENSHOT["on"] = variant != "old"
    sc0 = [e.w(a) for a in SCORE]
    gk = next((k for k in (range(6, 12) if shooter_team == 0 else range(6)) if e.b(rec(k) + 0x35) == 0), None)
    net_y = None
    far, holds, phases, ctl, tr = 0.0, Counter(), Counter(), Counter(), []
    sw = lambda v: v - 0x10000 if v >= 0x8000 else v
    f = 0
    for f in range(1500):
        hold2 = bot.step(e) if bot else []
        e.run(1, **({"hold": hold2} if shoot else {"hold2": hold2}))
        if gk is not None:
            gx, gy = sw(e.w(rec(gk))), sw(e.w(rec(gk) + 0x14))
            if net_y is None:
                net_y = 264 if gy > 0 else -264
            far = max(far, math.hypot(gx, gy - net_y))
            if trace and f % 6 == 0:
                tr.append((f, gx, gy, sw(e.w(rec(14))), sw(e.w(rec(14) + 0x14)), "".join(b[0] for b in hold2)))
        if bot:
            phases["ps" if bot.ps else bot.phase] += 1
            for b in hold2:
                holds[b] += 1
        c2 = e.w(0xC320 if shoot else C2PLAYER)
        ctl["goalie" if c2 == gk else "shooter" if c2 == e.w(P.BA_SKTR) else "other %d" % c2 if variant != "cpu" else "-"] += 1
        if [e.w(a) for a in SCORE] != sc0 or not e.w(P.BA_PS_FLAGS) & F.UNDERWAY:
            break
    for _ in range(40):
        e.run(1)
    sc = [e.w(a) for a in SCORE]
    return dict(res="goal" if sc[shooter_team] > sc0[shooter_team] else "no goal", frames=f, far=round(far, 1), ctl=dict(ctl),
                phases=dict(phases), holds=dict(holds), log=[x["ev"] for x in bot.log][:30] if bot else None, trace=tr or None)


def main():
    run, n = sys.argv[1], int(sys.argv[2])
    version = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else DEFAULT_VERSION
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    gentle()
    e = Emu(str(WORK / "nhl94_retail.bin"))
    bases = [live_state(e, j) for j in range(LIVE_STATES)]
    with open(out / "trials.jsonl", "a") as fh:
        for i in range(n):
            rnd = random.Random(7000 + 31 * i)
            case = "defend" if i % 2 == 0 and "--shoot" not in sys.argv else "shoot"
            P.AWAY = False                              # the Home skater is fouled and shoots
            r = F.award(e, bases[i % LIVE_STATES], rnd)
            if r is None:
                print(i, case, "no award", flush=True)
                continue
            st0, seed = e.serialize(), rnd.getrandbits(32)
            for variant in (("bot", "old", "idle", "cpu") if case == "defend" else ("bot", "old", "bot103", "cpu")):
                d = play(e, st0, case, variant, 0, version, seed, trace=i < 4 and variant == "bot")
                d.update(i=i, case=case, variant=variant, version=version)
                fh.write(json.dumps(d) + "\n")
                fh.flush()
                print(i, case, variant, {k: v for k, v in d.items() if k in ("res", "frames", "far", "ctl", "phases", "holds")}, flush=True)
                breathe()


def report(run):
    R = [json.loads(l) for l in open(RUNS / run / "trials.jsonl")]
    for case in ("defend", "shoot"):
        for variant in ("bot", "old", "bot103", "bot99", "idle", "cpu"):
            S = [r for r in R if r["case"] == case and r["variant"] == variant and r["res"] in ("goal", "no goal")]
            if S:
                g = sum(r["res"] == "goal" for r in S)
                print(f"{case:7s} {variant:6s} {len(S):3d} attempts, {g:3d} goals ({100 * g / len(S):.0f}%), "
                      f"{sum(r['frames'] for r in S) / len(S):.0f} frames, the goalie's farthest from his net's middle {sum(r['far'] for r in S) / len(S):.0f}")


if __name__ == "__main__":
    report(sys.argv[2]) if sys.argv[1] == "report" else main()
