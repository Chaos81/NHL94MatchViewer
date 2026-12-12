"""A QR code read from a screenshot, written from the standard (ISO/IEC 18004) for checking a ROM hack that draws one
(2026-12-12, NOSE4Web's box-score QR on the Genesis: gen_qr_check.py). Pure Python but for PIL / numpy to open the
picture. No error correction: every Reed-Solomon block's syndromes are worked out and must be zero (a clean screenshot
has no errors; a misread grid would not give zero syndromes, so the check also proves the reading).

Stages, each reported in the result (a dict; `stage` names the first that failed, `ok` True when all passed):
  box       the dark pixels' bounding box, the colours in the picture, the pixels a module (from the finder's 7-module
            run), the grid's size in modules, the quiet zone on each side to the picture's edge (pixels and modules)
            and whether everything outside the box is one colour
  grid      every module sampled (all its pixels must agree: `mixed` counts modules whose pixels don't)
  patterns  the three finders with their separators, both timing lines, the alignment patterns (version's table),
            the dark module, the version information (both copies, BCH 18,6) for version 7 and up
  format    the format information (both copies, BCH 15,5, mask $5412): level and mask
  codewords the zigzag read past the function modules, unmasked; de-interleaved into the version's blocks
  rs        each block's syndromes (GF(256), polynomial $11D, roots alpha^0 ...): the blocks that are not zero
  text      the segments (numeric, alphanumeric, byte, ECI skipped) to text, the terminator and padding

python qr_decode.py PICTURE [--json]"""
import json
import sys

LEVELS = {1: "L", 0: "M", 3: "Q", 2: "H"}
ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
# (EC codewords a block, [(blocks, data codewords a block), ...]) for the versions this was written for; others raise
BLOCKS = {
    21: {"L": (28, [(4, 116), (4, 117)]), "M": (26, [(17, 42)]), "Q": (28, [(17, 22), (6, 23)]),
         "H": (30, [(19, 16), (6, 17)])},
    1: {"L": (7, [(1, 19)]), "M": (10, [(1, 16)]), "Q": (13, [(1, 13)]), "H": (17, [(1, 9)])},
    2: {"L": (10, [(1, 34)]), "M": (16, [(1, 28)]), "Q": (22, [(1, 22)]), "H": (28, [(1, 16)])},
}
ALIGN = {1: [], 2: [6, 18], 21: [6, 28, 50, 72, 94]}

EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i] = _x
    LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def gmul(a, b):
    return 0 if not a or not b else EXP[LOG[a] + LOG[b]]


def syndromes(block, nec):
    """c(alpha^i) for i = 0 .. nec-1, the block's first codeword the highest power."""
    out = []
    for i in range(nec):
        s = 0
        for c in block:
            s = gmul(s, EXP[i]) ^ c
        out.append(s)
    return out


def bch_rem(value, bits, poly, plen):
    """The remainder of value << (plen - 1) by the generator (format: $537, 11 bits; version: $1F25, 13 bits)."""
    v = value << (plen - 1)
    for i in range(bits + plen - 2, plen - 2, -1):
        if v >> i & 1:
            v ^= poly << (i - (plen - 1))
    return v


def format_word(level_bits, mask):
    d = level_bits << 3 | mask
    return (d << 10 | bch_rem(d, 5, 0x537, 11)) ^ 0x5412


def version_word(v):
    return v << 12 | bch_rem(v, 6, 0x1F25, 13)


def function_map(size, version):
    """True where a module is a function pattern (not data): finders + separators, format, timing, alignment,
    version information, the dark module."""
    f = [[False] * size for _ in range(size)]
    for y in range(9):
        for x in range(9):
            f[y][x] = True
    for y in range(9):
        for x in range(size - 8, size):
            f[y][x] = True
            f[x][y] = True
    for i in range(size):
        f[6][i] = True
        f[i][6] = True
    al = ALIGN[version]
    for cy in al:
        for cx in al:
            if (cx == 6 and cy == 6) or (cx == 6 and cy == al[-1]) or (cx == al[-1] and cy == 6):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    f[cy + dy][cx + dx] = True
    if version >= 7:
        for i in range(18):
            a, b = size - 11 + i % 3, i // 3
            f[b][a] = True
            f[a][b] = True
    f[size - 8][8] = True
    return f


MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
         lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
         lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
         lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


def check_patterns(m, size, version):
    """m[y][x] True = dark. Returns a dict of what is well-formed, with the first faults."""
    res, faults = {}, []
    # finders: 7x7 (dark ring, light ring, 3x3 dark) with a light separator on the inner sides
    def finder(ox, oy, name):
        bad = 0
        for y in range(-1, 8):
            for x in range(-1, 8):
                X, Y = ox + x, oy + y
                if not (0 <= X < size and 0 <= Y < size):
                    continue
                if 0 <= x <= 6 and 0 <= y <= 6:
                    want = max(abs(x - 3), abs(y - 3)) != 2
                else:
                    want = False                                   # the separator
                if m[Y][X] != want:
                    bad += 1
        if bad:
            faults.append(f"finder {name}: {bad} modules wrong")
        return bad == 0
    res["finders"] = [finder(0, 0, "top left"), finder(size - 7, 0, "top right"), finder(0, size - 7, "bottom left")]
    bad = [i for i in range(8, size - 8) if m[6][i] != (i % 2 == 0)]
    bad2 = [i for i in range(8, size - 8) if m[i][6] != (i % 2 == 0)]
    res["timing"] = [not bad, not bad2]
    if bad or bad2:
        faults.append(f"timing: row 6 wrong at {bad[:8]}, column 6 wrong at {bad2[:8]}")
    al, nbad, n = ALIGN[version], 0, 0
    for cy in al:
        for cx in al:
            if (cx == 6 and cy == 6) or (cx == 6 and cy == al[-1]) or (cx == al[-1] and cy == 6):
                continue
            n += 1
            ok = all(m[cy + dy][cx + dx] == (max(abs(dx), abs(dy)) != 1) for dy in range(-2, 3) for dx in range(-2, 3))
            if not ok:
                nbad += 1
                faults.append(f"alignment pattern at ({cx},{cy}) wrong")
    res["alignment"] = dict(count=n, wrong=nbad)
    res["dark_module"] = bool(m[size - 8][8])
    if not res["dark_module"]:
        faults.append("the dark module (8, size-8) is light")
    if version >= 7:
        v1 = sum(int(m[i // 3][size - 11 + i % 3]) << i for i in range(18))      # top right
        v2 = sum(int(m[size - 11 + i % 3][i // 3]) << i for i in range(18))      # bottom left
        want = version_word(version)
        res["version_info"] = dict(top_right=f"{v1:05X}", bottom_left=f"{v2:05X}", expected=f"{want:05X}",
                                   ok=v1 == want and v2 == want)
        if not res["version_info"]["ok"]:
            faults.append("version information is not the version's word")
    res["faults"] = faults
    return res


def read_format(m, size):
    a = 0
    for i in range(6):
        a |= int(m[i][8]) << i
    a |= int(m[7][8]) << 6 | int(m[8][8]) << 7 | int(m[8][7]) << 8
    for i in range(9, 15):
        a |= int(m[8][14 - i]) << i
    b = 0
    for i in range(8):
        b |= int(m[8][size - 1 - i]) << i
    for i in range(8, 15):
        b |= int(m[size - 15 + i][8]) << i
    out = []
    for w in (a, b):
        hit = None
        for lv in range(4):
            for mk in range(8):
                if format_word(lv, mk) == w:
                    hit = (lv, mk)
        out.append(dict(word=f"{w:04X}", level=LEVELS[hit[0]] if hit else None, mask=hit[1] if hit else None,
                        valid=hit is not None))
    return out


def read_codewords(m, size, version, mask):
    f = function_map(size, version)
    bits = []
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not f[y][x]:
                    bits.append(int(m[y][x]) ^ int(MASKS[mask](x, y)))
        right -= 2
    n = len(bits) // 8
    cw = [int("".join(map(str, bits[8 * i:8 * i + 8])), 2) for i in range(n)]
    return cw, len(bits) - 8 * n, bits[8 * n:]


def deinterleave(cw, version, level):
    nec, groups = BLOCKS[version][level]
    lens = [d for cnt, d in groups for _ in range(cnt)]
    total = sum(lens) + nec * len(lens)
    if len(cw) != total:
        raise ValueError(f"{len(cw)} codewords read, the version holds {total}")
    data = [[] for _ in lens]
    k = 0
    for i in range(max(lens)):
        for j, ln in enumerate(lens):
            if i < ln:
                data[j].append(cw[k])
                k += 1
    ec = [[] for _ in lens]
    for i in range(nec):
        for j in range(len(lens)):
            ec[j].append(cw[k])
            k += 1
    return data, ec, nec


def count_bits(mode, version):
    grp = 0 if version <= 9 else 1 if version <= 26 else 2
    return {1: (10, 12, 14), 2: (9, 11, 13), 4: (8, 16, 16)}[mode][grp]


def decode_segments(data, version):
    bits = "".join(f"{c:08b}" for c in data)
    pos, segs, text, note = 0, [], [], None
    raw = bytearray()

    def take(n):
        nonlocal pos
        if pos + n > len(bits):
            raise ValueError(f"data ended inside a segment at bit {pos}")
        v = int(bits[pos:pos + n], 2)
        pos += n
        return v
    while True:
        if len(bits) - pos < 4:
            note = "data filled to the end (no terminator needed)"
            break
        mode = take(4)
        if mode == 0:
            break
        if mode == 7:
            segs.append(dict(mode="ECI", value=take(8)))
            continue
        if mode not in (1, 2, 4):
            raise ValueError(f"mode {mode} at bit {pos - 4}: not numeric / alphanumeric / byte")
        n = take(count_bits(mode, version))
        if mode == 1:
            s = ""
            k = n
            while k >= 3:
                s += f"{take(10):03d}"
                k -= 3
            if k == 2:
                s += f"{take(7):02d}"
            elif k == 1:
                s += f"{take(4):d}"
            b = s.encode()
        elif mode == 2:
            s = ""
            k = n
            while k >= 2:
                v = take(11)
                s += ALNUM[v // 45] + ALNUM[v % 45]
                k -= 2
            if k:
                s += ALNUM[take(6)]
            b = s.encode()
        else:
            b = bytes(take(8) for _ in range(n))
            s = b.decode("latin-1")
        segs.append(dict(mode={1: "numeric", 2: "alphanumeric", 4: "byte"}[mode], count=n))
        text.append(s)
        raw += b
    used = pos
    pad_bits = bits[pos:pos + (-pos) % 8]
    p = pos + (-pos) % 8
    pads = [int(bits[i:i + 8], 2) for i in range(p, len(bits), 8)]
    want = [(0xEC, 0x11)[i % 2] for i in range(len(pads))]
    return dict(text="".join(text), bytes_hex=raw.hex(), segments=segs, bits_used=used, capacity_bits=len(bits),
                pad_codewords=len(pads), padding_standard=pads == want and set(pad_bits) <= {"0"}, note=note)


def sample(path_or_image):
    """The module matrix from a picture: (m, info) or (None, info with the fault)."""
    import numpy as np
    from PIL import Image
    im = path_or_image if hasattr(path_or_image, "size") else Image.open(path_or_image)
    a = np.asarray(im.convert("RGB")).astype(int)
    h, w = a.shape[:2]
    cols, counts = np.unique(a.reshape(-1, 3), axis=0, return_counts=True)
    info = dict(picture=[w, h], colours=[dict(rgb=[int(v) for v in c], pixels=int(n)) for c, n in zip(cols, counts)])
    lum = a.sum(2)
    lo, hi = int(lum.min()), int(lum.max())
    if hi - lo < 200:
        info["fault"] = "no dark and light pixels (the picture's brightness spans too little)"
        return None, info
    dark = lum < (lo + hi) / 2
    ys, xs = np.nonzero(dark)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    info["box"] = dict(x0=x0, y0=y0, x1=x1, y1=y1, width=x1 - x0 + 1, height=y1 - y0 + 1)
    run = 0
    while x0 + run < w and dark[y0, x0 + run]:
        run += 1
    px = run / 7
    info["finder_run"] = run
    info["pixels_per_module"] = px
    if run % 7 or px < 1:
        info["fault"] = f"the top row's first dark run is {run} pixels: not 7 whole modules"
        return None, info
    px = int(px)
    sx, sy = (x1 - x0 + 1) / px, (y1 - y0 + 1) / px
    info["modules"] = [sx, sy]
    if sx != sy or sx != int(sx):
        info["fault"] = "the box is not a whole, square number of modules"
        return None, info
    size = int(sx)
    out = np.ones((h, w), bool)
    out[y0:y1 + 1, x0:x1 + 1] = False
    outside = a[out]
    oc = np.unique(outside.reshape(-1, 3), axis=0) if outside.size else np.zeros((0, 3))
    info["outside_colours"] = [[int(v) for v in c] for c in oc]
    info["outside_uniform"] = len(oc) <= 1
    q = dict(left=x0, right=w - 1 - x1, top=y0, bottom=h - 1 - y1)
    info["quiet_zone_pixels"] = q
    info["quiet_zone_modules"] = {k: v / px for k, v in q.items()}
    info["quiet_zone_4_modules"] = all(v / px >= 4 for v in q.values()) and info["outside_uniform"]
    cells = dark[y0:y1 + 1, x0:x1 + 1].reshape(size, px, size, px).sum((1, 3))
    mixed = int(((cells != 0) & (cells != px * px)).sum())
    info["mixed_modules"] = mixed
    m = (cells * 2 > px * px).tolist()
    return m, info


def decode_matrix(m):
    size = len(m)
    res = dict(size=size)
    if (size - 17) % 4 or size < 21:
        return dict(res, ok=False, stage="grid", fault=f"{size} modules is not a QR size")
    version = (size - 17) // 4
    res["version"] = version
    if version not in BLOCKS:
        return dict(res, ok=False, stage="grid", fault=f"version {version}: no block table in this reader")
    res["patterns"] = check_patterns(m, size, version)
    fm = read_format(m, size)
    res["format"] = fm
    good = [f for f in fm if f["valid"]]
    if not good:
        return dict(res, ok=False, stage="format", fault="neither format copy is a valid word")
    if len(good) == 2 and (good[0]["level"], good[0]["mask"]) != (good[1]["level"], good[1]["mask"]):
        return dict(res, ok=False, stage="format", fault="the two format copies disagree")
    level, mask = good[0]["level"], good[0]["mask"]
    res.update(level=level, mask=mask)
    cw, rem, rembits = read_codewords(m, size, version, mask)
    res.update(codewords=len(cw), remainder_bits=rem, remainder_values=rembits)
    try:
        data, ec, nec = deinterleave(cw, version, level)
    except ValueError as ex:
        return dict(res, ok=False, stage="codewords", fault=str(ex))
    res.update(blocks=len(data), ec_per_block=nec, data_codewords=sum(len(d) for d in data))
    bad = []
    for j, (d, c) in enumerate(zip(data, ec)):
        s = syndromes(d + c, nec)
        if any(s):
            bad.append(dict(block=j, nonzero=sum(1 for v in s if v), first=s[:4]))
    res["rs_bad_blocks"] = bad
    flat = [c for d in data for c in d]
    try:
        seg = decode_segments(flat, version)
    except ValueError as ex:
        return dict(res, ok=False, stage="text", fault=str(ex))
    res.update(seg)
    if bad:
        return dict(res, ok=False, stage="rs", fault=f"{len(bad)} of {len(data)} blocks have non-zero syndromes")
    pat = res["patterns"]
    if pat["faults"]:
        return dict(res, ok=False, stage="patterns", fault="; ".join(pat["faults"]))
    return dict(res, ok=True, stage=None)


def decode(path_or_image):
    m, info = sample(path_or_image)
    if m is None:
        return dict(info, ok=False, stage="box")
    if info["mixed_modules"]:
        return dict(info, ok=False, stage="grid", fault=f"{info['mixed_modules']} modules are not one colour")
    return dict(info, **decode_matrix(m))


def self_test():
    """The field, the BCH words and the syndrome check against known values (the standard's examples)."""
    assert format_word(0, 5) == 0b100000011001110, "format word for M, mask 5 (the standard's example)"
    assert version_word(7) == 0x07C94, "version word for 7 (the standard's example)"
    # the standard's 1-M example: data codewords for "01234567" and their 10 EC codewords
    d = [0x10, 0x20, 0x0C, 0x56, 0x61, 0x80, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11]
    c = [0xA5, 0x24, 0xD4, 0xC1, 0xED, 0x36, 0xC7, 0x87, 0x2C, 0x55]
    assert not any(syndromes(d + c, 10)), "syndromes of the standard's 1-M example"
    assert any(syndromes(d[:5] + [d[5] ^ 1] + d[6:] + c, 10)), "a flipped bit must show"
    assert decode_segments(d, 1)["text"] == "01234567"
    return True


if __name__ == "__main__":
    self_test()
    if len(sys.argv) < 2:
        sys.exit("usage: python qr_decode.py PICTURE [--json]")
    r = decode(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(r, indent=1))
    else:
        for k in ("picture", "box", "pixels_per_module", "modules", "quiet_zone_pixels", "quiet_zone_modules",
                  "outside_uniform", "outside_colours", "version", "level", "mask", "format", "patterns", "blocks",
                  "ec_per_block", "rs_bad_blocks", "segments", "bits_used", "capacity_bits", "padding_standard",
                  "ok", "stage", "fault"):
            if k in r:
                print(f"{k}: {r[k]}")
        if "text" in r:
            print("text:")
            print(r["text"])
