# NHL '94 Match Viewer

Records NHL '94 games played in RetroArch and replays them from above in the browser: the Sega Genesis version
(Genesis Plus GX core) and the Super Nintendo version (Snes9x core). It also records games played in
[Port Two](#port-two), on Windows, macOS and Linux.

The replay has the game's sprites, a rotatable and zoomable rink, a follow camera, team and player stats, shot, heat,
turnover and pass maps, a goalie report, clips (video or GIF) and single-file game pages to share. A season page
totals any set of games: standings, skater and goalie stats, team stats and head-to-head records.

Written in Python and JavaScript. The viewer runs in any browser, and shared game files are single HTML pages that
open on any system, phones included. The converter is plain Python with no extra libraries. Only
recording from RetroArch is Windows-only, because it reads the game's memory out of RetroArch with a Windows call (read
only).

## Try it

The [`samples`](samples) folder has three recorded games as single-file game pages. Download one (on GitHub, open it
and use "Download raw file") and double-click it: it opens in your browser with nothing to install.

- `Genesis_Calgary_6-5_Boston_OT.html`: a Genesis game that went to overtime, recorded by the helper.
- `Genesis_Boston_6-3_St_Louis_netplay.html`: an online Genesis game with a person on each team.
- `SNES_Toronto_1-5_Pittsburgh.html`: an online SNES game, with two penalty shots.

Things to try: Play, the Map menu (shot map, heat maps, goalie report), Highlights (three stars and a highlight
reel), Game flow, and pointing at a player in the lineups for his card.

## Play against the bot

[Play NHL '94 against our scripted bot](https://nhl94dotcom.github.io/NHL94MatchViewer/play_bot/) in your browser
(Genesis). Choose your own NHL '94 ROM: it stays in your browser and is never uploaded. You're controller 1 (keyboard
or gamepad) and choose Home or Away in the game's Game Setup (Players: One - Home or One - Visitor); the bot
plays the other team. Questions: [the bot FAQ](docs/BOT_FAQ.md).

## Download

The helper is a Windows program: download `NHL94 Helper.zip` from the
[latest release](https://github.com/nhl94dotcom/NHL94MatchViewer/releases/latest), unzip it anywhere, and follow
"Read me first.txt". Nothing else to install. Windows may say "Windows protected your PC" because the program isn't
signed: "More info", then "Run anyway". It sends nothing off your computer: the stream mode ("NHL94 Helper -
Stream.bat") keeps live stats on your computer for an OBS overlay.

## Use it

- **With Python 3**: double-click `NHL94 Helper.bat` and leave its window open while you play. Games are listed at
  http://localhost:9494/helper.html. Run `python tools/embed_rink.py` once first, to make `rink_gens.js` and `rink_snes.js`. Games are
  kept in `Documents\NHL94 Viewer`, the same folder the exe uses (`python tools/nhl94_helper.py` on its own keeps them
  in the project folder, for testing).
- **Without Python**: build `dist\NHL94 Helper.exe` with `tools\build_helper.bat` (needs
  `python -m pip install pyinstaller`). It also writes `dist\NHL94 Helper.zip`, the exe with
  `tools/tester_readme.txt` as "Read me first.txt", which is what to hand to someone else.
- **On a stream**: `NHL94 Helper - Stream.bat` keeps the live stats on the streamer's computer for an OBS overlay
  (`overlay.html`); [the streaming guide](docs/STREAMING_GUIDE.md) is step by step.
- **Games already played, from video**: `python tools/make_replay.py VIDEO` matches a RetroArch recording of the
  session to the helper's recordings (Genesis or SNES) and makes a pack whose overlay follows the video in OBS, with
  the stats and events as they happened; [the replay guide](docs/REPLAY_GUIDE.md) is the streamer's side.

## Port Two

Port Two offers the game's memory to programs on the same computer, so the helper needs no reading of another
program's memory there: turn on Options > Companion apps in it, and start the helper as usual (on a Mac, double-click
`NHL94 Helper.command`, or `NHL94 Helper - Stream.command` for the OBS overlay; both need Python 3).
Close RetroArch first: while a game is loaded there, the helper doesn't look for Port Two.

- Playing alone: recorded as you play.
- Watching netplay (Watch): recorded live, from the opening faceoff even if you join during the game. Have the helper
  and Port Two both open before you choose Watch.
- Playing netplay: not while you play, since a player's game runs ahead on guessed inputs. Record a replay of the game
  (F7) and play it in the app afterwards, with the helper running.

These recordings say where they come from in their `capture.json`: `source` has the emulator, its version and the mode
(`local`, `watch` or `replay`), and `played_at` when the game was played, in UTC (missing for replays made before
December 2026, which are dated when they were watched). `unreliable` says why a recording can't be trusted: its replay
stopped matching, or netplay had to be resynced during the game. It can be watched, but counts in no season. One that
has every frame from the opening faceoff through the first game minute also gets a `match_id`, the same for every
recording of that match, live or from its replay: the season counts a match once, however often it was recorded.

How it works: [`tools/systems/chaos.py`](tools/systems/chaos.py). `python tools/systems/chaos.py` checks that a game is
found.

## Licence

MIT: see [LICENSE](LICENSE). It covers this project's own code and documents, not NHL '94 itself: the ROMs, and the
sprites, sounds and rink pictures that come from them, belong to their owners.

## Not in this repository

- Recordings (`captures/`), converted games (`matches/`) and game files (`shared/`): large, and personal to whoever played.
- ROMs, and the sprites extracted from them (`roms/`, `sprites/`): the helper copies the ROM out of the emulator and
  builds the sprites from it on each player's own computer. (The sample games carry their ROM's sprites and sounds
  inside, so they look and sound as the game does.)

## More

How NHL '94 really plays, read from the games' code and checked against recorded games (ratings, saves, checks,
penalties, faceoffs, the computer players and the bugs), two documents per system:
[Genesis](docs/GENESIS_MECHANICS.md) with its [shooting and goaltending](docs/GENESIS_SHOOTING.md), and
[SNES](docs/SNES_MECHANICS.md) with [its](docs/SNES_SHOOTING.md). The player's versions (how to read the ratings
screen, how to pick a lineup, what works on the ice): [Genesis guide](docs/GENESIS_GUIDE.md) and
[SNES guide](docs/SNES_GUIDE.md). A study of the recorded games' shooting and goaltending, up and down the screen and
home and away: [shooting study](docs/SHOOTING_STUDY.md). What the leagues' own results since 2013 show (home edge,
power plays, goalies, ratings, win probability, skill and luck): [league results](docs/LEAGUE_RESULTS.md). Shots played in the real game, headless, to map where a set
goalie can be beaten and show how each kind of goal goes in: [scoring maps](docs/SCORING_MAP.md) (with the Genesis shots, dekes and EA Specials and the SNES on pages of their own).
The expected-goals models, and how to use them in your own work: [xG models](docs/XG_MODELS.md).

`docs/PROJECT_NOTES.md` is the detailed record: how the game's memory is laid out, the ROM formats; `docs/VIEWER_NOTES.md`
how each stat is worked out and how it was checked; `docs/STUDY_NOTES.md` the studies' working notes.
