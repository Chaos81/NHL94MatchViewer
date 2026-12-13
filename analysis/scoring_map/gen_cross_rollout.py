"""Cross-crease goals against the bot's goalie, played out (2026-12-13, a player: cross-crease goals aren't stopped by
its goalie; the recorded games hold no such goal against GENS Bot 112+, so the attack is made here).

The attacker (Away, pad 2) follows people's goals frame by frame as the bot does (bot.NN105), from a library holding
only people's cross-crease goals (LIBRARY: analysis/gen_play_frames.py --any-goalie, the goals on people's goalies
too; the moves named by analysis/scoring_moves.py). GENS Bot BASE plays itself; at each moment where Away starts
following one of those goals, the game is kept in memory and played on WINDOW frames on SEEDS seed words each, Home's
defending by the base and by each of VARIANTS. Counted: goals against, whether the followed shot was taken, whether
Home's person was its goalie at the shot, and how far the goalie stood off the puck then. States stay in memory; a line
per moment goes to RUN/cross_rollout.jsonl.

  python gen_cross_rollout.py play RUN GAMES [FIRST]     (gentle mode; a second process: its own RUN and FIRST)
  python gen_cross_rollout.py report RUN [RUN ...]

NHL94_CROSS_LIBRARY: the library file (default: the work folder's gen_play_frames_any_2026-12-13.json).
NHL94_CROSS_VARIANTS: names from VARIANTS, separated by ; (default: all)."""
import json
import os
import sys
from collections import Counter
from pathlib import Path

import bot
import gen_def_rollout as D
from bot import Bot
from bot_run import C2PLAYER, CONT2TEAM, MAX_FRAMES, RETAIL, SCORE
from emu import Emu
from lowload import breathe, gentle
from paths import RUNS, WORK

BASE = D.BASE
WINDOW, SEEDS, COOL = 220, 6, 150
MOVE = "cross-crease"
LIBRARY = Path(os.environ.get("NHL94_CROSS_LIBRARY", WORK / "gen_play_frames_any_2026-12-13.json"))
R = D.R
VARIANTS = {
    "computer's goalie": {"gk112": False},              # the bot never takes its goalie (as before version 112)
    # a carrier who has crossed the middle close in and is still going across: the line to where the puck will be
    "lead 4": {"gk_cfg": {"lead": 4}},
    "lead 8": {"gk_cfg": {"lead": 8}},
    "deeper": {"gk_cfg": {"depth": 8.0}},
    "farther out": {"gk_cfg": {"depth": 20.0}},
}
if os.environ.get("NHL94_CROSS_VARIANTS"):
    VARIANTS = {k: VARIANTS[k] for k in os.environ["NHL94_CROSS_VARIANTS"].split(";") if k != "none"}


def library():
    """bot.nn105_frames()'s tables from LIBRARY's MOVE goals only (set into bot._NN105: both bots follow it)."""
    T = [t for t in json.loads(LIBRARY.read_text()) if t.get("move") == MOVE]
    for t in T:
        fr = t["fr"]
        t["ta"] = next((i for i in range(1, len(fr)) if fr[i][8] and not fr[i - 1][8]), None)
    T = [t for t in T if t["ta"] is not None]
    bins = {}
    for k, t in enumerate(T):
        for i in range(t["ta"] + 1):
            r = t["fr"][i]
            bins.setdefault(int(r[0] // bot.NN105["bin"]), []).append((k, i, i == t["ta"], r[0], r[1], r[2], r[3], r[4], r[5]))
    bot._NN105 = (bins, T)
    return len(T)


def play_out(e, state, seed, home, away):
    e.unserialize(state)
    e.setl(0xD066, seed)
    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
    ga, at, shot = 0, None, None
    n0 = len(away.log)
    for f in range(WINDOW):
        if e.b(0xFFF7) != 0:
            e.run(1)
            continue
        e.run(1, hold=home.step(e), hold2=away.step(e))
        if shot is None and any(x["ev"] == "shot" and x.get("kind") == "nn" for x in away.log[n0:]):
            me = next((k for k in range(6) if e.b(R(k) + 0x62) & 8), None)
            gk = next((k for k in range(6) if e.b(R(k) + 0x35) == 0), None)
            off = None if gk is None else abs(D.sw(e, R(gk) + 0x00) - D.sw(e, R(14) + 0x00))
            shot = dict(f=f, mine=me is not None and me == gk, off=off)
        s1 = (e.w(SCORE[0]), e.w(SCORE[1]))
        if s1 != s0:
            ga, at = s1[1] - s0[1], f
            break
    kinds = Counter(x.get("kind", "one-timer") for x in away.log[n0:] if x["ev"] in ("shot", "strike"))
    return dict(ga=ga, at=at, shot=shot, kinds=dict(kinds), took=sum(1 for x in home.log if x["ev"] == "gk take"))


def game(e, start, seed, fh):
    e.unserialize(start)
    e.setl(0xD066, seed)
    home, away = Bot(0, BASE), Bot(1, BASE)
    e.setw(CONT2TEAM, 2)
    k = next(k for k in range(6, 12) if e.b(R(k) + 0x35) == 4)
    e.setb(R(k) + 0x62, e.b(R(k) + 0x62) | 8)
    e.setw(C2PLAYER, k)
    f = quiet = still = n = 0
    clock, cool, was = None, 0, None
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
        state = e.serialize() if cool <= 0 and was != "nn" else None      # (kept only for this frame: in memory)
        e.run(1, hold=home.step(e), hold2=away.step(e))
        if state is not None and away.phase == "nn" and was != "nn":
            # the frame before Away began to follow a goal: play on from it (Away begins again in every play-out)
            st = next((x for x in reversed(away.log) if x["ev"] == "nn start"), {})
            after = e.serialize()
            hb, ab = home_before, away_before
            rows = []
            for j in range(SEEDS):
                sd = (seed * 31 + f * 977 + j * 7919) & 0xFFFFFFFF
                row = dict(base=play_out(e, state, sd, D.fork(hb), D.fork(ab)))
                for name, ch in VARIANTS.items():
                    row[name] = play_out(e, state, sd, D.fork(hb, **ch), D.fork(ab))
                rows.append(row)
            fh.write(json.dumps(dict(seed=seed, f=f, period=per, clock=c, out=st.get("out"), ax=st.get("ax"), goal=st.get("goal"), rows=rows)) + "\n")
            fh.flush()
            n += 1
            cool = COOL
            e.unserialize(after)
        was = away.phase
        if cool <= 1:
            home_before, away_before = D.fork(home), D.fork(away)        # the bots as they are before the next frame
        if f % 600 == 0:
            breathe()
    return n, (e.w(SCORE[0]), e.w(SCORE[1]))


def play(run, games, first=0):
    gentle()
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    print(f"{library()} {MOVE} goals in the library", flush=True)
    e = Emu(RETAIL)
    start = (WORK / "bot_start.state").read_bytes()
    with open(out / "cross_rollout.jsonl", "a") as fh:
        for g in range(first, games):
            seed = 0xC2B2AE35 * (g + 1) & 0xFFFFFFFF
            n, score = game(e, start, seed, fh)
            print(f"game {g + 1}: {score[0]}-{score[1]}, {n} moments", flush=True)


def report(runs):
    M = []
    for r in runs:
        p = RUNS / r / "cross_rollout.jsonl"
        if p.exists():
            M += [json.loads(l) for l in open(p)]
    if not M:
        print("no moments")
        return
    names = [k for k in M[0]["rows"][0]]
    print(f"{len(M)} moments (Away begins to follow a person's {MOVE} goal), {len(M) * len(M[0]['rows'])} play-outs a version "
          f"({WINDOW} frames each); {len({m['goal'] for m in M})} different goals followed")
    for name in names:
        P = [(m, r[name], r["base"]) for m in M for r in m["rows"] if name in r]
        n = len(P)
        sh = [p for _, p, _ in P if p["shot"]]
        ga = sum(p["ga"] for _, p, _ in P)
        # per moment: goals against less the base's, a standard error over moments
        d = [sum(r[name]["ga"] - r["base"]["ga"] for r in m["rows"]) / len(m["rows"]) for m in M]
        mean = sum(d) / len(d)
        se = (sum((x - mean) ** 2 for x in d) / max(1, len(d) - 1) / len(d)) ** 0.5
        mine = [p for p in sh if p["shot"]["mine"]]
        offs = sorted(p["shot"]["off"] for p in sh if p["shot"]["off"] is not None)
        print(f"  {name:20s} goals against {100 * ga / n:5.1f}% of play-outs; the followed shot taken in {100 * len(sh) / n:4.1f}%, "
              f"scored {100 * sum(p['ga'] for p in sh) / max(1, len(sh)):5.1f}% of those; Home's person in goal at the shot "
              f"{100 * len(mine) / max(1, len(sh)):4.1f}% (scored {100 * sum(p['ga'] for p in mine) / max(1, len(mine)):5.1f}%, "
              f"else {100 * sum(p['ga'] for p in sh if not p['shot']['mine']) / max(1, len(sh) - len(mine)):5.1f}%); "
              f"goalie off the puck at the shot, median {offs[len(offs) // 2] if offs else 0}"
              + ("" if name == "base" else f"; against the base {100 * mean:+.1f} +- {100 * se:.1f} goals per 100"))
    B = [r["base"] for m in M for r in m["rows"] if r["base"]["shot"] and r["base"]["shot"]["off"] is not None]
    for lo, hi in ((0, 4), (4, 8), (8, 14), (14, 999)):
        b = [p for p in B if lo <= p["shot"]["off"] < hi]
        if b:
            print(f"  base, goalie {lo}-{hi} off the puck at the shot: {len(b)} shots, scored {100 * sum(p['ga'] for p in b) / len(b):.1f}%")


if __name__ == "__main__":
    if sys.argv[1] == "play":
        play(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    else:
        report(sys.argv[2:])
