"""NOSE4Web's box-score QR code on the SNES, played (2026-12-12; trial builds snes_retail_qr.smc, snes_retail_qr_stats.smc,
snes_2026_qr.sfc, snes_sa1_qr.sfc, snes_sa1_qr_stats.sfc; the Genesis ones: gen_qr_check.py). After a game (gsp $1630 =
4, gmode $15D4 bit $10 clear) X on Player Stats blacks the screen and draws a QR code on BG1 (text "NOSE4WEB:" + base
45); any button then leaves the stats screen. The code is read with qr_decode.py (imported, not changed).

  play ROM OUT [quick] [N] a game from power-on (5-minute periods, penalties on; pad 1 on its team, idle, so the menus
        come). States kept in OUT (a few, never per frame): live.state (period 1 in play), int1.state / int2.state
        (the menus after periods 1 and 2), end.state (the menu after the game). quick: every period's clock set to 2 s
        at once (a 0-0 game), states in OUT/quick
  menus ROM OUT            each state's pause list photographed item by item (which item is Player Stats)
  check ROM OUT            checks 1, 2, 5 and the extras from OUT/end.state, check 3 from live / int1 / int2:
        OUT/results.json and PNGs
  play ROM OUT cvc [N]     the same with the computer on both sides while the clock runs (pad 1 back on its team for
        each period's last seconds and the menus): a busier game, states in OUT/cvc
  quiet ROM OUT [cvc]      check 4: the code of OUT/quick/end.state against RAM (OUT/results_quiet.json); cvc: the
        computer game's end the same way (OUT/results_cvc.json)
  highlight ROM OUT        a playoff game (OptPlayMode $34BC = 2 once in play): another game's highlight at the
        intermission and after the game (gmode bit $10): what the buttons reach, X against no press
  dense ROM OUT            how much fits: the end state's statistics filled in RAM by levels, the code at each
        (OUT/results_dense.json)
  retail ROM OUT           the unchanged game: what X does on Player Stats after a game (a control)
  report OUT               OUT/results*.json in short

Round 2 (the same day; the six builds of qr_v2: the hook now reads the pad at the direct page + $A9, the scoring
summary through the game's own bank, the team stats two bytes further):
  pens ROM OUT GAMES [FIRST] [fights=on|whistle|off] [keep]   computer games from one in-memory start (each game its
        own seed), followed frame by frame: every penalty call in PenBuf $15DE, every step of the team penalties words
        $174A / $174C, the penalty minutes $174E / $1750, the log's count $163C and its entries, the scoring summary's
        bytes $313A, the score; at the end the words against the log, the summary against the goals by period, then
        Player Stats, X at the pad, the code read and compared with RAM. A line a game in OUT/pens.jsonl. keep: the
        first game with a one-timer goal leaves live / int1 / int2 / end.state in OUT (for check)
  pencap ROM OUT           the logs' capacity: a computer game (Fighting On where there is the option) started with
        the penalty log's count at 63 and the scoring summary at 99 goals: what the counts and the team words do on
        the calls and goals after that, and the code at the end (OUT/results_pencap.json)
  pensreport OUT ...       the pens.jsonl files in short

One emulator a process. Work RAM addresses are the retail ones (bank $7E); on an SA-1 build snes_emu routes the moved
low RAM to BW-RAM.

Forced presses: on the three builds with the SA-1 header (snes_2026_qr, snes_sa1_qr, snes_sa1_qr_stats) X at the pad
showed no code: the hook's joypad setting is $00:00A9 (hook_settings() reads it from the ROM) while the pad's new
presses arrive at I-RAM $30A9 (the direct page is $3000 there) and work RAM $00A9 stays 0. check / quiet / highlight
record that, then go on with the press written to work RAM $00A9 on the frames it is held (e.force; every result so
made says so). python snes_qr_check.py MODE ROM OUT ..."""
import ctypes as C
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import lowload
import menu_shots as M
import qr_decode
from emu import AUDIO_BATCH_CB

GSP, CLOCK, CLOCKSTOP, SFLAGS, GMODE, PSITEM, STATCOL, FC = 0x1630, 0x1632, 0x15D6, 0x15D8, 0x15D4, 0x0D15, 0x1DF9, 0x0764
HOME, VIS, OPTPEN, PLAYMODE = 0x1C98, 0x1C9A, 0x34C4, 0x34BC
SCORE, SHOTS_P, GOALS_P = 0x178E, 0x176A, 0x177E
P_GOALS, P_ASSISTS, P_SHOTS, P_PIM = 0x18EE, 0x1922, 0x1956, 0x198A
SCORSUM, PENCOUNT, PENLIST = 0x313A, 0x163C, 0x163E
TEAMSTATS = (0x1742, 154)               # the block the first builds' section $10 held ($1742-$17DB); round 2: 156
QR_WRAM = (0x12780, 0x17500)            # the build's buffer, $7F:2780-$7F:74FF (offsets into the 128 KB of work RAM)
B45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
BUTTONS = ("B", "Y", "SELECT", "START", "UP", "DOWN", "LEFT", "RIGHT", "A", "X", "L", "R")
STRENGTH = {0: "SH2", 1: "SHG", 2: "EV", 3: "PPG", 4: "PP2"}
# other builds' extra statistics, as docs/STUDY_NOTES.md has them (earlier builds: these trial ROMs may differ, so an
# unmatched section of the code is also looked for anywhere in work RAM and BW-RAM)
EXTRA = {"checks given, a byte a roster place ($168E; the bodycheck builds)": (0x168E, 52, 1),
         "checks taken, a byte a roster place ($16C2; the bodycheck builds)": (0x16C2, 52, 1),
         "checks for, a byte a roster place ($E788; 2 MB builds)": (0xE788, 52, 1),
         "checks against, a byte a roster place ($E7BC; 2 MB builds)": (0xE7BC, 52, 1),
         "ice time, a word a roster place ($E800; 2 MB builds)": (0xE800, 52, 2),
         "giveaways, a word a roster place ($E690; 1 MB / 2 MB giveaways builds)": (0xE690, 52, 2),
         "takeaways, a word a roster place ($E6F8)": (0xE6F8, 52, 2),
         "blocked shots, a byte a roster place ($FE40)": (0xFE40, 52, 1),
         "giveaways, a word a roster place ($FD14; the 1 MB layout's QR statistics build)": (0xFD14, 52, 2),
         "takeaways, a word a roster place ($FD7C; the 1 MB layout's QR statistics build)": (0xFD7C, 52, 2)}
EXTRA_BW = {"giveaways, a word a roster place (BW-RAM $5504; SA-1 giveaways builds)": (0x5504, 52, 2),
            "takeaways, a word a roster place (BW-RAM $556C)": (0x556C, 52, 2),
            "blocked shots, a byte a roster place (BW-RAM $5600)": (0x5600, 52, 1)}
KNOWN = {0x0764: "the frame counter $0764", 0x0765: "the frame counter $0764", 0x0792: "RandomWord's seed $0792",
         0x0793: "RandomWord's seed $0792", 0x0794: "RandomWord's seed $0794", 0x0795: "RandomWord's seed $0794",
         0x0AC4: "repeatdelayframes $0AC4 (the key repeat timer)", 0x1DF9: "statcolumn $1DF9", 0x0D15: "psitem $0D15"}


# ---------------------------------------------------------------------------------------------- the emulator
class Sound:
    """The core's audio: the sum of squares and the samples of each frame run (take())."""
    def __init__(self, e):
        self.sq, self.n = 0.0, 0

        def batch(data, frames):
            if data and frames:
                a = np.frombuffer(C.string_at(data, frames * 4), dtype="<i2").astype(np.float64)
                self.sq += float((a * a).sum())
                self.n += a.size
            return frames
        self.cb = AUDIO_BATCH_CB(batch)
        e.lib.retro_set_audio_sample_batch(self.cb)

    def take(self):
        r = (self.sq / self.n) ** 0.5 if self.n else None
        self.sq, self.n = 0.0, 0
        return r


def boot(rom):
    e = M.emulator(str(rom))
    e.sound = Sound(e)
    e.vr = (C.c_ubyte * e.lib.retro_get_memory_size(3)).from_address(e.lib.retro_get_memory_data(3))
    return e


def is_sa1(rom):
    d = Path(rom).read_bytes()
    return len(d) > 0x7FD6 and d[0x7FD5] == 0x23


def image(e, hold=()):
    """One frame run (buttons held) and returned as a picture."""
    e.want_frame = True
    e.run(1, hold=list(hold))
    e.want_frame = False
    data, w, h, pitch = e.frame
    if getattr(e, "pixfmt", 0) == 2:
        return Image.frombuffer("RGB", (w, h), data, "raw", "BGR;16", pitch, 1).copy()
    return Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", pitch, 1).convert("RGB")


def key(im):
    return hashlib.md5(im.tobytes()).hexdigest()[:12]


def ncol(im):
    c = im.getcolors(4096)
    return len(c) if c else 4097


def press(e, b, wait=20, hold=4):
    e.run(hold, hold=[b])
    e.run(wait)


MASK = {"B": 0x8000, "Y": 0x4000, "SELECT": 0x2000, "START": 0x1000, "UP": 0x0800, "DOWN": 0x0400, "LEFT": 0x0200,
        "RIGHT": 0x0100, "A": 0x0080, "X": 0x0040, "L": 0x0020, "R": 0x0010}
JOY_WRAM = 0x00A9      # the hook's joypad address on every build: $00:00A9 (retail d1; an SA-1 build's d1 is $30A9)


def poke_joy(e, mask):
    """Forced press (e.force: an SA-1 build, whose hook reads work RAM $00A9 where the pad never arrives): the
    button's bit written there before the frame."""
    e.ram[JOY_WRAM], e.ram[JOY_WRAM + 1] = mask & 0xFF, mask >> 8


def tap(e, b, hold=4, wait=0):
    """The button held `hold` frames (and, forced, its bit in work RAM $00A9 on those frames), then `wait` frames."""
    for _ in range(hold):
        if getattr(e, "force", False):
            poke_joy(e, MASK[b])
        e.run(1, hold=[b])
    if getattr(e, "force", False):
        poke_joy(e, 0)
    e.run(wait)


def goto(e, item):
    for _ in range(30):
        p = e.w(PSITEM)
        if p == item:
            return True
        press(e, "DOWN" if p < item else "UP")
    return e.w(PSITEM) == item


def settle(e, limit=900, quiet=30, colours=3):
    """Frames run until the picture has stood `quiet` frames with at least `colours` colours: (frames, picture)."""
    prev, same, im = None, 0, None
    for n in range(1, limit + 1):
        im = image(e)
        k = im.tobytes()
        same = same + 1 if k == prev else 0
        prev = k
        if same >= quiet and ncol(im) >= colours:
            return n, im
    return None, im


def open_item(e, item):
    """A pause-list item opened with B, the screen settled: (frames from the press, picture)."""
    ok = goto(e, item)
    e.run(4, hold=["B"])
    n, im = settle(e)
    return (n + 4 if n else None), im, ok


def blocks(raw):
    """Snes9x's state as its blocks (NAM, CPU, REG, PPU, DMA, VRA, RAM, SRA, FIL ...)."""
    out, i = {}, raw.index(b"NAM:")
    while i + 11 <= len(raw):
        name = raw[i:i + 3].decode("latin-1")
        try:
            n = int(raw[i + 4:i + 10])
        except ValueError:
            break
        out[name] = raw[i + 11:i + 11 + n]
        i += 11 + n
    return out


def snapshot(e):
    raw = e.serialize()
    b = blocks(raw)
    p = b["PPU"]
    return dict(raw=raw, ram=bytes(e.ram), bw=bytes(e.bw) if getattr(e, "bw", None) is not None else b"",
                vram=np.frombuffer(bytes(e.vr), dtype="<u2").copy(), ppu=p, fil=b.get("FIL", b""),
                cgram=[struct.unpack_from(">H", p, 64 + 2 * k)[0] for k in range(256)], oam=p[2003:2003 + 544])


REGS = {0x2100: "INIDISP", 0x2101: "OBSEL", 0x2105: "BGMODE", 0x2106: "MOSAIC", 0x2107: "BG1SC", 0x2108: "BG2SC",
        0x2109: "BG3SC", 0x210A: "BG4SC", 0x210B: "BG12NBA", 0x210C: "BG34NBA", 0x2115: "VMAIN", 0x2123: "W12SEL",
        0x2124: "W34SEL", 0x2125: "WOBJSEL", 0x212C: "TM", 0x212D: "TS", 0x212E: "TMW", 0x212F: "TSW",
        0x2130: "CGWSEL", 0x2131: "CGADSUB", 0x2133: "SETINI", 0x4200: "NMITIMEN", 0x420C: "HDMAEN"}


def regs(s):
    """The picture registers as the core keeps them: the PPU block's BG fields (the layout Snes9x saves: 14 bytes,
    then 11 a layer: SCBase, HOffset, VOffset, BGSize, NameBase, SCSize, big-endian; BGMode at 58) and the last
    values written to $2100-$2133 / $4200 / $420C (the state's FIL block, where it has one)."""
    p, fil = s["ppu"], s["fil"]
    out = {"BGMode": p[58], "BG3Priority": p[59]}
    for n in range(4):
        sc, ho, vo, big, nb, scs = struct.unpack_from(">HHHBHH", p, 14 + 11 * n)
        out[f"BG{n + 1}"] = dict(map_word=f"${sc:04X}", hofs=ho, vofs=vo, big_tiles=big, tiles_word=f"${nb:04X}", map_size=scs)
    if len(fil) >= 0x4210:
        for a, name in REGS.items():
            out[f"{name} ${a:04X}"] = f"${fil[a]:02X}"
    return out


def oam_visible(s):
    b, out = s["oam"], []
    for k in range(128):
        x, y, t, at = b[4 * k:4 * k + 4]
        hi = b[512 + k // 4] >> (2 * (k % 4)) & 3
        x |= (hi & 1) << 8
        if 224 <= y < 240:
            continue
        out.append((k, x, y, t | (at & 1) << 8, at >> 1 & 7, hi >> 1))
    return out


def referenced(s):
    """The video memory words the screen can draw from, by the registers as they stand at the frame's end (a split
    made by an interrupt further up the screen is not seen): every enabled layer's whole map and the tiles its
    entries name, and the tiles of the sprites on screen. A mask over the 32,768 words."""
    p, fil, vr = s["ppu"], s["fil"], s["vram"]
    mask = np.zeros(0x8000, bool)
    mode = p[58] & 7
    tm = (fil[0x212C] | fil[0x212D]) if len(fil) > 0x212D else 0x1F
    depth = {0: (2, 2, 2, 2), 1: (4, 4, 2, 0), 2: (4, 4, 0, 0), 3: (8, 4, 0, 0), 4: (8, 2, 0, 0), 5: (4, 2, 0, 0),
             6: (4, 0, 0, 0), 7: (8, 0, 0, 0)}[mode]
    for n in range(4):
        if not (tm >> n & 1) or not depth[n]:
            continue
        sc, _, _, big, nb, scs = struct.unpack_from(">HHHBHH", p, 14 + 11 * n)
        size = 0x400 * (1, 2, 2, 4)[scs & 3]
        idx = (sc + np.arange(size)) & 0x7FFF
        mask[idx] = True
        words = depth[n] * 4
        for t in np.unique(vr[idx] & 0x3FF):
            for k in ((0, 1, 16, 17) if big else (0,)):
                a = (nb + (int(t) + k) * words) & 0x7FFF
                mask[a:a + words] = True
    if tm & 0x10 and len(fil) > 0x2101:
        ob = fil[0x2101]
        base, gap = (ob & 7) << 13, (((ob >> 3) & 3) + 1) << 12
        small, large = ((8, 16), (8, 32), (8, 64), (16, 32), (16, 64), (32, 64), (16, 32), (16, 32))[ob >> 5]
        for k, x, y, t, pal, big in oam_visible(s):
            n = (large if big else small) // 8
            for r in range(n):
                for c in range(n):
                    tt = ((t & 0x100) | ((t + c) & 0x0F) | ((t + 16 * r) & 0xF0))
                    a = (base + (gap if tt & 0x100 else 0) + (tt & 0xFF) * 16) & 0x7FFF
                    mask[a:a + 16] = True
    return mask


def ranges(idx, fmt="${:04X}"):
    """Sorted numbers as runs: ['$2000-$27FF', ...]."""
    out, idx = [], [int(i) for i in idx]
    if not idx:
        return out
    a = b = idx[0]
    for i in idx[1:]:
        if i == b + 1:
            b = i
        else:
            out.append(fmt.format(a) if a == b else fmt.format(a) + "-" + fmt.format(b))
            a = b = i
    out.append(fmt.format(a) if a == b else fmt.format(a) + "-" + fmt.format(b))
    return out


def ram_name(i):
    return ("$7E:%04X" % i) if i < 0x10000 else ("$7F:%04X" % (i - 0x10000))


_SYMS = []


def symbol(i):
    """The nearest name at or below a work RAM offset, from the SNES disassembly's src/ram94s.asm where this machine
    has it (%USERPROFILE%/NHL94_disasm/NHL94SNES; retail addresses): 'name' or 'name+n'. None without the file."""
    import bisect
    import re
    if not _SYMS:
        f = Path.home() / "NHL94_disasm" / "NHL94SNES" / "src" / "ram94s.asm"
        seen = {}
        if f.exists():
            for line in f.read_text(errors="replace").splitlines():
                m = re.match(r"^(\w+)\s*=\s*\$([0-9A-Fa-f]{2,6})\b", line)
                if not m:
                    continue
                v = int(m.group(2), 16)
                if 0x7E0000 <= v <= 0x7FFFFF:
                    v -= 0x7E0000
                elif v >= 0x2000:
                    continue
                seen.setdefault(v, m.group(1))
        _SYMS.extend(sorted(seen.items()) or [(-1, None)])
    for lo, hi, nm in ((0x3A, 0x3C, "DMAlisthead $3A (the DMA list ring's read index)"),
                       (0x3C, 0x3E, "DMAlistend $3C (the DMA list ring's write index)"),
                       (0x87, 0x89, "xsave $87 (X kept around loops: a scratch word)"),
                       (0x100, 0x500, "DMAList $0100-$04FF (the ring of queued VRAM transfers)"),
                       (0x764, 0x766, "the frame counter $0764"), (0xAC4, 0xAC6, "repeatdelayframes $0AC4 (key repeat timer)"),
                       (0x1F00, 0x2000, "the stack page $1Fxx")):
        if lo <= i < hi:
            return nm
    k = bisect.bisect_right(_SYMS, (i, "~")) - 1
    if k < 0 or _SYMS[k][1] is None:
        return None
    a, name = _SYMS[k]
    return (name if a == i else f"{name}+{i - a}") + " (nearest name in ram94s.asm: a guess)" if i - a < 0x100 else None


def by_symbol(offsets, low=0):
    """Differing offsets grouped by the name they fall under: [{name, first, last, bytes}]."""
    out = []
    for i in offsets:
        i = int(i)
        nm = symbol(i - low) if i - low >= 0 else None
        nm = (nm.split("+")[0] + (" (nearest name in ram94s.asm: a guess)" if "a guess" in nm and "+" in nm else "")) if nm else None
        at = ram_name(i) if not low else "BW-RAM $%05X" % i
        if out and out[-1]["name"] == nm and nm is not None:
            out[-1]["last"] = at
            out[-1]["bytes"] += 1
        else:
            out.append(dict(name=nm, first=at, last=at, bytes=1))
    return out


def ram_diff(a, b, sa1=False):
    """Work RAM (and BW-RAM) that differs between two snapshots, the build's buffer apart."""
    x, y = np.frombuffer(a["ram"], np.uint8), np.frombuffer(b["ram"], np.uint8)
    d = np.nonzero(x != y)[0]
    inside = d[(d >= QR_WRAM[0]) & (d < QR_WRAM[1])]
    outside = d[(d < QR_WRAM[0]) | (d >= QR_WRAM[1])]
    out = {"bytes_differing_in_$7F:2780-$7F:74FF": int(inside.size),
           "bytes_differing_elsewhere": int(outside.size),
           "elsewhere": [dict(at=ram_name(int(i)), control=int(x[i]), qr=int(y[i]), name=KNOWN.get(int(i)) or symbol(int(i)))
                         for i in outside[:24]],
           "elsewhere_by_name": by_symbol(outside)[:120]}
    if sa1:
        out["note"] = ("SA-1: the game's low RAM $0100-$1FFF (and $30F4-$35F3, $37F4-$47F3, $E700-$E867) is in BW-RAM; "
                       "work RAM at those addresses is not the game's")
    if a["bw"]:
        x, y = np.frombuffer(a["bw"], np.uint8), np.frombuffer(b["bw"], np.uint8)
        d = np.nonzero(x != y)[0]
        out["bw_ram_bytes_differing"] = int(d.size)
        out["bw_ram"] = [dict(at="BW-RAM $%05X" % int(i) + (" (low RAM $%04X)" % (int(i) - 0x6000) if 0x6100 <= i < 0x8000 else ""),
                              control=int(x[i]), qr=int(y[i]),
                              name=(KNOWN.get(int(i) - 0x6000) or symbol(int(i) - 0x6000)) if 0x6100 <= i < 0x8000 else None)
                         for i in d[:24]]
        low = d[(d >= 0x6100) & (d < 0x8000)]
        out["bw_ram_low_ram_by_name"] = by_symbol(low, 0x6000)[:120]
        out["bw_ram_other_ranges"] = ranges([int(i) for i in d if not 0x6100 <= i < 0x8000], "${:05X}")[:60]
    return out


def snap_diff(a, b, sa1=False):
    """Two snapshots on the same screen (a the control, b the code's path): what differs."""
    out = {}
    cg = [k for k in range(256) if a["cgram"][k] != b["cgram"][k]]
    out["cgram_colours_differing"] = len(cg)
    if cg:
        out["cgram"] = [dict(colour=k, control=f"${a['cgram'][k]:04X}", qr=f"${b['cgram'][k]:04X}") for k in cg[:64]]
    ra, rb = regs(a), regs(b)
    out["registers_differing"] = {k: [ra[k], rb[k]] for k in ra if ra[k] != rb[k]}
    pd = [i for i in range(min(len(a["ppu"]), len(b["ppu"]))) if a["ppu"][i] != b["ppu"][i]]
    out["ppu_block_bytes_differing"] = dict(total=len(pd), in_cgram=sum(1 for i in pd if 64 <= i < 576),
                                            in_oam=sum(1 for i in pd if 2003 <= i < 2547),
                                            elsewhere=[i for i in pd if not (64 <= i < 576 or 2003 <= i < 2547)][:40])
    out["oam_bytes_differing"] = sum(1 for i in range(544) if a["oam"][i] != b["oam"][i])
    d = np.nonzero(a["vram"] != b["vram"])[0]
    ref = referenced(a) | referenced(b)
    out["vram_words_differing"] = int(d.size)
    out["vram_ranges_differing"] = ranges(d)[:80]
    hit = d[ref[d]] if d.size else d
    out["vram_differing_words_the_screen_references"] = int(hit.size)
    out["vram_referenced_ranges_differing"] = ranges(hit)[:40]
    out["ram"] = ram_diff(a, b, sa1)
    if sa1 and len(a["fil"]) >= 0x3800 and len(b["fil"]) >= 0x3800:
        # the SA-1's I-RAM $3000-$37FF (the game's direct page there), as the core's state keeps it
        di = [i for i in range(0x3000, 0x3800) if a["fil"][i] != b["fil"][i]]
        out["i_ram_bytes_differing"] = len(di)
        out["i_ram_differing"] = [dict(at=f"${i:04X}", control=a["fil"][i], qr=b["fil"][i],
                                       name=KNOWN.get(i - 0x3000) or symbol(i - 0x3000) if i < 0x3100 else None) for i in di[:40]]
    return out


def pix_diff(a, b):
    if a.size != b.size:
        return dict(sizes=[a.size, b.size])
    x, y = np.asarray(a).astype(int), np.asarray(b).astype(int)
    d = np.nonzero((x != y).any(2))
    if not d[0].size:
        return 0
    return dict(pixels=int(d[0].size), box=[int(d[1].min()), int(d[0].min()), int(d[1].max()), int(d[0].max())])


# ---------------------------------------------------------------------------------------------- the code and RAM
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


def unrle(b):
    """The payload's zero runs undone: 00 nn is nn zero bytes, any other byte itself (as gen_qr_check.py read it off
    the Genesis codes; the SNES codes parse the same way)."""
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
    byte, the ROM header's checksum word, the home and visiting team ids, then sections [id][length word][data]."""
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


def decode_image(im):
    r = qr_decode.decode(im)
    keep = {k: r.get(k) for k in ("ok", "stage", "fault", "picture", "box", "pixels_per_module", "modules", "colours",
                                  "outside_uniform", "outside_colours", "quiet_zone_pixels", "quiet_zone_modules",
                                  "quiet_zone_4_modules", "mixed_modules", "version", "level", "mask", "format",
                                  "patterns", "blocks", "ec_per_block", "rs_bad_blocks", "segments", "bits_used",
                                  "capacity_bits", "padding_standard", "text")}
    if keep.get("colours") and len(keep["colours"]) > 8:
        keep["colours"] = f"{len(keep['colours'])} colours"
    box = keep.get("box")
    if box and keep.get("picture"):
        w, h = keep["picture"]
        keep["clipped"] = box["x0"] == 0 or box["y0"] == 0 or box["x1"] == w - 1 or box["y1"] == h - 1
        keep["centre_offset_pixels"] = [(box["x0"] + box["x1"] + 1) / 2 - w / 2, (box["y0"] + box["y1"] + 1) / 2 - h / 2]
    t = keep.get("text") or ""
    if t.startswith("NOSE4WEB:"):
        b = base45(t[9:])
        keep["payload_chars"] = len(t) - 9
        keep["payload_base45_hex"] = b.hex() if b is not None else None
    return keep


def rd(e, a, n):
    return bytes(e.b(a + i) for i in range(n))


def summaries(e):
    n = e.w(SCORSUM)
    goals = []
    for k in range(min(n // 6, 80)):
        r = rd(e, SCORSUM + 2 + 6 * k, 6)
        when = r[0] | r[1] << 8
        goals.append(dict(period=(when >> 14) + 1, secs_into_period=when & 0x3FFF, team="away" if r[2] & 0x80 else "home",
                          strength=STRENGTH.get(r[2] & 0x7F, f"code {r[2] & 0x7F}"), scorer_place=r[3],
                          assist_places=[a for a in r[4:6] if a != 0xFF], raw=r.hex()))
    n = e.w(PENCOUNT)
    pens = []
    for k in range(min(n, 80)):
        r = rd(e, PENLIST + 4 * k, 4)
        when = r[0] | r[1] << 8
        pens.append(dict(period=(when >> 14) + 1, secs_into_period=when & 0x3FFF, byte2=f"${r[2]:02X}", byte3=f"${r[3]:02X}",
                         reading="byte 2 the roster place (bit 7 the visitors), byte 3 the penalty number (read off "
                                 "one game's Penalty Summary screen)" if k == 0 else None,
                         team="away" if r[2] & 0x80 else "home", player_place=r[2] & 0x7F, penalty_number=f"${r[3]:02X}",
                         raw=r.hex()))
    return goals, pens


def numbers(e):
    """The game's final numbers as RAM holds them now."""
    w = e.w
    goals, pens = summaries(e)
    out = dict(period_gsp=w(GSP), clock=w(CLOCK), gmode=f"${w(GMODE):04X}", sflags=f"${w(SFLAGS):04X}",
               team_ids=dict(home=w(HOME), away=w(VIS)), score=dict(home=w(SCORE), away=w(SCORE + 2)),
               shots_by_period=dict(home=[w(SHOTS_P + 4 * p) for p in range(4)], away=[w(SHOTS_P + 2 + 4 * p) for p in range(4)]),
               goals_by_period=dict(home=[w(GOALS_P + 4 * p) for p in range(4)], away=[w(GOALS_P + 2 + 4 * p) for p in range(4)]),
               scoring_summary_bytes_used=w(SCORSUM), scoring_summary=goals, penalty_count=w(PENCOUNT), penalty_summary=pens,
               team_words={})
    for name, a in (("power-play goals $1742", 0x1742), ("power plays $1746", 0x1746), ("penalties $174A", 0x174A),
                    ("zone time $1752", 0x1752), ("short-handed goals $1762", 0x1762), ("faceoffs won $1792", 0x1792),
                    ("checks $17B6", 0x17B6), ("passes completed $17BA", 0x17BA), ("passes tried $17BE", 0x17BE),
                    ("breakaways $17C2", 0x17C2), ("breakaway goals $17C6", 0x17C6), ("one-timers $17D6", 0x17D6),
                    ("one-timer goals $17DA", 0x17DA)):
        out["team_words"][name] = dict(home=w(a), away=w(a + 2))
    out["team_stats_block_$1742-$17DB_hex"] = rd(e, *TEAMSTATS).hex()
    out["one_timer_goals_words_$17DA_$17DC_hex"] = rd(e, 0x17DA, 4).hex()
    g, a, s, pm = (rd(e, x, 52) for x in (P_GOALS, P_ASSISTS, P_SHOTS, P_PIM))
    extra = {}
    for name, (addr, n, size) in EXTRA.items():
        raw = rd(e, addr, n * size)
        extra[name] = [raw[i * size] | (raw[i * size + 1] << 8 if size == 2 else 0) for i in range(n)]
    if getattr(e, "bw", None) is not None:
        for name, (addr, n, size) in EXTRA_BW.items():
            raw = bytes(e.bw[addr + i] for i in range(n * size))
            extra[name] = [raw[i * size] | (raw[i * size + 1] << 8 if size == 2 else 0) for i in range(n)]
    for side, o in (("home", 0), ("away", 26)):
        rows = []
        for i in range(26):
            row = {"place": i, "goals (goalie: goals against)": g[o + i], "assists": a[o + i],
                   "shots (goalie: shots against)": s[o + i], "PIM": pm[o + i]}
            if any(v for k, v in row.items() if k != "place"):
                rows.append(row)
        out[f"players_{side}_with_a_count"] = rows
    out["other_builds_extra_statistics_addresses"] = {
        k: dict(home=v[:26], away=v[26:], total=sum(v)) for k, v in extra.items() if any(v)}
    out["other_builds_extra_statistics_all_zero"] = [k for k, v in extra.items() if not any(v)]
    return out


def ram_fields(e):
    f = {"team stats $1742-$17DB (154 bytes: home / away word pairs)": rd(e, *TEAMSTATS),
         "team stats $1742-$17DD (156 bytes: through the away one-timer goals word $17DC)": rd(e, 0x1742, 156),
         "team stats $1742-$17DF (158 bytes)": rd(e, 0x1742, 158),
         "team stats $1742-$17E1 (160 bytes)": rd(e, 0x1742, 160),
         "goals by roster place $18EE (home 26, away 26)": rd(e, P_GOALS, 52),
         "assists by roster place $1922": rd(e, P_ASSISTS, 52),
         "shots by roster place $1956": rd(e, P_SHOTS, 52),
         "PIM by roster place $198A": rd(e, P_PIM, 52)}
    n = e.w(SCORSUM)
    f["scoring summary: the entries' count, then the entries from $313C"] = bytes([(n // 6) & 0xFF]) + rd(e, SCORSUM + 2, n)
    n = e.w(PENCOUNT)
    f["penalty summary: the count $163C, then the entries from $163E"] = bytes([n & 0xFF]) + rd(e, PENLIST, 4 * n)
    if getattr(e, "sa1", False):
        n = e.ram[SCORSUM] | e.ram[SCORSUM + 1] << 8
        f["scoring summary as WORK RAM $7E:313A / $7E:313C hold it (stale on an SA-1 build: the game's own is in BW-RAM "
          "$313A, which the line above reads)"] = bytes([(n // 6) & 0xFF]) + bytes(e.ram[SCORSUM + 2:SCORSUM + 2 + min(n, 600)])
    for name, (addr, cnt, size) in EXTRA.items():
        raw = rd(e, addr, cnt * size)
        f[name] = raw
        if size == 2:
            f[name + ", low bytes"] = raw[0::2]
    if getattr(e, "bw", None) is not None:
        for name, (addr, cnt, size) in EXTRA_BW.items():
            raw = bytes(e.bw[addr + i] for i in range(cnt * size))
            f[name] = raw
            if size == 2:
                f[name + ", low bytes"] = raw[0::2]
    return f


def find_in_memory(e, data):
    """Where a section's bytes lie in work RAM / BW-RAM (as they are, and as the low bytes of words)."""
    if sum(1 for v in data if v) < 3:
        return "fewer than 3 non-zero bytes: not searched"
    hits = []
    wide = bytes(v for x in data for v in (x, 0))
    for name, buf in (("work RAM", bytes(e.ram)), ("BW-RAM", bytes(e.bw) if getattr(e, "bw", None) is not None else b"")):
        for label, pat in (("bytes", bytes(data)), ("words (low bytes)", wide)):
            i = buf.find(pat)
            while i >= 0 and len(hits) < 8:
                at = ram_name(i) if name == "work RAM" else "BW-RAM $%05X" % i
                hits.append(f"{at} as {label}")
                i = buf.find(pat, i + 1)
    return hits or "not found in work RAM or BW-RAM"


# what each section id held in the games played here (read off the matches, not the author's list; $09 was all zero
# in every game: blocked shots by elimination on the builds said to have them)
ID_HINT = {0x10: "team stats", 0x01: "goals", 0x02: "assists", 0x03: "shots", 0x04: "PIM", 0x20: "scoring summary",
           0x21: "penalty summary", 0x05: "checks given", 0x07: "giveaways", 0x08: "takeaways", 0x09: "blocked shots"}


def payload_against_ram(e, payload_hex, rom_bytes):
    if not payload_hex:
        return dict(fault="no base 45 payload")
    head, secs, fault, n = sections(bytes.fromhex(payload_hex))
    fields = ram_fields(e)
    hdr = rom_bytes[0x7FDC:0x7FE0]
    out = dict(header=head, bytes_after_zero_runs=n, fault=fault, sections=[],
               header_team_ids_match_ram=[head["home_id"], head["away_id"]] == [e.w(HOME), e.w(VIS)],
               rom_header_checksum_word=f"${hdr[2] | hdr[3] << 8:04X}",
               header_checksum_is_rom_header_word=head["rom_checksum"] == bytes([hdr[3], hdr[2]]).hex())
    used = set()
    for sid, data in secs:
        hit = [k for k, v in fields.items() if v == data]
        hint = ID_HINT.get(sid)
        if len(hit) > 1:
            named = [k for k in hit if hint and k.startswith(hint)]
            hit = named or ([f"(all zero, as {len(hit)} RAM fields of this length are: which one it is cannot be told)"]
                            if not any(data) else hit)
        used |= set(hit)
        row = dict(id=f"${sid:02X}", read_as=hint, length=len(data), equals_ram=hit or None, all_zero=not any(data))
        if not hit:
            row["data_hex"] = data.hex()
            row["found_in_memory"] = find_in_memory(e, data)
        out["sections"].append(row)
    out["sections_matching_ram"] = sum(1 for r in out["sections"] if r["equals_ram"])
    out["sections_total"] = len(secs)
    basic = [k for k in fields if not k.startswith("team stats")][:6]
    out["basic_ram_fields_in_no_section"] = [k for k in basic if k not in used] + (
        [] if any(k.startswith("team stats") for k in used) else ["team stats"])
    return out


# ---------------------------------------------------------------------------------------------- playing a game
def play(rom, out, quick=False, n=0, cvc=False):
    """See the module's docstring. Pad 1 stays on its team, idle. n: 53 n more frames on the title (another game)."""
    out.mkdir(parents=True, exist_ok=True)
    e = boot(rom)
    to_play(e, rom, out, n)
    found = e.w(OPTPEN)
    e.setw(OPTPEN, 2)                                         # penalties on, no offside, whatever the presses left
    log = [f"in play: clock {e.w(CLOCK)}, the Penalties option found {found} and set 2, teams {e.w(HOME)} / {e.w(VIS)}, "
           f"play mode {e.w(PLAYMODE)}"]
    (out / "live.state").write_bytes(e.serialize())
    pads = {}
    if cvc:
        import snes_60fps_cvc as cvc_mod
        mem = cvc_mod.Mem(e, str(rom))
        for base, cnt in ((cvc_mod.CONT1TEAM, 5), (cvc_mod.PADSIDE, 5), (cvc_mod.C1PLAYER, 5), (cvc_mod.TEAMPADS, 2),
                          (cvc_mod.PLAYERPAD, 12)):
            for i in range(cnt):
                pads[base + 2 * i] = mem.w(base + 2 * i)
    f, last, still, saved, top = 0, None, 0, set(), 0
    while f < 600000:
        e.run(10)
        f += 10
        c, g = e.w(CLOCK), e.w(GSP)
        if c > 300 and g < 3:
            e.setw(CLOCK, 300)
        if quick and g < 4 and 10 < c and e.w(CLOCKSTOP) == 0 and not e.w(SFLAGS) & 1 and e.w(0x1A10) == 0:
            e.setw(CLOCK, 2)
        if cvc and g < 4 and f % 600 == 0 and e.w(0x1A10) == 0 and c > 4:
            cvc_mod.computer_only(mem)                        # the computer on both sides while the clock runs;
        elif cvc and pads and c <= 4 and g < 4:               # pad 1 back on its team for the period's end and menus
            for a, v in pads.items():
                mem.setw(a, v)
        if f % 6000 == 0:
            lowload.breathe()
        still = still + 10 if c == last else 0
        last = c
        if g >= 4:
            break
        if still >= 900:
            if g in (1, 2) and g not in saved:
                saved.add(g)
                (out / f"int{g}.state").write_bytes(e.serialize())
                image(e).save(out / f"int{g}.png")
                log.append(f"f{f}: the menu after period {g}: sflags ${e.w(SFLAGS):04X} gmode ${e.w(GMODE):04X} score "
                           f"{e.w(SCORE)}-{e.w(SCORE + 2)}")
            press(e, "START", 20)
            still = 0
    e.run(300)
    (out / "end.state").write_bytes(e.serialize())
    image(e).save(out / "end.png")
    log.append(f"f{f}: the game over: gsp {e.w(GSP)} sflags ${e.w(SFLAGS):04X} gmode ${e.w(GMODE):04X} score home "
               f"{e.w(SCORE)} away {e.w(SCORE + 2)}, penalties {e.w(PENCOUNT)}, scoring summary bytes {e.w(SCORSUM)}")
    (out / "play_log.json").write_text(json.dumps(log, indent=1))
    print("\n".join(log), flush=True)


def to_play(e, rom, out, n=0):
    """From power-on to play. The league build (the ROM's name has "league") shows no title: Game Setup stands at
    once, so one START fewer (setup.png and pads.png in out show what the presses met)."""
    if is_sa1(rom) and "league" in Path(rom).name.lower():
        M.play(e, f"w{1800 + 53 * n} S:setup", out)
    elif is_sa1(rom):
        M.play(e, f"w{1800 + 53 * n} START w240 S:setup", out)      # its defaults: 5 minutes, penalties on, no offside
    else:
        M.play(e, f"w{1500 + 53 * n} START w240 START w240 DOWN*3 RIGHT*2 DOWN RIGHT*2 w30 S:setup", out)
    M.play(e, "START w240 S:pads START w200 w2400", out)
    for _ in range(12):
        c = e.w(CLOCK)
        e.run(240)
        if e.w(CLOCK) != c and e.w(CLOCKSTOP) == 0:
            break
        press(e, "START", 60)


def hook_settings2(data):
    """Round 2's hook (jsl, php, rep #$30, pha, phx, tdc, clc, adc.l JOY, tax, lda.l $000000,x, and.l MASK, beq,
    lda.l GSP, tax, lda.l $000000,x, cmp #4, bne, lda.l GMODE, tax, lda.l $000000,x, and #$10 ...): the pad word is
    read at the direct page + the JOY setting. None if the code isn't found."""
    i = data.find(bytes.fromhex("08c23048da7b186f"))
    if i < 0 or data[i + 11:i + 17] != bytes.fromhex("aabf0000002f") or data[i + 22] != 0xAF or data[i + 36] != 0xAF:
        return None

    def setting(at):
        a = ((data[at + 2] & 0x7F) << 15 | (data[at] | data[at + 1] << 8) & 0x7FFF) % len(data)
        return data[a] | data[a + 1] << 8
    bank = data[i - 1] if data[i - 4] == 0x22 else None
    return dict(hook_file_offset=f"${i - 4:06X}", hook_bank=f"${bank:02X}" if bank is not None else None,
                joypad_address=f"the direct page + ${setting(i + 8):04X}", joypad_mask=f"${setting(i + 17):04X}",
                gsp_address=f"$00:{setting(i + 23):04X}", gmode_address=f"$00:{setting(i + 37):04X}",
                code="php / rep #$30 / pha / phx / tdc / clc / adc.l JOY / tax / lda.l $000000,x / and.l MASK ...")


def hook_settings(data):
    """The hook found by its code (jsl, php, rep #$30, pha, phx, lda.l SETTING, tax, lda.l $000000,x ...) and the
    addresses its settings give it: the joypad word and mask, gsp, gmode. None if the code isn't found."""
    sig = bytes.fromhex("08c23048daaf")
    i = data.find(sig)
    while i >= 0:
        h = i - 4
        if data[h] == 0x22 and data[h + 14:h + 18] == bytes.fromhex("bf000000"):
            ha = 0x8000 | (h & 0x7FFF)

            def word(op):
                a = h - (ha - (data[op] | data[op + 1] << 8))
                return data[a] | data[a + 1] << 8
            return dict(hook_file_offset=f"${h:06X}", hook_address=f"${data[h + 12]:02X}:{ha:04X}",
                        joypad_address=f"$00:{word(h + 10):04X}", joypad_mask=f"${word(h + 19):04X}",
                        gsp_address=f"$00:{word(h + 25):04X}", gmode_address=f"$00:{word(h + 39):04X}")
        i = data.find(sig, i + 1)
    return hook_settings2(data)


def load(rom, out, tag):
    e = boot(rom)
    e.force = False
    e.sa1 = is_sa1(rom)
    e.unserialize((out / f"{tag}.state").read_bytes())
    return e


def sheet(ims, path, cols=6):
    w, h = ims[0].size
    sh = Image.new("RGB", (w * min(cols, len(ims)), h * ((len(ims) + cols - 1) // cols)))
    for i, im in enumerate(ims):
        sh.paste(im, ((i % cols) * w, (i // cols) * h))
    sh.save(path)


def to_menu(e, tag):
    """The state's pause list on screen: live.state is in play, so START first. Returns Player Stats' item."""
    if tag == "live":
        e.run(300)
        press(e, "START", 90)
        return 6
    return 5


def menus(rom, out):
    e = boot(rom)
    for tag in ("live", "int1", "int2", "end"):
        if not (out / f"{tag}.state").exists():
            continue
        e.unserialize((out / f"{tag}.state").read_bytes())
        to_menu(e, tag)
        ims = []
        for i in range(14):
            ims.append(image(e).crop((40, 96, 216, 150)))
            press(e, "DOWN")
        sheet(ims, out / f"menu_{tag}.png", 7)
        print(tag, "psitem after 14 downs", e.w(PSITEM), flush=True)


# ---------------------------------------------------------------------------------------------- the checks
def show_code(e, stats_im, button="X", hold=4, limit=1500, stable=200, idle=400, save=None, tag=""):
    """From the settled stats page: the button held `hold` frames, then every frame until a picture that is not the
    stats page has stood `stable` frames (the code), or the stats page has stood `idle` frames (nothing happened).
    Frame 1 is the first with the button held. Returns the timeline and the last picture."""
    uniq, seq, fcs, snd = {}, [], [], []
    e.sound.take()
    sk = stats_im.tobytes()
    prev, same, im = None, 0, None
    force = getattr(e, "force", False)
    for n in range(1, limit + 1):
        if force and n <= hold + 1:
            poke_joy(e, MASK[button] if n <= hold else 0)
        im = image(e, [button] if n <= hold else [])
        k = key(im)
        uniq.setdefault(k, im)
        seq.append(k)
        fcs.append(e.w(FC))
        snd.append(e.sound.take())
        same = same + 1 if k == prev else 0
        prev = k
        if n > hold and same >= stable and im.tobytes() != sk and ncol(im) > 1:
            break
        if n > hold and same >= idle and im.tobytes() == sk:
            break
    final = im
    fk, s_arr, f_arr = key(final), np.asarray(stats_im).astype(int), np.asarray(final).astype(int)
    shown = final.tobytes() != sk and ncol(final) > 1

    def kind(k):
        m = uniq[k]
        if m.tobytes() == sk:
            return "stats"
        if shown and k == fk:
            return "code"
        c = m.getcolors(4096)
        if c and len(c) == 1:
            return "blank #%02X%02X%02X" % c[0][1]
        a = np.asarray(m).astype(int)
        if a.shape == s_arr.shape and (a <= s_arr).all():
            return "stats dimmed"
        if shown and a.shape == f_arr.shape and (a <= f_arr).all():
            return "code dimmed"
        return "other"
    kinds = [kind(k) for k in seq]
    runs = []
    for i, kd in enumerate(kinds):
        if runs and runs[-1][0] == kd:
            runs[-1][2] += 1
        else:
            runs.append([kd, i + 1, 1])
    others = []
    if save:
        for i, kd in enumerate(kinds):
            if kd == "other" and seq[i] not in others and len(others) < 12:
                others.append(seq[i])
                uniq[seq[i]].save(save / f"{tag}_other_f{i + 1:04d}.png")
    first = lambda pred: next((i + 1 for i, kd in enumerate(kinds) if pred(kd)), None)     # noqa: E731
    steps = [fcs[i] - fcs[i - 1] for i in range(1, len(fcs))]

    def loud(sel):
        v = [snd[i] for i in range(len(snd)) if sel(kinds[i]) and snd[i] is not None]
        return dict(frames=len(v), mean_rms=round(float(np.mean(v)), 1) if v else None,
                    silent_frames=sum(1 for x in v if x < 1.0)) if v else None
    res = dict(button=button, held_frames=hold, press_forced_through_work_ram_00A9=force, frames_run=len(seq), code_shown=shown,
               runs_kind_first_frame_count=runs,
               first_frame_not_the_stats_page=first(lambda kd: kd != "stats"),
               first_blank_frame=first(lambda kd: kd.startswith("blank")),
               first_frame_with_any_of_the_code=first(lambda kd: kd in ("code", "code dimmed")),
               first_frame_with_the_finished_code=first(lambda kd: kd == "code") if shown else None,
               other_frames=sum(1 for kd in kinds if kd == "other"),
               frame_counter_steps={str(s): steps.count(s) for s in sorted(set(steps))},
               frame_counter_stalls_at_frames=[i + 2 for i, s in enumerate(steps) if s != 1][:40],
               audio=dict(stats_page=loud(lambda kd: kd in ("stats", "stats dimmed")),
                          blank=loud(lambda kd: kd.startswith("blank")),
                          code=loud(lambda kd: kd in ("code", "code dimmed"))))
    return res, final


def code_screen(e, s_stats, s_code, final):
    """The code's screen against the stats page it came from: registers, colours, sprites, the memory it wrote."""
    r = regs(s_code)
    d = np.nonzero(s_stats["vram"] != s_code["vram"])[0]
    x, y = np.frombuffer(s_stats["ram"], np.uint8), np.frombuffer(s_code["ram"], np.uint8)
    rdif = np.nonzero(x != y)[0]
    out = dict(picture_size=list(final.size), picture_colours=sorted("#%02X%02X%02X" % c[1] for c in final.getcolors(4096)),
               registers=r, registers_on_the_stats_page=regs(s_stats), sprites_on_screen_in_oam=len(oam_visible(s_code)),
               sprites_layer_enabled=bool(int(r.get("TM $212C", "$00")[1:], 16) & 0x10) if "TM $212C" in r else None,
               cgram_changed_from_stats_page=sum(1 for k in range(256) if s_stats["cgram"][k] != s_code["cgram"][k]),
               cgram_first_16=[f"${c:04X}" for c in s_code["cgram"][:16]],
               vram_words_changed_from_stats_page=int(d.size), vram_ranges_changed=ranges(d)[:60],
               work_ram_bytes_changed_from_stats_page=int(rdif.size),
               work_ram_ranges_changed=[ram_name(int(a.split("-")[0], 16)) + ("-" + ram_name(int(a.split("-")[1], 16)) if "-" in a else "")
                                        for a in ranges([int(i) for i in rdif], "{:05X}")][:60])
    if s_code["bw"]:
        bx, by = np.frombuffer(s_stats["bw"], np.uint8), np.frombuffer(s_code["bw"], np.uint8)
        bd = np.nonzero(bx != by)[0]
        out["bw_ram_bytes_changed_from_stats_page"] = int(bd.size)
        out["bw_ram_ranges_changed"] = ranges([int(i) for i in bd], "${:05X}")[:60]
    return out


def after_return(e, out, name):
    """The common walk once the exit press is made (the same presses on both paths, fixed waits): the menu's frames,
    then Player Stats again, Game Stats, Scoring Summary, Penalty Summary, Period Stats, and Exit Game followed."""
    seq, cps = [], []
    for _ in range(400):
        seq.append(key(image(e)))

    def cp(label):
        im = image(e)
        im.save(out / f"{name}_{len(cps):02d}_{label.replace(' ', '_')}.png")
        cps.append((label, im, snapshot(e), dict(psitem=e.w(PSITEM), sflags=f"${e.w(SFLAGS):04X}", gsp=e.w(GSP))))
    cp("menu after return")
    for item, label in ((5, "Player Stats again"), (2, "Game Stats"), (6, "Scoring Summary"), (7, "Penalty Summary"),
                        (8, "Period Stats")):
        goto(e, item)
        e.run(4, hold=["B"])
        e.run(250)
        cp(label)
        e.run(4, hold=["START"])
        e.run(250)
        cp("menu after " + label)
    goto(e, 0)
    e.run(4, hold=["B"])
    for j in range(5):
        e.run(240)
        cp(f"Exit Game +{240 * (j + 1)}")
    return seq, cps


def compare_paths(a, b, sa1):
    seq_a, cps_a = a
    seq_b, cps_b = b
    bad = [i for i in range(len(seq_a)) if seq_a[i] != seq_b[i]]
    out = dict(menu_frames_after_the_exit_press=len(seq_a), frames_differing=len(bad),
               first_differing=bad[0] + 1 if bad else None, frames_differing_ranges=ranges([i + 1 for i in bad], "{}"),
               checkpoints=[])
    if bad:
        best = max(range(-150, 151), key=lambda d: sum(1 for i in range(150, 250) if seq_a[i + d] == seq_b[i]))
        out["best_shift"] = dict(frames=best, matches_of_100=sum(1 for i in range(150, 250) if seq_a[i + best] == seq_b[i]))
    for (label, ia, sa, ma), (_, ib, sb, mb) in zip(cps_a, cps_b):
        out["checkpoints"].append(dict(screen=label, pictures_equal=ia.tobytes() == ib.tobytes(), picture_difference=pix_diff(ia, ib),
                                       state_control=ma, state_qr=mb, **snap_diff(sa, sb, sa1)))
    return out


def check_end(rom, out, res):
    sa1 = is_sa1(rom)
    data = Path(rom).read_bytes()
    e = load(rom, out, "end")
    base = e.serialize()
    image(e).save(out / "end_menu.png")
    n, stats_im, ok = open_item(e, 5)
    stats_im.save(out / "end_player_stats.png")
    res["end_player_stats"] = dict(item_reached=ok, frames_from_B_to_the_settled_page=n, statcolumn=e.w(STATCOL),
                                   gsp=e.w(GSP), gmode=f"${e.w(GMODE):04X}")
    S, snap_s = e.serialize(), snapshot(e)
    # ---- checks 1 and 5
    tl, final = show_code(e, stats_im, save=out, tag="end_x")
    if not tl["code_shown"]:
        # nothing came: where does the press arrive? Work RAM $00A9 (what the hook reads) and, on an SA-1 build,
        # I-RAM $30A9 (the direct page's d1 there; Snes9x keeps I-RAM in the state's FIL block), X held 12 frames
        e.unserialize(S)
        seen = []
        for _ in range(12):
            e.run(1, hold=["X"])
            fil = blocks(e.serialize()).get("FIL", b"")
            seen.append(dict(pad_word_0776=f"${e.w(0x0776):04X}", work_ram_00A9=f"${e.ram[0xA9] | e.ram[0xAA] << 8:04X}",
                             i_ram_30A9=f"${fil[0x30A9] | fil[0x30AA] << 8:04X}" if len(fil) > 0x30AA else None))
        res["check1_natural_press"] = dict(code_shown=False, timeline=tl, x_held_12_frames=seen,
                                           settings_table=hook_settings(data))
        e.force = True
        res["forced"] = ("X at the pad shows no code on this build. Everything below is with the press FORCED: the "
                         "button's bit written to work RAM $00A9 (the address the hook reads) on the frames it is held")
        e.unserialize(S)
        tl, final = show_code(e, stats_im, save=out, tag="end_x")
    else:
        res["check1_natural_press"] = dict(code_shown=True, settings_table=hook_settings(data))
        back = e.serialize()
        e.unserialize(S)
        seen = []
        for _ in range(6):
            e.run(1, hold=["X"])
            fil = blocks(e.serialize()).get("FIL", b"")
            seen.append(dict(pad_word_0776=f"${e.w(0x0776):04X}", work_ram_00A9=f"${e.ram[0xA9] | e.ram[0xAA] << 8:04X}",
                             i_ram_30A9=f"${fil[0x30A9] | fil[0x30AA] << 8:04X}" if len(fil) > 0x30AA else None))
        res["check1_natural_press"]["x_held_6_frames"] = seen
        e.unserialize(S)
        alone = [image(e).tobytes() != stats_im.tobytes() for _ in range(1800)]
        res["extra_player_stats_left_alone_1800_frames"] = dict(frames_not_the_stats_page=sum(alone), psitem=e.w(PSITEM),
                                                                gsp=e.w(GSP), sflags=f"${e.w(SFLAGS):04X}")
        tla, fa = show_code(e, stats_im)
        res["extra_player_stats_left_alone_1800_frames"]["x_then"] = dict(
            code_shown=tla["code_shown"], finished_code_at_frame=tla["first_frame_with_the_finished_code"],
            same_picture_as_the_first_code=fa.tobytes() == final.tobytes())
        e.unserialize(back)
    final.save(out / "end_code.png")
    res["check5_timeline"] = tl
    res["check1_code"] = decode_image(final) if tl["code_shown"] else dict(ok=False, fault="no code came")
    res["check1_numbers_from_ram"] = numbers(e)
    res["check1_payload_against_ram"] = payload_against_ram(e, res["check1_code"].get("payload_base45_hex"), data)
    snap_c, Cs = snapshot(e), e.serialize()
    res["code_screen"] = code_screen(e, snap_s, snap_c, final)
    text = res["check1_code"].get("text")
    print("check 1:", res["check1_code"].get("ok"), text, flush=True)
    # the work RAM written at any frame from the press to the code (the buffer's reach), low RAM and the stack apart
    e.unserialize(S)
    r0 = np.frombuffer(bytes(e.ram), np.uint8).copy()
    ever = np.zeros(r0.size, bool)
    for i in range(tl["frames_run"]):
        if e.force and i <= 4:
            poke_joy(e, MASK["X"] if i < 4 else 0)
        e.run(1, hold=["X"] if i < 4 else [])
        ever |= np.frombuffer(bytes(e.ram), np.uint8) != r0
    hi = np.nonzero(ever)[0]
    hi = hi[hi >= 0x2000]
    res["code_screen"]["work_ram_above_$7E:2000_differing_from_the_stats_page_at_any_frame_(sampled_each_frame)"] = [
        ram_name(int(x.split("-")[0], 16)) + ("-" + ram_name(int(x.split("-")[1], 16)) if "-" in x else "")
        for x in ranges([int(i) for i in hi], "{:05X}")][:80]
    if getattr(e, "bw", None) is not None:
        e.unserialize(S)
        b0 = np.frombuffer(bytes(e.bw), np.uint8).copy()
        everb = np.zeros(b0.size, bool)
        for i in range(tl["frames_run"]):
            if e.force and i <= 4:
                poke_joy(e, MASK["X"] if i < 4 else 0)
            e.run(1, hold=["X"] if i < 4 else [])
            everb |= np.frombuffer(bytes(e.bw), np.uint8) != b0
        hb = np.nonzero(everb)[0]
        res["code_screen"]["bw_ram_outside_low_ram_differing_at_any_frame"] = ranges(
            [int(i) for i in hb if not 0x6100 <= i < 0x8000], "${:05X}")[:80]
    # the same span without X: the frame counter and the sound, for check 5
    e.unserialize(S)
    e.sound.take()
    fcs, snd = [], []
    for _ in range(tl["frames_run"]):
        e.run(1)
        fcs.append(e.w(FC))
        snd.append(e.sound.take())
    v = [x for x in snd if x is not None]
    res["check5_control_no_press"] = dict(frames=len(fcs), frame_counter_advance=fcs[-1] - fcs[0] + 1,
                                          audio_mean_rms=round(float(np.mean(v)), 1) if v else None,
                                          audio_silent_frames=sum(1 for x in v if x < 1.0))
    lowload.breathe()
    # ---- check 2: back from the code against the page left without X, after the same number of frames
    T = tl["frames_run"]
    e.unserialize(S)
    e.run(T)
    e.run(4, hold=["START"])
    a = after_return(e, out, "ctl")
    e.unserialize(Cs)
    tap(e, "START")
    b = after_return(e, out, "qr")
    res["check2_return"] = compare_paths(a, b, sa1)
    res["check2_return"]["how"] = (f"control: the settled Player Stats page, {T} frames, START; code path: X, the code "
                                   f"({T} frames from the same state), START; then the same presses on both")
    shift = res["check2_return"].get("best_shift")
    if shift and shift["frames"] and shift["matches_of_100"] >= 90:
        # the code's path came back earlier or later: the control's wait changed by that, for the same menu frames
        d = shift["frames"]
        for wait in (T - d, T + d):
            if wait < 0:
                continue
            e.unserialize(S)
            e.run(wait)
            e.run(4, hold=["START"])
            a2 = after_return(e, out, "ctl2")
            c2 = compare_paths(a2, b, sa1)
            if c2["frames_differing"] < res["check2_return"]["frames_differing"]:
                c2["how"] = f"as above, the control waiting {wait} frames instead of {T} (the menu's frames then line up)"
                res["check2_return_realigned"] = c2
                break
    lowload.breathe()
    # ---- every button on the code
    menu_ref = b[1][0][1].crop((0, 0, 256, 88))
    for forced in ((False, True) if e.force else (False,)):
        btn = {}
        for bt in BUTTONS:
            e.unserialize(Cs)
            left = None
            for n in range(1, 301):
                if forced and n <= 5:
                    poke_joy(e, MASK[bt] if n <= 4 else 0)
                im = image(e, [bt] if n <= 4 else [])
                if left is None and im.tobytes() != final.tobytes():
                    left = n
            im = image(e)
            btn[bt] = dict(first_frame_not_the_code=left, back_on_the_pause_menu_after_300=im.crop((0, 0, 256, 88)).tobytes() == menu_ref.tobytes(),
                           psitem=e.w(PSITEM))
        res["extra_buttons_on_the_code" + ("_forced" if forced else "_at_the_pad" if e.force else "")] = btn
    # no button: the code stays?
    e.unserialize(Cs)
    stay = sum(1 for _ in range(1800) if image(e).tobytes() != final.tobytes())
    res["extra_code_left_alone_1800_frames"] = dict(frames_not_the_code=stay, frame_counter_advance=None)
    # ---- X held, X twice, a button during the build
    if e.force:
        res["extra_x_held_600_frames"] = "not run: the press is forced (a held button cannot be told from a new press each frame)"
    else:
        e.unserialize(S)
        tlh, fh = show_code(e, stats_im, hold=600, limit=1200, stable=200)
        after_im = [image(e) for _ in range(200)][-1]
        res["extra_x_held_600_frames"] = dict(timeline=tlh, same_code=fh.tobytes() == final.tobytes(),
                                              still_the_code_200_frames_after=after_im.tobytes() == final.tobytes())
    e.unserialize(S)
    tap(e, "X", 4, 10)
    tl2, f2 = show_code(e, stats_im, hold=4, limit=1200, stable=200)
    res["extra_x_twice_14_frames_apart"] = dict(timeline_from_the_second_press=tl2, ends_on_the_code=f2.tobytes() == final.tobytes(),
                                                ends_on_the_stats_page=f2.tobytes() == stats_im.tobytes())
    f2.save(out / "end_x_twice.png")
    mid = (tl["first_blank_frame"] or 40) + 30
    for bt in ("B", "START"):
        e.unserialize(S)
        tap(e, "X", 4, mid - 4)
        tl3, f3 = show_code(e, stats_im, button=bt, hold=4, limit=1500, stable=200)
        f3.save(out / f"end_x_then_{bt}_during_build.png")
        res[f"extra_{bt}_pressed_during_the_build_(frame_{mid})"] = dict(
            runs=tl3["runs_kind_first_frame_count"], ends_on_the_code=f3.tobytes() == final.tobytes(),
            ends_on_the_stats_page=f3.tobytes() == stats_im.tobytes(),
            ends_on_the_pause_menu=f3.crop((0, 0, 256, 88)).tobytes() == menu_ref.tobytes())
    lowload.breathe()
    # ---- X during the stats page's fade-in
    e.unserialize(base)
    goto(e, 5)
    e.run(4, hold=["B"])
    e.run(40)
    tap(e, "X")
    n2, im2 = settle(e)
    res["extra_x_during_the_fade_in_(44_frames_after_B)"] = dict(settles_on_the_stats_page=im2.tobytes() == stats_im.tobytes(),
                                                                 statcolumn=e.w(STATCOL))
    # ---- the other team, each column, the list scrolled
    var = {}
    e.unserialize(S)
    e.run(4, hold=["Y"])
    _, imy = settle(e)
    imy.save(out / "end_player_stats_other_team.png")
    tly, fy = show_code(e, imy)
    dy = decode_image(fy) if tly["code_shown"] else {}
    var["after Y (the other team shown)"] = dict(page_changed=imy.tobytes() != stats_im.tobytes(), code_shown=tly["code_shown"],
                                                 decodes=dy.get("ok"), same_text=dy.get("text") == text,
                                                 same_picture=fy.tobytes() == final.tobytes(),
                                                 finished_code_at_frame=tly["first_frame_with_the_finished_code"])
    col0 = last_col = None
    for side in ("RIGHT", "LEFT"):
        last_col = None
        for k in range(1, 9):
            e.unserialize(S)
            col0 = e.w(STATCOL)
            for _ in range(k):
                press(e, side, 40)
            col = e.w(STATCOL)
            _, imc = settle(e, quiet=20)
            if k > 1 and col == last_col:
                break
            last_col = col
            imc.save(out / f"end_player_stats_{side.lower()}{k}_col{col}.png")
            tlc, fc_ = show_code(e, imc)
            dc = decode_image(fc_) if tlc["code_shown"] else {}
            var[f"{side} x{k} (statcolumn {col0} -> {col})"] = dict(
                page_changed=imc.tobytes() != stats_im.tobytes(), code_shown=tlc["code_shown"], decodes=dc.get("ok"),
                same_text=dc.get("text") == text, same_picture=fc_.tobytes() == final.tobytes(),
                finished_code_at_frame=tlc["first_frame_with_the_finished_code"])
    e.unserialize(S)
    for _ in range(4):
        press(e, "DOWN", 30)
    _, imd = settle(e, quiet=20)
    imd.save(out / "end_player_stats_down4.png")
    tld, fd = show_code(e, imd)
    dd = decode_image(fd) if tld["code_shown"] else {}
    var["DOWN x4 (the list scrolled)"] = dict(page_changed=imd.tobytes() != stats_im.tobytes(), code_shown=tld["code_shown"],
                                              decodes=dd.get("ok"), same_text=dd.get("text") == text,
                                              same_picture=fd.tobytes() == final.tobytes())
    res["extra_variants"] = var
    # ---- the code a second time in the same visit to the menu, and after the other pages
    e.unserialize(Cs)
    tap(e, "START", 4, 400)
    n3, im3, _ = open_item(e, 5)
    tl4, f4 = show_code(e, im3)
    d4 = decode_image(f4) if tl4["code_shown"] else {}
    res["extra_code_a_second_time"] = dict(code_shown=tl4["code_shown"], decodes=d4.get("ok"), same_text=d4.get("text") == text,
                                           same_picture=f4.tobytes() == final.tobytes(),
                                           stats_page_same_as_first_time=im3.tobytes() == stats_im.tobytes())
    return e


def check_no_code(e, state, tag, out, res):
    """Check 3 on one state: Player Stats opened, X against no press (every frame), X held, then the page's own
    buttons on both paths."""
    ref = Image.open(out / "end_player_stats.png").convert("RGB")
    title = (64, 8, 192, 40)                              # the page's "PLAYER STATS" heading
    first = None
    for k in range(4):                                    # the list differs by build and moment (Timeout): by the heading
        e.unserialize(state)
        item = to_menu(e, tag)
        first = item if first is None else first
        item = (first, 5, 6, 7)[k]
        if k == 0:
            image(e).save(out / f"{tag}_menu.png")
        n, stats_im, ok = open_item(e, item)
        if stats_im.crop(title).tobytes() == ref.crop(title).tobytes():
            break
    stats_im.save(out / f"{tag}_player_stats.png")
    r = dict(item=item, item_reached=ok, heading_is_player_stats=stats_im.crop(title).tobytes() == ref.crop(title).tobytes(),
             frames_to_settle=n, gsp=e.w(GSP), gmode=f"${e.w(GMODE):04X}",
             sflags=f"${e.w(SFLAGS):04X}", statcolumn=e.w(STATCOL))
    S = e.serialize()

    def run(hold_frames, total=404):
        e.unserialize(S)
        seq = [key(image(e, ["X"] if i < hold_frames else [])) for i in range(total)]
        return seq, snapshot(e)
    a_seq, a_snap = run(0)
    def run_forced():
        e.unserialize(S)
        seq = []
        for i in range(404):
            if i <= 4:
                poke_joy(e, MASK["X"] if i < 4 else 0)
            seq.append(key(image(e, ["X"] if i < 4 else [])))
        return seq, snapshot(e)
    cases = [("x_4_frames", 4), ("x_held_200_frames", 200)] + ([("x_forced_through_work_ram_00A9", -1)] if getattr(e, "force", False) else [])
    for label, hf in cases:
        b_seq, b_snap = run(hf) if hf >= 0 else run_forced()
        bad = [i for i in range(len(a_seq)) if a_seq[i] != b_seq[i]]
        d = ram_diff(a_snap, b_snap, getattr(e, "sa1", False))
        r[label] = dict(frames=len(a_seq), frames_differing_from_no_press=len(bad), first=bad[0] + 1 if bad else None,
                        ram_bytes_differing_at_the_end=d["bytes_differing_elsewhere"] + d["bytes_differing_in_$7F:2780-$7F:74FF"],
                        ram_differing=d["elsewhere"][:20], bw_ram_differing=d.get("bw_ram", [])[:20],
                        vram_words_differing=int((a_snap["vram"] != b_snap["vram"]).sum()),
                        cgram_differing=sum(1 for k in range(256) if a_snap["cgram"][k] != b_snap["cgram"][k]))
        if bad:
            e.unserialize(S)
            for i in range(bad[0] + 30):
                im = image(e, ["X"] if i < hf else [])
            im.save(out / f"{tag}_{label}_differs.png")
    # the page still works: the same presses after X and after no press
    works = {}
    paths = {}
    for label, hf in (("no_press", 0), ("after_x", 4)):
        e.unserialize(S)
        for i in range(60):
            image(e, ["X"] if i < hf else [])
        steps = [("start", image(e), e.w(STATCOL))]
        for bt, wait in (("RIGHT", 60), ("LEFT", 60), ("Y", 200), ("DOWN", 60), ("START", 400)):
            e.run(4, hold=[bt])
            e.run(wait)
            steps.append((bt, image(e), e.w(STATCOL)))
        paths[label] = steps
        steps[-1][1].save(out / f"{tag}_{label}_after_START.png")
        r[f"{label}_after_START"] = dict(psitem=e.w(PSITEM), sflags=f"${e.w(SFLAGS):04X}", gsp=e.w(GSP), clock=e.w(CLOCK))
    for i in range(1, len(paths["no_press"])):
        bt, im_a, col_a = paths["no_press"][i]
        _, im_b, col_b = paths["after_x"][i]
        works[bt] = dict(changes_the_picture=im_a.tobytes() != paths["no_press"][i - 1][1].tobytes(),
                         same_picture_after_x=im_a.tobytes() == im_b.tobytes(), statcolumn=[col_a, col_b])
    r["page_buttons"] = works
    res[f"check3_{tag}"] = r
    print("check 3", tag, {k: (v.get("frames_differing_from_no_press") if isinstance(v, dict) else v) for k, v in r.items()
                           if k.startswith("x_")}, flush=True)


def check(rom, out):
    lowload.gentle()
    res = dict(rom=Path(rom).name, crc32="%08X" % (__import__("zlib").crc32(Path(rom).read_bytes()) & 0xFFFFFFFF),
               sa1_header=is_sa1(rom))
    e = check_end(rom, out, res)
    write(out, "results.json", res)
    for tag in ("live", "int1", "int2"):
        if (out / f"{tag}.state").exists():
            lowload.breathe()
            check_no_code(e, (out / f"{tag}.state").read_bytes(), tag, out, res)
        else:
            res[f"check3_{tag}"] = "no state"
    write(out, "results.json", res)


def quiet(rom, out, sub="quick"):
    """Check 4: the quick game's end (OUT/quick/end.state); sub "cvc": the computer game's (check 1 once more)."""
    lowload.gentle()
    q = out / sub
    e = load(rom, q, "end")
    res = dict(rom=Path(rom).name)
    n, stats_im, ok = open_item(e, 5)
    stats_im.save(q / "quiet_player_stats.png")
    tl, final = show_code(e, stats_im)
    if not tl["code_shown"] and e.sa1:
        res["forced"] = "X at the pad shows no code on this build: the press forced through work RAM $00A9"
        e.force = True
        e.unserialize((q / "end.state").read_bytes())
        n, stats_im, ok = open_item(e, 5)
        tl, final = show_code(e, stats_im)
    final.save(q / "quiet_code.png")
    res["timeline"] = tl
    res["code"] = decode_image(final) if tl["code_shown"] else dict(ok=False, fault="no code came")
    res["numbers_from_ram"] = numbers(e)
    res["payload_against_ram"] = payload_against_ram(e, res["code"].get("payload_base45_hex"), Path(rom).read_bytes())
    write(out, "results_quiet.json" if sub == "quick" else f"results_{sub}.json", res)
    print(sub + ":", res["code"].get("ok"), res["code"].get("text"), "score", res["numbers_from_ram"]["score"], flush=True)


def dense(rom, out):
    """How much fits: OUT/end.state with the statistics made dense in our copy's RAM, a level at a time, then the
    code. Level 5 (round 2): level 4 with both logs full (100 goals, 65 penalties); 6: level 1 with level 4's extra
    statistics, the logs as the game left them; 7: the game's own statistics with 12 goals and 14 penalties in the logs
    (a busy game). Level 1: every roster place's goals, assists, shots and PIM non-zero (no zero runs to shorten); 2: also 20
    scoring entries and 20 penalties; 3: also 40 and 40; 4 (the statistics builds): also every place's checks,
    giveaways, takeaways and blocks. Per level: does the code come, does it decode, the characters used (a 21-M code
    holds 5,712 data bits), the payload against RAM."""
    lowload.gentle()
    e = load(rom, out, "end")
    base = e.serialize()
    data = Path(rom).read_bytes()
    res = dict(rom=Path(rom).name, levels={})

    def fill(level):
        if level != 7:
            for a in (P_GOALS, P_ASSISTS, P_SHOTS, P_PIM):
                for i in range(52):
                    e.setb(a + i, 1 + (i * 7 + a) % 9)
        if level in (2, 3, 4, 5, 7):
            n = 20 if level == 2 else 40
            ng, npn = (100, 65) if level == 5 else (12, 14) if level == 7 else (n, n)   # level 5: both logs full
            for k in range(max(ng, npn)):
                when = ((k * 3) // max(ng, npn)) << 14 | (7 * k + 5)
                if k < ng:
                    for i, v in enumerate((when & 0xFF, when >> 8, (0x80 if k % 2 else 0) | 2, 1 + k % 17, 2 + k % 15, 3 + k % 13)):
                        e.setb(SCORSUM + 2 + 6 * k + i, v)
                        if e.sa1:
                            e.ram[SCORSUM + 2 + 6 * k + i] = v      # the first builds' hook read work RAM there on SA-1
                if k < npn:
                    for i, v in enumerate((when & 0xFF, when >> 8, (0x80 if k % 2 else 0) | (1 + k % 17), 0x14 + 2 * (k % 10))):
                        e.setb(PENLIST + 4 * k + i, v)
            e.setw(SCORSUM, 6 * ng)
            if e.sa1:
                e.ram[SCORSUM], e.ram[SCORSUM + 1] = (6 * ng) & 0xFF, (6 * ng) >> 8
            e.setw(PENCOUNT, npn)
        if level in (4, 5, 6):
            for i in range(52):
                e.ram[0x168E + i] = 1 + i % 11
                e.ram[0xFE40 + i] = 1 + i % 5
                for a in (0xFD14, 0xFD7C):
                    e.ram[a + 2 * i] = 1 + (i + a) % 13
                if e.bw is not None:
                    e.bw[0x5600 + i] = 1 + i % 5
                    for a in (0x5504, 0x556C):
                        e.bw[a + 2 * i] = 1 + (i + a) % 13
    for level in (1, 2, 3, 4, 5, 6, 7):
        e.unserialize(base)
        e.force = False
        fill(level)
        n, stats_im, ok = open_item(e, 5)
        S = e.serialize()
        tl, final = show_code(e, stats_im, limit=2500)
        if not tl["code_shown"] and e.sa1:
            e.force = True
            e.unserialize(S)
            tl, final = show_code(e, stats_im, limit=2500)
        final.save(out / f"dense_level{level}.png")
        d = decode_image(final) if tl["code_shown"] else dict(ok=False, fault="no code came")
        pr = payload_against_ram(e, d.get("payload_base45_hex"), data) if d.get("ok") else None
        after = [image(e) for _ in range(120)][-1]
        tap(e, "START", 4, 400)
        res["levels"][str(level)] = dict(
            press_forced=e.force, code_shown=tl["code_shown"], runs=tl["runs_kind_first_frame_count"][:12],
            frame_counter_steps=tl["frame_counter_steps"], decodes=d.get("ok"), stage=d.get("stage"), fault=d.get("fault"),
            version=d.get("version"), box=d.get("box"), characters=(d.get("segments") or [{}])[0].get("count"),
            bits_used=d.get("bits_used"), capacity_bits=d.get("capacity_bits"), text=d.get("text"),
            payload_bytes_after_zero_runs=pr and pr["bytes_after_zero_runs"], payload_fault=pr and pr["fault"],
            sections=pr and [dict(id=x["id"], length=x["length"], equals_ram=bool(x["equals_ram"])) for x in pr["sections"]],
            ram_fields_in_no_section=pr and pr["basic_ram_fields_in_no_section"],
            set_in_ram=dict(scoring_summary_goals=e.w(SCORSUM) // 6, penalty_log_count=e.w(PENCOUNT)),
            picture_colours=ncol(final), still_the_same_picture_120_frames_on=after.tobytes() == final.tobytes(),
            after_START=dict(psitem=e.w(PSITEM), gsp=e.w(GSP), frame_counter_runs=e.w(FC) != (e.run(1) or e.w(FC))))
        image(e).save(out / f"dense_level{level}_after_START.png")
        print(level, json.dumps(res["levels"][str(level)])[:700], flush=True)
        lowload.breathe()
    write(out, "results_dense.json", res)


def highlight(rom, out):
    """A playoff game for the highlights: from live.state OptPlayMode 2, the period's clock to 2 s, the menu after it
    left alone until gmode bit $10 (another game's highlight). In the highlight, 120 frames in: left alone 300 frames;
    each button (4 frames): frames differing, when bit $10 clears, any two-colour frame (a code); on an SA-1 build X
    forced through work RAM $00A9 too. Then START, the menu awaited, Player Stats found by its heading, X there. Then
    the game played quickly to its end (the home score 1 so no overtime) and the same there, and the code after a
    playoff game."""
    lowload.gentle()
    title = (64, 8, 192, 40)
    e = load(rom, out, "end")
    _, ref, _ = open_item(e, 5)
    e.unserialize((out / "live.state").read_bytes())
    e.setw(PLAYMODE, 2)
    res = dict(rom=Path(rom).name, play_mode_set=2)

    def wait_hl(limit=30000):
        for f in range(limit):
            e.run(1)
            if e.w(GMODE) & 0x10:
                return f
        return None

    def watch(bt, forced=False, frames=300):
        seq, clear, two = [], None, 0
        for i in range(frames):
            if forced and i <= 4:
                poke_joy(e, MASK[bt] if i < 4 else 0)
            im = image(e, [bt] if bt and i < 4 else [])
            seq.append(key(im))
            if clear is None and not e.w(GMODE) & 0x10:
                clear = i + 1
            if ncol(im) == 2:
                two += 1
        return seq, clear, two, im

    def trials(tag):
        r = {}
        e.run(120)
        H = e.serialize()
        r["at"] = dict(gsp=e.w(GSP), gmode=f"${e.w(GMODE):04X}", sflags=f"${e.w(SFLAGS):04X}", clock=e.w(CLOCK))
        image(e).save(out / f"hl_{tag}.png")
        a0, clear0, _, _ = watch(None)
        e.unserialize(H)                                  # round 2: the reference too is run from the restored state
        a, clear0b, _, _ = watch(None)                    # (a restored state's frames can differ from the run it was
        r["left_alone_300_frames"] = dict(                # taken in: the core's own state, not the game's)
            bit_10_clears_at_frame=clear0b, frames_differing_between_the_first_run_and_a_restored_run=sum(
                1 for i in range(300) if a0[i] != a[i]))
        btn = {}
        for bt in BUTTONS:
            e.unserialize(H)
            b, clear, two, im = watch(bt)
            btn[bt] = dict(frames_differing_from_no_press=sum(1 for i in range(300) if a[i] != b[i]),
                           bit_10_clears_at_frame=clear, two_colour_frames=two)
            if bt == "X":
                im.save(out / f"hl_{tag}_x_after_300.png")
        r["buttons_4_frames"] = btn
        if e.sa1:
            e.unserialize(H)
            b, clear, two, im = watch("X", forced=True)
            r["x_forced_through_work_ram_00A9"] = dict(frames_differing_from_no_press=sum(1 for i in range(300) if a[i] != b[i]),
                                                       bit_10_clears_at_frame=clear, two_colour_frames=two)
            poke_joy(e, 0)
        # START, then the menu, then Player Stats by its heading
        e.unserialize(H)
        press(e, "START", 60)
        ready = None
        for k in range(60):
            if not e.w(GMODE) & 0x10:
                p0 = e.w(PSITEM)
                press(e, "DOWN", 20)
                if e.w(PSITEM) != p0:
                    ready = 60 + 80 * k
                    break
            e.run(56)
        st = dict(menu_answers_after_frames=ready, gsp=e.w(GSP), gmode=f"${e.w(GMODE):04X}", sflags=f"${e.w(SFLAGS):04X}")
        image(e).save(out / f"hl_{tag}_after_START.png")
        if ready is not None:
            P = e.serialize()
            for item in (5, 6, 7):
                e.unserialize(P)
                n, im, ok = open_item(e, item)
                if im.size == ref.size and im.crop(title).tobytes() == ref.crop(title).tobytes():
                    Q = e.serialize()
                    na = [key(image(e)) for _ in range(404)]
                    e.unserialize(Q)
                    xb = [key(image(e, ["X"] if i < 4 else [])) for i in range(404)]
                    st["player_stats"] = dict(item=item, gsp=e.w(GSP), gmode=f"${e.w(GMODE):04X}",
                                              x_against_no_press_404_frames_differing=sum(1 for i in range(404) if na[i] != xb[i]))
                    if e.sa1:
                        e.unserialize(Q)
                        xf = []
                        for i in range(404):
                            if i <= 4:
                                poke_joy(e, MASK["X"] if i < 4 else 0)
                            xf.append(key(image(e, ["X"] if i < 4 else [])))
                        st["player_stats"]["x_forced_against_no_press_differing"] = sum(1 for i in range(404) if na[i] != xf[i])
                    break
            else:
                st["player_stats"] = "not found on items 5-7"
        r["after_START"] = st
        e.unserialize(H)
        return r
    e.run(600)
    e.setw(CLOCK, 2)
    f = wait_hl()
    res["intermission_1"] = dict(frames_to_the_highlight=f)
    if f is not None:
        res["intermission_1"].update(trials("int1"))
    write(out, "results_highlight.json", res)
    # on to the game's end: out of the highlights (START whenever one runs), quick periods
    lowload.breathe()
    still, last, f = 0, None, 0
    while f < 300000 and e.w(GSP) < 4:
        e.run(10)
        f += 10
        c, g = e.w(CLOCK), e.w(GSP)
        if e.w(GMODE) & 0x10:
            press(e, "START", 30)
            still = 0
            continue
        if g == 2 and e.w(SCORE) == e.w(SCORE + 2):
            e.setw(SCORE, e.w(SCORE) + 1)                   # no tie at the end of the 3rd: the game ends there
            e.setw(GOALS_P + 8, e.w(GOALS_P + 8) + 1)
        if 10 < c and e.w(CLOCKSTOP) == 0 and not e.w(SFLAGS) & 1 and e.w(0x1A10) == 0:
            e.setw(CLOCK, 2)
        still = still + 10 if c == last else 0
        last = c
        if still >= 900:
            press(e, "START", 20)
            still = 0
    res["game_end"] = dict(gsp=e.w(GSP), score=[e.w(SCORE), e.w(SCORE + 2)], gmode=f"${e.w(GMODE):04X}", frames=f)
    if e.w(GSP) >= 4 and not e.w(GMODE) & 0x10:
        e.run(300)
        E = e.serialize()
        image(e).save(out / "hl_end_menu.png")
        f = wait_hl()
        res["game_end"]["frames_to_the_highlight"] = f
        if f is not None:
            res["game_end"].update(trials("end"))
        # and the code itself after a playoff game, before any highlight
        e.unserialize(E)
        n, stats_im, ok = open_item(e, 5)
        e.force = False
        Sx = e.serialize()
        tl, final = show_code(e, stats_im)
        if not tl["code_shown"] and e.sa1:
            e.force = True
            e.unserialize(Sx)
            tl, final = show_code(e, stats_im)
        final.save(out / "hl_end_code.png")
        d = decode_image(final) if tl["code_shown"] else {}
        res["game_end"]["code_before_the_highlight"] = dict(code_shown=tl["code_shown"], press_forced=e.force, decodes=d.get("ok"),
                                                            text=d.get("text"), gmode=f"${e.w(GMODE):04X}", play_mode=e.w(PLAYMODE))
    write(out, "results_highlight.json", res)
    print(json.dumps(res)[:3000], flush=True)


def retail(rom, out):
    """The unchanged game: a quick game, Player Stats after it, each button against no press."""
    lowload.gentle()
    if not (out / "quick" / "end.state").exists():
        play(rom, out / "quick", quick=True)
        return print("played: run again for the check (one emulator a process)")
    e = load(rom, out / "quick", "end")
    n, stats_im, ok = open_item(e, 5)
    stats_im.save(out / "retail_player_stats.png")
    S = e.serialize()
    a = [key(image(e)) for _ in range(404)]
    res = dict(rom=Path(rom).name, item_reached=ok, buttons={})
    for bt in BUTTONS:
        e.unserialize(S)
        b = [key(image(e, [bt] if i < 4 else [])) for i in range(404)]
        bad = [i for i in range(404) if a[i] != b[i]]
        res["buttons"][bt] = dict(frames_differing_from_no_press=len(bad), first=bad[0] + 1 if bad else None,
                                  statcolumn=e.w(STATCOL), psitem=e.w(PSITEM))
    write(out, "results_retail.json", res)
    print(json.dumps(res, indent=1), flush=True)


# ---------------------------------------------------------------------------------------------- round 2: penalties
PENBUF, TMPEN, TMPENMIN, OPTFIGHTS, PFL, PFTEAM, PNUM = 0x15DE, 0x174A, 0x174E, 0xE708, 0x1283, 0x1503, 0x12A3
PEN_NAMES = {0x14: "Roughing ($14)", 0x18: "Charging", 0x1A: "Slashing", 0x1C: "Roughing ($1C)", 0x1E: "Cross Check",
             0x20: "Hooking", 0x22: "Tripping", 0x24: "Penalty Shot", 0x26: "Interference", 0x28: "Holding",
             0x2A: "Fighting ($2A)", 0x2C: "Fighting ($2C)", 0x2E: "Instigator", 0x30: "Penalty (the delayed call's sign)"}
FIGHTS = {"on": 0, "off": 1, "whistle": 2}


def blk(e, a, n):
    buf, o = e.at(a)
    return C.string_at(C.addressof(buf) + o, n)


def pens_game(e, data, live, n, fights, mem, pads, cvc_mod, out, keep=False, cap=None, limit=400000):
    """One computer game from the in-memory start, followed every frame (see the module's docstring): the record."""
    e.unserialize(live)
    e.setw(OPTPEN, 2)
    e.setw(0x0792, (0x9E37 * (n + 1)) & 0xFFFF or 1)
    e.setw(0x0794, (0x7F4A * (n + 3)) & 0xFFFF or 1)
    if fights is not None:
        e.setw(OPTFIGHTS, fights)
    if cap:
        cap(e)
    cvc_mod.computer_only(mem)
    f = still = 0
    last, prev, ints, ev, calls, seen, infight, eps = None, None, {}, [], [], {}, False, 0
    g = c = 0
    while f < limit:
        e.run(1)
        f += 1
        A = blk(e, PENBUF, 0x60)
        T = blk(e, 0x1742, 0x9C)
        ss = e.w(SCORSUM)
        g, c, pc = A[0x52] | A[0x53] << 8, A[0x54] | A[0x55] << 8, A[0x5E] | A[0x5F] << 8
        k = (A[:64], pc, T[8:16], T[0x4C:0x50], ss)
        if k != prev:
            d = dict(f=f, p=g, c=c)
            if prev is None or k[0] != prev[0]:
                cur = {sl: A[sl] | A[sl + 1] << 8 for sl in range(0, 64, 2) if A[sl] | A[sl + 1]}
                d["buf"] = ["%d:%04X" % (sl // 2, w) for sl, w in cur.items()]
                for sl, w in cur.items():
                    if seen.get(sl) != w & 0x7FFF and (w & 0xFF) in PEN_NAMES:
                        ob = w >> 8 & 0x7F
                        calls.append(dict(f=f, p=g, c=c, code=w & 0xFF, obj=ob, new=bool(w & 0x8000),
                                          team="away" if e.w(PFTEAM + 2 * ob) else "home" if ob < 12 else None,
                                          place=e.w(PNUM + 2 * ob) & 0xFF if ob < 12 else None))
                seen = {sl: w & 0x7FFF for sl, w in cur.items()}
            if prev is not None and pc != prev[1]:
                d["log"] = pc
                d["entries"] = [rd(e, PENLIST + 4 * j, 4).hex() for j in range(min(prev[1], pc), min(pc, 80))]
            if prev is None or k[2] != prev[2]:
                d["tw"] = [T[8] | T[9] << 8, T[10] | T[11] << 8]
                d["pm"] = [T[12] | T[13] << 8, T[14] | T[15] << 8]
            if prev is None or k[3] != prev[3]:
                d["score"] = [T[0x4C] | T[0x4D] << 8, T[0x4E] | T[0x4F] << 8]
            if prev is None or ss != prev[4]:
                d["ss"] = ss
            ev.append(d)
            prev = k
        P = blk(e, PFL, 24)
        now = any(P[2 * j + 1] & 0x04 for j in range(12))
        if now != infight:
            infight = now
            eps += now
            ev.append(dict(f=f, p=g, c=c, fight="starts" if now else "ends",
                           fighters=[j for j in range(12) if P[2 * j + 1] & 0x04]))
        if f % 10:
            continue
        if c > 300 and g < 3:
            e.setw(CLOCK, 300)
        if g < 4 and f % 600 == 0 and e.w(0x1A10) == 0 and c > 4:
            cvc_mod.computer_only(mem)
            if fights is not None:
                e.setw(OPTFIGHTS, fights)
        elif pads and c <= 4 and g < 4:
            for a, v in pads.items():
                mem.setw(a, v)
        if f % 6000 == 0:
            lowload.breathe()
        still = still + 10 if c == last else 0
        last = c
        if g >= 4:
            break
        if still >= 900:
            if g in (1, 2) and g not in ints:
                ints[g] = e.serialize()
            press(e, "START", 20)
            still = 0
    e.run(300)
    end = e.serialize()
    nums = numbers(e)
    tw = [e.w(TMPEN), e.w(TMPEN + 2)]
    logn = e.w(PENCOUNT)
    ents = [rd(e, PENLIST + 4 * j, 4) for j in range(min(logn, 80))]
    split = [sum(1 for r in ents if not r[2] & 0x80), sum(1 for r in ents if r[2] & 0x80)]
    gp = nums["goals_by_period"]
    rec = dict(game=n, fights_option=fights, frames=f, finished=g >= 4, optfights_at_end=e.w(OPTFIGHTS) if e.sa1 else None,
               team_ids=nums["team_ids"], score=nums["score"], goals_by_period=gp, shots_by_period=nums["shots_by_period"],
               overtime_played=any(d.get("p") == 3 for d in ev),
               team_penalties_words=tw, team_penalty_minutes_words=[e.w(TMPENMIN), e.w(TMPENMIN + 2)],
               log_count=logn, log_split_home_away=split,
               log_entries=[dict(raw=r.hex(), period=(r[1] >> 6) + 1, secs=(r[0] | r[1] << 8) & 0x3FFF,
                                 team="away" if r[2] & 0x80 else "home", place=r[2] & 0x7F, code=r[3],
                                 name=PEN_NAMES.get(r[3], "?")) for r in ents],
               words_sum_equals_log_count=tw[0] + tw[1] == logn, words_equal_log_split=tw == split,
               calls_in_penbuf=calls, fight_episodes=eps,
               summary_goals=e.w(SCORSUM) // 6, summary_bytes=e.w(SCORSUM), goals_by_period_sum=sum(gp["home"]) + sum(gp["away"]),
               score_sum=nums["score"]["home"] + nums["score"]["away"],
               scoring_summary=nums["scoring_summary"],
               one_timers=nums["team_words"]["one-timers $17D6"], one_timer_goals=nums["team_words"]["one-timer goals $17DA"],
               events=ev)
    rec["summary_equals_goals_by_period"] = rec["summary_goals"] == rec["goals_by_period_sum"] == rec["score_sum"]
    # the code at this game's end: X at the pad, read, compared with RAM
    _, stats_im, ok = open_item(e, 5)
    e.force = False
    tl, final = show_code(e, stats_im)
    code = dict(player_stats_reached=ok, shown_by_x_at_the_pad=tl["code_shown"], runs=tl["runs_kind_first_frame_count"][:8],
                finished_code_at_frame=tl["first_frame_with_the_finished_code"], frame_counter_steps=tl["frame_counter_steps"])
    if tl["code_shown"]:
        (out / "pens_codes").mkdir(exist_ok=True)
        final.save(out / "pens_codes" / f"g{n:03d}.png")
        d = decode_image(final)
        pr = payload_against_ram(e, d.get("payload_base45_hex"), data) if d.get("ok") else {}
        code.update(decodes=d.get("ok"), fault=d.get("fault"), version=d.get("version"), level=d.get("level"), mask=d.get("mask"),
                    rs_bad_blocks=d.get("rs_bad_blocks"), quiet_zone_modules=d.get("quiet_zone_modules"),
                    characters=(d.get("segments") or [{}])[0].get("count"), bits_used=d.get("bits_used"), text=d.get("text"),
                    header=pr.get("header"), payload_fault=pr.get("fault"), bytes_after_zero_runs=pr.get("bytes_after_zero_runs"),
                    sections=[dict(id=x["id"], length=x["length"], equals_ram=x["equals_ram"], all_zero=x["all_zero"],
                                   data_hex=x.get("data_hex"), found=x.get("found_in_memory")) for x in pr.get("sections", [])],
                    sections_matching_ram=pr.get("sections_matching_ram"), sections_total=pr.get("sections_total"),
                    fields_in_no_section=pr.get("basic_ram_fields_in_no_section"))
        extra = {k2: v for k2, v in nums["other_builds_extra_statistics_addresses"].items()}
        rec["extra_statistics_in_ram"] = extra
        rec["team_checks_words_$17B6"] = nums["team_words"]["checks $17B6"]
    rec["code"] = code
    otg = rec["one_timer_goals"]
    if keep and not (out / "end.state").exists() and (otg["home"] or otg["away"]) and 1 in ints and 2 in ints:
        (out / "live.state").write_bytes(live)
        (out / "int1.state").write_bytes(ints[1])
        (out / "int2.state").write_bytes(ints[2])
        (out / "end.state").write_bytes(end)
        rec["kept_as_the_check_states"] = True
    return rec


def pens_start(rom, out):
    import snes_60fps_cvc as cvc_mod
    e = boot(rom)
    e.force, e.sa1 = False, is_sa1(rom)
    to_play(e, rom, out / "pens_boot")
    found = e.w(OPTPEN)
    e.setw(OPTPEN, 2)
    mem = cvc_mod.Mem(e, str(rom))
    pads = {}
    for base, cnt in ((cvc_mod.CONT1TEAM, 5), (cvc_mod.PADSIDE, 5), (cvc_mod.C1PLAYER, 5), (cvc_mod.TEAMPADS, 2),
                      (cvc_mod.PLAYERPAD, 12)):
        for i in range(cnt):
            pads[base + 2 * i] = mem.w(base + 2 * i)
    live = e.serialize()
    steps, clocks = [], []
    for _ in range(240):
        e.run(1)
        steps.append(e.w(0x0ADB))
        clocks.append(e.w(CLOCK))
    info = dict(rom=Path(rom).name, penalties_option_found=found, optfights_found=e.w(OPTFIGHTS) if e.sa1 else None,
                play_mode=e.w(PLAYMODE), teams=[e.w(HOME), e.w(VIS)],
                timestep_0ADB_over_240_frames={str(v): steps.count(v) for v in sorted(set(steps))},
                clock_seconds_run_in_240_frames=clocks[0] - clocks[-1])
    return e, mem, pads, cvc_mod, live, info


def pens(rom, out, games, first=0, fights=None, keep=False):
    lowload.gentle()
    data = Path(rom).read_bytes()
    e, mem, pads, cvc_mod, live, info = pens_start(rom, out)
    if not e.sa1:
        fights = None
    print(json.dumps(info), flush=True)
    write(out, "pens_start.json", info)
    with open(out / "pens.jsonl", "a") as fh:
        for n in range(first, first + games):
            rec = pens_game(e, data, live, n, fights, mem, pads, cvc_mod, out, keep)
            rec["rom"] = Path(rom).name
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            print(n, "frames", rec["frames"], "score", rec["score"], "pens words", rec["team_penalties_words"], "log", rec["log_count"],
                  rec["log_split_home_away"], "ok" if rec["words_equal_log_split"] else "DIFFER", "| summary", rec["summary_goals"],
                  "gbp", rec["goals_by_period_sum"], "ok" if rec["summary_equals_goals_by_period"] else "DIFFER",
                  "| OT", rec["overtime_played"], "fights", rec["fight_episodes"], "1T goals", rec["one_timer_goals"],
                  "| code", rec["code"].get("decodes"), rec["code"].get("sections_matching_ram"), "/", rec["code"].get("sections_total"),
                  "at", rec["code"].get("finished_code_at_frame"), "kept" if rec.get("kept_as_the_check_states") else "", flush=True)
            lowload.breathe()


def pencap(rom, out, n=0):
    """The logs filled in our copy's RAM at the start of a computer game: the penalty log's count 63 (entries of a
    made-up pattern, the team words 32 / 31), the scoring summary 99 goals (594 bytes). Then the game: what the
    counts, the team words and the entries past the end do."""
    lowload.gentle()
    data = Path(rom).read_bytes()
    e, mem, pads, cvc_mod, live, info = pens_start(rom, out)

    def cap(e):
        for k in range(63):
            for i, v in enumerate((k & 0xFF, 0, (0x80 if k % 2 else 0) | (1 + k % 17), 0x1C)):
                e.setb(PENLIST + 4 * k + i, v)
        e.setw(PENCOUNT, 63)
        e.setw(TMPEN, 32)
        e.setw(TMPEN + 2, 31)
        for k in range(99):
            for i, v in enumerate((k & 0xFF, 0, (0x80 if k % 2 else 0) | 2, 1 + k % 17, 0xFF, 0xFF)):
                e.setb(SCORSUM + 2 + 6 * k + i, v)
        e.setw(SCORSUM, 594)
    before = None
    res = dict(rom=Path(rom).name, start=info, set_at_the_start="penalty log count 63, team words 32 / 31; scoring summary 594 bytes (99 goals)")
    e.unserialize(live)
    after_log = dict(bytes_after_the_log_before=rd(e, PENLIST + 4 * 65, 16).hex(), bytes_after_the_summary_before=rd(e, SCORSUM + 2 + 600, 16).hex())
    rec = pens_game(e, data, live, n, 0 if e.sa1 else None, mem, pads, cvc_mod, out, cap=cap)
    e.unserialize(live)
    res["game"] = {k: v for k, v in rec.items() if k not in ("events", "scoring_summary", "log_entries")}
    res["events_with_a_count_changing"] = [d for d in rec["events"] if any(k in d for k in ("log", "tw", "ss", "score"))]
    res["log_entries_62_on"] = rec["log_entries"][62:]
    res.update(after_log)
    write(out, "results_pencap.json", res)
    print(json.dumps(res["game"])[:3000], flush=True)
    for d in res["events_with_a_count_changing"]:
        print(d, flush=True)


def pens_calls(r):
    """Each penalty call seen in PenBuf matched to the log entry that followed it (the same number and team, in
    order); the calls with none, with what the events show next (a goal, the period's end)."""
    logs = []
    for d in r["events"]:
        for raw in d.get("entries", []):
            x = bytes.fromhex(raw)
            logs.append(dict(f=d["f"], code=x[3], team="away" if x[2] & 0x80 else "home", used=False))
    out = []
    for cl in r["calls_in_penbuf"]:
        if cl["code"] == 0x30:
            continue
        if cl["code"] == 0x2A and any(c2["code"] == 0x2C and c2["obj"] == cl["obj"] and 0 < c2["f"] - cl["f"] < 3000
                                      for c2 in r["calls_in_penbuf"]):
            continue                                     # the visiting fighter's entry: $2A re-coded $2C in its slot
        m = next((g for g in logs if not g["used"] and g["f"] >= cl["f"] and g["code"] == cl["code"] and g["team"] == cl["team"]), None)
        if m:
            m["used"] = True
            continue
        nxt = [d for d in r["events"] if cl["f"] < d["f"] <= cl["f"] + 1500 and ("score" in d or "fight" in d)]
        out.append(dict(game=r["game"], period=cl["p"] + 1, clock=cl["c"], code="$%02X" % cl["code"], name=PEN_NAMES.get(cl["code"]),
                        team=cl["team"], place=cl["place"],
                        next_1500_frames=[("goal %s at clock %d" % (d["score"], d["c"])) if "score" in d else "fight " + d["fight"]
                                          for d in nxt][:4]))
    return out, [g for g in logs if not g["used"]]


def pensreport(outs):
    for out in outs:
        p = Path(out) / "pens.jsonl"
        if not p.exists():
            continue
        recs = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
        codes, cnames, unl, orphan = {}, {}, [], []
        games = []
        for r in recs:
            for x in r["log_entries"]:
                codes[x["name"]] = codes.get(x["name"], 0) + 1
            for cl in r["calls_in_penbuf"]:
                nm = PEN_NAMES.get(cl["code"])
                cnames[nm] = cnames.get(nm, 0) + 1
            u, o = pens_calls(r)
            unl += u
            orphan += [dict(game=r["game"], **g) for g in o]
            same_time = {}
            for x in r["log_entries"]:
                same_time.setdefault((x["period"], x["secs"]), []).append(x["team"][0] + ":" + x["name"])
            last10 = [x for x in r["log_entries"] if x["secs"] >= 290 and x["period"] <= 3]
            gp = r["goals_by_period"]
            games.append(dict(game=r["game"], fights_option=r["fights_option"], score=[r["score"]["home"], r["score"]["away"]],
                              goals_by_period=[gp["home"], gp["away"]], overtime=r["overtime_played"],
                              words=r["team_penalties_words"], log_count=r["log_count"], log_split=r["log_split_home_away"],
                              penalties_agree=r["words_equal_log_split"] and r["words_sum_equals_log_count"],
                              summary_goals=r["summary_goals"], goals_agree=r["summary_equals_goals_by_period"],
                              fights=r["fight_episodes"], one_timer_goals=[r["one_timer_goals"]["home"], r["one_timer_goals"]["away"]],
                              logged_at_the_same_second=[v for v in same_time.values() if len(v) > 1],
                              logged_in_a_periods_last_10_s=len(last10),
                              code_decodes=r["code"].get("decodes"), code_by_x_at_the_pad=r["code"].get("shown_by_x_at_the_pad"),
                              code_sections_equal_ram=[r["code"].get("sections_matching_ram"), r["code"].get("sections_total")],
                              code_finished_at_frame=r["code"].get("finished_code_at_frame"), characters=r["code"].get("characters")))
        res = dict(folder=str(out), rom=recs[0].get("rom") if recs else None, games=len(recs),
                   penalties_logged=sum(r["log_count"] for r in recs), logged_by_name=codes, calls_in_penbuf_by_name=cnames,
                   team_words_total=sum(sum(r["team_penalties_words"]) for r in recs),
                   games_where_words_differ_from_the_log=[g["game"] for g in games if not g["penalties_agree"]],
                   goals_in_summaries=sum(r["summary_goals"] for r in recs),
                   goals_by_period_total=sum(r["goals_by_period_sum"] for r in recs),
                   games_where_summary_differs_from_goals_by_period=[g["game"] for g in games if not g["goals_agree"]],
                   overtime_games=sum(g["overtime"] for g in games),
                   overtime_goals=sum(r["goals_by_period"]["home"][3] + r["goals_by_period"]["away"][3] for r in recs),
                   tied_at_the_end=sum(1 for g in games if g["score"][0] == g["score"][1]),
                   games_with_a_one_timer_goal=[g["game"] for g in games if any(g["one_timer_goals"])],
                   fights=sum(g["fights"] for g in games),
                   games_with_penalties_logged_at_the_same_second=sum(1 for g in games if g["logged_at_the_same_second"]),
                   penalties_logged_in_a_periods_last_10_s=sum(g["logged_in_a_periods_last_10_s"] for g in games),
                   calls_never_logged=unl, log_entries_with_no_call_seen=orphan,
                   codes_shown_by_x_at_the_pad=sum(1 for g in games if g["code_by_x_at_the_pad"]),
                   codes_decoded=sum(1 for g in games if g["code_decodes"]),
                   codes_with_every_section_equal_to_ram=sum(1 for g in games if g["code_sections_equal_ram"][1]
                                                             and g["code_sections_equal_ram"][0] == g["code_sections_equal_ram"][1]),
                   code_finished_at_frame={str(v): sum(1 for g in games if g["code_finished_at_frame"] == v)
                                           for v in sorted({g["code_finished_at_frame"] or 0 for g in games})},
                   characters_min_max=[min((g["characters"] or 0) for g in games), max((g["characters"] or 0) for g in games)] if games else None,
                   per_game=games)
        write(Path(out), "pens_summary.json", res)
        print("=====", out)
        for k, v in res.items():
            if k != "per_game":
                print(f"  {k}: {json.dumps(v)}")
        for g in games:
            print("   ", json.dumps(g))


def write(out, name, res):
    (out / name).write_text(json.dumps(res, indent=1, default=str))


def report(out):
    def j(v, n=600):
        s = json.dumps(v, default=str)
        return s if len(s) <= n else s[:n] + " ..."
    for name in ("results.json", "results_quiet.json", "results_cvc.json", "results_highlight.json", "results_dense.json",
                 "results_retail.json"):
        p = out / name
        if not p.exists():
            continue
        r = json.loads(p.read_text())
        print("=====", p)
        for k, v in r.items():
            print(f"-- {k}: {j(v, 1500)}")


def main():
    a = sys.argv[1:]
    mode = a[0]
    if mode == "report":
        return report(Path(a[1]))
    if mode == "pensreport":
        return pensreport(a[1:])
    rom, out = a[1], Path(a[2])
    out.mkdir(parents=True, exist_ok=True)
    if mode == "play":
        lowload.gentle()
        quick, cvc = "quick" in a[3:], "cvc" in a[3:]
        n = next((int(x) for x in a[3:] if x.isdigit()), 0)
        play(rom, out / ("quick" if quick else "cvc" if cvc else ""), quick, n, cvc)
    elif mode == "menus":
        menus(rom, out)
    elif mode == "check":
        check(rom, out)
    elif mode == "quiet":
        quiet(rom, out, a[3] if len(a) > 3 else "quick")
    elif mode == "highlight":
        highlight(rom, out)
    elif mode == "dense":
        dense(rom, out)
    elif mode == "retail":
        retail(rom, out)
    elif mode == "pens":
        nums = [int(x) for x in a[3:] if x.isdigit()]
        fights = next((FIGHTS[x.split("=")[1]] for x in a[3:] if x.startswith("fights=")), None)
        pens(rom, out, nums[0] if nums else 1, nums[1] if len(nums) > 1 else 0, fights, "keep" in a[3:])
    elif mode == "pencap":
        pencap(rom, out, int(a[3]) if len(a) > 3 else 0)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
