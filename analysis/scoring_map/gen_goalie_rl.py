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

    def step(self, ga, aa):
        """-> (obs, goal against, done, why)"""
        e = self.e
        if not self.taken:
            c = self.rec(self.car)
            if c[1] <= 120 and abs(c[0]) <= 70 and (self.take == "any" or c[3] > 0.2):
                self.take_goalie()
        h1, h2 = self.pads(ga if self.taken else 0, aa)
        for _ in range(STEP):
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
