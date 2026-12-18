"""NOSE4Web's holdALines option (2026-12-03, NHL '94 Genesis): hold A to change lines and keep the puck ($B788-$B7FB, doinput_ispc's A hold count and
release). Played with scripted pads from live moments of the original's own play (its states load in the edited ROM: the edit is in place), each case the
same on every ROM; the puck put on the pad's skater.

python gen_hold_a_check.py states RETAIL OUT.pkl [4way]     the moments (power-on; line changes set On)
python gen_hold_a_check.py run ROM STATES.pkl OUT.json       every case, pads 1 and 2 (3 and 4 from 4way states)
python gen_hold_a_check.py long ROM STATES.pkl      a line change with the puck kept, then a pass; a whistle, a goal, a period's end with the box open
python gen_hold_a_check.py ps ROM                   A in a real penalty shot (ps_fixes_test's award)
python gen_hold_a_check.py report RETAIL.json NEW.json ..."""
import json
import pickle
import sys
from pathlib import Path

REC, PUCKC, OPTLINE = 0xB04A, 0xB7AA, 0xD058
C1P, CONT1, SFLAGS, SFLAGS2, SFLAGS5, BA_PS, GMODE = 0xC320, 0xC328, 0xC2EC, 0xC2EE, 0xC2F6, 0xC2F2, 0xC2EA
HOLD, HOLD34, CLOCK, SCREEN = 0xD41E, 0xD420, 0xC468, 0xFFF7
TEAM = (0xC6CE, 0xCA32)
PX, PY, PVX, PVY = REC + 14 * 0x80, REC + 14 * 0x80 + 0x14, REC + 14 * 0x80 + 0x28, REC + 14 * 0x80 + 0x2A


class Play:
    def __init__(self, rom, fourway=False):
        from emu import Emu
        self.e = Emu(str(rom), fourway=fourway)
        self.fourway = fourway

    def boot(self):
        import menu_shots as M
        e = self.e
        M.play(e, "w900 START w120 START w120 w60", Path.home() / "NHL94_scoring_map" / "holdA" / "_boot")
        for _ in range(60):
            if e.b(SCREEN) == 0:
                break
            e.run(4, hold=["START"])
            e.run(200)
        self.live()

    def live(self, n=200):
        e = self.e
        for _ in range(n):
            c = e.w(CLOCK)
            e.run(30)
            if e.b(SCREEN) == 0 and e.w(CLOCK) != c:
                return True
        return False

    def pads(self, pad, hold):
        a = [(), (), (), ()]
        a[pad - 1] = hold
        return dict(zip(("hold", "hold2", "hold3", "hold4"), a))

    def player(self, pad):
        return self.e.w(C1P + 2 * (pad - 1))

    def carry(self, pad, k, frames=6):
        """The puck on skater k, held there a few frames."""
        e = self.e
        for _ in range(frames):
            e.setw(PUCKC, k)
            e.run(1)

    def see(self, k):
        e, t = self.e, 0 if k < 6 else 1
        r = REC + k * 0x80
        return dict(puckc=e.sw(PUCKC), box=e.b(TEAM[t] + 0x30) >> 1 & 1, lcm=e.b(r + 0x63) >> 3 & 1, line=e.w(TEAM[t] + 0x16), x=e.sw(r), y=e.sw(r + 0x14), pnum=e.b(r + 0x66), want=e.b(r + 0x61), dump=e.b(SFLAGS5) >> 3 & 1,
                    spdir=e.b(SFLAGS) >> 2 & 1, ssdir=e.b(SFLAGS) >> 3 & 1, hold=[e.b(HOLD), e.b(HOLD + 1), e.b(HOLD34), e.b(HOLD34 + 1)], clock=e.w(CLOCK), joy=e.b(r + 0x62) >> 3 & 1, pos=e.b(r + 0x35), screen=e.b(SCREEN))

    def script(self, pad, k, steps):
        """steps: [(buttons, frames)] or ('poke', function); a row a frame."""
        rows = []
        for a, n in steps:
            if a == "poke":
                n(self.e)
                continue
            for _ in range(n):
                self.e.run(1, **self.pads(pad, a))
                rows.append(self.see(k) | {"a": "+".join(a)})
        return rows


def states(rom, out, fourway):
    import lowload
    lowload.gentle()
    p = Play(rom, fourway)
    p.boot()
    e, got = p.e, []
    for _ in range(4000):
        e.setw(OPTLINE, 0)
        e.run(7)
        if len(got) >= 12 or e.b(SCREEN):
            if len(got) >= 12:
                break
            continue
        if _ % 25 == 0 and not (e.b(GMODE) & 1) and all(0 <= p.player(q) < 12 for q in (1,)) and 40 < e.w(CLOCK):    # any period length
            c = e.w(CLOCK)
            e.run(40)
            if e.w(CLOCK) != c:
                got.append(e.serialize())
    print(len(got), "states; teams of pads", [hex(e.w(CONT1 + 2 * i)) for i in range(4)], "players", [p.player(q) for q in (1, 2, 3, 4)], "OptLine", e.w(OPTLINE), "goalie modes", e.w(0xD05A), e.w(0xD05C))
    pickle.dump(dict(fourway=fourway, states=got), open(out, "wb"))


def summary(rows, k):
    """What happened to the puck, the box and the line, first frames counted from 1."""
    first = lambda f: next((i + 1 for i, r in enumerate(rows) if f(r)), None)
    opens = [i + 1 for i, r in enumerate(rows) if r["box"] and not (rows[i - 1]["box"] if i else 0)]
    shuts = [i + 1 for i, r in enumerate(rows) if i and rows[i - 1]["box"] and not r["box"]]
    return dict(left=first(lambda r: r["puckc"] != k), dump_flag=first(lambda r: r["dump"]), opens=opens, shuts=shuts, box_end=rows[-1]["box"], lcm_end=rows[-1]["lcm"], lines=sorted({r["line"] for r in rows}),
                line_end=rows[-1]["line"], moved=[rows[-1]["x"] - rows[0]["x"], rows[-1]["y"] - rows[0]["y"]], changed=first(lambda r: r["pnum"] != rows[0]["pnum"]), hold=rows[-1]["hold"],
                stuck_mode=rows[-1]["spdir"] or rows[-1]["ssdir"], puck_end=rows[-1]["puckc"])


def ready(p, st, pad):
    """The moment loaded, the pad on a skater of its team (pads without a team are given one). Returns the skater."""
    e = p.e
    e.unserialize(st)
    e.setw(OPTLINE, 0)
    side = 1 if pad in (1, 3) else 2
    for q in ((1, 2, 3, 4) if p.fourway else (1, 2)):
        e.setw(CONT1 + 2 * (q - 1), 1 if q in (1, 3) else 2)
    free = {1: [k for k in range(6) if 0 < e.b(REC + k * 0x80 + 0x35) < 6], 2: [k for k in range(6, 12) if 0 < e.b(REC + k * 0x80 + 0x35) < 6]}
    for q in ((1, 2, 3, 4) if p.fourway else (1, 2)):
        e.setw(C1P + 2 * (q - 1), free[1 if q in (1, 3) else 2][0 if q < 3 else 1])
    who = {p.player(q) for q in ((1, 2, 3, 4) if p.fourway else (1, 2))}
    for k in range(12):
        r = REC + k * 0x80 + 0x62
        e.setb(r, (e.b(r) & ~0x28) | (8 if k in who else 0))
    e.setb(HOLD, 0), e.setb(HOLD + 1, 0), e.setb(HOLD34, 0), e.setb(HOLD34 + 1, 0)
    k = p.player(pad)
    for j in range(12):                                    # the others well away, so that nobody takes the puck in the test
        if j != k and 0 < e.b(REC + j * 0x80 + 0x35) < 6:
            pass
    p.carry(pad, k, 8)
    return k


def clear_ice(e, k):
    """The other team kept off the carrier: its skaters put back at the far side (a little each frame would look odd, so once)."""
    y = e.sw(REC + k * 0x80 + 0x14)
    for j in (range(6, 12) if k < 6 else range(6)):
        if 0 < e.b(REC + j * 0x80 + 0x35) < 6:
            e.setw(REC + j * 0x80 + 0x14, (y - 190 if y > 0 else y + 190) & 0xFFFF)


def cases(p, sts, pad):
    e, out = p.e, {}

    def go(name, steps, opt=0, before=None, goalie=False):
        got = []
        for st in sts:
            k = ready(p, st, pad)
            if goalie:
                k = next(j for j in (range(6) if pad in (1, 3) else range(6, 12)) if e.b(REC + j * 0x80 + 0x35) == 0)
                old = p.player(pad)
                e.setb(REC + old * 0x80 + 0x62, e.b(REC + old * 0x80 + 0x62) & ~8)
                e.setw(C1P + 2 * (pad - 1), k)
                e.setb(REC + k * 0x80 + 0x62, e.b(REC + k * 0x80 + 0x62) | 8)
                p.carry(pad, k, 8)
            clear_ice(e, k)
            e.setw(OPTLINE, opt)
            if before:
                before(e, k)
            rows = p.script(pad, k, steps(k) if callable(steps) else steps)
            s = summary(rows, k)
            s["rows"] = [[r["puckc"], r["box"], r["line"], r["x"], r["y"], r["pnum"]] for r in rows]
            got.append(s)
        out[name] = got
    for n in (1, 5, 10, 13, 14, 15, 16, 20):
        go(f"A held {n} frames", [(("A",), n), ((), 50)])
    go("A held 60 frames, then let go", [(("A",), 60), ((), 60)])
    go("A held 30, skating left then up", [(("A", "LEFT"), 30), (("LEFT",), 25), (("UP",), 25)])
    go("box, pick with A, let go", [(("A",), 30), ((), 20), (("A",), 4), ((), 60)])
    go("box, pick with A and keep holding", [(("A",), 30), ((), 20), (("A",), 150)])
    go("box, pick with A, hold, let go, hold again", [(("A",), 30), ((), 20), (("A",), 60), ((), 10), (("A",), 40), ((), 10)])
    go("box, pick with B", [(("A",), 30), ((), 10), (("B",), 4), ((), 60)])
    go("box, pick with C", [(("A",), 30), ((), 10), (("C",), 4), ((), 60)])
    go("box, pick with A, then pass", [(("A",), 30), ((), 10), (("A",), 4), ((), 100), (("B",), 4), ((), 150)])
    go("box, pick with A, then a shot", [(("A",), 30), ((), 10), (("A",), 4), ((), 60), (("C",), 10), ((), 100)])

    def lose(k):
        other = next(j for j in (range(6, 12) if k < 6 else range(6)) if 0 < e.b(REC + j * 0x80 + 0x35) < 6)
        return [(("A",), 30), ((), 10), ("poke", lambda e_: e_.setw(PUCKC, other)), ((), 60), (("A",), 4), ((), 60)]
    go("box open, the puck lost to the other team, then a pick", lose)
    go("goalie, A held 5", [(("A",), 5), ((), 50)], goalie=True)
    go("goalie, A held 40", [(("A",), 40), ((), 40)], goalie=True)
    go("goalie, box, pick, then pass", [(("A",), 40), ((), 10), (("A",), 4), ((), 40), (("B",), 4), ((), 40)], goalie=True)
    for opt, nm in ((1, "Off (1)"), (2, "Auto (2)")):
        go(f"line changes {nm}, A held 5", [(("A",), 5), ((), 50)], opt=opt)
        go(f"line changes {nm}, A held 40", [(("A",), 40), ((), 20)], opt=opt)
    ps = lambda e_, k: e_.setb(BA_PS, e_.b(BA_PS) | 4)
    go("penalty shot flag, A held 5", [(("A",), 5), ((), 40)], before=ps)
    go("penalty shot flag, A held 40", [(("A",), 40), ((), 20)], before=ps)

    def early(hold_before, hold_after):
        def steps(k):
            def loose(e_):
                e_.setw(PUCKC, 0xFFFF)
                e_.setw(PX, 0), e_.setw(PY, 0), e_.setw(PVX, 0), e_.setw(PVY, 0)
            return [("poke", loose), (("A",), hold_before), ("poke", lambda e_: e_.setw(PUCKC, k)), (("A",), hold_after), ((), 50)]
        return steps
    for b, a in ((3, 3), (10, 3), (3, 12), (3, 40)):
        go(f"A pressed {b} frames before the puck came, let go {a} after", early(b, a))
    return out


def run(rom, st, out):
    import lowload
    lowload.gentle()
    d = pickle.load(open(st, "rb"))
    p = Play(rom, d["fourway"])
    p.e.run(5)
    res = {str(pad): cases(p, d["states"][:8], pad) for pad in ((3, 4) if d["fourway"] else (1, 2))}
    Path(out).write_text(json.dumps(dict(rom=Path(rom).name, res=res)))


def score_goal(e):
    """The puck sent into the top net, the goalies out of the way (gen_goal_sounds_check's)."""
    for k in range(12):
        r = REC + k * 0x80
        if e.b(r + 0x35) == 0:
            e.setw(r, 120)
            e.setw(r + 0x14, -200 & 0xFFFF)
    e.setw(PUCKC, 0xFFFF)
    e.setw(PX, 3), e.setw(PY, 245), e.setw(REC + 14 * 0x80 + 0x18, 0), e.setw(PVX, 0), e.setw(PVY, 6000), e.setw(REC + 14 * 0x80 + 0x5E, 0)


def flags(e):
    """Anything of the line change box or the pass / shot modes still on."""
    return dict(box=[e.b(t + 0x30) >> 1 & 1 for t in TEAM], lcm=[k for k in range(12) if e.b(REC + k * 0x80 + 0x63) & 8], mode=e.b(SFLAGS) >> 2 & 3, dump=e.b(SFLAGS5) >> 3 & 1)


def again(p, pad):
    """Afterwards, in live play: the box opens on a hold and shuts on a pick, and a tap dumps. Returns the two."""
    e = p.e
    if not p.live(400):
        return "no play"
    if any(flags(e)["box"]):
        p.script(pad, p.player(pad), [(("A",), 4), ((), 30)])
    k = p.player(pad)
    if not 0 <= k < 12 or e.b(REC + k * 0x80 + 0x35) in (0, 0xFF):
        k = next(j for j in (range(6) if pad in (1, 3) else range(6, 12)) if 0 < e.b(REC + j * 0x80 + 0x35) < 6)
    out = []
    for _ in range(3):
        k = p.player(pad)
        p.carry(pad, k, 20)
        clear_ice(e, k)
        r = p.script(pad, k, [(("A",), 40), ((), 10), (("A",), 4), ((), 30)])
        if any(q["box"] for q in r) and not r[-1]["box"]:
            break
    out.append("box opens and shuts" if any(q["box"] for q in r) and not r[-1]["box"] else f"BOX {[q['box'] for q in r][::20]} k {k}")
    for _ in range(3):
        k = p.player(pad)
        p.carry(pad, k, 20)
        clear_ice(e, k)
        r = p.script(pad, k, [(("A",), 5), ((), 12)])
        if any(q["puckc"] != k for q in r):
            break
    out.append("a tap dumps" if any(q["puckc"] != k for q in r) else "NO DUMP")
    return ", ".join(out)


def long(rom, st):
    import lowload
    lowload.gentle()
    d = pickle.load(open(st, "rb"))
    p = Play(rom, d["fourway"])
    e = p.e
    print("==", Path(rom).name)
    for pad in ((3, 4) if d["fourway"] else (1, 2)):
        print(" pad", pad)
        for i, base in enumerate(d["states"][:8]):                         # a line change with the puck kept, then a pass
            k = ready(p, base, pad)
            clear_ice(e, k)
            team = range(6) if k < 6 else range(6, 12)
            me = lambda: {j: e.b(REC + j * 0x80 + 0x66) for j in team}
            first = me()
            p.script(pad, k, [(("A",), 40), ((), 10), (("B" if e.w(TEAM[k >= 6] + 0x16) == 0 else "C",), 4)])
            want = {j: e.b(REC + j * 0x80 + 0x61) for j in team}
            changed, t_car, gave = {}, None, None
            for f in range(1200):
                if gave is None and f % 10 == 0:
                    clear_ice(e, k)                                        # nobody near: he keeps it as long as he likes
                y = e.sw(REC + k * 0x80 + 0x14)
                hold = ["B"] if 500 <= f < 504 else ["UP" if (f // 40) % 2 else "DOWN"] if f < 500 else []
                e.run(1, **p.pads(pad, hold))
                if gave is None and e.sw(PUCKC) != k:
                    gave = f
                for j, n in me().items():
                    if n != first[j] and j not in changed:
                        changed[j] = f
            print(f"   {i}: the carrier {k} (roster {first[k]}, wanted there {want[k]}); gave up the puck at {gave}; records changed at {changed}; box / modes left {flags(e)}", flush=True)
        for name in ("whistle", "goal", "period end", "left open 900 frames"):
            for i, base in enumerate(d["states"][:4]):
                k = ready(p, base, pad)
                clear_ice(e, k)
                p.script(pad, k, [(("A",), 40), ((), 10)])
                opened = flags(e)
                if name == "whistle":
                    e.setw(0xC3A4, 0x0600 | k), e.setw(0xC3A6, 0)
                elif name == "goal":
                    score_goal(e)
                elif name == "period end":
                    e.setw(CLOCK, 2)
                sc = [e.w(t + 0x0C) for t in TEAM]
                per = e.w(0xC466)
                e.run(900)
                mid = flags(e)
                sc2 = [e.w(t + 0x0C) for t in TEAM]
                for _ in range(40):                                        # menus, replays, the faceoff's own box
                    if p.live(8):
                        break
                    e.run(4, hold=["START"])
                    e.run(90)
                fl = flags(e)
                e.run(1)
                print(f"   {name} {i}: box opened {opened['box']}; 900 frames on {mid}; goals {sc} -> {sc2}, period {per} -> {e.w(0xC466)}; in play again {fl}; then: {again(p, pad)}; left {flags(e)}", flush=True)


def penalty_shot(rom, n=6):
    import random
    import lowload
    import ps_fixes_test as F
    import ps_table_test as P
    from bot_scenario import live_state
    lowload.gentle()
    e = Play(rom).e
    bases = [live_state(e, j) for j in range(8)]
    print("==", Path(rom).name, "penalty shots, pad 1 the shooter")
    for hold in (5, 40):
        got = []
        for i in range(n):
            if F.award(e, bases[i % 8], random.Random(5000 + 97 * i)) is None:
                got.append("no award")
                continue
            e.setw(CONT1, 1), e.setw(CONT1 + 2, 0), e.setw(OPTLINE, 0)
            if F.run_until(e, lambda: e.w(P.BA_PS_FLAGS) & F.UNDERWAY, 3000) is None:
                got.append("no attempt")
                continue
            sh = e.w(P.BA_SKTR)
            if F.run_until(e, lambda: e.w(PUCKC) == sh and e.w(C1P) == sh, 1500) is None:
                got.append("no carry")
                continue
            e.run(20)
            left = box = None
            for f in range(80):
                e.run(1, hold=["A"] if f < hold else ())
                if left is None and e.w(PUCKC) != sh:
                    left = f + 1
                if box is None and any(flags(e)["box"]):
                    box = f + 1
            got.append((left, box))
        print(f"   A held {hold}: (puck left, box opened) {got}", flush=True)


def report(files):
    D = [json.loads(Path(f).read_text()) for f in files]
    for pad in D[0]["res"]:
        print(f"\n== pad {pad}")
        for name in D[0]["res"][pad]:
            print(name)
            for d in D:
                g = d["res"][pad][name]
                f = lambda key: [x[key] for x in g]
                same = sum(a["rows"] == b["rows"] for a, b in zip(D[0]["res"][pad][name], g))
                print(f"   {d['rom'][:14]:14s} puck left at {f('left')}; box opened {f('opens')} shut {f('shuts')}; box open at the end {sum(f('box_end'))}, in line mode {sum(f('lcm_end'))}; line at the end {f('line_end')}; carrier changed at {f('changed')}; pass / shot mode left on {sum(map(bool, f('stuck_mode')))}; same play as the first {same} of {len(g)}")


if __name__ == "__main__":
    if sys.argv[1] == "states":
        states(sys.argv[2], sys.argv[3], "4way" in sys.argv)
    elif sys.argv[1] == "run":
        run(*sys.argv[2:5])
    elif sys.argv[1] == "long":
        long(*sys.argv[2:4])
    elif sys.argv[1] == "ps":
        penalty_shot(sys.argv[2])
    else:
        report(sys.argv[2:])
