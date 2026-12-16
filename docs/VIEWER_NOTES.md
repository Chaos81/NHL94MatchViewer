# NHL '94 match viewer: viewer, stats and broadcast notes

The development notes for what the viewer, the season page and the live broadcast show and how each is worked out, moved out of [PROJECT_NOTES.md](PROJECT_NOTES.md) on 2026-10-26 (the memory layout, workflow and files are there; the studies in [STUDY_NOTES.md](STUDY_NOTES.md)).

Timings here describe the code and the match files, so they are real time (the sampling clock, constants in ms,
frames at 60 a second). The reports, write-ups and player docs give durations of a second or more in game seconds
instead: 1 game second = 24 frames = 0.4 s of real time, so a real window of 5 s is 12.5 game s (tools/gametime.py).

## Goals and the viewer's layout

- The converter builds `goals` from the stat snapshots: when a team's goal count rises, the skater whose goals rose
  is the scorer and those whose assists rose (looking up to two seconds on) are the helpers; the team's power-play,
  shorthanded, breakaway, one-timer and penalty-shot goal counters tag the kind. Each entry carries the scorer's and
  helpers' game totals at that moment. No scoring summary was looked for in RAM; this matched every goal checked.
- Layout: left panel = Home lineup, controller, legend, scoring summary; right panel = Away lineup, team stats,
  penalty box and summary. The player card is a floating pop-up (`#popover`), shown on hovering a lineup row and
  put away by clicking that row (or Escape), so it never pushes the panels around. Hovering players on the ice was
  tried and removed at the user's request: the card covered the play.
- Breakaway and one-timer tags are drawn in the accent colour, as notable moments rather than skater actions.
- Banners over the ice (`#callout`): goals (scorer and helpers with game totals, as the game shows them), penalties
  from the moment of the foul, penalty shots awarded.

## Shot map and heat map

The footer's "Map" menu draws a shot map or a heat map on the ice, under the players, for both teams, one team or one
player (`?map=shots|heat&who=t0|t1|p<team>:<roster index>` in the address). Both build up as the match plays. Teams
change ends between periods, so each team is kept attacking the end it attacks in the period being shown (found from
Home's goalie: `ends` in the viewer), and the maps line up with the live play.
- Shots (`shotList` in the match file, from `find_shots` in the converter): the game keeps only totals, so a shot is
  a shooting animation ($07FC/$092E) whose player loses the puck, or for a one-timer (he never has it) a loose puck
  beside him that changes course hard (velocity change over 5000; the speed alone may barely change). Then goals,
  shots-on-goal rises and posts are credited in time order, each to the latest unused shot of that team: a goal also
  raises shots on goal (paired within 1.5 s), and the game counts a post as a shot on goal. Counted events with no
  shooting animation (deflections, scrambles) become kind 'other' where the puck last changed course; the rest are
  misses (wide or blocked). In all five captures saves + goals + posts equal the game's shots on goal and goals equal
  the score, for both teams. Roenick's point-blank wraparound post in `capture5_league30` (1st period 2:57) needed the
  post to match a release one sample after it, and a release at a post frame is ignored (the bounce is not a shot).
- Pass shots (the community's name): a B-button pass ($0718/$078A) used as a shot. With no obvious target the puck
  flies off quickly the way the player pressed. Neely's goal in `capture6_netplay_bos_stl` (2nd period 3:16) is one:
  B + Down, the pass animation, the puck at 22900 straight into the net. A pass counts as a pass shot when it is
  released at least 20 units in front of the goal line, its line crosses that goal line within 40 of the middle of
  the net the other team defends, and it reaches the goal mouth (within 40) or that goalie before a teammate takes
  or one-times it. 40, not 30: pass shots are aimed by direction only, and the user's two wide attempts in that game
  (Neely, 3rd period 1:47, from behind centre ice; Oates, 3rd 0:09, from the slot) crossed at 35 and 30.2. The
  20-unit rule drops a pass along the goal line beside the net (Ruzicka in `capture5_league30`).
  The game does not count a pass shot as a shot on goal unless it scores (the user's league says so too): every goal
  in every capture comes with a shot on goal, Neely's included, but the two pass shots goalies stopped (Fedorov in
  `capture2_away`, Roenick in `capture5_league30`) left the count alone. So each shot in `shotList` has `counted`
  (did the game count it), and a pass shot the goalie stopped reads 'save' with counted false, judged from the play
  (the goalie got the puck or it changed course beside him). Only two such saves have been seen so far.
  The viewer shows pass shots as squares on the shot map, a "Pass shot" tag, a "Pass shots" team stat and a PASS
  SHOT goal tag.
- Duplicates (fixed 2026-10-16): one shot per player and release (a shooting animation in two pieces had found
  Oates's release in capture6 P1 1:17 twice), and a goal the game credits to a player with no fresh shot of his is
  looked for only after his last credited shot (capture3's rebound goal 2 s after a saved one-timer had been
  credited to the saved one-timer again); now at the rebound. Counted shots and goals still equal the game's.
- Who shot: every shot the game counted is credited to the player the game credits (the scorer it names, or whose per-player
  shots, +$E8, went up). With that, every skater's shots on goal in all six captures equal the game's, and goals
  are always credited to the game's scorer (before, a one-timer missed by the finder could hand a goal to the
  previous shot). The team stats also show "Shot attempts" (everything in the shot list, including misses).
- Every attempt ends one way: on goal (the game counted it: goal, save or post), saved but not counted, wide or
  blocked. Blocked: an opposing skater (not the goalie) got the puck, or it changed course beside one, before the
  goal line; wide otherwise. The team stats show Shots on goal (the game's), Shot attempts, Wide, Blocked and, when
  any, Saved, not counted; they add up in every capture. The game does not count every stopped shot: of 92 goalie
  stops in the captures, 15 were not counted (both pass shots among them, and 13 ordinary shots, many aimed inside
  the posts, such as Neely's 23000 shot from the right circle at 2:50 of the 2nd in `capture6_netplay_bos_stl`).
  Distance, speed, aim, height and the goalie's animation do not separate them; why is unknown.
- Possession (the user's definition: which team controls the puck) is counted in game seconds: each second the
  game clock ticks off goes to Home, Away or Transition, so the three add up to the game time played (15:00 for
  `capture6_netplay_bos_stl`: Boston 7:26, St. Louis 4:41, Transition 2:53). With the puck on a stick, that team's.
  Loose: by who had it before and who gets it next within the same stretch of play (a whistle - the puck hidden -
  or a new period ends one): same team, theirs (passes are not punished); other team, Transition; nobody before
  (off a faceoff), the team that wins it; nobody after (before a whistle), the team that had it. A second counts
  when the clock reaches a new low in the period, at most 3 at a time: the game sets the clock (0:00 before a
  period's 5:00; 10:00 then 0:00 after the final horn) and netplay blipped it back once. The player card's "With the
  puck" is game seconds with the puck on that player's stick. Each team's possession is split by zone in its own
  view (attacking / neutral / defensive; the three add up to its possession) with the blue lines at Y = +/-89
  (`ZONE_LINE`): with that line, the puck's seconds in each end, whoever has it, match the game's attack-zone time
  (+$0A) within 1-3 s in all five full recordings (best fit 88-90). So the game's "Attack zone" is puck-in-zone time,
  not possession; capture6 Boston: 3:01 / 2:45 / 1:40 of 7:26.
- Turnovers: Turnovers (`turnovers` in the match file, from `find_turnovers`): control passing to the other
  team with no whistle between (a hidden puck or a new period marks one) and not by a shot. Takeaway when the other
  team poke-checked ($0B24), hooked ($1122) or checked ($0C5E, or the carrier went down, $0DD8/$0D26; credited to
  the nearest opposing skater) within 0.5 s, or an opponent on top of him took it at once ('stolen'); otherwise a
  giveaway: a pass picked off, or the puck lost. A pass the goalie collects is a dump-in, neither (as the NHL
  counts). `capture6_netplay_bos_stl`: Boston 15 giveaways, 23 takeaways (Bourque 11).
  Shown in the team stats, the player card and the "Turnovers" map (hollow triangles: giveaways in the loser's
  colour; filled: takeaways in the winner's).
- Failed one-timers (`failedOneTimers`, from `find_failed_one_timers`): a player goes into a shooting animation
  without the puck within 1.5 s of a teammate's pass (C pressed while it travels) and no shot of his comes of it -
  the puck never got close enough. In every capture, every puck-less swing followed a teammate's pass. The game's
  own one-timers-tried count only has ones that connected (6 and 7 in `capture6_netplay_bos_stl`, against 6 and 8
  connected and 11 and 2 failed here). Shown as a team stat, on the player card and as a "Failed one-timer" tag.
- Goalie report ("Goalie report" map, one or both goalies): every shot that reached the goalie (goals, saves the
  game counted and saves it did not), with save rates overall and as the game counts them, by distance from the net
  (under 60, 60-120, farther) and by type (wrist or slap by how long the shot was wound up, 800 ms or more = slap;
  one-timers, pass shots, deflections, rebounds), and what happened after each save (held or whistle, rebound to the
  shooters, cleared by his team, loose). Human or CPU goalie (the user's community often takes the goalie by hand):
  `gctl` on each shot is 'human' when the defending goalie's record carries the controlled-player marker (+$62 bit
  $08) at the release, else 'cpu'. The release decides because control moves to a goalie by itself when he gets the
  puck (so a CPU save often ends with the human holding him); taking him is a B press with the puck loose or the
  other team's (nearly every such switch in the button captures). About five shots in the seven recordings were
  grabbed in flight and count as CPU. Shown, for teams a human played, in the goalie report, the goalie's card
  (game-counted shots, posts as saves, so they add up to his Saves) and shot tooltips. CGY-BOS: Boston's Moog
  3 saves on 7 human-controlled, 4 on 6 CPU. Shots carry `type`, `goalie` (roster index of the goalie faced), `gctl`,
  `after` (saves) and `rebound` (the same team's previous shot was saved and they got the puck back within 3 s).
- Passes (`passes`, find_passes): every pass animation ($0718/$078A; goalie $0366) whose player loses the puck, with
  where it ended: completed (receiver), one-timer, intercepted, failed, pass shot; `counted` = the game's passes-tried
  count rose with it. The game counts only targeted passes: B presses with no target and goalie passes are not
  counted (20 of the user's 62 in 2026-10-14_1540_CGY-BOS); 92-98% of the game's counted passes match one here.
  Shown on the player card and the "Passes" map. Faceoffs (`faceoffs`): drop spot, winner (the first faceoff count to rise
  after the whistle, up to the next stoppage or 6 s after the drop, whichever is later: the game credits whoever first
  takes the puck, 7.8 s later in one SNES scramble, 2.4 s after a drop whistled dead at 0.6 s in another; 2026-10-21, was 'within 6 s'; with the SNES drop flicker smoothed, steady_puck, matches the game everywhere) and zone (Home's view;
  |Y| < 100 neutral), split in the team stats. Icings (`icings`): touch-up icing - released in own half, crossed the far goal
  line untouched, whistle when a defender touches it (or play stops), faceoff back in that team's zone. Confirmed on the
  user's two in 2026-10-14_1540_CGY-BOS (Juneau, Sweeney, 2nd period); also finds Shanahan in capture6 (P1 1:44, unconfirmed). Shown as a team stat and a banner. Overtime is period index 3 ("OT"; 10 min).
  The helper's first live game (2026-10-14_1540_CGY-BOS, CGY 6-5 BOS in OT) was recorded, ended and converted correctly.
- Hits (`hits`, find_hits): every check that landed, thrower and target. The thrower from whichever byte counts checks
  thrown (+$11C original, +$102 hack ROMs); the target is the nearest opponent going down ($0DD8/$0D26) within 0.8 s,
  else the nearest opponent. On `capture5_league30` (hack ROM, which records both) every one of the 23 hits goes to
  the player the game says took it; team totals match the game everywhere. Player card: Checks, Hits taken, and
  Pen. minutes on original ROMs.
- Bumped off the puck (`bumps`, find_bumps, 2026-10-16; the user asked for pucks lost when a carrier and a defender
  rub into each other with no check delivered, and then for losses skating into a goalie, tracked apart). A skater's
  possession (held at least BUMP_HELD 0.15 s; shorter touches are crease scrambles) ends, not across a whistle, not
  by a shot or pass (a pass animation counts even when the pass list missed the pass: an intercepted pass the user
  caught), the puck not leaving faster than BUMP_FAST 70 (shot or flipped: Taglianeti's flip down the ice left at
  121; carried pucks go up to about 55), no poke check or hook by an opponent within 35 of the puck, he did not go
  down, and he does not have it back within 0.3 s. Then `kind`:
  'goalie' if the puck came within GOALIE_PUCK 15 of a goalie (his own or the other team's, `own`) from 0.15 s before
  the loss to 0.2 s after, with the carrier within GOALIE_BODY 33 of him (the user's: Samuelsson into his own
  Barrasso, P3 3:31, puck 12 / body 23; Lemieux into Moog, P2 1:45, 10 / 17; Lemieux P3 0:12, 14 / 32, the puck out
  on his stick, Juneau close too: the user judged it the goalie, a mix-up there 'not a disaster'); else 'skater' if an opposing skater
  was within CONTACT 17.5 in the 0.5 s before (bodies stop about 16 apart: opposing skaters spend thousands of
  samples at 16-17 and a handful closer) and no check landed on him within 0.7 s (the hit list; a lunge that did
  not land still counts). `next`: who had the puck next (opponent / teammate / himself / none = whistle first), `by`
  the opponent or goalie, `human` (skater kind) that opponent was a person's. Review of 2026-10-16_1314_BOS-PIT's
  first list: every verdict now matches (rows 1 flip and 3 pass gone; Jagr P1 2:05 "probably"); the goalie rule
  added Lemieux into Moog P1 4:37 and Samuelsson into Barrasso P2 4:45 (both confirmed); 33 instead of 25 added
  Stevens into Moog P3 2:56 (unreviewed) and turned three CGY-BOS skater bumps into goalie ones. Shown as a tag over the carrier
  ("Bumped off the puck" / "Lost it on the goalie"), team stats (Physical: pucks lost on contact, to the other team,
  pucks lost on a goalie), the card (Bumped off puck / Bumped puck loose / Lost puck on goalie) and the season page
  (team BMP and ONG a game; skater BMP lost · forced and ONG; summary VERSION 8). Turnovers are unchanged.
- Bobbled passes (`bobbles`, find_bobbles, 2026-10-16; the user: a pass the receiver's stick was in place for that
  bounced away instead): the first thing a pass hits (its speed changing by BOBBLE_KICK 50, hundreds) is a teammate
  skater within BOBBLE_NEAR 22 with no opponent as close (within his distance + 8); not when he played it (a shooting
  or passing move within 0.4 s: one-timers bounce the puck the same way), caught it (his within 0.1 s), an opponent
  had it within 60 ms (picked off), the puck was at the boards (a pass that missed), or the receiver is a goalie.
  Recovering it afterwards still counts (the user). The user reviewed 21 candidates in 2026-10-16_1540_CHI-TOR: the
  rule finds exactly the 10 real ones. That review also found the SNES one-timer swings $EF6E and $F020 (never with
  the puck; every "led to a one-timer" candidate met one), now in snes ACTIONS "shoot": SNES one-timers are found at
  last (game 2: 7 plus 6 failed against the game's 11 tried; counted shots still equal the game's in all three SNES
  games). find_passes now keeps one pass per player and release (a passing move in two pieces had listed 6 twice in
  2026-10-16_1528_TOR-CHI; no Genesis pass changed). The pass-count gap (2026-10-21): the converter had matched 178
  fewer passes than the game's passes tried across the recordings. The carrier often loses the puck a sample or two
  before his pass animation shows (goalies' passes too: the game counts a goalie's pass that has a target, through the
  same passto), and an opponent can have it on the very next sample; find_passes now looks from 120 ms before the
  animation and takes any change of owner. Now 4,416 of 4,449 across both folders (most of the rest in old project
  copies with no recording to re-convert). Each bobbled pass carries `bobble` {f, idx, x, y}: the passes map draws
  it to that spot with an orange bobble ring, then a thinner line on to its outcome (the user asked for that; the
  tooltip says "bobbled, then ..."). Also shown: a "Bobbled" tag over the receiver,
  team stats (Bobbled passes, under Pass %), the card, Help, and the season page (team BOB a game, skater BOB;
  summary VERSION 9). 1-11 a game in the recordings. On the Genesis, bobbles mostly come from short passes (50 units
  or less) or a long pass catching up with a teammate skating away from it, often bouncing straight back off him (the
  user; 28 of the 35 Genesis bobbles fit one or the other). Labelling bobbles by those kinds was tried and removed: the
  user wants them shown simply as bobbles.
- Pass direction and zones (`add_pass_shape`, 2026-10-16; the user: who passes a lot in the attacking zone rather than
  skating, who passes a lot in his own zone): each pass's `dir`, the puck's direction leaving the stick against the
  way the team attacks (away from its own goalie, `own_end`): 'forward' (within 30 degrees), 'diagonal forward'
  (30-60), 'sideways' (within 30 of straight across: a little forward or back still counts), 'diagonal back',
  'backward' (PASS_DIRS); `zone` (where it was passed from) and `toZone` (the bobble, catch, interception or where it
  stopped), 'def' / 'neu' / 'att' in the passing team's view (ZONE_LINE). BOS-PIT: 26 forward, 20 diagonal forward,
  26 sideways, 6 diagonal back, 4 backward; most passes stay in a zone (D>D 25, D>N 17, O>O 16, N>N 16, N>O 6).
  Season summaries (VERSION 10) per skater: `passDir` (zone x direction, 15), `passZones` (from x to, 9) and
  `puckZone` (game seconds with the puck on his stick in each zone, as the viewer's possession counts them: each new
  low of the clock, the clock being reset when it jumps up more than 3). Season page, Play style: "Passing by zone"
  (zone picker; passes, /GP, time with the puck, passes a minute of it - Oates 32 in the attacking zone, Roenick 3.7 -
  direction shares, passes out of the zone). Viewer: team stats group "Passing by zone and direction" (closed at
  first), the card's "Passes att / neu / def" and "Pass direction" (ahead / across / back), Help.
- Who carries the puck (2026-10-16; the user: some people carry with their wingers, some the centre, some the
  defence): the team's game seconds with the puck on a skater's stick by the position he was playing then (role at that
  sample, so line changes count right), as the viewer's possession counts seconds. Season summaries (VERSION 11), per
  team: `puckPos` (zone x LD, RD, LW, C, RW: 15) and `entryPos` (carried zone entries by the carrier's position);
  season.py `puck_seconds_by_zone`, `carried_entries_by_position`. Season page, Play style: "Who carries the puck"
  (zone picker; time with the puck a game, D / C / W shares, LD / RD / LW / RW shares, carried entries D / C / W),
  noting that equal use would be D 40%, C 20%, W 40%. Viewer: Puck control's "Carried by D / C / W", with "· LD / RD" and
  "· LW / RW" under it (2026-10-17, the user: each side's share of all carrying time, so the pairs add up to D and W). BOS-PIT: Boston
  32 / 16 / 52 (the left wing alone 122 s, 10 of 24 carried entries), Pittsburgh 35 / 23 / 42; CHI-TOR: Chicago
  21 / 33 / 46.
- Nets knocked off (`netsOff`, find_dislodged_nets, 2026-10-16; the user: any skater can dislodge either net, much
  more often on the SNES; an attacker knocking the other team's net off gets the faceoff moved to a dot just outside
  that zone, a defender knocking his own keeps it in the zone). Both readers keep `nets`: [frame, top x, y, bottom x,
  y] whenever a net moves (Genesis records 12 / 13, SNES objects 12 / 13; the game parks both at (0, 0) for a moment
  as a period starts, which is ignored). A net off (0, +/-268) until it is back; the game stops play. Side from the
  next faceoff (|Y| 40-100 on that side: attacker; 100+: defender), whoever: the nearest player of that side
  (goalie included) to the net as it starts to move; with no telling faceoff (period end, goal, centre) the nearest
  skater within NET_REACH 45. `goal`: the attackers scored within 2 s (Courtnall, P3 2:17: net off with the goal).
  The user's SDL16 game 2026-10-16_2018_PHI-VAN (single player, PHI Home; the first SDL16 game recorded live: ROM
  named SDL16 correctly): six, all of Vancouver's net, slid 29-41 units over 2.6-8.4 s; Smith, Courtnall twice,
  Damphousse (attackers, faceoffs at the neutral dots), Vancouver's goalie John Blue (faceoff in his zone), Fedorov at
  the P1 buzzer. None in any other recording. Shown: a banner (not for one that came with a goal), team stats
  "Nets knocked off (theirs / own)", the card, Help, season NET (team: theirs · own a game; skater). The viewer
  draws each net where the game has it (2026-10-16, the user agreed): `netsAt(f)` from match.nets. Overhead
  rink: the nets aren't baked into the rebuilt picture; `drawFlatNet` draws both every frame (in game units,
  between the ice and the players), so a loose net slides and its goal line shows empty. Rink picture: while a net is
  off, its painted net is covered from `netlessPicture` (built at load: the top net covered with the ice beside it,
  PAINTED_NETS.top [388, 150, 124, 70]; the bottom one, [385, 1285, 130, 75], with the netless top end mirrored about
  the red line, so crease and goal line line up), choosing the painted net shown at that end (mirrored past 90
  degrees), and the game's own net picture is drawn where the net is: NET_FRAMES front view at the top of the screen,
  from behind at the bottom (Genesis 405 / 406, SNES 406 / 407; SNES frames 406-408 now take palette 2 like the puck,
  `PUCK_FRAMES` 395-408, white and red instead of green and orange: SNES sprite libraries rebuilt), or a flat net
  without game sprites. Checked in headless Edge: Smith's (top, picture and overhead), Courtnall's P2 3:18 (bottom
  net pushed back to the end boards, picture; and turned 180). `&overhead=0` in the address shows the rink picture.
  Summary VERSION 13.
- Goal spots, shot speeds, checks that pay off, goalie giveaways (2026-10-16, the user asked for all four):
  - `add_goal_spots`: each goal's `net` {x, z, end}: where it crossed the goal line, x across the mouth as the shooter
    sees it (negative = his left, posts +/-20), z the puck's height (both systems). The game
    counts the goal a moment before the puck reaches the line and then puts the puck at a resting spot in the net, so
    the crossing is projected from the last two different positions before the line (consecutive samples repeat).
    Found for 60 of 72 goals; Genesis heights 5.7-13.2. Viewer: a little net (shooter's view, crossbar at 16 units)
    beside the goal banner's text and on each scoring-summary line, with a tooltip ("In the shooter's left, low");
    a goal without a height (none now) gets a dashed line over the net's height.
  - Shot speed: PUCK_SPEED_SCALE 0.015 game units a (real) second per unit of the shot list's `speed` (measured from
    loose pucks' movement: 0.0145-0.0155 on both systems; a 23000 shot = 78 mph). Viewer `shotMph`: shot tooltips, the
    card (average and hardest); season summaries `shotMphSum` / `shotMphN` / `shotTop` (the season keeps the max), the
    Skaters tab's SHOT MPH and TOP. BOS-PIT: Bourque 71 average, 99 top; Neely 34 (quick wrist shots).
  - `add_check_payoff`: each hit's `onCarrier` (the player hit had the puck in the 0.5 s before), `gain` (his team had
    the puck within CHECK_GAIN_MS 2 s, before the other team), `shotAfter` (an attempt within 5 s of the gain), and for a
    check on the carrier `goalAfter` (a goal within CHECK_GOAL_MS 8 s, the other team never having the puck): that goal
    gets the kind 'off a check' (8 in the recordings, 3-7 s after the check; without the carrier rule it was 13).
    Team stats (Physical: · on the puck carrier, · -> puck / shot / goal), card, season (team CHK->G, skater CHK->).
  - `add_goalie_giveaways`: a goalie's pass picked off (turnover 'pass picked off' whose giver is a goalie; not a
    poke check or a hit on him) and the other team scoring within GIVEAWAY_GOAL_MS 6 s with at most GIVEAWAY_PASSES 2
    passes, his team never getting it back: the turnover's `goalAfterFast`, the goal's kind 'goalie giveaway' (4 in
    the recordings, each 1-2 s after the pick-off: Moog twice, Joseph, Belfour). Goalie card, season GV->G (goalie),
    GK GV->G (team). Summary VERSION 14. None of the four reviewed by the user yet.
- Shot aim (2026-10-16; the user: "I really like adding where each shot was aimed"). Both games send every shot at
  one of nine points: SNES `doshot` (NHL94SNES disassembly) indexes `shotsets` ($9E:E43F, found from the code's
  `LDY #$0108` / `LDY #$FEF8` goal-side loads, then `LDA passdir; ASL; ASL; LDA #$9E; LDA #$E43F`) by `passdir` ($0D03);
  the Genesis code at ROM $C3B6 indexes the table at $C542 by RAM $BEDC. Same keypad grid on both: (0,12) (s,12)
  (s,6) (s,0) (0,0) (-s,0) (-s,6) (-s,12) (0,6) for directions 0 up, 1 up-right ... 7 up-left, 8 none; s = 15 SNES, 16
  Genesis; the second word is the height row (0 = no lift, else puckvz from distance and power, capped $1800). Then
  random scatter (doshot: none when gmode bit $0010 is set; under 201 units from the target only if a roll in
  16 + shotacc comes under 15; size grows with power, distance, poor accuracy, capped). The direction is the stick's
  SCREEN direction (checked at every person's shot in four Genesis and two SNES games: $BEDC / passdir = the stick, the
  same whichever end is attacked), so attacking down the screen the stick's left is the shooter's right, and up is
  always high: likely why SNES goals into the top net went in higher (people push toward the net), while Genesis
  shooters mostly held plain left / right (middle height) either way. Readers keep `aim` [frame, direction] whenever it
  changes (`AIM_DIR` / `PASS_DIR`, `AIM_TABLE` per system; Genesis only where fast.bin covers $BEDC, not capture1 /
  capture2); `add_shot_aim` gives shots and one-timers `aim` {d, x (shooter's view, as goal.net), z (row)} and goals
  their scoring shot's. Goals' aims and their projected crossing points agree closely (e.g. aimed (-16, 6), in at
  (-17.1, 6.0)), which confirms both. Viewer: shot tooltips ("aimed high, the shooter's right"), a dashed blue ring
  for the aim on each goal's net picture beside the yellow crossing dot, the card's "Aimed high / middle / ice";
  season summaries `aimShots` / `aimGoals` (3 x 3, rows high / middle / ice, columns his left / middle / right;
  VERSION 15) and the Play style tab's "Where shots are aimed". Early numbers: aimed high 7 goals in 20, middle 17 in 99.
- Zone entries (`zoneEntries`, find_zone_entries): the puck crossing a blue line (Y = +/-89) from the neutral zone
  into the zone a team attacks with that team last to touch it; 'carried' (on a stick), 'passed' (a counted pass
  across), 'dumped' (anything else; `recovered` if they got it back first). Hysteresis: the puck must be back under
  |Y| 83 before another. Icings are left out. `end` = when the puck left the zone (or a whistle); the viewer counts
  an entry as leading to a shot attempt if the team had one in [f, end]. Team stats (count, carried/passed/dumped,
  led to a shot), player card, and the "Zone entries" map (disc carried, diamond passed, hollow dumped, accent ring
  = led to a shot). capture6: Boston 35 (27 carried), 21 led to a shot attempt.
- Skating (viewer, `findSkating`): distance from straight-line moves over 0.1 s windows; top speed over 0.5 s of live
  play. A window restarts at a recording gap (> 150 ms), a new period, or a one-sample jump over 12 units (the game
  moving a player: bench steps, the box, penalty-shot set-up, period line-ups - these had produced 125 mph). Real
  seconds, 536/178 units per foot. Busy skaters go about 2 miles in a 5-minute-period game; top speeds 29-44 mph
  (the puck's slapshots come out at 80-95 mph on the same scale). Card: Skated, Top speed; team stats: Distance skated.
- On the ice (viewer, `onIceStats`): shot attempts and goals for/against while a skater was on (at the release or
  the goal), and plus/minus as the NHL counts it (power-play and penalty-shot goals count for neither side).
- Game flow (footer button, remembered; `drawFlow`): a strip over the footer, replay time across like the seek bar:
  each team's shot attempts as step lines in the team colours with goals as dots, power plays shaded (a team with a
  player serving, from the stat snapshots), played periods marked (the index going to 3 and 4 after a regulation
  final horn is not shown as OT). Builds up as the replay plays; hover gives the time, score and counts (only time
  past the replay's position, no spoilers); click seeks.
- Sound (2026-10-15): `sounds/<ROM crc32>.js` (made with the sprites when a game is converted; not in git) holds a
  ROM's sampled sounds as base64 8-bit PCM. Genesis (`genesis.build_sounds`): the 11 PCM samples the Genesis
  disassembly locates (puckget, pass, shotfh, shotbh, check, check2, hithigh, playerwall, crowdcheer, crowdboo,
  oooh: 8-bit unsigned, centred on $80, ended by zero bytes); all 63 NHL '94 ROMs in the ROM folder keep them in the
  same places. The horn, whistles, beeps and music are FM synthesis (would need a YM2612 emulator) and are not
  there. SNES (`snes.build_sounds`): the 42 BRR samples of the sound chip's upload blocks (decoded with the SNES
  filters), unnamed in the SNES disassembly, so numbered s01-s42; `snes.SOUND_ROLES` maps event names to them once
  the user has identified them by ear (empty so far). The playback rates are not worked out (set from the note the
  driver plays): 10 kHz and 16 kHz are guesses, adjustable in the viewer's sound panel (remembered per system).
  The viewer plays them as the replay passes their moments (`findSoundEvents`): passes, shots (forehand/backhand by
  the shooter's animation), puck pickups, checks (big hits louder, boards crash), goal cheers, post "oooh", boos at
  home penalties. Footer "Sound" toggle (remembered) and a panel with each sound, speed and volume. Game files carry
  the sounds.
- Heat map: a "Skating / With the puck" menu beside whose map (remembered; `&heat=puck` in the address). Skating
  (the default): where the skaters went, puck or not - a team's five skaters (goalies left out) or one player, while
  on the ice in live play (the user found a skater's puck-only map too thin: a defenceman carries it for under a
  minute a game). With the puck: where the puck was while that team or player had it (puck owner). A 5-unit grid of
  real time (the puck hidden at whistles is left out), blurred, scaled to the 97th percentile (skating maps with more
  contrast, power 1.6 instead of 0.7, since skaters cover the whole ice); both teams in their own colours (the busier
  team per cell), one team or player on a yellow-to-red scale. Filters beside it (not remembered; in the address as
  `&period=1..4` (4 = OT), `&strength=even|pp|sh`, `&puck=ours|theirs|loose`): the period; strength as seen by each
  team (players serving a penalty, not delayed calls, from the stat snapshots, as the game flow's power plays: more
  of theirs in the box = power play); and, for skating maps, who has the puck (that team: attacking; the other:
  defending; nobody: loose, by the puck owner). The time shown under the title is the time the filters let through.
  Both teams (2026-10-16) is drawn as the difference: each spot in the colour of the team that spent more time
  there, by how much (97th percentile of the gaps, power 1.4, small gaps faded out), so neither team hides the other.
  The footer wraps onto a second row when it runs out of
  room, and the seek bar keeps at least 140 px, a map on it included.
- Player card (2026-10-17, the user saw values run past the card's right edge): its two stat columns are
  minmax(0, 1fr), so a long value can't widen the left column and push the right one out; a stat whose label
  and value pass 21 characters takes the whole width (`.stat.wide`, its value wrapping), and short stats fill the gaps
  around it (grid-auto-flow dense). Checked in headless Edge on skater and goalie cards of 2026-10-17_2246_DAL-BOS.

## More team stats (2026-10-18)

The user picked eight things the match files had but the team stats did not tally (all in fillTeamStats, each with a
STAT_HELP explanation): Shooting: Posts and Own goals (into own net) when any, Wrist shots / Slapshots (G / att, by
`type`), Aimed shots (G / att) with · high / · middle / · at the ice (`aim.z` 12 / 6 / 0), Shot speed (avg / top mph,
shots and one-timers as the card); Advanced: Saves: held / rebound / cleared (the team's goalies, shots' `after`);
Puck control: Giveaways · picked off / lost and Takeaways · hit / poke / hook / steal (turnovers' `how`); Physical:
Body checks · shoulder / hip / cross-check (hits' `how`; unseen ones left out), Injuries caused when any. EA Specials
were already there (Advanced, Genesis games with an attempt). Five BOS-DAL games: aimed high 10 goals in 35, middle 25
in 90, at the ice 2 in 33. Checked in headless Edge on 2026-10-17_2246_DAL-BOS: every split adds up to its parent.

## Shots on goal by direction; the puck meeting a skater (2026-10-18)

The user's box-score database has about 10% more shots on goal going up the screen than down. checkpuckcoll: the stick
(puckstick) only plays a puck at height <= 5 with Zvel <= $200, within 14 (cstick) of the frame's hot spot (7 while
the puck's nopuck timer runs; a goalie 8); a shot (sf2shot) slower than 13000 ($32C8) is caught (puckglue; a goalie's
catch calls ChkShotStat), faster deflects (a2touchpuck clears the flag: never counted); passes / loose 13000 + 350 x
Stk. Recordings (13 Genesis games, shots and one-timers that reached the goalie): uncounted aimed at the ice 9/22, middle
21/189, high 2/61; people's aim going up high 35% / middle 53% / ice 12%, going down 16% / 59% / 25% (they push toward
the net). Predicted counted share 0.88 up against 0.83 down (about 6%), part of the 10%; but in the recordings middle
aims were uncounted 16% up against 7% down (unexplained), so they show no overall gap. Skater bodies (puckbody, circle 8,
not goalies, not a one-timer swing): puck above 16 ($10) skips all collisions; height <= 8 hits the body only when
distance^2 & $F == 0 (about 1 frame in 16); 9-16 always: bounce out from his centre at offset x 256, SPAcatch if slower
than $3000, FallDown if faster and above 12. Recordings (fast loose puck within 8 of a skater): 0-5 passed through 82%,
taken 10%, course changed 8% (470); 6-8 through 94% (35); 17+ over 100% (21). In GENESIS_SHOOTING.md 4.7 and GENESIS_MECHANICS.md 13.5,
GENESIS_GUIDE.md 6.

The same on the SNES (2026-10-18, NHL94SNES checkpuckcoll / _ccx, puckstick, puckbody, ChkShotStat): collisions only
with puckz < 16; skater stick: puckz < 5, puckvz < $100, within 14 of GetHot, d^2 <= $C4 (/4 while the puck's nopuck
runs); body: circle 8 (d^2 <= $40), puckz >= 8 always, lower only when d^2 & $F == 0; FallDown at speed^2 >= $9000000
and z >= 12, else SPAcatch. puckstick's limit is 10000 + (no shot flag: 700 x Stk) + 3000 when `position,x` is 0 or x
is passReceiverPlayerNum, but x is the puck there (curobj), whose position word reads 0 (707 of 707 samples): every
stick gets the 3000, and a faster puck always
deflects. Shots on goal as on the Genesis (puckgoalie / goalie puckglue call ChkShotStat; a2touchpuck clears $1000;
after a goalie's stick deflection the body box test runs but the flag is gone). The goalie's hot-area height window
(xg_snes RomData.hot): ready none, stick saves about 0-6, glove saves 7-15 (r6), one stick save facing down -2-8 r8
against 2-5 r2 facing up. Recordings (5 SNES games): uncounted high 6/29, middle 15/104, ice 2/14; aim going up high
49% / middle 46% / ice 5%, going down 2% / 88% / 10%; uncounted up 12/70, down 11/77; pass-bys < 5 high: through 81%,
taken 13%, course 7% (291); 5-7 through 6/6; 8-15 hit 5/5. SNES_SHOOTING 4.6, SNES_MECHANICS 6.2, 7.5; SNES_GUIDE 6.

Home / away and up / down (2026-10-18, the user: Home wins about 51% in their data): setplayer's HmAwBonus = team data
(+8 offset) byte 2, home high nibble added, away low nibble subtracted (byte 1: PP low nibble, PK high nibble); nhl94.bin
per team listed in GENESIS_MECHANICS 13.6 (average home +1, away -1.1). Faceoff roll 17/33 Home at equal timing. Camera
($BD18) lead over the carried puck toward the attacked net: up median 43 / mean 33.5, down 36 / 24.1 (9,330 / 9,872
samples, all Genesis captures). Home goes up in P1 and P3.

Checks by a person or the computer per skater (2026-10-18, the user: Bourque surely checks more than computer skaters):
the hit's `human` (the controlled-skater marker within 0.3 s, add_play_context). Card "Checks: person / CPU"; season
summary skater `checksHuman` (VERSION 19); Skaters tab CHK PERSON (person · computer). Documents games: Bourque 62
checks in 6 games, 27 a person's, 35 the computer's; Neal Broten 20, all a person's.

Shooting study (2026-10-18, docs/SHOOTING_STUDY.md; analysis/shot_table.py writes matches/shot_study.json, then
analysis/shot_study.py prints the tables): 13 Genesis games / 387 shots and one-timers, 5 SNES / 189. Exact-shot test
(the flight projected to the aim line within 2 of the aim point): a person's shots within 200 went exact 60/124 Genesis
(rule predicts 68), 25/49 SNES (22); beyond 200 none. Findings: goals don't depend on up / down; home and away shoot the
same for person-played teams (20% / 20%); backhands score more (21% against 14%, xG agrees: slower, less scatter);
rebound shots 8/17 Genesis; a person in net faces harder shots (xG 32% against 23%); off-wing shooters a little better.

Home / away x up / down (2026-10-21, the user asked for the four cells): analysis/shot_table.py now also writes
matches/shot_study_periods.json (each team's game seconds per period and direction) and a shot's `person_team` (the
team had a ctrl bit in most samples; BOS-WPG had people on both sides); analysis/home_direction_study.py prints
SHOOTING_STUDY's first section: per cell game minutes, attempts / shots on goal / goals per 5:00, rates, xG, uncounted
stops, aims, exact shots, and rate ratios with 95% ranges. 19 Genesis / 8 SNES games: every range includes 1.00; Away
going up (period 2) weakest on both systems; Genesis up / down shots on goal 0.89 (0.73-1.09); SNES home goals 1.52
(0.93-2.47). Home attacks up in P1 and P3, down in P2 and OT (all games).

Study part 2 (2026-10-18, analysis/direction_study.py, SHOOTING_STUDY.md part 2): count per team-period (Home goes up 2
periods, and a person mostly played Home, so raw up / down totals mix in the person's team). Genesis per period up /
down: shots on goal 3.8 / 4.3, goals 1.2 / 1.3, checks 6.9 / 6.4 (34 team-periods each): no clear direction effect
(about 100 whole games needed to see 10%). Home bonus visible: working ShA - 5 x rating +0.87 home, -0.78 away.
Faceoff count: away 88-77 (Genesis), 39-35 (SNES): the built-in home edge doesn't show (the count is first possession,
and mashing dominates).

## Screen sides by direction (2026-10-18)

Someone pointed out to the user that people (maybe the computer too) may favour a side of the SCREEN whichever way
they attack. season.py `screen_sides` (summary VERSION 18, per team `sides`: 2 x 19 numbers, going up then down, from
own_end: a team's goalie at -Y = going up): carrying game seconds by position (LD, RD, LW, C, RW) and by the puck's
half of the screen (x < 0 left), shot attempts from the screen's left / middle / right (SIDE_MIDDLE 20) and goals,
shots aimed at the screen's left / middle / right (aim.d 5-7 / 0, 4, 8 / 1-3: the stick on the screen) and goals.
Season page Play style: "Screen sides, going up and going down" (a row per team and direction). Viewer: team stats
group "Screen sides" (closed at first) with the same numbers live (`ends[f] === team` = going up), each a total and
· going up / · going down. The five BOS-DAL games together: aimed goals going up 7/36 screen-left, 11/34 right; going
down 11/32 left, 4/35 right: the shooter's right both ways, not a screen side (small samples).

## Deserve to Win meter (2026-10-18)

After MoneyPuck's (moneypuck.com/about.htm#meter; the user asked for it). tools/deserve.py (the season page) and
viewer.html deserveToWin (keep in step; checked equal on three games): exact, not simulated. Unblocked attempts with
their xG; without one FALLBACK (pass shot 0.19; shot / one-timer the system's average; deflection / other 0.25 flat,
because the converter finds those only at counted events, so their recorded rate is mostly goals); a team's shots
within FLURRY_MS 3 s = one chance (1 - product of misses); regulation goals as exact distributions; a tie goes to
sudden death: real OT flurries in order, then (game over) the unplayed OT (OT_SECONDS: Genesis 600, SNES 300, the
user) as a race at each team's regulation xG per game second; still level = tie. Mid-game (viewer before the last
frame): shots so far, no OT: deserved to be ahead. Viewer: Advanced "Deserve to win" and "· a tie", a dotted line on
the Game flow strip (home share = win + tie / 2, home up) and in its tooltip, Help. Season: summary team `dtw` [win,
OT win, tie, OT loss] (VERSION 20), standings DESERVED (2 x win + tie) and +/- DESERVED. The user's leagues give no
point for an overtime loss, so PTS is 2 x W + T too, and a game's two teams share 2 points. Recorded games:
Dallas 5-2 Boston 65% / 34% (Dallas finished above its chances), Calgary 6-5 Boston OT 45 / 48, tie 7%; Boston 8 points
against 8.6 deserved.

One-timer study (2026-10-18, analysis/one_timer_study.py, SHOOTING_STUDY.md part 3, GENESIS_GUIDE 7): Genesis 91
one-timers: goalie 10+ off the puck-to-net line at the strike 68% scored, 0-4 off 11%; pass moving the puck 40-90 across
47%, crossing the middle 18%, under 0.5 s in the air 33%; inside 100 units 44%, beyond 10%; xG agrees throughout. SNES 55,
no clear pass effect.

SNES goalie hold (2026-10-18, NHL94SNES puckgoalie): hold when |vx| and |vy| < randoma((2 + shotspd) << 9) + $2000
(shotspd = PkC for goalies), not pflags $1000; else bounce (velocity = offset bytes, y sign set against his Yvel); a
diving goalie lets puckz >= 5 through; save-rating lookups unused. Recordings (102 saves): faster component 17000+ held
at once 4/41, 8192-17000 28/45, under 8192 10/16. SNES_SHOOTING 5.4, SNES_GUIDE 11.1. SNES steals (puckstick .t1):
stick within d^2 < $25 of a carried puck; randoma(36 + Stk carrier - Stk stealer, makepde) < 3 -> deflect, both nopuck
Stk + 20; a goalie always steals, never robbed; no slot rule (SNES_MECHANICS 6.4).

Open nets (2026-10-18; the user: accuracy drops when the other goalie is pulled or far out). Code: ReadGoaliePulled
(tst.w tmgoalie of the SHOOTER's team; tmgoalie = -1 in a delayed penalty for the fouled team, and for a computer team
down 1-2 in the last minute of P3 after a faceoff outside its own zone: CPgoalie) is only used for the shooter's team;
shotdiradj aims high middle (passdir 0) when the goalie heads 44+ off the crease, 8 with none. So no penalty for an open
net; misses come from distance (never exact beyond 200, wide scatter), upward-only scatter (high aims clear the bar),
and the screen-direction aim. CORRECTION (the user: the misses were one-timers, Genesis only): shotdiradj gives
one-timers (and computer shooters) passdir 0, high middle, when |sum of CalcAngleOffset over both posts| > $2C, i.e. the
net's middle more than 22 units off the line from the puck to the goalie's predicted spot; target z 12, crossbar 13,
upward-only scatter: an exact one goes in under the bar, a scattered one over it (empty net, 40-60 units: about 60% vs
100% aimed mid-middle). Recordings: 10 such one-timers, 7 goals at heights 10-13, 1 over at 16 (2257 P1 0:57), 2 saved.
SNES one-timers follow the stick (not affected). GENESIS_SHOOTING 4.4, GENESIS_GUIDE 7. Empty-net chances by aim and distance from each system's scatter rule in
GENESIS_MECHANICS / SNES_SHOOTING 4.2 and the guides' shooting tips; recordings: 5 shots with the goalie far out or
pulled (an empty-net test is in NEEDS_FROM_YOU).

SNES penalties by move (2026-10-18; checkcheck, Bcheck, holdcheck, checkagr): R = (20 - GGSleft) x 16, asl.b for a
person, lsr.b within 40 of the puck, randomd0(R); check up -> $18 / $1A on 0, check down -> $1C / $1E on 0, poke / body
in front (always trips with OptPen on; off: a person's needs randoma8(16 + aggress - target legstr) >= 12) -> $22 under
5, hook / hold -> $20 / $28 on 0; breakaway -> $24 (PenShotChk). Recordings: 15 penalties (one code $30 unread).
SNES_MECHANICS 8.5, SNES_GUIDE 10.1.

SNES breakaways and injuries (2026-10-18): CheckBreakaway = carrier in his attacking half and no opposing skater
more than 4 nearer the goal (teammates ignored); StartBreakaway at the blue line counts it; doshot re-tests (a caught-up
breakaway ends: no breakaway goal); PenShotChk re-tests at a foul. Injury (FallDown): the carrier only, SPAfallback,
facedir & 3 == 0, hitter a skater, randoma8(150) x 2 < impact, clock running; setInjuryType $FFFD (period) or 1 in 7
$FFFC (game); roughing $14 with penalties on. SNES_MECHANICS 10.1, 7.9.

SNES one-timers (2026-10-18, asspassrec): request = a person's new A ($0080 in padnew) while waiting (B $8000 cancels),
or a computer team in the attacking zone (|Y| past $58) on RandomWord & $80; the swing (SPAonetimerf / b by Findhittype)
starts at once, tmOneTimerSwings counted; while SPAnum < $10, nopuck 10 and a strike when ApproxLength(blade - puck)
< 8: puckc = him, passdir = paddir (person) or 8, passspeed $24, tmOneTimers (clock running), a2touchpuck, doshot.
Recordings (pad C bit = SNES A): connected 0-590 ms after the press (median 199), failed swings ended median 465;
Genesis 0-870 / 585. SNES_SHOOTING 4.5, SNES_GUIDE 7.

SNES faceoffs confirmed (2026-10-18, analysis/snes_faceoffs.py): stage = 8 x the (frame, time) pair index of the
centre's current animation (assfaceoffpl SPAnum / 4 + 1, +3 for handed 0, table 0,8,16,0,8,16); winner from the puck's
Yvel after the drop (32 x dirtab + / - $800); 70 draws: home 36 vs 38.7 expected; stage diff -8 / 0 / +8: 20% / 48% / 74%
(model 28 / 53 / 78). doinput passes padnew, so a swing needs a new B press. People's stages 27 / 45 / 28%.

Goalie study (2026-10-18, the user's list; analysis/goalie_study.py; GENESIS_SHOOTING 5.5-5.9, SNES_SHOOTING 5.5-5.7,
both guides). Genesis C for a person's goalie (doinput_cbut): faces the puck, goaliesave's move, speed / 4, locked ~0.57 s
(pad stack 0.72); reach unchanged (15) except a pad stack (18, jumps 6 and slides toward the middle, away from his side:
shift by goalie x sign); in a save move the in-close hold quartering is skipped (computer goalies held 62/100 in a move,
32/89 standing). A person's goalie out of view ($74 / $64 from the camera) runs checkanim (assgoaliectrl). Person C
shots 7 goals / 19 (xG 0.21) vs 18 / 45 (0.37): too few. SNES: a person's goalie makes a save move while A ($0080) is
HELD (assgoalie .5x), every rethink, no shot needed; the save frames add a hot area 12-28 to one side (standing: body
box only), so on the SNES it does make him bigger. Genesis wind-up rule (checkanim): shot mode (sflags bit 3) with
|pucky| > 208 and the goalie |x| <= 20 -> goaliesave at once, only when bit 1 of the seconds left (gameclock $C468) is
clear; the ellipse widens to 34 x 26 during wind-ups. Recordings: 35 of 100 shots within 60 at computer goalies had an
early save (13 goals, 37%) vs 65 (8, 12%); 33 / 35 with the clock bit clear; 27 pad stacks, 22 / 23 slid toward the
middle; 11 / 11 such goals went in on the shooter's side. Positioning target x = halfway between carrier and puck
(TmpPuckX). Goalie lag behind the puck-net line within 30 of the goal line: 18 units at 110+ units/s across. SNES: no
wind-up save; a carrier in SPAshotf..$F020 skating mostly up / down zeroes the goalie's speed once (goaliestopped);
ellipse 26 x 20 -> 34 x 28 in a wind-up. Long slapshots (xg.py rules, recorded CPU-goalie states): power dominates (16-23%
from 120 out at 24000-28000, a few % below 20000), far ~ near only at 24000+; ShA doubles 10 -> 20% at 120; the user's
far-post claim not shown (asked for examples). Goalie pushed in with the puck: Genesis checkgoal takes a carried puck off
its carrier (nopuck 8) at the goal box, goalie included, so the loose puck can then be nudged in; SNES checkgoal returns
when puckc is a goalie. None recorded.

SNES computer positioning and line changes (2026-10-18, SNES_MECHANICS 12.1 / 12.4): every SNES assignment checks
possession at its top every frame (assreplace to the other side's job when the other team has the puck), so awareness
only paces spot re-picks; the Genesis waits for the tick. After turnovers, computer skaters skating up the ice turned
back a median 900 / 885 / 780 ms (D / W / C) vs Genesis 1159 / 1050 / 952 (466 SNES, 831 Genesis cases). Spots as the
Genesis except: assdefo y by puck zone (98 att, -78 neutral, -216 own, -98 offside); assdefd 40 behind the deepest
attacker (Yvel >> 5, only toward his net), -220 once past -190, check4check; asswingd y = puck y outside -78, -158 with
the puck in his zone, goal line behind it, -78 vs a goalie carrier or offside; asswingo neutral (100, 60 +/- 10);
assnearest waits at the blue line when the other goalie holds it. chk4lc as the Genesis (OptLine 1 = on on the SNES);
CompLine: PP / PK fresher unit, even strength rotation tables (3rd-period lead / trail variants), fallback first line
>= $F34 energy.

Blue lines and the step-out move (2026-10-18, analysis/blue_line_study.py, GENESIS_MECHANICS 12.5): positioning reads
the puck's zone (88; 78 for defending wingers) and possession; Genesis assdefo only while the puck is in the attacking
zone, else assdefd. Defending D sit 50 (SNES 40) behind the deepest attacker at DfA ticks, so a step-out draws them only
once the attacking forwards leave (asswingo / asscentero neutral boxes at their ticks); defending W / C come out with
the puck every frame. Recordings: 17 Genesis carries out and back in within 4 s, untouched; 16 under 1.2 s with the
deepest teammate still in the zone and the D unmoved (median 63 from their goal line vs 149 at plain carried entries);
the 1.8 s one (2219 P1 3:59) drew the D from 42 / 103 to 100 / 162; 8 / 17 shot attempts in 4 s (plain 53%). Offsides
off: the flag never sets; on: re-entry with a teammate 10+ inside flags the team, any touch past 104 is whistled.

## Live broadcast (2026-10-18)

The user asked for a URL others can watch live, "on par with clicking Play on a full match file". `tools/live_broadcast.py`
+ the helper's `--broadcast <channel> --bucket <bucket>` ("NHL94 Helper - Live.bat", user-specific, not in git):
- While recording, the helper sync-flushes fast.bin.gz every 2 s (LIVE_FLUSH_S); the broadcaster thread every
  INTERVAL_S 3 s (2026-10-19; was 5 with a full conversion of about 8 s at a game's end) asks its worker for an update:
  `export_match.py <recording> --live --name --out captures/_live_work/out` (in the exe `--export --live ...`), one
  process per game at below-normal priority, stdin "update" -> stdout "ok n" / "wait" / "error ...". The worker keeps a
  GrowingCapture (decompressobj over only the bytes fast.bin.gz / full.bin.gz grew by) and the system's MatchReader
  (genesis / snes: read_match split into feed(cap, final, count, checks_known) and result(); feed holds back the last
  0.5 s, which the rollback test needs), then runs export_match.analyse (everything after read_match) and writes the
  match. xg.py / xg_snes.py cache each shot's result by all its inputs. Checked: all 28 recordings convert byte for
  byte as before; feeding in 300-sample pieces equals one go (two Genesis, two SNES); the 5x test of 2219 WPG-BOS: 37
  updates, 0.12-0.5 s each (max 1.7), the last one identical to the final conversion; SNES 1934 BOS-PIT: 42 updates, up
  to 1.36 s at the end (result()'s read_penalties and goal scan run over the whole game), the live arrays a prefix of the
  final ones (the last 0.5 s held back). Then it uploads to s3://<bucket>/live/<channel>/: data/<game>/s<n>.json (whole match,
  every SNAPSHOT_EVERY 6 updates) or c<n>.json (a diff: per key {s} / {p, v} common-prefix tail / {d} / {x}),
  gzip with Content-Encoding, then live.json (no-cache manifest: status waiting / live / final, game, seq, snapshot).
  At start it uploads index.html (viewer.html with window.NHL94_LIVE = 'live.json'), the rink pictures / js and bench
  masks; sprites/<rom>.js and sounds/<rom>.js with a game's first update. After the helper's normal conversion the
  finished match goes up as the final snapshot. Uploads: boto3, else the AWS CLI (`aws s3 cp`).
- viewer.html live mode (window.NHL94_LIVE): polls live.json every 2 s, joins from the newest snapshot plus later
  diffs, applies new diffs and re-runs load() keeping the moment, the map's who and the highlights panel (30-40 ms a
  reload for a 15-minute game in Edge); plays liveDelay() (at least 6 s, 1.4 x the longest gap between updates + 2 s) behind the newest data and holds
  at the end instead of stopping; footer LIVE / Go live / Final button; the stats tab polls too; a game file saved
  from the live page has the live line removed. Help: "Watching live".
- Live smoothness (2026-10-21, the user: play got choppier as each game went on). Measured end to end (the live test
  of 2026-10-21_1147_NYI-BOS at 1x into a folder, served locally, the page watched in headless Edge over the DevTools
  protocol, every animation frame logged): drawing stays at 0.2-2 ms a frame all game; what grew was each update's
  reload, load() over the whole game (9 ms early, 35-38 ms late, half of it findSkating, then findLineChanges and
  findPossession) plus livePatch copying every list, every 3 s, with playback stopped: 27 frames over 50 ms in the
  last 4 minutes. Now findSkating and findLineChanges carry on from the last reload's samples (resumeScan: same game,
  same first and last-seen sample; checked equal to a full pass on a Genesis and a SNES game fed in four pieces),
  livePatch extends lists in place, and updates wait (livePending) until playback is within LIVE_LEAD_MS 1.5 s of the
  loaded end or LIVE_HOLD_MS 12 s have passed (at once when not following). Same test: 108 reloads instead of 169,
  8-13 ms each at the end, 9 frames over 50 ms in the last 4 minutes. The long holds at the end of the data in that
  test are the recording's own breaks (intermissions, pauses: no samples for 80 s at a time), not lag.
- Tested: `python tools/live_broadcast.py --test <capture> <folder> --speed N` (a recorded game fed in at N x into a
  growing gzip, uploads written to a folder; served with http.server, NHL94_LIVE_UNZIP since it sends no
  Content-Encoding): 2246 DAL-BOS at 10x, 12 updates, the page joined mid-game and played 11 s behind with all stats;
  snapshot + diffs rebuild the match exactly; final 5-8 equals the real conversion. The helper end to end with the
  fake emulator (tests/helper_live.py): 6 live updates and the final.

Posts (2026-10-18, the user): the card's "Posts" (his shots with result 'post', live-knowledge aware), season summaries
VERSION 21 (team posts / postsA, skater posts), season page Skaters POST and Team stats POST a game (· against). The
team stats already had Posts. The live launcher sets NHL94_HOME to Documents/NHL94 Viewer and copies the current pages
there first (the Python helper doesn't copy pages; the exe does).

Review of the user's two live test games (2026-10-18_1934_BOS-PIT, 2026-10-18_2006_CHI-LA, both SNES on
NHL94_Classic): shots on goal, goals, checks and faceoffs equal the game's; counted passes 45/50, 45/47, 62/65 (the
known gap). From them:
- SNES penalty shots: snes.View.on_ice needs each team's on-ice roster places to differ, and in a penalty shot the
  parked players (x = -240) can share one, so parked objects are left out of that test (433 samples: pre-faceoff
  moments). Replaying snes_2026-10-15_1755 through the helper (tests/helper_snes_penalty_shots.py) records both
  penalty shots. The puck shows during the shooter's run and hides after the shot (gmclock).
- add_own_goals skips penalty-shot goals and hidden-puck samples (a defender holding the puck at the whistle before a
  penalty shot would otherwise read as an own goal: Wesley in BOS-PIT, Steve Smith in CHI-CGY).
- Posts: a puck coming out from behind the net past its side isn't a post: both readers want |y| <= 268 and the puck
  not behind the goal line (268) in the half second before (28 posts over all recordings); shots on goal equal the
  game's everywhere.
- Goal heights projected above the crossbar (up to 13.9) are capped at 12.9.
- SNES puck frame 406 (a net picture) in the puck's frame word: the viewer shows the puck at rest for any frame
  wider than 12.
Not changed: Stevens' P3 4:52 goal had xG 0.0 (a person in net, emulated as the computer goalie); CHI-LA's 13
"lost it on the goalie" bumps are unreviewed.

### The local live mode for a stream overlay (2026-11-13)

For a league member streaming a Genesis series from OBS (as a netplay spectator): `nhl94_helper.py --live-local`
("NHL94 Helper - Stream.bat" in the exe's zip, `tools/stream_launcher.bat`) runs the same Broadcaster into a
FolderTarget at `<home>/live` (the helper's own server serves it: the live viewer at /live/index.html, told to unzip
the gzipped data itself), and sets `after_send` to `live_overlay.write`. After every update (and the final one) that
writes `live/stats.json` (both teams' numbers from season.summarize, so the same as the season page: shots, attempts,
xG, shooting and save %, hits, knockdowns, faceoffs, passes, power play, penalties, PIM, attack-zone time,
one-timers, breakaways, posts (with their summed xG since 2026-12-04, "3/1.1", row "Posts/xG"; all 121 posts in the
library's 97 games have an xG: SNES 100 worth 22.8, Genesis 21 worth 9.5), takeaways, giveaways; and the events: goals with tags, tying / go-ahead and the score,
big saves (saved shots of xG 0.30+), posts, big hits (upended, into the boards or the bench: about 7 a game; plain
knockdowns, about 40, are their own kind "hit"), injuries, penalties, giveaways that led to a goal, fights,
unanswered-goal streaks; the last 40 events but plain hits, and the last 10 of those) and `live/obs/*.txt` (one file
per number and team, the names, the latest events, the last goal / big save / big hit / penalty), each written to a
.tmp and renamed so a reader never sees half a file. `overlay.html` (bundled in the exe) reads stats.json every
second: `layout` panel / bar / ticker, `stats=`, `events=`, `recent=`, `scale=`, `side=`, `demo=1`; transparent
outside its box; new events highlighted 8 s. The streamer's step-by-step guide: `docs/STREAMING_GUIDE.md` (in the zip
as "Streaming guide.txt"). `tests/live_overlay_replay.py CAPTURE OUT [SPEED]` feeds a recording (fast.bin.gz and the
full-RAM snapshots, full.bin.gz, which the live converter also reads) into the pipeline at real speed and logs how far
behind play each update and each event is.

### Eight more overlay stats (2026-11-22)

The user, streaming a replay pack: more numbers on the panel. `live_overlay.story_stats` (live and replay alike; OBS
text files too): `deserve_pct` (tools/deserve.py on the chances so far: not final during a game, so the two sides don't
add to 100; final at the game's end: `team_stats(..., final)`, from build's status and the pack's last sample),
`big_chances` (attempts of xG 0.30+, goals / chances), `xg_per_shot`, `shot_kinds` (shots / one-timers / pass shots),
`manual_goalie` (shots on goal faced with a person on the goalie, saves / faced), `check_passes` (bursts at the
person's carrier answered by a pass that reached a teammate / bursts), `lead_time` (game time ahead, from the goals
and `game_seconds`), `turnovers_to_shots` (the summary's toShot: shots / goals against within 5 s (real) of a
turnover). Labels in overlay.html; both guides list them. tests/replay_pack_check.py now compares the pack's last
state with the finished game's build (82 of 82).

### The replay overlay: stats over a video of games already played (2026-11-13)

The streamer wanted a "virtually live" stream of the user's BOS-CHI series (four games, one RetroArch recording of the
session, 36:53, played at 100% from one press). The helper's recordings keep only live play, timed by their own clock,
with no clock-of-day time, so a timer started with the video would drift at the first pause.

- `tools/video_sync.py VIDEO MATCH ... --out timeline.json` finds each recording in the video by the camera. The
  recordings keep the camera every sample (Genesis $BD18 vertical, $BD1C horizontal); the video's rink scroll is
  measured frame to frame (phase correlation at 160x112, one ffmpeg pass, 55 s; cached beside the video as
  `.scroll.npz`): half the units, $BD1C reversed. 10-second stretches of camera movement are matched by normalised
  cross-correlation; each game is searched only where it can be (after the previous game, leaving room for the games
  still to come), and a best path (Viterbi) picks one consistent placing: within a game the offset (video - recording)
  only grows, each change costing 2 + 0.1 a second (camera pans after faceoffs look alike all over the video: shorter
  stretches and cheaper changes let runs of false matches win). Each step is put where the camera matches best and
  the video's left-out frames show the least ice; each run's offset is fitted as a line (the two clocks differ by
  about 0.06%). The game's frame counter $B03E doesn't step once a frame, so it can't be used. Found: every game in
  3-4 runs of 24-53 checks; the steps are 0.8 s at each period break (video frames the recording leaves out) and one
  5.3-5.9 s pause in games 1 and 2. Checked: a still a quarter-second before each of the 27 goals shows the clock one
  game second above the goal's and the pre-goal score.
- `tools/replay_pack.py TIMELINE OUT` builds the pack. `cut(m, f)` is the match as it stood at sample f (per-sample
  arrays cut; event lists kept once known: `known` / `resolved` / `f`; the game's stat snapshots; a season shootout
  only in the final), so season.summarize and live_overlay.team_stats give the live numbers; events from
  live_overlay.events of the whole match, each revealed when known (a big save or miss when the shot is resolved, a
  costly giveaway at its goal). replay_data.js: per video second the game and both teams' values (`keys`), per game
  the events with their video second. 2,210 seconds, 327 events, 770 KB, 50 s to build.
- `overlay.html` replay mode (`replay=1`): reads replay_data.js by a script tag (works from a local file), shows the
  state at the video time, `delay=` seconds behind, `offset=`. Video time from OBS's WebSocket 5 (`obs=` the Media
  Source's name, `obspw=`: Hello / Identify with the SHA-256 challenge, GetMediaInputStatus 4 times a second, so pauses
  and skips follow) or from the page's load (`t=` a start, for tests). Address choices are merged over
  `window.NHL94_SETTINGS`: the pack's replay.html is overlay.html loading `replay_settings.js` first (OBS's "Local
  file" Browser Source takes no address choices). The guide: `docs/REPLAY_GUIDE.md` ("Replay guide.txt").
- Tests: `tests/replay_pack_check.py` (the cut against the game's own goal and shot counters through every game, the
  final against the live build: 68 matches), `tests/replay_obs_ws.py PACK SECONDS:SCORE ...` (a stand-in OBS
  WebSocket with a password; headless Edge driven through its debugging port, since a fast-forwarded --dump-dom races
  the network; the overlay must follow position changes and refuse a wrong password).
- OBS's "Local file" Browser Source serves the page as http://absolute/..., not a secure context, so `crypto.subtle`
  is missing there (a page opened from a file in a browser has it): the user's first try in OBS stayed on "Waiting
  for a game..." while the same page in Edge followed the video, the challenge's hash throwing unseen. The overlay now
  has its own SHA-256 (checked against Node's on 308 strings and OBS's answer), shows "Connecting to OBS..." and any
  connection error; `tests/replay_obs_ws.py` also runs the page from a made-up host over http (no secure context),
  where the old page reproduces the stall. replay_pack.py keeps an existing replay_settings.js.
- `tools/make_replay.py VIDEO [MATCH ...]` does it all in one command (about a minute once the video's scroll is
  cached, the first pass a minute more): the games from the video's name (RetroArch's -YYMMDD-HHMMSS, the recorded
  Genesis games with match files that began while it ran) unless named; video_sync's timeline (<video>.timeline.json);
  checks that stop it before the zip (each run at one offset backed by 5+ matched stretches, every left-out stretch
  off the rink, the goals in order inside their games' stretches); a sheet of stills a quarter-second before each goal
  to look at; the pack and the zip (always the blank replay_settings.js). On the BOS-CHI video it found the four games
  and rebuilt the sent zip file for file; with a game from another day slipped in it refused (2 matched stretches,
  the left-out stretches on the rink).
- **The SNES** (2026-11-13, the user's TOR-NYI video, NHL94_Classic, 39 minutes, four games): the camera is the rink's
  scroll, Vscroll $0D39 / Hscroll $0CED (in the recorded RAM); Snes9x at 60.0988 frames a second, the video 256x224
  (measured at 128x112). Three things the Genesis didn't need:
  - The retail SNES moves its picture on every other frame (0, 2, 0, 2 ...): frame by frame the match found nothing
    (scores flat over the four direction choices). Both series are now averaged over 8 frames (`smooth`), on both
    systems (the Genesis scores rose from about 1.2 to 1.5, the same offsets).
  - The directions are found, not assumed (`calibrate`: the four sign choices on the first game's stretches): SNES
    (-, -); Genesis (+, -) as before.
  - The SNES pause and "Period Over" keep the frozen rink on screen, so "left-out frames off the rink" misjudged
    them. A step now goes where the video doesn't look like play (`play_like`: the rink on screen and scrolling
    within a quarter-second) plus, among those, off the rink (the Genesis' black period break); make_replay's
    check flags a left-out stretch only if it looks like play.
  - The recording can miss live play: game 2's clock jumps P2 0:46 to 0:36 between two samples, its timer not
    counting the 3.5 s either (the video has them). `clock_jumps` puts the step exactly at such a jump, and
    make_replay notes it (the panel holds those seconds, then catches up) instead of refusing.
  Result: every game in 1-6 runs of 5-69 checks; the 25 goal stills all within a game second of the goal's time;
  the overlay followed the SNES pack through the stand-in OBS. The Genesis video gave the same checks as before.
- **The placing search, corrected** (2026-12-02, the user's BOS-PHI series: six games, 62 minutes, game 3 paused nearly six minutes):
  make_replay refused its first try, games 2-6 misplaced. `video_sync.path` kept only the best history past a left-out stretch, so two
  false matches early in game 2 shut out every earlier place for good. Now the 60 best histories go on; a change of offset
  costs at most 10; the clocks may drift apart by 0.5% of the time since the last match (DRIFT, the runs' grouping
  too); and a step back of up to 12 s is allowed (the next stretch then starts where the last one ended). All 38 goal stills right; the three older videos all pass the checks, goals the same
  or nearer (TOR-EDM game 2's third period had been about 2.4 s late; TOR-NYI game 1 up to 1.4 s).
  The pause was then cut out of the video without re-encoding (a keyframe sits at the fade back in: ffmpeg `-c copy`, two
  parts, concat); the recording's netplay stall at the pause is 8.6 s longer than the shorter video, and all 38 goals are right.
- **The video's length** (2026-11-13): the pack keeps its video's name and length (replay_data.js `video`,
  `duration`); OBS reports the Media Source's length with every position (`mediaDuration`), and the overlay shows a
  warning under the panel when they differ by more than 3 s (another file, or one cut or trimmed). "About this
  pack.txt" gives the file's exact size too. tests/replay_obs_ws.py checks the warning both ways.

**The series line (2026-11-21, a streamer's ask for a TOR-EDM seven-game series):** replay_pack gives each game the
series before it (games won by each abbreviation, the pack's games in order), its winner (the last score in its match
file) and `end` (the video second its last stretch ends); the overlay shows "Series: EDM 3 – 2 TOR" under the score
(in the bar a "Series" item), in the current game's home / away order, adding the game's win once the video reaches its
end; only with more than one game; `series=0` hides it. The same session's pack needed one hand edit: video_sync had
put game 7's period break 19.7 s late (the stretch edge at the recording's 164.7 s, period 2 starting at 145.0 s), so
Klima's goal at P2 4:38 showed over the first period's 0:00; the timeline was split at the period start (the stills
then right). Six other goal stills (games 2, 3, 6) show the goal a second early: the panel about a second late there.

### Three more overlay stats, the goalie event and rink highlights in the video (2026-12-04)

Overlay stats `close_shots` (shots on and off goal from within 25 ft, and the goals), `own_zone_lost` (pucks lost in the team's own zone, and how many led to a shot) and `goalie_out` (shots with the goalie 5 ft or more off the line from the puck to the
middle of the net, the match file's `gOff`: out of position, not "off his line"); event `goalie_out`. `overlay.html` strips the label's words from the start of an event's text: a new kind whose label starts with another's ("GOALIE OUT", "GOAL") needs
its own entry in `split`.

`tools/rink_highlights.py VIDEO TIMELINE OUT.mkv [--show shots,net,goals,denied,broken,open,why,rebound,map,runs] [--from S] [--to S] [--stills FOLDER]` draws on the ice in a copy of a Genesis session's video (1280 x 896, the same length and sound): a ring where each shot was released with its
xG (what the user liked best), the open part of the net when the goalie is out of position, and a small rink with the goal's build-up during the celebration. `lost` (a cross at each puck lost in the own zone) is off by default: the user found it unclear to a viewer why those were marked. Good defence (the user's idea): `denied`, one-timers that never came (a pass cut off on its way, or a swing that met no puck), with the chance one would have had as a range (`would_be`: the goalie as he stood, and after the time the puck still needed), shown when the middle is 40% or better: 16 in the six BOS-PHI games; `broken`, breakaways and rushes with one defender back ended by a check, poke or steal before any shot: 13 (of 118 breakaways and odd-man rushes 67 led to a shot). The camera comes from each
frame (`analysis/vision/camera_track.py`), the moment from matching the recorded camera movement to the video's within 5 frames (a search of 75 moved six of 297 highlights to false places, up to 53 frames off).

Added 2026-12-04, from the user's verdict on the samples: a puck sent from the shooter's own side of the ice gets no percentage unless it goes in (10 in six games); no broken-up rush in a period's last 2 seconds.
`tools/rink_extras.py` holds five more kinds (on by default: the user liked them all): `open` (after a shot of 25% or less, a teammate with a clear lane whose one-timer would be at least 25 points better and 40% or more; times 0.82,
the share of 354 people's passes in the attacking zone that arrived with every opponent 22 or more off the line; 3 in six games), `why` (one reason a goal went in, with the shot's chance, on the goal panel; nothing screens a goalie in this game, so
that isn't one), `rebound` (a loose puck in front after a save with an attacker on it and no shot within 3 s (real)), `map` (the period's shots from 0:00 to the next faceoff, where there are 6 s (real) or more; at the game's end the three stars alone for 3 s (real), the last period's or overtime's, then the whole game's, timed back from the game's menu, 17 s after the horn; "tries", as the game's
own page counts only shots on goal), `runs` (4, 6, 8 or 10 shots on goal in a row; 3:00 of the game clock without one, as 2:00 came about five times a game).

**Two gaps in the shot list** the highlights showed up (`find_shots`, 2026-12-04; 34 of 97 games changed): a pass at the net that came off the goalie to anyone but him had been an intercepted pass, now a pass shot (mostly tiny chances); and a
one-timer whose puck's place lagged its speed by two or three samples had become a shot of kind 'other' with no xG (about 14, most of them goals), now a one-timer.

## Quirky Events (2026-10-19)

The user asked for the game's oddities in their own team-stats group, "Quirky Events" (viewer fillTeamStats, STAT_HELP,
Help "Quirky events"). export_match `add_quirks` (after add_tapestries; Genesis only): goal kind 'five-hole' (in the second
before the goal the loose puck at height <= 5 passed within FIVE_HOLE_NEAR 7 of the defending goalie's centre while he was
in $021E / $01EC: GENESIS_SHOOTING 5.5's blind stick ring), 'goalie bobble' (the defending goalie held it in a shoulder
save $148E / $14C0 in the 2 s before, nobody else after: 5.3), pass `rocket` (leaving faster than ROCKET_SPEED 26000, not a
pass shot: 6.1), `runaways` [start, end, team, roster index, top] from genesis MatchReader's new `fast` ([frame, record,
speed / 100] for a person's skater with pflags bit 0 over 12000), kept above RUNAWAY_SPEED 15500 (3.4). On-ice tags
"Rocket pass" and "Runaway!", goal tags "through the legs" / "shoulder-save bobble". Found: ANA-ATL goals P1 2:48, 2:11,
P3 2:24 five-hole and P3 4:00 bobble (exactly the user's); runaways 2149 BOS-WPG, 2158 BOS-WPG and a new one in 2219
WPG-BOS (15,900); rocket passes 0-5 a game; no five-hole or bobble goal in any other recording.
SNES side (analysis/snes_runaway_study.py, SNES_MECHANICS 3.3 / 6.1): the same friction-off flag (pflags bit 0, table .22)
exists, set only by asspassrec and cleared by any stick touch (puckstick), the wait ending, assnearest and faceoffs;
FallDown never sets it: 791 stretches in eight games, median 0.3 s, max 2.7 s, fastest 10,156, so no runaways (15 games
by 2026-10-21: 1,683 stretches, max 2.9 s, fastest 11,553 for 0.6 s). Pass
lift = distance x 8 (median peak 1.4 at 100-149 units, 3.3 at 200-249); no rocket pass, through-the-legs or bobble
(already in SNES_SHOOTING 5.1 / SNES_MECHANICS 6.1).

## Diagrams (2026-10-19)

The user asked for visuals of the mechanics. `tools/make_diagrams.py` draws SVGs into docs/img, to scale from the game's
numbers (white background, so they read on GitHub's light and dark themes): saves_reach (reach 12 / 15 / 18 against the
mouth), through_the_legs_goalie (renamed from through_the_legs.svg so GitHub shows the new version at once; body 13, blade (11, -2.3), the 8-14 ring, the puck a frame at 22,700), aim_points_genesis /
_snes (both attack directions; SNES post band 17-22), shot_scatter (doshot's s by distance for working ShA 0-30, exact
chance), faceoff_timing (the 18-frame swing, average value 176 / (18 + gap), the win table). Placed in GENESIS_GUIDE 4, 6,
12.1, 12.2; GENESIS_SHOOTING 4.1, 4.2, 5.1, 5.5, GENESIS_MECHANICS 9.1; SNES_GUIDE 6; SNES_SHOOTING 4.1. Rerun the script after a number
changes. Second set (the same day): weight_bug (CCStart's knockdown number by weight difference, person 240 wrapping in a
byte vs computer 120), shoulder_bobble (ghighr / ghighl hold points, top vs bottom net), rocket_pass (passtoa0 speed vs
distance at an ideal 15,000), computer_positions (asswingo / asscentero / assdefo boxes by puck zone), rink_feet; in
GENESIS_GUIDE 9.1, 12.1, 8, 14 and both guides' Distances and speeds, GENESIS_MECHANICS 7.2, GENESIS_SHOOTING 5.3, GENESIS_MECHANICS 6.1, 12.2 and both
mechanics' Units. Third set: one_timers (press-to-strike ranges both systems; Genesis scoring by goalie offset, pass
across, distance from SHOOTING_STUDY part 3), faceoff_directions (dirtab x 32 + 2,048 toward the winner's end, the five
random directions), penalty_chances (Genesis 5 / R, R = ((40 - Agr) / 2) x 13, person x 2; SNES 1 / R with the person's
byte wrap, Agr 12 every hit), flip_spots (OneTimerTarget spots, goal-mouth box, over-the-glass strips); in both guides'
7 and penalties sections, GENESIS_GUIDE 4 and 8, GENESIS_SHOOTING 4.8, GENESIS_MECHANICS 6.3, 8, 9.2, SNES_SHOOTING 4.5, SNES_MECHANICS 8. Fourth set:
through_the_legs now overlays the game's own frame 480 (the butterfly, $021E) at 0.6 opacity, the blade at its real hot
point (9, -2) from the ANA-ATL goals (`sprite()` reads sprites/<rom>.js here or in Documents; GOALIE_PALETTE is that
game's Atlanta away palette; without a library the diagram draws without it: so a fresh clone can regenerate the
others); empty_net (MECHANICS 4.2 tables, both systems), computer_defence (assdefd / asswingd / asscenterd spots for
three puck positions); in both guides' shooting lists and both mechanics 4.2, GENESIS_GUIDE 14, GENESIS_MECHANICS 12.2. Fifth set: the game's own goalie frames on saves_reach (gready
facing down, 419) and shoulder_bobble (ghighl 667 facing down / 659 facing up; hold points from HotList (+10, +14) and
(-9, +14)); snes_flip (DumpInTarget spots and Passing scatter) in SNES_GUIDE
8.2 and SNES_MECHANICS 6.3. Sixth set: early_save (the wind-up rule with gstackr frame 454, its body
test 6 to the slide side, reach 18, the seconds-left bit-1 strip, recorded rates) in GENESIS_GUIDE 6 and GENESIS_SHOOTING
5.6; open_net_one_timer (the sightline test and the high-middle aim under the bar, the 4.4 table) in GENESIS_GUIDE 7 and
GENESIS_SHOOTING 4.4. Frames 453 / 465 are the pad stacks' first (upright) frames, 454 / 466 the sprawls (left / right). Seventh set:
puck_meets_skater (frame 1 standing facing up, blade (-4, +20) from HotList; skating with the puck 24-28 ahead; the 22 walk
band, the stick's 14 ring with the part past 22 untested, body 8, the height bands) in GENESIS_GUIDE 8 and GENESIS_MECHANICS
6.2; penalty_shot (the Genesis stages with the code's bugs under them, the SNES retake) in both guides' and both mechanics'
penalty-shot chapters. SNES set (2026-10-19, the user: whatever SNES graphics are missing): snes_saves
(six goalie frames facing down from NHL94_Classic in Toronto's away colours, SNES_PALETTE; body box -11..10; each save
frame's hot circle and height band from xg_snes RomData.hot: ready 546 none, glove 547, stick 606, pad stack 581,
butterfly 732, sprawl 780), snes_shot_scatter (doshot with passspeed = speed / 136, a 15,000 shot), snes_hot_cold (shown
18n +/- floor(3|b| / 4) squashed under 50 vs played: maxed for b < 0), snes_goalie_hold (puckgoalie's hold chance by the
faster component and PkC, recorded rates); in SNES_GUIDE 1.2, 6, 11.1 and SNES_MECHANICS 2.5, SNES_SHOOTING 4.2, 5.1, 5.4. sprite()
takes a palette and library list.

## Advanced stats (2026-10-16)

As the NHL's analysts count them, from the shot list, goals, faceoffs and who was on the ice (role and roster at the
release, the goal or the drop): Corsi (CF / CA: every shot attempt in the shot list), Fenwick (FF / FA: those not
blocked), shots on goal as the game counts them (SF / SA: `counted`, or a goal), goals (GF / GA), PDO (on-ice
shooting % + save %, x 100), zone starts (faceoffs on the ice for, in the team's attacking / neutral / defensive zone;
faceoff `zone` is in Home's view) and OZS% (attacking over attacking + defensive), and CF% rel (his CF% minus his
team's while he was off the ice). Even strength = as many players serving penalties on each side (`penCount` /
`penalty_counts`, from the stat snapshots). Viewer (`onIceStats`, idx null = the team): the card's Corsi, CF%,
Fenwick, FF%, CF% rel, PDO, zone starts, OZS%; team stats' "Advanced" group (CF% and FF% all and even strength, PDO).
Season summaries (VERSION 3): per skater `oi` / `oiEv` ([CF, CA, FF, FA, SF, SA, GF, GA]), `zs`, `bench` / `benchEv`
(the team's numbers while he was off); per team `adv` / `advEv`; the season page's "Advanced" tab (teams and skaters,
all situations or even strength). capture6: Boston CF 28-17 (62%), PDO 98.2 (31.6% shooting + 66.7% saving). With
line changes off (the online leagues' usual setting) a skater's on-ice numbers are mostly his team's, and CF% rel is
blank for players who never left the ice. So the card shows the on-ice block (Corsi, Fenwick, CF% rel, PDO, zone
starts) only for a team that changed lines: more than 12% of its skaters' ice time beyond its five busiest (without
line changes the game still sends out power-play and penalty-kill units: 0-7.4% in the recordings; with: 15-55%).
The season tab leads with individual numbers (iCF, iCF/GP, on goal %, S%, share of the team's attempts and of its
goals) and keeps on-ice columns behind "On-ice stats (for leagues with line changes)" (remembered).

Shot context (2026-10-16; EA Special naming 2026-10-16, `add_shot_context` in export_match.py, after the other event lists; every other field of
all eight re-converted recordings unchanged): each shot's `danger` - 'high' within 60 units of the net and no wider
than 50 (about 20 ft; 20 of 60 such attempts scored in the recordings against 14% of the rest; 50 x 40 scored 38% but
held one attempt in seven), 'medium' within 100 and 70, else 'low'; `assist` (a shot assist: the last pass before the
shot, completed or one-timed to the shooter within 4 s, the other team never having the puck between); `flip` /
`afterFlip`: an "EA Special", the user's Genesis community's name (after the player "EA" who invented it, not
Electronic Arts) for skating down the side, usually a winger, flipping a wrist shot on goal so the goalie bobbles it
and is pushed back, then the shooter or an onrushing teammate scores into the open part of the net. `flip` marks an
EA Special attempt (the user's definition): a wrist shot (never a slapshot: goalies hold those far more often) from
within 70 units and at least 20 off the middle, shot at a goalie in position - within 12 units (EA_GOALIE_LINE) of the
puck's line to the net at the release (on the saves in the recordings he stood 2-15 off it; on wrist shots that went
straight in, 15-51) - and saved, so not a try to score directly. `afterFlip`: the same team's next attempt, later
and within 2 s, from within 65 units. An attempt followed by a goal is an EA Special; the goal gets the kind "EA
Special" (a goal tag, like one-timer). From 2026-10-16_1314_BOS-PIT (the user's deliberate ones: P3 4:26 Oates, flip
saved, Oates scored 0.8 s later; P2 4:26 Oates, flip saved, Pittsburgh's Taglianeti collected it and put it into his
own net, an attempt only): "from the side" is an angle, at least 20 off the middle and 0.4 x the distance, up to
EA_MAX_DISTANCE 130 (those two came from 94 and 120 units, the faceoff dot and the half-boards); and a rebound a
defending skater had is not a success. The user then reviewed the whole game and listed its 14 attempts: the rule
had found 12 of them and nothing else; it missed two flips judged blocked (Juneau P1 4:51) and wide (Oates P1 4:26),
so any result counts but a goal straight from the shot; and the user added that the shooter must not be skating away
from the goal (toward his own end; standing is fine): EA_BACKWARD 50 units/s over the half second before the release
(Sweeney's real one drifted back at 30; Juneau's P3 4:09, not one, skated back at 80). With those the rule finds
exactly the user's 14, one of them an EA Special. The user ruled out the last two in the older games, giving two
more rules: not moving out toward the side (EA_OUTWARD 15 units/s; CGY-BOS OT 9:02 went from in front of the net
toward the side at 59, every real one moved in toward the middle at 9-81) and a set play, not a scramble (carried
at least EA_CARRIED 0.6 s; capture6 P2 0:08 shot 0.3 s after winning a loose puck, the real ones carried 0.9 s or
more). Now every reviewed shot reads as the user judged it: 15 attempts (14 in BOS-PIT, capture3 P2 3:59 Oates),
one EA Special. Genesis games only: the SNES goalie saves differently and is not pushed back
by a wrist shot (the user). `eaDive`: the goalie went into his dive ($02F4) within 2 s after the save, as Genesis
goalies often do on an EA Special (diving for a puck he is nowhere near, out of the play for a couple of seconds); a
detail, not a condition (none of the recordings' attempts has one). Only a person's skater makes an attempt (the
user: the computer never tries one): the shooter carried the controlled-skater marker (`ctrl`) at the release or up
to 6 samples before; the rebound may be anyone's. Always a forehand (the user): the shooter's last shooting animation
before the release is the forehand $07FC (genesis ACTIONS "forehand"; $092E is the backhand), from his forehand side
as the attacker sees it (right-handed, drawn mirrored, from the left; left-handed from the right); and not a
follow-up (no attempt by his team in the 3 s before). The user reviewed the nine attempts the rules found before the
last three: one real (capture3_bos_la P2 3:59, Oates, "not the best example but it meets the criteria"), the rest
rebound put-backs (CGY-BOS P2 4:42 and 2:22), breakaway or skate-in dekes and shots (capture1 P1 2:57, capture6 P1
2:36, P1 1:17, P2 0:26), a plain shot on goal (capture6 P1 4:33) and a backhand from in front (capture6 P2 2:27);
with the three rules only
the real one is left. The breakaway dekes were also skated in faster (about 125 units/s against 69), not used yet with
one real example. Ciccarelli's goal in capture2_away (P1 14:28), which the user called a good example of the play,
was the computer's (Detroit; the person played Philadelphia), so no EA Special is in the recordings yet; each turnover's `shotAfter` / `goalAfter` (the gaining team's attempt within 5 s,
no whistle between). Expected goals was put off until there are thousands of shots (about 250 now).
Shown: shot tooltips (high danger, rebound, flip, set up by), the card (High-danger att., Shot assists, Rebounds,
Costly giveaways), team stats' Chances group (high-danger and rebound goals / attempts, EA Specials when any,
attempts off a pass, turnovers -> shot against), the season Goalies tab (HD SV%, Reb%: saves that gave a rebound),
and the Advanced tab (a "Chances, rebounds and turnovers" team table: HDCF, HDCA, HDCF%, HDGF, HDGA, HD SV%, rebound
goals, rebounds allowed, EA Specials, attempts off a pass, turnovers -> shot, zone entries carried / all and how many led to
an attempt; skater columns HD att, HD G, Shot ast, Reb G, EA Sp., Costly GV, Entries, Entry->shot). Summary VERSION 4.

Play context (2026-10-16, `add_play_context` in export_match.py, after add_shot_context; all other fields unchanged):
- `human` on hits, penalties (at the foul, `called`; else in the 3 s before the listing), shots and passes: the player
  carried the controlled-skater marker (`ctrl`) within 0.3 s. The person always has the puck carrier (the user; a
  very rare Genesis glitch aside), so shots and passes are the person's; checks and penalties are where the computer's
  skaters show (capture6 Boston: checks 23 person / 15 CPU). The user found tracking defender switches useless and
  penalties drawn not worth it.
- Shot `origin`: 'rush' (within RUSH_MS = 5 s of the team's zone entry, puck still in the zone), 'zone' (later in that
  stay: sustained pressure), 'faceoff' (no entry: off a faceoff in that zone, no whistle between), 'other'. About
  three quarters of attempts are off the rush in NHL '94.
- Zone entry `odd`: [attackers level with or ahead of the puck or up to 60 behind it, defenders back between the puck
  and their net] as the puck crosses the blue line; an odd-man rush is a carried or passed entry with more attackers
  than defenders and at least two (1-on-0 is a breakaway; a dump-in leaves the attackers behind). Boston had 25 in two
  games; the user finds about 12 a game plausible, the CPU defending so poorly (not reviewed rush by rush).
- Shot `wrap`: from within 45 of the middle near the goal line, the shooter having had the puck behind that goal line
  in the 1.5 s before (one goal in capture5).
- `m.habits[team]` for each team a person played (pad / pad2 with padTeam / pad2Team): minutes of live play, A / B / C
  presses (rising edges), bursts (C without the puck, $0C5E: speed burst and check lunge in one), checks landed by the
  controlled skater, poke checks and hooks with the takeaways they made, the goalie's dives and the time a person had
  the goalie (hooks not known on the SNES).
Shown: shot tooltips (rush / sustained / faceoff, wraparound); viewer team stats groups "Chances" (once "How chances were made"), "Person
vs computer" (checks, penalties, saves with a person / the CPU in net) and "Controller (whole game)"; season summaries
(VERSION 5: persHits, persPen, origin, oddMan, wrap, habits, humanPasses, pass `pairs` "passer>receiver": [passes with
a receiver, completed, shot attempts off them] - a picked-off pass has no known target - and `shotMap` per team:
[x, y turned to attack up, result letter, goalie faced, type, flags r rebound / e EA Special rebound / h high danger /
x wraparound]); the season page's "Play style" tab (how chances were made, person vs computer, controller habits, the
passing network of the picked team or My team) and, on the Goalies tab, "Where goalies get beaten" (every shot that
reached a goalie or a team's goalies on the half rink, goals in red, and goals and SV% by type, high danger, rebounds,
EA Specials, wraparounds).

## Layout and help (2026-10-16)

From a review of the pages at 1920x1080, 1366x768 and phone width (the user chose all four changes):
- Viewer side panels: `clamp(256px, 19vw, 340px)` wide, from the top; the team stats in collapsible groups (click a
  heading; `closedGroups`, remembered; Physical, Person vs computer, Controller, Passing by zone and direction and
  Screen sides start closed).
- Team stats groups, reordered 2026-11-09: Shooting (outcomes, shot kinds, aim and speed, breakaways and penalty
  shots, then tapestries and own goals), Advanced (Corsi, Fenwick, PDO, xG and its break-downs, Deserve to win, time
  leading / tied / trailing), Chances (high-danger, rebounds, attempts off a pass, turnovers into shots, EA Specials,
  then where attempts came from: rush, sustained pressure, faceoffs, odd-man rushes, wraparounds; `playRows(f, list,
  'chances')`), Goaltending (Save % from the game's counts, what became of saves, the goalie off the shot line),
  Puck control (possession and its zones next to the game's Attack zone time), Passing by zone and direction,
  Physical, Special teams (power play, shorthanded goals, penalties, PIM), Person vs computer and Controller
  (`playRows(f, list, 'people')`), then Screen sides and Quirky Events.
- Footer in three groups: playback (Play, seek, time, speed), the Map menu and its filters, then Game flow,
  Highlights, Clip, Save game file and "&#9881; View": a menu with the on/off switches (Game sprites, Event tags,
  Overhead rink, Follow the puck, Sound with its settings, Live knowledge), moved out of the footer and the on-ice
  toolbar (which keeps rotate, zoom and reset). Sound is a checkbox now (`showSound`).
- Phones and windows under 900 px: the rink on top (64vh), tabs Lineups / Team stats / Scoring under it (`showPane`,
  remembered, `&pane=` in the address) showing parts of the two lineup panels (CSS on main.m-*), the footer compact
  and stuck to the bottom. Headless Edge will not lay out narrower than about 490-500 px: screenshots at 412 are
  cropped, so check at 504.
- Phones, fixed 2026-10-17 (the user, on Android, could not find the stats): the rink (touch-action none) took every
  swipe, so the page could not be scrolled down to the tabs; it is now pan-y unless zoomed in (`applyView`). Tapping
  a tab scrolls it into view. Lineup rows open cards on `pointerenter` from a mouse only: a tap's emulated mouseenter
  opened the card and its click closed it again. A tap or click outside the card and rows closes it; #popover keeps
  to the screen (max-height, scrolls). Checked in headless Edge at 504 px with simulated taps, then by the user on
  an Android phone (game files from an S3 bucket): works. iPhone not reported yet.
- Two tabs (2026-10-18, the user: the view can feel cluttered): View menu "Stats in a second tab" opens this page again
  with `layout=stats` (body.layout-stats: no stage, game flow or footer; the lineup panels side by side; header note
  "Following the rink tab") and puts this tab in layout-rink (no side panels). The stats tab follows the rink tab's
  clock: draw() calls sendTime (postMessage to the stats window, 10 a second while playing, on any change otherwise),
  which works between game-file tabs from a folder too. The stats tab says hello to window.opener until it hears the
  time (so reloading either tab reconnects); a stats tab without its own match is sent the match object. "Stats back in
  this tab" sends 'bye' (the stats tab closes itself). `&layout=rink` / `&layout=stats` in the address. Checked in
  headless Edge: the rink layout, and the stats layout in a test page standing in for the rink tab (match handed over,
  time followed); not yet two real tabs.
- One bar on the games list and the season page (NHL '94 Viewer, Games, Season stats, Help); the viewer's scoreboard
  has "&larr; Games" (hidden in a shared game file) and "? Help". The games list shows each game's system and ROM name
  (from /api/season) and keeps recordings under a minute (save-state previews, tests) in a closed list below. The
  season page's filters stack on phones.
- Help (`#help` in viewer.html, so it is in game files too; `viewer.html#help` from the other pages, `showHelp`):
  getting started, watching a game, maps, highlights / clips / game files, season stats, a glossary of every stat,
  community terms (EA Special, pass shot) and troubleshooting, with a contents list and a search that keeps matching
  entries. Keep it in step with the features.

Time units (2026-10-16, the user's rule): every time in the stats is game-clock time except skating (distance, top
speed: real time, so mph are real-world) and the controller's rates (presses / bursts a minute of live play: real
time). export_match.py `clock_ticks(m)` is the one rule for game seconds (a new low of the clock in the period, at
most 3 at a time; a set clock or a blip back up is not play; the viewer's findPossession is the same) and
`game_weights(m)` gives each sample's game milliseconds (each tick shared over the samples it took, by real length;
a long wait before a tick only shares its last 1.25 typical game seconds; nothing while the clock is stopped; they add
up to exactly 900 s for a 15-minute game). Moved to game time: goalie control time (habits.goalieSeconds), heat maps
(viewer: `gameWeights`; season heat files HEAT_VERSION 2). Already game time: possession and its zones, with the
puck, carried by D / C / W, ice time, attack zone, penalties.
Attack-zone possession per goal (the user): a team's attacking-zone possession (game seconds) / its goals, and its
opponents' attacking-zone possession / its goals against; one game's numbers are the same seen from either side, a
season's tell offence from defence. season.py `possession_by_zone` (the viewer's possession rule, by zone in each
team's view; BOS-PIT matches the viewer to the second) gives the summaries' `possZones`, `possAtt`, `possAttAgainst`
(VERSION 12); season Team stats columns ATT POSS/GF and OPP POSS/GA; viewer Puck control "Attack-zone possession per
goal". BOS-PIT Boston 0:38 a goal; CHI-TOR Chicago 0:46, Toronto 0:43.

Stat explanations on hover (2026-10-16, the user asked): `STAT_HELP` in viewer.html explains every team-stat row and
player-card stat (what it is and how it is worked out); break-down rows are looked up under their parent
("Possession|· attacking zone"), card stats that share a team stat's name as "card|<label>". The label shows a
help cursor and a dotted underline on hover (`.has-help`). Checked: every row of both team-stat panels, all groups
open, has one. The season page's tables fall back to `HEAD_HELP` (by heading text) for columns without their own
title. Keep both in step when adding a stat.

## Three stars and highlights

The footer's "Highlights" button (`&highlights` opens it) shows the game's three stars and its highlights.
- Stars by a game score after the analysts' Game Score (Luszczyszyn), with what the recordings know: 0.75 a goal, 0.7
  a first assist, 0.55 a second, 0.075 a shot on goal, 0.05 a hit, 0.1 a takeaway (credited to `by`, as the card),
  -0.1 a giveaway, -0.15 a penalty, 0.05 per on-ice shot attempt for / against and 0.15 per on-ice goal for /
  against; goalies 0.2 a save, -0.5 a goal against, +1 for a shutout (the user's choices; Game Score has 0.1, -0.75, no bonus) (`gameScores`). capture6: Bourque (1 G 3 A, 17 hits, 11
  takeaways), Neely (3 G 1 A), Juneau.
- Highlights (`findHighlights`): each from 5 s before its key moment to 2 s after (the user's choice): every goal, up to 4 saves of danger 3 or more (distance
  under 45 / 75 / 110 from the net for 3 / 2 / 1, plus one each for a one-timer, a rebound, 18000 speed), posts,
  up to 4 big hits (upended first), breakaways that came to a shot but not a goal; overlapping stretches joined.
  Click one to watch it; "Play all" plays them in turn (checked by stepping the clock by hand in headless Edge: it
  jumps from each stretch's end to the next one's start); "Save as video" records them as one video in real time
  with the clip tool's frame (scoreboard strip, banner), like Clip's video, not run to the end in headless Edge.


**Harness facts and corrections (2026-10-25).**
- **The test goalie is Kelly Hrudey** (Los Angeles; retail Agility 3, Speed 3, Defensive Awareness 4, Puck Control 4)
  with the game's single hot / cold value at -2: working 13 / 13 / 18 / 18. A mid-pack retail starter, not a backup.
- **Record +$6B is `aidef`, not Defensive Awareness:** setplayer stores 15 - (DfA + bonus) / 4, 7-15 (collide94.asm);
  the computer goalie's reaction timer is aidef / 4 frames (logic94.asm). The SNES stores a goalie's as
  (30 - DfA) / 2 on its 0-15 scale (setplayer.asm, `.t1x`). `NHL94_GOALIE` wrote its third value there raw until
  2026-10-25, so the first goalie runs (10 / 20 / 30) also gave the goalie 2 / 5 / 7-frame reactions; now it converts.
- **Raising only the test goalie's Agility to 20** took the far-post slapshot from the middle (35 ft, top net, the
  shooter 4 / 4) from 58% to 3%, the best aim over the 18 slapcore spots from 19% to 9% (`rt_g1_agl20_slap`).
- **A skater put in place by writing his position has no body** until he moves under his own speed: the game finds
  player collisions through its y-sorted object list (OOlist / Ylist, collide94 `checkplcoll`), which it updates only
  as a player moves, so a placed skater with no speed stays where the list last had him and the others pass through
  him. A held skater given a creep of 1/64 unit a frame toward the shooter blocks.
- **A puck carried into the net counts as a goal**: deke_run counted any puck gone before the shot as lost; a fast
  skater (working Agility / Speed 30) carried it in at 78 of 120 such moments. Now counted (`carried`).
- **The Genesis test skater is left-handed** by the bit the game reads (attribute +$04 bit 3 clear; +$76 bit 0 set).
  ea_run's spots at +x are his right (his off-wing); the docs had called them his forehand side (question to the user).
- **CDL goalie edit** (`CDL_Season_12.bin` against `nhl94.bin`): 43 of 48 goalies have +1 Agility, Defensive
  Awareness and Puck Control (Joseph and Potvin already at 6 in DfA), Fuhr +1 Agility only, Roy and Belfour unchanged;
  stick and glove ratings unchanged. No goalie on either ROM has Speed above 4 (working 20).

## Season stats (stats across games)

`season.html` totals any set of games (2026-10-15). `tools/season.py` makes a small summary of each converted game,
`matches/<name>.summary.json` (a few KB; remade when the match file is newer or `VERSION` changes), and
`season.season()` gathers them all. The helper serves them at `/api/season` and rewrites `matches/season.js`
(`window.NHL94_SEASON`) after every conversion and delete, so the page also works opened from the folder
(`python tools/season.py` writes it by hand). The games page has a "Season stats" button.
- A game recorded from part-way through (2026-12-06: a site replay that played only its last period correctly) can
  have its missing periods filled in: `python tools/fill_partial.py NAME` writes `matches/<name>.fill.json`, which
  `season.apply_fill` adds to the summary each time it is read (the summary file stays the recording's own, so
  `tests/check_season.py` still checks it against the match file, and compares season.js with the filled one). Exact
  for the missing part: the game's own counts when the recording began (goals, shots on goal, checks, passes, zone
  time, faceoffs won, breakaways, one-timers, penalties). Estimated: attempts, xG, high danger, posts, dekes,
  possession, turnovers, entries, rushes, hits that paid off, each a ratio to an exact count (shots on goal, goals,
  checks, passes tried, game seconds) from the team's other whole games in the folder, shrunk toward the league's by
  three games' worth; the two sides mirror. Deserve to Win is worked out again with the missing part's estimated
  chances. Players who played the whole recorded part get the missing ice time; goalies' saves are the game's shots
  less goals against. Habits, pass pairs, the shot map, puck time by position and screen sides stay the recorded part's.
  The summary gets `fromStart` and `filled` (what was exact, estimated, not filled); season.html marks the game
  "periods filled in". A fill made for another season.py VERSION is left out until fill_partial.py is run again.
- A summary: result, `overtime` (the clock ran in period index 3), `finished` (the index reached 4, or 3 with the
  score not tied), `fromStart` (period 0 at 0-0 at the first sample), game seconds, which teams people played
  (padTeam / pad2Team, else the joystick marker over half the game), `you` (padTeam: controller 1's team), team
  numbers (game counts from the last stat snapshot plus the event lists: attempts, faceoffs, penalties and minutes
  from the rule table, big hits, turnovers) and a line per player who played. Skaters: goals, assists and shots on
  goal from the game's per-player counts; plus/minus from who was on the ice at each goal (role and roster at the
  goal's frame; not PPG or penalty-shot goals, as the viewer's card); attempts, PPG / SHG from the goal kinds, the
  game-winning goal (the winner's goal that passed the loser's final total), PIM from the penalties, checks and hits
  taken from `hits`, takeaways / giveaways, ice time. Goalies: shots and goals against (the game's), and every shot
  that reached him split by `gctl` (a person or the computer in net at the release); the goalie with the most ice
  time gets the decision (W, L, OTL, T) and a shutout.
- Checked on the three whole games: Moog in 2026-10-14_1540_CGY-BOS faced 7 shots with a person in net (4 goals)
  and 6 with the computer (2), as the goalie report says; MacInnis's OT winner is the GWG; Boston 1-0-1 over the two
  Genesis games.
- The page: filters by ROM (the system and the sprite library's crc; defaults to the ROM of the most recent whole
  game, since a league season is played on one ROM), team, and whole games only (on by default: recordings that
  began late or stopped early, and save-state previews, are left out), "My team" and team; tabs Standings (with "Your
  team" on top: record, goals, home / away, last five), Skaters, Goalies (save % overall, with a person in net and with the computer), Team stats (a
  game), Head to head (a grid of records, or just the matchups past 12 teams) and Games (untick one to leave it out;
  Watch links). Every column sorts; `?tab=` and `?rom=` (a key or `all`) in the address. Players are matched across
  games by team abbreviation and name.
- Seasons (named): in the user's online leagues a player's season is one team on one ROM, and one ROM carries many
  seasons (every GENS Classic season is played on nhl94.bin, every SNES Classic one on NHL94_Classic). So a season is
  saved by name in `matches/seasons.json` (id, name, rom = the page's ROM key, team, start, optional end, the games
  unticked in it): its games are the ROM's from its start until its end or the same ROM's next season's start. The
  page's New season / Edit season form posts the whole list to `/api/seasons` (the helper only; opened from the folder
  the seasons are read-only, from season.js). `/api/season` also gives `romTeams`: every team of each ROM in roms/
  (read with the system's read_teams, keyed system:crc32 as the converter computes it), so a season can pick a team
  that has not played yet. Without a season ("No season: browse all games") the page filters by ROM and a "My team"
  kept per ROM in the browser's storage (until chosen, the one team that played every game is guessed and said so).
  The season's team is marked in every table. It doesn't go by controller 1 (the summary's `you`): on the Genesis player 1 is
  always Home and player 2 Away (the user), so an Away game is played on controller 2; on the SNES a screen before the
  game lets each player pick the side to control, and both may take the same team.
- Season heat maps (the page's "Heat maps" tab): `season.heat_file` writes `matches/heat/<name>.js` per game (a folder
  of its own so nothing listing match files takes them for games; remade when the match file is newer or
  HEAT_VERSION changes; deleted with the game; about 140 KB a game), made by `season()` for any game lacking one.
  Time in live play in tenths of a second on a 10-unit grid (26 x 60), each team turned to attack up; slices skate,
  att, def, pp, sh, puck for teams and skate, att, def, puck for players (keyed by roster index), stored sparse as
  (cells skipped, value) pairs. Its totals agree with the viewer's (capture6: Boston's power play 41.8 s, Bourque on
  the ice 7:43). The tab loads the files for the games in view as scripts (so it works from the folder too), adds
  them up for a team or one skater (matched by name), and draws them over the system's rink picture, blurred and
  scaled as the viewer does. `&team=BOS&player=<name>&heat=puck&situation=att|def|pp|sh` in the address.
- ROM names (2026-10-16, `tools/romnames.py`): the page shows a ROM by its file name in RetroArch (NHL94_Classic,
  SDL16, nhl94) instead of its checksum. RetroArch's content history (`content_history.lpl` in its folder, or where
  retroarch.cfg's content_history_path says; newest first) lists the files loaded. When the helper attaches it
  names the ROM loaded now: the newest history entry for that system's core whose file has the same checksum as the
  copy it made (`note_loaded`, into roms/names.json; it also keeps RetroArch's folder, from the process, in
  roms/retroarch.json). Other ROMs are named by scanning the folders of the history's files and RetroArch's
  ROMs/Genesis and ROMs/SNES for a file with the same key (cached in roms/names_scan.json; about 1 s the first
  time for the 110 ROMs here). Keys as the page's: genesis:crc32 of the file; snes:crc32 without the copier header,
  and of its first megabyte (the helper's copy of SDL15/16 is only that). `/api/season` gives `romNames`. A
  season's ROM is fixed once made (the edit form shows it locked; to play another ROM, a new season); its name,
  team and dates can change.
- Choosing games (2026-10-18, the user: a practice game among league games; stats for one set against one opponent):
  an Against filter (my team's opponents; only games between my team and that one; `?against=DAL`), unticked games
  remembered in this browser without a season too (localStorage nhl94.season.excluded; a season keeps its own), and
  Count all these / Count none on the Games tab. Checked on the Documents games: 6 games, 5 against Dallas.
- Sharing a season (2026-10-18, the user's league opponent, no helper): `tools/share_season.py "<out folder>" <name
  patterns>` copies the pages, rink files, the chosen match files, their sprites and sounds and roms/names*.json (no
  recordings, no ROMs) into a new folder, runs season.py there (NHL94_HOME = that folder: summaries, heat maps,
  season.js) and zips it. The source is NHL94_HOME or the project. Made "Documents/NHL94 League share" (.zip 18 MB) from
  the five BOS-DAL games; season.html and viewer.html?match= work opened from the folder in Edge without
  --allow-file-access-from-files (both fall back to script tags). The pages' Games links point at helper.html, which
  says the helper isn't running there. The tool prints the folder it read the games from: the user ran it in PowerShell,
  where `set NHL94_HOME=...` does nothing, and got the three test copies in the project's matches/ instead of the five
  Documents games. For the user, "Documents/Make league share.bat" (not in git) sets NHL94_HOME and runs it for the
  BOS-DAL games: double-click.
- Not there yet: people
  as such (a game knows teams and controllers, not who held them), a shareable season file.

## Live knowledge (preparing for a live view)

Some derived stats depend on what happens next, so a live view cannot settle them at once. The match file records
when each could first be known, and the footer's "Live knowledge" switch (or `&live`) makes the replay show only that,
as a live view would:
- Shots: `known` (the release; a pass shot only when it reached the net or the goalie; a shot found from a counted
  event, at that event) and `resolved` (when its result could be known: the game's count, a post, the goalie's stop,
  a block, the goal line). Until resolved it shows as "still in play" (dashed ring on the shot map). Results settle
  a median 0.2-0.3 s after the release, at most about 2 s.
- Failed one-timers: `known` when the swing is over with nothing hit (about 0.5-0.7 s after it starts). Until then the
  tag says "One-timer"; a pass shot's tag says "Pass" until it is known.
- Turnovers: known when the other team gains control (`f`).
- Possession: the seconds of the loose-puck stretch under way show as "undecided" until someone gets the puck or a
  whistle goes, then go to that team or Transition.
- Known at once: the game's own counts (shots on goal, goals, breakaways, penalties), hits, the hot-shot trail. A
  goal's scorer and assists come from the game's stats up to 2 s after.
For a live view the analysis in `export_match.py` (find_shots, find_turnovers, find_failed_one_timers) should run
incrementally over the stream (a reader in Python feeding the page), giving out each item when it is known and
again when it is resolved; these fields say what that must reproduce, and the replay with live knowledge on shows
what such a view will look like.

## Posts

There is no post counter in work RAM that was found (the game counts a post shot as a shot). The converter marks
a post when the loose puck turns back out of the end zone right beside a post: |X| 14-28, |Y| 252-272, moving
away from the goal line, at least 1500 speed units, at most one per second. Calibrated on Roenick's post shot at
2:57 of period 1 in `capture5_league30` (the user saw it), where the release and the bounce fall within one
sample. Across all captures it fires three times: that one, `capture5_league30` 4:47 of period 3, and
`capture3_bos_la` 2:32 of period 2; the last two are unconfirmed. Posts sit at about (+/-20, +/-265).

How often (2026-11-02, every finished game in the real-games folder): SNES 56 posts in 887 attempts (6.3%, 1.17 a team a
game), Genesis 11 in 909 (1.2%, 0.25). The rule is the same on both. Looking for a Genesis undercount, the abrupt turns of
the loose puck in the goal mouth, away from the goalie and not marked as posts, were listed (16); the eight checked by
hand were goals or a puck not coming off a post, so no undercount was found and the gap looks real. Why is not settled.
`match_report.py` section 15 gives each team's posts, the usual rate, the xG on them and any post on a chance of 0.3 xG or
better with the score at the time.

## SNES expected goals and xG map (2026-10-17)

`tools/xg_snes.py` (export_match calls it for SNES games with the ROM's bytes; snes.read_match now keeps `work`
[frame, object, weight $12C3, legstr $12E3, legspd $1303, aidef $1343, shotspd $1363, shotacc $1383]). Read from the
NHL94SNES disassembly: doshot (aim at y +/-$108 = 264, ApproxLength distances, perfect when d3 < 201 and randoma8(16 +
ShA) >= 15, scatter ((passspeed >> 3) - ShA + 16) x d3 >> 6, halved under 251, cap $88, Y halved shooting down, height
up only; velocity 2 x passspeed x 68 x d / d3, so passspeed = speed / 136; lift + (0xB33 x d3 / passspeed) / 2),
updateplayers (velstep d7 x 16, gravstep d7 x 96: pos += vel / 4096 a frame, gravity 96; friction table .21 0xFD /
0xFA / 0xF7 by timestep, mostly 2 frames a step: timestep 2 in 3458 of 4922 samples), checkgoal (front at y 259, goal
|x| <= 17 under 13, post to 22, no puck radius added), checkpuckcoll_ccx (body: goalie - puck within -11 .. 10 both
ways, any height; goalie stick / glove: GetHot / GetFrameHot from the sprite frame record (index frame - 1, bytes
+$12-$15: hot point and second point), circle of radius |x2 - x1| around the hot point, height band from TWO_THIRDS),
pucknorm (puckcross every 5 frames, like findpc), assgoalie (rethink every aidef >> 1 frames; target puck + vy/341 ...;
ellipse 26 x 20; crossing within 35 frames -> its x, under 19 -> save move from GoalieSaveList, speed halved; StopNA
halves a computer goalie's speed; save moves set pfalock, not pf2aip, so he keeps rethinking and skating through
them), playeracc (32 - weight / 8 + 1.5 x legstr + 8; dir
steps 6 / 4; vmax (20 + legspd) x 261), vtoa (diagonal when neither part is more than twice the other: VTOA_TABLE). The goalies' sprite flip bit $1000 was never set (so hot y is negated);
mirror never set for goalies. Checks: emulated goalie vs recorded at arrival median 0.8 units (100 computer-goalie
shots); geometry with the recorded goalie path: posts 17.6 / 18; final 175 shots: 40.1 xG / 32 goals (264 aim; 35.6
with 268, but log loss 0.27 vs 0.31), GOALIE_SPREAD 2 (0-6 tried). The map tables (ready and save frames, hot areas)
are the same in every NHL '94 SNES ROM in the ROM folder. Viewer: XG_SNES (JS port between "SNES xG model" comments,
checked against Python: largest difference 0.028 at 3,000 tries), XG_SNES_ROM, XG_SNES_GOALIE_STATES (cpu 93, person
30, onetimer 55; regenerate with `python tools/xg_snes.py <rom> matches/<snes games>.js`); the SNES map's one-timer is
a slapshot against the goalies of recorded one-timers. Docs: SNES_SHOOTING 4.7, 5.1-5.3; SNES_GUIDE 11.3.

## Expected goals and penalty-shot flags (2026-10-17)

xG map (2026-10-17, the user asked; Genesis now, SNES once modelled): viewer Map menu "xG map" with xgShot (wrist
13000 / slap 20000 / one-timer 20000, auto-aim, reach 12), xgAcc (Shot Accuracy step 0-6, working 5 x step) and
xgGoalie (cpu / set / person); &map=xg&xgshot=&xgacc=&xggoalie= in the address. The model is a JavaScript port of
tools/xg.py (XG in viewer.html, between "xG model" comments; keep the two in step: checked against Python on 12 spots x
9 aims, largest difference 0.009). Spots every 8 units, y 92-252 at both ends (the bottom end differs a little: doshot
halves the Y scatter shooting down), 120 tries per aim, best of the nine aims, a light 3 x 3 smoothing, drawn as one
small picture per end; worked out in 30 ms slices (about 1.2 s) and kept per setting. Map cells are hover-only hits
(f = -1: no click-to-replay). A set goalie made every spot nearly hopeless (wrist best 0.04), unlike real shots
(about 0.2): the recorded goalies at the release were a median 6.7 units off their set spot (0-3 units: 1 goal in 31,
10+: 22 in 59), so "as in games" draws each try's goalie offset and velocity from the recorded shots
(XG_GOALIE_STATES, 173 computer / 35 person; regenerate with `python tools/xg.py matches/<games>.js`).

The user asked for both. Penalty-shot flags: genesis.BLOCKS gained (0xC2E0, 0x110) and (0xD400, 0x60), so new
recordings keep gmode, BA_PS_flags ($C2F2) and the penalty shot's shooter / goalie / clock ($D406-$D454); View unpacks
blocks[:2]. Checked on capture3's penalty shot (full.bin): bit 3 at the award (206 s), bit 2 with shootoutclock 25
counting down (211 s), bit 5 at Oates' shot, all cleared after. The next "penalty shot ends at once" can be traced.
SNES penalty-shot words were already inside its block.
Expected goals (`tools/xg.py`, called by export_match after add_shot_aim; Genesis only): genesis.read_match now keeps
`work` [frame, record, weight, Agility, Speed, aidef, Shot Power, Shot Accuracy] whenever a record's working values
(+$67, $68, $69, $6B, $6C, $6D) change. Each shot / one-timer is played out 400 times (seeded by name, frame, team,
shooter, so re-conversions agree): aim from the recorded stick (human shooters) or shotdiradj's auto-aim (one-timers,
computer shooters; it agrees with the recorded passdir 69 of 88 times); doshot's perfect roll and scatter with the
recorded speed (passspeed = speed / 68) and working ShA; flight at v / 4096 units a frame (findpc confirms the scale),
lift cancelling gravity; checkgoal: goal when the centre crosses |x| <= 20 (16 + puck radius 5, less 1) below 13 at the
net's front (y 261); the goalie's body at reach (.cbg by Agility + 2, 15 person, 12 one-timer, 18 pad stack). The goalie
is emulated as the computer one (xg.Goalie: checkanim .nofo / .de5, findpc, playeracc, stopna; target the predicted
puck on a 26 x 18 ellipse, or the crossing x within 34 frames; save move and speed / 4 at 12 frames; re-aim every
aidef >> 2 frames): with the recorded puck it lands a median 1.1 units from the recorded goalie (120 shots), so it is
used for a person in net too (that fit better: log loss 0.311 against 0.321 standing still). GOALIE_SPREAD 4 (the only
fitted number; 2-7 tried). Without the goalie moving the model said 61 expected against 31 goals; with the recorded
goalie path 35.2. Final, all seven recordings: 191 unblocked shots, 39.4 xG / 34 goals (CPU 28.6 / 23, person 10.8 /
11), log loss 0.30 (0.46 for one rate). Extra stick reach for low pucks was tried (+2 matched the totals but worsened
the log loss) and left out. Viewer: shot tooltip "xG 0.34", card xG (skaters) / xG against and "Saved above exp."
(goalies), team stats Advanced "Expected goals (xG)", "· xG share", "· goals above xG" (with "(4/6)" when some goals,
deflections or pass shots, have no xG), STAT_HELP and Help. Season summaries VERSION 17: team `xg` [xGF, goals from
those shots, xGA, goals against from those], skater `xg` [xG, G], goalie `xga` [xGA, GA] (keys absent without xG);
season page Skaters xG and G-xG, Goalies xGA and GSAx, Advanced chances table xGF, xGA, xGF%, G-xG. season.html's team
summing now adds numbers only (a null had turned an array into a string). Documented in GENESIS_SHOOTING.md 4.9 and 5.3
(the goalie's movement) and GENESIS_GUIDE.md 12.3. Not yet: the SNES (its goalie is a different box; added later,
SNES_SHOOTING.md 4.7).

## Check attempts, misses and CB checks in the team stats (2026-11-08)

The user asked for failed and whiffed checks, and CB checks, in the viewer. The converter's
`export_match.find_check_attempts` (the rules analysis/check_outcomes.py used, which now takes them from it) writes
`checkAttempts`: one entry per check attempt by a person's skater (a burst at an opponent within 70 and 35 degrees of his
facing while the other team has the puck, that gets within about 10 feet of someone): `result` hit / failed / whiff,
what followed within 15 game s (`shots`, `xg`, `goal_f`, `late` for a goal under 2.5 game s after the burst), `last`,
`won`, `zone`; on the Genesis `cb` (C if the person still had the checker at contact, CB if he had switched away),
`right` (the better choice for the weights under the original checking code) and `down`. Team stats, Physical: Check
attempts (person); hit / failed / whiff; goal against after a miss; C / CB (knocked down); C or CB right for the
weights (left out on a ROM with the C-then-B fix, `romSettings.checkFix`). tests/viewer_stat_sums.py checks the result
rows add up to the attempts. Attempts count only checks tried at a man in front, so "hit" can be fewer than Checks
landed (person).

## Passing out of a check, the goalie off the shot line, chances by xG, score states (2026-11-08)

The user asked which stats the analysis tracks that the team stats don't show, and to add the sensible ones.

- Passing out of a check: `export_match.find_check_passes` (analysis/check_pass.py's rules, moved there; check_pass.py
  and match_report.py take them from it, with the same output) writes `checkPasses`: each burst by an opponent at a
  person's carrier, `by` (the carrier), `checker`, `cp` (the checker a person), `out` (an index into
  `CHECK_PASS_OUTCOMES`: 0 reached a teammate, 1 / 2 picked off by the checker / another, 3 reached nobody, 4 shot, 5 / 6
  B a moment too late, 7 no B, 8 held on, 9 / 10 the check missed) and `lead` (the pass's lead on the contact, s
  real). Physical: Bursts at the person's carrier; passed: reached / picked off / nobody; caught: B too late / no B;
  held on / check missed / shot (tests/viewer_stat_sums.py: the three rows add up to the bursts).
- The goalie off the shot line: each shot's `gOff`, the defending goalie's distance at the release from the line
  between the puck and the middle of his net (match_report.py's measure; 15 units = 5 ft). Advanced: Goalie 5+ ft
  off the shot line (G / shots of the shots on that net: goals, saves, posts), and person / CPU in net.
- Chances by xG: under Expected goals, goals / attempts (not blocked) under 0.1, 0.1-0.6 and 0.6+ xG (the viewer
  only).
- Leading, tied, trailing: game time in each score state (from `possession.tick`) and the team's attempts and xG per
  5:00 of each (a dash under 30 game s); shown once someone has led (the viewer only; match_report.py section 12).

Not added, and why (2026-11-08): slot defence time shares (slot_defence.py: one number from several thresholds, easy
to misread live; it stays in the reports); rush defence (the controlled skater's gap at the blue line swings with
who is controlled, and entries against with their shots and odd-man rushes are already rows); SNES quirks (the
Y-button get-up hooks are already the Controller section's "Get-ups (hook glitch)" row, uncounted saves are "Saved,
not counted").

## Fights and the 2 MB builds' own counts (2026-11-09)

From the match file's `fights` ([{f, end, players: [[team, roster], ...]}]) and `gameStats` (posts, checksFor,
checksAgainst, iceTime, fightInjured; the whole game, at the end of the recording): a "Fight" banner on the ice (it
stands for the fighting majors the game calls at the fight's start, which would otherwise show as "Delayed penalty")
and a Fight highlight (the fight's whole length); team stats sections "Fights" (fights, instigator penalties by the
ROM's rule name, hurt in a fight) and "The game's own counts (whole game)" (posts, checks for / against); on a
skater's card his fights, the game's checks for / against and ice time, "Hurt in a fight", and in the ratings
Fighting (bits 1-3 of the handedness value) on SNES 2 MB games. Help: "Fight", "The game's own counts"; STAT_HELP
and RATING_HELP entries.

Season page (season.py VERSION 32): team `fights`, `instig` (instigator penalties, by the ROM's rule name) and
`fightHurt`, skater `fights` and `fightHurt`, for games with `fights` or `gameStats`; the Skaters and Team stats tables
get a FIGHT column only when a listed game had a fight.


## The video reader (Genesis; work in progress, 2026-11-13 / 14)

The aim: the match viewer's kind of analysis from a video of a game alone (a RetroArch recording first, later a Twitch
or YouTube VOD), with no recording of the game's memory. Built and checked on nhl94_playoffs-261113-133619.mkv (the
BOS-CHI series, four games), whose recordings give the truth through `tools/video_sync.py`'s timeline. Scripts in
`analysis/vision/`:

- **The rink** (`rink_render.py`): drawn from the ROM (Rinktilelist: palette, 48 x 113 map, tiles), the exact
  background apart from sprites (players, nets, the centre-ice logo, stars). Colours in the recording's levels (0, 33,
  66, 99, 140, 173, 206, 239). `rink_mosaic.py` (stage 1, a background stitched from the video) is superseded by it.
- **The screen**: the game plays 256 pixels wide (the rink 384, the camera's Hpos -64..64); this recording stretched it
  to 320, so frames are squeezed back to 256. Frame pixel (x, y) = rink-map pixel (x + Hpos + 63, y - Vpos + 256).
  Skater body point: x = X - Hpos + 128, y = 107 - Y + Vpos - Z.
- **The camera from the picture** (`camera_track.py`): each frame matched against the drawn rink (tracked from the
  last frame; a whole-rink search when lost). On 3,000 frames: every one of 408 still-camera frames exact in Hpos and
  Vpos; moving frames within 4 on 96.8% (the timeline's own error included); none lost in live play. The whole video
  (132,382 frames, the four games): 4,042 still-camera frames all exact; moving frames within 4 on 94.0%, within 16 on
  98.2% (median 0); 90 frames of live play lost (the frames before a lost search's next try: it retries every 10);
  602 frames placed where no recording runs (replays and breaks showing the rink).
- **The score boxes** (`hud_read.py`): 8 x 8 cells on the fixed text layer, read with templates learnt where the
  recording gives the truth. Learnt on games 1-2, checked on games 3-4: period, clock, both scores right on 777 of 782
  frames. Missing: scores 8 and 9 and overtime (never in the learning games).
- **Players by team** (`sprites.py`): pixels that differ from the drawn background (within the range of the
  background's pixel and its horizontal neighbours, for the stretch's blends), labelled by the two uniform palettes
  weighted by how often the sprites use each slot; each team's part of a blob split by size (316 pixels a player).
  On still frames: 93% of the home team's and 91% of the visitors' players found, centres within about 4 pixels; about
  one detection in five extra (a player's split-off piece, the selected-player star).

- **Tracks** (`player_tracks.py`): detections on the rink, linked per team frame to frame (every 2nd frame; nearest
  within 14 units, kept 8 frames unseen, tracks under 12 frames dropped). 3,000 frames: found 90.2% (raw 93.4%),
  extras 18.8% of detections (raw 22.4%), position error median 4.9 units, 90% within 8.9. Most extras are
  player-sized: overlapping players given the other team's label, and pieces about 24 pixels above a teammate (not
  yet explained). 189 tracks in 3,000 frames: identities don't hold through crowds yet.

- **Static sprites** (`sprites.py static`): the rink pixels unlike the drawn rink in 60% or more of the frames that
  show them (the nets, the centre-ice logo, the players on the benches and in the box), learnt from the video and
  left out of every sprite mask. With it (3,000 frames): found 95.4% (tracked 92.3%), extras 13.9% (tracked 10.7%).
  The nets had read as two extra home players (Boston's grey jersey shade is the net's grey). Of the extras left: a
  player of the other team labelled wrong where two overlap (about half), near a teammate (a third), alone.
- **The puck** (`sprites.puck_candidates`, `puck_check.py`): a small group of sprite pixels (3-30) with a fifth or
  more near black, on the ice (`camera_track.Rink.ice`: the drawn rink flooded from centre ice through the ice's
  colours). Against the recorded puck within +-6 samples (20,000 frames, every 10th): 50.5% of loose pucks on screen
  found, at about the recorded spot; 0.11 false a frame (the crowd's animation was 3.5 a frame before the ice limit).
  Most of the misses are pucks within 12 units of a player (82 of 100 missed there): the puck joins the player's
  sprite group. Next for it: a search for the puck's shape inside player groups.

- **Game events from the score boxes** (`game_events.py`): read every 6th frame, a reading kept once held 3 times;
  a new game when the period goes back or a score falls; a goal when a score goes up one; a whistle when the clock
  stands 2 s (real) or more. On the BOS-CHI video: the four games and finals right; all 27 goals the same as the
  recordings' (team, period, clock within 1 s), none extra; all 45 faceoffs in mid-period matched by a whistle, and
  about 5 more a game (period ends at 0:00, pauses). About 2 minutes for the whole video.

- **The puck's ring** (`sprites.rings`): the flat puck is a dark ring about 6 x 3 (4 dark over dark ends and a light
  middle over 4 dark); searched inside player groups too: 52.4% of loose pucks found, 0.31 false a frame. Of the
  misses near players looked at, most were hidden under a player or the goalie.
- **Zone time** (`zone_time.py`): the camera follows the puck (in the recordings the puck's Y = 0.97 x Vpos - 6 to
  -11, spread 45), so each frame of live play (the score box's clock running) gets its zone from the camera alone.
  BOS-CHI, home attacking / neutral / defending against the recorded puck's own: 38/21/41 vs 37/22/41, 38/21/40 vs
  37/22/41, 43/22/35 vs 43/23/34, 49/18/33 vs 50/20/30; live play 913-921 game seconds a game (5-minute periods).

- **Streams** (`stream_locate.py`; `camera_track.py --crop X,Y,W,H`): the game's picture found inside a stream's
  layout (the largest area that changes over 48 frames spread through the video, checked against the drawn rink),
  cut out and resized to 256 x 224. On a made-up stream (two minutes of the BOS-CHI video scaled to 896 x 672 in a
  1280 x 720 frame, a moving webcam box beside it): found at exactly where it was put; the camera then placed on
  6,900 of 7,200 frames and the same as the original video's on every still-camera frame (2,694). A clean resize
  wants updatescroll's own 64 (the stretched recording's squeeze gave 63). Real Twitch / YouTube videos not tried
  yet (none in hand).

- **A YouTube video** (a league finals series, seven games, 320 x 246 at 30 frames a second: the game's picture the
  whole frame, stretched both ways; yt-dlp): found by stream_locate (the whole frame), camera placed on about 95% of
  a 3,000-frame stretch (rink match median 0.77 against 0.83 on our recording: the compression). The score boxes
  needed more than the templates learnt from our recording (a home 8 read as 6 or 0, splitting a game):
  `hud_glyphs.py` draws every character in the emulator (the period, clock and scores set, the game paused and
  resumed, which redraws the boxes), and hud_read fits them to each video (scale, offset, blur: `Reader.fit`), with
  each character's own 8 x 8 compared, a pixel or two of slide, levels fitted per cell. Scores are read as the last
  one, one more or 0, the clock as the valid time whose four cells match best, near the last reading (it only runs
  down): all seven games read with their finals, two overtime winners among them (no recording to check against).
  About 28 minutes for the 68-minute video. The camera on the whole video every 3rd frame (`camera_track.py --step`;
  zone time scales by it).
- **A Twitch stream** (a 15-minute stretch at 720p60 of a 1:52 broadcast: the game's picture at the left inside a
  layout with two webcams, logos, the series score and player tables): stream_locate found the picture at (36, 24,
  768, 544), the width 3 x 256 but the height 2.43 x 224 (the streamer squashed it; a search of heights confirmed
  544, rink match 0.74).

- **The camera on the YouTube video, fixed:** at 30 frames a second, every 3rd frame, a pan moved the camera up to
  about 30 pixels between looks, past the tracker's 10-pixel search, and it stayed behind (the zone times read the
  home team in its attacking zone 50-63% of every game). The tracker now also searches where the camera's last move
  puts it, checks itself with a whole-rink search every second (a clearly better place wins) and keeps to where the
  camera can be. After it: the series' zone shares 35-47% home attacking, 16-22% neutral, both ends alike period by
  period; BOS-CHI still exact on every still frame, moving frames all within 16 (98.5% within 4).
- **The puck, second version** (`puck.py`, `puck_eval.py`): the ROM's ten puck frames as templates matched by class
  (dark, light; the pixels just outside not dark), weighted by the camera's lead (the puck near the screen's middle).
  On every frame of live play (carried or loose; 20,000 frames of BOS-CHI, every 4th): the estimate within 6 pixels
  of the recorded puck on 31%; the true puck among a frame's top five candidates on 58%, among none on 36% (hidden or
  merged). The shadow's template was dropped (any sprite pixel matched inside every player).
- **The puck followed** (`puck_track.py`: the best path through all the frames' candidates at once, each candidate
  earning a reward, moves costed by how far a puck goes in the time, hidden stretches drawn straight across): 46.7%
  of live frames placed (31.3% frame by frame).
- **Possession by team** (the team of the detected player nearest the puck): carried frames right 64.5% (from the
  camera's middle alone 48.9%, chance). With the puck placed right 79.3%, otherwise 49.3%; with the true puck 82.5%
  (the ceiling from team labels and missing detections). Smoothing over time didn't help (the errors come in
  stretches). So the puck is what to improve, then the team labels.
- **The puck-possession star** (NOSE4Web's note: uppads' pad objects at $FFBDB4, the first the possession star,
  frame 392 (setup94's .listffo), Z $FFFF while hidden): in the recordings shown through almost all live play, on
  the carrier in 92% of carried samples (1,411 of 1,538; loose, it stays on). On screen a filled star under the
  carrier's feet (x = X - Hpos + 129, y = 112 - Y + Vpos), its points showing round him. `star_probe.py`: its shape
  searched in star-coloured sprite pixels (blue well over red, green under the ice's): within 6 px of the recorded
  star on 48.1% of 345 live frames, single frames, nothing smoothed; **possession by team from it right on 90.1%**
  of carried frames (118 of 131; from the followed puck 64.5%). The carrier, and so the puck when hidden, from the
  star.
- **Possession over time** (`possession.py`: the star's filled inside searched in its pale blue, its path followed
  like the puck's, the carrier's team from the detected player on it, a two-state team path): on 8,000 frames of
  BOS-CHI (every 4th, 1,100 live): **the team with the puck right on 84.6%** (each frame alone 85.0%), home's share
  47.0% against the recordings' 48.2%. Two traps on the way: the joypad stars (390 / 391) have the same outline, so
  only the fill is searched (the home person's blue star had read as the home team carrying: 66-71% home); and
  Boston's jersey shading is a blue, so pixels near either team's colours are left out. With the star placed right
  the team was right 94.6%; the smoothing's settings hardly matter (81-85%).
  **A whole game** (BOS-CHI game 2, every 4th frame, 5,367 live): right on 83.4% (each frame alone 85.7%); home's
  share of live possession 51.6% against the recording's 49.4%; changes of possession 118 against 94 with SWITCH 3,
  100 with SWITCH 5 (83.5% right: the default now).

- **The teams from the score box** (hud_glyphs: every team's abbreviation built from the font's tiles in video
  memory: the digit 0's tile + $10 is A, A-N and P-Z in order, O is the digit 0; `Reader.read_teams`): LA at PIT and
  PIT at LA on the YouTube video, CHI at BOS and BOS at CHI on BOS-CHI, all right; game_events gives each game its
  commonest pair (read every 5 s). (Uniform colours couldn't tell home from away: 44,987 against 44,300.)
- **The report** (`video_report.py VIDEO OUT`): camera, score boxes, static sprites and possession per game (that
  game's home and visitors), one step at a time in gentle mode, each kept in OUT; per game the teams, final, goals,
  zone shares, possession shares and attack-zone possession.
- **The report against the recordings** (`video_report.py ... --check`, BOS-CHI, 2026-11-14; a fix first: the camera
  track's own spacing, live play had been counted 4 times over): live play 875-883 game seconds against 906-907 (3%
  short); zone shares within 3 points every game; attack-zone possession within 10 game seconds but for one (212 /
  233); possession within 3.3 points, the home team high in 3 of 4 (by 2.4-3.3: game 2 put the wrong team ahead).
  Intermission highlights: none got into live play (every live stretch continues the one before); the score box's
  team reads are now kept and any stretch showing another game's teams left out.
- **The puck, third version** (`puck.py` both scorings, `puck_eval.py --star --players` caches, `puck_tune.py`): the
  partial scoring (a puck half hidden by a skater or the net) found the puck among its candidates in 92% / 98% of
  carried / loose frames but with about 130 candidates a frame, and alone placed 26.8% (its rewrite had changed the
  classic scoring too: put back exactly, 46.7%). The classic candidates hold the puck in 67% / 79%. What helped: the
  partial candidates only within 20 px of the possession star (a carried puck is within about 18 px of it; the star is
  under the carrier in 95% of carried frames) and a penalty for a candidate place that keeps coming back (the
  goalies' pads and sticks in front of each net, the faceoff dots: the wrong picks were a median 46 px off, mostly
  these). 46.7% -> 53.0% on the tuning stretch, 33.3% -> 39.4% on a stretch of another game (game 4): the same 6
  points, but the level varies by stretch.
- **Puck won, by zone** (`video_report.py`: each change of the possession path in live play, the zone from the camera;
  `--check` the same from the recordings' last carrier and the puck's own Y): per team about 40-50 wins a game on
  video against 37-41 recorded; defending-zone wins close (e.g. 24 / 31 against 27 / 28); attacking-zone wins high by
  2-5 a team (flips of the path, the camera for the puck's zone), the same team ahead in every game; neutral-zone
  wins the weakest. Rough: not reported on its own yet. Tuned offline from the cached readings: a stickier path for
  this count (SWITCH 8: total error 74 -> 54 of 315 recorded wins); waiting for the new team to hold, or the camera's
  place a moment later, changed little: the neutral-zone wins stay short (the camera, not the carrier, gives the
  zone; the star's own place would need the possession pass run again).
- **Events from the sound, tried and dropped** (`audio_events.py`, `sfx_refs.py`): the video keeps the game's audio
  (FLAC); the recordings' shots, checks and passes put on the video's timeline; templates learnt there, and clean
  ones from our own emulator (every effect's start from lastsfx, $FFC016: the replay recorder sets bit 7 of its low
  byte once a frame is saved, so a clear bit 7 is a new effect). Neither found shots, checks or passes even in the
  clean audio (5 of 56 shots): at those effects' starts the loudness barely moves (checks 1.4 x the median before and
  after, passes 0.3-0.4 x): the crowd and organ cover them. Clear: the whistle (4.7 x) and the goal horn (every goal
  in the video found, offset 0.02 s), which the score box gives already.

- **The YouTube report, and a copy of BOS-CHI made as bad** (2026-11-14 / 15): the seven LA-PIT games read their
  teams, finals and goals, but **possession came out LA 100% in every game**: the video is 4:2:0 colour at 39 kb/s,
  blurred [0.3, 0.4, 0.3] across and [0.25, 0.5, 0.25] down against the drawn rink (our recording: 0.2 across, none
  down), so PIT's white and gold stripes blur into the outlines and the ice and few pixels come near a palette slot;
  LA's black took every label. To test without guessing, BOS-CHI made YouTube-like (`ffmpeg fps=30,
  scale=320:246, yuv420p, x264 45 kb/s`, the recordings' timeline copied with fps 30): the same failure (the visitors
  100% in every game), and the score reader split the series into eight games (a second thing to fix there).
  - **The teams, fixed for a soft copy** (`sprites.soft_lr`, `players(..., lr=)`, `possession.py --soft`): every frame
    with team colours drawn in each team's palette over the ice, degraded as the video is (`sprites.degrade`: the blur,
    colour averaged over 2 x 2 in YCbCr), each team's sprite pixels a colour histogram; a video pixel is a team's when
    twice as likely under it. Each skater's team (the sprite pixels in a box over his body) against the recording:
    **92.3% right on the soft copy** (the palette-slot labeller 57.3%; blur 0.2 / 0.15: 91.0%). Tried first and
    dropped: a blob's mean colour against the palettes' (the ice's blend moves every blob; carriers' blobs, 1,200 px at
    the median, hold both teams).
  - **The star is now the weak part:** possession with the new labels still only 45% right on a 200 s stretch, because
    the possession star's search (its pale blue fill) finds the true star among its candidates in 33% of the soft
    copy's frames (the path within 6 px 9%) against 84% / 70% on our recording. The star in the soft copy is a broad
    grey-blue star under the carrier's skates; drawn and degraded like the uniforms its colours are the blue lines'
    (rink colours 11, 13, 15), so a colour search lands on the lines and circles: it needs the star's shape and its
    place under a skater. Next: a shape search, or a template learnt from the video's own surest finds.
  - **The star by its change to the ice** (2026-11-15; `possession.soft_star_candidates`, `star_soft_lr.npy`,
    `possession.py --learn-star`): averaged over 279 frames at the recorded spot the star is there, under the
    carrier, whose body covers its middle; its arms change the ice (140, 239, 239) to about (140, 167, 189): red
    about the same, green and blue down, green more. Each pixel's change from the drawn rink (degraded as the video
    is) is scored by a log-likelihood table, 12 bins a channel (the star's arms at the recorded spot against every
    other changed pixel: learnt from frames of games 2-4 only, every 90th), and the arms' mean summed at each anchor
    on the ice (the static sprites left out). On frames it wasn't learnt from: the true star the top pick 53%, among
    the top 8 76% (the colour search 9% / 33%). A bonus for a detected skater just above a candidate made it worse
    (dropped). The path's settings for these candidates (`SOFT_PATH`: REWARD 8, TOP 8; a weight reaching 1 at a mean
    of 3.5), tuned on a game-1 stretch (frames 4,500-10,500) and checked on game 3 (40,000-46,000): the team right
    72.5% -> 79.0% and 79.3% -> 81.4%.
  - **The teams learnt from the video** (`sprites.soft_skaters`, `SoftTeams`): the 92.3% above was for games where
    Boston was home (white and gold against Chicago's red). Where Chicago was (white, black and red against Boston's
    black and gold) the labeller read most Boston players as Chicago: per game against the recorded players (every
    90th frame), the pixel-vote labeller 85% / 85% / 65% / 66%, about 8.5 home and 3 visitors a frame. Now for a soft
    video: skaters by the blobs' size alone; each one's team from the log ratio summed over a box on his body (8 x 12
    either side); the cut between the teams where a game's skaters split evenly (the best cut was within a point of
    it in every game); then each team's colours learnt from the video's surest skaters (the top and bottom 35%) and
    the skaters labelled again, twice (more rounds drift on the hard pair): **90.2% / 91.6% / 79.4% / 80.3%**. The
    even split assumes both teams equally on screen over the stretch read (a game, or the check's stretches).
  - **Possession on the soft copy:** game 1's stretch right on 77.5% of 1,335 live frames (45% before; home's share
    52.1% against 58.7%), game 3's 83.6% of 1,652 (54.6%: 52.5%). Our own recording: about 84%. With the star placed
    right (within 8 px) the team was right 95%; the star's path is placed right on about half the frames, the
    weak part still.
- **The score boxes on a soft copy** (`game_events.py`; the copy had read as eight games with goals three to a team
  within four seconds): the templates read the scores 99-100% right on live frames when read freely, so the reading
  itself was fine; what broke it was other screens. (1) A break screen read as period 1 at 3:33 with one more goal,
  often enough to hold: `video_report` now skips frames where the camera track found no rink (`read_video(...,
  rink_at)`; the stray reads were all on such frames, 82% of all reads on placed ones). (2) Replays and stoppage
  screens with the rink showing read as 3:33, 6:32, 13:33 in a 3rd period: a new held score is taken only when it
  fits the game so far (`fits`: a later period, or the same period with the clock not run back up and at most one
  goal on) or has held steadily for 5 s (real), the same period and score with the clock never going up (which is
  also the only way in for a new game's 0-0: 0 is always a candidate score, and a break screen's 0-0 had reset a
  game). (3) At a faceoff the boxes fade, and a faint 2 matched 3 better than 2 or 0: a goal is taken only where
  the new score also wins read freely (0-19). (4) In the games built from the readings, a reading whose clock is more
  than 15 game seconds from the median of its period's readings within 15 s (real) either side is dropped
  (`steady`; comparing with the last reading alone let a stray low clock shut out every true reading after it).
  (5) A goal's clock is the first reading with the new score (the clock stops at a goal; the reading before can be
  a moment earlier where frames are skipped). Result on the soft copy: the four games, teams and finals right, all
  27 goals found, 25 within 1 s (2 and 8 s off); our recording, read again with every rule and its camera track
  (`game_events.py ... --camera=TRACK.npz`), 27 of 27 exactly; LA-PIT's seven finals and goal counts as before
  (its score boxes' costs cached per frame and the rules replayed on them). The rules want the camera track: read
  without it (the command line before `--camera`), LA-PIT's games split and lost goals.
- **The soft copy's report against the recordings** (`video_report.py VIDEO OUT --soft --check`): possession within
  1.8-8.1 points (BOS 59.9 / 53.4, 47.6 / 49.4, CHI 56.0 / 47.9, 54.6 / 50.1: game 3 puts the wrong team ahead);
  zone shares within about 4 points; attack-zone possession within 22 game seconds but for two (130 / 212, 136 /
  175); live play 739-860 game seconds against 906 (the camera loses more frames on the soft copy); the puck-won
  counts still rough. **The LA-PIT YouTube report** with it: possession LA 51-59% in six games, PIT 54% in game 3
  (was LA 100% in every game); no recordings to check it against.
- **Live play on a soft copy** (2026-11-15; `game_events.CLOCK_TICKS` / `decode_clocks`, `zone_time.live_ticks`): the
  soft copy's 739-860 game seconds of live play against 906 weren't the camera (it placed 89-93% of the recordings'
  stretches) but the clock. Matched frame by frame with the recordings (their own timers on the timeline; the clean
  video's readings agree), the clock was seen running only 80-92% of the time it ran: the blurred seconds read 8 for
  3 and 9 for 4 (the units cell right on 59% of frames, the tens 88%), and with the reader's prior (within 3 below
  the last reading) one wrong value held for seconds while the clock ran on. The box itself does change: the seconds
  cells' pixels jump (a mean change of 13-30) about every 12 frames (one tick, 0.4 s real) and barely move between.
  - **Ticks:** `read_video` now notes every frame where the two seconds cells change by more than 2 (0-255);
    `live_ticks` merges ticks under 0.15 s apart, takes runs of at least 3 ticks at most 0.9 s apart as live from
    0.2 s before the first to the last, where a score-box reading is near. Against the recordings: the clock seen
    running 92-98% of the time (was 80-92%), stoppage frames taken as live 13-32 game seconds a game (13-33 before).
    `video_report` uses the ticks alone with `--soft`, and either the ticks or the digits otherwise.
  - **The clock as one path** (`decode_clocks`, Viterbi over each period's stretch of readings: holding or running
    down at most one game second per 0.4 s real is free, any other change costs 150): the soft copy's clock within
    1 s of the truth on 79-93% of frames (69-89% read one at a time). It can't fix a digit that misreads the same way
    for seconds on end: a stopped 1:29 still reads 1:39 (2 read as 3, the tens cell's commonest confusion).
  - **Result**, soft copy: live play 842 / 912 / 872 / 890 game seconds against 906 / 907 / 907 / 906 (was 739 / 860
    / 787 / 808); goals 26 of 27 within 1 s (25), game 1's 1:29 the one off (1:39); possession and zone shares much
    as before (home 59.2 / 48.1 / 55.4 / 55.5% against 53.4 / 49.4 / 47.9 / 50.1; neutral zone 2-4 points low, as
    on the clean video). Clean recording: live play 883-896 (875-883), 27 of 27 goals, the rest within a point of
    before. LA-PIT read again with both (and the zone edges below): the same seven games, finals and goals; live
    play 912-1,142 game seconds a game (it never had the shortfall), most goal clocks a second earlier (as on
    BOS-CHI, where that put them on the recordings), the neutral zone 1.5-2.7 points higher; no recordings to check.
- **The neutral zone read low** (2026-11-15; `zone_time.zone_cam`, `CAM_BLUE` / `CAM_BLUE_SHARP`): both videos read
  it 2-4 points under the recordings. The camera is no stand-in for the puck to the unit: on the soft copy, matched
  frame by frame, the puck is 19 under the camera on median, the middle half from 50 under to 38 over. Read at the
  blue lines (+-64), the narrow neutral zone lost more frames than it gained (1,442 out, 906 in). Its velocity
  doesn't help (the fit's own term small and the wrong way). The zones' edges for a camera's place are now
  widened instead: +-78 on a soft copy (each game's shares within about 2 points, the frames' zones right 84.0%
  against 83.4%), +-70 on a sharp recording (its track keeps closer to the puck; 78 put it 1-2.5 points high).
  Neutral zone, soft copy 22.2 / 21.2 / 22.8 / 19.9% against 21.9 / 22.5 / 23.0 / 19.9; recording 22.0 / 22.6 /
  23.4 / 19.1%. Tuned on the four games they were checked on: another series would test them.
- **Where the soft copy's star path goes wrong** (2026-11-15, on the cached candidates of the two check stretches,
  game 1 frames 4,500-10,500 and game 3 40,000-46,000; no code changed): the star placed within 8 px on 53% / 37% of
  the frames it shows. The true star is among the 16 candidates on only 65% / 67% of them (the ceiling for any
  path). The wrong places are other skaters, not open ice or a fixed spot on the rink: no true-star candidate at all
  on 34% / 32%, the true one a candidate but another skater's taken on 12% / 30%. Neither the path's settings
  (SIGMA0, SPEED, GAP, TOP: a plateau around today's) nor a candidate weight learnt from the score, its rank, its
  margin over the frame's best and its place against the nearest skater (fitted on game 1) did better on game 3
  (placed 37.5%, team 79% against 81%). Next for it: the candidate search itself (a third of frames with no true
  candidate) and something that tells the carrier's star from the ice disturbed under other skaters.
  - Why the true star isn't a candidate (game 3's stretch, every 3rd frame, 1,643 with it shown): a candidate (top
    16) 66%; off the picture altogether 14% (above or below it: the game shows the star, nothing to find); in the
    rows below the score boxes' top (186-223) 7%, where the search never looked though the ice shows between the
    boxes (x 72-184); ranked 17th-64th 6%; no positive score near it 5%; suppressed or on a static sprite 2%.
    Searching the bottom strip between the boxes (and the soft skaters there too) didn't pay: the team right 82.8%
    (candidates and skaters) and 83.5% (candidates only) against 83.6% on the same stretch; not kept.
- **The puck won on the soft copy, measured** (2026-11-15; each change of the last carrier's team in the recordings,
  frame by frame on the timeline, against each change of the video's team path in live play): 311 true wins in the
  four games (70-94 a game, as the report's recording column), the video 259 (WIN_SWITCH 8). Within 1 s (real) and
  to the same team 133 match: 43% of the true found, 51% of the video's real; within 2 s 58% / 69%. Where they match,
  the zone agrees 91%. By how long the winner then kept the puck: under 0.5 s none found, 0.5-1 s 11%, 1-2 s 30%,
  2-5 s 44%, 5 s and more 52%. Even for wins held 2 s+ the nearest video change to the same team is spread from
  1.5 s early to 0.1 s late (the middle half; a tenth 1.7 s late or more, 9% none within 10 s): the star path's jitter,
  not the counting rule. SWITCH 5 balances found and real (49% / 47%, the per-team-and-zone counts off by 78 in all
  against 102), higher SWITCH finds fewer; a minimum hold or a later frame for the zone changes little. So the counts
  stay rough on a soft copy until the star is placed better; the report keeps WIN_SWITCH 8 (tuned on the recording).
- **The star's look learnt, tried** (2026-11-15; no gain, not kept): from the soft BOS-CHI copy, every 10th frame of
  live play with the star shown inside the picture (1,126 frames; 298 more with it off the picture), each frame's top
  24 candidates and the true spot as patches of the change from the drawn rink (26 x 28 px round the anchor). A
  reranker (a small net over the patch and the candidate's score, softmax over each frame's candidates) learnt on
  games 1, 2 and 4 and tested on game 3 picks the right candidate (within 6 px) on 8-16% of frames, against 15.7% for
  the plain score: full patches overfit, pooled ones (4 or 7 px), stronger weight decay and mirrored copies only come
  level. A single frame's top candidate is rarely the star (the path through the frames does the work), and a
  frame's picture alone doesn't tell the carrier's star from the change under any other skater's feet: on a copy this
  soft the star's fill is gone and what shows of its arms is the same blur as skates on ice. The puck isn't a way
  round it either (placed on about half of frames even on the recording). So the soft copy's possession stays at
  about 83% right; a sharper copy is what reads better (the recording's star search finds the fill: 90%).
- **The clean recording's frame rate** (2026-11-15): RetroArch's mkv dumps say "62.50 fps, 59.94 tbr" and the frames
  (decoded as stored) come at 59.92 a second (video_sync's fit); `camera_track.video_fps` took the 62.50, so every time
  on BOS-CHI's recording read 4% short. It now takes tbr (YouTube's copies: 30 either way, unchanged). The recording's
  report read again: live play 920-933 game seconds against 906-907 (883-896 before: part of what had been put down to
  the camera was the rate); goals, possession and zones unchanged.
- **Faceoffs from the video** (`video_report.py` FO_*, 2026-11-15): in the recordings the first touch after the drop
  (0.2-0.5 s real) is always the faceoff winner (53 of 53), but by 1.5 s the winner still has it in only 31. A faceoff
  is a start of the clock's live run lasting 2 s or more, after a stop of 2.5 s or more, with the camera lost 1.5-6 s
  before it (the close-up faceoff box); the other run starts (twice as many) are breaks in the ticks, most under 1.5
  s long. The winner: the star's team seen most 0.2-1.0 s after the start (0.2-2.5 s if none); before that the star is
  still on the carrier from before the whistle. The zone: the camera's place at the start against cut-offs of its own
  (-60, 180): the neutral dots' camera place (up to 142) is past the play zones' edge. Against the recordings, per
  faceoff: **soft copy 51 of 53 found (1 false), winner right 44 of 51, zone 51 of 51; recording 50 of 53 (1 false),
  winner 38 of 50 (2 none), zone 49 of 50** (the recording's star search often finds no star for the first second
  after the drop). Per game the counts are 10-18 against 11-18 and the winners within 1-2 a team. The report has
  faceoffs won by team and by zone; LA-PIT's seven games read 8-18 faceoffs each.
- **Possession from the joypad stars** (`possession.py --pads`, `video_report.py --pads`, 2026-11-15; the user's
  idea: in a game between two people the carrier is always a person's skater, and each person's skater stands on a
  joypad star outline): in BOS-CHI's four games the carrier is a person-controlled record on 64,687 of 64,699 carried
  samples. The outlines: pad 1 frame 390 in navy (0, 0, 99), pad 2 frame 391 in pink-red (206, 69, 99), drawn at the
  skater's spot (x = X - Hpos + 129, y = 112 - Y + Vpos), the person's skater number and position in grey below;
  $BE78's nibbles 1 / 2 hold the records they sit on (nibble 0 the possession star's). The possession star's fill
  looked for only inside the two: on the recording (1,425 frames, every 60th) each outline placed within 4 px on
  89-90% of frames where it's in the picture, the carrier the right one of the two on 98.4%, per frame a team on
  64% of frames, right on 97%. A star can be missing (off the picture: often after a clear down the ice), so each is
  found or ruled out on its own (outline share 0.2; off the picture 0.13-0.18). Each pad's team: the detected players
  under its outline by majority (game 1: 161-20 and 194-3). On a stretch of game 1 (8,000 frames, every 4th, 1,612
  live): **the team with the puck right on 93.1%** (carried 97.8%, loose 82.3%: a loose puck's star stays on the last
  carrier after his person has switched skaters) against about 85% from the whole-picture star search; the team path
  is the readings held (`hold_path`, a lone disagreeing reading dropped): team_path's switching cost lagged every
  change (89.2% at best). On the soft YouTube-like copy the outlines don't survive (2-pixel lines blurred into the
  ice: found on 14-35% of frames even by learnt templates), so this is for sharp videos; the plan (the user's): get
  every part right on a large clean recording first, then blur in steps toward real streams.
  **The four games** (`video_report.py --pads --check`): pads' teams by votes 589-75 / 693-5 down to 641-3 / 662-4;
  the team with the puck right on 93.5 / 92.9 / 93.1 / 90.6% of live frames (the whole-picture search 88.1 / 83.5 /
  86.3 / 84.7%); possession shares within 0.6-2.0 points of the recordings (before 0.6-3.3). Changes of possession
  are counted from `confirm_path` (3 readings in a row of the other team; held readings make two false changes of
  every wrong one): within 1 s (real) of the recording's, same team, 67-86% of the true found and 74-79% of the
  video's real (the star search 59-77% / 54-72%; the soft copy 43% / 51%); their zones (from the camera) stay rough.
  Faceoff winners right on 46 of 50 (38 before).
  **The zone of a puck won, and a loose puck's star** (2026-11-16): each change's zone is where the new team's run
  of readings began (the carrier's spot, Y = 112 + Vpos - y). Win by win against the recording (each change of the
  last carrier's team, zone by the puck's Y) the zone was already right on 240 of 246 matched wins; the per-zone
  totals were off because of which wins were counted. The cause: while the puck is loose the possession star stays
  where the puck came loose ($BE78 nibble 0 = $E: the pad not moved; in two games' loose samples 2,841 on no skater,
  317 on the other team), and the other person's skater crossing it read as his team carrying. PAD_CENTRE: the fill
  must be centred on the outline (within 2 px): wrong readings 0.9% -> 0.2% carried, 4.1% -> 1.1% loose. Then the
  held readings are best for everything (confirm_path no longer used for counting): the team with the puck right on
  **94.0-96.3%** of live frames; changes 72 / 93 / 71 / 60 against the recordings' 71 / 94 / 71 / 70, 73-91% of the
  true found within 1 s (real) and 85-92% of the video's real; over the four games 258 of 315 wins matched (within
  -0.5 to +2 s), the zone right on 253, the change a median 0.06 s after the true one; 39 of the video's unmatched.
  Of the 57 missed, 34 came while the video already showed the winner's team, though the loser's possession before
  it had been read (512 right readings, 14 wrong): the video's change came over 0.5 s before the recording's (the
  star and the last carrier not moving together; not followed further). Faceoff winners 45 of 50.
- **Shots on goal from the video, tried** (2026-11-16; BOS-CHI's recording; not kept). The aim: shots, the stat that
  best explains a result. From the recordings, 353 events (each possession that ended in its team's attacking zone,
  and each shot; 92 shots on goal), each followed in the video for 1.25 s (`runs/vision/shot_frames.pkl`,
  `shot_dark.pkl`). What doesn't separate shots: the carrier's sprite (shots and passes share their swing frames:
  77 of the 105 frames seen in a shot animation also in a pass's; frames94's SPFswing "pass and shot swings"); how a
  possession ends (shots end at a median 65 from the net, passes 106, lost pucks 81, with wide overlap); the
  goalie's animation (no save animation: saves are geometry; his commonest one during shots, 05d0, is 27% of his
  other samples). Following the puck (puck_track.path over each window, from the true start): the loose puck placed
  on 23% of frames, shots on goal a median 3%: the finder's top 20 lack the puck on 24-44% of on-ice frames and
  62-88% of lifted ones. A shot as a hypothesis (a straight line from the start to the goal mouth at 1.5-6 units a
  frame, the share of frames with the puck at the predicted spot): on the finder's candidates 59% of shots on goal at
  8% of passes / lost pucks called shots; on a puck-dark mask (dark pixels where the drawn rink is light: the true
  puck 91% / 85% / 34% on the ice / up to 8 / higher, but 9.6% of random spots) 72% at a precision of 48%; keeping
  only isolated dark pixels loses the puck beside skaters (59% kept at best) and does worse. Lines, distance and what
  came next (who took the puck, how soon, a stoppage) together in a logistic model (trained on three games, tested on
  the fourth): 52% of shots on goal found at 65% precision; per game 18 / 28 / 15 / 13 called against 23 / 30 / 12 /
  27. Not good enough to report. A puck detector that holds through lifts and near players is what it would take.
- **A learnt puck detector** (2026-11-16; the clean recording; scratch scripts, not yet in the reader): every 15th frame
  of live play, the true puck's 13 x 13 patch (frame and its change from the drawn rink; 5,459) against 20 other
  puck-dark pixels a frame (114,540); a small net (32 hidden) per held-out game. Per spot: area under the curve
  0.97-0.98, the puck above 1% of the other dark spots on 88-90%. Per frame (every dark pixel scored, the best 15
  spots 5 px apart, each game by the net that never saw it): the puck the best spot on 70% / 72% of frames carried /
  loose on the ice, 57% loose and up to 8 high, 12% higher (lifted pucks still mostly missed). **Shots** with it (the
  line test on spots scoring 0.5+): 73% of shots on goal found at 74% precision (the finder's best: 52% at 65%);
  stricter, 67% at 81%, 45% at 87%.
- **Shots from the video alone, step 1** (2026-11-16; scratch scripts vevents / puck_scan_v / shot_v_eval*): the
  candidates are the video's own: each run of joypad-star readings of a team ending in its attacking zone (283 in the
  four games; they catch 86 of the 92 shots on goal within 0.5 s before to 1.5 s after). The release is a median 1
  frame after the last sighting (a quarter 11-29 later) but 19 units from the carrier's spot (the star is his feet,
  the puck on his stick): so the line test starts from the learnt detector's spots within 30 of him, 0-24 frames on;
  a line counts only while the shooting team isn't read with the puck again, at 2.5+ units a frame, and not in the
  last 20 units before the goal line (the goalie's pads and the net score as pucks). Line share alone (spots scoring
  0.9+): shots on goal median 0.56, other candidates 0.16; 52% of shots on goal found at 63% precision. The others
  scoring high are mostly lost pucks, hits and steals in the slot and intercepted passes (a crowded slot gives the
  detector skates and pants). With distance and what came next (who is read next and when, the clock stopping) in a
  logistic model (three games to train, the fourth to test): 65% found at 61% precision, or 47% at 73%; per game 22 /
  29 / 26 / 21 called against 23 / 30 / 12 / 27 (game 3, with few shots, doubled). Not yet reportable. What would
  help: a detector that holds in a crowd, and more training games (four games, 92 shots, is little).
- **The puck detector, round 2: hard examples** (2026-11-16, not kept): 105,450 17 x 17 patches from 8,394 frames:
  the true puck (7,893), the round-1 detector's false spots scoring 0.3+ (63,985: skates, pants, sticks in the slot)
  weighted double, and random puck-dark pixels; a 64-hidden net per held-out game. Against the hard spots the puck
  scores higher than round 1's (area under the curve 0.92-0.94, round 1 0.86 on the same patches), but on the shots it
  does worse: with spots scoring 0.9+, 52% of shots on goal at 51% precision (round 1: 63% at 55%); the real puck's
  scores fell with the hard spots' (shots' median line share 0.41, round 1 0.56). Round 1 stays.
- **The sound track** (2026-11-16, scratch scripts audio_*.py; runs/vision/audio): the clean recording carries
  lossless stereo sound (FLAC, 44.1 kHz). **It drifts against the picture: lag = 0.024 s + 0.224% of the video time**
  (0.4 s in game 1 to 4.7 s in game 4; fitted from the onsets around the recordings' shots and hits, residuals 0.06 s).
  Corrected, the onset strength (spectral flux, 10 ms) peaks 0.06 s before a recorded shot (1.48 against 0.34 at
  random), less at passes and hits. The ROM's 11 PCM samples don't match the track at any playback rate (4-16 kHz,
  in windows on the shots): the emulator's sample output is filtered and mixed, so the shot sound was learnt instead:
  each onset's 24 log band levels over 0.18 s against the 0.5 s before, a small net, three games to train and the
  fourth to test, live play only (the video reader's live frames; half the false calls were in replays and
  intermissions). 111 of 120 live shots have an onset at the right moment, but the sound alone separates them only
  so far: 45% at 55% precision, 35% at 71%. Added to step 1's video signs (the best shot score and hit score in the
  0.2 s before to 0.8 s after the carrier's last sighting, and the loudest onset): **shots on goal 60% at 75%
  precision (video alone 47% at 73%), 67% at 65% (65% at 61%)**. A help, not the answer; more games to learn from
  would help the sound most (184 shot onsets).
- **More clean Genesis sessions** (2026-11-16): the user's RetroArch recordings folder
  (`%USERPROFILE%\RetroArch-1.17-Win64\recordings`, 124 videos since 2026-04-16) holds 11 sessions that overlap the
  helper's match files (from 2026-10-16): 4 new Genesis ones (nhl94: BOS-DAL 10-17, five games; BOS-WPG 10-18, four;
  BOS-LA 10-23, three; BOS-TOR 11-01, four) beside BOS-CHI, and 7 SNES (the NHL94_Classic TOR series, the WCOH game).
  Chunk 1: `tools/video_sync.py` placed all 16 new games (3-10 stretches a game; timelines in
  runs/vision/sync); make_replay's checks and goal stills: 133 of 134 goals read right (the clock at or one second
  above the goal's), the one wrong (11-01 game 4's overtime goal, 13 game seconds off) in that game's last stretch,
  which rests on 4 matches at score 1.05: stretches on 4 or fewer matches scoring under 1.2 are to be left out.

Next: the extras and identities through crowds, the puck, events from the clock and score
(goals, whistles), replays, and finding the game's picture inside a stream's layout for VODs.

### Inverse rendering: the screen as a function of the game's state (feasibility, 2026-11-16)

A change of approach (the user approved a test): instead of learning to spot the puck in the pixels, find the state
that draws the frame. A clean Genesis recording is the rink (drawn from the ROM at the camera), about 16 sprites
(each a ROM animation frame in a team palette, mirrored or not) and the HUD in the ROM's font. Tested on
nhl94_playoffs-261113-133619.mkv (BOS-CHI, game 1) against its match file (scratch scripts inv1-inv5):

- **The recording is lossless and stretched nearest-neighbour** (H.264 High 4:4:4 Predictive, planar RGB, 320x224;
  the game draws 256 wide): output column i is game column floor((i + 0.5) x 0.8 - 0.25), each game column whole, so
  the game's own 256-wide frame comes back exactly by taking one video column per game column (the old bilinear
  squeeze blurred neighbours). The ROM's rink at the tracked camera (rink-map pixel = (x + Hpos + 64, y - Vpos +
  256)) matches 85-88% of the pixels exactly (the rest: sprites, the centre-ice logo, the crowd's animation, the HUD);
  sprite colours match within 2 (the recording's green levels: 32 for 33, 138 for 140, 207 for 206).
- **Every player's sprite identified from the video alone:** each on-screen player in 6 frames (25 players), every
  ROM frame 1-845, both mirrorings, his team's palette, offsets within 10 pixels of his recorded spot, scored by the
  template pixels matching the video less those that don't (a pixel left showing the rink exactly counts against):
  the best was the frame the match file records for him (within 4 samples) **25 times of 25**, goalies included,
  mirroring right; right frames score 0.56-0.80 a pixel, the best wrong full-size frame clearly lower. The animation
  frame says what the player is doing (skating with the puck, shooting, passing, checking, falling), read directly.
- **The puck and its height:** the puck's frames 395-404 found (score over 0.5) in 30 of 35 frames near its recorded
  spot; on the ice its shadow (frame 394) is under it; in the air the shadow shows, and the gap between them read the
  recorded height in the 3 frames where both were found (5 for 5, 3 for 1-4, 3 for 0-7 rising). Two high pucks
  (heights 10 and 13) were missed: the search for an airborne puck was placed wrongly (to fix).
- **Still loose:** the match file's samples are not frame-locked, so a recorded state lines up with the video within
  a few samples and pixels (best offsets 0-6 samples, 1-4 pixels); the identification doesn't need it.

Next (the plan): read whole frames without the match file (sprite blobs from the background, each identified; the
puck and shadow; the HUD by the ROM's font), track the 12 skaters through frames (animation sequences and motion
predict the next frame, so a search is small and fast), fill a hidden puck from the game's physics, and write a
pseudo match file for the converter, then compare event by event with the 40 recorded games.

**Whole frames, tracked (chunk 4, 2026-11-16; `analysis/vision/inverse.py`).** The reader without the match file: the
teams from the score box's abbreviations (hud_read, its geometry fitted to the video), their palettes from the ROM;
the camera from camera_track; static sprites and the boards masked. New sprites front to back from seeds at the
residual's lowest pixels: every player template's silhouette correlated with the sprite pixels by FFT (all offsets at
once, about 0.2 s a search), the best 30 placements scored in full for both teams, the accepted sprite's pixels then
occluded for those behind it. Templates without team colours (sticks, effects, frame 391) are left out. Tracks follow
the rink (the camera's move shifts them), each next frame among those that follow the current one in recorded games
(games 2-4), searched within 3 pixels; every 15 frames a track's identity is searched again; new sprites every 6
frames, or at once when 250 sprite pixels are unexplained. The sprite's point is 8 rows above 120 - Y + Vpos
(screen y = 112 - Y + Vpos). On BOS-CHI game 1, 300 frames from 6200 (a fast pan included), against the match file
(a read of his team within 4 pixels of a recorded on-screen player): **95.3% of 1,597 player appearances found, the
animation frame right in 100% of them, 0.09 extra sprites a frame, 1.7 frames a second** (first version: 64% found,
3.9 extras a frame, 0.17 frames a second; fixed: a fixed-palette template locking onto a player, tracks lost in a
pan, and the search's speed).

**The puck (2026-11-17, `inverse.read_puck_all`).** Seen loose: each puck frame (395-404) where no player sprite
explains the pixels, near the predicted point first, else at every small leftover blob; it counts when 80% of its
pixels match exactly and at most 20% of the ring around it shows puck colours (a dark sliver inside a skate or a stick
doesn't count: without this test frame 402 matched specks everywhere and only a third of reads were right); the shadow
(394) straight below gives the height. Carried: the game keeps it at the carrier's stick blade, the ROM's HotList
point of his frame ($A44C8, x negated when mirrored), so a read player's blade showing half a flat puck, or failing that
the blade nearest the last puck (16 pixels), places it. Same 300 frames: the puck read in 82% of frames with it on
screen and within 4 pixels of the recording in 72% (seen 83 of 91 right, on a stick 58 of 66, nearest stick 72 of 86),
the height within 2 as well in 70.6%; in the air 18 of 25 right with their height. The screen point: sx = 128 + X -
Hpos, sy = 112 - Y + Vpos (as the players').

**The puck with memory (2026-11-17, `inverse.PuckTracker`).** read_puck_all decided each frame alone; the tracker
keeps the carrier and the loose puck's velocity (rink units, so a pan doesn't move them). In order: the puck seen on
the ice within 3 pixels of a read player's blade is his; seen elsewhere it is loose (velocity from the last seen
point); a blade showing half a flat puck counts only the puck-coloured pixels that no read sprite draws there itself
(the old test took dark skate and stick pixels for a puck: at frame 27000, 36 of 67 such reads were the wrong skater,
now 36 of 37); a skater in a carry-only frame (CARRY_FRAMES: 34 frames drawn with the puck 97% or more of the time in
games 2-4, the skate-with-puck strides; they cover only 30% of carrying, the plain skating frames being shared); the
last carrier while he is still read; a loose puck nobody sees coasts on its velocity (0.998 a frame) for up to 20
frames and is given to a blade it reaches (6 pixels); last, the nearest blade (16). Puck within 4 pixels of the
recording, BOS-CHI game 1, 300 frames each:

| from frame | read before | within 4 px before | read now | within 4 px now |
|---|---|---|---|---|
| 6200 | 82.1% | 72.0% | 96.6% | 87.5% |
| 18000 | 91.4% | 72.0% | 100% | 81.1% |
| 27000 | 81.3% | 57.3% | 92.3% | 77.7% |

What's left: the last carrier kept after the puck left him unseen (a pass or steal the reader missed: 15 of 47 such
frames right at 27000, 25 of 38 at 18000), coasting that goes wrong (14 of 26 at 18000), and a goalie's frozen puck a
few pixels off. A learnt per-frame carry point was no help: the recordings aren't frame-locked, so the ROM's HotList
point stays (where the puck shows at a blade it is right 99% of the time).

**From the video to the converter's events (chunk 6, 2026-11-17; `analysis/vision/pseudo_match.py`).** The reader's
tracks (now each with its own number) and PuckTracker over two 40-second stretches of BOS-CHI game 1 (video frames
6200 and 17000, 2,400 each, 2-3 frames a second) made into a match file on the recorded file's samples: each track a
record of its team (a goalie frame: record 5 / 11; a new track the free record nearest its last spot), positions, frames
and mirroring as read, anim and facing the most common for the frame in games 2-4, the puck and its carrier's record as
owner (gaps under 8 samples filled), the puck hidden where the clock has stood 90 samples and the puck isn't seen. The
clock, score, period, stats and goals are the recorded file's (what the score box shows: hud_read reads them; not yet
joined in). Then export_match.analyse on it and on the recorded slice, events matched by kind and team within 0.6 s:

| | recorded | read | matched |
|---|---|---|---|
| hits | 15 | 15 | 15 |
| passes | 28 | 22 | 19 |
| zone entries | 12 | 11 | 10 |
| shots | 6 | 8 | 5 |
| faceoffs | 1 | 1 | 1 |
| turnovers | 9 | 16 | 8 |
| check attempts | 7 | 0 | 0 (they need the person-controlled skaters: the joypad stars, not joined in) |

Possession: the recording's carried samples read as carried 78% (2,156 of 2,747), the team right 76%. Two changes got
there: the owner steadied and the puck hidden at stoppages (possession 62% to 73%, the faceoff found, false
turnovers 12 to 9), and a seen puck counted as carried when it is within 10 pixels of a blade and moving with that
skater (within 3 pixels a frame of his velocity; the old test, 3 pixels of the blade, caught 65 of 576 carried
frames: the carried puck dribbles 5-15 pixels from the HotList point; a steady offset from the blade was no help).
Left: false "lost the puck" turnovers where the carrier is off the screen or swapped to the other team (most at
17000), shots read twice around the goal mouth, and the check attempts.

**Stars and an out-of-view carrier (chunk 7, 2026-11-17).** The game draws a filled star (frame 392) under the puck
carrier, and outline stars (390 / 391) under the skaters the people control, at the player's own sprite point
(`inverse.read_stars`: each star's template matched within a pixel of every track's point, 60% of its pixels). The
puck tracker now takes the possession star as the carrier (after a puck seen on the ice and a blade showing it), and
keeps a carrier who goes out of the read area (under the score box, off a side) for up to 180 frames instead of
handing the puck to the nearest visible stick (at 17000 that had given it to the other team for seconds). The joypad
stars give the pseudo match's `ctrl`. Owner gaps of mixed kinds (another skater for a sample, then nobody) are filled
when the same carrier comes back within 8 samples. The same two stretches:

| | recorded | read | matched |
|---|---|---|---|
| hits | 15 | 15 | 15 |
| passes | 28 | 24 | 21 |
| zone entries | 12 | 12 | 11 |
| shots | 6 | 8 | 5 |
| faceoffs | 1 | 1 | 1 |
| turnovers | 9 | 11 | 8 |
| check attempts | 7 | 1 | 1 |

Possession: 85% of the recording's carried samples read as carried (2,331 of 2,747), the team right in all but one.
Check attempts start from the `lunge` (burst) animation, which draws the same sprite frames as plain skating, so the
frame-to-anim table can't show it: it would take the skater's sudden speed. Left: the burst, shots read twice around
the goal mouth, the score box (hud_read) joined in place of the recorded clock and score, and longer stretches.

**A full period, the score box joined (chunk 8, 2026-11-17).** The reader's runner now reads the score box every
frame (hud_read on the reader's own native frames: clock, period and score right in 99 of 99 checked frames), and the
pseudo match takes its clock, period and score from it (only the shots-on-goal counts, the stats snapshots and the
goals' scorers still come from the recording). Also: each pad's skater is the last track seen on its joypad star (a
star hidden for a frame no longer drops him); a read burst (its own frames, 41, 46 ... 76) is dated 4 samples earlier,
since the pad has often switched to another skater by the time its frames show (check attempts in the two stretches
from 2 of 7 to 4 of 7); the puck's height is the read shadow gap x 0.72 + 0.8 (the gap overstates it: fitted on 264
airborne reads); the puck velocity is the slope over the last read frames, capped at 9 pixels a frame. A rule marking
fast releases toward the goal mouth as shots was tried and left off: over the period it found no more shots, only
false ones. BOS-CHI game 1's first period (video frames 2980-12044, about 2.5 minutes of play, 8,846 samples):

| | recorded | read | matched |
|---|---|---|---|
| hits | 19 | 19 | 19 |
| zone entries | 18 | 18 | 15 |
| faceoffs | 3 | 6 | 3 |
| passes | 36 | 32 | 24 |
| shots | 13 | 20 | 10 |
| turnovers | 14 | 18 | 8 |
| check attempts | 14 | 10 | 4 |

Possession: 79% of the recording's carried samples read as carried, the team right in all but 10. What's left: extra
shots and turnovers (frames shared by shots and passes: a release would have to be judged by where the puck goes),
extra faceoffs (stoppages read where the clock only paused), check attempts, and speed (the reader with the score box
and stars runs at 1-2 frames a second: a period takes about 75 minutes in two workers).

**Releases judged by where the puck goes (chunk 9, 2026-11-18).** A release (a shot or pass frame, or the puck simply
leaving its carrier) is now named by its destination within 90 samples: a teammate reached makes it a pass, the goal
mouth or the other team's goalie makes it a shot, and otherwise the line the puck travels is followed to the goal
line: crossing it within 60 of the middle is a shot, wider a pass (a rim or a dump). The puck velocity is the slope
over the last 12 read frames. Same period:

| | recorded | read | matched |
|---|---|---|---|
| passes | 36 | 36 | 27 |
| shots | 13 | 17 | 10 |
| turnovers | 14 | 19 | 9 |

Passes found rise from 24 to 27, false shots fall from 10 to 7. Profiled over 150 frames: the score box's fit runs
once at start (about 220 s), then the score box's clock read, the reader's full search and the puck search take most
of each frame. Next: the fit cached once per video, a cheaper clock read, the false faceoffs at clock pauses (one
found: the clock standing at 89 with the puck off screen) and the extra turnovers.

Speed, the same answers (2026-11-18): the score box's fit is kept beside the video (VIDEO.hudfit.json) and reused;
each score-box cell's template differences are kept by its exact pixels (a lossless video repeats a cell until the
clock changes), so the score box now costs under 1% of a frame; the puck search first tests n // 5 + 1 of a puck
frame's n pixels at each placement (a placement matching 80% has at least one of them right) and skips the rest.
Over 150 frames: puck search 40 s to 18 s, the whole run 113 s to 91 s, every row identical. The sprite search (the
FFT silhouettes, about 57 s of the 91) is what's left. Most of that was searches for new players that found none: the unexplained pixels
were over the reader's threshold every frame, nearly all of them the joypad and possession stars at the skaters' feet
and the number and pad letter under a person's skater (two greys, codes 438 and 292). The tracker now marks those as
explained (`Reader.feet_marks`: a star of frames 390-392 within a pixel of a live track's point, 60% of its pixels
right; under a pad star, the label's greys in the box below). Over 150 frames, 214 searches instead of 792, finding
the same 13 new players. The two 40 s stretches: every event count the same or better (one false shot fewer,
possession 2,342 of 2,747 carried samples against 2,331), and the reader runs at about 4 frames a second (1.5-2
before): a period in two workers takes about 20 minutes rather than 75.

**Faceoffs right (2026-11-18).** The full period's three extra faceoffs were three kinds of false stoppage: one
split in two (the game stops the clock at the whistle but hides the puck a few seconds later; a stray sighting
between, and a one-sample misread of the clock, 89 then 71 then 89, cut it), slivers of a few unseen samples just
after a faceoff, and the period's end (0:00, the puck gone for the intermission; the recording has no stoppage there).
Now a misread clock value that comes back within 12 samples is dropped, stoppages within 150 samples of each other
with the clock unchanged are one, a stoppage under 60 samples is none, and none is made at 0:00. Faceoffs: 3 read, 3
matched, 3 recorded (6 read before); every other count the same, the 40 s stretches unchanged. Scrums read as the
puck changing hands back and forth (record 9, then 4 for 6 samples, then 9 again, with loose samples between) are
smoothed: another team's spell under FLICK = 24 samples (0.4 s real) between two of the same carrier, loose gaps up
to 24 on each side, is his. Full period: turnovers 17 read (19 before), the 9 matched kept, possession 3,904 of 4,920
carried samples (3,886); 40 samples took real ones. The 40 s stretches unchanged. A track's record now follows what it
draws: one first seen in a goalie-like frame that then skates (or a goalie first seen in a skater's frame) moves once
10 of its frames say so, swapping with the record's holder. The away team's carrier had sat in its goalie's record
(role 0), so no check on him could be an attempt. Full period: check attempts 6 of 14 matched (4), 12 read;
turnovers 10 matched of 17 read; possession 3,937; zone entries 19 read (one more). The 40 s stretches unchanged.

Bursts from the skating, tried and left off (2026-11-18). A check burst's first frames are skating frames, so most
missed check attempts are bursts the read never shows. On the recorded positions (games 3-4), where a check is
possible (the person's skater, the other team carrying within 70), a speed gain of 70 units a second over 6 samples
against the 6 before finds 71% of burst starts at 81% precision (60: 78% at 67%). On the video's read positions it
added one matched attempt for 6-9 false ones at gains of 50-90: the sprite points move too unevenly
(`BURST_GAIN`, 0 = off). The full period re-read with the faster reader agrees with the runs above: shots 11 of 13
matched (16 read), passes 27 (35 read), turnovers 10 (17 read), check attempts 6 (11 read), faceoffs 3 of 3,
possession 4,000 of 4,920.

**A game never tuned on (2026-11-18).** BOS-CHI game 2's first 2.5 minutes of play (video frames 35922-44986, the
same length as game 1's period), with everything learnt (the reader's transitions, the frame-to-anim maps) from games
1, 3 and 4 only (`TEST_GAME=1` in the scratch runners), read at about 6.6 frames a second:

| | game 1 P1 (tuned on): recorded / read / matched | game 2 (never seen) |
|---|---|---|
| hits | 19 / 19 / 19 | 15 / 15 / 15 |
| faceoffs | 3 / 3 / 3 | 8 / 8 / 8 |
| shots | 13 / 16 / 11 | 13 / 17 / 10 |
| passes | 36 / 35 / 27 | 22 / 24 / 13 |
| turnovers | 14 / 17 / 10 | 11 / 19 / 9 |
| zone entries | 18 / 19 / 15 | 14 / 10 / 10 |
| check attempts | 14 / 11 / 6 | 12 / 7 / 4 |
| possession (carried read as carried; team right) | 81%; ~100% | 81%; 97% |

Hits, faceoffs, shots and possession hold on a game never seen; passes (59% matched against 75%), zone entries and
false turnovers (10 against 7) are weaker there, so those rules carry some of game 1 in them. Next: why game 2's
passes and entries are missed.

Game 2's extra passes were mostly shots, three of them goals: the release was named a shot, but the shooter's
follow-through frames (shared by shots and passes, read as a pass by default) made a second release, a "pass". The
verdict now rewrites the follow-through too (up to FOLLOW = 24 samples while the frames are shot / pass frames). That
cost two real passes, both into one-timers (the puck reached the net, so the pass was named a shot); now a loose puck
that turns hard (over 60 degrees across 4 samples each side) within 25 of a teammate makes the release his pass.
Game 1: passes 29 of 36 matched, 34 read (27, 35); shots 15 read, 11 matched. Game 2: passes 12 of 22, 21 read (13,
24); shots 16 read, 10 matched. Everything else the same on both. Game 2's false turnovers were mostly a pass in flight
read as an opponent "having" the puck for a single sample (a pick-off, then a takeaway): a possession under MIN_SPELL
= 2 samples with the puck loose either side is now loose. Game 2: turnovers 14 read, 9 matched (19, 9); game 1:
turnovers the same, passes 28 matched (29). 3-4 samples cost game 1 two more passes (quick touches). The rest of game
2's false turnovers are the carrier given to a nearby player in a crowd. A goalie frame is now one goalies draw 5+ times and
mostly they (GOALIE_SHARE 80% of its uses): goalies skating out of the crease draw skaters' frames, which had put a
carrier in the goalie's record again on game 2. Zone entries: game 2 12 of 14 (10), game 1 16 of 18 (15), 20 read;
possession up a little on both; shots: game 1 10 matched (11), game 2 17 read (16).

Crowds, looked at (2026-11-18). Trying the possession star before the nearest blade when a seen puck is at several
sticks changed nothing on either game (one sample of possession each), so it was taken out. A case read frame by
frame (game 2, samples 2403-2460: a faceoff at centre) shows the real cause: the two centres overlap at the dot and the
reader keeps only one sprite (Boston's); Chicago's centre, who won the draw and carried it 30 samples, is never
tracked, so when the puck shows it goes to the one player the reader has there, on the wrong team. Next: find a second
player hidden behind a tracked one (at faceoffs above all, where two always stand together).

**A carrier hidden behind another, found on his star (2026-11-18).** The game draws the possession star (392) under
the carrier even when he is hidden; the reader only looked for it under players it tracked. `inverse.hidden_carrier`
looks for it where no read player stands: specks of two of its colours (codes 303, 311) that no read sprite draws,
every placement of the star over them (on the centre-ice logo, of the same pink, they join one big blob), LONE_STAR
45% right (the players over it hide half); then the player template whose point is on the star's (within 2), the
read sprites' pixels ignored, HIDDEN_LEAST 25% right, both teams: a new track, carrying the puck. It runs on the
frame without the ignore mask (`PuckTracker.step(..., raw=)`): the mask hid the faceoff dot's star. The traced faceoff
now gives Chicago's centre the puck from the draw, as recorded.

| | game 1: before / now | game 2 (never tuned on): before / now |
|---|---|---|
| possession read as carried | 81% / 85% | 81% / 86% |
| first possession after a faceoff, right team | 3 / 3 of 3 | 5 / 7 of 8 |
| passes matched (read) | 28 (34) / 31 (36) | 12 (20) / 14 (22) |
| turnovers matched (read) | 10 (17) / 11 (17) | 9 (14) / 9 (14) |
| check attempts matched | 6 / 7 | 4 / 4 |
| zone entries matched (read) | 16 (20) / 16 (18) | 12 (12) / 12 (12) |
| shots matched (read) | 10 (15) / 10 (14) | 10 (17) / 10 (18) |

**Facing by frame and mirror (2026-11-18).** The missed check attempts with a burst read and an opponent carrying
close by failed the converter's facing cone: the read facing was 90 degrees off (3 for 5, on the very same sprite
frame). The game draws left- and right-facing poses as one frame, mirrored, and the map from frame to facing ignored
the mirror. It is now keyed on both (frame x 2 + mirror; the other mirror, then 0, when unseen). Check attempts: game
1 9 of 14 matched, 15 read (7, 13); game 2 10 of 12, 13 read (4, 7). Nothing else changed on either game.

**A second game never tuned on: game 3 (2026-11-18).** CHI-BOS, the home side switched, its first 2.5 minutes of play
(video frames 71797-80861), everything learnt from games 1, 2 and 4 (`TEST_GAME=2`), with all of the above: hits
17 / 17 / 17 (recorded / read / matched), faceoffs 5 / 6 / 5 (first possession right 4 of 5), zone entries 17 / 17 / 15,
possession 85% (team right 98%), passes 30 / 22 / 20, turnovers 15 / 21 / 11, shots 7 / 6 / 3, check attempts 16 / 8
/ 5. Hits, faceoffs, entries and possession hold on all three games; shots and check attempts are weak here (and
passes missed rather than false), so those are the next to look at on this game.

**The people's skaters and the camera cut-off (2026-11-18).** The read had the right controlled skater only 36-68% of
the time and none at all 15-48%. Three causes: (1) the pad stars were read only when the puck went unseen (the puck
tracker returned before reading them), so a pad's skater stayed stale; they are now read every frame, on the unmasked
frame (`PuckTracker.step`); (2) control wasn't carried over unread samples (it is now); (3) the runner left out every
frame whose camera match was under 0.8 of the rink's pixels, but frames at 0.6-0.8 (many sprites on screen) have the
camera as steady as the rest (2-5% of frames off their neighbours' line by more than 2 pixels, against 2%), and the
cut-off had left out 48% of game 2, 28% of game 3 and 19% of game 1; it is 0.6 now (`CAM_LEAST` in the runner; below
0.3 are the stoppage screens). Also, a person's team with the puck: its pad skater is the carrier (`CARRIER_CTRL`).
Game 2: controlled skater right 55-59%, missing 3-4% (41-43%, 46-48%); possession 91% (86%); passes 15 of 22 (14),
zone entries 13 of 14 (12), check attempts 11 of 12 (10). Game 3: controlled skater right 62-70%, missing 3% (54%,
26-29%); zone entries 16 of 17 (15), faceoffs 4 of 5 (5), the rest the same. Read positions agree with the recording
to under a unit (median), so the remaining misses are identity, not position. Game 1 (where the rules were tuned)
holds: controlled skater right 75-80%, missing 4% (66-70%, 15-16%); possession 85%, passes 31 of 36, turnovers 11 of
14 (18 read, 17 before), check attempts 9 of 14 (15 read, now 14), entries 16 of 18, hits and faceoffs all, as before;
shots 11 of 13 with 13 read (10, 14 read).

**The test had kept the recording's counts (2026-11-18): every figure above for hits, and part of the shots, came
from the recording, not the video.** `build` began the read match as a copy of the recorded one and wrote over what the
video gave, so the read kept the game's stats snapshots (the converter's `find_hits` credits hits from the per-player
check counts, and faceoff winners from the faceoff counts), its goals, shots-on-goal counts (which turn a release into
a counted shot, and add an `other` shot where a goal or save had none: the read's "other goal" shots), the goal light,
penalties, aim and nets, and the anims, frames and facing of skaters the reader never saw. Now the read has only what
the video shows: those are gone; a skater not drawn keeps his look UNSEEN_CARRY (6) samples, then has none; positions
start at centre ice, the puck too until seen; clock, period and score before the first read are the first read's; the
rosters stay as at the start (the lineups are on the matchup screen); goals come from the score box (a team's score up
one and still up GOAL_HOLD, 24, samples later). Re-scored (game 1 / 2 / 3):

| | before | from the video only |
|---|---|---|
| hits | 19 of 19, 15 of 15, 17 of 17 (the game's counts) | 0 (no counts), then `video_hits`: 11 of 19 (14 read), 10 of 15 (10), 11 of 17 (13) |
| shots | 11 of 13, 9 of 13, 3 of 7 | 8 of 13 (10 read), 9 of 13 (17), 3 of 7 (4) |

Passes within one of before (30 of 36, 13 of 22, 20 of 30), turnovers the same matched (11 of 14 with 20 read, 9 of 11
with 15, 11 of 15 with 22). Zone entries, check attempts, faceoffs (when), possession and the controlled skater as before: those were the video's.
`video_hits` (pseudo_match): a skater starting a fall (knocked down, upended, into the boards or bench: the
converter's HIT_OUTCOMES) with an opponent within HIT_REACH (24) in the HIT_BEFORE (6) samples up to it, one hit a
fall. On the recordings themselves it finds 19 of 19 (22 found), 15 of 15 (15), 17 of 17 (20); a check animation near
a man that didn't put him down was mostly no hit the game counted (42 found for game 1's 19). On the reads the misses
are falls the reader didn't see (a fallen skater's frames under another sprite, or not tracked).

**Goals and shots from the video only (2026-11-18).** The score box's goals are every goal of the three stretches (10
of 10, the right team, within 0.4 s real); given with no scorer (`scorer` None: -1 had read as a named player with no
shot, so each goal had made a second, `other`, shot). Shots now 8 of 13 (8 read), 9 of 13 (12), 3 of 7 (3): few
false, a third missed. The misses: a wrong carrier at the release (another teammate's track at the puck, the
shooter's track lost), the puck lost, a blocked shot with the carrier kept, wide shots from near the goal line that
go nowhere near the net. Tried and left off:
- **Aimed at the net, a shot whoever gets it next** (`AIM_SHOT`, the release's line within 30-60 of the middle at the
  goal line): on the recordings 102 of 110 attacking-half shots against 14 of 174 passes, but on the reads no shot
  gained and a pass lost in each game (the misses aren't mis-named aimed releases).
- **Speed and frames:** the puck leaves a shot at 1-6 units a sample, a pass at 3-5 (the median 3.9): no line; of 56
  frames shots and passes draw, none is a pass's alone and 3 a shot's (1 of 26 shots showed one).
- **The sound at a known release** (the game plays SFXshotfh / SFXshotbh against SFXpass; `audio_events` templates,
  one game left out in turn, 529 releases of the four games): AUC 0.76; shot minus pass score above 0.14 keeps 60 of
  123 shots and 46 of 406 passes; among releases aimed at the net it splits nothing a direction doesn't (75 of 102
  shots kept to drop 11 of 14 passes).

**A whole game never tuned on: BOS-CHI game 4 (2026-11-19).** CHI-BOS, video frames 102071-131058 (28,987, 481 s real
of play), read overnight by two gentle workers (halves from 102071 and 116564, 3.3 frames a second each, 1 h 14 min),
joined with `join_reads.py` (each reader numbers its tracks from 0 and the pseudo match keeps a track id's player for
good: joined plainly the second half read the right team 35% of the time), scored against the recording (TEST_GAME=3):

| | found (read in all) |
|---|---|
| possession, the right team | 81% (periods 1 / 2 / 3: 88 / 84 / 72%) |
| the controlled skater | 71-74% (1% none) |
| passes | 71 of 90 (97) |
| zone entries | 36 of 47 (42) |
| hits | 44 of 65 (51) |
| shots | 23 of 39 (27) |
| check attempts | 24 of 46 (36) |
| faceoffs | 10 of 11 (17) |
| turnovers | 27 of 37 (60) |

Possession, passes, entries and hits hold over a whole game about as on the short stretches; shots find 59% with few
false; turnovers (33 false) and faceoffs (7 false stoppages) are the weak counts, and period 3 the weakest period.

**Game 4's false turnovers, and the read area (2026-11-19).** Of game 4's 60 read turnovers, 32 had no recorded one: 19
in period 3; 15 with one team carrying throughout (the read swapped teams); 15 within 44 of a goal line (|y| > 220);
7 with the goalie the true carrier. Goalie holds were read right in about half their samples, and the misses were
mostly "loose": the goalie usually tracked in the right frame, but the puck lost by him.
- **The read area was the top 186 rows.** The Genesis's clock and score boxes take only the bottom corners (columns
  5-68 and 189-244, rows 188-221); the ice between them was never read, so a goalie holding the puck low on the screen
  (the longest misread hold: rows 186-203) was out of it, and the coasting puck drifted on below. Now the whole 224
  rows are read with only the boxes masked (`inverse.SCORE_BOXES`, `box_mask`, `out_of_read`; run_reader /
  track_test's view adds the mask).
- **A carrier hidden by a net keeps the puck** for up to OUT_OF_VIEW frames (`inverse.near_net`: within 40 pixels of
  either net, which the ignore mask hides), and a puck seen there while he is hidden stays his.
- **Tested on two stretches of game 4** (video frames 115500-117500 with the long goalie hold; 125500-128700 in
  period 3), scored against the recording with the clock running (the build clears the owner at whistles): stretch A
  carrier team 93% -> 95%, goalie holds 0% -> 52%; stretch B 82% -> 82% (the net rule +1), turnovers 13 read / 4
  matched -> 11 / 6, everything else the same. Stretch B's remaining misses are mostly "loose" with the carrier behind
  or beside a net (293 of 407 samples beyond |y| 250), lost before he went out of sight: next.
- Not yet re-read: the four games in full (game 4 about 2.5 h on two gentle workers).
- **Game 4 re-read whole with both changes** (2026-11-19, read_g4v2.json; nothing learnt from game 4: TEST_GAME=3,
  which the first whole read's run hadn't set, so its transition table had learnt from game 4 itself): carrier team
  right with the clock running 85% (was 86%), goalie holds 48% (was 57%), turnovers 67 read / 30 matched (was 60 /
  27), passes 70 / 96, shots 22 / 26, hits 45 / 52, entries 35 / 40, faceoffs 10 / 17: about even overall, the
  stretches' gain not carried to the whole game. The two reads differ in the leak too; a fair test is the old code
  re-read with TEST_GAME=3 (about 2.5 h).
- **The fair comparison** (game 4 re-read with the old read area, `NHL94_INV_AREA=old`, and TEST_GAME=3 too:
  read_g4old.json): old / whole screen: goalie holds 44% / 48%, hits matched 41 / 45 (48 / 52 read), turnovers
  matched 27 / 30 (63 / 67 read), the person's skater 71-73% / 72-76%, carrier team with the clock running 86% / 85%,
  passes, shots, entries and faceoffs the same. A small gain: kept. The first whole read's 57% goalie holds was the
  leak (its transitions had learnt from game 4).

**Games 1-3 read whole with today's reader (2026-11-20).** BOS-CHI games 1, 2 and 3 each read in full (each with
TEST_GAME set to itself: nothing learnt from the game read), one gentle reader at a time, halves joined with
`join_reads.py`, scored against the recordings. Found of recorded (read in all):

| | game 1 | game 2 | game 3 | game 4 (above) |
|---|---|---|---|---|
| possession, the right team (carried samples) | 80% | 81% | 84% | 85% (clock running) |
| the controlled skater | 75-76% | 65-68% | 75-76% | 72-76% |
| passes | 87 of 113 (105) | 83 of 108 (114) | 68 of 95 (86) | 70 of 96 |
| zone entries | 50 of 56 (57) | 46 of 53 (53) | 51 of 55 (57) | 35 of 40 |
| hits | 46 of 71 (57) | 39 of 67 (48) | 34 of 54 (44) | 45 of 52 |
| shots | 25 of 38 (27) | 31 of 48 (35) | 14 of 27 (17) | 22 of 26 |
| check attempts | 37 of 54 (44) | 41 of 57 (50) | 33 of 55 (46) | |
| faceoffs | 13 of 13 (16) | 18 of 18 (21) | 10 of 11 (11) | 10 of 17 |
| turnovers | 41 of 46 (74) | 58 of 68 (90) | 43 of 54 (71) | 30 of 67 |

(Game 4's column is its fair re-read, written as matched of read where the recorded count isn't to hand.) Over four
whole games the reader keeps possession at 80-85%, passes and entries at about 75-90%, and finds about two shots in
three with few false; turnovers stay the weak count (a third or more of those read are false), hits under-read by
about a third.

**Season-shootout games: the winners' goal (2026-11-20, the user's CZE-FIN on a 2 MB SNES build).** NOSE4Web's end
code gives the shootout's winners one goal in the game's own count, which no player scored on a shot. Three places
took it for a real goal and are fixed: the converter's shot finder made it a scramble goal at the last frame (kind
'other', no xG: an extra attempt and an overtime "goal"; `analyse` now drops a goal shot matching none of the game's
goals in a shootout game); the viewer's team stats (`teamStats`: goals for shooting %, save % and PDO are the real
goals; the score keeps it, "Final SO"); match_report's result table (rates on real goals, "2 (1 in the shootout)").
`tests/check_matches.py` allows for it (only where the count has it: the 11-12 GER-USA build's didn't). The 2 MB
builds' own post count (gameStats.posts, $E7F0, PostCount) reads `lastplayer` (an object number) as an offset, so
**it credits every post to the home team** (STUDY_NOTES "NOSE4Web's postsFix"; corrected 2026-11-20 night: I had first
put it down to the last touch). The league ROM (216b4903) has no fix: CZE-FIN 3-0 to the Czechs (home) for posts by
shooter CZE 1, FIN 3; FIN-GER 2-0 to Finland (home) for 1 and 1, with nobody touching Doucet's shot on its way to the
post. With NOSE4Web's posts fix it is the team of the last player to touch the puck. **The user's decision (2026-11-20
night): the viewer counts posts itself (by the shooter, `find_shots`) and that is the only post count shown, in the viewer,
the season stats and every analysis, whatever the ROM's own count says.** The "game's count" row is gone from the team
stats (gameStats.posts stays in the match file, unused). play_by_play names penalties from the game's rules.

## Posts: a held puck isn't the shooter's post (2026-11-20)

The user's rule: a shot that only bounces off a defending skater or the goalie and then hits the post is a post; if a
defending player had possession (the game's carrier, `owner`) between the shot and the post, it isn't. The converter
(`find_shots`) now leaves such a post off the shot. In the recorded games that took 16 posts out of 131 (12 goalie
saves held at his feet for 0.2-1.5 s (real) and fumbled into his own post, 3 defending skaters'; one game counted in
both folders). A team's own post with no shot before it was never counted (11 in the recordings). The 2 MB SNES build's
own count credits the last toucher at either net (own posts and goalie touches included): the viewer's separate "by last
touch" row.

**A second session for the reader, tried (2026-11-21 night: the user's 2026-11-01 BOS-TOR, Genesis, ROM 9438f5dd, never
read before).** video_sync placed all four games (24-30 checks a game, steps at the pauses and breaks); track_play's
every-frame camera placed 125,225 of 153,841 frames (75 min, gentle). Nothing learnt from that session (transitions and
maps from the four BOS-CHI games; track_test's NHL94_INV_* settings, pseudo_run_any.py). Two things stopped it:
- The video is RetroArch's native 256 x 224 (BOS-CHI's is stretched to 320): track_test's frame reader read 320-wide
  frames regardless, so the first read was garbage. Fixed there (the width from ffmpeg; inverse.native already takes 256).
- Read with the width right, the reader still did badly (0.9 frames a second against 3.3 on BOS-CHI). Not the ice
  (the sparkles are retail NHL '94's own rink, in BOS-CHI's video too; an earlier version of this note blamed them),
  and not the scale (the reader already works at 256: INV.native picks a 320 stretch's columns back out). **The
  background was one pixel off** (2026-11-21): track_test drew the rink from column hpos + 64, fitted on BOS-CHI's
  stretched video; native video lines up at hpos + 63 (camera_track's OFF_X). The share of pixels whose coded colour
  equals the drawn rink's, 40 frames each: BOS-TOR 0.792 at 64, 0.915 at 63; BOS-CHI 0.908 at 64, 0.832 at 63. Colours
  were never the problem (every pixel within 3 of the Genesis levels in both). Fixed in the scratch reader
  (RINK_DX: 64 on a 320-wide video, 63 on 256; NHL94_INV_DX overrides).
- The 800-frame smoke stretch scored against the recording (each skater and goalie on screen found by a track of his
  team within 12 px), on the 500 frames both reads share: before the fix home 66%, away 67%, 14% of tracks matching
  nobody; after, 96% and 99%, 17%; the whole 790 frames 94% and 94%, 13%; 2.4 frames a second. BOS-CHI's game 1 by
  the same measure (new_6200.json, a tuned-on game): 96% and 96%, 11%. A step to keep for any new source: check the
  background's line-up first (share by shift), before blaming the look.
- **BOS-TOR game 1 read whole** (2026-11-21, bostor_game.sh 0: two gentle workers, transitions and maps from the four
  BOS-CHI games, nothing from this session), scored against its recording: possession team right 90% (13,981 of
  15,509 carried samples); shots 32 of 42 found (37 read); passes 71 of 97 (90 read); zone entries 52 of 55 (53);
  hits 40 of 53 (46); check attempts 32 of 46 (38); faceoffs 10 of 10 (11); turnovers 36 of 39 but 62 read (the
  false turnovers again the weak count); bobbles 0 of 4; the person's skater within 15 79% and 80%. Against BOS-CHI's
  game 4 (the earlier game never tuned on): possession 81%, shots 23 of 39, entries 36 of 47, checks 24 of 46,
  turnovers 27 of 37 with 60 read. So the reader carries over to another session, ROM and recording size as well as
  or better than to an unseen game of its own session.
- **The reader moved into the repo** (2026-11-21: `analysis/vision/reader/`, track_test, run_reader, join_reads,
  pseudo_run_any, ctrl_acc_any, track_play; until then only in the scoring-map work folder). track_test now measures
  the rink line-up at the start (RINK_DX: 30 placed frames of the stretch, each shift 61-66 scored by the share of
  pixels matching the drawn rink) and warns under 0.85 or with the next shift within 0.03: BOS-TOR 63 (0.937, the next
  0.852), BOS-CHI 64 (0.891, the next 0.800), both as fitted by hand. NHL94_INV_DX still overrides.

**A fresh look (2026-11-22): two tests, both negative.** The reader's team-level counts add little to the league's
box score (the user's point), so two ways to more were tried on the games already read.
- **The game replayed in the emulator** (`analysis/vision/reader/emu_replay_oracle.py`; the idea: steer the headless
  game by the controllers so its picture follows the video, then keep its memory as a recording). With a true memory
  snapshot and the recorded controller bytes (BOS-TOR game 1): every record exact for about 10 frames; then the
  computer's skaters leave one by one (steps 11, 21, 37, 54: speeds first, positions after), at the same steps whichever
  way the pads are aligned; 10 units off after a second, another game after five (the clock stays exact). Choosing the
  pads each frame to match the recording (one frame or ten ahead) doesn't hold it: two pads steer two of twelve
  skaters. The computer's choices take the random seed and the beam counter, which depend on machine state outside
  work RAM: not reproducible from a recording's memory, so not from a video. The emulator stays an exact predictor
  over about 10 frames (5,000 frames a second; a state loaded and stepped in 0.6 ms).
- **xG from the read** (`analysis/vision/reader/xg_from_read.py`: tools/xg.py on the pseudo match, team-mean ratings,
  the aim's side from the puck's flight and its height averaged). Four games, recorded xG / from video by team: BOS-TOR
  game 1 3.61 / 1.41 and 6.06 / 1.54; game 2 5.95 / 2.40 and 2.32 / 1.01; BOS-CHI game 4 3.13 / 2.16 and 3.61 /
  0.28; game 2 5.29 / 2.42 and 8.01 / 2.68. The shots the reader misses are the dangerous ones (BOS-TOR game 1: the
  13 missed of 41 hold 4.9 of 10.3 xG, the six highest among them; 3 of 6 goals read as shots): close in, in a crowd.
  On matched shots: correlation 0.63-0.82, mean difference 0.07-0.15 a shot, the goalie's controller always right, his
  offset from the line sometimes far off (6 read as 15), one-timers read as plain shots. Not usable: the totals are
  low by half or more and can point the wrong way.
- **Goals backward** (`goal_diag.py`, `goals_back.py`, `goal_trace_read.py`; the same day): each score-box goal
  traced back along the read to its shot. At the true release of the 40 goals in the six games read whole, the read has
  the shooter within 8 px 35 times, the goalie 37, the puck 34. Four rules for finding the release from the read
  alone: the scoring team's last carrier (a phantom catch at the net mouth misleads it; one-timers go to the passer:
  1 of 16 recognised); the last shooting animation (passes share its frames, and the frame-to-animation table
  mislabels swings); the two together; the read puck's final fast straight run, on samples and on video frames. Each
  gets the release within 6 samples and 12 units for 12-14 of the 40; the kind right for about 28; the goals' xG off
  by 0.2-0.3 a goal on average (recorded 23.1 over the 40, from video 15-19 by rule), very sensitive to the release
  sample (a few samples early and the puck is still on the stick: a slow shot, xG near 0). Where the read is clean
  the trace is exact (release +0, spot within 5 units, xG 0.65 against 0.50); it isn't clean often enough. Stopped
  here.
- **Shots from swings** (`swing_diag.py`, `swing_events.py`; the same day, the first step that gained). Every shot
  and pass shows a swing: the skater's sprite on his shooting frames (96-143, six a facing; the first of each six is
  the plain stance, in the skating animations all game, so left out). The six reads show a swing frame by the right
  skater at 91% of recorded shots (168 of 185; xG 0.3+ 57 of 63; goals 35 of 40). A swing's release: the first sample
  from its start with the puck leaving him at 2.2 units a sample (within 3 samples of the recording's for about 80%;
  the swing can start 20 samples before). Shot or pass is learnt from recorded games (30 Genesis games, the two test
  sessions left out: 3,561 swings, 953 of them shots; 16 features of the spot, the puck's flight after, who had it
  before and next; 300 boosted one-feature thresholds in numpy): on its own games 863 of 953 shots at 0.5 with 95
  false. On the six test games: from the recordings' own slices 178 of 220 shots (xG 0.3+ 61 of 70), 21 false; **from
  the video reads 155 of 220 (xG 0.3+ 54 of 70), 28 false**. xG by team, recorded / from video (xg_from_read's
  ratings and aim): BOS-TOR game 1 3.61, 6.06 / 2.10, 3.45; game 2 5.95, 2.32 / 5.64, 0.88; BOS-CHI game 1 5.86, 2.70 /
  4.60, 3.52; game 2 5.29, 8.01 / 4.19, 3.77; game 3 0.51, 5.04 / 2.37, 3.30; game 4 3.13, 3.61 / 4.66, 2.87: 41.3
  of 52.1 in all (the old shot finder's reads gave about 40%), the side with more xG right in 4 games of 6, a team's
  total off by 1.5 on average. Next, in order: the classifier on recordings (81% of shots there: the ceiling), then
  each shot's inputs from video (release, speed, the goalie's offset).
- **Shots from swings, second pass** (the same day; `swing_miss.py`). Corrections: the first pass's "220 recorded
  shots" came from analysing each recording's slice again without the pads, which lists about a fifth more shots than
  the match file; scored now against the match files' own 185. The swing frames are 96-143 less each facing's first
  (the stance, shown by skating all game: 550 false swings a game with it in). The release: the puck moving at 2.2 a
  sample and 5 units farther from the swinger 3 samples on (a glide through a slapshot's wind-up had passed the
  first test). A recorded shot labels one swing (a wind-up cut short just before it is another swing, no shot). The
  model: 250 two-level trees. On the six test games' recordings: **173 of 185 shots, 60 of 63 at xG 0.3+**, 26 false
  (mostly swings the recording lists as neither shot nor pass: long clears). **From the video reads, each game by a
  model that never saw it (the 30 recordings plus the other five reads' swings, weighted 3): 143 of 185, 51 of 63 at xG
  0.3+, 20 false.** The 42 missed: 13 with no swing read near the shooter, 14 with the release found on time but scored
  under 0.5, the rest mistimed or with no release found. xG: recorded 48.5, from video 37.8; a team's total off by 1.4
  on average, the side with more right in 4 games of 6. Where it goes: the missed shots hold 10.6; the 143 matched
  read 33.5 for 38.5 (0.12 a shot apart on average, correlation 0.72, the kind right for 140; the worst are sure goals
  read as nothing: 0.91 as 0.03, 1.00 as 0.14); the false shots add 4.2.
- **The shot's inputs, tried and left** (the same day). The 13 matched shots 0.3 or more apart (6.1 recorded, 3.0 from
  video) show a release a few samples late (the spot then 20-30 units down the flight), a speed from 50 ms of flight
  and the aim's side from the same. Taking them from the whole flight instead (`shot_inputs`: the line traced back to
  the swinger, the fastest 3-sample stretch, the side from the line or its first 5 samples; NHL94_SHOT_INPUTS picks
  which, default none) helped nothing: matched xG 33.5 of 38.5 with the old inputs; the time alone 33.1, the spot 31.8,
  the speed 35.2 with more shots far apart, the side 27.4; a share of the weight to the other two sides
  (NHL94_SHOT_SOFT) 31.2 at 0.3, 29.7 at 0.5. The old inputs stay.
- **Why the reads are slow, and twice as fast** (the same day; a profile of 150 frames, `python -m cProfile` on
  run_reader.py). At full speed the reader did about 1 frame a second, of which: 55% `full_search` (a new or
  re-checked sprite: every template's silhouette against the window by FFT, 274 searches in 150 frames, 40% of all
  the time in the inverse transform of 1,400 80 x 80 arrays), 23% `score` (the tracker: 25 likely frames, both ways
  round, at 49 points for each of 12 tracks every frame), 7% the hidden carrier, 5% colour coding, 3% decoding.
  Changed, the output identical row for row: the search wants each template only at the few rows and 11 columns
  where its feet sit on the seed, so the template's own offset goes into its stored transform as a phase and only
  those rows are transformed back (a product, then one short inverse); `score` skips clipping for sprites wholly on
  the screen. Now about 2 frames a second at full speed. (A cache of searches by window pixels hit 15 times in 274:
  dropped.) The rest of the wait is the quiet mode itself: throttling (about 4x), each worker resting as long as it
  works (2x), two workers. Not done: a compiled inner loop (needs a compiler or numba installed), reading every other
  frame (the tracker's reach and the swing frames' length would need testing).
- **A fresh game** (2026-11-23): BOS-TOR game 3 (2026-11-01, never read before; the reader's own set-up from the
  BOS-CHI session) read whole by the faster reader, then the shot finder fitted on the 30 recordings and all six
  earlier reads (nothing from this game). **26 of 33 shots, 9 of 12 at xG 0.3+, 8 false; xG by team 3.06 / 4.60 for
  the recorded 2.82 / 5.17** (off by 0.24 and 0.57; the side with more right). From the recording's own slice the
  finder gets 28 of 33 and 11 of 12 here, 8 false. The 7 missed from video: 3 with no swing read near the shooter, 2
  timed right but scored low, 2 mistimed. One game: the six before averaged 1.4 off a team.
- **Quiet mode was mostly waiting; now eight workers** (2026-11-23). The user's fan test: 2, then 4, then 8 more
  half-time workers for 5 minutes each on top of two readers and a game: no fan at any. And the test's workers read
  0.9-1.0 frames a second where the two on game 4 read 0.37: those had used 20% of a core each over 7.5 hours, not
  the 50% the rests allow. The wait on a busy machine (over 10%: 2026-11-22) was the cause: three or four of our own
  one-thread jobs are 12% of 32 threads, so the readers and the season games waited on the day's test games (up to
  60 s a rest). Per frame the readers use 0.57 s of processor, the full-speed figure: the power throttling costs
  little now. lowload's defaults are 8 workers and 35%; the game scripts split a read into NHL94_READ_PARTS (8)
  stretches. A game should take about an hour and a half (35,600 frames at 8 x 0.9 a second), not 13. More parts
  mean more cold starts of the tracker (7 joins a game for 1): watched in the first read's score.
- **A second fresh game, and eight workers in practice** (2026-11-23). BOS-TOR game 4: its last 9,630 frames read
  by eight workers under the new settings in 57 minutes (2.8 frames a second together: 0.36-0.48 each, a quarter of
  a core apiece with the cores at two thirds of their speed: the fan test's fresh 0.9 doesn't last), joined after
  the 26,000 the two old workers had read (10 pieces, 9 cold starts). A whole game is then about 3.5 hours, not 13.
  The shot finder, as on game 3 (fitted on the recordings and the six first reads): **23 of 33 shots, 10 of 13 at xG
  0.3+, 8 false; xG by team 5.02 / 2.27 for the recorded 5.29 / 2.31** (off by 0.27 and 0.04). The two fresh games
  together: 49 of 66 shots (74%), 19 of 25 dangerous, 16 false, the four team totals off by 0.24, 0.57, 0.27, 0.04.
  The older event reads on game 4: passes 73 of 99, hits 44 of 68, zone entries 46 of 53, faceoffs 15 of 16,
  turnovers 45 of 50 with 79 read; possession's team right on 87% of carried samples.
- **A third fresh game, another session** (2026-11-23). BOS-WPG game 1 (the 2026-10-18 video, never read; set-up
  from the four BOS-CHI games; 30,040 frames in 12 pieces, six workers: eight brought the user's fan on a little
  after a reboot, six were silent). The shot finder, unchanged: **18 of 24 shots, 6 of 7 at xG 0.3+, 3 false; xG by
  team 2.96 / 1.45 for the recorded 4.02 / 1.59** (off by 1.06 and 0.14: the largest miss of the six team totals;
  five of the six missed shots had their release found and timed right but scored under the line). Three fresh
  games: 67 of 90 shots (74%), 25 of 32 dangerous, 19 false. The older event reads: passes 60 of 77 (66 read), hits
  40 of 56, zone entries 47 of 52, faceoffs 12 of 12 (20 read), turnovers 35 of 46 (64 read), check attempts 38 of
  58; possession's team right on 83% of carried samples.
- **Nine reads cross-checked, and the flight looked for around the release** (2026-11-23/24).
  - *A correction:* the model that tested BOS-WPG game 1 above had that session's recordings in its base (only the
    BOS-CHI and BOS-TOR sessions were left out), so that game was not wholly fresh. The base is now fitted with all
    three read sessions left out (`--skip` by date: 3,065 swings, 796 shots), and each read tested by a model from the
    base and the other eight reads' swings (weighted 3).
  - Nine reads, 275 recorded shots: **from video 209 found (xG 0.3+: 75 of 95), 34 false; from the recordings' own
    slices 248, 32 false** (the base alone on video: 207, 48 false: the reads' swings in the training cut false
    calls, not misses). Team xG off by 1.00 on average (18 totals, 0.04 to 3.3); the video's sum 57.8 for 69.7.
    BOS-WPG game 1 under it: 19 of 24, 7 of 7, 3 false, xG 3.90 / 1.45 for 4.02 / 1.59.
  - `swing_gap.py` (each recorded shot's swing on both sides, the inputs compared): of the 39 shots only the
    recording's side calls, the shooter's spot and swing agree (6-11 differ much), the puck's flight doesn't (aim
    error median 12 against 78 degrees, the line to the goal line found against none, 21-28 differ). Yet the puck
    track was within 12 of the recorded puck 6 samples after the shot in 24 of the 39 (kept on a carrier 8, loose and
    wrong 7): the video's release estimate sits a few samples off the recording's, and the 6-sample move measured
    from it turned round (140-180 degrees) in about a third of those; the others scored 0.3-0.4 on near-equal inputs.
  - Four inputs added: the 6-sample move best aimed at the net among starts -2..+8 from the release (its aim error,
    crossing, speed, offset). The same check: **217 of 275 found (79%), 80 of 95 at xG 0.3+ (84%), 33 false**; the
    recordings' side 252, 25 false; team xG off by 0.92 on average (max 3.7), the video's sum 59.2 for 69.7. A video
    swing labelled by a recorded shot exists for 266 of the 275; a lower cut-off buys little (0.4: 5 more shots, 13
    more false, by swing).
- **Faceoffs read once each** (2026-11-24, `pseudo_match.py`). The nine reads had 148 faceoffs for 124 recorded
  (120 matched). Each extra was the first part of a real stoppage: the close-up faceoff box covers the score box's
  clock, which then reads 0:71 or 0:70 for a few seconds (or a 9 reads as a 3), so the unchanged-clock run broke in
  two. Now: a clock that leaves its value by more than a game second, or rises, and is back at it (or one less)
  within 600 samples, having read only one or two values meanwhile, never left (a clock running down to it means the
  value left was the misread); and two stoppages no more than 600 samples apart, the clock at the second's drop the
  clock at the first's start, are one. **124 read, 121 matched**; the other events as before (shots 217 -> 216,
  turnovers 384 -> 383, entries 436 -> 435 of the old finders' matches; passes, hits and checks the same).
  Without the 600-sample limit, 5:00 at one period's start and the next's had joined a whole period of BOS-TOR game
  4 into one stoppage (passes 73 -> 44): caught by scoring all nine reads before and after
  (`run_score9.sh` in the work folder).
  The nine reads' other events now: passes 689 of 913 (872 read), turnovers 383 of 455 (659 read), hits 392 of 574
  (468), zone entries 435 of 493 (475), check attempts 336 of 501 (412); the carrier's team right on 84% of carried
  samples.
- **The possession star, looked for properly** (2026-11-24; `reader/star_pass.py`, `pseudo_match.build`'s STAR2).
  - What the nine reads' puck sightings are worth (each sample's kind against the recording): the carrier's team was
    right in 99% of the samples read as carried with the puck seen or the star under him, but "same carrier" (nothing
    seen, the last carrier kept) was truly loose or the other team's in 18% of 31,964; and the larger loss ran the
    other way: about 16,000 truly carried samples read as loose (the puck "seen" alone 5,846, coasting 5,331, none
    5,048). The reads had the star (frame 392) under a player on about 18% of frames: `inverse.read_stars` wants 60%
    of all its pixels, and the carrier stands on it.
  - `star_pass.py`: each frame decoded again, the read's own tracks drawn (no search: 13-16 frames a second for a
    gentle worker, a game in about half an hour), and only the star pixels no read sprite covers compared: a star
    with 8+ visible pixels, 60% of them right. Seen on 47-53% of the frames with tracks in every game, under two
    players at once almost never. A 3,000-frame stretch against the recording: under the true carrier's team in 1,310
    of 1,413 carried samples, the other team's in none, and in 19 of 655 loose samples: on this ROM the star says
    carried, and by whom.
  - The match builder takes the carrier from it where it is seen (merged into the rows as `star2`;
    `NHL94_STAR2=0` turns it off). **Nine reads, before -> after: the carrier's team right on 84.3% -> 89.2% of
    carried samples (every game up 4-7 points), passes 689 -> 741 of 913 (930 read), check attempts 336 -> 353 of
    501, turnovers 383 -> 392 of 455 (659 -> 641 read), zone entries 435 -> 439, shots (the old finder) 216 -> 217;
    hits and faceoffs the same.**
  - **No star, and a carrier only assumed: loose.** Over the nine reads the star, where seen, is under the true
    carrier's team in 97.5% of samples (loose 2.2%, the other team 0.2%); a sample read as carried with no star was
    truly loose in 55% (the read's team 41%), whatever the time since the star was last seen, and by the tracker's
    reason: "same carrier" loose 4,389 / the read's team 1,967, "seen at a stick" 842 / 503, "caught" 195 / 57,
    "nearest stick" 65 / 36 ("on a stick", "seen", "carry frame" and "out of view" mostly right or even: kept).
    Those four are now loose when the star pass saw no star (`STAR2_LOOSE`). **Nine reads, the star alone -> with
    it: turnovers 392 -> 409 of 455 matched, 641 -> 524 read (false 249 -> 115); shots (the old finder) 217 -> 224;
    zone entries 439 -> 445; passes 741 -> 727 of 913 (930 -> 912 read); check attempts 353 -> 350.** Without
    "seen at a stick": turnovers 403 / 559, passes 735. Still out of reach: about 11,400 truly carried samples with
    no star seen and the puck read loose.
  - The shot finder cross-checked again on the star's carriers: 216 of 275, 35 false, team xG off by 1.02 (217, 33,
    0.92 before): no change beyond noise; it rests on the swing and the flight.
  - Tried before it and dropped: short carries by one team between two of the other's removed (by length alone, each
    step lost a real turnover for every four false ones; only those without the old star evidence: 100 fewer false
    turnovers for 29 real ones and 5 shots).
- **Hits: the falls at the boards** (2026-11-24). Nine reads: 392 of 574 hits matched (468 read, 76 with no
  recorded hit). The 182 missed: the victim read at his spot but no fall frame 112, no skater of his team read there
  45, a fall read but no checker within reach 22. Followed frame by frame in BOS-WPG game 1 (ten of the 112): all
  at the side boards or behind a net, the track lost as he goes down: a skater knocked down there is drawn over the
  boards, outside the ice the reader reads (nine of the ten a quarter or more outside it; behind the nets 70-78%).
  - `NHL94_INV_GROW=N` (track_test): the read area grown N pixels past the ice's edge. The ten falls read again
    (150 frames each): 1 read at 0, 4 at 10, 5 (more weakly) at 16; tracks in all +2%. Still missed: the three behind
    a net (the nets' own mask) and three at the side boards.
  - Two whole games read again at 10 (six workers, the star pass after), each beside its first read: BOS-WPG game 1
    hits 40 -> 44 of 56 (46 -> 50 read), passes 63 -> 60, turnovers 37 -> 38, the carrier's team 86.6% -> 85.5%;
    BOS-TOR game 2 hits 37 -> 39 of 52 (46 -> 47 read), passes 84 -> 84, turnovers 52 -> 53, 88.1% -> 87.8%. A
    small gain for hits (77 -> 83 of 108, the read's extra hits real), nothing clearly lost: 10 is the default for
    new reads. The other seven reads are as they were.
  - **A whole game's read now takes about 1 h 10 min on six gentle workers** (1.1-1.3 frames a second each since the
    computer's restart on 2026-11-23; 0.4 before it), the star pass half an hour more on one.
- **Where the video's xG goes missing** (2026-11-24, the nine reads' `_swingshots.json` under the star's carriers:
  recorded 69.7, from video 56.5). Shots not found: 13.5 xG (59 shots, 0.23 each: about as dangerous as the found
  ones). Shots called that weren't: +5.6 (35). The 216 found: 50.9 for the recorded 56.9, each off by 0.12 on
  average, 13 under by 0.3+ and 8 over; one-timers read as one-timers 15.9 for 19.3, shots as shots 34.3 for 35.5;
  with a person in goal (41 shots) 3.5 low, the computer's goalie (153) 2.5 low. So finding the missing fifth of the
  shots is worth twice what valuing the found ones better is.
- **The 59 missed shots, one by one** (2026-11-24; the nine reads, each shot the cross-checked finder didn't call).
  The shooter's swing was read, its release within 6 samples of the shot, and scored under 0.5: 36 (about half of
  them shots worth under 0.1); the release late or early: 11; the shooter on his shooting frames from more than 45
  samples before the shot, so no swing started near it: 7 (3.6 xG); the shooter not read, or without shooting
  frames: 5. The read has the shooter's frames right in 54 of the 59: nothing for another pass over the video to
  find.
  - A held wind-up looked at again every 30 samples (`NHL94_SWING_HOLD`, off): 208 found for 216, 73 of 95 for 78,
    false 25 for 35: the 565 extra swings in the fit made it warier. Not kept.
  - The release sought for as long as he stays on his shooting frames (`NHL94_SWING_LOOK`, 240 samples; the 40 it
    had stopped at): **221 of 275 found, 78 of 95, 35 false, team xG off by 0.93** (216, 78, 35, 1.02). Kept.
- **Three games never read, the whole pipeline as it stands** (2026-11-25: BOS-WPG games 2-4 of the 2026-10-18
  video; the read area grown 10 with the puck sought on the ice alone, the star pass, the shot finder fitted on the
  base and all nine reads; `story_compare.py` for the report's own numbers).
  - Events, the three together: the carrier's team right on 88.6% of carried samples; zone entries 158 of 174 (171
    read), turnovers 134 of 145 (188 read), hits 141 of 185 (166), passes 231 of 289 (279), faceoffs 46 of 48 (53).
    As on the nine tuning reads, but for the turnovers read with no recorded one (54 for 115 over nine).
  - **Shots: 58 of 84 found (69%; xG 0.3+: 20 of 26), 9 false**, by game 16 of 24, 18 of 29, 24 of 31; the nine
    tuning reads cross-checked had 80%. The recordings' own slices through the same finder: 74 of 84, 8 false.
  - The report's numbers, the recording's / the video's, home first: game 2 xG 5.72 / 1.53 and 4.06 / 2.14
    (agrees; 9 of 11 lines agree, none flips); game 4 xG 3.71 / 3.94 and 5.28 / 3.57 (a level game read as the home
    team's; nothing else flips); **game 3 xG 4.23 / 2.54 and 2.37 / 4.77: the wrong team ahead** (deserve to win 75
    / 22 read as 4 / 96; dangerous shots 5 / 3 as 3 / 6). Possession, zone time, passes, hits and entries agree or
    are level in all three.
  - Game 3's flip, shot by shot: the away team's 4.77 holds 2.56 from four calls with no recorded shot: one is a
    real goal 15 samples on that the recording lists as kind "other" with no xG (0.81: the comparison's loss, not the
    video's); one a recorded wide shot of the home team's given to the away team (0.67 for 0.0); one with nothing
    near it (0.76); one a second call 200 samples before a real one-timer (0.33). And the home team's 11 missed shots
    (5 with no swing read near the shooter) took 1.9 from its side. So one game's xG verdict can turn on two or
    three calls: the team totals are safe to within about 2, not closer.
- **The fresh games' misses by cause, and two fixes** (2026-11-26; reads on disk, `swing_events.py test` 16 s for
  the three games). The 26 missed shots: 19 the finder calls on the recording's data and not on the video's, 5 it
  calls on neither (three of them from 330+ units: counted by the game, worth no xG), 2 with no swing read. Of the 19:
  4 measured from the wrong net (a goalie read at the wrong end for that sample: "dist_net" 400-500 for 40-190), 3
  with the release put at the start of the wind-up by one or two misread puck positions (the real release 16-30
  samples later never looked at), about 10 with the puck's path after the release lost (the read's puck drifts on
  its old line or stops: no crossing of the goal line, aim 80-160 degrees off), 2 just under the line (0.46-0.49).
  The 9 unmatched calls: 4 the finder calls on the recording too (a goal the recording lists as "other" with no xG,
  two dump-ins from 485-510, a close swing with no release that the game didn't count), 2 where the video had the
  wrong team-mate carrying (a second call for one play; a one-timer whiff's pass going on at the net), 1 with the
  wrong team carrying (0.76 xG out of nothing), 2 small.
  - **The ends by period** (`attacks_top`: each period's commonest answer from the goalies, for all of it) and **a
    release that comes back isn't one** (`release2`: the puck within his own gap of the swinger again 5-16 samples
    later: the search goes on): **shots found 63 of 84 (58), the dangerous 23 of 26 (20), unmatched calls 9 (9)**;
    game 1's xG 4.99 / 2.26 for the recording's 5.72 / 1.53 (4.06 / 2.14 before). Game 2 still reads the wrong team
    ahead (2.40 / 4.83 for 4.23 / 2.54): its errors are the read's (who has the puck, the puck in flight), not the
    finder's.
  - **Fitted again, no better** (base9m, cv9m, model_all9m: the base and every read's swings worked out again with
    the two changes). The nine earlier reads, each scored by a model that never saw it: 223 of 275 shots found (221
    before), the dangerous 80 of 103 (78), unmatched calls 31 (35). The three fresh games by the new all-in model: 61
    of 84 with 9 unmatched, for 63 by the old model with the changes: the old model (model_all9l) stays.
  - **The xG verdict over all twelve games**: the wrong team ahead in three (the recording's margins 2.0, 1.7 and
    0.6) and in one more that the recording has level (0.2): about one game in four, so not yet to be reported.
  - **What is left is the read's puck, not the swing.** The shooter's swing frames are read at his spot in nearly
    every missed shot (two quick four-sample swings read as other frames; two shooters not read at all). In the 12
    samples after a missed shot's release the read has the puck "same carrier" (still with the shooter, unseen) or
    "coasting" far more than after a found one: seen in under half those samples in 12 of 21 missed shots, 13 of 63
    found ones. Its place is close (median 4-13 units off); its direction is what's lost. That is the puck tracker
    in the reader: the next work, and it needs frames read again.
  - **Tried and taken out: the shot's line from its two ends** (four inputs: from the puck at the release to where it
    is first 25 units clear of the shooter, for a puck unseen in flight and seen again at the goalie; base9n, cv9n):
    the nine earlier reads 217 of 275 with 33 unmatched (223 and 31 without), the fresh games 65 of 84 with 7 (63 and
    9): nothing either way. The finder is at about four shots in five on any fit; the recording's own data gives it
    nine in ten.
  - **The puck tracked again over a finished read** (`reader/puck_replay.py`: each frame's players from the read's
    rows, only the puck tracker run; NHL94_REPLAY_SWINGS=1 the stretches around swings alone, about a quarter of a
    game). Unchanged, it gives the read's puck state in 96% of the frames and the same shots but one (62 of 84, 8
    unmatched, the dangerous 23). It is no fast road: the puck search is the reader's slow part (1.9 frames a
    second in quiet mode, a game's swing stretches in 75 minutes).
  - **A cause seen, and a cure that didn't work.** In a missed shot along the top boards the puck is in plain view
    for ten frames while the tracker coasts: its upper pixels lie over the boards, which the puck search leaves out
    (the ice alone), so 8 of its 12 pixels count and it falls under the 80% it needs. Counting a puck that is half
    or more on the ice from the unmasked frame (NHL94_INV_PUCK_EDGE=1) finds it in those frames, and the puck is
    "seen" in a fifth more frames of the swing stretches; but the shots get worse: **59 of 84 found for 62, the
    dangerous 19 for 23, 10 unmatched for 8**. Left off. What it let in: 700-900 "pucks" a game along the bottom of
    the picture, read through the score box's mask (so the rule now reads through off-ice pixels only:
    `track_test.view_puck_soft`; replayed again, result below when in).
  - **The puck is mostly followed already.** In the 12 samples from each recorded shot's release the stored reads
    have the puck within 8 pixels of its true screen point in 83-87% of the frames (80 of 84 shots in half their
    frames or more), "coasting" and "same carrier" frames included. Filling the unseen gaps with straight lines in
    the pseudo match (`pseudo_match.flight_fill`, NHL94_PM_FLIGHT=1: between two loose sightings, and back from a
    sighting that appears away from a puck held unseen at a blade) changes nothing that counts: fresh games 64 of
    84 with 7 unmatched (63, 9), the nine earlier reads 222 of 275 with 31 (223, 31). Left off.
  - **xG from video: where its error comes from** (all twelve games; `reader/xg_calib.py`). A team's xG for a game
    is off by 1.1 on average (sd 1.3), the margin between the teams by sd 2.2, and the wrong side is ahead in 3 of
    the 11 games the recording has 0.5 or more apart. Three parts of about the same size: the shots found get
    another value than the recording's (sd 0.21 a shot, 0.8 a team a game: the game's xG is exact geometry and the
    video's spot, speed, aim and goalie are approximate; 55 of 286 matched shots are 0.2 or more off, the goalie
    not read at the shot in 51); the shots missed (about 1.2 a game for both teams); the unmatched calls (0.4 a
    team a game). A calibrated value (a small model from the video's own measurements to the recording's xG, each
    game left out in turn) is no better: a shot's error sd 0.21 for 0.24, the same three games wrong. **So xG and
    "deserve to win" from video stay unreported; possession, zone time, passes, entries and hits never put the
    wrong side ahead in the fresh games.**
  - **Two more tries at a single game's xG, and what a series gives** (the same day).
    - A smooth xG (`reader/xg_smooth.py`: distance, angle, kind, speed, the goalie against the shot's line, fitted on
      842 recorded shots of 26 games outside the test sessions). On held-out recordings' own exact shots it is 0.8 a
      team a game from the game's xG (the margin sd 1.1, the wrong side in 1 of 11): the game's xG holds the aim, which
      nothing smooth has. On the video's calls: a team's error sd 1.3, the wrong side in 3 of 11, as before; against
      the recording's own smooth figure 2 of 10. So the value model isn't what fails; the calls are.
    - The goalie's reaction as inputs to the finder (samples off his eight ready frames, 86% of a goalie's time, in the
      40 from the release; the puck's nearest approach to him): the nine earlier reads 219 of 275 with 32 unmatched
      (223, 31), the fresh games 62 of 84 with 8 (63, 9), and no better on the recordings themselves (751 of 797 for
      753). Taken out.
    - **Over a four-game series the video's xG has the right side ahead in all three** (a game: Boston +1.29 on
      Winnipeg by the recordings, +1.86 by video; +0.43 on Toronto, +0.10; +1.28 on Chicago, +0.58; all twelve +1.00,
      +0.85). The size is loose (the video about 0.5 a team a game low); the single game stays unreported.
  - **xG top-down, from how the game was played: tried, no** (`reader/top_down.py`, the user's go-ahead the same
    day). A ridge model of a team's true xG from possession share, attacking-zone time, entries, passes and their
    completion, pucks lost, the shot counts and goals (a minute of live play), fitted on the 26 recorded Genesis
    games outside the test sessions. On those games, each left out in turn: territory alone leaves the margin off
    by sd 3.2 (its own sd 4.3); with the shot counts 2.1; with goals 1.4-1.6 (shots and goals alone 1.65: the
    territory adds little). On the twelve read games, which are closer contests: **from the recordings' own exact
    measures the wrong side is ahead in 2 to 4 of 11 whichever inputs are used (the margin's error sd 1.6-1.95): the
    method's best is no better than the video's added-up shots (3 of 11, sd 1.87)**; from the video's measures 4 of
    11; half and half with the added-up figure 3 of 11 at best (sd 1.63). The video's measures themselves are close
    to the recordings' (possession and zone time within 0.02, entries and shots a minute within 0.3), so the reading
    isn't what fails: where the puck was and who had it doesn't say how good the chances were. (One score-box
    misread in it: BOS-TOR game 1's goals read 6-7 for 3-4, held over two seconds.)
  - **Stopped here (2026-11-26, the user's decision).** Without a reliable xG for each game the analysis is
    incomplete, and a series-level figure doesn't make up for it: the video reader is discontinued until there is
    a stronger way to attempt it. Nothing is removed; the last run (the boards rule narrowed to off-ice pixels,
    replayed on the fresh games) was stopped half way and has no result. A new attempt should start at the reader
    (who has the puck, the goalie at the shot, the shot's aim), not at the shot finder or the xG model.
  - **A report from the video alone** (`reader/video_report.py READ.json HOME AWAY`; `pseudo_match.blank`: a match
    header from the ROM, as the converter gives a recorded game, and one empty sample a video frame, filled by
    `build`). No recording is used anywhere in it. On the three fresh games: **the goals from the score box are the
    real results (8-2, 4-3, 3-6;** the highest score held two seconds: a misread digit had made 11 of 8); possession,
    zone time, passes, completion, pucks lost, hits and entries are the pseudo match's own (59 / 41, 54 / 29, 19 /
    33 ... as the comparison above had them); shots are the finder's calls, a count to within a few (11 / 10 for the
    game's own 10 / 8; 9 / 16 for 10 / 9; 15 / 9 for 17 / 10). 3 seconds a game once the read exists. What a game
    with no recording still needs first: its camera track and read (about two hours of quiet running), the ROM,
    and the frame maps learnt from recorded games of that ROM's sprites.
- **A real stream, first try** (2026-11-23): a league playoff game from a Twitch video of 2021 (908 x 512 at 30
  frames a second, the game inside a TV-frame overlay; a league ROM, 2 MB, its own teams, score box and centre-ice
  logo; no recording: the league database has the game's totals).
  - stream_locate's box (68, 100, 440, 312; rink match 0.81) was a few pixels off: the rink's lines missed.
    `reader/fit_crop.py` fits the box against the drawn rink's lines from 12 placed frames at full size: 63, 98,
    447.5 x 313.75 (1.748 x 1.401 the console's picture); the camera's share on a test stretch 0.807 -> 0.832.
    The camera placed 16,097 of 18,452 frames with the rough box; the score-box clock read.
  - The reader's set-up takes a stream now: `NHL94_INV_CROP=X,Y,W,H` (`NHL94_INV_SCALE` the resize: area, neighbor,
    bicubic and lanczos alike), and a timeline with no games reads with nothing to score against.
  - **The reader found no player** (200 frames, any resize, the fitted box, colours snapped to the scene's palette or
    not): the coded picture agrees with the drawn rink on 76-77% of pixels (recordings 89-94%), and the best
    template at a lone skater scores -0.45 where 0.45 is needed. Every pixel of a streamed sprite is a blend of its
    neighbours; exact colour codes can't match it.
  - **A soft match does find him**: each template drawn over the rink at the camera, blurred (Gaussian, sigma 0.9
    screen pixels), compared with the video in RGB: a lone Calgary skater's best is his own team, the pose and place
    right by eye, residual 23.1 against 28.6 for the next template and 51 for the median (45.7 with no sprite). So a
    stream needs the reader's scoring rebuilt on blurred RGB templates, not a tolerance.
- **A network trained on the emulator's own frames: the first, gentle chunk** (2026-12-01; the user asked for new
  ideas and chose this one). The hand-built reader loses the puck near players and its direction in crowds; a network
  can learn those from as many exactly labelled frames as the headless emulator makes. `analysis/vision/nn/gen_frames.py
  ROM OUT GAMES FRAMES [EVERY] [FIRST]`: the computer against itself (teams from the game number), every 2nd frame of
  live play saved as Genesis colour codes (a chunk palette and a byte a pixel, compressed: **5 KB a frame**, so 300,000
  frames about 1.5 GB; it stops by itself under 25 GB free), with each frame's labels from memory (camera, period,
  clock, aim, pads, shots, and per record X / Y / Z, speeds, sprite frame, position, facing, animation, pflags, the
  puck's carried flag and last carrier). About 130 kept frames a second in one process.
  - **The camera is Vpos $BD18, Hpos $BD1C** (ram94: Vpos, Oldrow, Hpos; CLAUDE.md's "$BD18 / $BD1C" lists them in
    that order). **The picture a frame shows is drawn from memory as it stood before the frame** (an object moved in
    memory shows one frame later), so a frame's labels are read before it runs. With both, the labels sit on the
    players' feet and on the puck (x = X - Hpos + 128, y = 107 - Y + Vpos - Z); a skater's sprite spans about -20..+8
    in x and -20..+12 in y round that point.
  - **Checked against the drawn rink and the recording.** camera_track's matcher places each emulator frame at the
    labels' camera (Hpos +1: the native 64 against the recording's 63; Vpos exact, within 3 while the camera moves), its
    share 0.93 (10 frames); 24 live frames of the BOS-CHI recording (same ROM) 0.89. The recording's 320-wide stretch
    is nearest-neighbour exactly (column j from native floor((j + 0.5) x 0.8 - 0.5): weight 0.99, residual 0.1 level
    on background), and 92% of its pixel values sit exactly on the eight levels, the rest codec rounding that
    snapping to the nearest level removes (inverse.py does): **a clean recording is the emulator's picture**, so
    frames made this way need no other dressing for recordings (streams will: scaling, blur, compression).
  - **The plan** (PyTorch installed 2026-12-01: torch 2.14.1+cu126 on Python 3.14, the laptop's RTX 4070, 8 GB, seen
    and running; about 7 GB of disk with the download cache. **The first frame batch, made the same day:** retail
    NHL '94, 25 computer games (games 0-24, a different matchup each) of 12,000 kept frames, 300,000 frames in 600
    chunks, 1.57 GB, in `%USERPROFILE%\NHL94_scoring_map\nn_frames_gen94`; one quiet worker, 80-88 s (real) a game
    (120-149 s for five games while the machine was busy with something else and the worker waited), about 40% of a
    core, the whole machine 6-10%, no fan (the user listened). Training on the laptop's GPU only with the user there,
    or on a GPU service with only the frames uploaded):
    - Input: three frames in a row (t-2, t-1, t), level-coded, 256 x 224. A small U-Net (1-2 million weights).
    - Outputs, dense at a quarter of the frame: the puck's point (a heat map, plus its height), each skater's feet
      by class (home, away, goalie), the carrier's feet. Then, from a run of frames: the release (the shot's frame),
      the aim (nine ways, from the pad at the release: the label the game's xG takes), the goalie's spot and save
      frame at the shot.
    - Data: computer games first, then the scripted bot's games (people-like shots), all 26 teams, each video's own
      ROM; held-out games for validation.
    - The test, on the 12 read games with recordings (never trained on): the puck within 6 pixels (the reader 31%; a
      candidate within its top five 58%), the carrying team (84-90%), then the shot finder on the network's puck and
      carrier (four shots in five now), and last the bar: the wrong team ahead in at most 1 of 11 games, a team's xG
      within about 0.5.
  - **The first trial training (2026-12-01): `analysis/vision/nn/train_trial.py`** (its docstring has the set-up: a
    2.5 M-weight U-Net, three frames in, five heat maps out at half size, CenterNet's focal loss). 20 minutes on the
    laptop's RTX 4070 (323 frames a second, 388,000 frames seen, 1.3 passes over games 0-21; GPU 60 °C at 86 W, no
    slowdown, the fan audible), scored on held-out games 22-24 (5,576 frames, black fades left out):
    - **the puck within 6 pixels 85.9%** (median error 0.7 px): carried 91.0%, loose 75.7%; clear of the skaters
      91.7%, on a skater's sprite 79.5%. Loose misses are mostly far (236 of 1,116 loose pucks off by more than 48 px,
      49 by 6-12): the puck hidden under the score boxes at the bottom of the screen or under players, where the
      picture has no puck to find (the label is right; following the puck through time is the second stage's job);
    - home and away skaters found 93.8% / 93.7% (91.8% / 92.2% of the marks right), goalies 94.2% / 89.1%; missed
      mostly where players overlap (66% of those within 16 px of another; 4.6% of the rest) or under the score boxes;
    - the carrier: carried or loose right 95.9%, the carrying team 99.3%, the carrier's feet within 8 px 95.6%;
    - speed once trained: 858 frames a second on the GPU, 33 on four CPU threads (a game's 30,000-36,000 frames: under
      a minute, or 15-20 minutes quietly on the CPU);
    - the training loss stopped falling after about 10 minutes (0.38-0.41): more time on these frames alone won't buy
      much. The emulator's held-out frames aren't the test: the recordings are.
    - Black frames: 6% of the batch (2.6% more part dark) are fades between scenes the game still flags as play;
      found in the misses, now left out of training and scoring (`BLANK`). The first score with them in was 84.8%.
  - **The trial network on the 12 recorded videos** (2026-12-01, `analysis/vision/nn/video_test.py`: the video's
    native columns taken back from the 320-wide stretch, or as they are in a 256-wide video (the 2026-11-01 BOS-TOR
    session's), snapped to the levels, frames n-4 / n-2 / n, every 4th frame of live play; the labels from the
    recordings through video_sync's timeline, each sample with its own camera). The old reader's camera tracks and
    reads (`runs/vision`) are no longer on the drive: none needed; the BOS-WPG and BOS-TOR timelines were made again
    (`nn_models/video_test/*.timeline.json`), every game placed.
    - **The puck within 6 pixels (puck_eval's rule, any of the 13 samples round the frame): BOS-CHI 87.5%, BOS-WPG
      91.8%, BOS-TOR 90.7%; 90.0% of 64,747 frames** (the hand-built reader: 31% on BOS-CHI). Every game 85-93%. At
      one fixed sample offset (the best: 0 on all three; the timing is right) 84.6%, median error 1.6 px. Carried
      and clear 96-98%, loose and clear 91-94%, loose on a skater 61-70%. BOS-TOR is another ROM (9438f5dd), the
      network trained on retail only: no worse.
    - Skaters found (any class) 93.2% of 353,172, goalies 89.1% of 37,770; carried or loose right 90-92%.
    - **Home and away by colour fails, as feared:** the road team's skaters marked home 64% (Winnipeg) and 91%
      (Toronto) when Boston was at home; with the other team at home both sides 80-97% right. Boston's road uniform,
      never trained on, read right. The carrying team (72.9-90.6%) inherits it. Hence the rule below: no team from
      colours.
    - A first BOS-TOR read at 1% was the 256-wide video taken as 320: decode now checks the size.
  - **The second version: no team colours** (2026-12-01; `train_v2.py`, `video_test2.py`). Outputs: the puck,
    skaters, a goalie at the top net, at the bottom net, the carrier, and a 2-number "uniform" value per pixel trained
    as an associative embedding (teammates pulled together, the two teams pushed apart: same or different only). The
    home group is settled in each game by the goalies: the home goalie keeps the bottom net in periods 1 and 3, the top
    in period 2 (checked on the labels: period 1 5,390 of 5,390 frames, period 2 92%). Second frame batch
    (`gen_frames.py --shift=5`, `nn_frames_v2`): retail 28 games x 12,000 (every team home once and away once, the
    All-Stars too), the GLHL league build 28 x 6,000, CDL Season 12 10 x 3,000 (2.8 GB, one quiet worker, about 70
    minutes); black fades left out.
    - v2 (25 minutes, three channels swapped at random): held-out retail / GLHL frames grouping 99.7% / 99.9%, the
      goalie's net 100% / 99.5%, the carrying team 98.6% / 98.7%; **CDL, a ROM never trained on: grouping 68.5%**. On
      the 12 videos the home group right in all 12 games (from the nets alone) but players' teams over a whole game
      63-99%.
    - v3 (25 more minutes, every palette colour randomised in half the frames: `--recolour 0.5`): CDL grouping 74.0%.
      Pictures of its misses split the green and the white team on both sides: the network leans on something other
      than colour on a ROM it hasn't seen (perhaps which way the players face). A plain colour histogram of each
      player's sprite (the ice's colours out) groups CDL 88.8% but the GLHL's two blue teams only 72.1%: neither wins.
      Following the groups frame to frame instead of sorting the whole game at once: 53% (a frame forced into two
      halves with one team on screen flips the naming for everything after): dropped.
    - **v4: the ROM's own frames** (v3 fine-tuned 15 minutes with CDL games 0-6 added, 21,000 frames): CDL's held-out
      games grouping 74.0% -> **98.5%**, the carrying team 67.5% -> 98.5%, retail and GLHL unchanged (99.6%, 99.7%).
      **So each ROM a video uses gets its own frames (about 30 quiet minutes) and a short fine-tune.**
    - **Correction (2026-12-01, late): both frame batches were one matchup per ROM.** Writing Game Setup's team
      words (Opt1team $D04C / Opt2team $D04E) leaves the game MTL against LA (team ids 11 / 10 in play) whatever is
      written; picked by RIGHT presses on the Home and Visitor lines the teams are right. So the "every team home once
      and away once" above is wrong: retail was LA-MTL in every game, the GLHL ERF-CAW, CDL CGS-SJS; v1-v4 learnt to
      tell those uniform pairs apart, and CDL's "98.5% after its own frames" is the same matchup in other games.
      `gen_frames.py --shift` now picks by presses and checks the ids in play (CDL's menu doesn't change its team
      words on any line: its teams are chosen elsewhere, not found yet). The weak video games were the network not
      separating those uniforms, not the game-wide sort: each frame split on its own and oriented by the truth gives
      78-79% there too, and sorting by period changes nothing.
    - **v5: real teams** (2026-12-02; `nn_frames_v3`: retail 28 games x 10,000 frames, each team home and away
      once by `--shift=5`, teams picked by presses and checked in play; the GLHL 20 x 5,000 inside its menu's 10 teams
      (`--teams=10`: the ROM has 28 slots, the menu offers 0-9), each team home and away twice; 1.7 GB). v4 fine-tuned
      25 minutes, `--recolour 0.5`, two loader workers. Held out: retail games 3, 26 (Calgary in neither training
      game) and 12, the GLHL's team 7 (games 2, 7, 14, 17), CDL whole. Grouping: retail 99.6% (Calgary unseen),
      GLHL 94.6% (team 7 unseen; its teams' blues are alike), CDL 82.4% (an unseen ROM, one matchup; v3 74.0%); the
      goalie's net 99.9-100%; the carrying team 98.0 / 91.2 / 79.8%.
    - **v5 on the 12 videos: players on the right team 99.4 / 99.5 / 99.3%** (BOS-CHI, BOS-WPG, BOS-TOR; every game
      99.2-99.6%), **the carrying team 93.5 / 95.0 / 93.7%** (the hand-built reader 84-90%; at the recorded carrier's
      feet the team is right 99.6-99.8%, so the rest is the carrier mark on the wrong man in a crowd), the home group
      right in all 12 games (97-99.6% of the goalies' votes), the puck within 6 px 90.5 / 93.5 / 92.2%, players found
      95.6-97.8%, the goalie's net 99.8-99.9%. Next: the second stage (shots, the release, the aim, the goalie at the
      shot) on v5's puck and carrier, and each team's xG on these 12 games against the bar.
    - **CDL's teams found** (2026-12-02): one START from power-on reaches its Game Setup (two, as `to_setup` presses,
      go on to the matchup screen, which is why its team words never moved); its menu offers 24 teams (0-23).
      `gen_frames.py --boot-starts=1 --teams=24`: 10 games x 3,000 frames, each a different matchup
      (`nn_frames_v3/cdl12`). **v5 on them, a ROM never trained on: grouping 96.3%, the carrying team 95.3%**, the
      goalie's net 99.9%, the puck within 6 px 84.6%, players found 84.7%. The 82.4% on the old CDL frames was their
      one matchup (CGS-SJS), a hard pair of uniforms.
    - **v4 on the 12 videos:** the puck within 6 px 89.5 / 92.9 / 91.3% (BOS-CHI, BOS-WPG, BOS-TOR), players found
      95-97.5%, the goalie's net 99.8-99.9%, **the home group right in all 12 games**, players' teams over the game
      86.5 / 88.3 / 94.1% (eight games 92-99%; CHI-BOS and BOS-WPG games 75-77%), the carrying team 82.1 / 83.8 /
      89.4%. (The weak games are the network's uniforms, not the sort: see the correction above.)
  - **The second stage: shots and xG** (2026-12-02; `shot_finder.py`, `xg_inputs_test.py` / `xg_inputs_report.py`). The
    camera, the period and the running clock are still the recording's. Rules are fitted on the BOS-CHI session (4 games)
    and tested on BOS-WPG and BOS-TOR (8).
    - **v6-v7: two more outputs**, players in a shooting (`$07FC`, `$092E`) or passing animation. v6 left them unsure (a
      shooter in 4.8% of the frames); v7 picks frames with a shooter or passer half the time (`--acts 0.5`): 76-80% of
      shooting player-frames found (v6 30-40%), about 3 marks in 10 right.
    - **The finder** (`--anim`): a shooting mark at the puck, the fastest move of the next 24 video frames at his team's
      net. It had no time limit at first: after a goal the next read frame is the next faceoff, and most goals were thrown
      out. v7, every 2nd frame, the clock stopped or not (`video_test2.py ... 2 --all`), the 8 test games: **53 of 60
      goals, 160 of 202 on goal, 177 of 253 attempts, 119 false** (v6, every 4th, the limit added: 40 goals, 140, 156,
      134). Next: the false ones.
    - **Is the aim the wall? No.** The recorded shots handed over (369 in 12 games), each one's xG with one input at a time
      as a video knows it; a team's error a game, and the wrong side ahead in the 11 games 0.5+ apart: team-mean Shot
      Accuracy 0.15, 0; the aim's side from the puck's true path, the height averaged, 0.23, 0; **from the network's puck
      0.28, 0**; a perfect tracker (those two and the goalie's animation unknown) 0.43, 1: the bar (0.5, 1) is close to
      that ceiling. The aim's side is right 72% from the true path, 60% from the network's.
    - **Everything from the network:** v6 0.78, 3 wrong (0.50 and 0 while the test kept the recorded value wherever the
      read had a gap: kinder than a video); v7 **0.65, 1 of 11**; the 8 games not fitted on 0.54, 0 of 7 (ceiling there
      0.36). The speed is the 60th percentile of sighting pairs 3.5-9 frames apart in the first 10 (the fastest pair read
      33% high).
    - **People's goalies move:** v7 misses a goalie who dives (`SPAgdive`) or skates out (`SPAgskate`): 3% of goalie
      frames in these games, 0.7% in the training games, and on the shots that score (one team's 5.86 read 2.9 low). v8:
      `--acts 0.35 --moves 0.3`.
    - **The whole chain** (`shots_xg.py`: its own shots, each with its own xG; small logistic models for real / false and
      one-timer / shot, always fitted on the other sessions). xg_inputs_test had still taken the goalie's frame, facing and
      controller from the recording: here nothing but the camera, the period, the running clock and the ratings. v7, 12
      games: **225 of 379 attempts found, 71 of 87 goals, 99 of 123 with xG 0.3+, 46 false** (4.0 of the 65.6 xG found);
      the kind right 200 of 215. A team's xG off by 1.26 a game, 1.19 low, the wrong side ahead in 3 of 11; the recorded
      shots handed over instead 0.69 and 1. The first run had 1.82 and 5: one-timers rated as plain shots (about 11 of 93
      xG) and the release up to 27 frames early (skating at the net before the shot). Left: shots with no mark (about 16).
    - **v8 (goalie moves favoured, 30 minutes): more shots, no better xG.** The whole chain, 12 games, v7 -> v8: attempts
      found 225 -> 255 of 379, goals 71 -> 71 of 87, xG 0.3+ 99 -> 100 of 123, false 46 -> 58; a team's xG error 1.26 ->
      1.25, the wrong side 3 -> 4 of 11 (weighted by each shot's chance 3). With the recorded shots handed over 0.69 ->
      0.78, 1 wrong both: the goalie moves didn't pay. Of the 93 xG recorded: about 10 in shots with no candidate, about 10
      in candidates the real / false model turns away, 9 in what a video can't know or the read has off, 6 in the release's time
      (half within 3 frames); one-timers' kind another few. The real / false and the release rules are learnt from 8 games:
      more labelled games is the next thing to try, not another training of the network.
    - **Bot games to teach the shot rules** (2026-12-02, `bot_frames.py`, one game so far): the bot's game recorded with every 2nd picture,
      read by v8: 8 minutes (quiet mode) and 178 MB a game, 5 minutes to read. The read is like the people's videos (puck seen 91% of live frames,
      teams right 98.9%). Rules fitted on the 12 people's games sort its candidates with AUC 0.978; fitted on this one game alone
      they sort the people's with 0.966. `shots_xg.py ... --extra READS` adds bot games to every fit. Releases: half are within 60-83 ms (real).
    - **The shots never made candidates, by kind** (2026-12-02; the 12 people's games, v8, 369 shots with xG): 41 of 265 ordinary shots (7.5
      of 54.6 xG), 6 of 94 one-timers (2.8 of 38.4), 1 of 10 pass shots (0.0 of 1.1). So passing marks as starts add
      little; ordinary shots without a mark or with the puck unseen are the gap. The release time also costs: 50 ms (real) or more out moves a shot's xG by 0.14-0.18.
    - **Next, with NOSE4Web's ideas** (2026-12-02): a small sequence network over the saved read, about 1 s (real) each side of every moment, for the
      chance of a release by team, its kind, time and xG, taught on the bot's games; then the swing picture as an output (a shot's follow-through
      is a pass's pictures), frames after as well as before, sound, the box score's shots on goal where known. The 8 BOS-DAL / BOS-LA games stay untouched as the final test.
  - **Before any costly run (a big batch, long training, AWS): the checklist** (2026-12-01, the user's request; add
    cases as they turn up, and say in each proposal which items the run covers):
    - *Teams:* every team home once and away once (both uniforms); the first batch's `n % 26` / `(7n + 3) % 26` left
      team 25 never home and team 22 never away, and no All-Star teams. Hold out a whole team (and later a whole ROM)
      to test colours never seen, not only held-out games of seen teams.
    - *Home and away: never from uniform colours* (the user, 2026-12-01: "white = home" is common, above all on the
      Classic ROM, but many custom ROMs don't follow it). The trial's home / away classes swapped Winnipeg's road
      skaters for home 64% of the time in BOS-WPG. The network marks skaters and goalies and which skaters share a
      uniform (a grouping, colour-blind as to which is which); the home group is settled from the game: the goalie
      each group matches and the net he defends (home attacks up in periods 1 and 3), the end each group attacks,
      the score box's goals. Colour shifts in training keep it from leaning on any team's colours.
    - *ROMs:* the retail ROM, then the league ROMs videos actually use, and NOSE4Web builds that change the picture
      (skate marks, net colours, blood, crowd off, rink and score-box logos, edited sprites). One network on several
      ROMs, fine-tuned per ROM only if a test needs it. A video's ROM must be known. SNES: its own network.
    - *What's on screen in a video but not in the batch* (screen 0 only): instant replays (reversed angles, played
      back), the pause menu, the side-on screen, intermissions and other games' highlights, banners (GOAL!, penalties,
      power play). Either detect and skip them before the network, or train with them as "no play" frames.
    - *Play the computer doesn't make:* people's one-timers, dekes, crease crowding, after-whistle hits, fights on
      fighting builds, pulled goalies, power plays (fewer skaters), injuries, penalty shots and shootouts, overtime.
      The bot's games cover some; the ~40 people's games with both a video and a recording (video_sync aligns them)
      could give real labelled frames, the 12 test games always held out (alignment to about a frame: check first).
    - *The puck:* in the air (the label includes Z; its shadow, record 15, isn't labelled and mustn't be taken for
      it), carried, hidden behind the net or players (score visible and hidden apart), in the net, taken off at
      stoppages (Z -256: off screen, rightly unscored).
    - *Pictures:* recordings are the emulator's picture stretched to 320 (undo the stretch, snap to levels); 60 frames
      a second there, so take every 2nd frame for the network's spacing, and watch for dropped or doubled frames
      (check the spacing). Streams: scaling, blur, compression, overlays, 30 frames a second (train with those, later).
    - *Labels:* drawn over frames in each situation above before a big batch; a label bug means remaking the frames.
      Save with each batch the gen_frames version and team list, and with each model the script's commit, the batch
      and the held-out list.
    - *Is more worth it:* a learning curve (a quarter, half, all of the data; longer runs) before a bigger batch or a
      longer run; the end test is the pipeline's xG on the 12 recorded games, not pixel scores on emulator frames.
    - *Running it:* the GPU fan on the laptop (the user present, per run); on AWS a budget alert first, a GPU quota,
      checkpoints to S3 every few minutes (spot machines can be stopped), the machine shutting itself down, the data
      loader fast enough on a machine with few cores (measure; decompressing the chunks is the CPU's work).

## Dekes, one-timer xG and goalie takeovers in the stats (2026-11-26)

From docs/WHAT_WINS.md's findings. The converter (export_match.add_shot_moves) gives each ordinary shot a `move`
(cross-crease, deke, in close, slot, farther: analysis/scoring_moves.py's rules, moved into the converter as
shot_move) and any shot at a goalie the computer had at the release that a person took over before it was settled a
`gTake` (samples to the takeover). Summaries (season.py VERSION 40): `dekes` and `oneTimerXg` [tries, goals, xG],
`gTake` [shots against, goals against, xG]. Viewer team stats: "Dekes (G / att · xG)" and "One-timers (G / att · xG)"
under Shooting, "Goalie taken over mid-shot (GA / shots · xG)" under Goaltending (STAT_HELP for each). Season page:
DEK (deke goals / dekes · goals above xG), 1T± (one-timer goals above xG), TKO (goals against / shots taken over ·
goals kept out against xG), each shown where any game has them (HEAD_HELP). Library re-converted; check_matches,
check_season, viewer_smoke and viewer_stat_sums clean.
- 2026-11-27, after a review: shot `move` is measured from the goal line attacked (own-end clears were "dekes"), an
  EA Special first (13 Genesis flips were "dekes"); `gTake` xG is the model's own (`xgRaw`, before the SNES takeover
  correction, which averages over every shot that could have been taken over); the viewer's one-timer and takeover
  rows count the unblocked shots with xG as season.py does. Season VERSION 41; library re-converted, checks clean.

## The video's shots by a sequence network (2026-12-02)

`analysis/vision/nn/shot_seq.py`: a small 1D convolution network over what the video network saved for each picture, about 1.2 s (real) each side.
For each team: is a shot released now, its kind, its xG. It replaces `shots_xg.py`'s candidate rules. Twelve people's games, each series tested by
networks that never saw it; mean error a game, and the side with more xG wrong (of 11):

| | Team xG | Margin | Wrong side |
|---|---|---|---|
| The old rules | 1.25 | 1.53 | 3 |
| The old rules, one factor from the other series | 1.03 | 1.78 | 3 |
| Sequence network, people's games only | 0.84 | 1.26 | 2 |
| with 33 bot games | 0.87 | 1.27 | 3 |
| both networks averaged | 0.76 | 1.22 | 2 |

The average was chosen on these 12 games, so it is not proof; the bot's games didn't clearly help. At a chance of 0.3 it finds 294 of 369
shots with 29 false, the release about 20 ms (real) off, the kind right 97-99%; each shot's xG correlates 0.69 with the recording's. Eight exam games
(BOS-DAL 2026-10-17, BOS-LA 2026-10-23) stay untouched for the last test.

## Exits, entries stopped, loose pucks and slot passes (2026-12-06)

The public hockey trackers' transition and loose-puck microstats (the user asked which advanced stats we don't have
yet; they chose these, as team stats only). They are worked out exactly from every frame, where the trackers count
by eye. Converter (`export_match.py`), summary `micro` (season.py VERSION 46), viewer team stats with help, season
page Advanced "Chances" table (Stopped, Exit%, Loose%, Slot passes):

- `zoneExits` (`find_zone_exits`): a team with the puck in its own zone until the puck is out past |Y| 83 with that
  team the last to touch it (carried / passed / cleared / iced, by find_zone_entries' rules), or the other team gets
  it first (`lost`; only after the team had it 0.15 s real or more, so a stick touch is no try). A whistle ends a try
  with no exit.
- Turnovers' `denied` (`mark_denials`): lost between the red line and the blue line the losing team was heading for.
- `loosePucks` (`find_loose_pucks`): the puck free of every stick for 0.25 s (real) or more, picked up by a skater.
  Left out: a pass reaching its receiver, a goalie's pickup, the draw after a faceoff. Each one has `zone` (the
  picker's view) and `from` (other / own: who touched it last).
- Passes' `slot` (`mark_slot_passes`): a completed pass caught within 100 of the net it attacks, inside the dots
  (MEDIUM_DANGER's area): from `behind` the goal line, `across` the middle (from 20 or more out on one side), or
  `front`. `slotShot` / `slotGoal`: the receiver's attempt within 2 s (real). In 60 recent games, 3.8 a team a game
  and 24% scored. The high-danger slot alone catches only 0.8, so the wider area was chosen.

In those 60 games a team averaged about 25 exit tries a game. Checked frame by frame on a few of each kind in
2026-12-05_225955. A game recorded from part-way through (fill_partial) has these counts for its recorded part only.

## Win probability (2026-12-06)

Each team's chance to win from any moment (viewer `winProb`): a team stats row (with "· a tie at the end" when it is
0.5% or more; hidden once the game is over), a thin solid line on the Game flow strip (the home team's chance plus half
a tie, up; sampled every 2.5 game s and around each goal) and the strip's tooltip.

- **The model** is LEAGUE_RESULTS "Win probability"'s plain one, which fits every league game since 2013 within 1-4
  points: both teams score at random (Poisson) at the leagues' rate for the regulation time left. Even strength:
  0.00414 goals a team a game second (Genesis: 3.73 regulation goals a team a game) and 0.00485 (SNES: 4.36). A power
  play from the leagues' 30% (Genesis) / 41% (SNES) power-play goals and 0.21 / 0.27 short-handed goals a power play,
  over the league ROMs' 1-minute minors: power play 0.00604 / 0.00868, short-handed 0.00342 / 0.00457. They apply
  while the box holds more of one team (`penCount`), for the time left on its shortest penalty being served (the stat
  snapshots' `pen.left`); then even strength. A tie goes to sudden-death overtime (600 game s Genesis, 300 SNES) and
  may stay a tie; in overtime the next goal wins on the clock left; a lead after regulation is decided.
- **Checked:** a 1-goal lead with 60 game s left 90% (the leagues: 90%), a 2-goal lead after two periods 89% (91%),
  1-0 after 60 game s 65% (68%). Like the leagues' plain model it is a little low early, as the leader tends to be the
  better player; it doesn't know who the players are.
- **Score adjustment** (the sixth advanced stat considered) was left out: LEAGUE_RESULTS "No score effects" shows
  leaders don't sit back in this game, so there is nothing to adjust shares for.

## Playing the bot in a browser (2026-12-07)

`play_bot/index.html`: NHL '94 (Genesis) against the scripted bot in a web page, for people without the RetroArch set-up.
EmulatorJS 4.2.3 (pinned, from its CDN) runs Genesis Plus GX; Pyodide (v314.0.8, jsDelivr) runs `analysis/scoring_map/bot.py`
unchanged through `play_bot/webbot.py`, so the page plays exactly the versions tested headless, and a new version is
live as soon as bot.py is pushed (its `DEFAULT_VERSION` is the page's default; a menu offers recent versions, `?v=N`).
The player loads their own ROM (kept in the browser's IndexedDB for next time, never uploaded). The player is controller 1
and picks a side with Game Setup's Players (One - Home / One - Visitor: FigureJoy's .noplist leaves controller 2 without
a team); the page then puts controller 2, the bot, on the other team (cont2team $C32A = 3 - cont1team, in the page's
own emulator, in the menus so the opening faceoff gives it a skater; 2026-12-09, the user). Two - Head to Head still
works (the bot the visitors). `tests/webbot_check.mjs SECONDS PORT away` plays One - Visitor through the menus
(OptNOP $D04A = 2) and checks the pads (2, 1), the bot on Home and the arrow keys steering controller 1's visitor.
Reset game (2026-12-09, the user) is the core's reset (EmulatorJS `gameManager.restart()`, the console's Reset
button; asks first during play): the bot lets go of every button and starts fresh; the test clicks it last and
checks play has stopped and nothing is held (`webbotStats.held`).
A review the same day found and fixed three things. User Records On (OptUserRec $D054 = 0) asks every pad on a team
for a name before the game, and the bot's name screen reads controller 2 only (records94.asm NameEntryScreen): the
game would have waited for ever, so with records on the bot joins when the game screen comes up ($FFF7 = 0), after the
name screens and before the opening faceoff's ResetAndSelectPlayers hands each pad its skater (joining once play ran
left the computer playing its team until the next faceoff). Reset game asks whenever a game has been played since the
last reset (it asked only with the puck live). A new game (the period going back) makes a fresh bot. Test:
`webbot_check.mjs SECONDS PORT home|away records`.
The stats box (2026-12-09, the user: overlay-style stats on the page; step A of three, B being the full match file
converted in the page and opened in the viewer, C live overlay rows): the game's own team stat blocks (Home $C6CE,
Away $CA32) read every 15 frames once play has run, shown under the game with each side marked you / bot (cont1team /
cont2team); passes completed add one-timer attempts as the viewer does. STATS_GEN / STAT_ROWS hold the Genesis
addresses, apart from the rest, for a SNES table later. Hidden again by Reset game. webbot_check.mjs checks the box is
shown and its goals and shots equal the game's.
Added the same day (the user): shot attempts (the game's sf2shot flag $C2EE bit 4 rising, the team from the puck's
last carrier +$61; none from the shooter's own half, the user's rule: clears and dump-ins), slot attempts (the
converter's high danger: within 60 of the net, no wider than 50), faceoffs as won / taken, possession (the puck's owner
as the converter's, +$60 = 0 and +$61; skaters only, while the clock runs) and possession past the other blue line
(ZONE_LINE 89); the attacking end as own_end. Counted each new frame of play; reset by Reset game and a new game.
xG was looked at (2026-12-09): lookup tables by shot type, distance, angle and the goalie's place lose too much against
the full model on 2,243 people's shots (held-out log loss 0.408-0.441 against 0.364; one rate 0.519), so live xG waits
for the page to run tools/xg.py itself on a short rolling record around each shot (the first piece of step B).
A SNES bot is planned for this page (the user, 2026-12-09): keep the Genesis parts (findRam, the addresses, PAD,
assignBot, inPlay) together so a second system can sit beside them, chosen from the ROM. Done 2026-12-10 (the last
bullet below).

- The game's work RAM is found in the WebAssembly memory by Genesis Plus GX's 68000 map, as `tools/systems/browser.py`
  does from outside (entries $E0-$FF sharing a base, "ESAG" at entry 0's $100). Each frame the page copies
  $FFB000-$FFB8FF to the bot (as `bot_live.py`), and in-play is `bot_live.py`'s (screen 0, both teams on the ice, the
  clock not 0, not a season shootout); controller 2's team from cont2team $C32A.
- Buttons go in through EmulatorJS's `gameManager.simulateInput(1, index, 1/0)` (RetroPad: Genesis A = Y 1, B = B 0,
  C = A 8, Up 4, Down 5, Left 6, Right 7). The bot decides right after each emulated frame: the page wraps
  `requestAnimationFrame`, which Emscripten's main loop runs the core from (a 2 ms timer alone missed 9.5% of frames).
- The bot in a web worker (2026-12-15, a player on iOS: the page ran at half speed where other sites' emulators ran
  full speed): the decision had run in the page right after each emulated frame, in the same animation frame, and on a
  phone the two took longer than a frame. `play_bot/bot_worker.js` now runs webbot.py / bot.py in its own Pyodide; the
  page sends each frame's memory and presses the answer as it arrives, which on a computer is before the next frame
  (the same timing as before: 0.3-0.6 ms a decision); a frame that comes while a decision is still out waits, the
  newest only, and goes when the answer comes (the status line's "waited for the bot", about 3% of frames on this
  computer). A late answer after play stops or the side changes is dropped. Checks passed: webbot_check.mjs (also with
  `NHL94_THROTTLE=6`, the page's CPU slowed through DevTools: the old page kept full speed there too, at 2.7 ms a
  decision, so a desktop doesn't show the phone's slowdown), webbot_check_snes.mjs, webbot_record.mjs.
- NHL 94: EVO (Adam Catalyst's hack, 2026-12-15, a player on iOS: the bot's star sat unassigned on its Players Setup
  screen). EVO picks teams SNES-style on its own screen, a star per pad, one byte per pad at $FFF530 / $FFF531 (0
  Visitors, 1 none, 2 Home; 0 until the screen opens, $0201 there); START turns them into cont1team / cont2team and
  each pad's controls. The page's retail way, writing cont2team after the menus, gives pad 2 no skater on EVO (tried:
  no away record person-controlled). So with EVO's header ("NHL 94: EVO" at $120) the page writes pad 2's byte as the
  screen opens (before its first draw) and, when you move your star afterwards, presses pad 2's d-pad toward the other
  team (the screen redraws a star only on its pad's press; nothing in RAM asks for it). Checked in headless Edge: the
  bot's star follows yours both ways and the pads come out right; webbot_check.mjs passes on EVO v0.4.0 and retail
  (its `away` case sets Game Setup's Players, which EVO doesn't use).
- Control Settings' labels (2026-12-15, a player setting an Xbox pad): EmulatorJS 4.2.3 has the Sega 6-button labels
  only under the "segaCD" / "sega32x" control schemes; "segaMD" fell through to its generic SNES-style list (B Y SELECT
  A X L R ...). The page sets `EJS_controlScheme = "segaCD"` for the Genesis: A B C X Y Z START MODE, the same ids,
  the same touch gamepad.
- Test: `python tests/webbot_serve.py ROM` (the repo on localhost:8094, the ROM at /test_rom.bin), then
  `node tests/webbot_check.mjs [SECONDS]` (headless Edge with its own profile through the DevTools protocol: START on
  controller 1 to play, cont2team set to the visitors in the page's own emulator, the bot watched). First run
  2026-12-07: ready in 2.6 s (real) with a warm cache, 3,306 frames seen and 1 missed in 45 s (real), 0.20 ms a decision,
  all of B, C and the d-pad used, the bot's goal included.
- Controls (2026-12-07, the user: EmulatorJS's defaults were an odd setup): the page's own defaults (`EJS_defaultControls`)
  put Genesis A / B / C on keys A / S / D and the gamepad's left / bottom / right buttons (Xbox X / A / B), Enter Start,
  controller 2 empty (the bot's); a Controls button opens EmulatorJS's rebinding menu (kept in the browser's
  localStorage), and Reset controls goes back to the page's layout (a browser that saved EmulatorJS's own keeps them
  until then). The check presses A, S, D and reads controller 1 ($BEEF).
- Static files only: GitHub Pages hosts it (the non-threaded core needs no COOP / COEP headers). Published
  2026-12-09 at https://nhl94dotcom.github.io/NHL94MatchViewer/play_bot/ (Pages from main, the root; `.nojekyll` so the
  files are served as they are; README links it). Licences: EmulatorJS GPL-3.0, Genesis Plus GX non-commercial: the page stays free.
- The break between periods (2026-12-09, the user: version 102 held Down there; bot_live.py's 2026-11-12 fix had
  the same hole): when a period ends the game moves to the next period and sets its clock to the full length while
  the break's menu waits for START, play flagged on ($FFF7 = 0) and the skaters on the ice, so "the clock at 0" left
  most of the break looking like play. `inPlay` (and bot_live's `in_play`) now counts a period only once its clock
  has counted down or its first faceoff has been set up (sflags2 $C2EE bit 0, sf2faceoff: set from the puck held up
  to the drop, so the draw itself is play), and other games' highlights in the break are out (gmode $C2EA bit 4,
  gmhl). Checked headless through a break, its highlights, START and the next period's draw, and in the browser
  (`tests/webbot_check.mjs`: the clock set to 2 s, nothing held through 10 s (real) of the break).
- The stats box after the game (2026-12-09, the user: weird numbers after Exit Game): it read the game's memory every
  15 frames from the first play on, and after the game the menus clear or reuse it. It now updates only while play is
  on, once more as play stops, and keeps those numbers until the next game's play (webbot_check: Home's goals word
  set to 99 out of play, the box unchanged).
- The SNES (2026-12-10): a ROM named .sfc / .smc / .fig / .swc runs on EmulatorJS's Snes9x core, and the page's
  `SNES` object holds its parts beside `GEN`'s (the core, RAM search, in-play, controller 2's team, stats rows, pad,
  controls, the step). Work RAM is found by Snes9x's 4 KB page map (bank $7E's 16 pages one pointer, $7F's the next
  64 KB, bank $80 page 8 + $8000 the cartridge with "NHL" in its title: `tools/systems/browser.py` SnesBlock), the
  original's 1 MB layout and (2026-12-10, below) the SA-1 builds. Each frame ($0764 counts frames) the page copies $0000-$1FFF
  to `webbot.step_snes`, which runs `snes_bot.SnesBot` (bot.py on snes_view; SNES A / B / Y held 3+ frames; RetroPad B 0,
  Y 1, A 8). In play: not paused or in a replay (sflags $15D8 $0801), no highlight (gmode $15D4 $0010), the clock not 0,
  and the period started as on the Genesis (the clock has run, or sf2faceoff $0100 seen: a headless game showed the
  same break, the period word moved on with the clock at 5:00 and stopped, then the faceoff flag, then the drop).
  Controller 2's team: on Player Select the page keeps cont2team $1C86 on the other side from cont1team $1C84 (the
  bot's star moves there); StartGame hands out the teams from them (checked headless with controller 1 on either side:
  controller 2 gets a skater and the bot plays from it). The stats box shows the game's own counts only (the SNES
  team-stat word pairs); the page's own attempts and possession are Genesis-only for now. Controls: S / D / A / W =
  B / A / Y / X, Q / E = L / R, the gamepad's buttons in the SNES's places. Test: `python tests/webbot_serve.py
  SNES_ROM` (also serves /test_rom.sfc), `node tests/webbot_check_snes.mjs [SECONDS] [PORT] [home|away]`; first runs
  2026-12-10, 60 s (real) each side: 0 frames missed of about 6,000, 0.35 ms a decision, A / B and the d-pad used,
  3-4 shots by the bot, the box equal to the game's counts, nothing held through the break, the box kept while paused,
  Reset game: PASS on both (and webbot_check.mjs on the Genesis still PASS).
- SA-1 builds on the page (2026-12-10, the user): the cartridge's map mode $23 (ROM $7FD5) marks one; its BW-RAM is
  bank $40's page-0 pointer in the same map, and the page's `at()` sends every SNES address through
  faceoff_fix_test.Snes.MOVED ($0100-$1FFF at BW-RAM $6100; three ranges of high RAM at their own offsets), so rw / ww,
  in-play, Player Select and the stats box work unchanged; the bot's copy is work RAM $0000-$00FF with $0100-$1FFF from
  BW-RAM. Checked: webbot_check_snes.mjs on SA1_Original_goalie_timing (the goalie and timing fixes), 45 s (real) each
  side, PASS (0 frames missed, the bot's shots and a goal, the box equal to the game). Headless, one whole game of the
  bot on the same build: 5-0, 17 shots to 15. The bot was tuned on retail and isn't measured on SA-1 builds (60 game
  steps a second, more contact); the 32-team builds are not checked yet.
- Recording and playback on the page (2026-12-14, the user: so that someone else can record a game the way we do, and
  watch it). A "Record my games" box and a "Play a recording…" button. The recorder is a module web worker
  (`play_bot/rec_worker.js`; Pyodide 314 runs in no classic worker, and importScripts of it fails) with its own Pyodide
  running `play_bot/webrec.py`, which is the helper's code unchanged: `nhl94_helper.Recording` on each system's `View`
  decides what is play and writes captures/<name>/ (capture.json, fast.bin.gz, full.bin.gz) in the worker's memory,
  `export_match.main` converts it, `share_game.make_game_file` makes the one-file game page. `systems/process.py`
  (Windows' memory reads) is replaced by an empty module before the import, and the helper's `time.perf_counter` is the
  page's clock, sent with each frame. After every emulated frame the page sends the game's work RAM (Genesis 64 KB as
  the core keeps it; SNES banks $7E-$7F with an SA-1 build's moved ranges laid back), and 10 times a second while the
  frame counter stands still (after the final horn it does: without that the recording never ended). The first live
  frame is the first sample. capture.json gets `recorded_by` "play_bot", `bot` {side, version} (season.py marks that
  side as the bot's when the session log has nothing) and `skill` (the sliders). After a game: Watch (the game file as
  a blob in a new tab), Save game file (.html), Save recording (.zip: the capture folder, stored). Play a recording
  takes that zip (the loaded ROM must have the recording's fingerprint) or a game file. A stop by the page (Reset game,
  the box unticked) keeps the helper's rule (45 s of play, or a goal), and the next recording waits for the menus or a
  new game, as after a final horn. Nothing leaves the browser.
  Checks: `node tests/webrec_check.mjs PYODIDE_DIR CAPTURE ROM` (a helper's recording fed to webrec.py frame by frame
  in Node: the recording it writes is the helper's sample for sample, the zip plays back; the match equal in all 69
  parts to tools/export_match.py's of the same recording; Genesis 28,683 samples, converted in 25 s with 495 MB;
  SNES 23,346, 14 s, 886 MB) and `node tests/webbot_record.mjs [PLAY] [PORT] [snes]` (headless Edge: a game recorded
  to the final horn with the clock shortened, converted in the page in 4-8 s, the game file opened in the viewer with
  no script error, the zip played back; SNES: left by Reset game after 70 s, kept and converted): PASS on both, and
  `webbot_check.mjs` still PASS. In a background tab the browser stops the game itself (the frame hook), so nothing is
  recorded there. The first live try (the user, the same day) failed with "rink_gens.js: 404": the rink_*.js files are
  made by tools/embed_rink.py and aren't in the repository, so the site has only the pictures; the worker now makes them
  from rink_gens.png / rink_snes.png (as a JPEG through OffscreenCanvas, else the PNG), and the browser test is run
  against a clean copy of the tracked files (git checkout-index), as the site serves them. Not done: a recording under way is lost if the tab is closed (the page asks first); a rematch begun
  while the last game converts starts its recording when the conversion ends.
  The emulator replay (2026-12-14, the user: people expect a file that plays back in the emulator looking just like the
  game; Genesis only): while a game is recorded the page keeps a save state (getState, gzip) every 1,200 frames (20 s
  real), every simulateInput call on every controller with the core's frame count (indexes 24+ are EmulatorJS's
  hotkeys, left out), the inputs held at each state, and an FNV-1a checksum of the 64 KB of work RAM every 60 frames; at
  the end replay.json.gz and k000.state.gz ... go into the recording's zip under `<name>/emu/` (about 0.3 MB for a short
  game). Probed in headless Edge: each requestAnimationFrame callback runs 0 or 1 core frames, never 2; an input sent
  when F frames have run takes effect in frame F + 1; a loaded state shows in memory a few callbacks later with no frame
  run in between, and getFrameNum isn't reset. So the replay loads a state, waits until the memory's checksum equals the
  state's, counts frames from there, puts the held inputs back and sends each logged input just before its frame;
  nobody's input reaches the game meanwhile (the bot and the keys are held off); at each checksum it compares, and if
  anything slipped it loads the next state when its frame comes. A bar: Pause, Slow, back / on a state, a slider over
  the states, End replay (a reset to the title). The recorder is told (`hold`) that what the replay shows isn't a game
  being played. Test: webbot_record.mjs records a game, replays it: every checksum equal up to the test's first write to
  memory (it shortens the clock), then 67-82 slips put right at the next states and on to the end; the zip opened again
  offers the replay. The SNES isn't captured: the browser's Snes9x doesn't give the same frames twice from one state (a
  state saved straight after loading is the one loaded byte for byte, yet three runs from it on the title screen with
  nothing pressed part after 32-46 frames; in play every checksum missed, on a 1 MB and an SA-1 ROM alike; the
  differences start in the direct page and the stack). The Genesis core repeats exactly (120 of 120 frames, three runs).
