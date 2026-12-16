"""A scripted NHL '94 player (Genesis), 2026-10-31: the user's scoring moves played by rules read from the game's
memory each frame. It plays Home on pad 1 against the computer; bot_run.py plays whole games with it in the harness.
Reads only (any object with the emulator's b / w / sw readers), so the same bot can later drive RetroArch through a
virtual pad.

Offence (the bot's skater has the puck): the deke (SCORING_GENESIS_DEKES; deke_run.py plan "best", the set-ups that
scored 82-96% standing in): skate to the gate (45 to the attacker's left, 140 up the ice: 124 out from the goal line),
then up and right at the net drifting toward the middle; once within D of the goalie swing the d-pad up and left,
and `lag` frames later tap C with Left held (a wrist shot at that side). Left-handers D 60, lag 10; right-handers
D 60, lag 13. A carrier caught off the gate's line (too far up the ice or across) circles back out to it. Under
pressure (an opponent within PRESSURE, ahead of him) inside the attacking zone he takes the Down slapshot instead;
in his own half he keeps going. In close (200+ up the ice) off the deke's line, a wrist shot at the half of the net
away from the goalie. After a shot he chases the rebound. Our goalie with the puck (manual goalies) passes it out.
Versions (Bot(team, version)): 1 the above; 2 adds the one-timer (a teammate open in the slot with a clear lane: B
toward him, C while the puck travels) and skips the deke when a defender is near its line (slapshot instead); 3 the
one-timer with every deke; 4 3 with the deke's entry steered onto the standing set-up's path (on the
lane by the red line, 0.5 a frame across toward the middle at the gate, 0.77 at the swing: bot_deke_check.py found
the deke needs it) and no slapshot under pressure before the gate; 5 real one-timers (C as the pass arrives); 6 the
deke re-timed with everyone on the ice; 7-8 (work in progress, STUDY_NOTES "A scripted bot") the EA
Special (EA) in place of the deke: skate its line, release at the EA runs' best spot, follow up at the near post (8
swings out to the wing to come in on the line); 9 is 6 with a left-hander slowed by a defender at the swing (under
1.3 a frame up the ice, one within 25) passing or wrist-shooting instead; 10 is 9 taking the puck around his own net (not into its back) and veering
up and away from an opponent closing in ahead before the gate (fewer dekes: worse); 11 is 9 with only the
way around his own net; 12 is 11 with a right-hander who comes up the right
side deking there (mirrored, DEKE12R); 13 is 11 (not 12) with the one-timer as people play
it (the pass from 100 up the ice, to a receiver within 100 of the goal line and 70 of the middle, 39-110 across); 14 is 13 with people's
limits on the pass (the passer within 120 of the goal line, the pass under 130 long, no defender within 20 of
the receiver); 15 is 14 passing only to a receiver within 40 of the
middle with the goalie drawn 4+ toward the passer's side; 16 is 15 without the slapshot under pressure and
with the close-in wrist shot from 170 up the ice (WRIST16; a limit across, cutting in to the middle first, scored
less the narrower it was); 17 is 16 with, in close and off the middle, the slapshot wind-up that
drops the goalie, released at his own side (CLOSE17); 18 is 16 (not 17) with a carry that begins in the middle of the zone
going straight up the ice to the wrist shot; 19 is 18 chasing its own rebounds; 20 is 16 (not 17-19) with the faceoff B-mash only just
after a faceoff drop; 21 is 20 with the CB check; 22 is 21 with the defence's
numbers from DEF22 (env NHL94_DEF); 23 is 22 covering the
slot in our end (SLOT23); 24-26 are 22 (16's offence) with
one offence change each: 24 the right-hander's deke on the right (12's), 25 no one-timer passes, 26 (the default) a looser
deke entry; 27 is 26 looser still, 28 is 26 with 24's right-side deke; 29 is 26 with people's
one-timer set-up (low on one side, across: LOW29), checked before the wrist shot; 30 is 26 with a relief pass to an open
teammate when a defender closes in ahead (RELIEF30). 39 is 32 passing out of a check (2026-11-07, CHECK39): when an
opponent skater is bursting at him and due to reach him in 6-16 frames, a pass to an open teammate (relief_mate) at
once, as check_pass_timing.py found best (B as the burst begins, the pass away 0.10-0.25 s real before contact).
40 (2026-11-11, the user: a bot that plays like people, for simulations) is 32 carrying the puck as people do
(people_carry, PEOPLE40; analysis/carry_profile.py): a hold time drawn from people's by zone, then a pass to an open
teammate (the one-timer pass in the attacking zone), the slapshot from the slot or the point, the dump-in at their line;
and it bursts in to check again. 41 is 40 shooting less (in the attacking zone only after the hold, and then only
now and then: PEOPLE41), the one-timer pass more often and less narrowly, and the burst check from farther out (DEF41).
42 is 41 hitting off the puck when a teammate is on the carrier, the long burst only near the boards, and no poke
from point-blank (DEF42; for its penalties and people's big hits). 43 is 42 checking a man on the boards from his
inside, outward, as the game's board check needs (DEF43, board_hit). 44 is 43 without pokes, shooting once two
holds in the attacking zone have run out, and dumping in more often (PEOPLE44). 45 is 44 with fewer, safer passes
(PEOPLE45) and more body checks (DEF45), toward the expert coaches' numbers. 46 is 45 without 32's slot passes (the
one-timer pass only from people_carry) and with the CB check on purpose (DEF46). 47 is 46 offering the one-timer
whenever a teammate is open across the slot (a safer open_mate) and with fewer CB checks (PEOPLE47, DEF47). 48 is
47 with 32's slot pass back and open_mate on people's one-timer spots and coverage (PEOPLE48). 49 is 48 without 32's
slot pass (48: 9.1 one-timer tries a game, 1.2 goals; experts 5.0 / 1.8): the one-timer only from people_carry's offer.
50 is 49 offering it less often and only with the goalie drawn toward the passer's side (PEOPLE50).
51 is 50 with the overnight sweep's best settings (bot_sweep.py, sweep1, 2026-11-12: SWEEP1).
52 is 51 ramming the carrier on some approaches (no gap, no C: people's plain-contact knockdowns) and hitting off
the puck from farther and more often (DEF52; check_profile.py): fewer checks (16.5 a game against 51's 20.4).
53 is 51 with people's pokes: one B press per approach at a slow carrier coming at it (DEF53; knockdown_approach.py).
54 is 53 shooting from where people do: the slapshot only within PEOPLE54 "slap_out" of the goal line, "slap" of
the time (51 slapped from 89-174 out, 35%: 4.9 shots a game from 80-130 out, none scored; people 2.9).
55 is 54 slapping by the shooter's Shot Power, as people do (PEOPLE55): seldom with a weak shot, from the point
with a big one.
56 is 55 slapping where people do (40-110 out, the slot; 150 for big shooters), also in place of 32's wrist shot
(PEOPLE56; scoring_moves.py: people slap 45 of 83 slot shots, the bot 12 of 88, none of its 76 slot wrist shots in).
57 is 56 waiting for the goalie to be off the shooting line before 32's shot from the slot or in close (PEOPLE57).
58 is 57 taking the slapshot skating across, aimed at the far post (the user's tip; PEOPLE58).
59 is 58 winding the slapshot up as long as people do, and starting it only with the goalie off the line (PEOPLE59).
60 is 59 with two plays drawn now and then on entering the attacking zone: version 8's EA Special, and the
cross-crease (PLAYS60).
61 is 60 with the cross-crease run as people skate it: set up wide near the dot, then across at a steady distance
out (CROSS61; the trace of 60's: it drove at the net, crossed slowly and lost the puck in the crease, 24 of 26).
72 is 68 with the second sweep's best settings (bot_sweep.py, sweep68, 2026-11-28: SWEEP68, the one-timer's C later and
its receiver farther out); the default since 2026-11-29 (69-71 were 68's experiments, not adopted).
62 is 61 after the user's games against it (2026-11-12): the goalie passes out at once to an open teammate, no
retreat out of the attacking zone, and strong shooters cutting across the slot slap at the far post (PLAY62).
Without the puck: at a faceoff mash B with the d-pad toward his own net; otherwise skate at the carrier from his
goal side (or at a loose puck's spot a few frames ahead), burst-check (C) when close and closing, poke (B) from
POKE; B also switches when a teammate is much nearer the puck. The goalie is the computer's.

Positions in the attacker's view: ax = s x, ay = s y, s = +1 attacking the top net (y +268), -1 the bottom."""
import math

# the version bot_run.py, bot_live.py and the web page (play_bot/) play unless told otherwise (103 since 2026-12-10: 99 with the slapshot's aim in screen directions at the bottom net, SLAP103; 99 from 2026-12-09, 89 from 2026-12-07;
# the history in bot_run.py's VERSION line)
DEFAULT_VERSION = 114         # 2026-12-12 (the user): 112 noticing a person in goal who stops its close shots, then a swerve across the slot or a one-timer pass on 15% of attacks (WISE114; level with 112 in 24 pairs at 40%); 112: 110 taking its goalie against a carrier coming in (GK112); 24 pairs against 110: +2.31 +- 0.41 goals a game
SNES_VERSION = 99           # the SNES bot's base (snes_bot.py; 103's screen-direction aim not yet tested on the SNES)

BASE, SZ = 0xB04A, 0x80
PUCK = 14
PUCKC = 0xB7AA
NET_Y = 264
DIRS = ["UP", ["UP", "RIGHT"], "RIGHT", ["DOWN", "RIGHT"], "DOWN", ["DOWN", "LEFT"], "LEFT", ["UP", "LEFT"]]
ARRIVE = int(__import__("os").environ.get("NHL94_ARRIVE") or 14)   # version 5: the one-timer's C this many frames before the pass arrives
PRESSURE = 24          # units (3 to a foot)
POKE = 26
DEKE = {"L": dict(D=60, lag=10), "R": dict(D=60, lag=13)}
# version 6: re-timed with every skater on the ice (the runs' timings were found with the others taken off, and then a
# right-hander turns faster): 24 tries each, left-handers 23 (lag 10: 20), right-handers 23 (lag 13: 1)
DEKE6 = {"L": dict(D=60, lag=13), "R": dict(D=60, lag=16)}
if __import__("os").environ.get("NHL94_DEKE_SHIFT"):           # test: "dD,dlag" added to DEKE6 (both hands)
    _dd, _dl = map(int, __import__("os").environ["NHL94_DEKE_SHIFT"].split(","))
    DEKE6 = {h: dict(D=v["D"] + _dd, lag=v["lag"] + _dl) for h, v in DEKE6.items()}
# version 12: the right-hander's deke on the right side, mirrored (swing up and right, C with Right): the deke runs'
# swing at 85, C 13 frames on; with everyone on the ice 12 of 12 (bot_deke_check.py, NHL94_DEKE_SIDE=right)
DEKE12R = {"R": dict(D=85, lag=13), "L": dict(D=85, lag=13)}
GATE = (-45, 140)
SHOOT_ANIMS = (0x07FC, 0x092E)       # the shooting swing (genesis.py "shoot")
LANE = (40, -55)        # version 4: on the lane (55 to the left) by 40 up the ice
# version 7: the EA Special (SCORING_GENESIS_EA, ea_run.py BEST17): the release spot (a right-hander from his left;
# mirrored for a left-hander) and the line he skates in on, per net (s: +1 the top net). Top: 23 ft out, 28 ft to the
# side, in at 45 degrees; bottom: 17 ft out, 29 ft to the side, at the middle of the goal line. 1.7 a frame; the first
# shot aimed across (Right for him), the follow-up at the near post
EA = {1: dict(R=(-84, 196), u=(0.7071, 0.7071)), -1: dict(R=(-88, 212), u=(0.8608, 0.5087))}
EA_SPEED = 1.7
WRIST_AIM = __import__("os").environ.get("NHL94_WRIST_AIM") or "mid"   # the wrist shot's aim: mid (the far side, middle height:
# best), low, high, near (the goalie's side), none (nothing held)
# version 22: the defence's numbers (21's by default): poke within poke, burst within burst every `every` frames, the
# goal-side spot gap in front of the carrier toward our net, switch (B) when a teammate is `switch` nearer; env
# NHL94_DEF="poke,burst,every,gap,switch" (the long test plan's block 2)
DEF22 = dict(poke=26, burst=45, every=30, gap=14, switch=50)
# version 33 (2026-11-01, penalties: tripping is the bot's most-called foul after roughing; a poke trips the carrier
# whenever the poker's body touches him while facing him): 32 with no poke closer than `lo` (B only between lo and the
# poke range, so the stick reaches without the body); env NHL94_POKE33="lo"
POKE33 = float(__import__("os").environ.get("NHL94_POKE33") or 16)
# version 34 (2026-11-01, special teams: power plays score 61%): 32 that clears the puck when shorthanded, in our own
# half with an opponent within `press` (999: always), a shot up the ice with C held `hold` frames; env NHL94_PK34=
# "press,hold"
PK34 = dict(zip(("press", "hold"), map(float, (__import__("os").environ.get("NHL94_PK34") or "40,3").split(","))))
# version 35 (2026-11-01): 32 that pokes only when the carrier isn't closing on him faster than `close` a frame (a
# poke trips whenever the bodies touch, and 33's later poke still tripped); env NHL94_POKE35="close"
POKE35 = float(__import__("os").environ.get("NHL94_POKE35") or 0.4)
# version 36 (2026-11-01): 32 on the penalty kill: shorthanded, with the carrier within `zone` of our goal line, he
# holds the slot `hold` out from our net on the line to the carrier (23's cover, at even strength no gain) instead of
# chasing; env NHL94_PK36="zone,hold"
PK36 = dict(zip(("zone", "hold"), map(float, (__import__("os").environ.get("NHL94_PK36") or "150,40").split(","))))
if __import__("os").environ.get("NHL94_DEF"):
    DEF22 = dict(zip(("poke", "burst", "every", "gap", "switch"),
                     map(float, __import__("os").environ["NHL94_DEF"].split(","))))
# version 23: covering the slot in our end (the carrier within `zone` of our goal line: stand `hold` out from our net
# on the line to him); env NHL94_SLOT="zone,hold"
SLOT23 = dict(zone=140, hold=55)
if __import__("os").environ.get("NHL94_SLOT"):
    SLOT23 = dict(zip(("zone", "hold"), map(float, __import__("os").environ["NHL94_SLOT"].split(","))))
# version 26's looser deke entry (half-width of the gate, across speed from / to, up-ice speed above); 27 looser still
# version 37: cover an open man in our slot when a teammate is nearer the carrier by `margin` and the carrier is
# within `zone` of our goal line; stand `off` from him toward the carrier; env NHL94_COVER37="zone,margin,off"
COVER37 = dict(zip(("zone", "margin", "off"), map(float, (__import__("os").environ.get("NHL94_COVER37") or "175,10,10").split(","))))
# version 38: B to the goal-side teammate when we are `behind` farther from our net than the carrier and a teammate
# is nearer our net within `line` of the carrier's line to it; env NHL94_GOAL38="behind,line"
GOAL38 = dict(zip(("behind", "line"), map(float, (__import__("os").environ.get("NHL94_GOAL38") or "20,40").split(","))))
LOOSE = {False: (26, 0.0, 1.1, 1.2), True: (36, -0.2, 1.3, 1.0)}
# version 29: the low one-timer set-up (the carrier within out of the goal line and side off the middle; the
# receiver rmin-rmax out); env NHL94_LOW29="out,side,rmin,rmax"
LOW29 = dict(out=90, side=28, rmin=25, rmax=110)
if __import__("os").environ.get("NHL94_LOW29"):
    LOW29 = dict(zip(("out", "side", "rmin", "rmax"), map(float, __import__("os").environ["NHL94_LOW29"].split(","))))
# version 30: the relief pass (an opponent within press ahead, the carrier past `from` up the ice; the receiver with no
# opponent within open, the pass under len); env NHL94_RELIEF30="press,from,open,len"
RELIEF30 = dict(press=24, **{"from": -300}, open=30, len=150)
# version 39: passing out of a check: an opponent skater within `dist`, closing on the carrier at `closing`+ a frame,
# due in `tmin`-`tmax` frames; not in close (up the ice under `ay`, where the bot shoots); env NHL94_CHECK39
CHECK39 = dict(dist=70, closing=1.2, tmin=6, tmax=16, ay=170)
if __import__("os").environ.get("NHL94_CHECK39"):
    CHECK39 = dict(zip(("dist", "closing", "tmin", "tmax", "ay"),
                       map(float, __import__("os").environ["NHL94_CHECK39"].split(","))))
# version 40: people's carry (people_carry): hold medians in frames by zone, pass chances by zone, the one-timer,
# slapshot and dump-in chances, people_mate's limits; env NHL94_PEOPLE40 as JSON to override any of them
# (first try, 1 game: pass 0.85 / 0.7 / 0.55, dump 0.5, open 30: own-zone carries 48% passes (people 74%), neutral
# 27% (57%) with 50% ending in a shot or dump (19%): passes made likelier, a teammate open from 25, fewer dumps)
PEOPLE40 = {"hold": {"def": 74, "neu": 94, "att": 53}, "pass": {"def": 0.95, "neu": 0.9, "att": 0.6}, "ot": 0.5,
            "slap": 0.35, "dump": 0.25, "open": 25, "len": 220, "back": 40}
# version 41 (40's step 2): in the attacking zone no shot before the hold runs out, then the shot only with "shoot"
# (while holding he skates as 32, only no shot starts; a prime chance in close is always taken); the one-timer pass more often ("ot") and on 13-14's limits (not
# 15's narrow ones); the burst check from farther out (DEF41: within "burst", every "every" frames, closing at "rate"+
# a frame); env NHL94_PEOPLE41 / NHL94_DEF41 as JSON
# (first try, 1 game: holding at the top of the circle, shoot 0.45: 9 attempts a team-game, xG 0.03 a shot, 22
# giveaways: he shot from far out and lost it there; now he skates as 32 does while holding, only the shot is held
# back, and a prime chance (past "prime" up the ice, within it across) is always taken)
# version 42 (41's step 3, penalties and big hits): off_puck_hit (a teammate nearer the carrier by "margin": the
# nearest opponent without the puck within "reach" of me and "zone" of our goal line; C within "burst"); the long
# burst only at a carrier past "wallx" across or "wally" along (near the boards), else "open_burst"; no poke closer
# than POKE33 (the trip); env NHL94_DEF42 as JSON
DEF42 = {"margin": 25, "reach": 90, "zone": 300, "burst": 55, "every": 15, "wallx": 95, "wally": 250, "open_burst": 45}
if __import__("os").environ.get("NHL94_DEF42"):
    DEF42.update(__import__("json").loads(__import__("os").environ["NHL94_DEF42"]))
# version 43 (42's step 2, big hits): board_hit at a target past "wall" across within "reach": from "inside" nearer the
# middle, C within "burst" once nearer the middle than him by "side"+; env NHL94_DEF43 as JSON
DEF43 = {"wall": 95, "reach": 120, "inside": 30, "side": 6, "burst": 50, "every": 10}
if __import__("os").environ.get("NHL94_DEF43"):
    DEF43.update(__import__("json").loads(__import__("os").environ["NHL94_DEF43"]))
# version 44 (43's step 2: penalties and possession): no pokes; in the attacking zone the shot once "draws" holds
# have run out with nothing on; the dump-in more often ("dump"); env NHL94_PEOPLE44 as JSON
PEOPLE44 = {"draws": 2, "dump": 0.5}
if __import__("os").environ.get("NHL94_PEOPLE44"):
    PEOPLE44.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE44"]))
# version 45 (44's step 2: experts' passing and checking; expert_profile.py: 85-90% coaches 43.5 passes a game, 65%
# completed, 31 checks; 44: 55.6, 49%, 18): people_mate's teammate open by "open", the pass under "len", within "lane"
# of the lane, the pass chances "pass"; the burst from "open_burst" every "every" frames closing at "rate"+ (no pokes)
PEOPLE45 = {"pass": {"def": 0.8, "neu": 0.7, "att": 0.55}, "open": 40, "len": 170, "back": 30, "lane": 22}
DEF45 = {"every": 10, "open_burst": 60, "rate": 0.8}
if __import__("os").environ.get("NHL94_DEF45"):
    DEF45.update(__import__("json").loads(__import__("os").environ["NHL94_DEF45"]))
if __import__("os").environ.get("NHL94_PEOPLE45"):
    PEOPLE45.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE45"]))
# version 46 (the diagnosis: 32's slot passes reached the meant mate 14%, people-style 63%; people's CB checks land
# 43%): no 32-style slot pass or left-hander's bail-out pass (one-timer passes only from people_carry's offer), and
# the CB check, B a few frames into the burst, "cb" of the bursts
DEF46 = {"cb": 0.35}
# version 47 (46's step 2): the one-timer offer every "every" frames in the attacking zone with chance "offer", to a
# receiver open by "open" with the lane clear by "lane" (open_mate's other limits as 41's); CB on "cb" of the bursts
PEOPLE47 = {"every": 6, "offer": 0.35, "open": 35, "lane": 20}
DEF47 = {"cb": 0.2}
if __import__("os").environ.get("NHL94_DEF47"):
    DEF47.update(__import__("json").loads(__import__("os").environ["NHL94_DEF47"]))
# version 48: 47 with 32's slot pass back (it made the one-timers: 41 4.8 tries a game) and open_mate on people's
# one-timer spots: the receiver "out" from the goal line and within "mid" of the middle, the pass "across" and under
# "len", the receiver open by "open", the lane clear by "lane"
# version 50: 49 with the goalie drawn "drawn"+ toward the passer's side before the pass across, offered "offer"
PEOPLE50 = {"drawn": 4, "offer": 0.2}
if __import__("os").environ.get("NHL94_PEOPLE50"):
    PEOPLE50.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE50"]))
PEOPLE48 = {"out": (30, 140), "mid": 60, "across": (30, 130), "len": 170, "open": 15, "lane": 5}
if __import__("os").environ.get("NHL94_PEOPLE48"):
    PEOPLE48.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE48"]))
if __import__("os").environ.get("NHL94_PEOPLE47"):
    PEOPLE47.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE47"]))
if __import__("os").environ.get("NHL94_DEF46"):
    DEF46.update(__import__("json").loads(__import__("os").environ["NHL94_DEF46"]))
PEOPLE41 = {"shoot": 0.6, "ot": 0.8, "prime": (200, 40)}
DEF41 = {"burst": 70, "every": 15, "rate": 1.0}
if __import__("os").environ.get("NHL94_PEOPLE41"):
    PEOPLE41.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE41"]))
if __import__("os").environ.get("NHL94_DEF41"):
    DEF41.update(__import__("json").loads(__import__("os").environ["NHL94_DEF41"]))
if __import__("os").environ.get("NHL94_PEOPLE40"):
    PEOPLE40.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE40"]))
if __import__("os").environ.get("NHL94_RELIEF30"):
    RELIEF30 = dict(zip(("press", "from", "open", "len"),
                        map(float, __import__("os").environ["NHL94_RELIEF30"].split(","))))
# version 17: the close-in wind-up (in close past ay up the ice, more than side off the middle, C held hold frames);
# env NHL94_CLOSE17="ay,side,hold"
CLOSE17 = dict(ay=200, side=20, hold=12)
# version 16: the close-in wrist shot's zone (within mid of the middle, past ay up the ice); env NHL94_WRIST16="mid,ay"
WRIST16 = dict(mid=140, ay=170)                     # 140: no limit across (best: below)
EA_TUNE = dict(wing=-110, turnL=80, turnR=105, look=20)   # version 8's approach (bot_ea_check.py "wing"; env
import os as _os                                           # NHL94_EA_TUNE="wing,turnL,turnR,look")
if _os.environ.get("NHL94_CLOSE17"):
    CLOSE17 = dict(zip(("ay", "side", "hold"), map(float, _os.environ["NHL94_CLOSE17"].split(","))))
if _os.environ.get("NHL94_WRIST16"):
    WRIST16 = dict(zip(("mid", "ay"), map(float, _os.environ["NHL94_WRIST16"].split(","))))
if _os.environ.get("NHL94_EA_TUNE"):
    EA_TUNE = dict(zip(("wing", "turnL", "turnR", "look"), map(float, _os.environ["NHL94_EA_TUNE"].split(","))))


def rec(k):
    return BASE + k * SZ


def pad(d):
    """Screen direction 0-7 (0 up, clockwise) to buttons."""
    v = DIRS[d % 8]
    return list(v) if isinstance(v, list) else [v]


def dir_to(dx, dy):
    """The nearest of the 8 screen directions toward (dx, dy) (y up the screen)."""
    return round(math.degrees(math.atan2(dx, dy)) / 45) % 8


# version 51: sweep1's best setting (bot_sweep.py, 24 games, score 1.91 against version 50's 2.31): the one-timer's C
# 17 frames before the pass arrives, its receiver at most 100 out, offered 0.1 of the checks, no goalie-drawn test,
# a CB check on 0.3 of the bursts, a shot from 0.4 of the holds in the attacking zone. An env override of any of these
# (bot_sweep.env_for's names) is kept.
SWEEP1 = {"arrive": 17, "out": 100, "offer": 0.1, "drawn": 0, "cb": 0.3, "shoot": 0.4}
# sweep68 (2026-11-28, bot_sweep.py with NHL94_SWEEP_VERSION=68, checks out of the score): the best confirmed setting,
# the one-timer's C 23 frames before the pass arrives and the receiver up to 120 out; version 72 plays it.
SWEEP68 = dict(SWEEP1, arrive=23, out=120)


# version 52 (check_profile.py, 2026-11-12: coaches rated 80%+ knock down 17.3 a game with the skater they control,
# 3.9 of them by plain contact (no check animation) and 6.0 off the puck; the bot 12.4, 0.9 and 3.6): within "ram" of
# the carrier and closing at "rate"+, on "share" of approaches, skate straight at where he will be ("lead" frames on),
# no gap and no C; off_puck_hit with "reach", "zone" and "every" in place of DEF42's; env NHL94_DEF52 as JSON
DEF52 = {"ram": 70, "rate": 1.0, "share": 0.5, "lead": 4, "reach": 130, "zone": 400, "every": 8}
if __import__("os").environ.get("NHL94_DEF52"):
    DEF52.update(__import__("json").loads(__import__("os").environ["NHL94_DEF52"]))


# version 53 (knockdown_approach.py, 2026-11-12: coaches rated 80%+ knock down 3.4 a game with a B press, 4% of them
# called; the poker in front of the man he trips, facing him (52 of 78), 26 away at the press (20 on the carrier), the
# man slow; 44 and on never poke: 31-43 held B on and off every frame within dp "poke" of the carrier, many pokes an
# approach, and tripping was 44 of their 148 penalties): within "poke" of the carrier, him slower than "slow" and moving
# toward me (his heading within "facing" degrees of me), one B press, at most one every "gap" frames, on "share" of
# approaches; env NHL94_DEF53 as JSON
DEF53 = {"poke": 28, "slow": 1.6, "facing": 75, "gap": 60, "share": 0.6}
# version 86 (2026-12-07, the user: no hustling back on defence with C): the controlled skater, up the ice from the
# carrier (more than "behind" farther from our net) and more than "clear" from him, skates for his goal side and
# taps C (a speed burst along his travel) every "every" frames while moving (over "speed") within "head" degrees of
# that way. People: behind the play 29% of the time, C 40 a minute (real) there; version 84 (one game against the
# user): 57%, 13
BACK86 = {"behind": 10, "clear": 60, "every": 30, "speed": 0.5, "head": 45}
# version 87: as 86, C every "every" frames (people's rate behind the play, 86 burst twice as often); and with a
# teammate goal-side of the carrier (not farther up the ice than he is) nearer the puck's spot "ahead" frames on than
# I am by "margin", a B tap (the game gives control on the release to the skater nearest that spot: people switch 16
# times a minute (real) from behind the play, 73% to a goal-side skater; 86 3.4) at most every "gap" frames
CHASE116 = {"far": 35, "every": 30}
OPEN116 = {"out": 150, "away": 35, "off": 25, "wide": 15, "slope": 0.9}
# EVADE119 (2026-12-15, a trial; the user on the SNES bot: "no self-preservation: easy to knock down with a check
# because it doesn't avoid oncoming defenders"): carrying, one of theirs closing at "closing" or more and due in
# tmin-tmax frames (CHECK39's test), farther out than "out" from their goal line: skate square to his line, the side
# that keeps us going up the ice, for "hold" frames
EVADE119 = {"dist": 70, "closing": 1.2, "tmin": 4, "tmax": 16, "out": 60, "hold": 10}
SWITCH87 = {"every": 60, "ahead": 16, "margin": 10, "gap": 20}
# version 88 (2026-12-07): the wrist shot's side. 32's 'away from the goalie' took his side of the net's middle; the
# bot's 162 wrist shots of cmp_v87 played out by tools/xg with every stick direction (runs/wrist_rules.py): as held
# 0.130 a shot, the best of nine 0.217; the side away from him measured from the line puck -> net middle at his depth,
# middle height, 0.198 (people's held 0.182, this rule 0.192). Also in place of 61's cross-crease high aim
# 16 games on 87's seeds: xG a wrist shot 0.145 -> 0.201; goalie 8+ off the line scored 14 of 76 -> 18 of 62, but on
# the line 7 of 88 -> 2 of 106 (the side flips on small offsets there): version 89 keeps 32's aim on the line
AIM88 = {"off": 8}
# version 90 (2026-12-07, the user after a game against 89: a slapshot across should be released with the puck lined
# up just inside the far post; past it is the worst). The puck across the net at the release, along the shooter's
# motion (u: far post +18), people's slapshots moving across: 0-10 scored 44%, 10-18 23%, past 30 22%, near half 18%;
# version 89's: 20 of 24 past 30 (none in, xG 0.075): its 36-frame wind-up carries the puck ~40 across. A slapshot
# across (over 'moving' a frame) starts only with u now + 'k' x wind-up x speed across within 'band'; short of it the
# carrier waits (shot75's across slapshot), past it no slapshot (runs/slap_line.py)
SLAP90 = {"moving": 0.3, "k": 1.0, "band": (0, 14)}
# version 91 (2026-12-07, the user: set up in the slot more often, but not just sit there: cut off one-timer passes
# while watching for the slapshot). The carrier within 'zone' of our goal line and a teammate nearer him by 'margin':
# the controlled skater skates (no C) for the pass lane from the carrier to his teammate nearest the slot spot ('slot_out'
# out, the middle), 'lane_at' from that man toward the carrier, kept within 'hold' of the slot spot; with the carrier
# within 'press' of the slot spot, the goal-side rules as before. People when not the nearest to the carrier: within 40
# of the slot 36% of the time, in that pass lane 15%; version 89 14%, 11%; in the user's game against it 0%, 6%
# (runs/slot_lane.py). 86-87's backcheck took a slot defender back out to the carrier in the corner ("behind the play")
SLOT91 = {"zone": 130, "slot_out": 35, "margin": 10, "press": 60, "lane_at": 30, "hold": 40, "there": 5}
# version 92 (2026-12-07, the user: it seldom scores or even tries a deke skating in on goal with no defender near).
# In on goal alone (60-200 out, within 80 of the middle, moving in over 0.4 a frame; no skater of theirs within 'near'
# nor goal-side within 'ahead'): people (974 such chances) shot 39%, passed 34%, lost it 15%, scored 8% a chance, the deke
# their most common shot (101, 26 in); version 89 (117) shot 26%, passed 36%, lost 26%, 3% (runs/alone_in.py), its deke
# only from the gate's exact entry. 92 drops the passes and set-ups then and skates the deke's lane to the gate (a
# right-hander already on the right mirrored, DEKE12R; people dekes from either side alike: 29% / 28%), entering on
# version 26's loose test; past the gate's line, the wrist shot. A defender closing in before the deke ends it.
ALONE92 = {"out": (60, 200), "mid": 80, "in": 0.4, "near": 45, "ahead": 90}
# version 100 (2026-12-09, the user on the web page: dekes a little off the spot failed; bot_deke_check NHL94_DEKE_DX: a
# right-hander 16/16 on the spot, 11/16 at 12 off, 1/16 at 24 off; 99 started within LOOSE's 26): the deke only within
# "tol" of the spot ("spot" added to GATE[0] by hand), steered onto it with gain "gain" (99: 0.03) on the way in
ALIGN100 = {"tol": 8, "gain": 0.06, "spot": {"R": 2, "L": -4}}   # spots: bot_deke_check 32 a hand at -9..+6 (R 32/32 at 0 and +3, L 19 and
# version 101 (2026-12-09, the user: people go in meaning to deke and change their mind when a defender gets too close,
# the goalie charges, or the angle is wrong): the breakaway deke started within 16 of its spot (99's dekes from 12-18
# off still scored 17 of 37, from 18-24 6 of 39), steered on as 100; then, before the swing, it bails out when a
# defender is within 30 (people's breakaways: a defender within 30 on the way halved their dekes, deke goals 1 of 6
# within 20 at the finish, 5 of 21 at 20-35), the goalie is more than 30 off his goal line (a person in net past 30:
# people deked 27% against 53%), or it has drifted more than 18 off the spot (analysis/breakaway_decisions.py). A
# defender: a pass to an open teammate, else the shot; the goalie or the drift: the shot (wrist_or_slap, its aim
# away from the goalie).
BAIL101 = {"tol": 16, "defender": 30, "goalie": 30, "drift": 18}
# version 102 (2026-12-09, the user: the backside floater): 99 with the floater from the scoring maps
# (SCORING_GENESIS_DEKES, deke_run.py plan "best"): in on the forehand wing, up and across on the diagonal, the swing
# back to the forehand at D from the goalie, C `lag` frames later held `hold` frames with the forehand side held: to
# the far post. Left-hander from his left (start 50 left, 105 up): D 95, lag 18, hold 6 (54-60%); right-hander from his
# right (35 right): D 110, lag 22, hold 9 (50-65%). Entry: carrying on that wing (`x` the band, `y` the band up the
# ice), skating at the net, no opposing skater within `room`. The bot's own inputs with everyone on the ice
# (bot_floater_check.py free, top net, 32 tries): left-hander 21 of 32; right-hander at the maps' lag 22 3 of 16, at
# 28-30 14 and 13 of 32 (32: 8), so 29.
FLOAT102 = {"L": dict(D=95, lag=18, hold=6, x=(-62, -38), side=1), "R": dict(D=110, lag=29, hold=9, x=(25, 47), side=-1),
            "y": (95, 125), "vy": 0.8, "room": 45}
# 17/32 at -3 and -6, 13 at 0); the mirrored deke (a right-hander on the right) keeps GATE[0]: that test scores 3-14/32 even on 12
# version 93 (2026-12-07): 90's aim at the release spot on every slapshot across. 90 gated shot75's and people_carry's
# starts only: its slapshots fell from 19 to 6 (16 games), and the cross-crease plan's, wound up 'before the middle'
# (PLAY62 slap_at) and never checked, still came out 40+ past the far post. Shot speed grows with the wind-up's
# length (GENESIS_SHOOTING 4.3), so the start is timed, not the release: all three starts need the release (now +
# wind-up x speed across) within 'band' along the motion (the far post at 18); the cross plan may start within
# 'cross_mid' of the middle (slot79's 35 is too narrow to wind up at the near post); a skater slowed in the wind-up
# holds C up to 'extra' frames more until the puck is 'line' along
SLAP93 = {"band": (4, 16), "cross_mid": 60, "extra": 24, "line": 2}
# version 94 (2026-12-07, the user's brief for a bot worth playing: forecheck a little, but charge back with C when
# only 0-1 skaters are back; defend one-timer passes, cross-crease shots and slapshots, now and then pressing in the
# corners, more when losing; dekes; one-timers as they are): 89 with 91's slot and 92's breakaways, and
# FORE94: the other side carrying in its own end (past our attacking blue line, 'blue'), 'short' or fewer of my
# teammates in our half and the carrier farther than 'engage': skate back to the middle of our half ('spot_x' of his
# x, 'spot_y' on our side of centre), C every 'every' frames while moving that way (a burst without the puck draws no
# penalty), gliding once within 'there'. People with the carrier in his own end: 0-1 back 66% of the time, heading
# back 36% either way, within 40 of him 21-29%; version 89 against the computer 46-49% within 40, back 28%
# (runs/forecheck.py).
# CORNER94: each time the other side brings the puck into our zone, 'base' of the time ('losing' when behind) the
# controlled skater presses the carrier (the goal-side rules) instead of 91's slot and pass lane.
# CREASE94: chasing a loose puck within 'r' of their net with their goalie within 'goalie' of it: stop at 'r' out
# (92's breakaways drew interference twice as often: 4 against 2 in 16 games)
FORE94 = {"blue": 89, "short": 1, "engage": 40, "spot_x": 0.3, "spot_y": 50, "every": 30, "there": 12}
CORNER94 = {"base": 0.15, "losing": 0.4}
CREASE94 = {"r": 32, "goalie": 22}
# SLOT95: on the way to 91's slot hold from farther than 'far', C every 'every' frames while moving that way (the
# bot's skater was 80+ from the slot in most of the time the hold applied, near his blue line, closing at half speed)
SLOT95 = {"far": 60, "every": 30, "aim": 0.7}
# SLOT96: with the carrier within 'zone' of our goal line, no B tap handing control to a teammate nearer him (22's
# switch every 20 frames): of 1,017 control changes in our zone (91), 646 followed the bot's own B, keeping its
# skater on the carrier rather than in the slot (runs/ctrl_switch.py)
SLOT96 = {"zone": 170}
# TRANS97: the other side carrying between its own blue line and our zone ('zone' of SLOT91 out from our goal line
# or more) with a teammate 'margin' nearer him: skate to the point 'f' of the way from our slot spot to him, C every
# 'every' frames while up-ice of him and moving that way, gliding within 'there'. With the carrier in our zone and
# the controlled skater not the nearest, people's was 80+ from the slot 16% of the time, the bot's 30-32%; at the
# entry people's stood 93 out from our goal line, the bot's 104-108 (runs/slot_diag3.py)
TRANS97 = {"margin": 10, "f": 0.4, "every": 30, "aim": 0.7, "there": 10}
# TRANS98: 97 (23 rush-backs a game) left the slot share as it was, its skater mostly up-ice of the carrier at the
# entry: no B tap handing control to the chaser wherever they carry, and the rush-back spot deeper ('f')
TRANS98 = {"f": 0.25}
if __import__("os").environ.get("NHL94_DEF53"):
    DEF53.update(__import__("json").loads(__import__("os").environ["NHL94_DEF53"]))


# version 54 (2026-11-12, the shots of coaches rated 80%+ against the bot's 51: people's ordinary shots 12.6 a game, xG
# 0.216 a shot, 18% scored, 26% slapshots, 2.9 a game from 80-130 out and 1.3 from farther; 51's 16.0, 0.135, 9%, 39%
# slapshots, 4.9 from 80-130 out (xG 0.008, none scored) and 2.6 from farther): the hold's slapshot (PEOPLE40 "slap"
# from 90-175 up the ice) only within "slap_out" of the goal line and with "slap"; env NHL94_PEOPLE54 as JSON
PEOPLE54 = {"slap_out": 110, "slap": 0.2}
if __import__("os").environ.get("NHL94_PEOPLE54"):
    PEOPLE54.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE54"]))


# version 55 (2026-11-12, the user: people do slap with a weak shooter now and then, but seldom; people's shots by the
# shooter's roster Shot Power, 64 games: 2: 1 slapshot in 41 shots, 3: 20%, 4: 25% (19-35% scored against people in
# goal), 5: 51%, from farther out (median 109 against 76-85) and 5% scored): the hold's slapshot chance PEOPLE54 "slap"
# times "factor" by the shooter's class (his working Shot Power, record +$6C, about 5 x the roster rating with hot /
# cold: class = round(working / 5)), and within "far_out" of the goal line for class "far_from" and up; env
# NHL94_PEOPLE55 as JSON
# "slap": its own base chance in place of PEOPLE54's (people's shooters of Shot Power 3-4 slap a fifth to a quarter of
# their shots, 55 at 54's 0.2 only 3-6%; their slapshots go in against people in goal, not against the computer's)
# "cap": no shooter's chance above it (the user: a top player doesn't slap every time with a strong shooter; at "slap"
# 0.9 class 5 came to 1.0, a slapshot at every hold that ran out within reach)
PEOPLE55 = {"factor": {"0": 0.1, "1": 0.1, "2": 0.1, "3": 0.8, "4": 1.0, "5": 2.0, "6": 2.0}, "far_from": 5, "far_out": 150,
            "slap": 0.9, "cap": 0.5}
if __import__("os").environ.get("NHL94_PEOPLE55"):
    PEOPLE55.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE55"]))


# version 56 (2026-11-12, scoring_moves.py: shots 60-110 out, coaches rated 80%+ 3.0 a game, 19% scored, xG 0.194, 45 of
# 83 slapshots, speed median 18,050; version 55 5.5 a game, none scored, xG 0.026, 76 of 88 wrist shots, speed 9,800.
# People's wrist shots are as slow (C held a median 5 frames, 10,500): the difference is the slapshot. 55 could slap
# only 90-175 up the ice (89-174 out) and 32's wrist shot never): the slapshot window from "slap_in" out to PEOPLE54's
# "slap_out" (PEOPLE55's "far_out" for big shooters), in people_carry and in place of 32's wrist shot, with 55's chance
# by the shooter's class; env NHL94_PEOPLE56 as JSON
PEOPLE56 = {"slap_in": 40}
if __import__("os").environ.get("NHL94_PEOPLE56"):
    PEOPLE56.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE56"]))


# version 57 (2026-11-12, shots within 110 of the goal line by how far the goalie stood off the line from the puck to
# the net, the converter's gOff: people (489 shots) 0-2: 1% scored, 2-5: 8%, 5-10: 21%, 10-20: 37%, 20+: 47%; the
# bot's 55 and 56 (428) 1%, 0%, 14%, 35%, 40%: the same once he is off the line, but 56% of the bot's shots came with
# him within 5 of it, people's 47%): 32's wrist shot (or 56's slapshot in its place) only with the goalie "open"+ off
# the line from the shooter to the middle of the net, else each frame with chance "anyway" (people take some anyway;
# not rote); env NHL94_PEOPLE57 as JSON
PEOPLE57 = {"open": 5, "anyway": 0.03}
# version 73 (2026-12-06, bot_vs_people: people's attempts are worth 0.24 xG (winners 0.28) and 57% come within 3 s
# (real) of a pass reaching a teammate; version 72's 0.17 and 33%, two thirds of them wrist shots): on each visit to the
# attacking zone, before any pass there, a wrist shot from outside the prime area (PEOPLE41 "prime") becomes a pass
# to an open teammate (open_mate's one-timer receiver first, else people_mate); never with no opponent skater within
# "alone" of him and none on the line to the net (a breakaway: shoot)
FIRST73 = {"alone": 40}
# Version 74 (2026-12-07; runs/pass_quality.py: version 72's attacking-zone passes against people's): the bot chose the
# same lanes as people but completed 44-47% where an opponent was within 25 of the line (people 53-55%), picked off by
# a defender near the passer who was already there. A pass to a teammate is kept only if no opponent skater, moved on
# his own speed for "lag" frames plus the puck's travel to his point on the line (at "speed" units a frame), comes
# within "lane" of the line from the passer to where the receiver will be (his speed times the travel), or within
# "near" of it over the first "first" units.
LANE74 = {"lag": 6, "speed": 3.6, "lane": 22, "near": 30, "first": 70}
# Version 75 (2026-12-07, the user's direction after 73 and 74: more one-timers, fewer wrist shots unless a deke or a
# cross-cut; now and then a slapshot sliding across the slot, strong shooters only). 72's plain wrist shots (in close
# off the deke's line, and the slot play's shot) become: the one-timer pass when a teammate is open (open_mate); else
# the slapshot when a strong shooter (PLAY62 "strong") is moving across ("moving"+ across) with the net on his
# forehand, with chance "slap"; else the wrist shot only from PEOPLE41's prime area with the goalie off the line;
# else carry on. The hold's end in the attacking zone offers the one-timer pass with chance "ot" (72: PEOPLE41's 0.8).
SHOT75 = {"moving": 0.5, "slap": 0.5, "ot": 1.0}
# Version 77 (2026-12-07): 76 held the puck 240 game s a 15:00 in the attacking zone (people 152) for want of a safe
# pass; once the carrier has had the puck "frames" frames on this visit, shot75's wrist shot is allowed anywhere in
# WRIST16's area, the goalie set or not (a guess: 240 frames, 4 s real, 10 game s).
HOLD77 = {"frames": 240}
# Version 78 (2026-12-07, runs/bot_holding.py: people hold the puck in the attacking zone along the boards (34 game s a
# 15:00) and low on the side (18), 75 in the middle of the slot (38 against people's 13), where it is lost more often;
# version 71's notes: the cycle itself would have to move to the low wing): zone_hold's cycle stays on the carrier's
# side, up and down the boards between "low" and "high" out from the goal line at "x" across.
CYCLE78 = {"x": 95, "low": 40, "high": 125, "near": 20}
# Version 79 (2026-12-07; people's 372 slapshots: median 89 out and 20 from the middle, 17% scored, 3% from 130+ out;
# 75's 40: median 50 out and 51 from the middle, 1 scored; the user: slapshots from the slot, from the sides they almost
# never go in): every slapshot (people_carry's, the cross-slot one, shot75's) only within "mid" of the middle and
# "out" from the goal line.
SLOT79 = {"mid": 35, "out": (40, 130)}
# Version 80 (2026-12-07, the user: always aim at the far side, unless a person in goal is in the habit of sliding to the
# far side early to cut that shot off; then aim near or far at random): every slapshot held at the post on the other
# side of the ice from the shooter (the way he moves when within "mid" of the middle). Against a goalie a person
# controls, each slapshot's wind-up is watched: the goalie moving "early"+ toward the far post between the wind-up and
# the release counts as an early slide; with "slides" or more of the last "last" slapshots slid, the aim is near or far
# at random.
FAR80 = {"mid": 8, "early": 6, "last": 4, "slides": 2}
# version 103 (2026-12-10): the Genesis d-pad aims a shot in screen directions at both nets (GENESIS_SHOOTING 4.1), but
# versions 58-102 worked the slapshot's side out as if it were the attacker's view (times the net's direction s): at the
# bottom net the "far post" was the near one, back the way he skates. In the bot's games (cmp_v96-99, vs_99_102) its
# slapshots scored 21 of 238 at the top net and 7 of 223 at the bottom, aimed the other way round. 103 drops the s.
# version 104: 103 with the slapshot aimed again in the wind-up's last "last" frames and at the release: with the goalie
# "off"+ off the line from the shooter to the net's middle, the side away from him (AIM88's rule for wrist shots), so
# a goalie who has slid or stacked toward the chosen post leaves it (the user, 2026-12-10: cross-crease slapshots
# caught in the goalie's gut after he stacked early)
REAIM104 = {"last": 3, "off": 8}
# Version 81 (2026-12-07, the user: threaten a one-timer to get an open slapshot): in SLOT79's area a strong shooter
# (PLAY62 "strong") with a teammate open for the one-timer pass, with chance "chance" (else the pass as 75), turns
# toward him for "face" frames, then winds up the slapshot at the post on the other side from him (where a goalie
# expecting the pass leaves room).
THREAT81 = {"chance": 0.3, "face": 10}
THREAT83 = {"chance": 0.6, "face": 10}      # version 83: 81 for any shooter (81: once in 4 games)
# Version 82 (2026-12-07, the user's "straight-on" one-timer: the puck near the blue line near the middle, a pass to a
# teammate in front of the net in the slot, his one-timer; people's 7: 2 goals, too few to rate): the carrier "out"
# from the goal line within "mid" of the middle, a teammate within "front" out and "front_mid" of the middle, no
# opponent skater within "open" of him and the lane clear (LANE74): the one-timer pass to him.
STRAIGHT82 = {"out": (110, 175), "mid": 45, "front": 80, "front_mid": 35, "open": 18}
# Version 84 (2026-12-07): 82's pass from the high slot instead (people's 22 such one-timers: the pass from 60-100 out
# within 45 of the middle, struck within 80 out and 35 of the middle, 15 goals): the carrier "out" from the goal line,
# a teammate within "front" out, "closer" nearer the goal line than him, open and with a clear lane; tried ahead of the
# planned plays (82's check came after them).
HIGH84 = {"out": (60, 100), "mid": 45, "front": 75, "front_mid": 35, "open": 18, "closer": 15}
if __import__("os").environ.get("NHL94_PEOPLE57"):
    PEOPLE57.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE57"]))


# version 58 (2026-11-12, the user: the best slot slapshots are taken skating across the slot, aimed at the far post,
# the one he is skating toward; people's slapshots 40-130 out (138): moving across 0.5+ a frame 26% scored (aimed at a
# post 28-29%, at the middle 0 of 7), standing 15% (at the middle 0 of 13); the bot's slapshot held Down: the low middle):
# the slapshot aimed at the far post (mid height: the aim code 2 is the +x post at the +y net, 6 the -x post, the
# reverse at the -y net) when moving across "moving"+ a frame, else at the post away from the goalie; standing, its
# chance times "standing"; env NHL94_PEOPLE58 as JSON
PEOPLE58 = {"moving": 0.5, "standing": 0.33}
if __import__("os").environ.get("NHL94_PEOPLE58"):
    PEOPLE58.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE58"]))


# version 59 (2026-11-12, people's slapshots, 187 with the C press found: C held a median 36 frames (quartiles 32-38),
# speed 23,600 at 35+ frames; by Shot Power 3 18,300, 4 22,100, 5 25,200; the bot's 58 held 20 (speed median 17,700
# against people's 21,600 at 40-130 out), and its slapshots came with the goalie nearer the line (gOff median 3.5,
# people's 5.3): 57's wait applied to 32's wrist shot only): the wind-up "windup" frames; the slapshot (people_carry's and
# in place of 32's wrist shot) with the goalie square on PEOPLE57's test only "closed" as often; env NHL94_PEOPLE59 as JSON
PEOPLE59 = {"windup": 36, "closed": 0.3}
if __import__("os").environ.get("NHL94_PEOPLE59"):
    PEOPLE59.update(__import__("json").loads(__import__("os").environ["NHL94_PEOPLE59"]))


# version 60 (2026-11-12, scoring_moves.py: coaches rated 80%+ try 0.79 EA Specials and 0.86 cross-crease plays a game,
# the cross-crease scoring 33% (xG 0.379); version 59 0.06 and 0.19, the latter 0%): on each entry into the attacking
# zone, once, the plan "ea" with chance "ea" (version 8's ea_carry until it hands back) or "cross" with chance "cross":
# set up on his side "set_x" across and "set_out" out, then skate hard across the front of the net to "cross_x" on the
# other side at "cross_out" out; past the middle, the wrist shot (away from the goalie, as 32's) once the goalie is off
# the line (PEOPLE57) or at the far side anyway; "give_up" frames at most; env NHL94_PLAYS60 as JSON
PLAYS60 = {"ea": 0.06, "cross": 0.06, "set_x": 45, "set_out": 40, "cross_x": 45, "cross_out": 28, "give_up": 180}
if __import__("os").environ.get("NHL94_PLAYS60"):
    PLAYS60.update(__import__("json").loads(__import__("os").environ["NHL94_PLAYS60"]))


# version 61 (2026-11-12, 60's cross-crease traced over 8 games, 26 plans: it skated down the wing straight at the net
# (2 units a frame toward it), set up only 40 out, then crossed at 0.06-0.65 a frame and lost the puck in the crease
# 25-35 out (24 of 26; 2 gave up); people's cross-crease shots (57, all recorded games): 49 out (quartiles 39-61), 28
# across, moving across 1.31 a frame and 0.24 toward the net, the goalie 7.5 off the line, 50 wrist shots and 7
# slapshots, 32% scored): set up wide ("set_x" across, "set_out" out), cross once on the wing ("start_x"+ across and
# within "set_out"+15, or already within "lane_out"+10), holding sideways at "lane_out" out (the up-down correction at
# most "hold" units); the wrist shot past the middle by "past" with the goalie off the line, or "anyway" past it;
# env NHL94_CROSS61 as JSON
# (traced on 61's first two forms: held sideways, the run slid to the goal line; set up at a stop near the dot and
# steered by velocity, it crossed at 0.8 a frame and lost the puck: the goalie kept up. People's move, traced on their
# 57 cross-crease shots back 1.5 s: down the wing at 1.2-1.3 toward the net (66 across, 164 out), then cutting across
# the slot without slowing, 1.3-1.5 across and 1.0-1.3 toward the net, the middle crossed about 74 out, the shot 24
# past it about 51 out. So the cut, steered by velocity as version 8's EA Special (the d-pad toward the wanted velocity
# less his own): on the wing ("wing"+ across) between "cut_far" and "cut_near" out, toward ("across" across, "in" toward
# the net); the wrist shot "past"+ beyond the middle inside "shoot_out" with the goalie off the line, or "anyway"+ beyond
# it; given up inside "min_out")
# (tuned on 8-game recordings at half the zone entries, its cross-crease shots against people's against the computer
# goalie (32: 34% scored, xG 0.282, 57 out, 25 across, speed 12,000): shooting inside 60 out, the run had carried it 57
# across (xG 0.066); deciding at the middle, the puck leaves about 30 past it (the wrist shot's release ~20 frames on);
# aimed with the motion and high (see the shot); C held "hold_c" frames, 4 -> 8 -> 12: speed 9,300 -> 10,700 -> 12,100,
# 0 -> 5 of 60 -> 4 of 40 scored, xG 0.045 -> 0.102 -> 0.150; deciding 10 before the middle, the goalie not yet pulled
# across: 2 of 38)
CROSS61 = {"wing": 35, "cut_far": 175, "cut_near": 95, "across": 1.5, "in": 1.35, "past": 0, "anyway": 8,
           "shoot_out": 95, "min_out": 30, "hold_c": 12}
if __import__("os").environ.get("NHL94_CROSS61"):
    CROSS61.update(__import__("json").loads(__import__("os").environ["NHL94_CROSS61"]))


# version 62 (2026-11-12, the user's two games against 61: "it usually didn't pass the puck when its goalie had claimed
# it but would often skate somewhat randomly"; "it did not try any slapshots across the slot, despite having Sandstrom,
# Robitaille and Roenick"; "it would often skate in deep into my zone and then retreat all the way out to the neutral
# zone with the puck, even on a breakaway. No human would do that"):
# - its goalie held the puck 3.1 s (real, median of 22), moving 44; then nobody had it 12 times (a whistle), a teammate
#   8; people 1.1 s, 23, a teammate 287 of 447: the d-pad was held toward the nearest teammate (skating him) and B
#   tapped once at 20 frames. Now: still for "goalie_wait" frames, then B every "goalie_every" frames toward the most
#   open teammate (the farthest from any opponent);
# - past the gate with no shot on, 32 swung back out to (GATE - 20, GATE - 70): 194 out, beyond the blue line. Now
#   inside the zone: a lane clear of opponents ("lane" from the line to the net), drive at the net and shoot inside
#   "close"; else cycle across the slot "cycle_out" out;
# - strong shooters (class "strong"+, Shot Power 4 on the roster scale) cut across the slot on "strong_cross" of zone
#   entries, and on "slap_share" of those cuts slap: wound up "slap_at" before the middle, aimed at the far post
#   (people's slot slapshots skating across, aimed at a post: 26-29% scored); the others on "cross" (the user saw
#   none in two games at 61's 6%: about 3 plans drawn in 57 entries, some dropped off the wing).
PLAY62 = {"goalie_wait": 10, "goalie_every": 16, "lane": 30, "close": 40, "cycle_out": 115, "cycle_x": 55,
          "strong": 4, "strong_cross": 0.15, "slap_share": 0.6, "slap_at": 30, "cross": 0.12}
# version 63 (2026-11-12): the goalie's outlet as people's (strong coaches, 210 holds: 1.3 s (real), a teammate next
# 67% at a median 130 away, an opponent 19%; 62: 0.3 s, 58% at 72, an opponent 15% at 39 away, so into the
# forecheck): still for "goalie_wait" frames (unless an opponent comes within "rush"), then B toward the teammate
# farthest up the ice whose lane from the goalie has no opponent within "lane" (the nearest-free one if none has).
# version 65 (2026-11-12): 63's cross-crease shots left the stick too far across (145 in 32 games, 7% scored: past
# 55 across 47 shots, none scored; 40-55 7%; under 40 13%): it decided just past the middle and the wind-up carried it
# about 38 further. People's leave 19-42 across (quartiles; 24 shots, 33% scored). 65 decides before the middle:
# with the goalie off the line 16 short of it ("past" -16), else 12 short ("anyway" -12).
CROSS65 = {"past": -16, "anyway": -12}
# version 66 (2026-11-12, 12 games with the bot's log stamped with the emulator frame): 22 of 39 shots counted as
# cross-crease were 32's ordinary wrist shot fired while sliding across, decided late (44 across) and soft (shot speed
# 9,700; people's 15,000), 0 of 22 scored; the planned cut released at 48 across, 23 frames after its decision. The
# user: "if you wait until you're past the far post, that's too late". 66: no ordinary wrist shot while moving across
# ("vx" or faster) once "late" past the middle the way he moves; before it, the cut's longer wind-up, high the way he
# moves; the planned cut decides "past" / "anyway" short of the middle.
CROSS66 = {"past": -24, "anyway": -20, "vx": 1.0, "late": 15}
# version 67 (2026-11-12; 63's play otherwise): 62's drive at the net from a clear lane shot 9.9 times a game from
# within 40 of the goal line and scored 3 of 89 (9 logged games); strong coaches take 2.5 shots a game from there, their
# offence the one-timer (5.0 tried a game, the bot 3.6) and slot shots (the bot's wrist shots 40-80 out: 8 of 77).
# 67: a clear lane takes him to the slot ("slot_out" out) instead; there, an open teammate across gets the one-timer
# pass, else the shot (wrist or slapshot by Shot Power, wrist_or_slap).
SLOT67 = {"slot_out": 62, "drive_to": 70}
# version 68 (2026-11-12): strong coaches' slapshots from 40-130 out score 35% even against the computer goalie (54
# shots), the bot's 4% (109); people's leave at 21,500 (median), the bot's at 17,200. A shot is a backhand, a quarter
# weaker, when the net lies 45-180 degrees round to the backhand side of the shooter's facing (GENESIS_SHOOTING 4.3):
# people took 16 of 70 slapshots that way, the bot 63 of 109 (median 15,000, 1 of 63 scored). 68 slaps only with the
# net on the forehand side when C goes down (else the wrist shot), at "boost" times the chance (at most "cap").
SLAP68 = {"boost": 2.0, "cap": 0.9}
# version 70 (2026-11-13, analysis/bot_onetimers.py): after a completed pass across the slot people's shots were worth
# 0.42 xG, 68's 0.27; the receivers stood alike, but people's passes went wider (36 ft median against 27), dragging the
# goalie: 5+ ft off the shot line 35% of the time against 14%. 70 makes the one-timer pass only 100-160 units across
# (68: PEOPLE48's 30-130), about people's median and up.
WIDE70 = (100, 160)
# version 71 (2026-11-13): the passers' spot on a completed pass across the slot, people 21 ft from the middle and
# 20 ft out (55% from 20+ ft wide), the bot (68) 14 ft and 31 ft (21%): with a clear lane the carrier goes to the low
# wing on his side ("x" across, "out" from the goal line, within "near") before the one-timer pass or the shot
LOW71 = {"x": 65, "out": 60, "near": 18}
# version 69: 68's slapshots were still 32% backhands at the shot (forehand 68%, people 77%): the aim held on the
# d-pad through the wind-up turns the skater. 69 holds C alone and presses the aim only in the last "aim_last" frames.
SLAP69 = {"aim_last": 6}
GOALIE63 = {"goalie_wait": 45, "rush": 35, "lane": 22, "drive_anyway": 0.25}
# and its drive at the net (zone_hold) shoots only with the goalie off his line, or on "drive_anyway" of drives.
# Version 64: 63 still drove and shot 9.7 times a game (3 traced games; 62 14.7, 61 none; shots on goal 18.0, people
# 11.4): only with the goalie off his line.
if __import__("os").environ.get("NHL94_PLAY62"):
    PLAY62.update(__import__("json").loads(__import__("os").environ["NHL94_PLAY62"]))


def use_sweep1(sw=None):
    """A sweep's settings over the module's (env overrides still win): sweep1's (51-71), sweep68's (72)."""
    global ARRIVE
    sw = sw or SWEEP1
    env = __import__("os").environ
    if not env.get("NHL94_ARRIVE"):
        ARRIVE = sw["arrive"]
    if not env.get("NHL94_PEOPLE48"):
        PEOPLE48["out"] = (PEOPLE48["out"][0], sw["out"])
    if not env.get("NHL94_PEOPLE50"):
        PEOPLE50.update(offer=sw["offer"], drawn=sw["drawn"])
    if not env.get("NHL94_DEF47"):
        DEF47["cb"] = sw["cb"]
    if not env.get("NHL94_PEOPLE41"):
        PEOPLE41["shoot"] = sw["shoot"]


# version 105 (2026-12-12, the user: mimic how people score, from the recordings): 103 following people's goals frame by
# frame, as SNES Bot 6 does (snes_bot NNPLAY: 4.4 goals a game against SNES Bot 5's 2.6). gen_play_frames.json
# (analysis/gen_play_frames.py) holds the goals people scored on the computer's goalie with a shot of their own after
# carrying the puck in: each of the last 70 samples as out, across, speed across and in, the goalie across, the puck
# beside him, and the d-pad and C that person held, mirrored by hand. Each frame the bot finds the recorded frame most
# like its own and presses that person's d-pad; the frames after the one it last followed are favoured by "stick". C
# goes down only on a frame where a person pressed it, within "fire" of its own; from there that goal's presses are
# played to their end (a wrist shot's tap, a slapshot's hold). Begun within "start", dropped past "drop" or with a
# skater of theirs within "abort".
NN105 = {"out": (40, 170), "room": 22, "scale": (10.0, 10.0, 0.5, 0.5, 4.0, 8.0), "start": 2.0, "drop": 3.2, "fire": 2.2,
         "stick": 0.6, "abort": 16, "band": 28, "ahead": 3, "bin": 4}
_NN105 = None


def nn105_frames():
    """gen_play_frames.json's goals, and their frames up to the C press as rows (goal, frame, is the C press, the six
    measures) binned by distance out."""
    global _NN105
    if _NN105 is None:
        import json
        from pathlib import Path
        T = json.loads(Path(__file__).with_name("gen_play_frames.json").read_text())
        for t in T:
            fr = t["fr"]
            t["ta"] = next((i for i in range(1, len(fr)) if fr[i][8] and not fr[i - 1][8]), None)
        T = [t for t in T if t["ta"] is not None]
        bins = {}
        for k, t in enumerate(T):
            for i in range(t["ta"] + 1):
                r = t["fr"][i]
                bins.setdefault(int(r[0] // NN105["bin"]), []).append((k, i, i == t["ta"], r[0], r[1], r[2], r[3], r[4], r[5]))
        _NN105 = (bins, T)
    return _NN105


# version 110 (2026-12-12, the user: "Next thing we can try with GENS is EA Specials. These will be tricky"): 108 with
# people's EA Special. gen_ea_frames.json (analysis/gen_ea_library.py): 113 attempts by people on the computer's goalie,
# the 70 samples before the first shot in NN105's measures and presses, mirrored by hand. People take it from one spot
# (released about 73 out and 78 to the off-wing side, in on the diagonal at 1.9 a frame, C tapped 3 frames with the
# d-pad across at the far side), and what decides it is who is near where the rebound comes (about 35 out, 18 to the
# shooter's side): none of their skaters within 75 of that spot, 19 goals of 40 tries; one nearer, 9 of 73. Version
# 8's line scored 18% a try in games, an opponent first to 22 of 39 loose pucks (STUDY_NOTES).
# So: with no skater of theirs within "clear" of the spot (while following: "keep") and the computer in goal, the
# approach is followed frame by frame as NN105 does; at a person's C press, version 7's first shot (phase "ea"), the
# chase ("eaf") and the shot at the near post ("ea2").
EA110 = {"out": (55, 150), "room": 22, "scale": (10.0, 10.0, 0.5, 0.5, 4.0, 8.0), "start": 2.0, "drop": 3.2, "fire": 2.2,
         "stick": 0.6, "abort": 16, "band": 28, "ahead": 3, "spot": (35.0, 18.0), "clear": 75, "keep": 60,
         "file": "gen_ea_frames.json", "use": "all", "rel": None,
         # the follow-up (gen_ea_rollout.py, 1,153 first shots: one of theirs first to the loose puck 49%, mostly 30-50
         # frames on, where people have it at 30; the bot chased the shot at the goalie and turned back after the save).
         # "pre": until the save he skates at the spot where the rebound comes, then at where he can meet the puck;
         # "press_spot": no first shot with one of theirs within that of the spot at the C press (under 45: a
         # follow-up from 18-23% of first shots, over it 34-40%)
         "pre": False, "press_spot": 45, "lead": 2.0}
_EA110 = {}


def ea110_frames(use="all", rel=None):
    """gen_ea_frames.json's attempts whose first shot the goalie saved: each frame up to the C press as (attempt,
    frame, is the C press, the six measures). use "rebound": only those the goalie left loose; rel (lo, hi): only
    those released that far out."""
    key = (use, tuple(rel) if rel else None)
    if key not in _EA110:
        import json
        from pathlib import Path
        T = [t for t in json.loads(Path(__file__).with_name(EA110["file"]).read_text()) if t["first"] == "save"]
        if use == "rebound":
            T = [t for t in T if t["after_first"] == "rebound"]
        if rel:
            T = [t for t in T if rel[0] <= t["fr"][-1][0] <= rel[1]]
        rows = []
        for k, t in enumerate(T):
            fr = t["fr"]
            ta = len(fr) - 1
            while ta > 0 and not fr[ta][8]:
                ta -= 1
            while ta > 0 and fr[ta - 1][8]:
                ta -= 1
            t["ta"] = ta
            if fr[ta][8]:
                rows += [(k, i, i == ta) + tuple(fr[i][:6]) for i in range(ta + 1)]
        _EA110[key] = (rows, T)
    return _EA110[key]


# The one-timer pass from people's (2026-12-12; 105 and SNES Bot 6 pass for a one-timer half as often as before, and
# 103's own pass put first cost more imitated goals than it gave: version 106). gen_ot_passes.json / snes_ot_passes.json
# (analysis/onetimer_pass_library.py): every pass by a person that became a one-timer on the computer's goalie, where
# the passer and the receiver stood, the goalie, the nearest skater of theirs to the pass's line and to the receiver,
# and whether it scored. With the puck in the attacking zone each teammate is measured as the receiver: the "k" passes
# most like it (each measure over its "scale"), the share of them that scored; the pass goes to the best teammate when
# that share is "rate" or more and the "k" lie within "near" on average (a pass people made from there). The bot's own
# one-timer follows (phase "pass").
OTPASS = {"k": 12, "scale": (15.0, 15.0, 15.0, 15.0, 6.0, 10.0, 12.0), "near": 3.3, "rate": 0.34, "cap": 40, "every": 2,
          "file": "gen_ot_passes.json"}
_OTP = {}


def ot_passes(name):
    if name not in _OTP:
        import json
        from pathlib import Path
        _OTP[name] = [tuple(r) for r in json.loads(Path(__file__).with_name(name).read_text())]
    return _OTP[name]


# PENALTY SHOTS (2026-12-12, the user: "the bot doesn't know how to handle a defensive penalty shot"; then: both bots,
# defending and attacking). gen_bot_penshot_test.py, penalty shots awarded in live play and played once per variant:
# - shooting, 105 / 108 scored 0 of 31: the imitation follows goals scored in open play. 103's breakaway deke scored 8
#   of 17, the computer's own shooter 0 of 28. So in a penalty shot the imitation and the one-timer pass stand aside.
# - defending, the game gives the pad the goalie and the bot played him as a skater (Down and B held, 37 from his
#   net's middle on average): 2 goals in 17; a pad never pressed 6 in 17; the computer's own goalie 0 in 16. Here he
#   is kept on the line from the net's middle to the puck, "depth" out, within "tol"; nothing else pressed.
# A penalty shot: the game's BA_PS_flags ($C2F2) bit $0400 (the attempt under way; the web page passes the word), the
# SNES's penshotlive ($1E9D).
PENSHOT = {"depth": float(_os.environ.get("NHL94_PS_DEPTH") or 14), "tol": 2.5, "on": _os.environ.get("NHL94_PS") != "0"}


# Trial version 111 (2026-12-12, the user: defence next, by imitation): 110 following people's defending frame by frame.
# gen_defence_frames.json (analysis/gen_defence_library.py): spells with the other side's puck inside a person's blue
# line that ended without a shot against, his own skater's place and presses each sample. With their carrier in our
# zone and the bot's skater not the goalie: the nearest sample (the carrier's place and speed, the skater's place from
# him and speed; both mirror images) within "start" begins a spell, followed sample by sample ("ahead" of the last, a
# "stick" bonus) while within "drop"; its d-pad, and C / B when "c" / "b". Otherwise the bot's own defence.
# Trial 112 (2026-12-12): the bot takes its goalie against a carrier in on him, as people with manual goalies do (the
# bot's own deke scores on 43% of its shots at the computer's goalie: gen_def_rollout.py). Their carrier within "out"
# of our net, within "mid" of the middle, coming in, and ("alone") none of our skaters within "near" of him or goal
# side within "ahead": B held until the pad has the goalie (17 frames), then PENSHOT's line from the net's middle to
# the puck, "depth" out. No threat any more: B tapped to go back to a skater.
# Trial 114 (2026-12-12, the user after three games against 112: a person who takes his goalie and stops the bot's
# dekes close in knows they are scripted; the bot should notice and, under half the time, try something he doesn't
# expect). Noticed: each of the bot's shots from within "close" of the net with a person in that goal at the shot or
# within "after" frames of it, and whether it scored ("wait" frames on). Wary from "stops" such shots stopped, while
# the stops outnumber the goals. Wary, each visit to the attacking zone is, "p" of the time, played with one trick:
# "pass" (people's one-timer pass, OTPASS, offered more freely: "near" and "rate" times its limits, every frame),
# "early" (the wrist shot from "early" out, before the goalie is set: out from, to, off the middle) or "side" (a
# right-hander's breakaway deke to the other side; a left-hander plays "early") or "swerve" (below).
WISE114 = {"close": 75, "after": 30, "wait": 90, "stops": 2, "p": 0.15, "tricks": ("swerve", "swerve", "pass"),
           "early": (50, 95, 55), "near": 1.6, "rate": 0.5,
           # "swerve" (2026-12-12, the user's own answer to a goalie taken against his near-post deke): coming in at
           # the near post ("out" from the goal line at most, "ax" off the middle between), a late swerve across the
           # slot, then the puck flipped high into the side he is skating to; "past": how far beyond the middle
           # before the shot, "frames" at most across, "ahead" the forward part of the swerve's direction
           "swerve": {"out": 92, "ax": (8, 55), "past": 4, "frames": 26, "ahead": 0.0, "least": 22}}
# (the first try swerved to 6 past the middle, up to 34 frames: the puck lost on all 4 before the shot; now "past" is
# beyond their goalie, not the middle; from 75 out and 16 frames he was still short of the goalie at the shot on 6 of 7,
# carried 30 on toward the net by his speed: now from 92 out, 26 frames at most, the shot no nearer than "least")
# "p" was 0.4 in the first runs (12 pairs against 112: -0.46 +- 0.59 goals a game; the early shot 0 goals of 24, the pass
# 2 of 34, its usual close shot 5 of 110); the user: with low frequency. NHL94_WISE_P sets it.
if _os.environ.get("NHL94_WISE_P"):
    WISE114["p"] = float(_os.environ["NHL94_WISE_P"])
if _os.environ.get("NHL94_WISE_TRICKS"):               # e.g. "pass,side" (a trial's tricks)
    WISE114["tricks"] = tuple(_os.environ["NHL94_WISE_TRICKS"].split(","))
# How well the bot plays two things it does better than people (2026-12-12, the user's idea after two games against 112:
# a dial for each; 1.0 is the bot at its best). "cb": the share of its bursts into a carrier for which it picks the right
# check by the two weights (the plain C check into a carrier 2+ Weight points heavier, else the CB check: B a few frames
# into the burst, the computer's checking formula); the rest of the time it throws the other one. (Until this dial the
# bot threw the CB check every time.)
# "gk": the share of carriers coming in against whom it plays its goalie as well as it can, "gk_break" the same on a
# breakaway (none of its skaters within GK112 "near" of the carrier or goal-side of him within "ahead"); on the rest it
# plays one of the "poor" ways, picked once for that carrier: "none" leaves the goalie to the computer, "late" takes him
# "lag" frames late, "deep" / "far" stand him at those distances out rather than GK112's "depth".
# NHL94_BOT_SKILL="cb:0.5+gk:0.7+gk_break:0.5" sets them; the web page's ?skill= the same (set_skill).
# "cb_on" 0: never the CB check, every check a plain C check (the page's box).
SKILL112 = {"cb_on": 1.0, "cb": 1.0, "gk": 1.0, "gk_break": 1.0, "poor": ("none", "late", "deep", "far"), "lag": 25, "deep": 3.0,
            "far": 32.0, "gap": 60}


def set_skill(text):
    """The dials from "cb:0.5+gk:0.7" (a share each, 0 to 1); names it doesn't know are left alone."""
    for part in (text or "").replace(",", "+").split("+"):
        k, _, v = part.partition(":")
        if k.strip() in ("cb_on", "cb", "gk", "gk_break"):
            try:
                SKILL112[k.strip()] = min(1.0, max(0.0, float(v)))
            except ValueError:
                pass
    return {k: SKILL112[k] for k in ("cb_on", "cb", "gk", "gk_break")}


set_skill(_os.environ.get("NHL94_BOT_SKILL"))
GK112 = {"out": 120, "mid": 70, "in": 0.2, "alone": False, "near": 26, "ahead": 60, "depth": 14.0, "tol": 2.5, "loose": 70,
         "take": "B", "leave": "B",
         # 2026-12-12, the user's three games against 112: all 28 of his one-timers were struck with the computer in
         # goal, 9 of them after the bot had left its goalie at the pass (the carrier no longer had the puck, so the
         # threat was over and it tapped B). "stay": in goal already, it stays while the loose puck (a pass) is within
         # this of the net. "pt_zone" / "pt_slot" / "pt_mid" (0: off; a trial): it also takes the goalie when their
         # carrier is within pt_zone of the goal line and one of their skaters waits within pt_slot of it, pt_mid of
         # the middle (the one-timer's receiver)
         "stay": 160, "pt_zone": 0, "pt_slot": 100, "pt_mid": 60,
         # "pass_lead" (0: off; trial 117, 2026-12-15): in goal while their pass crosses our zone, the goalie stands on
         # the line to where the receiver will be when the puck reaches him, pass_lead of the way from the puck's line
         # (1: all the way; a goalie on the puck's line doesn't stop one-timers: a third of the goals against came with
         # the bot in goal). The receiver: the first of theirs within pl_reach of the puck's path, reached within
         # pl_time frames, within pl_out of our goal line; the puck moving at pl_speed or more
         "pass_lead": 0, "pl_speed": 2.0, "pl_reach": 24, "pl_time": 45, "pl_out": 140, "pl_depth": None,
         # "shot_line" (False: off; trial 118, 2026-12-15): a shot coming at our net (the puck loose, moving toward
         # the goal line at sl_speed or more, crossing it within sl_wide of the middle), the goalie goes where its path
         # crosses his depth, as the computer goalie slides to the crossing point (GENESIS_GUIDE 12.3), instead of
         # the net-to-puck line. "sl_c" (0: off): C (a save move: the puck held, no rebound, 12.2) when the shot
         # will reach him within sl_c frames and passes within sl_reach of him
         "shot_line": False, "sl_speed": 3.0, "sl_wide": 30, "sl_c": 0, "sl_reach": 15,
         # (16 games of play-outs, 488 entries: staying +0.1 +- 0.4 goals per 100 entries against leaving, the pass
         # threat -0.8 +- 0.5 and +0.2 +- 0.4: nothing; a third of the goals against came with the bot in goal.)
         # "yield" (0: off; a trial): no goalie while one of theirs waits in the slot (COVER113's receiver) and their
         # carrier is farther out than this: the skater is left to cover the receiver. People's games: the defender's
         # own skater within 25 of the receiver at a pass to the slot, a one-timer followed 4% of 101 passes and a
         # goal 1%; elsewhere 22-26% and 9-15%; with the defender in goal 44% and 26% (95 passes)
         "yield": 0,
         "lead": 0, "lead_out": 60, "lead_side": 0, "side_out": 0, "side_mid": 100,
         "post_line": 8, "post_x": 11, "post_front": 4}        # the SNES: X takes the goalie (snes_bot `gk`)
# Trial 113 (2026-12-12): the one-timer's receiver covered. One-timers are the second source of goals against the
# bot's defence (122 of 514 in gen_def_rollout.py). Their carrier in our zone and one of theirs without the puck
# within "slot" of the spot "front" out from our net: the bot's skater stands "off" from him on the line to the
# carrier (the pass lane), unless ("mate") none of ours is within "mate" of the carrier, when it plays him as before.
COVER113 = {"zone": 178, "front": 40, "slot": 60, "off": 10, "there": 5, "mate": 45, "burst": 40}
DEF111 = {"scale": (12.0, 12.0, 0.6, 0.6, 10.0, 10.0, 0.6, 0.6), "start": 2.2, "drop": 3.2, "stick": 0.5, "ahead": 4,
          "cell": 24.0, "every": 3, "zone": 178, "c": True, "b": True, "file": "gen_defence_frames.json"}
_DEF111 = None


def def111_frames():
    """(cells, spells): cells[(carrier out, across, skater from him out, across) // cell] = [(spell, sample, mirror)];
    spells[k] = the samples."""
    global _DEF111
    if _DEF111 is None:
        import json
        from pathlib import Path
        T = [t["fr"] for t in json.loads(Path(__file__).with_name(DEF111["file"]).read_text())]
        cells, c = {}, DEF111["cell"]
        for k, fr in enumerate(T):
            for i in range(0, len(fr), DEF111["every"]):
                r = fr[i]
                if r[13]:
                    continue
                for mr in (1, -1):
                    cells.setdefault((int(r[0] // c), int(mr * r[1] // c), int((r[4] - r[0]) // c), int(mr * (r[5] - r[1]) // c)), []).append((k, i, mr))
        _DEF111 = (cells, T)
    return _DEF111


class Bot:
    def __init__(self, team=0, version=32):
        self.def111 = version == 111                # trial 111: 110 following people's defending (DEF111)
        self.def_cfg = dict(DEF111)
        self.dn = None
        self.gk112 = version == 112                 # 112: 110 taking its goalie against a carrier in on him (GK112)
        self.gk_cfg = dict(GK112)
        self.cover113 = version == 113             # trial 113: 112 covering the one-timer's receiver (COVER113)
        self.cover_cfg = dict(COVER113)
        # REACT115 (2026-12-13, a trial; gen_def_rollout "pass react"): the receiver is not there to cover until just
        # before the pass, so the bot answers the pass itself (see defence)
        self.react_cfg = {"on": False, "window": 25, "zone": 190, "speed": 2.0, "ahead": 16, "margin": 10, "again": 12,
                          "hit": 40, "burst": (8, 60)}
        if _os.environ.get("NHL94_REACT"):          # (whole games with it on, to count how often it fires)
            self.react_cfg["on"] = True
        if version == 114:                          # (114 from 2026-12-13: the goalie taken against a carrier close in
            self.gk_cfg.update(side_out=80, side_mid=100)   # at any heading: 302 entries played out, +0.3 +- 0.5)
        self.open116 = version == 114               # (114 from 2026-12-13: a wrist shot at an open net, OPEN116)
        self.chase116 = version == 114              # (114 from 2026-12-13: the burst for a loose puck, CHASE116)
        self.wise114 = version == 114               # trial 114: 112 noticing a person in goal who stops it (WISE114)
        self.w_stops = self.w_goals = 0
        self.w_trick, self.w_rolled = None, False
        if version in (113, 114):
            self.gk112 = True
        if version == 113 and _os.environ.get("NHL94_COVER_FIRST"):     # the play-outs' "cover first" as whole games
            self.cover_cfg["mate"] = None
            self.gk_cfg["yield"] = 50
            if _os.environ["NHL94_COVER_FIRST"] == "wide":              # 16 games: the cover on at 3% of their one-timer
                self.cover_cfg.update(wide=(70, 125), off=6, burst=25)  # passes (no receiver within 60 of the slot spot)
            if _os.environ["NHL94_COVER_FIRST"] == "early":             # wide: still on at 4%, no receiver in the box on 64% of
                self.cover_cfg.update(wide=(95, 190), off=6, burst=25, zone=330)   # the zone's samples, 75 from him when one was
        if version in (111, 112, 113, 114):
            version = 110
        self.nn105 = version == 105                 # 105: 103 following people's goals frame by frame (NN105)
        self.nn105_cfg = dict(NN105)
        self.nn_at = (-1, -1)
        self.otp_on = version == 108                # 108: 105 with people's one-timer pass (OTPASS)
        self.otp_cfg = dict(OTPASS)
        if version == 108:
            self.nn105 = True
        self.ps = False
        self.ea110 = version == 110                 # 110: 108 with people's EA Special (EA110)
        self.ea_cfg = dict(EA110)
        if version == 110:
            self.nn105 = self.otp_on = True
        self.bk109 = version in (109, 110)                 # 109: 108 leaving a clean breakaway to 92's deke (ALONE92)
        if version == 109:
            self.nn105 = self.otp_on = True
        self.pass106 = version == 106               # 106: 105 keeping 103's one-timer passes (the pass first, PASS106)
        self.nn105 = self.nn105 or self.pass106
        if version == 107:                          # 107: 105 begun and kept nearer their skaters (SNES Bot 6's room 15, abort 11)
            self.nn105 = True
            self.nn105_cfg.update(room=15, abort=11)
        if version in (105, 106, 107, 108, 109, 110):
            version = 103
        self.rng = __import__("random").Random(7919 * team + (51 if version in (52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104) else version))   # version 40's draws
        self.v52 = version == 52
        self.v53 = version in (53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v54 = version in (54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v55 = version in (55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v56 = version in (56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v57 = version in (57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v58 = version in (58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v59 = version in (59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v60 = version in (60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v61 = version in (61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v62 = version in (62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v63 = version in (63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v64 = version == 64
        self.v65 = version == 65
        self.v66 = version == 66
        self.v67 = version in (67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v68 = version in (68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)
        self.v69 = version == 69
        self.v71 = version == 71            # 71: 68 taking the puck to the low wing (LOW71) before the one-timer pass
        self.v70 = version == 70            # 70: 68 with the one-timer pass only when it goes WIDE70 across
        self.v73 = version == 73            # 73: 72 passing before a wrist shot from outside the prime area (FIRST73)
        self.v74 = version in (74, 76, 77)           # 74: 72 with its pass lanes checked where the defenders will be (LANE74)
        self.v75 = version in (75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 75: 72 with one-timer passes for its plain wrist shots (SHOT75)
                                            # 76: 75 with 74's pass lanes (a pass held back is carried on, not shot)
        self.v78 = version == 78            # 78: 75 cycling along its own side's boards (CYCLE78), not across the slot
        self.v83 = version == 83            # 83: 81 for any shooter, more often (THREAT83: 81 came up once in 4 games)
        self.v81 = version in (81, 83)           # 81: 80 threatening the one-timer pass, then the slapshot away from it (THREAT81)
        self.v82 = version == 82            # 82: 80 with the straight-on one-timer from the blue line (STRAIGHT82)
        self.v84 = version in (84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 84: 80 with the high slot's pass to a teammate in front (HIGH84)
        self.v85 = version in (85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)            # 85: 84 mashing B at a faceoff before the drop, the d-pad toward our net (FACEOFF85)
        self.v86 = version in (86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 86: 85 bursting back with C when behind the play (BACK86)
        self.v87 = version in (87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 87: 86 switching with B to a goal-side teammate when behind the play (SWITCH87), bursts at people's rate
        self.v88 = version in (88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 88: 87 aiming the wrist shot away from the goalie measured from the puck's line to the net (AIM88)
        self.v89 = version in (89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 89: 88's aim only with the goalie AIM88["off"]+ off the shot line, else 32's
        self.v90 = version == 90           # 90: 89 starting a slapshot across only when the release falls in the net's far half (SLAP90)
        self.v91 = version in (91, 94, 95, 96, 97, 98)           # 91: 89 (not 90) holding the slot in the pass lane when a teammate is on the carrier in our zone (SLOT91)
        self.v92 = version in (92, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 92: 89 (not 90-91) taking a breakaway to the deke, no passing (ALONE92)
        self.v93 = version == 93            # 93: 89 (not 90-92) starting slapshots across to release just inside the far post (SLAP93)
        self.v94 = version in (94, 95, 96, 97, 98)           # 94: 89 + 91 + 92, forechecking / charging back (FORE94), corner pressure for variety (CORNER94), off the crease (CREASE94)
        self.v95 = version == 95            # 95: 94 + C bursts on the way back to the slot hold (SLOT95)
        self.v96 = version == 96            # 96: 94 (not 95) without the B tap to the chaser with the carrier in our zone (SLOT96)
        self.v97 = version in (97, 98)           # 97: 94 (not 95-96) back toward the slot on their rush when a teammate is on the carrier (TRANS97)
        self.v98 = version == 98            # 98: 97 with no B tap to the chaser while they carry anywhere, TRANS97 "f" 0.25 (TRANS98)
        self.v99 = version in (99, 100, 103, 104)     # 99: 89 + 92 (the breakaway deke) + CREASE94 only, no defence changes
        self.v102 = version == 102          # 102: 99 with the backside floater (FLOAT102)
        self.v104 = version == 104          # 104: 103 aiming the slapshot away from the goalie in its last frames (REAIM104)
        self.v103 = version in (103, 104)   # 103: 99 with the slapshot's aims in screen directions at both nets (99's are mirrored at the bottom net: SLAP103)
        self.v101 = version == 101          # 101: 100's steering with a 16 start and the deke's bail-outs (BAIL101)
        self.v100 = version == 100          # 100: 99 starting the breakaway deke only on its spot (ALIGN100), else the wrist shot
        self.v80 = version in (80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 80: 79 aiming every slapshot at the far side (FAR80)
        self.v79 = version in (79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104)           # 79: 75 with slapshots from the slot only (SLOT79)
        self.v77 = version == 77            # 77: 76 shooting once it has held the puck HOLD77 frames in the zone
        if version in (51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104):                     # 51: 50 with sweep1's settings (env overrides still win); 52: DEF52
            use_sweep1(SWEEP68 if version in (72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104) else SWEEP1)     # 72: 68 with sweep68's best; 73: 72 passing first; 74: LANE74
            version = 50
        self.version = version                      # 1: the deke, slapshot and close-in shot only (bot1);
        self.struck = -999
        self.deke = DEKE6 if version >= 6 else DEKE
        self.swing_had = {}
        self.mate = None                            # 2: the deke only on a clear path, and the one-timer (bot2);
                                                    # 3: every deke, and the one-timer (bot3);
                                                    # 4: 3 with the deke's entry steered to the standing set-up's
                                                    # path (bot4); 5: 4 with the one-timer only to a receiver
                                                    # close in, the pass across (bot5); 6: 5 with the deke
                                                    # re-timed with everyone on the ice (bot6);
                                                    # 7-8 the EA Special; 9 6 with the slowed
                                                    # left-hander's bail-out (bot9); 10-11 his own
                                                    # net (bot10, bot11)
        self.team = team                            # 0 Home (records 0-5), 1 Away (6-11)
        self.mine = range(6) if team == 0 else range(6, 12)
        self.theirs = range(6, 12) if team == 0 else range(6)
        self.phase = "free"
        self.t = 0                                  # frames in this phase
        self.frame = 0
        self.log = []                               # (frame, event, details)
        self.b_down = False
        self.stuck, self.last = 0, (0, 0)            # set on each carry (a received pass can start one first)

    # --- reading
    def read(self, e):
        P = {}
        for k in list(range(12)) + [PUCK]:
            r = rec(k)
            P[k] = dict(x=e.sw(r), y=e.sw(r + 0x14), z=e.sw(r + 0x18), vx=e.sw(r + 0x28) / 4096, vy=e.sw(r + 0x2A) / 4096,
                        pos=e.b(r + 0x35), flags=e.b(r + 0x62), face=e.b(r + 0x55) & 7, left=e.b(r + 0x76) & 1,
                        anim=e.w(r + 0x58), shp=e.b(r + 0x6C), wt=e.b(r + 0x67))
        own = e.w(PUCKC)
        return P, (own if own < 12 else None)

    # --- deciding
    def step(self, e):
        """The buttons to hold this frame."""
        self.frame += 1
        P, owner = self.read(e)
        if self.v94:                                # the score (the live runners read it beside the block)
            try:
                h, w = e.w(0xC6DA), e.w(0xCA3E)
                self.diff = (h - w) if self.mine[0] == 0 else (w - h)
            except KeyError:
                self.diff = 0
        if self.wise114:
            self.wise_watch(e, P)
        self.ps = PENSHOT["on"] and self.penshot(e, P)
        # at a penalty shot a skater sent off the ice can keep the person flag (the SNES): the one on the ice is ours
        me = next((k for k in self.mine if P[k]["flags"] & 8 and not (self.ps and P[k]["pos"] == 0xFF)), None)
        if me is None:
            return []
        if self.ps and P[me]["pos"] == 0 and owner != me:
            return self.ps_goalie(P, me)
        if self.cover113 and owner in self.theirs and self.frame % 10 == 0 and _os.environ.get("NHL94_COVER_LOG"):
            gk0 = next((k for k in self.mine if P[k]["pos"] == 0), None)     # (a trial's count: what the bot is doing
            if gk0 is not None:                                              # while their carrier is in our zone)
                ny0 = NET_Y if P[gk0]["y"] > 0 else -NET_Y
                out0 = abs(ny0 - P[owner]["y"])
                if out0 < 178:
                    rk = self.receiver(P, owner, ny0, self.cover_cfg)
                    self.note("dz", gk=me == gk0, cover=getattr(self, "cover_f", -9) == self.frame - 1, rec=rk is not None,
                              out=round(out0), dr=round(math.hypot(P[rk]["x"] - P[me]["x"], P[rk]["y"] - P[me]["y"])) if rk is not None else None)
        if getattr(self, "open_watch", None):         # an open-net shot followed to the goal line (the log only)
            W, q = self.open_watch, P[PUCK]
            W[1] -= 1
            if W[0] * q["y"] >= NET_Y - 2 or W[1] <= 0:
                self.note("open shot end", x=round(q["x"]), out=round(NET_Y - W[0] * q["y"]), z=round(q.get("z", 0)),
                          line=W[0] * q["y"] >= NET_Y - 2, left=W[1])
                self.open_watch = None
        if self.gk112 and not self.ps:
            gplay = self.goalie112(P, me, owner)
            if gplay is not None:
                return gplay
        # a one-timer struck: a teammate in a shooting swing he began without the puck, the puck hit away from him
        pk = P[PUCK]
        for k in self.mine:
            swing = P[k]["anim"] in SHOOT_ANIMS
            if swing and k not in self.swing_had:
                self.swing_had[k] = owner == k              # the swing began: with the puck or without
            elif not swing:
                self.swing_had.pop(k, None)
            if swing and not self.swing_had[k] and owner != k and self.frame - self.struck > 30 \
                    and math.hypot(pk["x"] - P[k]["x"], pk["y"] - P[k]["y"]) < 25 \
                    and math.hypot(pk["vx"], pk["vy"]) > 1.2:
                self.struck = self.frame
                g = next((j for j in self.theirs if P[j]["pos"] == 0), self.theirs[-1])
                sg = 1 if P[g]["y"] > 0 else -1
                self.log.append(dict(f=self.frame, ev="strike", by=k, x=sg * P[k]["x"], y=sg * P[k]["y"],
                                     gx=sg * P[g]["x"], gy=sg * P[g]["y"], v=round(math.hypot(pk["vx"], pk["vy"]), 2)))
        their_goalie = next((k for k in self.theirs if P[k]["pos"] == 0), self.theirs[-1])
        s = 1 if P[their_goalie]["y"] > 0 else -1           # the net we attack
        self.att_s, self.att_g = s, their_goalie
        if owner == me and P[me]["pos"] == 0:
            # our goalie has it (manual goalies: the pad drives him): pass to the nearest teammate after a moment
            self.t = self.t + 1 if self.phase == "goalie" else 0
            self.phase = "goalie"
            if self.v62:
                return self.goalie_pass(P, me)
            mate = min((math.hypot(P[k]["x"] - P[me]["x"], P[k]["y"] - P[me]["y"]), k) for k in self.mine if k != me)[1]
            d = dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"])
            return (["B"] if 20 <= self.t < 23 else []) + pad(d)
        if self.phase == "goalie":
            self.phase, self.t = "free", 0
        if self.phase == "shot" and getattr(self, "c_left", 0) > 0:
            self.c_left -= 1                                # the one-timer's C, held 3 frames
            self.t += 1
            return ["C"] + pad(dir_to(0, s))
        if self.phase in ("ea", "ea2") and owner is None and self.t > 1:
            kind = "ea" if self.phase == "ea" else "ea follow"
            self.note("shot", kind=kind)                    # the first shot (or the follow-up) has left
            if kind == "ea":
                self.phase = "eaf"
        if self.phase == "eaf":                             # after the first shot: at the puck, the follow-up
            self.t += 1
            if owner == me:
                self.phase, self.t = "ea2", 0
            elif owner is not None or self.t > 70:
                self.log.append(dict(f=self.frame, ev="ea end", owner=owner, t=self.t,
                                     goalie=owner is not None and P[owner]["pos"] == 0))
                self.phase, self.t = "shot", 91
            elif getattr(self, "ea110", False) and self.ea_cfg["pre"] and getattr(self, "ea_s", None):
                m, D, es = P[me], self.ea_cfg, self.ea_s
                if es * pk["vy"] > 0.5 and self.t < 25:     # the shot still on its way in: to where the rebound comes
                    tx, ty = self.ea_side * D["spot"][1], es * (NET_Y - D["spot"][0])
                else:                                       # loose: where he can meet it
                    k = min(20.0, math.hypot(pk["x"] - m["x"], pk["y"] - m["y"]) / D["lead"])
                    tx, ty = pk["x"] + k * pk["vx"], pk["y"] + k * pk["vy"]
                return pad(dir_to(tx - m["x"], ty - m["y"]))
            else:
                return pad(dir_to(pk["x"] + 4 * pk["vx"] - P[me]["x"], pk["y"] + 4 * pk["vy"] - P[me]["y"]))
        if owner == me and self.phase == "shot" and self.t < 15:
            self.t += 1                                     # the shot hasn't left the stick yet
            return []
        if self.nn105 and owner != me and self.phase in ("nn", "nnp"):
            if self.phase == "nnp":
                self.phase, self.t = "shot", 16         # the imitated shot has left (NN105)
            else:
                self.note("nn lost", t=self.t)
                self.phase, self.t = "free", 0
        if owner != me and self.phase == "ean":
            self.note("ea lost", t=self.t)
            self.phase, self.t = "free", 0
        if owner != me:
            self.deep_carry = None
        if owner == me:
            out = self.offence(P, me, s, their_goalie)
            # trace only (2026-11-12, the user: carrying out of the attacking zone is people's mistake, not a play):
            # a carry that got within 140 of the goal line and then crosses back over the blue line
            ay = s * P[me]["y"]
            if NET_Y - ay < 140:
                self.deep_carry = me
            elif getattr(self, "deep_carry", None) == me and ay < 89:
                self.deep_carry = None
                near = min(math.hypot(P[k]["x"] - P[me]["x"], P[k]["y"] - P[me]["y"]) for k in self.theirs if k != their_goalie)
                self.note("zone exit", phase=self.phase, press=out, ax=round(s * P[me]["x"]), vy=round(s * P[me]["vy"], 2),
                          near=round(near), plan=getattr(self, "plan", None))
        elif self.phase == "pass" and self.t < 70 and owner is None:
            self.t += 1                                     # the pass is on its way
            d = dir_to(0, s)                                # the d-pad toward the net while it travels
            if self.version < 5:                            # C at once (versions 2-4: the swing was over before
                if self.t == 8:                             # the puck came: no one-timer ever struck)
                    self.note("shot", kind="pass")
                return (["C"] if self.t < 12 else []) + pad(d)
            r = P[me] if me != self.passer else P[self.mate]
            if getattr(self, "relief", False):         # version 30's relief pass: no one-timer, he skates to it
                return pad(dir_to(pk["x"] + 4 * pk["vx"] - r["x"], pk["y"] + 4 * pk["vy"] - r["y"]))
            # C once the puck is about ARRIVE frames from the receiver (control passes to him as it leaves)
            dx, dy = r["x"] - pk["x"], r["y"] - pk["y"]
            dist = math.hypot(dx, dy) or 1
            closing = ((pk["vx"] - r["vx"]) * dx + (pk["vy"] - r["vy"]) * dy) / dist
            if dist < 24 or closing > 0.3 and dist / closing < ARRIVE:
                self.note("shot", kind="pass")             # the pass for a one-timer (a "strike" if he swings)
                self.c_left = 3
            return pad(d)
        else:
            if self.phase not in ("free", "shot"):
                self.note("lost", phase=self.phase, carrier=owner, t=self.t, ax=round(s * P[me]["x"]), ay=round(s * P[me]["y"]))
            elif self.phase == "shot" and self.t > 90:
                self.phase = "free"
            self.t += 1
            if self.version == 19 and self.phase == "shot" and owner is None and pk["z"] >= 0:
                # version 19: after our shot, at the loose puck (the rebound) a few frames ahead; B switches to a
                # teammate much nearer it (16 fell back on the defence's faceoff rule: B mashed toward our net)
                tx, ty = pk["x"] + 4 * pk["vx"], pk["y"] + 4 * pk["vy"]
                dist = {k: math.hypot(P[k]["x"] - tx, P[k]["y"] - ty) for k in self.mine if P[k]["pos"] != 0}
                near_k = min(dist, key=dist.get)
                out = pad(dir_to(tx - P[me]["x"], ty - P[me]["y"]))
                if near_k != me and dist[near_k] + 30 < dist.get(me, 999) and self.frame % 10 == 0:
                    out = ["B"] + out
                return out
            out = self.defence(P, me, owner, s)
        return out

    def shorthanded(self, P):
        """Fewer of our skaters on the ice than theirs (a player serving a penalty is off: position $FF)."""
        n = lambda ks: sum(1 for k in ks if P[k]["pos"] not in (0, 0xFF))
        return n(self.mine) < n(self.theirs)

    def penshot(self, e, P):
        """A penalty shot under way (PENSHOT)."""
        try:
            return bool(e.w(0xC2F2) & 0x0400)
        except (KeyError, AttributeError, IndexError):
            return False                            # (the Genesis keeps the off-ice players' positions: no telling from P)

    def goalie112(self, P, me, owner):
        """Trial 112: take the goalie against a carrier in on him; None: the rest of the play."""
        G, m, pk = self.gk_cfg, P[me], P[PUCK]
        gk = next((k for k in self.mine if P[k]["pos"] == 0), None)
        if gk is None:
            return None
        ny = NET_Y if P[gk]["y"] > 0 else -NET_Y
        sn = 1 if ny > 0 else -1                    # toward our net
        threat = False
        if owner in self.theirs:
            c = P[owner]
            out = abs(ny - c["y"])
            # "side_out" / "side_mid" (2026-12-13, the user's game against 114: 8 close shots with the bot in goal, no
            # goal; 5 with the computer left in, 3 goals, 4 of the 5 skating across at +0.15 a frame in or going away,
            # so not "coming in"): this close to the goal line and this near the middle, any heading is a threat
            if out <= G["out"] and abs(c["x"]) <= G["mid"] and sn * c["vy"] > G["in"] \
                    or out <= G.get("side_out", 0) and abs(c["x"]) <= G["side_mid"]:
                threat = True
                if G["alone"]:
                    for k in self.mine:
                        if P[k]["pos"] in (0, 0xFF):
                            continue
                        d = math.hypot(P[k]["x"] - c["x"], P[k]["y"] - c["y"])
                        if d < G["near"] or (sn * (P[k]["y"] - c["y"]) > 0 and d < G["ahead"]):
                            threat = False
                            break
            if threat and G.get("yield") and out > G["yield"]:
                V = self.cover_cfg
                if self.receiver(P, owner, ny, V) is not None:
                    threat = False
                    self.gk_on = -999               # (and out of the goal if in it)
            if not threat and G.get("pt_zone") and out <= G["pt_zone"]:
                for k in self.theirs:               # a receiver waiting in the slot: the one-timer pass threatens
                    if k != owner and P[k]["pos"] not in (0, 0xFF) and abs(P[k]["x"]) <= G["pt_mid"] \
                            and abs(ny - P[k]["y"]) <= G["pt_slot"]:
                        threat = True
                        break
            if not threat and getattr(self, "gk_on", -999) == self.frame - 1 and me == gk \
                    and out <= max(G["out"], G.get("pt_zone", 0)) + 20:
                threat = True                       # once in goal, to the end of his chance
            if threat and (SKILL112["gk"] < 1 or SKILL112["gk_break"] < 1):
                if self.frame - getattr(self, "gk_seen", -999) > SKILL112["gap"]:   # a new carrier coming in: how well?
                    alone = True
                    for k in self.mine:
                        if P[k]["pos"] in (0, 0xFF):
                            continue
                        d = math.hypot(P[k]["x"] - c["x"], P[k]["y"] - c["y"])
                        if d < G["near"] or (sn * (P[k]["y"] - c["y"]) > 0 and d < G["ahead"]):
                            alone = False
                            break
                    well = self.rng.random() < SKILL112["gk_break" if alone else "gk"]
                    self.gk_way = None if well else self.rng.choice(SKILL112["poor"])
                    self.gk_from = self.frame
                    if self.gk_way:
                        self.note("gk poor", way=self.gk_way, alone=alone)
                self.gk_seen = self.frame
        elif owner is None and me == gk and math.hypot(pk["x"], pk["y"] - ny) < max(G["loose"], G.get("stay", 0)):
            threat = True                           # a loose puck by the net, or their pass in the zone: stay
        if me == gk:
            if owner == me:
                return None
            if threat:
                self.gk_on = self.frame
                dx, dy = pk["x"], pk["y"] - ny
                if G.get("lead") and owner in self.theirs and abs(ny - P[owner]["y"]) <= G["lead_out"] \
                        and (not G.get("lead_side") or abs(P[owner]["vx"]) >= G["lead_side"]
                             and abs(P[owner]["vx"]) > abs(P[owner]["vy"])):
                    # a carrier cutting across close in (a player against the bot, 2026-12-13: its goalie does not
                    # stop cross-crease goals): the line to where the puck will be "lead" frames on, not where it is
                    dx += G["lead"] * P[owner]["vx"]
                lead_rx = None
                if G.get("pass_lead") and owner is None:
                    lead_rx = self.pass_target(P, G, ny)
                    if lead_rx is not None:
                        if self.frame - getattr(self, "gk_pass_f", -999) > 30:
                            self.note("gk pass", out=round(abs(ny - lead_rx[1])))
                        self.gk_pass_f = self.frame
                        dx += G["pass_lead"] * (lead_rx[0] - pk["x"])
                        dy += G["pass_lead"] * (lead_rx[1] - pk["y"])
                L = math.hypot(dx, dy) or 1
                way = getattr(self, "gk_way", None)
                d = min(SKILL112[way] if way in ("deep", "far") else G["depth"], L / 2)
                if lead_rx is not None and G.get("pl_depth") is not None:
                    d = min(G["pl_depth"], L / 2)
                tx, ty = d * dx / L, ny + d * dy / L
                if (G.get("shot_line") or G.get("sl_c")) and owner is None and sn * pk["vy"] >= G["sl_speed"]:
                    xc = pk["x"] + (ny - pk["y"]) / pk["vy"] * pk["vx"]          # where it crosses our goal line
                    if abs(xc) <= G["sl_wide"]:
                        if self.frame - getattr(self, "gk_shot_f", -999) > 30:
                            self.note("gk shot", x=round(xc))
                        self.gk_shot_f = self.frame
                        if G.get("shot_line"):
                            ty = ny - sn * G["depth"]
                            tx = pk["x"] + (ty - pk["y"]) / pk["vy"] * pk["vx"]
                        if G.get("sl_c"):
                            sp = math.hypot(pk["vx"], pk["vy"])
                            rx, ry = m["x"] - pk["x"], m["y"] - pk["y"]
                            t_at = (rx * pk["vx"] + ry * pk["vy"]) / (sp * sp)
                            if 0 < t_at <= G["sl_c"] and abs(rx * pk["vy"] - ry * pk["vx"]) / sp <= G["sl_reach"] \
                                    and self.frame - getattr(self, "gk_c_f", -999) > 40:
                                self.gk_c_f = self.frame
                                self.note("gk save")
                                return ["C"]
                if G.get("post_line") is not None and sn * (ny - pk["y"]) < G["post_line"]:
                    # the puck at or behind our goal line (the user's games of 2026-12-14: a carrier in the corner
                    # behind the line drew the goalie after him, 22-23% of the goalie's samples under the bot behind
                    # the goal line in two of three games, stuck on a post for the winner): the near post, in front
                    tx, ty = max(-G["post_x"], min(G["post_x"], pk["x"])), ny - sn * G["post_front"]
                if math.hypot(tx - m["x"], ty - m["y"]) <= G["tol"]:
                    return []
                return pad(dir_to(tx - m["x"], ty - m["y"]))
            self.gk_b = not getattr(self, "gk_b", False)   # back to a skater: B tapped
            return [G["leave"]] if self.gk_b else []
        way = getattr(self, "gk_way", None)
        if threat and (way == "none" or way == "late" and self.frame - self.gk_from < SKILL112["lag"]):
            return None                             # SKILL112: left to the computer, or taken late
        if threat and self.frame >= getattr(self, "gk_wait", 0):
            if self.frame - getattr(self, "gk_take", -999) > 120:
                self.note("gk take", out=round(abs(ny - P[owner]["y"])))
            self.gk_n = getattr(self, "gk_n", 0) + 1 if self.frame - getattr(self, "gk_take", -999) == 1 else 1
            self.gk_take = self.frame
            if self.gk_n > 40:                      # B held and no goalie (the Goalie option on Auto): leave it a while
                self.note("gk none")
                self.gk_wait = self.frame + 3600
                return None
            return [G["take"]]
        return None

    def pass_target(self, P, G, ny):
        """Trial 117: where their pass's receiver will be when the puck reaches him (x, y), or None: the first of
        theirs within pl_reach of the moving puck's path, reached within pl_time frames, within pl_out of our goal
        line (ny: our net's Y)."""
        pk = P[PUCK]
        vx, vy = pk["vx"], pk["vy"]
        v2 = vx * vx + vy * vy
        if v2 < G["pl_speed"] ** 2:
            return None
        best = None
        for k in self.theirs:
            a = P[k]
            if a["pos"] in (0, 0xFF):
                continue
            rx, ry = a["x"] - pk["x"], a["y"] - pk["y"]
            t = (rx * vx + ry * vy) / v2
            if not 0 < t <= G["pl_time"]:
                continue
            if abs(rx * vy - ry * vx) / math.sqrt(v2) > G["pl_reach"]:
                continue
            x, y = a["x"] + t * a["vx"], a["y"] + t * a["vy"]
            if abs(ny - y) > G["pl_out"]:
                continue
            if best is None or t < best[0]:
                best = (t, x, y)
        return best and best[1:]

    def ps_goalie(self, P, me):
        """The goalie at a penalty shot against us (PENSHOT): on the line from his net's middle to the puck."""
        m, pk = P[me], P[PUCK]
        ny = NET_Y if m["y"] > 0 else -NET_Y
        dx, dy = pk["x"] - 0, pk["y"] - ny
        L = math.hypot(dx, dy) or 1
        d = min(PENSHOT["depth"], L / 2)
        tx, ty = d * dx / L, ny + d * dy / L
        if self.frame % 60 == 0:
            self.note("ps goalie", x=round(m["x"]), y=round(m["y"]), tx=round(tx), ty=round(ty))
        if math.hypot(tx - m["x"], ty - m["y"]) <= PENSHOT["tol"]:
            return []
        return pad(dir_to(tx - m["x"], ty - m["y"]))

    def receiver(self, P, owner, ny, V):
        """The one-timer's likely receiver for COVER113: theirs (not the carrier) within "slot" of the spot "front"
        out from our net at ny; with "wide" (across, out), the one nearest the net within that box instead."""
        sn = 1 if ny > 0 else -1
        if V.get("wide"):
            rs = [(abs(ny - P[k]["y"]), k) for k in self.theirs if k != owner and P[k]["pos"] not in (0, 0xFF)
                  and abs(P[k]["x"]) <= V["wide"][0] and abs(ny - P[k]["y"]) <= V["wide"][1]]
        else:
            sx, sy = 0.0, ny - sn * V["front"]
            rs = [(math.hypot(P[k]["x"] - sx, P[k]["y"] - sy), k) for k in self.theirs if k != owner and P[k]["pos"] not in (0, 0xFF)]
            rs = [r for r in rs if r[0] < V["slot"]]
        return min(rs)[1] if rs else None

    def wise_watch(self, e, P):
        """Trial 114: a person in their goal stopping our shots from close in (WISE114)."""
        W = WISE114
        g = next((k for k in self.theirs if P[k]["pos"] == 0), None)
        person = g is not None and bool(P[g]["flags"] & 8)
        try:
            score = e.w(0xC6DA if self.team == 0 else 0xCA3E)
        except KeyError:
            score = 0
        if g is not None:
            ny = NET_Y if P[g]["y"] > 0 else -NET_Y
            self.w_out = math.hypot(P[PUCK]["x"], P[PUCK]["y"] - ny)
        self.w_person, self.w_score = person, score
        pend = getattr(self, "w_pend", None)
        if pend:
            if person and self.frame - pend[0] <= W["after"]:
                pend[1] = True
            if self.frame - pend[0] >= W["wait"]:
                if pend[1]:
                    goal = score > pend[2]
                    self.w_goals += goal
                    self.w_stops += not goal
                    self.note("wise seen", goal=goal, stops=self.w_stops, goals=self.w_goals)
                self.w_pend = None

    def wise(self, P, me, s, g):
        """Trial 114: wary of a person in goal, a trick on some visits to the attacking zone; None: the usual play."""
        W, m = WISE114, P[me]
        ax, ay = s * m["x"], s * m["y"]
        out, S = NET_Y - ay, W["swerve"]
        if self.phase == "swerve":
            self.t += 1
            d = self.sw_dir
            gx = s * P[g]["x"] if g is not None else 0
            if (ax - gx) * d >= S["past"] or self.t > S["frames"] or out < S["least"]:
                self.phase, self.t = "wrist", 0
                self.cross_aim = 1 if d * s > 0 else 7          # high, the way he is moving (61's cross-crease aim)
                self.note("wrist start", ax=round(ax), ay=round(ay), wise="swerve", t=self.t)
                return None
            return pad(dir_to(s * d, s * S["ahead"]))
        if ay < 89:
            self.w_trick, self.w_rolled = None, False
            return None
        if self.w_stops < W["stops"] or self.w_stops <= self.w_goals or self.ps or g is None:
            return None
        if not self.w_rolled:
            self.w_rolled = True
            self.w_trick = self.rng.choice(W["tricks"]) if self.rng.random() < W["p"] else None
            if self.w_trick == "side" and m["left"]:
                self.w_trick = "early"
            if self.w_trick:
                self.note("wise trick", trick=self.w_trick, ax=round(ax), ay=round(ay))
        t = self.w_trick
        if t == "swerve" and self.phase in ("carry", "free", "nn", "drive") and out <= S["out"] \
                and S["ax"][0] <= abs(ax) <= S["ax"][1] and s * m["vy"] > 0.3:
            self.w_trick = None
            self.sw_dir = -1 if ax > 0 else 1               # across, to the far side
            self.phase, self.t = "swerve", 0
            self.note("wise swerve", ax=round(ax), ay=round(ay), gx=round(s * P[g]["x"]))
            return pad(dir_to(s * self.sw_dir, s * S["ahead"]))
        if t is None or self.phase not in ("carry", "free", "nn"):
            return None
        if t == "pass" and self.otp_on:
            cfg = self.otp_cfg
            self.otp_cfg = dict(cfg, near=cfg["near"] * W["near"], rate=cfg["rate"] * W["rate"], every=1)
            try:
                play = self.otpass(P, me, s, g)
            finally:
                self.otp_cfg = cfg
            if play is not None:
                self.w_trick = None
                self.note("wise pass")
            return play
        if t == "early" and W["early"][0] <= out <= W["early"][1] and abs(ax) < W["early"][2] and s * m["vy"] > 0:
            self.w_trick = None
            self.phase, self.t = "wrist", 0
            self.note("wrist start", ax=round(ax), ay=round(ay), wise=True)
            return None
        if t == "side" and getattr(self, "bk92", False):
            self.side = -getattr(self, "side", 1)
            self.w_trick = None
            self.note("wise side", side=self.side)
        return None

    def note(self, what, **kw):
        self.log.append(dict(f=self.frame, ev=what, **kw))
        if what == "shot" and getattr(self, "wise114", False) and kw.get("kind") != "pass" \
                and getattr(self, "w_out", 999) <= WISE114["close"] and not getattr(self, "w_pend", None):
            self.w_pend = [self.frame, self.w_person, self.w_score]
        if what in ("lost", "shot"):
            self.phase, self.t = ("shot" if what == "shot" else "free"), 0
        if what == "pass start" and kw.get("ay", 0) > 89:
            self.zpass = getattr(self, "zpass", 0) + 1   # passes on this visit to the attacking zone (73)

    def otpass(self, P, me, s, g):
        """People's one-timer pass (OTPASS): B and the d-pad at the teammate, or None."""
        D, m = self.otp_cfg, P[me]
        if g is None or self.phase not in ("carry", "free", "shot", "nn") or s * m["y"] < 89 or self.frame % D["every"]:
            return None
        L, sc, cap, K = ot_passes(D["file"]), D["scale"], D["cap"], D["k"]
        sk = [(P[k]["x"], P[k]["y"]) for k in self.theirs if k != g and P[k]["pos"] not in (0, 0xFF)]
        best = None
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            r = P[k]
            if s * r["y"] < 89:
                continue
            mir = 1 if r["x"] >= m["x"] else -1
            dx, dy = r["x"] - m["x"], r["y"] - m["y"]
            L2 = dx * dx + dy * dy or 1
            lane = cover = cap
            for x, y in sk:
                t = max(0.0, min(1.0, ((x - m["x"]) * dx + (y - m["y"]) * dy) / L2))
                lane = min(lane, math.hypot(x - m["x"] - t * dx, y - m["y"] - t * dy))
                cover = min(cover, math.hypot(x - r["x"], y - r["y"]))
            q = (NET_Y - s * m["y"], mir * m["x"], NET_Y - s * r["y"], mir * r["x"], mir * P[g]["x"], lane, cover)
            near = sorted((sum(((a[i] - q[i]) / sc[i]) ** 2 for i in range(7)), a[7]) for a in L)[:K]
            dist = sum(d ** 0.5 for d, _ in near) / K
            rate = sum(goal for _, goal in near) / K
            if dist <= D["near"] and rate >= D["rate"] and (best is None or rate > best[0]):
                best = (rate, dist, k)
        if best is None:
            return None
        rate, dist, mate = best
        self.mate, self.relief = mate, False
        self.phase, self.t, self.passer = "pass", 0, me
        self.note("pass start", ax=round(s * m["x"]), ay=round(s * m["y"]), onetimer=True, people_pass=True, rate=round(rate, 2), d=round(dist, 2))
        return ["B"] + pad(dir_to(P[mate]["x"] - m["x"], P[mate]["y"] - m["y"]))

    def nnplay105(self, P, me, s, g):
        """People's goals followed frame by frame (NN105): the buttons, or None for the rest of the play."""
        D, m = self.nn105_cfg, P[me]
        if self.phase == "nnp":                         # after the C press: that goal's presses to their end
            st = self.np
            if st["i"] >= len(st["press"]):
                return None
            side, din, c = st["press"][st["i"]]
            st["i"] += 1
            self.t += 1
            dx, dy = st["s"] * st["hm"] * side, st["s"] * din
            return (["C"] if c else []) + (pad(dir_to(dx, dy)) if dx or dy else [])
        if g is None:
            return None
        hm = 1 if m["left"] else -1
        out = NET_Y - s * m["y"]
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) for k in self.theirs
                    if k != g and P[k]["pos"] not in (0, 0xFF)), default=999)
        on = self.phase == "nn"
        if on:
            self.t += 1
            if near < D["abort"]:
                self.note("nn off", near=round(near), out=round(out))
                return None
        elif self.phase not in ("carry", "free", "shot") or not (D["out"][0] <= out <= D["out"][1]) or near < D["room"] \
                or s * m["vy"] < 0.3:
            return None
        x0, x1, x2, x3 = out, hm * s * m["x"], hm * s * m["vx"], s * m["vy"]
        x4, x5 = hm * s * P[g]["x"], hm * s * (P[PUCK]["x"] - m["x"])
        s0, s1, s2, s3, s4, s5 = D["scale"]
        band, fire, stick, ahead = D["band"], D["fire"], D["stick"], D["ahead"]
        lk, li = self.nn_at if on else (-1, -1)
        lim = (D["drop"] + stick) if on else D["start"]
        lim2 = (lim * 1.0001) ** 2
        reach = min(band, lim * 1.0001 * s0)
        bins, T = nn105_frames()
        best = (1e9, -1, -1)
        for b in range(int((out - reach) // D["bin"]), int((out + reach) // D["bin"]) + 1):
            for k, i, last, r0, r1, r2, r3, r4, r5 in bins.get(b, ()):
                if abs(r0 - out) > band:
                    continue
                q = ((r4 - x4) / s4) ** 2 + ((r0 - x0) / s0) ** 2
                if q > lim2:
                    continue
                q += ((r1 - x1) / s1) ** 2 + ((r5 - x5) / s5) ** 2
                if q > lim2:
                    continue
                d = (q + ((r2 - x2) / s2) ** 2 + ((r3 - x3) / s3) ** 2) ** 0.5
                if last and d > fire:
                    continue                            # the C press only from where a person pressed it
                if k == lk and li < i <= li + ahead:
                    d -= stick
                if (d, k, i) < best:
                    best = (d, k, i)
        d, k, i = best
        if k < 0 or d > (D["drop"] if on else D["start"]):
            if on:
                self.note("nn drop", d=round(d, 2) if k >= 0 else None, out=round(out))
            return None
        t = T[k]
        if not on:
            self.note("nn start", out=round(out), ax=round(s * m["x"]), d=round(d, 2), goal=k, move=t.get("move"))
            self.phase, self.t = "nn", 0
        self.nn_at = (k, i)
        if i == t["ta"]:
            self.np = {"press": [r[6:9] for r in t["fr"][i:]] + t["post"], "i": 1, "hm": hm, "s": s}
            self.note("shot", kind="nn", out=round(out), ax=round(s * m["x"]), d=round(d, 2), goal=k, move=t.get("move"),
                      hold=sum(1 for r in self.np["press"] if r[2]))
            self.phase, self.t = "nnp", 0
        side, din, c = t["fr"][i][6:9]
        dx, dy = s * hm * side, s * din
        return (["C"] if c else []) + (pad(dir_to(dx, dy)) if dx or dy else [])

    def defplay111(self, P, me, owner, s):
        """People's defending followed frame by frame (DEF111): the buttons, or None for the bot's own defence."""
        D, m, c = self.def_cfg, P[me], P[owner]
        co = NET_Y + s * c["y"]
        if co > D["zone"] or m["pos"] in (0, 0xFF):
            self.dn = None
            return None
        x = (co, s * c["x"], s * c["vx"], s * c["vy"], NET_Y + s * m["y"] - co, s * (m["x"] - c["x"]), s * m["vx"], s * m["vy"])
        sc = D["scale"]
        cells, T = def111_frames()

        def dist(k, i, mr):
            r = T[k][i]
            return (((r[0] - x[0]) / sc[0]) ** 2 + ((mr * r[1] - x[1]) / sc[1]) ** 2 + ((mr * r[2] - x[2]) / sc[2]) ** 2
                    + ((r[3] - x[3]) / sc[3]) ** 2 + ((r[4] - r[0] - x[4]) / sc[4]) ** 2 + ((mr * (r[5] - r[1]) - x[5]) / sc[5]) ** 2
                    + ((mr * r[6] - x[6]) / sc[6]) ** 2 + ((r[7] - x[7]) / sc[7]) ** 2) ** 0.5
        best = None
        if self.dn and self.frame - self.dn[3] <= 2:
            k, i, mr = self.dn[:3]
            for j in range(i + 1, min(len(T[k]), i + 1 + D["ahead"])):
                if T[k][j][13]:
                    break
                d = dist(k, j, mr)
                if d <= D["drop"] and (best is None or d < best[0]):
                    best = (d, k, j, mr)
            if best is None:
                self.note("def drop", out=round(co), n=self.dn[4])
        n = self.dn[4] + 1 if best else 0
        if best is None:
            cl = D["cell"]
            key = (int(x[0] // cl), int(x[1] // cl), int(x[4] // cl), int(x[5] // cl))
            lim = D["start"]
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    for e_ in (-1, 0, 1):
                        for f_ in (-1, 0, 1):
                            for k, i, mr in cells.get((key[0] + a, key[1] + b, key[2] + e_, key[3] + f_), ()):
                                d = dist(k, i, mr)
                                if d < lim:
                                    lim, best = d, (d, k, i, mr)
            if best is None:
                self.dn = None
                return None
            self.note("def start", out=round(co), d=round(best[0], 2))
        d, k, i, mr = best
        self.dn = (k, i, mr, self.frame, n)
        r = T[k][i]
        dx, dy = s * mr * r[8], s * r[9]
        return (["C"] if r[10] and D["c"] else []) + (["B"] if r[11] and D["b"] else []) + (pad(dir_to(dx, dy)) if dx or dy else [])

    def eaplay110(self, P, me, s, g):
        """People's EA Special approach followed frame by frame (EA110): the d-pad, or None for the rest of the play.
        At a person's C press the first shot is version 7's (phase "ea")."""
        D, m = self.ea_cfg, P[me]
        on = self.phase == "ean"
        if g is None or P[g]["flags"] & 8 or not (on or self.phase in ("carry", "free", "shot", "nn")):
            return self.ea_off("goalie") if on else None
        hm = 1 if m["left"] else -1
        out = NET_Y - s * m["y"]
        sk = [(NET_Y - s * P[k]["y"], hm * s * P[k]["x"]) for k in self.theirs if k != g and P[k]["pos"] not in (0, 0xFF)]
        x0, x1 = out, hm * s * m["x"]
        near = min((math.hypot(o - x0, a - x1) for o, a in sk), default=999)
        spot = min((math.hypot(o - D["spot"][0], a - D["spot"][1]) for o, a in sk), default=999)
        if on:
            self.t += 1
            if near < D["abort"] or spot < D["keep"]:
                return self.ea_off("near" if near < D["abort"] else "spot", near=round(near), spot=round(spot))
        elif not (D["out"][0] <= out <= D["out"][1]) or near < D["room"] or spot < D["clear"] or s * m["vy"] < 0.3:
            return None
        x2, x3 = hm * s * m["vx"], s * m["vy"]
        x4, x5 = hm * s * P[g]["x"], hm * s * (P[PUCK]["x"] - m["x"])
        s0, s1, s2, s3, s4, s5 = D["scale"]
        band, fire, stick, ahead = D["band"], D["fire"], D["stick"], D["ahead"]
        lk, li = self.ea_at if on else (-1, -1)
        rows, T = ea110_frames(D["use"], D["rel"])
        best = (1e9, -1, -1)
        for k, i, last, r0, r1, r2, r3, r4, r5 in rows:
            if abs(r0 - out) > band:
                continue
            d = (((r0 - x0) / s0) ** 2 + ((r1 - x1) / s1) ** 2 + ((r2 - x2) / s2) ** 2 + ((r3 - x3) / s3) ** 2
                 + ((r4 - x4) / s4) ** 2 + ((r5 - x5) / s5) ** 2) ** 0.5
            if last and d > fire:
                continue                                # the C press only from where a person pressed it
            if k == lk and li < i <= li + ahead:
                d -= stick
            if (d, k, i) < best:
                best = (d, k, i)
        d, k, i = best
        if k < 0 or d > (D["drop"] if on else D["start"]):
            return self.ea_off("drop", d=round(d, 2) if k >= 0 else None) if on else None
        t = T[k]
        if not on:
            self.note("ean start", out=round(out), ax=round(s * m["x"]), d=round(d, 2), near=round(near), spot=round(spot))
            self.phase, self.t = "ean", 0
        self.ea_at = (k, i)
        if i == t["ta"] and spot < D["press_spot"]:
            return self.ea_off("press", spot=round(spot)) if on else None
        if i == t["ta"]:
            hand = "L" if m["left"] else "R"
            self.ea_s, self.ea_side = s, (1 if m["x"] >= 0 else -1)
            self.phase, self.t = "ea", 0                # C now, aimed across (the carry's phase "ea" holds it)
            self.note("ea start", ax=round(s * m["x"]), ay=round(s * m["y"]), out=round(out), d=round(d, 2), hand=hand, s=s,
                      v=round(math.hypot(m["vx"], m["vy"]), 2), near=round(near), spot=round(spot), people=True)
            return ["C"] + pad(self.aview_s(s, self.ea_dir(2, hand)))
        side, din = t["fr"][i][6:8]
        dx, dy = s * hm * side, s * din
        return pad(dir_to(dx, dy)) if dx or dy else []

    def ea_off(self, why, **kw):
        self.note("ean off", why=why, t=self.t, **kw)
        self.phase, self.t = "carry", 0
        return None

    def offence(self, P, me, s, g):
        m = P[me]
        if getattr(self, "open116", False) and g is not None and self.phase in ("carry", "free", "nn", "drive") and not self.ps:
            # OPEN116 (2026-12-13, the user: the bot had his net open after his goalie gave the puck away and did not
            # shoot; in that game it held the puck 17 out in front with the goalie 40 from his net): their goalie
            # "away" from his net's middle and "off" the puck's line to it, the puck within "out" and not too wide for
            # the angle: the wrist shot at once, along the ice at the middle. (A pulled goalie counts: g is then a skater)
            O, q = OPEN116, P[g]
            out = NET_Y - s * m["y"]
            if 4 < out <= O["out"] and abs(m["x"]) <= O["wide"] + O["slope"] * out \
                    and math.hypot(q["x"], q["y"] - s * NET_Y) >= O["away"] and self.goalie_off(P, me, g, s) >= O["off"]:
                self.phase, self.t, self.open_shot = "wrist", 0, True
                self.note("wrist start", open=True, out=round(out), ax=round(s * m["x"]),
                          away=round(math.hypot(q["x"], q["y"] - s * NET_Y)))
        if getattr(self, "evade119", False) and g is not None and self.phase in ("carry", "free", "nn", "drive") and not self.ps:
            E = EVADE119
            if NET_Y - s * m["y"] > E["out"]:
                hit = None
                for o in self.theirs:
                    if o == g or P[o]["pos"] in (0, 0xFF):
                        continue
                    dx, dy = m["x"] - P[o]["x"], m["y"] - P[o]["y"]
                    d = math.hypot(dx, dy) or 1
                    if d > E["dist"]:
                        continue
                    closing = ((P[o]["vx"] - m["vx"]) * dx + (P[o]["vy"] - m["vy"]) * dy) / d
                    if closing >= E["closing"] and E["tmin"] <= (d - 18) / closing <= E["tmax"] and (hit is None or d < hit[0]):
                        hit = (d, dx / d, dy / d)
                if hit is not None:
                    px, py = -hit[2], hit[1]                    # square to his line
                    if py * s < 0 or (py == 0 and px * m["x"] > 0):
                        px, py = -px, -py                       # the side going up the ice
                    if self.frame - getattr(self, "evade_f", -999) > 30:
                        self.note("evade", d=round(hit[0]))
                    self.evade_f, self.evade_dir = self.frame, (px, py)
                if self.frame - getattr(self, "evade_f", -999) < E["hold"]:
                    return pad(dir_to(*self.evade_dir))
        if self.phase != "wrist":
            self.open_shot = False
        if self.wise114 and not getattr(self, "open_shot", False):
            play = self.wise(P, me, s, g)
            if play is not None:
                return play
        # 109 (2026-12-12): alone against the goalie the imitation scored 0 of 31 penalty shots and 92's deke 13 of 32
        # (gen_bot_penshot_test.py), and 103's deke goals fell from 1.62 a game to 0.04 under 105. In on goal alone
        # (ALONE92) the imitation and the pass stand aside as at a penalty shot
        aside = self.ps or (self.bk109 and self.phase != "nnp"
                            and (getattr(self, "bk92", False) or self.alone92(P, me, s, s * P[me]["x"], s * P[me]["y"])))
        if aside and self.phase == "nn":
            self.note("nn aside", out=round(NET_Y - s * P[me]["y"]))
            self.phase, self.t = "carry", 0
        if self.ea110 and self.phase in ("ea", "ea2"):
            aside = True                                # the EA Special's own shots: the carry's phases "ea" / "ea2"
        elif self.ea110 and not aside:
            out = self.eaplay110(P, me, s, g)
            if out is not None:
                return out
        if self.otp_on and not aside:
            out = self.otpass(P, me, s, g)
            if out is not None:
                return out
        if self.nn105 and self.pass106 and self.phase != "nnp" and not aside:
            # 106 (2026-12-12): 105 passed for a one-timer half as often as 103 (5.7 against 10.2 a game; one-timer
            # goals 1.03 against 1.62), the imitation taking the carry first. Here 103's own play is tried on a copy:
            # where it would start a one-timer pass this frame, it is what the bot does
            import copy
            probe = copy.copy(self)
            probe.log, probe.nn105 = [], False
            if probe.phase == "nn":
                probe.phase, probe.t = "carry", 0
            out = probe.offence(P, me, s, g)
            if any(x["ev"] == "pass start" and x.get("onetimer") for x in probe.log):
                log = self.log + probe.log
                self.__dict__.update(probe.__dict__)
                self.log, self.nn105 = log, True
                return out
        if self.nn105 and not aside:
            out = self.nnplay105(P, me, s, g)
            if out is not None:
                return out
            if self.phase in ("nn", "nnp"):
                self.phase, self.t = "carry", 0
        ax, ay = s * m["x"], s * m["y"]
        gx, gy = P[g]["x"], P[g]["y"]
        hand = "L" if m["left"] else "R"
        # version 12: a right-hander who comes up the right side dekes there, the set-up mirrored (his forehand
        # deke, DEKE12R: the deke runs' 57-66%, the game favouring swings to the shooter's own left); 11 always
        # crossed to the left and was checked on the way. A left-hander's swing to his right doesn't get the puck
        # across, so left-handers still cross
        if self.v92:
            alone = self.alone92(P, me, s, ax, ay)
            if not getattr(self, "bk92", False) and alone and self.phase in ("carry", "free", "shot"):
                self.bk92, self.side = True, (-1 if ax > 10 and hand == "R" else 1)
                self.note("breakaway", ax=round(ax), ay=round(ay), side=self.side)
            elif getattr(self, "bk92", False) and (ay < 89 or (not alone and self.phase in ("carry", "free", "shot"))):
                self.bk92, self.side = False, 1
        if self.version in (12, 24, 28) and (ay < LANE[0] or self.phase in ("free", "shot")):
            self.side = -1 if ax > 10 and hand == "R" else 1
        mx = getattr(self, "side", 1) if self.version in (12, 24, 28) or (self.v92 and getattr(self, "bk92", False)) else 1
        ax = mx * ax
        deke = self.deke if mx > 0 else DEKE12R
        vxa = mx * s * m["vx"]                      # across speed toward the middle (left side's view)
        aview = lambda d: (d if mx > 0 else (8 - d) % 8) if s > 0 else ((d if mx > 0 else (8 - d) % 8) + 4) % 8
        if ay < 89:
            self.zpass = 0                          # out of the attacking zone: a new visit (73)
            self.slap75 = None                      # a new visit: 75 draws its slapshot again
            self.zt77 = 0
        else:
            self.zt77 = getattr(self, "zt77", 0) + 1    # frames with the puck in the attacking zone this visit (77)
        if self.phase in ("free", "shot"):
            self.phase, self.t = "carry", 0
            self.last, self.stuck = (m["x"], m["y"]), 0
            self.straight = self.version in (18, 19) and 60 < ay < 170 and abs(ax) < 25
            self.note("carry", ay=ay)
        self.t += 1
        # pressure: the nearest opponent skater ahead of him (toward the net)
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]), k) for k in self.theirs if k != g)
        ahead = s * (P[near[1]]["y"] - m["y"]) > -5
        if self.phase in ("ea", "ea2") and self.t > 15:
            self.phase, self.t = "carry", 0         # it never left the stick
        if self.phase == "ea2":                     # claimed the loose puck: at once at the near post
            near = 2 if m["x"] > 0 else 6           # (screen: the side of the net he is on)
            return (["C"] if self.t <= 3 else []) + pad(near)
        if self.phase == "ea":                      # the first shot: C 3 frames, aimed across, held until it leaves
            return (["C"] if self.t <= 3 else []) + pad(aview(self.ea_dir(2, hand)))
        if self.phase == "float":                   # version 102: the floater (FLOAT102)
            F = FLOAT102[hand]
            if getattr(self, "float_swing", None) is None and math.hypot(m["x"] - gx, m["y"] - gy) <= F["D"]:
                self.float_swing = self.t
            k = None if self.float_swing is None else self.t - self.float_swing
            if k is None:
                return pad(aview(1 if F["side"] > 0 else 7))          # up and across
            if k < F["lag"]:
                return pad(aview(7 if F["side"] > 0 else 1))          # the swing back to the forehand
            if k < F["lag"] + F["hold"]:
                return ["C"] + pad(aview(6 if F["side"] > 0 else 2))  # the soft wrist shot, the forehand side held
            if k == F["lag"] + F["hold"]:
                self.note("shot", kind="floater")
            return pad(aview(6 if F["side"] > 0 else 2))
        if self.phase == "carry":
            moved = math.hypot(m["x"] - self.last[0], m["y"] - self.last[1]) if self.t % 30 == 0 else None
            if moved is not None:
                self.stuck = self.stuck + 1 if moved < 4 else 0
                self.last = (m["x"], m["y"])
            if self.stuck >= 2:                     # pinned (against the goalie or the boards): go sideways
                self.stuck = 0 if self.t % 30 == 29 else self.stuck
                return pad(aview(2 if ax < 0 else 6))
            if self.v92 and getattr(self, "bk92", False):
                return self.breakaway92(m, s, ax, ay, vxa, aview, hand)
            if self.v102 and mx > 0 and self.float_ok(P, me, s, g, ax, ay, hand):
                self.phase, self.t, self.float_swing = "float", 0, None
                self.note("float start", ax=round(ax), ay=round(ay), hand=hand)
                return pad(aview(1 if FLOAT102[hand]["side"] > 0 else 7))
            if self.version in (7, 8):
                ea = self.ea_carry(m, s, ax, ay, hand, near, ahead)
                if ea is not None:
                    return ea
            if self.v84 and HIGH84["out"][0] <= NET_Y - ay <= HIGH84["out"][1] and abs(ax) < HIGH84["mid"]:
                mate = self.front_mate82(P, me, s, g, HIGH84, NET_Y - ay)
                if mate is not None:                # version 84: the high slot's one-timer pass to the front
                    self.mate, self.relief = mate, False
                    self.phase, self.t, self.passer = "pass", 0, me
                    self.note("pass start", ax=round(ax), ay=round(ay), onetimer=True, high=True)
                    return ["B"] + pad(dir_to(P[mate]["x"] - m["x"], P[mate]["y"] - m["y"]))
            if self.v60:
                act = self.planned_play(P, me, s, g, m, ax, ay, hand, near, ahead)
                if act is not None:
                    return act
            if self.version >= 16 and WRIST16["ay"] < ay < NET_Y and abs(ax) >= WRIST16["mid"]:
                # version 16: in close but off to the side (the bot's wrist shots from there: 7%): cut in toward the
                # middle of the slot first (people's wrist-shot goals came from within 30 of the middle)
                return pad(aview(dir_to(-ax, max(0, 215 - ay) + 5)))
            if self.version == 34 and ay < 0 and near[0] < PK34["press"] and self.shorthanded(P):
                self.phase, self.t = "clear", 0     # version 34: shorthanded in our half: clear it up the ice
                self.note("clear start", ax=ax, ay=ay)
                return ["C"] + pad(aview(0))
            if self.v82 and STRAIGHT82["out"][0] <= NET_Y - ay <= STRAIGHT82["out"][1] and abs(ax) < STRAIGHT82["mid"]:
                mate = self.front_mate82(P, me, s, g)
                if mate is not None:                # version 82: the straight-on one-timer pass
                    self.mate, self.relief = mate, False
                    self.phase, self.t, self.passer = "pass", 0, me
                    self.note("pass start", ax=round(ax), ay=round(ay), onetimer=True, straight=True)
                    return ["B"] + pad(dir_to(P[mate]["x"] - m["x"], P[mate]["y"] - m["y"]))
            if self.version in (40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50):
                act = self.people_carry(P, me, s, g, ax, ay, near, ahead)
                if act is not None:
                    return act
            low_mate = self.low_mate(P, me, s, g, ax, ay) if self.version == 29 else None
            relief = self.relief_mate(P, me, s, g) if self.version == 30 and near[0] < RELIEF30["press"] and ahead                 and ay > RELIEF30["from"] else None
            if self.version == 39 and ay < CHECK39["ay"] and self.checker_due(P, me, g):
                relief = self.relief_mate(P, me, s, g)
            self.relief = False
            if relief is not None:
                # version 30: a defender closing in ahead: pass to an open teammate (no one-timer; he carries on)
                self.mate, self.relief = relief, True
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=ax, ay=ay, relief=True, check=self.version == 39)
            elif low_mate is not None:
                # version 29: people's one-timer set-up, checked before the wrist shot (which otherwise always came
                # first in close, so 16's passes only left from farther out): low on one side, a quick pass across
                self.mate = low_mate
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=ax, ay=ay, low=True)
            elif self.version == 17 and CLOSE17["ay"] < ay < NET_Y - 10 and abs(ax) > CLOSE17["side"]:
                # version 17: in close and off the middle, the slapshot wind-up that drops the computer goalie into
                # a pad stack sliding to the middle (GENESIS_GUIDE 6: 37% when he dropped), released at his own side
                self.phase, self.t = "close", 0
                self.note("close start", ax=ax, ay=ay)
            elif self.v73 and self.first_pass(P, me, s, g, ax, ay, near):
                pass                                # version 73: passed first (phase "pass": B toward him below)
            elif self.v75 and WRIST16["ay"] < ay < NET_Y - 10 and abs(ax) < WRIST16["mid"]                     and self.may_shoot(P, me, g, s) and not self.late_across(m) and self.shot75(P, me, s, g, ax, ay) in ("pass", "slap"):
                pass                                # version 75: the one-timer pass or the slapshot (phases below)
            elif (getattr(self, "k75", (None, -1)) == ("wrist", self.frame)) if self.v75 else                     ((WRIST16["ay"] < ay < NET_Y - 10 and abs(ax) < WRIST16["mid"]) if self.version >= 16 else 200 < ay < NET_Y)                     and self.may_shoot(P, me, g, s) and not self.late_across(m):
                self.phase, self.t = self.wrist_or_slap(P, me, ay), 0     # in close off the deke's line: a wrist shot away from the goalie
                if self.v66 and self.phase == "wrist" and abs(m["vx"]) >= CROSS66["vx"]:
                    self.cross_aim = 1 if m["vx"] * s > 0 else 7      # version 66: across, before the middle: the
                                                                      # cut's wind-up, high the way he moves
                self.note("wrist start", ax=ax, ay=ay)
            elif near[0] < PRESSURE and ahead and ay > (GATE[1] + 35 if self.version >= 4 else 90)                     and self.version < 16:          # version 16: no slapshot under pressure (about none went in)
                self.phase, self.t = "slap", 0
                self.note("slap start", ax=ax, ay=ay)
            elif self.version >= 2 and self.version not in (46, 47, 49, 50) and ay > (144 if self.version >= 14 else 100 if self.version >= 13 else 150 if self.version >= 5 else 90) \
                    and self.open_mate(P, me, s, g) is not None:
                self.mate = self.open_mate(P, me, s, g)
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=ax, ay=ay)
            elif GATE[1] - 15 < ay < GATE[1] + 35 and abs(ax - GATE[0]) < 22 and s * m["vy"] > 1.2 \
                    and self.version == 2 and self.blocked(P, me, s, g):
                self.phase, self.t = "slap", 0     # a defender on the deke's line: the slapshot from the gate
                self.note("slap start", ax=ax, ay=ay, blocked=True)
            elif self.version >= 4 and getattr(self, "shoot_ok", True) and GATE[1] - 15 < ay < GATE[1] + 35 and (
                    abs(ax - GATE[0]) < 16 and 0.2 < vxa < 0.9 and s * m["vy"] > 1.5 or
                    self.version >= 26 and abs(ax - GATE[0]) < LOOSE[self.version == 27][0]
                    and LOOSE[self.version == 27][1] < vxa < LOOSE[self.version == 27][2]
                    and s * m["vy"] > LOOSE[self.version == 27][3]):
                # (version 26: a looser entry, so the bot dekes more often)
                self.phase, self.t = "drive", 0     # entering the gate as the standing set-up did
                self.ba101 = False                  # (version 101's bail-outs are for the breakaway deke)
                self.note("deke start", ax=ax, ay=ay, v=round(math.hypot(m["vx"], m["vy"]), 2), hand=hand)
            elif self.version < 4 and GATE[1] - 15 < ay < GATE[1] + 35 and abs(ax - GATE[0]) < 22                     and s * m["vy"] > 1.2:
                self.phase, self.t = "drive", 0
                self.note("deke start", ax=ax, ay=ay, v=round(math.hypot(m["vx"], m["vy"]), 2), hand=hand)
            else:
                if self.v62 and ay > 89:
                    act = self.zone_hold(P, me, s, ax, ay)
                    if act is not None:
                        return act
                tx, ty = GATE
                if ay > GATE[1] - 15:               # past the gate's line or off it: swing back out to it
                    tx, ty = GATE[0] - 20, GATE[1] - 70
                elif self.version == 10 and near[0] < 30 and ahead and ay < GATE[1] - 15 and not ay < -250:
                    # version 10: an opponent closing in ahead before the gate: up the ice and away from him
                    # (9 carried in a straight line up its lane and was checked there), off the boards
                    oxa = s * (m["x"] - P[near[1]]["x"])
                    side = 1 if (oxa > 0 or ax < -95) and ax < 95 else 7
                    return pad(aview(side))
                elif self.version >= 10 and ay < -250 and abs(ax) < 55:
                    tx, ty = (-80 if ax <= 0 else 80), ay + 10   # version 10: behind (or at) his own net: around
                                                    # it first (9 skated into its back and lost the puck there)
                elif self.version >= 4 and ay < LANE[0]:
                    tx, ty = LANE[1], ay + 80       # far away: onto the lane, wide of the gate
                elif getattr(self, "straight", False) and ay < WRIST16["ay"] + 5:
                    # version 18: a carry that began in the middle of the zone goes straight up the ice to the
                    # wrist shot (16 swung him out to the deke's lane, across the defenders: 7 goals from 84 middle
                    # entries, people 15)
                    return pad(aview(0))
                elif self.version >= 4:
                    # up the lane to the gate, building the drift toward the middle (0.5 a frame at the gate)
                    k = min(1.0, max(0.0, (ay - LANE[0]) / (GATE[1] - 15 - LANE[0])))
                    want = 0.5 * k + 0.03 * (LANE[1] + (GATE[0] - LANE[1]) * k - ax)
                    return pad(aview(1 if vxa < want - 0.12 else 7 if vxa > want + 0.12 else 0))
                elif ay < GATE[1] - 60:             # far away: head up the ice toward the gate's lane
                    ty = ay + 80
                d = dir_to(tx - ax, ty - ay)
                return pad(aview(d))
        if self.phase == "drive" and getattr(self, "ba101", False):
            # version 101: change its mind before the swing (BAIL101)
            dg = math.hypot(m["x"] - gx, m["y"] - gy)
            gout = NET_Y - s * gy
            why = None
            if dg > deke[hand]["D"]:
                if near[0] < BAIL101["defender"]:
                    why = "defender"
                elif gout > BAIL101["goalie"]:
                    why = "goalie"
                elif abs(ax - getattr(self, "spot101", GATE[0])) > BAIL101["drift"]:
                    why = "drift"
            if why:
                self.ba101 = False
                mate = self.open_mate(P, me, s, g) if why == "defender" else None
                if mate is not None:
                    self.mate, self.phase, self.t, self.passer = mate, "pass", 0, me
                else:
                    self.phase, self.t = self.wrist_or_slap(P, me, ay), 0
                self.note("deke bail", why=why, to=self.phase, ax=round(ax), ay=round(ay), near=round(near[0]), gout=round(gout))
                return pad(aview(0))
        if self.phase == "drive":
            dg = math.hypot(m["x"] - gx, m["y"] - gy)
            if dg <= deke[hand]["D"] and self.version >= 9 and self.version not in (46, 47, 49, 50) and hand == "L" and s * m["vy"] < 1.3                     and near[0] < 25:
                # version 9: a left-hander slowed by a defender on him (version 6: 1 goal in 43 such swings): pass to
                # an open teammate close in, else the wrist shot away from the goalie
                mate = self.open_mate(P, me, s, g)
                if mate is not None:
                    self.mate, self.phase, self.t, self.passer = mate, "pass", 0, me
                    self.note("pass start", ax=ax, ay=ay, bail=True)
                else:
                    self.phase, self.t = self.wrist_or_slap(P, me, ay), 0
                    self.note("wrist start", ax=ax, ay=ay, bail=True)
                return pad(aview(0))
            if dg <= deke[hand]["D"]:
                self.phase, self.t = "swing", 0
                self.note("swing", dg=round(dg), ax=round(ax), ay=round(ay), vx=round(vxa, 2), vy=round(s * m["vy"], 2),
                          near=round(near[0]))
            elif self.version >= 4:                 # the standing set-up's path: 0.5 across at the gate, 0.77 at
                want = 0.5 + (ay - GATE[1]) * 0.0054  # the swing (holding up-right; slower to turn with the puck)
                return pad(aview(1 if vxa < want else 0))
            else:
                return pad(aview(1))                # up and right at the net
        if self.phase == "swing":
            lag = deke[hand]["lag"]
            if self.t < lag:
                return pad(aview(7))                # up and left
            if self.t < lag + 4:
                return ["C"] + pad(aview(6))        # wrist shot with Left held
            self.note("shot", kind="deke")
            return pad(aview(6))
        if self.phase == "pass" and (me == self.mate or self.t > 4):
            self.phase, self.t = "carry", 0         # he took it without a one-timer (or the pass never left)
            self.note("pass kept")
            return pad(aview(0))
        if self.phase == "pass":                    # B toward him, then C while the puck travels: the one-timer
            mt = P[self.mate]
            d = dir_to(mt["x"] - m["x"], mt["y"] - m["y"])
            return (["B"] if self.t < 3 else []) + pad(d)
        if self.phase == "wrist":
            side = 2 if mx * s * P[g]["x"] < 0 else 6   # the half of the net away from the goalie (attacker's view)
            aim = aview(side)                       # screen: the aim's height is screen Up (high) / Down (low)
            if WRIST_AIM == "low":
                aim = 3 if aim == 2 else 5
            elif WRIST_AIM == "high":
                aim = 1 if aim == 2 else 7
            elif WRIST_AIM == "near":
                aim = 6 if aim == 2 else 2
            if getattr(self, "cross_aim", None) is not None:
                aim = self.cross_aim                # version 61's cross-crease: high, the way he is moving
            if self.v88 and (not self.v89 or self.goalie_off(P, me, g, s) >= AIM88["off"]):  # version 88: away from the goalie off the puck's line to the net
                q, ny = P[g], s * NET_Y
                tt = (q["y"] - m["y"]) / ((ny - m["y"]) or 1)
                lx = m["x"] + tt * (0 - m["x"])
                aim = 6 if q["x"] - lx > 0 else 2   # screen Left / Right, the middle height
            if getattr(self, "open_shot", False) and self.t == 4:
                self.open_watch = [s, 70]
            if getattr(self, "open_shot", False):
                aim = 4                             # an open net: along the ice at the middle (GENESIS_SHOOTING's
            if WRIST_AIM == "none":                 # empty-net table: the aim that goes in most from any distance)
                return ["C"] if self.t < 4 else self.note("shot", kind="wrist") or []
            if self.t < (CROSS61["hold_c"] if getattr(self, "cross_aim", None) is not None else 4):
                return ["C"] + pad(aim)
            self.note("shot", kind="wrist")
            self.cross_aim = None
            return pad(aim)
        if self.phase == "close":
            near_side = aview(2 if ax > 0 else 6)   # his own side of the net
            if self.t < CLOSE17["hold"]:
                return ["C"] + pad(near_side)
            self.note("shot", kind="close")
            return pad(near_side)
        if self.phase == "dump":                    # version 40: the dump-in, C 3 frames at the corner
            corner = aview(1 if ax < 0 else 7)
            if self.t < 4:
                return ["C"] + pad(corner)
            self.note("shot", kind="dump")
            return pad(corner)
        if self.phase == "clear":
            if self.t < PK34["hold"]:
                return ["C"] + pad(aview(0))
            self.note("shot", kind="clear")
            return pad(aview(0))
        if self.phase == "threat81":                 # version 81: facing the open teammate, then the slapshot
            mt = P[getattr(self, "mate81", me)]
            if self.t < THREAT81["face"]:
                return pad(dir_to(mt["x"] - m["x"], mt["y"] - m["y"]))
            self.phase, self.t = "slap", 0
            self.note("slap start", ay=ay, threat=True)
            return ["C"] + pad(self.slap_aim)
        if self.phase == "slap":
            if self.v80 and P[g]["flags"] & 8:
                far_x = -1 if self.slap_aim == 6 else 1           # screen side of the aim (before 103: taken as the attacker's view)
                if self.t <= 1:
                    self.w80 = P[g]["x"]
                elif self.t == (PEOPLE59["windup"] if self.v59 else 20) and getattr(self, "w80", None) is not None:
                    moved = (P[g]["x"] - self.w80) * far_x * (1 if self.v103 else s)
                    self.slides80 = getattr(self, "slides80", []) + [moved >= FAR80["early"]]
                    self.note("goalie watch", moved=round(moved, 1), slides=sum(self.slides80[-FAR80["last"]:]))
                    self.w80 = None
            if self.v58 and getattr(self, "slap_aim", None) is not None:
                if self.v93 and self.t <= 1:
                    self.dir93 = (1 if m["vx"] > 0 else -1) if abs(m["vx"]) >= SLAP90["moving"] else 0
                wu = PEOPLE59["windup"] if self.v59 else 20
                if self.v104 and self.t >= wu - REAIM104["last"] and self.goalie_off(P, me, g, s) >= REAIM104["off"]:
                    q = P[g]
                    tt = (q["y"] - m["y"]) / ((s * NET_Y - m["y"]) or 1)
                    new = 6 if q["x"] - (m["x"] + tt * (0 - m["x"])) > 0 else 2   # screen Left / Right, away from him
                    if new != self.slap_aim:
                        self.note("slap reaim", was=self.slap_aim, aim=new, t=self.t)
                        self.slap_aim = new
                if self.v93 and getattr(self, "dir93", 0) and wu <= self.t < wu + SLAP93["extra"] and m["x"] * self.dir93 < SLAP93["line"]:
                    return ["C"] + pad(self.slap_aim)   # version 93: not lined up yet: hold the wind-up
                if self.t < (PEOPLE59["windup"] if self.v59 else 20):
                    if self.v69 and self.t < PEOPLE59["windup"] - SLAP69["aim_last"]:
                        return ["C"]                    # version 69: no turning during the wind-up
                    return ["C"] + pad(self.slap_aim)   # version 58: wind up holding the far post
                self.note("shot", kind="slap", aim=self.slap_aim)
                return pad(self.slap_aim)          # released holding it (set again at the next slapshot)
            if self.t < 20:
                return ["C"] + pad(aview(4))        # wind up, Down held
            self.note("shot", kind="slap")
            return pad(aview(4))
        return []

    def first_pass(self, P, me, s, g, ax, ay, near):
        """Version 73: in the wrist shot's area, outside the prime one, with no pass yet on this visit and no breakaway:
        start a pass to an open teammate (True), else False."""
        if not (WRIST16["ay"] < ay < NET_Y - 10 and abs(ax) < WRIST16["mid"]) or getattr(self, "zpass", 0):
            return False
        if ay > PEOPLE41["prime"][0] and abs(ax) < PEOPLE41["prime"][1]:
            return False
        if near[0] >= FIRST73["alone"] and not self.blocked(P, me, s, g):
            return False
        mate = self.open_mate(P, me, s, g)
        relief = mate is None
        if mate is None:
            mate = self.people_mate(P, me, s, g)
        if mate is None:
            return False
        self.mate, self.relief = mate, relief
        self.phase, self.t, self.passer = "pass", 0, me
        self.note("pass start", ax=ax, ay=ay, first=True, onetimer=not relief)
        return True

    def alone92(self, P, me, s, ax, ay):
        """Version 92: in on goal with no defender near (ALONE92)."""
        m, A = P[me], ALONE92
        if not (A["out"][0] <= NET_Y - ay <= A["out"][1] and abs(ax) < A["mid"] and s * m["vy"] > A["in"]):
            return False
        for k in self.theirs:
            if P[k]["pos"] == 0:
                continue
            d = math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"])
            if d < A["near"] or (s * (P[k]["y"] - m["y"]) > 0 and d < A["ahead"]):
                return False
        return True

    def float_ok(self, P, me, s, g, ax, ay, hand):
        """Version 102: on the forehand wing in the floater's band, skating at the net, room around him."""
        F, m = FLOAT102, P[me]
        if not (F[hand]["x"][0] <= ax <= F[hand]["x"][1] and F["y"][0] <= ay <= F["y"][1] and s * m["vy"] > F["vy"]):
            return False
        return all(math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) >= F["room"] for k in self.theirs if k != g)

    def breakaway92(self, m, s, ax, ay, vxa, aview, hand):
        """Version 92: the breakaway (mirrored by offence for a right-hander on the right): the deke's entry on
        version 26's loose test, past the gate's line the wrist shot, else the lane to the gate."""
        L = LOOSE[False]
        gx0, tol, gain = GATE[0], L[0], 0.03
        if self.v100 or self.v101:
            gx0, tol, gain = GATE[0] + (ALIGN100["spot"][hand] if getattr(self, "side", 1) > 0 else 0), ALIGN100["tol"], ALIGN100["gain"]
            if self.v101:
                tol = BAIL101["tol"]
        self.spot101 = gx0
        if GATE[1] - 15 < ay < GATE[1] + 35 and abs(ax - gx0) < tol and L[1] < vxa < L[2] and s * m["vy"] > L[3]:
            self.phase, self.t = "drive", 0
            self.ba101 = self.v101
            self.note("deke start", ax=ax, ay=ay, v=round(math.hypot(m["vx"], m["vy"]), 2), hand=hand, breakaway=True)
            return pad(aview(1))
        if ay >= GATE[1] + 35:
            self.phase, self.t = "wrist", 0
            self.note("wrist start", ax=ax, ay=ay, breakaway=True)
            return []
        k = min(1.0, max(0.0, (ay - LANE[0]) / (GATE[1] - 15 - LANE[0])))
        want = 0.5 * k + gain * (LANE[1] + (gx0 - LANE[1]) * k - ax)
        return pad(aview(1 if vxa < want - 0.12 else 7 if vxa > want + 0.12 else 0))

    def planned_play(self, P, me, s, g, m, ax, ay, hand, near, ahead):
        """Version 60: the plan drawn on entering the attacking zone (PLAYS60), its buttons, or None for the usual plays."""
        if ay < 89:
            self.plan, self.plan_drawn = None, False
            return None
        if not getattr(self, "plan_drawn", False):
            r = self.rng.random()
            strong = self.v62 and round(P[me]["shp"] / 5) >= PLAY62["strong"]
            cross = PLAY62["strong_cross"] if strong else (PLAY62["cross"] if self.v62 else PLAYS60["cross"])
            self.plan = "ea" if r < PLAYS60["ea"] else "cross" if r < PLAYS60["ea"] + cross else None
            self.cross_slap = strong and self.plan == "cross" and self.rng.random() < PLAY62["slap_share"]
            self.plan_drawn, self.plan_f, self.cross_side = True, self.frame, None
            if self.plan:
                self.note("plan", play=self.plan, ax=round(ax), ay=round(ay))
        if self.plan == "ea":
            act = self.ea_carry(m, s, ax, ay, hand, near, ahead)
            if act is None:
                self.plan = None
            return act
        if self.plan == "cross":
            act = self.cross_carry(P, me, ax, ay)
            if act is None:
                self.plan = None
            return act
        return None

    def cross_carry(self, P, me, ax, ay):
        """Version 60's cross-crease (GENESIS_SHOOTING 5.7: within 30 of the goal line at full speed across, the goalie
        trails the puck's line by more than his reach): set up on his side, then across the front of the net; the wrist
        shot past the middle once the goalie is off the line, or at the far side anyway. None when it is over."""
        m = P[me]
        sa = getattr(self, "att_s", 1)
        if (self.frame - self.plan_f) % 6 == 0:          # the trace (cross_crease_diag)
            self.note("cross step", ax=round(ax), out=round(NET_Y - ay), vx=round(sa * m["vx"], 2), vy=round(sa * m["vy"], 2),
                      side=self.cross_side, open=self.goalie_open(P, me))
        if self.frame - self.plan_f > PLAYS60["give_up"]:
            self.note("cross give up", ax=round(ax), out=round(NET_Y - ay))
            return None
        out = NET_Y - ay
        if self.v61:
            return self.cross_carry61(P, me, ax, ay, out, sa)
        if self.cross_side is None:
            sx = 1 if ax >= 0 else -1
            tx, ty = sx * PLAYS60["set_x"], NET_Y - PLAYS60["set_out"]
            if abs(ax - tx) < 18 and abs(ay - ty) < 25 or out < PLAYS60["set_out"] + 10 and ax * sx > 20:
                self.cross_side = sx                 # set up: now across
                self.note("cross start", ax=round(ax), ay=round(ay))
            else:
                return pad(dir_to(tx - ax, ty - ay)) if getattr(self, "att_s", 1) > 0 else pad((dir_to(tx - ax, ty - ay) + 4) % 8)
        sx = self.cross_side
        tx, ty = -sx * PLAYS60["cross_x"], NET_Y - PLAYS60["cross_out"]
        d = dir_to(tx - ax, ty - ay)
        go = pad(d) if getattr(self, "att_s", 1) > 0 else pad((d + 4) % 8)
        past = ax * sx < -5
        if past and (self.goalie_open(P, me) or ax * sx < -PLAYS60["cross_x"] + 12):
            self.phase, self.t = "wrist", 0
            self.note("cross shot", ax=round(ax), out=round(NET_Y - ay), vx=round(sa * m["vx"], 2), open=self.goalie_open(P, me))
            self.plan = None
            return go
        return go

    def cross_carry61(self, P, me, ax, ay, out, sa):
        """Version 61's cross-crease: people's cut across the slot at speed (CROSS61), steered by velocity."""
        C = dict(CROSS61, **CROSS65) if self.v65 else dict(CROSS61, past=CROSS66["past"], anyway=CROSS66["anyway"])             if self.v66 else CROSS61
        turn = lambda d: pad(d) if sa > 0 else pad((d + 4) % 8)
        vx, vy = sa * P[me]["vx"], sa * P[me]["vy"]           # the attacker's view: vy up the ice, toward the net
        steer = lambda wx, wy: [] if math.hypot(wx - vx, wy - vy) < 0.12 else turn(dir_to(wx - vx, wy - vy))
        if self.cross_side is None:
            if abs(ax) >= C["wing"] and C["cut_near"] <= out <= C["cut_far"]:
                self.cross_side = 1 if ax >= 0 else -1
                self.note("cross start", ax=round(ax), out=round(out), vy=round(vy, 2))
            elif out < C["cut_near"]:
                return None                          # too far in to cut from the wing: the usual plays
            else:
                return None if abs(ax) >= C["wing"] else turn(dir_to((1 if ax >= 0 else -1) * 60 - ax, 30))
        sx = self.cross_side
        if out < C["min_out"]:
            self.note("cross too close", ax=round(ax), out=round(out))
            return None
        go = steer(-sx * C["across"], C["in"])
        if self.v62 and getattr(self, "cross_slap", False) and (self.slap_line90(P, me) == "now" if self.v93 else ax * sx < PLAY62["slap_at"]) and out < C["shoot_out"] + 25                 and (not self.v68 or self.forehand(P, me)) and (abs(ax) < SLAP93["cross_mid"] if self.v93 else self.slot79(ax, ay)):
            # version 62: the strong shooter's slapshot across the slot, wound up before the middle, at the far post
            self.phase, self.t = "slap", 0
            self.slap_aim = self.far80(P, me, sa) if self.v80 else 2 if P[me]["vx"] * sa > 0 else 6
            self.note("cross slap", ax=round(ax), out=round(out), vx=round(vx, 2), open=self.goalie_open(P, me))
            self.plan, self.cross_slap = None, False
            return ["C"] + pad(self.slap_aim)
        if ax * sx < -C["past"] and out < C["shoot_out"] and (self.goalie_open(P, me) or ax * sx < -C["anyway"]):
            self.phase, self.t = "wrist", 0
            # aimed high at the side he is moving toward (people's cross-crease shots against the computer goalie: 21 of
            # 32 with the motion, 17 high; 61's first, the wrist shot's own aim: 36 of 58 against it, all mid height, 0
            # scored): aim code 1 is high +x at the +y net, 7 high -x; the reverse at the -y net
            self.cross_aim = 1 if P[me]["vx"] * sa > 0 else 7
            self.note("cross shot", ax=round(ax), out=round(out), vx=round(vx, 2), open=self.goalie_open(P, me))
            self.plan = None
        return go

    def late_across(self, m):
        """Version 66: moving across the slot (CROSS66 "vx" a frame or faster) and already "late" past the middle the
        way he moves: too late for the shot across."""
        return self.v66 and abs(m["vx"]) >= CROSS66["vx"] and m["x"] * m["vx"] > 0 and abs(m["x"]) > CROSS66["late"]

    def goalie_pass(self, P, me):
        """Version 62: our goalie has the puck: still for PLAY62 "goalie_wait" frames, then B every "goalie_every"
        frames (3 held) toward the most open teammate."""
        wait = PLAY62["goalie_wait"]
        if self.v63:
            m = P[me]
            if self.t == 0:
                self.goalie_waited = 0
            close = min((math.hypot(P[o]["x"] - m["x"], P[o]["y"] - m["y"]) for o in self.theirs if P[o]["pos"] not in (0, 0xFF)),
                        default=999)
            if self.t < GOALIE63["goalie_wait"] and close >= GOALIE63["rush"]:
                self.goalie_waited = self.t + 1
                return []
            wait = getattr(self, "goalie_waited", 0) if self.t >= getattr(self, "goalie_waited", 0) else 0
            k = self.lane_mate(P, me)
            if k is not None and (self.t - wait) % PLAY62["goalie_every"] < 3:
                if (self.t - wait) % PLAY62["goalie_every"] == 0:
                    self.note("goalie pass", to=k, lane=True)
                q = P[k]
                return ["B"] + pad(dir_to(q["x"] - m["x"], q["y"] - m["y"]))
        if self.t < wait or (self.t - wait) % PLAY62["goalie_every"] >= 3:
            return []
        m, best = P[me], None
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            q = P[k]
            room = min((math.hypot(P[o]["x"] - q["x"], P[o]["y"] - q["y"]) for o in self.theirs if P[o]["pos"] not in (0, 0xFF)),
                       default=999)
            if best is None or room > best[0]:
                best = (room, k)
        if best is None:
            return []
        q = P[best[1]]
        if (self.t - PLAY62["goalie_wait"]) % PLAY62["goalie_every"] == 0:
            self.note("goalie pass", to=best[1], room=round(best[0]))
        return ["B"] + pad(dir_to(q["x"] - m["x"], q["y"] - m["y"]))

    def lane_mate(self, P, me):
        """Version 63: the teammate farthest up the ice (away from our net) with no opponent within GOALIE63 "lane" of
        the line from the goalie to him; None if every lane is covered."""
        m, best = P[me], None
        up = 1 if m["y"] < 0 else -1                        # our goalie's net is at his end: up the ice is away from it
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            q = P[k]
            dx, dy = q["x"] - m["x"], q["y"] - m["y"]
            L2 = dx * dx + dy * dy or 1
            ok = True
            for o in self.theirs:
                a = P[o]
                if a["pos"] in (0, 0xFF):
                    continue
                u = max(0.0, min(1.0, ((a["x"] - m["x"]) * dx + (a["y"] - m["y"]) * dy) / L2))
                if math.hypot(a["x"] - (m["x"] + u * dx), a["y"] - (m["y"] + u * dy)) < GOALIE63["lane"]:
                    ok = False
                    break
            if ok and (best is None or up * q["y"] > best[0]):
                best = (up * q["y"], k)
        return best[1] if best else None

    def zone_hold(self, P, me, s, ax, ay):
        """Version 62: in the attacking zone with no shot on: a clear lane to the net, drive in and shoot inside
        PLAY62 "close"; else cycle across the slot. Never back out of the zone."""
        C = PLAY62
        out = NET_Y - ay
        turn = lambda d: pad(d) if s > 0 else pad((d + 4) % 8)
        dx, dy = -ax, NET_Y - ay
        L2 = dx * dx + dy * dy or 1
        clear = True
        for o in self.theirs:
            a = P[o]
            if a["pos"] in (0, 0xFF):
                continue
            ox, oy = s * a["x"], s * a["y"]
            u = max(0.0, min(1.0, ((ox - ax) * dx + (oy - ay) * dy) / L2))
            if u > 0 and math.hypot(ox - (ax + u * dx), oy - (ay + u * dy)) < C["lane"]:
                clear = False
                break
        if clear and self.v71:
            # version 71: people pass across from low and wide (21 ft from the middle, 20 ft out, median), the bot
            # (68) from the high slot (14 ft, 31 ft): to the low wing on the carrier's side first, then the one-timer
            # pass if a teammate is open (68's rule), else the shot
            side = 1 if ax >= 0 else -1
            tx, ty = side * LOW71["x"], NET_Y - LOW71["out"]
            if math.hypot(tx - ax, ty - ay) > LOW71["near"]:
                return turn(dir_to(tx - ax, ty - ay))
            mate = self.open_mate(P, me, s, self.att_g)
            if mate is not None:
                self.mate, self.relief = mate, False
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=round(ax), ay=round(ay), low=True, onetimer=True)
                return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
            self.phase, self.t = self.wrist_or_slap(P, me, ay), 0
            self.note("low wing shot", ax=round(ax), out=round(out), kind=self.phase)
            return []
        if clear and self.v67:
            if out > SLOT67["drive_to"]:
                return turn(dir_to(-0.4 * ax, NET_Y - SLOT67["slot_out"] - ay))
            mate = self.open_mate(P, me, s, self.att_g)
            if mate is not None:
                self.mate, self.relief = mate, False
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=round(ax), ay=round(ay), slot=True, onetimer=True)
                return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
            if self.v75:
                kind = self.shot75(P, me, s, self.att_g, ax, ay, passed=True)
                if kind == "slap":
                    return ["C"] + pad(self.slap_aim)
                if kind is None:
                    clear = False                   # version 75: no shot on: round the cycle
                else:
                    self.phase, self.t = "wrist", 0
                    self.note("slot shot", ax=round(ax), out=round(out), kind="wrist")
                    return []
            else:
                self.phase, self.t = self.wrist_or_slap(P, me, ay), 0
                self.note("slot shot", ax=round(ax), out=round(out), kind=self.phase)
                return []
        if clear:
            if out > C["close"]:
                return turn(dir_to(-0.4 * ax, NET_Y - 30 - ay))
            anyway = 0.0 if self.v64 else GOALIE63["drive_anyway"]     # version 64: never a forced drive shot
            if self.v63 and not self.goalie_open(P, me) and self.rng.random() >= anyway:
                # version 63: 62 shot from every clear drive (20.8 shots on goal a game, people 11.4, no more goals):
                # the goalie set, a pass across if one is on, else on round the cycle
                g = self.att_g
                mate = self.open_mate(P, me, s, g)
                if mate is not None:
                    self.mate, self.relief = mate, False
                    self.phase, self.t, self.passer = "pass", 0, me
                    self.note("pass start", ax=round(ax), ay=round(ay), drive=True)
                    return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
                clear = False
        if clear:
            self.phase, self.t = "wrist", 0
            self.note("drive shot", ax=round(ax), out=round(out))
            return []
        if self.v78:                                # version 78: up and down the boards on his own side
            K = CYCLE78
            sx = 1 if ax >= 0 else -1
            leg = getattr(self, "cyc78", "low")
            ty = NET_Y - K[leg]
            if math.hypot(sx * K["x"] - ax, ty - ay) < K["near"]:
                self.cyc78 = leg = "high" if leg == "low" else "low"
                ty = NET_Y - K[leg]
            return turn(dir_to(sx * K["x"] - ax, ty - ay))
        side = getattr(self, "cycle_side", None)
        if side is None or abs(ax - side * C["cycle_x"]) < 20:
            side = -(1 if ax >= 0 else -1)
            self.cycle_side = side
        return turn(dir_to(side * C["cycle_x"] - ax, (NET_Y - C["cycle_out"]) - ay))

    def goalie_open(self, P, me):
        """The goalie PEOPLE57 "open"+ off the line from the shooter to the middle of the net (versions 57+)."""
        m, q = P[me], P[getattr(self, "att_g", self.theirs[-1])]
        nx, ny = 0.0, getattr(self, "att_s", 1) * NET_Y
        L = math.hypot(nx - m["x"], ny - m["y"]) or 1
        return abs((q["x"] - m["x"]) * (ny - m["y"]) - (q["y"] - m["y"]) * (nx - m["x"])) / L >= PEOPLE57["open"]

    def goalie_off(self, P, me, g, s):
        """The goalie's distance off the line from the shooter to the middle of the net (the match file's gOff)."""
        m, q = P[me], P[g]
        nx, ny = 0.0, s * NET_Y
        L = math.hypot(nx - m["x"], ny - m["y"]) or 1
        return abs((q["x"] - m["x"]) * (ny - m["y"]) - (q["y"] - m["y"]) * (nx - m["x"])) / L

    def may_shoot(self, P, me, g, s):
        """The shot's go-ahead (32's shoot_ok); version 57: also the goalie PEOPLE57 "open"+ off the line from the shooter
        to the middle of the net, or now and then anyway."""
        ok = getattr(self, "shoot_ok", True)
        if not ok or not self.v57:
            return ok
        m, q = P[me], P[g]
        nx, ny = 0.0, s * NET_Y
        L = math.hypot(nx - m["x"], ny - m["y"]) or 1
        off = abs((q["x"] - m["x"]) * (ny - m["y"]) - (q["y"] - m["y"]) * (nx - m["x"])) / L
        return off >= PEOPLE57["open"] or self.rng.random() < PEOPLE57["anyway"]

    def slap_choice(self, P, me, chance):
        """Version 58: the slapshot's aim (self.slap_aim: the far post when moving across, else the post away from the
        goalie) and its chance (times PEOPLE58 "standing" when not moving across)."""
        m = P[me]
        s = getattr(self, "att_s", 1)
        moving = abs(m["vx"]) >= PEOPLE58["moving"]
        side = m["vx"] if moving else -P[getattr(self, "att_g", self.theirs[-1])]["x"] or 1
        self.slap_aim = self.far80(P, me, s) if self.v80 else 2 if side * s > 0 else 6
        chance = chance if moving else chance * PEOPLE58["standing"]
        if self.v59 and not self.goalie_open(P, me):
            chance *= PEOPLE59["closed"]           # the goalie square: now and then anyway
        if self.v68:
            chance = min(SLAP68["cap"], chance * SLAP68["boost"]) if self.forehand(P, me) else 0.0
        return chance

    def forehand(self, P, me):
        """Version 68: the net (the one we attack) on the shooter's forehand side of his facing: straight ahead or up
        to 135 degrees round toward the forehand (GENESIS_SHOOTING 4.3; in the recordings the same rule sorted fast
        and slow slapshots). Facing 0 is up the ice (+y), clockwise; left-handers (+$76 bit 0) as measured, right-handers
        mirrored."""
        m = P[me]
        sa = getattr(self, "att_s", 1)
        a = math.degrees(math.atan2(-m["x"], sa * NET_Y - m["y"])) % 360
        d = (int((a + 22.5) // 45) % 8 - m["face"]) % 8
        rel = d if m["left"] else (8 - d) % 8
        return rel in (0, 1, 2, 3)

    def shot75(self, P, me, s, g, ax, ay, passed=False):
        """Version 75 (SHOT75): instead of a plain wrist shot, the one-timer pass if a teammate is open (phase "pass"),
        else a strong shooter's slapshot moving across (phase "slap"), else "wrist" from the prime area with the goalie
        off the line; the kind started, or None (carry on)."""
        m = P[me]
        T81 = THREAT83 if self.v83 else THREAT81
        if self.v81 and not passed and (self.v83 or round(m["shp"] / 5) >= PLAY62["strong"]) and self.slot79(ax, ay)                 and SLOT79["out"][0] <= NET_Y - ay and self.rng.random() < T81["chance"]:
            mate = self.open_mate(P, me, s, g)
            if mate is not None:                    # version 81: face him, then the slapshot away from him
                self.phase, self.t, self.mate81 = "threat81", 0, mate
                sa = getattr(self, "att_s", s)
                self.slap_aim = 2 if -P[mate]["x"] * (1 if self.v103 else sa) > 0 else 6
                self.note("threat start", ax=round(ax), ay=round(ay), mate=mate, aim=self.slap_aim)
                return "slap"
        if not passed:
            mate = self.open_mate(P, me, s, g)
            if mate is not None:
                self.mate, self.relief = mate, False
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=round(ax), ay=round(ay), onetimer=True, instead="wrist")
                return "pass"
        across = abs(m["vx"]) >= SHOT75["moving"]
        if across and round(m["shp"] / 5) >= PLAY62["strong"] and PEOPLE56["slap_in"] < NET_Y - ay < PEOPLE55["far_out"]                 and self.forehand(P, me) and self.slot79(ax, ay) and self.slap_visit75()                 and self.slap_wait90(P, me):
            self.phase, self.t = "slap", 0
            self.slap_aim = self.far80(P, me, getattr(self, "att_s", s)) if self.v80 else                 2 if m["vx"] * getattr(self, "att_s", s) > 0 else 6     # the far post, the way he moves
            self.note("slap start", ay=ay, across=True, instead="wrist")
            return "slap"
        if (self.v90 or self.v93) and getattr(self, "wait90", None) == self.frame:
            self.k75 = (None, self.frame)          # version 90: the slapshot is coming, carry on across
            return None
        kind = "wrist" if ay > PEOPLE41["prime"][0] and abs(ax) < PEOPLE41["prime"][1] and self.goalie_open(P, me) else None
        if kind is None and self.v77 and getattr(self, "zt77", 0) >= HOLD77["frames"]:
            kind = "wrist"                          # version 77: held long enough: the shot
        self.k75 = (kind, self.frame)                # the plain wrist shot's go-ahead this frame (offence's chain)
        return kind

    def far80(self, P, me, s):
        """Version 80: the slapshot's aim, the far side (FAR80), or near / far at random against a person in goal who
        has been sliding there early."""
        m = P[me]
        side = -m["x"] if abs(m["x"]) >= FAR80["mid"] else (m["vx"] or 1)   # screen x of the far post
        far = 2 if side * (1 if self.v103 else s) > 0 else 6                # 103: the d-pad's aim is screen (SLAP103)
        hist = getattr(self, "slides80", [])[-FAR80["last"]:]
        if sum(hist) >= FAR80["slides"] and self.rng.random() < 0.5:
            return 8 - far if far != 0 else 4                                 # the near side (2 <-> 6)
        return far

    def front_mate82(self, P, me, s, g, K=STRAIGHT82, my_out=None):
        """Version 82 / 84: a teammate in front of the net (STRAIGHT82 / HIGH84), open, with a clear lane; else None."""
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            t = P[k]
            tax, tay = s * t["x"], s * t["y"]
            if not (NET_Y - tay < K["front"] and abs(tax) < K["front_mid"] and tay < NET_Y - 4):
                continue
            if my_out is not None and NET_Y - tay > my_out - K["closer"]:
                continue
            if any(math.hypot(P[o]["x"] - t["x"], P[o]["y"] - t["y"]) < K["open"] for o in self.theirs if o != g):
                continue
            if self.lane_ok74(P, me, k, g):
                return k
        return None

    def slot79(self, ax, ay):
        """Version 79: a slapshot allowed here (SLOT79; always before 79)."""
        return not self.v79 or (abs(ax) < SLOT79["mid"] and SLOT79["out"][0] <= NET_Y - ay <= SLOT79["out"][1])

    def slap_wait90(self, P, me):
        """shot75's across slapshot: True to start it; "early" holds the shot this frame (self.wait90), "late" lets the
        wrist shot have it."""
        r = self.slap_line90(P, me)
        self.wait90 = self.frame if r == "early" else None
        return r == "now"

    def slap_line90(self, P, me):
        """Version 90: where a slapshot started now is released, along the motion across: "now", "early", "late"."""
        m = P[me]
        if not (self.v90 or self.v93) or abs(m["vx"]) < SLAP90["moving"]:
            return "now"
        sg = 1 if m["vx"] > 0 else -1
        u = m["x"] * sg + SLAP90["k"] * (PEOPLE59["windup"] if self.v59 else 20) * abs(m["vx"])
        band = SLAP93["band"] if self.v93 else SLAP90["band"]
        return "early" if u < band[0] else "late" if u > band[1] else "now"

    def slap_visit75(self):
        """Version 75: the slapshot across allowed on this visit to the attacking zone (drawn once a visit)."""
        if getattr(self, "slap75", None) is None:
            self.slap75 = self.rng.random() < SHOT75["slap"]
        return self.slap75

    def wrist_or_slap(self, P, me, ay):
        """Version 56: 32's wrist shot becomes the slapshot by the shooter's class (PEOPLE55's chance, never above its
        cap) within PEOPLE56 "slap_in" to the class's reach out from the goal line; else (and before 56) the wrist shot."""
        if not self.v56 or self.v75:               # version 75: its slapshots come from shot75 only
            return "wrist"
        out = 264 - ay
        cls = min(6, round(P[me]["shp"] / 5))
        out_max = PEOPLE55["far_out"] if cls >= PEOPLE55["far_from"] else PEOPLE54["slap_out"]
        chance = min(PEOPLE55["cap"], PEOPLE55["slap"] * PEOPLE55["factor"][str(cls)])
        if self.v58:
            chance = self.slap_choice(P, me, chance)
        if PEOPLE56["slap_in"] < out < out_max and self.rng.random() < chance:
            self.note("slap start", ay=ay, cls=cls, instead="wrist")
            return "slap"
        return "wrist"

    def ea_dir(self, d, hand):
        """A direction in the right-hander's EA view (attacker's view, from his left) for this skater's hand."""
        return d if hand == "R" else (8 - d) % 8

    def ea_carry(self, m, s, ax, ay, hand, near, ahead):
        """Version 7: skate the EA Special's line and release on it; None to fall back on the other plays (past the
        release spot, or pressured in the zone)."""
        R, u = EA[s]["R"], EA[s]["u"]
        mx = 1 if hand == "R" else -1               # his EA view: the right-hander's (x mirrored for a left-hander)
        bx, by = mx * ax, ay
        vx, vy = mx * s * m["vx"], s * m["vy"]
        a = (bx - R[0]) * u[0] + (by - R[1]) * u[1]          # along the line (negative: before the release)
        off = (by - R[1]) * u[0] - (bx - R[0]) * u[1]        # across it (positive: toward the middle and up)
        dR = math.hypot(bx - R[0], by - R[1])
        if a > 12 and by > R[1] - 20 or near[0] < PRESSURE and ahead and ay > 150:
            return None
        sp = math.hypot(vx, vy)
        if a > -4 * sp - 2 and abs(off) < 16:
            self.phase, self.t = "ea", 0            # C now: the puck leaves about 4 frames on, at the spot
            self.note("ea start", ax=round(ax), ay=round(ay), off=round(off), v=round(sp, 2), hand=hand, s=s)
            return ["C"] + pad(self.aview_s(s, self.ea_dir(2, hand)))
        if a > -12 and abs(off) >= 16 and dR < 40:
            return None                             # arrived off the line: the other plays
        # pure pursuit: a point on the line 30 ahead of his projection on it (kept 14 inside the boards)
        ta = a + 30
        tx, ty = R[0] + ta * u[0], R[1] + ta * u[1]
        tx = max(tx, -118)
        if by < R[1] - 150:                         # far away: up the ice toward the line's start
            tx, ty = max(R[0] - 60 * u[0], -118), by + 80
        if self.version >= 8:
            # up the wing (EA_TUNE wing across) to EA_TUNE turn short of the release spot (up the ice), then the d-pad
            # that pushes his velocity toward EA_SPEED along the line (a carrier gains speed at half rate, so the turn
            # onto a 45 degree line takes about 40 frames), corrected toward the line
            wing, turn = EA_TUNE["wing"], EA_TUNE["turn" + hand]
            if by < R[1] - turn:
                if bx > wing + 50 and by > R[1] - turn - 60:
                    return None                     # too far inside to get out to the wing: the other plays
                wx = max(-0.8, min(0.8, 0.03 * (wing - bx))) - vx     # onto the wing's line, damped
                wy = EA_SPEED + 0.2 - vy
            else:
                k = EA_TUNE["look"] / 1000          # the correction toward the line, a frame per unit off it
                wx = EA_SPEED * u[0] + k * off * u[1] - vx
                wy = EA_SPEED * u[1] - k * off * u[0] - vy
            if math.hypot(wx, wy) < 0.12:
                return []
            d = dir_to(wx, wy)                      # never back down the ice (a brake): glide to lose speed
            d = {3: 2, 5: 6}.get(d, d)
            if d == 4:
                return []
            return pad(self.aview_s(s, self.ea_dir(d, hand)))
        d = dir_to(tx - bx, ty - by)
        if a > -60 and sp > EA_SPEED + 0.1 and self.t % 2 and (self.version < 8 or d == dir_to(vx, vy)):
            return []                               # a little below full speed: coast every other frame (8: only
                                                    # when going his way: a tapped d-pad doesn't turn him)
        return pad(self.aview_s(s, self.ea_dir(d, "R") if hand == "R" else (8 - d) % 8))

    @staticmethod
    def aview_s(s, d):
        return d if s > 0 else (d + 4) % 8

    def blocked(self, P, me, s, g, width=30):
        """An opponent skater within `width` of the line from him to the middle of the goal line, ahead of him."""
        m = P[me]
        nx, ny = 0, s * NET_Y
        L = math.hypot(nx - m["x"], ny - m["y"]) or 1
        for k in self.theirs:
            if k == g:
                continue
            ox, oy = P[k]["x"] - m["x"], P[k]["y"] - m["y"]
            along = (ox * (nx - m["x"]) + oy * (ny - m["y"])) / L
            if 0 < along < L and abs(ox * (ny - m["y"]) - oy * (nx - m["x"])) / L < width:
                return True
        return False

    def lane_ok74(self, P, me, k, g):
        """Version 74: the pass from me to k clear of every opponent skater where he will be (LANE74)."""
        C, m, t = LANE74, P[me], P[k]
        L0 = math.hypot(t["x"] - m["x"], t["y"] - m["y"])
        T = C["lag"] + L0 / C["speed"]
        tx, ty = t["x"] + T * t["vx"], t["y"] + T * t["vy"]      # where the game aims: him, skating on
        dx, dy = tx - m["x"], ty - m["y"]
        L = math.hypot(dx, dy) or 1
        for o in self.theirs:
            if o == g or P[o]["pos"] in (0, 0xFF):
                continue
            a = P[o]
            ox, oy = a["x"] - m["x"], a["y"] - m["y"]
            for _ in range(2):                      # his point on the line, then where he is when the puck gets there
                along = max(0.0, min(L, (ox * dx + oy * dy) / L))
                f = C["lag"] + along / C["speed"]
                ox, oy = a["x"] + f * a["vx"] - m["x"], a["y"] + f * a["vy"] - m["y"]
            along = (ox * dx + oy * dy) / L
            if 0 < along < L and abs(ox * dy - oy * dx) / L < (C["near"] if along < C["first"] else C["lane"]):
                return False
        return True

    def checker_due(self, P, me, g):
        """Version 39: an opponent skater bursting at the carrier, due to reach him in CHECK39's window."""
        m = P[me]
        for o in self.theirs:
            if o == g or P[o]["pos"] in (0, 0xFF):
                continue
            dx, dy = m["x"] - P[o]["x"], m["y"] - P[o]["y"]
            d = math.hypot(dx, dy) or 1
            if d > CHECK39["dist"]:
                continue
            closing = ((P[o]["vx"] - m["vx"]) * dx + (P[o]["vy"] - m["vy"]) * dy) / d
            if closing >= CHECK39["closing"] and CHECK39["tmin"] <= (d - 18) / closing <= CHECK39["tmax"]:
                return True
        return False

    def people_carry(self, P, me, s, g, ax, ay, near, ahead):
        """Version 40 (2026-11-11, chunk 3: a bot that plays like people; carry_profile.py): people's carriers hold the
        puck a median 74 / 94 / 53 frames in their own / the neutral / the attacking zone and then most often pass
        (74% / 57% / 44% of carries end in a pass; the bot's 32 almost never did). Each carry draws a hold time
        (exponential, the zone's median); when it runs out: in the attacking zone the one-timer pass (open_mate) with
        probability PEOPLE40 "ot", else a pass to an open teammate (people_mate) with the zone's "pass", else from the
        slot or the point (90-175 up the ice) the slapshot ("slap"; people: a quarter of their shots); in the neutral
        zone near their line (30+ up the ice) with an opponent within 40 ahead, the dump-in ("dump"); else carry on
        (32's deke and wrist shot) and draw again. The buttons this frame, or None for 32's way."""
        zone = "def" if ay < -89 else "att" if ay > 89 else "neu"
        draw = lambda: max(8, int(PEOPLE40["hold"][zone] * -math.log(1 - self.rng.random()) / math.log(2)))
        av = lambda d: d if s > 0 else (d + 4) % 8
        v41 = self.version in (41, 42, 43, 44, 45, 46, 47, 48, 49, 50)
        if self.version in (47, 48, 49, 50) and zone == "att" and self.frame % PEOPLE47["every"] == 0                 and self.rng.random() < (PEOPLE50["offer"] if self.version == 50 else PEOPLE47["offer"]):
            # version 47: the one-timer offered whenever a teammate is open across the slot, not only when the hold
            # runs out (46: 0.9 one-timer tries a game; experts 5.0)
            mate = self.open_mate(P, me, s, g)
            if mate is not None:
                self.mate, self.relief = mate, False
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=ax, ay=ay, people=True, onetimer=True)
                return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
        if self.t <= 1 or not hasattr(self, "hold"):   # (2026-12-10: a carry reached here past its first frame unset)
            self.hold = draw()
            self.shoot_ok = not v41
            self.draws = 0
        if v41 and not getattr(self, "shoot_ok", True) and ay > PEOPLE41["prime"][0] and abs(ax) < PEOPLE41["prime"][1]:
            self.shoot_ok = True                    # a prime chance in close: people take it at once
        if self.t < self.hold:
            return None
        self.hold = self.t + draw()
        if zone == "att":
            mate = self.open_mate(P, me, s, g)
            if mate is not None and self.rng.random() < (SHOT75["ot"] if self.v75 else PEOPLE41["ot"] if v41 else PEOPLE40["ot"]):
                self.mate, self.relief = mate, False
                self.phase, self.t, self.passer = "pass", 0, me
                self.note("pass start", ax=ax, ay=ay, people=True, onetimer=True)
                return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
        mate = self.people_mate(P, me, s, g)
        if mate is not None and self.rng.random() < (PEOPLE45["pass"] if self.version in (45, 46, 47, 48, 49, 50) else PEOPLE40["pass"])[zone]:
            self.mate, self.relief = mate, True
            self.phase, self.t, self.passer = "pass", 0, me
            self.note("pass start", ax=ax, ay=ay, people=True, relief=True)
            return ["B"] + pad(dir_to(P[mate]["x"] - P[me]["x"], P[mate]["y"] - P[me]["y"]))
        if self.v55:
            cls = min(6, round(P[me]["shp"] / 5))
            out_max = PEOPLE55["far_out"] if cls >= PEOPLE55["far_from"] else PEOPLE54["slap_out"]
            chance = min(PEOPLE55["cap"], PEOPLE55["slap"] * PEOPLE55["factor"][str(cls)])
            if self.v58:
                chance = self.slap_choice(P, me, chance)
        else:
            out_max, chance = PEOPLE54["slap_out"], PEOPLE54["slap"]
        lo_out = PEOPLE56["slap_in"] if self.v56 else 89      # version 56: from the slot as well (55: 90-175 up)
        if zone == "att" and 264 - lo_out > ay > 90 and self.slot79(ax, ay) and self.slap_line90(P, me) == "now" and ((264 - ay < out_max and self.rng.random() < chance)
                                                 if self.v54 else self.rng.random() < PEOPLE40["slap"]):
            self.phase, self.t = "slap", 0
            self.note("slap start", ax=ax, ay=ay, people=True)
            return ["C"] + pad(av(4))
        dump = PEOPLE44["dump"] if self.version in (44, 45, 46, 47, 48, 49, 50) else PEOPLE40["dump"]
        if zone == "neu" and ay > 30 and near[0] < 40 and ahead and self.rng.random() < dump:
            self.phase, self.t = "dump", 0
            self.note("dump start", ax=ax, ay=ay)
            return ["C"] + pad(av(1 if ax < 0 else 7))
        if v41 and zone == "att" and not getattr(self, "shoot_ok", True):
            # version 41: the shot (32's deke or wrist shot) only now and then; else hold on and draw again
            self.shoot_ok = self.rng.random() < PEOPLE41["shoot"]
            if self.version in (44, 45, 46, 47, 48, 49, 50):
                # version 44: no holding on and on: the second hold out with nothing on, shoot
                self.draws += 1
                self.shoot_ok = self.shoot_ok or self.draws >= PEOPLE44["draws"]
        return None

    def off_puck_hit(self, P, me, owner, dist_to_puck, dc, own_net_y):
        """Version 42 (people hit off the puck: 36% of their hits, the bot's 41 17%; the game's penalty roll halves its
        chance away from the puck): a teammate is nearer the carrier by DEF42 "margin": the nearest opponent skater
        without the puck within "reach" of me and within "zone" of our goal line: skate at him, C (the burst) when
        within "burst" and closing, every "every" frames. The buttons, or None."""
        Q = dict(DEF42, reach=DEF52["reach"], zone=DEF52["zone"], every=DEF52["every"]) if self.v52 else DEF42
        if min(dist_to_puck.values()) + Q["margin"] >= dc:
            return None
        m, best = P[me], None
        for o in self.theirs:
            a = P[o]
            if o == owner or a["pos"] in (0, 0xFF):
                continue
            if abs(own_net_y - a["y"]) > Q["zone"]:
                continue
            d = math.hypot(a["x"] - m["x"], a["y"] - m["y"])
            if d < Q["reach"] and (best is None or d < best[0]):
                best = (d, o)
        if best is None:
            return None
        d, o = best
        a = P[o]
        if self.version in (43, 44, 45, 46, 47, 48, 49, 50):
            hit = self.board_hit(P, me, o, d)
            if hit is not None:
                return hit
        tx, ty = a["x"] + 6 * a["vx"], a["y"] + 6 * a["vy"]
        out = pad(dir_to(tx - m["x"], ty - m["y"]))
        rate = ((a["x"] - m["x"]) * (m["vx"] - a["vx"]) + (a["y"] - m["y"]) * (m["vy"] - a["vy"])) / max(1, d)
        if d < Q["burst"] and rate > 0.5 and self.frame % int(Q["every"]) == 0:
            out = ["C"] + out
            self.note("off-puck hit", on=o, d=round(d))
        return out

    def board_hit(self, P, me, o, d):
        """Version 43 (people's big hits: 97 of 163 a cross-check into the boards; FallDown makes a board check only
        when the man hit is against the boards (wallcollduringcheck), wide of the crease (|x| > $68) or past a goal
        line, and the checker comes from the middle side, driving him outward): a target `o` past DEF43 "wall" across
        (within the goal lines): skate to a spot "inside" nearer the middle than him, level with him; once on his
        inside (nearer the middle by "side"+) and within "burst", C at him (outward). The buttons, or None."""
        m, a = P[me], P[o]
        if abs(a["x"]) < DEF43["wall"] or abs(a["y"]) > 260:
            return None
        sx = 1 if a["x"] > 0 else -1
        ax_, ay_ = a["x"] + 6 * a["vx"], a["y"] + 6 * a["vy"]
        inside = sx * (a["x"] - m["x"]) >= DEF43["side"]
        if inside and d < DEF43["burst"] and self.frame % int(DEF43["every"]) == 0:
            self.note("board hit", on=o, d=round(d))
            return ["C"] + pad(dir_to(ax_ - m["x"], ay_ - m["y"]))
        if inside:
            return pad(dir_to(ax_ - m["x"], ay_ - m["y"]))
        tx, ty = ax_ - sx * DEF43["inside"], ay_
        return pad(dir_to(tx - m["x"], ty - m["y"]))

    def people_mate(self, P, me, s, g):
        """Version 40: an open teammate as people pass to (sideways 32%, forward 30%, diagonal forward 25%, back
        13%): no opponent within PEOPLE40 "open" of him, none within 15 of the lane, the pass under "len", him no more
        than "back" behind; the one farthest up the ice."""
        m, best = P[me], None
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            t = P[k]
            L = math.hypot(t["x"] - m["x"], t["y"] - m["y"]) or 1
            Q = PEOPLE45 if self.version in (45, 46, 47, 48, 49, 50) else PEOPLE40
            if L >= Q["len"] or s * (t["y"] - m["y"]) < -Q["back"]:
                continue
            if any(math.hypot(P[o]["x"] - t["x"], P[o]["y"] - t["y"]) < Q["open"] for o in self.theirs if o != g):
                continue
            if any(0 < ((P[o]["x"] - m["x"]) * (t["x"] - m["x"]) + (P[o]["y"] - m["y"]) * (t["y"] - m["y"])) / L < L
                   and abs((P[o]["x"] - m["x"]) * (t["y"] - m["y"]) - (P[o]["y"] - m["y"]) * (t["x"] - m["x"])) / L < (Q.get("lane", 15))
                   for o in self.theirs):
                continue
            if self.v74 and not self.lane_ok74(P, me, k, g):
                continue
            if best is None or s * t["y"] > s * P[best]["y"]:
                best = k
        return best

    def relief_mate(self, P, me, s, g):
        """Version 30: an open teammate for a relief pass: no opponent within RELIEF30["open"] of him, none within 15
        of the lane, the pass under RELIEF30["len"], him no more than 30 back down the ice; the one farthest up."""
        m, best = P[me], None
        for k in self.mine:
            if k == me or P[k]["pos"] == 0:
                continue
            t = P[k]
            L = math.hypot(t["x"] - m["x"], t["y"] - m["y"]) or 1
            if L >= RELIEF30["len"] or s * (t["y"] - m["y"]) < -30:
                continue
            if any(math.hypot(P[o]["x"] - t["x"], P[o]["y"] - t["y"]) < RELIEF30["open"] for o in self.theirs if o != g):
                continue
            if any(0 < ((P[o]["x"] - m["x"]) * (t["x"] - m["x"]) + (P[o]["y"] - m["y"]) * (t["y"] - m["y"])) / L < L
                   and abs((P[o]["x"] - m["x"]) * (t["y"] - m["y"]) - (P[o]["y"] - m["y"]) * (t["x"] - m["x"])) / L < 15
                   for o in self.theirs):
                continue
            if self.v74 and not self.lane_ok74(P, me, k, g):
                continue
            if best is None or s * t["y"] > s * P[best]["y"]:
                best = k
        return best

    def low_mate(self, P, me, s, g, ax, ay):
        """Version 29: the carrier low (within LOW29["out"] of the goal line) and off the middle (LOW29["side"]+): a
        teammate across the middle (or near it), LOW29 "rmin"-"rmax" out, no opponent within 20 of him, none within 15
        of the passing lane, the pass under 130 long; else None."""
        out = NET_Y - ay
        if not (out < LOW29["out"] and abs(ax) > LOW29["side"]):
            return None
        m = P[me]
        for k in self.mine:
            if k == me or P[k]["pos"] == 0:
                continue
            t = P[k]
            tax, tay = s * t["x"], s * t["y"]
            if not (LOW29["rmin"] < NET_Y - tay < LOW29["rmax"] and (tax * ax < 0 or abs(tax) < 12) and abs(tax) < 60):
                continue
            if math.hypot(t["x"] - m["x"], t["y"] - m["y"]) >= 130:
                continue
            if any(math.hypot(P[o]["x"] - t["x"], P[o]["y"] - t["y"]) < 20 for o in self.theirs if o != g):
                continue
            L = math.hypot(t["x"] - m["x"], t["y"] - m["y"]) or 1
            if any(0 < ((P[o]["x"] - m["x"]) * (t["x"] - m["x"]) + (P[o]["y"] - m["y"]) * (t["y"] - m["y"])) / L < L
                   and abs((P[o]["x"] - m["x"]) * (t["y"] - m["y"]) - (P[o]["y"] - m["y"]) * (t["x"] - m["x"])) / L < 15
                   for o in self.theirs):
                continue
            if self.v74 and not self.lane_ok74(P, me, k, g):
                continue
            return k
        return None

    def open_mate(self, P, me, s, g):
        """A teammate in the slot (170-245 up the ice, within 60 of the middle) with no opponent within 30 of him
        and none within 15 of the passing lane; else None."""
        if self.version == 25:
            return None                             # version 25: no one-timer passes (what are they worth?)
        m = P[me]
        for k in self.mine:
            if k == me or P[k]["pos"] == 0:
                continue
            t = P[k]
            if self.version in (48, 49, 50):
                # version 48 (one_timer_setups.py: people's 243 one-timer passes; the receiver 63-120 out, the pass
                # 75-141 long and 51-119 across; how covered he was made no difference to the goal rate): the
                # receiver within PEOPLE48's spot, open by "open", the lane clear by "lane"
                tax, tay = s * t["x"], s * t["y"]
                lo, hi = PEOPLE48["out"]
                a_lo, a_hi = WIDE70 if self.v70 else PEOPLE48["across"]
                if not (NET_Y - hi < tay < NET_Y - lo and abs(tax) < PEOPLE48["mid"]
                        and a_lo < abs(tax - s * m["x"]) < a_hi
                        and math.hypot(t["x"] - m["x"], t["y"] - m["y"]) < PEOPLE48["len"]):
                    continue
                if self.version == 50 and not (P[g]["x"] * m["x"] > 0 and abs(P[g]["x"]) >= PEOPLE50["drawn"]):
                    continue                    # version 50: the goalie drawn toward the passer's side (15's test)
            elif self.version >= 13:
                # version 13: the recorded games' one-timers (GENESIS_GUIDE 7: a pass moving the puck 13-30 ft across
                # scored nearly half; struck from inside about 33 ft): the receiver 15-100 out from the goal line
                # within 70 of the middle, the pass 39-110 across
                tax, tay = s * t["x"], s * t["y"]
                if not (NET_Y - 100 < tay < NET_Y - 15 and abs(tax) < 70 and 39 < abs(tax - s * m["x"]) < 110):
                    continue
                if self.version >= 14 and math.hypot(t["x"] - m["x"], t["y"] - m["y"]) >= 130:
                    continue                    # version 14: people's one-timer passes 130+ long scored 7 of 36
                if self.version >= 15 and self.version not in (41, 42, 43, 44, 45, 46, 47, 48, 49, 50) and (abs(tax) >= 40 or not (P[g]["x"] * m["x"] > 0 and abs(P[g]["x"]) >= 4)):
                    continue                    # version 15: the receiver near the middle, the goalie drawn over
                                                # to the passer's side (people's one-timers that scored)
            elif self.version >= 5:
                # the study's good one-timers: the receiver close in (within 95 of the goal mouth's middle, in front
                # of the line) and the pass across (from the other side, or 50+ across)
                tax, tay = s * t["x"], s * t["y"]
                if not (math.hypot(tax, NET_Y - tay) < 95 and tay < NET_Y - 4):
                    continue
                if not (tax * s * m["x"] < 0 or abs(tax - s * m["x"]) > 50):
                    continue
            elif not (170 < s * t["y"] < 245 and abs(t["x"]) < 60):
                continue
            if any(math.hypot(P[o]["x"] - t["x"], P[o]["y"] - t["y"]) < (PEOPLE48["open"] if self.version in (48, 49, 50) else PEOPLE47["open"] if self.version == 47 else 20 if self.version >= 14 else 30)
                   for o in self.theirs if o != g):
                continue
            L = math.hypot(t["x"] - m["x"], t["y"] - m["y"]) or 1
            lane = False
            for o in self.theirs:
                ox, oy = P[o]["x"] - m["x"], P[o]["y"] - m["y"]
                along = (ox * (t["x"] - m["x"]) + oy * (t["y"] - m["y"])) / L
                if 0 < along < L and abs(ox * (t["y"] - m["y"]) - oy * (t["x"] - m["x"])) / L < (PEOPLE48["lane"] if self.version in (48, 49, 50) else PEOPLE47["lane"] if self.version == 47 else 15):
                    lane = True
            if not lane and (not self.v74 or self.lane_ok74(P, me, k, g)):
                return k
        return None

    def open_in_slot(self, P, owner, own_net_y):
        """An attacker without the puck in our slot (within 35 of the middle, 100 of our goal line) with none of
        our skaters within 20 (slot_defence.py's open man): the nearest our net, or None."""
        best = None
        for k in self.theirs:
            a = P[k]
            if k == owner or a["pos"] in (0, 0xFF):
                continue
            out = abs(own_net_y) - 4 - (1 if own_net_y > 0 else -1) * a["y"]
            if abs(a["x"]) > 35 or not 0 <= out <= 100:
                continue
            if any(math.hypot(P[j]["x"] - a["x"], P[j]["y"] - a["y"]) <= 20 for j in self.mine if P[j]["pos"] not in (0, 0xFF)):
                continue
            if best is None or out < best[0]:
                best = (out, k)
        return best and best[1]

    def defence(self, P, me, owner, s):
        m, pk = P[me], P[PUCK]
        own_net_y = -s * 268
        out = []
        loose = owner is None
        still = abs(pk["vx"]) + abs(pk["vy"]) < 0.05
        if loose and pk["z"] < 0:                   # the puck held up for a faceoff (dropped about 300 frames on)
            self.faceoff_f = self.frame
            if self.v85 and math.hypot(pk["x"] - m["x"], pk["y"] - m["y"]) < 40:
                # version 85 (2026-12-07, the user: does it ever try to win the faceoff?): the draw is decided by
                # where each centre is in his swing at the drop (GENESIS_MECHANICS 9.1: wind-up 0, mid-swing 8,
                # full sweep 16; a press only starts a swing from his stance), so B is pressed every other frame
                # from the faceoff box on, to start a new swing as soon as one ends, the d-pad toward our net (9.4)
                self.b_down = not self.b_down
                return (["B"] if self.b_down else []) + pad(dir_to(0, -s))
            return []
        faceoff = self.version < 20 or self.frame - getattr(self, "faceoff_f", -999) < 60
        if loose and still and faceoff and math.hypot(pk["x"] - m["x"], pk["y"] - m["y"]) < 30:
            # version 20: only just after a faceoff drop (16 did it at any still puck near him, pressing back toward
            # our net)
            # a faceoff (or a dead puck at his feet): mash B, the d-pad back toward our net
            self.b_down = not self.b_down
            return (["B"] if self.b_down else []) + pad(dir_to(0, -s))
        if owner in self.theirs:
            self.rc_owned = self.frame
        if loose:
            tx, ty = pk["x"] + 8 * pk["vx"], pk["y"] + 8 * pk["vy"]
            dist_to_puck = {k: math.hypot(P[k]["x"] - tx, P[k]["y"] - ty) for k in self.mine if P[k]["pos"] != 0}
            RC = self.react_cfg
            if RC["on"] and self.frame - getattr(self, "rc_owned", -999) <= RC["window"] and NET_Y + s * pk["y"] < RC["zone"] \
                    and math.hypot(pk["vx"], pk["vy"]) >= RC["speed"]:
                # REACT115: their pass in our zone. Where the puck will be "ahead" frames on (the game's own B rule
                # looks 16 ahead): B once if another of ours is nearer that spot, then at the receiver with a burst
                ax_, ay_ = pk["x"] + RC["ahead"] * pk["vx"], pk["y"] + RC["ahead"] * pk["vy"]
                dd = {k: math.hypot(P[k]["x"] - ax_, P[k]["y"] - ay_) for k in self.mine if P[k]["pos"] not in (0, 0xFF)}
                best = min(dd, key=dd.get)
                if self.frame - getattr(self, "rc_b", -999) == 1:
                    return pad(dir_to(ax_ - m["x"], ay_ - m["y"]))       # B let go: the game switches on the release
                if best != me and dd[best] + RC["margin"] < dd.get(me, 999) and self.frame - getattr(self, "rc_b", -999) > RC["again"]:
                    self.rc_b = self.frame
                    self.note("react switch", d=round(dd[best]), mine=round(dd.get(me, 999)))
                    return ["B"] + pad(dir_to(ax_ - m["x"], ay_ - m["y"]))
                rc = min(((math.hypot(P[k]["x"] - ax_, P[k]["y"] - ay_), k) for k in self.theirs if P[k]["pos"] not in (0, 0xFF)), default=None)
                gx_, gy_ = ax_, ay_
                if rc is not None and rc[0] < RC["hit"]:
                    gx_, gy_ = P[rc[1]]["x"], P[rc[1]]["y"]      # the receiver himself
                gd_ = math.hypot(gx_ - m["x"], gy_ - m["y"])
                if self.frame - getattr(self, "rc_c", -999) >= 30 and RC["burst"][0] <= gd_ <= RC["burst"][1]:
                    self.rc_c = self.frame
                    self.note("react burst", d=round(gd_))
                    return ["C"] + pad(dir_to(gx_ - m["x"], gy_ - m["y"]))
                return pad(dir_to(gx_ - m["x"], gy_ - m["y"]))
        else:
            c = P[owner]
            if owner in self.mine:                  # a teammate the computer runs has it: get open ahead
                return pad(dir_to(0, s))
            if self.cover113:
                V = self.cover_cfg
                if NET_Y + s * c["y"] < V["zone"] and m["pos"] not in (0, 0xFF):
                    rk = self.receiver(P, owner, -s * NET_Y, V)
                    rs = [(0, rk)] if rk is not None else []
                    d_mate = min((math.hypot(P[k]["x"] - c["x"], P[k]["y"] - c["y"]) for k in self.mine
                                  if k != me and P[k]["pos"] not in (0, 0xFF)), default=999)
                    if rs and (V["mate"] is None or d_mate < V["mate"]):
                        a = P[min(rs)[1]]
                        ex, ey = c["x"] - a["x"], c["y"] - a["y"]
                        el = math.hypot(ex, ey) or 1
                        px, py = a["x"] + V["off"] * ex / el, a["y"] + V["off"] * ey / el
                        if self.frame - getattr(self, "cover_f", -999) > 120:
                            self.note("cover", out=round(NET_Y + s * c["y"]))
                        self.cover_f = self.frame
                        gx, gy = px - m["x"], py - m["y"]
                        gd = math.hypot(gx, gy)
                        if self.frame % 5 == 0 and _os.environ.get("NHL94_COVER_LOG"):
                            self.note("cover at", d=round(math.hypot(a["x"] - m["x"], a["y"] - m["y"])))
                        if gd < V["there"]:
                            return []
                        if gd > V["burst"] and self.frame - getattr(self, "cover_c", -999) >= 30:
                            self.cover_c = self.frame
                            return ["C"] + pad(dir_to(gx, gy))
                        return pad(dir_to(gx, gy))
            if self.def111:
                dplay = self.defplay111(P, me, owner, s)
                if dplay is not None:
                    return dplay
            # his goal side: a spot between the carrier and our net, a little toward the net
            dx, dy = 0 - c["x"], own_net_y - c["y"]
            L = math.hypot(dx, dy) or 1
            dp = DEF22 if self.version >= 22 else dict(poke=POKE, burst=45, every=30, gap=14)
            if self.version in (31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50):
                # 2026-11-01, penalties (BOT_PLAN): the bot's own skater takes 80% of its team's calls, a power play
                # scores 61%; version 31 never pokes (B touching a carrier he faces always trips with penalties on:
                # tripping 44 of its 148), 32 never bursts in to check (C and the CB check: roughing, slashing,
                # charging, cross-checking)
                # 33-38: as 32; 40 (people's way) bursts in to check again: people hit (26 checks, 3.9 big hits a
                # team-game; 32: 22 and 1.4)
                dp = dict(dp, poke=0) if self.version == 31 else dp if self.version in (40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50) else dict(dp, burst=0)
                if self.version in (44, 45, 46, 47, 48, 49, 50):
                    dp = dict(dp, poke=0)       # version 44: no pokes (the trips)
                if self.version in (41, 42, 43, 44, 45, 46, 47, 48, 49, 50):
                    dp = dict(dp, **DEF41)
                if self.version in (42, 43, 44, 45, 46, 47, 48, 49, 50):
                    # version 42: the long burst only at a carrier near the boards (people's big hits: into the
                    # boards); elsewhere 40's 45
                    near_wall = abs(c["x"]) > DEF42["wallx"] or abs(c["y"]) > DEF42["wally"]
                    dp = dict(dp, burst=dp["burst"] if near_wall else DEF42["open_burst"])
                if self.version in (45, 46, 47, 48, 49, 50):
                    # version 45: more checks (experts 31 a game; 44: 18): from farther in open ice, more often
                    dp = dict(dp, every=DEF45["every"], burst=max(dp["burst"], DEF45["open_burst"]), rate=DEF45["rate"])
            tx, ty = c["x"] + dp["gap"] * dx / L + 6 * c["vx"], c["y"] + dp["gap"] * dy / L + 6 * c["vy"]
            out_c = abs(own_net_y) - 4 - (-s) * c["y"]  # the carrier's distance out from our goal line
            if self.v94 and s * c["y"] > FORE94["blue"]:
                back = sum(1 for k in self.mine if k != me and P[k]["pos"] != 0 and s * P[k]["y"] < 0)
                if back <= FORE94["short"] and math.hypot(c["x"] - m["x"], c["y"] - m["y"]) > FORE94["engage"]:
                    # version 94: short at the back: charge back to the middle of our half
                    gx, gy = FORE94["spot_x"] * c["x"] - m["x"], -s * FORE94["spot_y"] - m["y"]
                    if math.hypot(gx, gy) < FORE94["there"]:
                        return []
                    if self.frame - getattr(self, "fore94_f", -999) > 120:
                        self.note("charge back", back=back)
                    self.fore94_f = self.frame
                    sp = math.hypot(m["vx"], m["vy"])
                    if sp > 0.5 and (m["vx"] * gx + m["vy"] * gy) / (sp * math.hypot(gx, gy)) > 0.7 \
                            and self.frame - getattr(self, "back_c", -999) >= FORE94["every"]:
                        self.back_c = self.frame
                        return ["C"] + pad(dir_to(gx, gy))
                    return pad(dir_to(gx, gy))
            if self.v97 and out_c >= SLOT91["zone"] and s * c["y"] <= FORE94["blue"]:
                cc = (c["x"], c["y"])
                d_mate = min((math.hypot(P[k]["x"] - cc[0], P[k]["y"] - cc[1]) for k in self.mine if k != me and P[k]["pos"] != 0), default=999)
                if d_mate + TRANS97["margin"] < math.hypot(m["x"] - cc[0], m["y"] - cc[1]):
                    # version 97: a teammate is on him: back toward our slot, between him and it
                    sx, sy = 0.0, -s * (264 - SLOT91["slot_out"])
                    ff = TRANS98["f"] if self.v98 else TRANS97["f"]
                    px, py = sx + ff * (cc[0] - sx), sy + ff * (cc[1] - sy)
                    gx, gy = px - m["x"], py - m["y"]
                    if self.frame - getattr(self, "trans97_f", -999) > 120:
                        self.note("rush back", out=round(out_c))
                    self.trans97_f = self.frame
                    if math.hypot(gx, gy) < TRANS97["there"]:
                        return []
                    sp = math.hypot(m["vx"], m["vy"])
                    if s * (m["y"] - c["y"]) > 0 and sp > 0.5 and (m["vx"] * gx + m["vy"] * gy) / (sp * math.hypot(gx, gy)) > TRANS97["aim"] and self.frame - getattr(self, "trans97_c", -999) >= TRANS97["every"]:
                        self.trans97_c = self.frame
                        return ["C"] + pad(dir_to(gx, gy))
                    return pad(dir_to(gx, gy))
            if self.v94:
                if out_c >= SLOT91["zone"]:
                    self.c94_set = False
                elif not getattr(self, "c94_set", False):
                    self.c94_set = True
                    self.c94 = self.rng.random() < (CORNER94["losing"] if getattr(self, "diff", 0) < 0 else CORNER94["base"])
                    if self.c94:
                        self.note("corner press", diff=getattr(self, "diff", 0))
            if self.v91 and out_c < SLOT91["zone"] and not (self.v94 and getattr(self, "c94", False)):
                hy = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
                cc = (c["x"], c["y"])
                slot = (0.0, -s * (264 - SLOT91["slot_out"]))
                d_mate = min((hy((P[k]["x"], P[k]["y"]), cc) for k in self.mine if k != me and P[k]["pos"] != 0), default=999)
                if d_mate + SLOT91["margin"] < hy((m["x"], m["y"]), cc) and hy(cc, slot) > SLOT91["press"]:
                    # version 91: a teammate is on him: the pass lane to the man nearest the slot, near the slot
                    rs = [k for k in self.theirs if k != owner and P[k]["pos"] != 0]
                    if rs:
                        r = min(rs, key=lambda k: hy((P[k]["x"], P[k]["y"]), slot))
                        rx, ry = P[r]["x"], P[r]["y"]
                        f = min(1.0, SLOT91["lane_at"] / (hy((rx, ry), cc) or 1))
                        px, py = rx + f * (cc[0] - rx), ry + f * (cc[1] - ry)
                    else:
                        px, py = slot
                    dd = hy((px, py), slot)
                    if dd > SLOT91["hold"]:
                        px, py = slot[0] + (px - slot[0]) * SLOT91["hold"] / dd, slot[1] + (py - slot[1]) * SLOT91["hold"] / dd
                    if self.frame - getattr(self, "slot91_f", -999) > 120:
                        self.note("slot hold", out=round(out_c))
                    self.slot91_f = self.frame
                    if math.hypot(px - m["x"], py - m["y"]) < SLOT91["there"]:
                        return []                   # in the lane: glide
                    if self.v95 and math.hypot(px - m["x"], py - m["y"]) > SLOT95["far"]:
                        gx, gy = px - m["x"], py - m["y"]
                        sp = math.hypot(m["vx"], m["vy"])
                        if sp > 0.5 and (m["vx"] * gx + m["vy"] * gy) / (sp * math.hypot(gx, gy)) > SLOT95["aim"] and self.frame - getattr(self, "slot95_c", -999) >= SLOT95["every"]:
                            self.slot95_c = self.frame
                            return ["C"] + pad(dir_to(gx, gy))
                    return pad(dir_to(px - m["x"], py - m["y"]))
            if self.v86 and s * (m["y"] - c["y"]) > BACK86["behind"] and math.hypot(c["x"] - m["x"], c["y"] - m["y"]) > BACK86["clear"]:
                # version 86: behind the play, burst back toward his goal side
                if self.v87:
                    sx, sy = pk["x"] + SWITCH87["ahead"] * pk["vx"], pk["y"] + SWITCH87["ahead"] * pk["vy"]
                    mine_d = math.hypot(m["x"] - sx, m["y"] - sy)
                    better = [k for k in self.mine if k != me and P[k]["pos"] != 0 and s * (P[k]["y"] - c["y"]) <= 0
                              and math.hypot(P[k]["x"] - sx, P[k]["y"] - sy) + SWITCH87["margin"] < mine_d]
                    if better and self.frame - getattr(self, "switch_b", -999) >= SWITCH87["gap"]:
                        self.switch_b = self.frame
                        self.note("switch", d=round(mine_d))
                        return ["B"]                # released next frame: control goes to the nearer, goal-side man
                gx, gy = tx - m["x"], ty - m["y"]
                sp = math.hypot(m["vx"], m["vy"])
                if sp > BACK86["speed"]:
                    cosang = (m["vx"] * gx + m["vy"] * gy) / (sp * (math.hypot(gx, gy) or 1))
                    if cosang > math.cos(math.radians(BACK86["head"])) and self.frame - getattr(self, "back_c", -999) >= (SWITCH87 if self.v87 else BACK86)["every"]:
                        if self.frame - getattr(self, "back_c", -999) > 120:
                            self.note("backcheck", d=round(math.hypot(c["x"] - m["x"], c["y"] - m["y"])))
                        self.back_c = self.frame
                        return ["C"] + pad(dir_to(gx, gy))
                return pad(dir_to(gx, gy))
            if self.version == 36 and out_c < PK36["zone"] and L > PK36["hold"] + 15 and self.shorthanded(P):
                tx, ty = -dx / L * PK36["hold"], own_net_y - dy / L * PK36["hold"]   # version 36: the slot
            if self.version == 23 and out_c < SLOT23["zone"] and L > SLOT23["hold"] + 15:
                # version 23: in our end, stand in his shooting lane in the slot, `hold` out from our net on the
                # line to him (the attacking bot scores nearly all with quick mid-height wrist shots, and a
                # mid-height shot always hits a body: GENESIS_GUIDE 6), instead of chasing him
                tx, ty = -dx / L * SLOT23["hold"], own_net_y - dy / L * SLOT23["hold"]
            dist_to_puck = {k: math.hypot(P[k]["x"] - c["x"], P[k]["y"] - c["y"]) for k in self.mine if P[k]["pos"] != 0}
            dc = dist_to_puck.get(me, 999)
            if self.version == 37 and out_c < COVER37["zone"] and min(dist_to_puck.values()) + COVER37["margin"] < dc:
                # version 37 (2026-11-01, slot_defence.py: 94% of one-timers went to a man open in the slot): a
                # teammate is on the carrier and an attacker without the puck stands open in our slot: cover him, on
                # his side of the pass line, instead of chasing (no poke, no switch)
                o = self.open_in_slot(P, owner, own_net_y)
                if o is not None:
                    a = P[o]
                    ex, ey = c["x"] - a["x"], c["y"] - a["y"]
                    el = math.hypot(ex, ey) or 1
                    tx, ty = a["x"] + COVER37["off"] * ex / el, a["y"] + COVER37["off"] * ey / el
                    self.covering = self.frame
                    return pad(dir_to(tx - m["x"], ty - m["y"]))
            if self.version in (42, 43, 44, 45, 46, 47, 48, 49, 50):
                hit = self.off_puck_hit(P, me, owner, dist_to_puck, dc, own_net_y)
                if hit is not None:
                    return hit
            if self.version in (43, 44, 45, 46, 47, 48, 49, 50) and dc < DEF43["reach"]:
                hit = self.board_hit(P, me, owner, dc)
                if hit is not None:
                    return hit
            closing = (c["x"] - m["x"]) * (m["vx"] - c["vx"]) + (c["y"] - m["y"]) * (m["vy"] - c["vy"]) > 0
            rate = ((c["x"] - m["x"]) * (m["vx"] - c["vx"]) + (c["y"] - m["y"]) * (m["vy"] - c["vy"])) / max(1, math.hypot(c["x"] - m["x"], c["y"] - m["y"]))
            if self.v53 and dc < DEF53["poke"]:
                # version 53: one poke an approach, at a slow carrier coming at me
                if self.frame - getattr(self, "poke_seen", -999) > 30:
                    self.poke_pick = self.rng.random() < DEF53["share"]
                self.poke_seen = self.frame
                csp = math.hypot(c["vx"], c["vy"])
                head = 180.0
                if csp > 0.2:
                    hx, hy = m["x"] - c["x"], m["y"] - c["y"]
                    hd = math.hypot(hx, hy) or 1
                    head = math.degrees(math.acos(max(-1.0, min(1.0, (c["vx"] * hx + c["vy"] * hy) / (csp * hd)))))
                if (self.poke_pick and csp < DEF53["slow"] and head < DEF53["facing"]
                        and self.frame - getattr(self, "poked", -999) > DEF53["gap"]):
                    self.poked = self.frame
                    self.note("poke", d=round(dc))
                    return ["B"] + pad(dir_to(c["x"] - m["x"], c["y"] - m["y"]))
            if self.v52 and dc < DEF52["ram"] and rate > DEF52["rate"]:
                # version 52: ram him on DEF52 "share" of approaches (drawn once an approach starts)
                if self.frame - getattr(self, "ram_seen", -999) > 30:
                    self.ram_pick = self.rng.random() < DEF52["share"]
                self.ram_seen = self.frame
                if self.ram_pick:
                    if self.frame % 30 == 0:
                        self.note("ram", d=round(dc))
                    return pad(dir_to(c["x"] + DEF52["lead"] * c["vx"] - m["x"], c["y"] + DEF52["lead"] * c["vy"] - m["y"]))
            if self.version == 35 and dc < dp["poke"] and rate > POKE35:
                pass                                # version 35: closing on him fast: the bodies would meet
            elif self.version in (33, 42, 43) and dc < POKE33:
                pass                                # version 33: too close, the body would touch: no poke
            elif dc < dp["poke"]:
                self.b_down = not self.b_down
                if self.b_down:
                    out.append("B")
            elif dc < dp["burst"] and closing and self.frame % int(dp["every"]) == 0                     and (self.version not in (41, 42, 43, 44, 45, 46, 47, 48, 49, 50) or rate > dp["rate"]):
                out.append("C")                     # burst into him
                self.cb_at = self.frame + 4
                # version 46: the CB check on purpose (people throw a quarter of their checks as CB, landing 43%
                # against C's 33%): B a few frames into the burst, DEF46 "cb" of the time
                self.cb_pick = self.version in (46, 47, 48, 49, 50) and self.rng.random() < (DEF47["cb"] if self.version in (47, 48, 49, 50) else DEF46["cb"])
                # the right check by the weights (GENESIS_MECHANICS 7.2; 2026-12-12, the user: the dial is how often
                # it chooses right, not how often it throws the CB): a carrier 2+ Weight points (16 in the working
                # byte) heavier than the checker falls to a person's plain C check, the byte sum wrapping; anyone
                # else to the CB check, the computer's formula. SKILL112 "cb" of the time the right one, else the other
                self.cb_ok = True
                if "wt" in P[me] and "wt" in P[owner]:      # (the SNES reader gives no weights: the CB check as before)
                    heavier = P[owner]["wt"] - P[me]["wt"]
                    right = SKILL112["cb"] >= 1 or self.rng.random() < SKILL112["cb"]
                    self.cb_ok = (heavier < 16) == right
                    self.note("check", cb=self.cb_ok, heavier=heavier, right=right)
                if SKILL112["cb_on"] < 0.5:
                    self.cb_ok = False
            if (self.version >= 21 and self.version not in (32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50)
                    or self.version in (46, 47, 48, 49, 50) and getattr(self, "cb_pick", False)) and getattr(self, "cb_at", -1) == self.frame \
                    and getattr(self, "cb_ok", True):
                return ["B"]                        # version 21: the CB check (B mid-burst: the computer's checking
                                                    # formula decides the hit, not the person's weight bug)
        if (self.v94 or self.v99) and loose:
            nx, ny = 0.0, s * 262.0
            dn = math.hypot(tx - nx, ty - ny)
            gk = next((k for k in self.theirs if P[k]["pos"] == 0), None)
            if dn < CREASE94["r"] and gk is not None and math.hypot(P[gk]["x"] - pk["x"], P[gk]["y"] - pk["y"]) < CREASE94["goalie"]:
                f = CREASE94["r"] / (dn or 1)
                tx, ty = nx + (tx - nx) * f, ny + (ty - ny) * f   # version 94: their goalie on it: off the crease
        d = dir_to(tx - m["x"], ty - m["y"])
        nearest = min(dist_to_puck, key=dist_to_puck.get)
        margin = DEF22["switch"] if self.version >= 22 else 50
        if self.version == 38 and not loose and self.frame % 10 == 0 and "B" not in out:
            # version 38 (2026-11-01, slot_defence.py: an empty slot with nobody home was the commonest danger): the
            # carrier past us toward our net (we are farther from our net than he is) and a teammate goal-side of
            # him (nearer our net, within GOAL38 of the line from him to it): B, so control goes to that teammate
            # rather than chasing from behind
            c = P[owner]
            to_net = lambda q: math.hypot(q["x"], own_net_y - q["y"])
            if to_net(m) > to_net(c) + GOAL38["behind"]:
                for k in self.mine:
                    q = P[k]
                    if k == me or q["pos"] == 0 or to_net(q) >= to_net(c):
                        continue
                    dx, dy = -c["x"], own_net_y - c["y"]
                    L = math.hypot(dx, dy) or 1
                    side = abs((q["x"] - c["x"]) * dy - (q["y"] - c["y"]) * dx) / L
                    if side < GOAL38["line"]:
                        return ["B"] + pad(d)
        if nearest != me and dist_to_puck[nearest] + margin < dist_to_puck.get(me, 999) and "B" not in out \
                and self.frame % 20 == 0 and not (self.v96 and not loose and out_c < SLOT96["zone"]) and not (self.v98 and not loose):
            out.append("B")                         # tap: control switches to whoever the game picks
        if self.chase116 and loose and not out:
            # CHASE116 (2026-12-13, a player against the bot: it never bursts for a loose puck and is outraced to it):
            # C for the speed burst while the puck is still "far" off, already moving at it (BACK86's speed and
            # heading), every "every" frames; not near the puck, where C would swing at it
            K = CHASE116
            gx, gy = tx - m["x"], ty - m["y"]
            gd, sp = math.hypot(gx, gy), math.hypot(m["vx"], m["vy"])
            if gd > K["far"] and sp > BACK86["speed"] and self.frame - getattr(self, "chase_c", -999) >= K["every"] \
                    and (m["vx"] * gx + m["vy"] * gy) / (sp * gd) > math.cos(math.radians(BACK86["head"])):
                if self.frame - getattr(self, "chase_c", -999) > 120:
                    self.note("chase", d=round(gd))
                self.chase_c = self.frame
                out.append("C")
        return out + pad(d)
