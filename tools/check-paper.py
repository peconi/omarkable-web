#!/usr/bin/env python3
"""Does each of the four looks draw the pages as it should?

    python3 tools/check-paper.py [--root DIR]

The site has four looks: Color or Paper, each light or dark (localStorage omk-theme and omk-mode; T walks
Color Light, Color Dark, Paper Light, Paper Dark). This opens every built page (index, install, guide, modes) in
headless Chrome through tools/shoot.mjs, once in each look, and checks:

- tablet pictures: every <img> from assets/img/ except the sponsor logos (the first slide of each carousel, the
  slides not shown yet (data-src), the figures on the pages and the lightbox's picture, opened on the first
  zoomable screenshot). In Paper each one is drawn in grayscale (or is a Paper capture itself, NAME-paper); in
  Color none is. No look adds any other filter (no invert in the dark looks), and every one keeps its multiply blend;
- the drawn tablets: their ink, bezel and panel are the light look's in every look (#000, #e6e5e1, #f3f2ee);
- the screenshot look (the owner's Lab pick, 2026-12-29): in Color Light and Color Dark every tablet screen (the
  lightbox's too) carries the Paper Pro color e-ink filter and the paper grain (an inline SVG noise at 0.06,
  multiplied); in Paper no screen carries a filter or a grain;
- the page: white in the light looks, near-black (not pure black) in the dark ones;
- the credits: each look shows exactly one app badge and one workplace logo in the footer and in the Project by
  card (the other look's file is display: none): the light looks the WHITE badge on an opaque white fill and the
  logo with its black tagline, the dark looks the BLACK badge on an opaque black fill and the logo with its white
  tagline; the badge unfiltered in Color and only grayscale in Paper, the logo unfiltered in Color, ink in Paper
  Light and light ink in Paper Dark (never black on the dark page); his round avatar (card and footer) in color in
  Color and grayscale in Paper;
- contrast: every visible piece of text outside the tablets meets WCAG AA against its background (4.5:1, 3:1 for
  large text), in every look;
- the hero's pixel field (home page): two canvases that take no clicks and are hidden from screen readers, gray
  only in Paper, colored in Color;
- the pen: where a mouse is the pointer, the page shows the pen cursor, links the hand and screenshots zoom-in; a
  stroke drawn on a plain spot (synthetic pointer events) lands on one fixed canvas that takes no clicks and adds no
  filter, blend or background, in the look's own ink (black on the light looks, #e4e4e0 on the dark ones);
- behavior (home page): with nothing saved the page follows the system (light, then dark), T walks the four looks
  in order and the sun and moon buttons switch light and dark.

- every picture on every page loads in every look (each carousel's waiting slides included, lazy ones at once):
  a missing file, a broken srcset candidate or a failed request fails the check;
Prints each page's counts and every failure, and exits 1 if anything fails. --root serves another checkout
(default: this one).
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PAGES = ["index.html", "install.html", "guide.html", "modes.html", "commands.html", "releases.html"]
LOOKS = ["color-light", "color-dark", "paper-light", "paper-dark"]

PROBE = r"""(async () => {
  /* The hero's pixel field fades in over its first 1.4 s (site.js: each square waits up to 1100 ms, then fades in
     320 ms). Read mid-fade, its squares have an alpha of 1 to 3 of 255, which the canvas reads back as gray
     (255,255,255 at 1, 128,128,128 at 2), so the probe waits for the settled field: site.js runs before
     DOMContentLoaded, so 1.6 s after it the last square is in. Read too early, Color Dark failed 'the pixel field is
     gray in Color' in 2 of 3 runs while every pixel was green 1.6 s later (2026-12-28). */
  const nav = performance.getEntriesByType('navigation')[0];
  const settle = (nav && nav.domContentLoadedEventEnd ? nav.domContentLoadedEventEnd : performance.now()) + 1600;
  if (document.querySelector('canvas.px-field') && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    while (performance.now() < settle) await new Promise((r) => setTimeout(r, 50));
  }
  const name = (i) => (i.getAttribute('src') || i.getAttribute('data-src') || '').split('/').pop();
  const where = (i) => { const s = i.closest('section[id], footer, dialog'); return s ? (s.id || s.tagName.toLowerCase()) : '?'; };
  const cs = (e) => getComputedStyle(e);
  const imgs = [...document.querySelectorAll('img')]
    .filter((i) => /assets\/img\//.test((i.getAttribute('src') || '') + (i.getAttribute('data-src') || '')))
    .filter((i) => !/sponsors\//.test(i.getAttribute('src') || '') && !/-avatar-/.test(i.getAttribute('src') || ''))
    .map((i) => [name(i), where(i), cs(i).filter, cs(i).mixBlendMode]);
  const z = document.querySelector('a.zoom');
  const box = document.querySelector('.lightbox');
  if (z && box) {
    z.click();
    const b = box.querySelector('.lb-tablet img');
    if (b) imgs.push([name(b), 'lightbox', cs(b).filter, cs(b).mixBlendMode]);
    if (box.open) box.close();
  }
  const tablets = [...document.querySelectorAll('.tablet')].map((t) => {
    const s = t.querySelector('.screen');
    return [cs(t).borderTopColor, cs(t).backgroundColor, s ? cs(s).backgroundColor : ''];
  });
  const screens = [...document.querySelectorAll('.tablet .screen')].map((s) => {
    const a = getComputedStyle(s, '::after');
    return [cs(s).filter, a.content, a.opacity, a.mixBlendMode,
      /feTurbulence/.test(a.backgroundImage) && !/assets\/lab/.test(a.backgroundImage) ? 'grain' : a.backgroundImage.slice(0, 60),
      s.closest('.lb-tablet') ? 'lightbox' : 'page'];
  });
  const sponsors = [...document.querySelectorAll('img.sp-1pa, img.sp-cp')].filter((i) => i.getClientRects().length)
    .map((i) => [i.className, cs(i).filter, cs(i).backgroundColor, name(i)]);
  const avatars = [...document.querySelectorAll('img.sp-avatar, img.cr-avatar')].map((i) =>
    [cs(i).filter, cs(i).borderRadius,
     /* the alt text is his name as the card writes it, without the handle in brackets */
     i.alt === document.querySelector('.sp-name').textContent.replace(/ \(.*\)$/, '') ? i.alt : '']);

  /* contrast: text nodes' colors against the composited background behind them */
  const rgba = (c) => {
    let m = c.match(/^rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    m = c.match(/^color\(srgb ([^)]+)\)/);
    if (m) { const p = m[1].split(/[\s\/]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
    return null;
  };
  const over = (top, under) => { const a = top[3]; return [0, 1, 2].map((k) => top[k] * a + under[k] * (1 - a)).concat(1); };
  const bgOf = (el) => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const c = rgba(cs(e).backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 0.999) break; }
    }
    let out = [255, 255, 255, 1];
    for (let k = layers.length - 1; k >= 0; k--) out = over(layers[k], out);
    return out;
  };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const seen = new Set(), bad = [];
  let n = 0, min = 99;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    if (!t.nodeValue.trim()) continue;
    const el = t.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    if (el.closest('.tablet, svg, [aria-hidden="true"], .sr-only, .skip, script, style, noscript')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || !el.getClientRects().length) continue;
    const s = cs(el);
    if (s.visibility !== 'visible' || el.closest('[hidden]')) continue;
    let hidden = false;
    for (let e = el; e; e = e.parentElement) { if (cs(e).opacity === '0' || cs(e).visibility === 'hidden') { hidden = true; break; } }
    if (hidden) continue;
    const fg0 = rgba(s.color); if (!fg0) continue;
    const bg = bgOf(el), fg = over(fg0, bg);
    const k = ratio(fg, bg), px = parseFloat(s.fontSize), large = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700);
    n++; min = Math.min(min, k);
    if (k < (large ? 3 : 4.5)) bad.push(`${el.tagName.toLowerCase()}${el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''} "${t.nodeValue.trim().slice(0, 30)}" ${k.toFixed(2)}:1`);
  }
  const d = document.documentElement;

  /* the hero's pixel field (home page): canvases that take no clicks, gray only in Paper, colored in Color */
  const field = [...document.querySelectorAll('canvas.px-field')].map((c) => {
    let n = 0, colored = 0;
    if (!c.hidden) {
      const px = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      for (let i = 3; i < px.length; i += 4) {
        if (!px[i]) continue;
        n++;
        if (Math.max(px[i - 3], px[i - 2], px[i - 1]) - Math.min(px[i - 3], px[i - 2], px[i - 1]) > 2) colored++;
      }
    }
    return { pe: cs(c).pointerEvents, pos: cs(c).position, hidden: c.getAttribute('aria-hidden'), n, colored };
  });
  /* the pen: the cursor where a mouse is the pointer, and a stroke drawn on a plain part of the page (synthetic
     pointer events) lands on a fixed canvas that takes no clicks and adds no filter, in the look's own ink */
  const pen = { on: d.classList.contains('ink'), body: cs(document.body).cursor.slice(0, 24),
                link: cs(document.querySelector('a[href]')).cursor,
                zoom: document.querySelector('a.zoom') ? cs(document.querySelector('a.zoom')).cursor : 'zoom-in' };
  if (window.omkInk) {
    let at = null;
    for (let y = 120; y < innerHeight - 20 && !at; y += 23) {
      for (const x of [innerWidth - 24, 24, innerWidth / 2]) {
        const el = document.elementFromPoint(x, y);
        if (el && omkInk.at(el, x, y) === 'ink') { at = [el, x, y]; break; }
      }
    }
    if (at) {
      const [el, x, y] = at, ev = (type, dx) => el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true,
        pointerId: 7, pointerType: 'mouse', isPrimary: true, button: 0, buttons: type === 'pointerup' ? 0 : 1, clientX: x - dx, clientY: y }));
      ev('pointerdown', 0); for (let k = 4; k <= 40; k += 4) ev('pointermove', k); ev('pointerup', 40);
      const L = document.querySelector('canvas.ink-layer');
      pen.layer = L ? [cs(L).position, cs(L).pointerEvents, cs(L).filter, cs(L).mixBlendMode, cs(L).backgroundColor, cs(L).opacity] : null;
      pen.strokes = omkInk.strokes(); pen.color = omkInk.color();
    }
  }
  /* the Lab (assets/js/look.js) at its defaults: a closed tab that is a button, Paper Pro color e-ink chosen, no pick
     drawn over the look, Advanced closed, no pen, no ink canvas; the hand-written features only on the hero's slide 2 */
  const lt = document.querySelector('.lk-tab'), lc = document.querySelector('.lk-card');
  const feats = document.querySelector('.hero-feats');
  const lab = { tab: lt ? lt.tagName + ' ' + lt.getAttribute('aria-expanded') + ' ' + lt.textContent : '',
    card: lc ? lc.hidden : null, pressed: [...document.querySelectorAll('.lk-presets [aria-pressed="true"]')].map((b) => b.dataset.preset),
    adv: (document.querySelector('.lk-adv') || {}).getAttribute ? document.querySelector('.lk-adv').getAttribute('aria-expanded') : '',
    cls: ['look-pick', 'look-plain', 'look-nograin', 'lk-pen'].filter((c) => d.classList.contains(c)),
    vars: ['--lk-sat', '--lk-grain', '--lk-cursor'].filter((v) => d.style.getPropertyValue(v)),
    inks: document.querySelectorAll('canvas.lk-ink').length,
    feats: feats ? [cs(feats).opacity, feats.previousElementSibling && feats.previousElementSibling.classList.contains('is-on'),
                    feats.closest('.hero-deck') ? 'hero' : 'elsewhere', document.querySelectorAll('.hero-feats-list li').length] : null };
  /* every picture loads: each carousel's waiting slides get their files the way site.js gives them (data-src and
     data-srcset), lazy pictures load at once, then any picture that ends with no pixels (a missing file, a broken
     srcset candidate, an error) is listed. Read last, so the checks above see the page as a visitor first does. */
  document.querySelectorAll('img[data-src]').forEach((im) => {
    im.setAttribute('srcset', im.getAttribute('data-srcset') || '');
    im.setAttribute('src', im.getAttribute('data-src'));
  });
  const pics = [...document.querySelectorAll('img')].filter((im) => im.getAttribute('src') || im.getAttribute('srcset'));
  pics.forEach((im) => { im.loading = 'eager'; });
  const picsBy = performance.now() + 8000;
  while (pics.some((im) => !im.complete) && performance.now() < picsBy) await new Promise((r) => setTimeout(r, 100));
  /* a picture that gave up its file meanwhile (the lightbox's, once closed) is not counted */
  const broken = pics.filter((im) => (im.getAttribute('src') || im.getAttribute('srcset')) && (!im.complete || !im.naturalWidth))
    .map((im) => (im.currentSrc || im.getAttribute('src') || im.getAttribute('srcset')).split('/').pop() || im.outerHTML.slice(0, 160));
  return { theme: d.dataset.theme, mode: d.dataset.mode, page: cs(d).backgroundColor, imgs, tablets, screens, sponsors, avatars,
           text: { n, min: +min.toFixed(2), bad: bad.slice(0, 12), nbad: bad.length }, field, pen, lab,
           pictures: pics.length, broken };
})()"""

# Behavior on the home page: the system's preference with nothing saved, T's order, the sun and moon buttons.
BEHAVIOR = r"""(async () => {
  const d = document.documentElement, wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const look = () => d.dataset.theme + '-' + d.dataset.mode;
  const out = { start: look(), cycle: [] };
  for (let i = 0; i < 4; i++) {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 't', bubbles: true }));
    await wait(500);
    out.cycle.push(look());
  }
  document.querySelector('[data-shade="dark"]').click(); await wait(500); out.moon = look();
  document.querySelector('[data-look="paper"]').click(); await wait(500); out.paper = look();
  document.querySelector('[data-shade="light"]').click(); await wait(500); out.sun = look();
  out.saved = [localStorage.getItem('omk-theme'), localStorage.getItem('omk-mode')];
  out.order = [...document.querySelectorAll('.look [data-look]')].map((b) => b.dataset.look);
  return out;
})()"""

TABLET = ["rgb(0, 0, 0)", "rgb(230, 229, 225)", "rgb(243, 242, 238)"]
# the owner's pick (2026-12-29, the Lab's Paper Pro color e-ink): the Color looks' screen filter and grain; Paper has neither
EINK = "saturate(0.55) contrast(0.92) brightness(1.02) sepia(0.08) hue-rotate(0deg)"
SCREEN_COLOR = [EINK, '""', "0.06", "multiply", "grain"]


def main():
    root = ROOT
    if "--root" in sys.argv:
        root = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
    jobs = [{"url": f"serve:/{p}", "theme": t, "w": 1280, "h": 800, "wait": 100, "eval": PROBE}
            for p in PAGES for t in LOOKS]
    extra = [({"url": "serve:/index.html", "w": 1280, "h": 800, "wait": 100, "scheme": s, "eval": BEHAVIOR}, s)
             for s in ("light", "dark")]
    jobs += [j for j, _ in extra]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(jobs, fh)
        jobs_path = fh.name
    r = subprocess.run(["node", os.path.join(HERE, "shoot.mjs"), "--serve", root, "--batch", jobs_path],
                       capture_output=True, text=True, cwd=root)
    os.unlink(jobs_path)
    results = [json.loads(line[len("eval: "):]) for line in r.stdout.splitlines() if line.startswith("eval: ")]
    if len(results) != len(jobs):
        sys.exit(f"check-paper: expected {len(jobs)} probes, got {len(results)}\n{r.stdout}\n{r.stderr}")
    bad = 0
    for job, res in zip(jobs, results):
        if "eval" in job and job["eval"] is BEHAVIOR:
            continue
        page, look = job["url"][len("serve:/"):], job["theme"]
        if "error" in res:
            bad += 1
            print(f"{page:13} {look:11}: the probe failed: {res['error'][:300]}")
            continue
        paper, dark = look.startswith("paper"), look.endswith("dark")
        fails = []
        if f"{res['theme']}-{res['mode']}" != look:
            fails.append(f"opened as {res['theme']}-{res['mode']}")
        for name, where, flt, blend in res["imgs"]:
            gray = "grayscale(1)" in flt
            if paper and not gray and "-paper-" not in name:
                fails.append(f"{name} ({where}) in color")
            if not paper and gray:
                fails.append(f"{name} ({where}) in gray")
            if flt not in ("none", "grayscale(1)"):
                fails.append(f"{name} ({where}) filtered: {flt}")
            if where != "lightbox" and blend != "multiply":
                fails.append(f"{name} ({where}) blend {blend}")
        for flt, content, op, blend, img, where in res["screens"]:
            got = [flt, content, op, blend, img]
            if not paper and got != SCREEN_COLOR:
                fails.append(f"a tablet screen ({where}) is not the Color e-ink look: {got}")
            if paper and (flt != "none" or content != "none"):
                fails.append(f"a tablet screen ({where}) is filtered in Paper: {flt}, grain {content} {op}")
        if page == "index.html" and not any(w == "lightbox" for *_, w in res["screens"]):
            fails.append("the lightbox's screen was not checked")
        for t in res["tablets"]:
            if t != TABLET:
                fails.append(f"a drawn tablet is not the light look's: {t}")
        want_page = "rgb(19, 19, 19)" if dark else "rgb(255, 255, 255)"
        if res["page"] != want_page:
            fails.append(f"page background {res['page']}, want {want_page}")
        kinds = [cls for cls, *_ in res["sponsors"]]
        if sum("sp-1pa" in c for c in kinds) != 2 or sum("sp-cp" in c for c in kinds) != 2:
            fails.append(f"want one app badge and one workplace logo in the footer and the card, shown: {kinds}")
        for cls, flt, bg, src in res["sponsors"]:
            if "sp-1pa" in cls:
                want_src, want_bg = ("-black-", "rgb(0, 0, 0)") if dark else ("-white-", "rgb(255, 255, 255)")
                if want_src not in src:
                    fails.append(f"the app badge shows {src}, want the {want_src.strip('-')} badge")
                if bg != want_bg:
                    fails.append(f"the app badge's fill is {bg}, want opaque {want_bg}")
                if flt != ("grayscale(1)" if paper else "none"):
                    fails.append(f"the app badge is filtered {flt}")
            else:
                want_src = "tagline-white" if dark else "tagline-black"
                want_flt = ("brightness(0) invert(0.89)" if dark else "brightness(0)") if paper else "none"
                if want_src not in src:
                    fails.append(f"the workplace logo shows {src}, want {want_src}")
                if flt != want_flt:
                    fails.append(f"the workplace logo is filtered {flt}, want {want_flt}")
        if len(res["avatars"]) != 2:
            fails.append(f"want his avatar in the card and the footer, found {len(res['avatars'])}")
        for flt, radius, alt in res["avatars"]:
            if flt != ("grayscale(1)" if paper else "none") or radius != "50%" or not alt:
                fails.append(f"his avatar: filter {flt}, radius {radius}, alt {alt!r}")
        if page == "index.html" and len(res["field"]) != 2:
            fails.append(f"want the hero's two pixel-field canvases, found {len(res['field'])}")
        for f in res["field"]:
            if f["pe"] != "none" or f["pos"] != "absolute" or f["hidden"] != "true":
                fails.append(f"a pixel-field canvas takes clicks or shows itself to screen readers: {f}")
            if paper and f["colored"]:
                fails.append(f"the pixel field has {f['colored']} colored pixels in Paper")
            if not paper and f["n"] and not f["colored"]:
                fails.append("the pixel field is gray in Color")
        pen = res["pen"]
        if pen["on"]:
            if "url(" not in pen["body"] or pen["link"] != "pointer" or pen["zoom"] != "zoom-in":
                fails.append(f"cursor: page {pen['body']!r}, link {pen['link']}, screenshot {pen['zoom']}")
        if "layer" not in pen:
            fails.append("no plain spot on the page took ink")
        else:
            if pen["layer"] != ["fixed", "none", "none", "normal", "rgba(0, 0, 0, 0)", "1"] or pen["strokes"] != 1:
                fails.append(f"the ink layer: {pen['layer']}, {pen['strokes']} strokes")
            want_ink = "#e4e4e0" if dark else "#000"
            if pen["color"] != want_ink:
                fails.append(f"the ink is {pen['color']}, want the look's ink {want_ink}")
        lab = res["lab"]
        if lab["tab"] != "BUTTON false Lab" or lab["card"] is not True:
            fails.append(f"the Lab tab is not a closed button labelled Lab: {lab['tab']!r}, card hidden {lab['card']}")
        if lab["pressed"] != ["paperpro"] or lab["adv"] != "false":
            fails.append(f"the Lab does not start at Paper Pro color e-ink with Advanced closed: {lab['pressed']}, {lab['adv']}")
        if lab["cls"] or lab["vars"] or lab["inks"]:
            fails.append(f"the Lab draws over the look before any pick: {lab['cls']} {lab['vars']} {lab['inks']} ink canvases")
        if page == "index.html":
            if not lab["feats"] or lab["feats"][1] or lab["feats"][0] != "0" or lab["feats"][2] != "hero" or lab["feats"][3] != 16:
                fails.append(f"the hero's hand-written features show off their slide or lack their list: {lab['feats']}")
        elif lab["feats"]:
            fails.append("hand-written features outside the home page's hero")
        if res["text"]["nbad"]:
            fails.append(f"{res['text']['nbad']} text pieces below WCAG AA: " + "; ".join(res["text"]["bad"]))
        for name in res["broken"]:
            fails.append(f"a picture does not load: {name}")
        bad += len(fails)
        print(f"{page:13} {look:11}: {res['pictures']} pictures load, {len(res['imgs'])} tablet pictures, {len(res['tablets'])} tablets ({len(res['screens'])} screens), "
              f"{res['text']['n']} texts (lowest {res['text']['min']}:1), {len(fails)} failures"
              + "".join(f"\n    {f}" for f in fails))
    order = ["color-dark", "paper-light", "paper-dark", "color-light"]
    for (job, scheme), res in zip(extra, results[-len(extra):]):
        fails = []
        if res["start"] != f"color-{scheme}":
            fails.append(f"nothing saved, system {scheme}: opened as {res['start']}")
        if scheme == "light" and res["cycle"] != order:
            fails.append(f"T walked {res['cycle']}, want {order}")
        if (res["moon"], res["paper"], res["sun"]) != ("color-dark", "paper-dark", "paper-light"):
            fails.append(f"moon, Paper, sun gave {res['moon']}, {res['paper']}, {res['sun']}")
        if res["saved"] != ["paper", "light"]:
            fails.append(f"saved {res['saved']}")
        if res["order"] != ["color", "paper"]:
            fails.append(f"the switch reads {res['order']}, want Color first")
        bad += len(fails)
        print(f"behavior (system {scheme:5}): start {res['start']}, T {' > '.join(res['cycle'])}, {len(fails)} failures"
              + "".join(f"\n    {f}" for f in fails))
    print("check-paper: " + ("all four looks draw every page as they should" if not bad else f"{bad} failures"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
