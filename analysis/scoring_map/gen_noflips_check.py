"""NOSE4Web's "No flip passes" option (2026-12-17), NHL '94 Genesis (and the CDL 12 league ROM, the same RAM):
setpassmode's first instruction ($BC06) a jsr to code that, for a person's carrier (pflags bit 3) with sflags5 ($C2F6)
bit 3 set (the A pass, which dopass turns into the lifted pass through OneTimerTarget), clears the bit and leaves
setpassmode (no pass mode, the puck kept); dopass's beq.w .noot ($BC84) a bra.w, so the computer's clears (logic94's
"clear the puck: pass straight ahead", bset #3 then jmp dopass) are ordinary passes.

person ROM STATES.pkl OUT.json   pad 1's cases from the moments of gen_hold_a_check.py states (line changes On), a row
    a frame: the puck's carrier and height (+$18), the line change box, the pad's skater's animation (one ROM a process:
    two emulators in one process share the core)
compare ORIGINAL.json BUILD.json OUT.json   the same cases side by side, and whether the rows are the same
games ROM OUT N FIRST 94|95   whole computer games (pads off, the league's settings), every release of the puck: flips
    (onetimerheight turning non-zero), shots (sf2shot), who has the puck 40 frames later, each carry's length;
    NHL94_NOFLIP_SAVE=1 keeps the state from about 6 frames (RING) before each computer flip (at most 40 a run)
replay ROM STATEDIR OUT.json 94|95   those moments played on ROM: what the same carrier does instead
states95 ROM STATES.pkl   NHL '95's moments (power-on, line changes On); person ... --95 plays them with '95's RAM
    (sflags5 $BEFC, setpassmode hooked at $844C0, dopass's beq.w at $84528 a bra.w): also A in the attacking zone (the
    fake shot: GameFlags $BF08 bit 0) and A with the dpad back (the drop pass: bit 1)
report OUT.json
"""
import json
import os
import sys
from pathlib import Path

import gen_hold_a_check as H

REC, PUCKC, OPTLINE = H.REC, H.PUCKC, H.OPTLINE
PZ = REC + 14 * 0x80 + 0x18
SPA = 0x58
TEAM, SFLAGS5, C1P, CONT1, GAMEFLAGS = H.TEAM, H.SFLAGS5, H.C1P, H.CONT1, None
NHL95 = False


def use95():
    """NHL '95's RAM (ram95.asm): records, puck and pads $3E8 lower than NHL '94's, the team structs at $C288 (+$366),
    sflags5 $BEFC, OptLine $CC5C (0 On), GameFlags $BF08 (bit 0 the fake shot, bit 1 the drop pass)."""
    global REC, PUCKC, OPTLINE, PZ, TEAM, SFLAGS5, C1P, CONT1, GAMEFLAGS, NHL95
    REC, PUCKC, OPTLINE, C1P, CONT1 = 0xAC62, 0xB3C2, 0xCC5C, 0xBF44, 0xBF4C
    PZ = REC + 14 * 0x80 + 0x18
    TEAM, SFLAGS5, GAMEFLAGS, NHL95 = (0xC288, 0xC288 + 0x366), 0xBEFC, 0xBF08, True


class Play95:
    def __init__(self, rom):
        from emu import Emu
        self.e = Emu(str(rom))

    def carry(self, pad, k, frames=6):
        for _ in range(frames):
            self.e.setw(PUCKC, k)
            self.e.run(1)


def states95(rom, out):
    """NHL '95 from power-on (Game Setup by the pad: line changes On, penalties On), 12 moments of play a few seconds
    apart, pad 1 on the home team."""
    import pickle
    import lowload
    import gen95_lines95_check as L
    lowload.gentle()
    e = L.start(rom, 1, 2, 0)
    got = []
    for i in range(6000):
        e.setw(OPTLINE, 0)
        e.run(7)
        if i % 25 == 0 and not e.w(0xBEF0) & 0x100 and not e.b(0xBEF2) & 1 and 0 <= e.w(C1P) < 6 and 40 < e.w(0xC022):
            c = e.w(0xC022)
            e.run(40)
            if e.w(0xC022) != c:
                got.append(e.serialize())
        if len(got) >= 12:
            break
    print(len(got), "states; pad 1 team", e.w(CONT1), "player", e.w(C1P))
    pickle.dump(dict(fourway=False, states=got), open(out, "wb"))


def ready95(p, st):
    """As gen_hold_a_check.ready on NHL '95: pad 1 on the home team's first skater, pad 2 on the visitors', the puck
    put on pad 1's skater."""
    e = p.e
    e.unserialize(st)
    e.setw(OPTLINE, 0)
    e.setw(CONT1, 1), e.setw(CONT1 + 2, 2)
    free = {t: [k for k in (range(6) if t == 1 else range(6, 12)) if 0 < e.b(REC + k * 0x80 + 0x35) < 6] for t in (1, 2)}
    e.setw(C1P, free[1][0]), e.setw(C1P + 2, free[2][0])
    who = {free[1][0], free[2][0]}
    for k in range(12):
        r = REC + k * 0x80 + 0x62
        e.setb(r, (e.b(r) & ~0x28) | (8 if k in who else 0))
    k = free[1][0]
    p.carry(1, k, 8)
    return k


def clear_ice(e, k):
    y = e.sw(REC + k * 0x80 + 0x14)
    for j in (range(6, 12) if k < 6 else range(6)):
        if 0 < e.b(REC + j * 0x80 + 0x35) < 6:
            e.setw(REC + j * 0x80 + 0x14, (y - 190 if y > 0 else y + 190) & 0xFFFF)


def row(p, k, opp=None):
    e = p.e
    r = REC + k * 0x80
    d = dict(puckc=e.sw(PUCKC), z=e.sw(PZ), box=e.b(TEAM[0 if k < 6 else 1] + 0x30) >> 1 & 1, spa=e.w(r + SPA),
             x=e.sw(r), y=e.sw(r + 0x14), dump=e.b(SFLAGS5) >> 3 & 1, line=e.w(TEAM[0 if k < 6 else 1] + 0x16))
    if GAMEFLAGS:
        d["gflags"] = e.b(GAMEFLAGS) & 3
    if opp is not None:
        o = REC + opp * 0x80
        d |= dict(ospa=e.w(o + SPA), ox=e.sw(o), oy=e.sw(o + 0x14), ovx=e.sw(o + 0x28), ovy=e.sw(o + 0x2A))
    return d


def play_case(p, st, steps, opt=0, goalie=False, against=False, at_y=None):
    e = p.e
    k = ready95(p, st) if NHL95 else H.ready(p, st, 1)
    if goalie:
        g = next(j for j in range(6) if e.b(REC + j * 0x80 + 0x35) == 0)
        e.setb(REC + k * 0x80 + 0x62, e.b(REC + k * 0x80 + 0x62) & ~8)
        e.setw(C1P, g)
        e.setb(REC + g * 0x80 + 0x62, e.b(REC + g * 0x80 + 0x62) | 8)
        k = g
        p.carry(1, k, 8)
    if at_y is not None:     # the carrier moved up or down the ice (y = at_y x the way he attacks: +1 the far end)
        up = bool(e.b(REC + k * 0x80 + 0x62) & 0x80)   # pfgoal (bit 7) set: attacking the top net (bit 6 is pfteam;
        # until 2026-12-17 it read bit 6, right only for the home side in periods 1 and 3, where every saved moment was)
        y = at_y if up else -at_y
        for off in (0x14, 0x20):
            e.setw(REC + k * 0x80 + off, y & 0xFFFF)
        p.carry(1, k, 4)
    (clear_ice if NHL95 else H.clear_ice)(e, k)
    e.setw(OPTLINE, opt)
    opp = None
    if against:     # the puck on the nearest skater of the other team, put beside the pad's skater
        kx, ky = e.sw(REC + k * 0x80), e.sw(REC + k * 0x80 + 0x14)
        opp = min((j for j in range(6, 12) if 0 < e.b(REC + j * 0x80 + 0x35) < 6),
                  key=lambda j: abs(e.sw(REC + j * 0x80) - kx) + abs(e.sw(REC + j * 0x80 + 0x14) - ky))
        e.setw(REC + opp * 0x80, (kx + 8) & 0xFFFF), e.setw(REC + opp * 0x80 + 0x14, (ky + 6) & 0xFFFF)
        e.setw(REC + opp * 0x80 + 0x1C, (kx + 8) & 0xFFFF), e.setw(REC + opp * 0x80 + 0x20, (ky + 6) & 0xFFFF)
        for _ in range(4):
            e.setw(PUCKC, opp)
            e.run(1)
    rows = []
    for a, n in steps:
        for _ in range(n):
            e.run(1, hold=list(a))
            rows.append(row(p, k, opp))
    return k, rows


def summary(rows, k):
    first = lambda f: next((i + 1 for i, r in enumerate(rows) if f(r)), None)
    left = first(lambda r: r["puckc"] != k)
    return dict(left=left, zmax=max(r["z"] for r in rows[left - 1:left + 40]) if left else 0, puck_end=rows[-1]["puckc"],
                kept=rows[-1]["puckc"] == k, box_opened=first(lambda r: r["box"]), box_end=rows[-1]["box"],
                line_changed=rows[-1]["line"] != rows[0]["line"], dump_flag=first(lambda r: r["dump"]),
                fake=first(lambda r: r.get("gflags", 0) & 1), drop=first(lambda r: r.get("gflags", 0) & 2),
                spas=sorted({r["spa"] for r in rows}), ospas=sorted({r.get("ospa", 0) for r in rows}) if "ospa" in rows[0] else None)


CASES = [
    ("A tapped 1 frame", [(("A",), 1), ((), 70)], {}),
    ("A tapped 3 frames", [(("A",), 3), ((), 70)], {}),
    ("A tapped 5 frames", [(("A",), 5), ((), 70)], {}),
    ("A tapped twice", [(("A",), 3), ((), 10), (("A",), 3), ((), 60)], {}),
    ("A tapped, skating up", [(("A", "UP"), 3), (("UP",), 60)], {}),
    ("A held 40 (the line change box)", [(("A",), 40), ((), 30)], {}),
    ("A held 40, pick with A", [(("A",), 40), ((), 20), (("A",), 4), ((), 60)], {}),
    ("A held 40, pick with A, then a B pass", [(("A",), 40), ((), 10), (("A",), 4), ((), 80), (("B",), 4), ((), 80)], {}),
    ("box, A pick held 2", [(("A",), 40), ((), 20), (("A",), 2), ((), 80)], {}),
    ("box, A pick held 4", [(("A",), 40), ((), 20), (("A",), 4), ((), 80)], {}),
    ("box, A pick held 8", [(("A",), 40), ((), 20), (("A",), 8), ((), 80)], {}),
    ("box, A pick held 20", [(("A",), 40), ((), 20), (("A",), 20), ((), 80)], {}),
    ("box, A pick then A kept held 300", [(("A",), 40), ((), 20), (("A",), 300), ((), 30)], {}),
    ("box, A pick, let go 10, A held again 60", [(("A",), 40), ((), 20), (("A",), 4), ((), 10), (("A",), 60), ((), 30)], {}),
    ("box, B pick, then A held 60", [(("A",), 40), ((), 20), (("B",), 4), ((), 10), (("A",), 60), ((), 30)], {}),
    ("B tapped (a pass)", [(("B",), 4), ((), 70)], {}),
    ("B held 20 (a pass)", [(("B",), 20), ((), 60)], {}),
    ("C held 10 (a shot)", [(("C",), 10), ((), 70)], {}),
    ("C tapped (a shot)", [(("C",), 2), ((), 70)], {}),
    ("A then B (a pass during the A)", [(("A",), 2), (("B",), 4), ((), 60)], {}),
    ("line changes Off: A tapped", [(("A",), 3), ((), 70)], dict(opt=1)),
    ("line changes Off: A held 40", [(("A",), 40), ((), 40)], dict(opt=1)),
    ("goalie: A tapped", [(("A",), 3), ((), 70)], dict(goalie=True)),
    ("goalie: A held 40", [(("A",), 40), ((), 40)], dict(goalie=True)),
    ("goalie: B tapped", [(("B",), 4), ((), 70)], dict(goalie=True)),
    ("near the far blue line: A tapped", [(("A",), 3), ((), 70)], dict(at_y=170)),
    ("deep in the attacking zone: A tapped", [(("A",), 3), ((), 70)], dict(at_y=200)),
    ("own zone: A tapped", [(("A",), 3), ((), 70)], dict(at_y=-180)),
    ("A with DOWN held", [(("A", "DOWN"), 3), (("DOWN",), 10), ((), 60)], {}),
    ("A with UP held", [(("A", "UP"), 3), (("UP",), 10), ((), 60)], {}),
    ("no puck: A tapped beside a carrier", [(("A",), 3), ((), 50)], dict(against=True)),
    ("no puck: A held 20 beside a carrier", [(("A",), 20), ((), 40)], dict(against=True)),
    ("no puck: B tapped beside a carrier", [(("B",), 3), ((), 50)], dict(against=True)),
    ("no puck: C tapped beside a carrier", [(("C",), 3), ((), 50)], dict(against=True)),
]


def person(rom, st, out):
    """Every case from every moment on one ROM (one emulator a process: the headless core is shared), rows kept."""
    import pickle
    import lowload
    lowload.gentle()
    sts = pickle.load(open(st, "rb"))["states"]
    p = Play95(rom) if NHL95 else H.Play(rom)
    p.e.run(5)
    res = {}
    for name, steps, kw in CASES:
        got = []
        for s in sts:
            k, rows = play_case(p, s, steps, **kw)
            got.append(dict(summary(rows, k), rows=rows))
            lowload.breathe()
        res[name] = got
    Path(out).write_text(json.dumps(dict(rom=Path(rom).name, res=res)))


def compare(fa, fb, out):
    a, b = json.loads(Path(fa).read_text()), json.loads(Path(fb).read_text())
    res = {}
    for name in a["res"]:
        got = []
        for x, y in zip(a["res"][name], b["res"][name]):
            one = dict(orig={k: v for k, v in x.items() if k != "rows"}, build={k: v for k, v in y.items() if k != "rows"},
                       same=x["rows"] == y["rows"])
            if not one["same"]:
                one["first_diff"] = next(j + 1 for j, (r, q) in enumerate(zip(x["rows"], y["rows"])) if r != q)
            got.append(one)
        res[name] = got
    Path(out).write_text(json.dumps(dict(orig=a["rom"], build=b["rom"], res=res)))
    report(out)


def report(fn):
    d = json.loads(Path(fn).read_text())
    print(d["orig"], "against", d["build"])
    for name, got in d["res"].items():
        n = len(got)
        line = [f"same rows {sum(g['same'] for g in got)}/{n}"]
        for side in ("orig", "build"):
            s = [g[side] for g in got]
            line.append(f"{side}: kept {sum(x['kept'] for x in s)}, lifted (z>8) {sum(1 for x in s if x['left'] and x['zmax'] > 8)}, "
                        f"fake {sum(1 for x in s if x.get('fake'))}, drop {sum(1 for x in s if x.get('drop'))}, "
                        f"zmax {max(x['zmax'] for x in s)}, box {sum(1 for x in s if x['box_opened'])}, line changed "
                        f"{sum(x['line_changed'] for x in s)}")
        print(f"- {name}: " + "; ".join(line))


# ---- whole computer games: every release of the puck by a carrier, flips found by onetimerheight -------------------
# onetimerheight (NHL '94 $D418, NHL '95 $D01C) is written only in dopass's flip branch ($12 / $3A; '95: 9 / $20) and
# read only by the flip's flight, so the watcher sets it to 0 while the puck is carried and a flip shows as it turning
# non-zero at the release. A shot: sf2shot (bit 4 of the byte at sflags2) set at the release.
GAME = {
    "94": dict(REC=0xB04A, PUCKC=0xB7AA, OTH=0xD418, CLOCK=0xC468, GSP=0xC466, CONT=(0xC328, 0xC32A), SF2=0xC2EE,
               SHOTS=(0xC6CE, 0xCA32), GOALS=(0xC6DA, 0xCA3E)),
    "95": dict(REC=0xAC62, PUCKC=0xB3C2, OTH=0xD01C, CLOCK=0xC022, GSP=0xC020, CONT=(0xBF4C, 0xBF4E), SF2=0xBEF4,
               SHOTS=(0xC288, 0xC288 + 0x366), GOALS=(0xC288 + 0xC, 0xC288 + 0x366 + 0xC)),
}
FLIP_STATES = 40          # states saved a run at the original's computer flips (about 1 MB each)
RING = 6                  # frames of states kept in memory: the one saved is from RING frames before the release


def boot_game(rom, out, seed, g):
    """Power-on, Game Setup with the league's settings (penalties On except offsides on '94, line changes off, the
    shortest periods), into play, the random seed set."""
    if g == "95":
        import gen95_lines95_check as L
        e = L.start(rom, 1 + seed % 13, 14 + (seed * 5) % 13, 1, plen=0)
        e.setl(0xCC6A, (0x2545F491 * (seed + 1)) & 0xFFFFFFFF or 1)
        return e
    import gen_fight_moves_check as F
    e, _ = F.boot(rom, out, seed)
    return e


def watch_game(rom, out, seed, g, save_flips):
    import lowload
    A = GAME[g]
    rec = lambda k: A["REC"] + 0x80 * k                           # noqa: E731
    sw = lambda v: v - 0x10000 if v & 0x8000 else v               # noqa: E731
    e = boot_game(rom, out, seed, g)
    info = dict(seed=seed, rom=Path(rom).name, game=g)
    if e is None:
        info["error"] = "never reached play"
        return info
    carries, ring, cur, frame, mark, last, still, lastc, saved = [], [], None, 0, 0, None, 0, None, 0
    sd = out / "flip_states"
    pending = []          # releases waiting 30 frames for their outcome
    while frame < 150000 and e.w(A["GSP"]) < 4:
        if frame % 60 == 0:
            for c in A["CONT"]:
                e.setw(c, 0)
            for k in range(12):
                e.setb(rec(k) + 0x62, e.b(rec(k) + 0x62) & ~8)
        st = (e.w(A["CLOCK"]), e.w(A["GSP"]), e.w(rec(14)), e.w(rec(14) + 0x14), e.w(rec(0)), e.w(rec(6)))
        mark = mark + 1 if st == last else 0
        last = st
        if mark > 3 * 60 * 60:
            info["hang"] = dict(f=frame, clock=e.w(A["CLOCK"]), period=e.w(A["GSP"]))
            e.screenshot(out / f"hang_{Path(rom).stem}_{seed}.png")
            break
        c = e.w(A["CLOCK"])
        still = still + 1 if c == lastc else 0
        lastc = c
        pc = sw(e.w(A["PUCKC"]))
        if 0 <= pc < 12:
            e.setw(A["OTH"], 0)
        if save_flips and saved < FLIP_STATES and 0 <= pc < 12:
            ring.append(e.serialize())
            del ring[:-RING]
        if cur is not None and pc != cur["k"]:        # the carry ended this frame
            k = cur["k"]
            x, y = sw(e.w(rec(k))), sw(e.w(rec(k) + 0x14))
            opp = [j for j in (range(6, 12) if k < 6 else range(6)) if e.b(rec(j) + 0x35) != 0xFF]
            near = min((abs(sw(e.w(rec(j))) - x) + abs(sw(e.w(rec(j) + 0x14)) - y) for j in opp), default=999)
            up = bool(e.b(rec(k) + 0x62) & 0x80)     # pfgoal: attacking the top net
            cur.update(len=frame - cur["f"], y_att=y if up else -y, near=near, next=pc, clock_stopped=still > 24,
                       pos=e.b(rec(k) + 0x35))
            cur["shots0"] = e.w(A["SHOTS"][0 if k < 6 else 1])
            pending.append((frame, cur))
            cur = None
        if cur is None and 0 <= pc < 12:
            cur = dict(k=pc, f=frame, team=0 if pc < 6 else 1)
        for f0, d in [x for x in pending if x[0] + 2 == frame]:      # the flip's write and sf2shot are in place by now
            d["flip"] = bool(e.w(A["OTH"]))
            d["shot"] = bool(e.b(A["SF2"]) & 0x10)
            if d["flip"] and save_flips and saved < FLIP_STATES and len(ring) == RING:
                sd.mkdir(parents=True, exist_ok=True)
                name = sd / f"flip_{Path(rom).stem}_{seed}_{f0}.state"
                name.write_bytes(ring[0])
                name.with_suffix(".json").write_text(json.dumps(dict(rom=Path(rom).name, game=g, k=d["k"], frames_before=RING,
                                                                     release_f=f0, seed=seed)))
                saved += 1
        for f0, d in [x for x in pending if x[0] + 40 == frame]:
            nxt = sw(e.w(A["PUCKC"]))
            d["after40"] = "own" if 0 <= nxt < 12 and (nxt < 6) == (d["k"] < 6) else "other" if 0 <= nxt < 12 else "loose"
            d["shot_counted"] = e.w(A["SHOTS"][d["team"]]) > d["shots0"]
            carries.append(d)
        pending = [x for x in pending if x[0] + 40 > frame]
        hold = ["START"] if still > 400 and frame % 60 < 4 else []
        e.run(1, hold=hold)
        frame += 1
        if frame % 3600 == 0:
            lowload.breathe()
    info.update(frames=frame, done=e.w(A["GSP"]) >= 4, score=[e.w(A["GOALS"][0]), e.w(A["GOALS"][1])],
                shots=[e.w(A["SHOTS"][0]), e.w(A["SHOTS"][1])], flip_states=saved, carries=carries)
    return info


def games(rom, out, n, first, g):
    import lowload
    lowload.gentle()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    save = os.environ.get("NHL94_NOFLIP_SAVE") == "1"
    with (out / "games.jsonl").open("a") as log:
        for seed in range(first, first + n):
            log.write(json.dumps(watch_game(rom, out, seed, g, save)) + "\n")
            log.flush()


def replay(rom, states, out, g):
    """Each saved moment (about RING frames before an original's computer flip) played on ROM for 240 frames, pads off:
    what the same carrier does: his release and its kind, or still carrying, or the puck taken."""
    import lowload
    from emu import Emu
    lowload.gentle()
    A = GAME[g]
    rec = lambda k: A["REC"] + 0x80 * k                           # noqa: E731
    sw = lambda v: v - 0x10000 if v & 0x8000 else v               # noqa: E731
    e = Emu(str(rom))
    res = []
    for sj in sorted(Path(states).glob("*.json")):
        meta = json.loads(sj.read_text())
        e.unserialize(sj.with_suffix(".state").read_bytes())
        k = meta["k"]
        d = dict(state=sj.stem, k=k)
        shots0 = e.w(A["SHOTS"][0 if k < 6 else 1])
        rel = None
        for f in range(240):
            pc = sw(e.w(A["PUCKC"]))
            if pc == k:
                e.setw(A["OTH"], 0)
            e.run(1)
            pc2 = sw(e.w(A["PUCKC"]))
            if rel is None and pc == k and pc2 != k:
                rel = f + 1
                d["release_f"] = rel
                d["to"] = pc2
            if rel is not None and f + 1 == rel + 2:
                d["flip"] = bool(e.w(A["OTH"]))
                d["shot"] = bool(e.b(A["SF2"]) & 0x10)
                x, y = sw(e.w(rec(k))), sw(e.w(rec(k) + 0x14))
                d["y_att"] = y if e.b(rec(k) + 0x62) & 0x80 else -y
            if rel is not None and f + 1 == rel + 40:
                n = sw(e.w(A["PUCKC"]))
                d["after40"] = "own" if 0 <= n < 12 and (n < 6) == (k < 6) else "other" if 0 <= n < 12 else "loose"
                d["shot_counted"] = e.w(A["SHOTS"][0 if k < 6 else 1]) > shots0
                break
        if rel is None:
            d["still_carrying"] = sw(e.w(A["PUCKC"])) == k
        res.append(d)
        lowload.breathe()
    Path(out).write_text(json.dumps(dict(rom=Path(rom).name, res=res)))


if __name__ == "__main__":
    if "--95" in sys.argv:
        sys.argv.remove("--95")
        use95()
    if sys.argv[1] == "states95":
        use95()
        states95(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "person":
        person(*sys.argv[2:5])
    elif sys.argv[1] == "compare":
        compare(*sys.argv[2:5])
    elif sys.argv[1] == "games":
        games(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    elif sys.argv[1] == "replay":
        replay(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif sys.argv[1] == "report":
        report(sys.argv[2])
