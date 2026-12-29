#!/usr/bin/env python3
"""tools/make-hero-feats.py: writes assets/brand/hero-feats.svg, the hand-written features on the hero's slide 2.

The owner (2026-12-29): "On the second screen of the hero, around our omarkable logo, add all those features that
the intro was showing, as if hand written with stylus, so that second screen shows them all; you can add more, as
long as it is not overcrowded." The labels are lettered in Caveat (SIL OFL 1.1, assets/fonts/OFL-Caveat.txt) and
turned into plain SVG paths, one <path> per letter shape in <defs> and a <use> per letter, so the page loads no font
file. The SVG is in the capture's own coordinate space (1440 x 1080, the desktop-*.png slide), so it scales with the
drawn tablet; each label is turned a little and each letter sits a little off the line, as a pen leaves it.

Every label is a feature the product ships (its source in FEATURES below: the product's docs/guide/*.md and the
site's own llms.txt "Apps on board"). The layout is an airy ring that keeps clear of the logo, the wordmark and the
status bar: the generator fails when a label's box touches KEEP_OUT, the bar or another label.

The page colors it (site.css, .hero-feats: a pen green in Color, ink in Paper) and shows it only while slide 2 is
on (.deck-img.is-on + .hero-feats). build.py inlines it after the desktop slide's picture.

  python3 -m venv /tmp/ft && /tmp/ft/bin/pip install fonttools
  curl -fsSL -o /tmp/Caveat.ttf 'https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf'
  /tmp/ft/bin/python3 tools/make-hero-feats.py /tmp/Caveat.ttf
  python3 tools/build.py            # inlines it into index.html

The font file is checked against the SHA-256 below (the same pinned file as tools/make-hero-note.py).
"""
import hashlib
import math
import os
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

CAVEAT_SHA256 = "0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988"
WEIGHT = 700                         # Caveat's heaviest: it stays readable where the tablet is drawn small
W, H = 1440, 1080                    # the capture's pixels (assets/img/desktop-1440.png)
KEEP_OUT = (474, 300, 966, 738)      # the mark and the wordmark (514,344 to 924,694 in the capture) plus a margin
BAR_BOTTOM = 92                      # the status bar ends at y 46; a margin below it
EDGE = 34                            # room to the screen's edges

# (label, center x, baseline y, turn in degrees, size in px per em); where the product says it ships.
FEATURES = [
    ("Bluetooth audio", 318, 214, -5, 56, "docs/guide/bluetooth.md, Bluetooth audio and headphones (full mode)"),
    ("Wireless keyboard", 720, 172, 1, 56, "docs/guide/bluetooth.md, Pair a keyboard"),
    ("Wireless mouse", 1122, 216, 4, 56, "docs/guide/bluetooth.md, a mouse pairs the same way"),
    ("Tailscale VPN", 262, 354, -3, 54, "docs/guide/apps.md VPN, docs/guide/tailscale.md; llms.txt Apps on board"),
    ("Signal", 180, 496, 3, 58, "docs/guide/apps.md (gurk); llms.txt Apps on board"),
    ("LocalSend", 200, 638, -2, 56, "docs/guide/localsend.md; llms.txt Apps on board"),
    ("Wi-Fi printing", 276, 780, 3, 54, "docs/guide/printing.md; the site's 'Print over Wi-Fi.'"),
    ("1Password", 1196, 354, 3, 56, "docs/guide/apps.md (the app and its CLI); llms.txt Apps on board"),
    ("eBook reader", 1246, 496, -3, 54, "docs/guide/apps.md (KOReader); llms.txt Apps on board"),
    ("Brave", 1258, 638, 2, 58, "docs/guide/apps.md; llms.txt Apps on board"),
    ("DOOM", 1172, 780, -4, 56, "docs/guide/apps.md, DOOM (the app grid's tile)"),
    ("reMarkable sync", 500, 876, -3, 54, "docs/guide/remarkable-sync.md"),
    ("Radio Atlas", 958, 886, 2, 54, "docs/guide/apps.md, Radio (full mode)"),
    ("Claude", 336, 992, 2, 58, "docs/guide/apps.md (claude, Claude Code); llms.txt Apps on board"),
    ("Codex", 716, 1004, -2, 58, "docs/guide/apps.md (codex)"),
    ("and more...", 1094, 992, 3, 56, "the owner's intro list"),
]


def wobble(i):
    """Baseline offset (px at 56 px per em) and turn (degrees) of the i-th letter: small, uneven, repeatable."""
    return 2.0 * math.sin(1.9 * i + 0.4) + 0.9 * math.sin(4.3 * i), 2.4 * math.sin(1.3 * i + 1.1)


def fmt(v):
    s = f"{v:.1f}"
    return "0" if s in ("0.0", "-0.0") else s.rstrip("0").rstrip(".")


def boxes_touch(a, b, pad=0):
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], "rb").read()
    got = hashlib.sha256(data).hexdigest()
    if got != CAVEAT_SHA256:
        sys.exit(f"make-hero-feats: {sys.argv[1]} is not the pinned Caveat[wght].ttf (sha256 {got})")
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": WEIGHT})
    gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    upm = font["head"].unitsPerEm
    asc, desc = font["OS/2"].sCapHeight / upm, 0.28           # the box: cap height above, a descender below

    glyphs = {}                                                # char -> id, its path in font units (y up)
    for label, *_ in FEATURES:
        for ch in label:
            if ch != " " and ch not in glyphs:
                pen = SVGPathPen(gs, ntos=lambda v: str(int(round(v))))
                gs[cmap[ord(ch)]].draw(pen)
                glyphs[ch] = (f"hf-{len(glyphs)}", pen.getCommands())

    uses, boxes, n = [], [], 0
    for label, cx, base, turn, size, _src in FEATURES:
        s = size / upm
        width = sum(hmtx[cmap[ord(c)]][0] for c in label) * s
        x = cx - width / 2
        parts = []
        for ch in label:
            adv = hmtx[cmap[ord(ch)]][0] * s
            if ch != " ":
                dy, t = wobble(n)
                n += 1
                k = size / 56.0
                # the glyph is drawn in font units with y up: scale(s, -s) puts it on the baseline
                parts.append(f'<use href="#{glyphs[ch][0]}" transform="translate({fmt(x + adv / 2)} {fmt(base + dy * k)}) '
                             f'rotate({fmt(t)}) translate({fmt(-adv / 2)} 0) scale({s:.5f} {-s:.5f})"/>')
            x += adv
        uses.append(f'<g transform="rotate({fmt(turn)} {fmt(cx)} {fmt(base)})">{"".join(parts)}</g>')
        # the label's box, turned: its four corners rotated about (cx, base)
        x0, x1, y0, y1 = cx - width / 2, cx + width / 2, base - asc * size * 1.25, base + desc * size
        r = math.radians(turn)
        pts = [(cx + (px - cx) * math.cos(r) - (py - base) * math.sin(r), base + (px - cx) * math.sin(r) + (py - base) * math.cos(r))
               for px in (x0, x1) for py in (y0, y1)]
        boxes.append((label, (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))))

    bad = []
    for i, (label, b) in enumerate(boxes):
        if boxes_touch(b, KEEP_OUT):
            bad.append(f"{label} touches the logo {tuple(round(v) for v in b)}")
        if b[1] < BAR_BOTTOM or b[0] < EDGE or b[2] > W - EDGE or b[3] > H - EDGE:
            bad.append(f"{label} runs into the bar or an edge {tuple(round(v) for v in b)}")
        for label2, b2 in boxes[i + 1:]:
            if boxes_touch(b, b2, pad=24):
                bad.append(f"{label} is too close to {label2}")
    if bad:
        sys.exit("make-hero-feats: " + "; ".join(bad))

    defs = "".join(f'<path id="{gid}" d="{d}"/>' for gid, d in glyphs.values())
    names = "|".join(label for label, *_ in FEATURES)          # build.py writes them once as a list for screen readers
    svg = (f'<svg class="hero-feats" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="none" '
           f'aria-hidden="true" focusable="false" data-labels="{names}"><defs>{defs}</defs><g fill="currentColor">{"".join(uses)}</g></svg>\n')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "brand", "hero-feats.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{os.path.normpath(out)}: {len(svg)} bytes, {len(FEATURES)} labels, {len(glyphs)} letter shapes")
    for label, b in boxes:
        print(f"  {label:18} {tuple(round(v) for v in b)}")


if __name__ == "__main__":
    main()
