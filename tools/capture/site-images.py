#!/usr/bin/env python3
"""Turn the tablet captures into the site's pictures: resized only, never retouched.

    python3 tools/capture/site-images.py RAW_DIR

RAW_DIR holds NAME.png grim captures (2160 x 1620, the whole screen; 1620 x 2160 upright) and times.txt (name, UTC time, build), as
tools/capture-site-shots.sh writes them. For every capture this writes assets/img/NAME-720.png and NAME-1440.png
(and NAME-2160.png for the hero's slides; palette PNGs; color scenes keep more colors so wallpapers do not band) and records it in assets/img/CAPTURES.json.
A capture that is not the whole screen is refused: the site never shows crops. Needs Pillow.
"""
import json
import os
import sys

from PIL import Image

WEB = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(WEB, "assets", "img")
WIDTHS = (720, 1440)
# The hero carousel's slides (DECKS["HERO"] in tools/build.py) also get NAME-2160.png, the capture at its own
# size (only reduced to a palette), which the hero's srcset offers to 2x displays.
FULL = 2160
FULL_RES = ("about-kanagawa", "hero-kanagawa-desktop", "desktop", "app-grid", "omarchy-menu", "bar-localsend", "bar-wifi", "bar-battery",
            "theme-kanagawa-color", "xournalpp", "sync-library")
# DOOM runs on the panel's fastest refresh, which draws every frame in black and white (the product's
# docs/guide/apps.md, DOOM): its picture is kept in grays, as the panel shows the game, in both looks.
MONO = ("doom",)
COLORFUL = ("theme-", "rel-", "fastfetch", "about", "xournalpp", "desktop", "btop", "terminals", "tiling", "neovim", "app-grid",
            "omarchy-menu", "settings", "keys", "bar-", "update", "radio", "omaview", "cliamp", "wiremix", "bluetui",
            "impala", "tmux", "books", "speedtest")


def main():
    raw = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    times = {}
    tpath = os.path.join(raw, "times.txt")
    if os.path.exists(tpath):
        for line in open(tpath):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 3:
                times[parts[0]] = {"captured": parts[1], "build": parts[2]}
    index_path = os.path.join(OUT, "CAPTURES.json")
    index = json.load(open(index_path)) if os.path.exists(index_path) else {}
    done = []
    for f in sorted(os.listdir(raw)):
        if not f.endswith(".png"):
            continue
        name = f[:-4]
        im = Image.open(os.path.join(raw, f)).convert("RGB")
        w, h = im.size
        # The tablet upright (releases.html's portrait keyboard): 1620 x 2160, made 540 x 720 and 1080 x 1440, so its
        # files are named by the long side like the landscape ones.
        portrait = h > w
        if portrait:
            if abs(h * 3 - w * 4) > 8 or h < 2000:
                print(f"refused {f}: {w}x{h} is not the whole 1620x2160 screen")
                continue
        elif abs(w * 3 - h * 4) > 8 or w < 2000:
            print(f"refused {f}: {w}x{h} is not the whole 2160x1620 screen")
            continue
        if not portrait and h != w * 3 // 4:      # grim sometimes returns 2160x1619: pad the last row with the page's white
            canvas = Image.new("RGB", (w, w * 3 // 4), "white")
            canvas.paste(im, (0, 0))
            im = canvas
        if portrait and h > w * 4 // 3:      # an upright grab can come back one row taller (1620 x 2161): drop it
            im = im.crop((0, 0, w, w * 4 // 3))
        elif portrait and w != h * 3 // 4:
            canvas = Image.new("RGB", (h * 3 // 4, h), "white")
            canvas.paste(im, (0, 0))
            im = canvas
        # Paper: the panel draws the theme in grays (the color level off); grim keeps the compositor's colors
        if name in MONO or name.endswith("-paper"):
            im = im.convert("L").convert("RGB")
        colors = 192 if name.startswith(COLORFUL) else 64
        for tw in WIDTHS + ((FULL,) if name in FULL_RES else ()):
            size = (tw * 3 // 4, tw) if portrait else (tw, tw * 3 // 4)
            small = im if size == im.size else im.resize(size, Image.LANCZOS)
            small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
                os.path.join(OUT, f"{name}-{tw}.png"), optimize=True)
        index[name] = dict(times.get(name, {}), size=f"{w}x{h}")
        done.append(name)
    with open(index_path, "w") as fh:
        json.dump(dict(sorted(index.items())), fh, indent=1)
        fh.write("\n")
    print(f"site images: {len(done)} written to assets/img ({', '.join(done)})")


if __name__ == "__main__":
    main()
