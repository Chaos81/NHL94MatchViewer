"""NOSE4Web's box-score QR code in NHL '95's end-of-game menu and after the three stars (2026-12-14; trial builds
nhl95_qr_menu.bin, nhl95_qr_after.bin, w18_qr_after.bin, w18p_qr_after.bin; NHL 94's: gen_qr_menu_check.py). The '95
menu has three tabs (TAB $FFDC69: 0 INFO, 1 STATS, 2 OPTIONS; line $FFCADF), C opens a line.

  play ROM OUT [season|playoff|tie]   a computer game from Game Setup (gen95_lines95_check.start: 5-minute periods,
        penalties on; the pads taken off the teams while the clock runs, put back for the menus, as gen_qr_check.play95;
        tie: every regulation period's clock set to 2 s and the score kept 0-0). From the 3rd's last seconds every 6th
        frame is looked at and each new kind of screen kept (OUT/fNNNNNN_KIND.png; qr: two colours and the code's box),
        a picture every 120 frames as well; at the first code: decoded against RAM, qr.state, 600 frames untouched, A on
        controller 2, then A on controller 1 (which leave it); then on until the menu (sf12 bit 0) has stood 10 s:
        end.state. OUT/log.json
  menu ROM OUT      from OUT/end.state: each tab's lines photographed; the last line of each tab opened (which one is the
        code); the code's line: decoded against RAM, each of A / B / C / START leaving it (the menu box against the one
        before); Game Stats and Player Stats from there against the same from end.state; C on Player Stats (the earlier
        way to the code)
  report OUT ...
One emulator a process."""
import json
import sys
from pathlib import Path

import gen95_lines95_check as L
import lowload
from gen_qr_check import (Sys95, decode_png, goto95, image, key, kind, payload_against_ram, pads_off, ram_fields,
                          settle)

S = Sys95


def qk(im):
    return kind(im)


def play(rom, out, mode="season"):
    out.mkdir(parents=True, exist_ok=True)
    data = Path(rom).read_bytes()
    e = L.start(rom, 1, 2, 1, plen=0, mode=3 if mode == "playoff" else None)
    pads, ids = (e.w(S.CONT1), e.w(S.CONT2)), S.ids(e)
    log = dict(rom=Path(rom).name, mode=mode, teams=list(ids), pads=list(pads), events=[], screens=[])
    f, still, lastc, top, watch = 0, 0, None, e.w(S.GSP), False
    prev, qr_done, menu_since, mk_last = None, False, None, None
    while f < 60 * 60 * 60:
        menu = e.b(S.SF12) & 1
        g = e.w(S.GSP)
        if g > top:
            top = g
            log["events"].append(dict(f=f, gsp=g, score=[e.w(S.H + 0xC), e.w(S.A + 0xC)], gmode2=e.w(0xBF00)))
        if f % 10 == 0 and not watch:
            c = e.w(S.CLOCK)
            if c > 2 and not menu:
                if mode == "tie" and g < 3 and not e.w(S.GMODE) & 0x100:
                    e.setw(S.CLOCK, 2)
                    e.setw(S.H + 0xC, 0)
                    e.setw(S.A + 0xC, 0)
                pads_off(e, S)
            else:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
            if (g >= 3 if mode == "tie" else g >= 2 and c <= 4) and not menu:
                watch = True                                 # the 3rd's last seconds: watched from here
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
        if watch and f % 6 == 0:
            im = image(e)
            f += 1
            k = qk(im)
            if f % 120 < 6 and len(log["screens"]) < 600:
                im.save(out / f"t{f:06d}.png")
            if k != prev:
                p = out / f"f{f:06d}_{k}.png"
                im.save(p)
                log["screens"].append(dict(f=f, kind=k, gsp=g, menu=bool(menu), gmode2=e.w(0xBF00), file=p.name))
                prev = k
            if k == "qr" and not qr_done:
                qr_done = True
                e.run(60)
                f += 60
                image(e).save(out / "qr_after.png")
                (out / "qr.state").write_bytes(e.serialize())
                d = decode_png(out / "qr_after.png")
                q = dict(f=f, gsp=e.w(S.GSP), decoded=d.get("ok"), version=d.get("version"),
                         against_ram=payload_against_ram(d.get("payload_base45_hex"), ram_fields(e, S), S.ids(e), data))
                up = 0
                for _ in range(60):
                    e.run(10)
                    f += 10
                    up += qk(image(e)) == "qr"
                    f += 1
                q["stays_600_frames_untouched"] = up == 60
                e.run(4, hold2=["A"])
                e.run(120)
                f += 124
                q["controller_2_A_leaves_it_up"] = qk(image(e)) == "qr"
                if q["controller_2_A_leaves_it_up"]:
                    e.run(4, hold=["A"])
                    e.run(60)
                    f += 64
                    q["controller_1_A_leaves"] = qk(image(e)) != "qr"
                log["qr_after"] = q
                prev = None
                continue
            if g >= 4 and menu and k == "other" and S.ids(e) == ids:
                mk = key(im.crop(S.MENU_CROP))
                if mk == mk_last:
                    if f - menu_since >= 600:
                        (out / "end.state").write_bytes(e.serialize())
                        im.save(out / "end.png")
                        log["end"] = dict(f=f, tab=e.b(S.TAB), item=e.b(S.ITEM), gmode2=e.w(0xBF00))
                        break
                else:
                    mk_last, menu_since = mk, f
            else:
                mk_last = None
            if g < 4 and menu and k == "other":              # a menu before overtime or a shootout: Resume Game
                ck = key(im.crop(S.MENU_CROP))
                still = still + 6 if ck == lastc else 0
                lastc = ck
                if still >= 600:
                    L.press(e, "C")
                    still = 0
            continue
        e.run(1)
        f += 1
        if not watch:
            c = e.w(S.CLOCK)
            still = still + 1 if c == lastc else 0
            lastc = c
            if still and still % 900 == 0:
                if menu:
                    L.press(e, "C")
                else:
                    L.press(e, "START")
        if f % 6000 == 0:
            lowload.breathe()
    log["frames"] = f
    (out / "log.json").write_text(json.dumps(log, indent=1))
    report([out])


def tab_lines(e, out, tag):
    res = {}
    for tab in (0, 1, 2):
        goto95(e, tab, 0)
        items = []
        for k in range(16):
            items.append(e.b(S.ITEM))
            image(e).crop(S.MENU_CROP).save(out / f"{tag}_tab{tab}_line{k:02d}.png")
            if k and items[-1] == items[-2]:
                break
            L.press(e, "DOWN")
        res[tab] = items
    return res


def menu(rom, out):
    data = Path(rom).read_bytes()
    e = Emu95(rom)
    base = (out / "end.state").read_bytes()
    e.unserialize(base)
    e.run(30)
    res = dict(rom=Path(rom).name, tabs=tab_lines(e, out, "menu"))
    res["last_lines"] = {}
    where = None
    for tab, items in res["tabs"].items():
        e.unserialize(base)
        e.run(30)
        last = max(items)
        goto95(e, tab, last)
        e.run(4, hold=["C"])
        n, im = settle(e)
        im.save(out / f"open_tab{tab}_line{last}.png")
        res["last_lines"][tab] = dict(line=last, kind=qk(im))
        if qk(im) == "qr" and where is None:
            where = (tab, last)
    res["code_line"] = where
    if where:
        e.unserialize(base)
        e.run(30)
        goto95(e, *where)
        before = key(image(e).crop(S.MENU_CROP))
        e.run(4, hold=["C"])
        n, im = settle(e)
        im.save(out / "menu_qr.png")
        d = decode_png(out / "menu_qr.png")
        res["code"] = dict(frames=n, decoded=d.get("ok"), version=d.get("version"),
                           against_ram=payload_against_ram(d.get("payload_base45_hex"), ram_fields(e, S), S.ids(e), data))
        at_qr = e.serialize()
        res["buttons"] = {}
        back = None
        for b in ("A", "B", "C", "START"):
            e.unserialize(at_qr)
            e.run(4, hold=[b])
            n, im = settle(e, 900, 60)
            im.save(out / f"after_{b}.png")
            res["buttons"][b] = dict(frames=n, kind=qk(im), menu_box_as_before=key(im.crop(S.MENU_CROP)) == before,
                                     tab=e.b(S.TAB), line=e.b(S.ITEM))
            if b == "A":
                back = e.serialize()
        res["other_items"] = {}
        for name, (tab, line) in (("Game Stats", (1, 1)), ("Player Stats", (1, 3))):
            pics = []
            for st in (base, back):
                e.unserialize(st)
                e.run(30)
                goto95(e, tab, line)
                e.run(4, hold=["C"])
                n, im = settle(e)
                pics.append(im)
            pics[0].save(out / f"tab{tab}_line{line}_fresh.png")
            pics[1].save(out / f"tab{tab}_line{line}_after_qr.png")
            res["other_items"][name] = dict(same_picture=key(pics[0]) == key(pics[1]), kind=qk(pics[1]))
            if name == "Player Stats":
                e.run(4, hold=["C"])
                n, im = settle(e)
                im.save(out / "player_stats_C.png")
                dc = decode_png(out / "player_stats_C.png")
                res["player_stats_C"] = dict(kind=qk(im), decoded=dc.get("ok"))
    (out / "menu.json").write_text(json.dumps(res, indent=1, default=str))
    report([out])


def Emu95(rom):
    from emu import Emu
    return Emu(rom)


def report(outs):
    for o in outs:
        o = Path(o)
        if (o / "log.json").exists():
            Lg = json.loads((o / "log.json").read_text())
            print(f"== {o.name}: {Lg['rom']} {Lg['mode']}, teams {Lg['teams']}, pads {Lg['pads']}")
            for ev in Lg["events"]:
                print("   ", ev)
            q = Lg.get("qr_after")
            if q:
                ar = q["against_ram"]
                print(f"    after the game: gsp {q['gsp']}, decoded {q['decoded']} (version {q['version']}), sections "
                      f"{ar.get('sections_matching_ram')}/{ar.get('sections_total')}, stays {q['stays_600_frames_untouched']}, "
                      f"controller 2's A leaves it up {q['controller_2_A_leaves_it_up']}, controller 1's A leaves {q.get('controller_1_A_leaves')}")
            else:
                print("    no code after the game")
            print("    screens:", " ".join(f"{s['kind']}@{s['f']}(gsp{s['gsp']}{' menu' if s['menu'] else ''}{' so' if s['gmode2'] & 1 else ''})" for s in Lg["screens"]))
            print("    end:", Lg.get("end"))
        if (o / "menu.json").exists():
            r = json.loads((o / "menu.json").read_text())
            print(f"    menu: tabs' lines {r['tabs']}; last lines {r['last_lines']}; the code at {r['code_line']}")
            if r.get("code"):
                c = r["code"]
                print(f"      decoded {c['decoded']}, sections {c['against_ram'].get('sections_matching_ram')}/{c['against_ram'].get('sections_total')}; "
                      f"buttons { {b: (v['kind'], v['menu_box_as_before'], v['tab'], v['line']) for b, v in r['buttons'].items()} }; "
                      f"others {r['other_items']}; C on Player Stats {r.get('player_stats_C')}")


def main():
    a = sys.argv[1:]
    if a[0] == "play":
        play(a[1], Path(a[2]), a[3] if len(a) > 3 else "season")
    elif a[0] == "menu":
        menu(a[1], Path(a[2]))
    elif a[0] == "report":
        report(a[1:])


if __name__ == "__main__":
    main()
