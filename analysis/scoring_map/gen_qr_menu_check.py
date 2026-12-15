"""NOSE4Web's box-score QR code in the end-of-game menu and after the three stars (NHL '94 Genesis, 2026-12-14; builds
nhl94_qr_menu.bin, nhl94_qr_after.bin, nhl94_qr_after_all_hacks.bin, cdl12_qr_after.bin). The menu's last item, QR Code,
draws the code (SetupScreen, ShowCode) and leaves through ExitStatsScreen; with "after the game" on, Intermission's
UpdateRecords call at gsp 4 also shows it once, unless gmode2 bit 0 (a shootout) is set. The screen waits for a button
on the pad getpzjoy reads (pad 2 when sflags $C2EC's first byte has bit 1, sfpj, set: the pad that last paused).

  play ROM OUT [season|playoff|tie|mode4] [--pause=1|2]
        a computer game from power-on (5-minute periods; tie: every period's clock set to 2 s, a 0-0 game into
        overtime and, on a build with season shootouts, its shootout; mode4: Game Setup's Shootout mode). Every screen
        change from each period's end is photographed and its kind logged (qr: two colours and the code's dark box);
        at the first code after the game qr.state is kept, 600 frames are waited (it must stay), then A on the pad
        getpzjoy reads; then end.state at the menu once it stands still. --pause=N: pad N pauses the game and goes on
        in period 3 (the pad getpzjoy then reads).
  pads OUT          from OUT/qr.state: A, B, C and START on pad 1 and on pad 2, with sfpj as played, cleared and set:
                    which leave the code
  menu ROM OUT      from OUT/end.state: every menu item photographed; the last one opened: the code decoded against
                    RAM; each of A / B / C / START leaves it (the menu picture against the one before); then Game Stats,
                    Player Stats and Scoring Summary opened from there against the same opened straight from end.state
  lines ROM OUT     the report's five shortened lines at their widest: a scratch copy with four names made 13 letters
                    long at the same byte length (NYR's goalie Vanbiesbrouck and Nemchinovskiy, PHI's goalie
                    Soderstromsen and Yushkevichova), NYR at home against PHI; one second before period 1 ends the
                    team stats set for two cases (A: PHI 3-0 by Yushkevichova's hat trick, its goalie stopping all 20,
                    NYR outshooting 20-10, PHI outhitting 25-14; B: NYR 2-0 by Nemchinovskiy's 2 goals, Vanbiesbrouck
                    stopping all 19, PHI outshooting 19-11, NYR outhitting 30-19); every 20 frames photographed and
                    each page's box kept (OUT/lines_A_box1.png ...)
  report OUT ...    each OUT's log.json in short
One emulator a process."""
import json
import sys
from pathlib import Path

import gen_ot_check as G
import lowload
from emu import Emu
from gen_qr_check import (Sys94, decode_png, ensure_menu, image, key, kind, payload_against_ram, press, ram_fields,
                          settle)

S = Sys94
SFLAGS, SFPJ, GMODE2, PLAYMODE, SO_FLAG = 0xC2EC, 0x02, 0xC2FA, 0xD048, 0xF082


def pads_off(e):
    e.setw(S.CONT1, 0)
    e.setw(S.CONT2, 0)
    for k in range(12):
        e.setb(S.BASE + S.SZ * k + 0x62, e.b(S.BASE + S.SZ * k + 0x62) & ~8)


def qr_kind(im, menu=None):
    k = kind(im, None, menu, S.MENU_CROP if menu is not None else None)
    return k


def play(rom, out, mode, pause_pad=None):
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    G.to_setup(e, out)
    e.setw(0xD050, 0)                       # 5-minute periods
    e.setw(0xD056, 2)                       # penalties on
    e.setw(0xD058, 1)                       # line changes on
    e.setw(PLAYMODE, {"playoff": 2, "mode4": 4}.get(mode, 0))
    if mode == "mode4":                       # as gen_shootout_check: START through the screens into the shootout
        for _ in range(4):
            e.run(4, hold=["START"])
            e.run(300)
    elif not G.into_play(e):
        raise SystemExit("never reached play")
    e.setl(0xD066, 0x2545F491)
    ids = S.ids(e)
    log = dict(rom=Path(rom).name, mode=mode, pause_pad=pause_pad, teams=list(ids), events=[], shots=[])
    frame, still, last, top, prev_kind, paused_done = 0, 0, None, e.w(S.GSP), None, False
    qr_seen = qr_after_saved = end_saved = so_clock_ran = False
    menu_since = None
    watch_until = 0
    while frame < 60 * 60 * 45:
        g = e.w(S.GSP)
        if frame % 60 == 0:
            c = e.w(S.CLOCK)
            if S.in_play(e) and g < 4:
                if mode == "tie" and c > 2 and not e.b(SO_FLAG):
                    e.setw(S.CLOCK, 2)
                pads_off(e)
            still = still + 1 if c == last else 0
            last = c
        if pause_pad and not paused_done and g == 2 and S.in_play(e) and e.w(S.CLOCK) <= 180:
            hold = {"hold": ["START"]} if pause_pad == 1 else {"hold2": ["START"]}
            e.run(4, **hold)
            e.run(90)
            log["events"].append(dict(f=frame, what=f"pad {pause_pad} START", screen=e.b(0xFFF7), sfpj=bool(e.b(SFLAGS) & SFPJ)))
            e.run(4, **hold)
            e.run(90)
            frame += 188
            paused_done = True
            log["events"].append(dict(f=frame, what="after the second START", screen=e.b(0xFFF7), sfpj=bool(e.b(SFLAGS) & SFPJ)))
        if mode in ("tie", "mode4") and frame >= watch_until and (g >= 3 or mode == "mode4"):
            watch_until = frame + 60 * 60 * 6            # overtime, the shootout and after: watched throughout
        if g >= 2 and frame >= watch_until and S.in_play(e) and 0 < e.w(S.CLOCK) <= 3 and (g == 2 or e.w(S.H + 0xC) == e.w(S.A + 0xC) or g >= 3):
            watch_until = frame + 60 * 60 * 6            # the last seconds of the third period (or overtime): the stars come here
        if g > top:
            top = g
            log["events"].append(dict(f=frame, what=f"gsp {g}", score=[e.w(S.H + 0xC), e.w(S.A + 0xC)], gmode2=e.b(GMODE2),
                                      so_flag=e.b(SO_FLAG), sfpj=bool(e.b(SFLAGS) & SFPJ)))
            watch_until = max(watch_until, frame + (60 * 60 * 6 if g >= 4 else 1200))
        if frame < watch_until and frame % 6 == 0:
            im = image(e)
            frame += 1
            k = qr_kind(im)
            if k != prev_kind:
                p = out / f"f{frame:06d}_{k}.png"
                im.save(p)
                log["shots"].append(dict(f=frame, kind=k, gsp=g, so_flag=e.b(SO_FLAG), gmode2=e.b(GMODE2),
                                         screen=e.b(0xFFF7), highlight=S.highlight(e), file=p.name))
                prev_kind = k
            if k == "qr":
                qr_seen = True
                if g >= 4 and not qr_after_saved:
                    e.run(60)
                    frame += 60
                    (out / "qr.state").write_bytes(e.serialize())
                    d = decode_png(p)
                    log["qr_after"] = dict(f=frame, gsp=g, decoded=d.get("ok"), sfpj=bool(e.b(SFLAGS) & SFPJ),
                                           against_ram=payload_against_ram(d.get("payload_base45_hex"), ram_fields(e, S), S.ids(e), Path(rom).read_bytes()))
                    held = 0
                    for _ in range(60):           # it must wait for a button: 600 frames of nothing pressed
                        e.run(10)
                        frame += 10
                        held += qr_kind(image(e)) == "qr"
                        frame += 1
                    log["qr_after"]["still_up_after_600_frames"] = held == 60
                    pad = "hold2" if e.b(SFLAGS) & SFPJ else "hold"
                    # (the other pad first: it must not dismiss it)
                    other = "hold" if pad == "hold2" else "hold2"
                    e.run(4, **{other: ["A"]})
                    e.run(60)
                    frame += 64
                    log["qr_after"]["other_pad_A_leaves_it_up"] = qr_kind(image(e)) == "qr"
                    frame += 1
                    e.run(4, **{pad: ["A"]})
                    frame += 4
                    log["qr_after"]["dismissed_with"] = f"A on pad {2 if pad == 'hold2' else 1}"
                    qr_after_saved = True
            if g >= 4 and k != "qr":
                # the menu after the game: the menu box's picture unchanged, this game's teams, no highlight, for 10 s
                kk = key(im.crop(S.MENU_CROP)) if im.size[0] >= S.MENU_CROP[2] else key(im)   # the menu box alone: the ticker moves
                if not end_saved and not S.highlight(e) and S.ids(e) == ids and (qr_after_saved or not qr_seen) and kk == getattr(play, "_last", None):
                    menu_since = menu_since or frame
                    if frame - menu_since > 600:
                        (out / "end.state").write_bytes(e.serialize())
                        im.save(out / "end.png")
                        end_saved = True
                        log["end"] = dict(f=frame, item=e.w(S.ITEM))
                else:
                    menu_since = None if not end_saved else menu_since
                play._last = kk
            if end_saved and frame > menu_since + 60 * 60 * 2:
                break
            continue
        in_so = bool(e.b(SO_FLAG)) or mode == "mode4"
        if in_so and e.w(0xD454):
            so_clock_ran = True
        # START while the clock stands (breaks), as play94, on the pausing pad; in a shootout only until its clock first
        # runs; none once the game is over (gmode's gmeog) or the clock is out in a decided 3rd (START would pause over the stars)
        go = still >= 8 and frame % 60 < 2 and not (in_so and so_clock_ran) and g < 4 and not e.w(0xC2EA) & 0x4000 and not (g >= 2 and e.w(S.CLOCK) == 0 and not in_so and e.w(S.H + 0xC) != e.w(S.A + 0xC))
        e.run(1, **{("hold2" if pause_pad == 2 else "hold"): ["START"] if go else []})
        frame += 1
        if frame % 3600 == 0:
            log.setdefault("trace", []).append([frame, g, e.w(S.CLOCK), e.b(0xFFF7), e.w(S.H + 0xC), e.w(S.A + 0xC),
                                                e.b(SO_FLAG), e.b(GMODE2), e.w(0xD578), e.w(0xD574), e.w(0xD576)])
            lowload.breathe()
        if mode == "mode4" and e.w(0xD578) >= 2 and e.w(0xD574) == 0 and e.w(0xD576) == 0:
            e.setw(0xD574, 1)                         # the computer's shooters rarely score: home 1-0 from round 2 so it ends
    log["qr_seen"] = qr_seen
    log["frames"] = frame
    (out / "log.json").write_text(json.dumps(log, indent=1))
    print(json.dumps({k: v for k, v in log.items() if k not in ("shots",)}, indent=1)[:4000])
    print("screens:", [(s["f"], s["kind"], s["gsp"], s["so_flag"], s["highlight"]) for s in log["shots"]])


def pads(rom, out):
    e = Emu(rom)
    st = (out / "qr.state").read_bytes()
    res = {}
    for sfpj in ("as played", "cleared", "set"):
        for pad in (1, 2):
            for b in ("A", "B", "C", "START"):
                e.unserialize(st)
                v = e.b(SFLAGS)
                if sfpj != "as played":
                    e.setb(SFLAGS, (v & ~SFPJ) if sfpj == "cleared" else (v | SFPJ))
                e.run(10)
                e.run(4, **({"hold": [b]} if pad == 1 else {"hold2": [b]}))
                gone = 0
                for _ in range(12):
                    e.run(10)
                    gone += qr_kind(image(e)) != "qr"
                res[f"sfpj {sfpj} ({'set' if (e.b(SFLAGS) & SFPJ) else 'clear'} now), pad {pad} {b}"] = "leaves" if gone >= 6 else "stays"
    (out / "pads.json").write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(f"  {k}: {v}")


def menu(rom, out):
    data = Path(rom).read_bytes()
    e = Emu(rom)
    e.unserialize((out / "end.state").read_bytes())
    ids = S.ids(e)
    ensure_menu(e, S, ids)
    e.run(30)
    res = {}
    base = e.serialize()
    # every item: DOWN until the item number stops moving, then past the end (does it wrap?)
    items, d = [], out / "menu"
    d.mkdir(exist_ok=True)
    for k in range(16):
        it = e.w(S.ITEM)
        im = image(e)
        im.save(d / f"item{k:02d}_{it}.png")
        items.append(it)
        press(e, "DOWN")
        if k and items[-1] == items[-2]:
            break
    res["items_seen_going_down"] = items
    last = max(items)
    e.unserialize(base)
    ensure_menu(e, S, ids)
    menu_im = image(e)
    menu_im.save(out / "menu_before.png")
    for _ in range(20):
        if e.w(S.ITEM) == last:
            break
        press(e, "DOWN")
    menu_last = image(e)
    menu_last.save(out / "menu_last_item.png")
    e.run(4, hold=["C"])
    n, qr_im = settle(e, 900, 30)
    qr_im.save(out / "menu_qr.png")
    res["last_item_opens"] = dict(item=last, kind=qr_kind(qr_im), frames=n)
    dcd = decode_png(out / "menu_qr.png")
    res["decoded"] = {k: dcd.get(k) for k in ("ok", "fault", "version", "level", "payload_chars")}
    res["against_ram"] = payload_against_ram(dcd.get("payload_base45_hex"), ram_fields(e, S), S.ids(e), data)
    at_qr = e.serialize()
    res["buttons"] = {}
    back_states = {}
    for b in ("A", "B", "C", "START"):
        e.unserialize(at_qr)
        e.run(4, hold=[b])
        n, im = settle(e, 900, 60)
        im.save(out / f"after_{b}.png")
        same = key(im) == key(menu_last)
        res["buttons"][b] = dict(frames=n, kind=qr_kind(im), menu_picture_as_before=same, item=e.w(S.ITEM))
        back_states[b] = e.serialize()
    # the other items from the menu after the code against the same straight from end.state
    res["other_items"] = {}
    for name, item in (("Game Stats", 1), ("Player Stats", 2), ("Scoring Summary", 3)):
        pics = []
        for st in (base, back_states["A"]):
            e.unserialize(st)
            ensure_menu(e, S, ids)
            for _ in range(20):
                if e.w(S.ITEM) == item:
                    break
                press(e, "UP" if e.w(S.ITEM) > item else "DOWN")
            e.run(4, hold=["C"])
            n, im = settle(e, 900, 30)
            pics.append(im)
        pics[0].save(out / f"item{item}_fresh.png")
        pics[1].save(out / f"item{item}_after_qr.png")
        res["other_items"][name] = dict(same_picture=key(pics[0]) == key(pics[1]), kind=qr_kind(pics[1]))
    (out / "menu.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1)[:6000])


RENAME = {(14, 0): "J Vanbiesbrouck", (14, 3): "Se Nemchinovskiy", (16, 0): "To Soderstromsen", (16, 18): "Dimi Yushkevichova"}


def long_names(rom, out):
    """A scratch copy with RENAME's names put in at the same byte length."""
    import struct
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from systems import genesis
    d = bytearray(Path(rom).read_bytes())
    for (t, i), new in RENAME.items():
        team = struct.unpack_from(">I", d, genesis.TEAM_TABLE + 4 * t)[0]
        off = team + struct.unpack_from(">H", d, team)[0]
        for _ in range(i):
            off += struct.unpack_from(">H", d, off)[0] + 8
        n = struct.unpack_from(">H", d, off)[0]
        old = bytes(d[off + 2:off + n]).decode("latin-1").rstrip("\x00")
        assert len(new) == len(old), (old, new)
        d[off + 2:off + 2 + len(new)] = new.encode("latin-1")
        print(f"  team {t} slot {i}: {old} -> {new}", flush=True)
    p = out / ("long_names_" + Path(rom).name)
    p.write_bytes(bytes(d))
    return p


def lines(rom, out):
    out.mkdir(parents=True, exist_ok=True)
    scratch = long_names(rom, out)
    e = Emu(str(scratch))
    G.to_setup(e, out)
    import gen_team_play_check as TP
    G.press(e, "DOWN")
    G.press(e, "DOWN")
    ok = TP.pick(e, TP.TEAM1, 14, out, "home")
    G.press(e, "DOWN")
    if not (ok and TP.pick(e, TP.TEAM2, 16, out, "visitor")):
        raise SystemExit("teams not picked")
    e.setw(0xD050, 0)
    e.setw(0xD056, 2)
    if not G.into_play(e):
        raise SystemExit("never reached play")
    print("teams", S.ids(e), flush=True)
    for _ in range(60 * 30):
        if e.w(S.CLOCK) > 6:
            e.setw(S.CLOCK, 6)
        if e.frame_no % 60 == 0 if hasattr(e, "frame_no") else False:
            pass
        pads_off(e)
        e.run(30)
        if S.in_play(e) and e.w(S.CLOCK) <= 3:
            break
    base = e.serialize()
    cases = {"A": dict(H=dict(score=0, shots=20, chk=14), A=dict(score=3, shots=10, chk=25), scorer=("A", 18, 3), goalie=("A", 0)),
             "B": dict(H=dict(score=2, shots=11, chk=30), A=dict(score=0, shots=19, chk=19), scorer=("H", 3, 2), goalie=("H", 0))}
    res = {}
    for name, c in cases.items():
        e.unserialize(base)
        top = e.w(S.GSP)
        for f in range(60 * 20):
            if f % 2 == 0 and e.w(S.GSP) == top:
                for side, base_ in (("H", S.H), ("A", S.A)):
                    v = c[side]
                    e.setw(base_ + 0x0, v["shots"])
                    e.setw(base_ + 0xC, v["score"])
                    e.setw(base_ + 0x10, v["chk"])
                    for o in (0x2, 0x4, 0xA, 0xE, 0x12, 0x14, 0x356, 0x358, 0x35A, 0x35E):
                        e.setw(base_ + o, 0)
                    for p_ in range(4):
                        e.setw(base_ + S.PERG + 2 * p_, v["score"] if p_ == 0 else 0)
                        e.setw(base_ + S.PERS + 2 * p_, v["shots"] if p_ == 0 else 0)
                    for i in range(26):
                        e.setb(base_ + S.GOALS + i, 0)
                        e.setb(base_ + S.SHOTS + i, 0)
                sd, slot, n = c["scorer"]
                e.setb((S.H if sd == "H" else S.A) + S.GOALS + slot, n)
                gd, gs = c["goalie"]
                other = c["A" if gd == "H" else "H"]
                e.setb((S.H if gd == "H" else S.A) + S.SHOTS + gs, other["shots"])
                pads_off(e)
            e.run(1)
            if e.w(S.GSP) > top:
                break
        print(name, "period over: gsp", e.w(S.GSP), "score", e.w(S.H + 0xC), e.w(S.A + 0xC), "shots", e.w(S.H), e.w(S.A),
              "checks", e.w(S.H + 0x10), e.w(S.A + 0x10), flush=True)
        boxes = []
        prev = None
        for k in range(60):
            e.run(20)
            im = image(e)
            b = im.crop((16, 176, 240, 224))
            kb = key(b)
            if kb != prev:
                p = out / f"lines_{name}_{k:02d}.png"
                b.resize((448, 96)).save(p)
                boxes.append(p.name)
                prev = kb
        res[name] = boxes
    (out / "lines.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def report(outs):
    for o in outs:
        o = Path(o)
        if (o / "log.json").exists():
            L = json.loads((o / "log.json").read_text())
            print(f"== {o.name}: {L['mode']}, pause pad {L['pause_pad']}, code seen {L['qr_seen']}")
            for ev in L["events"]:
                print("   ", ev)
            if "qr_after" in L:
                q = L["qr_after"]
                ar = q["against_ram"]
                print(f"    after the game: gsp {q['gsp']}, decoded {q['decoded']}, sections equal to RAM {ar.get('sections_matching_ram')}/{ar.get('sections_total')}, "
                      f"stays up {q['still_up_after_600_frames']}, {q['dismissed_with']}")
            print("    screens:", " ".join(f"{s['kind']}@{s['f']}(gsp{s['gsp']}{' so' if s['so_flag'] else ''}{' hl' if s['highlight'] else ''})" for s in L["shots"]))
        for f in ("pads.json", "menu.json"):
            if (o / f).exists():
                print(f"    {f}:", (o / f).read_text()[:3000])


def main():
    a = sys.argv[1:]
    if a[0] == "play":
        pp = next((int(x.split("=")[1]) for x in a if x.startswith("--pause=")), None)
        play(a[1], Path(a[2]), a[3] if len(a) > 3 and not a[3].startswith("--") else "season", pp)
    elif a[0] == "pads":
        pads(a[1], Path(a[2]))
    elif a[0] == "menu":
        menu(a[1], Path(a[2]))
    elif a[0] == "lines":
        lines(a[1], Path(a[2]))
    elif a[0] == "report":
        report(a[1:])


if __name__ == "__main__":
    main()
