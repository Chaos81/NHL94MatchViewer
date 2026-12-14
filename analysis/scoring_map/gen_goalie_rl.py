"""A learnt goalie and a learnt attacker for the last seconds of a rush, Genesis (2026-12-13, the user: skating side to
side close in he scores once past the bot's goalie, top people slide the goalie across early at the near post's risk;
a scripted attacker for it did not work: STUDY_NOTES).

The game is the retail ROM in the headless core. An episode starts from a moment of GENS Bot BASE against itself
where Away's carrier comes in on Home's net (`states`: a capped, compressed library in the work folder, one file);
Home's pad is put on its goalie, Away's pad has the carrier. Every STEP frames the goalie picks one of 9 pad
directions and the attacker one of 9 directions with or without C (no pass); the other skaters are the computer's.
It ends at a goal (attacker +1, goalie -1), when Away loses the puck, or after LIMIT frames.

  python gen_goalie_rl.py states OUT_NAME COUNT [GAMES] [FIRST]   collect COUNT moments (gentle); WORK/OUT_NAME.pkl
  python gen_goalie_rl.py speed STATES_NAME [EPISODES]            random pads against the bot's own goalie rule
                                                                  (bot.GK112: on the net-to-puck line, "depth" out)
  python gen_goalie_rl.py train RUN STATES[,STATES] ITERATIONS attacker|goalie|both [WORKERS] [EPISODES]
      PPO, two 64x64 networks (CPU); RUN/nets.pt (written over each iteration: resumes), RUN/train.jsonl a line an
      iteration: goals / episodes for each pairing played.
  python gen_goalie_rl.py sweep STATES[,STATES] RUSHES
      the user's side-to-side move as a script in 150 shapes against the bot's goalie rule; then the 8 best shapes
      against GOALIES (the rule with a lead, nearer the line, farther out), 3 x RUSHES each.
  python gen_goalie_rl.py replay STATES[,STATES] LIBRARY.json [MOVE|all] [RUSHES]
      people's recorded goals (gen_play_frames.py's library) played back press for press from their own starting
      spot and speed, against the computer's goalie, the bot's rule, and the goalie taken as the bot takes him.
  python gen_goalie_rl.py scenes STATES[,STATES] RUSHES KIND[,KIND]|all MATCH_FOLDER ...
      every person's goal of those kinds (scoring_moves.py's) in the folders' match files: its whole scene put into a
      moment of our own game (all skaters by role, speeds, facings, hands) and the pad played back by the recording's
      clock, against the three goalies. For the user's own recorded moves.
Kept: the states files, a run's nets.pt and train.jsonl."""
import math
import os
import pickle
import random
import sys
import time
import zlib

import bot
import gen_def_rollout as D
from bot import Bot
from bot_run import C2PLAYER, CONT2TEAM, MAX_FRAMES, RETAIL, SCORE
from emu import Emu
from lowload import breathe, gentle
from paths import WORK

BASE = D.BASE
R = D.R
C1PLAYER = C2PLAYER - 2                              # c1playernum (checked in Env.reset: the record with the person flag)
STEP, LIMIT, LOST = 3, 210, 12
DIRS9 = [None] + list(range(8))                      # an action's pad direction: none, or bot.pad's 0-7
N_GOALIE, N_ATTACK = 9, 18                           # the attacker: direction x (no C, C)


def collect(name, count, games, first=0):
    gentle()
    e = Emu(RETAIL)
    start = (WORK / "bot_start.state").read_bytes()
    out, raw = [], 0
    for g in range(first, first + games):
        seed = 0xC2B2AE35 * (g + 1) & 0xFFFFFFFF
        e.unserialize(start)
        e.setl(0xD066, seed)
        home, away = Bot(0, BASE), Bot(1, BASE)
        e.setw(CONT2TEAM, 2)
        k = next(k for k in range(6, 12) if e.b(R(k) + 0x35) == 4)
        e.setb(R(k) + 0x62, e.b(R(k) + 0x62) | 8)
        e.setw(C2PLAYER, k)
        f = quiet = still = 0
        clock, cool = None, 0
        while f < MAX_FRAMES and len(out) < count:
            f += 1
            c, per = e.w(0xC468), e.w(0xC466)
            still = still + 1 if (per, c) == clock else 0
            clock = (per, c)
            tied = e.w(SCORE[0]) == e.w(SCORE[1])
            if per >= 3 and not tied or c == 0 and still > 120 and (per >= 3 or per == 2 and not tied):
                break
            if e.b(0xFFF7) != 0:
                quiet += 1
                e.run(1, hold=(["START"] if quiet % 90 < 4 else []))
                continue
            quiet = 0
            if still > 500:
                e.run(4, hold=["START"])
                still = 0
                continue
            cool -= 1
            o = D.owner(e)
            if cool <= 0 and o is not None and 6 <= o < 12 and e.b(R(o) + 0x62) & 8:
                gk = next((q for q in range(6) if e.b(R(q) + 0x35) == 0), None)
                if gk is not None:
                    ny = 264 if D.sw(e, R(gk) + 0x14) > 0 else -264
                    y, x = D.sw(e, R(o) + 0x14), D.sw(e, R(o) + 0x00)
                    vy = D.sw(e, R(o) + 0x2A) / 4096
                    if 50 <= abs(ny - y) <= 130 and abs(x) <= 90 and vy * (1 if ny > 0 else -1) > 0.3:
                        s = e.serialize()
                        raw += len(s)
                        out.append(zlib.compress(s, 6))
                        cool = 150
            e.run(1, hold=home.step(e), hold2=away.step(e))
            if f % 600 == 0:
                breathe()
        print(f"game {g + 1}: {len(out)} moments, {sum(map(len, out)) / 1e6:.1f} MB compressed ({raw / 1e6:.0f} MB raw)", flush=True)
        if len(out) >= count:
            break
    with open(WORK / f"{name}.pkl", "wb") as fh:
        pickle.dump(out, fh)
    print("written", f"{name}.pkl", len(out))


class Env:
    def __init__(self, states):
        self.e = Emu(RETAIL)
        self.states = [zlib.decompress(s) for s in states]

    def reset(self, i, seed):
        e = self.e
        e.unserialize(self.states[i % len(self.states)])
        e.setl(0xD066, seed)
        self.gk = next(q for q in range(6) if e.b(R(q) + 0x35) == 0)
        self.taken = False
        if self.take is None:
            self.take_goalie()
        self.s = 1 if D.sw(e, R(self.gk) + 0x14) > 0 else -1     # the way in, on the screen
        self.ny = 264 * self.s
        self.car = next(q for q in range(6, 12) if e.b(R(q) + 0x62) & 8)
        self.score = (e.w(SCORE[0]), e.w(SCORE[1]))
        self.f, self.lost = 0, 0
        return self.obs()

    take = None      # None: Home's pad on its goalie from the start; "bot": when bot.GK112 would take him (the carrier
                     # within 120 of the goal line, 70 of the middle and coming in at 0.2+ a frame), the computer's
                     # goalie until then; "any": the same without the coming-in test

    def take_goalie(self):
        e = self.e
        me = next((q for q in range(6) if e.b(R(q) + 0x62) & 8), None)
        if me is not None and me != self.gk:              # Home's pad to its goalie
            assert e.w(C1PLAYER) == me, (e.w(C1PLAYER), me)
            e.setb(R(me) + 0x62, e.b(R(me) + 0x62) & ~8)
        e.setb(R(self.gk) + 0x62, e.b(R(self.gk) + 0x62) | 8)
        e.setw(C1PLAYER, self.gk)
        self.taken = True

    def rec(self, k):
        e, r, s = self.e, R(k), self.s
        return (s * D.sw(e, r), abs(self.ny - D.sw(e, r + 0x14)), s * D.sw(e, r + 0x28) / 4096, s * D.sw(e, r + 0x2A) / 4096)

    def obs(self):
        """Seen from the attack (x across, out from the goal line, speeds across and in): the carrier, the goalie, the
        puck, the nearest Home skater from the carrier; the carrier's hand and the frame."""
        e = self.e
        c, g, p = self.rec(self.car), self.rec(self.gk), self.rec(14)
        best = (999.0, 0.0, 0.0)
        for q in range(6):
            if q != self.gk and e.b(R(q) + 0x35) != 0xFF:
                d = self.rec(q)
                best = min(best, (math.hypot(d[0] - c[0], d[1] - c[1]), d[0] - c[0], d[1] - c[1]))
        left = e.b(R(self.car) + 0x76) & 1
        return [c[0] / 60, c[1] / 100, c[2] / 3, c[3] / 3, g[0] / 30, g[1] / 30, g[2] / 3, g[3] / 3,
                (p[0] - c[0]) / 15, (p[1] - c[1]) / 15, p[2] / 6, p[3] / 6, D.sw(e, R(14) + 0x18) / 20,
                min(best[0], 150) / 100, max(-1.5, min(1.5, best[1] / 100)), max(-1.5, min(1.5, best[2] / 100)),
                1.0 if left else -1.0, self.f / LIMIT]

    def pads(self, ga, aa):
        s = self.s
        out = []
        for a in (ga, aa % 9):
            d = DIRS9[a]
            # an action's direction is in the attack's frame (0: in at the net): turned half round when the net is
            # at the bottom of the screen
            out.append([] if d is None else bot.pad(d if s > 0 else (d + 4) % 8))
        # C_MAX: no shot from farther out than this (two runs settled for a slapshot at the rush's first frame)
        shoot = aa >= 9 and (not C_MAX or abs(self.ny - D.sw(self.e, R(self.car) + 0x14)) <= C_MAX)
        return out[0], out[1] + (["C"] if shoot else [])

    def place(self, out, across, v_across, v_in):
        """The carrier put somewhere else, with a speed (our own copy of the game, poked): a recorded move's start."""
        e, r, s = self.e, R(self.car), self.s
        e.setw(r + 0x00, int(round(s * across)) & 0xFFFF)
        e.setw(r + 0x14, int(round(self.ny - s * out)) & 0xFFFF)
        e.setw(r + 0x28, int(round(s * v_across * 4096)) & 0xFFFF)
        e.setw(r + 0x2A, int(round(s * v_in * 4096)) & 0xFFFF)

    def step(self, ga, aa, frames=STEP, raw2=None):
        """-> (obs, goal against, done, why)"""
        e = self.e
        if not self.taken and self.take != "never":
            c = self.rec(self.car)
            if c[1] <= 120 and abs(c[0]) <= 70 and (self.take == "any" or c[3] > 0.2):
                self.take_goalie()
        h1, h2 = self.pads(ga if self.taken else 0, aa)
        if raw2 is not None:
            h2 = raw2
        for _ in range(frames):
            if e.b(0xFFF7) != 0:
                return self.obs(), 0, True, "stopped"
            e.run(1, hold=h1, hold2=h2)
            self.f += 1
            sc = (e.w(SCORE[0]), e.w(SCORE[1]))
            if sc != self.score:
                return self.obs(), int(sc[1] > self.score[1]), True, "goal" if sc[1] > self.score[1] else "own"
            o = D.owner(e)
            self.lost = 0 if o is not None and 6 <= o < 12 else self.lost + 1
            if o is not None and o < 6:
                return self.obs(), 0, True, "taken"
            if o is not None and 6 <= o < 12 and o != self.car:
                self.car = o
        if self.lost > LOST * 6 or self.f >= LIMIT:
            return self.obs(), 0, True, "time" if self.f >= LIMIT else "loose"
        return self.obs(), 0, False, ""


def rule_goalie(ob, depth=14.0, tol=2.5, lead=0.0, lead_out=60.0, side=0.8):
    """The bot's own goalie (bot.GK112): to the spot `depth` out on the line from the net's middle to the puck;
    `lead`: the puck taken `lead` frames on across while the carrier is within lead_out and skating mostly sideways
    (bot.py's gk_cfg lead / lead_side)."""
    cx, cout, px, pout = ob[0] * 60, ob[1] * 100, ob[8] * 15, ob[9] * 15
    ux, uo = cx + px, cout + pout                       # the puck: across, out
    vx, vy = ob[2] * 3, ob[3] * 3
    if lead and cout <= lead_out and abs(vx) >= side and abs(vx) > abs(vy):
        ux += lead * vx
    L = math.hypot(ux, uo) or 1
    d = min(depth, L / 2)
    tx, to = d * ux / L, d * uo / L
    gx, go = ob[4] * 30, ob[5] * 30
    if math.hypot(tx - gx, to - go) <= tol:
        return 0
    # direction 0 is in at the net (out shrinking): out grows with -dy
    return 1 + bot.dir_to(tx - gx, -(to - go))


def speed(name, episodes):
    states = pickle.load(open(WORK / f"{name}.pkl", "rb"))
    env = Env(states)
    rng = random.Random(1)
    t0, frames, why, goals, moved = time.time(), 0, {}, 0, 0.0
    for ep in range(episodes):
        ob = env.reset(rng.randrange(len(states)), rng.getrandbits(32))
        g0 = ob[4]
        done = False
        aa = rng.randrange(N_ATTACK)
        while not done:
            if rng.random() < 0.3:
                aa = rng.randrange(N_ATTACK)
            ob, ga, done, w = env.step(rule_goalie(ob), aa)
        frames += env.f
        goals += ga
        why[w] = why.get(w, 0) + 1
        moved += abs(ob[4] - g0) * 30
    dt = time.time() - t0
    print(f"{len(states)} states; {episodes} episodes, {frames} frames in {dt:.1f} s: {frames / dt:.0f} frames a second, "
          f"{episodes / dt:.1f} episodes a second; a random attacker scored {goals}; ends {why}; the goalie moved {moved / episodes:.1f} across an episode")


LOOK = float(os.environ.get("NHL94_RL_LOOK", 25))


# --- the side-to-side move, scripted on the attacker's pad (the user's description), in shapes
def sweep_attack(ob, st, out, x0, past, aim):
    """To the spot x0 off the middle on his own side and `out` from the goal line, then straight across; one step of C
    (a tap: STEP frames) once `past` the goalie across (or 30 past the middle), the pad then `aim` (0 across and in,
    1 across, 2 in); across on to the end. st: the script's state (a dict, empty at the start)."""
    cx, cout, gx = ob[0] * 60, ob[1] * 100, ob[4] * 30
    if "side" not in st:
        st.update(side=1 if cx >= 0 else -1, phase="go", t=0)
    sd = st["side"]
    st["t"] += 1
    vin = ob[3] * 3                                    # his speed in at the net, a frame
    ahead = cout - vin * LOOK                          # where his speed takes him (two tries ran on into the goalie:
    if st["phase"] == "go":                            # a skater does not stop when the pad turns)
        tx = sd * x0
        if ahead > out + 5 and st["t"] < 60:
            return 1 + bot.dir_to(tx - cx, -(out - cout))
        st["phase"] = "across"
    if st["phase"] == "across" and ((cx - gx) * -sd >= past or cx * -sd >= 30):
        st["phase"] = "shot"
        st["at"] = (round(cout), round(cx - gx))
        d = bot.dir_to(-sd, 1) if aim == 0 else bot.dir_to(-sd, 0) if aim == 1 else 0
        return 9 + 1 + d
    return 1 + bot.dir_to(-sd, -1 if ahead < out - 4 else 1 if ahead > out + 8 else 0)


_TOOK = [0, 0]


def _sweep(job):
    shape, goalie, n, seed = job
    import numpy as np
    rng = np.random.default_rng(seed)
    goalie = dict(goalie)
    _env.take = goalie.pop("take", None)
    goals = shots = 0
    for ep in range(n):
        ob = _env.reset(int(rng.integers(1 << 30)), int(rng.integers(1 << 32)))
        st, done, goal = {}, False, 0
        while not done:
            ob, goal, done, why = _env.step(rule_goalie(ob, **goalie), sweep_attack(ob, st, *shape))
        goals += goal
        shots += "at" in st
        _TOOK[0] += _env.taken
        _TOOK[1] += 1
        if ep % 20 == 19:
            breathe()
    return shape, goals, shots, n


def sweep(names, n, goalies, top=None, workers=5):
    """Every shape of the move against the base goalie (top None), or the `top` shapes given against each of goalies."""
    from itertools import product
    from multiprocessing import Pool
    shapes = top or list(product((18, 25, 32, 40, 50), (35, 50), (-6, 0, 6, 12, 20), (0, 1, 2)))
    with Pool(workers, initializer=_init, initargs=(names,)) as pool:
        for gname, g in goalies.items():
            res = pool.map(_sweep, [(sh, g, n, 1234) for sh in shapes], chunksize=1)
            res.sort(key=lambda r: -r[1])
            tot = sum(r[1] for r in res), sum(r[3] for r in res)
            print(f"goalie: {gname}: {len(res)} shapes x {n} rushes; all shapes together {100 * tot[0] / tot[1]:.1f}% scored", flush=True)
            for sh, goals, shots, m in res[:12 if top is None else len(res)]:
                print(f"   out {sh[0]}, from {sh[1]} off the middle, C {sh[2]} past the goalie, aim {('across and in', 'across', 'in')[sh[3]]}: "
                      f"{100 * goals / m:5.1f}% scored ({goals} of {m}; the shot taken in {100 * shots / m:.0f}%)", flush=True)
    return res


def replay(names, library, move, n, modes=("never", None, "bot"), only=None):
    """People's recorded moves played back press for press (analysis/gen_play_frames.py's library: per sample out,
    across, speeds, ..., d-pad side, d-pad in, C, mirrored to a left-hander, then the presses after the release). For
    each goal: the carrier of a moment in alone is placed where the recording starts, with its speed, and the pad
    follows the recording a frame a sample; n rushes a goal for each way of Home's goalie: "never" the computer's,
    None the bot's rule from the start, "bot" taken as the bot takes him. -> rows (goal index, mode, goals, n)."""
    import json

    import numpy as np
    global _env
    if _env is None:
        _init(names)
    T = [t for t in json.loads(open(library).read()) if move in (None, t.get("move"))]
    if only is not None:
        T = [T[i] for i in only]
    rows = []
    for k, t in enumerate(T):
        press = [r[6:9] for r in t["fr"]] + [list(p) for p in t["post"]]
        r0 = t["fr"][0]
        for mode in modes:
            _env.take = mode
            rng = np.random.default_rng(k * 7 + 1)
            goals = 0
            for ep in range(n):
                ob = _env.reset(int(rng.integers(1 << 30)), int(rng.integers(1 << 32)))
                hm = 1 if ob[16] > 0 else -1
                _env.place(r0[0], hm * r0[1], hm * r0[2], r0[3])
                done, goal, i = False, 0, 0
                while not done and i < len(press) + 90:
                    side, din, c = press[i] if i < len(press) else (0, 0, 0)
                    a = (1 + bot.dir_to(hm * side, din)) if side or din else 0
                    ob, goal, done, why = _env.step(rule_goalie(ob), a + (9 if c else 0), frames=1)
                    i += 1
                goals += goal
            rows.append((k, mode, goals, n))
        breathe()
    return rows, T


def replay_report(rows, T, modes=("never", None, "bot")):
    name = {"never": "the computer's goalie", None: "the bot's rule from the start", "bot": "taken as the bot takes him"}
    for mode in modes:
        r = [x for x in rows if x[1] == mode]
        g, n = sum(x[2] for x in r), sum(x[3] for x in r)
        print(f"{name[mode]}: {100 * g / max(1, n):.1f}% of {n} replays scored ({len(r)} recorded goals; "
              f"{sum(1 for x in r if x[2])} of them scored at least once; the best {max((x[2] / x[3] for x in r), default=0) * 100:.0f}%)")
    best = sorted((x for x in rows if x[1] == "never"), key=lambda x: -x[2])[:6]
    for k, _, g, n in best:
        per = {m: next(x[2] for x in rows if x[0] == k and x[1] == m) for m in modes}
        r0 = T[k]["fr"][0]
        print(f"   goal {k} (from {r0[0]:.0f} out, {r0[1]:.0f} across; {len(T[k]['fr'])} samples): " + ", ".join(f"{name[m]} {per[m]} of {n}" for m in modes))


# --- a recorded goal's whole scene put into the game and its presses played back (for the user's own recordings)
BITS = (("UP", 1), ("DOWN", 2), ("LEFT", 4), ("RIGHT", 8), ("B", 16), ("C", 32))
TURN = {"UP": "DOWN", "DOWN": "UP", "LEFT": "RIGHT", "RIGHT": "LEFT"}
DIG = "0123456789abcdefghijklmnopqrstuvwxyz"


def scene(m, sh, back=int(os.environ.get("NHL94_RL_BACK", 75))):
    """From a match file and one of its shots: the start sample, each record's place, speed, facing and hand there,
    the shooter's record, and his team's pad sample by sample to 60 samples after the shot."""
    sys.path.insert(0, str(WORK.parent / "NHL94_Viewer" / "tools"))
    import xg
    f, T = sh["f"], sh["team"]
    t, pos, own = m["t"], m["pos"], m["owner"]
    k = own[f - 1] if own[f - 1] is not None and own[f - 1] >= 0 else None
    if k is None or k // 6 != T:
        return None
    q0 = f - 1
    while q0 > 0 and own[q0 - 1] == k and t[f] - t[q0 - 1] <= back * 1000 / 60:
        q0 -= 1
    if t[f] - t[q0] < 400:                             # under 24 frames of carrying before the shot: no move to replay
        return None
    pads = m.get("pad") if m.get("padTeam") == T else m.get("pad2") if m.get("pad2Team") == T else None
    if not pads:
        return None
    q1 = min(len(t) - 1, f + 60)
    dt = max(1.0, (t[q0 + 2] - t[q0]) / (1000 / 60))
    recs = {}
    for r in range(12):
        x, y = pos[(q0 * 12 + r) * 2], pos[(q0 * 12 + r) * 2 + 1]
        x2, y2 = pos[((q0 + 2) * 12 + r) * 2], pos[((q0 + 2) * 12 + r) * 2 + 1]
        role = m["role"][q0 * 12 + r]
        if role not in "012345":
            continue
        fc = m["facing"][q0 * 12 + r]
        recs[r] = dict(x=x, y=y, vx=(x2 - x) / dt, vy=(y2 - y) / dt, role=int(role), face=int(fc) if fc.isdigit() else 0,
                       left=m["mirror"][q0 * 12 + r] == "0")
    return dict(recs=recs, shooter=k, team=T, top=bool(xg.attacks_top(m, f, T)), t=[t[q] - t[q0] for q in range(q0, q1 + 1)],
                pad=[pads[q] for q in range(q0, q1 + 1)], shot_at=t[f] - t[q0], gctl=sh.get("gctl"), move=sh.get("move"))


def play_scene(env, sc, state, seed, goalie=None):
    """The scene set in a moment of our own game (every skater placed by role, the recorded shooter on the carrier),
    the pad played back by the recording's clock; -> (goal, why, frames)."""
    e = env.e
    ob = env.reset(state, seed)
    sg = env.s * (1 if sc["top"] else -1)              # the recording turned half round when its net is the other one
    T = sc["team"]
    away = {e.b(R(q) + 0x35): q for q in range(6, 12) if q != env.car and e.b(R(q) + 0x35) != 0xFF}
    home = {e.b(R(q) + 0x35): q for q in range(6) if e.b(R(q) + 0x35) != 0xFF}
    for r, d in sc["recs"].items():
        q = env.car if r == sc["shooter"] else (away if r // 6 == T else home).get(d["role"])
        if q is None:
            continue
        a = R(q)
        e.setw(a + 0x00, int(round(sg * d["x"])) & 0xFFFF)
        e.setw(a + 0x14, int(round(sg * d["y"])) & 0xFFFF)
        e.setw(a + 0x28, int(round(sg * d["vx"] * 4096)) & 0xFFFF)
        e.setw(a + 0x2A, int(round(sg * d["vy"] * 4096)) & 0xFFFF)
        e.setb(a + 0x55, (d["face"] + (4 if sg < 0 else 0)) % 8)
        e.setb(a + 0x76, (e.b(a + 0x76) & ~1) | (1 if d["left"] else 0))
    ts, pad = sc["t"], sc["pad"]
    i, j, done, goal, why = 0, 0, False, 0, ""
    while not done and i < ts[-1] * 60 / 1000 + 90:
        while j + 1 < len(ts) and ts[j + 1] <= i * 1000 / 60:
            j += 1
        w = pad[j] if i * 1000 / 60 <= ts[-1] else 0
        h2 = [(TURN.get(n, n) if sg < 0 else n) for n, b in BITS if w & b and n != "B"]
        ob, goal, done, why = env.step(rule_goalie(ob, **(goalie or {})), 0, frames=1, raw2=h2)
        i += 1
    return goal, why, i


def scenes(names, folders, n, kinds=("cross-crease",), gctl=None, modes=("never", None, "bot")):
    """Every person's goal of the kinds in the folders' Genesis match files, its scene replayed n times a mode."""
    import json
    from pathlib import Path

    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import scoring_moves as SM
    global _env
    if _env is None:
        _init(names)
    name = {"never": "the computer's goalie", None: "the bot's rule from the start", "bot": "taken as the bot takes him"}
    tot = {m: [0, 0, 0, 0] for m in modes}
    for folder in folders:
        for sf in sorted(Path(folder).glob("*.summary.json")):
            d = json.loads(sf.read_text())
            if d.get("system") != "genesis":
                continue
            m = SM.load(sf.with_name(sf.name.replace(".summary.json", ".js")))
            for sh in m["shotList"]:
                if sh.get("kind") != "shot" or not sh.get("human") or sh.get("result") != "goal":
                    continue
                if gctl and sh.get("gctl") != gctl or kinds and SM.classify(m, sh) not in kinds:
                    continue
                sc = scene(m, sh)
                if sc is None:
                    continue
                rng = np.random.default_rng(sh["f"])
                line = []
                for mode in modes:
                    _env.take = mode
                    g = sum(play_scene(_env, sc, int(rng.integers(1 << 30)), int(rng.integers(1 << 32)))[0] for _ in range(n))
                    tot[mode][0] += g
                    tot[mode][1] += n
                    tot[mode][2] += 1
                    tot[mode][3] += g > 0
                    line.append(f"{name[mode]} {g}/{n}")
                print(f"  {sf.name[:15]} goal at sample {sh['f']} (recorded on: {sh.get('gctl')}): " + "; ".join(line), flush=True)
                breathe()
    for mode in modes:
        g, k, goals, some = tot[mode]
        print(f"{name[mode]}: {100 * g / max(1, k):.1f}% of {k} replays scored; {some} of {goals} recorded goals scored at least once")


GOALIES = {"base (14 out on the puck's line)": {}, "lead 6": {"lead": 6.0}, "lead 12": {"lead": 12.0}, "lead 20": {"lead": 20.0},
           "8 out": {"depth": 8.0}, "8 out, lead 12": {"depth": 8.0, "lead": 12.0}, "20 out": {"depth": 20.0}}


# --- learning: two small networks (PPO), the episodes played by worker processes with the weights as numpy arrays
OBS, HID = 18, 64
C_MAX = float(os.environ.get("NHL94_RL_CMAX", 0))
ALONE = float(os.environ.get("NHL94_RL_ALONE", 0))
C_BIAS = float(os.environ.get("NHL94_RL_CBIAS", 0))     # the attacker's C actions start this much less likely (a first run shot at once: half its steps were C)
_env = None


def _init(names):
    global _env
    gentle()
    states = []
    for n in names:
        states += pickle.load(open(WORK / f"{n}.pkl", "rb"))
    _env = Env(states)
    if ALONE:                                         # only moments with no Home skater within ALONE of the carrier
        keep = [st for i, st in enumerate(_env.states) if _env.reset(i, 1)[13] * 100 >= ALONE]
        _env.states = keep


def forward(W, ob):
    import numpy as np
    h = np.tanh(W[0] @ ob + W[1])
    h = np.tanh(W[2] @ h + W[3])
    o = W[4] @ h + W[5]
    return o[:-1], o[-1]                              # logits, value


def act(W, ob, rng, greedy=False):
    import numpy as np
    lg, v = forward(W, ob)
    lg = lg - lg.max()
    p = np.exp(lg)
    p /= p.sum()
    a = int(p.argmax()) if greedy else int(rng.choice(len(p), p=p))
    return a, float(np.log(p[a] + 1e-12)), float(v)


def _episodes(job):
    """job: (goalie weights or None for the bot's rule, attacker weights or None for a random pad, episodes, seed,
    greedy) -> per episode (goal, why, frames, goalie steps, attacker steps); a step: (obs, action, logp, value)."""
    import numpy as np
    WG, WA, n, seed, greedy = job
    rng = np.random.default_rng(seed)
    out = []
    for ep in range(n):
        ob = _env.reset(int(rng.integers(1 << 30)), int(rng.integers(1 << 32)))
        gs, as_, done, goal, why = [], [], False, 0, ""
        aa = 0
        while not done:
            o = np.asarray(ob, np.float32)
            if WG is None:
                ga = rule_goalie(ob)
            else:
                ga, lp, v = act(WG, o, rng, greedy)
                gs.append((o, ga, lp, v))
            if WA is None:
                aa = int(rng.integers(N_ATTACK)) if rng.random() < 0.3 else aa
            else:
                aa, lp, v = act(WA, o, rng, greedy)
                as_.append((o, aa, lp, v))
            ob, goal, done, why = _env.step(ga, aa)
        out.append((goal, why, _env.f, gs, as_))
        if ep % 20 == 19:
            breathe()
    return out


def train(run, names, iters, mode, workers=5, per=160):
    """mode: attacker (against the bot's rule goalie) | goalie (against the attacker in RUN's file, frozen) | both
    (each against the other's current network or, a third of the batches, an older copy / the rule)."""
    import json

    import numpy as np
    import torch
    from multiprocessing import Pool

    from paths import RUNS
    out = RUNS / run
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(1)
    torch.set_num_threads(1)

    def net(n):
        return torch.nn.Sequential(torch.nn.Linear(OBS, HID), torch.nn.Tanh(), torch.nn.Linear(HID, HID), torch.nn.Tanh(),
                                   torch.nn.Linear(HID, n + 1))

    nets = {"goalie": net(N_GOALIE), "attacker": net(N_ATTACK)}
    if C_BIAS:
        with torch.no_grad():
            nets["attacker"][-1].bias[9:18] -= C_BIAS
    opts = {k: torch.optim.Adam(v.parameters(), lr=3e-4) for k, v in nets.items()}
    ck = out / "nets.pt"
    it0, pool_old = 0, {"goalie": [], "attacker": []}
    if ck.exists():
        d = torch.load(ck, weights_only=False)
        for k in nets:
            nets[k].load_state_dict(d[k])
        it0, pool_old = d["it"], d.get("old", pool_old)
        print("resumed at iteration", it0, flush=True)
    W = lambda k: [p.detach().numpy().copy() for p in nets[k].parameters()]   # noqa: E731
    learn = {"attacker": mode in ("attacker", "both"), "goalie": mode in ("goalie", "both")}
    rng = np.random.default_rng(it0 + 7)

    def update(k, eps, sign):
        """PPO on the side's steps; the return of every step of an episode is sign * goal (no discount: 70 steps)."""
        obs, acts, lps, vals, rets = [], [], [], [], []
        for goal, steps in eps:
            for o, a, lp, v in steps:
                obs.append(o), acts.append(a), lps.append(lp), vals.append(v), rets.append(sign * goal)
        if not obs:
            return 0.0
        obs = torch.tensor(np.stack(obs))
        acts, lps = torch.tensor(acts), torch.tensor(lps)
        rets, vals = torch.tensor(rets, dtype=torch.float32), torch.tensor(vals, dtype=torch.float32)
        adv = rets - vals
        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
        n = len(obs)
        for _ in range(4):
            perm = torch.randperm(n)
            for i in range(0, n, 2048):
                b = perm[i:i + 2048]
                o = nets[k](obs[b])
                lg, v = o[:, :-1], o[:, -1]
                dist = torch.distributions.Categorical(logits=lg)
                ratio = torch.exp(dist.log_prob(acts[b]) - lps[b])
                pl = -torch.min(ratio * adv[b], torch.clamp(ratio, 0.8, 1.2) * adv[b]).mean()
                loss = pl + 0.5 * ((v - rets[b]) ** 2).mean() - 0.01 * dist.entropy().mean()
                opts[k].zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(nets[k].parameters(), 0.5)
                opts[k].step()
        return float(dist.entropy().mean().detach())

    with Pool(workers, initializer=_init, initargs=(names,)) as pool, open(out / "train.jsonl", "a") as log:
        for it in range(it0, it0 + iters):
            t0 = time.time()
            cur = {k: W(k) for k in nets}
            jobs, kinds = [], []
            for w in range(workers):
                g, a = cur["goalie"], cur["attacker"]
                gk = ak = "current"
                if mode == "attacker":
                    g, gk = None, "rule"
                elif mode == "both" and rng.random() < 0.34:
                    if rng.random() < 0.5:                      # the attacker meets another goalie
                        g, gk = (None, "rule") if not pool_old["goalie"] or rng.random() < 0.4 else (pool_old["goalie"][rng.integers(len(pool_old["goalie"]))], "old")
                    elif pool_old["attacker"]:                  # the goalie meets an older attacker
                        a, ak = pool_old["attacker"][rng.integers(len(pool_old["attacker"]))], "old"
                jobs.append((g, a, per, int(rng.integers(1 << 31)), False))
                kinds.append((gk, ak))
            res = pool.map(_episodes, jobs)
            ge, ae, stat = [], [], {}
            for (gk, ak), eps in zip(kinds, res):
                key = f"{ak} attacker on {gk} goalie"
                st = stat.setdefault(key, [0, 0])
                for goal, why, fr, gs, as_ in eps:
                    st[0] += goal
                    st[1] += 1
                    if gk == "current":
                        ge.append((goal, gs))
                    if ak == "current":
                        ae.append((goal, as_))
            ent = {}
            if learn["attacker"]:
                ent["attacker"] = update("attacker", ae, 1.0)
            if learn["goalie"]:
                ent["goalie"] = update("goalie", ge, -1.0)
            if it % 25 == 24:
                for k in nets:
                    if learn[k]:
                        pool_old[k] = (pool_old[k] + [W(k)])[-12:]
            torch.save(dict(it=it + 1, old=pool_old, **{k: v.state_dict() for k, v in nets.items()}), ck)
            row = dict(it=it + 1, s=round(time.time() - t0, 1), ent={k: round(v, 2) for k, v in ent.items()},
                       **{k: [v[0], v[1]] for k, v in stat.items()})
            log.write(json.dumps(row) + "\n")
            log.flush()
            if it % 5 == 4 or it == it0:
                print(row, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "train":
        train(sys.argv[2], sys.argv[3].split(","), int(sys.argv[4]), sys.argv[5], *(int(x) for x in sys.argv[6:8]))
    elif sys.argv[1] == "replay":
        gentle()
        mv = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "all" else None
        replay_report(*replay(sys.argv[2].split(","), sys.argv[3], mv, int(sys.argv[5]) if len(sys.argv) > 5 else 40))
    elif sys.argv[1] == "scenes":
        gentle()
        kinds = tuple(sys.argv[4].split(",")) if sys.argv[4] != "all" else None
        scenes(sys.argv[2].split(","), sys.argv[5:], int(sys.argv[3]), kinds)
    elif sys.argv[1] == "take":
        # does the bot's rule for taking its goalie miss a carrier who skates across (not "coming in")?
        from itertools import product
        shapes = list(product((25, 32, 40), (50, 80), (0, 12), (0,)))
        sweep(sys.argv[2].split(","), int(sys.argv[3]),
              {"on the goalie from the start": {}, "taken by the bot's rule (coming in)": {"take": "bot"},
               "taken at any heading": {"take": "any"}}, top=shapes)
    elif sys.argv[1] == "sweep":
        names = sys.argv[2].split(",")
        best = sweep(names, int(sys.argv[3]), {"base (14 out on the puck's line)": {}})
        sweep(names, int(sys.argv[3]) * 3, GOALIES, top=[r[0] for r in best[:8]])
    elif sys.argv[1] == "states":
        collect(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 40, int(sys.argv[5]) if len(sys.argv) > 5 else 0)
    else:
        speed(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 300)
