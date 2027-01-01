#!/usr/bin/env python3
"""tools/test-anchors.py: a link to a section (index.html#faq, guide.html#switch, releases.html#v1.0.1215) lands on
that section on a fresh load, in a headless browser.

  python3 tools/test-anchors.py [--root DIR] [--base URL] [--all] [--widths 1440,390]
      (default: this checkout, served by shoot.mjs; --base https://omarkable.org checks the live site)

Under `scroll-behavior: smooth` the browser's own jump to a page's #section on a fresh load is a smooth scroll, and
the page's pictures loading stop it short (index.html#faq ended 695 px down, with the section 13778 px down). site.js
lands it itself. For every section one page links to on another (the header's Features, Dual boot and FAQ, Install,
guide.html#switch, the hero pill's release entry) and the first and last target of each page's own links (the guide's
and install page's On this page lists, the commands, the releases; --all: every target), a fresh navigation at
1440 x 900 and 390 x 844 (touch) must leave the section's top where the page's CSS puts a jump, within 16 px: the
scroll padding (the 61 px header plus 12: 72 px at 1440, 68 at 390) plus the target's own scroll margin (a command on
commands.html: 96 px more), or the page scrolled to its end with the section in view. A plain load stays at the top,
and a key press after the landing wins (three Arrow Downs carry the page on and nothing pulls it back).
Prints one line per URL and width and 'test-anchors: ok', exit 0; else the failures, exit 1.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PAGES = ["index.html", "guide.html", "install.html", "commands.html", "modes.html", "releases.html", "404.html"]
SKIP = {"top", "main"}          # the skip link and Back to top: the page's own top
NEAR = 16                       # px from where the CSS puts a jump (scroll padding + the target's scroll margin)
SIZES = {1440: (1440, 900, False), 390: (390, 844, True)}
EVAL = r"""(() => { const h = decodeURIComponent(location.hash.slice(1)), el = h ? document.getElementById(h) : null,
  d = document.documentElement; return { i: %d, y: Math.round(scrollY), max: Math.round(d.scrollHeight - innerHeight),
  top: el ? Math.round(el.getBoundingClientRect().top) : null, ih: innerHeight,
  want: Math.round((parseFloat(getComputedStyle(d).scrollPaddingTop) || 0) + (el ? parseFloat(getComputedStyle(el).scrollMarginTop) || 0 : 0)) }; })()"""


def targets(root, every):
    """(page, id) for each section a page links to, in the order the target page holds them."""
    ids, linked, cross = {}, {}, set()
    for p in PAGES:
        s = open(os.path.join(root, p), encoding="utf-8").read()
        ids[p] = re.findall(r'\bid="([^"]+)"', s)
        for h in re.findall(r'<a\b[^>]*?\shref="([^"]*#[^"]+)"', s):   # links only (an SVG <use href="#hf-0"> is a glyph)
            m = re.match(r'^(?:https://omarkable\.org)?(/)?([a-z0-9-]+\.html)?#(.+)$', h)
            if not m or m.group(3) in SKIP:
                continue
            tp = m.group(2) or ("index.html" if m.group(1) else p)
            linked.setdefault(tp, set()).add(m.group(3))
            if tp != p:
                cross.add((tp, m.group(3)))
    out = []
    for tp in PAGES:
        own = [i for i in ids.get(tp, []) if i in linked.get(tp, set())]
        keep = own if every else [i for n, i in enumerate(own) if n in (0, len(own) - 1) or (tp, i) in cross]
        out += [(tp, i) for i in keep]
    missing = sorted(f"{tp}#{i}" for tp, s in linked.items() for i in s if tp in ids and i not in ids[tp])
    return out, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--base", default="", help="a live site, e.g. https://omarkable.org (default: serve --root)")
    ap.add_argument("--all", action="store_true", help="every linked section, not the first, last and cross-page ones")
    ap.add_argument("--widths", default="1440,390")
    ap.add_argument("--wait", type=int, default=2500, help="ms after the load before measuring")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    tlist, missing = targets(root, a.all)
    base = a.base.rstrip("/") if a.base else "serve:"
    cases = []
    for w in [int(x) for x in a.widths.split(",")]:
        for tp, i in tlist:
            cases.append({"kind": "anchor", "w": w, "url": f"/{tp}#{i}"})
        for tp in ("index.html", "guide.html"):
            cases.append({"kind": "plain", "w": w, "url": f"/{tp}"})
        cases.append({"kind": "key", "w": w, "url": "/index.html#features", "keys": ["ArrowDown"] * 3})
    jobs = []
    for n, c in enumerate(cases):
        cw, ch, mobile = SIZES.get(c["w"], (c["w"], 900, c["w"] < 600))
        j = {"url": base + c["url"], "w": cw, "h": ch, "mobile": mobile, "wait": a.wait, "eval": EVAL % n,
             "timeout": 60000}
        if "keys" in c:
            j["keys"] = c["keys"]
        jobs.append(j)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, dir=os.environ.get("TMPDIR")) as f:
        json.dump(jobs, f)
        batch = f.name
    cmd = ["node", os.path.join(HERE, "shoot.mjs"), "--batch", batch]
    if not a.base:
        cmd += ["--serve", root]
    r = subprocess.run(cmd, capture_output=True, text=True)
    os.unlink(batch)
    got = {}
    for line in r.stdout.splitlines():
        if line.startswith("eval: "):
            v = json.loads(line[6:])
            got[v["i"]] = v
    fails = [f"missing target: {m}" for m in missing]
    for n, c in enumerate(cases):
        v = got.get(n)
        name = f'{c["w"]:>4} {c["kind"]:<6} {c["url"]}'
        if not v:
            fails.append(f"{name}: no result")
            continue
        if c["kind"] == "plain":
            ok = v["y"] == 0
        elif c["kind"] == "key":
            ok = v["top"] is not None and v["top"] < v["want"] - 30   # landed, then the keys carried it on
        else:
            t = v["top"]
            ok = t is not None and (abs(t - v["want"]) <= NEAR or (v["y"] >= v["max"] - 2 and 0 <= t < v["ih"]))
        line = f'{name}: y={v["y"]} top={v["top"]} want={v["want"]} max={v["max"]}'
        print(("ok    " if ok else "FAIL  ") + line)
        if not ok:
            fails.append(line)
    if r.returncode and not fails:
        fails.append("shoot.mjs: " + (r.stdout + r.stderr).strip()[-400:])
    if fails:
        print("test-anchors: %d failed" % len(fails))
        for x in fails:
            print("  " + x)
        return 1
    print(f"test-anchors: ok ({len(cases)} fresh loads)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
