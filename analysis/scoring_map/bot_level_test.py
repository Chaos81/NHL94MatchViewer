"""What a difficulty level (bot_level.py) does: the bot at LEVEL against itself at full strength, whole games, the level's
side Home in even games and Away in odd ones, a seed for each two games; manual goalies on both systems. One line a game.

python bot_level_test.py play genesis|snes LEVEL GAME OUT.jsonl [--lag=N]   (the lag, if not the level's own)
python bot_level_test.py report OUT.jsonl ..."""
import json
import os
import statistics as S
import sys

import lowload
from bot_level import Leveled


class Quiet:
    """A Genesis bot with its pad let go from a period's end to the next one's first faceoff, as online (bot_live.in_play):
    at the break a held direction moves the menu's line off the one START takes or opens a page START doesn't close, and
    the game never went on (9 of 80, 2026-12-18; letting go only after 400 frames still lost 5 games)."""

    def __init__(self, bot):
        self.bot, self.period, self.ran = bot, None, True

    def __getattr__(self, name):
        return getattr(self.bot, name)

    def step(self, m):
        per, clock = m.w(0xC466), m.w(0xC468)
        if per != self.period:
            self.ran = self.period is None              # a game's start state is already in play
            self.period = per
        if 0 < clock < 300 or m.w(0xC2EE) & 1:          # sf2faceoff: the first faceoff is being set up
            self.ran = True
        return self.bot.step(m) if self.ran and clock else []


def play(system, level, n, lag=None):
    lowload.gentle()
    seed, side = n // 2, n % 2
    if system == "genesis":
        import bot_run as R
        from emu import Emu
        from paths import WORK
        own = R.Bot
        R.Bot = lambda team, v: Quiet(Leveled(own(team, v), level, lag) if team == side else own(team, v))
        e = Emu(R.RETAIL)
        r = R.play(e, (WORK / f"bot_start_{seed % 16:02d}.state").read_bytes(), 0x9E3779B1 * (seed + 1) & 0xFFFFFFFF,
                   home=R.VERSION, away=R.VERSION)
        gf, sf, ok = r["score"], r["shots"], r["frames"] < R.MAX_FRAMES
    else:
        os.environ["NHL94_SNES_MANUAL"] = "1"
        import snes_bot_vs as V
        own = V.R.SnesBot
        V.R.SnesBot = lambda team, v, **kw: Leveled(own(team, v), level, lag) if team == side else own(team, v)
        r = V.game(str(V.R.SNES_ROM), seed, {}, {})
        gf, sf, ok = r["goals"], r["shots"], r["done"]
    return dict(system=system, level=level, lag=lag, game=n, ok=ok, gf=gf[side], ga=gf[1 - side], sf=sf[side], sa=sf[1 - side])


def report(files):
    by = {}
    for f in files:
        for r in map(json.loads, open(f)):
            if r["ok"]:
                by.setdefault((r["system"], r["level"], r["lag"]), []).append(r)
    for k in sorted(by, key=str):
        v = by[k]
        d = [r["gf"] - r["ga"] for r in v]
        print(f"{k[0]:8s} level {k[1]:3d} lag {k[2]}: {len(v)} games, goals {S.mean(r['gf'] for r in v):.2f} against "
              f"{S.mean(r['ga'] for r in v):.2f}, difference {S.mean(d):+.2f} +- {S.stdev(d) / len(d) ** .5 if len(d) > 1 else 0:.2f}, "
              f"shots {S.mean(r['sf'] for r in v):.1f} against {S.mean(r['sa'] for r in v):.1f}; won {sum(x > 0 for x in d)}, "
              f"lost {sum(x < 0 for x in d)}")


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(sys.argv[2:])
    else:
        lag_ = next((int(a[6:]) for a in sys.argv if a.startswith("--lag=")), None)
        row = play(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), lag_)
        with open(sys.argv[5], "a") as out:
            out.write(json.dumps(row) + "\n")
