"""People's Genesis defending frame by frame, for the Genesis bot (2026-12-12, the user: defence next, by imitation,
as the scoring was: gen_play_frames.py). From the match files' controller bytes (`pad` / `pad2`, one a sample: $20 C,
$10 B, $08 Right, $04 Left, $02 Down, $01 Up).

A spell: the other side has the puck inside the defender's blue line (a loose puck up to GAP samples between two of
their touches stays in the spell), the defender a person whose presses were recorded, his own skater not the goalie.
It ends when his side has the puck, the puck leaves the zone, or play stops. Per sample, in the defender's frame (out
from his own net, across to the right as he looks up the ice from it; not mirrored: the bot adds the mirror image):

  [carrier out, carrier across, carrier speed across, speed out, his skater out, across, speed across, speed out,
   d-pad across, d-pad out, C, B, switched (his controlled skater changed this sample)]

and per spell how it ended ("won": his side next with the puck; "out": it left the zone; "shot": a shot against in the
spell or within AFTER samples; "goal"), the xG against, the opponent (person / computer) and a number for the person
(no names: `who` counts people in the order met).

  python analysis/gen_defence_library.py [FOLDER ...] [--frames=OUT.json]

Prints counts only (no names)."""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tools")]
import xg  # noqa: E402
from share_game import load_js_object  # noqa: E402
from skill_traits import files, use  # noqa: E402

K = 12
UP, DOWN, LEFT, RIGHT, B_BIT, C_BIT = 0x01, 0x02, 0x04, 0x08, 0x10, 0x20
ZONE, NET = 89, 264            # the blue lines at Y = +/-89; the goal lines' Y as gen_play_frames.py has it
GAP, AFTER, MIN, LAG = 20, 60, 24, 6


def spells(m):
    N = len(m["t"])
    pos, puck, role, owner, ctrl = m["pos"], m["puck"], m["role"], m["owner"], m["ctrl"]
    clock, per = m["clock"], m["period"]
    pads = {m.get("padTeam", -1): m.get("pad"), m.get("pad2Team", -1): m.get("pad2")}
    shots = {}
    for s in m["shotList"]:
        shots.setdefault(s["team"], []).append(s)
    xy = lambda q, r: (pos[(q * K + r) * 2], pos[(q * K + r) * 2 + 1])  # noqa: E731
    for team in (0, 1):
        w = pads.get(team)
        if not w:
            continue
        opp_person = bool(pads.get(1 - team))
        mine, theirs = range(team * 6, team * 6 + 6), range((1 - team) * 6, (1 - team) * 6 + 6)
        q = LAG + 1
        while q < N - 1:
            if owner[q] not in theirs:
                q += 1
                continue
            sg = 1 if xg.attacks_top(m, q, team) else -1        # he attacks up: his own net at -NET
            inzone = lambda f: -sg * puck[3 * f + 1] > ZONE      # noqa: E731
            if not inzone(q):
                q += 1
                continue
            a, last, end = q, q, None
            while q < N - 1:
                o = owner[q]
                if per[q] != per[a] or clock[q] > clock[a]:
                    end = "stop"
                    break
                if o in mine:
                    end = "won"
                    break
                if not inzone(q):
                    end = "out"
                    break
                if o in theirs:
                    last = q
                elif q - last > GAP:
                    end = "loose"
                    break
                q += 1
            b = q
            if end is None or b - a < MIN:
                q = max(q, a + 1)
                continue
            sh = [s for s in shots.get(1 - team, []) if a <= s["f"] <= b + AFTER]
            fr, sw, gk = [], 0, 0
            car = owner[a]
            for f in range(a, b):
                c = ctrl[f] >> (team * 6) & 63
                k = next((team * 6 + i for i in range(6) if c >> i & 1), None)
                if owner[f] in theirs:
                    car = owner[f]
                if k is None:
                    fr = None
                    break
                kb = next((team * 6 + i for i in range(6) if (ctrl[f - 1] >> (team * 6) & 63) >> i & 1), None)
                (cx, cy), (bx, by), (x, y), (px, py) = xy(f, car), xy(f - LAG, car), xy(f, k), xy(f - LAG, k)
                goalie = role[f * K + k] == "0"
                gk += goalie
                sw += k != kb
                fr.append([round(NET + sg * cy, 1), round(sg * cx, 1), round(sg * (cx - bx) / LAG, 2), round(sg * (cy - by) / LAG, 2),
                           round(NET + sg * y, 1), round(sg * x, 1), round(sg * (x - px) / LAG, 2), round(sg * (y - py) / LAG, 2),
                           sg * ((1 if w[f] & RIGHT else 0) - (1 if w[f] & LEFT else 0)),
                           sg * ((1 if w[f] & UP else 0) - (1 if w[f] & DOWN else 0)),
                           int(bool(w[f] & C_BIT)), int(bool(w[f] & B_BIT)), int(k != kb), int(goalie)])
            if not fr:
                yield None, "no controlled skater"
                continue
            goal = any(s["result"] == "goal" for s in sh)
            yield dict(fr=fr, end="goal" if goal else "shot" if sh else end, how=end, xg=round(sum(s.get("xg") or 0 for s in sh), 3),
                       vs="person" if opp_person else "computer", team=team, switches=sw, goalie=gk), "kept"


def main(args):
    fout = next((a.split("=", 1)[1] for a in args if a.startswith("--frames=")), None)
    args = [a for a in args if not a.startswith("--")]
    if not args:
        home = Path.home() / "Documents"
        args = [str(home / "NHL94 Viewer" / "matches"), str(home / "NHL94 Site Games" / "matches")]
    T, why, games, who = [], Counter(), 0, {}
    for fn in files(args):
        if not use(fn, "genesis"):
            continue
        m = json.loads(load_js_object(fn))
        if m.get("system", "genesis") != "genesis" or not m.get("pad"):
            continue
        games += 1
        s = fn.with_name(fn.stem + ".summary.json")
        names = (json.loads(s.read_text(encoding="utf-8")).get("coaches") or [None, None]) if s.exists() else [None, None]
        for t, reason in spells(m):
            why[reason] += 1
            if t:
                key = (names[t["team"]] or "").strip().lower() or (fn.parent.parent.name, t["team"])
                t["who"] = who.setdefault(key, len(who))
                t["game"] = games
                T.append(t)
    print(f"{games} games with presses; spells:", dict(why), "; people:", len(who))
    for vs in ("person", "computer"):
        L = [t for t in T if t["vs"] == vs]
        if not L:
            continue
        n = len(L)
        print(f"against a {vs}: {n} spells, {sum(len(t['fr']) for t in L)} samples; ended "
              + ", ".join(f"{k} {100 * v / n:.0f}%" for k, v in Counter(t["end"] for t in L).most_common())
              + f"; xG against a spell {sum(t['xg'] for t in L) / n:.3f}; with the goalie some of it {sum(t['goalie'] > 0 for t in L)}"
              + f"; switches a spell {sum(t['switches'] for t in L) / n:.2f}")
        S = [r for t in L for r in t["fr"] if not r[13]]
        d = sorted(((r[0] - r[4]) ** 2 + (r[1] - r[5]) ** 2) ** 0.5 for r in S)
        print(f"   his skater: from the carrier (quartiles) {d[len(d) // 4]:.0f} / {d[len(d) // 2]:.0f} / {d[3 * len(d) // 4]:.0f}; "
              f"nearer his net than the carrier {100 * sum(r[4] < r[0] for r in S) / len(S):.0f}%; "
              f"C down {100 * sum(r[10] for r in S) / len(S):.1f}% of samples, B {100 * sum(r[11] for r in S) / len(S):.1f}%, "
              f"d-pad idle {100 * sum(not r[8] and not r[9] for r in S) / len(S):.0f}%")
    print("spells a person:", sorted(Counter(t["who"] for t in T).values(), reverse=True))
    if fout:
        Path(fout).write_text(json.dumps(T, separators=(",", ":")))
        print(f"{len(T)} spells, {sum(len(t['fr']) for t in T)} samples -> {fout}")


if __name__ == "__main__":
    main(sys.argv[1:])
