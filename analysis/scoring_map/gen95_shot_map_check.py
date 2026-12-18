"""NOSE4Web's shot map on NHL '95 Genesis (2026-12-15; builds NHL_95_shotmap, W18_shotmap, W18_shotmap_qr,
W18p_shotmap_qr; NHL 94's: gen_shot_map_check.py). The same code at '95's addresses: noted at doshot ($84BEE) as
missed where the shooter stands, made a save or goal by ChkShotStat ($8ABEE), blocked by a2touchpuck ($81492: a
skater of the other team; a goalie's touch only settles it), a goal without a shot added at .foundplayer ($8AC5E);
nothing noted with the clock stopped (gmode $FFBEF0 bit 0), in a replay (bit 4) or a shootout (gmode2 $FFBF00 bit 0).
The log: $FFDD00 count, +2 the shot not yet settled, +4 its shooter, +6 / +8 gsp and clock at the last note, +$A the
view, +$C 'SM', from +$10 4 bytes a shot (x word, y byte, kind byte: bits 0-1 missed / save / blocked / goal, bit 2
visitors, bits 3-4 period); emptied by StartGame ($9BF2). The screen: the last line of the pause menu's STATS tab.

  play ROM OUT [season|playoff|tie]   a computer game from Game Setup (5-minute periods, penalties on; tie: each
        regulation period's clock set to 2 s and the score kept 0-0, so overtime), the pads off while the clock runs;
        every frame the log watched (each new entry with every record's X / Y / pflags, each change of kind, the count
        going back); states: pN_mid (in play halfway through a period, N 1-3, 4 overtime), pN_start (the first frames of
        play of a period), pN_shot (just after the period's first note), end (the end menu standing; on the after-game QR builds the code first, left with pad 1's A).
        OUT/log.json
  report OUT ...   entries against the shooter's place through the map's rule, the team bit, the period bits, entries
        noted with the clock stopped, and saves + goals and goals against Game Stats
  menu ROM OUT NAME   from OUT/NAME.state (in play: START opens the pause menu first): the STATS tab's lines, Shot Map
        opened (frames until it stands, VDP register 18), every view by RIGHT and LEFT; A / B / C / START each leave it
        (the menu picture against before); then the game resumed against the same state resumed without the map: the
        frames of play compared one by one. OUT/menu_NAME/
  full ROM OUT NAME   from OUT/NAME.state: the log filled with 184 shots (all kinds, both teams, the periods so far), the
        map opened, each view
  newgame ROM OUT   a game to its end (2-second periods; g1_end.state), the log and its mark, the end menu's tabs
        and lines photographed (the ways to a new game, for from_end)
  from_end ROM OUT TAB LINE   from OUT/g1_end.state: that tab's line chosen, on to the new game: the log at its
        first frame of play and at its first note
  reset ROM OUT   notes in a game's 1st period, the console's reset, a new game: the log at its first frame of play
        and at its first note
  shootout ROM OUT   Shootout mode from Game Setup, the computer on both sides: notes during it, and the shots it counts
One emulator a process."""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

LOG, MAGIC, MAXSHOTS = 0xDD00, 0x534D, 184
GMODE, GMODE2, SFLAGS2, GSP, CLOCK, SHOTPL, LASTPL = 0xBEF0, 0xBF00, 0xBEF4, 0xC020, 0xC022, 0xBAD6, 0xBAD8
BASE, SZ = 0xAC62, 0x80
HOME, AWAY = 0xC288, 0xC5EE          # team stat blocks: +0 shots, +$C goals
SF12, TAB, ITEM = 0xBF0E, 0xDC69, 0xCADF
KINDS = ("missed", "save", "blocked", "goal")
BLK, BLKTOT = 0xEA90, (0xEB04, 0xEE6A)


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def entries(e):
    n = e.w(LOG)
    return n, [(e.w(LOG + 0x10 + 4 * i), e.b(LOG + 0x12 + 4 * i), e.b(LOG + 0x13 + 4 * i)) for i in range(min(n, MAXSHOTS))]


def expected(X, Y, pfl):
    d3, d4 = X, Y
    if not pfl & 0x80:
        d3, d4 = -d3, -d4
    d3 >>= 1
    d4 >>= 1
    if pfl & 0x40:
        d3, d4 = -d3, -d4
    return min(max(d4 + 160, 8), 0x137), min(max(d3 + 108, 0x28), 0xAF)


SFLAGS = 0xBEF2                                         # bit 0 sfpz: the pause menu up


def paused(e):
    return bool(e.b(SFLAGS) & 1 or e.b(SF12) & 1)


def in_play(e):
    return not e.w(GMODE) & 0x100 and not paused(e)


def make_watch(log):
    state = {"n": 0, "kinds": []}

    def watch(e, frame):
        n, ent = entries(e)
        gm = e.w(GMODE)
        common = dict(f=frame, gsp=e.w(GSP), clock=e.w(CLOCK), gmode=gm, stopped=bool(gm & 0x100),
                      replay=bool(gm & 0x1000), shootout=bool(e.b(GMODE2) & 1))
        if n < state["n"]:
            log["resets"].append(dict(common, was=state["n"], now=n))
            state["kinds"] = state["kinds"][:n]
        for i in range(len(state["kinds"]), min(n, MAXSHOTS)):
            x, y, k = ent[i]
            recs = [dict(r=r, X=signed(e.w(BASE + SZ * r)), Y=signed(e.w(BASE + SZ * r + 0x14)),
                         pfl=e.b(BASE + SZ * r + 0x62), pos=e.w(BASE + SZ * r + 0x34)) for r in range(12)]
            log["new"].append(dict(common, i=i, x=x, y=y, kind=k & 3, vis=bool(k & 4), per=(k >> 3) & 3,
                                   shotpl=e.w(SHOTPL), pending_shooter=e.w(LOG + 4), recs=recs,
                                   score=[e.w(HOME + 0xC), e.w(AWAY + 0xC)], shots=[e.w(HOME), e.w(AWAY)]))
            state["kinds"].append(k & 3)
        for i in range(min(n, MAXSHOTS, len(state["kinds"]))):
            k = ent[i][2] & 3
            if k != state["kinds"][i]:
                log["kind_changes"].append(dict(common, i=i, old=state["kinds"][i], new=k))
                state["kinds"][i] = k
        state["n"] = n
        # 2026-12-16: NOSE4Web's Blocked Shots ($FFEA90 a byte a roster place, visitors +$20; totals $FFEB04 /
        # $FFEE6A) and every touch (lastplayer $BAD8 changing) while a shot was pending
        bc = bytes(e.b(BLK + i) for i in range(64))
        bt = [e.w(t) for t in BLKTOT]
        if state.get("bt") is not None and (bt != state["bt"] or bc != state["bc"]):
            log.setdefault("blocks", []).append(dict(common, was=state["bt"], now=bt,
                                                     places=[i for i in range(64) if bc[i] != state["bc"][i]]))
        lp = e.w(0xBB80)                                # ltplayer: a2touchpuck's last touch
        sh = bool(e.b(SFLAGS2) & 0x10)                  # sf2shot: a shot in flight
        if state.get("sh") and not sh:
            log.setdefault("touches", []).append(dict(common, pend=state["pend"], lp=lp, lp_was=state.get("lp"),
                                                      pos=e.w(BASE + SZ * lp + 0x34) if lp < 12 else None,
                                                      blk=state.get("bt") is not None and bt != state["bt"]))
        state["sh"] = sh
        state["bt"], state["bc"], state["lp"], state["pend"] = bt, bc, lp, signed(e.w(LOG + 2))
        log["last"] = dict(common, n=n, entries=ent, mark=e.w(LOG + 0xC), home_shots=e.w(HOME), away_shots=e.w(AWAY),
                           blocks=bt,
                           home_goals=e.w(HOME + 0xC), away_goals=e.w(AWAY + 0xC))
    return watch


def start_game(rom, mode, e=None):
    import gen95_lines95_check as L
    if e is not None:                                   # the same emulator (after a reset): L.start's presses on it
        keep = L.Emu
        L.Emu = lambda r: e
        try:
            return L.start(rom, 1, 2, 1, plen=0, mode=mode)
        finally:
            L.Emu = keep
    return L.start(rom, 1, 2, 1, plen=0, mode=mode)


def play_game(e, out, mode, log, prefix="", short=False, stop_at=None):
    """The game from its first frame of play to the end menu standing (or stop_at(e, f) true)."""
    import gen95_lines95_check as L
    import lowload
    from gen_qr_check import image, key, kind, pads_off, Sys95 as S
    watch = make_watch(log)
    pads = (e.w(S.CONT1), e.w(S.CONT2))
    f, still, lastc, menu_since, mk_last, saved = 0, 0, None, None, None, set()
    period_clock = {}
    qr_seen = False
    while f < 60 * 60 * 60:
        watch(e, f)
        if stop_at and stop_at(e, f):
            return "stopped"
        menu = e.b(SF12) & 1
        g, c = e.w(GSP), e.w(CLOCK)
        if g < 4 and in_play(e):
            period_clock.setdefault(g, c)
            if f"p{g + 1}_start" not in saved and c < period_clock[g]:
                (out / f"{prefix}p{g + 1}_start.state").write_bytes(e.serialize())
                saved.add(f"p{g + 1}_start")
            n_log = e.w(LOG)
            if f"p{g + 1}_shot" not in saved and 0 < n_log <= MAXSHOTS and \
                    (e.b(LOG + 0x13 + 4 * (n_log - 1)) >> 3) & 3 == min(g, 3) and f"p{g + 1}_start" in saved:
                (out / f"{prefix}p{g + 1}_shot.state").write_bytes(e.serialize())   # just after the period's first note
                saved.add(f"p{g + 1}_shot")
            if f"p{g + 1}_mid" not in saved and c <= period_clock[g] // 2 and period_clock[g] > 20:
                (out / f"{prefix}p{g + 1}_mid.state").write_bytes(e.serialize())
                saved.add(f"p{g + 1}_mid")
        if f % 10 == 0:
            if (short and g < 3 or mode == "tie" and g < 3) and in_play(e) and c > 2 and not e.w(GMODE) & 0x100:
                e.setw(CLOCK, 2)
                if mode == "tie":
                    e.setw(HOME + 0xC, 0)
                    e.setw(AWAY + 0xC, 0)
            if c > 4 and not menu and g < 4:
                pads_off(e, S)
            else:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
        if g >= 3 and (c <= 4 or menu) and f % 6 == 0:
            im = image(e)
            f += 1
            k = kind(im)
            if k == "qr" and not qr_seen:
                qr_seen = True
                im.save(out / f"{prefix}qr_after.png")
                log["qr_after"] = dict(f=f, gsp=g)
                e.run(60)
                e.run(4, hold=["A"])
                f += 64
                continue
            if g >= 4 and menu and k == "other":
                mk = key(im.crop(S.MENU_CROP))
                if mk == mk_last:
                    if f - menu_since >= 600:
                        (out / f"{prefix}end.state").write_bytes(e.serialize())
                        im.save(out / f"{prefix}end.png")
                        watch(e, f)
                        log["end"] = dict(log["last"], tab=e.b(TAB), item=e.b(ITEM))
                        return "end"
                else:
                    mk_last, menu_since = mk, f
            else:
                mk_last = None
        e.run(1)
        f += 1
        still = still + 1 if c == lastc else 0
        lastc = c
        if still and still % 900 == 0 and g < 4:
            L.press(e, "C" if menu else "START")
        if f % 6000 == 0:
            lowload.breathe()
    return "timeout"


def new_log(rom, mode):
    return dict(rom=Path(rom).name, mode=mode, new=[], kind_changes=[], resets=[])


def play(rom, out, mode="season"):
    import lowload
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = start_game(rom, 3 if mode == "playoff" else None if mode != "keep" else None)
    log = new_log(rom, mode)
    log["result"] = play_game(e, out, mode, log)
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
        res = dict(out=o.name, rom=log["rom"], mode=log["mode"], result=log.get("result"), entries=len(final),
                   resets=len(log["resets"]), counts={t: dict(zip(KINDS, v)) for t, v in cnt.items()},
                   game_stats=dict(shots=[end.get("home_shots"), end.get("away_shots")],
                                   goals=[end.get("home_goals"), end.get("away_goals")]),
                   qr_after=log.get("qr_after"))
        res["shots_match"] = [cnt["home"][1] + cnt["home"][3] == end.get("home_shots"),
                              cnt["vis"][1] + cnt["vis"][3] == end.get("away_shots")]
        res["goals_match"] = [cnt["home"][3] == end.get("home_goals"), cnt["vis"][3] == end.get("away_goals")]
        off, worst, side, per, stopped, right = [], [], [], [], [], {"home": [0, 0], "vis": [0, 0]}
        for ev in log["new"]:
            if ev["stopped"] or ev["replay"] or ev["shootout"]:
                stopped.append(ev["i"])
            sp = ev["shotpl"] if ev["kind"] != 3 else ev["shotpl"]
            cands = [ev["pending_shooter"], ev["shotpl"]]
            best = None
            for r in cands:
                if 0 <= r < 12:
                    rec = ev["recs"][r]
                    ex, ey = expected(rec["X"], rec["Y"], rec["pfl"])
                    d = max(abs(ex - ev["x"]), abs(ey - ev["y"]))
                    if best is None or d < best[0]:
                        best = (d, r, rec)
            if best:
                off.append(best[0])
                if best[0] > 2:
                    worst.append(dict(i=ev["i"], off=best[0], kind=KINDS[ev["kind"]], f=ev["f"]))
                if (best[2]["pfl"] & 0x40 != 0) != ev["vis"]:
                    side.append(ev["i"])
            if ev["per"] != min(ev["gsp"], 3):
                per.append(dict(i=ev["i"], per=ev["per"], gsp=ev["gsp"]))
            t = "vis" if ev["vis"] else "home"
            right[t][0] += ev["x"] > 160
            right[t][1] += 1
        res["place_off_px"] = dict(n=len(off), max=max(off) if off else None, over2=worst[:10])
        res["team_bit_wrong"] = side
        res["period_bits_wrong"] = per
        res["by_period"] = {g: sum(ev["gsp"] == g for ev in log["new"]) for g in range(5)}
        res["right_of_centre"] = right
        res["noted_while_stopped"] = stopped
        res["kind_changes"] = [(k["i"], KINDS[k["old"]], KINDS[k["new"]]) for k in log["kind_changes"]]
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


def colours(im):
    return sorted(c for _, c in (im.getcolors(1 << 16) or []))


def reg18(e):
    from gen_setup_screen import VRAM_AT
    return e.serialize()[VRAM_AT + 0x10100 + 18]


def visible(e, path):
    """The picture with VDP register 18 cleared in a copy of the state: plane A under the window."""
    from gen_qr_check import image
    from gen_setup_screen import VRAM_AT
    keep = e.serialize()
    st = bytearray(keep)
    r = st[VRAM_AT + 0x10100 + 18]
    st[VRAM_AT + 0x10100 + 18] = 0
    e.unserialize(bytes(st))
    image(e).save(path)
    e.unserialize(keep)
    return r


def to_menu(e):
    """The pause menu open (START in play), pad 1 given its team for the menus."""
    import gen95_lines95_check as L
    e.setw(0xBF4C, 1)                                   # pad 1 on the home team (the states keep the pads off)
    for _ in range(10):
        if paused(e):
            break
        L.press(e, "START")
        e.run(60)
    e.run(60)
    return paused(e)


def tab_items(e, tab):
    from gen_qr_check import goto95, press
    goto95(e, tab, 0)
    items = [e.b(ITEM)]
    for _ in range(12):
        press(e, "DOWN")
        items.append(e.b(ITEM))
        if items[-1] == items[-2]:
            break
    return items[:-1]


def open_map(e):
    from gen_qr_check import settle
    e.run(4, hold=["C"])
    return settle(e, 1200, 30)


def resume_frames(e, n=600):
    """START (or C on the INFO tab's first line) until play runs; then n frames' hashes."""
    import gen95_lines95_check as L
    from gen_qr_check import image, key, goto95
    f = 0
    for k in range(6):
        if not paused(e):
            break
        if k < 3:
            L.press(e, "START")
        else:
            goto95(e, 0, 0)
            L.press(e, "C")
        e.run(30)
    keys = []
    while f < 3000 and not in_play(e):
        e.run(1)
        f += 1
    for k in range(n):
        keys.append(key(image(e)))
    return dict(frames_to_play=f, gsp=e.w(GSP), clock=e.w(CLOCK), keys=keys)


def menu(rom, out, name):
    from emu import Emu
    from gen_qr_check import image, key, settle, goto95, kind
    out = Path(out)
    d = out / f"menu_{name}"
    d.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.unserialize((out / f"{name}.state").read_bytes())
    playing = in_play(e)
    res = dict(state=name, gsp=e.w(GSP), clock=e.w(CLOCK), log_n=e.w(LOG), from_play=playing)
    res["menu_opened"] = to_menu(e) if playing else True
    n, ent = entries(e)                                 # the log as the map will see it (play runs until the pause)
    res["paused_at"] = dict(gsp=e.w(GSP), clock=e.w(CLOCK), log_n=n, periods=sorted({(k >> 3) & 3 for _, _, k in ent}))
    at_pause = e.serialize()
    res["stats_tab"] = tab_items(e, 1)
    last = res["stats_tab"][-1]
    labels = {}
    for i in res["stats_tab"]:
        goto95(e, 1, i)
        image(e).save(d / f"stats_line{i}.png")
    e.unserialize(at_pause)
    e.run(10)
    shot_line = last
    if kind_after(e, last) == "qr":               # the QR builds after the game: QR CODE last, SHOT MAP before it
        shot_line = res["stats_tab"][-2]
        res["qr_line"] = last
    res["shot_map_line"] = shot_line
    e.unserialize(at_pause)
    e.run(10)
    goto95(e, 1, shot_line)
    before = image(e)
    before.save(d / "menu_before.png")
    at_line = e.serialize()
    n, im = open_map(e)
    res["draw_frames"] = n
    im.save(d / "view0.png")
    res["window_reg18"] = visible(e, d / "view0_visible.png")
    res["right"] = [dict(view=e.w(LOG + 10), frames=n, picture=key(im))]
    for k in range(7):
        e.run(4, hold=["RIGHT"])
        n, im = settle(e, 600, 20)
        v = e.w(LOG + 10)
        im.save(d / f"right{k + 1}_view{v}.png")
        res["right"].append(dict(view=v, frames=n, picture=key(im)))
    e.unserialize(at_line)
    open_map(e)
    res["left"] = []
    for k in range(3):
        e.run(4, hold=["LEFT"])
        n, im = settle(e, 600, 20)
        v = e.w(LOG + 10)
        im.save(d / f"left{k + 1}_view{v}.png")
        res["left"].append(dict(view=v, frames=n))
    e.unserialize(at_line)
    open_map(e)
    at_map = e.serialize()
    res["leave"] = {}
    back = {}
    for b in ("A", "B", "C", "START"):
        e.unserialize(at_map)
        e.run(4, hold=[b])
        n, im = settle(e, 900, 60)
        im.save(d / f"after_{b}.png")
        res["leave"][b] = dict(frames=n, menu_picture_as_before=key(im) == key(before), tab=e.b(TAB), line=e.b(ITEM),
                               paused=paused(e), kind=kind(im))
        back[b] = e.serialize()
    if e.w(GSP) < 4:
        runs = {}
        for tag, st0 in (("without", at_line), ("with", back["A"])):
            e.unserialize(st0)
            runs[tag] = resume_frames(e)
            for k in (0, 300, 599):
                pass
        a, b = runs["without"], runs["with"]
        res["resume"] = dict(without=dict(frames_to_play=a["frames_to_play"], clock=a["clock"]),
                             with_map=dict(frames_to_play=b["frames_to_play"], clock=b["clock"]),
                             same_frames=sum(x == y for x, y in zip(a["keys"], b["keys"])), of=len(a["keys"]),
                             first_different=next((i for i, (x, y) in enumerate(zip(a["keys"], b["keys"])) if x != y), None))
        e.unserialize(back["A"])
        resume_frames(e, 1)
        e.run(120)
        image(e).save(d / "play_after_map.png")
    (d / "menu.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k not in ("right",)}),
          "views", [(r["view"], r["frames"]) for r in res["right"]])


def kind_after(e, line):
    from gen_qr_check import goto95, image, kind, settle
    keep = e.serialize()
    goto95(e, 1, line)
    e.run(4, hold=["C"])
    n, im = settle(e, 900, 30)
    k = kind(im)
    e.unserialize(keep)
    return k


def fill(e, n=MAXSHOTS, seed=1):
    import random
    rnd = random.Random(seed)
    e.setw(LOG, n)
    e.setw(LOG + 2, 0xFFFF)
    e.setw(LOG + 0xC, MAGIC)
    g = min(e.w(GSP), 3)
    for i in range(n):
        a = LOG + 0x10 + 4 * i
        e.setw(a, rnd.randrange(8, 0x138))
        e.setb(a + 2, rnd.randrange(0x28, 0xB0))
        e.setb(a + 3, i % 4 | (4 if i % 8 >= 4 else 0) | ((i // 8) % (g + 1)) << 3)


def full(rom, out, name):
    from emu import Emu
    from gen_qr_check import settle, goto95
    out = Path(out)
    d = out / f"full_{name}"
    d.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.unserialize((out / f"{name}.state").read_bytes())
    if in_play(e):
        to_menu(e)
    items = tab_items(e, 1)
    line = items[-1] if kind_after(e, items[-1]) != "qr" else items[-2]
    fill(e)
    goto95(e, 1, line)
    n, im = open_map(e)
    im.save(d / "view0.png")
    res = dict(state=name, gsp=e.w(GSP), views=[dict(view=e.w(LOG + 10), frames=n)])
    for k in range(5):
        e.run(4, hold=["RIGHT"])
        n, im = settle(e, 600, 20)
        v = e.w(LOG + 10)
        im.save(d / f"view{v}_{k}.png")
        res["views"].append(dict(view=v, frames=n))
    (d / "full.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def first_note(e, limit=60 * 60 * 10):
    from gen_qr_check import pads_off, Sys95 as S
    n0, f = e.w(LOG), 0
    while f < limit:
        if f % 60 == 0:
            pads_off(e, S)
        e.run(1)
        f += 1
        if e.w(LOG) != n0:
            return dict(n=e.w(LOG), was=n0, gsp=e.w(GSP), clock=e.w(CLOCK), f=f)
    return None


def newgame(rom, out):
    import lowload
    from gen_qr_check import goto95, image, press
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    res = {}
    e = start_game(rom, None)
    log = new_log(rom, "season")
    # game 1: a few notes first (the clock running), then 2-second periods to the end
    res["game1_first"] = first_note(e, 1800)            # (None on a ROM without the map)
    e.run(1800)
    res["game1"] = play_game(e, out, "season", log, "g1_", short=True)
    res["game1_end"] = dict(n=e.w(LOG), mark=e.w(LOG + 0xC))
    # the end menu: each tab's lines, for the way to a new game
    res["end_tabs"] = {}
    for t in (0, 1, 2):
        res["end_tabs"][t] = tab_items(e, t)
        for i in res["end_tabs"][t]:
            goto95(e, t, i)
            image(e).crop((88, 104, 232, 172)).save(out / f"g1_end_tab{t}_line{i}.png")
    (out / "newgame.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def reset_test(rom, out):
    """Notes in a game's 1st period, the console's reset, Game Setup and a new game: the log at its first frame of
    play and at its first note."""
    import lowload
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    res = {}
    e = start_game(rom, None)
    res["first"] = first_note(e)
    while e.w(LOG) < 3:
        first_note(e)
    res["before_reset"] = dict(n=e.w(LOG), mark=hex(e.w(LOG + 0xC)), gsp=e.w(GSP), clock=e.w(CLOCK))
    e.lib.retro_reset()
    e.run(1)
    res["after_reset"] = dict(n=e.w(LOG), mark=hex(e.w(LOG + 0xC)))
    e = start_game(rom, None, e)
    res["new_game_start"] = dict(n=e.w(LOG), mark=hex(e.w(LOG + 0xC)), gsp=e.w(GSP), clock=e.w(CLOCK))
    res["new_game_first_note"] = first_note(e)
    (out / "reset.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def from_end(rom, out, tab, line):
    """From OUT/g1_end.state: tab / line opened with C, then on until play: the log at the new game's first frame of
    play and at its first note."""
    import gen95_lines95_check as L
    from emu import Emu
    from gen_qr_check import goto95, image, pads_off, Sys95 as S
    out = Path(out)
    e = Emu(rom)
    e.unserialize((out / "g1_end.state").read_bytes())
    res = dict(log_at_end=e.w(LOG))
    goto95(e, tab, line)
    L.press(e, "C")
    e.run(300)
    image(e).save(out / "exit_setup.png")
    res["after_exit"] = dict(n=e.w(LOG), mark=hex(e.w(LOG + 0xC)))
    e = start_game(rom, None, e)                        # Game Setup: the same presses as the first game's
    res["in_play"] = in_play(e)
    res["new_game_start"] = dict(n=e.w(LOG), mark=hex(e.w(LOG + 0xC)), gsp=e.w(GSP), clock=e.w(CLOCK))
    res["new_game_first_note"] = first_note(e)
    (out / "from_end.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def shootout(rom, out):
    import gen95_lines95_check as L
    import lowload
    from gen_qr_check import pads_off, Sys95 as S
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = start_game(rom, 0xC)
    log = new_log(rom, "shootout")
    watch = make_watch(log)
    res = dict(start=dict(n=e.w(LOG), gmode2=e.b(GMODE2)))
    shots0 = [e.w(HOME), e.w(AWAY)]
    f, sh = 0, 0
    while f < 60 * 60 * 12 and not e.b(GMODE2) & 8:
        if f % 60 == 0:
            pads_off(e, S)
        if f % 600 == 0 and e.b(SF12) & 1:
            L.press(e, "START")
        if e.b(SFLAGS2) & 0x10:
            sh += 1
        e.run(1)
        f += 1
        watch(e, f)
    res["end"] = dict(f=f, gmode2=e.b(GMODE2), n=e.w(LOG), new=len(log["new"]), sf2shot_frames=sh,
                      shots=[e.w(HOME) - shots0[0], e.w(AWAY) - shots0[1]], goals=[e.w(0xD180), e.w(0xD182)])
    (out / "shootout.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def main():
    a = sys.argv[1:]
    if a[0] == "play":
        play(a[1], a[2], a[3] if len(a) > 3 else "season")
    elif a[0] == "report":
        report(a[1:])
    elif a[0] == "menu":
        menu(a[1], a[2], a[3])
    elif a[0] == "full":
        full(a[1], a[2], a[3])
    elif a[0] == "newgame":
        newgame(a[1], a[2])
    elif a[0] == "reset":
        reset_test(a[1], a[2])
    elif a[0] == "from_end":
        from_end(a[1], a[2], int(a[3]), int(a[4]))
    elif a[0] == "shootout":
        shootout(a[1], a[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
