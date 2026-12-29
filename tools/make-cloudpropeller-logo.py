#!/usr/bin/env python3
"""Make the Cloud Propeller logo for the credits: the full logo with its tagline, from cloudpropeller.com's own SVG.

    python3 tools/make-cloudpropeller-logo.py [--page URL_OR_FILE] [--outdir DIR]

The owner asked (2026-12-27) for the Cloud Propeller logo in the credits to be the full logo WITH its tagline
"Infrastructure You Can Rely On!" under the wordmark, the tagline white on the dark looks and dark on the light ones.
cloudpropeller.com draws that logo as vector art in its footer (the inline <svg class="cp-footer-logo">, viewBox
350.88 x 145.81: the pink wordmark and rocket, the tagline in white, a link and a moving shimmer over it). This takes
that SVG and keeps only the art, its paths byte for byte in their own order:

- the pink wordmark and rocket (the same paths the SVG repeats in its clip path for the shimmer, checked equal);
- the tagline (its white paths and polygons, all below the wordmark, spanning the wordmark's full width);
- left out: the clip path and gradient (the shimmer's), the link with its transparent hit area, the shimmer itself.

It writes two files to assets/img/sponsors/ (the outdir):

- cloudpropeller-tagline-white.svg: the tagline white, exactly as cloudpropeller.com's footer draws it (dark looks);
- cloudpropeller-tagline-black.svg: the tagline black, as cloudpropeller.com's own logo.png draws it (light looks).

The site's pages show one or the other by the look (CSS on [data-mode]); Paper turns both to ink (CSS filters). The
script is the site's own code; the logo it writes is a trademark of its owner (assets/img/sponsors/NOTICE.md).
"""
import argparse
import re
import sys
import urllib.request
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent.parent
PAGE = "https://cloudpropeller.com/"
OUTDIR = ROOT / "assets/img/sponsors"
VIEWBOX = "0 0 350.88 145.81"
PINKS = ("#de3780", "#de3a81", "#af1f50")   # the wordmark's and the rocket's fills
TAGLINE = "#ffffff"                         # the tagline's fill on cloudpropeller.com's dark footer
VARIANTS = {"white": "#ffffff", "black": "#000000"}


def fail(msg) -> NoReturn:
    sys.exit("make-cloudpropeller-logo: " + msg)


def read(src):
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 (omarkable-site-build)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8")
    return Path(src).read_text(encoding="utf-8")


def ys(el):
    """The y values of a path's or polygon's absolute coordinates (enough to tell the tagline from the wordmark)."""
    if el.startswith("<polygon"):
        v = [float(t) for t in re.findall(r"-?[\d.]+", re.search(r'points="([^"]+)"', el).group(1))]
        return v[1::2]
    d = re.search(r'd="([^"]+)"', el).group(1)
    v = [float(t) for t in re.findall(r"-?\d*\.?\d+", re.split(r"[a-zA-Z]", d[1:], 1)[0])]
    return v[1:2]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--page", default=PAGE, help="cloudpropeller.com's page (URL or a saved file)")
    ap.add_argument("--outdir", default=str(OUTDIR))
    a = ap.parse_args()
    html = read(a.page)

    m = re.search(r'<svg [^>]*viewBox="%s" class="cp-footer-logo"[^>]*>(.*?)</svg>' % re.escape(VIEWBOX), html, re.S)
    if not m:
        fail("cloudpropeller.com's footer logo (viewBox %s) is gone; look at the site before using it" % VIEWBOX)
    body = m.group(1)
    clip = re.search(r'<clipPath id="[^"]+">(.*?)</clipPath>', body, re.S)
    link = re.search(r"<a [^>]*>(.*?)</a>", body, re.S)
    if not clip or not link:
        fail("the footer logo no longer has its clip path and link; look at it before using it")
    inner = re.sub(r'<g class="shimmer-wrap">.*?</g>', "", link.group(1), flags=re.S)
    els = re.findall(r"<(?:path|polygon) [^>]*/>", inner)
    rest = re.sub(r"<(?:path|polygon) [^>]*/>", "", inner)
    if re.sub(r'<rect width="100%" height="100%" fill="transparent"/>', "", rest).strip():
        fail("the footer logo has art this script does not know: %r" % rest.strip()[:120])

    fill = lambda el: re.search(r'fill="([^"]+)"', el).group(1).lower()
    pink = [el for el in els if fill(el) in PINKS]
    tag = [el for el in els if fill(el) == TAGLINE]
    if len(pink) + len(tag) != len(els):
        fail("the footer logo has fills this script does not know: %s" % sorted({fill(e) for e in els}))
    if pink != re.findall(r"<path [^>]*/>", clip.group(1)):
        fail("the wordmark's paths no longer match the shimmer's clip path; look at the logo before using it")
    top = min(min(ys(el)) for el in tag)
    if len(tag) < 20 or top < 120 or max(max(ys(el)) for el in pink) > 122:
        fail("the tagline is no longer a line of art under the wordmark (%d pieces from y %s)" % (len(tag), top))

    out = Path(a.outdir)
    for name, color in VARIANTS.items():
        art = "".join(el.replace('fill="%s"' % TAGLINE, 'fill="%s"' % color) if el in tag else el for el in els)
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" aria-label="Cloud Propeller">'
               "<title>Cloud Propeller</title>\n"
               "<!-- Made by tools/make-cloudpropeller-logo.py from the footer logo of https://cloudpropeller.com/, its\n"
               "     paths unchanged: the shimmer and link left out, the tagline %s. A trademark of Cloud Propeller,\n"
               "     not covered by the site's MIT license. -->\n%s\n</svg>\n"
               % (VIEWBOX, "white as the site draws it" if name == "white" else "black as the site's logo.png draws it",
                  art))
        path = out / ("cloudpropeller-tagline-%s.svg" % name)
        path.write_text(svg, encoding="utf-8")
        print("make-cloudpropeller-logo: wrote %s (%d wordmark pieces, %d tagline pieces in %s)"
              % (path, len(pink), len(tag), color))


if __name__ == "__main__":
    main()
