"""NHL '94 on the Sega Genesis, in RetroArch with the Genesis Plus GX core: where things are in the game's memory and
ROM, how to find that memory in the running emulator, and how to turn a recording into a match file.

Everything here was worked out on the Genesis version; CLAUDE.md has how each fact was found and checked.
The analysis that follows (shots, passes, turnovers ... in export_match.py) and the viewer are shared with other
systems, and only see the match file this module builds.
"""
import json
import math
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

from .common import DIGITS, PLAYERS, ROOT, overall
from . import process
from . import genesis_settings

NAME = "genesis"
RAM_SIZE = 0x10000  # work RAM, $FF0000-$FFFFFF
BYTE_SWAP = 1       # the emulator keeps each 16-bit word in host order: the byte at Genesis address A is at A ^ 1
ROM_GLOB = "*.bin"

FULL = 8 + 0x10000  # one full.bin snapshot
OLD_BLOCKS = [[0xB000, 0x900], [0xC400, 0x800]]  # fast.bin layout before capture.json existed
BASE, SIZE = 0xB04A, 0x80  # record 0 start, record size
PLAYERS, PUCK = 12, 14
FRAME, X, Y, Z, ROLE, FACING, ANIM, FLAGS, ROSTER, HAND = 0x06, 0x1C, 0x20, 0x24, 0x35, 0x55, 0x58, 0x62, 0x66, 0x76
SFLAGS2 = 0xC2EE            # sflags2 (its first byte): bit 4 sf2shot, a shot struck (doshot)
NOPUCK = 0x5E              # a record's no-touch timer (nopuck): frames before he may touch the puck again
OWNED, OWNER = 0x60, 0x61  # puck record: $00 while a player has it, and that player's record number
# What the game sets in a player's record when he comes on the ice (setplayer): weight (rating x 8), working Agility,
# Speed (0-30), aidef (his Defensive Awareness as a reaction time, 7-15 frames), Shot Power, Shot Accuracy. The
# expected-goals model needs the shooter's accuracy and the goalie's reach and movement.
WORK = (0x67, 0x68, 0x69, 0x6B, 0x6C, 0x6D)
HOME_TEAM, AWAY_TEAM = 0xC6F6, 0xCA5A
# Each team's stat block ($364 bytes, cleared before a game). Team words, then byte arrays by roster index.
STAT_BLOCKS = (0xC6CE, 0xCA32)  # Home, Away
# shots, goals, faceoffs won, checks, passes tried, passes made, attack-zone seconds,
# breakaways tried, breakaway goals, one-timers tried, one-timer goals, penalty shots tried, penalty-shot goals,
# power-play goals, power plays, penalties, penalty minutes, shorthanded goals. The power-play, penalty and
# shorthanded offsets come from the user's old save-state parser (reference/genesis_savestate_stats.txt), which also confirms the rest.
TEAM_STATS = (0x00, 0x0C, 0x0E, 0x10, 0x12, 0x14, 0x0A, 0x358, 0x35A, 0x35C, 0x35E, 0x360, 0x362, 0x02, 0x04, 0x06, 0x08, 0x356)
GOALS, ASSISTS, SHOTS, CHECKS_OR_PIM, HITS_TAKEN = 0xB4, 0xCE, 0xE8, 0x102, 0x11C  # one byte per roster index
ICE_TIME, ENERGY = 0x136, 0x32  # one word per roster index: game seconds played; energy 0-16 in the high byte
PENALTY = 0x66  # one word per roster index: $FFxx = not penalized; else high byte $20 = called, play still on
                # (delayed), $00 = serving; low byte = seconds left to serve
DELAYED = 0x26  # stat-block byte: $FF while this team has a delayed penalty coming (the other side has fouled)
PENALTY_LIST, RULES = 0xC5DC, 0x18E0C  # work RAM penalty summary; ROM table of rule messages (penalty names)
PIM_CODE = 0x12302  # the game adds penalty minutes here; smozROM's checks hack replaces it with two NOPs
PAD1 = 0xBEEF  # controller 1, held buttons: $80 Start, $40 A, $20 C, $10 B, $08 Right, $04 Left, $02 Down, $01 Up
PAD2 = 0xBEF1  # controller 2, the same (lj2 in the disassembly; in netplay the other player's)
CONT_TEAMS = (0xC328, 0xC32A)  # cont1team, cont2team: the team each controller plays for, 0 none, 1 Home, 2 Away
SCORE_SUM_BYTES, SCORE_SUM = 0xC472, 0xC474  # the game's scoring summary: a byte count, then 6 bytes per goal
TEAM_TABLE = 0x30E
RINK_LOGO_TABLE_POINTER = 0xFEA5A  # holds the address of a table of one logo address per team
DEFAULT_ROM = Path.home() / "RetroArch-1.17-Win64/ROMs/Genesis/nhl94.bin"

# The animation words (record +$58) the analysis needs, by name. The game's own names for every animation are in
# the Genesis disassembly (src/frames94.asm; listed in CLAUDE.md): shotf/shotb, passf/passb, sweepchk, hook, burst,
# fallfwd/fallback, gdive, gswing.
ACTIONS = {
    "shoot": {"07fc", "092e"},        # C with the puck (two animations, rules the same)
    "forehand": {"07fc"},             # of those, the forehand (shotf; $092E is shotb, the backhand)
    "pass": {"0718", "078a"},         # B with the puck
    "goalie_pass": {"0366"},          # B as the goalie with the puck
    "poke": {"0b24"},                 # B without the puck, near the carrier
    "hook": {"1122"},                 # A without the puck
    "lunge": {"0c5e"},                # C without the puck: speed burst / body-check lunge
    "down": {"0dd8", "0d26"},         # knocked down
    "dive": {"02f4"},                 # A as the goalie
    "goalie_save": {"148e"},          # a save attempt (also C while controlling the goalie)
    "injury": {"1af4", "145c"},       # injury1 and injuryfall: a player hurt (Jagr in 2026-10-16_1314_BOS-PIT, $1AF4)
}


# What the goalie did to stop a shot (his first save move after the release), and how a check was thrown and what it
# did to the player hit: the game's own animation names (CLAUDE.md), grouped.
SAVE_MOVES = {"0146": "glove", "0178": "glove", "01aa": "glove", "01ec": "stick", "021e": "stick", "14f2": "stick",
              "1544": "stick", "0250": "pad stack", "02a2": "pad stack", "148e": "high", "14c0": "high", "02f4": "dive",
              "1596": "slam", "1684": "slam"}
CHECK_MOVES = {"0b96": "shoulder", "0bc8": "shoulder", "0bfa": "hip", "0c2c": "hip", "1ac2": "cross-check"}
HIT_OUTCOMES = {"0dd8": "knocked down", "0d26": "knocked down", "136a": "upended", "1776": "into the boards",
                "17e8": "into the boards", "185a": "into the boards", "18cc": "into the boards", "193e": "into the bench",
                "1a00": "into the bench"}


def controller_teams(cap):
    """The team each controller plays for at the end of the recording: (controller 1, controller 2), 0 Home, 1 Away,
    -1 none (the game's cont1team / cont2team). In capture6_netplay_bos_stl: Boston's and St. Louis's."""
    last = cap.count - 1
    return tuple(cap.word(last, a) - 1 if cap.word(last, a) in (1, 2) else -1 for a in CONT_TEAMS)


def scoring_summary(cap):
    """The game's own list of goals at the end of the recording: [{period, secs (into the period), team, strength,
    scorer, assists}] with roster indices; strength as the SNES's: SH2, SHG, EV, PPG, PP2. Big-endian here. All 9
    goals of capture6_netplay_bos_stl match find_goals."""
    last, out = cap.count - 1, []
    count = cap.word(last, SCORE_SUM_BYTES)
    if not 0 < count <= 240 or count % 6:
        return out
    raw = bytes(cap.byte(last, SCORE_SUM + j) for j in range(count))
    for g in range(0, count, 6):
        e = raw[g:g + 6]
        when = (e[0] << 8) | e[1]
        out.append({"period": when >> 14, "secs": when & 0x3FFF, "team": e[2] >> 7,
                    "strength": {0: "SH2", 1: "SHG", 2: "EV", 3: "PPG", 4: "PP2"}.get(e[2] & 0x7F, "?"),
                    "scorer": e[3], "assists": [a for a in e[4:6] if a != 0xFF]})
    return out


def fixed(data, pos):
    """A 16.16 position in host order (the integer word first), rounded to a tenth."""
    whole, frac = struct.unpack_from("<hH", data, pos)
    return round(whole + frac / 65536, 1)


# ----------------------------------------------------------------------------------------- the running emulator
def is_nhl94(raw, rom):
    """Whether the cartridge at `rom` (raw(address, size): the emulator's memory, each pair of bytes swapped) is NHL '94:
    its table of team addresses at $30E, 28 or more of them, all within a cartridge. Not its title or serial number, which
    league ROMs change. (2026-12-19, of 626 Genesis ROMs: every NHL '94 one, edited ones with 28, 30 and 64 teams among
    them, has the table; no other game has even its first entry, NHL '95 included.)"""
    data = raw(rom + TEAM_TABLE, 4 * 28)
    if not data:
        return False
    words = struct.unpack("<56H", data)
    return all(0x200 <= (high << 16 | low) < 0x400000 and not low & 1 for high, low in zip(words[::2], words[1::2]))


class Emulator(process.Attached):
    """NHL '94 (or any Genesis game) loaded in Genesis Plus GX: its work RAM and its cartridge, read-only.

    Found by scanning the core's writable data for the 68000 memory map: 32 consecutive 40-byte entries ($E0-$FF)
    sharing one base pointer (work RAM), confirmed by the cartridge header ("ESAG", byte-swapped "SEGA") behind
    entry 0. Host memory keeps each 16-bit word in native order, so a single byte at Genesis address A is at offset
    A XOR 1, and a little-endian word read gives the Genesis value."""
    system = NAME
    module_prefix = "genesis_plus_gx"

    def find(self, start, end):
        for base, data in self.writable_regions(start, end):
            for i in range(0xE0 * 40, len(data) - 40 * 32 + 1, 8):
                p = struct.unpack_from("<Q", data, i)[0]
                if not start <= p < end:
                    continue
                if all(struct.unpack_from("<Q", data, i + 40 * k)[0] == p for k in range(1, 32)):
                    rom = struct.unpack_from("<Q", data, i - 0xE0 * 40)[0]
                    if self.raw(rom + 0x100, 4) == b"ESAG":
                        return p, rom
        return None

    def title(self):
        """What tells one cartridge from another: its header and team table."""
        return self.raw(self.rom + 0x100, 0x300)

    def same_game(self):
        """Whether the cartridge is still the one that was attached to (another can be loaded into the same core)."""
        return getattr(self, "attached_title", None) in (None, self.title())

    def byte(self, offset):
        data = self.read(offset ^ 1, 1)
        return data[0] if data else None

    def rom_fingerprint(self):
        """CRC-32 of the cartridge's first and second megabytes as the ROM file has them (the emulator keeps each
        pair of bytes swapped), as the recorder stores it so the converter can find the ROM file."""
        out = []
        for part in range(2):
            data = self.raw(self.rom + part * 0x100000, 0x100000)
            if data is None:
                return None
            swapped = bytearray(len(data))
            swapped[0::2], swapped[1::2] = data[1::2], data[0::2]
            out.append(f"{zlib.crc32(bytes(swapped)):08x}")
        return out

    def dump_rom(self):
        """Copy the cartridge out of the emulator into roms/<fingerprint>.bin (once per ROM): (path, fingerprint),
        path None if it could not be copied."""
        fp = self.rom_fingerprint()
        if not fp:
            return None, None
        path = ROOT / "roms" / f"{fp[0]}_{fp[1]}.bin"
        if not path.exists():
            header = self.raw(self.rom + 0x1A0, 8)
            if not header:
                return None, fp
            swapped = bytes(header[i ^ 1] for i in range(8))
            start, end = struct.unpack(">II", swapped)
            size = min(max(end + 1, 0x100000), 0x400000)
            data = self.raw(self.rom, size)
            if not data:
                return None, fp
            rom = bytearray(size)
            rom[0::2], rom[1::2] = data[1::2], data[0::2]
            if zlib.crc32(bytes(rom[:0x100000])) != int(fp[0], 16):
                return None, fp
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(bytes(rom))
        return path, fp


def attach(name="retroarch.exe"):
    """The running emulator with NHL '94 loaded, or None. Another game's emulator is kept aside and only its title read
    from then on: finding it again every 2 s would mean searching the whole core each time."""
    global other_game
    if other_game:
        if other_game.title() and other_game.same_game() and other_game.attached_by == name:
            return None
        other_game.close()
        other_game = None
    emu = Emulator.attach(name)
    if not emu:
        return None
    emu.attached_title, emu.attached_by = emu.title(), name
    if is_nhl94(emu.raw, emu.rom):
        return emu
    other_game = emu
    return None


other_game = None       # an emulator with a Genesis game that isn't NHL '94


# ------------------------------------------------------------------------------------------- what the helper reads
# What each sample keeps: the objects, the stats (as tools/nhl94_record.ps1 does), and since 2026-10-17 the game-mode
# and penalty-shot flags ($C2EA-$C3E8: gmode, BA_PS_flags $C2F2 ...; $D406-$D454: the penalty shot's shooter, goalie
# and clock), so a penalty shot that ends at once can be traced when it happens again.
BLOCKS = [(0xB000, 0x1000), (0xC400, 0xA00), (0xC2E0, 0x110), (0xD400, 0x60)]
SCREEN = 0xFFF7          # 0 = the game itself; 15 menus; 80 pause menu; 100 instant replay
MENUS = (1, 15)
PERIOD, CLOCK = 0xC466, 0xC468
HOME_SCORE, AWAY_SCORE = 0xC6DA, 0xCA3E
HOME_TEAM_ID, AWAY_TEAM_ID = 0xC6F7, 0xCA5B
# The game's Shootout mode (ram94.asm): BA_Team (0 home, 1 visitors), the shooter's roster index BA_Skater_Offset;
# homeshootgoals / awayshootgoals, shootoutround, the shooter lists (6 words: five shooters, then the goalie; homeshootnum
# between them); NOSE4Web's season-shootout flag.
BA_TEAM, BA_SHOOTER = 0xD404, 0xD40A
SO_GOALS, SO_ROUND, SO_LISTS, SO_TEAM, SO_FLAG = 0xD574, 0xD578, (0xD57A, 0xD588), 0xD594, 0xF082


class View:
    """What the game is doing, from one read of the blocks we record plus the screen byte."""

    def __init__(self, emu):
        self.blocks = [emu.read(start, length) for start, length in BLOCKS]
        screen = emu.read(SCREEN ^ 1, 1)
        if any(b is None for b in self.blocks) or screen is None:
            raise ConnectionError("the emulator went away")
        self.screen = screen[0]
        a, c = self.blocks[:2]
        word = lambda block, offset: struct.unpack_from("<H", block, offset)[0]
        self.period, self.clock = word(c, PERIOD - 0xC400), word(c, CLOCK - 0xC400)
        self.score = (word(c, HOME_SCORE - 0xC400), word(c, AWAY_SCORE - 0xC400))
        self.teams = (c[(HOME_TEAM_ID ^ 1) - 0xC400], c[(AWAY_TEAM_ID ^ 1) - 0xC400])
        rosters = [a[((BASE + SIZE * k + ROSTER) ^ 1) - 0xB000] for k in range(12)]
        self.on_ice = any(r != 0xFF for r in rosters[:6]) and any(r != 0xFF for r in rosters[6:])
        self.in_menus = self.screen in MENUS
        self.in_game = self.screen == 0  # play, whistles, intermissions (not the pause menu or a replay)
        # NOSE4Web's season shootout (a tied regular-season game, 2026-11-13): its flag $FFF082 set with gsp 3; it runs
        # the game's own Shootout mode, whose goals also go to the score (put back with the winners' goal at the end,
        # when gsp goes to 4). Read here, not recorded: the turn under way (round, team 0 / 1, shooter's roster index,
        # the other team's goalie) and the shootout's own score (homeshootgoals / awayshootgoals).
        flag = emu.read(SO_FLAG ^ 1, 1)
        self.shootout = bool(flag and flag[0]) and self.period == 3
        self.shootout_turn = None
        if self.shootout:
            d = self.blocks[3]
            so = emu.read(SO_GOALS, 0x24) or bytes(0x24)
            sw = lambda a: struct.unpack_from("<H", so, a - SO_GOALS)[0]
            # The turn by shootoutteam, which CountShootoutGoals flips (and the round moves on) as an attempt ends;
            # BA_Team and the shooter follow when NextShooter sets the next one up (until then the last turn's).
            team = sw(SO_TEAM) & 1
            goalie = sw((SO_LISTS[1 - team]) + 10)          # each list ends with the team's goalie (InitShooters)
            shooter = word(d, BA_SHOOTER - 0xD400) & 0xFF if word(d, BA_TEAM - 0xD400) & 1 == team else None
            self.score = (sw(SO_GOALS), sw(SO_GOALS + 2))
            self.shootout_turn = (sw(SO_ROUND), team, shooter, goalie if goalie < 0x80 else None)
        if self.period >= 4:      # past overtime (after a shootout the clock stands at overtime's start): over
            self.clock = 0

    @property
    def live(self):
        return self.in_game and self.on_ice and not self.shootout

    def describe(self):
        return f"P{min(self.period, 2) + 1} {self.clock // 60}:{self.clock % 60:02d}, {self.score[0]}-{self.score[1]}"


# ------------------------------------------------------------------------------------------------------ the ROM
def colour(word):
    """Genesis colour word (0000BBB0GGG0RRR0) -> #rrggbb."""
    r, g, b = (((word >> shift) & 0xE) * 255 // 14 for shift in (0, 4, 8))
    return f"#{r:02x}{g:02x}{b:02x}"


def find_rom(capture):
    """The ROM a capture was played on, by the fingerprint the recorder stored, looked for beside the default ROM."""
    layout = capture / "capture.json"
    stored = json.loads(layout.read_text()).get("rom_crc32") if layout.exists() else None
    if not stored:
        return DEFAULT_ROM, "assumed; this capture does not say which ROM was played"
    first, second = (int(part, 16) for part in stored)
    # The helper copies the ROM out of the emulator into roms/ (named by its fingerprint); then RetroArch's ROM folder.
    candidates = sorted((ROOT / "roms").glob("*.bin")) + (sorted(DEFAULT_ROM.parent.glob(ROM_GLOB)) if DEFAULT_ROM.parent.exists() else [])
    for path in candidates:
        data = path.read_bytes()
        # The recorder fingerprints the first megabyte and the second; a one-megabyte ROM has no second.
        if zlib.crc32(data[:0x100000]) == first and (len(data) <= 0x100000 or zlib.crc32(data[0x100000:0x200000]) == second):
            return path, "matched to the recording"
    return DEFAULT_ROM, f"assumed; no ROM in {DEFAULT_ROM.parent} matches the one that was recorded"


def team_count(rom):
    """28 for the original game, 30 for the 30-team hack, 64 for NHL 94: EVO (as the NOSE editor tells them apart)."""
    if rom[0x120:0x12B] == b"NHL 94: EVO":
        return 64
    code = re.match(r"GM T-50656( -|-F)([03])", rom[0x180:0x18E].decode("latin-1"))
    return 30 if code and code.group(2) == "3" else 28



def rink_logo(rom, team):
    """A team's centre-ice logo: 6 x 4 tiles of colour indices into its home palette, as one hex digit per pixel."""
    block = struct.unpack_from(">I", rom, struct.unpack_from(">I", rom, RINK_LOGO_TABLE_POINTER)[0] + 4 * team)[0]
    tiles = block + 10
    if not 0 < block and tiles + 24 * 32 <= len(rom):
        return None
    rows = [[0] * 48 for _ in range(32)]
    for t in range(24):
        for y in range(8):
            for x in range(4):
                v = rom[tiles + 32 * t + y * 4 + x]
                rows[(t // 6) * 8 + y][(t % 6) * 8 + 2 * x] = v >> 4
                rows[(t // 6) * 8 + y][(t % 6) * 8 + 2 * x + 1] = v & 15
    return {"w": 48, "h": 32, "p": "".join(f"{v:x}" for row in rows for v in row)}


def misconduct_rule(rom_bytes):
    """NOSE4Web's fight limit line (dd1b331, 2026-12-07): the limit logs code $14 (PenNoText, which the game itself
    never logs) as "Game Misconduct", 10 minutes. DisplayPenaltyEntry's movea.l #Penaltylist at $9370 becomes a jsr
    to cmpi.w #$14,d0 / beq ... / lea record(pc); the record is in the rule format (byte, minutes, length, name).
    {0x14: rule} on such a ROM, else {}."""
    if rom_bytes[0x9370:0x9372] != b"\x4e\xb9":
        return {}
    hook = struct.unpack_from(">I", rom_bytes, 0x9372)[0]
    if rom_bytes[hook:hook + 4] != bytes.fromhex("0c400014"):
        return {}
    lea = next((a for a in range(hook, hook + 0x20, 2) if rom_bytes[a:a + 2] == b"\x47\xfa"), None)
    if lea is None:
        return {}
    at = lea + 2 + struct.unpack_from(">h", rom_bytes, lea + 2)[0]
    length = struct.unpack_from(">H", rom_bytes, at + 2)[0]
    if not 2 < length < 30:
        return {}
    minutes = rom_bytes[at + 1]
    return {0x14: {"name": rom_bytes[at + 4:at + 2 + length].decode("latin-1").rstrip("\x00"), "min": minutes if minutes <= 10 else 0}}


def read_teams(rom_path):
    """Team names, rosters, palettes and logos from the ROM. Roster order matches the index in each player record."""
    rom = rom_path.read_bytes()
    # League ROMs can rate players 0-15 instead of 0-6; the game's overall formula for those is not known, so their
    # overall is the NOSE editor's estimate (a plain average on the same 25-99 scale).
    wide = genesis_settings.rom_settings(rom).get("ratingScale") == "0-15"
    rate = (lambda attrs, goalie: round(25 + sum(attrs[1:]) / (len(attrs) - 1) / 15 * 74)) if wide else overall
    teams = []
    for k in range(team_count(rom)):
        team = struct.unpack_from(">I", rom, TEAM_TABLE + 4 * k)[0]
        players_off, _, names_off = struct.unpack_from(">3H", rom, team)
        # The first players on a roster are its goalies, up to the last of four goalie values that is not zero.
        nibbles = [n for byte in rom[team + 0x50:team + 0x52] for n in (byte >> 4, byte & 15)]
        goalies = max((i + 1 for i, n in enumerate(nibbles) if n), default=0)
        players, off = [], team + players_off
        while True:
            length = struct.unpack_from(">H", rom, off)[0]
            if not 2 < length <= 40:
                break
            name = rom[off + 2:off + length].decode("latin-1").rstrip("\x00")
            # After the name: the jersey number as decimal digits, then fourteen ratings of 0-15, two to a byte.
            attrs = [n for byte in rom[off + length + 1:off + length + 8] for n in (byte >> 4, byte & 15)]
            goalie = len(players) < goalies
            players.append({"name": name, "num": int(f"{rom[off + length]:02x}"), "a": attrs, "g": goalie, "ovr": rate(attrs, goalie)})
            off += length + 8
        length = struct.unpack_from(">H", rom, team + names_off)[0]
        # Two 16-colour palettes per team, as the game loads them: +$0C when playing at home, +$2C when away.
        palettes = [[colour(struct.unpack_from(">H", rom, team + start + 2 * i)[0]) for i in range(16)] for start in (0x0C, 0x2C)]
        try:
            logo = rink_logo(rom, k)
        except (struct.error, IndexError):
            logo = None  # a ROM that keeps its logos somewhere this does not know
        teams.append({"name": rom[team + names_off + 2:team + names_off + length].decode("latin-1").rstrip("\x00"), "players": players,
                      "palettes": palettes, "logo": logo, "abbr": team_abbr(rom, team + names_off + length)})
    return teams


def team_abbr(rom, at):
    """The team's abbreviation (BOS, STL): the second of its length-prefixed name strings (city, abbreviation,
    nickname, arena), starting at `at`. Empty if it does not look like one."""
    length = struct.unpack_from(">H", rom, at)[0]
    return rom[at + 2:at + length].decode("latin-1").rstrip("\x00") if 2 < length < 12 else ""


def animation_table(rom):
    """The game's animation scripts, which the player record's animation word (+$58) is an offset into. Each starts
    with 8 word offsets (from the script's start), one per direction faced, to a list of (frame, duration) word pairs
    ended by a negative duration. The table is found by the standing animation ($050C): frames 1, 6, 11 ... 36, one
    pair per direction, so its offsets read 18, 22 ... 46. Returns {word as 4 hex digits: 8 lists of frames}, used by
    the viewer to redraw a player facing another way when the view is turned; {} if the table is not there."""
    word = lambda a: struct.unpack_from(">H", rom, a)[0]
    base = next((b for b in range(0, len(rom) - 0x2000, 2)
                 if all(word(b + 0x50C + 2 * e) == 18 + 4 * e for e in range(8)) and word(b + 0x50C + 18) == 1), None)
    if base is None:
        return {}

    def script(v):
        offsets = [word(base + v + 2 * e) for e in range(8)]
        if min(offsets) != 18 or max(offsets) > 0x600 or any(o % 2 for o in offsets):
            return None
        dirs = []
        for o in offsets:
            at, frames = base + v + o, []
            while True:
                frame, duration = word(at), struct.unpack_from(">h", rom, at + 2)[0]
                if not 0 < frame < 900 or len(frames) >= 64:
                    return None
                frames.append(frame)
                at += 4
                if duration < 0:
                    break
            dirs.append(frames)
        return dirs

    return {f"{v:04x}": dirs for v in range(2, 0x2000, 2) if (dirs := script(v))}


def build_sprites(rom):
    """This ROM's sprite library (sprites/<crc32>.js), built the first time it is seen."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import extract_sprites
    if not extract_sprites.library_path(rom).exists():
        extract_sprites.build(rom)


# ------------------------------------------------------------------------------------ a recording -> a match file
# Shot aiming (the shot code at ROM $C3B6): the direction the stick was held, 0 up, 1 up-right, 2 right ... 7 up-left,
# 8 none, in screen terms (the same whichever end is attacked: checked against the controller at every person's shot
# in four games), indexes AIM_TABLE (ROM $C542): the point across the net (posts at +/-16) and a height row (12 high, 6
# middle, 0 along the ice) the shot is sent at, before the game's random scatter.
AIM_DIR = 0xBEDC
AIM_TABLE = [(0, 12), (16, 12), (16, 6), (16, 0), (0, 0), (-16, 0), (-16, 6), (-16, 12), (0, 6)]
FACEOFF_SPOT = 0xBF94  # fox, foy (ram94.asm): the next faceoff's spot, set at the whistle
FRAME_COUNTER = 0xB03E  # work RAM word counting frames (up 1-3 between reads in 95% of capture6's samples)
ROLLBACK_FRAMES = 30    # how far back a rollback can take it
COUNTERS = (0x00, 0x0C, 0x0E, 0x10, 0x12, 0x14)  # team shots, goals, faceoffs, checks, passes tried, made: only go up


HOT_COLD = 0x1A2  # in each team block: 16 bytes per roster place, rolled at the start of each game


def add_hot_cold(cap, match, settings):
    """Each player's hot / cold bonus as play uses it (docs/GENESIS_MECHANICS.md 2.2), into his roster entry: "hc", one
    value added to all his ratings (the original code reads only the first of his 16 bytes), or "hcr", a value per
    rating in roster order (ROMs whose bonuses were fixed to match Edit Lines), on the 0-30 working scale (the byte / 3,
    rounded toward 0). Nothing for ROMs with the bonuses turned off."""
    mode = settings.get("bonusesOnIce", "one value per player")
    if mode == "none" or not match.get("rosters"):
        return
    i = cap.count // 2  # the table is constant all game
    signed = lambda v: v - 256 if v > 127 else v
    for team, block in enumerate(STAT_BLOCKS):
        for place, player in enumerate(match["rosters"][team]):
            raw = [signed(cap.byte(i, block + HOT_COLD + 16 * place + n)) for n in range(16)]
            if mode == "per rating":
                # byte n holds the bonus of the rating the game numbers n (3 Agility ... 15 Aggression; 9, the
                # handedness / fighting value, is not a rating): roster index n - 2
                player["hcr"] = [int(raw[a + 2] / 3) if 1 <= a <= 13 and a != 7 else 0 for a in range(14)]
            else:
                player["hc"] = int(raw[0] / 3)


def tonight(emu, mode="one value per player"):
    """Live, for the helper's "Tonight's rolls": each team's line 1 (RAM line 0 of its block's lines, tmlines +$16A:
    goalie, LD, RD, LW, C, RW, extra attacker, 1-based roster places; it is the line on the ice with line changes off)
    and those players' hot / cold as add_hot_cold reads it: one value on the 0-30 working scale, or per rating
    ("per rating" ROMs). [{"line": [7 places], "hot": {place: value}}, home then away]."""
    signed = lambda v: v - 256 if v > 127 else v
    span = HOT_COLD - 0x16A + 26 * 16
    out = []
    for block in STAT_BLOCKS:
        start = block + 0x16A
        data = emu.read(start, span)
        if data is None:
            return None
        b = lambda a: data[(a ^ 1) - start]
        line = [b(start + k) for k in range(7)]
        hot = {}
        for place in line:
            if 1 <= place <= 26:
                raw = [signed(b(block + HOT_COLD + 16 * (place - 1) + n)) for n in range(16)]
                hot[place] = ([int(raw[a + 2] / 3) if 1 <= a <= 13 and a != 7 else 0 for a in range(14)]
                              if mode == "per rating" else int(raw[0] / 3))
        out.append({"line": line, "hot": hot})
    return out


class MatchReader:
    """read_match in pieces: feed() reads samples as a recording grows (the live broadcast gives it the new ones only),
    result() makes the match file's contents from what has been read so far (copies: the reader goes on)."""

    def __init__(self, cap):
        self.has_pad = cap.offset(PAD1) is not None

        self.match = {"version": 21, "name": None, "positions": ["G", "LD", "RD", "LW", "C", "RW"],
                 "t": [], "clock": [], "period": [], "score": [], "shots": [], "puck": [], "puckV": [], "lights": [], "pos": [], "ctrl": [], "owner": []}
        if self.has_pad:
            self.match["pad"], self.match["pad2"] = [], []
        self.facing, self.roster, self.anim, self.role, self.frame, self.mirror, self.puck_frame = [], [], [], [], [], [], []
        self.match["posts"] = []  # frames where the puck came off a goal post
        self.match["nets"] = []  # [frame, top net x, y, bottom net x, y] whenever either net moves
        self.match["aim"] = []  # [frame, aim direction 0-8] whenever it changes (AIM_DIR)
        self.match["fast"] = []  # [frame, record, speed / 100]: a person's skater moving fast with deceleration off (3.4)
        self.match["locked"] = []  # [frame, mask of records locked in an animation (pflags bit 5, pfalock)] whenever it
                                   # changes: a goalie's save move holds him until it runs out (tools/xg.py lock)
        self.match["work"] = []  # [frame, record, weight, Agility, Speed, aidef, Shot Power, Shot Accuracy] whenever they change (WORK)
        # The game's faceoff spot (fox / foy, FACEOFF_SPOT): [frame, x, y] whenever it changes. Stop4Pen sets it at the
        # whistle (docs/FACEOFF_PLACEMENT.md); find_faceoffs takes the drop's position from it (the puck's first sample
        # after a stoppage can already be past it).
        self.match["foSpot"] = []
        # Stick steals (2026-11-14, from NOSE4Web's giveaways build and the converter paired: puckstick's steal knocks the
        # puck loose and sets both the carrier's and the stealer's no-touch timer (nopuck, +$5E) to $14 + Stk / 2 or
        # more): [frame, stealer's record] when the carrier loses the puck and an opposing skater's timer has just jumped
        # to $14 or more. find_turnovers credits him a takeaway.
        self.match["steals"] = []
        # Shots struck (2026-11-14): the samples where sflags2's sf2shot (bit 4 of $FFC2EE, set by doshot as the puck
        # leaves the stick) comes on. A puck knocked off a carrier winding up flies like a shot but never sets it.
        self.match["shotFlag"] = []
        self.prev_shotflag = 0
        self.prev_nopuck, self.prev_carrier = None, -1
        self.last_work = [None] * PLAYERS
        self.aim_ok = getattr(cap, "offset", lambda a: 0)(AIM_DIR) is not None  # recorded (not in captures before $BEDC was kept)
        # Stat snapshots: whenever a counted stat changes, and once a second for ice time and energy.
        self.stats = {"f": [], "home": [], "away": []}
        self.last_counts, self.last_stat_ms = None, -10_000
        self.penalties = []
        self.delayed, self.open_delayed = [], [None, None]
        self.last_post = -10_000
        self.team_ids = Counter()
        self.game_teams = None  # the teams of the first sample with players on the ice (see _sample)
        self.previous = None
        self.frames, self.next = [], 0
        self.counter_cache = {}
        self.rom_cache = None

    def feed(self, cap, final=True):
        """Read the samples not read yet. Netplay's rollback runs the game a few frames ahead and rewinds: a read made
        while it was ahead shows everyone a few frames on and the next one back (21 times in capture6_netplay_bos_stl;
        the SNES games far more, see snes.read_match). The frame counter going back, or showing the same frame again,
        within half a second says that sample was ahead of time: it is left out. So a sample is read only once the half
        second after it is in (all of them when `final`)."""
        n = cap.count
        self.frames += [cap.word(i, FRAME_COUNTER) for i in range(len(self.frames), n)]
        frames, limit = self.frames, n
        if not final:
            while limit > self.next and cap.ms(n - 1) - cap.ms(limit - 1) <= 500:
                limit -= 1
        # A desync (2026-11-10_2257_LA-QUE, heavy lag): the game here ran apart from the other player's, and netplay
        # loaded their state over it: the puck and players jump, and the game's own counts (shots, goals, checks,
        # passes) change at once, some of them down, which in play they never do. Six times there, the longest 17 s
        # (real) before it; one had a QUE goal the real game never had. Everything before the load whose counts are
        # above the loaded state's was not the real game: on the final reading it is left out (the time it covered
        # kept, as for the rollback samples). Read live, only the half second before is (the samples are read once the
        # half second after them is in).
        diverged = set()
        if final:
            for j in range(self.next + 1, limit):
                if not self._resync(cap, j):
                    continue
                period, teams, counts = self._counters(cap, j)
                i = j - 1
                while i >= self.next and self._counters(cap, i)[:2] == (period, teams)                         and any(x > y for x, y in zip(self._counters(cap, i)[2], counts)):
                    diverged.add(i)
                    i -= 1
        for i in range(self.next, limit):
            if i in diverged:
                continue
            if any((frames[i] - frames[j]) & 0xFFFF <= ROLLBACK_FRAMES
                   for j in range(i + 1, min(n, i + 32)) if cap.ms(j) - cap.ms(i) <= 500):
                continue
            if not final and any(self._resync(cap, j) and any(x > y for x, y in zip(self._counters(cap, i)[2], self._counters(cap, j)[2]))
                                 for j in range(i + 1, min(n, i + 40)) if cap.ms(j) - cap.ms(i) <= 500):
                continue
            self._sample(cap, i)
        self.next = limit

    def _counters(self, cap, i):
        """The period, the teams and the team counts that only go up in a game (shots, goals, faceoffs, checks, passes
        tried and made, both teams)."""
        if i not in self.counter_cache:
            self.counter_cache[i] = (cap.word(i, 0xC466), (cap.word(i, HOME_TEAM), cap.word(i, AWAY_TEAM)),
                                     tuple(cap.word(i, b + o) for b in STAT_BLOCKS for o in COUNTERS))
        return self.counter_cache[i]

    def _resync(self, cap, j):
        """Sample j (in play) has a count below the sample before's, in the same period of the same game."""
        if j < 1 or cap.word(j, 0xFFF7) & 0xFF or cap.word(j - 1, 0xFFF7) & 0xFF:
            return False
        a, b = self._counters(cap, j - 1), self._counters(cap, j)
        return a[:2] == b[:2] and any(b[2]) and any(x > y for x, y in zip(a[2], b[2]))

    def _sample(self, cap, i):
        # Between periods the Genesis sometimes shows highlights of another game (2026-10-21, the user: a WSH-FLA game at
        # 5-4 in the third period appeared in a BOS-NYI intermission): samples whose teams are not this game's are left out.
        teams = (cap.word(i, HOME_TEAM) & 0xFF, cap.word(i, AWAY_TEAM) & 0xFF)
        if self.game_teams is None:
            if any(cap.byte(i, BASE + SIZE * k + ROSTER) != 0xFF for k in range(PLAYERS)):
                self.game_teams = teams
        elif teams != self.game_teams:
            return
        # Identical consecutive samples (a paused game, or two reads of one frame) are stored once.
        key = (cap.raw(i, BASE, SIZE * 16), cap.raw(i, 0xC466, 4), (cap.byte(i, PAD1), cap.byte(i, PAD2)) if self.has_pad else 0)
        if key == self.previous:
            return
        self.previous = key
        self.team_ids[(cap.word(i, HOME_TEAM) & 0xFF, cap.word(i, AWAY_TEAM) & 0xFF)] += 1
        self.match["t"].append(cap.ms(i))
        self.match["period"].append(cap.word(i, 0xC466))
        self.match["clock"].append(cap.word(i, 0xC468))
        self.match["score"] += [cap.word(i, 0xC6DA), cap.word(i, 0xCA3E)]
        self.match["shots"] += [cap.word(i, 0xC6CE), cap.word(i, 0xCA32)]
        puck = BASE + SIZE * PUCK
        self.match["puck"] += [cap.fixed(i, puck + X), cap.fixed(i, puck + Y), cap.fixed(i, puck + Z)]
        # The puck's picture (frames 395-404 of the sprite table; 395 and 399 on the ice, the rest tumbling in the air).
        # Its height reads -256 while the game hides it, at stoppages before the faceoff.
        self.puck_frame.append(f"{cap.word(i, puck + FRAME) & 0xFFF:03x}")
        # Its speed words (+$28 X, +$2A Y, signed, same directions as the position), in hundreds: wrist shots peak at
        # about 11400-13700, slapshots 15000-23600.
        speed_x, speed_y = struct.unpack("<hh", cap.raw(i, puck + 0x28, 4))
        self.match["puckV"] += [round(speed_x / 100), round(speed_y / 100)]
        # Record 15, the puck's shadow, becomes the goal light after a goal: frames 563-576 (a red lamp, its flash and
        # then its beam turning), for 7-9 seconds, at the end boards behind the net or in the net.
        light = BASE + SIZE * 15
        light_frame = cap.word(i, light + FRAME) & 0xFFF
        if 563 <= light_frame <= 576:
            self.match["lights"] += [len(self.match["t"]) - 1, cap.fixed(i, light + X), cap.fixed(i, light + Y),
                                cap.fixed(i, light + Z), light_frame]
        owner = cap.byte(i, puck + OWNER)
        self.match["owner"].append(owner if cap.byte(i, puck + OWNED) == 0 and owner < PLAYERS else -1)
        nopuck = [cap.byte(i, BASE + SIZE * k + NOPUCK) for k in range(PLAYERS)]
        carrier = self.match["owner"][-1]
        if self.prev_carrier >= 0 and carrier != self.prev_carrier and self.prev_nopuck is not None:
            rivals = range(6, 12) if self.prev_carrier < 6 else range(6)
            jumped = [k for k in rivals if nopuck[k] >= 0x14 and nopuck[k] > self.prev_nopuck[k]
                      and cap.byte(i, BASE + SIZE * k + ROLE) not in (0, 0xFF)]
            if len(jumped) > 1:      # more than one jumped (2026-11-15, as the SNES reader): puckstick sets the
                jumped.sort(key=lambda k: nopuck[k] != nopuck[self.prev_carrier])   # stealer's to the carrier's value
            if jumped:
                self.match["steals"].append([len(self.match["t"]) - 1, jumped[0]])
        self.prev_nopuck, self.prev_carrier = nopuck, carrier
        shotflag = cap.byte(i, SFLAGS2) & 0x10      # btst / bset on memory: a byte (the word's high byte)
        if shotflag and not self.prev_shotflag:
            self.match["shotFlag"].append(len(self.match["t"]) - 1)
        self.prev_shotflag = shotflag
        # A post: the loose puck turns back out of the end zone right beside a post (about 20 units either side of
        # the middle, on the goal line). Found from a post shot the user saw in capture5_league30 at 2:57 of period 1;
        # across all captures the rule fires only three times.
        if i and cap.byte(i, puck + OWNED) != 0 and cap.ms(i) - self.last_post > 1000:
            px, py, vx, vy = struct.unpack("<hxxhxxxxxxhh", cap.raw(i, puck + X, 16))
            before = struct.unpack("<hh", cap.raw(i - 1, puck + 0x28, 4))
            fresh = (vx, vy) != before or cap.byte(i - 1, puck + OWNED) == 0
            if (fresh and 14 <= abs(px) <= 28 and 252 <= abs(py) <= 268 and vy * py < 0 and abs(vx) + abs(vy) >= 1500
                # and not a puck coming out from behind the net past its side (2026-10-18: four of those had read as posts in
                # CHI-LA): behind the goal line (268) in the half second before
                and not any(abs(self.match["puck"][3 * q + 1]) > 268 for q in range(max(0, len(self.match["t"]) - 31), len(self.match["t"]) - 1))):
                self.match["posts"].append(len(self.match["t"]) - 1)
                self.last_post = cap.ms(i)
        if self.has_pad:
            self.match["pad"].append(cap.byte(i, PAD1))
            self.match["pad2"].append(cap.byte(i, PAD2))
        # The nets (records 12, 13), whenever either moves: a skater can knock one off its spot (the faceoff then comes
        # out of the zone). [frame, top net x, y, bottom net x, y]
        # Where a shot is aimed (AIM_DIR, the stick's screen direction the shot code reads), whenever it changes
        if self.aim_ok:
            v = cap.word(i, AIM_DIR)
            if not self.match["aim"] or self.match["aim"][-1][1] != v:
                self.match["aim"].append([len(self.match["t"]) - 1, v])
        nets = [cap.fixed(i, BASE + SIZE * 12 + X), cap.fixed(i, BASE + SIZE * 12 + Y), cap.fixed(i, BASE + SIZE * 13 + X), cap.fixed(i, BASE + SIZE * 13 + Y)]
        if not self.match["nets"] or self.match["nets"][-1][1:] != nets:
            self.match["nets"].append([len(self.match["t"]) - 1] + nets)
        mask = locked = 0
        for k in range(PLAYERS):
            rec = BASE + SIZE * k
            if cap.byte(i, rec + FLAGS) & 0x20:
                locked |= 1 << k
            self.match["pos"] += [cap.fixed(i, rec + X), cap.fixed(i, rec + Y)]
            self.facing.append(str(cap.byte(i, rec + FACING) & 7))
            self.roster.append(DIGITS[min(cap.byte(i, rec + ROSTER), 35)])
            self.anim.append(f"{cap.word(i, rec + ANIM):04x}")
            self.frame.append(f"{cap.word(i, rec + FRAME) & 0xFFF:03x}")
            self.mirror.append("0" if cap.byte(i, rec + HAND) & 1 else "1")
            code = cap.byte(i, rec + ROLE)
            self.role.append(str(code) if code < 6 else "x")
            if cap.byte(i, rec + FLAGS) & 0x08:
                mask |= 1 << k
                # Runaway speed (GENESIS_MECHANICS 3.4): a person's skater with "deceleration off" (pflags bit 0) left on
                # and moving fast: [frame, record, speed in hundreds], for export_match.find_runaways.
                if cap.byte(i, rec + FLAGS) & 0x01:
                    vx, vy = struct.unpack("<hh", cap.raw(i, rec + 0x28, 4))
                    if vx * vx + vy * vy > 12000 ** 2:
                        self.match["fast"].append([len(self.match["t"]) - 1, k, round(math.hypot(vx, vy) / 100)])
            work = [cap.byte(i, rec + o) for o in WORK]
            if work != self.last_work[k]:
                self.match["work"].append([len(self.match["t"]) - 1, k] + work)
                self.last_work[k] = work
        self.match["ctrl"].append(mask)
        spot = list(struct.unpack("<hh", struct.pack("<HH", cap.word(i, FACEOFF_SPOT), cap.word(i, FACEOFF_SPOT + 2))))
        if not self.match["foSpot"] or self.match["foSpot"][-1][1:] != spot:
            self.match["foSpot"].append([len(self.match["t"]) - 1] + spot)
        if not self.match["locked"] or self.match["locked"][-1][1] != locked:
            self.match["locked"].append([len(self.match["t"]) - 1, locked])
        vectors, counts = [], []
        for block in STAT_BLOCKS:
            vector = [cap.word(i, block + o) for o in TEAM_STATS]
            for idx in range(26):
                vector += [cap.byte(i, block + GOALS + idx), cap.byte(i, block + ASSISTS + idx), cap.byte(i, block + SHOTS + idx),
                           cap.byte(i, block + CHECKS_OR_PIM + idx), cap.byte(i, block + HITS_TAKEN + idx),
                           cap.word(i, block + ICE_TIME + 2 * idx), cap.byte(i, block + ENERGY + 2 * idx),
                           cap.word(i, block + PENALTY + 2 * idx)]
            vectors.append(vector)
            n = len(TEAM_STATS)
            counts.append([v for j, v in enumerate(vector) if j < n or (j - n) % 8 not in (5, 6)])
        # The penalty summary: a byte count, then 4 bytes per penalty in the order called:
        # (period << 14 | seconds into the period), team ($80 = Away) | rule code, roster index.
        # Delayed penalties: the benefiting team's flag goes up at the moment of the foul, and down when play
        # resumes. The offender is only written to the summary after the whistle; it is matched up below.
        for team, block in enumerate(STAT_BLOCKS):
            up = cap.byte(i, block + DELAYED) == 0xFF
            if up and self.open_delayed[team] is None:
                self.open_delayed[team] = {"f": len(self.match["t"]) - 1, "team": team}
            elif not up and self.open_delayed[team] is not None:
                self.open_delayed[team]["end"] = len(self.match["t"]) - 1
                self.delayed.append(self.open_delayed[team])
                self.open_delayed[team] = None
        listed = cap.word(i, PENALTY_LIST)
        if listed < 4 * len(self.penalties) or listed > 240:
            self.penalties.clear()  # a new game started, or the list is not set up yet
        while listed >= 4 * (len(self.penalties) + 1):
            at = PENALTY_LIST + 2 + 4 * len(self.penalties)
            when = (cap.byte(i, at) << 8) | cap.byte(i, at + 1)
            code = cap.byte(i, at + 2)
            # f = -1 marks penalties already listed when the recording began
            self.penalties.append({"f": len(self.match["t"]) - 1 if len(self.match["t"]) > 1 else -1, "period": when >> 14, "secs": when & 0x3FFF,
                              "team": code >> 7, "code": code & 0x7F, "idx": cap.byte(i, at + 3)})
        if counts != self.last_counts or cap.ms(i) - self.last_stat_ms >= 1000:
            self.stats["f"].append(len(self.match["t"]) - 1)
            self.stats["home"].append(vectors[0])
            self.stats["away"].append(vectors[1])
            self.last_counts, self.last_stat_ms = counts, cap.ms(i)

    def result(self, cap, rom_path, name, home=None, away=None):
        """The match so far (fresh lists: the reader keeps its own)."""
        match = {k: (list(v) if isinstance(v, list) else v) for k, v in self.match.items()}
        match["name"] = name
        facing, roster, role, anim, frame, mirror, puck_frame = (self.facing, self.roster, self.role, self.anim,
                                                                  self.frame, self.mirror, self.puck_frame)
        stats = {"f": list(self.stats["f"]), "home": [list(v) for v in self.stats["home"]],
                 "away": [list(v) for v in self.stats["away"]]}
        penalties = [dict(p) for p in self.penalties]
        delayed = [dict(d) for d in self.delayed]
        open_delayed = [dict(d) if d is not None else None for d in self.open_delayed]
        team_ids = self.team_ids
        match["facing"] = "".join(facing)
        match["roster"] = "".join(roster)  # one base-36 digit per player per frame: index into that team's roster
        match["role"] = "".join(role)  # one character per player per frame: index into "positions", or x when off the ice
        for team in (0, 1):
            if open_delayed[team] is not None:
                delayed.append({**open_delayed[team], "end": len(match["t"]) - 1})
        # A penalty listed while the other team's delayed flag was up was called when that flag went up.
        for p in penalties:
            for d in delayed:
                if d["team"] == 1 - p["team"] and d["f"] <= p["f"] <= d["end"] and not d.get("matched"):
                    p["called"], d["matched"] = d["f"], True
                    break
        match["delayed"] = delayed
        match["penalties"] = penalties
        match["frame"] = "".join(frame)  # three hex digits per player per frame: the animation frame, for the sprite library
        match["puckFrame"] = "".join(puck_frame)  # three hex digits per frame: the puck's picture
        match["mirror"] = "".join(mirror)  # 1 where the game draws that frame mirrored left-to-right
        match["anim"] = "".join(anim)  # four hex digits per player per frame: the animation word at record +$58

        home_id, away_id = team_ids.most_common(1)[0][0]
        match["team1"], match["team2"] = home or "Home", away or "Away"
        if rom_path.exists():
            teams = read_teams(rom_path)
            if home_id < len(teams) and away_id < len(teams):
                match["team1"], match["team2"] = home or teams[home_id]["name"], away or teams[away_id]["name"]
                match["abbr"] = [teams[home_id]["abbr"], teams[away_id]["abbr"]]
                match["rosters"] = [teams[home_id]["players"], teams[away_id]["players"]]
                match["palettes"] = [teams[home_id]["palettes"][0], teams[away_id]["palettes"][1]]
                # Stats per snapshot: the team values, then 8 per player (goals, assists, shots, checks or PIM, hits taken,
                # ice time, energy, penalty word) for each roster place.
                sizes = (len(TEAM_STATS) + 8 * len(teams[home_id]["players"]), len(TEAM_STATS) + 8 * len(teams[away_id]["players"]))
                stats["n"], stats["p"] = len(TEAM_STATS), 8
                rom_bytes = rom_path.read_bytes()
                # Penalty names and lengths: the rule-message table (the NOSE editor's rulesOffset). A code is twice the
                # rule number; each rule starts with two bytes, the second being the minutes, then its name.
                rules = {}
                for number in range(1, 31):
                    at = RULES + struct.unpack_from(">H", rom_bytes, RULES + 2 * number)[0]
                    length = struct.unpack_from(">H", rom_bytes, at + 2)[0]
                    if 2 < length < 30:
                        minutes = rom_bytes[at + 1]
                        rules[2 * number] = {"name": rom_bytes[at + 4:at + 2 + length].decode("latin-1").rstrip("\x00"),
                                             "min": minutes if minutes <= 10 else 0}
                rules.update(misconduct_rule(rom_bytes))
                match["rules"] = rules
                stats["home"] = [v[:sizes[0]] for v in stats["home"]]
                stats["away"] = [v[:sizes[1]] for v in stats["away"]]
                rom_bytes = rom_path.read_bytes()
                stats["x"] = "Checks" if rom_bytes[PIM_CODE:PIM_CODE + 4] == bytes.fromhex("4e714e71") else "PIM"
                match["stats"] = stats
                if teams[home_id]["logo"]:
                    match["logo"] = teams[home_id]["logo"]  # drawn at centre ice in the home palette
                settings = genesis_settings.rom_settings(rom_bytes)
                if settings:
                    match["romSettings"] = settings
                add_hot_cold(cap, match, settings)
            # Players are drawn from this ROM's own sprites; build its library the first time it is seen.
            rom = rom_path.read_bytes()
            match["rom"] = f"{zlib.crc32(rom):08x}"
            match["anims"] = animation_table(rom)
            try:
                build_sprites(rom)
            except ValueError as problem:
                print(f"no game sprites for {rom_path.name}: {problem}")
            build_sounds(rom)
        else:
            print(f"ROM not found at {rom_path}; exporting without player names")
        return match


def read_match(cap, rom_path, name, home=None, away=None):
    """The match file's contents from a recording (cap: export_match.Capture) and the ROM it was played on. The
    shared analysis (shots, passes, goals ...) is added afterwards by export_match.main."""
    reader = MatchReader(cap)
    reader.feed(cap, final=True)
    return reader.result(cap, rom_path, name, home, away)


# -------------------------------------------------------------------------------------------------------- sounds
# The game's sampled sounds (8-bit unsigned PCM, centred on $80, ended by zero bytes), where the Genesis disassembly
# (src/sound94.asm, tools/extractAssets94.js) places them in the original ROM. The rest of the game's sound (the
# horn, whistles, beeps, music) is FM synthesis, which would need a sound-chip emulator. The playback rate comes
# from the note each sound is played at; it is not worked out here: the viewer plays them at an adjustable rate.
SOUND_SAMPLES = {
    "puckget": (0x2BFE8, 0x2C248), "pass": (0x1B288, 0x1BFB5), "shotfh": (0x2B430, 0x2BFE8), "shotbh": (0x1B094, 0x1B288),
    "check": (0x21748, 0x2369A), "check2": (0x2A4AA, 0x2AED9), "hithigh": (0x2AEDA, 0x2B430), "playerwall": (0x29FFA, 0x2A4AA),
    "crowdcheer": (0x2369A, 0x2657A), "crowdboo": (0x1F1FA, 0x21747), "oooh": (0x1BFB6, 0x1F1FA),
}
SOUND_RATE = 7000   # samples a second: the user's setting by ear


def build_sounds(rom):
    """sounds/<crc32 of the ROM>.js: the sampled sounds, base64 PCM, for the viewer. Only for ROMs that keep them
    where the original does (checked by each sample's ending); returns the path or None."""
    import base64
    import json
    out = ROOT / "sounds" / f"{zlib.crc32(rom):08x}.js"
    if out.exists():
        return out
    samples = {}
    for name, (start, end) in SOUND_SAMPLES.items():
        data = rom[start:end].rstrip(b"\x00")
        if len(data) < 100 or not 100 <= sum(data) / len(data) <= 156:
            return None  # not where the original keeps it
        samples[name] = base64.b64encode(data).decode("ascii")
    out.parent.mkdir(exist_ok=True)
    out.write_text("window.NHL94_SOUNDS = " + json.dumps({"rate": SOUND_RATE, "format": "u8", "samples": samples},
                                                         separators=(",", ":")) + ";\n", encoding="utf-8")
    return out
