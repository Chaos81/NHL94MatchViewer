"""The Stanley Cup a player skates with after the final game (NHL '94 Genesis, 2026-12-15, for NOSE4Web: a redrawn Cup
for SPAstanley, frames 217-224 (SPFcup), drawn in play like any skater frame). NOSE4Web's trial builds change only the
Cup's sprite tiles (tiles 2134-2215 at $5DE84 + 32 x tile, not 2209, which goalie frames share) plus a backup block.

  control TRIAL ORIGINAL OUT.bin   the trial with the original's bytes put back over the sprite tiles that changed
                                   ($6E944-$6F357), the checksum word made right: a control that runs exactly as the
                                   trial (the retail trial also drops the power-on checksum test, which changes the
                                   timing from power-on: retail itself can't be played in step)
  play ROM OUT home|away [spin]    from power-on, Game Setup, New Playoffs (single games), into play with both pads
                                   off; with 4 s of period 3 left gamelevel 3 and bosgames 7 (the final: clockcont's
                                   Stanley Cup path, the winning team's first skater given astanley); periods 1-2 run
                                   with the clock kept at 3 s, period 3 at 40 s, the chosen side made to lead with 4 s
                                   left. Every frame's screen hashed; each skater's sprite frame logged while one is
                                   217-224; every 4th such frame's screen kept. spin: once the Cup skater skates, his
                                   target (temp3 / temp4) moved round him every 48 frames, 16 directions, so he faces
                                   all eight ways. 900 frames after the game ends, START and C in turn every 120 frames (the
                                   Cup skate waits for a button; the stars, the Cup screen, the splash) and a picture
                                   every 60 frames, 9000 frames on.
  play ROM OUT team1 real             no RAM set for the final: New Playoffs' single games played through (each game as
                                   above, Team 1's side made to win; after each game the same presses) until the
                                   final, gamelevel 3, ends
  compare CONTROL_OUT TRIAL_OUT BEFORE.png AFTER.png OUT
                                   the two runs frame by frame: which frames differ, whether any differs without a Cup
                                   frame on the ice; the differing pixels of the kept screens (the Cup's), the Cup
                                   skater cut out of both and set beside NOSE4Web's before / after pictures by frame
                                   number; the change's shape (pixels where before and after differ) against the
                                   in-game change, frame by frame, mirrored or not.
One emulator a process."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gen_ot_check as G
import gen_round2_check as R
import lowload
from emu import Emu

BASE, SZ, FRAME, FACE, PFLAGS = 0xB04A, 0x80, 0x06, 0x55, 0x62
T3, T4 = 0x44, 0x46
GAMELEVEL, BOSGAMES, GMODE, HM, AW, CONT1, CONT2 = 0xCEEC, 0xCEEA, 0xC2EA, 0xC6DA, 0xCA3E, 0xC328, 0xC32A
TILES = (0x6E944, 0x6F358)
CUP = range(217, 225)


def control(trial, orig, out):
    t, o = bytearray(Path(trial).read_bytes()), Path(orig).read_bytes()
    n = sum(t[i] != o[i] for i in range(*TILES))
    t[TILES[0]:TILES[1]] = o[TILES[0]:TILES[1]]
    s = sum(int.from_bytes(t[i:i + 2], "big") for i in range(0x200, len(t) - 1, 2)) & 0xFFFF
    t[0x18E:0x190] = s.to_bytes(2, "big")
    Path(out).write_bytes(t)
    print(f"{Path(out).name}: {n} tile bytes put back, checksum ${s:04X}")


def frame_img(e):
    data, w, h, pitch = e.frame
    if getattr(e, "pixfmt", 0) == 2:
        img = Image.frombuffer("RGB", (w, h), data, "raw", "BGR;16", pitch, 1)
    else:
        img = Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", pitch, 1).convert("RGB")
    return np.array(img)


def play(rom, out, side, spin=False, real=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    e = Emu(rom)
    G.to_setup(e, out)
    e.run(120)
    e.setw(R.PERLEN, 0)
    R.to_mode(e, 2)
    team1 = e.w(R.TEAM1)
    e.want_frame = True
    hashes, cuplog, kept, kept_f, events = [], [], [], [], []
    f, started, eog, last_gsp, spun, k_cup = 0, False, None, None, 0, None

    def step(hold=()):
        nonlocal f
        e.run(1, hold=hold)
        hashes.append(hashlib.md5(e.frame[0]).hexdigest()[:12])
        f += 1
    for _ in range(80):                                  # into play, as G.into_play, every frame hashed
        if e.b(G.SCREEN) == 0:
            c = e.w(G.CLOCK)
            for _ in range(60):
                step()
            if e.b(G.SCREEN) == 0 and e.w(G.CLOCK) != c:
                break
        for _ in range(4):
            step(["START"])
        for _ in range(60):
            step()
    poked, armed, game, eog_seen, level0 = None, False, 1, {}, e.w(GAMELEVEL)
    events.append(dict(f=f, what="play", teams=[e.w(R.HOMETEAM), e.w(R.VISTEAM)]))
    while f < int(os.environ.get('NHL94_CUP_FRAMES', 200000)):
        if eog is None:
            e.setw(CONT1, 0)
            e.setw(CONT2, 0)
            for k in range(12):
                e.setb(BASE + SZ * k + PFLAGS, e.b(BASE + SZ * k + PFLAGS) & ~8)
            g, c = e.w(G.GSP), e.w(G.CLOCK)
            if g != last_gsp:
                events.append(dict(f=f, what=f"gsp {g}"))
                last_gsp = g
            if e.b(G.SCREEN) == 0:
                if g < 2 and c > 3:
                    e.setw(G.CLOCK, 3)
                elif g == 2 and c > 40:
                    e.setw(G.CLOCK, 40)
                if g == 2 and c >= 10:
                    armed = True
                if g == 2 and c <= 4 and armed:
                    home = side == "home" if side != "team1" else e.w(R.HOMETEAM) == team1
                    me, them = (HM, AW) if home else (AW, HM)
                    if e.w(me) <= e.w(them):
                        e.setw(me, e.w(them) + 1)
                    if poked is None:
                        poked = (e.w(GAMELEVEL), e.w(BOSGAMES))
                        events.append(dict(f=f, what="final set", was=poked))
                    if not real:
                        e.setw(GAMELEVEL, 3)
                        e.setw(BOSGAMES, 7)
            if e.w(GMODE) & 0x4000 and game not in eog_seen:                   # bset #gmeog on the byte at $C2EA: bit 14 of the word
                eog = f if (not real or level0 == 3) else None
                eog_seen[game] = f
                events.append(dict(f=f, what="end of game", game=game, score=[e.w(HM), e.w(AW)], gamelevel=e.w(GAMELEVEL),
                                   bosgames=e.w(BOSGAMES)))
        if eog is None and f % 5000 == 0:
            events.append(dict(f=f, what="probe", gsp=e.w(G.GSP), clock=e.w(G.CLOCK), screen=e.b(G.SCREEN),
                               gmode=e.w(GMODE)))
            Image.fromarray(frame_img(e)).save(out / f"probe_{f:06d}.png")
        if real and eog is None and game in eog_seen and e.b(G.SCREEN) == 0 and not e.w(GMODE) & 0x4000 \
                and e.w(G.GSP) == 0 and f - eog_seen[game] > 1200:
            game += 1
            poked, armed = None, False
            level0 = e.w(GAMELEVEL)
            events.append(dict(f=f, what=f"game {game}", gamelevel=e.w(GAMELEVEL), bosgames=e.w(BOSGAMES),
                               teams=[e.w(R.HOMETEAM), e.w(R.VISTEAM)]))
        hold = []
        if eog is None and real and game in eog_seen:            # as gen_round2_check.play_games: START only
            hold = ["START"] if (e.b(G.SCREEN) != 0 and f % 90 < 4) or (f - eog_seen[game] > 900 and f % 120 < 4) else []
        elif eog is None:
            hold = ["START"] if e.b(G.SCREEN) != 0 and f % 90 < 4 else []
        elif f - eog > 900:
            hold = (["START"] if (f - eog) % 240 < 4 else ["C"] if (f - eog) % 240 in range(120, 124) and not real else [])
            if (f - eog) % 60 == 0:
                Image.fromarray(frame_img(e)).save(out / f"after_{f - eog:05d}.png")
            if f - eog > 9000:
                break
        step(hold)
        on = [(k, e.w(BASE + SZ * k + FRAME), e.b(BASE + SZ * k + FACE)) for k in range(12)
              if e.w(BASE + SZ * k + FRAME) in CUP]
        if on:
            k_cup = on[0][0]
            cuplog.append(dict(f=f, recs=on, x=e.sw(BASE + SZ * k_cup), y=e.sw(BASE + SZ * k_cup + 0x14)))
            if len(cuplog) % 4 == 1 and len(kept) < 700:
                im = frame_img(e)
                pad = np.zeros((240, 320, 3), np.uint8)
                pad[:im.shape[0], :im.shape[1]] = im
                kept.append(pad)
                kept_f.append(f)
            if spin and len(cuplog) > 30 and len(cuplog) % 48 == 0:
                a = 2 * np.pi * (spun % 16) / 16
                x, y = e.sw(BASE + SZ * k_cup), e.sw(BASE + SZ * k_cup + 0x14)
                e.setw(BASE + SZ * k_cup + T3, int(x + 60 * np.cos(a)))
                e.setw(BASE + SZ * k_cup + T4, int(y + 60 * np.sin(a)))
                spun += 1
        if f % 3600 == 0:
            lowload.breathe()
    frames = sorted({r[1] for c in cuplog for r in c["recs"]})
    faces = sorted({(r[1], r[2]) for c in cuplog for r in c["recs"]})
    events.append(dict(f=f, what="stop", cup_frames=frames, frame_facing=faces,
                       cup_records=sorted({r[0] for c in cuplog for r in c["recs"]})))
    print(Path(rom).name, side, "spin" if spin else "", json.dumps(events[-2:]), flush=True)
    (out / "log.json").write_text(json.dumps(dict(events=events, cuplog=cuplog, hashes=hashes, kept_f=kept_f)))
    np.savez_compressed(out / "kept.npz", pics=np.stack(kept) if kept else np.zeros((0, 1, 1, 3), np.uint8))


def cells(png):
    a = np.array(Image.open(png).convert("RGBA"))
    w = a.shape[1] // 8
    return [a[:, i * w:(i + 1) * w] for i in range(8)]


def compare(ca, ta, before, after, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    A, B = json.loads((Path(ca) / "log.json").read_text()), json.loads((Path(ta) / "log.json").read_text())
    ha, hb = A["hashes"], B["hashes"]
    cupf = {c["f"] for c in A["cuplog"]}
    diff = [i + 1 for i, (x, y) in enumerate(zip(ha, hb)) if x != y]
    stray = [f for f in diff if f not in cupf and f - 1 not in cupf]   # the screen shown is a frame behind
    print(f"frames {len(ha)} / {len(hb)}; differing {len(diff)}; Cup frames on the ice {len(cupf)}; "
          f"differing without a Cup frame on the ice (or the frame before): {len(stray)} {stray[:20]}")
    print("events same:", [x["what"] for x in A["events"]] == [x["what"] for x in B["events"]],
          "| control:", A["events"][-2:], "| trial cup frames / facing:", B["events"][-1]["frame_facing"])
    pa, pb = np.load(Path(ca) / "kept.npz")["pics"], np.load(Path(ta) / "kept.npz")["pics"]
    byf = {c["f"]: c for c in B["cuplog"]}
    held = lambda f: f in byf and f - 1 in byf and f - 2 in byf and len({byf[g]["recs"][0][1] for g in (f, f - 1, f - 2)}) == 1  # noqa: E731
    bef, aft = cells(before), cells(after)
    shown, rows = {}, []
    for i, f in enumerate(B["kept_f"]):
        m = (pa[i] != pb[i]).any(-1)
        if not m.any() or not held(f) or len(byf[f]["recs"]) != 1:
            continue
        fr = byf[f]["recs"][0][1]
        ys, xs = np.nonzero(m)
        if fr not in shown or m.sum() > shown[fr][0]:
            shown[fr] = (int(m.sum()), i, f, ys.min(), ys.max(), xs.min(), xs.max())
    Z = 4
    sheet = Image.new("RGB", (8 * 4 * 36 * Z // 2 + 40, 8 * 56 * Z // 2 + 20), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((2, 2), "frame: NOSE4Web before | after  ||  in game: control | trial (cut round the changed pixels)",
           fill=(0, 0, 0))
    res = {}
    for j, fr in enumerate(CUP):
        y0 = 16 + j * 56 * Z // 2
        d.text((2, y0 + 20), str(fr), fill=(0, 0, 0))
        for k, c in enumerate((bef[fr - 217], aft[fr - 217])):
            im = Image.fromarray(c).convert("RGB").resize((36 * Z // 2, 50 * Z // 2), Image.NEAREST)
            sheet.paste(im, (30 + k * (36 * Z // 2 + 4), y0))
        ref = (bef[fr - 217] != aft[fr - 217]).any(-1)
        if fr not in shown:
            res[fr] = "not seen in game"
            continue
        n, i, f, y_0, y_1, x_0, x_1 = shown[fr]
        cy, cx = (y_0 + y_1) // 2, (x_0 + x_1) // 2
        win = (slice(max(0, cy - 25), cy + 25), slice(max(0, cx - 18), cx + 18))
        for k, p in enumerate((pa[i], pb[i])):
            im = Image.fromarray(p[win]).resize((36 * Z // 2, 50 * Z // 2), Image.NEAREST)
            sheet.paste(im, (30 + (k + 2) * (36 * Z // 2 + 4) + 20, y0))
        game = (pa[i] != pb[i]).any(-1)[y_0:y_1 + 1, x_0:x_1 + 1]
        ry, rx = np.nonzero(ref)
        refc = ref[ry.min():ry.max() + 1, rx.min():rx.max() + 1] if ry.size else ref
        same = {}
        for name, g in (("as drawn", game), ("mirrored", game[:, ::-1])):
            same[name] = bool(g.shape == refc.shape and (g == refc).all())
        res[fr] = dict(game_px=n, ref_px=int(ref.sum()), game_box=list(game.shape), ref_box=list(refc.shape),
                       shape_same=same, facing=byf[f]["recs"][0][2], at_frame=f)
    sheet.save(out / "cup_sheet.png")
    for fr in CUP:
        print(fr, res[fr])
    (out / "compare.json").write_text(json.dumps(dict(differ=len(diff), stray=stray, frames=res), default=int))


if __name__ == "__main__":
    mode, a = sys.argv[1], sys.argv[2:]
    if mode == "control":
        control(*a)
    elif mode == "play":
        play(a[0], a[1], a[2], "spin" in a[3:], "real" in a[3:])
    elif mode == "compare":
        compare(*a)
