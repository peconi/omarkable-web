#!/usr/bin/env python3
"""tools/make-fork-me.py: writes assets/brand/fork-me.svg, the fork pressed into the hero's GitHub button.

The owner drew it (2026-12-28, fifth pass, a tablet sketch of the GitHub pill with a fork, and: "why is it so hard
to draw a fork that is like this, with little indentation, rather than like some fade out ... entire fork needs to
be seen, all its prongs are same length, and a little line on top of github button indicates we are pressing into
it ... like if it was a balloon ... shows its little press mark"): a small, straight table fork at the button's
bottom-left, under the GitHub mark's side, turned 36 degrees (tines up-left into the button, handle down-right
away from it). Its four tines are all the same length and drawn whole in solid lines, in front of the button: they
cross its bottom edge, so about half of the fork's tines lie on its face, and just beyond their tips, on the face, a
thin scalloped press mark about as wide as the tines shows where they push in, like a finger pressing a balloon.
A hand-written "fork me!" sits right of the handle, below the button; fork and words link to the GitHub fork page.

The fork is straight lines in the button outline's ink: four parallel tines, a head that narrows in straight lines
to a short, slightly wide neck, then a straight handle with a round end (the neck and handle one outline, filled
with the page color). The fork is about the button's height long (48 px button, 42 px fork). The tines stop below
the GitHub mark, the press mark too; the neck, handle and words stay below the button, which keeps its size.
"fork me!" is lettered in Caveat (SIL OFL 1.1, assets/fonts/OFL-Caveat.txt) at the hero note's weight, turned into
SVG paths for just these glyphs, so no font file loads.

The SVG's coordinates are CSS px with (0, 0) at the button's bottom-left corner (y down, into the gap below).
The page colors it (site.css, .fork-me): the fork and press mark in --ink, the letters in --heading like the hero
note's.

  python3 -m venv /tmp/ft && /tmp/ft/bin/pip install fonttools
  curl -fsSL -o /tmp/Caveat.ttf 'https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf'
  /tmp/ft/bin/python3 tools/make-fork-me.py /tmp/Caveat.ttf
  python3 tools/build.py            # inlines it into index.html

The font file is checked against the same SHA-256 as tools/make-hero-note.py. The output is committed.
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
WEIGHT = 700                     # the hero note's weight
SIZE = 19.0                      # px per em
WORDS = "fork me!"
W, H = 124.0, 32.0               # the SVG's box below the button (CSS px)
BTN_H, BORDER = 48.0, 2.0        # the button (site.css, .btn: min-height, border; a full pill, radius 24)
MARK = (24.0, 42.0, 15.0)        # the GitHub mark: left and right x, its bottom's height above the button's bottom
EX = 30.0                        # where the fork's axis crosses the button's bottom edge (x from its left)
ANGLE = -36.0                    # degrees: tines up-left into the button, handle down-right
# The fork upright (tines up, y down from the tips):
SPREAD = 3.4                     # between tine centers
TINES = 12.0                     # tine length, tips to where the head starts narrowing
HEAD = 3.6                       # the head's straight taper to the neck
NECK, FLARE = 3.5, 2.4           # the neck's length, then its straight widening into the handle
HANDLE = 18.0                    # the handle's straight length before its round end
NECK_W, HANDLE_W = 1.0, 2.4      # half widths
SINK = 8.5                       # how far the tips are past the bottom edge, along the fork
PRESS_GAP = 2.2                  # the press mark's line, beyond the tips
PRESS_HALF = 1.5 * SPREAD + 1.4  # its half width: about the tines' own
PRESS_ARCH = 0.9                 # the height of each of its three little arches
TEXT_X, TEXT_BASE = 56.0, 23.0   # the words' left edge and baseline (right of the handle, below the button)
TILT = -4.0                      # the words, degrees (a hand writes uphill)


def fmt(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("0", "-0") else s


def wobble(i):
    """Baseline offset (px) and turn (degrees) of the i-th letter: small, uneven, repeatable."""
    return 0.9 * math.sin(1.7 * i + 0.9) + 0.4 * math.sin(4.1 * i), 3.0 * math.sin(1.4 * i + 0.3)


def fork():
    """Tines, body and press mark, the fork upright on x = 0 with its tips at y = 0, all straight lines."""
    o, i = 1.5 * SPREAD, 0.5 * SPREAD
    yb = TINES + HEAD                                   # the neck starts
    yi = TINES + HEAD * (o - i) / (o - NECK_W)          # where an inner tine meets the head's taper
    tines = (f"M{fmt(-o)} 0V{fmt(TINES)}L{fmt(-NECK_W)} {fmt(yb)}H{fmt(NECK_W)}L{fmt(o)} {fmt(TINES)}V0"
             f"M{fmt(-i)} 0V{fmt(yi)}M{fmt(i)} 0V{fmt(yi)}")
    y1 = yb + NECK
    y2 = y1 + FLARE
    y3 = y2 + HANDLE
    body = (f"M{fmt(-NECK_W)} {fmt(yb)}V{fmt(y1)}L{fmt(-HANDLE_W)} {fmt(y2)}V{fmt(y3)}"
            f"A{fmt(HANDLE_W)} {fmt(HANDLE_W)} 0 0 0 {fmt(HANDLE_W)} {fmt(y3)}V{fmt(y2)}L{fmt(NECK_W)} {fmt(y1)}"
            f"V{fmt(yb)}Z")
    seg, y = 2 * PRESS_HALF / 3, -PRESS_GAP
    press = f"M{fmt(-PRESS_HALF)} {fmt(y)}" + "".join(
        f"Q{fmt(-PRESS_HALF + seg * (k + .5))} {fmt(y - 2 * PRESS_ARCH)} {fmt(-PRESS_HALF + seg * (k + 1))} {fmt(y)}"
        for k in range(3))
    return tines, body, press, y3 + HANDLE_W


def place(x, y):
    """The SVG point of the upright fork's (x, y)."""
    r = math.radians(ANGLE)
    return EX + x * math.cos(r) - (y - SINK) * math.sin(r), x * math.sin(r) + (y - SINK) * math.cos(r)


def face_y(x):
    """The button face's lower edge (inside the border) at x, in the rounded bottom-left end."""
    rad = BTN_H / 2
    if x >= rad:
        return -BORDER
    return -rad + math.sqrt(max((rad - BORDER) ** 2 - (rad - x) ** 2, 0))


def checks(length):
    o = 1.5 * SPREAD
    on_face = []
    for tx in (-o, -o / 3, o / 3, o):
        ys = [TINES * k / 400 for k in range(401)]
        on_face.append(max([y for y in ys if place(tx, y)[1] < face_y(place(tx, y)[0])] or [0]))
    if min(on_face) < 1.5:
        sys.exit(f"make-fork-me: a tine does not reach the button's face ({on_face})")
    press = [place(PRESS_HALF * (-1 + k / 20), -PRESS_GAP - PRESS_ARCH) for k in range(41)]
    if any(py > face_y(px) - 1 for px, py in press):
        sys.exit("make-fork-me: the press mark leaves the button's face")
    top = min([py for px, py in press if MARK[0] - 1 <= px <= MARK[1] + 1] or [0])
    if top < -(MARK[2] - 1.5):
        sys.exit(f"make-fork-me: the press mark comes within 1.5 px of the GitHub mark ({top:.1f})")
    end = place(0, length)
    if end[1] + 1 > H:
        sys.exit("make-fork-me: the handle runs out of the box")
    return on_face, top, end


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != CAVEAT_SHA256:
        sys.exit(f"make-fork-me: {sys.argv[1]} is not the pinned Caveat[wght].ttf (sha256 {got})")
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": WEIGHT})
    gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    s = SIZE / font["head"].unitsPerEm

    pen, x, n = SVGPathPen(gs, ntos=fmt), TEXT_X, 0
    for ch in WORDS:
        adv = hmtx[cmap[ord(ch)]][0] * s
        if ch != " ":
            dy, turn = wobble(n)
            n += 1
            t = (Transform().translate(x + adv / 2, TEXT_BASE + dy).rotate(math.radians(turn))
                 .translate(-adv / 2, 0).scale(s, -s))
            gs[cmap[ord(ch)]].draw(TransformPen(pen, t))
        x += adv
    words, text_right = pen.getCommands(), x
    if text_right > W - 2:
        sys.exit("make-fork-me: the words run out of the box")

    tines, body, press, length = fork()
    on_face, top, end = checks(length)
    at = f'translate({fmt(EX)} 0) rotate({fmt(ANGLE)}) translate(0 {fmt(-SINK)})'
    svg = (
        f'<svg class="fk-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(W)} {fmt(H)}" '
        f'focusable="false" aria-hidden="true">'
        f'<path class="fk-press" transform="{at}" d="{press}" fill="none" stroke="currentColor" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<g class="fk-move"><g class="fk-fork" transform="{at}" fill="none" stroke="currentColor" '
        f'stroke-linecap="round" stroke-linejoin="round"><path class="fk-body" d="{body}"/>'
        f'<path class="fk-tines" d="{tines}"/></g></g>'
        f'<g class="fk-words" transform="rotate({fmt(TILT)} {fmt(TEXT_X)} {fmt(TEXT_BASE)})">'
        f'<path fill="currentColor" d="{words}"/></g>'
        "</svg>\n")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "brand", "fork-me.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{os.path.normpath(out)}: {len(svg)} bytes, fork {length:.1f} px, tines on the face "
          f"{', '.join(f'{v:.1f}' for v in on_face)} of {TINES:.0f} px, press mark top {-top:.1f} px up "
          f"(GitHub mark from {MARK[2]:.0f}), handle end {end[0]:.1f},{end[1]:.1f}, words {TEXT_X:.1f}..{text_right:.1f}")


if __name__ == "__main__":
    main()
