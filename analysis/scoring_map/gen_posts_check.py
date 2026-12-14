"""NOSE4Web's posts count (NHL 94 Genesis, 2026-12-14; its docs/asm/posts68k.asm): each team's shots off a post or the
crossbar, counted at checkgoal's .deflectsf ($14724) for the team of lastplayer ($FFBEDA), not with the clock stopped
(gmode $C2EA bit 0), in a highlight (bit 4) or a shootout (gmode2 $C2FA bit 0; the game tests these bits in the
word's first byte, so bit 0 is the word's $0100); words at $FFE906 (home) / $FFEC6A
(visitors), cleared by StartGame.

What a deflection off the frame does that nothing else does (collide94.asm, checkgoal .deflectsf): with the clock
running Crowdlevel ($B89C) + $12C and CwdExciteLvl ($B8A2) + $28 in the same frame (with a counted shot's own + 100 /
+ 10 when ChkShotStat counts it there), and the puck leaves at a random
speed under $1000 on each axis, its y speed away from the net. That is the test's own sign of a post, apart from the
option's count.

  placed ROM OUT      from a state in play, both goalies moved away: the loose puck is sent at each net across a scan
                      of x (posts) and heights (crossbar); every launch that deflects is run again with lastplayer set
                      to each of the 12 skaters and to no player, with the clock stopped, the highlight bit and the
                      shootout bit set (our own copy of the game, poked). OUT/placed.json
  games ROM GAMES OUT.jsonl [FIRST]
                      computer games (gen_blocks_check's set-up, seeds by game number): every frame the two counts, the
                      crowd sign, the screen, gmode, lastplayer, shotplayer, the puck; each count change against a sign
                      on the same frame and the team that shot; the counts at each game's first frame of play
  report OUT.jsonl ...
"""
import json
import sys
from collections import Counter
from pathlib import Path

import gen_ot_check as G
import lowload
from emu import Emu

OPTPEN, OPTLINE, PERLEN, SEED, GSP, CLOCK, SCREEN = 0xD056, 0xD058, 0xD050, 0xD066, 0xC466, 0xC468, 0xFFF7
CONT1, CONT2 = 0xC328, 0xC32A
BASE, SZ, PUCK, PUCKC = 0xB04A, 0x80, 14, 0xB7AA
GMODE, GMODE2, LASTPLAYER, SHOTPLAYER, SFLAGS2 = 0xC2EA, 0xC2FA, 0xBEDA, 0xBED8, 0xC2EE
CROWD, EXCITE = 0xB89C, 0xB8A2
POSTS = (0xE906, 0xEC6A)


def rec(k):
    return BASE + SZ * k


def s16(v):
    return v - 65536 if v > 32767 else v


def posts(e):
    return [e.w(0xFF0000 | a) for a in POSTS]


def sign(before, e):
    """The crowd sign of a deflection with the clock running: (Crowdlevel, CwdExciteLvl) before the frame."""
    return 290 <= e.w(CROWD) - before[0] <= 300 and 36 <= e.w(EXCITE) - before[1] <= 40


def to_play(rom, seed=0x2545F491, pen=2):
    e = Emu(rom)
    G.to_setup(e, Path(rom).parent)
    e.setw(PERLEN, 0)
    e.setw(OPTPEN, pen)
    e.setw(OPTLINE, 1)
    if not G.into_play(e):
        return None
    e.setl(SEED, seed)
    return e


def launch(e, state, net, dx, z, pokes=(), zvel=0):
    """The puck sent at net 12 / 13 from 10 in front, dx from its middle, height z; -> (crowd sign, counts' change,
    y speed after away from the net, frames)."""
    e.unserialize(state)
    for g in range(12):                                    # the goalies out of the way
        if e.b(rec(g) + 0x35) == 0:
            e.setw(rec(g), 150)
            e.setw(rec(g) + 0x1C, 150)
    nx, ny = s16(e.w(rec(net))), s16(e.w(rec(net) + 0x14))
    way = 1 if ny > 0 else -1
    p = rec(PUCK)
    e.setw(PUCKC, 0xFFFF)
    x = int(round((nx + dx) * 65536))
    y = (ny - way * 10) * 65536
    for a, v in ((0x00, x), (0x1C, x), (0x14, y), (0x20, y), (0x18, int(z * 65536)), (0x24, int(z * 65536))):
        e.setl(p + a, v & 0xFFFFFFFF)
    e.setw(p + 0x28, 0)
    e.setw(p + 0x2A, (way * 0x2000) & 0xFFFF)
    e.setw(p + 0x2C, zvel & 0xFFFF)
    for a, v in pokes:
        e.setw(a, v)
    c0 = posts(e)
    seen, away = False, None
    for f in range(16):
        for a, v in pokes:
            if a in (GMODE, GMODE2):
                e.setw(a, e.w(a) | v)
        before = (e.w(CROWD), e.w(EXCITE))
        e.run(1)
        if sign(before, e):
            seen = True
        vy = s16(e.w(p + 0x2A))
        if away is None and vy * way < 0:
            away = f
    c1 = posts(e)
    return seen, [c1[0] - c0[0], c1[1] - c0[1]], away


def placed(rom, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = to_play(rom)
    for _ in range(600):                                   # some seconds into live play
        e.run(1)
    while e.b(SCREEN) != 0 or e.w(GMODE) & 0x100:
        e.run(1)
    state = e.serialize()
    rows, c = [], Counter()
    hits = []
    # posts: along the ice and at heights under the bar, x across both posts; the crossbar: in the middle, heights and
    # upward speeds round 13 (the branch needs the puck at height 13 exactly on the frame it meets the net)
    plan = [(net, i / 4, z, 0) for net in (12, 13) for z in (0, 4, 8, 11) for i in range(-100, 101)]
    plan += [(net, dx, 11 + k / 8, zv) for net in (12, 13) for dx in (-9, 0, 9) for k in range(0, 33) for zv in (0, 300, 600, 900)]
    for net, dx, z, zv in plan:
            if True:
                seen, d, away = launch(e, state, net, dx, z, zvel=zv)
                rows.append(dict(net=net, z=z, dx=dx, zv=zv, sign=seen, d=d, away=away))
                c["launches"] += 1
                if seen:
                    c["deflections (crowd sign)"] += 1
                    c["  counted once"] += sum(d) == 1
                    hits.append((net, dx, z, zv))
                elif sum(d):
                    c["counted without the sign"] += 1
    c["of them in the middle of the net (the crossbar's branch)"] = sum(1 for h in hits if abs(h[1]) <= 9)
    # the deflecting launches again, by who touched the puck last and by the game's mode
    bar = [h for h in hits if abs(h[1]) <= 9]
    post = [h for h in hits if abs(h[1]) > 9]
    pick = post[:: max(1, len(post) // 16)] + bar[:: max(1, len(bar) // 8)]
    c["launches run again: off a post"] = sum(1 for h in pick if abs(h[1]) > 9)
    c["launches run again: off the crossbar"] = sum(1 for h in pick if abs(h[1]) <= 9)
    for net, dx, z, zv in pick:
        for lp in range(12):
            seen, d, _ = launch(e, state, net, dx, z, pokes=((LASTPLAYER, lp),), zvel=zv)
            want = [1, 0] if lp < 6 else [0, 1]
            c["lastplayer 0-11: launches"] += 1
            c["  the right team"] += d == want
            c["  wrong"] += d != want
        for lp in (12, 13, 14, 15, 0xFFFF):
            seen, d, _ = launch(e, state, net, dx, z, pokes=((LASTPLAYER, lp),), zvel=zv)
            c["lastplayer not a skater: launches"] += 1
            c["  counted"] += sum(d) != 0
        for name, pk in (("clock stopped (gmode bit 0)", (GMODE, 0x100)), ("highlight (gmode bit 4)", (GMODE, 0x1000)),
                         ("shootout (gmode2 bit 0)", (GMODE2, 0x100))):
            seen, d, away = launch(e, state, net, dx, z, pokes=(pk,), zvel=zv)
            c[name + ": launches"] += 1
            c["  " + name + ": counted"] += sum(d) != 0
            c["  " + name + ": the puck came back off the frame"] += away is not None
    (out / "placed.json").write_text(json.dumps(dict(rows=rows, counts=c)))
    for k, v in c.items():
        print(f"{k}: {v}")
    by = Counter((r["net"], "crossbar" if abs(r["dx"]) <= 9 else "post") for r in rows if r["sign"])
    print("deflections by net and kind:", dict(sorted(by.items())))
    xs = sorted({abs(r["dx"]) for r in rows if r["sign"] and abs(r["dx"]) > 9})
    print("posts: |dx| of the deflecting launches:", xs)
    print("crossbar: (height, upward speed) of the deflecting launches:", sorted({(r["z"], r["zv"]) for r in rows if r["sign"] and abs(r["dx"]) <= 9})[:20])


def game(rom, n):
    e = to_play(rom, (0x2545F491 * (n + 1)) & 0xFFFFFFFF or 1)
    if e is None:
        return {"game": n, "error": "never reached play"}
    start = posts(e)
    ev, c = [], Counter()
    prev = posts(e)
    shot_team, prev_shot = None, False
    frame, still, last = 0, 0, None
    stall, lastc = 0, None
    while e.w(GSP) < 3 and frame < 60 * 60 * 40:
        if frame % 60 == 0:                                # the computer on both teams; START when the clock stalls
            e.setw(CONT1, 0)
            e.setw(CONT2, 0)
            for k in range(12):
                e.setb(rec(k) + 0x62, e.b(rec(k) + 0x62) & ~8)
            cl = e.w(CLOCK)
            stall = stall + 1 if cl == lastc else 0
            lastc = cl
        before = (e.w(CROWD), e.w(EXCITE))
        gm, gm2, scr = e.w(GMODE), e.w(GMODE2), e.b(SCREEN)
        lp, sp = e.w(LASTPLAYER), e.w(SHOTPLAYER)
        e.run(1, hold=["START"] if stall >= 8 and frame % 60 < 2 else [])
        frame += 1
        now = posts(e)
        shot = bool(e.b(SFLAGS2) & 0x10)
        if shot and not prev_shot:
            shot_team = None if e.w(SHOTPLAYER) > 11 else e.w(SHOTPLAYER) // 6
            c["shots"] += 1
        prev_shot = shot
        p = rec(PUCK)
        near = any(abs(s16(e.w(p)) - s16(e.w(rec(k)))) <= 22 and abs(s16(e.w(p + 0x14)) - s16(e.w(rec(k) + 0x14))) <= 12 for k in (12, 13))
        dc, de = e.w(CROWD) - before[0], e.w(EXCITE) - before[1]
        # in play the deflection's ChkShotStat can add a counted shot's own crowd (+100 / +10) on the same frame; a goal
        # is about +700 and leaves the puck still
        vy, py = s16(e.w(p + 0x2A)), s16(e.w(p + 0x14))
        sg = near and 290 <= dc <= 410 and 36 <= de <= 50 and vy * py < 0 and abs(vy) < 0x1000
        d = [now[0] - prev[0], now[1] - prev[1]]
        if sg or d != [0, 0] or (near and dc >= 200):
            ev.append(dict(f=frame, sign=sg, d=d, dc=dc, de=de, near=near, crowd=before[0], excite=before[1], v=[s16(e.w(p + 0x28)), s16(e.w(p + 0x2A)), s16(e.w(p + 0x2C))], pos=[s16(e.w(p)), s16(e.w(p + 0x14))], gmode=gm, gmode2=gm2, screen=scr, last=lp, shotplayer=sp, shot_team=shot_team,
                           z=s16(e.w(p + 0x18)), period=e.w(GSP), clock=e.w(CLOCK)))
        prev = now
        if frame % 2000 == 0:
            lowload.breathe()
    return dict(game=n, start=start, end=posts(e), frames=frame, events=ev, shots=c["shots"])


def games(rom, count, out, first=0):
    lowload.gentle()
    done = {json.loads(l)["game"] for l in open(out)} if Path(out).exists() else set()
    for n in range(first, first + count):
        if n in done:
            continue
        r = game(rom, n)
        with open(out, "a") as fh:
            fh.write(json.dumps(r) + "\n")
        print(f"game {n}: posts {r.get('end')}, {len(r.get('events', []))} events", flush=True)


def report(paths):
    c = Counter()
    for path in paths:
        for l in open(path):
            g = json.loads(l)
            if "error" in g:
                c["games that never started"] += 1
                continue
            c["games"] += 1
            c["games starting with both counts 0"] += g["start"] == [0, 0]
            tot = [0, 0]
            for x in g["events"]:
                n = sum(x["d"])
                live = x["screen"] == 0 and not x["gmode"] & 0x1100 and not x["gmode2"] & 0x100
                if x["sign"]:
                    c["deflections off the frame, clock running (crowd sign)"] += 1
                    c["  counted once"] += n == 1
                    c["  not counted"] += n == 0
                    if n == 1:
                        t = x["d"].index(1)
                        tot[t] += 1
                        c["  counted for the team of lastplayer"] += x["last"] <= 11 and x["last"] // 6 == t
                        if x["shot_team"] is not None:
                            c["  a shot in the game's shot record before it"] += 1
                            c["    counted for the team that shot"] += x["shot_team"] == t
                        c["  at height 13 (the crossbar)"] += x["z"] == 13
                    if not live:
                        c["  outside live play"] += 1
                elif n:
                    c["count changes without the sign"] += 1
                    c["  of them outside live play"] += not live
            c["games whose final counts equal the counted deflections"] += tot == [g["end"][0] - g["start"][0], g["end"][1] - g["start"][1]]
            c["posts, home"] += g["end"][0]
            c["posts, visitors"] += g["end"][1]
            c["shots"] += g["shots"]
    for k, v in c.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    if sys.argv[1] == "placed":
        placed(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "games":
        games(sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 0)
    else:
        report(sys.argv[2:])
