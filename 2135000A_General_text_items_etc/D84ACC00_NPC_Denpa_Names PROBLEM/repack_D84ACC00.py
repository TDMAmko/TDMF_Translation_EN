"""AI DISCLOSURE:
This file was generated with the assistance of AI (Claude Code). 
The author has reviewed and tested the output. This file only serves 
as a temporary repacker for D84ACC00.dat (Denpa NPC names) and is not intended for general use.
"""

"""Temporary repacker for D84ACC00.dat (Denpa NPC names).

tdmfscripteditor treats every record of this file as 16 bytes, but they are
80 bytes long, so most of the NPC data is lost. This script takes everything
from the ORIGINAL .dat and only replaces the names with those in the .json.

Usage:
    python repack_D84ACC00.py [original.dat] [names.json] [output.dat]
Defaults: D84ACC00.dat, D84ACC00.dat.json, D84ACC00_fixed.dat (script folder)

Record layout (80 bytes):
    0x00  pointer to name   (UTF-16LE, 00 00 terminated)
    0x04  pointer to voice  (Shift-JIS half-width katakana, 00 terminated)
    0x08  72 bytes of NPC data, copied unchanged
The voice strings are what the tool shows as garbage entries in the .json.
They are always copied from the original; the .json entries are ignored.
"""
import json
import struct
import sys
from pathlib import Path

HEADER_SIZE = 0x40
RECORD_SIZE = 0x50


def align16(x):
    return (x + 15) & ~15


def u32s(data, offset, count):
    return struct.unpack_from("<%dI" % count, data, offset)


def read_name(data, pos):
    end = pos
    while data[end:end + 2] != b"\0\0":
        end += 2
        if end >= len(data):
            raise ValueError("unterminated name at 0x%X" % pos)
    return data[pos:end].decode("utf-16-le")


def read_voice(data, pos):
    return data[pos:data.index(b"\0", pos)]


def parse(data):
    h = u32s(data, 0, 16)
    count, rec_size, header_size = h[:3]
    rec_off, rec_total, idx_off, idx_size, lab_off, lab_size, rel_off, rel_count = h[4:12]
    if rec_size != RECORD_SIZE or header_size != HEADER_SIZE or rec_total != count * rec_size:
        raise ValueError("not an original D84ACC00.dat (unexpected header)")

    records = []
    for i in range(count):
        off = rec_off + i * rec_size
        name_ptr, voice_ptr = u32s(data, off, 2)
        records.append((read_name(data, name_ptr), read_voice(data, voice_ptr),
                        data[off + 8:off + rec_size]))

    label_entries = [u32s(data, lab_off + i, 2) for i in range(0, lab_size, 8)]
    label_start = min(p for p, _ in label_entries)
    return {
        "records": records,
        # "name", "voice", "DenpaCustom" labels at the end of the text section
        "labels": data[label_start:HEADER_SIZE + h[3]],
        "label_entries": [(p - label_start, field) for p, field in label_entries],
        "type_start": HEADER_SIZE + h[13] - label_start,
        "type_end": HEADER_SIZE + h[14] - label_start,
        "index": data[idx_off:idx_off + idx_size],
        "rel_count": rel_count,
    }


def build(p, names):
    count = len(p["records"])
    text = bytearray()
    pointers = []
    for name, (_, voice, _) in zip(names, p["records"]):
        name_ptr = HEADER_SIZE + len(text)
        text += name.encode("utf-16-le") + b"\0\0"
        voice_ptr = HEADER_SIZE + len(text)
        text += voice + b"\0"
        if len(text) % 2:
            text += b"\0"
        pointers.append((name_ptr, voice_ptr))
    label_start = HEADER_SIZE + len(text)
    text += p["labels"]

    rec_off = align16(HEADER_SIZE + len(text))
    idx_off = align16(rec_off + count * RECORD_SIZE)
    lab_off = align16(idx_off + len(p["index"]))
    lab_size = 8 * len(p["label_entries"])
    rel_off = align16(lab_off + lab_size)

    # Relocation table: position of every pointer in the file
    relocs = [rec_off + i * RECORD_SIZE + f for i in range(count) for f in (0, 4)]
    relocs += [lab_off + 8 * i for i in range(len(p["label_entries"]))]
    if len(relocs) != p["rel_count"]:
        raise ValueError("unexpected relocation count")

    out = bytearray(rel_off + 4 * len(relocs))
    struct.pack_into(
        "<16I", out, 0,
        count, RECORD_SIZE, HEADER_SIZE, len(text),
        rec_off, count * RECORD_SIZE, idx_off, len(p["index"]),
        lab_off, lab_size, rel_off, len(relocs),
        0, label_start + p["type_start"] - HEADER_SIZE,
        label_start + p["type_end"] - HEADER_SIZE, 0)
    out[HEADER_SIZE:HEADER_SIZE + len(text)] = text
    for i, ((name_ptr, voice_ptr), (_, _, npc_data)) in enumerate(zip(pointers, p["records"])):
        off = rec_off + i * RECORD_SIZE
        struct.pack_into("<2I", out, off, name_ptr, voice_ptr)
        out[off + 8:off + RECORD_SIZE] = npc_data
    out[idx_off:idx_off + len(p["index"])] = p["index"]
    for i, (rel, field) in enumerate(p["label_entries"]):
        struct.pack_into("<2I", out, lab_off + 8 * i, label_start + rel, field)
    struct.pack_into("<%dI" % len(relocs), out, rel_off, *relocs)
    return bytes(out)


def main():
    here = Path(__file__).resolve().parent
    defaults = ["D84ACC00.dat", "D84ACC00.dat.json", "D84ACC00_fixed.dat"]
    args = [Path(a) for a in sys.argv[1:4]]
    dat, js, out = args + [here / d for d in defaults[len(args):]]
    if out.resolve() in (dat.resolve(), js.resolve()):
        sys.exit("ERROR: output would overwrite an input file.")

    original = dat.read_bytes()
    parsed = parse(original)
    old_names = [r[0] for r in parsed["records"]]

    # Safety check: with the original names, the result must be the original file
    if build(parsed, old_names) != original:
        sys.exit("ERROR: cannot reproduce the original file, nothing written.")
    print("Round-trip check OK (original reproduced byte for byte)")

    entries = json.loads(js.read_text(encoding="utf-8-sig"))["text_info"]
    if len(entries) != 2 * len(old_names):
        sys.exit("ERROR: .json has %d text entries, expected %d."
                 % (len(entries), 2 * len(old_names)))
    names = [e["text_contents"] for e in entries[::2]]  # odd entries = voice

    result = build(parsed, names)
    check = parse(result)
    if ([r[0] for r in check["records"]] != names
            or [r[1:] for r in check["records"]] != [r[1:] for r in parsed["records"]]
            or check["index"] != parsed["index"]):
        sys.exit("ERROR: verification of the new file failed, nothing written.")
    out.write_bytes(result)
    print("Wrote %s (%d bytes, %d NPCs)" % (out.name, len(result), len(names)))

    longest = max(map(len, old_names))
    long_names = [(i, n) for i, n in enumerate(names) if len(n) > longest]
    if long_names:
        print("Note: %d names are longer than the longest original (%d characters),"
              " e.g. %s" % (len(long_names), longest,
                            ", ".join(sorted({n for _, n in long_names}, key=len)[:6])))


if __name__ == "__main__":
    main()
