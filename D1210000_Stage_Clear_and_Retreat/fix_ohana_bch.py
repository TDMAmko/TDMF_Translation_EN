#!/usr/bin/env python3
"""AI DISCLOSURE:
This file was generated with the assistance of AI (Claude Code). 
The author has reviewed and tested the output. This file only serves 
as a temporary repacker for bch texture files.
"""

"""Repair BCH files whose textures were replaced with Ohana3DS.

Ohana stores replaced textures as uncompressed RGBA8 but leaves ETC1 settings
behind. Emulators tolerate that, a real 3DS shows a red box instead.

This script takes the texture images out of the Ohana file, converts them back
to the original texture format and puts them into a copy of the ORIGINAL BCH.
Everything except the texture pixels therefore stays as the game shipped it.
Neither input file is modified.

Usage:
    python fix_ohana_bch.py EDITED.bch                  (original found automatically)
    python fix_ohana_bch.py EDITED.bch ORIGINAL.bch
    python fix_ohana_bch.py EDITED.bch ORIGINAL.bch -o FIXED.bch

Without ORIGINAL, "<folder>/x.bch" is paired with "<folder>_original/x.bch".
Without -o, the result is written to "<folder>/fixed/x.bch".

Requires numpy:  python -m pip install numpy
"""
import argparse
import struct
import sys
from pathlib import Path

try:
    import numpy as np
except ImportError:
    sys.exit("numpy is missing. Install it with:  python -m pip install numpy")

RGBA8, ETC1, ETC1A4 = 0x0, 0xC, 0xD
NAMES = {0: "RGBA8", 1: "RGB8", 2: "RGBA5551", 3: "RGB565", 4: "RGBA4", 5: "LA8", 6: "HILO8",
         7: "L8", 8: "A8", 9: "LA4", 10: "L4", 11: "A4", 12: "ETC1", 13: "ETC1A4"}
BITS = {0: 32, 1: 24, 2: 16, 3: 16, 4: 16, 5: 16, 6: 16, 7: 8, 8: 8, 9: 8, 10: 4, 11: 4, 12: 4, 13: 8}

REG_SIZE, REG_ADDRESS, REG_FORMAT = 0x82, 0x85, 0x8E

MODIFIERS = np.array([[2, 8, -2, -8], [5, 17, -5, -17], [9, 29, -9, -29], [13, 42, -13, -42],
                      [18, 60, -18, -60], [24, 80, -24, -80], [33, 106, -33, -106],
                      [47, 183, -47, -183]], dtype=np.int32)
# Colours tried around each half-block's average.
NEIGHBOURS = np.array([[r, g, b] for r in (-1, 0, 1) for g in (-1, 0, 1) for b in (-1, 0, 1)],
                      dtype=np.int32)
CHUNK = 1024  # blocks encoded at once; limits memory use


class BchError(Exception):
    pass


# --------------------------------------------------------------------------- BCH parsing

class Texture:
    def __init__(self, name, width, height, fmt, offset, mipmaps):
        self.name, self.width, self.height = name, width, height
        self.fmt, self.offset, self.mipmaps = fmt, offset, mipmaps

    @property
    def size(self):
        return self.width * self.height * BITS[self.fmt] // 8


def read_registers(data, start, words):
    """Return {register: value} for one GPU command list."""
    regs, pos, end = {}, start, start + words * 4
    while pos + 8 <= end:
        value, header = struct.unpack_from("<II", data, pos)
        pos += 8
        reg, extra, sequential = header & 0xFFFF, (header >> 20) & 0x7FF, header >> 31
        regs[reg] = value
        for i in range(extra):
            regs[reg + (i + 1 if sequential else 0)] = struct.unpack_from("<I", data, pos + 4 * i)[0]
        pos += 4 * extra
        pos = start + ((pos - start + 7) & ~7)
    return regs


def read_textures(data, label):
    if data[:4] != b"BCH\0":
        raise BchError(f"{label} is not a BCH file.")
    if data[4] < 0x21:
        raise BchError(f"{label} uses BCH version 0x{data[4]:02X}; only 0x21 and newer are supported.")
    main, strings, commands, content = struct.unpack_from("<4I", data, 8)
    content_size = struct.unpack_from("<I", data, 0x2C)[0]
    table, count = struct.unpack_from("<2I", data, main + 3 * 12)  # 4th list = textures
    textures = []
    for i in range(count):
        desc = main + struct.unpack_from("<I", data, main + table + 4 * i)[0]
        cmd, words = struct.unpack_from("<2I", data, desc)
        mipmaps = data[desc + 0x19]
        name_at = strings + struct.unpack_from("<I", data, desc + 0x1C)[0]
        name = data[name_at:data.index(b"\0", name_at)].decode("ascii", "replace")
        regs = read_registers(data, commands + cmd, words)
        if not {REG_SIZE, REG_ADDRESS, REG_FORMAT} <= regs.keys():
            raise BchError(f"{label}: texture '{name}' has no readable size/address/format.")
        size, address = regs[REG_SIZE], regs[REG_ADDRESS]
        tex = Texture(name, size >> 16, size & 0xFFFF, regs[REG_FORMAT] & 0xF,
                      content + address, mipmaps)
        if tex.fmt not in BITS:
            raise BchError(f"{label}: texture '{name}' has an unknown format.")
        if address + tex.size > content_size:
            raise BchError(f"{label}: texture '{name}' points outside the file's data.")
        textures.append(tex)
    return textures


# --------------------------------------------------------------------------- pixel layout

def decode_rgba8(raw, width, height):
    """3DS RGBA8 (8x8 tiles, Z-order, bytes stored ABGR) -> array[y, x, RGBA]."""
    k = np.arange(64)
    x = (k & 1) | (k >> 1 & 2) | (k >> 2 & 4)
    y = (k >> 1 & 1) | (k >> 2 & 2) | (k >> 3 & 4)
    pixels = np.frombuffer(raw, np.uint8).reshape(height // 8, width // 8, 64, 4)[..., ::-1]
    tiles = np.empty((height // 8, width // 8, 8, 8, 4), np.uint8)
    tiles[:, :, y, x] = pixels
    return tiles.transpose(0, 2, 1, 3, 4).reshape(height, width, 4)


def split_blocks(image):
    """array[y, x, c] -> 4x4 blocks in the order the 3DS stores them."""
    height, width, channels = image.shape
    tiles = image.reshape(height // 8, 2, 4, width // 8, 2, 4, channels)
    return tiles.transpose(0, 3, 1, 4, 2, 5, 6).reshape(-1, 4, 4, channels)


# --------------------------------------------------------------------------- ETC1 encoder

def fit_half(pixels, bits):
    """Best table/selectors for each candidate colour of a half-block (N, 8 pixels, RGB)."""
    top = (1 << bits) - 1
    average = np.rint(pixels.mean(1) * top / 255).astype(np.int32)
    colours = np.clip(average[:, None] + NEIGHBOURS, 0, top)
    base = colours * 17 if bits == 4 else (colours << 3) | (colours >> 2)
    shades = np.clip(base[:, :, None, None] + MODIFIERS[None, None, :, :, None], 0, 255)
    n = len(pixels)
    error = np.zeros((n, 27, 8), np.int32)
    selectors = np.empty((n, 27, 8, 8), np.uint8)
    for p in range(8):
        e = ((shades - pixels[:, p][:, None, None, None]) ** 2).sum(-1)
        selectors[..., p] = e.argmin(-1)
        error += e.min(-1)
    tables = error.argmin(-1)
    i, j = np.ogrid[:n, :27]
    return colours, error[i, j, tables], tables, selectors[i, j, tables]


def encode_blocks(blocks):
    """array[N, 4, 4, RGB] -> N ETC1 blocks as uint64."""
    n = len(blocks)
    rows = np.arange(n)
    best = np.full(n, np.iinfo(np.int64).max)
    result = np.zeros(n, np.uint64)
    order = [(x, y) for x in range(4) for y in range(4)]
    for flip in (0, 1):
        halves = [[(x, y) for x, y in order if ((y if flip else x) >= 2) == bool(h)] for h in (0, 1)]
        pixels = [np.stack([blocks[:, y, x] for x, y in half], 1) for half in halves]
        for bits in (4, 5):
            fits = [fit_half(p, bits) for p in pixels]
            total = fits[0][1][:, :, None].astype(np.int64) + fits[1][1][:, None, :]
            if bits == 5:  # second colour is stored as a small difference to the first
                delta = fits[1][0][:, None, :] - fits[0][0][:, :, None]
                allowed = ((delta >= -4) & (delta <= 3)).all(-1)
                total = np.where(allowed, total, np.iinfo(np.int64).max)
            total = total.reshape(n, -1)
            pick = total.argmin(1)
            error = total[rows, pick]
            choice = divmod(pick, 27)
            c1, c2 = (fits[h][0][rows, choice[h]].astype(np.int64) for h in (0, 1))
            t1, t2 = (fits[h][2][rows, choice[h]].astype(np.int64) for h in (0, 1))
            high = t1 << 5 | t2 << 2 | flip
            for c in range(3):
                if bits == 5:
                    shift = (27, 19, 11)[c]
                    high |= c1[:, c] << shift | ((c2[:, c] - c1[:, c]) & 7) << (shift - 3)
                else:
                    shift = (28, 20, 12)[c]
                    high |= c1[:, c] << shift | c2[:, c] << (shift - 4)
            if bits == 5:
                high |= 2
            low = np.zeros(n, np.int64)
            for h in (0, 1):
                chosen = fits[h][3][rows, choice[h]].astype(np.int64)
                for p, (x, y) in enumerate(halves[h]):
                    bit = x * 4 + y
                    low |= (chosen[:, p] & 1) << bit | (chosen[:, p] >> 1) << (16 + bit)
            value = high.astype(np.uint64) << np.uint64(32) | low.astype(np.uint64)
            better = error < best
            result[better], best[better] = value[better], error[better]
    return result


def encode_etc1(image, with_alpha):
    blocks = split_blocks(image)
    colour = blocks[..., :3].astype(np.int32)
    # Identical blocks (mostly empty background) are only encoded once.
    unique, where = np.unique(colour.reshape(len(colour), -1), axis=0, return_inverse=True)
    unique = unique.reshape(-1, 4, 4, 3)
    coded = np.concatenate([encode_blocks(unique[i:i + CHUNK]) for i in range(0, len(unique), CHUNK)])
    coded = coded[where.reshape(-1)].astype("<u8")
    if not with_alpha:
        return coded.tobytes()
    alpha = np.rint(blocks[..., 3] / 17).astype(np.uint64)
    packed = np.zeros(len(blocks), np.uint64)
    for x in range(4):
        for y in range(4):
            packed |= alpha[:, y, x] << np.uint64(4 * (x * 4 + y))
    return np.stack([packed.astype("<u8"), coded], 1).tobytes()


# --------------------------------------------------------------------------- repair

def repair(edited, original):
    old = read_textures(original, "The original file")
    new = {t.name: t for t in read_textures(edited, "The edited file")}
    if original == edited:
        raise BchError("Both files are identical, so there is nothing to repair.")
    if {t.name for t in old} != new.keys():
        raise BchError("The two files contain different textures. Is this the right original?")

    result = bytearray(original)
    for tex in old:
        src = new[tex.name]
        label = f"  {tex.name}: {tex.width}x{tex.height} {NAMES.get(tex.fmt, hex(tex.fmt))}"
        if (src.width, src.height) != (tex.width, tex.height):
            raise BchError(f"Texture '{tex.name}' is {src.width}x{src.height} in the edited file but "
                           f"{tex.width}x{tex.height} in the original. The size must not change.")
        if src.fmt == tex.fmt:
            data = edited[src.offset:src.offset + src.size]
            if data == original[tex.offset:tex.offset + tex.size]:
                print(f"{label} - unchanged")
                continue
            action = "copied"
        elif src.fmt == RGBA8 and tex.fmt in (ETC1, ETC1A4):
            image = decode_rgba8(edited[src.offset:src.offset + src.size], src.width, src.height)
            if tex.fmt == ETC1 and image[..., 3].min() < 255:
                print(f"  WARNING: '{tex.name}' has transparent pixels, but ETC1 has no "
                      "transparency. They become opaque.")
            data = encode_etc1(image, tex.fmt == ETC1A4)
            action = "converted back from RGBA8"
        else:
            raise BchError(f"Texture '{tex.name}' changed from {NAMES.get(tex.fmt)} to "
                           f"{NAMES.get(src.fmt)}, which this script cannot convert back.")
        if tex.mipmaps > 1:
            raise BchError(f"Texture '{tex.name}' has {tex.mipmaps} mipmap levels, "
                           "which is not supported.")
        if len(data) != tex.size:
            raise BchError(f"Internal error: wrong data size for '{tex.name}'.")
        result[tex.offset:tex.offset + tex.size] = data
        print(f"{label} - {action}")
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(
        description="Repair a BCH file saved by Ohana3DS so it displays correctly on a real 3DS.")
    parser.add_argument("edited", type=Path, help="BCH file saved by Ohana3DS")
    parser.add_argument("original", type=Path, nargs="?",
                        help="untouched BCH file (default: <folder>_original/<same name>)")
    parser.add_argument("-o", "--output", type=Path,
                        help="where to write the result (default: <folder>/fixed/<same name>)")
    args = parser.parse_args()

    edited = args.edited.resolve()
    original = (args.original.resolve() if args.original else
                edited.parent.with_name(edited.parent.name + "_original") / edited.name)
    output = args.output.resolve() if args.output else edited.parent / "fixed" / edited.name
    try:
        for path, what in ((edited, "Edited"), (original, "Original")):
            if not path.is_file():
                raise BchError(f"{what} file not found: {path}")
        if output in (edited, original):
            raise BchError("The output must not overwrite one of the input files.")
        print(f"Edited:   {edited}\nOriginal: {original}")
        fixed = repair(edited.read_bytes(), original.read_bytes())
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(fixed)
    except (BchError, OSError) as error:
        sys.exit(f"ERROR: {error}")
    except (struct.error, ValueError, IndexError) as error:
        sys.exit(f"ERROR: The file structure could not be read ({error}).")
    print(f"Fixed:    {output} ({len(fixed)} bytes)")


if __name__ == "__main__":
    main()
