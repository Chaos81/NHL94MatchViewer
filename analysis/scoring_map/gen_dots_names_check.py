"""NOSE4Web's dots and long names builds (Genesis, 2026-12-15: nhl94_dots_names, nhl94_dots_names_faceoff_hybrid,
CDL12_dots_names, CDL12_dots_names_long). Faceoff spots moved onto the painted dots: Stop4Pen's .xspot / .yspot words
x +-72, end-zone y +-208 (were 70 / 206) and limitfo's .nux / .nuy neutral dot +-72, +-72 (were 70, 65). Long names:
UpdatePA (the penalty line: over 22 characters "NN F. Last", then "NN Last", then cut to 22) and the goal box's scorer
and assists ("NN Last" cut to 13 columns with a full stop; a goalie scorer 17).

  spots ROM original|fixed [X YE YN]   faceoff_fix_test's trials (a stoppage code written to PenBuf for a player with the
        puck at a chosen place; the spot Stop4Pen / limitfo set, fox / foy $BF94 / $BF96, read) against the rule with
        the new numbers (default 72 208 72); `fixed` the faceoff fix's rule (the faceoff_hybrid build)
  paint ROM OUT   the rink's painted dots measured: the camera (BD18 / BD1C) pinned over each of the nine dots, the
        skaters and puck moved out of view, the red pixels of the dot found and put back into rink units
        (screen x = x + 126.5 - BD1C, row = BD18 - y + 118, as goal_frames.net_on_screen; a few units' offset in y, so
        read the pairs' spans)
  puck ROM OUT [X YE YN]   the puck alone at each spot (default the new 72 208 72), a 6x crop of each: on the paint?
  zoom ROM OUT BASE [CODE TEAM X Y]   a stoppage from a base state played until the puck is dropped: spot and puck
  drops FOLDER ...   cvc_record.py games: every faceoff's spot (foSpot) against the old and new dots, who won it
  names ROM OUT [BASE]   forced penalties and goals on chosen roster slots (CASES: team 0 home against team 1, the
        long names on Boston and Buffalo slots 0, 2, 3, 11): the side-on board's text line every frame it changes,
        the goal box, full frames every 30, each frame's hash and the game loop's lag frames (OldVcount $B040 standing
        still, then a step of 2). BASE: a base.state made on the build's original, so the two play the same (not for a
        build whose rosters moved: the RAM's roster pointers then point wrong, an address error)
  compare RUN_A RUN_B   two names runs: the frames whose whole screen differs, case by case"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

GOAL, OOP, ICING = 0x0E, 0x06, 0x0C


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def expected(rule, code, raw, pfgoal, penalty, X=72, YE=208, YN=72):
    sg = lambda x: X if x >= 0 else -X
    x, y = raw
    if code == GOAL:
        return (0, 0)
    if code == ICING:
        y = -600 if pfgoal else 600
    if rule == "original":
        fx, fy = max(-X, min(X, x)), y
        if y >= 166:
            fx, fy = sg(x), YE
        elif y <= -166:
            fx, fy = sg(x), -YE
    elif penalty:
        fx, fy = sg(x), (-YE if pfgoal else YE)
    elif abs(y) >= 89:
        fx, fy = sg(x), (YE if y > 0 else -YE)
    else:
        fx, fy = sg(x), (YN if y >= 0 else -YN)
    if pfgoal and fy >= 88:
        fx, fy = sg(fx), YN
    elif not pfgoal and fy <= -88:
        fx, fy = sg(fx), -YN
    return (fx, fy)


def spots(rom, rule, X=72, YE=208, YN=72):
    import faceoff_fix_test as F
    g = F.Genesis(rom)
    ok, bad, edge, none, misses, seen = 0, 0, 0, 0, [], {}
    for b, base in enumerate(g.bases):
        for k in (3, 4, 9, 10):
            for code in g.CODES:
                for x, y in F.POSITIONS:
                    r = g.trial(base, k, code, x, y)
                    if r is None:
                        none += 1
                        continue
                    spot, puck, raw, pfgoal = r
                    want = expected(rule, code, raw, pfgoal, code in g.PENALTY, X, YE, YN)
                    seen[str(spot)] = seen.get(str(spot), 0) + 1
                    if spot == want:
                        ok += 1
                    elif F.near_boundary(raw, code):
                        edge += 1
                    else:
                        bad += 1
                        misses.append(dict(base=b, k=k, code=hex(code), raw=raw, pfgoal=pfgoal, got=spot, want=want))
    dots = {(0, 0)} | {(sx, sy) for sx in (-X, X) for sy in (-YE, -YN, YN, YE)}
    on = sum(v for s, v in seen.items() if tuple(json.loads(s.replace("(", "[").replace(")", "]"))) in dots)
    print(json.dumps(dict(rom=Path(rom).name, rule=rule, agree=ok, differ=bad, near_a_boundary=edge, not_called=none,
                          on_a_dot=on, of=sum(seen.values()), spots=dict(sorted(seen.items(), key=lambda kv: -kv[1])[:24]))))
    for m in misses[:20]:
        print("  ", m)


DOTS = [(0, 0)] + [(sx, sy) for sx in (-1, 1) for sy in (-3, -2, 2, 3)]


def paint(rom, out):
    """The painted dots: (x, y) in rink units for each, from the red (or, at centre, non-ice) pixels near it."""
    from emu import Emu
    from bot_scenario import live_state
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    base = live_state(e, 0)
    guess = {-3: -207, -2: -68, 2: 68, 3: 207}
    res = []
    for d in DOTS:
        gx, gy = (0, 0) if d == (0, 0) else (d[0] * 71, guess[d[1]])
        e.unserialize(base)
        cam = (gy, gx)
        for f in range(12):
            for o in list(range(12)) + [14, 15]:
                r = 0xB04A + o * 0x80
                e.setw(r, 0)
                e.setw(r + 0x14, (gy - 420) & 0xFFFF if gy >= 0 else (gy + 420) & 0xFFFF)
                for off in (0x28, 0x2A):
                    e.setw(r + off, 0)
            e.setw(0xBD18, cam[0] & 0xFFFF)
            e.setw(0xBD1C, cam[1] & 0xFFFF)
            if f < 11:
                e.run(1)
        p = out / f"dot_{gx}_{gy}.png"
        e.screenshot(str(p))
        from PIL import Image
        im = Image.open(p).convert("RGB")
        px = im.load()
        col0, row0 = gx + 126.5 - cam[1], cam[0] - gy + 118
        pts = []
        for yy in range(int(row0) - 10, int(row0) + 11):
            for xx in range(int(col0) - 10, int(col0) + 11):
                r_, g_, b_ = px[xx, yy]
                red = r_ > 150 and g_ < 110 and b_ < 110
                blue = b_ > 150 and r_ < 110 and g_ < 140
                if red or (d == (0, 0) and blue):
                    pts.append((xx, yy))
        if not pts:
            res.append(dict(dot=d, found=False))
            continue
        cx = sum(x for x, _ in pts) / len(pts)
        cy = sum(y for _, y in pts) / len(pts)
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        res.append(dict(dot=d, pixels=len(pts), screen=(round(cx, 2), round(cy, 2)), box=(min(xs), min(ys), max(xs), max(ys)),
                        rink=(round(cx - 126.5 + cam[1], 2), round(cam[0] + 118 - cy, 2))))
    (out / "paint.json").write_text(json.dumps(res))
    for r in res:
        print(r)


TEAMS = (0xC6CE, 0xCA32)                 # team structs: tmtouch1-3 at +$18 / +$1A / +$1C
PENBUF, GMODE, PUCKC, SFLAGS = 0xC3A4, 0xC2EA, 0xB7AA, 0xC2EC
PEN_CODE = 0x18
# (kind, team, slots): a penalty on slot, or a goal by slots[0] with assists slots[1:]
CASES = [("pen", 0, (2,)), ("pen", 0, (3,)), ("pen", 0, (11,)), ("pen", 0, (0,)), ("pen", 1, (3,)),
         ("goal", 0, (2, 3, 11)), ("goal", 0, (3, 11)), ("goal", 0, (11,)), ("goal", 0, (0, 2, 3)), ("goal", 1, (3, 2)),
         ("goal", 0, (4, 5, 6)), ("goal", 0, (4,))]       # short names: the scene's own lag, for the long build
SHOTS = (1, 20, 40, 70, 100, 130, 160, 200, 260, 320, 400)


def rec(k):
    return 0xB04A + 0x80 * k


def names_base(e, out):
    """Power-on, team 0 at home against team 1, the computer on both sides, 300 frames into play."""
    import gen_ot_check as G
    G.to_setup(e, out)
    for addr, v in ((0xC330, 0), (0xC332, 1), (0xD050, 0), (0xD056, 2), (0xD058, 1)):
        e.setw(addr, v)
    assert G.into_play(e)
    for f in range(300):
        if f % 30 == 0:
            e.setw(0xC328, 0)
            e.setw(0xC32A, 0)
        e.run(1)
    return e.serialize()


def names_case(e, base, kind, team, slots, out, tag):
    """One case from the base state: the screen at SHOTS frames after the call / goal, and the frames it took."""
    e.unserialize(base)
    k = 3 if team == 0 else 9                         # a forward of that team
    sw = lambda a: s16(e.w(a))
    info = dict(kind=kind, team=team, slots=slots)
    if kind == "pen":
        e.setb(rec(k) + 0x66, slots[0])
        e.setw(PUCKC, k)
        e.run(2)
        e.setw(PENBUF, PEN_CODE << 8 | k)
        e.setw(PENBUF + 2, 0)
        e.setw(GMODE, e.w(GMODE) & ~0x0D00)
        start = None
        for f in range(10):
            e.run(1)
            if e.w(GMODE) & 0x0100:
                start = f
                break
        info["called"] = start
    else:
        ts = TEAMS[team]
        up = (e.w(0xC466) in (0, 2)) == (team == 0)  # home attacks up in periods 1 and 3
        gy = 268 if up else -268
        g_other = 6 if team == 0 else 0
        score0 = (e.w(0xC6DA), e.w(0xCA3E))
        for f in range(30):
            for o in range(12):                       # everyone well away from the net, the goalie too
                if o != g_other:
                    e.setw(rec(o), (120 if o < 6 else -120) & 0xFFFF)
                    e.setw(rec(o) + 0x14, 0)
            e.setw(rec(g_other), 100)
            e.setw(rec(g_other) + 0x14, (gy - 40 if up else gy + 40) & 0xFFFF)
            e.setw(ts + 0x18, slots[0])
            e.setw(ts + 0x1A, slots[1] if len(slots) > 1 else 0xFFFF)
            e.setw(ts + 0x1C, slots[2] if len(slots) > 2 else 0xFFFF)
            if f == 0:
                e.setw(PUCKC, 0xFFFF)
                e.setw(rec(14), 0)
                e.setw(rec(14) + 0x14, (gy - 30 if up else gy + 30) & 0xFFFF)
                e.setw(rec(14) + 0x18, 0)
                e.setw(rec(14) + 0x28, 0)
                e.setw(rec(14) + 0x2A, (3 * 4096 if up else -3 * 4096) & 0xFFFF)
                e.setw(rec(14) + 0x2C, 0)
            e.run(1)
            if (e.w(0xC6DA), e.w(0xCA3E)) != score0:
                break
        info["scored"] = (e.w(0xC6DA), e.w(0xCA3E)) != score0
        a4 = 0xC0CE + e.w(0xC0D0) if False else None
    import hashlib
    from goal_frames import grab
    hashes, kept, last, hor, lag = [], [], None, [], []
    old = e.w(0xB040)
    box = (24, 80, 232, 100) if kind == "pen" else (88, 16, 248, 80)
    for f in range(480):
        e.want_frame = True
        e.run(1)
        e.want_frame = False
        img = grab(e)
        raw = img.tobytes()
        hashes.append(hashlib.md5(raw).hexdigest()[:12])
        h = bool(e.b(SFLAGS) & 0x80)
        hor.append(h)
        step = (e.w(0xB040) - old) & 0xFFFF           # OldVcount: the game loop's frames; 1 a frame unless it lags
        old = e.w(0xB040)
        if step != 1:
            lag.append((f, step))
        if f % 30 == 0 or f in (60, 200):
            img.save(out / f"{tag}_full_{f:03d}.png")
        if kind == "pen" and not h:
            continue
        crop = img.crop(box)
        cb = crop.tobytes()
        if cb != last:
            last = cb
            name = f"{tag}_{f:03d}.png"
            crop.save(out / name)
            kept.append(name)
    info["hor_frames"] = sum(hor)
    info["lag"] = lag
    info["kept"] = kept
    info["hashes"] = hashes
    return info


def names(rom, out, base_from=None):
    """base_from: a base.state made on another ROM (the build's original), loaded here, so both play the same."""
    from emu import Emu
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    if base_from:
        e.run(60)
        base = Path(base_from).read_bytes()
    else:
        base = names_base(e, out)
        (out / "base.state").write_bytes(base)
    log = []
    for i, (kind, team, slots) in enumerate(CASES):
        log.append(names_case(e, base, kind, team, slots, out, f"c{i}_{kind}{team}_{'-'.join(map(str, slots))}"))
        print(log[-1], flush=True)
    (out / "names.json").write_text(json.dumps(log))


def compare(a, b):
    """Two names runs: per case, the frames whose whole screen differs, and their first and last."""
    A = json.loads((Path(a) / "names.json").read_text())
    B = json.loads((Path(b) / "names.json").read_text())
    for x, y in zip(A, B):
        d = [i for i, (p, q) in enumerate(zip(x["hashes"], y["hashes"])) if p != q]
        print(x["kind"], x["team"], x["slots"], "differ", len(d), "of", len(x["hashes"]),
              (d[0], d[-1]) if d else "", "hor", x["hor_frames"], y["hor_frames"])


def drops(folders):
    """The faceoffs of recorded computer games (cvc_record's matches): the game's own spot (foSpot) at each drop, the
    puck where it fell, who won it; spots counted against both sets of dots."""
    sys.path.insert(0, str(HERE.parents[1] / "tools"))
    old = {(0, 0)} | {(sx, sy) for sx in (-70, 70) for sy in (-206, -65, 65, 206)}
    new = {(0, 0)} | {(sx, sy) for sx in (-72, 72) for sy in (-208, -72, 72, 208)}
    for folder in folders:
        n = on_old = on_new = 0
        won = {0: 0, 1: 0, -1: 0}
        spots, off = {}, []
        for f in sorted(Path(folder).glob("matches/*.js")):
            import season
            m = season.load_match(f)
            P = m["puck"]
            for fo in m.get("faceoffs", []):
                n += 1
                sp = (fo["x"], fo["y"])
                spots[sp] = spots.get(sp, 0) + 1
                on_old += sp in old
                on_new += sp in new
                won[fo["won"]] += 1
                b = fo["f"]
                if sp not in old and sp not in new:
                    off.append((f.stem, b, sp, (round(P[3 * b]), round(P[3 * b + 1]))))
        print(json.dumps(dict(folder=Path(folder).name, faceoffs=n, on_old_dots=on_old, on_new_dots=on_new, won=won,
                              spots=dict(sorted(((str(k), v) for k, v in spots.items()), key=lambda kv: -kv[1])))))
        for o in off[:12]:
            print("   off", o)


def zoom(rom, out, base_state, code=PEN_CODE, team=0, x=None, y=None):
    """A stoppage (code, by a player of team, the puck put at x, y first) from the base: played until the puck is
    dropped (it shows again: z above -100 after being hidden), the frame cropped around the drop, 4x."""
    from emu import Emu
    from goal_frames import grab
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.run(60)
    e.unserialize(Path(base_state).read_bytes())
    k = 3 if team == 0 else 9
    if x is not None:
        for kk in (k, 14):
            e.setw(rec(kk), x & 0xFFFF)
            e.setw(rec(kk) + 0x14, y & 0xFFFF)
    e.setw(PUCKC, k)
    e.run(2)
    e.setw(PENBUF, code << 8 | k)
    e.setw(PENBUF + 2, 0)
    e.setw(GMODE, e.w(GMODE) & ~0x0D00)
    hidden = False
    for f in range(1500):
        e.want_frame = True
        e.run(1)
        e.want_frame = False
        z = s16(e.w(rec(14) + 0x18))
        if z < -100:
            hidden = True                             # on the spot, in the referee's hand (z -256)
        elif hidden and z <= 2:
            break                                     # dropped: on the ice
    img = grab(e)
    px, py = s16(e.w(rec(14))), s16(e.w(rec(14) + 0x14))
    fox, foy = s16(e.w(0xBF94)), s16(e.w(0xBF96))
    cx, cy = s16(e.w(0xBD1C)), s16(e.w(0xBD18))
    col, row = px + 126.5 - cx, cy - py + 118
    box = (int(col) - 40, int(row) - 40, int(col) + 40, int(row) + 40)
    tag = f"{Path(rom).stem}_{code:02x}_{team}_{x}_{y}"
    img.save(out / f"{tag}_full.png")
    img.crop(box).resize((320, 320), 0).save(out / f"{tag}_zoom.png")
    print(dict(rom=Path(rom).name, frame=f, puck=(px, py, z), spot=(fox, foy), cam=(cx, cy)), flush=True)


def puck_on_dots(rom, out, X=72, YE=208, YN=72):
    """The puck alone at each faceoff spot (the skaters far off, the camera on it): a 6x crop of each, in a row."""
    from emu import Emu
    from bot_scenario import live_state
    from goal_frames import grab
    from PIL import Image
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    base = live_state(e, 0)
    spots = [(0, 0)] + [(sx, sy) for sy in (YE, YN, -YN, -YE) for sx in (-X, X)]
    row = Image.new("RGB", (len(spots) * 156, 156))
    for i, (x, y) in enumerate(spots):
        e.unserialize(base)
        for f in range(10):
            for o in range(12):
                e.setw(rec(o), (300 if o < 6 else -300) & 0xFFFF)
                e.setw(rec(o) + 0x14, (y + 200 if y < 0 else y - 200) & 0xFFFF)
                for off in (0x28, 0x2A):
                    e.setw(rec(o) + off, 0)
            e.setw(PUCKC, 0xFFFF)
            e.setw(rec(14), x & 0xFFFF)
            e.setw(rec(14) + 0x14, y & 0xFFFF)
            for off in (0x18, 0x28, 0x2A, 0x2C):
                e.setw(rec(14) + off, 0)
            e.setw(0xBD18, y & 0xFFFF)
            e.setw(0xBD1C, x & 0xFFFF)
            e.want_frame = f == 9
            e.run(1)
        e.want_frame = False
        img = grab(e)
        cx, cy = s16(e.w(0xBD1C)), s16(e.w(0xBD18))
        col, row_ = x + 126.5 - cx, cy - y + 118
        row.paste(img.crop((int(col) - 13, int(row_) - 13, int(col) + 13, int(row_) + 13)).resize((156, 156), 0), (i * 156, 0))
    row.save(out / f"{Path(rom).stem}_puck_on_dots.png")
    print(out / f"{Path(rom).stem}_puck_on_dots.png", spots)


def main():
    a = sys.argv[1:]
    if a[0] == "spots":
        nums = [int(v) for v in a[3:6]] if len(a) >= 6 else []
        spots(a[1], a[2], *nums)
    elif a[0] == "names":
        names(a[1], a[2], a[3] if len(a) > 3 else None)
    elif a[0] == "compare":
        compare(a[1], a[2])
    elif a[0] == "drops":
        drops(a[1:])
    elif a[0] == "zoom":
        n = [int(v, 0) for v in a[4:]]
        zoom(a[1], a[2], a[3], *n)
    elif a[0] == "puck":
        puck_on_dots(a[1], a[2], *[int(v) for v in a[3:6]])
    elif a[0] == "paint":
        paint(a[1], a[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
