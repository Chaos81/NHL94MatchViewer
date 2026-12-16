"""The scripted bot on the SNES (2026-12-09, the SNES bot's first version; docs/BOT_PLAN.md item 8). bot.py's decisions
work on per-object dicts in the Genesis units (geometry, lanes, open teammates, the score of a chance); snes_view.read
makes the same dicts from the SNES's arrays, so the Genesis bot runs unchanged on top of it. What differs is the pad:

  - the buttons: Genesis C (shoot, one-timer, check burst) -> SNES A; B (pass, switch, poke) -> B; A (unused) -> Y.
    The SNES shot is powered by A's hold and aimed by the pad through the wind-up, as the Genesis slapshot by C's.
  - presses and releases of A / B / Y held MIN_HOLD frames or more: the SNES reads the pads once a game step (1-3 frames), and a
    1-frame press on a step's second frame is never seen (snes_press_check.py).

The SNES's own play, `lane=True` (LANE): the lane slapshot (SNES_SHOOTING 4.8: a full slapshot from 6-16 units to the
shooter's left of centre, 80-120 out, aimed at that side scores about 45% at the top net and 20% at the bottom with the
goalie set and the spot beside the net clear). It survives the shooter skating straight at the net at any speed, and
dies with any sideways speed (snes_lane_moving.py), so: carrying with room (no opponent within "near"; across from the
line no more than "reach" times the way left to the release line) between
"start" up the ice and the spot, he steers onto the lane line (x -10 at the top net, +10 at the bottom: a sideways
speed of the distance over "tau", at most "cross", kept within "band" by the forward diagonals), then skates
straight at the net with no sideways speed, and starts the wind-up (A held, the d-pad at the aimed side: Left at the
top net, Right at the bottom; the wind-up's frame 4 sends it) when his glide ("glide" units per unit of speed) will
take him to the release line ("at": 180 up the ice at the top net, 150 at the bottom). Given up with an opponent
within "close", after "give" frames, or past the release line without the line-up.

The one-timer's aim, `ot_aim=True` (2026-12-10): the SNES aims a one-timer by the d-pad held through the swing (the
Genesis aims it itself, so bot.py holds the pad at the net). From the A press until the strike the pad is held sideways,
the way the pass is crossing (away from the passer): in the one-timer study's slot set-ups (ot_run.py snes ratings, 60
set-ups, both nets) that aim scored 52-81% of struck one-timers from a pass 60 away, straight at the net 19-61%, and
back toward the passer 4-15% (STUDY_NOTES "The SNES bot's one-timer aim"). The default since 2026-12-10: 110 paired retail games,
one-timer goals +0.44 +- 0.12 a game, goals for +0.50 +- 0.20, goals against +0.08 +- 0.17.

Careful, `careful=True` (2026-12-10, a player's notes after games against it on the web page: it runs into the
goalie for interference, chases the puck into the net, and its goalie passes blindly): (1) with their goalie in his
crease (SNES checkint's: within 40 of the middle, 228-259 from centre) and our skater within CAREFUL "keep" of him, a
d-pad push toward him is turned to go round him (SNES_MECHANICS 8.2: any skater running into the goalie there falls and
is called 15-40% of the time); (2) the goalie passes only through a clear lane (bot.py 63's lane_mate), else holds the
puck, and after "hold" frames with no lane passes to the most open teammate as before; (3) the runner and the web page
press nothing while the clock is stopped except at a faceoff (after a goal the clock stops and the bot chased the puck
into the net).

SnesBot(team, version, lane, ot_aim, careful): version is bot.py's (the default bot.DEFAULT_VERSION). step(e) -> the SNES
buttons for pad 1."""
import math
import random

import bot
import snes_view
from bot import NET_Y, PUCK, dir_to, pad

MIN_HOLD = 3
OT_HOLD, OT_VX = 40, 0.3         # the one-timer's aim: held at most 40 frames; only for a pass crossing at 0.3+ a frame
CAREFUL = {"keep": 40, "covered": 60, "near_puck": 30, "crease_x": 40, "crease_y": (228, 259), "hold": 240}
VEC = {"UP": (0, 1), "DOWN": (0, -1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
TMOT = 0x17D6                    # tmOneTimers, Home word then Away: the game's own count rises at the strike
TMSCORE = 0x178E                 # goals, Home word then Away (bot.py reads the Genesis score words $C6DA / $CA3E)
GEN_TO_SNES = {"C": "A", "B": "B", "A": "Y"}
DIRS = {"UP", "DOWN", "LEFT", "RIGHT"}


LANE = {"x": 10, "at": {1: 180, -1: 150}, "start": -40, "line": 4, "vx": 0.2, "glide": 22, "near": 35, "close": 14,
        "give": 240, "cross": 1.0, "tau": 20, "band": 0.12, "reach": 0.5, "chance": 0.15, "shp": 12}
# "chance" / "shp" (2026-12-10, the user: the slapshot rarely, even where it works): a possession may try the lane only
# on a roll of "chance" (drawn once a possession, its own random stream so the bot's other draws stay paired) and only
# with working Shot Power "shp"+ (roster step 5; SCORING_SNES: below step 4 nothing scores, step 5 opens the best spot);
# a breakaway (bot.py 92's alone92) ends it for the deke. The first lane (every chance taken) scored 44 of 777 and took
# the breakaway dekes' place (83 goals to 27).


# The SNES deke (2026-12-10, the user after an SA-1 game: in on goal it "would just flip a weak wrist shot at the
# goalie"). People's SNES finishing (analysis/snes_openings.py, 60 games): with an opening they carry in to about 48 out
# and deke (37% of those openings scored); wrist shots from 120+ out score 2%. The bot's own (60 traced games): wrist
# shots 8 of 144, 0 of 51 with the goalie square, 0 of 19 on breakaways (bot.py 92's gate fallback). The move, tuned in
# snes_deke_run.py "grid2" (sdeke_grid_2026-12-10: 256 settings x 96 shots, skater and goalie only): in up the ice on
# HIS RIGHT about 30 across, the d-pad back to his right (straight across) at "swing" out, A tapped "delay" frames on,
# the sideways d-pad held: 59-70% either hand, either net (75-90 out, 8-14 frames); from his left 3-11%, from 60 across
# 0-2%. So: with room ("room": no skater of theirs that near, none goal-side within "lane" of the line to the net), from
# "out" out within "mid" of the middle and skating in, steer to "x" across on his right by the swing; a defender within
# "abort" ends it (bot.py's play then).
# (first try in games, 60 traced: entered anywhere and steered across, 76 of 94 never got to his right: 1 goal; the
# harness-tuned form then lost in 124 paired games, goals for -0.24 +- 0.16: game skaters come faster and from every
# angle, and the fixed 10-frame tap let go with the goalie square)
# PEOPLE'S DEKE (2026-12-10, analysis/snes_deke_inputs.py: 214 dekes by people against the computer's goalie, 43%
# scored, followed press by press). The goalie is square (2 off the line) until 18 frames before the release and
# then pulled off (goals 2 -> 11, misses 2 -> 5.5): a cut back, drifting one way with the puck on that side, the
# d-pad snapped back ~24 frames before the release, A as the puck crosses his middle. Three forms built from those
# numbers failed in games (A on the goalie's place: 1 of 18; drift, snap, A on the crossing: 7 of 95 and 7 of 85; the
# goalie was 6+ off the line inside 70 out in 13 of 100: the swing came too far out and he followed it back). So the
# presses themselves: people's 91 goals by the deke against the computer's goalie as templates
# (snes_deke_templates.json, `snes_deke_inputs.py --templates=`), each the state 45 samples before the release (out,
# across, speed across and in, the puck beside him; mirrored so he moves to + across) and every sample's d-pad and A
# from there to 6 after. With room and "out" out, the nearest template by "scale" within "near" is played back frame
# by frame, mirrored to his motion; a defender within "abort" ends it.
SDEKE = {"out": (88, 135), "room": 30, "lane": 25, "vin": 0.3, "scale": {"out": 15, "ax": 20, "vx": 0.4, "vin": 0.5, "puck": 10},
         "near": 1.5, "abort": 16, "track": 0, "ahead": 4, "gate": 8, "gate_g": 6, "early": 4, "late": 8}
# (2026-12-11, 622 dekes on NOSE4Web's 1-on-1 build: the bot strayed from the person's path, and that decided it: at
# the A press within 5 across of it 21 of 57 scored (37%), 5-10 24%, 10-20 5%, 20+ 1%. With "track", once he is
# "track"+ off the person's path (both relative to where each began) the d-pad steers at the path "ahead" frames on;
# on it, the person's presses. Played on the same 32 games: 33 of 627 (5.3%): kept on the path's shape (196 within 5)
# but the changed d-pad changed the stick's swing (the puck 16+ off the person's in 282); "track" 0. What the 622
# showed instead: where he stood against the goalie at the press. His across offset from the goalie within 5 of the
# person's at the person's press: 26 of 100 scored; 5-10 19 of 113; 10-20 5 of 235; 20+ 1 of 156; the goalie's own place
# within 3 of the person's goalie 27 of 93. So the GATE: A only when, from "early" frames before the person's press to
# "late" after, his offset from the goalie is within "gate" of the person's and the goalie within "gate_g" of the
# person's goalie (the template then played on from the person's press); never, and the deke is given up with the puck)
# (2026-12-11, 304 traced dekes at "near" 2.5: under 1.5 from the template 25 of 180 scored (14%), 1.5 or farther 6 of
# 124 (5%); 222 began at 120-136 out, the first chance, with whatever template was nearest)
_TEMPLATES = None


# HOME (2026-12-11, the user: goals against down, never by stalling): people's SNES defence in their own zone. With the
# other team carrying there (25 of SNES Bot 4's games against 78 people's games, analysis/defence_decisions.py C):
# the bot's skater behind the carrier 40% of the time, people's 16%; in the slot 12% against 36%; with the carrier in
# the slot the bot out of the play 60% against 20%. bot.py's defence chases a spot just ahead of the carrier, and on
# the SNES the carrier gets past. HOME: the carrier within "zone" of our goal line and outside the slot, and not within
# "near" of him: hold the slot on the line from the net to him, "hold" out (less "gap" short of him); beaten ("behind"
# farther from the net than he is, "far" from him) with a teammate goal-side of him: B (SNES findpc: the skater
# nearest the puck, goal-side preferred, takes control), at most every "every" frames. Otherwise bot.py's defence
# (at him in the slot, pokes and bursts near him).
HOME = {"zone": 180, "slot_x": 35, "slot_out": 100, "hold": 55, "gap": 25, "near": 30, "behind": 15, "far": 50,
        "every": 30, "there": 8}


# PASS_HOLD (2026-12-11): the d-pad held from a pass's B press until the puck has left. The bot's passes were lost 33%
# of the time (25 recorded games; the computer's in the same games 21%, people's 20%), in every situation of pressure,
# coverage and length; picked off in the first quarter of the pass 29% of interceptions (people 18%); to nobody 7%
# (people 3%). Its pad words: B with the d-pad at the receiver for 3 samples, then the d-pad let go or turned away
# (bot.py moving on) while the pass was still to leave (5-6 samples after B); people hold the d-pad through the pass. As
# the wrist shot's aim (AIM_HOLD): the SNES takes the direction as the pass goes. Held "frames" from any B press made
# with the puck on his stick the frame before (the first form ended 2 frames after the puck left him, but the pass's
# wind-up makes the puck loose at once, and it waited for bot.py's "pass" phase: 12 games, lost 35 -> 32.5%, the hold
# often gone a sample after B).
PASS_HOLD = {"frames": 10}


# SAFE (2026-12-11, the user's option 1 of two: pass less where it costs most). The bot's goals against: 39 of 45 on the
# rush, 37 within 8 s (real) of its own turnover, mostly passes; its goalie's passes lost 31% (people 19%), its
# skaters' passes in our zone 33% (people 22%). bot.py's goalie passes to the teammate farthest up the ice; people's
# goalie passes under 20 ft up the ice are lost 9%, 60 ft or more 38% (decision_study.py). And the SNES gives a pass to
# the nearest teammate within 45 degrees of the d-pad (dist^2 / 4, +4096 a step off), not always the one meant.
# - The goalie: the nearest teammate (the game's pick for that d-pad) with nobody within "room" of him and the lane
#   clear by "lane"; none: wait, up to "goalie_wait" frames, then bot.py's pass (a pass beats a faceoff in our end).
# - A skater in our zone (the puck "zone"+ from the middle toward our net): B only when the game's pick for the
#   d-pad is open by "room" with the lane clear by "lane"; else the press is dropped and he carries on.
SAFE = {"room": 40, "lane": 22, "goalie_wait": 120, "zone": 89}


# The cut-in (2026-12-11, the user: "one type of score that isn't really a deke", his Lindros and Recchi goals against
# SNES Bot 4): up the wing on the off side (a right-hander on the left), the d-pad straight across to the middle from
# about 140 out to "turn" out, then up and back toward the wing, A about 12 frames on, the puck away near 50 out and
# 30 across on the forehand at the near post; the goalie is not pulled. His presses, by place rather than by frame.
# (Lindros from 71 across: Right 137 -> 91 out, Up, Up-Left, A at 64 out, away at 47 out, 29 across; Recchi from 103:
# Left 146 -> 97, Up-Right, A at 69, away at 51 out, 30 across; a third from 34 across, nearly straight in: Left only
# 135 -> 100 out, Up-Right, A at 60, away at 41 out, 21 across. The computer's goalie 6-9 off the line each time.)
# First trace (12 games, hand_trace3): 1 of 21: entered slowly, the cut held 34 frames took him to the middle (11 let
# go within 12 of it) and A came by the clock at 72-89 out, 6 on the backhand. So: at speed only, the cut ended once he
# is "keep_ax" of his start across, A by place ("shoot" out) and only on the forehand, still on his side.
# Third trace (6 games, cut_trace5-7): every try ended "no shot": the skater, off his wing, was turned up and out, the
# net on his backhand (with the test off, 6 of 7 swings were backhands, as backhand() said). The user's three: A with
# the skater facing straight up (the net 23-33 degrees to his forehand side). So: off his wing he shoots facing straight
# up, on his own wing turned up and out; A at 72 out for 4 frames (the swing starts some 13 frames after the press).
# 33 shots in 6 games, all forehands, at 47-62 out: 3 goals, all from within 35 across (0 of 16 wider: "max_ax").
CUTIN = {"out": (125, 160), "ax": (30, 130), "vin": 1.8, "room": 35, "lane": 22, "spot": (30, 50), "turn": 96, "turn_ax": 26,
         "keep_ax": 0.75, "cut_max": 22, "in": 30, "in_up": 4, "shoot": 72, "min_out": 40, "min_ax": 14, "max_ax": 36, "a": 4, "hold": 8, "abort": 14}


# Forehand only (2026-12-11, the user: forehands "way more effective" on the SNES, a backhand "only works from very
# close"; SNES Bot 4's backhand swings from over 40 out scored 1 of 48 in 12 traced games, its forehands 8 of 71): a
# skater's shot press is dropped when the swing would be a backhand from more than "close" out. Which swing it is
# (SetShotMode): the net's direction against his facing, measured on 185 swings in the recorded games: a left-hander's
# is a backhand with the net 45+ degrees to his left (none of 16 at 22 or less, all 15 at 45+), a right-hander's to
# his right.
FOREHAND = {"close": 40, "turn": 34}


def backhand(m, net_y):
    ang = math.degrees(math.atan2(0 - m["x"], net_y - m["y"]))
    rel = (ang - m["face"] * 45 + 180) % 360 - 180
    return rel < -FOREHAND["turn"] if m["left"] else rel > FOREHAND["turn"]


def deke_templates(name="snes_deke_templates.json"):
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = {}
    if name not in _TEMPLATES:
        import json
        from pathlib import Path
        _TEMPLATES[name] = json.loads((Path(__file__).with_name(name)).read_text())
    return _TEMPLATES[name]


# THE PLAY LIBRARY (2026-12-12, the user: "mimic" how people score, from the recordings): snes_plays.json
# (`snes_deke_inputs.py --solo --templates=`) is every goal a person scored on the computer's goalie carrying the puck
# in himself (137: dekes 88, in close 24, cross-crease 14, slot 9, farther 2), in the deke templates' form, with the
# shooter's hand. `plays=True` plays from it. Which play from where is measured, not guessed: snes_play_rollout.py
# stops the bot's games at each chance, plays each of the nearest plays out from that same moment and keeps what
# scored; snes_play_value.json holds those tries, and with `plays` the bot starts the play whose tries from the most
# similar moments scored most often (PLAYS), or none when none is likely.
PLAYS = {"out": (70, 150), "room": 25, "scale": {"out": 12, "ax": 15, "vx": 0.4, "vin": 0.5, "gx": 6, "hand": 0.6},
         "k": 12, "prior": (0.5, 6.0), "min": 0.18, "cands": 16}
_VALUE = None

# FRAME BY FRAME (2026-12-12): the rollouts' first 412 moments showed no fixed recording worth choosing (the best by
# its tries 6.3% on games not used, the bot as it is 6.8%): 58% of forced plays ended at the gate, the goalie not
# where the person's had been. People do not replay presses, they answer the goalie. So each frame the bot finds the
# recorded frame most like its own (snes_play_frames.json, `snes_deke_inputs.py --solo --frames=`: the 137 goals'
# last 70 samples each; out, across, speed across and in, the goalie across, the puck beside him; mirrored by hand,
# every shooter a left-hander) and presses what that person pressed there; the frame after the one it last followed
# is favoured by "stick" so it follows one person's goal while that still fits and changes to another's when it
# doesn't. A goes down only on a recorded A-press frame within "fire" of its own (the gate, for every goal at once);
# from there that goal's presses are played to the end. Begun within "start", dropped past "drop" or with a skater
# of theirs within "abort".
NNPLAY = {"out": (55, 150), "room": 15, "scale": (10.0, 10.0, 0.5, 0.5, 4.0, 8.0), "start": 2.0, "drop": 3.2, "fire": 2.2,
          "stick": 0.6, "abort": 11, "band": 28, "ahead": 3}     # room 15, abort 11 (22, 16 at first): vs_nnclose
_FRAMES = None


def play_frames():
    global _FRAMES
    if _FRAMES is None:
        import json
        from pathlib import Path
        T = json.loads(Path(__file__).with_name("snes_play_frames.json").read_text())
        for t in T:
            fr = t["fr"]
            t["ta"] = next((i for i in range(1, len(fr)) if fr[i][8] and not fr[i - 1][8]), None)
        _FRAMES = [t for t in T if t["ta"] is not None]
    return _FRAMES


BIN = 4
_BINS = None


def frame_bins():
    """play_frames() up to each goal's A press as rows (goal, frame, is the A press, the six measures), binned by
    distance out (BIN wide) for nnplay; and the goals."""
    global _BINS
    if _BINS is None:
        T, bins = play_frames(), {}
        for k, t in enumerate(T):
            for i in range(t["ta"] + 1):
                r = t["fr"][i]
                bins.setdefault(int(r[0] // BIN), []).append((k, i, i == t["ta"], r[0], r[1], r[2], r[3], r[4], r[5]))
        _BINS = (bins, T)
    return _BINS


def play_value():
    """snes_play_value.json: {template: [[out, ax, vx, vin, gx, hand, goal], ...]} from the rollouts ({} without it)."""
    global _VALUE
    if _VALUE is None:
        import json
        from pathlib import Path
        p = Path(__file__).with_name("snes_play_value.json")
        _VALUE = {int(k): v for k, v in json.loads(p.read_text()).items()} if p.exists() else {}
    return _VALUE


def play_chance(k, x):
    """A play's chance from this moment: its tries from the PLAYS["k"] most similar moments, shrunk to the prior."""
    D = PLAYS
    rows = play_value().get(k)
    if not rows:
        return None
    sc = [D["scale"][q] for q in ("out", "ax", "vx", "vin", "gx", "hand")]
    near = sorted((sum(((r[i] - x[i]) / sc[i]) ** 2 for i in range(6)), r[6]) for r in rows)[:D["k"]]
    w = [(1 / (1 + d), g) for d, g in near]                  # nearer tries count more
    a, b = D["prior"]
    return (a + sum(wi * g for wi, g in w)) / (a + b + sum(wi for wi, _ in w))


# The aim held through the release (2026-12-11): bot.py's wrist shot holds C (SNES A) 4 frames with the aim, logs the
# shot on the 5th with the aim still held and then, in its "shot" phase, presses nothing while the puck is on the stick
# or chases the loose puck. The SNES puck leaves about 5 frames after a 4-frame press (snes_press_check.py) and the
# shot is aimed by the d-pad held as it leaves (SNES_SHOOTING 4.1): one game's 15 shots had the d-pad dropped or turned
# in the frames after the note. With `aim_hold`, the d-pad held at the note is kept "frames" more for those kinds.
AIM_HOLD = {"frames": 8, "kinds": ("wrist", "close", "cross", "dump", "clear")}


# Patience (2026-12-10, the same 60 traced games): the bot's wrist shots with the goalie square (under 5 off the line
# from the shooter to the net) scored 0 of 51, its breakaway's fallback wrist shot from the gate 0 of 19; people carry
# in (snes_openings.py). With `patient`, a wrist shot about to start with the goalie under "square" off the line and
# the shooter more than "close" out is dropped: he skates on at the net, and shoots when the goalie is off or he is in.
PATIENT = {"square": 5, "close": 40}


class _Score:
    """bot.py's score reads (Genesis $C6DA Home, $CA3E Away) answered from the SNES's goals; everything else as e."""
    def __init__(self, e):
        self.e = e

    def w(self, a):
        if a in (0xC6DA, 0xCA3E):
            return self.e.w(TMSCORE + (2 if a == 0xCA3E else 0))
        return self.e.w(a)


class SnesBot(bot.Bot):
    def __init__(self, team=0, version=None, lane=True, ot_aim=True, careful=True, sdeke=True, patient=False, aim_hold=True,
                 home=False, pass_hold=False, safe=False, keep=(), cutin=False, forehand=True, plays=False, nn=True, nn_cfg=None,
                 gk=True, gk_cfg=None, otp=True, otp_cfg=None, chase=True, evade=True):       # otp: SNES Bot 8 (2026-12-13, the user's choice; 48 pairs against SNES Bot 7: +0.12 +- 0.21 goals a game, one-timer pass shots 12.5 against 3.1)       # gk: SNES Bot 7 (2026-12-12; 12 pairs against SNES Bot 6 on manual goalies: +3.12 +- 0.61 goals a game)       # forehand: SNES Bot 5; nn: SNES Bot 6 (2026-12-12)
        # SNES Bot 4 (2026-12-11, the user): the gated deke (SDEKE) and the aim held through the release (AIM_HOLD) on
        super().__init__(team, version or bot.SNES_VERSION)     # (bot.DEFAULT_VERSION, the Genesis's, until 2026-12-13: snes_bot_live.py gave none)
        self.held = {}                           # button -> frames held (>0) or released (<0)
        self.open116 = False                     # (the Genesis bot's shot at an open net: not tried on the SNES)
        # chase (2026-12-15, a trial; the user after SNES Bot 4: "it should use the burst / check button more to win loose
        # pucks it has a good chance at"): the Genesis bot's CHASE116, the burst while a loose puck is over 35 off and
        # the skater already moving at it, every 30 frames (Genesis C: the SNES's A)
        # SNES Bot 9 (2026-12-16, the user: "Keep both SNES changes"): chase and evade on by default; 48 / 96 pairs
        # against SNES Bot 8 showed no goal difference (-0.04 +- 0.21, -0.03 +- 0.16), evade 1.7 fewer pucks lost a game.
        # chase=0,evade=0 is SNES Bot 8
        self.chase116 = bool(chase)
        # evade (2026-12-15, a trial; the user after SNES Bot 4: "no self-preservation ... doesn't avoid oncoming
        # defenders"): bot.py's EVADE119, the carrier steps square to an oncoming checker's line
        self.evade119 = bool(evade)
        # gk (2026-12-12): bot.py's GK112, the bot takes its own goalie against a carrier coming in (manual goalies:
        # X takes him; B, the pass button, gives a skater back). gk_cfg "depth:10+out:100" (snes_bot_vs's options)
        self.gk112 = bool(gk)
        if isinstance(gk_cfg, str):
            gk_cfg = {k: (v == "1" if k == "alone" else float(v)) for k, v in (p.split(":") for p in gk_cfg.split("+"))}
        # side_out / side_mid (2026-12-13, the user: the cross-crease move is stronger still on the SNES): as GENS Bot 114,
        # a carrier within 80 of the goal line and 100 of the middle is a threat at any heading. Against SNES Bot 8
        # without it on manual goalies, 27 pairs: -0.13 +- 0.32 goals a game (60 / 70: -0.14 +- 0.28 in 18): no
        # difference seen; "gk_cfg=side_out:0" is the bot without it
        self.gk_cfg = dict(bot.GK112, take="X", leave="B", **dict({"side_out": 80, "side_mid": 100}, **(gk_cfg or {})))
        # otp (2026-12-13; SNES Bot 8): people's SNES one-timer pass, bot.py's OTPASS on snes_ot_passes.json (492 passes,
        # 0.2 of them scored: the Genesis's 0.4, so "rate" 0.2). otp_cfg "rate:0.25+near:3" (snes_bot_vs's options)
        self.otp_on = bool(otp)
        if isinstance(otp_cfg, str):
            otp_cfg = {k: float(v) for k, v in (p.split(":") for p in otp_cfg.split("+"))}
        self.otp_cfg = dict(bot.OTPASS, file="snes_ot_passes.json", rate=0.2, **(otp_cfg or {}))
        self.lane = lane
        self.sdeke_on = sdeke
        self.cutin_on = cutin
        self.fh_only = forehand
        self.plays_on = plays                 # the play library, chosen by the rollouts' tries (PLAYS)
        self.nn_on = nn                       # people's goals followed frame by frame (NNPLAY)
        if isinstance(nn_cfg, str):                     # "room:15+abort:11" (snes_bot_vs's options)
            nn_cfg = {k: float(v) for k, v in (p.split(":") for p in nn_cfg.split("+"))}
        self.nn_cfg = dict(NNPLAY, **(nn_cfg or {}))
        self.force_tmpl = None                # snes_play_rollout.py: start this play at the next chance, whatever the fit
        self.patient = patient
        self.aim_hold_on, self.aim_hold = aim_hold, None
        self.lane_rng, self.lane_ok = random.Random(4243 + team), False
        self.ot_aim = ot_aim
        self.careful = careful
        self.home = home
        self.safe = safe
        self.keep = tuple(keep)                  # zones ("def", "neu", "att") where a skater with the puck never passes: KEEP
        self.pass_hold_on, self.pass_hold = pass_hold, None
        self.ot_hold = None                      # the one-timer's aim held: {"from": frame of the press, "d": 0-7}
        self.wind = None                         # frames of the lane wind-up so far (None: not winding)

    def defence(self, P, me, owner, s):
        if not self.home or owner is None or owner in self.mine or me is None or P[me]["pos"] == 0:
            return super().defence(P, me, owner, s)
        H, m, c = HOME, P[me], P[owner]
        ny = -s * 268.0                                       # our net's middle
        out_c = 264 - (-s) * c["y"]                           # the carrier's distance out from our goal line
        if out_c > H["zone"] or out_c < 0:
            return super().defence(P, me, owner, s)
        if abs(c["x"]) <= H["slot_x"] and out_c <= H["slot_out"]:
            return super().defence(P, me, owner, s)           # in the slot: at him
        d = math.hypot(c["x"] - m["x"], c["y"] - m["y"])
        if d < H["near"]:
            return super().defence(P, me, owner, s)           # on him: pokes and bursts as before
        dn = lambda q: math.hypot(q["x"], ny - q["y"])
        if dn(m) > dn(c) + H["behind"] and d > H["far"]:
            mates = [k for k in self.mine if k != me and P[k]["pos"] != 0 and dn(P[k]) < dn(c)]
            if mates and self.frame - getattr(self, "home_b", -999) >= H["every"]:
                self.home_b = self.frame
                self.note("home switch", d=round(d))
                return ["B"]
        L = dn(c) or 1
        r = min(H["hold"], max(10.0, L - H["gap"]))
        tx, ty = c["x"] * r / L, ny + (c["y"] - ny) * r / L
        tx = max(-H["slot_x"] + 5, min(H["slot_x"] - 5, tx))
        if self.frame - getattr(self, "home_f", -999) > 120:
            self.note("home", out=round(out_c))
        self.home_f = self.frame
        if math.hypot(tx - m["x"], ty - m["y"]) < H["there"]:
            return []
        return pad(dir_to(tx - m["x"], ty - m["y"]))

    def sdeke(self, P, me, s, g):
        """People's SNES deke played back (SDEKE, snes_deke_templates.json): Genesis buttons (SnesBot.step maps them),
        or None for bot.py's play."""
        D, m = SDEKE, P[me]
        ax, out, vin, vx = s * m["x"], NET_Y - s * m["y"], s * m["vy"], s * m["vx"]
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) for k in self.theirs
                    if P[k]["pos"] not in (0, 0xFF)), default=999)
        if self.phase == "sdeke":
            st = self.sd
            i = st["idx"]
            st["idx"] += 1
            self.t += 1
            if i >= len(st["press"]):
                self.phase, self.t = "carry", 0
                return None
            ta = st["ta"]
            if not st["a"] and D.get("gate") and i >= ta - D["early"]:
                path = st["path"]
                k = min(ta, len(path) - 1)
                rel, trel = st["mir"] * (m["x"] - P[g]["x"]) * s, path[k][1] - path[k][4]
                gdiff = abs(st["mir"] * s * P[g]["x"] - path[k][4])
                if abs(rel - trel) < D["gate"] and gdiff < D["gate_g"]:
                    i = ta                                        # on: the person's press from here
                    st["idx"] = ta + 1
                elif i >= ta + D["late"]:
                    self.note("sdeke no shot", out=round(out), rel=round(rel - trel), gd=round(gdiff))
                    self.phase, self.t = "carry", 0
                    return None
                else:
                    i = min(i, ta - 1)                            # wait: the presses just before the person's A
                    st["idx"] = i + 1 if i < ta - 1 else st["idx"]
            if near < D["abort"] and not st["a"]:
                self.note("sdeke off", near=round(near), out=round(out), t=i)
                self.phase, self.t = "carry", 0
                return None
            side, din, a = st["press"][i]
            dx, dy = s * st["mir"] * side, s * din
            if D.get("track") and "path" in st:
                path, o0, a0 = st["path"], st["o0"], st["a0"]
                j = min(i + D["ahead"], len(path) - 1)
                k = min(i, len(path) - 1)
                # his place and the person's, each from where it began (out, across mirrored to the move)
                here_o, here_a = out - o0, st["mir"] * ax - a0
                want_o, want_a = path[k][0] - path[0][0], path[k][1] - path[0][1]
                if math.hypot(here_a - want_a, here_o - want_o) >= D["track"]:
                    to_o, to_a = path[j][0] - path[0][0] - here_o, path[j][1] - path[0][1] - here_a
                    dx, dy = s * st["mir"] * to_a, -s * to_o     # out shrinking = toward the net = s on the screen
                    st["steered"] = st.get("steered", 0) + 1
            out_ = (pad(dir_to(dx, dy)) if dx or dy else [])
            if a:
                if not st["a"]:
                    st["a"] = True
                    self.note("shot", kind="sdeke", out=round(out), ax=round(ax), t=i, tmpl=st["k"],
                              goff=round(self.goalie_off(P, me, g, s), 1))
                    # note("shot") sets bot.py's "shot" phase, which presses nothing for 15 frames while the puck is on
                    # the stick (bot.py's step): the deke goes on
                    self.phase, self.t = "sdeke", self.t
                out_ = ["C"] + out_
            return out_
        lib = deke_templates("snes_plays.json") if (self.plays_on or self.force_tmpl is not None) else deke_templates()
        mir = (1 if vx >= 0 else -1) if abs(vx) >= 0.2 else (-1 if ax > 0 else 1)
        state = dict(out=out, ax=mir * ax, vx=mir * vx, vin=vin, puck=mir * s * (P[PUCK]["x"] - m["x"]))
        sc = D["scale"]
        fit = lambda t: sum(((state[q] - t[q]) / sc[q]) ** 2 for q in sc) ** 0.5
        if self.force_tmpl is not None:
            if self.phase not in ("carry", "free", "shot"):
                return None
            best = (fit(lib[self.force_tmpl]), self.force_tmpl)
            self.force_tmpl = None
        else:
            lo, hi = PLAYS["out"] if self.plays_on else D["out"]
            if self.phase not in ("carry", "free", "shot") or not (lo <= out <= hi) \
                    or vin < D["vin"] or near < (PLAYS["room"] if self.plays_on else D["room"]):
                return None
            Lx, Ly = 0 - m["x"], s * NET_Y - m["y"]
            L = math.hypot(Lx, Ly) or 1
            for k in self.theirs:
                if P[k]["pos"] in (0, 0xFF):
                    continue
                ko = NET_Y - s * P[k]["y"]
                if ko < out and abs((P[k]["x"] - m["x"]) * Ly - (P[k]["y"] - m["y"]) * Lx) / L < D["lane"]:
                    return None                            # someone between him and the net
            if self.plays_on:
                x = self.play_state(P, me, s, g, mir)
                cands = sorted((fit(t), k) for k, t in enumerate(lib))[:PLAYS["cands"]]
                scored = [(play_chance(k, x), d, k) for d, k in cands]
                scored = [c for c in scored if c[0] is not None]
                if not scored:
                    return None
                p, d, k = max(scored)
                if p < PLAYS["min"]:
                    return None
                best = (d, k)
                self.note("play pick", p=round(p, 2), tmpl=k)
            else:
                best = min((fit(t), k) for k, t in enumerate(lib))
                if best[0] > D["near"]:
                    return None
        t = lib[best[1]]
        self.phase, self.t = "sdeke", 0
        self.sd = {"mir": mir, "press": t["press"], "a": False, "k": best[1], "s": s, "path": t["path"], "o0": out,
                   "a0": mir * ax, "idx": 0, "ta": next((j for j, p in enumerate(t["press"]) if p[2]), len(t["press"]))}
        self.note("sdeke start", out=round(out), ax=round(ax), vx=round(vx, 2), d=round(best[0], 2), tmpl=best[1])
        return self.sdeke(P, me, s, g)

    def nnplay(self, P, me, s, g):
        """People's goals followed frame by frame (NNPLAY): Genesis buttons, or None for the rest of the play."""
        D, m = self.nn_cfg, P[me]
        if g is None:
            return None
        hm = 1 if m["left"] == 1 else -1
        out = NET_Y - s * m["y"]
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) for k in self.theirs
                    if P[k]["pos"] not in (0, 0xFF)), default=999)
        on = self.phase == "nn"
        if on:
            self.t += 1
            if near < D["abort"]:
                self.note("nn off", near=round(near), out=round(out))
                self.phase, self.t = "carry", 0
                return None
        elif self.phase not in ("carry", "free", "shot") or not (D["out"][0] <= out <= D["out"][1]) or near < D["room"] \
                or s * m["vy"] < 0.3:
            return None
        x = (out, hm * s * m["x"], hm * s * m["vx"], s * m["vy"], hm * s * P[g]["x"], hm * s * (P[PUCK]["x"] - m["x"]))
        sc, band, fire, stick, ahead = D["scale"], D["band"], D["fire"], D["stick"], D["ahead"]
        lk, li = self.nn_at if on else (-1, -1)
        # only frames that could still be chosen are measured (the same choice as measuring all of them): within
        # the limit plus "stick" of its own, binned by distance out, each sum given up once past the limit
        lim = (D["drop"] + stick) if on else D["start"]
        lim2 = (lim * 1.0001) ** 2
        reach = min(band, lim * 1.0001 * sc[0])
        x0, x1, x2, x3, x4, x5 = x
        s0, s1, s2, s3, s4, s5 = sc
        bins, T = frame_bins()
        best = (1e9, -1, -1)
        for b in range(int((out - reach) // BIN), int((out + reach) // BIN) + 1):
            for k, i, last, r0, r1, r2, r3, r4, r5 in bins.get(b, ()):
                if abs(r0 - out) > band:
                    continue
                q = ((r4 - x4) / s4) ** 2 + ((r0 - x0) / s0) ** 2
                if q > lim2:
                    continue
                q += ((r1 - x1) / s1) ** 2 + ((r5 - x5) / s5) ** 2
                if q > lim2:
                    continue
                d = (((r0 - x0) / s0) ** 2 + ((r1 - x1) / s1) ** 2 + ((r2 - x2) / s2) ** 2
                     + ((r3 - x3) / s3) ** 2 + ((r4 - x4) / s4) ** 2 + ((r5 - x5) / s5) ** 2) ** 0.5
                if last and d > fire:
                    continue                                   # the A press only from where a person pressed it
                if k == lk and li < i <= li + ahead:
                    d -= stick
                if (d, k, i) < best:
                    best = (d, k, i)
        d, k, i = best
        if k < 0 or d > (D["drop"] if on else D["start"]):
            if on:
                self.note("nn drop", d=round(d, 2) if k >= 0 else None, out=round(out))
                self.phase, self.t = "carry", 0
            return None
        t = play_frames()[k]
        if not on:
            self.note("nn start", out=round(out), ax=round(s * m["x"]), d=round(d, 2), goal=k)
            self.phase, self.t = "nn", 0
        self.nn_at = (k, i)
        side, din = t["fr"][i][6], t["fr"][i][7]
        dx, dy = s * hm * side, s * din
        out_ = pad(dir_to(dx, dy)) if dx or dy else []
        if i == t["ta"]:
            press = [r[6:9] for r in t["fr"][i:]] + t["post"]
            self.note("shot", kind="nn", out=round(out), ax=round(s * m["x"]), d=round(d, 2), goal=k,
                      goff=round(self.goalie_off(P, me, g, s), 1))
            self.sd = {"mir": hm, "press": press, "a": True, "k": k, "s": s, "idx": 1, "ta": 0}
            self.phase, self.t = "sdeke", 0             # step() plays the goal's presses to their end
            return ["C"] + out_
        return out_

    def play_state(self, P, me, s, g, mir):
        """The moment as the rollouts keep it: out, across, speed across and in (mirrored to his motion), the goalie
        across, and his hand in that frame (1 = a left-hander moving to his right)."""
        m = P[me]
        return [NET_Y - s * m["y"], mir * s * m["x"], mir * s * m["vx"], s * m["vy"],
                mir * s * P[g]["x"] if g is not None else 0.0, float((m["left"] == 1) == (mir == 1))]

    def offence(self, P, me, s, g):
        was = self.phase
        out_ = self._offence(P, me, s, g)
        if self.patient and self.phase == "wrist" and was != "wrist" and getattr(self, "cross_aim", None) is None:
            m = P[me]
            if NET_Y - s * m["y"] > PATIENT["close"] and self.goalie_off(P, me, g, s) < PATIENT["square"]:
                if self.frame % 20 == 0:
                    self.note("patient", out=round(NET_Y - s * m["y"]))
                self.phase, self.t = "carry", 0
                return pad(0 if s > 0 else 4)
        return out_

    def cutin(self, P, me, s, g):
        """The cut-in (CUTIN): Genesis buttons, or None for the rest of the play."""
        D, m = CUTIN, P[me]
        ax, out, vin = s * m["x"], NET_Y - s * m["y"], s * m["vy"]
        side = 1 if ax > 0 else -1                      # the wing he is on (attacker's frame, his right +)
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) for k in self.theirs
                    if P[k]["pos"] not in (0, 0xFF)), default=999)
        go = lambda across, inn: pad(dir_to(s * across, s * inn))
        if self.phase == "cutin":
            st = self.ci
            st["t"] += 1
            self.t += 1
            side = st["side"]
            if st["stage"] != "shot" and near < D["abort"]:
                self.note("cutin off", near=round(near), out=round(out), stage=st["stage"])
                self.phase, self.t = "carry", 0
                return None
            if st["stage"] == "cut":
                if out <= D["turn"] or abs(ax) <= max(D["turn_ax"], D["keep_ax"] * st["ax0"]) or st["t"] >= D["cut_max"]:
                    st["stage"], st["t"] = "in", 0
                else:
                    return go(-side, 0)
            if st["stage"] == "in":
                if out <= D["shoot"] or st["t"] >= D["in"]:
                    if out > D["shoot"] + 8 or out < D["min_out"] or abs(ax) < D["min_ax"] or abs(ax) > D["max_ax"] or side * ax < 0 \
                            or backhand(m, s * NET_Y):
                        self.note("cutin no shot", out=round(out), ax=round(ax))
                        self.phase, self.t = "carry", 0
                        return None
                    st["stage"], st["t"] = "shot", 0
                    self.note("shot", kind="cutin", out=round(out), ax=round(ax), goff=round(self.goalie_off(P, me, g, s), 1))
                    self.phase, self.t = "cutin", 0     # note("shot") sets bot.py's "shot" phase, which presses nothing
                else:
                    return go(side * st["same"] if st["t"] >= D["in_up"] else 0, 1)
            if st["t"] < D["a"]:
                return ["C"] + go(side * st["same"], 1)
            if st["t"] < D["a"] + D["hold"]:
                return go(side * st["same"], 1)
            self.phase, self.t = "carry", 0
            return None
        if self.phase not in ("carry", "free"):
            return None
        same = int((m["left"] == 1) == (side == -1))    # on his own wing (a left-hander on the left): he turns back up and
                                                        # out, the net on his forehand; off it he shoots facing straight up
        if not (D["out"][0] <= out <= D["out"][1] and D["ax"][0] <= abs(ax) <= D["ax"][1]) or vin < D["vin"] or near < D["room"]:
            return None
        tx, ty = s * side * D["spot"][0], s * (NET_Y - D["spot"][1])       # where he lets go
        Lx, Ly = tx - m["x"], ty - m["y"]
        L = math.hypot(Lx, Ly) or 1
        for k in self.theirs:
            if P[k]["pos"] in (0, 0xFF):
                continue
            along = ((P[k]["x"] - m["x"]) * Lx + (P[k]["y"] - m["y"]) * Ly) / L
            if -10 < along < L + 20 and abs((P[k]["x"] - m["x"]) * Ly - (P[k]["y"] - m["y"]) * Lx) / L < D["lane"]:
                return None
        self.phase, self.t = "cutin", 0
        self.ci = {"side": side, "stage": "cut", "t": 0, "s": s, "ax0": abs(ax), "same": same}
        self.note("cutin start", out=round(out), ax=round(ax))
        return go(-side, 0)

    def _offence(self, P, me, s, g):
        if self.cutin_on:
            out = self.cutin(P, me, s, g)
            if out is not None:
                return out
        if self.phase == "cutin":
            self.phase, self.t = "carry", 0
        if self.otp_on:                          # before the imitation, as on the Genesis (bot.py 108)
            out = self.otpass(P, me, s, g)
            if out is not None:
                return out
        if self.nn_on:
            out = self.nnplay(P, me, s, g)
            if out is not None:
                return out
        if self.phase == "nn":
            self.phase, self.t = "carry", 0
        if self.sdeke_on:
            out = self.sdeke(P, me, s, g)
            if out is not None:
                return out
        if self.lane:
            out = self.lane_shot(P, me, s)
            if out is not None:
                return out
        return super().offence(P, me, s, g)

    def lane_shot(self, P, me, s):
        m = P[me]
        lx, at = -s * LANE["x"], LANE["at"][s]
        ay, fwd, side = s * m["y"], s * m["vy"], m["vx"]
        near = min((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]) for k in self.theirs if P[k]["pos"] not in (0, 0xFF)), default=999)
        aim = 6 if s > 0 else 2
        ahead = 0 if s > 0 else 4                  # the d-pad straight at the net
        if self.phase == "lane":
            self.t += 1
            if self.wind is not None:
                self.wind += 1
                return ["C"] + pad(aim)            # held to the end: frame 4 of the wind-up shoots
            off = m["x"] - lx
            lined = abs(off) < LANE["line"] and abs(side) < LANE["vx"] and fwd > 0.3
            if near < LANE["close"] or self.t > LANE["give"] or ay > at - 4 or (self.v92 and self.alone92(P, me, s, s * m["x"], ay)):
                self.note("lane off", t=self.t, near=round(near), ay=round(ay), off=round(off), vx=round(side, 2))
                self.phase, self.t = "carry", 0
                return None
            if lined and ay + LANE["glide"] * fwd >= at:
                self.wind = 0
                self.note("lane shot", x=round(m["x"]), ay=round(ay), fwd=round(fwd, 2), vx=round(side, 2), near=round(near), t=self.t)
                return ["C"] + pad(aim)
            want = max(-LANE["cross"], min(LANE["cross"], -off / LANE["tau"]))     # the sideways speed for the line
            if abs(side - want) < LANE["band"]:
                return pad(ahead)
            right = side < want                     # push toward +x (screen right) or -x
            return pad((ahead + (1 if right == (s > 0) else -1)) % 8)
        new = self.frame - getattr(self, "lane_seen", -99) > 1         # a new possession: roll for it once
        self.lane_seen = self.frame
        if new:
            self.lane_ok = self.lane_rng.random() < LANE["chance"] and m["shp"] >= LANE["shp"]
        if not self.lane_ok:
            return None
        if self.phase in ("carry", "free", "shot") and LANE["start"] < ay < at - 50 and near > LANE["near"] \
                and abs(m["x"] - lx) < LANE["reach"] * (at - ay) \
                and not getattr(self, "bk92", False):
            self.phase, self.t, self.wind = "lane", 0, None
            self.note("lane start", x=round(m["x"]), ay=round(ay), near=round(near))
            return pad(ahead)
        return None

    def receiver(self, P, me, d):
        """The teammate the SNES gives a pass along screen direction d (0-7) to (SNES_MECHANICS 6.1), or None."""
        m, best = P[me], None
        for k in self.mine:
            if k == me or P[k]["pos"] in (0, 0xFF):
                continue
            dx, dy = P[k]["x"] - m["x"], P[k]["y"] - m["y"]
            step = (dir_to(dx, dy) - d) % 8
            if step not in (0, 1, 7):
                continue
            sc = (dx * dx + dy * dy) / 4 + (4096 if step else 0)
            if best is None or sc < best[0]:
                best = (sc, k)
        return best[1] if best else None

    def open_for(self, P, me, k):
        """Is teammate k open: nobody within SAFE "room" of him, nobody within "lane" of the line to him."""
        m, q = P[me], P[k]
        dx, dy = q["x"] - m["x"], q["y"] - m["y"]
        L2 = dx * dx + dy * dy or 1
        for o in self.theirs:
            a = P[o]
            if a["pos"] in (0, 0xFF):
                continue
            if math.hypot(a["x"] - q["x"], a["y"] - q["y"]) < SAFE["room"]:
                return False
            u = max(0.0, min(1.0, ((a["x"] - m["x"]) * dx + (a["y"] - m["y"]) * dy) / L2))
            if math.hypot(a["x"] - (m["x"] + u * dx), a["y"] - (m["y"] + u * dy)) < SAFE["lane"]:
                return False
        return True

    def goalie_pass(self, P, me):
        to = getattr(self, "goalie_to", None)         # snes_rollout.py: the pass forced to the teammate at position "to"
        if to is not None:
            k = next((k for k in self.mine if k != me and P[k]["pos"] == to), None)
            if k is None or self.t < 10 or self.t % 16 >= 3:
                return []
            return ["B"] + pad(dir_to(P[k]["x"] - P[me]["x"], P[k]["y"] - P[me]["y"]))
        if self.safe in (True, "goalie"):             # safe "goalie" / "skater": one half only (snes_rollout.py)
            m = P[me]
            ok = []
            for k in self.mine:
                if k == me or P[k]["pos"] in (0, 0xFF):
                    continue
                d = dir_to(P[k]["x"] - m["x"], P[k]["y"] - m["y"])
                if self.receiver(P, me, d) == k and self.open_for(P, me, k):
                    ok.append((math.hypot(P[k]["x"] - m["x"], P[k]["y"] - m["y"]), k, d))
            if ok and self.t >= 10:
                L, k, d = min(ok)
                if self.t % 16 < 3:
                    if self.t % 16 == 0:
                        self.note("safe goalie pass", to=k, L=round(L))
                    return ["B"] + pad(d)
                return []
            if self.t < SAFE["goalie_wait"]:
                return []
        return self.goalie_pass_careful(P, me)

    def goalie_pass_careful(self, P, me):
        """careful: bot.py's goalie pass, but no pass with every lane covered (63 then passed to the most open
        teammate) until CAREFUL "hold" frames have gone by."""
        out = super().goalie_pass(P, me)
        if self.careful and "B" in out and self.t < CAREFUL["hold"] and self.lane_mate(P, me) is None:
            if self.t % 60 == 0:
                self.note("goalie hold", t=self.t)
            return []
        return out

    def keep_off(self, want):
        """careful: the d-pad turned round their goalie in his crease when our skater is within "keep" of him."""
        P = self._P
        me = next((k for k in self.mine if P[k]["flags"] & 8), None)
        g = next((k for k in self.theirs if P[k]["pos"] == 0), None)
        if me is None or g is None or P[me]["pos"] == 0:
            return want
        q, m = P[g], P[me]
        if not (abs(q["x"]) <= CAREFUL["crease_x"] and CAREFUL["crease_y"][0] <= abs(q["y"]) <= CAREFUL["crease_y"][1]):
            return want
        dx, dy = q["x"] - m["x"], q["y"] - m["y"]
        pk = P[bot.PUCK]
        covered = self._owner == g or (self._owner is None and
                                        (pk["x"] - q["x"]) ** 2 + (pk["y"] - q["y"]) ** 2 < CAREFUL["near_puck"] ** 2)
        if covered and dx * dx + dy * dy < CAREFUL["covered"] ** 2 and self._owner != me:
            # 2026-12-10 trace: 7 of 9 interference calls came as the goalie covered the bot's shot and its skater
            # skated on at the puck (50 units to 16 in 30 frames), pressing A: off him, no shot or check
            if self.frame % 30 == 0:
                self.note("keep off", d=round((dx * dx + dy * dy) ** 0.5), covered=True)
            return set(pad(dir_to(-dx, -dy)))
        if dx * dx + dy * dy >= CAREFUL["keep"] ** 2:
            return want
        vx = sum(VEC[b][0] for b in want if b in VEC)
        vy = sum(VEC[b][1] for b in want if b in VEC)
        if not vx and not vy:
            vx, vy = m["vx"], m["vy"]                # gliding: his own motion
        if vx * dx + vy * dy <= 0:
            return want                              # not toward him
        t1, t2 = (-dy, dx), (dy, -dx)                # round him, the side nearer the way he was going
        tx, ty = t1 if t1[0] * vx + t1[1] * vy >= t2[0] * vx + t2[1] * vy else t2
        if self.frame % 30 == 0:
            self.note("keep off", d=round((dx * dx + dy * dy) ** 0.5))
        return {b for b in want if b not in DIRS} | set(pad(dir_to(tx - 0.3 * dx, ty - 0.3 * dy)))

    def penshot(self, e, P):
        """A penalty shot under way: the SNES's penshotlive ($1E9D). bot.py's PENSHOT: with manual goalies the pad is
        given the goalie, and the bot played him as a skater (Right and Down held, 62 from his net: 8 goals in 8;
        a pad never pressed 2 in 8): he is kept on the line from the net's middle to the puck instead. Shooting,
        SNES Bot 6 scored 5 of 16, SNES Bot 5 none, the computer's shooter 6 of 13: nothing changed there."""
        try:
            return bool(e.w(0x1E9D))
        except (KeyError, AttributeError, IndexError):
            return False

    def read(self, e):
        P, owner = snes_view.read(e)
        self._P, self._owner = P, owner
        return P, owner

    def aim_one_timer(self, want, pressed, e):
        """The d-pad in `want` replaced by the one-timer's aim from the press (`pressed`: bot.py has just set the
        one-timer's C) until the strike (tmOneTimers rises; bot.py's own strike test never fires on the SNES), a
        skater has the puck, or OT_HOLD frames."""
        ots = e.w(TMOT + (2 if self.mine[0] else 0))
        if pressed:
            vx = self._P[bot.PUCK]["vx"]
            self.ot_hold = None
            if abs(vx) > OT_VX:
                self.ot_hold = {"from": self.frame, "d": dir_to(vx, 0), "ots": ots}
                self.note("ot aim", d=self.ot_hold["d"], vx=round(vx, 2))
        h = self.ot_hold
        if h is None:
            return want
        if ots != h["ots"] and "struck" not in h:
            h["struck"] = self.frame                 # held through the strike frame and one more
        if self.frame - h["from"] > OT_HOLD or self.frame > h.get("struck", 1e9) + 1 or self._owner is not None:
            self.ot_hold = None
            return want
        return {b for b in want if b not in DIRS} | set(pad(h["d"]))

    def step(self, e):
        if self.phase == "sdeke":
            P, owner = self.read(e)
            me = next((k for k in self.mine if P[k]["flags"] & 8), None)
            if self.sd["a"]:
                # A is down: the wind-up makes the puck loose at once on the SNES (puckc cleared), so bot.py would see
                # the puck gone and press nothing (every deke form before 2026-12-10's playback let go of A after 3
                # frames and of the d-pad: people hold A 6-10 and the d-pad across through the wind-up). The template
                # is played to its end here, past bot.py
                self.frame += 1
                i = self.sd["idx"]
                self.sd["idx"] += 1
                self.t += 1
                if i < len(self.sd["press"]):
                    s = self.sd["s"]
                    side, din, a = self.sd["press"][i]
                    dx, dy = s * self.sd["mir"] * side, s * din
                    want = set(pad(dir_to(dx, dy)) if dx or dy else []) | ({"A"} if a else set())
                    return [b for b in want]
                self.phase, self.t = "shot", 15
            elif owner != me or me is None:                  # the puck lost before A
                self.note("sdeke lost", t=self.t)
                self.phase, self.t = "free", 0
        if self.phase == "nn":
            P, owner = self.read(e)
            me = next((k for k in self.mine if P[k]["flags"] & 8), None)
            if owner != me or me is None:
                self.note("nn lost", t=self.t)
                self.phase, self.t = "free", 0
        if self.phase == "cutin":
            st = self.ci
            if st["stage"] == "shot":                        # A is down and the puck loose: played to its end here
                self.frame += 1
                st["t"] += 1
                if st["t"] < CUTIN["a"] + CUTIN["hold"]:
                    d = pad(dir_to(st["s"] * st["side"] * st["same"], st["s"]))
                    return list(set(d) | ({"A"} if st["t"] < CUTIN["a"] else set()))
                self.phase, self.t = "shot", 15
            else:
                P, owner = self.read(e)
                me = next((k for k in self.mine if P[k]["flags"] & 8), None)
                if owner != me or me is None:
                    self.note("cutin lost", stage=st["stage"])
                    self.phase, self.t = "free", 0
        if self.phase == "lane":
            P, owner = snes_view.read(e)
            me = next((k for k in self.mine if P[k]["flags"] & 8), None)
            if owner != me or me is None:                    # the shot has left (or the puck was lost)
                if self.wind is not None:
                    self.note("shot", kind="lane", wind=self.wind)
                else:
                    self.note("lane lost", t=self.t)
                    self.phase, self.t = "free", 0
                self.wind = None
        before = getattr(self, "c_left", 0)
        logged = len(self.log)
        want = {GEN_TO_SNES.get(b, b) for b in bot.Bot.step(self, _Score(e))}
        if self.ot_aim:
            want = self.aim_one_timer(want, getattr(self, "c_left", 0) == 3 and before != 3, e)
        if self.careful:
            want = self.keep_off(want)
        if self.safe in (True, "skater") and "B" in want and self.held.get("B", -9) <= 0:
            P_, owner_ = self.read(e)
            me_ = next((k for k in self.mine if P_[k]["flags"] & 8), None)
            if me_ is not None and owner_ == me_ and P_[me_]["pos"] != 0:
                g_ = next((k for k in self.mine if P_[k]["pos"] == 0), None)
                ours = 1 if g_ is not None and P_[g_]["y"] > 0 else -1          # the end of our net
                if ours * P_[me_]["y"] > SAFE["zone"]:
                    dirs = [b for b in want if b in DIRS]
                    d = next((i for i in range(8) if sorted(pad(i)) == sorted(dirs)), None)
                    k = self.receiver(P_, me_, d) if d is not None else None
                    if k is None or not self.open_for(P_, me_, k):
                        want = want - {"B"}
                        if self.frame - getattr(self, "safe_f", -999) > 30:
                            self.note("safe keep", to=k)
                        self.safe_f = self.frame
        if self.fh_only and "A" in want and self.held.get("A", -9) <= 0:
            P_, owner_ = self.read(e)
            me_ = next((k for k in self.mine if P_[k]["flags"] & 8), None)
            g_ = next((k for k in self.theirs if P_[k]["pos"] == 0), None)
            if me_ is not None and owner_ == me_ and P_[me_]["pos"] != 0 and g_ is not None:
                m_ = P_[me_]
                ny_ = NET_Y if P_[g_]["y"] > 0 else -NET_Y
                if abs(ny_ - m_["y"]) > FOREHAND["close"] and backhand(m_, ny_):
                    want = want - {"A"}
                    if self.frame - getattr(self, "fh_f", -999) > 30:
                        self.note("no backhand", out=round(abs(ny_ - m_["y"])), ax=round(m_["x"]))
                    self.fh_f = self.frame
        if self.keep and "B" in want:
            P_, owner_ = self.read(e)
            me_ = next((k for k in self.mine if P_[k]["flags"] & 8), None)
            if me_ is not None and owner_ == me_ and P_[me_]["pos"] != 0:
                g_ = next((k for k in self.mine if P_[k]["pos"] == 0), None)
                y_ = (1 if g_ is not None and P_[g_]["y"] > 0 else -1) * P_[me_]["y"]
                if ("def" if y_ > SAFE["zone"] else "att" if y_ < -SAFE["zone"] else "neu") in self.keep:
                    want = want - {"B"}
        out = [b for b in want if b in DIRS]     # the d-pad as asked (held on, opposite directions would clash)
        for b in (set(self.held) | want) - DIRS:
            n = self.held.get(b, -MIN_HOLD)
            on = (b in want and (n > 0 or n <= -MIN_HOLD)) or (0 < n < MIN_HOLD)
            self.held[b] = (n + 1 if n > 0 else 1) if on else (n - 1 if n < 0 else -1)
            if on:
                out.append(b)
        for x in self.log[logged:]:              # the d-pad held as each shot leaves or a one-timer strikes (NOSE4Web's
            if x["ev"] in ("shot", "strike"):    # Up / Down study: the aim at each shot by end)
                x["pad"] = "+".join(sorted(b for b in out if b in DIRS)) or "-"
                if self.aim_hold_on and x["ev"] == "shot" and x.get("kind") in AIM_HOLD["kinds"]:
                    self.aim_hold = {"until": self.frame + AIM_HOLD["frames"], "dirs": [b for b in out if b in DIRS]}
        if self.pass_hold_on:
            ph = self.pass_hold
            if ph is None and self.held.get("B") == 1 and getattr(self, "had_puck", False):
                dirs = [b for b in out if b in DIRS]
                if dirs:
                    self.pass_hold = ph = {"until": self.frame + PASS_HOLD["frames"], "dirs": dirs}
            if ph is not None:
                if self.frame > ph["until"]:
                    self.pass_hold = None
                else:
                    out = [b for b in out if b not in DIRS] + ph["dirs"]
            P_, owner_ = self.read(e)
            self.had_puck = owner_ is not None and owner_ in self.mine and bool(P_[owner_]["flags"] & 8)
        h = getattr(self, "aim_hold", None)
        if h is not None:
            if self.frame > h["until"]:
                self.aim_hold = None
            else:
                out = [b for b in out if b not in DIRS] + h["dirs"]
        return out
