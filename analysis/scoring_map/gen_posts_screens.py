"""Game Stats with more than 16 rows (NOSE4Web's posts builds, NHL 94 Genesis, 2026-12-14: DisplayStats draws the first
16 rows and a hook redraws a row in its place, row mod 16, as the scroll is about to show it).

From a paused computer game (gen_toi_page_check.play; made in OUT if not there), the posts counts set to 3 (home) and
7 (visitors), Game Stats opened (pause item 4, C), then DOWN held to the scroll's end and UP held back to the top,
twice. Every frame: the picture and the scroll (VertLineScrolling's neighbour $FFD5AE).
- the picture at each scroll going up against the one at the same scroll going down, and the second pass against the
  first: every pixel;
- which pixels ever change: their bounding box (the rows' window; nothing over the header or under the box);
- each picture against the one a step of scroll before, moved by the step, inside the rows' window;
- a screenshot at every whole row of scroll, down and up (down_NN.png / up_NN.png), and all.png: the rows read down
  the scroll, stitched.
--pen=N sets OptPen ($FFD056) first (0: the 14-row table without penalties).

python gen_posts_screens.py ROM OUT [--pen=N] [--state=PATH]"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import gen_ot_check as G
import gen_toi_page_check as T
import lowload
from emu import Emu
from gen_card_rows_check import pic

ITEM, OPTPEN, VERT, LIMIT = 0xCF20, 0xD056, 0xD5AE, 0xD59E
POSTS = (0xFFE906, 0xFFEC6A)


def main():
    rom, out = sys.argv[1], Path(sys.argv[2])
    opts = dict(a.lstrip("-").split("=") for a in sys.argv[3:] if "=" in a)
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    state = Path(opts["state"]) if "state" in opts else out / "paused.state"
    if not state.exists():
        T.play(rom, out, 240)
    e = Emu(rom)
    e.unserialize(state.read_bytes())
    if "pen" in opts:
        e.setw(OPTPEN, int(opts["pen"]))
    e.setw(POSTS[0], 3)
    e.setw(POSTS[1], 7)
    for _ in range(30):
        if e.w(ITEM) == 4:
            break
        G.press(e, "DOWN")
    G.press(e, "C")
    e.run(240)
    first = pic(e)
    Image.fromarray(first).save(out / "top.png")
    seen = {}                         # (pass, direction, scroll) -> picture
    order = []
    for n in (1, 2):
        for way in ("DOWN", "UP"):
            still, last = 0, None
            for _ in range(1500):
                e.run(1, hold=[way])
                p = pic(e)
                v = e.w(VERT)
                key = (n, way, v)
                seen[key] = p
                order.append(key)
                still = still + 1 if v == last else 0
                last = v
                if still > 40:
                    break
    limit = e.w(LIMIT)
    vs = sorted({k[2] for k in seen})
    r = dict(scroll_max=max(vs), limit=limit, scrolls=len(vs))
    diff = lambda a, b: int((a != b).any(axis=2).sum())
    text = lambda a: (a[:, :, 1] > 150) & (a[:, :, 2] > 150) & (a[:, :, 0] < 140)
    r["up against down, pass 1: scrolls compared"] = sum(1 for v in vs if (1, "DOWN", v) in seen and (1, "UP", v) in seen)
    r["  with any pixel different"] = sum(1 for v in vs if (1, "DOWN", v) in seen and (1, "UP", v) in seen and diff(seen[(1, "DOWN", v)], seen[(1, "UP", v)]))
    r["pass 2 against pass 1: pictures compared"] = sum(1 for k in seen if k[0] == 2 and (1,) + k[1:] in seen)
    r["  with any pixel different "] = sum(1 for k in seen if k[0] == 2 and (1,) + k[1:] in seen and diff(seen[k], seen[(1,) + k[1:]]))
    allp = np.stack([seen[k] for k in seen])
    ch = (allp != allp[0]).any(axis=(0, 3))
    ys, xs = np.where(ch)
    r["pixels that ever change: rows"] = [int(ys.min()), int(ys.max())] if len(ys) else None
    r["pixels that ever change: columns"] = [int(xs.min()), int(xs.max())] if len(xs) else None
    y0, y1 = (int(ys.min()), int(ys.max()) + 1) if len(ys) else (0, 1)
    # the rows' window (left of the arrows): each picture against the one a step of scroll before it, moved by the
    # step: a row redrawn while it shows, or drawn in the wrong place, breaks this
    yy = np.where(ch[:, :296].any(axis=1))[0]
    if len(yy):
        w0, w1 = int(yy.min()), int(yy.max()) + 1
        r["the rows' window: screen rows"] = [w0, w1 - 1]
        bad = n = 0
        for way in ("DOWN", "UP"):
            have = [v for v in vs if (1, way, v) in seen]
            for va, vb in zip(have, have[1:]):
                k = vb - va
                a, b = seen[(1, way, va)], seen[(1, way, vb)]
                n += 1
                ta, tb = text(a), text(b)       # the letters only: the background behind them does not scroll
                bad += bool((tb[w0:w1 - k, :296] != ta[w0 + k:w1, :296]).any())
        r["a step of scroll against the one before, moved: steps compared"] = n
        r["  with any pixel different  "] = bad
    strips = []
    for v in vs:
        if v % 16 == 0:
            for way in ("DOWN", "UP"):
                if (1, way, v) in seen:
                    Image.fromarray(seen[(1, way, v)]).save(out / f"{way.lower()}_{v // 16:02d}.png")
            if (1, "DOWN", v) in seen:
                strips.append(seen[(1, "DOWN", v)][y0:y0 + 16] if v != max(vs) else seen[(1, "DOWN", v)][y0:y1])
    if strips:
        Image.fromarray(np.concatenate(strips)).save(out / "all.png")
    (out / "result.json").write_text(json.dumps(r, indent=1))
    for k, v in r.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
