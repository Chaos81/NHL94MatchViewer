# The NHL '94 bot: questions and answers

The page: https://nhl94dotcom.github.io/NHL94MatchViewer/play_bot/

## Playing

**What is it?**
NHL '94 in your browser, Sega Genesis or SNES, with a scripted bot playing the other team. You're controller 1, Home or
Away; the bot is controller 2 on the other team.

**What do I need?**
Your own copy of the NHL '94 ROM (Genesis, or SNES: a .sfc or .smc file), and a computer with a keyboard or a gamepad. It's tested in Edge and Chrome, and any current
desktop browser should work. League ROMs with the same layout as the original work too (on the SNES the original's 1 MB layout and the 2 MB SA-1
builds; on SA-1 builds the bot plays, but it was tuned on the original game).

**Is my ROM uploaded anywhere?**
No. The page reads it from your computer and keeps it in your own browser so you don't have to choose it again next
time. Nothing is sent anywhere. No ROM is hosted on the site.

**Does it cost anything, or need an account?**
No. It's free, with no accounts, no ads and no tracking. The page is a set of plain files on GitHub Pages.

**How do I set up a game? Can I play Away?**
Choose your ROM. In the game's Game Setup, set Players to One - Home or One - Visitor to pick your side, pick the two
teams, and start the game. The bot takes the other team. (Two - Head to Head also works: you Home, the bot Away.)
On the SNES, on the Player Select screen move your star (1) under your team and press START: the bot's star (2)
goes under the other team. To change teams or the setup later, **Reset game** restarts the game, as the console's Reset button does.
**Full screen** (or a double-click on the game) shows the game on the whole screen (the mouse pointer hides after 3 seconds without moving); Esc leaves it.
**Change ROM…** switches to another ROM, Genesis or SNES, at any time: the page restarts itself straight into it
(the game in progress is lost; if the sound stays off after the switch, click the game once).

**Which game settings work?**
Penalties, line changes, period length and either goalie setting are up to you. The bot plays
overtime too. With the Goalie option on Manual the bot also plays its own goalie at a penalty shot. Penalty shots: it
shoots them (a breakaway deke) and defends them.

**The keys don't do anything.**
Click the game once. The keyboard goes to whatever was clicked last, so after a click elsewhere on the page the game
may not be listening (the page's own buttons hand the keyboard back to the game). With a gamepad, press a
button on it once so the browser sees it.

**"Couldn't load the bot", or the bot isn't playing.**
The line above the game always says what the bot is doing. "Waiting: no team for controller 2" means the game's
Players option isn't on One - Home or One - Visitor yet. "Couldn't load..." means a file didn't arrive (the page
tries each several times): check the connection and reload the page; your ROM is remembered. If the bot ever hits an
error in play it restarts itself and the line counts it ("bot errors, restarted"); tell us if you see that.

**Can I stream it?**
Yes. Capture the browser window or use Full screen. Keep the page's tab in front: browsers slow down or pause a page
in a background tab, and the game with it. The stats box under the game can be captured too.

**Are there stats?**
Yes: under the game, a live box for both teams: the game's own counts (goals and shots by period, faceoffs won and
taken, checks, passes, one-timers, breakaways, power play, penalties, attack-zone time) and a few the page counts itself:
shot attempts (wide and blocked too, but not from the shooter's own half: clears and dump-ins), slot attempts (from
within 20 feet of the net), and possession (time with the puck on a skater's stick, and in the other team's zone).
Hover over a row's name for what it counts. xG and the full Match Viewer stats aren't on the page yet. The box follows
the game while it's played and keeps the game's last numbers after it (Exit Game, the menus) until the next game starts.

**What are the controls?**
Keyboard: the arrow keys to skate, A / S / D for the Genesis A / B / C buttons, and Enter for Start. Gamepad (Xbox
layout): the d-pad, X / A / B for Genesis A / B / C, and Start. SNES: S = B (pass), D = A (shoot), A = Y, W = X,
Q / E = L / R; on a gamepad the buttons sit in the SNES's places. The Controls button rebinds anything, and your
browser remembers it.

**Can I choose how the bot plays?**
Yes. On the Genesis the Bot menu offers the current version and recent ones ("GENS Bot 114" and so on); or add `?v=`
and a version number to the page's address (for example `?v=108`; versions from 102 up). Newer versions aren't always stronger: each tries one idea.
GENS Bot 114, the default, is GENS Bot 112 that notices a person in goal: once you have taken your goalie and stopped two of its shots from close in, it plays a trick on about one attack in seven: a late swerve across the slot with the puck flipped to the far side, or a pass for a one-timer. GENS Bot 112 takes its own goalie when you come in on its net, as people do with the Goalie option on
Manual (it holds B until it has him, stands him out on the line to the puck, and goes back to a skater afterwards):
against the bot before it, it gave up about 40% fewer goals. With the Goalie option on Auto the game won't hand him over: the bot tries for under a second, then plays on as GENS Bot 110 for a while.
GENS Bot 110 is the same bot leaving its goalie to the computer. Both play the EA Special as people do (a wrist shot
from the side for the rebound, then the open near post), only when no defender is near where the rebound comes; GENS
Bot 109 is 110 without it.
GENS Bot 102, marked "floater" in the menu, plays like the default but often skates across the crease for a
backside floater: about as strong, a different style to face.
On the SNES there is one bot, "SNES Bot 9": built on GENS Bot 99 with SNES additions (2 keeps clear of the goalie,
3 now and then takes the one slapshot that scores on the SNES, 4 dekes the way people do, 5 doesn't shoot long backhands, 6 follows people's goals frame by frame, 7 takes its own goalie with X when you come in on its net (Goalie option on Manual; against SNES Bot 6 it gave up less than half the goals), 8 makes people's one-timer pass (as strong as 7 in 48 paired games, four times the one-timer shots), 9 bursts for a loose puck it is skating at and steps aside from a defender coming to check it (it loses the puck less, about as strong as 8 in 96 paired games);
its own version numbers from here on: a GENS Bot and a SNES Bot with the same number are different bots).

**How good is the SNES bot?**
It's the same bot (bot.py) reading the SNES game's memory, with its buttons mapped (shoot on A, pass on B) and every
press held long enough for the SNES to see it. In 112 games against the SNES computer it scored 1.3 goals a game more
than the computer did on the same games, and let in the same number. Since 2026-12-10 it aims its one-timers (the SNES
reads the d-pad during the swing; the Genesis aims them itself): sideways, the way the pass crosses, which added about
half a goal a game. It stops pressing while the clock is stopped, so it no longer chases the puck into the net after
a goal. SNES Bot 2 (2026-12-10) also keeps clear of the goalie, above all once he has covered the puck: its
interference calls fell from 1.2 to 0.3 a game and its penalties from 2.0 to 1.35, in 111 paired games, goals about
the same. SNES Bot 3 adds the SNES's one good slapshot, "the lane" (just to the shooter's left of the middle,
25-40 ft out, aimed that side), but only now and then and only with a strong shooter: slapshots from anywhere
else almost never score on the SNES, so it doesn't take them. On the SNES page the stats box shows the
game's own counts only (no shot attempts or possession yet).
SNES Bot 4 (2026-12-11) dekes the way people do on the SNES: it plays back the presses of one of 91 goals people
scored by deking the computer's goalie in recorded games (drift one way, snap the stick back across, shoot as the
puck crosses the body), and shoots only when it stands against the goalie as that person did; otherwise it keeps
the puck. It also keeps its aim held until a wrist shot has left (it used to let go a frame early, and the shot went
at the goalie). In 124 paired games against SNES Bot 3 it scored 0.6 goals a game more (+- 0.2) and won 65% of them
against 60%; its dekes score about one shot in seven.
SNES Bot 5 (2026-12-12) doesn't press shoot when the shot would be a backhand from more than 40 out (backhands only
work from very close on the SNES): its long backhands fell by about 60%. In 68 paired games against SNES Bot 4 it
scored the same (+0.05 goals a game, +- 0.16).
SNES Bot 6 (2026-12-12) scores the way people do. It carries a library of 137 goals people scored on the computer's
goalie after carrying the puck in, frame by frame (where the shooter and the goalie were, how fast he was moving, what
that person held on the d-pad). With the puck and room in the attacking zone it finds, every frame, the recorded
moment most like its own and presses what that person pressed; it shoots only where a person shot, and answers the
goalie as it goes instead of replaying one fixed move. Against SNES Bot 5 on swapped sides (40 pairs of games) it
scored 4.2 goals a game to 2.5 and won 53 games to 17.

**Will it mess with the menus?**
No. It only presses buttons while play is running. It lets go in menus, the pause menu, replays and between periods.

**Can I record my games and watch them back?**
Yes (since 2026-12-14). Tick **Record my games** before the opening faceoff. The page records the game as the Match
Viewer's helper records games played in RetroArch, and about half a minute after the final horn it offers three things:
**Watch** opens the whole game in the Match Viewer in a new tab (the replay on the rink, team and player stats, shot
maps, expected goals, clips of every goal); **Save game file** saves that viewer and the game as one .html file that
opens in any browser and can be sent to anyone; **Save recording** saves the raw recording as a .zip, which is what to
send if someone is going to analyse how you play. **Play a recording…** opens a saved recording again (with the ROM it
was played on loaded) or a game file. A game you leave before the end (Reset game, or back to the menus) is kept if it
had 45 seconds of play. Nothing is uploaded: the recording and the replay are made in your browser and exist only in
that tab until you save them. Keep the tab in front while you play: a browser stops a page's game in a background tab.

**Can I watch a game again in the emulator itself, just as I played it?**
On the Genesis, yes (since 2026-12-14): a recorded game's row also offers **Replay in the emulator**. The page keeps a
save state every 20 s (real) of the game and every button press on both controllers, and plays them back in the
page's own emulator, so the replay is the game exactly as it was on the screen, sound and all. A bar under the game
pauses it, slows it, and jumps back or on by 20 s; **End replay** goes back to the title screen. The recording's
.zip keeps the replay, so **Play a recording…** offers it again later, with the same ROM loaded. The page checks the
replay against the game as it goes (a checksum of the game's memory every second) and, if anything ever slipped,
puts it right at the next save state. The SNES game has no emulator replay yet: the browser's SNES emulator doesn't
play the same frames twice from one save state, so its replays would drift from the game. SNES games keep **Watch**.

## How the bot decides

**Is it AI or machine learning?**
No network and no training. It's a set of hand-written rules (a Python program), plus a library of goals people scored
in recorded games that it follows with the puck (see below). Each rule comes from studying how people play the game:
how good players score, where they shoot from, how they defend. Each version was then tested in thousands of games
played automatically.

**What does it "see"?**
Every frame (60 times a second), it reads the game's own memory: where every player and the puck are, how fast they
are moving, who has the puck, the clock and the score. That's more exact than what a person sees on the screen, and
it includes players who are off the screen. It plays only by pressing controller 2's buttons, like a person would.
It doesn't change the game in any way.

**Does it react faster than a person?**
It decides on every frame, so in principle yes. In practice it mostly plays set moves at the right moment rather
than out-reacting you.

**What does it do with the puck?**
- With the puck and room in the attacking zone it follows people's goals (GENS Bot 105, SNES Bot 6): every frame it
  finds the moment most like its own among goals people scored on the computer's goalie after carrying the puck in
  (86 on the Genesis, 137 on the SNES), presses what that person pressed, and shoots only where a person shot. On
  the Genesis that beat GENS Bot 103 by about a goal a game in 116 pairs of games (5.5 to 4.6).
- GENS Bot 108 passes for a one-timer where people's passes scored: it measures each teammate as the receiver against
  298 one-timer passes people made on the computer's goalie and passes when the ones most like it scored often. It is
  as strong as 105 (71 pairs of games) with half again as many one-timer goals.
- On a clean breakaway, it skates to a set spot and dekes the goalie (GENS Bot 109 leaves breakaways to this deke
  rather than the library: alone against the goalie the deke scored far more often).
- It passes across the slot to an open teammate for a one-timer.
- It aims its wrist shots away from the goalie when he is off the line to the net.
- Strong shooters take slapshots across from the slot, aimed at the far side.
- At faceoffs, it mashes B before the drop.
- At a penalty shot it dekes the goalie as on a breakaway; defending one with manual goalies, it keeps its goalie
  between the puck and the net.

**And on defence?**
- It chases and checks the puck carrier.
- When it's behind the play, it bursts back. It bursts for a loose puck too (since 13 December 2026: a player was outracing it).
- It takes its own goalie (Goalie option on Manual) when you come in on its net, and since 13 December 2026 also when you skate across in front close in: left to the computer's goalie, that move scored easily. The SNES bot does the same.
- It shoots at once at an open net: your goalie well out of his net and off the puck's line to it, or pulled (since 13 December 2026).
- It switches to a teammate who is between the puck and the net.

The current version doesn't sit in the slot on purpose; some earlier versions (91, 97) did.

**How strong is it?**
It's meant to play like a strong league player, using the moves people use most, not to exploit the game. Each new
version is measured against the computer, against its own earlier versions, and against how strong players play in
recorded league games. It still has weak spots: for example, a deke started a little off its spot often fails.

**It did something silly. Can I report it?**
Yes, please, with the version number and roughly what happened. That's how the current fixes were found.

## Technical details

**How does it work?**
- [EmulatorJS](https://emulatorjs.org) runs the game in the page with the Genesis Plus GX emulator (Snes9x for the
  SNES game).
- [Pyodide](https://pyodide.org) runs the bot's Python code in the page too.
- Each frame, the page copies a block of the game's memory to the bot, and the bot's choice goes back to controller
  2 as button presses.
- Everything runs on your computer. There is no server.

**Where is the code?**
- The bot: [`analysis/scoring_map/bot.py`](../analysis/scoring_map/bot.py).
- The page: [`play_bot/index.html`](../play_bot/index.html), with [`play_bot/webbot.py`](../play_bot/webbot.py)
  connecting the two.
- How each version did: `docs/STUDY_NOTES.md` and `docs/BOT_PLAN.md`.

The page always loads the current `bot.py`, so a new version is live as soon as it is published.

**Is the web bot the same as the one that was tested?**
Yes. It's the same Python file, unchanged, that plays the automatic test games.

**Can I play it in RetroArch instead?**
There is a RetroArch version (`analysis/scoring_map/bot_live.py`). It needs Python and some set-up; the web page is
the easy way.

**Licences?**
EmulatorJS is GPL-3.0, and Genesis Plus GX and Snes9x are licensed for non-commercial use, so the page stays free. NHL '94
isn't included: bring your own copy.

## Can I make the bot a little less sharp?

Yes, with the sliders under the Bot menu (the two goalie sliders start at 75% since 14 December 2026, a good opponent rather than its hardest: move them to 100% for the bot at its best; the two goalie sliders on both systems, Check choice on the Genesis only; they take effect at once and are remembered in your browser). A **CB checks** box (Genesis), unticked, stops it throwing the CB check at all. Each slider runs from 0 to 100%, and 100% is the bot at its best: **Check choice** (how often it picks the right body check for the two players' weights: a plain C check into a carrier 2 or more Weight points heavier, the CB check into anyone else; the rest of the time it throws the wrong one), **Goalie control** (how often it plays its goalie as well as it can against a carrier coming in) and **Goalie on breakaways** (the same when you are in alone). On the rest it leaves the goalie to the computer, takes him late, or stands him too deep or too far out. `?skill=cb:0.5+gk:0.7+gk_break:0.5` in the address sets them too.
