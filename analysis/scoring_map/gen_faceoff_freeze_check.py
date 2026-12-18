"""NOSE4Web's face-off freeze fix (NHL '94 Genesis, faceoffFreezeFix, 2026-12-17). The original's assfaceoffpl makes
the big face-off pictures' frames (fofdata2, home $BDA8, visitor $BDAC) SPAnum / 4 + 1 (+3 right-handed); a centre left gliding with an
SPAnum of 8 or more (the one-timer catch's leftover) gives frame 12 or more, past FaceOffSprites' 0-11, and checkfo
then writes thousands of sprites over RAM from Satt ($C018): the game freezes. The fix: `move.w SPAnum(a3),d0 / lsr.w
#2,d0` at $CB84 a jsr to the same two, then any index over 2 made 0 (frame 1, or 4 right-handed).

state ROM STATE OUT          a saved state played 3,000 frames: period, clock, $BDAC each frame, the score's sanity,
                             screenshots at each change of $BDAC (at most 24)
game ROM OUT SEED [person]   a whole computer game (gen_fight_moves_check's start: penalties On except offsides, line
                             changes off, 5-minute periods), every frame logged: a hash of work RAM below the stack
                             ($FF0000-$FFFDFF), a hash of the picture, $BDAC, and at each change of $BDAC both
                             centres' hand and SPAnum. `person`: pad 1 on the home team, C tapped 2 frames in every
                             17 all game (face-offs, shots, checks), the same on any ROM. OUT.npz + OUT.json
faces ROM OUT SEED [person]  a game with each whistle's state saved (at most 40); facecmp ROM STATEDIR OUT.json
                             [person] plays each 1,200 frames on ROM; facediff A.json B.json: frame by frame (this
                             core doesn't replay a seed, so whole games drift apart: compare from the same states)
compare A B                  two game logs frame by frame: the first frame where RAM or the picture differ, and the
                             face-offs (each $BDAC change) on both
poke ROM OUT SEED            a computer game played to each of its first six whistles; while the clock is stopped the
                             home (whistles 1, 3, 5) or away (2, 4, 6) centre's SPAnum is set to 40 every frame he
                             glides (SPA $050C), until the face-off picture's frame is set; then 600 frames: $BDAC,
                             a freeze (period above 3 or the score above 40), screenshots. OUT.json"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import gen_fight_moves_check as F
import lowload
from emu import Emu

BDA8, BDAC, GSP, CLOCK, SCORE = 0xBDA8, 0xBDAC, 0xC466, 0xC468, (0xC6DA, 0xCA3E)   # fofdata2: home, visiting centre
R = F.R


def pics(e):
    return (e.w(BDA8), e.w(BDAC))


def broken(e):
    return e.w(GSP) > 3 or max(e.w(SCORE[0]), e.w(SCORE[1])) > 40


def centres(e):
    return [dict(rec=k, hand=e.b(R(k) + 0x76) & 1, spa=e.w(R(k) + 0x58), spanum=e.w(R(k) + 0x5A))
            for k in range(12) if e.b(R(k) + 0x35) == 4]


def state(rom, st, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    e.unserialize(Path(st).read_bytes())
    last, shots, rows = None, 0, []
    for f in range(3000):
        b = pics(e)
        if b != last:
            rows.append(dict(f=f, bdac=b, period=e.w(GSP), clock=e.w(CLOCK), centres=centres(e)))
            if shots < 24:
                e.screenshot(out / f"f{f:04d}_pics{b[0]}_{b[1]}.png")
                shots += 1
            last = b
        if broken(e):
            rows.append(dict(f=f, broken=True))
            break
        e.run(1)
    res = dict(rom=Path(rom).name, frames=f + 1, broken=broken(e), period=e.w(GSP), clock=e.w(CLOCK),
               score=[e.w(SCORE[0]), e.w(SCORE[1])], changes=rows)
    (out / "state.json").write_text(json.dumps(res))
    print(json.dumps({k: v for k, v in res.items() if k != "changes"}))


def game(rom, out, seed, person):
    lowload.gentle()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    e, _ = F.boot(rom, out.parent, seed)
    e.want_frame = True
    ram_h, pic_h, bdac, changes = [], [], [], []
    frame, last, still, lastc = 0, None, 0, None
    while frame < 150000 and e.w(GSP) < 4 and not broken(e):
        if frame % 60 == 0:
            e.setw(F.CONT1, 1 if person else 0)
            e.setw(F.CONT2, 0)
            if not person:
                for k in range(12):
                    e.setb(R(k) + 0x62, e.b(R(k) + 0x62) & ~8)
        c = e.w(CLOCK)
        still = still + 1 if c == lastc else 0
        lastc = c
        hold = ["START"] if still > 400 and frame % 60 < 4 else []
        if person and frame % 17 < 2:
            hold = hold + ["C"]
        e.run(1, hold=hold)
        frame += 1
        ram_h.append(int.from_bytes(hashlib.blake2b(bytes(e.ram[:0xFE00]), digest_size=8).digest(), "little"))
        pic_h.append(int.from_bytes(hashlib.blake2b(e.frame[0], digest_size=8).digest(), "little") if e.frame else 0)
        b = pics(e)
        bdac.append(b)
        if b != last:
            changes.append(dict(f=frame, bdac=b, period=e.w(GSP), clock=c, centres=centres(e)))
            last = b
        if frame % 3600 == 0:
            lowload.breathe()
    np.savez_compressed(out.with_suffix(".npz"), ram=np.array(ram_h, np.uint64), pic=np.array(pic_h, np.uint64),
                        bdac=np.array(bdac, np.uint16).reshape(-1, 2))
    res = dict(rom=Path(rom).name, seed=seed, person=person, frames=frame, done=e.w(GSP) >= 4, broken=broken(e),
               score=[e.w(SCORE[0]), e.w(SCORE[1])], changes=changes)
    out.with_suffix(".json").write_text(json.dumps(res))
    print(json.dumps({k: v for k, v in res.items() if k != "changes"}), "bdac changes", len(changes))


def compare(a, b):
    A, B = np.load(Path(a).with_suffix(".npz")), np.load(Path(b).with_suffix(".npz"))
    n = min(len(A["ram"]), len(B["ram"]))
    for key in ("ram", "pic", "bdac"):
        d = np.flatnonzero(A[key][:n] != B[key][:n])
        print(f"{key}: frames {len(A[key])} / {len(B[key])}, differing {len(d)}" + (f", first at {d[0]}" if len(d) else ""))
    ja, jb = json.loads(Path(a).with_suffix(".json").read_text()), json.loads(Path(b).with_suffix(".json").read_text())
    vals = sorted(set(tuple(c["bdac"]) for c in ja["changes"]))
    hands = sorted(set((tuple(c["bdac"]), x["hand"]) for c in ja["changes"] for x in c["centres"]))
    print("picture frames used", vals, "changes", len(ja["changes"]), len(jb["changes"]),
          "same", [(c["f"], c["bdac"]) for c in ja["changes"]] == [(c["f"], c["bdac"]) for c in jb["changes"]])
    print("frames by hand (home, visitor):", sorted(set((c["bdac"][0], c["centres"][0]["hand"] if c["centres"] else None) for c in ja["changes"])),
          sorted(set((c["bdac"][1], c["centres"][-1]["hand"] if c["centres"] else None) for c in ja["changes"])))
    print("centres' hands seen at changes", sorted(set(h for _, h in hands)), "scores", ja["score"], jb["score"])


def poke(rom, out, seed):
    lowload.gentle()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e, _ = F.boot(rom, out, seed)
    res, frame, lastc, still, whistle = [], 0, None, 0, 0
    while whistle < 6 and frame < 120000 and e.w(GSP) < 3:
        if frame % 60 == 0:
            e.setw(F.CONT1, 0)
            e.setw(F.CONT2, 0)
        c = e.w(CLOCK)
        still = still + 1 if c == lastc else 0
        lastc = c
        e.run(1)
        frame += 1
        if still > 400 and frame % 60 < 4:                   # a break: START
            e.run(4, hold=["START"])
        if still == 30 and frame > 1200 and 0 < c < 300 and e.b(0xFFF7) == 0:   # a whistle in play (not a period end)
            whistle += 1
            side = 0 if whistle % 2 else 1
            p0 = e.w(GSP)
            b0, d, poked, shots = pics(e), dict(whistle=whistle, f=frame, side=side, period=p0, clock=c), 0, 0
            seen = []
            for g in range(2400):
                cs = [x for x in centres(e) if (x["rec"] < 6) == (side == 0)]
                if cs and cs[0]["spa"] == 0x050C and e.w(CLOCK) == c and not seen:
                    e.setw(R(cs[0]["rec"]) + 0x5A, 40)
                    poked += 1
                e.run(1)
                b = pics(e)
                if e.w(GSP) != p0:
                    d["period_changed"] = True
                    break
                if b != (seen[-1] if seen else b0):
                    if not seen and cs:     # the poked centre's SPAnum as the pictures were set: was the poke still on?
                        d["spanum_at_set"] = e.w(R(cs[0]["rec"]) + 0x5A)
                    seen.append(b)
                    d.setdefault("hand", cs[0]["hand"] if cs else None)
                    if shots < 4:
                        e.screenshot(out / f"w{whistle}_g{g:04d}_pics{b[0]}_{b[1]}.png")
                        shots += 1
                if broken(e):
                    d["broken_at"] = g
                    e.screenshot(out / f"w{whistle}_broken.png")
                    break
                if seen and e.w(CLOCK) != c:
                    break
            d.update(poked=poked, bdac=seen[:12], broken=broken(e), after=dict(period=e.w(GSP), clock=e.w(CLOCK)))
            res.append(d)
            print(json.dumps(d), flush=True)
            if broken(e):
                break
            still, lastc = 0, e.w(CLOCK)
    (out / "poke.json").write_text(json.dumps(dict(rom=Path(rom).name, seed=seed, whistles=res)))


def faces(rom, out, seed, person):
    """A game on ROM; at each whistle in play (the clock stopped 30 frames) the state is saved (at most 40)."""
    lowload.gentle()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    e, _ = F.boot(rom, out, seed)
    frame, lastc, still, n = 0, None, 0, 0
    while frame < 150000 and e.w(GSP) < 4 and n < 40:
        if frame % 60 == 0:
            e.setw(F.CONT1, 1 if person else 0)
            e.setw(F.CONT2, 0)
            if not person:
                for k in range(12):
                    e.setb(R(k) + 0x62, e.b(R(k) + 0x62) & ~8)
        c = e.w(CLOCK)
        still = still + 1 if c == lastc else 0
        lastc = c
        hold = ["START"] if still > 400 and frame % 60 < 4 else []
        if person and frame % 17 < 2:
            hold = hold + ["C"]
        e.run(1, hold=hold)
        frame += 1
        if still == 30 and 0 < c < 300 and e.b(0xFFF7) == 0:
            (out / f"w{n:02d}_{frame}.state").write_bytes(e.serialize())
            n += 1
    print(json.dumps(dict(rom=Path(rom).name, seed=seed, person=person, states=n, frames=frame)))


def facecmp(rom, states, out, person):
    """Each saved whistle played 1,200 frames on ROM (pad 1 tapping C every 17 frames if person): RAM below the stack,
    the picture and both face-off frames each frame."""
    lowload.gentle()
    e = Emu(rom)
    e.want_frame = True
    res = {}
    for st in sorted(Path(states).glob("*.state")):
        e.unserialize(st.read_bytes())
        ram_h, pic_h, pp = [], [], []
        for f in range(1200):
            e.setw(F.CONT1, 1 if person else 0)
            e.setw(F.CONT2, 0)
            e.run(1, hold=["C"] if person and f % 17 < 2 else [])
            ram_h.append(int.from_bytes(hashlib.blake2b(bytes(e.ram[:0xFE00]), digest_size=8).digest(), "little"))
            pic_h.append(int.from_bytes(hashlib.blake2b(e.frame[0], digest_size=8).digest(), "little"))
            pp.append(pics(e))
        res[st.stem] = dict(ram=ram_h, pic=pic_h, pics=pp, hands=[x["hand"] for x in centres(e)])
    Path(out).write_text(json.dumps(res))


def facediff(a, b):
    A, B = json.loads(Path(a).read_text()), json.loads(Path(b).read_text())
    same, frames, used = 0, 0, set()
    for k in A:
        ra = [x for x in A[k]["ram"]]
        d = [i for i in range(len(ra)) if ra[i] != B[k]["ram"][i] or A[k]["pic"][i] != B[k]["pic"][i]]
        same += not d
        frames += len(ra)
        used |= set(tuple(x) for x in A[k]["pics"])
        if d:
            print(k, "differs from frame", d[0], A[k]["pics"][d[0]], B[k]["pics"][d[0]])
    print(f"whistles {len(A)}, identical frame for frame (RAM below the stack and the picture) {same}; frames {frames};"
          f" face-off pictures seen (home, visitor) {sorted(used)}")


if __name__ == "__main__":
    m = sys.argv[1]
    if m == "state":
        state(sys.argv[2], sys.argv[3], sys.argv[4])
    elif m == "game":
        game(sys.argv[2], sys.argv[3], int(sys.argv[4]), len(sys.argv) > 5 and sys.argv[5] == "person")
    elif m == "compare":
        compare(sys.argv[2], sys.argv[3])
    elif m == "faces":
        faces(sys.argv[2], sys.argv[3], int(sys.argv[4]), len(sys.argv) > 5 and sys.argv[5] == "person")
    elif m == "facecmp":
        facecmp(sys.argv[2], sys.argv[3], sys.argv[4], len(sys.argv) > 5 and sys.argv[5] == "person")
    elif m == "facediff":
        facediff(sys.argv[2], sys.argv[3])
    elif m == "poke":
        poke(sys.argv[2], sys.argv[3], int(sys.argv[4]))
