"""NOSE4Web's box-score QR code in the SNES game-over menu and after the three stars (2026-12-14; builds
nhl94snes_qr_menu.smc, nhl94snes_qr_after.smc, nhl94snes_2026_qr_after.sfc, nhl94_2026_sa1_qr_after.sfc; the Genesis's:
gen_qr_menu_check.py). The game-over pause list (gsp 4) has a 16th item, QR Code (A or B draws the code; any button
then back to the menu); with "after the game" on, PeriodOver's Intermission call shows the code once at gsp 4 when
shootoutmode ($1D81) is 0, waiting on the first pad with a team.

  play ROM OUT [cvc|cvc0|quick|tie]   a game from power-on as snes_qr_check.play (pad 1 on its team, idle; cvc: the computer on
        both sides while the clock runs, the pads put back for each period's last seconds and the menus; quick: every
        clock set to 2 s, a 0-0 game; tie: the same in regulation only, so a
        tied 3rd goes on to overtime or a shootout; cvc0: the computer on both sides to the end). live.state in play. From gsp 4 every 6th frame is looked at and each new kind of
        screen kept (OUT/sNNNNNN_KIND.png; code = two colours); at the first code: decoded against RAM, qr.state,
        600 frames with nothing pressed (it must stay), A on controller 2 (it must stay), A on controller 1; then on
        until the menu's picture stands 10 s: end.state. OUT/log.json
  menu ROM OUT     from OUT/end.state: the list scrolled down item by item (psitem, the box photographed); the last
        item opened with A: the code decoded against RAM; each of A / B / X / Y / START / L leaving it: the menu's
        picture against the one before; then Game Stats and Player Stats opened from there against the same from
        end.state; X on Player Stats (the earlier way to the code)
  pause ROM OUT    from OUT/live.state: START in play, the pause list scrolled item by item (no QR Code there)
  report OUT ...   each OUT's log.json / menu.json / pause.json in short
One emulator a process. Work RAM addresses are the retail ones; on an SA-1 build the moved low RAM is in BW-RAM
(menu_shots.emulator routes reads; writes here go the same way)."""
import json
import sys
from pathlib import Path

import lowload
import snes_qr_check as Q
from snes_qr_check import (CLOCK, CLOCKSTOP, GMODE, GSP, PSITEM, SFLAGS, boot, decode_image, image, is_sa1, key, ncol,
                           payload_against_ram, press, settle, to_play)

SHOOTOUTMODE = 0x1D81


def setw(e, a, v):
    """A work-RAM word written where the game keeps it (on an SA-1 build low RAM is in BW-RAM)."""
    if getattr(e, "sa1", False):
        import ctypes as C
        from faceoff_fix_test import Snes
        bw = (C.c_ubyte * e.lib.retro_get_memory_size(0)).from_address(e.lib.retro_get_memory_data(0))
        for lo, hi, to in Snes.MOVED:
            if lo <= a < hi:
                o = to + a - lo
                bw[o], bw[o + 1] = v & 0xFF, (v >> 8) & 0xFF
                return
    e.setw(a, v)


def kind(im):
    n = ncol(im)
    return "code" if n == 2 else "blank" if n == 1 else "other"


def play(rom, out, mode=""):
    out.mkdir(parents=True, exist_ok=True)
    data = Path(rom).read_bytes()
    e = boot(rom)
    e.sa1 = is_sa1(rom)
    to_play(e, rom, out)
    setw(e, Q.OPTPEN, 2)
    (out / "live.state").write_bytes(e.serialize())
    log = dict(rom=Path(rom).name, mode=mode, teams=[e.w(Q.HOME), e.w(Q.VIS)], events=[], screens=[])
    pads = {}
    if mode in ("cvc", "cvc0"):
        import snes_60fps_cvc as cvc_mod
        mem = cvc_mod.Mem(e, str(rom))
        for base, cnt in ((cvc_mod.CONT1TEAM, 5), (cvc_mod.PADSIDE, 5), (cvc_mod.C1PLAYER, 5), (cvc_mod.TEAMPADS, 2),
                          (cvc_mod.PLAYERPAD, 12)):
            for i in range(cnt):
                pads[base + 2 * i] = mem.w(base + 2 * i)
    f, last, still, top = 0, None, 0, e.w(GSP)
    while f < 600000:
        e.run(10)
        f += 10
        c, g = e.w(CLOCK), e.w(GSP)
        if g > top:
            top = g
            log["events"].append(dict(f=f, gsp=g, score=[e.w(Q.SCORE), e.w(Q.SCORE + 2)], shootoutmode=e.w(SHOOTOUTMODE)))
        if c > 300 and g < 3:
            setw(e, CLOCK, 300)
        if mode == "tie" and g < 3 and 10 < c and e.w(CLOCKSTOP) == 0 and not e.w(SFLAGS) & 1 and e.w(0x1A10) == 0:
            setw(e, CLOCK, 2)                             # every period 2 s and the score kept level: tied after the 3rd
            setw(e, Q.SCORE, 0)
            setw(e, Q.SCORE + 2, 0)
        if mode == "quick" and g < 4 and 10 < c and e.w(CLOCKSTOP) == 0 and not e.w(SFLAGS) & 1 and e.w(0x1A10) == 0:
            setw(e, CLOCK, 2)
        if mode == "cvc0" and g < 4 and f % 600 == 0 and e.w(0x1A10) == 0:
            cvc_mod.computer_only(mem)                    # no controller with a team, the end included
        if mode == "cvc" and g < 4 and f % 600 == 0 and e.w(0x1A10) == 0 and c > 4:
            cvc_mod.computer_only(mem)
        elif mode == "cvc" and pads and c <= 4 and g < 4:
            for a, v in pads.items():
                mem.setw(a, v)
        if f % 6000 == 0:
            lowload.breathe()
        still = still + 10 if c == last else 0
        last = c
        if g >= 2 and c <= 4 or g >= 3:
            break
        if still >= 900:
            press(e, "START", 20)
            still = 0
    # the end of the game, watched: every 6th frame
    prev, qr_done, menu_key, menu_since = None, False, None, None
    log["cont1team"] = [e.w(0x1C84 + 2 * i) for i in range(5)]
    for n in range(60 * 60 * 40 // 6):           # 40 minutes (real): overtime too
        im = image(e)
        e.run(5)
        f += 6
        g = e.w(GSP)
        if g > top:
            top = g
            log["events"].append(dict(f=f, gsp=g, score=[e.w(Q.SCORE), e.w(Q.SCORE + 2)], shootoutmode=e.w(SHOOTOUTMODE)))
        k = kind(im)
        if n % 20 == 0 and len(log["screens"]) < 400:           # every 120 frames as well (the stars are on the rink)
            im.save(out / f"t{f:06d}.png")
        if k != prev:
            p = out / f"s{f:06d}_{k}.png"
            im.save(p)
            log["screens"].append(dict(f=f, kind=k, gsp=g, shootoutmode=e.w(SHOOTOUTMODE), sflags=e.w(SFLAGS), file=p.name))
            prev = k
        if k == "code" and not qr_done:
            qr_done = True
            e.run(60)
            f += 60
            im = image(e)
            im.save(out / "qr_after.png")
            (out / "qr.state").write_bytes(e.serialize())
            d = decode_image(im)
            q = dict(f=f, gsp=g, decoded=d.get("ok"), version=d.get("version"),
                     against_ram=payload_against_ram(e, d.get("payload_base45_hex"), data))
            up = 0
            for _ in range(60):
                e.run(10)
                f += 10
                up += kind(image(e)) == "code"
            q["stays_600_frames_untouched"] = up == 60
            e.run(4, hold2=["A"])
            e.run(120)
            f += 124
            q["controller_2_A_leaves_it_up"] = kind(image(e)) == "code"
            e.run(4, hold=["A"])
            e.run(60)
            f += 64
            q["controller_1_A_leaves"] = kind(image(e)) != "code"
            log["qr_after"] = q
            prev = None
            continue
        if g >= 4 and k == "other":
            mk = key(im.crop((40, 96, 216, 150)))           # the menu box only: the ticker and crowd move
            if mk == menu_key:
                if f - menu_since >= 600:
                    (out / "end.state").write_bytes(e.serialize())
                    im.save(out / "end.png")
                    log["end"] = dict(f=f, psitem=e.w(PSITEM), gmode=e.w(GMODE), shootoutmode=e.w(SHOOTOUTMODE))
                    break
            else:
                menu_key, menu_since = mk, f
        else:
            menu_key = None
        if g < 4:                                        # a tied 3rd: the menus before overtime wait for START
            ck = key(im.crop((40, 96, 216, 150)))        # the menu box (the ticker moves)
            if ck == getattr(play, "_ck", None):
                play._cn += 6
                if play._cn >= 900:
                    press(e, "START", 20)
                    play._cn = 0
            else:
                play._ck, play._cn = ck, 0
    log["frames"] = f
    (out / "log.json").write_text(json.dumps(log, indent=1))
    report([out])


def scroll(e, out, tag):
    """The list scrolled down item by item: psitem and the menu box's picture each time, until psitem stands."""
    items, ims = [], []
    for k in range(24):
        items.append(e.w(PSITEM))
        im = image(e)
        ims.append(im)
        im.save(out / f"{tag}_item{k:02d}_{items[-1]}.png")
        if k and items[-1] == items[-2]:
            break
        press(e, "DOWN")
    Q.sheet([i.crop((24, 80, 232, 170)) for i in ims], out / f"{tag}_sheet.png", 4)
    return items


def menu(rom, out):
    data = Path(rom).read_bytes()
    e = boot(rom)
    e.sa1 = is_sa1(rom)
    base = (out / "end.state").read_bytes()
    e.unserialize(base)
    e.run(30)
    res = dict(rom=Path(rom).name)
    res["items"] = scroll(e, out, "menu")
    last = max(res["items"])
    menu_last = image(e)
    e.run(4, hold=["A"])
    n, qr_im = settle(e, 900, 30, colours=2)
    qr_im.save(out / "menu_qr.png")
    d = decode_image(qr_im)
    res["last_item"] = dict(item=last, opens=kind(qr_im), frames=n, decoded=d.get("ok"), version=d.get("version"),
                            against_ram=payload_against_ram(e, d.get("payload_base45_hex"), data))
    at_qr = e.serialize()
    res["buttons"] = {}
    for b in ("A", "B", "X", "Y", "START", "L"):
        e.unserialize(at_qr)
        e.run(4, hold=[b])
        n, im = settle(e, 900, 60)
        im.save(out / f"after_{b}.png")
        res["buttons"][b] = dict(frames=n, kind=kind(im), menu_picture_as_before=key(im) == key(menu_last), psitem=e.w(PSITEM))
    back = None
    e.unserialize(at_qr)
    e.run(4, hold=["B"])
    settle(e, 900, 60)
    back = e.serialize()
    res["other_items"] = {}
    for name, item in (("Game Stats", 4), ("Player Stats", 5)):
        pics = []
        for st in (base, back):
            e.unserialize(st)
            e.run(30)
            ok = Q.goto(e, item)
            e.run(4, hold=["B"])
            n, im = settle(e)
            pics.append(im)
        pics[0].save(out / f"item{item}_fresh.png")
        pics[1].save(out / f"item{item}_after_qr.png")
        res["other_items"][name] = dict(reached=ok, same_picture=key(pics[0]) == key(pics[1]), kind=kind(pics[1]))
    # X on Player Stats, from the menu after the code
    e.unserialize(back)
    e.run(30)
    Q.goto(e, 5)
    e.run(4, hold=["B"])
    settle(e)
    e.run(4, hold=["X"])
    n, im = settle(e, 900, 30, colours=2)
    im.save(out / "player_stats_X.png")
    dx = decode_image(im)
    res["player_stats_X"] = dict(kind=kind(im), decoded=dx.get("ok"),
                                 sections=payload_against_ram(e, dx.get("payload_base45_hex"), data).get("sections_matching_ram"))
    (out / "menu.json").write_text(json.dumps(res, indent=1))
    report([out])


def pause(rom, out):
    e = boot(rom)
    e.sa1 = is_sa1(rom)
    e.unserialize((out / "live.state").read_bytes())
    e.run(300)
    press(e, "START", 90)
    res = dict(rom=Path(rom).name, gsp=e.w(GSP), sflags=e.w(SFLAGS), items=scroll(e, out, "pause"))
    (out / "pause.json").write_text(json.dumps(res, indent=1))
    report([out])


def report(outs):
    for o in outs:
        o = Path(o)
        if (o / "log.json").exists():
            L = json.loads((o / "log.json").read_text())
            print(f"== {o.name}: {L['rom']} {L['mode']}, teams {L['teams']}, controllers' teams {L.get('cont1team')}")
            for ev in L["events"]:
                print("   ", ev)
            q = L.get("qr_after")
            if q:
                ar = q["against_ram"]
                print(f"    after the game: gsp {q['gsp']}, decoded {q['decoded']} (version {q['version']}), sections equal to RAM "
                      f"{ar.get('sections_matching_ram')}/{ar.get('sections_total')}, stays {q['stays_600_frames_untouched']}, "
                      f"controller 2's A leaves it up {q['controller_2_A_leaves_it_up']}, controller 1's A leaves {q['controller_1_A_leaves']}")
            else:
                print("    no code after the game")
            print("    screens:", " ".join(f"{s['kind']}@{s['f']}(gsp{s['gsp']}{' so' if s['shootoutmode'] else ''})" for s in L["screens"]))
            print("    end:", L.get("end"))
        for f in ("menu.json", "pause.json"):
            if (o / f).exists():
                r = json.loads((o / f).read_text())
                if f == "menu.json":
                    li = r["last_item"]
                    print(f"    menu: items {r['items']}; the last opens {li['opens']}, decoded {li['decoded']}, sections "
                          f"{li['against_ram'].get('sections_matching_ram')}/{li['against_ram'].get('sections_total')}; buttons "
                          f"{ {b: (v['kind'], v['menu_picture_as_before'], v['psitem']) for b, v in r['buttons'].items()} }; others "
                          f"{r['other_items']}; X on Player Stats {r['player_stats_X']}")
                else:
                    print(f"    pause in play: gsp {r['gsp']}, items {r['items']}")


def main():
    a = sys.argv[1:]
    if a[0] == "play":
        play(a[1], Path(a[2]), a[3] if len(a) > 3 else "")
    elif a[0] == "menu":
        menu(a[1], Path(a[2]))
    elif a[0] == "pause":
        pause(a[1], Path(a[2]))
    elif a[0] == "report":
        report(a[1:])


if __name__ == "__main__":
    main()
