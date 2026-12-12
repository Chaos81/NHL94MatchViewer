"""The SNES bot at a penalty shot (2026-12-12, the user: "the bot doesn't know how to handle a defensive penalty
shot"; gen_bot_penshot_test.py is the Genesis's). The bot plays a retail game on pad 1 (snes_bot_run's setup) for a
while; from that moment a penalty shot is awarded as snes_ps_fixes_test.py does (BA_Sktr_SCnum, pspad, a PenShot $24
entry on the fouler) and played once per variant, the seed words alike:
- defend (a skater of the computer's team shoots): "bot" the bot, "idle" pad 1 never pressed, "cpu" no pad at all (the
  computer's own goalie);
- shoot (the bot's skater shoots at the computer's goalie): "bot", "bot5" (nn off: SNES Bot 5), "cpu" the computer's.
Per play-out: a goal or not, frames, which of the bot's team the pad had, the defending goalie's farthest place from
his net, the bot's phases and presses.

python snes_bot_penshot_test.py RUN N [--shoot|--defend]  -> paths.RUNS / RUN / trials.jsonl   |   report RUN"""
import json
import math
import random
import sys
from collections import Counter

import bot as B
import lowload
import snes_bot_run as R
from paths import RUNS
from snes_60fps_cvc import computer_only

PENBUF, BA_SKTR, PSPAD, PSLIVE, GMCLOCK, GMODE = 0x15DE, 0x1E8D, 0x1E93, 0x1E9D, 0x15D6, 0x15D4
PUCKC, PLAYERPAD, POSITION, XPOS, YPOS = 0x0AD9, 0x19D4, 0x0F43, 0x0D55, 0x0DB7
VARIANTS = {"defend": ("bot", "old", "idle", "cpu"), "shoot": ("bot", "bot5", "cpu")}


def playing(m):
    return not m.w(R.SFLAGS) & 0x0801 and (m.w(R.CLOCKSTOP) == 0 or m.w(R.SFLAGS) & 0x0100)


def one(e, m, st, team, case, variant, seed):
    e.unserialize(st)
    s16 = lambda v: v - 0x10000 if v & 0x8000 else v
    mine, theirs = range(team * 6, team * 6 + 6), range((1 - team) * 6, (1 - team) * 6 + 6)
    skater = lambda ks: next((k for k in ks if m.w(PLAYERPAD + 2 * k) < 0x8000 and m.w(POSITION + 2 * k)), None) \
        or next(k for k in ks if m.w(POSITION + 2 * k) == 4 or m.w(POSITION + 2 * k))
    shooter, fouler = (skater(mine), skater(theirs)) if case == "shoot" else (skater(theirs), skater(mine))
    if variant == "cpu":
        computer_only(m)
    if "--manual" in sys.argv:                          # manual goalies (goaliemode1 / 2; the game's default is Automatic)
        m.setw(0x1C90, 1)
        m.setw(0x1C92, 1)
    pp = m.w(PLAYERPAD + 2 * shooter)
    m.setw(BA_SKTR, 2 * shooter)
    m.setw(PSPAD, pp if pp < 0x8000 else 0xFFFF)          # $FFFF: no pad has the shooter (the computer shoots)
    m.setw(PENBUF, fouler << 8 | 0x24)
    m.setw(PENBUF + 2, 0)
    m.setw(GMCLOCK, 0)
    m.setw(GMODE, m.w(GMODE) & ~0x000C)
    for _ in range(3000):
        e.run(1)
        if m.w(PSLIVE) and not m.w(GMCLOCK):
            break
    else:
        return dict(res="no attempt")
    m.setw(R.SEED, seed & 0xFFFF or 1)
    m.setw(R.SEED + 2, seed >> 16 or 1)
    b = R.SnesBot(team, R.VERSION, nn=variant != "bot5") if variant.startswith("bot") or variant == "old" else None
    B.PENSHOT["on"] = variant != "old"                 # "old": the bot without bot.py's PENSHOT
    side = team if case == "shoot" else 1 - team                       # the shooter's team
    per = lambda t: sum(m.w(R.GOALS_P + 4 * p + 2 * t) for p in range(3))
    g0 = per(side)
    dk = range((1 - side) * 6, (1 - side) * 6 + 6)
    gk = next((k for k in dk if m.w(POSITION + 2 * k) == 0 and abs(s16(m.w(XPOS + 2 * k))) < 200), None)
    far, holds, phases, ctl, home, f = 0.0, Counter(), Counter(), Counter(), None, 0
    for f in range(1500):
        hold = b.step(m) if b and playing(m) else []
        e.run(1, hold=hold)
        if gk is not None:
            x, y = s16(m.w(XPOS + 2 * gk)), s16(m.w(YPOS + 2 * gk))
            home = home or (x, y)
            far = max(far, math.hypot(x - home[0], y - home[1]))
        if b:
            phases[b.phase] += 1
            for h in hold:
                holds[h] += 1
        had = [k for k in mine if m.w(PLAYERPAD + 2 * k) < 0x8000]
        ctl["goalie" if gk in had else "shooter" if shooter in had else "other" if had else "-"] += 1
        if per(side) != g0 or not m.w(PSLIVE):
            break
    for _ in range(60):
        e.run(1)
    return dict(res="goal" if per(side) > g0 else "no goal", frames=f, far=round(far, 1), ctl=dict(ctl), phases=dict(phases), holds=dict(holds),
                log=[x["ev"] for x in b.log][-12:] if b else None)


def main():
    run, n = sys.argv[1], int(sys.argv[2])
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    with open(out / "trials.jsonl", "a") as fh:
        for i in range(n):
            rnd = random.Random(9000 + 17 * i)
            e, m, _ = R.setup(str(R.SNES_ROM), 40 + i % 6)
            team = 0 if m.w(R.CONT1TEAM) != 2 else 1
            b = R.SnesBot(team, R.VERSION)
            for _ in range(rnd.randrange(500, 2500)):
                e.run(1, hold=b.step(m) if playing(m) else [])
            for _ in range(2000):                                         # on to open play, the clock running
                if playing(m) and m.w(R.CLOCKSTOP) == 0 and m.w(PUCKC) < 0x8000:
                    break
                e.run(1, hold=b.step(m) if playing(m) else [])
            st, seed = e.serialize(), rnd.getrandbits(32)
            case = "shoot" if "--shoot" in sys.argv or ("--defend" not in sys.argv and i % 2) else "defend"
            for variant in VARIANTS[case]:
                d = one(e, m, st, team, case, variant, seed)
                d.update(i=i, case=case, variant=variant)
                fh.write(json.dumps(d) + "\n")
                fh.flush()
                print(i, case, variant, {k: v for k, v in d.items() if k != "log"}, flush=True)
                lowload.breathe()


def report(run):
    rows = [json.loads(l) for l in open(RUNS / run / "trials.jsonl")]
    for case in VARIANTS:
        for variant in VARIANTS[case]:
            S = [r for r in rows if r["case"] == case and r["variant"] == variant and r["res"] in ("goal", "no goal")]
            if S:
                g = sum(r["res"] == "goal" for r in S)
                print(f"{case:7s} {variant:5s} {len(S):3d} attempts, {g:3d} goals ({100 * g / len(S):.0f}%), "
                      f"{sum(r['frames'] for r in S) / len(S):.0f} frames, the goalie's farthest from where he began {sum(r['far'] for r in S) / len(S):.0f}")


if __name__ == "__main__":
    report(sys.argv[2]) if sys.argv[1] == "report" else main()
