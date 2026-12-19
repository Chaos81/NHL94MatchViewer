# The scripted bot: development plan

The scripted Genesis bot (`analysis/scoring_map/bot.py`; its history and findings in [STUDY_NOTES](STUDY_NOTES.md)
"A scripted bot") plays the user's scoring moves in whole games against the computer in the headless harness. This is
the plan for taking it further (2026-10-31).

## The user's choices (2026-10-31)

- **The strongest possible bot first.** Its difficulty can be dialled back later.
- **The recorded games may be used,** as a bank of real situations to test the bot in (positions only; they stay in
  the work folder, out of the repo).
- **No installs for pressing buttons in RetroArch yet** (no virtual-pad driver). The bot only ever reads RetroArch's
  memory, and never plays in league or netplay games.
- Big runs in about one-hour chunks, each approved; gentle mode.

## What twelve versions taught

1. **A move that works standing can fail in play.** The EA Special scored 23-29 of 32 from its line in the standing
   check and 18% of tries in games; the right-hander's deke on the right side 12 of 12 standing, about one goal from
   43 tries in games. Defenders, speed and lost pucks decide what happens in play.
2. **Twenty games can't separate versions.** Goals a game vary by about 2.4 from game to game, so a 20-game mean is
   good to about +-0.5 (versions 9, 11 and 12: 6.15, 6.20, 6.00 are the same).

## Phases

1. **Measure better.** A bank of real situations from the recorded games (`bot_situations.py`: every carried zone
   entry, all 12 skaters and the puck), placed in the harness and played on by the bot (`bot_scenario.py`), every
   version from the same situations with the same seed, compared pair by pair (`bot_scen_report.py`). More kinds of
   situation (a carrier under pressure in the middle, a loose puck by the net, a breakout). Whole games only to
   confirm, 60 or more a version.
2. **Rebuild the bot's structure.** Perception (puck, zone, threats, where each skater will be a few frames on, open
   lanes); the plays (deke, EA Special, one-timer pass, wrist shot, slapshot, carry on, relief pass, dump), each saying
   when it can be made; controllers (the velocity controller from the EA work, path following, the frame-timed move
   scripts); switchable features in place of version numbers.
3. **Offence by value.** Choose among the plays by an estimated value fitted from the situation bank (the defenders'
   distances, the carrier's speed, hand and side, the goalie's position): the scripts decide how, the fit decides
   when. Then the leaks: pucks lost carrying (about 420 in 20 games), one-timer set-ups, the EA Special's bottom-net
   turn.
4. **Defence and goaltending.** Position (goal-side, the gap at the blue line), the B button's switches and pokes,
   checking with the weight bug in mind, the goalie in manual-goalie games; DEFENCE_PLAN and the coach report's
   measures that go with winning.
5. **Harder opponents.** Other teams, the league ROM's ratings and settings (penalties, line changes, period length),
   the bot against itself on both pads; a fixed benchmark set.
6. **Learn from people.** The helper records button presses: the moves strong players use and how often each works,
   into the bot's plays; its choices against people's (the coach report's decision measures).
7. **RetroArch.** Read memory with the helper's reader; press buttons by keystrokes to RetroArch's window (no
   install). First measure in the harness how much 1-2 frames of input delay costs each move (the helper isn't
   frame-locked) and make the moves robust to it. Offline only.
8. **SNES** later, the same structure on the Snes9x harness. The user, 2026-12-09: the retail ROM first; Genesis
   work comes first. The plan: (a) what good SNES players do, from the recorded games and the deke study, as a brief
   for the user (dekes the main move, one-timers not auto-aimed, the Y flip); (b) a SNES reader giving bot.py the same
   per-frame picture (objects as word arrays, the carrier $0AD9, person bit $0008), checking first how often the SNES
   logic updates against the Genesis (every timing is in frames); (c) a button table per system, the decisions naming
   actions; (d) snes_bot_run.py / snes_bot_record.py, judged by xg_snes and the people's-game tools; (e) versions as
   on the Genesis: basics, the deke, one-timers and slapshots, the flip; (f) the web page: EmulatorJS's Snes9x core
   chosen from the ROM, work RAM found from Snes9x's map, the SNES pad-to-team words ($19D4, c1playernum) for Home or
   Away, retail-layout ROMs first (SA-1 / 2 MB later).
   First look (2026-12-09, `analysis/scoring_map/snes_rom_probe.py ROM OUT`: power-on to play with the game's default
   setup, then 480 frames): the SNES game step covers a varying number of frames (timestep $0ADB), set by how much
   work a step takes: retail 2 in 380 frames, 3 in 87, 1 in 13 (about 25 steps a second); the short-sided builds
   mostly 1 (pond_hockey_nhl94_1min 370 of 480, NHL94-2on2-xstioph-fix2 392). So the SNES bot must count time in game
   steps (the sum of timesteps), decide once a step, and be tuned on retail: short-sided timings don't carry over.
   pond_hockey_nhl94_1min plays three skaters and a goalie a side (positions 5 / 3 / 4 / 0), the 2-on-2 build two
   skaters and a goalie (3 / 4 / 0); both keep retail's object slots (0-5 Home, 6-11 Away, unused slots position
   $FFFF). The default setup puts pad 1 on Home (cont1team $1C84 = 1), pad 2 on no team.
   NOSE4Web's notes for it (2026-12-09): addresses move between builds (32-team builds shift RAM by HomeTeam - $1C98:
   nhl94_2026.sfc $7C98; SA-1 builds move low RAM to BW-RAM): find them from the ROM's code (snes_code_find.py), don't
   fix them; SA-1 builds run 60 steps a second, so check frame-timed moves (the one-timer's lead) on both; retail's
   shot / one-timer that sometimes never fires (unfixed on many league ROMs): log the build with every game; the SA-1
   computer goalie ignoring pucks moving right (without NOSE4Web's fix): a bot tuned there learns that side, so tune
   on retail; more contact on SA-1 builds (falls, checks) changes how carries end; report results by end (Up / Down)
   from the start; the Y flip, the goalie button and multitap pads are SNES-only; the bodycheck counts $168E / $16C2
   are overwritten past 20 penalties a game. NOSE4Web offers trial ROMs with and without a fix (one-timer, goalie,
   collision) for paired runs on the same seeds; agreed: once the SNES bot plays full games, ask NOSE4Web for the
   retail pair with and without the one-timer fix.
   The button table (2026-12-09, from the SNES disassembly: doinput, ShotMode, passmode, asspassrec, Gameloop).
   Pads: PadRaw1 $0776 (+2 a pad) held, padnew1 $0AB8 new presses, padchange $0AAE changes; masks B $8000, Y $4000,
   Select $2000, Start $1000, A $0080, X $0040, L $0020, R $0010. Gameloop reads the pads once a game step and doinput
   runs once a step per pad (padinputdone), so a press or a release shorter than a step can be missed: hold every
   press, and every release, across at least one step boundary (watch the step, not frames).
   - With the puck: **B** sets pass mode, aimed where he faces (setpassmode); in pass mode a pad direction passes at
     once that way, or letting B go passes (passmode). **A** starts the shot (SetShotMode: aimed at the goal); during
     the wind-up the pad direction is the aim (passdir) and the power (passspeed, from $F) grows by the timestep each
     step until animation frame 4; letting A go swings through at once; the shot leaves at frame 6 either way
     (ShotMode). **Y** the dump-in / flip (assignment $14). A goalie with the puck: the goalie controls.
   - Without the puck: **A** a burst (the check: speed along his facing, $CC energy with line changes on). **B**
     changes to the skater nearest the puck (distance plus a facing penalty) or, already him, a sweep check (findpc,
     Sweepcheck). **Y** hooks or holds the nearest opponent in front (Holdplayer). **X** takes the goalie (manual
     goalies). **L / R** take the left / right defenceman. **Select** opens the line change box (clock running).
   - One-timer: while a pass goes to a computer teammate, **A** from the passer's pad moves the pad to the receiver
     and asks for a one-timer (onetimerreq); a receiver with a pad asks with A as the puck comes and cancels with B
     (asspassrec). With no pad on the team, computer receivers one-time at random (half) in the attacking zone.
   - Faceoff: the pad direction is the draw's direction (fodir), **B** starts the draw (faceoffinput). Start pauses.
   So against the Genesis: B and A swap (pass B, shoot A; the check is A's burst), the shot is aimed by the pad through
   the wind-up and powered by holding A (Genesis: C's hold), and the one-timer is A while the pass is moving.
   Played on the retail ROM (2026-12-09, `analysis/scoring_map/snes_press_check.py OUT`: pad 1's centre with the puck,
   one wing placed, the rest parked, each trial the same moment with only the presses changed; STUDY_NOTES): the
   game step is 1 or 2 frames in this play (60 frames: 41 of 1, 19 of 2), and a 1-frame press on the second frame of
   a 2-frame step is never seen, so the bot holds each press 2+ frames (3 in busy play, steps up to 3). Carrying: a
   direction held keeps the puck and turns him (45 degrees in about 8 frames). B passes to a wing about 45 degrees off
   his facing, leading him (B with a direction: the puck leaves 1-3 frames after the press; B alone: on the release);
   with no teammate that way it goes straight along the facing. A: the puck leaves 2 frames after A is let go, harder
   the longer it was held (shot speed 17 at 1-2 frames, 23 at 8, 31 at 16, 37 from 24: the wind-up's frame 4 sends it
   by itself 27 frames after the press). One-timer across the slot (130 out): A 2-18 frames after the pass leaves gives
   a one-timer as the puck arrives (22 frames after it left); A on the frame it leaves, or within about 4 frames of its
   arrival, gives none (the wing takes it, and a later A is a plain shot).
   First SNES bot (2026-12-09, `snes_bot.py` / `snes_bot_run.py`): bot.py's version 99 unchanged on snes_view's dicts,
   the buttons mapped and held 3+ frames; 12 retail games against the computer: +1.42 +- 0.61 goals a game over the
   computer's own play on the same seeds (STUDY_NOTES); 112 games overnight: **+1.27 +- 0.18**, goals against level
   with the computer's. Its own SNES play, the lane slapshot lined up and skated straight in (`lane=True`), was no
   better (-0.09 +- 0.21 goals for, +0.18 +- 0.16 against, paired with the port: its lane goals came at the cost of
   breakaway dekes), so the SNES bot is the plain port. Next: the SNES bot in the web page (keep the Genesis parts
   grouped), and NOSE4Web's retail pair with and without the one-timer fix.

Along the way: GIFs of each new play, and each guide tip checked in play.

## Status

- Phase 1 started 2026-10-31: 472 carried zone entries from 16 recorded Genesis games (the 2v2 games have none).
  The carrier is given pad 1 through `c1playernum` ($C320, found by watching it follow the controlled record) and his
  pflags joystick bit. Played on for 15 game seconds (6 s real) against the computer from a live-play state (MTL v LA, so the recorded
  players' ratings aren't carried over), the first run (`scen1`): versions 11, 6, 9 and 12 scored 10.0%, 10.2%, 10.0%,
  10.6% (+-1.4) of the entries; 46% lost to a skater, 22% held by the goalie, 22% nothing within 15 game s. Versions 6, 9
  and 11 differ in one situation of 472 (their changes seldom come up in an entry's first 15 game seconds); 12 against 11:
  13 scored where 11 didn't, 10 the other way (+0.6 points +-1.0). **The people in those games, from the same entries
  against people defending: 15.5% scored within 15 game s, 34% got a shot on goal.** The bot is well short of the league's
  players from the same spots, and against a softer defence.
- **How the people scored from the same entries** (the match files' shots within 15 game s): goals came fast (half within
  4.75 game s of the blue line). Wrist shots 30 goals from 136, nearly all from the middle of the slot (within 30 of the
  middle: 40-80 units out 15 of 40, inside 40 out 10 of 22; many of them likely dekes, which the converter calls wrist
  shots); one-timers 27 of 73 (37%), from the middle 40-120 out 17 of 35, and set up mostly by a sideways pass (17 of 37).
- **Version 13: the one-timer as people play it** (the pass from 100 up the ice, to a receiver within 100 of the goal
  line and 70 of the middle, moving 39-110 across; 11 otherwise). From the 472 entries (`scen2`): one-timers struck 83
  times (version 11: 52), goals 50 against 47 (+0.6 points +-1.3: no difference). The bot's strikes scored 15 of 81
  situations (18%), people's 37%. The strikes logged (`scen3`, position, the goalie's, the puck's speed): the passes
  came mostly from the high slot and the points (70-130 out) to a receiver 50-100 out, the puck at 3.5-4.6 a frame
  and 10-25 frames on its way, and at the strike the goalie was set in the middle of his net nearly every time. The
  guide's finding is that a one-timer scores when the goalie is still sliding (a quick pass across); the bot's long,
  slow passes let him set. Next: quicker passes across from lower down (the carrier low on one side, the receiver
  across), and the close-in plays from the guide (the cross-crease, the slapshot wind-up that drops the goalie).
- **The one-timer from people's own passes** (situation kind "pass": every one-timer in the recorded Genesis games, 117,
  placed 2 samples before its pass with the passer holding the puck; the bot makes the pass with B toward the same
  receiver, then its one-timer). A puck placed in flight doesn't work: the game starts a one-timer only for a pass it
  made itself (`passReceiverPlayerNum`, the intended receiver; C pressed on the passer's pad while the receiver isn't
  the pad's skater, logic94 `doinput`, assignment $23 `assonetimer`), so the first try struck 9 of 117. Made by the
  bot: struck 85 of 117, scored 30 (25.6%); the people scored 45 (38%). Per strike the bot's 35% is about the people's
  38% (and against the computer goalie their one-timers scored 45 of 127, 35%). C 14, 24 or 40 frames before the puck
  arrives: 30, 30, 29 goals; 4 frames: 12 (too late). **So the strike is fine; the bot's 18% from entries is its
  set-ups** (where and when it passes), plus the 32 of people's passes that the bot's B didn't turn into a strike.
- **Versions 14-15: the one-timer pass by people's numbers, no gain.** In people's 117 one-timer passes, passes 130+
  long scored 7 of 36 (shorter 38 of 81); passers stayed within 120 of the goal line. Version 14 (13 with those limits
  and no defender within 20 of the receiver): 49 goals from the 472 entries against version 11's 47 (+0.4 +-1.1).
  Strikes from people's passes against the bot's own: the receiver nearer the middle (median 27 off it against 39)
  and the goalie drawn farther over (median 9 against 5); who struck was the same (mostly the centre, each scoring less
  from the bot's own passes). Version 15 (14 passing only to a receiver within 40 of the middle with the goalie drawn
  4+ toward the passer): 50 (+0.6 +-1.1). The one-timer is too small a part of the bot's play to move its 10%.
- **Where the gap to people is.** From the same entries people lost the puck *more* often (59% touched by an opponent
  skater within 15 game s, 16% held by the goalie; any touch counts there, 20 frames for the bot) and scored no sooner (the
  bot's goals a median 5.5 game s after the entry, people's 4.75). People got a shot on goal from 34% of the entries and
  scored 15.5%; the bot shot about as often (224 shots on goal from 472) but scored 10%. **The gap is the bot's shots**:
  its slapshots (125 in the run, about none in) and its wrist shots from the sides (7%), against people's wrist shots
  from the middle of the slot and one-timers. Next: no slapshot under pressure, the close-in wrist shot only from the
  middle (cut in to it), and the guide's close-in plays.
- **Version 16: the bot's shots (from the 472 entries, +7.0 points).** No slapshot under pressure, and the close-in
  wrist shot (away from the goalie) as soon as the carrier is 170 up the ice (94 out from the goal line), instead of
  200. The zone tried (`bot.WRIST16`, within `mid` of the middle, cutting in to it from the sides, from `ay` up the
  ice): mid 25 / 35 / 50 / 70 / no limit at 170: 58 / 64 / 74 / 78 / 80 goals; 50 at 145: 66; 70 at 195: 55. So
  cutting in to the middle cost goals, and the gain is shooting sooner and not winding up under pressure. **16 against
  11: 80 goals (16.9%) against 47, scored where 11 didn't 57, the other way 24: +7.0 points +-1.9**, past people's
  15.5% from the same entries (people faced people; the bot the computer). Two numbers tuned on the same entries, so
  whole games next to confirm it.
- **Version 16 confirmed and made the default.** Whole games (20, the same seeds as before): 20-0, **8.50 goals a game
  to 1.05** (version 11: 6.20 - 0.65; +2.3 a game +-0.7). 37.9 close-in wrist shots a game, 9% a shot; the deke 45% a
  shot; no slapshots; one-timer passes fell to 1.6 a game (the wrist shot comes first). The check on situations it
  wasn't tuned on (kind "zone": 122 possessions already in the attacking zone, 0.5 s in, away from entries): 17 goals
  against version 11's 15 (+1.6 points +-3.1, too few to settle).
- **Version 17: the close-in slapshot wind-up (GENESIS_GUIDE 6: the computer goalie drops early and slides to the
  middle; recorded 37% when he dropped), worse.** In close (200+ up the ice) and more than 20 off the middle, C held 12
  frames (or 8) and released at the carrier's own side: from the 472 entries 69 goals (8 frames: 75) against version
  16's 80 (17 against 16: -2.3 points +-1.1). Version 16's quick wrist shot beats it; 16 stays the default.
- **Where version 16 still fails (the 472 entries).** Most entries end after a shot: an opponent took the rebound
  (172) or the goalie held it (92); 581 wrist shots, 41 dekes. The wrist shot's aim (`bot.WRIST_AIM`, env
  NHL94_WRIST_AIM): the far side at middle height (16's) 80 goals; high 46, low 37, nothing held 39, the goalie's
  side 30. By where the carrier entered, the bot against people from the same entries: the left 42 of 192 (people
  29), the right 31 of 196 (29), **the middle 7 of 84 (15)**: from the middle 16 swung out to the deke's lane across
  the defenders.
- **Version 18: straight up the middle.** A carry that begins in the middle of the zone (within 25 of it, 60-170 up
  the ice) goes straight up to the wrist shot. The middle entries 15 of 84 (people 15); all 472: 88 goals (18.6%)
  against 16's 80 (+1.7 points +-0.8). The zone check (122): 16 against 16's 17 (it seldom applies there). Whole games
  next before it becomes the default.
- **Version 18 in whole games: not confirmed.** 20 games: 7.65 goals a game to 0.95, against 16's 8.50 (-0.85 a game
  +-0.65), though it led by 1.7 points from the entries. 16 stays the default; the middle-entry rule helps there and
  may cost elsewhere in a game (a middle carry that isn't an entry).
- **Version 19: chasing its own rebounds** (after a shot, at the loose puck a few frames ahead instead of the
  defence's rules, B switching to a teammate much nearer it): from the entries 90 goals against 18's 88 (+0.4 +-1.1).
  The opponents are nearer the rebounds to begin with.
- **Defence, from the same entries turned round** (`bot_scenario.py` NHL94_SCEN_DEFEND: the entering team becomes the
  Away team, attacking our net; results against / won / covered by our goalie / stoppage / time). The computer
  attacking is too weak to test a defence: against version 16 it scored from 14 of the 472 (3%). **The bot against
  itself** (NHL94_SCEN_DEFEND=bot: the attackers on pad 2, `cont2team` $C32A and `c2playernum` $C322, played by the bot,
  version 16): 55 of 472 (11.7%) got past version 16's defence (the same attacker scores 16.9% against the computer's).
  Version 20 (the faceoff rule's B-mash only just after a faceoff drop; 16 did it at any still puck near him): 55, no
  change. **Version 21 (20 with the CB check: B tapped 4 frames into each burst, so the computer's checking formula
  decides the hit, not the person's weight bug, GENESIS_GUIDE 9.2): 47; only 16 let in 13, only 21 let in 5 (-1.7
  points +-0.9).** With penalties on the CB check doubles the penalty risk (the bot's games have penalties off).

## The long test plan (2026-10-31; approved: about 4 hours, blocks 1-2)

So the user doesn't have to approve each test version: a queue of experiments with fixed rules for keeping a change,
run in gentle mode within an agreed total budget, reported block by block; it stops early only for a decision only
the user can make.

**League settings first** (the user, 2026-10-31: the Genesis leagues play Penalties "On, Except Off-sides", Line
Changes Off, Goalies Manual Control). `bot_states.py` now builds bot_start.state with them (OptPen $D056 = 2, OptLine
$D058 = 1, OptGoalie $D050 = 0, checked), 5-minute periods; every bank and game from here uses them (the earlier
results above were with penalties off). Baselines again under them (versions 16 and 21). `bot_run.py`
NHL94_BOT_VS="A,B" plays the bot against itself in whole games (B on pad 2, the sides swapped every other game, each
seed twice) and counts each side's penalties, penalty minutes and power plays.

**How a change is judged** (no approval needed per version):
- The banks: offence (the 472 zone entries against the computer's defence, plus the 122 zone possessions), defence
  (the 472 entries turned round, the bot attacking on pad 2), one-timers (people's 117 passes).
- A change is **kept** if it beats the current best on its bank by 2 standard errors or more (paired, situation by
  situation) and costs no other bank more than 1; then it must hold in **whole games, the bot against itself** (20
  games new against current, 10 with each side at home): kept if the goal difference is in its favour.
- Penalties counted in every run (minutes per game), since a move that draws calls costs power plays.
- Every experiment written into this file's "Status" with its numbers, committed and pushed.

**The queue** (in order; each block about 1-3 hours of gentle-mode running):
1. Baselines under league settings: versions 16 and 21 on every bank; 21 against 16 in whole games.
2. Defence: the poke's distance and timing, the burst's distance and how often, the goal-side spot (how far in front
   of the carrier), when to switch (B) to a nearer teammate, one defender holding the slot; penalties drawn by each.
3. Offence under the bot's defence (not just the computer's): the wrist-shot zone and the deke's gate re-tuned
   against it; the one-timer pass; what to do with a defender on the carrier.
4. Special teams: power play and penalty kill (5 on 4) as their own banks from the recorded games' penalties.
5. Whole-game checks of the best version every block, and a final 40-game bot-against-itself match, newest against
   version 16.

**Reports:** a short summary after each block (what was kept, by how much); the bot never stops waiting for a go-ahead
inside the budget. **Stops** when the budget is used, the queue is done, or something needs the user (a league rule,
a setting, a result that changes the plan).

### The long test plan: results

- **Block 1, whole games (league settings, the bot against itself):** version 21 against 16, 20 games, each seed
  played twice with the sides swapped: 10 wins each, 6.65 goals a game each (difference 0 +-0.78), penalties 3.4 a
  game against 3.25. The CB check's gain on the defence bank (-1.7 points, penalties off) doesn't show in whole
  games, and it draws hardly more calls.
- A setup fault found on the way: with penalties on the first live-play state was saved in the stoppage after a
  call (the clock still), so every situation timed out; the state is now saved only with the clock running and no
  penalty standing, and block 1's banks were run again.
- **Block 1, the banks under league settings** (versions 16 and 21): zone entries 83 goals of 472 (17.6%) for both
  (with penalties off 16 had 80); zone possessions 17 of 122 for both; the defence bank (the bot attacking) 50 against
  16 and 49 against 21 (-0.2 points +-0.6; with penalties off 55 and 47); the attacking bot's plays there: 465 wrist
  shots, 29 dekes, 20 passes, 16 one-timers. People's one-timer passes made by the bot: 13 goals of 117 (11%; 88
  struck), against 30 (26%) with penalties off: with penalties on the computer's defenders seem to break up passes
  and strikes more (to look into). So under league settings 21's CB check gains nothing in the banks or in games; 16
  stays the default and block 2 varies 21's defence (22).
- **Block 2, the defence's numbers (version 22: one number of 21's changed at a time; the defence bank, the bot
  attacking, league settings; 21: 49 against):** poke within 20 / 34: 61 / 52; burst within 30 / 60: 51 / 50; burst
  every 15 / 45 frames: 49 / 49; the goal-side gap 8 / 24: 64 / 60; switch margin 30 / 80: 56 / 57. Paired against 21
  none is better (from +0.0 to +3.2 points worse); the gap (+3.2 and +2.3 +-1.3), the poke at 20 (+2.5 +-1.2) and the
  switch margin (+1.5 / +1.7) are clearly worse either way. **21's numbers are a local best; none kept.** The plan's
  approved budget (about 4 hours, blocks 1-2) is used; next blocks need the user's go-ahead. What the blocks point to:
  the defence's numbers are tuned, so further gains need new behaviour (the attacking bot scores nearly all with quick
  wrist shots from the slot: covering the slot, not the carrier), and the one-timer drop with penalties on.
- **The test setup corrected (2026-10-31).** People's one-timer passes scored 30-31 of 117 from the old live-play
  state and 13 from the new one, whichever bot version (11 or 16), penalties on or off, the goalie's ratings or the
  score. Copying halves of work RAM from one state into the other found it: the records' computer-AI bytes ($2E-$65:
  the assignment and its list, its working values, impacts, animation lock, flags) carried over into every placed
  situation. Now each placed player gets a clean state (his position's assignment for his side, the carrier the
  puck-carrier one, those values cleared), which brought the two states to 20 and 31; and each bank is spread over
  four saved moments of play (situation n in moment n mod 4). Earlier banks used one moment: comparisons between
  versions on them stand, their absolute rates were partly that moment's. **New baselines, version 16:** zone entries
  101 of 472 (21.4%), zone possessions 20 of 122, people's one-timer passes 24 of 117 (20.5%), the defence bank 61
  against (version 21 also 61).
- **Version 23, covering the slot** (in our end, the defender stands in the carrier's shooting lane `hold` out from our
  net instead of chasing him, from when the carrier is within `zone` of our goal line; SLOT23): against 21's 61 on the
  defence bank, zone 140 with hold 28 / 40 / 55 / 75: 68 / 55 / 62 / 62; hold 55 with zone 100 / 180: 63 / 67. Paired
  against 21 the best, hold 40, is -1.3 points +-1.2: nothing kept. With the defence's numbers tuned and the slot not
  helping, the one skater the bot controls has little say over goals against: the other four are the computer's.
- **Offence against the bot's defence** (`bot_scenario.py` NHL94_SCEN_DEFENDER=21: the 472 entries, the defence
  played by version 21 on pad 2 instead of the computer, which let in 21%): version 16 76 goals (16.1%); the wrist shot
  from 190 up the ice 80 (+0.8 +-1.7), from 150 67 (-1.9 +-1.8); version 11 68 (-1.7 +-1.7); **version 18, straight up
  the middle, 68 (-1.7 +-0.7)**. Version 18 led against the computer's defence (+1.7) but lost in whole games (-0.85 a
  game), and it loses here too: **this bank, the bot defending, is the better guide to whole games**; use it for offence
  from now on. Version 16 stays the default.
- **New offence behaviour against the bot's defence (versions 24-26, each one change on 16; 20-22's defence, which
  is 16's in games).** Against 16's 76 goals of 472: 24, the right-hander's deke on the right side (12's): 80 (+0.8
  +-0.7); 25, no one-timer passes: 76 (+0.0 +-0.7: the bot's one-timer passes add nothing); **26, a looser deke entry
  (the gate 26 wide instead of 16, 0-1.1 across instead of 0.2-0.9, 1.2 up the ice instead of 1.5): 88 (+2.5 +-0.9),
  75 dekes against 49.** 26 on the other banks: entries against the computer 117 against 101 (+3.4 +-1.2), zone
  possessions 19 against 20 (-0.8 +-1.4). Whole games, the bot against itself, 20 (each seed twice, sides swapped):
  26 won 11-9, 6.7 goals a game against 6.4 (+0.3 +-1.0), penalties 3.55 against 4.0. Version 26 became the default (later 32, below). Extended to 100 games (2026-11-01, overnight): **50-50**, 663
  goals against 666 (-0.03 a game +-0.41), shots 2,400 against 2,444. In whole games 26 is no better than 16: its
  gains in the situation banks (entries) don't show over a game, where the computer-run teammates decide most of it. It
  stays the default (no worse, better against the computer in the entry bank). Special teams (the 80 games with
  power-play goals recorded): 7.5 penalties a game (14.9 PIM), 5.4 power plays, 241 power-play goals of 433 (56%), 23%
  of all goals (13.3 a game); 26 drew 283 power plays, 16 drew 259. Home won by 0.49 a game.
- **Penalties** (2026-11-01; bot_run.py now logs each call: the rule, whether the skater was the bot's at the foul,
  the pad). 24 games of 26 against itself, 184 calls: **the bot's own skater took 148 (80%)** (roughing 64, tripping
  44, slashing 14, cross-checking 12, charging 8), the computer-run teammates 36. With the bot's pad: B alone 78, C
  alone 30, both 26. Power plays scored 76 of 124 (61%): a bot penalty costs about 0.6 goals, nearly 2 a game.
  ("The bot's skater": the one it controlled at any moment in the second before the foul; control switches, so a few
  may be a teammate's.) Two versions in whole games against 26 (30 each, sides swapped):
  - 31, no poke: **7-23, -2.13 a game +-0.65**: fewer penalties (90 against 114), but 866 shots against 589. The
    poke is worth far more than its trips.
  - **32, no body-check burst** (no C into the carrier, so no CB check): **20-10, +1.73 a game +-0.59**; penalties 94
    against 125, power-play goals 53-34, and more at even strength too (169-136), shots 774-619. Checking costs the
    bot more (penalties, and himself out of the play) than it wins.
  - Against the computer, 20 games each on the same seeds: 26 won all 20, 190-18 (penalties 69, the bot's own 45); 32
    won all 20, 172-20 (penalties 55, the bot's own 39); 32 minus 26 -1.00 a game +-0.73, not a real difference in
    games both win by nine. **Version 32 is the default** (2026-11-01): better against an opponent of its own level.
  - **The queue's final match (run bot_final_32v16, 2026-11-04 and 07):** 32 against 16, 80 games, each seed played twice with the sides swapped: 55-23 with 2 ties, 7.30 goals a game to 5.71, +1.59 a game +-0.38 (+-0.74 for 95%).
  - Against 32 (30 games each, sides swapped), nothing kept: **33**, no poke closer than 16 (where the body touches
    and trips): 18-12, +0.33 a game +-0.62, but **more** penalties (115 against 84; its skater's tripping calls 53
    against 31): holding off close in doesn't stop the contact, and the later poke trips anyway. **34**, clearing the
    puck up the ice when shorthanded in its own half with an opponent within 40 (about 280 clears): 12-18, -0.10
    +-0.50; power plays against it scored 41 of 70 (59%), against 32 41 of 74 (55%): no better on the kill.
    **35**, a poke only when not closing on the carrier faster than 0.4 a frame: 13-17, -0.87 +-0.66; its penalties
    halved (56 against 106, tripping 23 against 42) and its power-play edge was 41-27, but shots against rose to 851
    from 638 and it lost 150-190 at even strength. Its threshold swept (30 games each against 32): 0.8 a frame 9-20,
    -1.57 +-0.73 (penalties 67-96); 1.2 13-17, -0.97 +-0.68 (penalties 88-118); shots against about 845 at every
    setting. The head-on poke, the bot closing on the carrier, is both its trips and its steals: no setting keeps one
    without the other. Not kept. **36**, the
    penalty kill holding the slot 40 out when the carrier is within 150 of our goal line: 9-21, -1.87 +-0.66, power
    plays against it 50 of 69 (72%): sitting back on the kill is worse than chasing.
  - From the slot study (2026-11-01, `analysis/slot_defence.py`: 94% of one-timers went to a man open in the slot;
    an empty slot with nobody home was the commonest danger), against 32, 30 games each, nothing kept: **37**, when a
    teammate is nearer the carrier (by 10) in our end, cover an attacker standing open in our slot (10 from him
    toward the carrier) instead of chasing: 15-15, -0.17 a game +-0.63 (goals 189-194, shots 690-706, penalties
    107-102). **38**, with the carrier past us toward our net (20 nearer it than we are) and a teammate goal-side of
    him (within 40 of his line to our net), B to switch to him: 16-14, +0.33 +-0.57 (goals 221-211, penalties
    127-107, power-play goals against 64-48). What helps people (one man covering the open receiver) doesn't move
    the bot's games: the computer-run teammates already hold the slot, and the bot's chaser is its best defender.
- **Passing out of a check** (2026-11-07, version 39: 32 with check_pass_timing.py's finding, a pass to an open
  teammate, relief_mate, as soon as an opponent skater bursting at the carrier is due in 6-16 frames; CHECK39), against
  32, 30 games each, sides swapped, nothing kept: closing at 1.2+ a frame (any defender coming in fast; about 46 such
  passes a game): **13-17, -0.90 a game +-0.70** (goals 152-179, penalties 103-62); only a real burst, 2.0+:
  **15-15, +0.07 +-0.66** (185-183, penalties 111-87); the same only before the attacking blue line: **12-18,
  -0.70 +-0.54** (182-203, shots 668-775). The timing helps a person who has a teammate open, but the bot's receivers
  are where the computer skates them, and a pass to whoever is open gives up the carry, the deke and the shot that the
  bot's offence is built on.
- Further, against the bot's defence and 26's 88: 27, the deke entry looser still (36 wide, -0.2 to 1.3 across, 1.0
  up the ice): 92 (+0.8 +-0.9); 28, 26 with 24's right-side deke: 89 (+0.2 +-0.8). Neither kept: the entry has given
  what it can.
- **More offence against the bot's defence, nothing kept** (all against 26's 88 of 472): 29, people's one-timer
  set-up checked before the wrist shot (low on one side, within 90 of the goal line and 28+ off the middle, a pass
  across to a teammate 25-110 out with no defender within 20 and a clear lane): 88 (+0.0 +-0.4), the same with the
  carrier within 120 and 20 off the middle: 90 (+0.4 +-0.8). Such a pass came up only 30-48 times in 472 entries: the
  receivers are the computer's teammates, seldom open across at the right moment, so the one-timer is limited by
  where they skate, which the bot doesn't control. The deke's timing 3 frames earlier / later: 79 / 85 (-1.9 +-1.0 /
  -0.6 +-1.0): 26's timing stands.
- **Special teams:** bot-against-bot games have about 5.5 power plays a game (109 in 20); bot_run.py now records
  power-play goals too ($02 in the team stat block). About 20 power-play goals in 20 games is too few to tune on;
  placing 5-on-4 situations would need the game's penalty state faked, not yet done.
- Testing stays on the retail ROMs (the user, 2026-10-31; for the SNES NHL94_Classic is also fine).
- **Version 30, a relief pass** (a defender within 24 ahead: pass to the open teammate farthest up the ice, no
  opponent within 30 of him, a clear lane, under 150 long; no one-timer, he carries on): against the bot's defence 78
  goals against 26's 88 (-2.1 +-0.9), from 100 up the ice only 80 (-1.7 +-0.7); lost pucks 271 against 261 (the
  passes are picked off or the receiver loses it). Not kept. With this, the bot's own skater has been tuned about as
  far as rules for one skater go: the open levers are the computer-run teammates (where they skate) and playing in
  RetroArch against people.

## Playing it in RetroArch (2026-11-01)

`analysis/scoring_map/bot_live.py`: the bot on controller 2 of the user's RetroArch. It reads the game's memory as
the helper does (read-only) and sends key presses for port 2's keys (the keypad, bound once in RetroArch; no driver),
only while RetroArch has the focus and the game is in play; anything else lets every key go. `watch` prints what it
would press without sending anything; `test` checks each key reaches controller 2 ($BEF1); `play [version]` plays.
Checked offline: the bot driven through the runner's reader over a recorded game decides as in the harness. Its
buttons reach the game a frame late (the harness had none).

## Playing the bot online through netplay (2026-12-16)

The user's idea: the bot as a RetroArch netplay host that a person joins, on a cheap cloud machine launched by a Discord
command (like their relay-server command: up for 90 minutes, then shut down). Kept in this repo; the Discord command,
the cloud launch, the storage and the ROMs stay the user's, out of git.

`analysis/scoring_map/bot_net.py`: the bot's own RetroArch copy (retroarch_bot.exe) hosts; the script reads its memory
(tools/systems by process name), steps bot.py each frame and presses through RetroArch's Network RetroPad (UDP), and
follows netplay from the host's log. `config` makes the copy's retroarch.cfg; `rewinds` counts netplay rewinds.

The port rule (the user's design; on the Genesis the port decides the team): the bot hosts as player 1 and never stays
a spectator. When the person presses "i" to step off, the bot moves to the port they left: from player 1 it steps off
and waits until the person has taken player 1, then rejoins as player 2; from player 2 it steps off and rejoins at once
(player 1, the lowest free port). Played both ways twice in the first test, with no desync.

What the first local test (the user's RetroArch 1.17 as the client, one PC) settled:
- The Network RetroPad takes one message a frame and a message sets one button: a message for every button every frame
  queued up (52 s (real) of presses played out late, one of them a START that left the game in an instant replay). So
  one change a frame, the most needed first.
- In netplay the host's input is its local user 1 whichever port it holds.
- The host must have sound (muted) and vsync off: see STUDY_NOTES "Netplay rewinds". Without, the person saw skaters
  jump and a whistle shown and taken back; with, the user played a whole game: "it ran great".
- Not announced, not relayed, on a port of its own (55437): on the netplay default 55435 a router's forward for the
  user's own hosting let a stranger's lobby spectator in. Every keyboard key unbound: key presses reset its game.
- Players: two players, the person and the bot on opposite teams; User Records off (the bot can't enter a name).

Next: a cloud package (Linux, a null sound sink, the named ROMs from the user's storage, the ROM checked before the
address is posted), then ROMs the player attaches (used for that session only, never kept); the SNES bot.

The Linux host (2026-12-16, WSL Ubuntu 24.04 on the user's PC, the user's Windows RetroArch joining; `netplay_linux.sh
setup DIR` / `serve DIR ROM`):
- RetroArch 1.17.0 from libretro's buildbot (the AppImage unpacked) and Genesis Plus GX v1.7.4 ed5c591 built from
  source. The core declares its save states platform-dependent, and RetroArch then refuses Windows against Linux
  ("This core does not support netplay between different platforms"). The community's core on nhl94online.com allows
  cross-platform netplay; the same build with that one flag cleared connected to the user's and played with no
  desync (RetroArch warns that the peer's core version differs). Before the cloud: take the community's own Linux
  build or its change, so every player's core matches the host's.
- The host's pace decides the play: paced at 60.4 frames a second (just above players' 60 Hz monitors) the player's
  copy rewound 3 times in 2 minutes; see STUDY_NOTES "Netplay rewinds". A cloud host needs this whatever its clock.
- Linux lets a program read only its own children's memory, so `bot_net.py serve` starts RetroArch itself.
- A player's reset: RetroArch's host refuses a client's reset and drops the client. The bot then resets its host, so
  the player rejoins a fresh game; the Discord message should say so.
- Save states for practice (tested 2026-12-17, two RetroArch 1.17 copies on one PC): a client's load (F4) is refused
  by the host ("NETPLAY_CMD_LOAD_SAVESTATE from client") and the client is dropped, playing on alone from its state;
  its save (F5) only writes a file on its own computer. The host's load works: the client followed within 0.04 s
  (real), twice in a row, stayed connected and ran level. For practice the bot would load for the player: a pad
  combination the game doesn't use, seen in the person's controller word, sent to its host as SAVE_STATE /
  LOAD_STATE on the command port (a fixed slot; the bot reads the game afresh each frame). Built 2026-12-18 (the
  user's design, `bot_net.py` Practice, NHL94_NET_PRACTICE=1): hold A half a second (real) in play to save the moment,
  tap A to go back to it. Only on ROMs where A doesn't flip the puck for a person (NOSE4Web's no-flips hook, which the
  host looks for in the ROM itself); nothing happens before a first save; a new person starts without the last one's.
  Tested from the bundle with a scripted player, also with 40 ms (real) of delay each way: 270 taps of 40-120 ms
  (real), every one back to the saved moment (players and puck within 3), one save a hold, never dropped.
- **Replayed frames** (fixed 2026-12-18, after the user's first game on AWS: the connection "plays great", the bot "not
  that smart" and seldom in goal). Netplay plays frames again after each rewind, and the bot stepped at those too: 90-107
  steps a second there against 60, 8-15 rewinds a second (on one PC hardly any). It now steps only at frames never
  played before (`Newest`), and not on a read the game moved on during. Two bots over a link with 25 ms (real) of delay
  each way, about 9 minutes (real) each, two old and two new: pucks the host's bot thought it had lost 152 and 114 old,
  16 and 21 new; its carries begun 177 and 126, 37 and 38; its goalie under control in 14 of 23 entries old, 18 of 23
  new, 76 of 93 in four local games (few entries: a hint). Goals 3 old and 4 new, too few to tell. The machine (t3a.micro)
  is fast enough: the bot's process took about 9% of a processor; a step takes 0.04 ms here, 1.4 ms at the 99th percentile.
- **Difficulty** (2026-12-18, the user: a number from 0 to 100; `bot_level.py`, NHL94_NET_LEVEL, 100 if unset; the
  online command's default 75 on both systems): the bot's presses a few frames late (2 at 75, 4 at 50, 8 at 25, 16 at 0)
  and its dials (its goalie; on the Genesis the right check too) at the same share. Against itself at full strength,
  whole games, manual goalies (`bot_level_test.py`, 12 games each): goals a game at 75 / 50 / 25 / 0, Genesis -1.2,
  -3.5, -5.3, -7.3 (each +- 0.7 to 0.9; corrected the same day: seven games the test script had left at a menu between
  periods, two of them with the weaker side ahead, were first left out: -1.8, -3.0, -5.3, -7.6), SNES -1.9, -4.0, -4.8, -7.2 (+- 0.4 to 0.7). The dials alone at 75, no delay:
  -0.7 +- 0.9 and +0.9 +- 0.8. The first try, 8 frames late at 75 and 30 at 0, lost by 5 at 75 and by 7-8 from 50 down:
  dekes and one-timers are timed to the frame.
- **Netplay chat** (2026-12-18, the user's idea): the host's log has every chat line, so the person types `60` for
  another difficulty at once, or `gens3v3` or `gens3v3 60` for another ROM of NHL94_NET_ROMS (the launcher has them all on the
  machine): bot_net.py starts RetroArch again with it and the person reconnects with the same ROM. `gens3v3 60` while
  already on gens3v3 only changes the difficulty (until bundle b742956 it ended the game). Only a whole line
  that is a command counts, from the person on the other controller; chat worded like RetroArch's own messages no
  longer moves the bot. Tested with a second RetroArch on a virtual screen, Tab pressed and the lines typed: six
  switches, Genesis and SNES both ways, the port open again 1.4-1.7 s (real) after the typing began. While the chat box
  is open the game runs on and the person's controller does nothing. The bot can't answer: RetroArch takes no chat text
  from outside programs.
- **The bot speaking in netplay chat** (tried 2026-12-18, the user's question; not in the live bundle): RetroArch's own
  chat function is only wired to its typing box, so `retroarch_netplay_say.patch` (for RetroArch 1.17.0, the host's copy
  only) adds a network command, `NETPLAY_SAY text`. A patched host against an unmodified RetroArch, Genesis and SNES (the
  SNES with 25 ms (real) of delay each way): every line on the player's screen within about 0.1 s (real), no drop, no
  desync, the pace unchanged. Nothing is sent when nobody is playing. A line fades over 15 s (real), five show at once,
  96 characters at most, but a 4:3 window cuts them off after about 33 behind "NHL94 Bot: " (39 behind "Bot: "). Before it
  goes live: bot_net.py must skip the bot's own lines when it follows the log (one worded "X has joined as player 1" was
  read as a join), and the patched RetroArch must replace the official one in the bundle and be tested there.
- **Notes after a game** (trial 2026-12-18, Genesis, no server part yet): rules on a converted match file, no language
  model: the score, the chances (xG), then the facts furthest from the usual in people's games. The advice to pass up
  low-chance shots rests on 37 games between two people: shots under 0.15 xG scored 17 of 508 (3%), one-timers 116 of
  321 (36%).
- Visitors (fixed 2026-12-18): the port is open to the internet, and any dropped connection (a port scan, the
  launcher's own check, a wrong password, a spectator leaving) once counted as the opponent leaving: the bot let go
  of its controller, in mid-game for good. Now only the person holding the other controller counts, by the nickname
  RetroArch logs. Tested from the bundle: bare connections and a stranger joining and leaving during play, no change.
- Players: the host's netplay port is the only one to open (TCP; the UDP one is LAN discovery). The command and
  network-controller ports listen on every address, so the firewall (security group) must allow nothing else.
- The cloud bundle: `netplay_linux.sh bundle DIR OUT.tar.gz` packs RetroArch, the core and the bot's code (11 MB);
  unpacked anywhere, `repo/analysis/scoring_map/netplay_linux.sh serve DIR ROM` hosts with a session password
  (NHL94_NET_PASSWORD) and port (NHL94_NET_PORT, 55435). On a bare Ubuntu 24.04 server RetroArch needs pulseaudio,
  libasound2t64, libgl1, libegl1, libgbm1, libdrm2, libfontconfig1, libx11-6, libx11-xcb1 and libjack-jackd2-0.
- The SNES bot (2026-12-16; the user: every SNES ROM): SNES Bot 9 on Snes9x 1.60 c557884, the user's core, which
  declares no platform-dependent states, so a plain Linux build plays Windows and Mac players (setup builds it; serve
  takes it with NHL94_NET_SYSTEM=snes). Only controller 1 works the SNES's Game Setup (setoptions reads pad 1 alone), so
  on the SNES the bot waits off its port until a person joins: they get player 1 (the lowest free port) and the menus,
  and the bot rejoins as player 2; when they leave or disconnect it steps off again for the next. At Player Select
  (mp5readall $0AD7 = $FFFF) it taps left / right until its star is opposite the person's (cont1team $1C84; each new
  press moves a star one step: middle, visitors left, home right); with the person in the middle it stays there.
  Tested in WSL with a second RetroArch as the person, driven by its Network RetroPad: retail, the 2 MB build and the
  SA-1 build, each through Player Select both ways and into play with the bot pressing on pad 2.
  Then the user from Windows (their Snes9x 1.61 / c557884), SA-1 build, a whole game with overtime: "very smooth, a
  few small jerks"; they won 2-1 in overtime, both goals hard to score (a one-timer from very close in; a spin in front
  until the bot's goalie went sideways). The host held 60.4 frames a second (gaps 16 ms median, longest 46 ms) while
  re-running 90-320 frames every 30 s for the person's late presses (host-side only); RetroArch's "different version
  of the core" warning is only the info file's label.
