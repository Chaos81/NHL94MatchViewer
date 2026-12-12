"""People's Genesis EA Specials frame by frame, for the Genesis bot (2026-12-12, the user: "Next thing we can try with
GENS is EA Specials. These will be tricky"). The EA Special (docs/SCORING_GENESIS_EA.md): a wrist shot from the side,
aimed at the far post, that comes off the computer's goalie loose toward the shooter's side while the goalie slides on
toward the far post; the shooter skates on, claims it and shoots at once inside the near post. The converter marks the
attempts (`flip`) and the same team's shot that followed (`afterFlip`).

Every attempt by a person with the match file's controller bytes (`pad` / `pad2`), on the computer's goalie: per
attempt each of the last FRAMES samples before the first shot as gen_play_frames.py's rows [out, across, speed across,
speed in, the goalie across, the puck beside him, d-pad side, d-pad in, C], mirrored by hand so every shooter is a
left-hander; their skaters at the release as [out, across]; then the samples from the shot to the follow-up (or AFTER of them) as [the puck out, the puck across, the
shooter out, the shooter across, the goalie across, d-pad side, d-pad in, C, who has the puck: 1 the shooter, 0 loose,
-1 another]; and what came of it: the first shot's result, a follow-up or not and by whom, a goal.

  python analysis/gen_ea_library.py [FOLDER ...] [--out=PATH]

Prints counts only (no names)."""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tools")]
import xg  # noqa: E402
from share_game import load_js_object  # noqa: E402
from skill_traits import files  # noqa: E402

K = 12
DIG = "0123456789abcdefghijklmnopqrstuvwxyz"
UP, DOWN, LEFT, RIGHT, C_BIT = 0x01, 0x02, 0x04, 0x08, 0x20
FRAMES, AFTER = 70, 150


def rows(m, why):
    N = len(m["t"])
    pos, puck, role, ros, owner, t = m["pos"], m["puck"], m["role"], m["roster"], m["owner"], m["t"]
    pads = {m.get("padTeam", -1): m.get("pad"), m.get("pad2Team", -1): m.get("pad2")}
    shots = m["shotList"]
    for i, s in enumerate(shots):
        if not s.get("flip"):
            continue
        team, f = s["team"], s["f"]
        w = pads.get(team)
        if not s.get("human") or not w:
            why["no presses (the computer's, or no pad kept)"] += 1
            continue
        if "gTake" in s or s.get("gctl") == "human":
            why["a person's goalie"] += 1
            continue
        if f < FRAMES + 8:
            continue
        k = next((k for k in range(team * 6, team * 6 + 6) if ros[f * K + k] in DIG and DIG.index(ros[f * K + k]) == s["idx"]), None)
        gk = next((r for r in range((1 - team) * 6, (1 - team) * 6 + 6) if role[f * K + r] == "0"), None)
        if k is None or gk is None:
            continue
        follow = next((x for x in shots[i + 1:] if x.get("afterFlip") and x["team"] == team and 0 < t[x["f"]] - t[f] <= 2000), None)
        sg = 1 if xg.attacks_top(m, f, team) else -1
        hm = 1 if m["mirror"][f * K + k] != "1" else -1
        xy = lambda q, r: (pos[(q * K + r) * 2], pos[(q * K + r) * 2 + 1])  # noqa: E731
        press = lambda q: [hm * sg * ((1 if w[q] & RIGHT else 0) - (1 if w[q] & LEFT else 0)),  # noqa: E731
                           sg * ((1 if w[q] & UP else 0) - (1 if w[q] & DOWN else 0)), int(bool(w[q] & C_BIT))]
        fr = []
        for q in range(f - FRAMES, f + 1):
            (x, y), (bx, by), (gx, _) = xy(q, k), xy(q - 6, k), xy(q, gk)
            fr.append([round(264 - sg * y, 1), round(hm * sg * x, 1), round(hm * sg * (x - bx) / 6, 2), round(sg * (y - by) / 6, 2),
                       round(hm * sg * gx, 1), round(hm * sg * (puck[3 * q] - x), 1)] + press(q))
        end = min(N - 1, (follow["f"] + 12) if follow else f + AFTER)
        after = []
        for q in range(f + 1, end + 1):
            (x, y), (gx, _) = xy(q, k), xy(q, gk)
            after.append([round(264 - sg * puck[3 * q + 1], 1), round(hm * sg * puck[3 * q], 1), round(264 - sg * y, 1), round(hm * sg * x, 1),
                          round(hm * sg * gx, 1)] + press(q) + [1 if owner[q] == k else 0 if owner[q] is None or owner[q] < 0 else -1])
        same = bool(follow) and follow["idx"] == s["idx"]
        # their skaters at the release, mirrored as the shooter is: [out, across] each (who can get to the rebound first)
        opp = [[round(264 - sg * xy(f, r)[1], 1), round(hm * sg * xy(f, r)[0], 1)] for r in range((1 - team) * 6, (1 - team) * 6 + 6)
               if r != gk and role[f * K + r] not in ("0", "-", " ")]
        goal = "first shot" if s["result"] == "goal" else "follow-up" if follow and follow["result"] == "goal" else None
        why["kept"] += 1
        yield dict(net="top" if sg > 0 else "bottom", left=hm == 1, first=s["result"], after_first=s.get("after"),
                   follow=None if not follow else "shooter" if same else "teammate", follow_at=None if not follow else follow["f"] - f,
                   goal=goal, opp=opp, speed=round((fr[-1][2] ** 2 + fr[-1][3] ** 2) ** 0.5, 2), fr=fr, post=after)


def main(args):
    out = next((a.split("=", 1)[1] for a in args if a.startswith("--out=")), None)
    args = [a for a in args if not a.startswith("--")]
    if not args:
        home = Path.home() / "Documents"
        args = [str(home / "NHL94 Viewer" / "matches"), str(home / "NHL94 Site Games" / "matches")]
    T, why, games, with_ = [], Counter(), 0, 0
    for fn in files(args):
        sm = fn.with_name(fn.stem + ".summary.json")       # practice games against the computer count here (the user's 2v2
        if sm.exists() and json.loads(sm.read_text(encoding="utf-8")).get("bot"):   # EA games); games against the bot don't
            continue
        m = json.loads(load_js_object(fn))
        if m.get("system", "genesis") != "genesis":
            continue
        games += 1
        n = len(T)
        T += list(rows(m, why))
        with_ += len(T) > n
    print(f"{games} Genesis games, {with_} with a kept attempt; EA Special attempts: {dict(why)}")

    def tab(title, key):
        C = Counter(key(a) for a in T)
        G = Counter(key(a) for a in T if a["goal"] == "follow-up")
        print("  " + title + ": " + "; ".join(f"{k}: {C[k]} ({G[k]} scored on the follow-up)" for k in sorted(C, key=str)))
    print(f"  goals: on the follow-up {sum(a['goal'] == 'follow-up' for a in T)}, the first shot straight in {sum(a['goal'] == 'first shot' for a in T)}, of {len(T)}")
    tab("the first shot", lambda a: a["first"])
    tab("after the first shot", lambda a: str(a["after_first"]))
    tab("a follow-up shot", lambda a: str(a["follow"]))
    tab("net", lambda a: a["net"])
    tab("the shooter", lambda a: "left-handed" if a["left"] else "right-handed")
    tab("his side at the release (mirrored: + his forehand side)", lambda a: "forehand side" if a["fr"][-1][1] > 0 else "backhand side")
    tab("out at the release", lambda a: "%3d-%d" % (a["fr"][-1][0] // 15 * 15, a["fr"][-1][0] // 15 * 15 + 15))
    tab("across at the release (from the middle)", lambda a: "%3d-%d" % (abs(a["fr"][-1][1]) // 15 * 15, abs(a["fr"][-1][1]) // 15 * 15 + 15))
    tab("speed at the release (a frame)", lambda a: "%.1f-%.1f" % (a["speed"] // 0.4 * 0.4, a["speed"] // 0.4 * 0.4 + 0.4))
    tab("the follow-up, frames after the first shot", lambda a: "none" if a["follow_at"] is None else "%3d-%d" % (a["follow_at"] // 20 * 20, a["follow_at"] // 20 * 20 + 20))
    if out:
        Path(out).write_text(json.dumps(T, separators=(",", ":")))
        print(f"{len(T)} attempts -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
