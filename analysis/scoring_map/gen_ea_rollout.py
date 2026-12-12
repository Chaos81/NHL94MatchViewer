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
import os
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


# NHL94_EA_VARIANTS=1: each moment also played by these versions of the EA Special (from the frame after the moment)
VARIANTS = {
    "rebound": {"use": "rebound"},                          # people's attempts the goalie left loose only
    "close": {"rel": (55, 90)},                             # those released 55-90 out only
    "both": {"use": "rebound", "rel": (55, 90)},
} if os.environ.get("NHL94_EA_VARIANTS") == "1" else {
    "pre": {"pre": True},                                   # the follow-up: to the rebound's spot before the save
    "gate45": {"press_spot": 45},                           # no first shot with one of theirs within 45 of the spot
    "pre45": {"pre": True, "press_spot": 45},
} if os.environ.get("NHL94_EA_VARIANTS") == "2" else {}
KEEP = ("ean start", "ea start", "ea end", "ean off", "ea lost")


def as110(b, **cfg):
    c = fork(b)
    c.ea110, c.version = True, 110
    c.ea_cfg = dict(c.ea_cfg, **OPEN, **cfg)
    return c


def play_out(e, state, seed, b):
    e.unserialize(state)
    e.setl(0xD066, seed)
    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
    f0 = b.frame

    def res(gf, ga, at):
        return dict(gf=gf, ga=ga, at=at, ev=dict(Counter(x["ev"] + (":" + x["kind"] if x["ev"] == "shot" else "") for x in b.log)),
                    notes=[dict(x, f=x["f"] - f0) for x in b.log if x["ev"] in KEEP or x["ev"] == "shot" and x["kind"].startswith("ea")])
    for f in range(WINDOW):
        e.run(1, hold=b.step(e) if e.b(0xFFF7) == 0 else [])
        s1 = (e.w(SCORE[0]), e.w(SCORE[1]))
        if s1 != s0:
            return res(s1[0] - s0[0], s1[1] - s0[1], f)
    return res(0, 0, None)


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
                    row = dict(ea=r, base=play_out(e, state, sd, base))
                    for name, cfg in VARIANTS.items():
                        row[name] = play_out(e, state, sd, as110(bot, **cfg))
                    rows.append(row)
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
    R = [r for m in M for r in m["rows"]]
    for v in sorted({k for r in R for k in r} - {"ea", "base"}):
        V = [r for r in R if v in r]
        D = [sum((r[v]["gf"] - r[v]["ga"]) - (r["base"]["gf"] - r["base"]["ga"]) for r in m["rows"] if v in r) / max(1, sum(1 for r in m["rows"] if v in r))
             for m in M if any(v in r for r in m["rows"])]
        mu = sum(D) / len(D)
        se = (sum((d - mu) ** 2 for d in D) / max(1, len(D) - 1) / len(D)) ** 0.5
        print(f"  variant {v:10s} {len(D):4d} moments: goals for {100 * sum(r[v]['gf'] for r in V) / len(V):5.1f}% (the plain EA Special {100 * sum(r['ea']['gf'] for r in V) / len(V):5.1f}%, "
              f"as played {100 * sum(r['base']['gf'] for r in V) / len(V):5.1f}%); net against as played {100 * mu:+5.1f} +- {100 * se:.1f}; "
              f"first shot {100 * sum(1 for r in V if r[v]['ev'].get('shot:ea')) / len(V):3.0f}%, follow-up {100 * sum(1 for r in V if r[v]['ev'].get('shot:ea follow')) / len(V):3.0f}%")
    for v in ["ea"] + sorted({k for r in R for k in r} - {"ea", "base"}):
        N = [r[v] for r in R if v in r and "notes" in r[v] and any(x["ev"] == "ea start" for x in r[v]["notes"])]
        if not N:
            continue
        print(f"what became of the first shot ({v}, {len(N)} first shots):")

        def fate(r):
            st = next(x for x in r["notes"] if x["ev"] == "ea start")
            end = next((x for x in r["notes"] if x["ev"] == "ea end"), None)
            fol = any(x["ev"] == "shot" and x["kind"] == "ea follow" for x in r["notes"])
            left = any(x["ev"] == "shot" and x["kind"] == "ea" for x in r["notes"])
            what = ("never left his stick" if not left else "follow-up shot" if fol else "the goalie held it" if end and end["goalie"]
                    else "one of theirs got it" if end and end["owner"] is not None and end["owner"] >= 6 else "a teammate got it" if end and end["owner"] is not None
                    else "nobody in 70 frames" if end else "claimed, no shot / other")
            return st, what
        F = [fate(r) + (r,) for r in N]
        C = Counter(w for _, w, _ in F)
        print("   " + "; ".join(f"{w} {c} ({100 * c / len(F):.0f}%)" for w, c in C.most_common()))
        print("   goals: after a follow-up shot %d of %d; otherwise %d" % (sum(r["gf"] for _, w, r in F if w == "follow-up shot"), C["follow-up shot"], sum(r["gf"] for _, w, r in F if w != "follow-up shot")))
        for lo, hi in ((0, 70), (70, 90), (90, 110), (110, 200)):
            L = [(w, r) for st, w, r in F if lo <= st["out"] < hi]
            if L:
                print(f"   released {lo}-{hi} out: {len(L):4d}; follow-up shot {100 * sum(w == 'follow-up shot' for w, _ in L) / len(L):3.0f}%, goal {100 * sum(r['gf'] for _, r in L) / len(L):3.0f}%, "
                      f"theirs got it {100 * sum(w == 'one of theirs got it' for w, _ in L) / len(L):3.0f}%, held {100 * sum(w == 'the goalie held it' for w, _ in L) / len(L):3.0f}%")
        for lo, hi in ((0, 1.2), (1.2, 1.6), (1.6, 2.0), (2.0, 9)):
            L = [(w, r) for st, w, r in F if lo <= st["v"] < hi]
            if L:
                print(f"   speed {lo}-{hi}: {len(L):4d}; follow-up shot {100 * sum(w == 'follow-up shot' for w, _ in L) / len(L):3.0f}%, goal {100 * sum(r['gf'] for _, r in L) / len(L):3.0f}%")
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
