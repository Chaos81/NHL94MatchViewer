"""NHL '94 played in a web page, read from outside (a trial, 2026-12-02): an emulator in a browser is usually the same core RetroArch
uses, compiled to WebAssembly, and its whole memory is one block in the tab's process. Read-only, as with retroarch.exe.

Genesis Plus GX: the core's 68000 memory map again, with 32-bit addresses counted from the block's start: 256 entries of 20 bytes
(a base and four functions), $E0-$FF sharing one base (work RAM), entry 0 the cartridge ("ESAG" at $100).
Snes9x: its map of 4 KB pages, 4 bytes each: $7E's 16 pages one base, $7F's the next 64 KB; bank $80's page 8 the cartridge.

python tools/systems/browser.py [snes] [pid=N]    finds the game and prints what it is doing, for 10 seconds"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys
import time
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from systems import genesis, process, snes  # noqa: E402

BROWSERS = ("msedge.exe", "chrome.exe", "brave.exe", "firefox.exe", "opera.exe", "vivaldi.exe")
ENTRY, MB = 20, 1 << 20
ONLY = None            # a browser's process and its children only (a test browser beside the person's own)


def pids(names=BROWSERS):
    out, parent, snap = [], {}, process.kernel32.CreateToolhelp32Snapshot(process.TH32CS_SNAPPROCESS, 0)
    entry = process.PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    ok = process.kernel32.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        if entry.szExeFile.lower() in names:
            out.append(entry.th32ProcessID)
            parent[entry.th32ProcessID] = entry.th32ParentProcessID
        ok = process.kernel32.Process32NextW(snap, ctypes.byref(entry))
    process.kernel32.CloseHandle(snap)
    if ONLY:
        out = [p for p in out if p == ONLY or parent.get(p) == ONLY or parent.get(parent.get(p)) == ONLY]
    return out


class Block(process.Attached):
    """A browser process with a game in one of its WebAssembly memories."""

    @classmethod
    def attach(cls):
        for pid in pids():
            h = process.kernel32.OpenProcess(process.PROCESS_VM_READ | process.PROCESS_QUERY_INFORMATION, False, pid)
            if not h:
                continue
            emu = cls(pid, h)
            found = emu.search()
            if found:
                emu.ram, emu.rom = found
                return emu
            emu.close()
        return None

    def pieces(self):
        """(memory's start, its size, the piece's offset, its 32-bit words) of each committed, writable block of 16 MB or more."""
        mbi, at = process.MEMORY_BASIC_INFORMATION(), 0
        while process.kernel32.VirtualQueryEx(self.handle, ctypes.c_void_p(at), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base, size = mbi.BaseAddress or 0, mbi.RegionSize
            end = base + size
            if mbi.State == process.MEM_COMMIT and mbi.Protect == process.PAGE_READWRITE and size >= 16 * MB:
                skip = size & 0xFFFF                                   # Firefox: its own header page first (memories are whole 64 KB)
                base, size = base + skip, size - skip
                for off in range(0, size, 16 * MB):                    # a piece at a time, a little over the edges
                    n = min(16 * MB + 0x8000, size - off)
                    data = self.raw(base + off, n)
                    if data and n > 0x8000:
                        yield base, size, off, np.frombuffer(data[:n // 4 * 4], np.uint32)
            at = end


class Emulator(Block, genesis.Emulator):
    def search(self):
        k = ENTRY // 4
        for base, size, off, w in self.pieces():
            a = w[0xE0 * k:len(w) - 31 * k]                             # entry $E0 here: the next 31 share its base
            hit = (a != 0) & (a == w[0xE1 * k:len(w) - 30 * k]) & (a == w[0xFF * k:len(w)])
            for i in np.nonzero(hit)[0]:
                p = int(a[i])
                if p + 0x10000 <= size and all(int(w[i + (0xE0 + j) * k]) == p for j in range(32)):
                    rom = int(w[i])
                    if rom < size and self.raw(base + rom + 0x100, 4) == b"ESAG" and genesis.is_nhl94(self.raw, base + rom):
                        return base + p, base + rom
        return None


class SnesBlock(Block):
    def search(self):
        for base, size, off, w in self.pieces():
            a = w[:len(w) - 31]
            hit = (a > 0x10000) & (a == w[15:len(w) - 16]) & (w[16:len(w) - 15] == a + 0x10000) & (w[31:] == a + 0x10000)
            for i in np.nonzero(hit)[0]:
                ram = int(a[i])
                if (i and int(w[i - 1]) == ram) or ram + snes.RAM_SIZE > size or not all(int(w[i + j]) == ram and int(w[i + 16 + j]) == ram + 0x10000 for j in range(16)):
                    continue
                entry = base + off + 4 * int(i) - 0x7E0 * 4
                word = lambda n: struct.unpack("<I", self.raw(entry + n * 4, 4) or bytes(4))[0]
                rom = base + word(0x808) + 0x8000
                if b"NHL" in (self.raw(rom + 0x7FC0, 21) or b""):
                    self.bwram = base + word(0x400) if (self.raw(rom + 0x7FD5, 1) or b"\0")[0] == 0x23 else None
                    self.big = (self.raw(rom + 0x7FD7, 1) or b"\x0a")[0] >= 11
                    return base + ram, rom
        return None


class SnesEmulator(snes.Emulator):
    @classmethod
    def attach(cls):
        found = SnesBlock.attach()
        return cls(found) if found else None


def attach():
    return Emulator.attach() or SnesEmulator.attach()


def main():
    global ONLY
    ONLY = next((int(a[4:]) for a in sys.argv if a.startswith("pid=")), None)
    t = time.time()
    emu = SnesEmulator.attach() if "snes" in sys.argv else attach()
    if not emu:
        print("no game found in a browser")
        return
    print(f"found in process {emu.pid} in {time.time() - t:.1f} s; cartridge {emu.rom_fingerprint()}")
    S = snes if emu.system == snes.NAME else genesis
    t, n, frames = time.time(), 0, []
    while time.time() - t < 10:
        v = S.View(emu)
        frames.append(struct.unpack("<H", emu.read(0x0764 if S is snes else 0xB03E, 2))[0])
        n += 1
        if n % 120 == 1:
            print(f"  screen {v.screen:02X} teams {v.teams} {v.describe()} live {v.live} frame counter {frames[-1]}", flush=True)
        time.sleep(1 / 120)
    d = np.diff(np.array(frames, int)) % 65536
    print(f"{n} reads in 10 s; the frame counter moved {int(d.sum())} (60 a second is 600); largest step {int(d.max())}")


if __name__ == "__main__":
    main()
