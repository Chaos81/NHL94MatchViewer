"""Skaters gliding with an animation index past the glide's table (Genesis, 2026-12-17, for NOSE4Web): the original's
one-timer catch in collide94 (`move.w #$18,SPAnum(a2)`, $1520E / $1527C) sets SPAnum to 24 without checking the
animation, and a skater left with the one-timer flag (pflags3 +$64 bit 3) while only gliding (SPA $050C, whose table
has one frame) keeps an SPAnum of 8 or more. At a faceoff assfaceoffpl makes the big sprite frame (fofdata2+4, $BDAC)
SPAnum / 4 + 1 (+3 right-handed; fofdata2 $BDA8 for the home centre, +4 $BDAC the visitor's); past FaceOffSprites' 12 frames checkfo writes thousands of sprites over RAM from
Satt ($C018) and the game freezes (a real-ratings fight-build game, seed 0: NOSE4Web's reading of our state).

Every recorded Genesis game (both game folders, captures that have a match file), every sample (the helper records
live play only; $FFF7 isn't among the recorded blocks): each skater (records 0-11, position not $FF) with SPA $050C and SPAnum (+$5A) of 8 or more, as spells (the same
record in consecutive samples); per spell the SPAnum values, the one-timer flag, the animation before, how long, and
whether a faceoff came while it lasted (both pictures read then). Also every sample with $BDA8 or $BDAC 12 or more.

python analysis/glide_spanum_check.py [FOLDER ...]   (default: both game folders' captures)"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from export_match import Capture  # noqa: E402

BASE, SIZE, SPA, SPANUM, PFLAGS3, POS = 0xB04A, 0x80, 0x58, 0x5A, 0x64, 0x35
GLIDE, FOFRAMES = 0x050C, (0xBDA8, 0xBDAC)


def folders(args):
    if args:
        return [Path(a) for a in args]
    homes = [Path(__file__).resolve().parents[1], Path(os.environ.get("NHL94_HOME", Path.home() / "Documents" / "NHL94 Viewer"))]
    out = []
    for h in homes:
        for c in sorted((h / "captures").glob("*")):
            if (h / "matches" / f"{c.name}.js").exists():
                out.append(c)
    return out


def column(cap, addr, word):
    """One address over every sample, as a numpy array (None if fast.bin doesn't hold it)."""
    a = addr if word else addr ^ cap.swap
    off = cap.offset(a)
    if off is None:
        return None
    raw = np.frombuffer(cap.data, dtype=np.uint8, count=cap.count * cap.sample).reshape(cap.count, cap.sample)
    if word:
        return raw[:, off].astype(np.uint16) | (raw[:, off + 1].astype(np.uint16) << 8)
    return raw[:, off]


def check(folder):
    try:
        cap = Capture(folder)
    except Exception as ex:                      # noqa: BLE001
        return dict(game=folder.name, error=str(ex))
    if cap.system.__name__.split(".")[-1] != "genesis":
        return None
    fos = [c for c in (column(cap, a, True) for a in FOFRAMES) if c is not None]
    fo = np.maximum.reduce([np.where(c < 0x8000, c, 0) for c in fos]) if fos else None
    play = np.ones(cap.count, bool)
    spells, missing = [], []
    for k in range(12):
        r = BASE + SIZE * k
        spa, num, fl3, pos = column(cap, r + SPA, True), column(cap, r + SPANUM, True), column(cap, r + PFLAGS3, False), column(cap, r + POS, False)
        if spa is None or num is None:
            missing.append(k)
            continue
        hit = play & (spa == GLIDE) & (num >= 8) & (num < 0x8000) & (pos != 0xFF)
        idx = np.flatnonzero(hit)
        if not len(idx):
            continue
        starts = [idx[0]] + [b for a, b in zip(idx, idx[1:]) if b - a > 3]
        for s in starts:
            e = s
            while e + 1 < cap.count and hit[e + 1:e + 4].any():
                e += 1 + int(np.argmax(hit[e + 1:e + 4]))
            before = s
            while before > 0 and spa[before] == GLIDE:
                before -= 1
            spells.append(dict(rec=k, i=int(s), len=int(e - s + 1), spanum=sorted(set(int(x) for x in num[s:e + 1])),
                               flag=bool(fl3[s] & 8) if fl3 is not None else None, before=int(spa[before]),
                               fo=sorted(set(int(x) for x in fo[s:e + 1])) if fo is not None else None,
                               clock=int(cap.word(int(s), 0xC468)), period=int(cap.word(int(s), 0xC466))))
    big = int(((fo >= 12) & play).sum()) if fo is not None else None
    return dict(game=folder.name, samples=cap.count, spells=spells, fo_frame_12_plus=big,
                missing=missing)


def main():
    res = [r for r in (check(f) for f in folders(sys.argv[1:])) if r]
    out = Path(__file__).resolve().parents[1] / "reports" / "glide_spanum_check.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res))
    G = [r for r in res if "error" not in r]
    S = [s for r in G for s in r["spells"]]
    print(f"games {len(G)} (errors {len(res) - len(G)}), samples {sum(r['samples'] for r in G)}")
    print(f"gliding with SPAnum >= 8: {len(S)} spells in {sum(1 for r in G if r['spells'])} games; flag on {sum(1 for s in S if s['flag'])}")
    print("  SPAnum values", Counter(v for s in S for v in s["spanum"]).most_common(8))
    print("  animation before", Counter(f"{s['before']:04X}" for s in S).most_common(8))
    print("  samples long", Counter(min(s['len'], 99) // 10 * 10 for s in S).most_common(8))
    print("  big faceoff frame seen in a spell", sum(1 for s in S if s["fo"] and max(s["fo"]) >= 12),
          "; samples with a faceoff picture ($BDA8 / $BDAC) >= 12:", sum(r["fo_frame_12_plus"] or 0 for r in G))
    print("  records missing from fast.bin:", Counter(k for r in G for k in r["missing"]))


if __name__ == "__main__":
    main()
