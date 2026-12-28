#!/usr/bin/env python3
"""AI DISCLOSURE:
This file was generated with the assistance of AI (Claude Code). 
The author has reviewed and tested the output. This file only serves 
as a temporary repacker for campaignCodeLocal_JP.bin (Gift Code Messages) and is not intended for general use.
"""

"""Temporary replacement for the repack step of tdmfscripteditor (type 8 .bin files).

tdmfscripteditor writes 84-byte records even if the file uses 88-byte records
(campaignCodeLocal_JP.bin), and it shifts the ID table. This script takes all
non-text data from the ORIGINAL Japanese binary and only the text from the JSON.

Usage:
    python repack_bin.py ORIGINAL.bin TRANSLATED.json OUTPUT.bin

ORIGINAL.bin must be the untouched game file, not one saved by the editor.
Texts with editor control tags (dates in some check-in files) are refused.
--force allows an existing OUTPUT.bin to be overwritten.
Needs Python 3.8+ and no extra packages.
"""
import argparse
import json
import os
import re
import struct
import sys

HEADER_SIZE = 64
# Furigana in the game text: <1>8<0> kanji <1>9<0> reading <1>:<0>
# The editor leaves these codes out when it exports the JSON.
RUBY_CODE = re.compile("\x01[89:]\x00")
# Tags the editor uses for control codes, e.g. <1..>{2, mm, +} for a date.
# This script can't convert them, so it refuses files that contain them.
EDITOR_TAG = re.compile(r"<1[^>]{1,2}>|\{\d+, ")


class RepackError(Exception):
    pass


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def pad16(data):
    return data + b"\0" * (-len(data) % 16)


class Binary:
    """The parts of a script binary that are needed to rebuild it."""

    def __init__(self, data):
        if len(data) < HEADER_SIZE:
            raise RepackError("file is too small")
        self.header = h = struct.unpack_from("<16I", data)
        self.count, self.record_size = h[0], h[1]
        records, ids, file_flags, pointers = h[4], h[6], h[8], h[10]

        if h[2] != HEADER_SIZE or not self.count:
            raise RepackError("not a supported script binary")
        if h[5] != self.count * self.record_size or h[7] not in (0, 4 * self.count):
            raise RepackError(
                "record or ID table has the wrong size. This file was probably "
                "saved by tdmfscripteditor; use the untouched original")
        if h[11] != self.count + 1:
            raise RepackError("unsupported layout (more than one text per record?)")

        self.records = [
            data[records + i * self.record_size:records + (i + 1) * self.record_size]
            for i in range(self.count)]
        self.ids = data[ids:ids + h[7]]
        self.file_flags = data[file_flags:file_flags + h[9]]

        # Position of the text offset inside each record
        self.text_field = u32(data, pointers) - records
        for i in range(self.count):
            if u32(data, pointers + 4 * i) != records + i * self.record_size + self.text_field:
                raise RepackError("unexpected pointer table")

        # Texts contain zero characters inside control codes, so each one is cut
        # at the start of the next instead of at the first zero.
        offsets = [u32(r, self.text_field) for r in self.records]
        self.names_start = u32(self.file_flags, 0)
        if offsets[0] != HEADER_SIZE or offsets != sorted(set(offsets)):
            raise RepackError("unexpected text order")
        ends = offsets[1:] + [self.names_start]
        self.texts = [data[a:b] for a, b in zip(offsets, ends)]
        self.names = data[self.names_start:HEADER_SIZE + h[3]]

    def build(self, texts):
        """Return a complete binary containing the given raw texts."""
        old = self.header
        body = b"\0" * HEADER_SIZE  # placeholder, replaced at the end
        offsets = []
        for text in texts:
            offsets.append(len(body))
            body += text
        names_start = len(body)
        shift = names_start - self.names_start
        body = pad16(body + self.names)

        records = len(body)
        for record, offset in zip(self.records, offsets):
            record = bytearray(record)
            struct.pack_into("<I", record, self.text_field, offset)
            body += record
        body = pad16(body)

        ids = len(body)
        body = pad16(body + self.ids)

        file_flags = len(body)
        body = pad16(body + struct.pack("<I", names_start) + self.file_flags[4:])

        pointers = len(body)
        for i in range(self.count):
            body += struct.pack("<I", records + i * self.record_size + self.text_field)
        body += struct.pack("<I", file_flags)

        header = list(old)
        header[3] = old[3] + shift
        header[4] = records
        header[6] = ids
        header[8] = file_flags
        header[10] = pointers
        header[13] = old[13] + shift
        header[14] = old[14] + shift
        return struct.pack("<16I", *header) + body[HEADER_SIZE:]


def load_json_texts(path, original):
    with open(path, encoding="utf-8-sig") as f:
        doc = json.load(f)
    entries = doc["text_info"]
    if len(entries) != original.count:
        raise RepackError(
            f"JSON has {len(entries)} texts but the original has {original.count}. "
            "They are from different game versions")
    if original.ids:
        ids = list(struct.unpack(f"<{original.count}I", original.ids))
        if doc.get("flags") != ids:
            raise RepackError("the IDs in the JSON don't match the original binary")

    texts, translated = [], 0
    for i, (entry, raw) in enumerate(zip(entries, original.texts)):
        if entry.get("noTerminator") or entry.get("hasManualOffset"):
            raise RepackError(f"text {i} uses noTerminator/manualOffset (unsupported)")
        text = entry["text_contents"]
        original_text = raw.decode("utf-16-le")[:-1]
        if text == RUBY_CODE.sub("", original_text):
            texts.append(raw)  # untranslated: keep it, including its furigana
        else:
            if EDITOR_TAG.search(text):
                raise RepackError(f"text {i} contains editor control tags (unsupported)")
            texts.append((text + "\0").encode("utf-16-le"))
            translated += 1
    return texts, translated


def main():
    parser = argparse.ArgumentParser(description="Repack a translated TDMF .bin file.")
    parser.add_argument("original", help="untouched original .bin")
    parser.add_argument("json", help="translated .json from tdmfscripteditor")
    parser.add_argument("output", help=".bin file to write")
    parser.add_argument("--force", action="store_true", help="overwrite the output file")
    args = parser.parse_args()

    out = os.path.realpath(args.output)
    for source in (args.original, args.json):
        if os.path.normcase(out) == os.path.normcase(os.path.realpath(source)):
            raise RepackError("the output must not be one of the input files")
    if os.path.exists(out) and not args.force:
        raise RepackError("the output file already exists (add --force to overwrite it)")

    with open(args.original, "rb") as f:
        data = f.read()
    original = Binary(data)
    # Safety check: the original must be reproduced exactly from its own parts.
    if original.build(original.texts) != data:
        raise RepackError("can't reproduce the original exactly; nothing was written")

    texts, translated = load_json_texts(args.json, original)
    result = original.build(texts)
    if Binary(result).texts != texts:
        raise RepackError("check of the new file failed; nothing was written")

    with open(out, "wb") as f:
        f.write(result)
    print(f"OK: {original.count} records of {original.record_size} bytes, "
          f"{translated} texts changed, {len(result)} bytes written to {args.output}")


if __name__ == "__main__":
    try:
        main()
    except (RepackError, OSError, ValueError, KeyError, struct.error) as e:
        sys.exit(f"ERROR: {e}")
