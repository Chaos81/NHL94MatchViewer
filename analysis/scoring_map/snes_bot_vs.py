"""The SNES bot against itself (2026-12-11, the user: both bots at a wall; today's three ideas from people's games each
failed against the computer, which may be the opponent's doing). snes_bot_run's setup, with pad 2 given the other team
before the game starts (cont2team $1C86), and a SnesBot on each pad: A and B, each a list of snes_bot options
("" = SNES Bot 6 as it is; "nn=0" SNES Bot 5; "nn=0,forehand=0" SNES Bot 4; "home", "keep=neu+def", "sdeke=0", "safe=goalie" ...). Games come in pairs on one seed,
A on pad 1 then B on pad 1 (pad 1 is Home), so the home side and the seed cancel: a pair's result is A's goal
difference over its two games. Per game: goals and shots by team, each bot's log counted by event. Gentle, resumable.

python snes_bot_vs.py RUN "A options" "B options" PAIRS [minutes] [--part=i/k]  -> paths.RUNS / RUN / vs.pIofK.jsonl
python snes_bot_vs.py report RUN ..."""
import json
import os
import sys
import time
from collections import Counter

import lowload
import menu_shots as M
import snes_bot_run as R
from paths import RUNS
from snes_60fps_cvc import Mem

CONT2TEAM, PFLAGS = R.CONT1TEAM + 2, 0x1283


def options(text):
    kw = {}
    for part in [p for p in text.replace(";", ",").split(",") if p.strip()]:
        k, _, v = part.strip().partition("=")
        kw[k] = tuple(v.split("+")) if k == "keep" else True if v == "" else (v if not v.lstrip("-").isdigit() else bool(int(v)))
    return kw


def setup(rom, n):
    """snes_bot_run.setup, pad 2 put on the other team before the game is started."""
    e = M.emulator(rom)
    m = Mem(e, rom)
    tmp = RUNS / "x_tmp_snes_bot"
    M.play(e, f"w{1500 + 53 * (n % 150)} START w240 START w240 DOWN*3 RIGHT*2 DOWN RIGHT*2 w30", tmp)
    M.play(e, "START w240", tmp)                     # this START gives pad 1 its team and clears the others
    other = lambda: m.setw(CONT2TEAM, 3 - (m.w(R.CONT1TEAM) or 1))
    other()
    M.play(e, "START w200 w2400", tmp)
    for _ in range(12):
        c = m.w(R.CLOCK)
        e.run(240)
        if m.w(R.CLOCK) != c and m.w(R.CLOCKSTOP) == 0:
            break
        other()
        e.run(4, hold=["START"])
        e.run(60)
    if os.environ.get("NHL94_SNES_MANUAL"):          # manual goalies (goaliemode1 / 2 $1C90 / $1C92; the game's default is Automatic)
        m.setw(0x1C90, 1)
        m.setw(0x1C92, 1)
    m.setw(R.OPTPEN, 2)
    m.setw(R.SEED, (0x9E37 * (n + 1)) & 0xFFFF or 1)
    m.setw(R.SEED + 2, (0x7F4A * (n + 3)) & 0xFFFF or 1)
    return e, m


def game(rom, seed, opts1, opts2):
    e, m = setup(rom, seed)
    t1 = 0 if m.w(R.CONT1TEAM) != 2 else 1
    bots = (R.SnesBot(t1, R.VERSION, **opts1), R.SnesBot(1 - t1, R.VERSION, **opts2))
    per = lambda base, t: sum(m.w(base + 4 * p + 2 * t) for p in range(3))
    frames, still, persons = 0, 0, Counter()
    kept = None
    while m.w(R.GSP) < 3 and frames < 200000:
        c = m.w(R.CLOCK)
        play = not m.w(R.SFLAGS) & 0x0801 and (m.w(R.CLOCKSTOP) == 0 or m.w(R.SFLAGS) & 0x0100)
        h1, h2 = (bots[0].step(m), bots[1].step(m)) if play else ([], [])
        e.run(1, hold=h1, hold2=h2)
        frames += 1
        if play and frames % 60 == 0:                 # a person's skater on each team: both pads are in the game
            for t in (0, 1):
                persons[t] += any(m.w(PFLAGS + 2 * k) & 8 for k in range(6 * t, 6 * t + 6))
            persons["n"] += 1
            kept = ([per(R.GOALS_P, t) for t in (0, 1)], [per(R.SHOTS_P, t) for t in (0, 1)])
        if m.w(R.CLOCK) > 300:
            m.setw(R.CLOCK, 300)
        still = still + 1 if m.w(R.CLOCK) == c else 0
        if still >= 900:
            e.run(4, hold=["START"])
            still = 0
        if frames % 4 == 0:
            lowload.breathe()
    goals, shots = [per(R.GOALS_P, t) for t in (0, 1)], [per(R.SHOTS_P, t) for t in (0, 1)]
    if kept and (any(g < k or g > k + 2 for g, k in zip(goals, kept[0])) or any(s < k or s > k + 3 for s, k in zip(shots, kept[1]))):
        goals, shots = kept
    return dict(seed=seed, frames=frames, done=m.w(R.GSP) >= 3, pad1_team=t1, goals=goals, shots=shots,
                persons=[persons[0], persons[1], persons["n"]],
                manual=[m.w(0x1C90), m.w(0x1C92)],
                logs=[dict(Counter(x["ev"] + (":" + str(x["kind"]) if x.get("kind") else "") for x in b.log)) for b in bots])


def play(run, a, b, pairs, minutes, part):
    lowload.gentle()
    i, k = (int(x) for x in part.split("/"))
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"vs.p{i}of{k}.jsonl"
    done = {(r["seed"], r["a_pad"]) for r in map(json.loads, open(path))} if path.exists() else set()
    end = time.time() + 60 * minutes
    for seed in range(pairs):
        if seed % k != i:
            continue
        for a_pad in (1, 2):
            if (seed, a_pad) in done or time.time() > end:
                continue
            r = game(str(R.SNES_ROM), seed, options(a if a_pad == 1 else b), options(b if a_pad == 1 else a))
            t = r["pad1_team"] if a_pad == 1 else 1 - r["pad1_team"]
            r.update(a=a, b=b, a_pad=a_pad, a_gf=r["goals"][t], a_ga=r["goals"][1 - t], a_sf=r["shots"][t], a_sa=r["shots"][1 - t])
            with open(path, "a") as f:
                f.write(json.dumps(r) + "\n")
            print(seed, a_pad, r["goals"], r["shots"], r["persons"], flush=True)


def report(runs):
    import statistics as S
    for run in runs:
        rows = [json.loads(l) for p in sorted((RUNS / run).glob("vs.p*of*.jsonl")) for l in open(p)]
        rows = [r for r in rows if r["done"]]
        by = {}
        for r in rows:
            by.setdefault(r["seed"], {})[r["a_pad"]] = r
        pairs = [v for v in by.values() if len(v) == 2]
        if not rows:
            continue
        print(f"{run}: A = '{rows[0]['a']}'  B = '{rows[0]['b']}'; {len(rows)} games, {len(pairs)} pairs")
        for label, fn in (("goals A less B", lambda r: r["a_gf"] - r["a_ga"]), ("A's goals", lambda r: r["a_gf"]), ("B's goals", lambda r: r["a_ga"]),
                          ("shots A less B", lambda r: r["a_sf"] - r["a_sa"])):
            d = [(fn(v[1]) + fn(v[2])) / 2 for v in pairs]
            if len(d) > 1:
                print(f"   {label:16s} {S.mean(d):+.2f} +- {S.stdev(d) / len(d) ** 0.5:.2f} a game")
        w = Counter("A" if r["a_gf"] > r["a_ga"] else "B" if r["a_gf"] < r["a_ga"] else "tie" for r in rows)
        home = [r["goals"][0] - r["goals"][1] for r in rows]
        print(f"   A wins {w['A']}, B wins {w['B']}, ties {w['tie']}; Home less Away {S.mean(home):+.2f} goals a game; "
              f"a person's skater on both teams in {min(min(r['persons'][:2]) / max(1, r['persons'][2]) for r in rows):.0%} of checks at least")


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(sys.argv[2:])
    else:
        rest = sys.argv[5:]
        part = next((x[7:] for x in rest if x.startswith("--part=")), "0/1")
        mins = next((float(x) for x in rest if not x.startswith("--")), 1e9)
        play(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), mins, part)
