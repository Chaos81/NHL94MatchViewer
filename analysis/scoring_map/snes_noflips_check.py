"""NOSE4Web's "No flip passes" option on the SNES (2026-12-17): doinput .18's bit #$4000 / bne .t3 (Y with the puck:
assignment adumpin, the flip) a bne +0, and chk4shot's bne over jmp StartDumpIn (the computer's clear under pressure,
one time in four) a bra; retail $9F:C300 and $9E:DF07 (moved in the 2 MB and SA-1 builds).

person OUT.json   (NHL94_SNES_ROM=ROM) pad 1's cases from snes_harness's live state (retail: home on pad 1 attacking
    the top net, the centre with the puck, the other skaters parked away except one teammate), a row a frame: the
    carrier, the puck's height ($0DF9), the line change box (tmflags $17DE bit 3) and line (tmline $1796), the pad's
    skater's animation; run once per ROM (one emulator a process), then
compare ORIGINAL.json BUILD.json   side by side, and whether the rows are the same frame for frame.
games ROM OUT N FIRST   whole computer games (snes_60fps_cvc's start: any build), every release of the puck, the
    computer's dump-ins (dumpinplayer $0BA3 turning to the carrier), shots counted, who has the puck 40 frames later;
    NHL94_NOFLIP_SAVE=1 keeps the state from 6 frames before each dump-in (at most 40 a run)
replay ROM STATEDIR OUT.json   those moments played on ROM: what the same carrier does instead
"""
import json
import os
import sys
from pathlib import Path

import snes_harness as H
from snes_press_check import Rig, ME, MATE

SPA, PFLAGS, C1P, OPTLINE, TMFLAGS, TMLINE, LCPAD = 0x11A3, 0x1283, 0x19EC, 0x34C6, 0x17DE, 0x1796, 0x1D55
HOME_GOALIE = 5


def rows_of(rig, steps, opt=1, goalie=False, against=False):
    h, e = rig.h, rig.h.e
    e.unserialize(rig.start)
    e.setw(OPTLINE, opt)
    if opt:                   # the state was made with line changes off: lcpad ($1D55, per team) 0, as if a pad owned
        e.setw(LCPAD, 0xFFFF), e.setw(LCPAD + 2, 0xFFFF)     # the box; negative is no owner, as with them on
    me = ME
    if goalie:
        e.setw(PFLAGS + H.o(ME), e.w(PFLAGS + H.o(ME)) & ~8)
        e.setw(PFLAGS + H.o(HOME_GOALIE), e.w(PFLAGS + H.o(HOME_GOALIE)) | 8)
        e.setw(C1P, H.o(HOME_GOALIE))
        me = HOME_GOALIE
        for _ in range(6):
            e.setw(H.PUCKC, H.o(me))
            e.run(1)
    opp = None
    if against:          # the puck on a visiting skater put beside the pad's skater
        opp = 7
        x, y = h.sw(H.XPOS + H.o(ME)), h.sw(H.YPOS + H.o(ME))
        for _ in range(4):
            h.put(opp, x + 8, y + 6)
            e.setw(H.PUCKC, H.o(opp))
            e.run(1)
    out = []
    for a, n in steps:
        for _ in range(n):
            for k in range(12):
                if k not in (ME, MATE, H.GOALIE, HOME_GOALIE, opp):
                    h.put(k, -100 + 18 * k, h.park_y)
            e.run(1, hold=list(a))
            r = dict(puckc=h.sw(H.PUCKC), z=h.sw(H.PUCKZ), box=e.w(TMFLAGS) >> 3 & 1, line=e.w(TMLINE),
                     spa=e.w(SPA + H.o(me)), x=h.sw(H.XPOS + H.o(me)), y=h.sw(H.YPOS + H.o(me)))
            if opp is not None:
                r |= dict(ospa=e.w(SPA + H.o(opp)), ox=h.sw(H.XPOS + H.o(opp)), oy=h.sw(H.YPOS + H.o(opp)))
            out.append(r)
    return H.o(me), out


def summary(rows, me):
    first = lambda f: next((i + 1 for i, r in enumerate(rows) if f(r)), None)
    left = first(lambda r: r["puckc"] != me)
    return dict(left=left, zmax=max(r["z"] for r in rows[left - 1:left + 40]) if left else 0, kept=rows[-1]["puckc"] == me,
                box_opened=first(lambda r: r["box"]), box_end=rows[-1]["box"], line_end=rows[-1]["line"],
                line_changed=rows[-1]["line"] != rows[0]["line"])


SEL = (("SELECT",), 3)
CASES = [
    ("Y tapped 1 frame", [(("Y",), 1), ((), 80)], {}),
    ("Y tapped 3 frames", [(("Y",), 3), ((), 80)], {}),
    ("Y tapped 8 frames", [(("Y",), 8), ((), 80)], {}),
    ("Y tapped twice", [(("Y",), 3), ((), 12), (("Y",), 3), ((), 70)], {}),
    ("Y with UP", [(("Y", "UP"), 3), (("UP",), 80)], {}),
    ("Y with DOWN", [(("Y", "DOWN"), 3), (("DOWN",), 80)], {}),
    ("Y, line changes Off", [(("Y",), 3), ((), 80)], dict(opt=0)),
    ("B tapped (a pass)", [(("B",), 3), ((), 80)], {}),
    ("A tapped (a shot)", [(("A",), 3), ((), 80)], {}),
    ("A held 20 (a slapshot)", [(("A",), 20), ((), 70)], {}),
    ("Select (the line change box)", [SEL, ((), 60)], {}),
    ("Select, pick with Y (row 0)", [SEL, ((), 20), (("Y",), 3), ((), 80)], {}),
    ("Select, pick with B (row 1)", [SEL, ((), 20), (("B",), 3), ((), 80)], {}),
    ("Select, pick with A (row 2)", [SEL, ((), 20), (("A",), 3), ((), 80)], {}),
    ("Select, pick with Y held 10", [SEL, ((), 20), (("Y",), 10), ((), 80)], {}),
    ("Select, pick with Y, then Y again", [SEL, ((), 20), (("Y",), 3), ((), 40), (("Y",), 3), ((), 70)], {}),
    ("Select, pick with Y, then B (a pass)", [SEL, ((), 20), (("Y",), 3), ((), 40), (("B",), 3), ((), 70)], {}),
    ("Select twice (leave the box)", [SEL, ((), 20), SEL, ((), 60)], {}),
    ("goalie: Y tapped", [(("Y",), 3), ((), 80)], dict(goalie=True)),
    ("goalie: B tapped", [(("B",), 3), ((), 80)], dict(goalie=True)),
    ("no puck: Y tapped beside a carrier (hold)", [(("Y",), 3), ((), 60)], dict(against=True)),
    ("no puck: Y held 30 beside a carrier", [(("Y",), 30), ((), 40)], dict(against=True)),
    ("no puck: B tapped beside a carrier", [(("B",), 3), ((), 60)], dict(against=True)),
    ("no puck: A tapped beside a carrier", [(("A",), 3), ((), 60)], dict(against=True)),
]
SPOTS = [((0, 0), (60, 60)), ((-60, -120), (60, -60)), ((40, 120), (-50, 150)), ((80, -40), (-80, 0)),
         ((-30, 60), (40, 100)), ((0, -180), (70, -150))]


def person(out):
    from lowload import gentle
    gentle()
    res = {}
    rigs = [Rig(me, mate) for me, mate in SPOTS]
    for rig in rigs:          # one core a process: only the last emulator made gets the pad presses; each placement's
        rig.h = rigs[-1].h    # start state is played on it
    for name, steps, kw in CASES:
        got = []
        for rig in rigs:
            me, rows = rows_of(rig, steps, **kw)
            got.append(dict(summary(rows, me), rows=rows))
        res[name] = got
    Path(out).write_text(json.dumps(dict(rom=Path(os.environ.get("NHL94_SNES_ROM", "retail")).name, res=res)))


def compare(fa, fb):
    a, b = json.loads(Path(fa).read_text()), json.loads(Path(fb).read_text())
    print(a["rom"], "against", b["rom"])
    for name in a["res"]:
        X, Y = a["res"][name], b["res"][name]
        same = sum(x["rows"] == y["rows"] for x, y in zip(X, Y))
        f = lambda S: (f"kept {sum(s['kept'] for s in S)}, lifted (z>8) {sum(1 for s in S if s['left'] and s['zmax'] > 8)} "
                       f"(zmax {max(s['zmax'] for s in S)}), box {sum(1 for s in S if s['box_opened'])}, open at end "
                       f"{sum(s['box_end'] for s in S)}, line changed {sum(s['line_changed'] for s in S)}")
        print(f"- {name}: same rows {same}/{len(X)}; orig: {f(X)}; build: {f(Y)}")


# ---- whole computer games on any build (retail, 2 MB, SA-1): every release, the computer's dump-ins ----------------
DUMPIN = 0x0BA3          # dumpinplayer: the dumping player's object x 2 from DumpInTarget, -1 none
FLIP_STATES, RING = 40, 6


def boot_game(rom, n):
    """snes_60fps_cvc.game's start: power-on, the menus (5-minute periods, penalties), START until the clock runs,
    Penalties On, No Offside, pads off, the random seed from the game number."""
    import menu_shots as M
    import snes_60fps_cvc as C
    e = M.emulator(rom)
    m = C.Mem(e, rom)
    tmp = Path("x_tmp_noflips")
    if m.sa1:
        M.play(e, f"w{1800 + 53 * n} START w240", tmp)
    else:
        M.play(e, f"w{1500 + 53 * n} START w240 START w240 DOWN*3 RIGHT*2 DOWN RIGHT*2 w30", tmp)
    M.play(e, "START w240 START w200 w2400", tmp)
    for _ in range(12):
        c = m.w(C.CLOCK)
        e.run(240)
        if m.w(C.CLOCK) != c and m.w(C.CLOCKSTOP) == 0:
            break
        e.run(4, hold=["START"])
        e.run(60)
    m.setw(C.OPTPEN, 2)
    C.computer_only(m)
    m.setw(C.SEED, (0x9E37 * (n + 1)) & 0xFFFF or 1)
    m.setw(C.SEED + 2, (0x7F4A * (n + 3)) & 0xFFFF or 1)
    return e, m


def watch_game(rom, out, n, save):
    import lowload
    import snes_60fps_cvc as C
    e, m = boot_game(rom, n)
    sw = lambda v: v - 0x10000 if v & 0x8000 else v          # noqa: E731
    shots = lambda t: sum(m.w(C.SHOTS_P + 4 * q + 2 * t) for q in range(3))   # noqa: E731
    carries, pending, ring, cur, frame, saved, still, lastc, mark, last = [], [], [], None, 0, 0, 0, None, 0, None
    dump_prev = sw(m.w(DUMPIN))
    info = dict(game=n, rom=Path(rom).name)
    while m.w(C.GSP) < 3 and frame < 220000:
        if frame % 300 == 0:
            C.computer_only(m)
            if m.w(C.CLOCK) > 300:
                m.setw(C.CLOCK, 300)
        c = m.w(C.CLOCK)
        st = (c, m.w(C.GSP), m.w(H.XPOS + 2 * 14), m.w(H.YPOS + 2 * 14), m.w(H.XPOS), m.w(H.XPOS + 12))
        mark = mark + 1 if st == last else 0
        last = st
        if mark > 3 * 60 * 60:
            info["hang"] = dict(f=frame, clock=c, period=m.w(C.GSP))
            e.screenshot(Path(out) / f"hang_{Path(rom).stem}_{n}.png")
            break
        still = still + 1 if c == lastc else 0
        lastc = c
        pc = sw(m.w(H.PUCKC))
        if save and saved < FLIP_STATES and 0 <= pc < 24:
            ring.append(e.serialize())
            del ring[:-RING]
        dump = sw(m.w(DUMPIN))
        if cur is not None and dump == cur["obj"] and dump_prev != dump:
            cur["dumpin"] = frame - cur["f"]
            if save and saved < FLIP_STATES and len(ring) == RING:
                sd = Path(out) / "flip_states"
                sd.mkdir(parents=True, exist_ok=True)
                name = sd / f"dumpin_{Path(rom).stem}_{n}_{frame}.state"
                name.write_bytes(ring[0])
                name.with_suffix(".json").write_text(json.dumps(dict(rom=Path(rom).name, obj=cur["obj"], frames_before=RING, f=frame, game=n)))
                saved += 1
        dump_prev = dump
        if cur is not None and pc != cur["obj"]:
            k = cur["obj"] // 2
            x, y = sw(m.w(H.XPOS + 2 * k)), sw(m.w(H.YPOS + 2 * k))
            opp = range(6, 12) if k < 6 else range(6)
            near = min(abs(sw(m.w(H.XPOS + 2 * j)) - x) + abs(sw(m.w(H.YPOS + 2 * j)) - y) for j in opp)
            cur.update(len=frame - cur["f"], y=y, near=near, next=pc, shots0=shots(cur["team"]),
                       passes0=m.w(C.PASSES_T + 2 * cur["team"]) - (1 if cur.get("pass_seen") else 0))
            pending.append((frame, cur))
            cur = None
        if cur is None and 0 <= pc < 24:
            cur = dict(obj=pc, f=frame, team=0 if pc < 12 else 1)
        for f0, d in [x for x in pending if x[0] + 8 == frame]:
            d["pass_counted"] = m.w(C.PASSES_T + 2 * d["team"]) > d["passes0"]
        for f0, d in [x for x in pending if x[0] + 40 == frame]:
            nxt = sw(m.w(H.PUCKC))
            d["after40"] = "own" if 0 <= nxt < 24 and (nxt < 12) == (d["obj"] < 12) else "other" if 0 <= nxt < 24 else "loose"
            d["shot_counted"] = shots(d["team"]) > d["shots0"]
            carries.append(d)
        pending = [x for x in pending if x[0] + 40 > frame]
        e.run(1, hold=["START"] if still > 900 and frame % 60 < 4 else [])
        frame += 1
        if frame % 3600 == 0:
            lowload.breathe()
    info.update(frames=frame, reached_p4=m.w(C.GSP) >= 3, goals=[sum(m.w(C.GOALS_P + 4 * q + 2 * t) for q in range(3)) for t in (0, 1)],
                shots=[shots(0), shots(1)], flip_states=saved, carries=carries)
    return info


def games(rom, out, n, first):
    from lowload import gentle
    gentle()
    Path(out).mkdir(parents=True, exist_ok=True)
    save = os.environ.get("NHL94_NOFLIP_SAVE") == "1"
    with (Path(out) / "games.jsonl").open("a") as log:
        for g in range(first, first + n):
            log.write(json.dumps(watch_game(rom, out, g, save)) + "\n")
            log.flush()


def replay(rom, states, out):
    """Each saved moment (RING frames before an original's computer dump-in) played on ROM for 240 frames, pads off:
    what the same carrier does instead."""
    import lowload
    import menu_shots as M
    import snes_60fps_cvc as C
    lowload.gentle()
    e = M.emulator(rom)
    m = C.Mem(e, rom)
    sw = lambda v: v - 0x10000 if v & 0x8000 else v          # noqa: E731
    shots = lambda t: sum(m.w(C.SHOTS_P + 4 * q + 2 * t) for q in range(3))   # noqa: E731
    res = []
    for sj in sorted(Path(states).glob("*.json")):
        meta = json.loads(sj.read_text())
        e.unserialize(sj.with_suffix(".state").read_bytes())
        obj = meta["obj"]
        t = 0 if obj < 12 else 1
        d = dict(state=sj.stem, obj=obj)
        s0, rel = shots(t), None
        p0 = m.w(C.PASSES_T + 2 * t)
        for f in range(240):
            pc = sw(m.w(H.PUCKC))
            e.run(1)
            if sw(m.w(DUMPIN)) == obj and "dumpin" not in d:
                d["dumpin"] = f + 1
            pc2 = sw(m.w(H.PUCKC))
            if rel is None and pc == obj and pc2 != obj:
                rel = f + 1
                d.update(release_f=rel, to=pc2)
            if rel is not None and f + 1 == rel + 8:
                d["pass_counted"] = m.w(C.PASSES_T + 2 * t) > p0
            if rel is not None and f + 1 == rel + 40:
                n2 = sw(m.w(H.PUCKC))
                d["after40"] = "own" if 0 <= n2 < 24 and (n2 < 12) == (obj < 12) else "other" if 0 <= n2 < 24 else "loose"
                d["shot_counted"] = shots(t) > s0
                break
        if rel is None:
            d["still_carrying"] = sw(m.w(H.PUCKC)) == obj
        res.append(d)
        lowload.breathe()
    Path(out).write_text(json.dumps(dict(rom=Path(rom).name, res=res)))


if __name__ == "__main__":
    if sys.argv[1] == "person":
        person(sys.argv[2])
    elif sys.argv[1] == "games":
        games(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    elif sys.argv[1] == "replay":
        replay(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == "compare":
        compare(sys.argv[2], sys.argv[3])
