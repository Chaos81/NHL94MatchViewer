"""Is a Genesis game NHL '94? tools/systems/genesis.py's is_nhl94, and attach() with it, so another game open in
RetroArch is never recorded.

python tests/genesis_game_check.py roms FOLDER ...            every Genesis ROM there (zips too): NHL '94's serial number (GM
                                                              T-50656, kept by every league ROM seen) against the check
python tests/genesis_game_check.py core NHL94_ROM OTHER_ROM   the real core in this process (analysis/scoring_map), found as
                                                              RetroArch is: the other game, NHL '94, the other game again"""
import os
import sys
import zipfile
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from systems import genesis, process  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", what, flush=True)


def swap(data):
    data = data + bytes(len(data) & 1)
    out = bytearray(len(data))
    out[0::2], out[1::2] = data[1::2], data[0::2]
    return bytes(out)


def roms(folders):
    seen, counts, wrong = set(), Counter(), []
    def one(data, name):
        key = zlib.crc32(data)
        if data[0x100:0x104] != b"SEGA" or key in seen:
            return
        seen.add(key)
        host = swap(data[:0x1000])
        says = genesis.is_nhl94(lambda a, n: host[a:a + n] if a + n <= len(host) else None, 0)
        serial = b"T-50656" in data[0x180:0x18E]
        counts[serial, says] += 1
        if serial != says:
            wrong.append(name)
    for folder in folders:
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
            for f in files:
                p = Path(root) / f
                try:
                    if p.suffix.lower() in (".bin", ".md", ".gen") and 0x40000 <= p.stat().st_size <= 0x800000:
                        one(p.read_bytes(), f)
                    elif p.suffix.lower() == ".zip" and p.stat().st_size < 60e6:
                        with zipfile.ZipFile(p) as z:
                            for i in z.infolist():
                                if i.filename.lower().endswith((".bin", ".md", ".gen")) and 0x40000 <= i.file_size <= 0x800000:
                                    one(z.read(i), i.filename)
                except (OSError, zipfile.BadZipFile):
                    pass
    check(bool(seen) and not wrong, f"{len(seen)} ROMs: {counts[True, True]} NHL '94 accepted, {counts[False, False]} others refused; wrong: {wrong[:10]}")


def core(nhl94, other):
    sys.path.insert(0, str(ROOT / "analysis" / "scoring_map"))
    import ctypes as C
    import emu as headless
    process.find_process = lambda name="retroarch.exe": os.getpid()
    genesis.Emulator.module_prefix = Path(headless.CORE).name.lower()
    searches, find = [], genesis.Emulator.find
    genesis.Emulator.find = lambda self, a, b: searches.append(1) or find(self, a, b)
    e = headless.Emu(rom=other)
    e.run(60)

    def load(path):
        e.lib.retro_unload_game()
        e._rom = Path(path).read_bytes()
        e._rombuf = C.create_string_buffer(e._rom, len(e._rom))
        info = headless.GameInfo(str(path).encode(), C.cast(e._rombuf, C.c_void_p), len(e._rom), None)
        assert e.lib.retro_load_game(C.byref(info)), path
        e.run(60)

    found = [genesis.attach() for _ in range(5)]
    check(found == [None] * 5 and genesis.other_game is not None, "another game open: found, and not taken for NHL '94")
    check(len(searches) == 1, f"and the core is searched once in five looks ({len(searches)})")
    load(nhl94)
    emu = genesis.attach()
    check(emu is not None and emu.same_game(), "NHL '94 loaded into the same core: found at the next look")
    if emu:
        check(genesis.View(emu) is not None and emu.rom_fingerprint()[0] == f"{zlib.crc32(e._rom[:0x100000]):08x}", "its memory and cartridge read")
        load(other)
        check(not emu.same_game(), "the other game loaded again: noticed")
        emu.close()
    check(genesis.attach() is None, "and not found as NHL '94")


if sys.argv[1] == "roms":
    roms(sys.argv[2:])
else:
    core(sys.argv[2], sys.argv[3])
print(f"{failed} failed" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
