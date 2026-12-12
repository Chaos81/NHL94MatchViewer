"""The EA Special against what the bot does anyway, from the same moments (2026-12-12; the SNES's snes_play_rollout.py
idea on the Genesis). GENS Bot 109 plays the computer; at each moment where trial version 110 would begin people's EA
Special approach (bot.EA110, here with the rebound-spot gate opened wide: "clear" 35, "keep" 25, so the gate itself
can be read from the results), the game is kept in memory and played on WINDOW frames both ways, on SEEDS seed words
each: 110 from that moment (the EA Special), and 109 as it was. Counted: goals for and against in the window, whether
the first shot left, whether the follow-up did. The game then goes on from the moment as 109 played it. States stay in
memory; a line per moment goes to RUN/ea_rollout.jsonl.

  python gen_ea_rollout.py play RUN GAMES [FIRST]     (gentle mode; a second process: its own RUN and FIRST)
  python gen_ea_rollout.py report RUN [RUN ...]
"""
import copy
import json
import math
import sys
from collections import Counter

from bot import Bot
from bot_run import MAX_FRAMES, RETAIL, SCORE
from emu import Emu
from lowload import breathe, gentle
from paths import RUNS, WORK

WINDOW, SEEDS, COOL = 300, 4, 150
OPEN = {"clear": 35, "keep": 25, "start": 2.6}       # (and begun a little farther from people's frames: "start" 2.0 in the bot)


def fork(b):
    """A copy of the bot with its own state and an empty log."""
    log, b.log = b.log, []
    c = copy.deepcopy(b)
    b.log = log
    return c


def as110(b):
    c = fork(b)
    c.ea110, c.version = True, 110
    c.ea_cfg = dict(c.ea_cfg, **OPEN)
    return c


def play_out(e, state, seed, b):
    e.unserialize(state)
    e.setl(0xD066, seed)
    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
    for f in range(WINDOW):
        e.run(1, hold=b.step(e) if e.b(0xFFF7) == 0 else [])
        s1 = (e.w(SCORE[0]), e.w(SCORE[1]))
        if s1 != s0:
            return dict(gf=s1[0] - s0[0], ga=s1[1] - s0[1], at=f, ev=dict(Counter(x["ev"] + (":" + x["kind"] if x["ev"] == "shot" else "") for x in b.log)))
    return dict(gf=0, ga=0, at=None, ev=dict(Counter(x["ev"] + (":" + x["kind"] if x["ev"] == "shot" else "") for x in b.log)))


def game(e, start, seed, fh):
    e.unserialize(start)
    e.setl(0xD066, seed)
    bot = Bot(0, 109)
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
        if cool <= 0 and bot.phase in ("carry", "free", "shot", "nn") and e.b(0xB04A + 14 * 0x80 + 0x60) == 0 and e.b(0xB04A + 14 * 0x80 + 0x61) < 6:
            state = e.serialize()
            probe = as110(bot)
            first = probe.step(e)                        # (reads only)
            if probe.phase == "ean":
                at = next(x for x in probe.log if x["ev"] == "ean start")
                rows = []
                for j in range(SEEDS):
                    sd = (seed * 31 + f * 977 + j * 7919) & 0xFFFFFFFF
                    ea, base = fork(probe), fork(bot)
                    # the probe has taken this frame's step already: its buttons go in first
                    e.unserialize(state)
                    e.setl(0xD066, sd)
                    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
                    e.run(1, hold=first)
                    st1 = e.serialize()
                    r = play_out(e, st1, e.l(0xD066), ea)
                    rows.append(dict(ea=r, base=play_out(e, state, sd, base)))
                fh.write(json.dumps(dict(seed=seed, f=f, period=per, clock=c, out=at["out"], ax=at["ax"], d=at["d"], near=at["near"],
                                         spot=at["spot"], phase=bot.phase, rows=rows)) + "\n")
                fh.flush()
                n += 1
                cool = COOL
                e.unserialize(state)
        e.run(1, hold=bot.step(e))
        if f % 600 == 0:
            breathe()
    return n, (e.w(SCORE[0]), e.w(SCORE[1]))


def play(run, games, first=0):
    gentle()
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(RETAIL)
    start = (WORK / "bot_start.state").read_bytes()
    with open(out / "ea_rollout.jsonl", "a") as fh:
        for g in range(first, games):
            seed = 0x85EBCA6B * (g + 1) & 0xFFFFFFFF
            n, score = game(e, start, seed, fh)
            print(f"game {g + 1}: {score[0]}-{score[1]}, {n} moments", flush=True)


def report(runs):
    M = []
    for r in runs:
        p = RUNS / r / "ea_rollout.jsonl"
        if p.exists():
            M += [json.loads(l) for l in open(p)]
    print(f"{len(M)} moments, {sum(len(m['rows']) for m in M)} play-outs each way ({WINDOW} frames each)")

    def line(name, L):
        k = sum(len(m["rows"]) for m in L)
        if not k:
            return
        R = [r for m in L for r in m["rows"]]
        gf = [sum(r[v]["gf"] for r in R) / k for v in ("ea", "base")]
        ga = [sum(r[v]["ga"] for r in R) / k for v in ("ea", "base")]
        # by moment (the play-outs of one moment aren't independent): the mean difference and its standard error
        D = [sum((r["ea"]["gf"] - r["ea"]["ga"]) - (r["base"]["gf"] - r["base"]["ga"]) for r in m["rows"]) / len(m["rows"]) for m in L]
        mu = sum(D) / len(D)
        se = (sum((d - mu) ** 2 for d in D) / max(1, len(D) - 1) / len(D)) ** 0.5
        shot = sum(1 for r in R if r["ea"]["ev"].get("shot:ea")) / k
        fol = sum(1 for r in R if r["ea"]["ev"].get("shot:ea follow")) / k
        print(f"  {name:34s} {len(L):4d} moments: goals for, the EA Special {100 * gf[0]:5.1f}% / as played {100 * gf[1]:5.1f}%; against {100 * ga[0]:4.1f}% / {100 * ga[1]:4.1f}%; "
              f"net {100 * mu:+5.1f} +- {100 * se:.1f} a moment; first shot {100 * shot:3.0f}%, follow-up {100 * fol:3.0f}%")
    line("all", M)
    print("nearest of theirs to the rebound spot at the start:")
    for lo, hi in ((35, 50), (50, 65), (65, 80), (80, 100), (100, 999)):
        line(f"  {lo}-{hi}", [m for m in M if lo <= m["spot"] < hi])
    print("nearest of theirs to the carrier:")
    for lo, hi in ((0, 35), (35, 50), (50, 70), (70, 999)):
        line(f"  {lo}-{hi}", [m for m in M if lo <= m["near"] < hi])
    print("out from the goal line at the start:")
    for lo, hi in ((55, 90), (90, 110), (110, 130), (130, 151)):
        line(f"  {lo}-{hi}", [m for m in M if lo <= m["out"] < hi])
    print("how near people's frames at the start (the bot begins within 2.0):")
    for lo, hi in ((0, 1.0), (1.0, 2.0), (2.0, 9)):
        line(f"  {lo}-{hi}", [m for m in M if lo <= m["d"] < hi])
    print("the bot's own gate (within 2.0, nobody within 75 of the spot):")
    line("  inside it", [m for m in M if m["d"] < 2.0 and m["spot"] >= 75])
    line("  outside it", [m for m in M if not (m["d"] < 2.0 and m["spot"] >= 75)])
    print("what the bot was doing:")
    for ph in sorted({m["phase"] for m in M}):
        line("  " + ph, [m for m in M if m["phase"] == ph])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "play":
        play(a[1], int(a[2]), int(a[3]) if len(a) > 3 else 0)
    else:
        report(a[1:])
