"""NOSE4Web's fight moves trial (2026-12-17, Genesis NHL '94 with chaos's fight tool at $200000): three options against
the "bounce, hit, bounce, hit" fights, each off by default, all three on in the trial builds:
1. no knock-back (.cwd's add.w d0,Xvel(a3) at $2008A6 two NOPs): a fighter hit flinches in place;
2. a charged punch: C held about half a second, then let go, a high punch for 2 (temp3 -2) instead of 1; a hit while
   winding up cancels it; a held charge lets go by itself after 120 frames; the computer charges 1 high punch in 4,
   holding 30 frames. RAM: temp2 (+$42) bit 15 winding up, bit 14 charged, bit 13 a person's C held, low byte the
   frames wound up; temp3 (+$44) the strength (hits left);
3. a punch out of a grab: while grabbing, C (high) or B (low) throws a quick punch the held fighter can't answer; the
   computer follows its own grab with one, 10 frames in.

Fights are found by pf2fight (+$63 bit 0) on two records. Every frame of a fight, for both fighters: temp3, temp2, the
animation (SPA +$58), x and its speed. Hits: temp3 dropping (by 1, or 2 for a charged punch), the victim, the hitter;
knock-back: the victim's x 16 frames after the hit against his x at it (in the direction away from the hitter);
grabs: SPA $1BEA (fheldM) on the held one; charging: temp2 bit 15 seen; the winner: the fighter whose temp3 stays >= 0
when the other's goes below. Penalties from the summary ($C5DC). Each game also logs every skater gliding (SPA $050C)
with SPAnum 8 or more (the one-timer catch's leftover that froze a game at a faceoff) and every change of the
one-timer flag (pflags3 +$64 bit 3) with the animation then. A hang: nothing moving for 3 minutes (real).

games ROM OUT GAMES [FIRST]: the computer against itself (as gen_fight_check: power-on, penalties On except offsides,
line changes off, 5-minute periods, every fighting rating +$74 held at 14), one game per seed.
NHL94_FIGHT_REAL=1: the rosters' own fighting ratings, not held at 14. NHL94_FIGHT_REAL=2: held at 14 so fights start,
each fighter given his own rating back (read when he first appears) while pf2fight is set. OUT/games.jsonl: per
game the fights, per fight its hits, punches, grabs, charges, knock-backs, length, the winner, its penalties.

person ROM OUT GAMES [FIRST]: the same with pad 1 on the home team (idle in play). At each fight of pad 1's fighter,
from the moment he can first punch, scenarios played from that state in memory (none saved to disk): a tap of C; C held
15 / 30 / 45 / 60 / 90 frames then let go; C held 200 frames; A (a grab) and, once the other is held, C or B after
0 / 5 / 10 frames: the other fighter kept idle (pfjoycon set: the computer doesn't punch, no pad on him); and C held
110 frames with the other fighter idle until 8 / 16 / 24 / 40 / 60 / 80 frames in, then the computer's again (a hit
taken while winding up or charged).
Each scenario: temp2 frame by frame (bits, wound-up count), the first hit's size, hits taken, the
held fighter's punches. Then the fight is played on with pad 1 idle. OUT/person.jsonl.

taps ROM OUT.json STATES: C held 1 to 200 frames, and tapped twice, from `person`'s saved moments with the idle opponent
held 19 px away: the frame and size of every hit (charge2, 2026-12-18).

python gen_fight_moves_check.py games|person ROM OUT GAMES [FIRST]"""
import os
import json
import sys
from pathlib import Path

import gen_ot_check as G
import lowload
from emu import Emu

OPTPEN, OPTLINE, PERLEN, SEED, CONT1, CONT2, GSP, CLOCK, SCREEN = 0xD056, 0xD058, 0xD050, 0xD066, 0xC328, 0xC32A, 0xC466, 0xC468, 0xFFF7
BASE, SZ, PENS, PENCNTDWN = 0xB04A, 0x80, 0xC5DC, 0xC3E6
HELD = 0x1BEA                                       # SPAfheldM in chaos's tool (assfight's cmpi.w at $20062C)
REAL_RATINGS = os.environ.get("NHL94_FIGHT_REAL") == "1"
IN_FIGHT_REAL = os.environ.get("NHL94_FIGHT_REAL") == "2"   # held at 14 to start fights, the fighters' own once in one
TRACE = os.environ.get("NHL94_FIGHT_TRACE") == "1"
HANG = 3 * 60 * 60
LIMIT = 150000


def R(k):
    return BASE + SZ * k


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def snap(e, k):
    r = R(k)
    return dict(t3=s16(e.w(r + 0x44)), t2=e.w(r + 0x42), spa=e.w(r + 0x58), x=s16(e.w(r)), xv=s16(e.w(r + 0x28)),
                fr=e.w(r + 0x06), aip=bool(e.b(r + 0x63) & 2), pad=bool(e.b(r + 0x62) & 8), fight=bool(e.b(r + 0x63) & 1))


def boot(rom, out, seed):
    e = Emu(rom)
    G.to_setup(e, out)
    opts = dict(fight_F080=e.w(0xF080), pen=e.w(OPTPEN))
    e.setw(OPTPEN, 2)
    e.setw(OPTLINE, 1)
    e.setw(PERLEN, 0)
    if not G.into_play(e):
        return None, opts
    e.setl(SEED, (0x2545F491 * (seed + 1)) & 0xFFFFFFFF or 1)
    return e, opts


class Fight:
    """One fight followed frame by frame."""

    def __init__(self, f, ks, e):
        self.f0, self.ks = f, ks
        self.d = dict(f=f, period=e.w(GSP), clock=e.w(CLOCK), records=ks, teams=[k // 6 for k in ks],
                      rosters=[e.b(R(k) + 0x66) for k in ks], fgt=[e.b(R(k) + 0x74) for k in ks], pad=[snap(e, k)["pad"] for k in ks], start_t3=None,
                      hits=[], punches=[], grabs=[], charges=[0, 0], spa0=[snap(e, k)["spa"] for k in ks], frames=0)
        self.prev = [snap(e, k) for k in ks]
        self.pending = []                            # knock-backs waiting for their 16th frame
        self.max_t3 = [self.prev[0]["t3"], self.prev[1]["t3"]]

    def step(self, f, e):
        now = [snap(e, k) for k in self.ks]
        d = self.d
        if d.get("loser") is not None:                # decided: the records go on to other jobs
            d.setdefault("fall_frames", f - self.f0 - d["decided_f"])
            d["fall_frames"] = f - self.f0 - d["decided_f"]
            return now
        for i in (0, 1):
            p, n, o = self.prev[i], now[i], now[1 - i]
            if f - self.f0 < 40:
                self.max_t3[i] = max(self.max_t3[i], n["t3"])
            if n["t2"] & 0x8000 and not p["t2"] & 0x8000:
                d["charges"][i] += 1
            if n["spa"] != p["spa"]:
                if n["spa"] == HELD:
                    d["grabs"].append(dict(f=f - self.f0, by=1 - i))
                elif n["aip"] and n["t3"] == p["t3"] and n["spa"] not in d["spa0"]:
                    d["punches"].append(dict(f=f - self.f0, by=i, spa=n["spa"], t2=p["t2"],
                                             held_other=o["spa"] == HELD))
            if n["t3"] == -1 and p["t3"] - n["t3"] > 2:   # the winner's temp3 set to -1 at the knockout (.fall)
                continue
            if n["t3"] < p["t3"] and p["t3"] >= 0 and p["t3"] - n["t3"] <= 3:   # (not temp3's start being set)
                hit = dict(f=f - self.f0, victim=i, size=p["t3"] - n["t3"], t3_after=n["t3"], x=n["x"],
                           away=1 if n["x"] >= o["x"] else -1, victim_t2_before=p["t2"], victim_t2_after=n["t2"],
                           victim_held=p["spa"] == HELD)
                d["hits"].append(hit)
                self.pending.append((f + 16, i, hit))
                if n["t3"] < 0 and d.get("loser") is None:
                    d["loser"], d["decided_f"] = i, f - self.f0
        now_hits = [h for h in d["hits"] if h["f"] == f - self.f0]
        if len(now_hits) == 2 and all(h["t3_after"] < 0 for h in now_hits) and d["punches"]:
            # both below 0 in one frame: the knockout and the winner's temp3 set to -1 (.fall) at once, the winner on 0;
            # the winner is the one who threw the last punch (2026-12-17: home was named the loser every time)
            w = d["punches"][-1]["by"]
            d["hits"] = [h for h in d["hits"] if not (h["f"] == f - self.f0 and h["victim"] == w)]
            self.pending = [x for x in self.pending if not (x[0] == f + 16 and x[1] == w)]
            d["loser"], d["double_minus"] = 1 - w, True
        for t, i, hit in [x for x in self.pending if x[0] == f]:
            hit["knock16"] = (now[i]["x"] - hit["x"]) * hit["away"]
        self.pending = [x for x in self.pending if x[0] > f]
        self.prev = now
        d["frames"] = f - self.f0
        return now

    def finish(self, e):
        d = self.d
        d["start_t3"] = self.max_t3
        d.setdefault("loser", None)
        d["winner_team"] = None if d["loser"] is None else d["teams"][1 - d["loser"]]
        seq = [h["victim"] for h in d["hits"]]
        d["switches"] = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
        return d


def penalties(e, seen):
    out = []
    n = e.w(PENS)
    if 0 < n <= 240:
        while seen + 4 <= n:
            t, code, who = e.w(PENS + 2 + seen), e.b(PENS + 4 + seen), e.b(PENS + 5 + seen)
            seen += 4
            out.append(dict(period=t >> 14, sec=t & 0x3FFF, team=code >> 7, rule=code & 0x7F, roster=who))
    return out, seen


def ready(e, k, spa0):
    s = snap(e, k)
    return s["fight"] and s["t3"] >= 0 and not s["aip"] and s["spa"] != spa0 and e.w(PENCNTDWN) & 0x8000 == 0


def run_watch(e, ks, frames, hold_fn, idle_until=10 ** 9):
    """Frames from now with pad 1's presses from hold_fn(i); both fighters each frame. The other fighter is kept idle
    (his pfjoycon, pflags bit 3, set: the computer's punching skipped, no pad on him) until frame idle_until."""
    rows = []
    them = R(ks[1]) + 0x62
    for i in range(frames):
        e.setb(them, e.b(them) | 8 if i < idle_until else e.b(them) & ~8)
        e.run(1, hold=hold_fn(i))
        rows.append([snap(e, k) for k in ks])
    return rows


def trace(state_file, script, frames):
    """A saved ready state played with a press script: 'A@0:3,C@30:3' (button @ first frame : frames held); both
    fighters printed each frame."""
    meta = json.loads(Path(state_file).with_suffix(".json").read_text())
    e = Emu(meta["rom"])
    e.unserialize(Path(state_file).read_bytes())
    presses = [(b, int(a), int(n)) for b, rest in (x.split("@") for x in script.split(",") if x)
               for a, n in [rest.split(":")]]
    for i in range(frames):
        hold = [b for b, a, n in presses if a <= i < a + n]
        e.run(1, hold=hold)
        row = [snap(e, k) for k in (meta["me"], meta["them"])]
        print(i, hold, " | ".join("spa %04X fr %3d t3 %3d t2 %04X aip %d x %4d xv %6d" % (r["spa"], r["fr"], r["t3"], r["t2"],
                                                                                    r["aip"], r["x"], r["xv"]) for r in row))


def scenarios(e, me, them, spa0):
    """From a ready moment: each scenario played from the same state. me = pad 1's fighter."""
    base = e.serialize()
    ks = [me, them]
    out = []

    def summary(name, rows, extra=None):
        t2 = [r[0]["t2"] for r in rows]
        mine = [(j, rows[j - 1][1]["t3"] - rows[j][1]["t3"]) for j in range(1, len(rows))
                if rows[j][1]["t3"] < rows[j - 1][1]["t3"] and rows[j - 1][1]["t3"] >= 0]
        taken = [(j, rows[j - 1][0]["t3"] - rows[j][0]["t3"], rows[j - 1][0]["t2"], rows[j][0]["t2"])
                 for j in range(1, len(rows)) if rows[j][0]["t3"] < rows[j - 1][0]["t3"] and rows[j - 1][0]["t3"] >= 0]
        wound = [j for j, v in enumerate(t2) if v & 0x8000]
        res = dict(name=name, my_hits=mine, hits_taken=taken, wound_first=wound[0] if wound else None,
                   wound_last=wound[-1] if wound else None, wound_max=max((v & 0xFF) for v in t2),
                   bits=sorted({v & 0xE000 for v in t2}), spas=sorted({r[0]["spa"] for r in rows}),
                   t2_trace=[t2[j] for j in range(0, min(len(t2), 240), 5)])
        res.update(extra or {})
        out.append(res)

    for name, n in (("tap", 3), ("hold15", 15), ("hold30", 30), ("hold45", 45), ("hold60", 60), ("hold90", 90),
                    ("hold200", 200)):
        e.unserialize(base)
        rows = run_watch(e, ks, n + 90, lambda i, n=n: ["C"] if i < n else [])
        summary(name, rows, dict(held=n))
    for at in (8, 16, 24, 40, 60, 80):               # the other fighter let loose (the computer's) into the wind-up
        e.unserialize(base)
        rows = run_watch(e, ks, 220, lambda i: ["C"] if i < 110 else [], idle_until=at)
        summary(f"cancel_{at}", rows, dict(loose_at=at))
    for second in ("C", "B"):
        for wait in (0, 5, 10):
            e.unserialize(base)
            rows, at = [], None
            them_p = R(them) + 0x62
            for i in range(150):
                if at is None and i > 0 and rows[-1][1]["spa"] == HELD:
                    at = i
                hold = ["A"] if i < 3 else [second] if at is not None and at + wait <= i < at + wait + 3 else []
                e.setb(them_p, e.b(them_p) | 8)
                e.run(1, hold=hold)
                rows.append([snap(e, k) for k in ks])
            held_rows = [j for j, r in enumerate(rows) if r[1]["spa"] == HELD]
            their_punch = [j for j in range(1, len(rows)) if rows[j][1]["spa"] != rows[j - 1][1]["spa"]
                           and rows[j - 1][1]["spa"] == HELD]
            summary(f"grab_{second}_{wait}", rows, dict(grab_at=at, held_frames=len(held_rows),
                                                         held_span=[held_rows[0], held_rows[-1]] if held_rows else None,
                                                         their_spa_after_held=[rows[j][1]["spa"] for j in their_punch][:4]))
    e.unserialize(base)
    return out


def play(rom, out, games, first, person):
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    log = (out / ("person.jsonl" if person else "games.jsonl")).open("a")
    for seed in range(first, first + games):
        e, opts = boot(rom, out, seed)
        if e is None:
            log.write(json.dumps(dict(seed=seed, error="never reached play", options=opts)) + "\n")
            continue
        fights, done, cur, pens, seen = [], [], None, [], 0
        frame, mark, last, still, info = 0, 0, None, 0, dict(seed=seed, rom=Path(rom).name, options=opts)
        tested, real, ring = 0, {}, []
        glide, glides, lastspa, flag_on, flag_events = {}, [], {}, {}, []
        while frame < LIMIT and e.w(GSP) < 4:
            if frame % 60 == 0:
                e.setw(CONT1, 1 if person else 0)
                e.setw(CONT2, 0)
                if not person:
                    for k in range(12):
                        e.setb(R(k) + 0x62, e.b(R(k) + 0x62) & ~8)
            if IN_FIGHT_REAL:
                for k in range(12):
                    key = (k < 6, e.b(R(k) + 0x66))
                    if key not in real:                  # first seen: setplayer's value, before any hold
                        real[key] = e.b(R(k) + 0x74)
                    e.setb(R(k) + 0x74, real[key] if e.b(R(k) + 0x63) & 1 else 14)
            elif not REAL_RATINGS:
                for k in range(12):
                    e.setb(R(k) + 0x74, 14)
            for k in range(12):                         # gliders past the glide's table (NOSE4Web's freeze, 2026-12-17)
                r = R(k)
                spa, num, fl3 = e.w(r + 0x58), e.w(r + 0x5A), e.b(r + 0x64)
                was = glide.get(k)
                if spa == 0x050C and 8 <= num < 0x8000 and e.b(r + 0x35) != 0xFF:
                    if was is None:
                        glide[k] = dict(rec=k, f=frame, spanum=num, flag=bool(fl3 & 8), before=lastspa.get(k),
                                        period=e.w(GSP), clock=e.w(CLOCK), fo=[])
                    elif (e.w(0xBDA8), e.w(0xBDAC)) not in glide[k]["fo"]:      # both centres' pictures
                        glide[k]["fo"].append((e.w(0xBDA8), e.w(0xBDAC)))
                elif was is not None:
                    was["len"] = frame - was["f"]
                    glides.append(glide.pop(k))
                if spa != 0x050C:
                    lastspa[k] = spa
                on = bool(fl3 & 8)
                if on != flag_on.get(k, False):
                    flag_events.append((frame, k, on, spa, num))
                    flag_on[k] = on
            if TRACE and frame % 120 == 0:              # NHL94_FIGHT_TRACE=1: the last 10 s (real) of states in memory
                ring.append((frame, e.serialize()))
                del ring[:-5]
            state = (e.w(CLOCK), e.w(GSP), e.b(SCREEN), e.w(R(14)), e.w(R(14) + 0x14), e.w(R(0)), e.w(R(6)))
            mark = mark + 1 if state == last else 0
            last = state
            if mark > HANG:
                info["hang"] = dict(f=frame, clock=e.w(CLOCK), period=e.w(GSP), screen=e.b(SCREEN))
                e.screenshot(out / f"hang_{seed}.png")
                break
            c = e.w(CLOCK)
            still = still + 1 if c == getattr(play, "lc", None) else 0
            play.lc = c
            hold = ["START"] if still > 400 and cur is None and frame % 60 < 4 else []   # a screen or menu that waits
            ks = [k for k in range(12) if e.b(R(k) + 0x63) & 1]
            if cur is None and len(ks) == 2:
                cur = Fight(frame, ks, e)
                cur.d["banner_shot"] = len(fights) < 3
            if cur is not None:
                cur.step(frame, e)
                if cur.d.get("banner_shot") and frame - cur.f0 in (10, 30, 60, 90, 150, 300):
                    e.screenshot(out / f"fight_{seed}_{len(fights)}_{frame - cur.f0}.png")
                if person and not cur.d.get("tested") and tested < 6:
                    me = next((k for k in cur.ks if snap(e, k)["pad"] and k < 6), None)   # pad 1's (home)
                    if me is not None and ready(e, me, cur.d["spa0"][cur.ks.index(me)]):
                        them = cur.ks[1 - cur.ks.index(me)]
                        cur.d["tested"] = True
                        tested += 1
                        sd = out / "states"
                        sd.mkdir(exist_ok=True)
                        name = sd / f"ready_{Path(rom).stem}_{seed}_{len(fights)}.state"
                        name.write_bytes(e.serialize())        # at most 6 a run (tested < 6)
                        name.with_suffix(".json").write_text(json.dumps(dict(rom=str(rom), me=me, them=them)))
                        res = scenarios(e, me, them, cur.d["spa0"][cur.ks.index(me)])
                        log.write(json.dumps(dict(seed=seed, fight=len(fights), f=frame, me=me, them=them,
                                                  me_t3=snap(e, me)["t3"], them_t3=snap(e, them)["t3"],
                                                  scenarios=res)) + "\n")
                        log.flush()
                if not any(e.b(R(k) + 0x63) & 1 for k in cur.ks) and frame - cur.f0 > 30:
                    if cur.d.get("banner_shot"):
                        e.screenshot(out / f"fight_{seed}_{len(fights)}_end.png")
                    fights.append(cur.finish(e))
                    cur = None
            e.run(1, hold=hold)
            frame += 1
            got, seen = penalties(e, seen)
            for p in got:
                p["f"] = frame
                pens.append(p)
            if frame % 3600 == 0:
                lowload.breathe()
        if cur is not None:
            fights.append(cur.finish(e))
        info.update(frames=frame, done=e.w(GSP) >= 4, score=[e.w(0xC6DA), e.w(0xCA3E)], penalties=pens)
        info["glides"] = glides + list(glide.values())
        info["flag_events"] = flag_events[:400]
        if TRACE and max(e.w(0xC6DA), e.w(0xCA3E)) > 40:      # an end with nonsense in the score: keep the states before it
            for fr, st in ring:
                (out / f"trace_{seed}_{fr}.state").write_bytes(st)
        if not person:
            info["fights"] = fights
        else:
            info["fights_n"] = len(fights)
            info["fights"] = fights
        e.screenshot(out / f"end_{seed}.png")
        (out / ("person_games.jsonl" if person else "games.jsonl")).open("a").write(json.dumps(info) + "\n") \
            if person else log.write(json.dumps(info) + "\n")
        log.flush()
        print(json.dumps(dict(seed=seed, frames=frame, done=info["done"], fights=len(fights), hang=info.get("hang"))),
              flush=True)


def taps(rom, out, sdir, gap=19):
    """Pad 1's C held N frames, or tapped twice (2 frames, let go G frames, 2 frames), from each saved ready moment, the
    other fighter kept idle and held GAP px away: every frame from the press to each hit, and its size. One JSON list."""
    lowload.gentle()
    e, res = Emu(rom), []
    plans = [(f"hold{n}", n, [(0, n)]) for n in (*range(1, 13), 15, 20, 25, 28, 29, 30, 31, 32, 45, 60, 100, 118, 119,
                                                 120, 121, 125, 200)]
    plans += [(f"two_{g}", 2, [(0, 2), (2 + g, 4 + g)]) for g in range(1, 11)]
    for st in sorted(Path(sdir).glob("ready_*.state")):
        meta = json.loads(st.with_suffix(".json").read_text())
        rm, rt, base = R(meta["me"]), R(meta["them"]), st.read_bytes()
        for name, n, press in plans:
            for delay in (5, 10, 15, 20, 25, 30):
                e.unserialize(base)
                side, rows = 1 if s16(e.w(rt)) >= s16(e.w(rm)) else -1, []
                for i in range(delay + max(b for _, b in press) + 60):
                    e.setb(rt + 0x62, e.b(rt + 0x62) | 8)
                    x, y = s16(e.w(rm)), s16(e.w(rm + 0x14))
                    for at, v in ((0, x + side * gap), (0x1C, x + side * gap), (0x14, y), (0x20, y)):
                        e.setw(rt + at, v & 0xFFFF)
                    e.run(1, hold=["C"] if any(delay + a <= i < delay + b for a, b in press) else [])
                    me, them = snap(e, meta["me"]), snap(e, meta["them"])
                    rows.append((me["fr"], me["t2"], me["spa"], them["t3"]))
                hits = [(i - delay, rows[i - 1][3] - rows[i][3]) for i in range(1, len(rows)) if rows[i][3] < rows[i - 1][3]]
                res.append(dict(st=st.stem, plan=name, n=n, d=delay, hits=hits, frames=[r[0] for r in rows[delay:]],
                                t2=[r[1] for r in rows[delay:]]))
        lowload.breathe()
    Path(out).write_text(json.dumps(res))


if __name__ == "__main__":
    if sys.argv[1] == "taps":
        taps(*sys.argv[2:5])
        sys.exit()
    if sys.argv[1] == "trace":
        trace(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        sys.exit()
    play(sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else 0,
         sys.argv[1] == "person")
