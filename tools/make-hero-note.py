#!/usr/bin/env python3
"""tools/make-hero-note.py: writes assets/brand/hero-note.svg, the hero's hand-written note.

The owner (2026-12-26): "put some hand written font ... as if we wrote that with our PEN on the tablet ...
underline 2GB RAM ... like with a pen stroke, green on color mode". The two lines are lettered in Caveat
(SIL OFL 1.1, assets/fonts/OFL-Caveat.txt) at a heavy weight and turned into plain SVG paths for just
these glyphs, so the page loads no extra font. Each letter sits a little off the line and turned a
little, as a pen leaves it; "2 GB RAM" gets the site's own tapered pen stroke under it; a separate
curved arrow runs from beside the second line down-left to the tablet's top edge.

The page colors it (site.css, .hero-note): the letters in the heading color, the stroke and the arrow
in the pen color (green in Color, ink in Paper). Standalone, the file draws in black (currentColor).

  python3 -m venv /tmp/ft && /tmp/ft/bin/pip install fonttools
  curl -fsSL -o /tmp/Caveat.ttf 'https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf'
  /tmp/ft/bin/python3 tools/make-hero-note.py /tmp/Caveat.ttf
  python3 tools/build.py            # inlines the note into index.html

The font file is checked against the SHA-256 below (Google Fonts' Caveat[wght].ttf), so a rerun
draws the same paths. Run it after changing the words or the layout; the output is committed.
"""
import hashlib
import math
import os
import sys

from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

CAVEAT_SHA256 = "0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988"
WEIGHT = 700                      # Caveat's heaviest: a Marker line, not a fine liner
SIZE = 29.0                       # px per em at the design size
LINES = [("On 4 cores,", 0.0, 25.0), ("and 2 GB RAM!", 9.0, 55.0)]   # text, x step, baseline
UNDERLINE = "2 GB RAM"            # in the second line
W, H = 250.0, 104.0               # the SVG's design size (CSS px at the widest layout)
RIGHT_PAD = 6.0                   # room right of the longest line
TILT = -4.0                       # the whole note, degrees (a hand writes uphill)


def wobble(i):
    """Baseline offset (px) and turn (degrees) of the i-th letter: small, uneven, repeatable."""
    return 1.1 * math.sin(1.9 * i + 0.4) + 0.5 * math.sin(4.3 * i), 2.6 * math.sin(1.3 * i + 1.1)


def fmt(v):
    s = f"{v:.1f}"
    return "0" if s in ("0.0", "-0.0") else s.rstrip("0").rstrip(".")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != CAVEAT_SHA256:
        sys.exit(f"make-hero-note: {sys.argv[1]} is not the pinned Caveat[wght].ttf (sha256 {got})")
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": WEIGHT})
    gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    s = SIZE / font["head"].unitsPerEm
    cap = font["OS/2"].sCapHeight * s

    def advance(ch):
        return hmtx[cmap[ord(ch)]][0] * s

    widest = max(sum(advance(c) for c in t) + dx for t, dx, _ in LINES)
    x0 = W - RIGHT_PAD - widest                      # the block's left edge
    paths, n, under = [], 0, None
    for text, dx, base in LINES:
        pen = SVGPathPen(gs, ntos=fmt)
        x = x0 + dx
        for j, ch in enumerate(text):
            adv = advance(ch)
            if text[j:j + len(UNDERLINE)] == UNDERLINE:
                under = [x, base, None]
            if ch != " ":
                dy, turn = wobble(n)
                n += 1
                t = (Transform().translate(x + adv / 2, base + dy).rotate(math.radians(turn))
                     .translate(-adv / 2, 0).scale(s, -s))
                gs[cmap[ord(ch)]].draw(TransformPen(pen, t))
            x += adv
            if under and under[2] is None and text[:j + 1].endswith(UNDERLINE):
                under[2] = x
        paths.append(pen.getCommands())
    ux0, ubase, ux1 = under
    # The site's pen stroke (site.css --stroke, a 300 x 20 tapered swoosh), stretched under the words:
    # thick at the left, thinning to the right, rising a little as a hand does.
    sw, top = (ux1 - ux0) + 3, ubase + 5.0
    sx, sy = sw / 300.0, 7.0 / 20.0
    pt = lambda px, py: f"{fmt(ux0 - 4 + px * sx)} {fmt(top + (py - 4) * sy - px * sx * 0.03)}"
    swoosh = (f"M{pt(5, 11.5)}C{pt(60, 8.5)} {pt(150, 6)} {pt(300, 5.5)}"
              f"C{pt(150, 8.5)} {pt(62, 13.5)} {pt(7, 17.5)}C{pt(4, 17)} {pt(3, 13)} {pt(5, 11.5)}Z")
    # The arrow: from beside the second line (a clear gap), sweeping down-left to just above the
    # tablet's top edge; drawn twice a hair apart, like a pen going over its own line, and a head.
    ax, ay = x0 - 10, 45.0
    tx, ty = 14.0, H - 3
    shaft = f"M{fmt(ax)} {fmt(ay)}C{fmt(ax - 30)} {fmt(ay + 1)} {fmt(tx + 24)} {fmt(ty - 34)} {fmt(tx)} {fmt(ty)}"
    shaft2 = f"M{fmt(ax - 9)} {fmt(ay + 1.6)}C{fmt(ax - 32)} {fmt(ay + 3)} {fmt(tx + 25)} {fmt(ty - 31)} {fmt(tx + 0.9)} {fmt(ty - 1)}"
    head = f"M{fmt(tx - 2)} {fmt(ty - 15)}C{fmt(tx - 1)} {fmt(ty - 10)} {fmt(tx - 0.5)} {fmt(ty - 5)} {fmt(tx)} {fmt(ty)}C{fmt(tx + 5)} {fmt(ty - 2.5)} {fmt(tx + 10)} {fmt(ty - 4)} {fmt(tx + 15)} {fmt(ty - 4.5)}"
    pivot = f"{fmt(x0)} {fmt(LINES[-1][2])}"
    svg = (
        f'<svg class="hn-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(W)} {fmt(H)}" focusable="false">'
        f'<g transform="rotate({fmt(TILT)} {pivot})">'
        + "".join(f'<path class="hn-ink" fill="currentColor" d="{d}"/>' for d in paths)
        + f'<path class="hn-pen" fill="currentColor" d="{swoosh}"/></g>'
        f'<g class="hn-arrow" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">'
        f'<path class="hn-shaft" d="{shaft}"/><path class="hn-shaft2" d="{shaft2}"/><path class="hn-head" d="{head}"/></g>'
        "</svg>\n")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "brand", "hero-note.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{os.path.normpath(out)}: {len(svg)} bytes, block left {x0:.1f}, cap {cap:.1f}")


if __name__ == "__main__":
    main()
