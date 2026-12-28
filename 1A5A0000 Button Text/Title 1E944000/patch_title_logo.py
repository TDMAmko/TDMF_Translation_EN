"""AI DISCLOSURE:
This file was generated with the assistance of AI (Claude Code). 
The author has reviewed and tested the output. This file only serves 
as a temporary repacker for the Title.arc logo.
"""

"""Replace timg/TitleRogo.bflim pixel data inside Title.arc IN PLACE.

Usage: python patch_title_logo.py <Title.arc> <logo.png> <out.arc>

The PNG must be 192x382 (the transposed orientation the texture is stored in,
same as tools export it). It is encoded to ETC1A4 (format 0x0B) into the
existing 256x512 buffer, so the archive keeps exactly the same size, offsets,
alignment and headers -- only texture bytes change.
"""
import sys, struct, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import etc1a4

NAME = b'timg/TitleRogo.bflim'

def find_file(arc, name):
    assert arc[:4] == b'SARC'
    dstart = struct.unpack_from('<I', arc, 0x0C)[0]
    cnt, mult = struct.unpack_from('<HI', arc, 0x1A)
    h = 0
    for c in name: h = (h * mult + c) & 0xFFFFFFFF
    for i in range(cnt):
        nh, _, s, e = struct.unpack_from('<IIII', arc, 0x20 + i * 16)
        if nh == h: return dstart + s, dstart + e
    raise SystemExit('file not found in SARC')

arc = bytearray(open(sys.argv[1], 'rb').read())
s, e = find_file(arc, NAME)
flim = arc[s:e]
assert flim[-0x28:-0x24] == b'FLIM'
w, h, align, fmt, swz = struct.unpack_from('<HHHBB', flim, len(flim) - 0x28 + 0x1C)
dsize = struct.unpack_from('<I', flim, len(flim) - 4)[0]
assert (w, h, fmt, swz, dsize) == (382, 192, 0x0B, 8, 0x20000), (w, h, fmt, swz, dsize)

src = np.array(Image.open(sys.argv[2]).convert('RGBA'))
assert src.shape[:2] == (382, 192), f'PNG must be 192x382, got {src.shape[1]}x{src.shape[0]}'
buf = np.zeros((512, 256, 4), np.uint8)
buf[:382, :192] = src
# give fully transparent pixels a neutral colour so they don't skew ETC blocks
buf[buf[..., 3] == 0, :3] = 0
data = etc1a4.encode(buf)
assert len(data) == dsize
arc[s:s + dsize] = data
open(sys.argv[3], 'wb').write(arc)

dec = etc1a4.decode(data, 256, 512)[:382, :192].astype(int)
print('written', sys.argv[3], len(arc), 'bytes; mean abs error', round(float(np.abs(dec - src).mean()), 2))
Image.fromarray(dec.astype(np.uint8)).save(os.path.splitext(sys.argv[3])[0] + '_preview.png')
