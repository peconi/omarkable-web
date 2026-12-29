#!/usr/bin/env python3
"""Write assets/brand/keys-x2.svg: the hand-written "×2" after the Dual boot keys.

The owner (2026-12-28): "put the CTRL ALT button into () and multiply by like x 2 with stylus style x and 2".
The two glyphs are lettered in Caveat (SIL OFL 1.1, assets/fonts/OFL-Caveat.txt), the hero note's font and
weight, and turned into plain SVG paths, so no font file loads. A little tilted, like a note in the margin.
tools/build.py inlines the file after the keys; site.css colors it like the hero note (--heading).

  python3 -m venv /tmp/ft && /tmp/ft/bin/pip install fonttools
  curl -fsSL -o /tmp/Caveat.ttf 'https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf'
  /tmp/ft/bin/python3 tools/make-keys-x2.py /tmp/Caveat.ttf

The font file is checked against the same SHA-256 as tools/make-hero-note.py.
"""
import hashlib
import math
import os
import sys

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

CAVEAT_SHA256 = "0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988"
WEIGHT = 700          # the hero note's weight
SIZE = 40.0           # font size in the SVG's units
TEXT = "\u00d72"      # the multiplication sign and a 2
TILT = -8.0           # degrees, uphill like a hand
TURNS = (-6.0, 4.0)   # each glyph's own small turn
DROPS = (2.0, -1.0)   # each glyph's own baseline offset
PAD = 2.0


def fmt(v):
    s = f"{v:.1f}"
    return "0" if s in ("0.0", "-0.0") else s.rstrip("0").rstrip(".")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != CAVEAT_SHA256:
        sys.exit(f"make-keys-x2: {sys.argv[1]} is not the pinned Caveat[wght].ttf (sha256 {got})")
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": WEIGHT})
    gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    s = SIZE / font["head"].unitsPerEm
    whole = Transform().rotate(math.radians(TILT))
    pen, bounds = SVGPathPen(gs, ntos=fmt), BoundsPen(gs)
    x = 0.0
    for i, ch in enumerate(TEXT):
        adv = hmtx[cmap[ord(ch)]][0] * s
        t = (whole.translate(x + adv / 2, DROPS[i]).rotate(math.radians(TURNS[i]))
             .translate(-adv / 2, 0).scale(s, -s))
        gs[cmap[ord(ch)]].draw(TransformPen(pen, t))
        gs[cmap[ord(ch)]].draw(TransformPen(bounds, t))
        x += adv * 0.92
    x0, y0, x1, y1 = bounds.bounds
    w, h = x1 - x0 + 2 * PAD, y1 - y0 + 2 * PAD
    svg = (f'<svg class="kx-svg" xmlns="http://www.w3.org/2000/svg" viewBox="{fmt(x0 - PAD)} {fmt(y0 - PAD)} '
           f'{fmt(w)} {fmt(h)}" width="{fmt(w)}" height="{fmt(h)}" focusable="false">'
           f'<path class="kx-ink" fill="currentColor" d="{pen.getCommands()}"/></svg>\n')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "brand", "keys-x2.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{os.path.normpath(out)}: {len(svg)} bytes, {w:.1f} x {h:.1f}")


if __name__ == "__main__":
    main()
