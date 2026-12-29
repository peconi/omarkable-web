#!/usr/bin/env python3
"""tools/capture/check-bar.py: is the status bar in each capture the reference bar? (owner rule: the same bar in
every picture, the same items in the same order, the same hour on the clock, the same battery percent)

    python3 tools/capture/check-bar.py REFERENCE.png SHOT.png [SHOT...] [--hour GOLDEN.png] [--json OUT]

REFERENCE is a whole-screen grim of a fresh install's desktop (its bar items in the order a fresh install shows
them). For each SHOT the bar strip (the top 80 rows of
2160 x 1620) is cut into items: columns with ink (pixels far from the strip's most common color), runs closer than
a few pixels merged. Every reference item must be found at the same place (within TOL px) and no extra item may
appear; a missing, extra or moved item fails the shot. With --hour, the clock's hour digits are compared with the
same digits in GOLDEN (a capture whose clock was looked at by eye), so a different hour fails too.
A picture with no bar at all (a full-screen game) is reported as "no bar", not as a pass.
Prints one line per shot (OK / FAIL and why) and exits 1 when any shot fails. Needs Pillow.
"""
import json
import sys

from PIL import Image

TOP, BOTTOM = 8, 64    # the glyph rows at 2160 x 1620, above the line that marks an open item (it joins the battery's two parts)
GAP = 12                # ink runs closer than this are one item (the app grid's squares, the battery's text and bolt)
TOL = 16                # an item may sit this far from the reference's
MIN_W = 5               # narrower runs are noise (dither, a wallpaper's speck)


def items(path):
    im = Image.open(path).convert("RGB")
    w = im.width
    strip = im.crop((0, TOP, w, BOTTOM))
    colors = strip.getcolors(w * (BOTTOM - TOP))
    bg = max(colors)[1]
    px = strip.load()
    cols = []
    for x in range(w):
        ink = 0
        for y in range(strip.height):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 150:
                ink += 1
        cols.append(ink)
    runs, start, last = [], None, -100
    for x, c in enumerate(cols):
        if c:
            if start is None:
                start = x
            elif x - last > GAP:
                runs.append((start, last))
                start = x
            last = x
    if start is not None:
        runs.append((start, last))
    runs = [r for r in runs if r[1] - r[0] + 1 >= MIN_W]
    # the clock is one item: its digits split into runs that change with the minutes ("14:11" against "14:58");
    # near the middle, runs closer than 32 px are joined (the weather icon beside it is about 47 px away)
    lo, hi = w * 0.40, w * 0.54
    joined = []
    for r in runs:
        mid = (r[0] + r[1]) / 2
        if joined and lo <= mid <= hi and lo <= (joined[-1][0] + joined[-1][1]) / 2 <= hi and r[0] - joined[-1][1] <= 32:
            joined[-1] = (joined[-1][0], r[1])
        else:
            joined.append(r)
    return joined, im, bg


def clock_box(runs, w):
    """the clock: the item nearest the middle of the bar"""
    mid = w / 2
    return min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - mid)) if runs else None


def hour_mask(im, bg, box):
    a, b = box
    cut = a + int((b - a + 1) * 0.4)     # HH:mm in a monospace face: the hour is the first two of five cells
    crop = im.crop((a, TOP, cut, BOTTOM))
    px = crop.load()
    return [[1 if sum(abs(px[x, y][i] - bg[i]) for i in range(3)) > 150 else 0 for x in range(crop.width)]
            for y in range(crop.height)]


def item_mask(im, bg, box):
    crop = im.crop((box[0], TOP, box[1] + 1, BOTTOM))
    px = crop.load()
    return [[1 if sum(abs(px[x, y][i] - bg[i]) for i in range(3)) > 150 else 0 for x in range(crop.width)]
            for y in range(crop.height)]


def same_mask(m1, m2):
    h = min(len(m1), len(m2))
    w = min(len(m1[0]), len(m2[0])) if h else 0
    if not h or abs(len(m1[0]) - len(m2[0])) > 4:
        return False
    diff = sum(m1[y][x] != m2[y][x] for y in range(h) for x in range(w))
    ink = max(1, sum(map(sum, m1)))
    return diff / ink < 0.25


def main():
    args = sys.argv[1:]
    golden = out = None
    if "--hour" in args:
        i = args.index("--hour"); golden = args[i + 1]; del args[i:i + 2]
    if "--json" in args:
        i = args.index("--json"); out = args[i + 1]; del args[i:i + 2]
    ref, shots = args[0], args[1:]
    rruns, rim, rbg = items(ref)
    gmask = None
    if golden:
        gruns, gim, gbg = items(golden)
        gmask = hour_mask(gim, gbg, clock_box(gruns, gim.width))
    bad = 0
    report = {}
    for s in shots:
        runs, im, bg = items(s)
        w = im.width
        why = []
        if len(runs) < len(rruns) // 2:
            print(f"NO BAR  {s}: {len(runs)} items (the reference has {len(rruns)})")
            report[s] = "no bar"
            continue
        centers = [(a + b) / 2 for a, b in runs]
        used = set()
        for a, b in rruns:
            c = (a + b) / 2
            j = min(range(len(centers)), key=lambda k: abs(centers[k] - c))
            if abs(centers[j] - c) > TOL:
                why.append(f"missing item at x={int(c)}")
            else:
                used.add(j)
                # the same item drawn the same width: catches 99% against 100% on the battery, a longer label
                sa, sb = runs[j]
                if not (w * 0.40 <= c <= w * 0.54) and abs((sb - sa) - (b - a)) > 12:
                    why.append(f"item at x={int(c)} is {sb - sa + 1} px wide, the reference's {b - a + 1}")
        extra = [runs[k] for k in range(len(runs)) if k not in used]
        for a, b in extra:
            why.append(f"extra item at x={a}-{b}")
        if gmask is not None and not why:
            box = clock_box(runs, im.width)
            if not same_mask(gmask, hour_mask(im, bg, box)):
                why.append("the clock's hour differs")
        if not why and len(runs) == len(rruns):
            # the battery's percent (the fourth item from the right): 98% has the width of 99%, so compare the digits
            if not same_mask(item_mask(rim, rbg, rruns[-4]), item_mask(im, bg, runs[-4])):
                why.append("the battery's percent differs")
        if why:
            bad += 1
            print(f"FAIL    {s}: " + "; ".join(why))
        else:
            print(f"OK      {s}")
        report[s] = "; ".join(why) or "ok"
    if out:
        json.dump(report, open(out, "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
