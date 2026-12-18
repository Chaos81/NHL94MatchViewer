"""NOSE4Web's shot map (NHL '94 Genesis, 2026-12-15; builds nhl94_shotmap, nhl94_shotmap_qr, CDL12_shotmap,
CDL12_shotmap_qr). Every shot is noted at doshot ($C346) as missed where the shooter stands; ChkShotStat ($12F44) makes
it a save or a goal, a2touchpuck ($101A4) blocked (a skater of the other team first) or a save (their goalie); a goal
credited without a shot (.foundplayer $12FB4) is added where the scorer stands. The log: $FFED00 count, +2 the shot
not yet settled, +4 its shooter, +6 / +8 gsp and clock at the last note, +$C the mark 'SM', from +$10 4 bytes a shot:
x on the map (word: home shoots right), y (byte), kind (bits 0-1: 0 missed, 1 save, 2 blocked, 3 goal; bit 2
visitors; bits 3-4 period). The screen (the menu's last item) uses $FFE000-$E7FF.

  games ROM OUT N [FIRST]   computer games recorded and converted as cvc_record.py does (5-minute periods, penalties
        on, line changes off), and every frame the log watched: each new entry (the frame, the shooter's record, its
        X / Y / pflags, gmode, the clock), each change of kind, the count going back, the mark; the team stats at the
        end. OUT/shotlog_NN.json
  report OUT   each game: entries against the converter's shots (matched by frame and team), the place against the
        shooter's own position put through the map's rule and against the puck's at release, each kind against the
        converter's result, entries noted with the clock stopped or in a highlight, and the totals against Game Stats.
  play ROM OUT season|playoff|pot   a computer game from power-on (5-minute periods, penalties on, line changes on;
        pot: playoffs, regulation's clocks at 2 s so 0-0 into overtime, overtime played): int1-3.state and end.state
        at each break's menu
  menu ROM OUT NAME [BACK]   from OUT/NAME.state: the menu walked to its last item (BACK items up from there),
        Shot Map opened (frames until it stands),
        every view by RIGHT and back by LEFT (wrapping), the log decoded against the marks' counts; each of A / B / C /
        START leaves it (the menu picture against before, the colours); then the game resumed against the same
        state resumed without the map: the next period's frames side by side. OUT/menu_NAME/
  full ROM OUT NAME   from OUT/NAME.state: the log filled with 184 shots spread over the rink (all kinds, both teams,
        all periods), the map opened: frames to draw, each view's marks counted on the screen against the log
  newgame ROM OUT     a game to its end (season), Exit Game, a new game whose periods last 2 s (no shots): the log at
        each of its breaks (g2_*.state for `menu`)
  quit ROM OUT        three shots into a game, the console's reset (the pause menu in play has no Exit Game), a new
        game: the log after the reset and when the new game's first shot comes
  posts ROM OUT   shots off the posts (builds with NOSE4Web's posts count): from a moment of play, the home skater in
        record 2 given the puck at spots across the top net's mouth (x -60..60, y 150-200) with the goalie moved to the
        corner and the rest parked, C tapped with no direction, Left or Right; per shot the posts counts, the map's
        new entry and its kind, the home shots and goals in Game Stats
  stick ROM OUT   the same scripted shots with the goalie left in the net (stick saves: does each count as a shot)
  pm ROM OUT      a computer game with both goalies held out at the side of their nets, so goals pile up: the
        plus-minus log ($FFDEF4), $FFE000-$FFE23F and $FFF900-$FFF97F at each break, after the QR code, the Shot Map
        and the QR Code item
One emulator a process."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))

LOG, MAGIC, MAXSHOTS = 0xED00, 0x534D, 184
SEED = 0xD066
GMODE, GMODE2, SFLAGS2, GSP, CLOCK, SHOTPL = 0xC2EA, 0xC2FA, 0xC2EE, 0xC466, 0xC468, 0xBED8
BASE, SZ = 0xB04A, 0x80
HOME, AWAY = 0xC6CE, 0xCA32          # team stat blocks: +0 shots, +$C goals
KINDS = ("missed", "save", "blocked", "goal")
BLK, BLKTOT = 0xE890, (0xE904, 0xEC68)


def entries(e):
    n = e.w(LOG)
    out = []
    for i in range(min(n, MAXSHOTS)):
        a = LOG + 0x10 + 4 * i
        x = e.w(a)
        y = e.b(a + 2)
        k = e.b(a + 3)
        out.append((x, y, k))
    return n, out


def expected(X, Y, pfl):
    """The map's rule from a record's X, Y and pflags (pfgoal bit 7: shooting at the top net; pfteam bit 6)."""
    d3, d4 = X, Y
    if not pfl & 0x80:
        d3, d4 = -d3, -d4
    d3 >>= 1
    d4 >>= 1
    if pfl & 0x40:
        d3, d4 = -d3, -d4
    return d4 + 160, d3 + 108


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def make_watch(log):
    state = {"n": 0, "kinds": [], "mark": None, "posts": None}
    log.setdefault("posts", [])

    def watch(e, frame):
        n, ent = entries(e)
        mark = e.w(LOG + 0xC)
        if mark != state["mark"]:
            log["marks"].append(dict(f=frame, mark=mark, n=n))
            state["mark"] = mark
        gm = e.w(GMODE)
        common = dict(f=frame, gsp=e.w(GSP), clock=e.w(CLOCK), gmode=gm, stopped=bool(gm & 1), highlight=bool(gm & 0x10),
                      shootout=bool(e.b(GMODE2) & 1))
        if n < state["n"]:
            log["resets"].append(dict(common, was=state["n"], now=n))
            state["kinds"] = state["kinds"][:n]
        for i in range(len(state["kinds"]), min(n, MAXSHOTS)):
            x, y, k = ent[i]
            sp = e.w(SHOTPL)
            recs = []
            for r in range(12):
                b = BASE + SZ * r
                recs.append(dict(r=r, X=signed(e.w(b)), Y=signed(e.w(b + 0x14)), pfl=e.b(b + 0x62), pos=e.b(b + 0x35)))
            log["new"].append(dict(common, i=i, x=x, y=y, kind=k & 3, vis=bool(k & 4), per=(k >> 3) & 3, shotpl=sp,
                                   recs=recs, puck=[signed(e.w(BASE + SZ * 14)), signed(e.w(BASE + SZ * 14 + 0x14))]))
            state["kinds"].append(k & 3)
        for i in range(min(n, MAXSHOTS, len(state["kinds"]))):
            k = ent[i][2] & 3
            if k != state["kinds"][i]:
                log["kind_changes"].append(dict(common, i=i, old=state["kinds"][i], new=k))
                state["kinds"][i] = k
        state["n"] = n
        pw = [e.w(0xE906), e.w(0xEC6A)]                 # NOSE4Web's posts counts (home, visitors), on builds with them
        if state["posts"] is not None and pw != state["posts"]:
            log["posts"].append(dict(common, was=state["posts"], now=pw, pending=signed(e.w(LOG + 2)), n=n,
                                     lastplayer=e.w(0xBEDA), shotpl=e.w(SHOTPL)))
        state["posts"] = pw
        # 2026-12-16 (blocks are body stops only): NOSE4Web's Blocked Shots counts ($FFE890, a byte a roster place,
        # visitors +$20; totals $FFE904 / $FFEC68) and every touch (lastplayer $BEDA changing) while a shot was pending
        bc = bytes(e.b(BLK + i) for i in range(64))
        bt = [e.w(t) for t in BLKTOT]
        if state.get("bt") is not None and (bt != state["bt"] or bc != state["bc"]):
            log.setdefault("blocks", []).append(dict(common, was=state["bt"], now=bt,
                                                     places=[i for i in range(64) if bc[i] != state["bc"][i]]))
        state["bt"], state["bc"] = bt, bc
        lp = e.w(0xBF7A)                                # ltplayer: a2touchpuck's last touch (SCnum)
        sh = bool(e.b(SFLAGS2) & 0x10)                  # sf2shot: a shot in flight
        if state.get("sh") and not sh:
            log.setdefault("touches", []).append(dict(common, pend=state["pend"], lp=lp, lp_was=state.get("lp"),
                                                      pos=e.b(BASE + SZ * lp + 0x35) if lp < 12 else None,
                                                      blk=bt != state.get("bt_prev"), shots=[e.w(HOME), e.w(AWAY)]))
        state["lp"], state["pend"], state["bt_prev"], state["sh"] = lp, signed(e.w(LOG + 2)), bt, sh
        if e.w(GSP) >= 4 and "end" not in log:
            log["end"] = dict(common, n=n, entries=ent, posts=pw, blocks=[e.w(t) for t in BLKTOT], home_shots=e.w(HOME), away_shots=e.w(AWAY),
                              home_goals=e.w(HOME + 0xC), away_goals=e.w(AWAY + 0xC))
    return watch


def games(rom, out, n_games, first):
    import cvc_record
    import lowload
    out = Path(out)
    (out / "matches").mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    for n in range(first, first + n_games):
        r = subprocess.run([sys.executable, __file__, "--one", rom, str(n), str(out)], capture_output=True, text=True)
        print((r.stdout.strip().splitlines() or [r.stderr[-600:]])[-1], flush=True)
        folder = out / "captures" / f"cvc_genesis_{n:02d}"
        if (folder / "capture.json").exists():
            c = subprocess.run([sys.executable, str(ROOT / "tools" / "export_match.py"), str(folder), "--rom", rom,
                                "--out", str(out / "matches")], capture_output=True, text=True)
            print("  converted:", (c.stdout.strip().splitlines() or [c.stderr[-300:]])[-1], flush=True)
        lowload.breathe()


def one(rom, n, out):
    import cvc_record
    log = dict(rom=Path(rom).name, game=n, new=[], kind_changes=[], resets=[], marks=[])
    cvc_record.one("genesis", rom, n, Path(out), make_watch(log))
    (Path(out) / f"shotlog_{n:02d}.json").write_text(json.dumps(log))
    print(json.dumps(dict(game=n, entries=len(log["new"]), changes=len(log["kind_changes"]), resets=len(log["resets"]),
                          end={k: v for k, v in log.get("end", {}).items() if k != "entries"})))


def load_match(p):
    s = Path(p).read_text(encoding="utf-8")
    return json.loads(s[s.index("{"):s.rindex("}") + 1])


def report(out):
    out = Path(out)
    allres = []
    for p in sorted(out.glob("shotlog_*.json")):
        log = json.loads(p.read_text())
        n = log["game"]
        mp = next(iter((out / "matches").glob(f"cvc_genesis_{n:02d}*.js")), None)
        m = load_match(mp) if mp else None
        end = log.get("end", {})
        final = end.get("entries", [])
        cnt = {t: [0, 0, 0, 0] for t in ("home", "vis")}
        for x, y, k in final:
            cnt["vis" if k & 4 else "home"][k & 3] += 1
        res = dict(game=n, rom=log["rom"], entries=len(final), resets=len(log["resets"]),
                   counts={t: dict(zip(KINDS, v)) for t, v in cnt.items()},
                   game_stats=dict(home_shots=end.get("home_shots"), away_shots=end.get("away_shots"),
                                   home_goals=end.get("home_goals"), away_goals=end.get("away_goals")))
        res["shots_match"] = (cnt["home"][1] + cnt["home"][3] == end.get("home_shots") and
                              cnt["vis"][1] + cnt["vis"][3] == end.get("away_shots"))
        res["goals_match"] = cnt["home"][3] == end.get("home_goals") and cnt["vis"][3] == end.get("away_goals")
        # place: the shooter's (shotplayer's) record at the frame of the note, through the map's rule
        off, bad_side, stopped = [], [], []
        for ev in log["new"]:
            if ev["stopped"] or ev["highlight"] or ev["shootout"]:
                stopped.append(ev["i"])
            rec = ev["recs"][ev["shotpl"]] if 0 <= ev["shotpl"] < 12 else None
            if rec:
                ex, ey = expected(rec["X"], rec["Y"], rec["pfl"])
                ex, ey = min(max(ex, 8), 8 + 38 * 8 - 1), min(max(ey, 40), 40 + 17 * 8 - 1)
                off.append(max(abs(ex - ev["x"]), abs(ey - ev["y"])))
                if (rec["pfl"] & 0x40 != 0) != ev["vis"]:
                    bad_side.append(ev["i"])
            # home shoots right: a home shot's x right of centre (160) unless taken from its own half
        res["place_off_px"] = dict(max=max(off) if off else None, over2=sum(o > 2 for o in off), n=len(off))
        res["team_bit_wrong"] = bad_side
        pk = []
        for pe in log.get("posts", []):
            team = 0 if pe["now"][0] != pe["was"][0] else 1
            i = pe["pending"] if pe["pending"] >= 0 else pe["n"] - 1
            pk.append(dict(f=pe["f"], team="home" if team == 0 else "vis", lastplayer=pe["lastplayer"],
                           lastplayer_team="home" if pe["lastplayer"] < 6 else "vis",
                           entry=i, entry_kind=KINDS[final[i][2] & 3] if 0 <= i < len(final) else None,
                           entry_team=("vis" if final[i][2] & 4 else "home") if 0 <= i < len(final) else None))
        res["posts"] = dict(end=end.get("posts"), events=pk)
        res["noted_while_stopped"] = stopped
        # blocks: the map's blocked entries by the shooting team against each team's Blocked Shots total (the
        # blockers'), and every touch on a pending shot: by whom, a body count with it or not, and what the entry became
        if "blocks" in end:
            res["blocks"] = dict(map_blocked_of_home_shots=cnt["home"][2], map_blocked_of_vis_shots=cnt["vis"][2],
                                 home_blocks_total=end["blocks"][0], vis_blocks_total=end["blocks"][1],
                                 count_events=len(log.get("blocks", [])))
            tc = {}
            for t in log.get("touches", []):
                if "lp_was" not in t:
                    continue                            # (the first games' watch: touches by the pending word)
                i = t["pend"]
                if not 0 <= i < len(final):
                    continue
                vis = bool(final[i][2] & 4)
                lp = t["lp"]
                who = ("goalie" if t["pos"] == 0 else "opp skater" if (lp >= 6) != vis else "teammate") if lp < 12 else "none"
                key = f"{who if t['lp'] != t.get('lp_was', -1) else 'no new touch'} {'body' if t['blk'] else 'no count'} -> {KINDS[final[i][2] & 3]}"
                tc[key] = tc.get(key, 0) + 1
            res["touches"] = tc
        if m:
            res["vs_converter"] = vs_converter(log, m)
        allres.append(res)
        print(json.dumps(res))
    (out / "report.json").write_text(json.dumps(allres, indent=1))


def vs_converter(log, m):
    """Each entry against the converter's shot nearest in time from the same team (within 12 frames)."""
    t = m["t"]
    fr = lambda i: round(t[i] * 60 / 1000)
    shots = [dict(s, frame=fr(s["f"])) for s in m.get("shotList", [])]
    final = log["end"]["entries"] if "end" in log else []
    pairs, unmatched_rom, conf = [], [], {}
    used = set()
    for ev in log["new"]:
        if ev["i"] >= len(final):
            continue
        team = 1 if ev["vis"] else 0
        cand = [s for s in shots if s["team"] == team and abs(s["frame"] - ev["f"]) <= 12 and id(s) not in used]
        kind = KINDS[final[ev["i"]][2] & 3]
        if not cand:
            unmatched_rom.append(dict(i=ev["i"], f=ev["f"], kind=kind, x=ev["x"], y=ev["y"]))
            continue
        s = min(cand, key=lambda s: abs(s["frame"] - ev["f"]))
        used.add(id(s))
        key = f"{kind} / {s['result']}"
        conf[key] = conf.get(key, 0) + 1
        pairs.append(dict(i=ev["i"], kind=kind, conv=s["result"], dt=s["frame"] - ev["f"]))
    missed_conv = [dict(frame=s["frame"], team=s["team"], result=s["result"], counted=s["counted"], kind=s["kind"])
                   for s in shots if id(s) not in used]
    return dict(matched=len(pairs), rom_only=unmatched_rom, converter_only=missed_conv, confusion=conf)


# ---------------------------------------------------------------------------------------------- the menu screen
def start(rom, out, playmode):
    import gen_ot_check as G
    from emu import Emu
    e = Emu(rom)
    G.to_setup(e, out)
    e.setw(0xD050, 0)
    e.setw(0xD056, 2)
    e.setw(0xD058, 1)
    e.setw(G.PLAYMODE, playmode)
    if not G.into_play(e):
        raise SystemExit("never reached play")
    e.setl(0xD066, 0x2545F491)
    return e


def play_states(e, out, mode, prefix=""):
    """Plays on to the end of the game; each break's menu kept as a state. Returns the log at each."""
    import lowload
    from gen_qr_check import Sys94 as S, pads_off
    ids = S.ids(e)
    frame, still, last, top, info = 0, 0, None, e.w(GSP), {}
    while frame < 60 * 60 * 60:
        ours = S.ids(e) == ids
        if frame % 60 == 0:
            c = e.w(CLOCK)
            if ours and S.in_play(e) and c > 2:
                if (mode == "pot" and e.w(GSP) < 3) or mode == "tie":
                    e.setw(CLOCK, 2)
                pads_off(e, S)
            still = still + 1 if c == last else 0
            last = c
        g = e.w(GSP)
        if ours and g > top:
            top = g
            e.run(300)
            frame += 300
            name = prefix + ("end" if g >= 4 else f"int{g}")
            (out / f"{name}.state").write_bytes(e.serialize())
            e.screenshot(out / f"{name}.png")
            n, ent = entries(e)
            info[name] = dict(gsp=g, n=n, mark=e.w(LOG + 0xC), posts=[e.w(0xE906), e.w(0xEC6A)], score=[e.w(HOME + 0xC), e.w(AWAY + 0xC)],
                              shots=[e.w(HOME), e.w(AWAY)], entries=ent)
            print(name, {k: v for k, v in info[name].items() if k != "entries"}, flush=True)
            still, last = 0, None
            if g >= 4:
                break
        e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 else [])
        frame += 1
        if frame % 6000 == 0:
            lowload.breathe()
    return info


def play(rom, out, mode):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = start(rom, out, 2 if mode in ("playoff", "pot") else 0)
    info = play_states(e, out, mode)
    (out / "play.json").write_text(json.dumps(info))


def to_last_item(e):
    from gen_qr_check import Sys94 as S, press
    items = [e.w(S.ITEM)]
    for _ in range(20):
        press(e, "DOWN")
        items.append(e.w(S.ITEM))
        if items[-1] == items[-2]:
            break
    return items


def colours(im):
    return sorted(c for _, c in (im.getcolors(1 << 16) or []))


def visible(e, path):
    """The picture with VDP register 18 (the window's rows) cleared, in a copy of the state: on the builds the window
    covers all 28 rows, so plane A (the marks, words and counts) can't be seen; this shows what was drawn there."""
    from gen_qr_check import image
    from gen_setup_screen import VRAM_AT
    keep = e.serialize()
    st = bytearray(keep)
    reg18 = st[VRAM_AT + 0x10100 + 18]
    st[VRAM_AT + 0x10100 + 18] = 0
    e.unserialize(bytes(st))
    image(e).save(path)
    e.unserialize(keep)
    return reg18


def dismiss_qr(e):
    from gen_qr_check import image, kind, settle
    e.run(60)
    if kind(image(e)) == "qr":
        e.run(4, hold=["A"])
        settle(e, 900, 60)
        return True
    return False


def open_map(e):
    """C on the last item: frames until the picture stands (it is drawn with interrupts off), and the picture."""
    from gen_qr_check import settle
    e.run(4, hold=["C"])
    return settle(e, 1200, 30)


def menu(rom, out, name, back=0):
    from emu import Emu
    from gen_qr_check import Sys94 as S, ensure_menu, image, key, press, settle
    out = Path(out)
    d = out / f"menu_{name}"
    d.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    st = (out / f"{name}.state").read_bytes()
    e.unserialize(st)
    qr = dismiss_qr(e)
    ensure_menu(e, S, S.ids(e))
    e.run(30)
    res = dict(state=name, gsp=e.w(GSP), log_n=e.w(LOG), qr_dismissed_first=qr)
    menu_first = image(e)
    items = to_last_item(e)
    for _ in range(back):                               # (QR builds after the game: QR Code last, Shot Map above it)
        press(e, "UP")
    res["items"] = items + [e.w(S.ITEM)]
    last_menu = image(e)
    last_menu.save(d / "menu_last.png")
    base = e.serialize()
    n, im = open_map(e)
    res["draw_frames"] = n
    im.save(d / "view0.png")
    res["window_reg18"] = visible(e, d / "view0_visible.png")
    views = [dict(view=e.w(LOG + 10), frames=n, picture=key(im))]
    for k in range(6):
        e.run(4, hold=["RIGHT"])
        n, im = settle(e, 600, 20)
        im.save(d / f"right{k + 1}_view{e.w(LOG + 10)}.png")
        visible(e, d / f"right{k + 1}_view{e.w(LOG + 10)}_visible.png")
        views.append(dict(view=e.w(LOG + 10), frames=n, picture=key(im)))
    res["right"] = views
    e.unserialize(base)
    open_map(e)
    e.run(4, hold=["LEFT"])
    n, im = settle(e, 600, 20)
    im.save(d / f"left1_view{e.w(LOG + 10)}.png")
    visible(e, d / f"left1_view{e.w(LOG + 10)}_visible.png")
    res["left_from_all"] = dict(view=e.w(LOG + 10), frames=n)
    e.unserialize(base)
    open_map(e)
    at_map = e.serialize()
    res["leave"] = {}
    back = {}
    for b in ("A", "B", "C", "START"):
        e.unserialize(at_map)
        e.run(4, hold=[b])
        n, im = settle(e, 900, 60)
        im.save(d / f"after_{b}.png")
        res["leave"][b] = dict(frames=n, menu_picture_as_before=key(im) == key(last_menu), item=e.w(S.ITEM),
                               colours_as_before=colours(im) == colours(last_menu))
        back[b] = e.serialize()
    # on with the game from the menu, with and without the map seen: the first 1200 frames after leaving the menu
    runs = {}
    for tag, st0 in (("without", base), ("with", back["A"])):
        e.unserialize(st0)
        ensure_menu(e, S, S.ids(e))
        for _ in range(20):                                   # the menu's first line (Resume / Exit Game)
            if e.w(S.ITEM) == items[0]:
                break
            press(e, "UP")
        keys, ims, f = [], [], 0
        if e.w(GSP) >= 4:
            runs[tag] = None
            continue
        e.run(4, hold=["START"])
        while f < 4000 and not (S.in_play(e) and e.w(CLOCK) != 0 and len(keys) > 0 and keys[-1][1]):
            im = image(e)
            f += 1
            keys.append((key(im), S.in_play(e)))
            if f % 400 == 0:
                im.save(d / f"go_{tag}_{f}.png")
        shots = []
        for k in range(600):
            im = image(e)
            if k in (0, 120, 599):
                im.save(d / f"play_{tag}_{k}.png")
                shots.append(colours(im))
        runs[tag] = dict(frames_to_play=f, gsp=e.w(GSP), clock=e.w(CLOCK), colours=shots)
    if runs.get("with") and runs.get("without"):
        res["resume"] = dict(with_map=dict(frames_to_play=runs["with"]["frames_to_play"], gsp=runs["with"]["gsp"]),
                             without=dict(frames_to_play=runs["without"]["frames_to_play"], gsp=runs["without"]["gsp"]),
                             same_colours=[a == b for a, b in zip(runs["with"]["colours"], runs["without"]["colours"])])
    (d / "menu.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res)[:3000])


def fill(e, n=MAXSHOTS, seed=1):
    import random
    rnd = random.Random(seed)
    e.setw(LOG, n)
    e.setw(LOG + 2, 0xFFFF)
    e.setw(LOG + 0xC, MAGIC)
    g = min(e.w(GSP), 3)
    for i in range(n):
        x = rnd.randrange(8, 8 + 38 * 8)
        y = rnd.randrange(40, 40 + 17 * 8)
        k = i % 4 | (4 if i % 8 >= 4 else 0) | ((i // 8) % (g + 1)) << 3
        a = LOG + 0x10 + 4 * i
        e.setw(a, x)
        e.setb(a + 2, y)
        e.setb(a + 3, k)


def full(rom, out, name):
    from emu import Emu
    from gen_qr_check import Sys94 as S, ensure_menu, image, settle
    out = Path(out)
    d = out / f"full_{name}"
    d.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.unserialize((out / f"{name}.state").read_bytes())
    dismiss_qr(e)
    ensure_menu(e, S, S.ids(e))
    e.run(30)
    fill(e)
    to_last_item(e)
    res = dict(state=name, gsp=e.w(GSP))
    n, im = open_map(e)
    im.save(d / "view0.png")
    visible(e, d / "view0_visible.png")
    res["views"] = [dict(view=0, frames=n)]
    for k in range(4):
        e.run(4, hold=["RIGHT"])
        n, im = settle(e, 600, 20)
        v = e.w(LOG + 10)
        im.save(d / f"view{v}.png")
        visible(e, d / f"view{v}_visible.png")
        res["views"].append(dict(view=v, frames=n))
    (d / "full.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def starts(e):
    """What StartGame clears, read at a game's first frame of play: the log's count, the posts, homedirpresses /
    awaydirpresses ($FFDEA4-$FFDEB3)."""
    return dict(log_n=e.w(LOG), posts=[e.w(0xE906), e.w(0xEC6A)],
                dirpresses=[e.w(a) for a in range(0xDEA4, 0xDEB4, 2)])


def dirty(e):
    """Before leaving a game: the start-of-game words made non-zero, so their clearing shows (pads off leave
    dirpresses 0; posts set only if the game had none)."""
    for a in range(0xDEA4, 0xDEB4, 2):
        e.setw(a, 0x1234)
    if not (e.w(0xE906) or e.w(0xEC6A)):
        e.setw(0xE906, 1)
        e.setw(0xEC6A, 2)
    return starts(e)


def newgame(rom, out):
    import gen_ot_check as G
    from gen_qr_check import Sys94 as S, ensure_menu, image, press
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = start(rom, out, 0)
    res = {}
    info = play_states(e, out, "season", "g1_")
    res["game1_end"] = {k: v for k, v in info["g1_end"].items() if k != "entries"}
    # Exit Game from the end menu (its first line), then a new game whose periods last 2 s
    ensure_menu(e, S, S.ids(e))
    for _ in range(20):
        if e.w(S.ITEM) == 0:
            break
        press(e, "UP")
    e.run(4, hold=["C"])
    e.run(300)
    res["game1_before_new"] = dirty(e)
    if not G.into_play(e):
        res["error"] = "no second game"
    res["game2_start"] = starts(e)
    info2 = play_states(e, out, "tie", "g2_")
    res["game2"] = {k: {kk: vv for kk, vv in v.items() if kk != "entries"} for k, v in info2.items()}
    (out / "newgame.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def quit_early(rom, out):
    """A game left by Exit Game in its 1st period after shots, then a new game: the log at its first shot; and the
    console reset with shots in the log."""
    import gen_ot_check as G
    from gen_qr_check import Sys94 as S, pads_off, press
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = start(rom, out, 0)
    res = {}
    f = 0
    goal = int(__import__("os").environ.get("NHL94_QUIT_AFTER_POSTS", "0"))
    while (e.w(LOG) < 3 or (goal and sum([e.w(0xE906), e.w(0xEC6A)]) < goal)) and f < 60 * 60 * 30:
        if f % 60 == 0:
            pads_off(e, S)
        e.run(1)
        f += 1
    n, ent = entries(e)
    res["quit_at"] = dict(n=n, clock=e.w(CLOCK), last_note_clock=e.w(LOG + 8), gsp=e.w(GSP))
    # the in-play pause menu has no Exit Game: a game is left by the console's reset button; then a new game
    res["before_reset"] = dirty(e)
    e.lib.retro_reset()
    res["after_reset"] = dict(n=e.w(LOG), mark=e.w(LOG + 0xC))
    G.to_setup(e, out)
    e.setw(0xD050, 0)
    ok = G.into_play(e)
    res["new_game_start"] = starts(e)
    res["second_game_play"] = ok
    f = 0
    n0 = e.w(LOG)
    res["second_game_start"] = dict(n=n0, gsp=e.w(GSP), clock=e.w(CLOCK))
    while f < 60 * 60 * 10:
        if f % 60 == 0:
            pads_off(e, S)
        e.run(1)
        f += 1
        if e.w(LOG) != n0:
            res["new_game_first_note"] = dict(n=e.w(LOG), was=n0, clock=e.w(CLOCK), gsp=e.w(GSP), merged=e.w(LOG) > 1)
            break
    (out / "quit.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def post_shots(rom, out, stick=False):
    import lowload
    from gen_qr_check import Sys94 as S, pads_off
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = start(rom, out, 0)
    pads = (e.w(0xC328), e.w(0xC32A))
    f = 0
    while f < 3000 or not (S.in_play(e) and e.w(0xB7AA) < 12):
        if f % 60 == 0:
            pads_off(e, S)
        e.run(1)
        f += 1
    e.setw(0xC328, pads[0])
    e.setw(0xC32A, pads[1])
    base = e.serialize()
    SH, GA, PUCKC = 2, 11, 0xB7AA
    rec = lambda k: BASE + SZ * k
    shots = []
    # stick (2026-12-16, the stick saves): the goalie left in his net, the shooter at spots 50-150 out, C held 3-12
    # frames, aims none / Left / Right / Up: each shot's game count against the map's new entry (retail: the count only)
    spots = ([(y, x, aim, (seed, hold)) for y in (100, 130, 160) for x in range(-40, 41, 20)
              for aim in ((), ("LEFT",), ("RIGHT",), ("UP",)) for seed in (1, 2) for hold in (3, 8, 12)] if stick else
             [(y, x, aim, (seed, 3)) for y in (160, 190) for x in range(-36, 37, 3)
              for aim in ((), ("LEFT",), ("RIGHT",)) for seed in (1, 2, 3)])
    for y, x, aim, (seed, chold) in spots:
            if True:
                e.unserialize(base)                     # (the moment's own clock: more time left reads as a new game)
                e.setl(SEED, 0x2545F491 * seed & 0xFFFFFFFF)
                for k in range(12):
                    e.setb(rec(k) + 0x62, e.b(rec(k) + 0x62) & ~8)
                e.setb(rec(SH) + 0x62, e.b(rec(SH) + 0x62) | 8)
                e.setw(0xC320, SH)

                def hold_still(first):
                    for k in range(12):
                        if k == SH and not first:
                            continue
                        if k == SH:
                            e.setb(rec(k) + 0x6D, 0)         # Shot Accuracy 0: scattered
                            e.setw(rec(k), x & 0xFFFF)
                            e.setw(rec(k) + 0x14, y & 0xFFFF)
                            e.setw(rec(k) + 0x54, 0)
                        elif k == GA and stick:
                            continue
                        elif k == GA:
                            e.setw(rec(k), -110 & 0xFFFF)
                            e.setw(rec(k) + 0x14, 240)
                        elif e.b(rec(k) + 0x35) == 0:
                            continue
                        else:
                            e.setw(rec(k), (-100 + 18 * k) & 0xFFFF)
                            e.setw(rec(k) + 0x14, -230 & 0xFFFF)
                        for off in (0x28, 0x2A, 0x2C):
                            e.setw(rec(k) + off, 0)
                for _ in range(40):
                    hold_still(True)
                    e.setw(PUCKC, SH)
                    e.run(1, hold=list(aim))
                before = dict(posts=[e.w(0xE906), e.w(0xEC6A)], n=e.w(LOG), shots=e.w(HOME), goals=e.w(HOME + 0xC))
                for k in range(200):
                    hold_still(False)
                    e.run(1, hold=(["C"] if k < chold else []) + list(aim))
                n = e.w(LOG)
                ent = entries(e)[1]
                after = dict(posts=[e.w(0xE906), e.w(0xEC6A)], n=n, shots=e.w(HOME), goals=e.w(HOME + 0xC))
                new = [KINDS[ent[i][2] & 3] for i in range(before["n"], min(n, MAXSHOTS))]
                shots.append(dict(x=x, y=y, aim=aim[0] if aim else "", seed=seed, hold=chold, post=[a - b for a, b in zip(after["posts"], before["posts"])],
                                  new=new, shots=after["shots"] - before["shots"], goals=after["goals"] - before["goals"]))
            if len(shots) % 50 == 0:
                lowload.breathe()
    (out / ("stick.json" if stick else "posts.json")).write_text(json.dumps(shots))
    from collections import Counter
    hit = [s for s in shots if any(s["post"])]
    print(json.dumps(dict(shots=len(shots), off_a_post=len(hit),
                          post_team=Counter("home" if s["post"][0] else "vis" for s in hit),
                          kinds_of_post_shots=Counter(",".join(s["new"]) for s in hit),
                          game_shots_of_post_shots=Counter(s["shots"] for s in hit),
                          goals_after_post=sum(s["goals"] for s in hit),
                          all_new_kinds=Counter(",".join(s["new"]) for s in shots),
                          map_vs_game=Counter(f"map {sum(k in ('save', 'goal') for k in s['new'])} game {s['shots']}" for s in shots))))


def pm(rom, out):
    """2026-12-16 (NOSE4Web's third builds: the map's screen RAM moved off smozROM's plus-minus log, which grows 14
    bytes a goal from $FFDEF6 and reached $FFE000 from a game's 20th goal): a computer game with both goalies held
    out at the side of their nets in play, so goals pile up; at each break the plus-minus log ($FFDEF4-$FFE23F),
    $FFE000-$FFE23F and $FFF900-$FFF97F read at the break, after the QR code shown after the game, after the Shot Map
    (every view) and after the QR Code item (its code decoded); the game then resumed."""
    import lowload
    from gen_qr_check import Sys94 as S, pads_off, image, press, settle, key, decode_png, ensure_menu
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = start(rom, out, 0)
    ids = S.ids(e)
    rd = lambda a, n: bytes(e.b(a + i) for i in range(n))          # noqa: E731
    snap = lambda: dict(pm=rd(0xDEF4, 0xE240 - 0xDEF4), pal=rd(0xF900, 0x80), qr=rd(0xE240, 0xE744 - 0xE240))   # noqa: E731

    def cmp(a, b):
        d = [i for i in range(len(a["pm"])) if a["pm"][i] != b["pm"][i]]
        return dict(pm_bytes_changed=len(d), pm_changed_at=[hex(0xFFDEF4 + i) for i in d[:8]],
                    ffe000_e23f_changed=sum(1 for i in d if 0xDEF4 + i >= 0xE000),
                    f900_changed=sum(1 for i in range(0x80) if a["pal"][i] != b["pal"][i]),
                    qr_area_changed=sum(1 for i in range(len(a["qr"])) if a["qr"][i] != b["qr"][i]))

    res, frame, top, still, last = [], 0, e.w(GSP), 0, None
    while frame < 60 * 60 * 90:
        ours = S.ids(e) == ids
        if ours and S.in_play(e):
            for r in range(12):
                b = BASE + SZ * r
                if e.b(b + 0x35) == 0:
                    e.setw(b, 100 if signed(e.w(b)) >= 0 else -100 & 0xFFFF)
                    for off in (0x28, 0x2A):
                        e.setw(b + off, 0)
        if frame % 60 == 0:
            c = e.w(CLOCK)
            if ours and S.in_play(e):
                pads_off(e, S)
            still = still + 1 if c == last else 0
            last = c
        g = e.w(GSP)
        if ours and g > top:
            top = g
            r = dict(gsp=g, goals=[e.w(HOME + 0xC), e.w(AWAY + 0xC)], pm_len=e.w(0xDEF4), log_n=e.w(LOG))
            a = snap()
            r["pm_entries"] = r["pm_len"] // 14
            r["pm_entries_nonzero"] = sum(1 for k in range(r["pm_entries"]) if any(a["pm"][2 + 14 * k: 16 + 14 * k]))
            e.run(300)
            if g >= 4:
                im = image(e)
                im.save(out / "end_qr_after_game.png")
                r["after_game_qr"] = {k: v for k, v in decode_png(out / "end_qr_after_game.png").items() if k in ("ok", "stage", "fault", "version")}
                r["after_game_qr_vs_break"] = cmp(a, snap())
                e.run(4, hold=["A"])
                settle(e, 900, 60)
            ensure_menu(e, S, ids)
            e.run(30)
            to_last_item(e)
            last_item = e.w(S.ITEM)
            press(e, "UP")
            n, im = open_map(e)
            im.save(out / f"map_g{g}.png")
            visible(e, out / f"map_g{g}_visible.png")
            for k in range(5):
                e.run(4, hold=["RIGHT"])
                settle(e, 600, 20)
            e.run(4, hold=["B"])
            settle(e, 900, 60)
            r["map_frames"] = n
            r["after_map_vs_break"] = cmp(a, snap())
            press(e, "DOWN")
            r["qr_item"] = [e.w(S.ITEM), last_item]
            e.run(4, hold=["C"])
            n, im = settle(e, 900, 60)
            im.save(out / f"qr_g{g}.png")
            r["qr_item_code"] = {k: v for k, v in decode_png(out / f"qr_g{g}.png").items() if k in ("ok", "stage", "fault", "version", "payload_chars")}
            e.run(4, hold=["B"])
            settle(e, 900, 60)
            r["after_qr_vs_break"] = cmp(a, snap())
            (out / f"g{g}.state").write_bytes(e.serialize())
            res.append(r)
            print(json.dumps(r), flush=True)
            if g >= 4:
                break
            for _ in range(20):
                press(e, "UP")
            e.run(4, hold=["START"])
            still, last = 0, None
        e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 else [])
        frame += 1
        if frame % 6000 == 0:
            lowload.breathe()
    (out / "pm.json").write_text(json.dumps(res, indent=1))


def main():
    a = sys.argv[1:]
    if a[0] == "--one":
        one(a[1], int(a[2]), a[3])
    elif a[0] == "games":
        games(a[1], a[2], int(a[3]), int(a[4]) if len(a) > 4 else 0)
    elif a[0] == "report":
        report(a[1])
    elif a[0] == "play":
        play(a[1], a[2], a[3])
    elif a[0] == "menu":
        menu(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 0)
    elif a[0] == "full":
        full(a[1], a[2], a[3])
    elif a[0] == "newgame":
        newgame(a[1], a[2])
    elif a[0] == "posts":
        post_shots(a[1], a[2])
    elif a[0] == "stick":
        post_shots(a[1], a[2], stick=True)
    elif a[0] == "pm":
        pm(a[1], a[2])
    elif a[0] == "quit":
        quit_early(a[1], a[2])


if __name__ == "__main__":
    main()
