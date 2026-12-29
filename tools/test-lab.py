#!/usr/bin/env python3
"""tools/test-lab.py: the Lab (assets/js/look.js) in a headless browser, with real CDP clicks, drags, touches and keys.

  python3 tools/test-lab.py [--root DIR]      (default: this checkout; needs node and Chrome or Brave, as shoot.mjs)

1. A reload starts over: Paper (gray), Advanced and a red stroke on the hero's screen, then a reload: Paper Pro color
   e-ink chosen, no pick drawn over the look, Advanced and the card closed, no pen, no ink; and nothing was stored
   (only the site's own look keys in localStorage, nothing new in sessionStorage, no cookie).
2. The pen draws: a mouse drag in black and a stylus drag in blue on the hero's screen leave ink on its canvas, the
   lightbox stays shut and the carousel stays on its slide; a touch swipe with the pen on draws instead of turning
   the carousel; with the pen put down again (the same color), a click on the screen opens the lightbox as before.
3. A preset reaches every screen: Paper (gray) picked, then the lightbox: its screen is gray too; in Paper Light a
   pick replaces the look's own gray.
4. The keyboard: the tab is a button, Tab stays in the open panel (both ends wrap), Esc closes it and puts the pen
   down, focus goes back to the tab.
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
STATE = r"""(() => {
  const d = document.documentElement, L = window.OmkLook, card = document.querySelector('.lk-card');
  const own = { local: ['omk-theme', 'omk-mode'], session: ['__shoot', 'omk-sp-peek'] };
  const keys = (s) => { const o = []; for (let i = 0; i < s.length; i++) o.push(s.key(i)); return o; };
  const ink = [...document.querySelectorAll('canvas.lk-ink')].map((c) => {
    const g = c.getContext('2d'), px = g.getImageData(0, 0, c.width, c.height).data; let n = 0;
    for (let i = 3; i < px.length; i += 4) if (px[i] > 0) n++;
    return n;
  });
  const lb = document.querySelector('dialog.lightbox');
  const scr = document.querySelector('.hero-deck .screen');
  return { pick: d.classList.contains('look-pick'), pen: d.classList.contains('lk-pen'), penState: L.state.pen,
    open: card ? !card.hidden : null, adv: document.querySelector('.lk-adv').getAttribute('aria-expanded'),
    pressed: [...document.querySelectorAll('.lk-presets [aria-pressed="true"]')].map((b) => b.dataset.preset),
    strokes: L.strokes(), ink, lightbox: !!(lb && lb.open),
    lbFilter: lb && lb.open ? getComputedStyle(lb.querySelector('.screen')).filter : '',
    heroFilter: getComputedStyle(scr).filter, heroImg: getComputedStyle(scr.querySelector('img.is-on')).filter,
    slide: [...document.querySelectorAll('.hero-deck .deck-img')].findIndex((i) => i.classList.contains('is-on')),
    scrollX: scrollX, sw: d.scrollWidth, vw: innerWidth,
    local: keys(localStorage).filter((k) => !own.local.includes(k)), session: keys(sessionStorage).filter((k) => !own.session.includes(k)),
    cookie: document.cookie, focus: document.activeElement ? (document.activeElement.className || document.activeElement.tagName) : '' };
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
  window.OmkLook.pen('red');
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
  out.closed = document.querySelector('.lk-card').hidden;
  out.penOff = !document.documentElement.classList.contains('lk-pen');
  out.back2tab = document.activeElement === tab;
  return out;
})()"""


def main():
    root = os.path.abspath(sys.argv[sys.argv.index("--root") + 1]) if "--root" in sys.argv else ROOT
    tests = [
        ("reload", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200,
                    "clicks": [".lk-tab", '[data-preset="gray"]', ".lk-adv", '[data-pen="red"]'],
                    "drags": [{"sel": HERO, "by": [[60, 10], [140, -30]]}], "eval": STATE, "reload": True, "after": STATE}),
        ("pen", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-dark", "prewait": 5200,
                 "clicks": [".lk-tab", ".lk-adv", '[data-pen="black"]'],
                 "drags": [{"sel": HERO, "by": [[-120, 20], [-40, 60]]}], "eval": STATE}),
        ("stylus", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200,
                    "clicks": [".lk-tab", ".lk-adv", '[data-pen="blue"]'],
                    "drags": [{"sel": HERO, "type": "pen", "force": 0.8, "by": [[90, 40], [180, 0]]}], "eval": STATE}),
        ("touch", {"url": "serve:/", "w": 390, "h": 844, "mobile": True, "theme": "color-light", "prewait": 5200,
                   "clicks": [".lk-tab", ".lk-adv", '[data-pen="green"]'], "swipes": [{"sel": HERO, "dx": -150, "dy": 10}],
                   "eval": STATE}),
        ("pen-off", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200,
                     "clicks": [".lk-tab", ".lk-adv", '[data-pen="black"]', '[data-pen="black"]', HERO], "eval": STATE}),
        ("no-lab", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200, "clicks": [HERO], "eval": STATE}),
        ("lightbox", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200,
                      "clicks": [".lk-tab", '[data-preset="gray"]', ".lk-tab", HERO], "eval": STATE}),
        ("paper", {"url": "serve:/", "w": 1440, "h": 900, "theme": "paper-light", "prewait": 5200,
                   "clicks": [".lk-tab", '[data-preset="lcd"]'], "eval": STATE}),
        ("esc", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "prewait": 5200,
                 "clicks": [".lk-tab"], "keys": ["Escape"], "eval": STATE}),
        ("trap", {"url": "serve:/", "w": 1440, "h": 900, "theme": "color-light", "eval": TRAP}),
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
            sys.exit(f"test-lab: no result for {name}\n{r.stdout}\n{r.stderr}")
        got[name] = json.loads(lines[k].split(": ", 1)[1]); k += 1
        if j.get("reload"):
            got[name + "-after"] = json.loads(lines[k].split(": ", 1)[1]); k += 1
    fails = []

    def check(name, cond, what):
        print(f"  {'ok  ' if cond else 'FAIL'}  {name}: {what}")
        if not cond:
            fails.append(f"{name}: {what}")

    b, a = got["reload"], got["reload-after"]
    check("reload", b["pick"] and b["pressed"] == ["gray"] and b["adv"] == "true" and b["pen"] and b["strokes"] == 1 and max(b["ink"] or [0]) > 50,
          f"before: gray {b['pressed']}, Advanced {b['adv']}, pen {b['penState']}, {b['strokes']} stroke, {b['ink']} ink pixels, filter {b['heroFilter'][:40]}")
    check("reload", not a["pick"] and a["pressed"] == ["paperpro"] and a["adv"] == "false" and a["open"] is False and not a["pen"]
          and a["strokes"] == 0 and not a["ink"] and a["heroFilter"].startswith("saturate(0.55) contrast(0.92) brightness(1.02) sepia(0.08)"),
          f"after: {a['pressed']}, pick {a['pick']}, Advanced {a['adv']}, open {a['open']}, pen {a['pen']}, {a['strokes']} strokes, filter {a['heroFilter'][:60]}")
    check("reload", not b["local"] and not b["session"] and not b["cookie"] and not a["local"] and not a["session"] and not a["cookie"],
          f"nothing stored: localStorage {b['local']} {a['local']}, sessionStorage {b['session']} {a['session']}, cookie {b['cookie']!r}")
    for name, color in (("pen", "black"), ("stylus", "blue")):
        g = got[name]
        check(name, g["strokes"] == 1 and max(g["ink"] or [0]) > 50 and not g["lightbox"] and g["slide"] == 0,
              f"{color}: {g['strokes']} stroke, {g['ink']} ink pixels, lightbox {g['lightbox']}, slide {g['slide']}")
    g = got["touch"]
    check("touch", g["strokes"] == 1 and max(g["ink"] or [0]) > 20 and g["slide"] == 0 and g["sw"] == g["vw"],
          f"swipe with the pen: {g['strokes']} stroke, {g['ink']} ink pixels, slide {g['slide']}, scrollWidth {g['sw']}/{g['vw']}")
    g = got["pen-off"]
    check("pen-off", not g["pen"] and g["lightbox"] and g["strokes"] == 0, f"pen down again, click: lightbox {g['lightbox']}")
    g = got["no-lab"]
    check("no-lab", g["lightbox"] and not g["pick"], f"click without the Lab: lightbox {g['lightbox']}")
    g = got["lightbox"]
    check("lightbox", g["lightbox"] and "saturate(0)" in g["lbFilter"] and "url(" in g["lbFilter"],
          f"Paper (gray) in the lightbox: {g['lbFilter'][:80]}")
    g = got["paper"]
    check("paper", g["pick"] and g["heroImg"] == "none" and g["heroFilter"] == "none", f"LCD Screen in Paper Light: img {g['heroImg']}, screen {g['heroFilter']}")
    g = got["esc"]
    check("esc", g["open"] is False and "lk-tab" in g["focus"], f"Esc: open {g['open']}, focus {g['focus']}")
    g = got["trap"]
    check("trap", g["tag"] == "BUTTON" and g["type"] == "button" and g["first"] == "paperpro" and g["wrapped"] and g["back"] and g["pulled"]
          and g["closed"] and g["penOff"] and g["back2tab"], f"{g}")
    if "page errors" in r.stdout:
        fails.append("page errors: " + [ln for ln in r.stdout.splitlines() if "page errors" in ln][0])
        print("  FAIL  " + fails[-1])
    print("test-lab: " + ("ok" if not fails else f"{len(fails)} failures"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
