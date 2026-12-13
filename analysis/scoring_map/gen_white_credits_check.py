"""NOSE4Web's white credits on the Genesis title screen (2026-12-13): a build against the original, both run in step
from power-on with the same presses, every frame compared pixel by pixel.

  python gen_white_credits_check.py bytes ORIGINAL BUILD          the changed bytes, in runs
  python gen_white_credits_check.py title ORIGINAL BUILD OUT [FRAMES]
      no presses: the title and its credits. Per frame: the pixels that differ and their (original -> build) colours;
      the frames with any difference; sheets of both at the frames where most pixels differ (OUT/title_NNNNN.png).
  python gen_white_credits_check.py tour ORIGINAL BUILD OUT
      START through Game Setup and the matchup screen into a game, the pause menu's items opened one after another,
      Game Setup's options: every frame after the title compared (any difference is listed with a picture), and a
      picture of the original at each stop (OUT/tour_NN_name.png) to show what was covered.

  python gen_white_credits_check.py pages ORIGINAL BUILD OUT
      one paused state of a computer game (made on the original; a state holds no ROM, so both load it): every
      pause-menu item opened, paged right, A, DOWN held, C, B; every frame compared; sheets of what was shown.

  python gen_white_credits_check.py cards CONTROL BUILD OUT
      from power-on with a person on pad 1: the title, Game Setup, the matchup, play, the pause menu, every Player
      Card of both teams, Record Holders, Player Stats, Game Stats (the cards crash from a saved state).

  python gen_white_credits_check.py colours CONTROL PASSED BUILD OUT LETTER EDGE|none
      other credit colours: every text pixel (marked by the passed white build against the control) in the colour
      expected, nothing changed outside the text, the same frames, the fade-out after START.

Each ROM in a process of its own (two copies of the core in one process share their state: the first try compared
nonsense). A build whose power-on checksum is switched off shows its first picture sooner (retail frame 131, such a
build 25), so `title` lines the two up at their first picture, and `tour` wants a control that boots alike (the build
with the option's bytes put back). Nothing is kept but the pictures and OUT/result.json."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from emu import Emu


def _worker(rom, conn):
    e = Emu(rom)
    while True:
        hold = conn.recv()
        if hold is None:
            return
        if hold and hold[0] == "load":
            e.unserialize(hold[1])
            conn.send(True)
        elif hold and hold[0] == "save":
            conn.send(e.serialize())
        elif hold and hold[0] == "w":
            conn.send(e.w(hold[1]))
        else:
            conn.send(_frame(e, hold))


class Game:
    """A ROM in a process of its own (two copies of the core in one process share their state)."""

    def __init__(self, rom):
        import multiprocessing as mp
        self.conn, child = mp.Pipe()
        self.p = mp.Process(target=_worker, args=(str(rom), child), daemon=True)
        self.p.start()

    def frame(self, hold=()):
        self.conn.send(tuple(hold))
        return self.conn.recv()

    def load(self, raw):
        self.conn.send(("load", raw))
        return self.conn.recv()

    def save(self):
        self.conn.send(("save",))
        return self.conn.recv()

    def w(self, a):
        self.conn.send(("w", a))
        return self.conn.recv()

    def close(self):
        self.conn.send(None)


def frame(g, hold=()):
    return g.frame(hold)


def _frame(e, hold=()):
    """One frame run with the buttons held; the picture as an array."""
    e.want_frame = True
    e.run(1, hold=list(hold))
    e.want_frame = False
    if getattr(e, "frame", None) is None:                # no picture yet (the first frames after power-on)
        return np.zeros((224, 320, 3), np.uint8)
    data, w, h, pitch = e.frame
    if getattr(e, "pixfmt", 0) == 2:
        img = Image.frombuffer("RGB", (w, h), data, "raw", "BGR;16", pitch, 1)
    else:
        img = Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", pitch, 1).convert("RGB")
    return np.asarray(img)


def start(e):
    """Run to the first frame that shows anything; how many frames it took (the checksum pass at power-on takes
    the original many frames, and a build with the checksum switched off none: the two start out of step)."""
    for n in range(1, 4000):
        if frame(e).any():
            return n
    return None


def side(a, b):
    h = max(a.shape[0], b.shape[0])
    out = np.zeros((h, a.shape[1] + b.shape[1] + 8, 3), np.uint8)
    out[:a.shape[0], :a.shape[1]] = a
    out[:b.shape[0], a.shape[1] + 8:] = b
    return Image.fromarray(out)


def diff(a, b):
    if a.shape != b.shape:
        return -1, Counter()
    m = (a != b).any(axis=2)
    n = int(m.sum())
    pairs = Counter()
    if n:
        for x, y in zip(map(tuple, a[m][:20000]), map(tuple, b[m][:20000])):
            pairs[("%02X%02X%02X" % x) + ">" + ("%02X%02X%02X" % y)] += 1
    return n, pairs


def bytes_(orig, build):
    r, b = Path(orig).read_bytes(), Path(build).read_bytes()
    print(f"sizes {len(r)} / {len(b)}")
    runs = []
    for i in range(min(len(r), len(b))):
        if r[i] != b[i]:
            if runs and i == runs[-1][1] + 1:
                runs[-1][1] = i
            else:
                runs.append([i, i])
    for a, z in runs:
        print(f"  ${a:06X}-${z:06X} ({z - a + 1}): {r[a:z + 1].hex(' ')[:72]} -> {b[a:z + 1].hex(' ')[:72]}")
    print(f"{sum(z - a + 1 for a, z in runs)} bytes in {len(runs)} runs")


def title(orig, build, out, frames):
    out.mkdir(parents=True, exist_ok=True)
    ea, eb = Game(orig), Game(build)
    na, nb = start(ea), start(eb)
    print(f"first frame with a picture: original {na}, build {nb} (frames after power-on); compared in step from there")
    rows, pairs, best = [], Counter(), []
    for f in range(frames):
        a, b = frame(ea), frame(eb)
        n, p = diff(a, b)
        if n:
            rows.append((f, n))
            pairs.update(p)
            best.append((n, f, a, b))
            best = sorted(best, key=lambda t: -t[0])[:400]
    # the stretches of frames that differ
    spans = []
    for f, n in rows:
        if spans and f == spans[-1][1] + 1:
            spans[-1][1] = f
            spans[-1][2] = max(spans[-1][2], n)
        else:
            spans.append([f, f, n])
    shown = set()
    for n, f, a, b in best:                         # one sheet per stretch: its frame with the most pixels
        sp = next(i for i, s in enumerate(spans) if s[0] <= f <= s[1])
        if sp in shown or len(shown) >= 24:
            continue
        shown.add(sp)
        side(a, b).save(out / f"title_{f:05d}.png")
    res = {"first_picture": [na, nb], "frames": frames, "frames_differing": len(rows), "spans": spans, "pairs": pairs.most_common(),
           "pixels_by_frame": rows[::20]}
    json.dump(res, open(out / "result.json", "w"), indent=1)
    print(f"{frames} frames from power-on, no presses: {len(rows)} differ, in {len(spans)} stretches")
    for s in spans[:40]:
        print(f"  frames {s[0]}-{s[1]} ({s[1] - s[0] + 1}), most pixels {s[2]}")
    print("colours (original > build), pixels:", pairs.most_common(12))
    swap = pairs["000000>EEEEEE"] + pairs["EEEEEE>000000"]
    from_black = sum(v for k, v in pairs.items() if k.startswith("000000>") and k != "000000>EEEEEE")
    to_black = sum(v for k, v in pairs.items() if k.endswith(">000000") and k != "EEEEEE>000000")
    other = sum(pairs.values()) - swap - from_black - to_black
    print(f"black <-> white {swap}; original black, build a shade (a fade) {from_black}; original a shade, build black {to_black}; "
          f"any other pair {other}: {[(k, v) for k, v in pairs.items() if '000000' not in k][:8]}")
    ea.close()
    eb.close()


TOUR = (
    # (name, presses before the picture: (buttons, frames) ...)
    ("title", [((), 1100)]),                          # (the credits are up: the two differ here by design)
    ("setup", [(("START",), 4), ((), 200)]),
    ("setup_down", [(("DOWN",), 4), ((), 30), (("DOWN",), 4), ((), 30), (("RIGHT",), 4), ((), 30), (("LEFT",), 4), ((), 30)]),
    ("matchup", [(("START",), 4), ((), 400)]),
    ("matchup2", [((), 400)]),
    ("faceoff", [(("START",), 4), ((), 500)]),
    ("play", [(("UP", "C"), 4), (("UP",), 200), (("B",), 4), ((), 300)]),
    ("pause", [(("START",), 4), ((), 90)]),
)
ITEM = [(("C",), 4), ((), 150)]                      # an item opened
PAGE = [(("C",), 4), ((), 90)]
BACK = [(("B",), 4), ((), 90), (("START",), 4), ((), 90)]
NEXT = [(("DOWN",), 4), ((), 40)]


def tour(orig, build, out):
    out.mkdir(parents=True, exist_ok=True)
    ea, eb = Game(orig), Game(build)
    print("first picture at frame", start(ea), start(eb))
    steps = list(TOUR)
    for i in range(12):                              # the pause menu's lines below the first (Resume), each opened,
        steps += [(f"item{i:02d}_next", NEXT), (f"item{i:02d}", ITEM), (f"item{i:02d}_page", PAGE),     # paged, left
                  (f"item{i:02d}_back", [(("B",), 4), ((), 90)])]
    f, bad, stops, per = 0, [], [], Counter()
    for k, (name, presses) in enumerate(steps):
        a = b = None
        for hold, n in presses:
            for _ in range(n):
                a, b = frame(ea, hold), frame(eb, hold)
                f += 1
                if name != "title":
                    n_, p = diff(a, b)
                    if n_:
                        per[name] += 1
                        if len(bad) < 40:
                            bad.append((f, name, n_, p.most_common(4)))
                            if len(bad) <= 8:
                                side(a, b).save(out / f"diff_{f:05d}_{name}.png")
        Image.fromarray(a).save(out / f"tour_{k:02d}_{name}.png")
        stops.append((f, name))
    json.dump({"frames": f, "differing_after_title": bad, "by_stop": per, "stops": stops}, open(out / "result.json", "w"), indent=1)
    print(f"{f} frames; frames differing after the title stop: {sum(per.values())}, by stop {dict(per)}")
    ea.close()
    eb.close()
    for row in bad[:20]:
        print("  ", row)


def cards(orig, build, out):
    """From power-on with a person on pad 1 (a saved state leaves out the save memory, and the cards then crash, in the
    original too: gen_card_rows_check): the title with its credits, START to Game Setup, the matchup, the game's
    menu, play, the pause menu, then Player Cards (item 11: every card of both teams) and Record Holders (12).
    ORIGINAL should boot as the build does (a control: the build with the option's bytes put back)."""
    import gen_offer_teams_check as O
    out.mkdir(parents=True, exist_ok=True)
    ea, eb = Game(orig), Game(build)
    print("first picture at frame", start(ea), start(eb))
    per, shots, n_frames = Counter(), [], 0

    def run(name, hold, n, keep=None):
        nonlocal n_frames
        a = None
        for _ in range(n):
            a, b = ea.frame(hold), eb.frame(hold)
            n_frames += 1
            d, p = diff(a, b)
            if d:
                per[name] += 1
                if per[name] == 1:
                    side(a, b).save(out / f"diff_{name}.png")
                    print("  differs:", name, "frame", n_frames, d, p.most_common(4))
        if keep:
            Image.fromarray(a).save(out / f"{keep}.png")
            shots.append(keep)

    def press(name, b, wait=70, keep=None):
        run(name, (b,), 4)
        run(name, (), wait, keep)

    run("title", (), 1100, "c00_title")
    press("to_setup", "START", 200, "c01_setup")
    press("matchup", "START", 400, "c02_matchup")
    run("matchup", (), 400, "c03_matchup")
    press("game_menu", "START", 300, "c04_game_menu")
    press("play", "START", 600, "c05_play")
    run("play", ("UP",), 200, "c06_play")
    press("pause", "START", 90, "c07_pause")
    sa, sb = ea.save(), eb.save()                    # (each its own state, in its own core: the save memory stays)
    items = []
    for _ in range(16):
        it = ea.w(O.ITEM)
        if it in items:
            break
        items.append(it)
        press("menu", "DOWN", 26, f"menu_{it:02d}")
    print("pause menu items:", items)
    for it in items[1:]:                             # (the first is Resume Game)
        ea.load(sa), eb.load(sb)
        name = f"item{it:02d}"
        for _ in range(20):
            if ea.w(O.ITEM) == it:
                break
            press(name, "DOWN", 26)
        assert ea.w(O.ITEM) == eb.w(O.ITEM) == it
        press(name, "C", 260, f"{name}_00")
        for k in range(1, 30):
            press(name, "RIGHT", 70, f"{name}_{k:02d}" if k < 5 or k % 8 == 0 else None)
        press(name, "A", 120, f"{name}_a")
        for k in range(1, 30):
            press(name, "RIGHT", 70, f"{name}_a{k:02d}" if k < 3 or k % 12 == 0 else None)
        run(name, ("DOWN",), 120)
        run(name, (), 30, f"{name}_down")
    json.dump({"frames": n_frames, "differing_by_stop": per}, open(out / "result.json", "w"), indent=1)
    print(f"{n_frames} frames; frames differing by stop: {dict(per)}")
    for i in range(0, len(shots), 36):
        part = shots[i:i + 36]
        sheet = Image.new("RGB", (6 * 256, 180 * ((len(part) + 5) // 6)))
        for j, nme in enumerate(part):
            sheet.paste(Image.open(out / f"{nme}.png").convert("RGB").resize((256, 180)), ((j % 6) * 256, (j // 6) * 180))
        sheet.save(out / f"sheet_{i // 36}.png")
    ea.close()
    eb.close()


def colours(control, passed, build, out, letter, edge, frames=7000):
    """A build with other credit colours (the two nibbles at $FF210: letters, edge; edge 0 see-through), from power-on
    beside the control (retail's colours) and the passed white-letters build, whose difference from the control marks
    every text pixel (letters: control black, passed white; edge: the reverse). LETTER / EDGE: the colours expected
    on the screen as RRGGBB, EDGE `none` for see-through (the picture behind: the control's frame just before the
    first credits). No presses for FRAMES; then from frame 1,100 again, START and the fade-out."""
    out.mkdir(parents=True, exist_ok=True)
    G3 = [Game(control), Game(passed), Game(build)]
    print("first picture at frame", [start(g) for g in G3])
    rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.uint8)   # noqa: E731
    letter_c, edge_c = rgb(letter), (None if edge == "none" else rgb(edge))
    WHITE, BLACK = rgb("EEEEEE"), rgb("000000")
    union = {}
    packed, back, states = [], None, None
    pic, pages_ = [None, None], []
    full = Counter()
    span_b, span_p = [], []

    def step(f, hold=()):
        nonlocal union, back
        c, p, b = (g.frame(hold) for g in G3)
        tm = (c != p).any(axis=2)                       # text pixels showing now
        d = (c != b).any(axis=2)
        union[tm.shape] = union.get(tm.shape, False) | tm
        packed.append((f, tm.shape, np.packbits(d)))
        if tm.any():
            span_p.append(f)
        if d.any():
            span_b.append(f)
        let = tm & (c == BLACK).all(axis=2) & (p == WHITE).all(axis=2)      # full brightness: letters and edge
        edg = tm & (c == WHITE).all(axis=2) & (p == BLACK).all(axis=2)
        if let.any() and let.sum() + edg.sum() == tm.sum():
            full["frames at full brightness"] += 1
            full["letter pixels"] += int(let.sum())
            full["letter pixels in the letter colour"] += int((b[let] == letter_c).all(axis=1).sum())
            full["edge pixels"] += int(edg.sum())
            if edge_c is not None:
                full["edge pixels as expected"] += int((b[edg] == edge_c).all(axis=1).sum())
            else:
                # see-through: the picture behind, learnt from the control wherever a page has no text (the title
                # comes up with its first credits already on it); each page's edge pixels are judged at the end
                if pic[0] is None:
                    pic[0], pic[1] = c.copy(), ~tm
                else:
                    new = ~tm & ~pic[1]
                    pic[0][new] = c[new]
                    full["picture pixels that changed under the credits"] += int(((pic[0] != c).any(axis=2) & ~tm & pic[1]).sum())
                    pic[1] |= ~tm
                if not pages_ or (pages_[-1][0] != edg).any():
                    pages_.append((edg, b[edg]))
            if full["frames at full brightness"] in (1, 1500):
                Image.fromarray(np.hstack([c, p, b])).save(out / f"credits_{f:05d}.png")
        return c, p, b

    for f in range(frames):
        if f == 1100:
            states = [g.save() for g in G3]
        step(f)
    n_roll = len(packed)
    for g, st in zip(G3, states):
        g.load(st)
    fade = []
    for f in range(400):
        c, p, b = step(100000 + f, ("START",) if f < 4 else ())
        d = (c != b).any(axis=2)
        fade.append(int(d.sum()))
        if f in (6, 12, 18):
            Image.fromarray(np.hstack([c, p, b])).save(out / f"fade_{f:03d}.png")
    if edge_c is None:
        full["pages"] = len(pages_)
        for edg, px in pages_:
            known = pic[1][edg]
            full["edge pixels of a page"] += int(edg.sum())
            full["... with the picture known there"] += int(known.sum())
            full["... showing the picture"] += int((px[known] == pic[0][edg][known]).all(axis=1).sum())
    stray = [(f, int((np.unpackbits(pk)[:sh[0] * sh[1]].reshape(sh).astype(bool) & ~union[sh]).sum())) for f, sh, pk in packed]
    bad = [(f, n) for f, n in stray if n]
    res = dict(first_last_build=(span_b[0], [x for x in span_b if x < 100000][-1]) if span_b else None,
               first_last_passed=(span_p[0], [x for x in span_p if x < 100000][-1]) if span_p else None,
               frames_build=sum(1 for x in span_b if x < 100000), frames_passed=sum(1 for x in span_p if x < 100000),
               same_frames=sorted(span_b) == sorted(span_p), text_pixels_union={str(k): int(v.sum()) for k, v in union.items()}, full=dict(full),
               stray_frames=len(bad), stray_first=bad[:5],
               fade_frames_differing=sum(1 for x in fade if x), fade_last_differing=max((i for i, x in enumerate(fade) if x), default=None),
               fade_pixels=[x for x in fade[:40]])
    json.dump(res, open(out / "result.json", "w"), indent=1)
    for k, v in res.items():
        print(f"  {k}: {v}")
    for g in G3:
        g.close()


def pages(orig, build, out, seconds=240):
    """Every pause-menu item from one paused state (made on the original, loaded into both: a state holds no ROM):
    the item opened with C, its pages to the right, A and a held DOWN (gen_offer_teams_check.screens' presses)."""
    import gen_offer_teams_check as O
    import gen_toi_page_check as T
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "paused.state").exists():
        T.play(str(orig), out, seconds)
    base = (out / "paused.state").read_bytes()
    ea, eb = Game(orig), Game(build)
    per, n_frames, shots = Counter(), 0, []

    def run(name, hold, n, keep=None):
        nonlocal n_frames
        a = None
        for _ in range(n):
            a, b = ea.frame(hold), eb.frame(hold)
            n_frames += 1
            d, p = diff(a, b)
            if d:
                per[name] += 1
                if per[name] == 1:
                    side(a, b).save(out / f"diff_{name}.png")
                    print("  differs:", name, d, p.most_common(4))
        if keep:
            Image.fromarray(a).save(out / f"{keep}.png")
            shots.append(keep)

    def press(name, b, wait=26, keep=None):
        run(name, (b,), 4)
        run(name, (), wait, keep)

    ea.load(base), eb.load(base)
    items = []
    for _ in range(14):
        it = ea.w(O.ITEM)
        if it in items:
            break
        items.append(it)
        press("menu", "DOWN")
    print("pause menu items:", items)
    for it in items:
        ea.load(base), eb.load(base)
        for _ in range(20):
            if ea.w(O.ITEM) == it:
                break
            press(f"item{it}", "DOWN")
        name = f"item{it}"
        press(name, "C", 240, f"{name}_0")
        for k in range(1, 9):
            press(name, "RIGHT", 90, f"{name}_r{k}")
        press(name, "A", 120, f"{name}_a")
        run(name, ("DOWN",), 200)
        run(name, (), 30, f"{name}_a_down")
        press(name, "C", 120, f"{name}_c")
        press(name, "B", 120, f"{name}_b")
    json.dump({"frames": n_frames, "differing_by_item": per, "items": items}, open(out / "result.json", "w"), indent=1)
    print(f"{n_frames} frames over {len(items)} pause items; frames differing: {sum(per.values())} {dict(per)}")
    for i in range(0, len(shots), 30):                    # sheets of the original's screens: what was covered
        part = shots[i:i + 30]
        sheet = Image.new("RGB", (6 * 256, 180 * ((len(part) + 5) // 6)))
        for j, nme in enumerate(part):
            sheet.paste(Image.open(out / f"{nme}.png").convert("RGB").resize((256, 180)), ((j % 6) * 256, (j // 6) * 180))
        sheet.save(out / f"sheet_{i // 30}.png")
    ea.close()
    eb.close()


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "bytes":
        bytes_(sys.argv[2], sys.argv[3])
    elif mode == "colours":
        colours(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]), sys.argv[6], sys.argv[7])
    elif mode == "cards":
        cards(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif mode == "pages":
        pages(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif mode == "title":
        title(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else 6000)
    else:
        tour(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
