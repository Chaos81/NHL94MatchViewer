"""NOSE4Web's shot map on the SNES (2026-12-15; builds NHL94_shotmap, NHL94_shotmap_qr, nhl94snes_2026_shotmap,
nhl94snes_SA1_2026-12_shotmap, SA1_60fps_league_shotmap; the Genesis's: gen_shot_map_check.py). Jsls at doshot (noted
as missed where the shooter stands), ChkShotStat (a save or a goal), a2touchpuck (blocked: the other team's skater;
a teammate or a goalie leaves it missed), Goal's jsl ChkShotStat (a goal with no shot pending: the last note made a
goal if it is the scorer's team's and within 4 s, else a new note where the scorer stands; such goals carry bit 5) and
ScoutingReport (emptied for a new game); nothing noted with the clock stopped ($15D6), in a highlight ($15D4 bit $10)
or a shootout ($1D81). The log: $7E:EA00 (SA-1: BW-RAM $5D00) count, +2 the shot pending, +4 its shooter (object x 2),
+6 / +8 gsp and clock at the last note, +$C 'SM', from +$10 4 bytes a shot (x word, y byte, kind byte: bits 0-1
missed / save / blocked / goal, bit 2 visitors, bits 3-4 period, bit 5 a goal without a counted shot); +$F0 the last
note's index, +$F2 its clock. The place: map x = 3 Y / 8 + 128 (clamped $0A-$F5), map y = 7 X / 16 + 96 ($22-$9E),
X and Y negated when the object's $14C3 word is non-zero, again for a visitor.

  play ROM OUT [cvc|tie]   a game from power-on (snes_qr_check.to_play; penalties on, 5-minute periods), the computer on
        both sides while the clock runs, the pads put back for the menus; every frame the log watched (each new entry
        with all 12 skaters' X / Y / $14C3, the shooter and scorer words; each change of kind; the count going back);
        states pN_start, pN_shot (just after the period's first note), pN_mid, intN (the menu between periods), end
        (the game-over menu standing; on QR-after builds the code first, left with pad 1's A). OUT/log.json
  report OUT ...    entries against the shooter's / scorer's place by the rule, team and period bits, entries noted with
        the clock stopped, saves + goals and goals against the game's own counts (shots by period summed)
  menu ROM OUT NAME [BACK]   from OUT/NAME.state (in play: START first, the pads put back): the list (pmenulist $1EB7) scrolled
        to its end (BACK items up from there: 1 on the QR builds), Shot Map opened with A: frames to stand, views by RIGHT / LEFT ($7F:2796); work RAM, BW-RAM and video
        memory left by each of B / Y / A / X / START against the same frames waited on the line, and play resumed
        both ways (skater places, clock and carrier, 600 frames)
  full ROM OUT NAME   the log filled with 184 entries, the map opened, each view
  reset ROM OUT       notes in a game, the console's reset, a new game: the log at its first frame of play
  force ROM OUT [--touch]   from OUT's goal states (play's goal_*.state): a tip forced, and a goal within 3 s of a
        save; each case also played unchanged (--touch: the saving goalie made the last touch)
  period ROM OUT same|gsp|bits   the forced goal after a save with the save made to look a period older (the log's
        last-note period word, and its entry's period bits too; same: the control)
  shootout ROM OUT [STATE]   a 2-2 tie with 3 s left in period 3 from OUT/STATE.state (p3_mid): the log before,
        through and after the shootout, the map opened after it
One emulator a process."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

MAXSHOTS = 184
GSP, CLOCK, CLOCKSTOP, SFLAGS, GMODE, PSITEM = 0x1630, 0x1632, 0x15D6, 0x15D8, 0x15D4, 0x0D15
SHOOTOUT, SCORER, PMENULIST, PMENUCOUNT, VIEW = 0x1D81, 0x0CF3, 0x1EB7, 0x1EB9, 0x12796
XPOS, YPOS, SIDE = 0x0D55, 0x0DB7, 0x14C3
SHOTS_P, GOALS = 0x176A, 0x178E
PADS = [(0x1C84, 5), (0x19F6, 5), (0x19EC, 5), (0x19D0, 2), (0x19D4, 12)]
KINDS = ("missed", "save", "blocked", "goal")


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


class Log:
    def __init__(self, e):
        self.e = e
        self.bw = getattr(e, "bw", None) if getattr(e, "sa1", False) else None

    def b(self, o):
        return self.bw[0x5D00 + o] if self.bw is not None else self.e.ram[0xEA00 + o]

    def setb(self, o, v):
        if self.bw is not None:
            self.bw[0x5D00 + o] = v & 0xFF
        else:
            self.e.ram[0xEA00 + o] = v & 0xFF

    def w(self, o):
        return self.b(o) | self.b(o + 1) << 8

    def setw(self, o, v):
        self.setb(o, v)
        self.setb(o + 1, v >> 8)

    def entries(self):
        n = self.w(0)
        return n, [(self.w(0x10 + 4 * i), self.b(0x12 + 4 * i), self.b(0x13 + 4 * i)) for i in range(min(n, MAXSHOTS))]


def expected(X, Y, side, vis):
    flip = (side == 0) != vis                          # (the code: $14C3 zero flips, a visitor flips again)
    if flip:
        X, Y = -X, -Y
    x = min(max((3 * Y >> 3) + 128, 0x0A), 0xF5)
    y = min(max((7 * X >> 4) + 96, 0x22), 0x9E)
    return x, y


def team_shots(e):
    return [sum(e.w(SHOTS_P + 4 * p + 2 * t) for p in range(4)) for t in (0, 1)]


def make_watch(e, log):
    L = Log(e)
    state = {"n": 0, "kinds": []}

    def watch(frame):
        n, ent = L.entries()
        common = dict(f=frame, gsp=e.w(GSP), clock=e.w(CLOCK), stopped=e.w(CLOCKSTOP), gmode=e.w(GMODE),
                      shootout=e.w(SHOOTOUT) & 0xFF)
        if n < state["n"]:
            log["resets"].append(dict(common, was=state["n"], now=n))
            state["kinds"] = state["kinds"][:n]
        for i in range(len(state["kinds"]), min(n, MAXSHOTS)):
            x, y, k = ent[i]
            if x == 0:
                break                                   # (still being written: the routine can run over a frame's end)
            objs = [dict(o=o, X=s16(e.w(XPOS + 2 * o)), Y=s16(e.w(YPOS + 2 * o)), side=e.w(SIDE + 2 * o)) for o in range(12)]
            log["new"].append(dict(common, i=i, x=x, y=y, kind=k & 3, vis=bool(k & 4), per=(k >> 3) & 3, noshot=bool(k & 0x20),
                                   shooter=L.w(4), scorer=e.w(SCORER), objs=objs, shots=team_shots(e),
                                   goals=[e.w(GOALS), e.w(GOALS + 2)]))
            state["kinds"].append(k & 3)
        for i in range(min(n, MAXSHOTS, len(state["kinds"]))):
            k = ent[i][2]
            if k & 3 != state["kinds"][i]:
                log["kind_changes"].append(dict(common, i=i, old=state["kinds"][i], new=k & 3, byte=k))
                state["kinds"][i] = k & 3
        state["n"] = n
        # 2026-12-16: NOSE4Web's Blocked Shots (a byte a roster place at $7E:FE40, SA-1 $40:5600, visitors +$1A;
        # totals words +$34 / +$36) and every touch (the last touch $0CF3 changing) while a shot was pending
        blk = (lambda o: L.bw[0x5600 + o]) if L.bw is not None else (lambda o: e.ram[0xFE40 + o])
        bc = bytes(blk(i) for i in range(0x34))
        bt = [blk(0x34) | blk(0x35) << 8, blk(0x36) | blk(0x37) << 8]
        if state.get("bt") is not None and (bt != state["bt"] or bc != state["bc"]):
            log.setdefault("blocks", []).append(dict(common, was=state["bt"], now=bt,
                                                     places=[i for i in range(0x34) if bc[i] != state["bc"][i]]))
        lp = e.w(SCORER)
        sh = bool(e.w(SFLAGS) & 0x1000)                 # a shot in flight
        if state.get("sh") and not sh:
            log.setdefault("touches", []).append(dict(common, pend=state["pend"], lp=lp, lp_was=state.get("lp"),
                                                      pos=e.w(0x0F43 + 2 * lp) if lp < 12 else None,
                                                      blk=state.get("bt") is not None and bt != state["bt"]))
        state["sh"] = sh
        state["bt"], state["bc"], state["lp"], state["pend"] = bt, bc, lp, s16(L.w(2))
        log["last"] = dict(common, n=n, entries=ent, mark=L.w(0xC), shots=team_shots(e), goals=[e.w(GOALS), e.w(GOALS + 2)],
                           blocks=bt)
    return watch, L


def boot_play(rom, out):
    import snes_qr_check as Q
    e = Q.boot(rom)
    e.sa1 = Q.is_sa1(rom)
    Q.to_play(e, rom, out)
    if not e.sa1:
        e.setw(Q.OPTPEN, 2)
    return e


def pads_of(e):
    return {a + 2 * i: e.w(a + 2 * i) for a, n in PADS for i in range(n)}


def computer_only(e):
    for i in range(5):
        e.setw(0x1C84 + 2 * i, 0)
        e.setw(0x19F6 + 2 * i, 0xFFFE)
        e.setw(0x19EC + 2 * i, 0xFFFF)
    e.setw(0x19D0, 0)
    e.setw(0x19D2, 0)


def play(rom, out, mode="cvc"):
    import lowload
    import snes_qr_check as Q
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = boot_play(rom, out)
    log = dict(rom=Path(rom).name, mode=mode, new=[], kind_changes=[], resets=[], ints=[])
    pads = pads_of(e)
    log["pads"] = {str(a): v for a, v in pads.items()}
    watch, L = make_watch(e, log)
    f, last, still, saved, top, pstart = 0, None, 0, set(), e.w(GSP), {}
    menu_key, menu_since, int_key, int_since, qr_seen = None, None, None, None, False
    from collections import deque
    ring, goals_now, goal_checks = deque(maxlen=4), [e.w(GOALS), e.w(GOALS + 2)], []
    log["goal_events"] = []
    ot_from = None
    while f < 60 * 60 * 60:
        if f % 120 == 0:
            ring.append(e.serialize())                  # (kept in memory: a goal the log misses is saved from here)
        e.run(1)
        f += 1
        watch(f)
        gl = [e.w(GOALS), e.w(GOALS + 2)]
        if gl != goals_now:
            ng = sum(k & 3 == 3 for _, _, k in L.entries()[1])
            goal_checks.append(dict(f=f, goals=gl, goal_entries=ng, ring=ring[0], gsp=e.w(GSP), clock=e.w(CLOCK),
                                    scorer=e.w(SCORER), pending=L.w(2), n=L.w(0), sf=e.w(SFLAGS) & 0x1000))
            goals_now = gl
        for gc in [g for g in goal_checks if f - g["f"] == 90]:
            ng = sum(k & 3 == 3 for _, _, k in L.entries()[1])
            ev = {k: v for k, v in gc.items() if k != "ring"}
            ev["goal_entries_after"] = ng
            ev["noted"] = ng >= sum(gc["goals"])     # (the entry can come in the goal's own frame: not "more than then")
            # every goal's state kept (force starts from them); named missgoal_ until 2026-12-17, when "noted" was
            # wrongly False for every goal (its entry comes in the goal's own frame)
            ev["state"] = f"goal_{len(log['goal_events'])}.state"
            (out / ev["state"]).write_bytes(gc["ring"])
            log["goal_events"].append(ev)
        goal_checks = [g for g in goal_checks if f - g["f"] < 90]
        g, c, stop = e.w(GSP), e.w(CLOCK), e.w(CLOCKSTOP)
        paused = e.w(SFLAGS) & 1
        if c > 300 and g < 3:
            e.setw(CLOCK, 300)
        so_on = e.w(SHOOTOUT) & 0xFF
        if so_on:
            so_frames = locals().get("so_frames", 0) + 1
            if so_frames == 300 and "pso" not in saved:
                (out / "pso.state").write_bytes(e.serialize())      # in the shootout (menu: START pauses it)
                saved.add("pso")
                log["shootout_at"] = dict(f=f, n=L.w(0), gsp=g, clock=c)
        if mode == "tie" and g < 3 and 10 < c and not stop and not paused and not so_on:
            e.setw(CLOCK, 2)
            e.setw(GOALS, 0)
            e.setw(GOALS + 2, 0)
        if g < 4 and not paused and not stop:
            pstart.setdefault(g, c)
            if f"p{g + 1}_start" not in saved and c < pstart[g]:
                (out / f"p{g + 1}_start.state").write_bytes(e.serialize())
                saved.add(f"p{g + 1}_start")
            n = L.w(0)
            if f"p{g + 1}_shot" not in saved and f"p{g + 1}_start" in saved and 0 < n <= MAXSHOTS and \
                    (L.b(0x13 + 4 * (n - 1)) >> 3) & 3 == min(g, 3):
                (out / f"p{g + 1}_shot.state").write_bytes(e.serialize())
                saved.add(f"p{g + 1}_shot")
            if f"p{g + 1}_mid" not in saved and pstart[g] > 20 and c <= pstart[g] // 2:
                (out / f"p{g + 1}_mid.state").write_bytes(e.serialize())
                saved.add(f"p{g + 1}_mid")
        if g >= 3 and ot_from is None:
            ot_from = sum(gl)
        ot_goal = ot_from is not None and sum(gl) > ot_from
        if f % 600 == 0 and g < 4 and c > 4 and not paused and not ot_goal:
            computer_only(e)
        elif (c <= 4 or paused or ot_goal) and f % 30 == 0:
            for a, v in pads.items():
                e.setw(a, v)
        still = still + 1 if c == last else 0
        last = c
        if g > top:
            top = g
            log["ints"].append(dict(f=f, gsp=g, goals=[e.w(GOALS), e.w(GOALS + 2)]))
        if f % 6 == 0 and (paused or g >= 4):
            im = Q.image(e)
            f += 1
            k = Q.ncol(im)
            if k == 2 and not qr_seen:
                qr_seen = True
                im.save(out / "qr_after.png")
                log["qr_after"] = dict(f=f, gsp=g)
                e.run(60)
                e.run(4, hold=["A"])
                f += 64
                continue
            mk = Q.key(im.crop((40, 96, 216, 150)))
            if g >= 4:
                if mk == menu_key:
                    if f - menu_since >= 600:
                        (out / "end.state").write_bytes(e.serialize())
                        im.save(out / "end.png")
                        watch(f)
                        log["end"] = dict(log["last"], pmenulist=e.w(PMENULIST), psitem=e.w(PSITEM))
                        break
                else:
                    menu_key, menu_since = mk, f
            elif paused and stop:
                if mk == int_key:
                    if f - int_since >= 300 and f"int{g}" not in saved and g >= 1:
                        (out / f"int{g}.state").write_bytes(e.serialize())
                        saved.add(f"int{g}")
                        log["ints"].append(dict(f=f, int=g, pmenulist=e.w(PMENULIST)))
                    if f - int_since >= 900:
                        Q.press(e, "START", 20)
                        int_key = None
                else:
                    int_key, int_since = mk, f
        if still >= 900 and not paused:
            Q.press(e, "START", 20)
            still = 0
        if f % 6000 == 0:
            lowload.breathe()
    log["frames"] = f
    (out / "log.json").write_text(json.dumps(log))
    report([out])


def report(outs):
    for o in outs:
        o = Path(o)
        log = json.loads((o / "log.json").read_text())
        end = log.get("end") or log.get("last", {})
        final = end.get("entries", [])
        cnt = {t: [0, 0, 0, 0] for t in ("home", "vis")}
        for x, y, k in final:
            cnt["vis" if k & 4 else "home"][k & 3] += 1
        res = dict(out=o.name, rom=log["rom"], mode=log["mode"], entries=len(final), resets=len(log["resets"]),
                   counts={t: dict(zip(KINDS, v)) for t, v in cnt.items()}, game=dict(shots=end.get("shots"), goals=end.get("goals")),
                   qr_after=log.get("qr_after"), ended=bool(log.get("end")))
        res["shots_match"] = [cnt[t][1] + cnt[t][3] == end.get("shots", [None, None])[i] for i, t in enumerate(("home", "vis"))]
        res["goals_match"] = [cnt[t][3] == end.get("goals", [None, None])[i] for i, t in enumerate(("home", "vis"))]
        off, far, side, per, stopped, noshot = [], [], [], [], [], []
        for ev in log["new"]:
            if ev["f"] <= 1:
                continue                                # (noted before the watch began)
            if ev["i"] < len(final):
                ev["x"], ev["y"] = final[ev["i"]][0], final[ev["i"]][1]     # (the routine can end a frame later)
            if ev["stopped"] or ev["gmode"] & 0x10 or ev["shootout"]:
                stopped.append(dict(i=ev["i"], kind=KINDS[ev["kind"]], noshot=ev["noshot"]))
            who = ev["scorer"] if ev["noshot"] else ev["shooter"] // 2
            best = []
            for ob in ev["objs"]:
                ex, ey = expected(ob["X"], ob["Y"], ob["side"], ob["o"] >= 6)
                best.append((max(abs(ex - ev["x"]), abs(ey - ev["y"])), ob["o"]))
            mine = next((d for d, ob in best if ob == who), None)
            off.append(mine if mine is not None else 999)
            if mine is None or mine > 2:
                far.append(dict(i=ev["i"], kind=KINDS[ev["kind"]], noshot=ev["noshot"], who=who, off=mine,
                                nearest=min(best)))
            if (who >= 6) != ev["vis"] and 0 <= who < 12:
                side.append(ev["i"])
            if ev["per"] != min(ev["gsp"], 3):
                per.append(dict(i=ev["i"], per=ev["per"], gsp=ev["gsp"]))
            if ev["noshot"]:
                noshot.append(dict(i=ev["i"], kind=KINDS[ev["kind"]], who=who, off=mine))
        res["place"] = dict(n=len(off), within2=sum(d <= 2 for d in off), far=far[:12])
        res["team_bit_wrong"] = side
        res["period_bits_wrong"] = per
        res["by_period"] = {g: sum(ev["gsp"] == g for ev in log["new"]) for g in range(5)}
        res["noted_while_stopped"] = stopped
        res["no_shot_goals"] = noshot
        res["kind_changes"] = [(k["i"], KINDS[k["old"]], KINDS[k["new"]], k["byte"]) for k in log["kind_changes"]]
        res["ints"] = log.get("ints")
        res["shootout_at"] = log.get("shootout_at")
        res["goal_events"] = [{k: v for k, v in g.items()} for g in log.get("goal_events", [])]
        if "blocks" in end:
            res["blocks"] = dict(map_blocked_of_home_shots=cnt["home"][2], map_blocked_of_vis_shots=cnt["vis"][2],
                                 home_blocks_total=end["blocks"][0], vis_blocks_total=end["blocks"][1],
                                 count_events=len(log.get("blocks", [])))
            tc = {}
            for t in log.get("touches", []):
                i = t["pend"]
                if not 0 <= i < len(final):
                    continue
                vis = bool(final[i][2] & 4)
                lp = t["lp"]
                who = ("goalie" if t["pos"] == 0 else "opp skater" if (lp >= 6) != vis else "teammate") if lp < 12 else "none"
                key = f"{who if t['lp'] != t.get('lp_was', -1) else 'no new touch'} {'body' if t['blk'] else 'no count'} -> {KINDS[final[i][2] & 3]}"
                tc[key] = tc.get(key, 0) + 1
            res["touches"] = tc
        print(json.dumps(res))


def load(rom, path):
    import snes_qr_check as Q
    e = Q.boot(rom)
    e.sa1 = Q.is_sa1(rom)
    e.unserialize(Path(path).read_bytes())
    return e


def snapshot(e):
    import snes_qr_check as Q
    return dict(ram=bytes(e.ram[:0x20000]), bw=bytes(e.bw[:]) if e.sa1 else b"", vram=bytes(e.vr[:0x10000]))


def diff_runs(a, b, base=0):
    out, s = [], None
    for i in range(len(a)):
        d = a[i] != b[i]
        if d and s is None:
            s = i
        elif not d and s is not None:
            out.append((s + base, i - 1 + base))
            s = None
    if s is not None:
        out.append((s + base, len(a) - 1 + base))
    return out


def menu(rom, out, name, back=0):
    import snes_qr_check as Q
    out = Path(out)
    d = out / f"menu_{name}"
    d.mkdir(parents=True, exist_ok=True)
    log = json.loads((out / "log.json").read_text())
    e = load(rom, out / f"{name}.state")
    L = Log(e)
    for a, v in log["pads"].items():
        e.setw(int(a), v)
    res = dict(state=name, gsp=e.w(GSP), clock=e.w(CLOCK), stopped=e.w(CLOCKSTOP), paused=bool(e.w(SFLAGS) & 1))
    if not res["paused"] and name.startswith("p"):
        for _ in range(12):
            Q.press(e, "START", 30)
            if e.w(SFLAGS) & 1:
                break
        e.run(60)
    n, ent = L.entries()
    res.update(paused_at=dict(gsp=e.w(GSP), clock=e.w(CLOCK), stopped=e.w(CLOCKSTOP), log_n=n,
                              periods=sorted({(k >> 3) & 3 for _, _, k in ent})),
               pmenulist=e.w(PMENULIST), pmenucount=e.w(PMENUCOUNT))
    items = []
    for k in range(30):
        items.append(e.w(PSITEM))
        if k and items[-1] == items[-2]:
            break
        Q.press(e, "DOWN")
    items = items[:-1]
    res["items"] = items
    Q.image(e).save(d / "menu_end.png")
    for _ in range(back):
        Q.press(e, "UP")
    res["opened_item"] = e.w(PSITEM)
    Q.image(e).save(d / "menu_last.png")
    before_pic = Q.key(Q.image(e))
    at_line = e.serialize()
    snap0 = snapshot(e)
    e.run(4, hold=["A"])
    nfr, im = Q.settle(e, 1500, 30)
    res["draw_frames"] = nfr
    im.save(d / "view0.png")
    res["kind_open"] = Q.ncol(im)
    snap_map = snapshot(e)
    res["ram_written_by_screen"] = [(hex(0x7E0000 + a), hex(0x7E0000 + b)) for a, b in diff_runs(snap0["ram"], snap_map["ram"])][:40]
    if e.sa1:
        res["bw_written_by_screen"] = [(hex(a), hex(b)) for a, b in diff_runs(snap0["bw"], snap_map["bw"])][:20]
    res["vram_written_by_screen"] = [(hex(a), hex(b)) for a, b in diff_runs(snap0["vram"], snap_map["vram"])][:20]
    views = [e.w(VIEW)]
    for k in range(7):
        e.run(4, hold=["RIGHT"])
        Q.settle(e, 600, 20)[1].save(d / f"right{k + 1}_view{e.w(VIEW)}.png")
        views.append(e.w(VIEW))
    res["right"] = views
    e.unserialize(at_line)
    e.run(4, hold=["A"])
    Q.settle(e, 1500, 30)
    lv = []
    for k in range(4):
        e.run(4, hold=["LEFT"])
        Q.settle(e, 600, 20)
        lv.append(e.w(VIEW))
    res["left"] = lv
    res["leave"] = {}

    def play_on(e):
        for _ in range(10):
            if not e.w(SFLAGS) & 1:
                break
            Q.press(e, "START", 30)
        keys = []
        for _ in range(600):
            e.run(1)
            keys.append(tuple(e.w(a + 2 * o) for a in (XPOS, YPOS) for o in range(16)) + (e.w(CLOCK), e.w(0x0AE7)))
        return keys, e.w(CLOCK), e.w(GSP)

    for b in ("B", "Y", "A", "X", "START"):
        # the map opened and left with b, against the same number of frames waited on the Shot Map line
        e.unserialize(at_line)
        e.run(4, hold=["A"])
        n1, _ = Q.settle(e, 1500, 30)
        e.run(4, hold=[b])
        n2, imb = Q.settle(e, 900, 60)
        imb.save(d / f"after_{b}.png")
        T = 8 + (n1 or 1500) + (n2 or 900)
        s1, at_map = snapshot(e), e.serialize()
        e.unserialize(at_line)
        e.run(T - 1)
        im0 = Q.image(e)
        im0.save(d / f"waited_{b}.png")
        s0, at_wait = snapshot(e), e.serialize()
        r = dict(frames=n2, psitem=e.w(PSITEM), picture_as_waited=Q.key(imb) == Q.key(im0),
                 vram=[(hex(x), hex(y)) for x, y in diff_runs(s0["vram"], s1["vram"])][:8],
                 wram=[(hex(0x7E0000 + x), hex(0x7E0000 + y)) for x, y in diff_runs(s0["ram"], s1["ram"])][:12])
        if e.sa1:
            r["bw"] = [(hex(0x400000 + x), hex(0x400000 + y)) for x, y in diff_runs(s0["bw"], s1["bw"])][:12]
        if b in ("B", "START"):
            e.unserialize(at_map)
            ka = play_on(e)
            e.unserialize(at_wait)
            kb = play_on(e)
            r["resume"] = dict(same_play_frames=sum(x == y for x, y in zip(ka[0], kb[0])), of=600, clock=[ka[1], kb[1]],
                               gsp=[ka[2], kb[2]])
        res["leave"][b] = r
    (d / "menu.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def full(rom, out, name):
    import random
    import snes_qr_check as Q
    out = Path(out)
    d = out / f"full_{name}"
    d.mkdir(parents=True, exist_ok=True)
    log = json.loads((out / "log.json").read_text())
    e = load(rom, out / f"{name}.state")
    for a, v in log["pads"].items():
        e.setw(int(a), v)
    if not e.w(SFLAGS) & 1:
        for _ in range(12):
            Q.press(e, "START", 30)
            if e.w(SFLAGS) & 1:
                break
    e.run(60)
    L = Log(e)
    rnd = random.Random(1)
    g = min(e.w(GSP), 3)
    L.setw(0, MAXSHOTS)
    L.setw(2, 0xFFFF)
    L.setw(0xC, 0x534D)
    for i in range(MAXSHOTS):
        L.setw(0x10 + 4 * i, rnd.randrange(0x0A, 0xF6))
        L.setb(0x12 + 4 * i, rnd.randrange(0x22, 0x9F))
        L.setb(0x13 + 4 * i, i % 4 | (4 if i % 8 >= 4 else 0) | ((i // 8) % (g + 1)) << 3)
    items = []
    for k in range(30):
        items.append(e.w(PSITEM))
        if k and items[-1] == items[-2]:
            break
        Q.press(e, "DOWN")
    e.run(4, hold=["A"])
    nfr, im = Q.settle(e, 1500, 30)
    im.save(d / "view0.png")
    res = dict(state=name, views=[(e.w(VIEW), nfr)])
    for k in range(5):
        e.run(4, hold=["RIGHT"])
        n2, im = Q.settle(e, 600, 20)
        im.save(d / f"view{e.w(VIEW)}_{k}.png")
        res["views"].append((e.w(VIEW), n2))
    (d / "full.json").write_text(json.dumps(res))
    print(json.dumps(res))


def reset_test(rom, out):
    import lowload
    import snes_qr_check as Q
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = boot_play(rom, out)
    L = Log(e)
    f = 0
    while L.w(0) < 3 and f < 60 * 60 * 10:
        if f % 600 == 0:
            computer_only(e)
        e.run(1)
        f += 1
    res = dict(before_reset=dict(n=L.w(0), mark=hex(L.w(0xC))))
    e.lib.retro_reset()
    e.run(1)
    res["after_reset"] = dict(n=L.w(0), mark=hex(L.w(0xC)))
    Q.to_play(e, rom, out)
    res["new_game"] = dict(n=L.w(0), mark=hex(L.w(0xC)), gsp=e.w(GSP), clock=e.w(CLOCK))
    n0, f = L.w(0), 0
    while L.w(0) == n0 and f < 60 * 60 * 10:
        if f % 600 == 0:
            computer_only(e)
        e.run(1)
        f += 1
    res["first_note"] = dict(n=L.w(0), was=n0, clock=e.w(CLOCK))
    (out / "reset.json").write_text(json.dumps(res))
    print(json.dumps(res))


PUCKX, PUCKY, PUCKVX, PUCKVY, PUCKZ, PUCKVZ, PUCKC, SHOTPLAYER = 0x0D71, 0x0DD3, 0x0EDF, 0x0EFF, 0x0DF9, 0x0E01, 0x0AD9, 0x0D29
POSN = 0x0F43
TOUCH = False      # force --touch: lastplayer set to the saving goalie as the puck goes in (the other team's touch)


def goal_watch(e, L, frames, hook=None):
    """Frames run until a goal (and 120 more): the log's new entries and kind changes, the shots and goals, the puck's
    last frames before the goal."""
    n0, ent0 = L.entries()
    g0, s0 = [e.w(GOALS), e.w(GOALS + 2)], team_shots(e)
    trail, at = [], None
    for f in range(frames):
        if hook:
            hook(e, f)
        e.run(1)
        trail = (trail + [(s16(e.w(PUCKX)), s16(e.w(PUCKY)), s16(e.w(PUCKVX)), s16(e.w(PUCKVY)), e.w(PUCKZ), s16(e.w(PUCKVZ)))])[-8:]
        if at is None and [e.w(GOALS), e.w(GOALS + 2)] != g0:
            at = f
            goal_trail = list(trail)
        if at is not None and f - at >= 120:
            break
    n, ent = L.entries()
    return dict(goal_at=at, trail=goal_trail if at is not None else None, new=[(i, ent[i]) for i in range(n0, n)],
                changed=[(i, ent0[i], ent[i]) for i in range(min(n0, n)) if ent0[i] != ent[i]],
                goals=[[e.w(GOALS), e.w(GOALS + 2)][t] - g0[t] for t in (0, 1)], shots=[team_shots(e)[t] - s0[t] for t in (0, 1)])


def place_of(e, o, ent):
    X, Y = s16(e.w(XPOS + 2 * o)), s16(e.w(YPOS + 2 * o))
    ex, ey = expected(X, Y, e.w(SIDE + 2 * o), o >= 6)
    return max(abs(ex - ent[0]), abs(ey - ent[1]))


PERIOD = None


def force(rom, out):
    """Forced paths: a tip (shotplayer set to a teammate while a shot that scores is in the air) from the goal states
    play saved (goal_*.state, earlier missgoal_*.state; 2-8 s before each goal); a goal within 3 s of a save (the puck put on a real goal's
    last frames, mirrored to the saving goalie's net, a few frames after the save); every case played alike without the
    change first."""
    out = Path(out)
    res = dict(tips=[], quick=[])
    states = sorted(out.glob("goal_*.state")) or sorted(out.glob("missgoal_*.state"))
    trail = None
    for st in states:
        e = load(rom, st)
        L = Log(e)
        base = e.serialize()
        plain = goal_watch(e, L, 900)
        if plain["goal_at"] is None:
            continue
        trail = trail or plain["trail"]
        e.unserialize(base)
        info = {}

        def tip(e, f):
            if "done" in info:
                return
            if e.w(SFLAGS) & 0x1000:
                info.setdefault("since", f)
                if f - info["since"] >= 2:
                    sh = e.w(SHOTPLAYER) // 2
                    team = range(6) if sh < 6 else range(6, 12)
                    px, py = s16(e.w(PUCKX)), s16(e.w(PUCKY))
                    mates = [o for o in team if o != sh and e.w(POSN + 2 * o) & 0xFF != 0]
                    o = min(mates, key=lambda o: abs(s16(e.w(XPOS + 2 * o)) - px) + abs(s16(e.w(YPOS + 2 * o)) - py))
                    e.setw(SHOTPLAYER, 2 * o)
                    info.update(done=True, shooter=sh, tipper=o, f=f)
        forced = goal_watch(e, L, 900, tip)
        if "done" not in info or forced["goal_at"] is None or info["f"] > forced["goal_at"]:
            res["tips"].append(dict(state=st.name, forced=False))
            continue
        goal_new = [(i, x) for i, x in forced["new"] if x[2] & 3 == 3]
        r = dict(state=st.name, shooter=info["shooter"], tipper=info["tipper"], plain=dict(new=plain["new"], changed=plain["changed"],
                 shots=plain["shots"], goals=plain["goals"]), forced=dict(new=forced["new"], changed=forced["changed"],
                 shots=forced["shots"], goals=forced["goals"]))
        if goal_new:
            r["tipper_off_px"] = place_of(e, info["tipper"], goal_new[-1][1])
        res["tips"].append(r)
    # a goal within 3 s of a save: from each period's states, play until a save is noted, then the puck into that net
    for st in sorted(out.glob("p*_shot.state")) + sorted(out.glob("p*_mid.state")):
        if trail is None:
            break
        e = load(rom, st)
        L = Log(e)
        for f in range(6000):
            n, ent = L.entries()
            pend = L.w(2)
            e.run(1)
            n2, ent2 = L.entries()
            if pend < MAXSHOTS and n2 > pend and ent2[pend][2] & 3 == 1 and not e.w(CLOCKSTOP):
                break
        else:
            continue
        saved_i, k = pend, ent2[pend][2]
        e.run(12)
        if e.w(CLOCKSTOP) or L.w(0) != n2:
            res["quick"].append(dict(state=st.name, skipped="the whistle or another note came first"))
            continue
        team = range(6) if k & 4 else range(6, 12)    # the team that saved: home if visitors shot
        gl = next(o for o in team if e.w(POSN + 2 * o) & 0xFF == 0)
        sign = 1 if s16(e.w(YPOS + 2 * gl)) > 0 else -1
        t = trail[-4]
        m = 1 if (t[1] > 0) == (sign > 0) else -1
        before = dict(lastplayer=e.w(SCORER), entry=ent2[saved_i], goalie=gl)
        if PERIOD is not None:
            # 2026-12-16 (NOSE4Web's item 4: a deflected goal takes the last shot only if it was in the same period):
            # the save made to look a period older, "gsp" the log's last-note period word (+6) one less, "bits" the
            # entry's period bits too; "same" left as it is (the control)
            if e.w(GSP) < 1:
                res["quick"].append(dict(state=st.name, skipped="period 1"))
                continue
            before["variant"] = PERIOD
            if PERIOD in ("gsp", "bits"):
                L.setw(6, e.w(GSP) - 1)
            if PERIOD == "bits":
                eb = 0x13 + 4 * saved_i
                L.setb(eb, (L.b(eb) & ~0x18) | ((min(e.w(GSP), 3) - 1) << 3))
            before["log_gsp_clock"] = [L.w(6), L.w(8)]
            before["last_note_F0_F2"] = [L.w(0xF0), L.w(0xF2)]
            before["n"], before["gsp_clock"] = L.w(0), [e.w(GSP), e.w(CLOCK)]
            before["entry_now"] = L.entries()[1][saved_i]
        if TOUCH:
            e.setw(SCORER, gl)                       # the saving goalie the last to touch it (the other team)
        e.setw(PUCKC, 0xFFFF)
        e.setw(PUCKX, (m * t[0]) & 0xFFFF)
        e.setw(PUCKY, (m * t[1]) & 0xFFFF)
        e.setw(PUCKVX, (m * t[2]) & 0xFFFF)
        e.setw(PUCKVY, (m * t[3]) & 0xFFFF)
        e.setw(PUCKZ, t[4])
        e.setw(PUCKVZ, t[5] & 0xFFFF)
        q = goal_watch(e, L, 240)
        n3, ent3 = L.entries()
        res["quick"].append(dict(state=st.name, saved_entry=saved_i, before=before, goal_at=q["goal_at"], goals=q["goals"],
                                 shots=q["shots"], new=q["new"], changed=q["changed"], lastplayer_at_goal=e.w(SCORER)))
    (out / (f"period_{PERIOD}.json" if PERIOD else "force.json")).write_text(json.dumps(res))
    print(json.dumps(res))


def shootout(rom, out, state="p3_mid"):
    """A 2-2 tie with 3 s left in period 3 (regular season), the pads as from the menus: the log before, through and after
    any shootout (shootoutmode $1D81), the map opened after it."""
    import snes_qr_check as Q
    out = Path(out)
    log = json.loads((out / "log.json").read_text())
    e = load(rom, out / f"{state}.state")
    L = Log(e)
    for a, v in log["pads"].items():
        e.setw(int(a), v)
    e.setw(0x34BC, 0)
    e.setw(GSP, 2)
    e.setw(CLOCK, 3)
    for x in (GOALS, GOALS + 2) + tuple(0x177E + 2 * i for i in range(8)):
        e.setw(x, 0)
    for x in (GOALS, GOALS + 2, 0x177E, 0x1780):
        e.setw(x, 2)
    n0, ent0 = L.entries()
    res = dict(state=state, before=n0, events=[])
    so_seen, prev = False, None
    for f in range(60 * 60 * 30):
        e.run(1)
        so = e.w(SHOOTOUT) & 0xFF
        so_seen |= bool(so)
        n, ent = L.entries()
        cur = (so, n, e.w(GSP))
        if cur != prev:
            res["events"].append(dict(f=f, shootout=so, n=n, gsp=e.w(GSP), goals=[e.w(GOALS), e.w(GOALS + 2)]))
            prev = cur
        if f % 300 == 0 and so:
            Q.image(e).save(out / f"so_{f:06d}.png")
        if e.w(GSP) >= 4 and f % 30 == 0 and (e.w(SFLAGS) & 1 or so_seen):
            break
        if e.w(GSP) >= 4 and not so and f % 240 == 0:
            Q.press(e, "START", 20)
    n, ent = L.entries()
    res.update(shootout_seen=so_seen, after=n, same_entries=ent[:n0] == ent0, game_goals=[e.w(GOALS), e.w(GOALS + 2)])
    (out / "shootout.state").write_bytes(e.serialize())
    Q.image(e).save(out / "after_shootout.png")
    (out / "shootout.json").write_text(json.dumps(res))
    print(json.dumps(res))


def main():
    a = sys.argv[1:]
    if a[0] == "play":
        play(a[1], a[2], a[3] if len(a) > 3 else "cvc")
    elif a[0] == "report":
        report(a[1:])
    elif a[0] == "menu":
        menu(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 0)
    elif a[0] == "full":
        full(a[1], a[2], a[3])
    elif a[0] == "period":
        global PERIOD
        PERIOD = a[3]
        force(a[1], a[2])
    elif a[0] == "force":
        global TOUCH
        TOUCH = "--touch" in a
        force(a[1], a[2])
    elif a[0] == "shootout":
        shootout(a[1], a[2], a[3] if len(a) > 3 else "p3_mid")
    elif a[0] == "reset":
        reset_test(a[1], a[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
