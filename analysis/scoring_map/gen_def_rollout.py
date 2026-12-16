"""The bot's defending played out from the same moments (2026-12-12, the user: defence next; gen_ea_rollout.py's idea
with a bot on each pad). GENS Bot BASE plays itself, Home on pad 1 and Away on pad 2. At each moment where Away's
carrier brings the puck over Home's blue line, the game is kept in memory and played on WINDOW frames on SEEDS seed
words each, Home's defending by each version in VARIANTS (the attackers the same bot every time). Counted: goals
against and for, Away's shots, the frames until Home has the puck, Home's penalties. The game then goes on from the
moment as BASE played it. States stay in memory; a line per moment goes to RUN/def_rollout.jsonl.

  python gen_def_rollout.py play RUN GAMES [FIRST]     (gentle mode; a second process: its own RUN and FIRST)
  python gen_def_rollout.py report RUN [RUN ...]

NHL94_DEF_VARIANTS: names from VARIANTS, separated by ; (default: all).
"""
import copy
import json
import os
import sys
from collections import Counter

from bot import Bot
from bot_run import C2PLAYER, CONT2TEAM, MAX_FRAMES, RETAIL, SCORE, STATS
from emu import Emu
from lowload import breathe, gentle
from paths import RUNS, WORK

BASE = 114
WINDOW, SEEDS, COOL, LINE = 300, 4, 200, 178
R = lambda k: 0xB04A + k * 0x80   # noqa: E731
# a variant: the Home bot's settings changed from the moment on
VARIANTS = {
    # trial 118 (2026-12-15): on a shot at our net, the goalie into its line; C as it arrives
    # (the shot's speed toward the net, not its speed: shots across from the side come in at 1.7-3.5 a frame)
    "goalie into the shot's line": {"gk_cfg": {"shot_line": True, "sl_speed": 1.2}},
    "shot's line and C as it arrives": {"gk_cfg": {"shot_line": True, "sl_speed": 1.2, "sl_c": 6}},
    "C as it arrives": {"gk_cfg": {"sl_speed": 1.2, "sl_c": 6}},
    "shot's line, fast shots only": {"gk_cfg": {"shot_line": True, "sl_speed": 2.0}},
    # trial 117 (2026-12-15): in goal while their pass crosses our zone, the goalie on the line to the receiver
    "goalie to the receiver": {"gk_cfg": {"pass_lead": 1.0}},
    "goalie halfway to the receiver": {"gk_cfg": {"pass_lead": 0.5}},
    "goalie to the receiver, 8 out": {"gk_cfg": {"pass_lead": 1.0, "pl_depth": 8.0}},
    "goalie to the receiver, slower passes": {"gk_cfg": {"pass_lead": 1.0, "pl_speed": 1.2}},
    # 2026-12-14: the goalie as before the near-post rule (following the puck behind the goal line)
    "goalie follows behind the line": {"gk_cfg": {"post_line": None}},
    # the goalie taken against a carrier close in at any heading (the user's side-to-side move: not "coming in")
    "goalie, sideways too": {"gk_cfg": {"side_out": 80, "side_mid": 100}},
    "goalie, sideways too, narrow": {"gk_cfg": {"side_out": 80, "side_mid": 70}},
    "goalie, sideways too, 60 out": {"gk_cfg": {"side_out": 60, "side_mid": 100}},
    # the goalie leading a carrier who cuts across close in (cross-crease goals)
    "goalie leads 5": {"gk_cfg": {"lead": 5}},
    "goalie leads 10": {"gk_cfg": {"lead": 10}},
    "goalie leads 10, on the line": {"gk_cfg": {"lead": 10, "depth": 8.0}},
    # their pass answered: B to the skater nearest where the puck is going, then at the receiver with a burst
    "pass react": {"react_cfg": {"on": True}},
    "pass react, no burst": {"react_cfg": {"on": True, "burst": (999, 999)}},
    "pass react, puck only": {"react_cfg": {"on": True, "hit": 0}},
    # the receiver covered before the goalie is taken (people: 4% of slot passes one-timed with the defender on him)
    "cover first": {"cover113": True, "cover_cfg": {"mate": None}, "gk_cfg": {"yield": 50}},
    "cover first, on him": {"cover113": True, "cover_cfg": {"mate": None, "off": 4, "there": 3, "burst": 25}, "gk_cfg": {"yield": 50}},
    "cover first, goalie late": {"cover113": True, "cover_cfg": {"mate": None}, "gk_cfg": {"yield": 30}},
    "goalie leaves at a pass": {"gk_cfg": {"stay": 0}},                 # as 112 was until 2026-12-12 (the base stays: "stay" 160)
    "goalie on a pass threat": {"gk_cfg": {"pt_zone": 178}},            # taken too when a receiver waits in the slot
    "goalie on a pass threat, tight": {"gk_cfg": {"pt_zone": 140, "pt_slot": 80, "pt_mid": 45}},
    "goalie from farther": {"gk_cfg": {"out": 170, "mid": 110}},        # (the base 112: within 120 out, 70 of the middle)
    "goalie 20 out": {"gk_cfg": {"depth": 20.0}},                       # (the base: 14 out on the line to the puck)
    "goalie 10 out": {"gk_cfg": {"depth": 10.0}},
    "goalie, any heading": {"gk_cfg": {"in": -9.0}},                    # (the base: only a carrier coming in)
    "cover": {"cover113": True},                                        # the one-timer's receiver covered (bot.COVER113)
    "cover, always": {"cover113": True, "cover_cfg": {"mate": None}},   # even with none of ours on the carrier
    "slot hold": {"v91": True},                                         # version 91's slot hold in the pass lane
    "slot hold, rush back": {"v91": True, "v97": True},                 # and 97's way back on their rush
    "goalie, alone": {"gk112": True},                                   # the goalie taken against a carrier in alone (bot.GK112)
    "goalie, any": {"gk112": True, "gk_cfg": {"alone": False}},        # against any carrier coming in up the middle
    "goalie, alone, deep": {"gk112": True, "gk_cfg": {"depth": 6.0}},
    "imitate": {"def111": True},                                        # people's defending followed (bot.DEF111)
    "imitate, no B": {"def111": True, "def_cfg": {"b": False}},
    "imitate, d-pad only": {"def111": True, "def_cfg": {"b": False, "c": False}},
}
if os.environ.get("NHL94_DEF_VARIANTS"):
    VARIANTS = {k: VARIANTS[k] for k in os.environ["NHL94_DEF_VARIANTS"].split(";") if k != "none"}


def fork(b, **change):
    """A copy of the bot with its own state and an empty log."""
    log, b.log = b.log, []
    c = copy.deepcopy(b)
    b.log = log
    for k, v in change.items():
        setattr(c, k, dict(getattr(c, k), **v) if isinstance(v, dict) else v)
    return c


def sw(e, a):
    v = e.w(a)
    return v - 0x10000 if v & 0x8000 else v


def owner(e):
    return e.b(R(14) + 0x61) if e.b(R(14) + 0x60) == 0 else None


def play_out(e, state, seed, home, away):
    e.unserialize(state)
    e.setl(0xD066, seed)
    s0 = (e.w(SCORE[0]), e.w(SCORE[1]))
    pen0 = e.w(STATS[0] + 6)
    won, held = None, 0
    gf = ga = 0
    at = None
    for f in range(WINDOW):
        if e.b(0xFFF7) != 0:
            e.run(1)
            continue
        e.run(1, hold=home.step(e), hold2=away.step(e))
        o = owner(e)
        held = held + 1 if o is not None and o < 6 else 0
        if won is None and held >= 8:
            won = f
        s1 = (e.w(SCORE[0]), e.w(SCORE[1]))
        if s1 != s0:
            gf, ga, at = s1[0] - s0[0], s1[1] - s0[1], f
            break
    last = next((x for x in reversed(away.log) if x["ev"] in ("shot", "strike")), None)
    by = (last.get("kind", "one-timer") if last else "none") if ga else None      # the shot that scored
    me = next((k for k in range(6) if e.b(R(k) + 0x62) & 8), None)
    ev = Counter(x["ev"] for x in home.log if x["ev"].startswith("def ") or x["ev"] in ("gk take", "gk pass", "gk shot", "gk save", "cover", "slot hold", "rush back", "switch", "backcheck", "poke", "corner press"))
    return dict(gf=gf, ga=ga, at=at, won=won, pen=e.w(STATS[0] + 6) - pen0,
                by=by, goalie=me is not None and e.b(R(me) + 0x35) == 0,
                shots=sum(1 for x in away.log if x["ev"] in ("shot", "strike")),
                kinds=dict(Counter(x.get("kind", "one-timer") for x in away.log if x["ev"] in ("shot", "strike"))), ev=dict(ev))


def game(e, start, seed, fh):
    e.unserialize(start)
    e.setl(0xD066, seed)
    home, away = Bot(0, BASE), Bot(1, BASE)
    e.setw(CONT2TEAM, 2)
    k = next(k for k in range(6, 12) if e.b(R(k) + 0x35) == 4)
    e.setb(R(k) + 0x62, e.b(R(k) + 0x62) | 8)
    e.setw(C2PLAYER, k)
    f = quiet = still = n = 0
    clock, cool, was_out = None, 0, True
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
        o = owner(e)
        if o is not None and 6 <= o < 12:
            # Home's net: Home attacks up the screen (toward smaller Y) in periods 1 and 3
            y = e.w(R(o) + 0x14)
            y = y - 0x10000 if y & 0x8000 else y
            gk = next((q for q in range(6, 12) if e.b(R(q) + 0x35) == 0), None)
            hs = None if gk is None else (1 if sw(e, R(gk) + 0x14) > 0 else -1)       # Home attacks toward Away's goalie
            out = 264 + hs * y if hs else None
            if out is not None:
                inside = out < LINE
                if inside and was_out and cool <= 0 and still < 30:
                    state = e.serialize()
                    rows = []
                    for j in range(SEEDS):
                        sd = (seed * 31 + f * 977 + j * 7919) & 0xFFFFFFFF
                        row = dict(base=play_out(e, state, sd, fork(home), fork(away)))
                        for name, ch in VARIANTS.items():
                            row[name] = play_out(e, state, sd, fork(home, **ch), fork(away))
                        rows.append(row)
                    x = e.w(R(o) + 0x00)
                    x = x - 0x10000 if x & 0x8000 else x
                    men = [sum(1 for q in range(t * 6, t * 6 + 6) if e.b(R(q) + 0x35) not in (0, 0xFF)
                               and 264 + hs * sw(e, R(q) + 0x14) < LINE + 40) for t in (0, 1)]
                    fh.write(json.dumps(dict(seed=seed, f=f, period=per, clock=c, across=hs * x, back=men[0], up=men[1], rows=rows)) + "\n")
                    fh.flush()
                    n += 1
                    cool = COOL
                    e.unserialize(state)
                was_out = not inside
        elif o is not None:
            was_out = True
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
    with open(out / "def_rollout.jsonl", "a") as fh:
        for g in range(first, games):
            seed = 0xC2B2AE35 * (g + 1) & 0xFFFFFFFF
            n, score = game(e, start, seed, fh)
            print(f"game {g + 1}: {score[0]}-{score[1]}, {n} moments", flush=True)


def report(runs):
    M = []
    for r in runs:
        p = RUNS / r / "def_rollout.jsonl"
        if p.exists():
            M += [json.loads(l) for l in open(p)]
    if not M:
        print("no moments")
        return
    names = [k for k in M[0]["rows"][0] if k != "base"]
    print(f"{len(M)} moments (their carrier over the blue line), {sum(len(m['rows']) for m in M)} play-outs a version ({WINDOW} frames each)")

    def rate(L, v, key):
        Rw = [r[v] for m in L for r in m["rows"]]
        return sum(key(r) for r in Rw) / len(Rw)

    def line(title, L):
        if len(L) < 8:
            return
        print(f"  {title}: {len(L)} moments")
        for v in ["base"] + names:
            txt = (f"    {v:22s} goal against {100 * rate(L, v, lambda r: r['ga']):5.1f}%, for {100 * rate(L, v, lambda r: r['gf']):4.1f}%; "
                   f"their shots {rate(L, v, lambda r: r['shots']):.2f}; the puck won {100 * rate(L, v, lambda r: r['won'] is not None):3.0f}%; "
                   f"penalties {100 * rate(L, v, lambda r: r['pen']):4.1f}%")
            if v != "base":
                D = [sum((r[v]["gf"] - r[v]["ga"]) - (r["base"]["gf"] - r["base"]["ga"]) for r in m["rows"]) / len(m["rows"]) for m in L]
                mu = sum(D) / len(D)
                se = (sum((d - mu) ** 2 for d in D) / max(1, len(D) - 1) / len(D)) ** 0.5
                S = [sum(r[v]["shots"] - r["base"]["shots"] for r in m["rows"]) / len(m["rows"]) for m in L]
                ms = sum(S) / len(S)
                ss = (sum((d - ms) ** 2 for d in S) / max(1, len(S) - 1) / len(S)) ** 0.5
                foll = rate(L, v, lambda r: r["ev"].get("def start", 0) + r["ev"].get("cover", 0) + r["ev"].get("slot hold", 0))
                txt += f"; net against the base {100 * mu:+.1f} +- {100 * se:.1f} goals, shots {ms:+.2f} +- {ss:.2f}; spells begun {foll:.1f}"
            print(txt)
    line("all", M)
    D = [m for m in M if any(r["base"].get("kinds", {}).get("deke") for r in m["rows"])]
    line("entries where the base faced a deke", D)
    line("entries where the base faced a one-timer", [m for m in M if any(r["base"].get("kinds", {}).get("one-timer") for r in m["rows"])])
    line("Home's men back: 0-2", [m for m in M if m["back"] <= 2])
    line("Home's men back: 3+", [m for m in M if m["back"] >= 3])
    B = [r["base"] for m in M for r in m["rows"]]
    if any("by" in r for r in B):
        G = [r for r in B if r["ga"]]
        print(f"goals against (base) by the shot that scored: {dict(Counter(r.get('by') for r in G).most_common())}; "
              f"Home's own skater the goalie at the goal: {sum(1 for r in G if r.get('goalie'))} of {len(G)}")
        print("what Home's defence did in a play-out (events a play-out), goal against / none:",
              {k: (round(sum(r["ev"].get(k, 0) for r in G) / max(1, len(G)), 2), round(sum(r["ev"].get(k, 0) for r in B if not r["ga"]) / max(1, len(B) - len(G)), 2))
               for k in ("gk take", "gk pass", "gk shot", "gk save", "cover", "slot hold", "rush back", "switch", "backcheck", "poke")})
    print("their shots by kind (base):", dict(sum((Counter(r["base"]["kinds"]) for m in M for r in m["rows"]), Counter()).most_common(8)))


if __name__ == "__main__":
    if sys.argv[1] == "play":
        play(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    else:
        report(sys.argv[2:])
