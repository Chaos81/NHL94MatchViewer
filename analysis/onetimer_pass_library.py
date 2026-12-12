"""People's one-timer passes as a library for the bots (2026-12-12, the user: mimic how people score; the bots'
frame-by-frame imitation of carried-in goals, GENS Bot 105 / SNES Bot 6, passes for a one-timer half as often as
before). Every pass by a person that became a one-timer (the match file's passes with result "one-timer") on the
computer's goalie, at the frame it left: where the passer and the receiver stood, the goalie, how open the lane was,
and whether the one-timer scored. A row: [passer out, passer across, receiver out, receiver across, the goalie across,
the nearest skater of theirs to the pass's line (40 at most), the nearest to the receiver (40 at most), goal 0/1],
the attacker's frame, mirrored so the receiver is to the passer's right.

  python analysis/onetimer_pass_library.py snes|genesis [FOLDER ...] [--out=PATH]

Prints counts and rates only (no names)."""
import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tools")]
import xg  # noqa: E402
from share_game import load_js_object  # noqa: E402
from skill_traits import files, use  # noqa: E402

K = 12
DIG = "0123456789abcdefghijklmnopqrstuvwxyz"
CAP = 40


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy or 1
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def rows(m, why):
    pos, role, ros = m["pos"], m["role"], m["roster"]
    shots = {s["f"]: s for s in m["shotList"] if s.get("kind") == "one-timer"}
    for p in m["passes"]:
        if p.get("result") != "one-timer" or not p.get("human"):
            continue
        s = shots.get(p.get("known"))
        if s is None:
            why["no shot found"] += 1
            continue
        if "gTake" in s or s.get("gctl") == "human":
            why["a person's goalie"] += 1
            continue
        f, team = p["f"], p["team"]
        slot = lambda idx: next((k for k in range(team * 6, team * 6 + 6)  # noqa: E731
                                 if ros[f * K + k] in DIG and DIG.index(ros[f * K + k]) == idx), None)
        a, b = slot(p["idx"]), slot(p["to"])
        opp = range((1 - team) * 6, (1 - team) * 6 + 6)
        gk = next((r for r in opp if role[f * K + r] == "0"), None)
        if a is None or b is None or gk is None:
            why["players not found"] += 1
            continue
        sg = 1 if xg.attacks_top(m, f, team) else -1
        xy = lambda r: (pos[(f * K + r) * 2], pos[(f * K + r) * 2 + 1])  # noqa: E731
        (ax, ay), (bx, by), (gx, _) = xy(a), xy(b), xy(gk)
        mir = 1 if bx >= ax else -1                  # the screen mirrored so the receiver is at the passer's right
        sk = [xy(r) for r in opp if r != gk and role[f * K + r] not in ("0", "-", " ")]
        lane = min([seg_dist(x, y, ax, ay, bx, by) for x, y in sk] + [CAP])
        cover = min([math.hypot(x - bx, y - by) for x, y in sk] + [CAP])
        why["kept"] += 1
        yield [round(264 - sg * ay, 1), round(mir * ax, 1), round(264 - sg * by, 1), round(mir * bx, 1), round(mir * gx, 1),
               round(lane, 1), round(cover, 1), int(s["result"] == "goal")]


def main(args):
    out = next((a.split("=", 1)[1] for a in args if a.startswith("--out=")), None)
    args = [a for a in args if not a.startswith("--")]
    system, args = args[0], args[1:]
    if not args:
        home = Path.home() / "Documents"
        args = [str(home / "NHL94 Viewer" / "matches"), str(home / "NHL94 Site Games" / "matches")]
    R, why, games = [], Counter(), 0
    for fn in files(args):
        if not use(fn, system):
            continue
        m = json.loads(load_js_object(fn))
        if m.get("system", "genesis") != system:
            continue
        games += 1
        R += list(rows(m, why))
    g = sum(r[7] for r in R)
    print(f"{system}: {games} games; one-timer passes by people: {dict(why)}; goals {g} of {len(R)} ({100 * g / max(1, len(R)):.1f}%)")

    def table(title, key, edges):
        print("  " + title)
        for lo, hi in zip(edges, edges[1:]):
            S = [r for r in R if lo <= key(r) < hi]
            if S:
                print(f"     {lo:>5} to {hi:<5} {len(S):4d} passes, {sum(r[7] for r in S):3d} goals ({100 * sum(r[7] for r in S) / len(S):.0f}%)")
    table("receiver out", lambda r: r[2], [0, 30, 45, 60, 80, 110, 300])
    table("receiver across from the passer (the pass's width)", lambda r: r[3] - r[1], [0, 25, 50, 80, 120, 300])
    table("receiver across (the passer's side -, past the middle +)", lambda r: r[3], [-200, -40, -15, 0, 15, 40, 200])
    table("the goalie across from the receiver (+ the receiver beyond him)", lambda r: r[3] - r[4], [-100, -10, 0, 10, 20, 35, 200])
    table("passer out", lambda r: r[0], [-40, 30, 60, 90, 130, 400])
    table("nearest skater of theirs to the pass's line", lambda r: r[5], [0, 5, 10, 20, 40, 41])
    table("nearest skater of theirs to the receiver", lambda r: r[6], [0, 8, 15, 25, 40, 41])
    if out:
        Path(out).write_text(json.dumps(R, separators=(",", ":")))
        print(f"{len(R)} passes -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
