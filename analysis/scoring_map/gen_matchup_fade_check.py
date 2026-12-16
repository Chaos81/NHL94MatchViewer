"""NOSE4Web's two Genesis visual fixes (2026-12-15; flaws found by Abdul Ahmad's NHL94Genesis project, its matchupsync
and fadehold mods; NOSE4Web's own code): nhl94_matchup_fade (both), nhl94_matchup, nhl94_fade, CDL12_matchup_fade.

1. The matchup pictures: DrawMatchupBitmap's jsr dobitmap ($FD1B0) calls new code that blanks the side's 6 x 6 box,
   sends the tiles, waits for the vblank and writes the map and the colours in it (CopyPaletteToCRAM).
2. The face-off fade-in: puckfaceoff2's move.w #$18,(palcount) at .time $FC56 / .restorestate $FCCE call new code that
   runs checkwindow until Vpos / Hpos ($FFBD18 / $FFBD1C) stop changing (64 times at most), then palcount $20.

  matchup ROM OUT [FRAMES [TITLE_STATE]]   from power-on (or a title.state another run saved: the same rolls) to the matchup screen (START on the title), every frame for FRAMES
        (default 3200: every page and round again), then START into the game. Each frame's two picture boxes (48 x 48
        at x 16 / 256, y 120) are kept; settled pictures are runs of 20 frames unchanged; each frame between two settled
        pictures is blank (one colour), the old picture, the new one or wrong (anything else: other colours, half
        loaded; crops saved). Also each settled page's whole screen (the ratings, names and marks to compare), the first
        draw's frames (hashes) and the frames to the game's first play.
  cycle ROM OUT EVERY PRESSES [A|C]   the pages turned by hand, a press every EVERY frames: wrong / blank frames, then
        into the game
  leave ROM OUT AT ...   START pressed AT frames into the matchup screen: the game starts?
  first ROM OUT   the matchup screen's first fade-in from power-on: brightness, palcount, colour RAM lit words
  base ROM OUT   a live state from the ROM's own power-on (OUT/base.state)
  fade ROM OUT BASE CASES [--lines]   face-offs from a live state (BASE): CASES of goal, oop, hold, whistle, icing,
        offside, penalty, period (the clock at 2 s, START at the intermission screens); from the face-off's blackout to
        the drop, each shown frame against the settled scene (same_scene: a dimmed copy, colour for colour); the
        camera's moves while shown, the frames from the first shown to full, to the drop, the clock's first tick
  compare OUT_A OUT_B   two matchup runs: wrong and blank frames per change, settled pages identical, first draw"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

BOXES = ((16, 120, 64, 168), (256, 120, 304, 168))
STILL = 20


def h(b):
    return hashlib.md5(b).hexdigest()[:12]


def matchup(rom, out, frames=3200, base=None):
    import menu_shots as M
    from goal_frames import grab
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = M.emulator(rom)
    if base:                                   # a state saved on retail at the title (the same hot / cold rolls)
        e.run(60)
        e.unserialize(Path(base).read_bytes())
    else:
        M.play(e, "w900 START w120 START w120 w60", out)
        (out / "title.state").write_bytes(e.serialize())
    e.run(4, hold=["START"])
    crops, full = [], []
    for f in range(frames):
        e.want_frame = True
        e.run(1)
        e.want_frame = False
        img = grab(e)
        cs = [img.crop(b).tobytes() for b in BOXES]
        crops.append(cs)
        fh = h(img.tobytes())
        full.append(fh)
        # keep the frames we may need to look at: every frame's boxes only in memory; the whole screen on disk when it
        # changes and the boxes changed (cheap enough: about 2 x 7 KB a frame)
        if f == 0 or full[-1] != full[-2]:
            img.save(out / f"f_{f:04d}.png")
    # into the game: START until play (screen $FFF7 = 0 and the clock running)
    to_play = None
    for k in range(60):
        e.run(4, hold=["START"])
        e.run(56)
        if e.b(0xFFF7) == 0:
            c = e.w(0xC468)
            e.run(60)
            if e.b(0xFFF7) == 0 and e.w(0xC468) != c:
                to_play = (k + 1) * 60 + 60
                break
    e.screenshot(str(out / "in_play.png"))
    # settled runs and the frames between them, per box
    report = []
    for bi in range(2):
        seq = [c[bi] for c in crops]
        runs, s = [], 0
        for f in range(1, len(seq) + 1):
            if f == len(seq) or seq[f] != seq[s]:
                if f - s >= STILL:
                    runs.append((s, f - 1))
                s = f
        for (a0, a1), (b0, b1) in zip(runs, runs[1:]):
            old, new = seq[a1], seq[b0]
            if old == new:
                continue
            kinds = []
            for f in range(a1 + 1, b0):
                c = seq[f]
                if c == old:
                    kinds.append("o")
                elif c == new:
                    kinds.append("n")
                elif len(set(c[i:i + 3] for i in range(0, len(c), 3))) == 1:
                    kinds.append("b")
                else:
                    kinds.append("w")
                    from PIL import Image
                    Image.frombytes("RGB", (48, 48), c).resize((192, 192), 0).save(out / f"wrong_box{bi}_{f:04d}.png")
            report.append(dict(box=bi, settled_end=a1, next_settled=b0, frames=b0 - a1 - 1, kinds="".join(kinds),
                               wrong=kinds.count("w"), blank=kinds.count("b"), old=h(old), new=h(new)))
    log = dict(rom=Path(rom).name, frames=frames, to_play=to_play, changes=report, full=full)
    (out / "matchup.json").write_text(json.dumps(log))
    for r in report:
        print({k: v for k, v in r.items() if k not in ("old", "new")})
    print("to play:", to_play)


def compare(a, b):
    A = json.loads((Path(a) / "matchup.json").read_text())
    B = json.loads((Path(b) / "matchup.json").read_text())
    for n, L in (("A", A), ("B", B)):
        ch = L["changes"]
        print(n, L["rom"], "changes", len(ch), "wrong frames", sum(c["wrong"] for c in ch),
              "blank frames", sum(c["blank"] for c in ch), "to play", L["to_play"])
    # the settled pictures in order, per box: the same pictures?
    for bi in range(2):
        sa = [(c["old"], c["new"]) for c in A["changes"] if c["box"] == bi]
        sb = [(c["old"], c["new"]) for c in B["changes"] if c["box"] == bi]
        print("box", bi, "same pictures in the same order:", sa == sb, len(sa), len(sb))
    # the first draw: frames identical until the first difference
    d = next((i for i, (x, y) in enumerate(zip(A["full"], B["full"])) if x != y), None)
    print("whole screens identical up to frame", d)


def classify(seq, still):
    """Settled runs (still frames unchanged) and each frame between two: o old, n new, b blank, w wrong."""
    runs, s = [], 0
    for f in range(1, len(seq) + 1):
        if f == len(seq) or seq[f] != seq[s]:
            if f - s >= still:
                runs.append((s, f - 1))
            s = f
    out = []
    for (a0, a1), (b0, b1) in zip(runs, runs[1:]):
        old, new = seq[a1], seq[b0]
        if old == new:
            continue
        kinds = ""
        for f in range(a1 + 1, b0):
            c = seq[f]
            kinds += ("o" if c == old else "n" if c == new else
                      "b" if len(set(c[i:i + 3] for i in range(0, len(c), 3))) == 1 else "w")
        out.append((a1, kinds))
    return out


def into_play(e):
    for k in range(60):
        e.run(4, hold=["START"])
        e.run(56)
        if e.b(0xFFF7) == 0:
            c = e.w(0xC468)
            e.run(60)
            if e.b(0xFFF7) == 0 and e.w(0xC468) != c:
                return (k + 1) * 60 + 60
    return None


def cycle(rom, out, every=30, presses=30, button="C"):
    """The matchup pages turned by hand: button every `every` frames, `presses` times, from the first players' page;
    every frame's boxes classified as in matchup (settled: every // 2 frames unchanged); then START into the game."""
    import menu_shots as M
    from goal_frames import grab
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = M.emulator(rom)
    M.play(e, "w900 START w120 START w120 w60", out)
    e.run(4, hold=["START"])
    e.run(400)
    crops = []
    for f in range(every * presses + 120):
        e.want_frame = True
        e.run(1, hold=[button] if f % every < 3 and f < every * presses else [])
        e.want_frame = False
        img = grab(e)
        crops.append([img.crop(b).tobytes() for b in BOXES])
    res = {}
    for bi in range(2):
        ch = classify([c[bi] for c in crops], max(4, every // 2))
        res[bi] = dict(changes=len(ch), wrong=sum(k.count("w") for _, k in ch), blank=sum(k.count("b") for _, k in ch),
                       kinds=" ".join(k or "-" for _, k in ch))
    res["to_play"] = into_play(e)
    print(json.dumps(dict(rom=Path(rom).name, every=every, button=button, **{str(k): v for k, v in res.items()})))


def leave(rom, out, at):
    """START pressed `at` frames after the matchup screen opens (the screen's frames counted from START on the title):
    does the game start, and how soon."""
    import menu_shots as M
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = M.emulator(rom)
    M.play(e, "w900 START w120 START w120 w60", out)
    e.run(4, hold=["START"])
    e.run(at)
    print(json.dumps(dict(rom=Path(rom).name, at=at, to_play=into_play(e))))


# ---------------------------------------------------------------- 2. the face-off fade-in

PENBUF, GMODE, PUCKC, CLOCK, GSP = 0xC3A4, 0xC2EA, 0xB7AA, 0xC468, 0xC466
CODES = dict(oop=0x06, hold=0x08, whistle=0x0A, icing=0x0C, offside=0x10, penalty=0x18)


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def rec(k):
    return 0xB04A + 0x80 * k


TOL = 0.03      # the same scene: dimming merges colours and the players move, about 2% of pixels within the fade


def same_scene(g, f):
    """f a dimmed copy of g: each colour of g maps to one colour of f. The share of pixels off their colour's most
    common match (0: the same scene at another brightness)."""
    from collections import Counter, defaultdict
    gp, fp = g.tobytes(), f.tobytes()
    maps = defaultdict(Counter)
    for i in range(0, len(gp), 3):
        maps[gp[i:i + 3]][fp[i:i + 3]] += 1
    off = sum(sum(c.values()) - c.most_common(1)[0][1] for c in maps.values())
    return off / (len(gp) // 3)


def shifted_scene(g, f, rows=12):
    """same_scene with g moved up or down by up to `rows` rows (the camera's slide), on the rows both share: the best."""
    w, h = g.size
    best = (same_scene(g, f), 0)
    for d in range(-rows, rows + 1):
        if d == 0:
            continue
        a = g.crop((0, max(0, d), w, h + min(0, d)))
        b = f.crop((0, max(0, -d), w, h - max(0, d)))
        best = min(best, (same_scene(a, b), d))
    return best


def trigger(e, case):
    """Start the stoppage: a PenBuf entry for a home forward with the puck (as faceoff_fix_test), a goal (the puck put
    into the net, everyone away), or the period's end (the clock at 2 s)."""
    k = 3
    if case in CODES:
        e.setw(PUCKC, k)
        e.run(2)
        e.setw(PENBUF, CODES[case] << 8 | k)
        e.setw(PENBUF + 2, 0)
        e.setw(GMODE, e.w(GMODE) & ~0x0D00)
    elif case == "goal":
        up = e.w(GSP) in (0, 2)
        gy = 268 if up else -268
        for f in range(40):
            for o in range(12):
                if o != 6:
                    e.setw(rec(o), (120 if o < 6 else -120) & 0xFFFF)
                    e.setw(rec(o) + 0x14, 0)
            e.setw(rec(6), 100)
            e.setw(rec(6) + 0x14, (gy - 40 if up else gy + 40) & 0xFFFF)
            if f == 0:
                e.setw(PUCKC, 0xFFFF)
                e.setw(rec(14), 0)
                e.setw(rec(14) + 0x14, (gy - 30 if up else gy + 30) & 0xFFFF)
                for off in (0x18, 0x28, 0x2C):
                    e.setw(rec(14) + off, 0)
                e.setw(rec(14) + 0x2A, (3 * 4096 if up else -3 * 4096) & 0xFFFF)
            e.run(1)
            if e.w(CLOCK) == 0 or e.w(0xC6DA) or e.w(0xCA3E):
                break
    elif case == "period":
        e.setw(CLOCK, 2)


def make_base(rom, out):
    """A live state for ROMs whose rosters moved (a state from another layout crashes): power-on, START into play, 600
    frames of play (computer against computer)."""
    import menu_shots as M
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = M.emulator(rom)
    M.play(e, "w900 START w120 START w120 w60", out)
    print("into play after", into_play(e))
    e.run(600)
    (out / "base.state").write_bytes(e.serialize())


def fade(rom, out, base, case, lines=False, ring=500):
    """One stoppage from the base state to 150 frames after the drop: the frames from the last blackout on, the
    brightness, the camera (Vpos $BD18, Hpos $BD1C), the sound; each shown frame tested against the settled scene."""
    import ctypes as C
    from emu import Emu, AUDIO_BATCH_CB
    from goal_frames import grab
    from PIL import ImageStat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.run(60)
    e.unserialize(Path(base).read_bytes())
    if lines:
        e.setw(0xD058, 0)                       # OptLine: line changes on (the box at the faceoff)
    audio = bytearray()
    cb = AUDIO_BATCH_CB(lambda d, n: (audio.extend(C.string_at(d, 4 * n)), n)[1])
    e._audio_keep = cb
    e.lib.retro_set_audio_sample_batch(cb)
    gsp0 = e.w(GSP)
    trigger(e, case)
    frames, info, hidden, drop = [], [], False, None
    for f in range(4000):
        a0 = len(audio)
        e.want_frame = True
        brk = (case == "period" and e.w(GSP) != gsp0 and e.w(CLOCK) in (0, e.w(CLOCK)) and drop is None
               and not hidden and not e.b(0xC2EE) & 1)              # the break (screen 0 there): START until the
        e.run(1, hold=["START"] if brk and f % 60 < 4 else [])          # face-off is set up, not after (pauses)
        e.want_frame = False
        img = grab(e)
        br = sum(ImageStat.Stat(img).mean) / 3
        z = s16(e.w(rec(14) + 0x18))
        info.append(dict(f=f, br=round(br, 2), cam=(s16(e.w(0xBD18)), s16(e.w(0xBD1C))), z=z, clock=e.w(CLOCK),
                         gsp=e.w(GSP), screen=e.b(0xFFF7), song=(e.w(0xD6C8), e.w(0xD6CC)),
                         audio=hashlib.md5(bytes(audio[a0:])).hexdigest()[:8]))
        frames.append(img)
        if len(frames) > ring:
            frames[-ring - 1] = None
        if drop is None:
            if z < -100:
                hidden = True
            elif hidden and z <= 2 and (case != "period" or e.w(GSP) != gsp0):
                drop = f
        if drop is not None and f >= drop + 150:
            break
    if drop is None:
        print(json.dumps(dict(rom=Path(rom).name, case=case, error="no drop in 4000 frames")))
        return
    # the last blackout before the drop: the face-off's own
    b = max(i for i in range(drop) if info[i]["br"] == 0)
    v0 = b + 1
    top = max(x["br"] for x in info[v0:min(drop, v0 + 90)])          # the fade's end: brightness levels off
    full = next(i for i in range(v0, drop) if info[i]["br"] >= top - 1)
    g = frames[min(drop - 2, full + 3)]                                 # the face-off a moment after the fade (the
                                                                        # players and ref keep moving: no later frame)
    bad, shown = [], []
    kinds = ""
    for i in range(v0, min(drop, full + 1)):
        off = same_scene(g, frames[i])
        shown.append(round(off, 4))
        if off <= TOL:
            kinds += "."                                   # the face-off scene, dimmed
            continue
        soff, d = shifted_scene(g, frames[i])
        if soff <= TOL:
            kinds += "s"                                   # the same scene, the camera still sliding
            continue
        kinds += "x"                                       # something else: old play, an empty rink, loading tiles
        bad.append(i)
        frames[i].save(out / f"{Path(rom).stem}_{case}{'_lines' if lines else ''}_{i:04d}.png")
    blk = max(i for i in range(b) if info[i]["br"] > 0) + 1 if any(info[i]["br"] > 0 for i in range(b)) else 0
    slide = sum(1 for i in range(v0 + 1, drop) if info[i]["cam"] != info[i - 1]["cam"])
    tick = next((i for i in range(drop, len(info)) if info[i]["clock"] != info[drop]["clock"]), None)
    for i in (v0, full, drop):
        frames[i].save(out / f"{Path(rom).stem}_{case}{'_lines' if lines else ''}_at{i:04d}.png")
    res = dict(rom=Path(rom).name, case=case, lines=lines, blackout=(blk, b), first_shown=v0, full=full, drop=drop,
               fade_frames=full - v0, kinds=kinds, wrong=len(bad), sliding=kinds.count("s"), wrong_at=bad[:12], cam_moves_shown=slide,
               clock_tick_after_drop=None if tick is None else tick - drop,
               cams=(info[v0]["cam"], info[drop]["cam"]), worst=max(shown) if shown else None,
               songs=[(i - drop, info[i]["song"]) for i in range(1, len(info)) if info[i]["song"] != info[i - 1]["song"]])
    (out / f"{Path(rom).stem}_{case}{'_lines' if lines else ''}.json").write_text(json.dumps(dict(res=res, info=info)))
    print(json.dumps(res))


def first(rom, out, frames=110):
    """The matchup screen's first draw and fade-in, from the ROM's own power-on: each frame after START, the screen's
    brightness, palcount ($FFBD26) and the colour RAM words that aren't black (Genesis Plus GX's state, VRAM_AT +
    $10000): is colour RAM all black when the pictures are first drawn, and does the screen fade in?"""
    import menu_shots as M
    from goal_frames import grab
    from gen_score_logo_check import VRAM_AT
    from PIL import ImageStat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = M.emulator(rom)
    M.play(e, "w900 START w120 START w120 w60", out)
    e.run(4, hold=["START"])
    rows = []
    for f in range(frames):
        e.want_frame = True
        e.run(1)
        e.want_frame = False
        img = grab(e)
        st = e.serialize()
        cram = [st[VRAM_AT + 0x10000 + 2 * i] | st[VRAM_AT + 0x10001 + 2 * i] << 8 for i in range(64)]
        pc = e.w(0xBD26)
        rows.append((f + 4, round(sum(ImageStat.Stat(img).mean) / 3, 1), pc - 0x10000 if pc & 0x8000 else pc,
                     sum(1 for c in cram if c & 0xEEE)))
    dark = next((k for k, r in enumerate(rows) if r[1] == 0), None)          # the last screen faded out
    lit = [r for r in rows[dark:] if r[1] > 0] if dark is not None else []
    v0 = lit[0][0] if lit else None
    top = max(r[1] for r in lit) if lit else 0
    full = next((r[0] for r in lit if r[1] >= top - 1), None)
    print(json.dumps(dict(rom=Path(rom).name, first_lit=v0, full=full, fade_frames=None if v0 is None else full - v0,
                          cram_before_lit=[r[3] for r in rows if v0 and r[0] < v0][-12:],
                          series=[r for r in rows if v0 and v0 - 6 <= r[0] <= (full or 0) + 2])))


def main():
    a = sys.argv[1:]
    if a[0] == "matchup":
        matchup(a[1], a[2], int(a[3]) if len(a) > 3 else 3200, a[4] if len(a) > 4 else None)
    elif a[0] == "cycle":
        cycle(a[1], a[2], int(a[3]), int(a[4]), a[5] if len(a) > 5 else "C")
    elif a[0] == "leave":
        for at in a[3:]:
            leave(a[1], a[2], int(at))
    elif a[0] == "first":
        first(a[1], a[2])
    elif a[0] == "base":
        make_base(a[1], a[2])
    elif a[0] == "fade":
        for case in a[4].split(","):
            fade(a[1], a[2], a[3], case, "--lines" in a)
    elif a[0] == "compare":
        compare(a[1], a[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
