"""NOSE4Web's box-score QR code on the Genesis (NHL '94 and NHL '95), played (2026-12-12; trial builds nhl94_qr.bin,
nhl94_qr_stats.bin, nhl95_qr.bin, nhl95_qr_stats.bin). After a game, C on Player Stats blacks the screen and draws a
version 21-M QR code (101 modules, 2 pixels each) on plane B from VRAM tiles $A0-$149; a button then leaves the stats
screen. RAM $FFE000-$FFE503. Hooks: NHL '94 ROM $9508, NHL '95 $9269A. The system is told from the ROM's header.

  play ROM OUT [quick|playoff]   a computer game from power-on (5-minute periods, penalties on, line changes on; pad 1
        put back on its team from 2 s before each period's end so the menus come). States kept in OUT (a few, never
        per frame): live.state (period 1 in play), int1.state / int2.state (the intermission menus), end.state (the
        menu after the game). quick: every period's clock set to 2 s at once (a 0-0 game; a tied 3rd goes to overtime
        where the game has one). playoff: a playoff game (NHL '94 OptPlayMode 2; NHL '95 Game Setup's mode row 3)
  menus ROM OUT                  from each state in OUT, every menu item photographed (which item is which)
  check ROM OUT [CONTROL_ROM]    every check from the states in OUT: results.json, PNGs (see check()'s docstring)
  extra ROM OUT                  the end.state of a quick or playoff game: the code decoded against RAM (checks 1, 2, 6)
  noqr ROM OUT TAG CTX WHAT [resume]   check 5 on one page: TAG the state (live int1 int2 end), CTX live / int / end,
        WHAT player / game or a menu line (NHL '94: the line's number; NHL '95: TAB,LINE)
  highlight ROM OUT [TAG]        NHL '94: buttons and Player Stats while another game's highlight is on
  stress ROM OUT                 the summaries and counts made larger in RAM, then C: how much the code holds
  pregame ROM OUT                NHL '94, a playoff game's end.state: Exit Game and on to the next game's menu
  buttons ROM OUT                what A / B / C / START do on the after-game Player Stats page (a retail control)
  report OUT                     OUT/results.json in short
  census ROM OUT.jsonl GAMES [FIRST] [--pen=V --lines=V --perlen=V --mode=V --setw=ADDR:V,.. --holdb=ADDR:V,..
        --prefill=GOALS,PENALTIES --teams=H,A]   (2026-12-12, round 2: the web page's "a summary was cut" note)
        computer games to the menu after the game; the scoring summary's count, the goals by period, the score, the
        penalty summary's count and the teams' penalties words at the end, and every change of them on the way with
        PenBuf (calls waiting). --prefill starts the logs nearly full with made-up entries (the limits, in play)
  census-report OUT.jsonl ...    each game where a pair differs, with the events behind it; what the sample holds

One emulator a process. python gen_qr_check.py MODE ROM OUT ..."""
import ctypes as C
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

import lowload
import qr_decode
from emu import AUDIO_BATCH_CB, Emu
from gen_announcer_check import planes, sprite_list
from gen_setup_screen import state as vdp_state, tile_pixels, vword

QR_RAM = (0xE000, 0xE504)               # the build's RAM, $FFE000-$FFE503
QR_TILES = (0xA0, 0x14A)                # its VRAM tiles, $A0-$149
B45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"


class Sys94:
    name = "NHL 94"
    GSP, CLOCK, H, A, TMSIZE = 0xC466, 0xC468, 0xC6CE, 0xCA32, 0x364
    SCORSUM, PENSUM = 0xC472, 0xC5DC
    CONT1, CONT2, BASE, SZ = 0xC328, 0xC32A, 0xB04A, 0x80
    GOALS, ASSISTS, SHOTS, B1, B2, TOI, PERG, PERS = 0xB4, 0xCE, 0xE8, 0x102, 0x11C, 0x136, 0x342, 0x34A
    B1_NAME, B2_NAME = "plus_102 (PIM; checks with the bodycheck hack)", "plus_11C (checks thrown; hits taken with the hack)"
    GIVE, TAKE = 0xE810, 0xE850           # earlier NOSE4Web builds' giveaways / takeaways (a byte a roster place)
    ITEM = 0xCF20
    MENU_CROP = (48, 100, 208, 140)       # the menu box's lines (256 wide)
    HOOK = 0x9508

    @staticmethod
    def ids(e):
        return e.b(0xC6F7), e.b(0xCA5B)

    @staticmethod
    def in_play(e):
        return e.b(0xFFF7) == 0

    @staticmethod
    def highlight(e):
        return bool(e.b(0xC2EA) & 0x10)


class Sys95:
    name = "NHL 95"
    GSP, CLOCK, H, A, TMSIZE = 0xC020, 0xC022, 0xC288, 0xC5EE, 0x366
    SCORSUM, PENSUM = 0xC02C, 0xC196
    CONT1, CONT2, BASE, SZ = 0xBF4C, 0xBF4E, 0xAC62, 0x80
    GOALS, ASSISTS, SHOTS, B1, B2, TOI, PERG, PERS = 0xB6, 0xD0, 0xEA, 0x104, 0x11E, 0x138, 0x344, 0x34C
    B1_NAME, B2_NAME = "plus_104 (PIM; checks shown on the stats builds)", "plus_11E (the game's own checks)"
    GIVE, TAKE = 0xEA10, 0xEA50
    TAB, ITEM = 0xDC69, 0xCADF            # bytes: the menu's tab (0 INFO, 1 STATS, 2 OPTIONS) and line
    GMODE, SF12 = 0xBEF0, 0xBF0E
    MENU_CROP = (88, 104, 232, 172)
    HOOK = 0x9269A

    @staticmethod
    def ids(e):
        return e.w(0xBF54), e.w(0xBF56)

    @staticmethod
    def in_play(e):
        return not e.w(Sys95.GMODE) & 0x100 and not e.b(Sys95.SF12) & 1

    @staticmethod
    def highlight(e):
        return False


def system(rom_bytes):
    return Sys95 if b"95" in rom_bytes[0x120:0x180] else Sys94


# ---------------------------------------------------------------------------------------------- frames and sound
def image(e, hold=()):
    """One frame run (buttons held) and returned as a PIL image: no extra frame as emu.screenshot runs."""
    from PIL import Image
    e.want_frame = True
    e.run(1, hold=list(hold))
    e.want_frame = False
    data, w, h, pitch = e.frame
    if getattr(e, "pixfmt", 0) == 2:
        return Image.frombuffer("RGB", (w, h), data, "raw", "BGR;16", pitch, 1).copy()
    return Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", pitch, 1).convert("RGB")


def key(im):
    return hashlib.md5(im.tobytes()).hexdigest()[:12] + f"_{im.size[0]}"


def press(e, b, wait=26):
    e.run(4, hold=[b])
    e.run(wait)


def kind(im, stats_im=None, menu_im=None, crop=None):
    """What a frame shows: 'stats' (the stats page as it was), 'blank' (one colour), 'qr' (two colours, a 202-pixel
    dark box), 'menu' (the menu box's lines as they were), else 'other'."""
    import numpy as np
    a = np.asarray(im)
    if stats_im is not None and im.size == stats_im.size and im.tobytes() == stats_im.tobytes():
        return "stats"
    cols = np.unique(a[..., 0].astype(np.int32) << 16 | a[..., 1].astype(np.int32) << 8 | a[..., 2])
    if len(cols) == 1:
        return "blank"
    if len(cols) == 2:
        dark = a.sum(2) < a.sum(2).mean()
        ys, xs = np.nonzero(dark if dark.sum() * 2 < dark.size * 1.5 else ~dark)
        if xs.max() - xs.min() == 201 and ys.max() - ys.min() == 201:
            return "qr"
    if menu_im is not None and im.size == menu_im.size and im.crop(crop).tobytes() == menu_im.crop(crop).tobytes():
        return "menu"
    return "other"


class Sound:
    """The core's sound taken through a batch callback of our own: the loudness (RMS) of each frame's samples."""
    def __init__(self, e):
        self.rms = []
        self.on = False

        def cb(data, n):
            if self.on and n:
                import numpy as np
                s = np.frombuffer(C.string_at(data, n * 4), dtype="<i2").astype(float)
                self.rms.append(float((s * s).mean() ** 0.5))
            return n
        self._cb = AUDIO_BATCH_CB(cb)
        e.lib.retro_set_audio_sample_batch(self._cb)


# ---------------------------------------------------------------------------------------------- the game's numbers
def roster_names(rom, td):
    from gen95_report_check import roster
    try:
        return roster(rom, td)
    except Exception:                                  # noqa: BLE001
        return []


def summaries(e, S):
    n = e.w(S.SCORSUM)
    goals = []
    for k in range(min(n // 6, 60)):
        a = S.SCORSUM + 2 + 6 * k
        when, t = e.b(a) << 8 | e.b(a + 1), e.b(a + 2)
        goals.append(dict(period=(when >> 14) + 1, secs_into_period=when & 0x3FFF, team="away" if t & 0x80 else "home",
                          strength_code=t & 0x7F, scorer=e.b(a + 3), assist1=e.b(a + 4), assist2=e.b(a + 5),
                          raw=bytes(e.b(a + i) for i in range(6)).hex()))
    n = e.w(S.PENSUM)
    pens = []
    for k in range(min(n // 4, 60)):
        a = S.PENSUM + 2 + 4 * k
        when, c = e.b(a) << 8 | e.b(a + 1), e.b(a + 2)
        pens.append(dict(period=(when >> 14) + 1, secs_into_period=when & 0x3FFF, team="away" if c & 0x80 else "home",
                         rule_code=c & 0x7F, player=e.b(a + 3), raw=bytes(e.b(a + i) for i in range(4)).hex()))
    return goals, pens


def numbers(e, S, rom):
    """The game's final numbers as RAM holds them now."""
    goals, pens = summaries(e, S)
    out = dict(period_gsp=e.w(S.GSP), clock=e.w(S.CLOCK), team_ids=dict(zip(("home", "away"), S.ids(e))),
               scoring_summary=goals, penalty_summary=pens, teams={})
    for side, base in (("home", S.H), ("away", S.A)):
        w = lambda o: e.w(base + o)                      # noqa: E731
        td = e.l(base + 0x1E) & 0xFFFFFF
        names = roster_names(rom, td)
        n = len(names) or 26
        arr = lambda o: [e.b(base + o + i) for i in range(n)]      # noqa: E731
        team = dict(score=w(0xC), shots=w(0), pp_goals=w(2), pp_chances=w(4), penalties=w(6), pim=w(8),
                    zone_time=w(0xA), faceoffs_won=w(0xE), checks=w(0x10), passes=w(0x12), passes_completed=w(0x14),
                    goals_by_period=[w(S.PERG + 2 * p) for p in range(4)],
                    shots_by_period=[w(S.PERS + 2 * p) for p in range(4)],
                    shorthanded_goals=w(S.PERG + 0x14), breakaways=w(S.PERG + 0x16), breakaway_goals=w(S.PERG + 0x18),
                    one_timers=w(S.PERG + 0x1A), one_timer_goals=w(S.PERG + 0x1C),
                    penalty_shots=w(S.PERG + 0x1E), penalty_shot_goals=w(S.PERG + 0x20))
        g, a, s, b1, b2 = arr(S.GOALS), arr(S.ASSISTS), arr(S.SHOTS), arr(S.B1), arr(S.B2)
        toi = [e.w(base + S.TOI + 2 * i) for i in range(n)]
        t = 0 if side == "home" else 1
        give = [e.b(S.GIVE + 32 * t + i) for i in range(n)]
        take = [e.b(S.TAKE + 32 * t + i) for i in range(n)]
        players = []
        for i in range(n):
            if g[i] or a[i] or s[i] or b1[i] or b2[i] or toi[i] or give[i] or take[i]:
                players.append({"place": i, "name": names[i] if i < len(names) else "", "goals_or_goalie_GA": g[i],
                                "assists": a[i], "shots_or_goalie_SA": s[i], S.B1_NAME: b1[i], S.B2_NAME: b2[i],
                                "toi_seconds": toi[i], "give_addr_earlier_builds": give[i],
                                "take_addr_earlier_builds": take[i]})
        team["players"] = players
        out["teams"][side] = team
    return out


def base45(text):
    """RFC 9285's base 45 (three characters two bytes, least significant first). None if it doesn't fit."""
    out = bytearray()
    try:
        for i in range(0, len(text), 3):
            c = [B45.index(x) for x in text[i:i + 3]]
            if len(c) == 3:
                v = c[0] + 45 * c[1] + 2025 * c[2]
                if v > 0xFFFF:
                    return None
                out += bytes([v >> 8, v & 0xFF])
            elif len(c) == 2:
                v = c[0] + 45 * c[1]
                if v > 0xFF:
                    return None
                out.append(v)
            else:
                return None
    except ValueError:
        return None
    return bytes(out)


def decode_png(path):
    r = qr_decode.decode(str(path))
    keep = {k: r.get(k) for k in ("ok", "stage", "fault", "picture", "box", "pixels_per_module", "modules", "colours",
                                  "outside_uniform", "outside_colours", "quiet_zone_pixels", "quiet_zone_modules",
                                  "quiet_zone_4_modules", "mixed_modules", "version", "level", "mask", "format",
                                  "patterns", "blocks", "ec_per_block", "rs_bad_blocks", "segments", "bits_used",
                                  "capacity_bits", "padding_standard", "text")}
    t = keep.get("text") or ""
    if t.startswith("NOSE4WEB:"):
        b = base45(t[9:])
        keep["payload_chars"] = len(t) - 9
        keep["payload_base45_hex"] = b.hex() if b is not None else None
    return keep


def unrle(b):
    """The payload's zero runs undone: 00 nn is nn zero bytes, any other byte itself (read off the codes: the 0-0
    games' sections are `00 34`, 52 zeros)."""
    out, i = bytearray(), 0
    while i < len(b):
        if b[i] == 0 and i + 1 < len(b):
            out += bytes(b[i + 1])
            i += 2
        else:
            out.append(b[i])
            i += 1
    return bytes(out)


def sections(payload):
    """The payload as read here (not the author's specification): zero runs undone, then 'BS', a version byte, a game
    byte, the ROM header's checksum word, the home and away team ids, then sections [id][length word][data]."""
    full = unrle(payload)
    head = dict(magic=full[:2].decode("latin-1"), version=full[2], game=full[3], rom_checksum=full[4:6].hex(),
                home_id=full[6], away_id=full[7])
    secs, i, fault = [], 8, None
    while i < len(full):
        if i + 3 > len(full):
            fault = f"{len(full) - i} bytes left over at {i}"
            break
        sid, n = full[i], full[i + 1] << 8 | full[i + 2]
        if i + 3 + n > len(full):
            fault = f"section ${sid:02X} at {i} says {n} bytes, {len(full) - i - 3} left"
            break
        secs.append((sid, full[i + 3:i + 3 + n]))
        i += 3 + n
    return head, secs, fault, len(full)


def ram_fields(e, S):
    """The RAM a section could hold, home then away: name -> bytes."""
    rd = lambda a, n: bytes(e.b(a + i) for i in range(n))          # noqa: E731
    both = lambda off, n: rd(S.H + off, n) + rd(S.A + off, n)      # noqa: E731
    f = {"team struct +$00-$15 (shots, PP goals, PPs, penalties, PIM, zone time, goals, faceoffs, checks, passes, completed)": both(0, 0x16),
         "goals by roster place (+$%X)" % S.GOALS: both(S.GOALS, 26),
         "assists by roster place (+$%X)" % S.ASSISTS: both(S.ASSISTS, 26),
         "shots by roster place (+$%X)" % S.SHOTS: both(S.SHOTS, 26),
         "bytes at +$%X by roster place (PIM; checks on the bodycheck builds)" % S.B1: both(S.B1, 26),
         "bytes at +$%X by roster place (the game's checks)" % S.B2: both(S.B2, 26),
         "time on ice words (+$%X)" % S.TOI: both(S.TOI, 52),
         "goals by period then shots by period, 4 words each (+$%X, +$%X)" % (S.PERG, S.PERS): both(S.PERG, 16),
         "giveaways at $FF%04X (earlier builds' address)" % S.GIVE: rd(S.GIVE, 26) + rd(S.GIVE + 32, 26),
         "takeaways at $FF%04X (earlier builds' address)" % S.TAKE: rd(S.TAKE, 26) + rd(S.TAKE + 32, 26)}
    if S.name == "NHL 94":                                         # NOSE4Web's posts count (2026-12-14, NHL 94: tag $13)
        f["posts words, home $FFE906 then visitors $FFEC6A"] = rd(0xFFE906, 2) + rd(0xFFEC6A, 2)
        f["posts as bytes, home then visitors"] = rd(0xFFE907, 1) + rd(0xFFEC6B, 1)
        f["blocked shots totals words, $FFE904 / $FFEC68"] = rd(0xFFE904, 2) + rd(0xFFEC68, 2)
        f["blocked shots by roster place, $FFE890 (26 home, 26 visitors)"] = rd(0xFFE890, 26) + rd(0xFFE8B0, 26)
    n = e.w(S.SCORSUM)
    f["scoring summary: its count, then its entries"] = bytes([n // 6]) + rd(S.SCORSUM + 2, n)
    n = e.w(S.PENSUM)
    f["penalty summary: its count, then its entries"] = bytes([n // 4]) + rd(S.PENSUM + 2, n)
    return f


def payload_against_ram(payload_hex, fields, ids, rom):
    if not payload_hex:
        return dict(fault="no base 45 payload")
    head, secs, fault, n = sections(bytes.fromhex(payload_hex))
    out = dict(header=head, bytes_after_zero_runs=n, fault=fault, sections=[],
               header_team_ids_match_ram=[head["home_id"], head["away_id"]] == list(ids),
               header_checksum_is_rom_header_word=head["rom_checksum"] == rom[0x18E:0x190].hex())
    used = set()
    for sid, data in secs:
        hit = [k for k, v in fields.items() if v == data]
        used |= set(hit)
        row = dict(id=f"${sid:02X}", length=len(data), equals_ram=hit or None)
        if not hit:
            row["data_hex"] = data.hex()
            near = [k for k, v in fields.items() if len(v) == len(data)]
            if near:
                row["same_length_ram_fields_differ"] = {k: dict(ram_hex=fields[k].hex(), bytes_differing=sum(1 for a, b in zip(fields[k], data) if a != b)) for k in near}
        out["sections"].append(row)
    out["sections_matching_ram"] = sum(1 for r in out["sections"] if r["equals_ram"])
    out["sections_total"] = len(secs)
    out["ram_fields_in_no_section"] = [k for k in fields if k not in used]
    return out


# ---------------------------------------------------------------------------------------------- playing a game
def pads_off(e, S):
    e.setw(S.CONT1, 0)
    e.setw(S.CONT2, 0)
    for k in range(12):
        e.setb(S.BASE + S.SZ * k + 0x62, e.b(S.BASE + S.SZ * k + 0x62) & ~8)


def play94(rom, out, mode):
    import gen_ot_check as G
    S = Sys94
    e = Emu(rom)
    G.to_setup(e, out)
    e.setw(0xD050, 0)                       # Optperlen: 5 minutes
    e.setw(0xD056, 2)                       # OptPen: on
    e.setw(0xD058, 1)                       # line changes on
    if mode == "playoff":
        e.setw(G.PLAYMODE, 2)
    if not G.into_play(e):
        raise SystemExit("never reached play")
    e.setl(0xD066, 0x2545F491)
    pads, ids = (e.w(S.CONT1), e.w(S.CONT2)), S.ids(e)
    print("in play: pads", pads, "teams", ids, "play mode", e.w(G.PLAYMODE), flush=True)
    frame, still, last, top, live_saved = 0, 0, None, 0, False
    while frame < 60 * 60 * 60:
        ours = S.ids(e) == ids
        if frame % 60 == 0:
            c = e.w(S.CLOCK)
            if ours and S.in_play(e) and c > 2:
                if mode == "quick" and e.w(S.GSP) < 4:
                    e.setw(S.CLOCK, 2)
                pads_off(e, S)
            elif ours and c <= 2:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
            still = still + 1 if c == last else 0
            last = c
            if not live_saved and ours and S.in_play(e) and e.w(S.GSP) == 0 and c <= 200 and mode != "quick":
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
                (out / "live.state").write_bytes(e.serialize())
                pads_off(e, S)
                live_saved = True
        g = e.w(S.GSP)
        if ours and g > top:
            top = g
            print(f"period end: gsp {g} at frame {frame}, score {e.w(S.H + 0xC)}-{e.w(S.A + 0xC)} (home-away), shots "
                  f"{e.w(S.H)}-{e.w(S.A)}", flush=True)
            if g in (1, 2, 3) or g >= 4:
                e.run(300)
                frame += 300
                name = "end" if g >= 4 else f"int{g}"
                (out / f"{name}.state").write_bytes(e.serialize())
                e.screenshot(out / f"{name}.png")
                still, last = 0, None
                if g >= 4:
                    break
        e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 else [])
        frame += 1
        if frame % 6000 == 0:
            lowload.breathe()


def play95(rom, out, mode):
    import gen95_lines95_check as L
    S = Sys95
    e = L.start(rom, 1, 2, 1, plen=0, mode=3 if mode == "playoff" else None)
    pads, ids = (e.w(S.CONT1), e.w(S.CONT2)), S.ids(e)
    f, still, lastc, seen, live_saved = 0, 0, None, set(), False
    while f < 60 * 60 * 60:
        menu = e.b(S.SF12) & 1
        if f % 10 == 0:
            c = e.w(S.CLOCK)
            if c > 2 and not menu:
                if mode == "quick" and e.w(S.GSP) < 4 and not e.w(S.GMODE) & 0x100:
                    e.setw(S.CLOCK, 2)
                pads_off(e, S)
            else:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
            if not live_saved and S.in_play(e) and e.w(S.GSP) == 0 and c <= 200 and mode != "quick":
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
                (out / "live.state").write_bytes(e.serialize())
                pads_off(e, S)
                live_saved = True
        e.run(1)
        f += 1
        g = e.w(S.GSP)
        if menu and g >= 1 and g not in seen:
            seen.add(g)
            print(f"menu at frame {f}: gsp {g}, score {e.w(S.H + 0xC)}-{e.w(S.A + 0xC)} (home-away), shots "
                  f"{e.w(S.H)}-{e.w(S.A)}", flush=True)
            e.run(400)
            name = "end" if g >= 4 else f"int{g}"
            (out / f"{name}.state").write_bytes(e.serialize())
            e.screenshot(out / f"{name}.png")
            if g >= 4:
                break
            for _ in range(40):                          # Resume Game
                if not e.b(S.SF12) & 1:
                    break
                L.press(e, "C")
                e.run(60)
        c = e.w(S.CLOCK)
        still = still + 1 if c == lastc else 0
        lastc = c
        if still and still % 900 == 0:
            L.press(e, "START")
        if f % 6000 == 0:
            lowload.breathe()


# ---------------------------------------------------------------------------------------------- the menus
# Which line is which was read off `menus`' pictures (the same on all four builds unless the dict says otherwise).
ITEMS94 = {"live": dict(player=5, game=4, scoring=6), "int": dict(player=2, game=1, scoring=3),
           "end": dict(player=2, game=1, scoring=3)}
ITEMS95 = {"player": (1, 3), "game": (1, 1), "period": (1, 2)}


def goto94(e, n):
    S = Sys94
    for _ in range(40):
        if e.w(S.ITEM) == n:
            return True
        press(e, "DOWN" if e.w(S.ITEM) < n else "UP")
    return False


def goto95(e, tab, n):
    S = Sys95
    for _ in range(12):
        if e.b(S.TAB) == tab:
            break
        press(e, "LEFT" if e.b(S.TAB) > tab else "RIGHT")
    for _ in range(40):
        if e.b(S.ITEM) == n:
            break
        press(e, "DOWN" if e.b(S.ITEM) < n else "UP")
    return e.b(S.TAB) == tab and e.b(S.ITEM) == n


def sheet(paths, out, cols=4):
    from PIL import Image
    ims = [Image.open(p) for p in paths]
    if not ims:
        return
    w, h = 320, 224
    s = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)), (40, 0, 40))
    for i, im in enumerate(ims):
        s.paste(im, ((i % cols) * w, (i // cols) * h))
    s.save(out)


def menus(rom, out):
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    d = out / "menus"
    d.mkdir(exist_ok=True)
    for name in ("live", "int1", "int2", "end"):
        p = out / f"{name}.state"
        if not p.exists():
            continue
        e.unserialize(p.read_bytes())
        e.run(10)
        if name == "live":
            press(e, "START", 90)
        shots = []
        if S is Sys94:
            for k in range(12):
                q = d / f"{name}_item{e.w(S.ITEM):02d}_{k:02d}.png"
                e.screenshot(q)
                shots.append(q)
                press(e, "DOWN")
        else:
            for tab in (2, 1, 0):
                goto95(e, tab, 0)
                for k in range(8):
                    q = d / f"{name}_tab{e.b(S.TAB)}_item{e.b(S.ITEM)}_{k}.png"
                    e.screenshot(q)
                    shots.append(q)
                    press(e, "DOWN")
                for k in range(8):
                    press(e, "UP")
        sheet(shots, d / f"sheet_{name}.png")
        print(name, [q.name for q in shots], flush=True)



# ---------------------------------------------------------------------------------------------- video memory
def vdp(e):
    """VRAM, colour memory, vertical scroll memory and the registers from the core's saved state."""
    from gen_score_logo_check import VRAM_AT
    st, vr, cram, reg = vdp_state(e)
    vsram = st[VRAM_AT + 0x10080:VRAM_AT + 0x10100]
    return st, vr, cram, vsram, reg


def layout(reg):
    h40 = bool(reg[12] & 0x81)
    width = (32, 64, 32, 128)[reg[16] & 3]
    height = (32, 64, 32, 128)[reg[16] >> 4 & 3]
    return dict(h40=h40, screen_w=320 if h40 else 256, plane_w=width, plane_h=height,
                plane_a=(reg[2] & 0x38) << 10, window=(reg[3] & (0x3C if h40 else 0x3E)) << 10,
                plane_b=(reg[4] & 7) << 13, sat=(reg[5] & (0x7E if h40 else 0x7F)) << 9,
                hscroll=(reg[13] & 0x3F) << 10, hscroll_mode=reg[11] & 3, vscroll_columns=bool(reg[11] & 4),
                backdrop=reg[7] & 0x3F, display_on=bool(reg[1] & 0x40), shadow_highlight=bool(reg[12] & 8),
                win_h=reg[17], win_v=reg[18], regs=bytes(reg[:24]).hex())


def colour(cram, i):
    v = cram[2 * i] | cram[2 * i + 1] << 8               # the core packs a colour as BBBGGGRRR
    return [v & 7, v >> 3 & 7, v >> 6 & 7]


def visible_cells(vr, vsram, lay, which):
    """The (row, column) cells of plane A (0) or B (1) that reach the screen, by each line's scroll."""
    w, h, sw = lay["plane_w"], lay["plane_h"], lay["screen_w"]
    vs = (vsram[2 * which] | vsram[2 * which + 1] << 8) & 0x3FF
    cells, hs_seen = set(), set()
    for y in range(224):
        line = {0: 0, 1: y & 7, 2: y & ~7, 3: y}[lay["hscroll_mode"]]
        hs = vword(vr, lay["hscroll"] + 4 * line + 2 * which) & 0x3FF
        hs_seen.add(hs)
        row = ((y + vs) >> 3) % h
        for x in range(0, sw + 8, 8):
            xx = min(x, sw - 1)
            cells.add((row, ((xx - hs) >> 3) % w))
    return cells, sorted(hs_seen), vs


def window_cells(lay):
    """The screen cells the window covers (it replaces plane A there)."""
    cols, rows = lay["screen_w"] // 8, 28
    hp, vp = (lay["win_h"] & 0x1F) * 2, lay["win_v"] & 0x1F
    out = set()
    for r in range(rows):
        for c in range(cols):
            inv = (r >= vp) if lay["win_v"] & 0x80 else (r < vp)
            inh = (c >= hp) if lay["win_h"] & 0x80 else (c < hp)
            if inv or inh:
                out.add((r, c))
    return out


def tile_data(vr, t):
    return bytes(vr[32 * t:32 * t + 32])


def screen_tiles(e):
    """Every tile a visible cell or sprite names, by layer: {layer: {tile: cells}}; with the layout."""
    st, vr, cram, vsram, reg = vdp(e)
    lay = layout(reg)
    win = window_cells(lay)
    wwidth = 64 if lay["h40"] else 32
    use = {"plane A": {}, "plane B": {}, "window": {}, "sprites": {}}
    whole = {"plane A": set(), "plane B": set(), "window": set()}
    scroll = {}
    for which, name in ((0, "plane A"), (1, "plane B")):
        cells, hs, vs = visible_cells(vr, vsram, lay, which)
        scroll[name] = dict(hscroll_values=hs[:8], hscroll_distinct=len(hs), vscroll=vs)
        base = lay["plane_a"] if which == 0 else lay["plane_b"]
        for (r, c) in cells:
            wd = vword(vr, base + 2 * (r * lay["plane_w"] + c))
            use[name].setdefault(wd & 0x7FF, []).append((r, c, wd >> 13 & 3))
        for i in range(lay["plane_w"] * lay["plane_h"]):
            whole[name].add(vword(vr, base + 2 * i) & 0x7FF)
    for (r, c) in win:
        wd = vword(vr, lay["window"] + 2 * (r * wwidth + c))
        use["window"].setdefault(wd & 0x7FF, []).append((r, c, wd >> 13 & 3))
    for i in range(wwidth * 32):
        whole["window"].add(vword(vr, lay["window"] + 2 * i) & 0x7FF)
    if len(win) == (lay["screen_w"] // 8) * 28:
        use["plane A"] = {}                              # the window covers the whole screen: plane A is not drawn
    sprites = sprite_list(vr, lay["sat"])
    for (x, y, sz, attr) in sprites:
        n = ((sz >> 2 & 3) + 1) * ((sz & 3) + 1)
        for t in range(attr & 0x7FF, (attr & 0x7FF) + n):
            use["sprites"].setdefault(t & 0x7FF, []).append((x, y, attr >> 13 & 3))
    return dict(st=st, vr=vr, cram=cram, vsram=vsram, reg=reg, lay=lay, use=use, whole=whole, scroll=scroll,
                window_cells=len(win), sprites=sprites)


def ranges(nums):
    out, s, p = [], None, None
    for n in sorted(nums):
        if s is None:
            s = p = n
        elif n == p + 1:
            p = n
        else:
            out.append((s, p))
            s = p = n
    if s is not None:
        out.append((s, p))
    return [f"${a:X}" if a == b else f"${a:X}-${b:X}" for a, b in out]


def qr_tiles_report(e):
    """Check 3: which of tiles $A0-$149 the screen names now (visible cells and sprites; any cell of the name tables),
    which hold data, and what the picture loses when they are blanked (the state changed in memory, one frame drawn)."""
    T = screen_tiles(e)
    vr, lo, hi = T["vr"], QR_TILES[0], QR_TILES[1]
    res = dict(layout=T["lay"], scroll=T["scroll"], window_cells=T["window_cells"], sprites_on_screen=len(T["sprites"]),
               plane_a_hidden_by_window=T["window_cells"] == (T["lay"]["screen_w"] // 8) * 28)
    res["tiles_with_data"] = ranges(t for t in range(lo, hi) if any(tile_data(vr, t)))
    res["tiles_with_data_count"] = sum(1 for t in range(lo, hi) if any(tile_data(vr, t)))
    for name, d in T["use"].items():
        hit = sorted(t for t in d if lo <= t < hi)
        res[f"{name}: visible cells naming $A0-$149"] = dict(
            tiles=ranges(hit), cells=sum(len(d[t]) for t in hit),
            tiles_with_data=ranges(t for t in hit if any(tile_data(vr, t))),
            cells_showing_data=sum(len(d[t]) for t in hit if any(tile_data(vr, t))))
    for name, d in T["whole"].items():
        res[f"{name}: any cell of the name table naming $A0-$149"] = ranges(t for t in d if lo <= t < hi)
    # the picture with those tiles blanked
    from gen_score_logo_check import VRAM_AT
    base = e.serialize()
    a = image(e)
    st = bytearray(base)
    st[VRAM_AT + 32 * lo:VRAM_AT + 32 * hi] = bytes(32 * (hi - lo))
    e.unserialize(bytes(st))
    b = image(e)
    e.unserialize(base)
    res["pixels_changed_when_blanked"] = diff_pixels(a, b)
    return res


def diff_pixels(a, b):
    import numpy as np
    if a.size != b.size:
        return dict(sizes=[list(a.size), list(b.size)], same=False)
    d = (np.asarray(a).astype(int) != np.asarray(b).astype(int)).any(2)
    if not d.any():
        return dict(pixels=0, same=True)
    ys, xs = np.nonzero(d)
    return dict(pixels=int(d.sum()), same=False, box=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])


def qr_screen_report(e):
    """Check 2: the video state while the code shows."""
    T = screen_tiles(e)
    vr, cram, lay = T["vr"], T["cram"], T["lay"]
    lo, hi = QR_TILES
    res = dict(layout=lay, scroll=T["scroll"], vsram_first_words=[T["vsram"][i] | T["vsram"][i + 1] << 8 for i in (0, 2, 4, 6)])
    res["hscroll_table_first_words"] = [vword(vr, lay["hscroll"] + 2 * i) for i in range(8)]
    res["vram_0_first_words"] = [vword(vr, 2 * i) for i in range(8)]
    b = T["use"]["plane B"]
    res["plane B visible"] = dict(tiles_in_range=ranges(t for t in b if lo <= t < hi),
                                  cells_in_range=sum(len(v) for t, v in b.items() if lo <= t < hi),
                                  other_tiles={f"${t:X}": dict(cells=len(v), has_data=any(tile_data(vr, t)))
                                               for t, v in sorted(b.items()) if not lo <= t < hi},
                                  palette_lines=sorted({c[2] for v in b.values() for c in v}))
    for name in ("plane A", "window"):
        d = T["use"][name]
        res[f"{name} visible"] = dict(cells=sum(len(v) for v in d.values()),
                                      cells_showing_data=sum(len(v) for t, v in d.items() if any(tile_data(vr, t))),
                                      tiles={f"${t:X}": len(v) for t, v in sorted(d.items())} if len(d) <= 6 else len(d))
    res["window_cells"] = T["window_cells"]
    res["sprites_on_screen"] = [list(s) for s in T["sprites"]]
    sat = lay["sat"]
    res["sprite_table_first_entry"] = [vword(vr, sat + 2 * i) for i in range(4)]
    res["palette_lines"] = [[colour(cram, 16 * ln + i) for i in range(16)] for ln in range(4)]
    res["backdrop_colour"] = colour(cram, lay["backdrop"])
    # the tiles' own pixels: which colour indexes the code's tiles use
    used = set()
    for t in range(lo, hi):
        used |= set(tile_pixels(vr, t))
    res["colour_indexes_in_tiles"] = sorted(used)
    return res


# ---------------------------------------------------------------------------------------------- the checks
def settle(e, limit=900, quiet=30):
    """Run until the picture has not changed for `quiet` frames (a one-colour picture: 300, NHL '95's pages come up
    from black); the frames it took (None: never) and the picture."""
    last, same, im = None, 0, None
    for f in range(limit):
        im = image(e)
        k = key(im)
        same = same + 1 if k == last else 0
        last = k
        if same >= quiet and (im.getcolors(1) is None or same >= 300):     # (a one-colour picture: still fading in)
            return f - same, im
    return None, im


def ensure_menu(e, S, ids):
    """NHL '94 shows other games' highlights from the menu after a while: wait one out."""
    for _ in range(400):
        if (ids is None or S.ids(e) == ids) and not S.highlight(e):
            return
        e.run(10)


def open_page(e, S, ctx, what):
    if S is Sys94:
        ok = goto94(e, what if isinstance(what, int) else ITEMS94[ctx][what])
    else:
        ok = goto95(e, *(what if isinstance(what, tuple) else ITEMS95[what]))
    menu = image(e)
    e.run(4, hold=["C"])
    n, im = settle(e)
    return ok, menu, im, n


def pause(e, S):
    """START in play until the clock stands still (a pause is refused at some moments)."""
    for k in range(30):
        e.run(4, hold=["START"])
        e.run(60)
        c = e.w(S.CLOCK)
        e.run(120)
        if e.w(S.CLOCK) == c and S is Sys94 and not S.in_play(e):
            return True
        if e.w(S.CLOCK) == c and S is Sys95:             # a whistle also stops the clock: the menu must answer LEFT
            t = e.b(S.TAB)
            press(e, "LEFT")
            if e.b(S.TAB) != t:
                return True
        e.run(240)
    return False


def ram_bytes(e):
    """Work RAM in address order ($FF0000 + index)."""
    raw = bytes(e.ram)
    out = bytearray(len(raw))
    out[0::2] = raw[1::2]
    out[1::2] = raw[0::2]
    return bytes(out)


def ram_diff(a, b, skip=QR_RAM):
    d = [i for i in range(len(a)) if a[i] != b[i] and not skip[0] <= i < skip[1]]
    return dict(count=len(d), ranges=ranges(0xFF0000 + i for i in d)[:120],
                first=[dict(addr=f"${0xFF0000 + i:X}", control=a[i], qr=b[i]) for i in d[:60]])


def run_kinds(e, n, hold=(), hold_frames=4, stats_im=None, menu_im=None, crop=None, keep=None):
    """n frames, the buttons held for the first hold_frames: each frame's kind as runs [(kind, first frame, frames)],
    the last picture, and the first frame of each distinct picture among the 'qr' frames."""
    runs, im, qr_keys = [], None, []
    lowload.breathe()
    for f in range(n):
        im = image(e, hold if f < hold_frames else ())
        k = kind(im, stats_im, menu_im, crop)
        if keep is not None:
            if k == "blank":
                keep.setdefault("blank_colours", set()).add(im.getpixel((0, 0)))
            if k == "other" and runs and runs[-1][0] in ("blank", "other") and any(r[0] == "blank" for r in runs):
                keep.setdefault("after_blank", []).append((f, im))
            if k == "qr" and runs and runs[-1][0] != "qr":
                keep.setdefault("after_blank", []).append((f, im))
        if k == "qr":
            kk = key(im)
            if not qr_keys or qr_keys[-1][0] != kk:
                qr_keys.append((kk, f))
        if runs and runs[-1][0] == k:
            runs[-1][2] += 1
        else:
            runs.append([k, f, 1])
    return runs, im, qr_keys


def counters(e, frames=12):
    """RAM bytes that go up by one every frame now (frame counters), by watching `frames` frames."""
    snaps = [ram_bytes(e)]
    for _ in range(frames):
        e.run(1)
        snaps.append(ram_bytes(e))
    return [i for i in range(0x10000) if all((snaps[k + 1][i] - snaps[k][i]) & 0xFF == 1 for k in range(frames))]


def check_end(rom, out, tag="end", ctx="end", full=True):
    """From OUT/end.state (the menu after the game). Writes PNGs to OUT and returns the results:
    1 the code decoded (qr_<tag>.png) beside the game's numbers in RAM; Player Stats pages photographed (both teams)
    2 the video state while the code shows
    3 tiles $A0-$149 on the Player Stats screen before C (every page RIGHT reaches)
    4 after a button: menu, Player Stats again, Game Stats, Scoring Summary against the same state without C;
      colour memory, registers, VRAM and work RAM compared
    6 the frames from the C press to the finished code; sound through it
    and C held, C twice, C with the other team shown, each of A / B / C / START leaving the code."""
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    snd = Sound(e)
    e.unserialize((out / f"{tag}.state").read_bytes())
    for part in (__import__("os").environ.get("NHL94_QR_SETW") or "").split(","):   # "E906:3,EC6A:7": words set first (our copy)
        if part:
            e.setw(0xFF0000 | int(part.split(":")[0], 16), int(part.split(":")[1]))
    ids = S.ids(e)
    ensure_menu(e, S, ids)
    e.run(30)
    res = dict(rom=Path(rom).name, crc=f"{zlib.crc32(data):08X}", system=S.name, state=tag)
    res["numbers_in_ram"] = numbers(e, S, data)
    ok, menu_im, stats_im, n_open = open_page(e, S, ctx, "player")
    menu_im.save(out / f"{tag}_menu_before.png")
    stats_im.save(out / f"{tag}_player_stats_before_C.png")
    res["player_stats_opened"] = dict(item_found=ok, frames_to_settle=n_open, picture=list(stats_im.size))
    if kind(stats_im, None, menu_im, S.MENU_CROP) == "menu":
        res["fault"] = "Player Stats did not open"
        return res
    S0 = e.serialize()
    ram0 = ram_bytes(e)
    res["numbers_in_ram_at_stats"] = numbers(e, S, data) == res["numbers_in_ram"]
    fields = ram_fields(e, S)
    res["qr_ram_nonzero_bytes_before_C"] = sum(1 for i in range(*QR_RAM) if ram0[i])

    # --- check 3 (before C), page by page
    if full:
        pages = []
        t0 = qr_tiles_report(e)
        pages.append(dict(page="first (home or the team shown first)", **t0))
        seen = {key(stats_im)}
        for team in (0, 1):
            for k in range(1, 16):
                e.run(4, hold=["RIGHT"])
                _, im = settle(e, 300, 20)
                if key(im) in seen:
                    break
                seen.add(key(im))
                im.save(out / f"{tag}_stats_team{team}_page{k:02d}.png")
                r = qr_tiles_report(e)
                pages.append(dict(page=f"team {team} page {k}", **{kk: v for kk, v in r.items() if kk not in ("layout",)}))
            if team == 0:
                e.unserialize(S0)
                e.run(4, hold=["A"])
                _, im = settle(e, 300, 20)
                im.save(out / f"{tag}_stats_team1_page00.png")
                res["A_switches_teams"] = key(im) != key(stats_im)
                seen.add(key(im))
                r = qr_tiles_report(e)
                pages.append(dict(page="team 1 page 0 (after A)", **{kk: v for kk, v in r.items() if kk not in ("layout",)}))
        res["check3_tiles_before_C"] = pages
        e.unserialize(S0)

    # --- check 6: frame by frame from the C press
    e.unserialize(S0)
    cnt = counters(e) if full else []
    e.unserialize(S0)
    snd.rms, snd.on = [], True
    for _ in range(60):
        e.run(1)
    before = list(snd.rms)
    e.unserialize(S0)
    snd.rms = []
    keep = {}
    runs, qr_im, qr_keys = run_kinds(e, 600, ["C"], 4, stats_im, menu_im, S.MENU_CROP, keep)
    snd.on = False
    for f, im in keep.get("after_blank", [])[:6]:
        im.save(out / f"{tag}_c6_frame{f + 1:03d}.png")
    rms = list(snd.rms)
    res["check6_frames"] = dict(runs=[dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in runs],
                                note="frame 1 is the first frame with C held (held 4 frames)")
    if runs[-1][0] != "qr":
        res["fault"] = f"no code 600 frames after C: the screen is '{runs[-1][0]}'"
        qr_im.save(out / f"{tag}_after_C_no_code.png")
        return res
    first_change = next((f for k, f, n in runs if k != "stats"), None)
    final_key = key(qr_im)
    complete = next(f for kk, f in qr_keys if kk == final_key)
    blank = [(f, n) for k, f, n in runs if k == "blank"]
    res["check6_frames"].update(first_frame_not_stats=first_change + 1, first_frame_complete_code=complete + 1,
                                frames_from_press_to_complete=complete + 1,
                                frames_not_stats_before_complete=complete - first_change,
                                blank_frames=sum(n for f, n in blank), distinct_qr_pictures=len(qr_keys),
                                blank_colours=[list(c) for c in keep.get("blank_colours", [])],
                                frames_kept=[f + 1 for f, _ in keep.get("after_blank", [])[:6]])
    import numpy as np
    seg = lambda a, b: dict(frames=b - a, mean=round(float(np.mean(rms[a:b])), 1), sd=round(float(np.std(rms[a:b])), 1),
                            min=round(float(np.min(rms[a:b])), 1)) if b > a else None      # noqa: E731
    res["check6_sound_rms"] = dict(stats_page_60_frames=dict(mean=round(float(np.mean(before)), 1), sd=round(float(np.std(before)), 1)),
                                   press_to_complete=seg(0, complete), code_shown=seg(complete, 600))
    ramq = ram_bytes(e)
    if cnt:
        e2 = [i for i in cnt if ramq[i] != ram0[i]]
        res["check6_frame_counters"] = dict(on_stats_page=ranges(0xFF0000 + i for i in cnt),
                                            changed_by_the_time_the_code_shows=ranges(0xFF0000 + i for i in e2))
        s1 = ram_bytes(e)
        e.run(10)
        s2 = ram_bytes(e)
        res["check6_frame_counters"]["advance_in_10_frames_with_code_up"] = {f"${0xFF0000 + i:X}": (s2[i] - s1[i]) & 0xFF for i in cnt}
    SQ = e.serialize()

    # --- check 1: the code
    qr_im.save(out / f"qr_{tag}.png")
    res["check1_code"] = decode_png(out / f"qr_{tag}.png")
    res["check1_payload_against_ram"] = payload_against_ram(res["check1_code"].get("payload_base45_hex"), fields, ids, data)
    for row in res["check1_payload_against_ram"].get("sections", []):     # a section no known field equals: where
        if not row["equals_ram"] and row["length"] == 52:                 # its two halves sit in work RAM, if anywhere
            d = bytes.fromhex(row["data_hex"])
            row["found_in_ram"] = {side: ([f"${0xFF0000 + i:X}" for i in range(0x10000 - 26) if ram0[i:i + 26] == half][:8]
                                          if any(half) else "all zero: not searched")
                                   for side, half in (("home half", d[:26]), ("away half", d[26:]))}
    res["qr_ram_changed_bytes"] = sum(1 for i in range(*QR_RAM) if ramq[i] != ram0[i])
    res["ram_changed_outside_qr_ram_while_code_up"] = ram_diff(ram0, ramq)

    # --- check 2
    res["check2_screen"] = qr_screen_report(e)
    if not full:
        return res

    # --- leaving the code with each button
    leave = {}
    for b in ("A", "B", "C", "START"):
        e.unserialize(SQ)
        r2, im, _ = run_kinds(e, 300, [b], 4, stats_im, menu_im, S.MENU_CROP)
        leave[b] = dict(runs=[dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in r2], ends_at=r2[-1][0])
        im.save(out / f"{tag}_after_code_{b}.png")
    res["leaving_the_code"] = leave

    # --- check 4: the QR path against the same state without C
    res["check4_after"] = check4(e, S, S0, ctx, out, tag, stats_im, menu_im)

    # --- C held, C twice, C with the other team shown
    e.unserialize(S0)
    r3, im, _ = run_kinds(e, 600, ["C"], 600, stats_im, menu_im, S.MENU_CROP)
    held = dict(runs=[dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in r3][:20])
    r3b, im, _ = run_kinds(e, 200, [], 0, stats_im, menu_im, S.MENU_CROP)
    held["after_release"] = [dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in r3b][:8]
    im.save(out / f"{tag}_C_held_600_then_released.png")
    res["C_held_600_frames"] = held
    e.unserialize(S0)
    seq = []
    for step in range(4):
        r4, im, _ = run_kinds(e, 150, ["C"], 4, stats_im, menu_im, S.MENU_CROP)
        seq.append(dict(press=step + 1, kinds=[k for k, f, n in r4], ends_at=r4[-1][0]))
    res["C_pressed_every_150_frames"] = seq
    e.unserialize(S0)
    e.run(4, hold=["A"])
    _, other = settle(e, 300, 20)
    r5, im, _ = run_kinds(e, 600, ["C"], 4, other, menu_im, S.MENU_CROP)
    im.save(out / f"qr_{tag}_other_team.png")
    d5 = decode_png(out / f"qr_{tag}_other_team.png") if r5[-1][0] == "qr" else dict(ok=False, fault=f"screen is {r5[-1][0]}")
    res["C_with_other_team_shown"] = dict(ends_at=r5[-1][0], decodes=d5.get("ok"),
                                          same_text=d5.get("text") == res["check1_code"].get("text"),
                                          same_picture=key(im) == final_key)
    return res


def vram_regions(cv, qv):
    """Where two VRAMs differ: pattern tiles (below the lowest table) by number, each table by bytes and columns."""
    lay = layout(cv[4])
    tables = {"plane B table": lay["plane_b"], "plane A table": lay["plane_a"], "window table": lay["window"],
              "sprite table": lay["sat"], "hscroll table": lay["hscroll"]}
    first = min(v for v in tables.values() if v)
    d = [i for i in range(0x10000) if cv[1][i] != qv[1][i]]
    out = dict(bytes_differing=len(d), pattern_tiles_differing=ranges({i // 32 for i in d if i < first}),
               lowest_table=f"${first:X}")
    order = sorted((v, k) for k, v in tables.items())
    for i in d:
        if i < first:
            continue
        name = [k for v, k in order if v <= i][-1]
        r = out.setdefault(name, dict(bytes=0, columns=set(), rows=set()))
        r["bytes"] += 1
        if "plane" in name or "window" in name:
            off = (i - tables[name]) // 2
            w = lay["plane_w"] if "plane" in name else (64 if lay["h40"] else 32)
            r["columns"].add(off % w)
            r["rows"].add(off // w)
    for k, r in out.items():
        if isinstance(r, dict):
            r["columns"] = ranges(r["columns"])
            r["rows"] = ranges(r["rows"])
    return out


def check4(e, S, S0, ctx, out, tag, stats_im, menu_im):
    """Check 4. Two paths from the same state (Player Stats shown after the game): the control waits, the other
    presses C; both press START n_q frames in and are compared 120 frames later (the menu): picture, colour memory,
    registers, VRAM, work RAM. The lag: how many frames earlier the control's work RAM (stack apart) matches the QR
    path's best. Then the QR path is run that many frames on and the two go in step: Player Stats again, Game Stats,
    Scoring Summary, the wait in the menu (NHL '94: other games' highlights), Exit Game; every picture compared."""
    n_q = 600
    STACK = 0xFC00 if S is Sys95 else 0xFE00             # addresses from here up: the stack (counted apart)
    e.unserialize(S0)
    e.run(n_q)
    e.run(4, hold=["START"])
    hist = []
    for f in range(116):
        e.run(1)
        hist.append(ram_bytes(e))
    c_ser, c_im, c_ram, c_v = e.serialize(), None, hist[-1], vdp(e)
    c_im = image(e)
    e.unserialize(S0)
    e.run(4, hold=["C"])
    e.run(n_q - 4)
    e.run(4, hold=["START"])
    e.run(116)
    q_ser, q_ram, q_v = e.serialize(), ram_bytes(e), vdp(e)
    q_im = image(e)
    c4 = dict(frames_before_exit=n_q, exit_button="START", compared_frames_after_exit=120,
              control_after_exit=kind(c_im, stats_im, menu_im, S.MENU_CROP), qr_after_exit=kind(q_im, stats_im, menu_im, S.MENU_CROP))
    c_im.save(out / f"{tag}_c4_control_menu.png")
    q_im.save(out / f"{tag}_c4_qr_menu.png")
    c4["menu_picture"] = diff_pixels(c_im, q_im)
    c4["cram_equal_at_menu"] = bytes(c_v[2]) == bytes(q_v[2])
    c4["cram_differences_at_menu"] = [dict(index=i, control=colour(c_v[2], i), qr=colour(q_v[2], i)) for i in range(64)
                                      if colour(c_v[2], i) != colour(q_v[2], i)]
    c4["registers_equal_at_menu"] = bytes(c_v[4][:24]) == bytes(q_v[4][:24])
    c4["registers_control"], c4["registers_qr"] = bytes(c_v[4][:24]).hex(), bytes(q_v[4][:24]).hex()
    c4["vsram_equal_at_menu"] = bytes(c_v[3]) == bytes(q_v[3])
    c4["vram_at_menu"] = vram_regions(c_v, q_v)
    c4["work_ram_differences_at_menu"] = ram_diff(c_ram, q_ram)
    c4["qr_ram_differences_at_menu"] = sum(1 for i in range(*QR_RAM) if c_ram[i] != q_ram[i])
    # the lag: for the bytes that differ (the stack and the QR RAM apart), how many frames earlier the control held
    # the QR path's values
    d0 = [i for i in range(STACK) if not QR_RAM[0] <= i < QR_RAM[1] and c_ram[i] != q_ram[i]]
    best = (0, 0)
    for k in range(1, len(hist)):
        n = sum(1 for i in d0 if hist[-1 - k][i] == q_ram[i])
        if n > best[0]:
            best = (n, k)
    n, k = best
    h = hist[-1 - k]
    left = [i for i in d0 if h[i] != q_ram[i]]
    c4["lag"] = dict(differing_bytes_below_the_stack=len(d0), frames=k, bytes_explained=n,
                     note="of the bytes differing 120 frames after the exit press, how many held the QR path's value in the control k frames earlier (the k that explains most)",
                     explained=ranges(0xFF0000 + i for i in d0 if h[i] == q_ram[i])[:40],
                     not_explained=[dict(addr=f"${0xFF0000 + i:X}", control=c_ram[i], control_k_earlier=h[i], qr=q_ram[i]) for i in left[:40]],
                     stack_bytes_differing=sum(1 for i in range(STACK, 0x10000) if c_ram[i] != q_ram[i]))
    k = 0                                                # in step from the same frame: the game's own state is not behind

    def walk(ser, extra):
        lowload.breathe()
        e.unserialize(ser)
        e.run(extra)
        shots = [("menu", image(e))]
        for name in ("player", "game", "scoring"):
            what = (0, 2) if (S is Sys95 and name == "scoring") else name
            if S is Sys94:
                goto94(e, ITEMS94[ctx][what])
            else:
                goto95(e, *(what if isinstance(what, tuple) else ITEMS95[what]))
            e.run(4, hold=["C"])
            e.run(296)
            shots.append((name, image(e)))
            if name == "player":
                shots.append(("player_vdp", vdp(e)))
            e.run(4, hold=["START"])
            e.run(116)
            shots.append((name + "_back", image(e)))
        for t in range(24):                              # the wait in the menu (other games' highlights on NHL '94)
            e.run(100)
            shots.append((f"wait{t:02d}", image(e)))
        ensure_menu(e, S, None)
        if S is Sys94:
            goto94(e, 0)
        else:
            goto95(e, e.b(S.TAB), 0)
        shots.append(("ram_before_exit_game", ram_bytes(e)))
        e.run(4, hold=["C"])
        for t in range(12):
            e.run(100)
            shots.append((f"exit{t:02d}", image(e)))
        return shots
    cw = walk(c_ser, 0)
    qw = walk(q_ser, k)
    pics, bad = {}, []
    for (name, a), (_, b) in zip(cw, qw):
        if name == "player_vdp":
            c4["player_stats_again"] = dict(cram_equal=bytes(a[2]) == bytes(b[2]), registers_equal=bytes(a[4][:24]) == bytes(b[4][:24]),
                                            vram=vram_regions(a, b))
            continue
        if name == "ram_before_exit_game":
            c4["work_ram_differences_in_step_before_exit_game"] = ram_diff(a, b)
            continue
        d = diff_pixels(a, b)
        pics[name] = d
        if not d["same"] or name in ("menu", "player", "game", "scoring", "wait12", "wait20", "exit03", "exit08"):
            a.save(out / f"{tag}_c4_control_{name}.png")
            b.save(out / f"{tag}_c4_qr_{name}.png")
        if not d["same"]:
            bad.append(name)
    c4["in_step_pictures"] = pics
    c4["in_step_pictures_differing"] = bad
    c4["in_step_pictures_compared"] = len(pics)
    return c4


def check_no_qr(rom, out, tag, ctx, what="player", resume=True, label=None):
    """Check 5: a stats page where C must do nothing. From OUT/<tag>.state: the page opened; 240 frames with C pressed
    against 240 without; the build's RAM; then A (switch teams) and START (leave), and play going on."""
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    e.unserialize((out / f"{tag}.state").read_bytes())
    ids = S.ids(e)
    res = dict(state=tag, page=str(what), gsp=e.w(S.GSP), clock=e.w(S.CLOCK))
    label = label or f"{tag}_{what}"
    if ctx == "live":
        res["paused"] = pause(e, S)
    else:
        ensure_menu(e, S, ids)
        e.run(30)
    ok, menu_im, stats_im, n_open = open_page(e, S, ctx, what)
    stats_im.save(out / f"c5_{label}_page.png")
    menu_im.save(out / f"c5_{label}_menu.png")
    res.update(item_found=ok, opened=kind(stats_im, None, menu_im, S.MENU_CROP) != "menu", highlight_flag=S.highlight(e))
    S1 = e.serialize()
    r0 = ram_bytes(e)
    runs_n, im_n, _ = run_kinds(e, 240, [], 0, stats_im, menu_im, S.MENU_CROP)
    e.unserialize(S1)
    runs_c, im_c, _ = run_kinds(e, 240, ["C"], 4, stats_im, menu_im, S.MENU_CROP)
    im_c.save(out / f"c5_{label}_after_C.png")
    r1 = ram_bytes(e)
    res["without_C"] = [dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in runs_n]
    res["with_C"] = [dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in runs_c]
    res["same_picture_after_240_frames"] = diff_pixels(im_n, im_c)
    res["unchanged_by_C"] = [k for k, f, n in runs_c] == ["stats"] and [k for k, f, n in runs_n] == ["stats"]
    res["qr_ram_changed_bytes"] = sum(1 for i in range(*QR_RAM) if r0[i] != r1[i])
    # C held a long time
    e.unserialize(S1)
    runs_h, _, _ = run_kinds(e, 300, ["C"], 300, stats_im, menu_im, S.MENU_CROP)
    res["with_C_held_300"] = [dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in runs_h][:10]
    # A and START after the C
    e.unserialize(S1)
    e.run(4, hold=["C"])
    e.run(60)
    e.run(4, hold=["A"])
    _, im_a = settle(e, 300, 20)
    im_a.save(out / f"c5_{label}_after_A.png")
    res["A_changes_the_page"] = key(im_a) != key(stats_im)
    e.run(4, hold=["START"])
    e.run(116)
    im_s = image(e)
    im_s.save(out / f"c5_{label}_after_START.png")
    res["START_returns_to_menu"] = kind(im_s, stats_im, menu_im, S.MENU_CROP) == "menu"
    if resume:
        if S is Sys94:
            goto94(e, 0)
        else:
            goto95(e, e.b(S.TAB), 0)
        g0, c0 = e.w(S.GSP), e.w(S.CLOCK)
        e.run(4, hold=["C"])
        seen = []
        for k in range(40):
            e.run(60)
            seen.append((e.w(S.GSP), e.w(S.CLOCK)))
        res["resume"] = dict(before=[g0, c0], gsp_clock_each_second=seen[::4],
                             clock_ran=any(seen[i][1] < seen[i - 1][1] for i in range(1, len(seen))))
        image(e).save(out / f"c5_{label}_resumed.png")
    return res


def buttons(rom, out, tag="end", ctx="end"):
    """What each button does on the after-game Player Stats page (for a retail control beside a QR build)."""
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    e.unserialize((out / f"{tag}.state").read_bytes())
    ensure_menu(e, S, S.ids(e))
    e.run(30)
    ok, menu_im, stats_im, _ = open_page(e, S, ctx, "player")
    stats_im.save(out / f"{tag}_player_stats.png")
    S0 = e.serialize()
    res = {}
    for b in ("A", "B", "C", "START"):
        e.unserialize(S0)
        r, im, _ = run_kinds(e, 300, [b], 4, stats_im, menu_im, S.MENU_CROP)
        im.save(out / f"{tag}_button_{b}.png")
        res[b] = [dict(kind=k, first_frame=f + 1, frames=n) for k, f, n in r][:8]
    lay = layout(vdp(e)[4])
    e.unserialize(S0)
    T = screen_tiles(e)
    res["stats_screen_layout"] = T["lay"]
    return res


def highlight(rom, out, tag="end"):
    """Check 5 (d), NHL '94: another game's highlight (gmode $FFC2EA bit 4; the team structs hold that game). From
    OUT/<tag>.state the menu is left alone until the flag is up; then each button in turn: what the screen does, the
    flag and the team ids every 20 frames; then Player Stats is asked for (line 2, C) and C pressed on what shows."""
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    e.unserialize((out / f"{tag}.state").read_bytes())
    ids = S.ids(e)
    f = 0
    while not S.highlight(e) and f < 6000:
        e.run(1)
        f += 1
    res = dict(state=tag, game_ids=list(ids), frames_until_flag=f, flag=S.highlight(e))
    if not S.highlight(e):
        res["note"] = "the flag never came up in 6000 frames"
        return res
    e.run(200)
    res["ids_during_highlight"] = list(S.ids(e))
    H0 = e.serialize()
    image(e).save(out / f"hl_{tag}_playing.png")
    for b in ("START", "A", "B", "C", "none"):
        e.unserialize(H0)
        log = []
        e.run(4, hold=[] if b == "none" else [b])
        for k in range(15):
            e.run(20)
            im = image(e)
            log.append(dict(frame=20 * (k + 1) + 4, flag=S.highlight(e), ids=list(S.ids(e)), width=im.size[0], item=e.w(S.ITEM)))
        im.save(out / f"hl_{tag}_after_{b}.png")
        r = dict(after_button=[log[0], log[4], log[-1]])
        if b != "none":
            goto94(e, 2)
            menu = image(e)
            e.run(4, hold=["C"])
            _, page = settle(e)
            page.save(out / f"hl_{tag}_after_{b}_page.png")
            r["player_stats_asked"] = dict(flag=S.highlight(e), ids=list(S.ids(e)), picture=list(page.size),
                                          changed_from_menu=key(page) != key(menu))
            runs, im, _ = run_kinds(e, 300, ["C"], 4, page, None, None)
            im.save(out / f"hl_{tag}_after_{b}_page_C.png")
            r["C_on_it"] = [dict(kind=k, first_frame=ff + 1, frames=n) for k, ff, n in runs][:8]
            r["flag_after_C"] = S.highlight(e)
            if runs[-1][0] == "qr":
                r["code"] = decode_png(out / f"hl_{tag}_after_{b}_page_C.png")
                r["numbers_in_ram_then"] = numbers(e, S, data)
        res[b] = r
    return res


def report(out):
    """A short reading of OUT/results.json."""
    r = json.loads((out / "results.json").read_text())
    j = lambda v, n=400: json.dumps(v, default=str)[:n]            # noqa: E731
    for name, v in r.items():
        print(f"=== {name}")
        if name == "end":
            for k in ("rom", "crc", "system", "fault", "player_stats_opened", "A_switches_teams", "check6_frames",
                      "check6_sound_rms", "check6_frame_counters", "qr_ram_changed_bytes", "leaving_the_code",
                      "C_held_600_frames", "C_pressed_every_150_frames", "C_with_other_team_shown"):
                if k in v:
                    print(f"{k}: {j(v[k], 900)}")
            c = v.get("check1_code") or {}
            print("check1:", j({k: c.get(k) for k in ("ok", "stage", "fault", "box", "quiet_zone_pixels", "quiet_zone_modules",
                                                      "outside_uniform", "outside_colours", "version", "level", "mask",
                                                      "blocks", "rs_bad_blocks", "segments", "bits_used", "capacity_bits")}, 900))
            print("text:", c.get("text"))
            pr = v.get("check1_payload_against_ram") or {}
            print("payload against RAM:", j({k: x for k, x in pr.items() if k != "sections"}, 900))
            for row in pr.get("sections") or []:
                print("   section", j(row, 500))
            print("qr RAM nonzero before C:", v.get("qr_ram_nonzero_bytes_before_C"))
            print("payload:", c.get("payload_base45_hex"))
            n = v.get("numbers_in_ram") or {}
            print("ram:", j({k: n.get(k) for k in ("team_ids", "scoring_summary", "penalty_summary")}, 3000))
            for side, t in (n.get("teams") or {}).items():
                print(f" {side}:", j({k: x for k, x in t.items() if k != "players"}, 900))
                for pl in t["players"]:
                    print("   ", j(list(pl.values()), 200))
            c2 = v.get("check2_screen") or {}
            print("check2:", j({k: x for k, x in c2.items() if k != "palette_lines"}, 1800))
            for pg in v.get("check3_tiles_before_C") or []:
                print("check3:", pg["page"], "| with data", pg["tiles_with_data_count"], "| pixels changed when blanked",
                      pg["pixels_changed_when_blanked"].get("pixels"), "|",
                      "; ".join(f"{k.split(':')[0]} {x['cells_showing_data']} cells {x['tiles_with_data']}"
                                for k, x in pg.items() if "visible cells" in k and x["cells"]))
            c4 = v.get("check4_after") or {}
            for k, x in c4.items():
                if k == "in_step_pictures":
                    continue
                print(f"check4 {k}: {j(x, 700)}")
        else:
            print(j(v, 1500))


def pregame94(rom, out):
    """NHL '94, from a playoff game's end.state: Exit Game (the Playoff Stats page comes by itself: kept as
    OUT/exit.state after 300 frames), START through the tree and the matchup to the next game's menu (pregame.state),
    every line of that menu photographed."""
    S = Sys94
    e = Emu(rom)
    e.unserialize((out / "end.state").read_bytes())
    ensure_menu(e, S, S.ids(e))
    e.run(30)
    goto94(e, 0)
    (out / "exitgame.state").write_bytes(e.serialize())       # the menu on Exit Game: C opens what follows
    e.run(4, hold=["C"])
    e.run(600)
    image(e).save(out / "after_exit_game.png")
    for _ in range(5):
        e.run(4, hold=["START"])
        e.run(200)
    (out / "pregame.state").write_bytes(e.serialize())
    shots = []
    for k in range(10):
        q = out / f"pregame_item{e.w(S.ITEM):02d}_{k}.png"
        image(e).save(q)
        shots.append(q)
        press(e, "DOWN")
    sheet(shots, out / "pregame_sheet.png", 5)
    print("pregame: gsp", e.w(S.GSP), "clock", e.w(S.CLOCK), flush=True)


def stress(rom, out):
    """How much the code holds. From OUT/end.state with Player Stats shown, the summaries and counts are written
    larger in RAM (made-up entries: this tests the encoder's room, not the game), then C: does a code come, does it
    decode, do its sections equal RAM, is anything past $FFE503 written, does START still leave."""
    data = Path(rom).read_bytes()
    S = system(data)
    e = Emu(rom)
    e.unserialize((out / "end.state").read_bytes())
    ids = S.ids(e)
    ensure_menu(e, S, ids)
    e.run(30)
    ok, menu_im, stats_im, _ = open_page(e, S, "end", "player")
    S0 = e.serialize()
    res = []
    for label, n, fill in (("as played", 0, False), ("10 goals, 10 penalties", 10, False), ("20, 20", 20, False),
                           ("30, 30", 30, False), ("40, 40", 40, False), ("60, 60", 60, False),
                           ("as played, every per-player count non-zero", 0, True),
                           ("20, 20, every per-player count non-zero", 20, True),
                           ("60, 60, every per-player count non-zero", 60, True)):
        e.unserialize(S0)
        if n:
            for k in range(n):
                a = S.SCORSUM + 2 + 6 * k
                when = (k % 3) << 14 | (5 * k + 1)
                for i, v in enumerate((when >> 8, when & 0xFF, (0x80 if k & 1 else 0) | 2, (k * 7) % 20 + 1,
                                       (k * 3) % 20 + 1, 0xFF if k % 2 else (k * 5) % 20 + 1)):
                    e.setb(a + i, v)
                a = S.PENSUM + 2 + 4 * k
                for i, v in enumerate((when >> 8, when & 0xFF, (0x80 if k & 1 else 0) | (0x12 + 2 * (k % 8)), k % 20 + 1)):
                    e.setb(a + i, v)
            e.setw(S.SCORSUM, 6 * n)
            e.setw(S.PENSUM, 4 * n)
        if fill:
            for base in (S.H, S.A):
                for off in (S.GOALS, S.ASSISTS, S.SHOTS, S.B1, S.B2):
                    for i in range(26):
                        e.setb(base + off + i, (i * 7 + off) % 250 + 1)
                for i in range(26):
                    e.setw(base + S.TOI + 2 * i, 300 + 13 * i)
        fields = ram_fields(e, S)
        r0 = ram_bytes(e)
        runs, im, _ = run_kinds(e, 900, ["C"], 4, stats_im, menu_im, S.MENU_CROP)
        r1 = ram_bytes(e)
        name = "stress_" + label.replace(",", "").replace(" ", "_")
        im.save(out / f"{name}.png")
        row = dict(case=label, kinds=[(k, nn) for k, f, nn in runs][:10], ends_at=runs[-1][0],
                   raw_bytes_in_these_ram_fields=sum(len(v) for kk, v in fields.items() if "earlier builds" not in kk),
                   ram_changed_past_qr_ram=ranges(0xFF0000 + i for i in range(QR_RAM[1], 0xE800) if r0[i] != r1[i])[:20],
                   ram_changed_before_qr_ram=ranges(0xFF0000 + i for i in range(0xDE00, QR_RAM[0]) if r0[i] != r1[i])[:20])
        if runs[-1][0] == "qr":
            d = decode_png(out / f"{name}.png")
            pr = payload_against_ram(d.get("payload_base45_hex"), fields, ids, data)
            row.update(decodes=d.get("ok"), stage=d.get("stage"), fault=d.get("fault"), rs_bad_blocks=d.get("rs_bad_blocks"),
                       characters=(d.get("segments") or [{}])[0].get("count"), bits_used=d.get("bits_used"),
                       capacity_bits=d.get("capacity_bits"), payload_bytes=len(d.get("payload_base45_hex") or "") // 2,
                       bytes_after_zero_runs=pr.get("bytes_after_zero_runs"), sections_fault=pr.get("fault"),
                       sections_matching_ram=pr.get("sections_matching_ram"), sections_total=pr.get("sections_total"),
                       sections_not_matching=[(x["id"], x["length"]) for x in pr.get("sections", []) if not x["equals_ram"]],
                       sections_present=[x["id"] for x in pr.get("sections", [])], text=d.get("text"))
            cut = []
            for x in pr.get("sections", []):               # a summary cut short: its count byte and whether the entries
                if not x["equals_ram"] and x["id"] in ("$20", "$21"):      # are the first ones of RAM's
                    sec = bytes.fromhex(x["data_hex"])
                    ram = fields["scoring summary: its count, then its entries" if x["id"] == "$20" else
                                 "penalty summary: its count, then its entries"]
                    size = 6 if x["id"] == "$20" else 4
                    cut.append(dict(id=x["id"], count_byte=sec[0], entries_held=(len(sec) - 1) // size, ram_count=ram[0],
                                    entries_are_rams_first=ram[1:len(sec)] == sec[1:],
                                    entries_are_rams_last=ram[len(ram) - (len(sec) - 1):] == sec[1:]))
            row["summaries_cut_short"] = cut
        r2, im2, _ = run_kinds(e, 300, ["START"], 4, stats_im, menu_im, S.MENU_CROP)
        row["after_START"] = r2[-1][0]
        res.append(row)
        print(json.dumps({k: v for k, v in row.items() if k != "text"}), flush=True)
    return res


# ---------------------------------------------------------------------------------------------- the summaries' counts
# (2026-12-12, second round: the web page's "a summary was cut" note compares the scoring summary's count with the
# goals by period and the penalty summary's count with the teams' penalties words)
T_NAMES = ("goal_log", "pen_log", "pens_h", "pens_a", "pim_h", "pim_a", "score_h", "score_a", "perg_h", "perg_a",
           "pshots_h", "pshots_a", "psgoals_h", "psgoals_a")
PENBUF = {"NHL 94": 0xC3A4, "NHL 95": 0xBFCE}
SEED = {"NHL 94": 0xD066, "NHL 95": 0xCC6A}
GOAL_CAP, PEN_CAP = 0x168, 0xEC                       # the game's own limits (collide94 / goal95, penalty94 / penalty95)


class Track:
    """The counts the note compares, read every frame; every change kept as an event (never a state)."""
    def __init__(self, e, S):
        import numpy as np
        self.e, self.S, self.events, self.last, self.buf, self.gsp = e, S, [], None, [], None
        self.pb = PENBUF[S.name]
        self.dp = 0xC300 if S is Sys94 else 0xBF06      # DelayedPen's first byte / NHL '95 sflags9: bits 1, 2 a team's
        self.ram = np.frombuffer(e.ram, np.uint8)       # call waiting for the whistle
        self.rows = [(b + off + np.arange(26)) ^ 1 for off in (S.B1, S.B2) for b in (S.H, S.A)]   # b1 h, a; b2 h, a
        self.chk = None

    def checks(self):
        return [self.e.w(self.S.H + 0x10), self.e.w(self.S.A + 0x10)], [self.ram[ix].copy() for ix in self.rows]

    def snap(self):
        e, S = self.e, self.S
        w = e.w
        return (w(S.SCORSUM), w(S.PENSUM), w(S.H + 6), w(S.A + 6), w(S.H + 8), w(S.A + 8), w(S.H + 0xC), w(S.A + 0xC),
                sum(w(S.H + S.PERG + 2 * p) for p in range(4)), sum(w(S.A + S.PERG + 2 * p) for p in range(4)),
                w(S.H + S.PERG + 0x1E), w(S.A + S.PERG + 0x1E), w(S.H + S.PERG + 0x20), w(S.A + S.PERG + 0x20))

    def penbuf(self):
        """PenBuf: (code, record, not yet logged) per entry (the game's own calls and stoppages waiting)."""
        out = []
        for i in range(32):
            v = self.e.w(self.pb + 2 * i)
            if not v:
                break
            out.append([v >> 8, v & 0x7F, v >> 7 & 1])
        return out

    def step(self, frame):
        e, S = self.e, self.S
        now, buf, gsp = self.snap(), self.penbuf(), e.w(S.GSP)
        if self.last is None:
            self.last, self.buf, self.gsp, self.chk = now, buf, gsp, self.checks()
            return
        ev = {}
        if now != self.last:
            ev["ch"] = {T_NAMES[i]: [self.last[i], now[i]] for i in range(len(now)) if now[i] != self.last[i]}
            if now[0] != self.last[0] and 6 <= now[0] <= GOAL_CAP:
                a = S.SCORSUM + 2 + now[0] - 6
                ev["goal_entry"] = bytes(e.b(a + i) for i in range(6)).hex()
            if now[1] != self.last[1] and 4 <= now[1] <= PEN_CAP:
                ev["pen_entries"] = [bytes(e.b(S.PENSUM + 2 + k + i) for i in range(4)).hex()
                                     for k in range(max(self.last[1], 0), now[1], 4)]
            if now[1] == self.last[1] and (now[2] != self.last[2] or now[3] != self.last[3]):
                ev["slot_past_count"] = bytes(e.b(S.PENSUM + 2 + now[1] + i) for i in range(4)).hex()
        new = [x for x in buf if x[0] >= 0x10 and x[:2] not in [y[:2] for y in self.buf]]
        if new:
            ev["called"] = new
        words, rows = self.checks()
        if self.chk is not None and (words != self.chk[0] or any((a != b).any() for a, b in zip(rows, self.chk[1]))):
            ev["chk"] = dict(words=[words[i] - self.chk[0][i] for i in (0, 1)],
                             who=[[[int(i), int(a[i]) - int(b[i])] for i in (a != b).nonzero()[0]] for a, b in zip(rows, self.chk[1])],
                             ice=[[e.b(S.BASE + S.SZ * k + 0x66), e.b(S.BASE + S.SZ * k + 0x35)] for k in range(12)],
                             stopped=e.b(0xC2EA if S is Sys94 else 0xBEF0) & 1)     # gmode bit 0: play is stopped
        self.chk = (words, rows)
        dp = e.b(self.dp) & 6
        if gsp != self.gsp:
            ev["gsp"] = [self.gsp, gsp]
        if ev:
            ev.update(f=frame, p=gsp, c=e.w(S.CLOCK), buf=buf, dp=dp)
            self.events.append(ev)
        self.last, self.buf, self.gsp = now, buf, gsp

    def final(self, rom):
        e, S = self.e, self.S
        goals, pens = summaries(e, S)
        out = dict(zip(T_NAMES, self.snap()))
        out.update(gsp=e.w(S.GSP), clock=e.w(S.CLOCK), ids=list(S.ids(e)),
                   goal_entries=[g["raw"] for g in goals], pen_entries=[p["raw"] for p in pens],
                   perg=[[e.w(b + S.PERG + 2 * p) for p in range(4)] for b in (S.H, S.A)],
                   checks=[e.w(S.H + 0x10), e.w(S.A + 0x10)],
                   b1=[bytes(e.b(b + S.B1 + i) for i in range(26)).hex() for b in (S.H, S.A)],
                   b2=[bytes(e.b(b + S.B2 + i) for i in range(26)).hex() for b in (S.H, S.A)])
        return out


def poke_list(arg):
    """'D056:2,F080:1' -> [(0xD056, 2), (0xF080, 1)] (words)."""
    return [(int(a, 16), int(v, 0)) for a, v in (x.split(":") for x in arg.split(",") if x)]


def prefill(e, S, goals, pens):
    """Made-up entries so the logs start nearly full (the limits, in play): period 1, 0:01, home."""
    for k in range(goals):
        for i, v in enumerate((0, 1, 2, 1, 0xFF, 0xFF)):
            e.setb(S.SCORSUM + 2 + 6 * k + i, v)
    for k in range(pens):
        for i, v in enumerate((0, 1, 0x1E, 1)):
            e.setb(S.PENSUM + 2 + 4 * k + i, v)
    if goals:
        e.setw(S.SCORSUM, 6 * goals)
    if pens:
        e.setw(S.PENSUM, 4 * pens)


def census94(rom, n, out, opt):
    import gen_ot_check as G
    S = Sys94
    e = Emu(rom)
    G.to_setup(e, out)
    sets = [(0xD050, opt.get("perlen", 0)), (0xD056, opt.get("pen", 2)), (0xD058, opt.get("lines", n & 1))]
    if opt.get("mode") is not None:
        sets.append((G.PLAYMODE, opt["mode"]))
    sets += opt.get("setw", [])
    for a, v in sets:
        e.setw(a, v)
    if not G.into_play(e):
        return dict(game=n, error="never reached play")
    for a, v in opt.get("setw", []):                    # options held in RAM: set again once play has begun
        e.setw(a, v)
    seed = (0x2545F491 * (n + 1)) & 0xFFFFFFFF or 1
    e.setl(SEED[S.name], seed)
    pads, ids = (e.w(S.CONT1), e.w(S.CONT2)), S.ids(e)
    if opt.get("prefill"):
        prefill(e, S, *opt["prefill"])
    tr = Track(e, S)
    frame, still, last, top, ended = 0, 0, None, 0, False
    shootout, so_key, so_clock, so_run, cut = None, None, None, False, False
    while frame < 60 * 60 * 90:
        ours = S.ids(e) == ids and not S.highlight(e)
        so = ours and e.b(0xC2FA) & 1                    # gmode2 bit 0: a shootout (the season-shootout builds)
        if so and not shootout:
            shootout, so_clock = dict(frame=frame, before=dict(zip(T_NAMES, tr.snap())), attempts=[]), e.w(0xD454)
        if so:
            so_run = so_run or e.w(0xD454) != so_clock   # its clock has run: START would now open the pause menu
            if (e.w(0xD578), e.w(0xD594)) != so_key:
                so_key = (e.w(0xD578), e.w(0xD594))
                shootout["attempts"].append(dict(round=so_key[0], team="home" if so_key[1] == 0 else "away",
                                                 goals_before=[e.w(0xD574), e.w(0xD576)]))
        if shootout and ours and not so and "after" not in shootout:
            shootout.update(after=dict(zip(T_NAMES, tr.snap())), shootout_goals=[e.w(0xD574), e.w(0xD576)], end_frame=frame)
        if opt.get("otcut") and not cut and ours and e.w(S.GSP) == 3 and S.in_play(e) and 5 < e.w(S.CLOCK) < 590 and not so:
            e.setw(S.CLOCK, 3)                           # the overtime cut short (a tie goes on to the shootout)
            cut = True
        if frame % 60 == 0:
            c = e.w(S.CLOCK)
            if ours and S.in_play(e) and c > 2:
                pads_off(e, S)
            elif ours and c <= 2:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
            still = still + 1 if c == last else 0
            last = c
            for a, v in opt.get("holdb", []):
                e.setb(a, v)
        if ours:
            tr.step(frame)
            g = e.w(S.GSP)
            if g > top:
                top = g
                if g >= 4:
                    ended = True
                    break
        e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 and not (so and so_run) else [])
        frame += 1
        if frame % 6000 == 0:
            lowload.breathe()
    at_end = tr.final(rom)
    at_end["shootout"] = shootout
    at_end["ot_cut"] = cut
    e.run(300)
    later = tr.final(rom) if S.ids(e) == ids and not S.highlight(e) else None
    if later:
        later.update(shootout=shootout, ot_cut=cut)
    return dict(game=n, rom=Path(rom).name, system=S.name, seed=seed, frames=frame, ended=ended, pads=list(pads),
                options={f"${a:04X}": e.w(a) for a, _ in sets}, prefill=opt.get("prefill"),
                end=at_end, same_300_frames_later=None if later is None else later == at_end,
                later_differs={k: [at_end[k], later[k]] for k in at_end if later and later[k] != at_end[k]}, events=tr.events)


def census95(rom, n, out, opt):
    import gen95_lines95_check as L
    S = Sys95
    home, away = (3 * n) % 26, (7 * n + 5) % 26
    if away == home:
        away = (away + 1) % 26
    if opt.get("teams"):
        home, away = opt["teams"]
    e = L.start(rom, home, away, opt.get("lines", 1), penalties=opt.get("pen", 1), plen=opt.get("perlen", 0),
                mode=opt.get("mode"))
    for a, v in opt.get("setw", []):
        e.setw(a, v)
    seed = (0x2545F491 * (n + 1)) & 0xFFFFFFFF or 1
    e.setl(SEED[S.name], seed)
    pads, ids = (e.w(S.CONT1), e.w(S.CONT2)), S.ids(e)
    setup = [e.b(L.SETUP + i) for i in range(10)]
    if opt.get("prefill"):
        prefill(e, S, *opt["prefill"])
    tr = Track(e, S)
    f, still, lastc, seen, ended, shootout, so_key, cut = 0, 0, None, set(), False, None, None, False
    while f < 60 * 60 * 90:
        menu = e.b(S.SF12) & 1
        if f % 10 == 0:
            c = e.w(S.CLOCK)
            if c > 2 and not menu:
                pads_off(e, S)
            else:
                e.setw(S.CONT1, pads[0])
                e.setw(S.CONT2, pads[1])
            if f % 60 == 0:
                for a, v in opt.get("holdb", []):
                    e.setb(a, v)
        tr.step(f)
        e.run(1)
        f += 1
        g = e.w(S.GSP)
        if menu and g >= 1 and g not in seen:
            seen.add(g)
            if g >= 4:
                ended = True
                break
            e.run(400)
            for _ in range(40):                          # Resume Game
                if not e.b(S.SF12) & 1:
                    break
                L.press(e, "C")
                e.run(60)
        so = e.b(0xBF00) & 1                             # gmode2 bit 0: a shootout (the season-shootout builds)
        if opt.get("otcut") and not cut and e.w(S.GSP) == 3 and not menu and not so and e.w(S.CLOCK) > 5 and S.in_play(e):
            e.setw(S.CLOCK, 3)
            cut = True
        if so and not shootout:
            shootout = dict(frame=f, before=dict(zip(T_NAMES, tr.snap())), attempts=[])
        if so and (e.w(0xD184), e.w(0xD1A0)) != so_key:
            so_key = (e.w(0xD184), e.w(0xD1A0))
            shootout["attempts"].append(dict(round=so_key[0], team="home" if so_key[1] == 0 else "away",
                                             goals_before=[e.w(0xD180), e.w(0xD182)]))
        if shootout and not so and "after" not in shootout:
            shootout.update(after=dict(zip(T_NAMES, tr.snap())), shootout_goals=[e.w(0xD180), e.w(0xD182)], end_frame=f)
        c = (e.w(S.CLOCK), e.w(S.BASE + 14 * S.SZ), e.w(S.BASE + 14 * S.SZ + 0x14)) if so else e.w(S.CLOCK)
        still = still + 1 if c == lastc else 0
        lastc = c
        if still and still % (300 if so else 900) == 0:
            L.press(e, "START")
        if f % 6000 == 0:
            lowload.breathe()
    tr.step(f)
    at_end = tr.final(rom)
    at_end.update(shootout=shootout, ot_cut=cut)
    e.run(400)
    later = tr.final(rom)
    later.update(shootout=shootout, ot_cut=cut)
    return dict(game=n, rom=Path(rom).name, system=S.name, seed=seed, frames=f, ended=ended, pads=list(pads),
                options=dict(setup_rows=setup, teams=[home, away]), prefill=opt.get("prefill"),
                end=at_end, same_400_frames_later=later == at_end,
                later_differs={k: [at_end[k], later[k]] for k in at_end if later[k] != at_end[k]}, events=tr.events)


def census(rom, out, games, first, args):
    """census ROM OUT.jsonl GAMES [FIRST] [--pen=V] [--lines=V] [--perlen=V] [--mode=V] [--setw=ADDR:V,...]
    [--holdb=ADDR:V,...] [--prefill=GOALS,PENALTIES] [--teams=H,A]: computer games to their end (the menu after the
    game), one JSON line a game: the counts at the end and every change of them on the way (Track)."""
    data = Path(rom).read_bytes()
    S = system(data)
    opt = {}
    for a in args:
        k, _, v = a.lstrip("-").partition("=")
        if k in ("setw", "holdb"):
            opt[k] = poke_list(v)
        elif k in ("prefill", "teams"):
            opt[k] = [int(x) for x in v.split(",")]
        else:
            opt[k] = int(v, 0) if v else 1
    boot = out.parent / "_boot"
    boot.mkdir(exist_ok=True)
    for n in range(first, first + games):
        r = (census94 if S is Sys94 else census95)(rom, n, boot, opt)
        r["crc"] = f"{zlib.crc32(data):08X}"
        with open(out, "a") as fo:
            fo.write(json.dumps(r) + "\n")
        en = r.get("end") or {}
        print(n, r.get("error") or f"frames {r['frames']} ended {r['ended']} gsp {en['gsp']} score {en['score_h']}-{en['score_a']} "
              f"goal log {en['goal_log'] // 6} perg {en['perg_h'] + en['perg_a']} pen log {en['pen_log'] // 4} "
              f"pens {en['pens_h']}+{en['pens_a']}", flush=True)
        lowload.breathe()


def rule_name(code):
    from gen_ref_cvc import RULES
    return RULES.get(code & 0x7F, f"${code & 0x7F:02X}")


def entry_text(raw, kind):
    b = bytes.fromhex(raw)
    when = b[0] << 8 | b[1]
    t = f"P{(when >> 14) + 1} {(when & 0x3FFF) // 60}:{(when & 0x3FFF) % 60:02d} {'away' if b[2] & 0x80 else 'home'}"
    if kind == "pen":
        return f"{t} {rule_name(b[2])} place {b[3]}"
    return f"{t} strength code {b[2] & 0x7F} scorer {b[3]}"


def census_report(paths):
    """census-report OUT.jsonl ...: per file, the three comparisons at every game's end, each game where a pair
    differs with the events behind it, and what the sample holds (overtime goals, penalty shots, calls waiting at a
    goal or a period's end and what became of them, entries at one time on both teams)."""
    for path in paths:
        R = [json.loads(x) for x in open(path) if x.strip()]
        bad = [r for r in R if r.get("error") or not r.get("ended")]
        R = [r for r in R if not r.get("error") and r.get("ended")]
        print(f"=== {Path(path).name}: {len(R)} games to their end" + (f", {len(bad)} not ({[b.get('game') for b in bad]})" if bad else "")
              + (f" | {R[0]['rom']} CRC {R[0].get('crc')} {R[0]['system']} options {R[0]['options']}" if R else ""))
        tot = dict(goals=0, pens=0, ot_games=0, ot_goals=0, pshots=0, psgoals=0, coincident=0, goal_with_call=0,
                   period_end_call=0, late_pens=0, diff_games=0, unstable=0)
        kinds, fate_goal, fate_period, minutes, chk_pat, chk_seen = {}, [], [], {}, {}, {}
        for r in R:
            en, pf = r["end"], r.get("prefill") or [0, 0]
            g_log, p_log = en["goal_log"] // 6, en["pen_log"] // 4
            perg, score = en["perg_h"] + en["perg_a"], en["score_h"] + en["score_a"]
            ph = sum(1 for x in en["pen_entries"][pf[1]:] if not bytes.fromhex(x)[2] & 0x80)
            pa = sum(1 for x in en["pen_entries"][pf[1]:] if bytes.fromhex(x)[2] & 0x80)
            gh = sum(1 for x in en["goal_entries"][pf[0]:] if not bytes.fromhex(x)[2] & 0x80)
            ga = sum(1 for x in en["goal_entries"][pf[0]:] if bytes.fromhex(x)[2] & 0x80)
            pairs = {"goal log / goals by period": (g_log - pf[0], perg), "goals by period / score": (perg, score),
                     "pen log / penalties words": (p_log - pf[1], en["pens_h"] + en["pens_a"]),
                     "pen log home / home word": (ph, en["pens_h"]), "pen log away / away word": (pa, en["pens_a"]),
                     "goal log home / home score": (gh, en["score_h"]), "goal log away / away score": (ga, en["score_a"])}
            diff = {k: v for k, v in pairs.items() if v[0] != v[1]}
            tot["goals"] += score
            tot["pens"] += en["pens_h"] + en["pens_a"]
            ot = [x for x in en["goal_entries"][pf[0]:] if bytes.fromhex(x)[0] >> 6 >= 3]
            tot["ot_goals"] += len(ot)
            tot["ot_games"] += any((ev.get("gsp") or [0, 0])[1] == 3 for ev in r["events"])
            tot["pshots"] += en["pshots_h"] + en["pshots_a"]
            tot["psgoals"] += en["psgoals_h"] + en["psgoals_a"]
            if set(r.get("later_differs") or {}) - {"clock"}:      # (the clock is cleared after an overtime goal)
                tot["unstable"] += 1
                print(f"  game {r['game']}: changed in the frames after the end: {r.get('later_differs')}")
            times = {}
            for x in en["pen_entries"][pf[1]:]:
                b = bytes.fromhex(x)
                times.setdefault(x[:4], set()).add(b[2] >> 7)
                kinds[rule_name(b[2])] = kinds.get(rule_name(b[2]), 0) + 1
                if (b[0] << 8 | b[1]) & 0x3FFF >= 295:
                    tot["late_pens"] += 1
            tot["coincident"] += sum(1 for v in times.values() if len(v) == 2)
            evs = r["events"]
            for i, ev in enumerate(evs):
                ch = ev.get("ch") or {}
                for side in "ha":                           # minutes a logged entry carries: the PIM word's step
                    if f"pim_{side}" in ch and ev.get("pen_entries") and len(ev["pen_entries"]) == 1:
                        code = bytes.fromhex(ev["pen_entries"][0])[2] & 0x7F
                        minutes.setdefault(rule_name(code), set()).add(ch[f"pim_{side}"][1] - ch[f"pim_{side}"][0])
                wait = [b for b in ev["buf"] if 0x10 <= b[0] < 0x2E]
                if ("score_h" in ch or "score_a" in ch) and ev.get("dp"):
                    tot["goal_with_delayed_flag"] = tot.get("goal_with_delayed_flag", 0) + 1
                    scorer = "home" if "score_h" in ch else "away"
                    after_dp = [x for e2 in evs[i + 1:] if e2["f"] - ev["f"] <= 1500 for x in e2.get("pen_entries", [])]
                    fate_goal.append(f"game {r['game']} P{ev['p'] + 1} clock {ev['c']}: {scorer} goal with a delayed call's flag up "
                                     f"(bits {ev['dp']:#x}: 2 home, 4 away) -> logged in the next 1500 frames: "
                                     + (", ".join(entry_text(x, "pen") for x in after_dp) or "nothing"))
                if "gsp" in ev and ev.get("dp"):
                    tot["period_end_delayed_flag"] = tot.get("period_end_delayed_flag", 0) + 1
                    after_dp = [x for e2 in evs[i + 1:] if e2["f"] - ev["f"] <= 1500 for x in e2.get("pen_entries", [])]
                    fate_period.append(f"game {r['game']} period {ev['gsp'][0] + 1} ended with a delayed call's flag up (bits {ev['dp']:#x}) "
                                       f"-> logged in the next 1500 frames: " + (", ".join(entry_text(x, "pen") for x in after_dp) or "nothing"))
                if "chk" in ev:
                    k = ev["chk"]
                    pat = (tuple(k["words"]), tuple(tuple(d for _, d in w) for w in k["who"]), k.get("stopped"))
                    chk_pat[pat] = chk_pat.get(pat, 0) + 1
                    if pat not in chk_seen:
                        chk_seen[pat] = f"game {r['game']} frame {ev['f']} P{ev['p'] + 1} clock {ev['c']}: {k}"
                for b in ev.get("called", []):              # codes $2E-$3C: the penalty-shot forms (minutes $FF)
                    if b[0] >= 0x2E:
                        tot["ps_calls"] = tot.get("ps_calls", 0) + 1
                        nxt = {}
                        for e2 in evs[i:]:
                            if e2["f"] - ev["f"] <= 3000:
                                for k, v in (e2.get("ch") or {}).items():
                                    nxt[k] = [nxt.get(k, v)[0], v[1]]
                        fate_goal.append(f"game {r['game']} P{ev['p'] + 1} clock {ev['c']}: penalty-shot call ${b[0]:02X} on "
                                         f"{'away' if b[1] >= 6 else 'home'} -> changes in the next 3000 frames: {nxt}")
                after = [x for e2 in evs[i + 1:] if e2["f"] - ev["f"] <= 1500 for x in e2.get("pen_entries", [])]
                if ("score_h" in ch or "score_a" in ch) and wait:
                    tot["goal_with_call"] += 1
                    scorer = "home" if "score_h" in ch else "away"
                    fate_goal.append(f"game {r['game']} P{ev['p'] + 1} clock {ev['c']}: {scorer} goal with "
                                     + ", ".join(f"{rule_name(b[0])} on {'away' if b[1] >= 6 else 'home'}" for b in wait)
                                     + " waiting -> logged in the next 1500 frames: "
                                     + (", ".join(entry_text(x, "pen") for x in after) or "nothing"))
                if "gsp" in ev and wait:
                    tot["period_end_call"] += 1
                    fate_period.append(f"game {r['game']} period {ev['gsp'][0] + 1} ended with "
                                       + ", ".join(f"{rule_name(b[0])} on {'away' if b[1] >= 6 else 'home'}" for b in wait)
                                       + " waiting -> logged in the next 1500 frames: "
                                       + (", ".join(entry_text(x, "pen") for x in after) or "nothing"))
            if en.get("shootout"):
                so = en["shootout"]
                print(f"  SHOOTOUT game {r['game']}: {len(so['attempts'])} attempts, shootout goals {so.get('shootout_goals')}; before it "
                      f"{ {k: so['before'][k] for k in ('goal_log', 'score_h', 'score_a', 'perg_h', 'perg_a', 'pen_log', 'pens_h', 'pens_a')} }; "
                      f"after it { {k: (so.get('after') or {}).get(k) for k in ('goal_log', 'score_h', 'score_a', 'perg_h', 'perg_a', 'pen_log', 'pens_h', 'pens_a')} }; "
                      f"at the end goal log {g_log}, goals by period {perg}, score {en['score_h']}-{en['score_a']}")
            if diff:
                tot["diff_games"] += 1
                print(f"  DIFFERS game {r['game']} (seed {r['seed']:08X}, gsp {en['gsp']}, score {en['score_h']}-{en['score_a']}): "
                      + "; ".join(f"{k} {v[0]} / {v[1]}" for k, v in diff.items()))
                for ev in evs:
                    ch = ev.get("ch") or {}
                    odd = (("pens_h" in ch or "pens_a" in ch) and "pen_log" not in ch) or ("pen_log" in ch and not ("pens_h" in ch or "pens_a" in ch)) \
                        or (("perg_h" in ch or "perg_a" in ch) != ("goal_log" in ch)) or (("score_h" in ch or "score_a" in ch) != ("perg_h" in ch or "perg_a" in ch))
                    if odd:
                        print(f"     frame {ev['f']} P{ev['p'] + 1} clock {ev['c']}: {ch}"
                              + (f" goal entry {entry_text(ev['goal_entry'], 'goal')}" if ev.get("goal_entry") else "")
                              + (f" pen entries {[entry_text(x, 'pen') for x in ev['pen_entries']]}" if ev.get("pen_entries") else "")
                              + (f" slot past the count {entry_text(ev['slot_past_count'], 'pen')}" if ev.get("slot_past_count") else "")
                              + f" PenBuf {ev['buf']}")
        print("  totals:", json.dumps(tot))
        print("  penalties by rule:", json.dumps(dict(sorted(kinds.items(), key=lambda kv: -kv[1]))))
        print("  minutes by rule (the PIM word's step at a single entry):", {k: sorted(v) for k, v in minutes.items()})
        for line in fate_goal + fate_period:
            print("   ", line)
        if R and "stats" in R[0]["rom"] or R and R[0]["system"]:
            rel = dict(b1_sum_is_own_checks=0, b2_sum_is_own_checks=0, b2_sum_is_other_checks=0, b1_is_pim=0, games=0, pim_games=0)
            for r in R:
                en, pf = r["end"], r.get("prefill") or [0, 0]
                if pf != [0, 0]:
                    continue
                rel["games"] += 1
                b1 = [bytes.fromhex(x) for x in en["b1"]]
                b2 = [bytes.fromhex(x) for x in en["b2"]]
                rel["b1_sum_is_own_checks"] += [sum(b1[0]), sum(b1[1])] == en["checks"]
                rel["b2_sum_is_own_checks"] += [sum(b2[0]), sum(b2[1])] == en["checks"]
                rel["b2_sum_is_other_checks"] += [sum(b2[0]), sum(b2[1])] == en["checks"][::-1]
                if en["pim_h"] + en["pim_a"]:
                    rel["pim_games"] += 1
                    rel["b1_is_pim"] += [sum(b1[0]), sum(b1[1])] == [en["pim_h"], en["pim_a"]]
            print("  per-player bytes:", json.dumps(rel))
            print("  check events (team checks words' steps home, away; steps in +B1 home, away, +B2 home, away): count, first seen")
            for pat, n in sorted(chk_pat.items(), key=lambda kv: -kv[1]):
                print(f"     {n:5d} x words {pat[0]} rows {pat[1]} play stopped (gmode bit 0) {pat[2]}   e.g. {chk_seen[pat]}")


def write(out, name, res):
    p = out / name
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(res)
    p.write_text(json.dumps(old, indent=1, default=str))


def main():
    if sys.argv[1] == "report":
        report(Path(sys.argv[2]))
        return
    if sys.argv[1] == "census-report":
        census_report(sys.argv[2:])
        return
    if sys.argv[1] == "census":
        rest = sys.argv[4:]
        nums = [a for a in rest if not a.startswith("--")]
        Path(sys.argv[3]).parent.mkdir(parents=True, exist_ok=True)
        lowload.gentle()
        census(sys.argv[2], Path(sys.argv[3]), int(nums[0]), int(nums[1]) if len(nums) > 1 else 0,
               [a for a in rest if a.startswith("--")])
        return
    mode, rom, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    lowload.gentle()
    data = Path(rom).read_bytes()
    S = system(data)
    print(f"{Path(rom).name}: CRC {zlib.crc32(data):08X}, {S.name}, hook bytes at ${S.HOOK:X}: {data[S.HOOK:S.HOOK + 8].hex()}",
          flush=True)
    if mode == "play":
        (play94 if S is Sys94 else play95)(rom, out, sys.argv[4] if len(sys.argv) > 4 else "")
    elif mode == "menus":
        menus(rom, out)
    elif mode == "check":
        res = dict(end=check_end(rom, out))
        write(out, "results.json", res)
        for tag, ctx in (("live", "live"), ("int1", "int"), ("int2", "int")):
            lowload.breathe()
            res = {f"check5_{tag}": check_no_qr(rom, out, tag, ctx)}
            write(out, "results.json", res)
    elif mode == "extra":
        res = dict(end=check_end(rom, out, full=False))
        write(out, "results.json", res)
    elif mode == "noqr":                                 # noqr ROM OUT TAG CTX WHAT [resume]: WHAT a menu line
        tag, ctx, what = sys.argv[4], sys.argv[5], sys.argv[6]
        what = tuple(int(x) for x in what.split(",")) if "," in what else int(what) if what.isdigit() else what
        res = check_no_qr(rom, out, tag, ctx, what, resume="resume" in sys.argv[7:], label=f"{tag}_{sys.argv[6].replace(',', '_')}")
        write(out, "results.json", {f"check5_{tag}_{sys.argv[6]}": res})
    elif mode == "highlight":
        tag = sys.argv[4] if len(sys.argv) > 4 else "end"
        write(out, "results.json", {f"check5_highlight_{tag}": highlight(rom, out, tag)})
    elif mode == "stress":
        write(out, "results.json", dict(stress=stress(rom, out)))
    elif mode == "pregame":
        pregame94(rom, out)
    elif mode == "buttons":
        write(out, "results.json", dict(buttons=buttons(rom, out)))


if __name__ == "__main__":
    main()
