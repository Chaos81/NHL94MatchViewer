"""The intermission report (2026-11-28, Match Viewer's prototype for NHL '94 Genesis: romhacks/intreport94.asm). Between
periods and at the game's end the ticker box first shows up to two pages of two lines about the game, chosen by the
ROM from the two team stat blocks; then the ticker and highlights as before.

build OUT_ROM: the disassembly clone copied, the routine included after the 1 MB fill, Intermission's
  "bsr.w GetShifter / move.w d1,(TickerNum).w" replaced by "jsr (IntReport).l / nop" (same 8 bytes), a dev build
  (no checksum); the ROM is retail but for the hook, the dev build's checksum bytes and the routine at $100000.
play ROM OUT [GAMES]: computer games (a period end: gsp past its highest so far with the game's own team ids,
  $C6F7 / $CA5B, since the intermission highlights of other games change gsp and the teams) (5-minute periods, penalties on, pads off the teams); at each period's end the
  stat blocks saved, the lines the report should show (want(): the routine's rules again in Python), and the screen
  every 20 frames for 900 frames, no presses (OUT/gNN_pP_kk.png, OUT/gNN_pP_box.png: the box on each page);
  results.jsonl. Then on to the next period (START when the clock stalls, as gen_ref_cvc).
skip ROM OUT: one period, then START on the report's first page: the ticker and highlights must not follow
  (sf3sbut, TickerNum -1), the game goes on to period 2."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import gen_ot_check as G
import lowload
from emu import Emu
from paths import DISASM, WORK

HERE = Path(__file__).resolve().parent
ASM = HERE / "romhacks" / "intreport94.asm"
H, A = 0xC6CE, 0xCA32
PERLEN, OPTPEN, OPTLINE, SEED, CONT1, CONT2, GSP, CLOCK = 0xD050, 0xD056, 0xD058, 0xD066, 0xC328, 0xC32A, 0xC466, 0xC468
BASE, SZ = 0xB04A, 0x80
HOOK_OLD = """	bsr.w	GetShifter				;d1 = highest game index
	move.w	d1,(TickerNum).w		;ticker starts from the last game
.top"""
HOOK_NEW = """	jsr	(IntReport).l			;intermission report, then GetShifter / TickerNum as before
	nop
.top"""


def build(out_rom):
    b = WORK / "intreport" / "g94"
    if b.exists():
        shutil.rmtree(b)
    b.mkdir(parents=True)
    arch = subprocess.run(["git", "archive", "HEAD"], cwd=DISASM, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(b)], input=arch, check=True)
    shutil.copy(WORK / "nhl94_retail.bin", b / "nhl94retail.bin")
    shutil.copy(ASM, b / "src" / "intreport94.asm")
    p = b / "src" / "engine" / "scoreboard94.asm"
    s = p.read_text(encoding="latin-1")
    assert s.count(HOOK_OLD) == 1, "the hook site moved in the disassembly"
    p.write_text(s.replace(HOOK_OLD, HOOK_NEW), encoding="latin-1")
    p = b / "src" / "nhl94.asm"
    s = p.read_text(encoding="latin-1")
    mark = "(docs/EXPANDING_THE_ROM.md)\n"
    assert s.count(mark) == 1
    p.write_text(s.replace(mark, mark + "\tinclude\tintreport94.asm\t\t; Match Viewer: intermission report\n"),
                 encoding="latin-1")
    npm = shutil.which("npm") or "npm"
    subprocess.run([npm, "install", "--silent"], cwd=b, check=True, shell=True)
    subprocess.run([npm, "run", "build:dev"], cwd=b, check=True, shell=True)
    shutil.copy(b / "output" / "nhl94-dev.bin", out_rom)
    r, n = (WORK / "nhl94_retail.bin").read_bytes(), Path(out_rom).read_bytes()
    diff = [i for i in range(len(r)) if r[i] != n[i]]
    end = max(i for i in range(0x100000, len(n)) if n[i] != 0xFF)
    print("differs from retail below 1 MB at", [hex(i) for i in diff], "; routine $100000-", hex(end),
          end - 0x100000 + 1, "bytes")


def stats(e, base):
    w = lambda o: e.w(base + o)
    b = lambda o: e.b(base + o)
    return dict(shots=w(0), ppg=w(2), ppopp=w(4), zone=w(0xA), score=w(0xC), fo=w(0xE), chk=w(0x10), passt=w(0x12),
                passc=w(0x14), perg=[w(0x342 + 2 * p) for p in range(4)], pers=[w(0x34A + 2 * p) for p in range(4)], shg=w(0x356), brk=w(0x358), brkg=w(0x35A),
                otg=w(0x35E), goals=[b(0xB4 + i) for i in range(26)], pshots=[b(0xE8 + i) for i in range(26)])


ORD = ["the 1st", "the 2nd", "the 3rd", "overtime"]


def per_index(T, gsp):
    """IR_PerIdx: the period just ended, 0-3. gsp 3 or 4 (a tied 3rd, every playoff overtime, the game's end): overtime
    if either team's overtime slot has a shot or a goal, else the 3rd."""
    if gsp < 3:
        return gsp - 1
    return 3 if any(T[t]["pers"][3] or T[t]["perg"][3] for t in (0, 1)) else 2


def want(T, gsp, goalies):
    """The routine's facts again: (score, text) best first, at most four. Names as roster slots (#n)."""
    facts = []
    ab = ["H", "A"]
    for t in (0, 1):
        me, ot, g = T[t], T[1 - t], goalies[t]
        sk = [(me["goals"][i], -i) for i in range(g, 26)]
        best, slot = max(sk) if sk else (0, 0)
        slot = -slot
        if best >= 3:
            facts.append((110, f"Hat trick for #{slot}!"))
        elif best == 2:
            facts.append((80, f"#{slot} has 2 goals"))
        if ot["score"] == 0 and ot["shots"] >= 8:
            gs = max(range(g), key=lambda i: (me["pshots"][i], -i)) if g else 0
            facts.append((50 + 2 * ot["shots"], f"#{gs} stops all {ot['shots']}"))
        d = me["shots"] - ot["shots"]
        if d >= 5:
            facts.append((30 + 4 * d + (25 if me["score"] <= ot["score"] else 0),
                          f"{ab[t]} outshooting {ab[1-t]} {me['shots']}-{ot['shots']}"))
        if me["ppg"] == 0 and me["ppopp"] >= 2:
            facts.append((35 + 6 * me["ppopp"], f"{ab[t]} 0 for {me['ppopp']} on the PP"))
        elif me["ppg"] >= 2:
            facts.append((75, f"{ab[t]} power play {me['ppg']} for {me['ppopp']}"))
        for k, txt in (("fo", "wins draws"), ("chk", "outhitting")):
            d = me[k] - ot[k]
            if d >= 4:
                facts.append((25 + 3 * d, f"{ab[t]} {txt} {me[k]}-{ot[k]}"))
        if me["zone"] >= 60 and 2 * me["zone"] >= 3 * ot["zone"]:
            facts.append((40, f"{ab[t]} zone time {me['zone'] // 60}:{me['zone'] % 60:02d}-{ot['zone'] // 60}:{ot['zone'] % 60:02d}"))
        if me["brkg"] >= 2:
            facts.append((70, f"{ab[t]}: {me['brkg']} breakaway goals"))
        elif me["brk"] >= 3:
            facts.append((30 + 5 * me["brk"], f"{ab[t]} has had {me['brk']} breakaways"))
        if me["otg"] >= 2:
            facts.append((60, f"{ab[t]}: {me['otg']} one-timer goals"))
        if me["shg"]:
            facts.append((65, f"{ab[t]} scored shorthanded"))
        p = per_index(T, gsp)
        if me["perg"][p] >= 2 and ot["perg"][p] == 0:
            facts.append((45 + 10 * me["perg"][p], f"{ab[t]} scored {me['perg'][p]} in {ORD[p]}"))
        if me["passt"] >= 10 and ot["passt"] >= 10:
            a, b = me["passc"] * 100 // me["passt"], ot["passc"] * 100 // ot["passt"]
            if a - b >= 15:
                facts.append((a - b + 10, f"{ab[t]} passing {a}%, {ab[1-t]} {b}%"))
    h, a = T[0]["score"], T[1]["score"]
    if h == a:
        facts.append((12, f"Tied {h}-{a} after {ORD[per_index(T, gsp)]}"))
    else:
        w = 0 if h > a else 1
        facts.append((12, f"{ab[w]} wins {max(h, a)}-{min(h, a)}" if gsp >= 4 else f"{ab[w]} leads {ab[1-w]} {max(h, a)}-{min(h, a)}"))
    out = []
    for _ in range(int(os.environ.get("NHL94_IR_FACTS") or 4)):   # the routine: the first record with the highest score, cleared
                                             # (NHL94_IR_FACTS=6: NOSE4Web's three-page build of 2026-12-14)
        if not facts:
            break
        k = max(range(len(facts)), key=lambda i: (facts[i][0], -i))
        if facts[k][0] <= 0:
            break
        out.append(facts.pop(k)[1])
    return out


def goalie_count(e, rom, base):
    """GetGoalieCount from the ROM: tmdata(a2) +$1E, GoalieOdds word offset at +10, one nibble a goalie."""
    td = e.l(base + 0x1E) & 0xFFFFFF
    off = int.from_bytes(rom[td + 10:td + 12], "big")
    off -= 0x10000 if off & 0x8000 else 0
    w = int.from_bytes(rom[td + off:td + off + 2], "big")
    n = 0
    while True:
        n += 1
        w = (w << 4) & 0xFFFF
        if not w:
            return n


def box(png, out):
    from PIL import Image
    Image.open(png).convert("RGB").crop((16, 176, 240, 224)).resize((448, 96), Image.NEAREST).save(out)


SKIP_GSP = int(__import__("os").environ.get("NHL94_IR_SKIP_GSP", "1"))   # skip mode: START at this period's end


def play(rom, out, games=1, skip=False):
    out.mkdir(parents=True, exist_ok=True)
    data = Path(rom).read_bytes()
    res = open(out / "results.jsonl", "a")
    for n in range(games):
        e = Emu(rom)
        G.to_setup(e, Path(rom).parent)
        e.setw(PERLEN, 0)
        e.setw(OPTPEN, 2)
        e.setw(OPTLINE, 1)
        if not G.into_play(e):
            print("never reached play", flush=True)
            continue
        e.setl(SEED, (0x2545F491 * (n + 1)) & 0xFFFFFFFF or 1)
        frame, still, last, gsp = 0, 0, None, e.w(GSP)
        ids = (e.b(0xC6F7), e.b(0xCA5B))            # the game's teams: a highlight of another game shows others
        while frame < 60 * 60 * 40:
            if frame % 60 == 0:
                e.setw(CONT1, 0)
                e.setw(CONT2, 0)
                for k in range(12):
                    e.setb(BASE + SZ * k + 0x62, e.b(BASE + SZ * k + 0x62) & ~8)
                c = e.w(CLOCK)
                still = still + 1 if c == last else 0
                last = c
            e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 else [])
            frame += 1
            if e.w(GSP) <= gsp or (e.b(0xC6F7), e.b(0xCA5B)) != ids:
                continue                     # only a new period end of this game (highlights change gsp too)
            gsp = e.w(GSP)
            T = [stats(e, H), stats(e, A)]
            gl = [goalie_count(e, data, H), goalie_count(e, data, A)]
            lines = want(T, gsp, gl)
            tag = f"g{n:02d}_p{gsp}"
            shots = []
            for k in range(45):
                e.run(20)
                frame += 20
                p = out / f"{tag}_{k:02d}.png"
                e.screenshot(p)
                shots.append(p)
                if skip and gsp == SKIP_GSP and k == 3:
                    e.run(4, hold=["START"])
                    frame += 4
            for i, k in enumerate((4, 14, 23)):   # pages 1 to 3 (each 192 frames from about frame 40)
                box(shots[k], out / f"{tag}_box{i + 1}.png")
            rec = dict(game=n, gsp=gsp, home=T[0], away=T[1], goalies=gl, want=lines, frame=frame)
            res.write(json.dumps(rec) + "\n")
            res.flush()
            print(tag, "score", T[0]["score"], T[1]["score"], "shots", T[0]["shots"], T[1]["shots"], "->", lines,
                  flush=True)
            still, last = 0, None
            if gsp >= 4 or (skip and gsp == SKIP_GSP):
                break
            lowload.breathe()
        if skip:
            for k in range(60):              # what follows START: period 2's play, no ticker
                e.run(30)
                e.screenshot(out / f"after_skip_{k:02d}.png")
            print("after START: gsp", e.w(GSP), "clock", e.w(CLOCK), flush=True)


def control(rom, out_rom):
    """A scratch copy with Intermission's original 8 bytes back (the report never runs; the game is the same)."""
    b = bytearray(Path(rom).read_bytes())
    assert b[0x1315C:0x1315E] == b"\x4e\xb9", "no report hook at $1315C"
    b[0x1315C:0x13164] = bytes.fromhex("6100512C31C1CF2C")
    Path(out_rom).write_bytes(bytes(b))


def pages(rom, out, wait=500, items=4):
    """The first period of computer game 0; at its end the pads put back on their teams (with none, the game goes
    straight on to the next period); WAIT frames into the intermission a saved state, then from it each menu item
    1..items opened (DOWN x k, C: the menu takes them while the ticker runs; START is Resume): its page at the top,
    after DOWN held 300 frames and after RIGHT held 300 frames (OUT/item{k}_*.png). During the report DOWN and C turn
    its pages instead (waitxsr takes them), so WAIT 100 shows that and WAIT 500 (the report over) the pages."""
    out.mkdir(parents=True, exist_ok=True)
    e = Emu(rom)
    G.to_setup(e, Path(rom).parent)
    e.setw(PERLEN, 0)
    e.setw(OPTPEN, 2)
    e.setw(OPTLINE, 1)
    if not G.into_play(e):
        raise SystemExit("never reached play")
    e.setl(SEED, 0x2545F491)
    pads = (e.w(CONT1), e.w(CONT2))                      # put back at the period end: the menu wants a pad on a team
    frame, still, last, g0 = 0, 0, None, e.w(GSP)
    while e.w(GSP) == g0 and frame < 60 * 60 * 20:
        if frame % 60 == 0:
            e.setw(CONT1, 0)
            e.setw(CONT2, 0)
            for k in range(12):
                e.setb(BASE + SZ * k + 0x62, e.b(BASE + SZ * k + 0x62) & ~8)
            c = e.w(CLOCK)
            still = still + 1 if c == last else 0
            last = c
        e.run(1, hold=["START"] if still >= 8 and frame % 60 < 2 else [])
        frame += 1
    print(Path(rom).name, "period 1 over at frame", frame, "score", e.w(H + 0xC), e.w(A + 0xC), flush=True)
    e.setw(CONT1, pads[0])
    e.setw(CONT2, pads[1])
    e.run(wait)
    e.screenshot(out / "intermission.png")
    st = e.serialize()
    for k in range(1, items + 1):
        e.unserialize(st)
        for _ in range(k):
            e.run(4, hold=["DOWN"])
            e.run(20)
        e.run(4, hold=["C"])
        e.run(240)
        e.screenshot(out / f"item{k}_top.png")
        e.run(300, hold=["DOWN"])
        e.run(30)
        e.screenshot(out / f"item{k}_down.png")
        e.run(300, hold=["RIGHT"])
        e.run(30)
        e.screenshot(out / f"item{k}_right.png")
        if k == 2:                                       # Player Stats: each category in turn (RIGHT once each)
            e.run(300, hold=["UP"])
            for c in range(14):
                e.run(4, hold=["RIGHT"])
                e.run(40)
                e.screenshot(out / f"item2_cat{c:02d}.png")


def pages_compare(da, db):
    import numpy as np
    from PIL import Image
    for p in sorted(Path(da).glob("*.png")):
        a = np.asarray(Image.open(p).convert("RGB")).astype(int)
        b = np.asarray(Image.open(Path(db) / p.name).convert("RGB")).astype(int)
        d = (np.abs(a - b).sum(2) > 0)
        ys, xs = np.nonzero(d)
        print(f"{p.name:22s} differing pixels {int(d.sum()):6d}" +
              (f"  box x {xs.min()}-{xs.max()} y {ys.min()}-{ys.max()}" if d.any() else ""))


SNES_DISASM = Path.home() / "NHL94_disasm" / "NHL94SNES"
SASM = HERE / "romhacks" / "intreport94s.asm"


def snes_build(out_rom, org=0xA08000, ram=0xEF00):
    """The SNES disassembly copied, the report's bank file at ORG (after the 1 MB: asar's build pads to 2 MB), its RAM
    at $7E:RAM, Intermission's jsl Intermission_ticker -> jsl IR_Start and Intermission_tick's first test -> jml
    IR_Tick / nop. Returns the routine's bytes (ORG to the end of what was written)."""
    b = WORK / "intreport" / "s94"
    if b.exists():
        shutil.rmtree(b)
    b.mkdir(parents=True)
    arch = subprocess.run(["git", "archive", "HEAD"], cwd=SNES_DISASM, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(b)], input=arch, check=True)
    (b / "tools" / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy(SNES_DISASM / "tools" / "bin" / "asar.exe", b / "tools" / "bin" / "asar.exe")
    shutil.copy(SNES_DISASM / "nhl94retail.sfc", b / "nhl94retail.sfc")
    s = SASM.read_text(encoding="utf-8")
    assert s.count("IR_RAM		=	$EF00") == 1
    (b / "src" / "routines" / "intreport94s.asm").write_text(s.replace("IR_RAM		=	$EF00", f"IR_RAM		=	${ram:04X}"),
                                                             encoding="utf-8")

    def rep(p, x, y):
        p = b / p
        t = p.read_text(encoding="utf-8")
        assert t.count(x) == 1, (p, x)
        p.write_text(t.replace(x, y), encoding="utf-8")
    rep("src/routines/scoreboard/ticker/Intermission.asm", "\tjsl.l Intermission_ticker\t\t; start the score ticker",
        "\tjsl.l IR_Start\t\t\t\t\t; Match Viewer: the intermission report, then the ticker")
    rep("src/routines/scoreboard/ticker/Intermission_tick.asm",
        "\tlda.w demoflag\t\t\t\t\t; demo mode (intermission)?\n\tbeq IntermissionTick_done\t\t; no: leave\n",
        "\tjml.l IR_Tick\t\t\t\t\t; Match Viewer: the report's pages (does the demoflag test)\n\tnop\n"
        "Intermission_tick_resume:\n")
    rep("src/nhl94snes.asm", 'incsrc "banks/b9F_flow_hud.asm"',
        'incsrc "banks/b9F_flow_hud.asm"\nincsrc "banks/bA0_intreport.asm"')
    (b / "src" / "banks" / "bA0_intreport.asm").write_text(
        f'; Match Viewer\'s intermission report (after the retail 1 MB)\n\norg ${org:06X}\n'
        'incsrc "../routines/intreport94s.asm"\n', encoding="utf-8")
    subprocess.run(["node", "tools/build.js", "retail"], cwd=b)          # its verify step fails: the ROM differs
    rom = (b / "output" / "retail" / "nhl94snes.sfc").read_bytes()
    shutil.copy(b / "output" / "retail" / "nhl94snes.sfc", out_rom)
    at = ((org >> 16) & 0x7F) * 0x8000 + (org & 0x7FFF)
    sym = (b / "output" / "retail" / "obj" / "nhl94snes.sym").read_text(errors="replace")
    end = int(re.search(r"([0-9A-Fa-f]{2}):([0-9A-Fa-f]{4}) IR_End", sym).group(2), 16)
    return rom[at:at + end - (org & 0xFFFF)]                             # to IR_End (the last template's 0 included)


def snes_reloc(out):
    """The routine built three ways (code at $A0:8000 or $A1:9000, RAM at $EF00 or $FE00): the bytes that move with
    the code address (16-bit offsets in the bank, 24-bit long addresses) and with the RAM base, by difference."""
    out.mkdir(parents=True, exist_ok=True)
    base = snes_build(out / "nhl94snes_intreport.sfc")
    code = snes_build(out / "_code.sfc", org=0xA19000)
    ram = snes_build(out / "_ram.sfc", ram=0xFE00)
    assert len(base) == len(code) == len(ram)
    (out / "intreport_routine_A08000.bin").write_bytes(base)
    rc = [i for i in range(len(base)) if base[i] != code[i]]
    rr = [i for i in range(len(base)) if base[i] != ram[i]]
    lines = [f"routine {len(base)} bytes, assembled at $A0:8000 with RAM at $7E:EF00 (IR_RAM)",
             "code relocations (offset in the routine: the field's bytes there, little-endian):"]
    for i in rc:
        lines.append(f"  +${i:04X}: {base[i]:02X} -> {code[i]:02X}")
    lines.append("RAM relocations (16-bit addresses in bank $7E, IR_RAM + n):")
    for i in rr:
        lines.append(f"  +${i:04X}: {base[i]:02X} -> {ram[i]:02X}")
    (out / "relocations.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:2]), len(rc), "code bytes,", len(rr), "RAM bytes", flush=True)


def snes_mem(s):
    """(read word, write word, write byte) for the game's low RAM: on an SA-1 build through its BW-RAM (the moved
    blocks of faceoff_fix_test.Snes.MOVED), else work RAM."""
    import ctypes as C
    from faceoff_fix_test import Snes as FS
    from snes_rink_import_check import is_sa1
    e = s.e
    if not is_sa1(s.rom):
        return e.w, e.setw, e.setb
    bw = (C.c_ubyte * e.lib.retro_get_memory_size(0)).from_address(e.lib.retro_get_memory_data(0))

    def loc(a):
        for lo, hi, to in FS.MOVED:
            if lo <= a < hi:
                return to + a - lo
        return None

    def setw(a, v):
        o = loc(a)
        if o is None:
            return e.setw(a, v)
        bw[o], bw[o + 1] = v & 0xFF, (v >> 8) & 0xFF

    def setb(a, v):
        o = loc(a)
        if o is None:
            return e.setb(a, v)
        bw[o] = v & 0xFF
    return e.w, setw, setb


def snes_stats(e, t, rd=None):
    """SNES team t (0 home, 1 away): the stats the report reads, keys as stats()'s (home / away word pairs)."""
    rd = rd or e.w
    o = 2 * t
    w = lambda a: rd(a + o)
    return dict(shots=sum(w(0x176A + 4 * p) for p in range(4)), ppg=w(0x1742), ppopp=w(0x1746), zone=w(0x1752),
                score=w(0x178E), fo=w(0x1792), chk=w(0x17B6), passt=w(0x17BE), passc=w(0x17BA),
                perg=[w(0x177E + 4 * p) for p in range(4)], pers=[w(0x176A + 4 * p) for p in range(4)], shg=w(0x1762), brk=w(0x17C2), brkg=w(0x17C6),
                otg=w(0x17DA), goals=[rd(0x18EE + 26 * t + i) & 0xFF for i in range(26)],
                pshots=[rd(0x1956 + 26 * t + i) & 0xFF for i in range(26)])


def snes_goalies(e, rom, t, bank=0x9C):
    """GetGoalieCount: the team record (tmdata $1CDC, in the team list's bank), GoalieOdds at +10, its word's nibbles
    (xba)."""
    lo = lambda a: ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)
    rec = (bank << 16) | e.w(0x1CDC + 2 * t)
    off = int.from_bytes(rom[lo(rec) + 10:lo(rec) + 12], "little")
    w = int.from_bytes(rom[lo(rec + off):lo(rec + off) + 2], "little")
    w = ((w & 0xFF) << 8) | (w >> 8)
    n = 0
    while True:
        n += 1
        w = (w << 4) & 0xFFFF
        if not w:
            return n


def splay(rom, out, games=1, play_frames=6000):
    """SNES: from Game Setup (penalties on) into play; each period played PLAY_FRAMES frames, then its clock set to
    2 s; at each period end the stats, the lines want() expects, the screen every 20 frames for 900 (the report's
    pages are $150 frames each), then START (Resume) and on, to the Final."""
    from snes_rink_import_check import Snes
    sys.path.insert(0, str(HERE.parents[1] / "tools" / "systems"))
    import snes_layout
    out.mkdir(parents=True, exist_ok=True)
    data = Path(rom).read_bytes()
    bank = snes_layout.layout(data).team_list >> 16
    res = open(out / "results.jsonl", "a")
    for n in range(games):
        s = Snes(rom)
        e = s.e
        rd, setw, _ = snes_mem(s)
        s.to_setup()
        setw(0x34C4, 2)
        e.run(30)
        if not s.into_play():
            print("never reached play", flush=True)
            continue
        e.run(300 * n)                            # games differ by when the run starts
        top = 0
        for _ in range(6):
            e.run(play_frames)
            setw(0x1632, 2)
            f = 0
            while e.w(0x1630) <= top and f < 6000:
                e.run(1)
                f += 1
            top = gsp = e.w(0x1630)
            T = [snes_stats(e, 0, rd), snes_stats(e, 1, rd)]
            gl = [snes_goalies(e, data, 0, bank), snes_goalies(e, data, 1, bank)]
            lines = want(T, gsp, gl)
            tag = f"g{n:02d}_p{gsp}"
            shots = []
            for k in range(45):
                e.run(20)
                p = out / f"{tag}_{k:02d}.png"
                e.screenshot(p)
                shots.append(p)
            for k, b in ((8, 1), (25, 2)):        # page 1 and page 2
                box(shots[k], out / f"{tag}_box{b}.png")
            res.write(json.dumps(dict(game=n, gsp=gsp, home=T[0], away=T[1], goalies=gl, want=lines)) + "\n")
            res.flush()
            print(tag, "score", T[0]["score"], T[1]["score"], "shots", T[0]["shots"], T[1]["shots"], "->", lines,
                  flush=True)
            if gsp >= 4:
                break
            for _ in range(10):                   # Resume: START while the intermission is on (a press in play pauses)
                if not e.w(0x1A10):
                    break
                s.press("START", 120)
            lowload.breathe()


def playoff(rom, out, snes=False, ends=5, play_frames=600):
    """A playoff game (play mode 2, set once in play): each period played PLAY_FRAMES frames, its clock set to 2 s and
    played to its end; the score tied before the ends of period 3 and the first overtime (playoffs have no ties: a
    second overtime follows), a home lead set in the overtime after that (the game ends). After each end the screen
    every 20 frames for 900 frames (OUT/eN_kk.png), then Resume (START until play runs again). Prints the period
    (gsp) and play mode before and after each end. Genesis: the pads off the teams as play() does; SNES: through
    snes_mem (SA-1 too). Tests (environment): IR_OT_SHOT=1 a home shot in an empty overtime slot at end 3; IR_P3G=1
    the home team's 3rd-period goals 2, the visitors' 0 (the period fact: "scored 2 in the 3rd" after the 3rd, never
    repeated as overtime); IR_REG=1 regular season, a home lead before the 3rd's end (gsp 4: the fact must show)."""
    out.mkdir(parents=True, exist_ok=True)
    if snes:
        from snes_rink_import_check import Snes
        s = Snes(rom)
        e = s.e
        rd, setw, _ = snes_mem(s)
        s.to_setup()
        setw(0x34C4, 2)
        e.run(30)
        if not s.into_play():
            print("never reached play", flush=True)
            return
        mode_a, gsp_a, clock_a, hg, ag = 0x34BC, 0x1630, 0x1632, 0x178E, 0x1790

        def resume():
            for _ in range(12):                   # START while the intermission is on (a press in play pauses)
                if not rd(0x1A10):
                    return
                s.press("START", 120)
    else:
        e = Emu(rom)
        rd, setw = e.w, e.setw
        G.to_setup(e, Path(rom).parent)
        e.setw(PERLEN, 0)
        e.setw(OPTPEN, 2)
        e.setw(OPTLINE, 1)
        if not G.into_play(e):
            print("never reached play", flush=True)
            return
        mode_a, gsp_a, clock_a, hg, ag = 0xD048, GSP, CLOCK, H + 0x0C, A + 0x0C

        ids = (e.b(0xC6F7), e.b(0xCA5B))          # our game's teams: the intermission highlights load other games'

        def ours():
            return (e.b(0xC6F7), e.b(0xCA5B)) == ids

        def resume():                             # START only off our play screen ($FFF7 0 is play): in play it pauses
            last = None
            for f in range(6000):
                live = e.b(0xFFFFF7) == 0 and ours()
                if f % 60 == 0:
                    c = rd(clock_a)
                    if live and last is not None and c != last:
                        return
                    last = c if live else None
                e.run(1, hold=["START"] if not live and f % 90 < 2 else [])

    if snes:
        def ours():
            return True

    def pads_off():
        if not snes:
            e.setw(CONT1, 0)
            e.setw(CONT2, 0)
            for k in range(12):
                e.setb(BASE + SZ * k + 0x62, e.b(BASE + SZ * k + 0x62) & ~8)

    setw(mode_a, 2)
    for n in range(ends):
        for _ in range(play_frames // 60):
            pads_off()
            e.run(60)
        g0 = rd(gsp_a)
        if n == 3 and os.environ.get("IR_OT_SHOT"):     # a test: one home shot in the overtime slot if it has none
            sa = 0x176A + 12 if snes else H + 0x350
            if not rd(sa) and not rd(sa + (2 if snes else A - H)):
                setw(sa, 1)
        if n == 2 and os.environ.get("IR_P3G"):        # a test: home 2 goals in the 3rd, away none (the period fact)
            pg = 0x177E + 8 if snes else H + 0x346
            setw(pg, 2)
            setw(pg + (2 if snes else A - H), 0)
        reg = bool(os.environ.get("IR_REG"))            # a test: regular season, the home team wins in the 3rd
        if reg and n == 2:
            setw(mode_a, 0)
            setw(hg, rd(ag) + 1)
        elif n in (2, 3):
            v = max(rd(hg), rd(ag))
            setw(hg, v)
            setw(ag, v)
        elif n > 3:
            setw(hg, rd(ag) + 1)
        setw(clock_a, 2)
        f = 0
        while f < 1200 and not (rd(clock_a) == 0 and f > 200):
            pads_off()
            e.run(1)
            f += 1
        ot = ([rd(0x176A + 12), rd(0x176A + 14), rd(0x177E + 12), rd(0x177E + 14)] if snes else
              [rd(H + 0x350), rd(A + 0x350), rd(H + 0x348), rd(A + 0x348)])
        print(f"end {n}: gsp {g0}, play mode {rd(mode_a)}, score {rd(hg)}-{rd(ag)} at the end; overtime slot shots "
              f"{ot[0]}/{ot[1]} goals {ot[2]}/{ot[3]}", flush=True)
        e.run(120)
        for k in range(int(os.environ.get("IR_SHOTS", 45))):    # IR_SHOTS: more for the game's end (stars first)
            e.run(20)
            e.screenshot(out / f"e{n}_{k:02d}.png")
        if n > 3 or (reg and n == 2):
            break
        resume()
        print(f"   resumed: gsp {rd(gsp_a)}, clock {rd(clock_a)}", flush=True)
        lowload.breathe()


def main():
    a = sys.argv[1:]
    if a[0] in ("playoff", "splayoff"):
        playoff(a[1], Path(a[2]), snes=a[0] == "splayoff", play_frames=int(a[3]) if len(a) > 3 else 600)
        return
    if a[0] == "sreloc":
        snes_reloc(Path(a[1]))
        return
    if a[0] == "splay":
        splay(a[1], Path(a[2]), int(a[3]) if len(a) > 3 else 1)
        return
    if a[0] == "control":
        control(a[1], a[2])
        return
    if a[0] == "pages":
        pages(a[1], Path(a[2]), int(a[3]) if len(a) > 3 else 500)
        return
    if a[0] == "pages-compare":
        pages_compare(a[1], a[2])
        return
    if a[0] == "build":
        build(a[1])
    elif a[0] == "play":
        play(a[1], Path(a[2]), int(a[3]) if len(a) > 3 else 1)
    elif a[0] == "skip":
        play(a[1], Path(a[2]), 1, skip=True)


if __name__ == "__main__":
    main()
