#!/usr/bin/env python3
"""Make the 1PodcastApp badge for the credits: one white badge, from the app's official badge art.

    python3 tools/make-1podcastapp-badge.py [--variant white|black] [--badge FILE] [--outdir DIR]

The owner asked (2026-12-27) for the 1PodcastApp logo in the credits to be "an incorporated black png - just like
listen on and subscribe on buttons on its page for producers. Not a separate 1P square with 1podcastapp freely on
white like text next to it.", then, the same day, for the WHITE version ("it may be nicer to use the WHITE version of
the logo rather than black? Cuz it's just really dark"). So this takes the official white badge of
https://1podcastapp.com/badges, https://1podcastapp.com/badges/1podcastapp-listen-side-white-40.svg (168 x 40 units: a
white rounded rectangle with corners of 6.4 and a 1-unit #A6A6A6 outline, the app's dark 1P icon at 6,6 in 28 units,
"Listen on" over the 1PODCASTAPP wordmark at x 41: "1PODCAST" in the badge's light-page amber #AE640A, "APP" in
black), and changes only two things:

- the "Listen on" line is left out (the badge's ink path above the wordmark);
- the wordmark (its two paths, unchanged) moves up so its capitals sit centred on the badge's height, as the icon does,
  which closes up the room the line left. The badge has no compact form of its own, so its width stays as its maker
  computes it (the widest line's ink plus 9 units of padding, rounded), which is the wordmark's here, and the badge's
  body and outline are checked against its maker's own rounded-rectangle formula, byte for byte.

Its colors stay as drawn (the badge page: "Please use the badges as they are, without changing their colors, words or
proportions."): the wordmark's #AE640A is 1podcastapp.com's own amber on light pages (--amber #b0650a there), the
icon's amber is #F4A52A as on its dark pages. --variant black makes the official black badge the same way (#F4A52A
wordmark, gray edges): the pages show the white badge on the light looks and the black one on the dark looks (the
owner, 2026-12-27).

Writes assets/img/sponsors/1podcastapp-badge-<variant>.svg (the source, kept for rebuilds) and the PNGs the pages use,
each drawn by rsvg-convert DIRECTLY at the height it is shown (never scaled down from a bigger bitmap), saved again
by Pillow so a rerun writes the same bytes (after checking that the white badge's body is opaque #FFFFFF inside its
rounded edge, as the owner asked: "pure white, not transparent"): -40.png (168 x 40, the footer) and -40@2x.png (336 x 80), -48.png (202 x
48, the Project by card) and -48@2x.png (403 x 96). Run with no arguments to fetch the badge.
The script is the site's own code; the badge it writes is a trademark of its owner (assets/img/sponsors/NOTICE.md).
"""
import argparse
import base64
import io
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://1podcastapp.com/badges/1podcastapp-listen-side-%s-40.svg"
OUTDIR = ROOT / "assets/img/sponsors"
H = 40.0                    # the badge's design height
RADIUS = 6.4                # its corners (1PodcastApp's tools/web/badges.py: RADIUS)
PAD = 9.0                   # its padding after the widest line
ICON_MID = 6.0 + 28.0 / 2   # the icon's centre (6..34), which is also the badge's
SIZES = (40, 48)            # CSS heights: the footer, the Project by card; each written at 1x and 2x
# Per variant: the body's fill, its outline (color, width), the icon's own edge (black only), the wordmark's fills.
VARIANTS = {
    "white": dict(body="#FFFFFF", edge=("#A6A6A6", 1.0), icon_edge=False, amber="#AE640A", ink="#000000"),
    "black": dict(body="#000000", edge=("#435462", 0.6), icon_edge=True, amber="#F4A52A", ink="#FFFFFF"),
}


def fail(msg):
    sys.exit("make-1podcastapp-badge: " + msg)


def read(src):
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "omarkable-site-build"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8")
    return Path(src).read_text(encoding="utf-8")


def num(v):
    """The badge maker's number format (badges.py num): at most two decimals, no trailing zeros."""
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def rounded(x, y, w, h, r):
    """The badge maker's rounded rectangle (badges.py rounded, without its corner option)."""
    return ("M%s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sZ" % tuple(
        num(v) for v in (x + r, y, x + w - r, r, r, x + w, y + r, y + h - r, r, r, x + w - r, y + h, x + r, r, r, x,
                         y + h - r, y + r, r, r, x + r, y)))


def coords(d):
    """The (x, y) points of an absolute M/L/H/V/Q path (the badge's words use no other commands)."""
    if re.search(r"[a-zAC-GI-KN-PR-UW-Y]", d):
        fail("a badge path uses commands this script does not read; look at the badge before using it")
    xs, ys, x, y = [], [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLHVQZ])([^MLHVQZ]*)", d):
        v = [float(t) for t in re.findall(r"-?[\d.]+", args)]
        if cmd == "H":
            for x in v:
                xs.append(x); ys.append(y)
        elif cmd == "V":
            for y in v:
                xs.append(x); ys.append(y)
        elif cmd in "MLQ":
            for x, y in zip(v[0::2], v[1::2]):
                xs.append(x); ys.append(y)
    return xs, ys


def opaque_body(im, k, png):
    """The owner (2026-12-27): the badge's background is pure white, never transparent. Every pixel inside the badge's
    rounded body (one unit in from its edge, past the outline's soft edge) must be fully opaque, and the body between
    the icon and the wordmark (unit 37.5, the middle row) pure #FFFFFF."""
    rgba = im.convert("RGBA")
    px = rgba.load()
    inset, r = 1.0, RADIUS - 1.0
    x0, y0, x1, y1 = inset, inset, 168 - inset, H - inset
    for y in range(rgba.height):
        for x in range(rgba.width):
            u, v = (x + 0.5) / k, (y + 0.5) / k
            if not (x0 <= u <= x1 and y0 <= v <= y1):
                continue
            cx = min(max(u, x0 + r), x1 - r)
            cy = min(max(v, y0 + r), y1 - r)
            if (u - cx) ** 2 + (v - cy) ** 2 > r * r:
                continue
            if px[x, y][3] != 255:
                fail("%s: a pixel inside the badge (%d, %d) is not opaque (alpha %d)" % (png, x, y, px[x, y][3]))
    mid = px[int(37.5 * k), int(H / 2 * k)]
    if mid != (255, 255, 255, 255):
        fail("%s: the badge's body is %r, not opaque white" % (png, mid))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variant", choices=sorted(VARIANTS), default="white")
    ap.add_argument("--badge", help="the official badge (URL or file); default: the variant's URL")
    ap.add_argument("--outdir", default=str(OUTDIR))
    a = ap.parse_args()
    v = VARIANTS[a.variant]
    url = BASE_URL % a.variant
    src = read(a.badge or url)

    m = re.match(r'<svg [^>]*width="168" height="40" viewBox="0 0 168 40"[^>]*>', src)
    if not m:
        fail("the badge is no longer 168 x 40 units; look at it before using it")
    cid = re.search(r'<clipPath id="([^"]+)">(<path d="[^"]+"/>)</clipPath>', src)
    image = re.search(r'<image href="data:image/png;base64,([A-Za-z0-9+/=]+)" x="6" y="6" width="28" height="28" '
                      r'clip-path="url\(#([^)]+)\)"/>', src)
    if not cid or not image or image.group(2) != cid.group(1):
        fail("the badge's 1P icon (its picture and clip at 6,6, 28 units) is missing")
    paths = re.findall(r'<path d="[^"]+"[^>]*/>', src[cid.end():])
    d_of = lambda p: re.search(r'd="([^"]+)"', p).group(1)
    want = 6 if v["icon_edge"] else 5
    if len(paths) != want:
        fail("expected %d paths in the %s badge, found %d" % (want, a.variant, len(paths)))
    body, edge = paths[0], paths[-1]
    icon_edge = [paths[1]] if v["icon_edge"] else []
    words = paths[1 + len(icon_edge):-1]
    color, ew = v["edge"]
    if body != '<path d="%s" fill="%s"/>' % (rounded(0, 0, 168, H, RADIUS), v["body"]):
        fail("the badge's body changed; look at it before using it")
    if (d_of(edge) != rounded(ew / 2, ew / 2, 168 - ew, H - ew, RADIUS - ew / 2) or 'fill="none"' not in edge
            or 'stroke="%s"' % color not in edge):
        fail("the badge's outline changed; look at it before using it")
    if icon_edge and 'stroke="#435462"' not in icon_edge[0]:
        fail("the badge's icon edge changed; look at it before using it")

    # "Listen on" is the ink path above the wordmark; the wordmark is the amber and the ink path on one baseline.
    small = [p for p in words if max(coords(d_of(p))[1]) < 20]
    word = [p for p in words if p not in small]
    if (len(small) != 1 or len(word) != 2 or 'fill="%s"' % v["amber"] not in word[0]
            or 'fill="%s"' % v["ink"] not in word[1]):
        fail("expected the Listen on line, then the wordmark in %s and %s; look at the badge" % (v["amber"], v["ink"]))
    one = d_of(word[0]).split("Z")[0]               # the wordmark's first glyph, the flat-topped 1
    cap_top, base = min(coords(one)[1]), max(coords(one)[1])
    right = max(coords(d_of(word[1]))[0])           # the wordmark's last ink, the P of APP
    if round(right + PAD) != 168:
        fail("the wordmark is no longer the badge's widest line (width %s); the closed-up width needs rework"
             % num(right + PAD))
    shift = ICON_MID - (cap_top + base) / 2          # (negative: up)

    # The amber the official art draws: the wordmark's fill and the icon picture's most common amber pixel.
    icon = Image.open(io.BytesIO(base64.b64decode(image.group(1)))).convert("RGB")
    icon_amber = Counter(p for p in icon.getdata() if p[0] > 200 and p[0] - p[2] > 120).most_common(1)[0][0]

    stem = "1podcastapp-badge-" + a.variant
    new_id = "pa1-badge-" + a.variant
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="168" height="40" viewBox="0 0 168 40" '
        'preserveAspectRatio="none" role="img" aria-label="1PodcastApp"><title>1PodcastApp</title>\n'
        "<!-- Made by tools/make-1podcastapp-badge.py from 1PodcastApp's official %s badge (%s), its paths\n"
        "     unchanged: the Listen on line left out and the wordmark centred on the badge's height. A trademark of its\n"
        "     owner, not covered by the site's MIT license. -->\n"
        '<clipPath id="%s">%s</clipPath>%s%s%s\n<g transform="translate(0 %s)">%s%s</g>%s\n</svg>\n'
    ) % (a.variant, url, new_id, cid.group(2), body,
         image.group(0).replace("url(#%s)" % cid.group(1), "url(#%s)" % new_id), "".join(icon_edge),
         "%.3f" % shift, word[0], word[1], edge)

    out = Path(a.outdir)
    (out / (stem + ".svg")).write_text(svg, encoding="utf-8")
    for h in SIZES:
        for scale, suffix in ((1, ""), (2, "@2x")):
            ph = h * scale
            pw = round(168 * ph / H)
            png = out / ("%s-%d%s.png" % (stem, h, suffix))
            subprocess.run(["rsvg-convert", "-w", str(pw), "-h", str(ph), "-o", str(png), str(out / (stem + ".svg"))],
                           check=True)
            im = Image.open(png)
            im.load()
            if a.variant == "white":
                opaque_body(im, ph / H, png)
            im.save(png, "PNG", optimize=True)
            print("make-1podcastapp-badge: wrote %s (%d x %d)" % (png, im.width, im.height))
    print("make-1podcastapp-badge: wrote %s (168 x 40 units; wordmark caps %s..%s moved %s to centre on %s)"
          % (out / (stem + ".svg"), num(cap_top), num(base), "%.3f" % shift, num(ICON_MID)))
    print("make-1podcastapp-badge: official amber: wordmark %s, icon #%02X%02X%02X"
          % ((v["amber"],) + icon_amber))


if __name__ == "__main__":
    main()
