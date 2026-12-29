#!/usr/bin/env python3
"""tools/test-lab.py: the Lab (assets/js/look.js) in a headless browser, with real CDP clicks, drags, touches and keys.

  python3 tools/test-lab.py [--root DIR]      (default: this checkout; needs node and Chrome or Brave, as shoot.mjs)

The owner, 2026-12-29: the Lab's swatches pick the ink of the site's own page pen (site.js, the pen that draws
anywhere on the page), never a pen of their own on the screens, and a click on any screenshot opens the lightbox
whatever the Lab holds.
1. Every screenshot kind opens the lightbox on a real click, with no swatch picked and with Magenta picked (the
   Lab still open): the hero's screen, a section row's screen, a figure on the guide.
2. The page pen takes the swatch's ink: Magenta picked, a mouse drag on the page's own background leaves a stroke
   whose overlay pixels are magenta, the cursor is the pen in that ink; the overlay never takes a click (pointer-events
   none, never the element under the pointer); Clear wipes the strokes. No .lk-ink canvas, no lk-pen state.
3. A reload starts over: Paper (gray), Advanced and Magenta, a stroke, then a reload: Paper Pro color e-ink, no pick,
   Advanced and the card closed, Black pressed, a new stroke in the look's own ink; nothing stored.
4. Touch at 390: Magenta picked, a swipe on the hero still turns the carousel and draws nothing; no sideways scroll.
5. A preset reaches every screen (the lightbox, Paper Light); the keyboard (Tab stays in the panel, Esc closes it,
   focus back on the tab, the ink kept).
Prints one line per test and 'test-lab: ok', exit 0; else the failures, exit 1.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
HERO = ".hero-deck a.tablet"
ROW = "section [data-deck]:not(.hero-deck) a[data-deck-link]"
FIG = "a.zoom:not([data-deck-link])"
MAGENTA = (181, 64, 142)
PICK = [".lk-tab", ".lk-adv", '[data-pen="magenta"]']
# a drag on the page's own background at the top of the page (1440 x 900: the left margin under the header)
STROKE = {"at": [40, 150], "by": [[60, 12], [120, -10]]}
STATE = r"""(async () => {
  const d = document.documentElement, L = window.OmkLook, card = document.querySelector('.lk-card');
  const own = { local: ['omk-theme', 'omk-mode'], session: ['__shoot', 'omk-sp-peek'] };
  const keys = (s) => { const o = []; for (let i = 0; i < s.length; i++) o.push(s.key(i)); return o; };
  const px = () => { const c = document.querySelector('canvas.ink-layer'); if (!c) return { n: 0 };
    const p = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0, R = 0, G = 0, B = 0;
    for (let i = 0; i < p.length; i += 4) if (p[i + 3] > 230) { n++; R += p[i]; G += p[i + 1]; B += p[i + 2]; }
    return n ? { n, rgb: [Math.round(R / n), Math.round(G / n), Math.round(B / n)] } : { n }; };
  const lb = document.querySelector('dialog.lightbox'), scr = document.querySelector('.hero-deck .screen') || document.querySelector('.tablet .screen') || document.body;
  const cv = document.querySelector('canvas.ink-layer'), sr = scr.getBoundingClientRect(), on = scr.querySelector('img.is-on') || scr;
  const under = document.elementFromPoint(sr.left + sr.width / 2, Math.min(innerHeight - 20, sr.top + sr.height / 2));
  const out = { pick: d.classList.contains('look-pick'), lkPen: d.classList.contains('lk-pen'),
    open: card ? !card.hidden : null, adv: document.querySelector('.lk-adv').getAttribute('aria-expanded'),
    pressed: [...document.querySelectorAll('.lk-presets [aria-pressed="true"]')].map((b) => b.dataset.preset),
    swatch: [...document.querySelectorAll('.lk-pens [aria-pressed="true"]')].map((b) => b.dataset.pen),
    help: (document.querySelector('.lk-penhelp') || {}).textContent || '',
    strokes: window.omkInk.strokes(), color: window.omkInk.color(), px: px(), lkInk: document.querySelectorAll('canvas.lk-ink').length,
    cursor: getComputedStyle(d).getPropertyValue('--omk-pen').includes('b5408e'), look: getComputedStyle(d).getPropertyValue('--ink').trim(),
    layerEvents: cv ? getComputedStyle(cv).pointerEvents : 'none', underIsLayer: under === cv,
    lightbox: !!(lb && lb.open), lbFilter: lb && lb.open ? getComputedStyle(lb.querySelector('.screen')).filter : '',
    heroFilter: getComputedStyle(scr).filter, heroImg: getComputedStyle(on).filter,
    slide: [...document.querySelectorAll('.hero-deck .deck-img')].findIndex((i) => i.classList.contains('is-on')),
    sw: d.scrollWidth, vw: innerWidth,
    local: keys(localStorage).filter((k) => !own.local.includes(k)), session: keys(sessionStorage).filter((k) => !own.session.includes(k)),
    cookie: document.cookie, focus: document.activeElement ? (document.activeElement.className || document.activeElement.tagName) : '' };
  if (window.__clear) { document.querySelector('.lk-clear').click(); await new Promise((r) => setTimeout(r, 120));
    out.cleared = { strokes: window.omkInk.strokes(), px: px().n }; }
  return out;
})()"""
CLEAR = "window.__clear = 1;" + STATE
# after the reload: a mouse stroke on the page's background (dispatched; site.js reads pointer events), then STATE
AFTER = r"""(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  await wait(5200);
  const t = document.elementFromPoint(40, 150), base = { bubbles: true, cancelable: true, pointerId: 7, pointerType: 'mouse', isPrimary: true };
  const ev = (k, x, y, b) => new PointerEvent(k, Object.assign({}, base, { clientX: x, clientY: y, button: k === 'pointermove' ? -1 : 0, buttons: b }));
  t.dispatchEvent(ev('pointerdown', 40, 150, 1));
  for (let i = 1; i <= 20; i++) { window.dispatchEvent(ev('pointermove', 40 + i * 6, 150 + Math.sin(i / 4) * 20, 1)); await wait(12); }
  window.dispatchEvent(ev('pointerup', 160, 150, 0));
  await wait(80);
  return """ + STATE + """;
})()"""
TRAP = r"""(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const tab = document.querySelector('.lk-tab'), out = { tag: tab.tagName, type: tab.type };
  tab.click(); await wait(100);
  const f = [...document.querySelectorAll('.lk button, .lk input')].filter((e) => !e.disabled && e.offsetParent !== null);
  out.first = document.activeElement && document.activeElement.dataset.preset;
  f[f.length - 1].focus();
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true }));
  out.wrapped = document.activeElement === f[0];
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true, cancelable: true }));
  out.back = document.activeElement === f[f.length - 1];
  document.body.focus(); document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true }));
  out.pulled = document.querySelector('.lk').contains(document.activeElement);
  document.querySelector('.lk-adv').click(); await wait(50);
  document.querySelector('[data-pen="red"]').click(); await wait(50);
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
  out.closed = document.querySelector('.lk-card').hidden;
  out.inkKept = [...document.querySelectorAll('.lk-pens [aria-pressed="true"]')].map((b) => b.dataset.pen).join() === 'red';
  out.back2tab = document.activeElement === tab;
  return out;
})()"""


def job(url="serve:/", w=1440, h=900, theme="color-light", **kw):
    j = {"url": url, "w": w, "h": h, "theme": theme, "prewait": 5200, "eval": STATE}
    j.update(kw)
    return j


def near(rgb, want, tol=34):
    return bool(rgb) and all(abs(a - b) <= tol for a, b in zip(rgb, want))


def main():
    root = os.path.abspath(sys.argv[sys.argv.index("--root") + 1]) if "--root" in sys.argv else ROOT
    tests = []
    for kind, url, sel in (("hero", "serve:/", HERO), ("row", "serve:/", ROW), ("figure", "serve:/guide.html", FIG)):
        tests.append((f"zoom-{kind}", job(url, clicks=[sel])))
        tests.append((f"zoom-{kind}-magenta", job(url, clicks=PICK + [sel])))
    tests += [
        ("ink", job(theme="color-dark", clicks=PICK, drags=[STROKE], eval=CLEAR)),
        ("ink-closed", job(clicks=PICK + [".lk-tab"], drags=[STROKE])),
        ("reload", job(clicks=[".lk-tab", '[data-preset="gray"]', ".lk-adv", '[data-pen="magenta"]'], drags=[STROKE],
                       reload=True, reloadwait=200, after=AFTER)),
        ("touch", job(w=390, h=844, mobile=True, clicks=PICK + [".lk-tab"], swipes=[{"sel": HERO, "dx": -150, "dy": 10}])),
        ("lightbox", job(clicks=[".lk-tab", '[data-preset="gray"]', ".lk-tab", HERO])),
        ("paper", job(theme="paper-light", clicks=[".lk-tab", '[data-preset="lcd"]'])),
        ("esc", job(clicks=[".lk-tab"], keys=["Escape"])),
        ("trap", job(eval=TRAP)),
    ]
    jobs = [j for _, j in tests]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(jobs, fh)
        path = fh.name
    r = subprocess.run(["node", os.path.join(HERE, "shoot.mjs"), "--serve", root, "--batch", path],
                       capture_output=True, text=True, cwd=root, timeout=340)
    os.unlink(path)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("eval: ", "after: "))]
    got, k = {}, 0
    for name, j in tests:
        if k >= len(lines):
            sys.exit(f"test-lab: no result for {name}\n{r.stdout[-3000:]}\n{r.stderr[-2000:]}")
        got[name] = json.loads(lines[k].split(": ", 1)[1]); k += 1
        if j.get("reload"):
            got[name + "-after"] = json.loads(lines[k].split(": ", 1)[1]); k += 1
    fails = []

    def check(name, cond, what):
        print(f"  {'ok  ' if cond else 'FAIL'}  {name}: {what}")
        if not cond:
            fails.append(f"{name}: {what}")

    for kind in ("hero", "row", "figure"):
        g, m = got[f"zoom-{kind}"], got[f"zoom-{kind}-magenta"]
        check(f"zoom-{kind}", g["lightbox"] and g["swatch"] == ["black"], f"click, no swatch: lightbox {g['lightbox']}, swatch {g['swatch']}")
        check(f"zoom-{kind}-magenta", m["lightbox"] and m["swatch"] == ["magenta"] and not m["lkPen"] and m["lkInk"] == 0,
              f"click, Magenta picked, Lab open: lightbox {m['lightbox']}, swatch {m['swatch']}, lk-pen {m['lkPen']}, .lk-ink {m['lkInk']}")
    g = got["ink"]
    check("ink", g["strokes"] == 1 and g["color"] == "#b5408e" and g["px"]["n"] > 80 and near(g["px"].get("rgb"), MAGENTA) and g["cursor"],
          f"Magenta, a stroke on the page (Color Dark): {g['strokes']} stroke, color {g['color']}, {g['px']}, magenta cursor {g['cursor']}")
    check("ink", g["layerEvents"] == "none" and not g["underIsLayer"], f"the overlay never takes a click: pointer-events {g['layerEvents']}, under the pointer {g['underIsLayer']}")
    check("ink", g.get("cleared", {}).get("strokes") == 0 and g.get("cleared", {}).get("px") == 0, f"Clear wipes the page pen's ink: {g.get('cleared')}")
    check("ink", "Draw anywhere" in g["help"] and "screen" not in g["help"], f"the helper line: {g['help']!r}")
    g = got["ink-closed"]
    check("ink-closed", not g["open"] and g["color"] == "#b5408e" and near(g["px"].get("rgb"), MAGENTA),
          f"Magenta, the Lab closed, a stroke: color {g['color']}, {g['px']}")
    b, a = got["reload"], got["reload-after"]
    check("reload", b["pick"] and b["pressed"] == ["gray"] and b["adv"] == "true" and b["swatch"] == ["magenta"] and b["color"] == "#b5408e",
          f"before: {b['pressed']}, Advanced {b['adv']}, swatch {b['swatch']}, stroke {b['color']}")
    check("reload", not a["pick"] and a["pressed"] == ["paperpro"] and a["adv"] == "false" and a["open"] is False and a["swatch"] == ["black"]
          and a["strokes"] == 1 and a["color"] == a["look"] and not a["cursor"]
          and a["heroFilter"].startswith("saturate(0.55) contrast(0.92) brightness(1.02) sepia(0.08)"),
          f"after: {a['pressed']}, pick {a['pick']}, Advanced {a['adv']}, open {a['open']}, swatch {a['swatch']}, new stroke {a['color']} (look ink {a['look']})")
    check("reload", not b["local"] and not b["session"] and not b["cookie"] and not a["local"] and not a["session"] and not a["cookie"],
          f"nothing stored: localStorage {b['local']} {a['local']}, sessionStorage {b['session']} {a['session']}, cookie {b['cookie']!r}")
    g = got["touch"]
    check("touch", g["slide"] == 1 and g["strokes"] == 0 and not g["lightbox"] and g["sw"] == g["vw"] and g["swatch"] == ["magenta"],
          f"390, Magenta, swipe on the hero: slide {g['slide']}, {g['strokes']} strokes, lightbox {g['lightbox']}, scrollWidth {g['sw']}/{g['vw']}")
    check("wide", got["zoom-hero"]["sw"] == got["zoom-hero"]["vw"], f"1440: scrollWidth {got['zoom-hero']['sw']}/{got['zoom-hero']['vw']}")
    g = got["lightbox"]
    check("lightbox", g["lightbox"] and "saturate(0)" in g["lbFilter"] and "url(" in g["lbFilter"],
          f"Paper (gray) in the lightbox: {g['lbFilter'][:80]}")
    g = got["paper"]
    check("paper", g["pick"] and g["heroImg"] == "none" and g["heroFilter"] == "none", f"LCD Screen in Paper Light: img {g['heroImg']}, screen {g['heroFilter']}")
    g = got["esc"]
    check("esc", g["open"] is False and "lk-tab" in g["focus"], f"Esc: open {g['open']}, focus {g['focus']}")
    g = got["trap"]
    check("trap", g["tag"] == "BUTTON" and g["type"] == "button" and g["first"] == "paperpro" and g["wrapped"] and g["back"] and g["pulled"]
          and g["closed"] and g["inkKept"] and g["back2tab"], f"{g}")
    if "page errors" in r.stdout:
        fails.append("page errors: " + [ln for ln in r.stdout.splitlines() if "page errors" in ln][0])
        print("  FAIL  " + fails[-1])
    print("test-lab: " + ("ok" if not fails else f"{len(fails)} failures"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
