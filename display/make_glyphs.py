#!/usr/bin/env python3
"""Run on the Mac: rasterise the pixel lettering to glyphs.json, so the Pi needs no font."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

CHARS = [chr(c) for r in ((0x20, 0x7F), (0xA1, 0x180)) for c in range(*r)] + list("–—‘’“”•…€")
out = {}
for size in (10, 12, 14, 16):
    f = ImageFont.truetype("/System/Library/Fonts/Geneva.ttf", size)
    out[size] = {}
    for c in CHARS:
        im = Image.new("1", (size * 3, size * 2), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((size, 0), c, font=f, fill=1)
        dots = [[x - size, y] for y in range(im.height) for x in range(im.width) if im.getpixel((x, y))]
        out[size][c] = [max(1, round(f.getlength(c))), dots]
Path(__file__).with_name("glyphs.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
