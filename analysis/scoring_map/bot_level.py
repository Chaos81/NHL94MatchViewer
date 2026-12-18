"""A bot's difficulty, 0 to 100 (2026-12-18, the user: a number on the online bot's Discord command). 100 is the bot as it
is. Below that, on both systems, it plays what it decided some frames ago (slower reactions: LAGS), and its dials (bot.SKILL112: its goalie against a carrier coming in, also on a breakaway; on the Genesis the
right check for the weights too) go down to the same share. bot_level_test.py measures what each level does.
A few frames cost it a lot, its dekes and one-timers being timed to the frame: hence the small numbers."""
from collections import deque

LAGS = ((100, 0), (50, 4), (25, 8), (0, 16))    # (level, frames late), straight lines between


def lag_of(level):
    for (hi, a), (lo, b) in zip(LAGS, LAGS[1:]):
        if level >= lo:
            return round(a + (b - a) * (hi - level) / (hi - lo))
    return LAGS[-1][1]


def clamp(text):
    """A whole number from 0 to 100, or 100 for anything else."""
    try:
        return min(100, max(0, int(str(text).strip())))
    except ValueError:
        return 100


class Leveled:
    """A bot (bot.Bot or snes_bot.SnesBot) at a level; everything but step is the bot's own."""

    def __init__(self, bot, level, lag=None):
        self.bot, self.level = bot, level
        self.lag = lag_of(level) if lag is None else lag
        self.late = deque([[]] * self.lag)

    def set_level(self, level):
        """Another level from the next step on (the online bot's chat command)."""
        self.level, self.lag = level, lag_of(level)
        kept = list(self.late)[-self.lag:] if self.lag else []
        self.late = deque([[]] * (self.lag - len(kept)) + kept)

    def __getattr__(self, name):
        return getattr(self.bot, name)

    def step(self, m):
        if self.level >= 100 and not self.lag:
            return self.bot.step(m)
        import bot as B                         # the dials are the module's: set for this bot's step only
        was = {k: B.SKILL112[k] for k in ("cb", "gk", "gk_break")}
        for k in was:
            B.SKILL112[k] = min(was[k], self.level / 100)
        try:
            self.late.append(list(self.bot.step(m)))
        finally:
            B.SKILL112.update(was)
        return self.late.popleft()
