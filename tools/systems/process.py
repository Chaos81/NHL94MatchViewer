"""Reading a running RetroArch's memory, read-only, on Windows (and on Linux, below): the part every system shares.

Find retroarch.exe and the emulator core loaded in it (a DLL whose name starts with the system's module_prefix), then
let the system's Attached subclass find the game's RAM in the core's writable data (`find`). Reads go through
ReadProcessMemory; nothing is ever written.

On Linux (2026-12-16, the netplay bot's cloud host) the same through /proc: the process by its name, the core by its
mapped file, its writable mappings from /proc/PID/maps, reads from /proc/PID/mem (allowed for a process of the same
user under the usual ptrace rules).
"""
import ctypes
import os
import struct
import sys

LINUX = sys.platform != "win32"
if not LINUX:
    import ctypes.wintypes as wt
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_VM_READ, PROCESS_QUERY_INFORMATION = 0x0010, 0x0400
if not LINUX:
    TH32CS_SNAPPROCESS, TH32CS_SNAPMODULE, TH32CS_SNAPMODULE32 = 0x2, 0x8, 0x10
    MEM_COMMIT, PAGE_READWRITE, PAGE_WRITECOPY = 0x1000, 0x04, 0x08


    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]


    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE), ("szModule", ctypes.c_wchar * 256),
                    ("szExePath", ctypes.c_wchar * 260)]


    class MEMORY_BASIC_INFORMATION(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p), ("AllocationProtect", wt.DWORD),
                    ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD), ("Protect", wt.DWORD),
                    ("Type", wt.DWORD)]


    kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
    kernel32.VirtualQueryEx.restype = ctypes.c_size_t
    INVALID_HANDLE = wt.HANDLE(-1).value


def find_process(name="retroarch.exe"):
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == INVALID_HANDLE:
        return None
    try:
        entry = PROCESSENTRY32W(); entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() == name.lower():
                return entry.th32ProcessID
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return None


def process_path(pid):
    """The full path of a process's program (retroarch.exe), or None."""
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        return buf.value if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)) else None
    finally:
        kernel32.CloseHandle(handle)


def find_module(pid, prefix):
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap == INVALID_HANDLE:
        return None
    try:
        entry = MODULEENTRY32W(); entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Module32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szModule.lower().startswith(prefix):
                return entry.modBaseAddr, entry.modBaseSize
            ok = kernel32.Module32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return None


def linux_find_process(name):
    want = name[:-4] if name.endswith(".exe") else name
    if not os.path.isdir("/proc"):      # macOS: no reading another program's memory (systems/chaos.py works there)
        return None
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            exe = os.path.basename(os.readlink(f"/proc/{d}/exe"))
        except OSError:
            continue
        if exe in (want, name):
            return int(d)
    return None


def linux_maps(pid):
    """(start, end, perms, path) for each mapping of the process."""
    out = []
    with open(f"/proc/{pid}/maps") as f:
        for line in f:
            parts = line.split(None, 5)
            a, b = (int(x, 16) for x in parts[0].split("-"))
            out.append((a, b, parts[1], parts[5].strip() if len(parts) > 5 else ""))
    return out


def linux_find_module(pid, prefix):
    """(base, size) of the core: from its first mapping to the end of the anonymous mapping after its last one (its
    zeroed data, where the game's RAM is)."""
    maps = linux_maps(pid)
    idx = [k for k, m in enumerate(maps) if os.path.basename(m[3]).lower().startswith(prefix.lower())]
    if not idx:
        return None
    last = idx[-1]
    end = maps[last][1]
    if last + 1 < len(maps) and maps[last + 1][3] == "" and maps[last + 1][0] == end:
        end = maps[last + 1][1]
    return maps[idx[0]][0], end - maps[idx[0]][0]


class Attached:
    """A game's RAM (and cartridge) inside the running core. Subclasses set system and module_prefix and implement
    find(start, end) -> (ram address, rom address) or None, searching the core's module between start and end."""
    system = None
    module_prefix = None

    def __init__(self, pid, handle):
        self.pid, self.handle, self.ram, self.rom = pid, handle, None, None

    @classmethod
    def attach(cls, name="retroarch.exe"):
        """The running emulator with this system's core and a game loaded, or None. (name: the program's file name;
        2026-12-16, the bot's own RetroArch copy as a netplay host, retroarch_bot.exe, so the helper never finds it;
        a number: that process itself, as bot_net.py serve's own child)"""
        pid = name if isinstance(name, int) else linux_find_process(name) if LINUX else find_process(name)
        if not pid:
            return None
        module = linux_find_module(pid, cls.module_prefix) if LINUX else find_module(pid, cls.module_prefix)
        if not module:
            return None
        if LINUX:
            try:
                handle = open(f"/proc/{pid}/mem", "rb", buffering=0)
            except OSError:
                return None
        else:
            handle = kernel32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
        if not handle:
            return None
        emu = cls(pid, handle)
        found = emu.find(module[0], module[0] + module[1])
        if not found:
            emu.close()
            return None
        emu.ram, emu.rom = found
        return emu

    def raw(self, address, size):
        """Bytes at a host address in the emulator's process, or None."""
        if LINUX:
            try:
                self.handle.seek(address)
                data = self.handle.read(size)
            except (OSError, ValueError, OverflowError):
                return None
            return data if data is not None and len(data) == size else None
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        if not kernel32.ReadProcessMemory(self.handle, ctypes.c_void_p(address), buf, size, ctypes.byref(got)) or got.value != size:
            return None
        return buf.raw

    def writable_regions(self, start, end):
        """(base address, bytes) of each committed, writable region between start and end."""
        if LINUX:
            for a, b, perms, _ in linux_maps(self.pid):
                if a < end and b > start and perms.startswith("rw") and b - a < 0x40000000:
                    data = self.raw(a, b - a)
                    if data:
                        yield a, data
            return
        mbi, address = MEMORY_BASIC_INFORMATION(), start
        while address < end:
            if not kernel32.VirtualQueryEx(self.handle, ctypes.c_void_p(address), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                break
            base, size = mbi.BaseAddress or 0, mbi.RegionSize
            if mbi.State == MEM_COMMIT and mbi.Protect in (PAGE_READWRITE, PAGE_WRITECOPY) and size < 0x40000000:
                data = self.raw(base, size)
                if data:
                    yield base, data
            address = base + size

    def read(self, offset, size):
        """RAM bytes at offset, in host order (as the recorders store them); None if the emulator went away."""
        return self.raw(self.ram + offset, size)

    def word(self, offset):
        data = self.read(offset, 2)
        return struct.unpack("<H", data)[0] if data else None

    def alive(self):
        return self.read(0, 2) is not None

    def close(self):
        if self.handle:
            if LINUX:
                self.handle.close()
            else:
                kernel32.CloseHandle(self.handle)
            self.handle = None
