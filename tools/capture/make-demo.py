#!/usr/bin/env python3
"""Make the demo content the site's screenshots show, so no capture ever shows a real library or real files.

    python3 tools/capture/make-demo.py OUT_DIR

Writes OUT_DIR/demo/ (pushed to the tablet as /tmp/omk-site/demo by tools/capture-site-shots.sh):
  reMarkable/      a sample reMarkable library (Notes, Books, Work, Sketches, Travel) as the sync app mirrors it:
                   notebooks drawn to PDF, a PDF and an EPUB; neutral sample names only
  rmsync/          the sync app's demo state (XDG_STATE_HOME) listing that library, and a demo pairing file
                   (XDG_CONFIG_HOME) holding the word "demo" instead of a token; nothing in it reaches the cloud
  Documents/       a home-like folder for yazi: Books, Drafts, Notes, Pictures, two Markdown files
  books/pride-and-prejudice.epub   chapter 1 of Jane Austen's novel (public domain) for KOReader
  markup/          a PDF page of Thoreau's Walden (public domain) and a Xournal++ file that marks it up
  write/           Markdown for Omawrite and Neovim
  palette.sh       the colored terminal text in the theme shots
  music/           four short tones (WAV, made here) for cliamp and the sound scenes, named for what they are
  photos/          one public-domain photograph as HEIC for omaview: Grand Prismatic Spring, Yellowstone, by Jim Peaco
                   of the U.S. National Park Service (a work of the U.S. government, public domain), converted from
                   the JPEG on Wikimedia Commons (File:Grand_prismatic_spring.jpg) with macOS sips; kept in
                   tools/capture/demo/

Needs Pillow. Everything is generated here; no file comes from the tablet or the owner's library.
"""
import gzip
import hashlib
import shutil
import struct
import wave
import json
import math
import os
import random
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else ".", "demo")
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
SERIF_B = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
rnd = random.Random(7)


def mk(*p):
    path = os.path.join(OUT, *p)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


# ------------------------------------------------------------------ notebook pages drawn like the pen
def scribble_line(d, x0, y, width, ink=0, h=9):
    """A line of handwriting-like loops: words of joined loops with gaps, the way a pen line looks at a glance."""
    x = x0
    while x < x0 + width - 40:
        wl = rnd.randint(40, 150)
        pts = []
        t = 0.0
        while t < wl:
            pts.append((x + t, y + math.sin(t / 5.5) * h * rnd.uniform(0.6, 1.0) - abs(math.sin(t / 17)) * h * 0.6))
            t += 2.2
        d.line(pts, fill=ink, width=3, joint="curve")
        x += wl + rnd.randint(14, 30)


def notebook_page(title_words, kind="lines"):
    W, H = 1404, 1872
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    for y in range(220, H - 120, 78):
        d.line([(110, y), (W - 110, y)], fill=225, width=2)
    d.text((120, 120), title_words, font=font(SERIF_B, 64), fill=0)
    d.line([(120, 200), (120 + 34 * len(title_words), 205)], fill=0, width=5)
    if kind == "lines":
        for y in range(290, 1250, 78):
            scribble_line(d, 130, y, W - 300 if y % 3 else W - 520)
        d.ellipse([900, 1330, 1240, 1640], outline=0, width=5)
        d.line([(160, 1480), (760, 1480)], fill=0, width=4)
        d.line([(160, 1560), (640, 1560)], fill=0, width=4)
    elif kind == "sketch":
        d.rectangle([220, 420, 1180, 1250], outline=0, width=6)
        d.polygon([(220, 420), (700, 200 + 120), (1180, 420)], outline=0)
        d.line([(220, 420), (700, 320), (1180, 420)], fill=0, width=6)
        for cx, cy in ((420, 1500), (980, 1500)):
            d.ellipse([cx - 150, cy - 150, cx + 150, cy + 150], outline=0, width=6)
        d.line([(420, 1500), (700, 1250), (980, 1500)], fill=0, width=6)
        for y in range(470, 1200, 60):
            d.line([(260, y), (260 + rnd.randint(120, 600), y + rnd.randint(-4, 4))], fill=120, width=3)
    elif kind == "list":
        for i, y in enumerate(range(300, 1500, 100)):
            d.rectangle([140, y - 26, 180, y + 14], outline=0, width=4)
            if i % 3 == 0:
                d.line([(146, y - 6), (160, y + 8), (186, y - 34)], fill=0, width=5)
            scribble_line(d, 220, y - 6, rnd.randint(380, 900))
    return im.convert("RGB")


def text_page(title, paras, size=(1240, 1754)):
    W, H = size
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.text((130, 140), title, font=font(SERIF_B, 46), fill="black")
    f = font(SERIF, 30)
    y = 240
    lines = []
    for p in paras:
        words, cur = p.split(), ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) > W - 260:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
        lines.append("")
    pos = []
    for ln in lines:
        if ln:
            d.text((130, y), ln, font=f, fill="black")
            pos.append((y, d.textlength(ln, font=f)))
        y += 46
    return im, pos


def save_pdf(im, path, dpi=150):
    im.save(path, "PDF", resolution=dpi)


# ------------------------------------------------------------------ texts (public domain)
WALDEN = [
    "When I wrote the following pages, or rather the bulk of them, I lived alone, in the woods, a mile from any "
    "neighbor, in a house which I had built myself, on the shore of Walden Pond, in Concord, Massachusetts, and "
    "earned my living by the labor of my hands only. I lived there two years and two months. At present I am a "
    "sojourner in civilized life again.",
    "I should not obtrude my affairs so much on the notice of my readers if very particular inquiries had not been "
    "made by my townsmen concerning my mode of life, which some would call impertinent, though they do not appear "
    "to me at all impertinent, but, considering the circumstances, very natural and pertinent.",
    "Some have asked what I got to eat; if I did not feel lonesome; if I was not afraid; and the like. Others have "
    "been curious to learn what portion of my income I devoted to charitable purposes; and some, who have large "
    "families, how many poor children I maintained.",
    "I went to the woods because I wished to live deliberately, to front only the essential facts of life, and see "
    "if I could not learn what it had to teach, and not, when I came to die, discover that I had not lived.",
]

AUSTEN = [
    "It is a truth universally acknowledged, that a single man in possession of a good fortune, must be in want of "
    "a wife.",
    "However little known the feelings or views of such a man may be on his first entering a neighbourhood, this "
    "truth is so well fixed in the minds of the surrounding families, that he is considered the rightful property "
    "of some one or other of their daughters.",
    "\u201cMy dear Mr. Bennet,\u201d said his lady to him one day, \u201chave you heard that Netherfield Park is let at "
    "last?\u201d",
    "Mr. Bennet replied that he had not.",
    "\u201cBut it is,\u201d returned she; \u201cfor Mrs. Long has just been here, and she told me all about it.\u201d",
    "Mr. Bennet made no answer.",
    "\u201cDo you not want to know who has taken it?\u201d cried his wife impatiently.",
    "\u201cYou want to tell me, and I have no objection to hearing it.\u201d",
    "This was invitation enough.",
    "\u201cWhy, my dear, you must know, Mrs. Long says that Netherfield is taken by a young man of large fortune from "
    "the north of England; that he came down on Monday in a chaise and four to see the place, and was so much "
    "delighted with it, that he agreed with Mr. Morris immediately; that he is to take possession before "
    "Michaelmas, and some of his servants are to be in the house by the end of next week.\u201d",
    "\u201cWhat is his name?\u201d",
    "\u201cBingley.\u201d",
    "\u201cIs he married or single?\u201d",
    "\u201cOh! Single, my dear, to be sure! A single man of large fortune; four or five thousand a year. What a fine "
    "thing for our girls!\u201d",
]


def epub(path, title, author, chapter, paras):
    body = "".join(f"<p>{p}</p>" for p in paras)
    files = {
        "META-INF/container.xml": '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:'
                                  'xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/'
                                  'oebps-package+xml"/></rootfiles></container>',
        "OEBPS/content.opf": f'<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
                             f'unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">'
                             f'omk-demo-{hashlib.sha1(title.encode()).hexdigest()[:8]}</dc:identifier><dc:title>{title}</dc:title>'
                             f'<dc:creator>{author}</dc:creator><dc:language>en</dc:language><meta property="dcterms:modified">'
                             f'2026-12-25T00:00:00Z</meta></metadata><manifest><item id="nav" href="nav.xhtml" media-type="'
                             f'application/xhtml+xml" properties="nav"/><item id="c1" href="c1.xhtml" media-type="application/'
                             f'xhtml+xml"/></manifest><spine><itemref idref="c1"/></spine></package>',
        "OEBPS/nav.xhtml": f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://'
                           f'www.idpf.org/2007/ops"><head><title>{title}</title></head><body><nav epub:type="toc"><ol><li><a '
                           f'href="c1.xhtml">{chapter}</a></li></ol></nav></body></html>',
        "OEBPS/c1.xhtml": f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>'
                          f'{chapter}</title></head><body><h2>{chapter}</h2>{body}</body></html>',
    }
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for k, v in files.items():
            z.writestr(k, v, compress_type=zipfile.ZIP_DEFLATED)


# ------------------------------------------------------------------ the sample reMarkable library
LIBRARY = [
    ("Notes/Meeting notes", "notebook", ("Meeting notes", "lines")),
    ("Notes/Ideas", "notebook", ("Ideas", "lines")),
    ("Notes/Reading list", "notebook", ("Reading list", "list")),
    ("Books/Pride and Prejudice", "epub", None),
    ("Books/Walden", "pdf", None),
    ("Work/Weekly plan", "notebook", ("Weekly plan", "list")),
    ("Work/Project outline", "notebook", ("Project outline", "lines")),
    ("Sketches/Cabin", "notebook", ("Cabin", "sketch")),
    ("Sketches/Bike", "notebook", ("Bike", "sketch")),
    ("Travel/Lisbon", "notebook", ("Lisbon", "lines")),
    ("Travel/Packing list", "notebook", ("Packing list", "list")),
    ("Quick sheets", "notebook", ("Quick sheets", "lines")),
]


def library():
    lib = os.path.join(OUT, "reMarkable")
    docs = {}
    walden_pdf = None
    for i, (path, kind, nb) in enumerate(LIBRARY):
        rel = path + (".pdf" if kind in ("notebook", "pdf") else ".epub")
        out = mk("reMarkable", rel)
        if kind == "notebook":
            save_pdf(notebook_page(*nb), out)
        elif kind == "pdf":
            im, _ = text_page("Walden", WALDEN)
            save_pdf(im, out)
            walden_pdf = out
        else:
            epub(out, "Pride and Prejudice", "Jane Austen", "Chapter 1", AUSTEN)
        digest = hashlib.sha256(open(out, "rb").read()).hexdigest()
        did = "0000%04d-0000-4000-8000-%012d" % (i, i)
        docs[did] = {"key": "1:1798200000000", "rel": rel, "path": "/" + path, "type": kind, "files": {rel: digest}}
    st = {"version": 1, "host": "", "last_sync": 1798218000, "last_attempt": 1798218000, "docs": docs}
    with open(mk("rmsync", "state", "omarkable", "rmsync", "state.json"), "w") as f:
        json.dump(st, f, indent=1)
    # The demo "pairing": the word demo, never a token. The sync app only reads it to know it is paired; the demo
    # window never syncs (the capture closes it before any key is pressed).
    with open(mk("rmsync", "config", "omarkable", "rmsync", "rmapi.conf"), "w") as f:
        f.write("devicetoken: demo\nusertoken: demo\n")
    os.makedirs(os.path.join(OUT, "rmsync", "unpaired", "omarkable", "rmsync"), exist_ok=True)
    return walden_pdf


# ------------------------------------------------------------------ Xournal++ markup on a PDF page
def markup():
    W, H = 1240, 1754            # 150 dpi A4
    im, pos = text_page("Walden", WALDEN)
    pdf = mk("markup", "walden.pdf")
    save_pdf(im, pdf)
    s = 72 / 150                 # page pixels -> PDF points
    strokes = []

    def pts(seq):
        return " ".join(f"{x * s:.2f} {y * s:.2f}" for x, y in seq)

    # highlight two lines of the last paragraph, underline a phrase, a bracket and a star in the margin
    hl = [p for p in pos][-4:-2]
    for (y, w) in hl:
        strokes.append(('highlighter', '#f5d34680', 16, [(128, y + 20), (128 + w, y + 20)]))
    y0, w0 = pos[0]
    strokes.append(('pen', '#1d4ed8ff', 1.6, [(130 + i * 6, y0 + 40 + math.sin(i / 2) * 2) for i in range(0, int(w0 / 6))]))
    yb = pos[5][0]
    strokes.append(('pen', '#b91c1cff', 1.8, [(100, yb), (84, yb + 8), (84, yb + 120), (100, yb + 128)]))
    cx, cy = 70, pos[-3][0] + 18
    star = []
    for k in range(11):
        r = 22 if k % 2 == 0 else 9
        a = -math.pi / 2 + k * math.pi / 5
        star.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    strokes.append(('pen', '#b91c1cff', 1.6, star))
    # a handwritten-looking note at the bottom margin
    ny = pos[-1][0] + 120
    note = []
    t = 0
    while t < 520:
        note.append((150 + t, ny + math.sin(t / 6) * 9 - abs(math.sin(t / 19)) * 6))
        t += 2
    strokes.append(('pen', '#1d4ed8ff', 1.4, note))
    strokes.append(('pen', '#1d4ed8ff', 1.4, [(150, ny + 34), (560, ny + 30)]))
    xml = ['<?xml version="1.0" standalone="no"?>', '<xournal creator="omarkable demo" fileversion="4">',
           '<title>Xournal++ document</title>',
           f'<page width="{W * s:.2f}" height="{H * s:.2f}">',
           '<background type="pdf" domain="absolute" filename="/tmp/omk-site/demo/markup/walden.pdf" pageno="1"/>',
           '<layer>']
    for tool, color, width, seq in strokes:
        xml.append(f'<stroke tool="{tool}" color="{color}" width="{width}">{pts(seq)}</stroke>')
    xml += ['</layer>', '</page>', '</xournal>']
    with gzip.open(mk("markup", "walden.xopp"), "wb") as f:
        f.write("\n".join(xml).encode())


# ------------------------------------------------------------------ Markdown, yazi's folder, the palette
DRAFT = """# Notes from the train

A quiet hour between stations, the tablet on my knees and the folio keyboard out.

## Today

- Finish the outline for chapter two
- Sketch the garden plan in Xournal++
- Send the photos to the tablet with LocalSend

## Later

- Try the Nord theme with color on
- Learn three new Neovim motions
- Tidy the reading list
"""

IDEAS = """# Ideas

## Reading

- Walden, the chapter on economy
- A field guide to birds, for the spring walks

## Writing

- A short piece on slow mornings
- Letters to send before the new year

## Tablet

- [x] Pick a theme
- [x] Set a PIN
- [ ] Pair the reMarkable cloud
- [ ] Learn Super+K by heart
"""

PALETTE = r"""#!/bin/sh
# The colored terminal text in the theme screenshots: the theme's palette and a small diff.
printf '\n'
printf '  \033[1mregular\033[0m  \033[30mblack\033[0m \033[31mred\033[0m \033[32mgreen\033[0m \033[33myellow\033[0m \033[34mblue\033[0m \033[35mmagenta\033[0m \033[36mcyan\033[0m\n'
printf '  \033[1mbright\033[0m   \033[90mblack\033[0m \033[91mred\033[0m \033[92mgreen\033[0m \033[93myellow\033[0m \033[94mblue\033[0m \033[95mmagenta\033[0m \033[96mcyan\033[0m\n\n'
printf '  \033[1m$ git diff notes.md\033[0m\n'
printf '  \033[36m@@ -1,3 +1,3 @@\033[0m\n'
printf '  \033[31m- Try the Nord theme\033[0m\n'
printf '  \033[32m+ Try the Nord theme with color on\033[0m\n'
"""


def files():
    for rel, text in (("write/notes-from-the-train.md", DRAFT), ("write/ideas.md", IDEAS),
                      ("Documents/draft.md", DRAFT), ("Documents/todo.md", IDEAS)):
        with open(mk(*rel.split("/")), "w") as f:
            f.write(text)
    for d in ("Books", "Drafts", "Notes", "Pictures"):
        os.makedirs(os.path.join(OUT, "Documents", d), exist_ok=True)
    epub(mk("books", "pride-and-prejudice.epub"), "Pride and Prejudice", "Jane Austen", "Chapter 1", AUSTEN)
    epub(mk("Documents", "Books", "Pride and Prejudice.epub"), "Pride and Prejudice", "Jane Austen", "Chapter 1", AUSTEN)
    save_pdf(text_page("Walden", WALDEN)[0], mk("Documents", "Books", "Walden.pdf"))
    for n in ("Ideas.md", "Reading list.md", "Weekly plan.md"):
        with open(mk("Documents", "Notes", n), "w") as f:
            f.write(IDEAS)
    with open(mk("Documents", "Drafts", "Slow mornings.md"), "w") as f:
        f.write(DRAFT)
    p = mk("palette.sh")
    with open(p, "w") as f:
        f.write(PALETTE)
    os.chmod(p, 0o755)


# ------------------------------------------------------------------ tones and a photograph
TONES = [  # file name (cliamp shows it as the title), the notes in Hz, seconds
    ("Sine at 440 Hz", [440.0], 30),
    ("C major chord", [261.63, 329.63, 392.0], 24),
    ("Fifths in A", [220.0, 330.0], 24),
    ("Low hum at 110 Hz", [110.0], 24),
]


def music():
    rate = 22050
    for name, notes, secs in TONES:
        with wave.open(mk("music", name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            frames = bytearray()
            n = rate * secs
            for i in range(n):
                t = i / rate
                env = min(1.0, t / 0.5, (secs - t) / 0.5)          # half a second in and out
                v = sum(math.sin(2 * math.pi * f * t) for f in notes) / len(notes)
                frames += struct.pack("<h", int(v * env * 0.25 * 32767))
            w.writeframes(bytes(frames))


def photos():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo")
    shutil.copy(os.path.join(here, "grand-prismatic-spring.heic"), mk("photos", "grand-prismatic-spring.heic"))


if __name__ == "__main__":
    music()
    photos()
    library()
    markup()
    files()
    n = sum(len(fs) for _, _, fs in os.walk(OUT))
    print(f"demo: {n} files in {OUT}")
