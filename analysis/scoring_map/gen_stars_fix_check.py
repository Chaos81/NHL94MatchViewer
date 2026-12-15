"""NOSE4Web's fix for the Stars of the Game crash (NHL '94 Genesis, 2026-12-15; builds cdl12_stars_fix.bin and
nhl94_stars_fix.bin). TakeTopStarScore ($185E0) takes the highest of the 52 star scores at starscores ($CF36) only if
it is above 0 (clr.l d0 / cmp.l (a4)+,d0 / bge); with none left, a1 is whatever the caller left and clr.l (a1) and
the returned slot are junk (CDL Season 12: an Address Error after a 0-0 overtime). The fix: moveq #-1,d0 at $185E8 and
not.l (a1) at $185FC (a taken score becomes negative and is never taken again; scores of 0 can now be taken).

  control FIX OUT.bin   the fix's two instructions put back (clr.l d0, clr.l (a1)) and the checksum recomputed
  play ROM OUT MODE [SEED]
        a computer game from power-on, pads off, penalties on, the seed at $D066. MODE: game (5-minute periods),
        tie (every period's clock set to 2 s: 0-0 into overtime and out of it), ot (regulation's clocks set to 2 s,
        overtime played). From the end of the game (gmode's gmeog) every frame is hashed; the 52 star scores are
        read as the box is drawn (gmode's gmstars) and a frame later; the box is photographed; then START every 120
        frames for 3000 frames: the game must go on to its menu. A RAM hash at gmeog shows two ROMs played the same
        game. Writes log.json.
  compare CONTROL_OUT FIX_OUT   the game the same up to the end (RAM at gmeog), the frames from the end that differ,
        and the three stars each took: on the control a taken score is cleared, on the fix it is negated (not.l),
        so the slots that differ between the two after the box are the fix's three picks.
One emulator a process."""
import hashlib
import json
import sys
from pathlib import Path

import gen_ot_check as G
import lowload
from emu import Emu

STARS, NSTARS = 0xCF36, 52
GMODE, PLAYMODE, PERLEN, PENS, LINES, SEED = 0xC2EA, 0xD048, 0xD050, 0xD056, 0xD058, 0xD066
GSP, CLOCK, SCREEN, HM, AW = 0xC466, 0xC468, 0xFFF7, 0xC6DA, 0xCA3E
CONT1, CONT2, BASE, SZ = 0xC328, 0xC32A, 0xB04A, 0x80
FIX = {0x185E8: (b"\x42\x80", b"\x70\xff"), 0x185FC: (b"\x42", b"\x46")}
EOG, STARS_SHOWN = 0x4000, 0x8000


def control(fix, out):
    t = bytearray(Path(fix).read_bytes())
    for a, (old, new) in FIX.items():
        assert t[a:a + len(new)] == new, f"${a:06X} is not the fix"
        t[a:a + len(old)] = old
    s = sum(int.from_bytes(t[i:i + 2], "big") for i in range(0x200, len(t) - 1, 2)) & 0xFFFF
    t[0x18E:0x190] = s.to_bytes(2, "big")
    Path(out).write_bytes(t)
    print(f"{Path(out).name}: the fix put back, checksum ${s:04X}")


def scores(e):
    out = []
    for i in range(NSTARS):
        v = e.l(STARS + 4 * i)
        out.append(v - (1 << 32) if v & 0x80000000 else v)
    return out


def pads_off(e):
    e.setw(CONT1, 0)
    e.setw(CONT2, 0)
    for k in range(12):
        e.setb(BASE + SZ * k + 0x62, e.b(BASE + SZ * k + 0x62) & ~8)


def play(rom, out, mode, seed):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = Emu(rom)
    G.to_setup(e, out)
    e.setw(PERLEN, 0)
    e.setw(PENS, 2)
    e.setw(LINES, 1)
    e.setw(PLAYMODE, 0)
    if not G.into_play(e):
        raise SystemExit("never reached play")
    e.setl(SEED, seed)
    log = dict(rom=Path(rom).name, mode=mode, seed=seed, teams=[e.b(0xC6F7), e.b(0xCA5B)], events=[])
    f, last, still, eog, shown, hashes = 0, None, 0, None, None, []
    while f < 60 * 60 * 50:
        g = e.w(GSP)
        gm = e.w(GMODE)
        if eog is None and gm & EOG:
            eog = f
            e.want_frame = True
            ram = bytes(e.ram[:0x10000])
            log["eog"] = dict(f=f, gsp=g, score=[e.w(HM), e.w(AW)], ram_md5=hashlib.md5(ram).hexdigest())
            print("eog", log["eog"], flush=True)
        if eog is None and f % 60 == 0:
            c = e.w(CLOCK)
            if e.b(SCREEN) == 0:
                if (mode == "tie" or (mode == "ot" and g < 3)) and c > 2:
                    e.setw(CLOCK, 2)
                pads_off(e)
            still = still + 1 if c == last else 0
            last = c
        hold = []
        if eog is None:
            if still >= 8 and f % 60 < 2 and not (g >= 2 and e.w(CLOCK) == 0 and e.w(HM) != e.w(AW)):
                hold = ["START"]                     # screens between periods wait for a press
        elif shown is not None and f - shown > 600 and (f - shown) % 120 < 4:
            hold = ["START"]                         # after the box: on to the menu
        e.run(1, hold=hold)
        f += 1
        if eog is not None:
            hashes.append(hashlib.md5(e.frame[0]).hexdigest()[:12])
            if shown is None and e.w(GMODE) & STARS_SHOWN:
                shown = f
                log["stars_drawn"] = dict(f=f, scores=scores(e))
            elif shown is not None and f == shown + 1:
                log["stars_next"] = scores(e)
            elif shown is not None and f == shown + 240:
                e.screenshot(out / "stars.png")
                e.want_frame = True
                f += 1
                hashes.append(hashlib.md5(e.frame[0]).hexdigest()[:12])
            elif shown is not None and f % 300 == 0:
                log["events"].append(dict(f=f, gsp=e.w(GSP), screen=e.b(SCREEN), gmode=e.w(GMODE)))
            if shown is not None and f > shown + 3000:
                e.screenshot(out / "after.png")
                break
            if f > eog + 20000:
                break
        if f % 3600 == 0:
            lowload.breathe()
    # the last 600 frames all alike = the screen froze (the crash's Address Error stays up)
    log["frames"] = f
    log["frozen_tail"] = len(set(hashes[-600:])) == 1 if len(hashes) >= 600 else None
    log["hashes"] = hashes
    (out / "log.json").write_text(json.dumps(log))
    print(json.dumps({k: v for k, v in log.items() if k != "hashes"})[:3000])


def compare(ca, fa):
    c = json.loads((Path(ca) / "log.json").read_text())
    x = json.loads((Path(fa) / "log.json").read_text())
    same_game = c.get("eog", {}).get("ram_md5") == x.get("eog", {}).get("ram_md5")
    hc, hx = c["hashes"], x["hashes"]
    n = min(len(hc), len(hx))
    diff = [i for i in range(n) if hc[i] != hx[i]]
    picks = None
    if "stars_next" in c and "stars_next" in x:
        picks = [(i, c["stars_next"][i], x["stars_next"][i], ~x["stars_next"][i]) for i in range(NSTARS)
                 if c["stars_next"][i] != x["stars_next"][i]]
    pre = x.get("stars_next")
    if pre:
        orig = list(pre)
        for i, _, _, v in picks or []:
            orig[i] = v
        order = sorted(range(NSTARS), key=lambda i: (-orig[i], i))[:3]
    r = dict(control=c["rom"], fix=x["rom"], mode=x["mode"], seed=x["seed"], score=x.get("eog", {}).get("score"),
             gsp=x.get("eog", {}).get("gsp"), same_game=same_game, frames_from_eog=[len(hc), len(hx)],
             differing_frames=len(diff), first_diff=diff[:5], control_frozen=c["frozen_tail"], fix_frozen=x["frozen_tail"],
             fix_picks=[dict(slot=i, side="home" if i < 26 else "away", n=i % 26, score=v) for i, _, _, v in picks or []],
             top3_by_score=[(i, orig[i]) for i in order] if pre else None,
             positive_scores=sum(v > 0 for v in (orig if pre else [])))
    print(json.dumps(r))
    return r


def main():
    a = sys.argv[1:]
    if a[0] == "control":
        control(a[1], a[2])
    elif a[0] == "play":
        play(a[1], a[2], a[3], int(a[4], 0) if len(a) > 4 else 0x2545F491)
    elif a[0] == "compare":
        compare(a[1], a[2])


if __name__ == "__main__":
    main()
