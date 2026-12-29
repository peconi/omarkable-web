#!/usr/bin/env node
/* tools/test-lab-webkit.mjs: the Lab (assets/js/look.js) in real WebKit (Playwright, headless), as an iPhone 15
 * (390 x 844, touch, DPR 3), an iPad Pro 11 (834 x 1194, touch) and desktop Safari (1440 x 900). tools/test-lab.py
 * runs the same behaviours in Chrome; this is the Safari half.
 *
 *   OMK_PLAYWRIGHT=<folder holding node_modules/playwright> node tools/test-lab-webkit.mjs [--root DIR] [--shots DIR] [--only ID]
 *   (one-time: npm i playwright && npx playwright install webkit, in that folder)
 *
 * Per device: the tab shows and opens the card; each preset sets the screen's filter, and the screenshot of the
 * screen is neither blank nor black (LCD most colorful, Paper Pro between, Paper (gray) gray and posterized by the
 * SVG feComponentTransfer filter); Advanced opens, a slider changes the filter, the grain overlay shows, E-ink with
 * Levels 4 leaves at most a handful of tones; the swatches pick the ink of the site's own page pen (site.js; the owner,
 * 2026-12-29: no pen of the Lab's own on the screens): Magenta picked, a stroke on the page's background (a real mouse
 * drag on desktop, a stylus drag on touch) is magenta in the overlay's pixels, the cursor takes the ink, touch-action
 * is untouched, no .lk-ink canvas; a real click or tap on the hero, a section row and a figure (the guide) opens the
 * lightbox with no swatch and with Magenta, right after a stroke too; Esc closes the card and keeps the ink; a touch
 * swipe turns the carousel, Esc and the close button close the lightbox, the wheel scrolls; Clear wipes the page
 * pen's strokes; the Lab tab opens right after Esc closes the lightbox and 0.2 s after a scroll (macOS's overlay
 * scrollbar over the tab), the page staying put; slide 2's hand-written labels paint pixels; no sideways scroll; a
 * reload starts over (Black, a new stroke in the look's own ink) with nothing in localStorage, sessionStorage or cookies.
 * Touch and stylus drags are dispatched PointerEvents (Playwright has no touch drag), so they prove look.js's
 * handling in WebKit, not iOS Safari's own gesture recognisers; touch-action is checked by its computed value.
 * Prints one line per check, 'test-lab-webkit: ok' and exit 0; else the failures and exit 1.
 */
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import net from 'node:net';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const HERE = path.dirname(new URL(import.meta.url).pathname);
const ROOT = path.resolve(opt('--root', path.join(HERE, '..')));
const SHOTS = opt('--shots', '');
const ONLY = opt('--only', '');
const pwDir = process.env.OMK_PLAYWRIGHT;
const require = createRequire(pwDir ? path.join(path.resolve(pwDir), 'package.json') : import.meta.url);
let pw;
try { pw = require('playwright'); } catch (e) {
  console.error('test-lab-webkit: needs playwright (npm i playwright && npx playwright install webkit); set OMK_PLAYWRIGHT to that folder');
  process.exit(2);
}
const watchdog = setTimeout(() => { console.error('test-lab-webkit: watchdog (300 s)'); process.exit(3); }, 300000);
const log = (s) => process.stderr.write(s + '\n');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const DEVICES = [
  { id: 'iphone15', viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, userAgent: pw.devices['iPhone 15'].userAgent },
  { id: 'ipadpro11', viewport: { width: 834, height: 1194 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: pw.devices['iPad Pro 11'].userAgent },
  { id: 'desktop1440', viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, isMobile: false, hasTouch: false },
].filter((d) => !ONLY || d.id === ONLY);

const INIT = `if(!sessionStorage.getItem('__shoot')){sessionStorage.setItem('__shoot','1');try{localStorage.clear();localStorage.setItem('omk-theme','color');localStorage.setItem('omk-mode','light');}catch(e){}}
window.__ev=[];['pointerdown','touchstart','click'].forEach(function(t){document.addEventListener(t,function(e){if(window.__ev.length<40)window.__ev.push(t+':'+(e.pointerType||'')+':'+(e.isTrusted?'T':'s'));},{capture:true,passive:true});});`;

const STATE = `(() => {
  const d = document.documentElement, L = window.OmkLook, card = document.querySelector('.lk-card');
  const own = { local: ['omk-theme', 'omk-mode'], session: ['__shoot', 'omk-sp-peek'] };
  const keys = (s) => { const o = []; for (let i = 0; i < s.length; i++) o.push(s.key(i)); return o; };
  const ink = [...document.querySelectorAll('canvas.lk-ink')].map((c) => { const px = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < px.length; i += 4) if (px[i] > 0) n++; return n; });
  const lb = document.querySelector('dialog.lightbox'), scr = document.querySelector('.hero-deck .screen'), aft = getComputedStyle(scr, '::after');
  const cr = card.getBoundingClientRect(), sr = scr.getBoundingClientRect(), f = document.getElementById('omk-eink');
  return { pick: d.classList.contains('look-pick'), pen: d.classList.contains('lk-pen'), open: !card.hidden, cardH: Math.round(cr.height), cardTop: Math.round(cr.top),
    scrTop: Math.round(sr.top), scrBottom: Math.round(sr.bottom),
    adv: document.querySelector('.lk-adv').getAttribute('aria-expanded'), more: !document.querySelector('.lk-more').hidden && document.querySelector('.lk-more').getBoundingClientRect().height > 0,
    pressed: [...document.querySelectorAll('.lk-presets [aria-pressed="true"]')].map((b) => b.dataset.preset),
    strokes: L.strokes(), inkSum: ink.reduce((a, b) => a + b, 0), canvases: ink.length, lightbox: !!(lb && lb.open),
    swatch: [...document.querySelectorAll('.lk-pens [aria-pressed="true"]')].map((b) => b.dataset.pen), color: window.omkInk.color(),
    help: (document.querySelector('.lk-penhelp') || {}).textContent || '', look: getComputedStyle(d).getPropertyValue('--ink').trim(),
    cursor: getComputedStyle(d).getPropertyValue('--omk-pen').includes('b5408e'), px: (() => { const c = document.querySelector('canvas.ink-layer'); if (!c) return { n: 0 };
      const p = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0, R = 0, G = 0, B = 0;
      for (let i = 0; i < p.length; i += 4) if (p[i + 3] > 230) { n++; R += p[i]; G += p[i + 1]; B += p[i + 2]; }
      return n ? { n, rgb: [Math.round(R / n), Math.round(G / n), Math.round(B / n)] } : { n }; })(),
    filter: getComputedStyle(scr).filter, after: { content: aft.content, opacity: aft.opacity, blend: aft.mixBlendMode, bg: aft.backgroundImage.slice(0, 30) },
    touchAction: getComputedStyle(scr).touchAction, eink: f ? f.querySelector('[type="discrete"]').getAttribute('tableValues').split(' ').length : 0,
    slide: [...document.querySelectorAll('.hero-deck .deck-img')].findIndex((i) => i.classList.contains('is-on')),
    scrollX, scrollY, sw: d.scrollWidth, vw: innerWidth,
    local: keys(localStorage).filter((k) => !own.local.includes(k)), session: keys(sessionStorage).filter((k) => !own.session.includes(k)), cookie: document.cookie };
})()`;
const WIDE = `(() => { const d = document.documentElement; window.scrollTo(200, scrollY); const sx = scrollX; window.scrollTo(0, scrollY);
  return { sw: d.scrollWidth, vw: innerWidth, sx, wide: [...document.querySelectorAll('body *')].filter((e) => { const r = e.getBoundingClientRect(); return r.right > d.clientWidth + 1 && r.width > 0; }).slice(0, 5).map((e) => e.tagName.toLowerCase() + '.' + String(e.className).split(' ').join('.') + ' r=' + Math.round(e.getBoundingClientRect().right)) }; })()`;
/* a pointer drag as WebKit would deliver it: down on the element under (x, y), moves, up (no click: a drag is no tap) */
const DRAG = `(async ({ x, y, pts, type, pressure, id }) => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const t = document.elementFromPoint(x, y); if (!t) return { err: 'no target' };
  const base = { bubbles: true, cancelable: true, composed: true, pointerId: id, pointerType: type, isPrimary: true, width: type === 'touch' ? 20 : 1, height: type === 'touch' ? 20 : 1 };
  const ev = (k, cx, cy, b, p) => new PointerEvent(k, Object.assign({}, base, { clientX: cx, clientY: cy, button: k === 'pointermove' ? -1 : 0, buttons: b, pressure: p }));
  const sy = scrollY, sx = scrollX, res = { target: t.tagName.toLowerCase() + '.' + String(t.className).split(' ')[0] };
  res.downPrevented = !t.dispatchEvent(ev('pointerdown', x, y, 1, pressure));
  let cx = x, cy = y;
  for (const [dx, dy] of pts) { for (let s = 1; s <= 10; s++) { t.dispatchEvent(ev('pointermove', cx + dx * s / 10, cy + dy * s / 10, 1, pressure)); await wait(10); } cx += dx; cy += dy; }
  t.dispatchEvent(ev('pointerup', cx, cy, 0, 0));
  await wait(60); res.dy = scrollY - sy; res.dx = scrollX - sx; return res;
})`;
/* finger touches (touchstart + touchmove) on the screen and on the page's text: were they held back (defaultPrevented)? */
const TOUCH = `(({ x, y }) => {
  const one = (el, cx, cy) => { const out = [];
    for (const k of ['touchstart', 'touchmove']) {
      let e; try { const t = new Touch({ identifier: 41, target: el, clientX: cx, clientY: cy, touchType: 'direct' }); e = new TouchEvent(k, { bubbles: true, cancelable: true, composed: true, touches: [t], targetTouches: [t], changedTouches: [t] }); }
      catch (err) { e = new TouchEvent(k, { bubbles: true, cancelable: true, composed: true }); }
      out.push(!el.dispatchEvent(e));
    }
    const end = new TouchEvent('touchend', { bubbles: true, cancelable: true }); el.dispatchEvent(end); return out; };
  const p = document.querySelector('main p, p'), r = p.getBoundingClientRect();
  return { screen: one(document.elementFromPoint(x, y), x, y), outside: one(p, r.left + 5, r.top + 5), touchCtor: typeof Touch === 'function' };
})`;
/* a spot on the page's own background where the page pen draws (site.js omkInk.at), scrolling down until one shows */
const PLAIN = `(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const ok = (x, y) => { const e = document.elementFromPoint(x, y); return e && !e.closest('.lk') && window.omkInk.at(e, x, y) === 'ink'; };
  for (let k = 0; k < 10; k++) {
    window.scrollTo({ top: k * 450, behavior: 'instant' }); await wait(150);
    for (let y = 90; y < innerHeight - 60; y += 20) for (let x = 12; x < innerWidth - 130; x += 20) {
      let good = true;
      for (let i = 0; i <= 10 && good; i++) good = ok(x + i * 10, y + Math.sin(i / 2) * 14);
      if (good) return { x, y, sy: scrollY };
    }
  }
  return null;
})()`;
const near = (rgb, want, tol = 34) => !!rgb && rgb.every((v, i) => Math.abs(v - want[i]) <= tol);
const STATS = `(async ({ a, b }) => {
  const load = async (s) => { const im = new Image(); im.src = 'data:image/png;base64,' + s; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0); return g.getImageData(0, 0, c.width, c.height); };
  const A = await load(a), B = b ? await load(b) : null, W = A.width, H = A.height;
  const near = (v) => { const m = v % 17; return m <= 2 || m >= 15; };
  let n = 0, sum = 0, sum2 = 0, chroma = 0, q = 0, diff = 0, mad = 0, dark = 0; const reds = new Set();
  for (let y = Math.round(H * 0.06); y < H * 0.94; y += 2) for (let x = Math.round(W * 0.06); x < W * 0.94; x += 2) {
    const i = (y * W + x) * 4, r = A.data[i], g = A.data[i + 1], bl = A.data[i + 2], L = 0.2126 * r + 0.7152 * g + 0.0722 * bl;
    n++; sum += L; sum2 += L * L; chroma += Math.max(r, g, bl) - Math.min(r, g, bl); if (near(r) && near(g) && near(bl)) q++; reds.add(r); if (L < 20) dark++;
    if (B && B.width === W) { const m = Math.max(Math.abs(r - B.data[i]), Math.abs(g - B.data[i + 1]), Math.abs(bl - B.data[i + 2])); mad += m; if (m > 40) diff++; }
  }
  const mean = sum / n;
  return { w: W, h: H, mean: +mean.toFixed(1), sd: +Math.sqrt(sum2 / n - mean * mean).toFixed(1), chroma: +(chroma / n).toFixed(1), quant: +(q / n).toFixed(3),
    reds: reds.size, dark: +(dark / n).toFixed(3), diff: +(diff / n).toFixed(4), mad: +(mad / n).toFixed(2) };
})`;
const SHEET = `(async (list) => {
  const ims = []; for (const s of list) { const im = new Image(); im.src = 'data:image/png;base64,' + s.b64; await im.decode(); ims.push({ im, label: s.label }); }
  const TH = 520, MAXW = 2600, pos = []; let x = 0, y = 0, rowW = 0;
  for (const o of ims) { const w = Math.round(o.im.width * TH / o.im.height); if (x + w > MAXW && x > 0) { x = 0; y += TH + 34; } pos.push({ o, x, y, w }); x += w + 12; rowW = Math.max(rowW, x); }
  const c = document.createElement('canvas'); c.width = Math.min(MAXW, rowW); c.height = y + TH + 34; const g = c.getContext('2d');
  g.fillStyle = '#777'; g.fillRect(0, 0, c.width, c.height); g.font = '22px sans-serif';
  for (const p of pos) { g.drawImage(p.o.im, p.x, p.y + 30, p.w, TH); g.fillStyle = '#fff'; g.fillText(p.o.label, p.x + 4, p.y + 22); }
  return c.toDataURL('image/png').split(',')[1];
})`;

async function freePort() {
  return new Promise((res) => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); }); });
}

async function main() {
  const port = await freePort();
  const srv = spawn('python3', ['-m', 'http.server', String(port), '--bind', '127.0.0.1', '--directory', ROOT], { stdio: 'ignore' });
  const BASE = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 50; i++) { try { if ((await fetch(BASE + '/')).ok) break; } catch (e) { /* not up yet */ } await sleep(100); }
  if (SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await pw.webkit.launch();
  log('webkit ' + browser.version());
  const actx = await browser.newContext();
  const ana = await actx.newPage();
  const stats = (a, b) => ana.evaluate(`${STATS}(${JSON.stringify({ a: a.toString('base64'), b: b ? b.toString('base64') : null })})`);
  const results = [];
  const check = (dev, name, ok, info) => { results.push({ dev, name, ok: !!ok, info }); log(`${ok ? 'PASS' : 'FAIL'} ${dev} ${name} ${JSON.stringify(info)}`); };
  try {
    for (const dev of DEVICES) {
      const D = dev.id, sheet = [];
      const { id, ...copts } = dev;
      const ctx = await browser.newContext(copts);
      await ctx.addInitScript(INIT);
      const page = await ctx.newPage();
      const errors = [];
      page.on('pageerror', (e) => errors.push(String(e.message || e)));
      const S = () => page.evaluate(STATE);
      const tap = async (sel) => { if (dev.hasTouch) await page.tap(sel, { timeout: 8000 }); else await page.click(sel, { timeout: 8000 }); await sleep(250); };
      const shot = async (name, buf) => { if (SHOTS) fs.writeFileSync(path.join(SHOTS, `webkit-${D}-${name}.png`), buf); sheet.push({ label: `${D} ${name}`, b64: buf.toString('base64') }); return buf; };
      const vshot = async (name) => shot(name, await page.screenshot());
      const scrShot = async (name) => {   /* the hero's screen alone, the Lab's panel out of the way */
        await page.evaluate(() => { document.querySelector('.lk').style.visibility = 'hidden'; });
        const b = await page.locator('.hero-deck .screen').screenshot();
        await page.evaluate(() => { document.querySelector('.lk').style.visibility = ''; });
        return name ? shot(name, b) : b;
      };
      const box = async () => { await page.locator('.hero-deck .screen').scrollIntoViewIfNeeded(); return page.locator('.hero-deck .screen').boundingBox(); };
      const drag = async (fx, fy, pts, type, pressure, pid) => { const b = await box(); return page.evaluate(`${DRAG}(${JSON.stringify({ x: b.x + b.width * fx, y: b.y + b.height * fy, pts, type, pressure, id: pid })})`); };
      /* a page-pen stroke on the page's background: a real mouse drag on desktop, a stylus drag on touch */
      const penStroke = async (pid) => {
        const p = await page.evaluate(PLAIN);
        if (!p) return { p, s: await S() };
        let res = 'mouse';
        if (dev.hasTouch) res = await page.evaluate(`${DRAG}(${JSON.stringify({ x: p.x, y: p.y, pts: [[50, 14], [50, -14]], type: 'pen', pressure: 0.6, id: pid })})`);
        else { await page.mouse.move(p.x, p.y); await page.mouse.down(); for (let i = 1; i <= 20; i++) { await page.mouse.move(p.x + i * 5, p.y + Math.sin(i / 3) * 14); await sleep(12); } await page.mouse.up(); }
        await sleep(80);
        return { p, res, s: await S() };
      };
      /* a real click (desktop) or tap (touch) in the middle of a screenshot; reports and closes the lightbox */
      const zoom = async (sel) => {
        const b = await page.evaluate((sel) => { const e = document.querySelector(sel); if (!e) return null; e.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }, sel);
        if (!b) return { err: 'no ' + sel };
        await sleep(400);
        await page.evaluate(() => { window.__ev.length = 0; });
        if (dev.hasTouch) await page.touchscreen.tap(b.x, b.y); else await page.mouse.click(b.x, b.y);
        await sleep(500);
        const r = await page.evaluate(() => { const lb = document.querySelector('dialog.lightbox'), o = !!(lb && lb.open); if (o) lb.close(); return { o, ev: window.__ev.slice(0, 4) }; });
        await sleep(250);
        return { lightbox: r.o, at: [Math.round(b.x), Math.round(b.y)], events: r.ev };
      };
      const ROWSCR = 'section [data-deck]:not(.hero-deck) .screen', FIGSCR = 'a.zoom:not([data-deck-link])';

      await page.goto(BASE + '/', { waitUntil: 'load' });
      await sleep(5200);
      const s0 = await S();
      const t0 = s0.touchAction;
      let w = await page.evaluate(WIDE);
      check(D, 'no-sideways-scroll (closed)', w.sw <= w.vw && w.sx === 0, w);

      /* 1. the tab shows and opens */
      const tb = await page.locator('.lk-tab').boundingBox();
      const tabOk = await page.locator('.lk-tab').isVisible() && tb && Math.round(tb.x + tb.width) === dev.viewport.width && tb.y > 0 && tb.y + tb.height < dev.viewport.height;
      await tap('.lk-tab');
      let s = await S();
      check(D, 'tab shows and opens', tabOk && s.open && s.cardH > 60 && !s.pick, { tab: tb && [Math.round(tb.x), Math.round(tb.y), Math.round(tb.width), Math.round(tb.height)], open: s.open, cardH: s.cardH, pressed: s.pressed });
      await vshot('lab-open');
      w = await page.evaluate(WIDE);
      check(D, 'no-sideways-scroll (Lab open)', w.sw <= w.vw && w.sx === 0, w);

      /* 2. presets: computed filter, grain overlay and what the screen's pixels show */
      const P = {};
      for (const pid of ['lcd', 'gray', 'paperpro']) {
        await tap(`[data-preset="${pid}"]`);
        await sleep(300);
        s = await S();
        P[pid] = { s, buf: await scrShot('preset-' + pid) };
        P[pid].st = await stats(P[pid].buf);
      }
      const L = P.lcd, G = P.gray, PP = P.paperpro;
      check(D, 'preset LCD Screen', L.s.filter === 'none' && L.s.after.content === 'none' && L.st.sd > 15 && L.st.dark < 0.9 && L.s.pressed.join() === 'lcd', { filter: L.s.filter, after: L.s.after.content, px: L.st });
      check(D, 'preset Paper (gray) incl. SVG posterize', /saturate\(0\)/.test(G.s.filter) && /url\(/.test(G.s.filter) && G.s.eink === 16 && G.st.chroma < 8 && G.st.quant > 0.8 && G.st.mean > 60 && G.st.sd > 15 && G.st.dark < 0.5,
        { filter: G.s.filter, eink: G.s.eink, px: G.st });
      check(D, 'preset Paper Pro color e-ink incl. grain', /saturate\(0\.55\)/.test(PP.s.filter) && !/url\(/.test(PP.s.filter) && PP.s.after.opacity === '0.06' && /svg/.test(PP.s.after.bg) && PP.s.after.blend === 'multiply' &&
        PP.st.chroma < L.st.chroma && PP.st.chroma > G.st.chroma && PP.st.quant < 0.5 && PP.st.sd > 15, { filter: PP.s.filter, after: PP.s.after, px: PP.st });

      /* 3. Advanced: sliders, grain, E-ink with Levels */
      await tap('.lk-adv');
      s = await S();
      const advOpen = s.adv === 'true' && s.more;
      await vshot('advanced');
      w = await page.evaluate(WIDE);
      check(D, 'no-sideways-scroll (Advanced open)', w.sw <= w.vw && w.sx === 0, w);
      const rng = page.locator('.lk-more input[type="range"]');
      await rng.nth(0).fill('1.4'); await sleep(200);
      const sSat = await S();
      await rng.nth(0).fill('0.55'); await rng.nth(5).fill('0.3'); await sleep(300);
      const sGrain = await S();
      const grainBuf = await scrShot('grain-0.30');
      const gSt = await stats(grainBuf, PP.buf);
      await rng.nth(5).fill('0'); await sleep(300);
      const noGrain = await stats(await scrShot(null), PP.buf);
      await rng.nth(5).fill('0.06');
      await tap('.lk-check input');
      await rng.nth(6).fill('4'); await sleep(400);
      const sE = await S();
      const eSt = await stats(await scrShot('eink-levels4'));
      check(D, 'Advanced toggles, slider sets filter', advOpen && /saturate\(1\.4\)/.test(sSat.filter), { adv: s.adv, more: s.more, filter: sSat.filter });
      check(D, 'grain overlay paints (0.30 vs 0.06; 0 vs 0.06)', sGrain.after.opacity === '0.3' && gSt.mad > 2 * Math.max(0.5, noGrain.mad), { opacity: sGrain.after.opacity, mad030: gSt.mad, mad0: noGrain.mad, px: gSt });
      check(D, 'E-ink Levels 4 posterizes', /url\(/.test(sE.filter) && sE.eink === 4 && eSt.reds <= 10 && eSt.mean > 40 && eSt.sd > 15, { filter: sE.filter, eink: sE.eink, px: eSt });
      await tap('[data-preset="paperpro"]');

      /* 4. the swatches pick the page pen's ink (site.js): no pen of the Lab's own on the screens */
      if (dev.viewport.width < 600) await tap('.lk-tab');   /* on a phone the card covers the lower half: close it */
      let z = await zoom('.hero-deck .screen');
      check(D, `no swatch: ${dev.hasTouch ? 'tap' : 'click'} on the hero opens the lightbox`, z.lightbox, z);
      z = await zoom(ROWSCR);
      check(D, `no swatch: ${dev.hasTouch ? 'tap' : 'click'} on a section row opens the lightbox`, z.lightbox, z);
      if (dev.viewport.width < 600) { await tap('.lk-tab'); if ((await S()).adv !== 'true') await tap('.lk-adv'); }
      await tap('[data-pen="magenta"]');
      s = await S();
      check(D, 'Magenta: pressed, no screen pen, touch-action untouched, helper line', s.swatch.join() === 'magenta' && !s.pen && s.canvases === 0 && s.touchAction === t0 && s.help.includes('Draw anywhere') && !/screen/.test(s.help),
        { swatch: s.swatch, lkPen: s.pen, canvases: s.canvases, touchAction: [t0, s.touchAction], help: s.help });
      if (!dev.hasTouch) check(D, 'Magenta: the pen cursor takes the ink', s.cursor, { cursor: s.cursor });
      if (dev.viewport.width < 600) await tap('.lk-tab');   /* on a phone the card covers the lower half: close it */
      const st = await penStroke(11);
      check(D, 'Magenta: a page-pen stroke is magenta (overlay pixels)', st.s.color === '#b5408e' && st.s.px.n > 40 && near(st.s.px.rgb, [181, 64, 142]), { at: st.p, color: st.s.color, px: st.s.px, res: st.res });
      await sleep(450);
      /* the page pen never blocks a click: right after the stroke, a real click or tap on the screenshots */
      z = await zoom('.hero-deck .screen');
      check(D, `Magenta: ${dev.hasTouch ? 'tap' : 'click'} on the hero right after a stroke opens the lightbox`, z.lightbox, z);
      z = await zoom(ROWSCR);
      check(D, `Magenta: ${dev.hasTouch ? 'tap' : 'click'} on a section row opens the lightbox`, z.lightbox, z);
      if (dev.viewport.width >= 600) { await page.keyboard.press('Escape'); await sleep(250); }
      s = await S();
      check(D, 'Esc closes the card, the ink stays', !s.open && s.swatch.join() === 'magenta' && s.color === '#b5408e', { open: s.open, swatch: s.swatch });
      const bb = await box();
      let a, b;
      /* 5. with Magenta picked: a swipe still turns the carousel, tap opens the lightbox, Esc and the close button close it */
      a = await S();
      const dS = await drag(0.7, 0.5, [[-(dev.viewport.width < 600 ? 150 : 220), 0]], 'touch', 0, 21);
      b = await S();
      check(D, 'Magenta picked: touch swipe turns the carousel, page still', b.slide === (a.slide + 1) % 10 || b.slide === a.slide + 1, { slide: [a.slide, b.slide], drag: dS, strokes: [a.strokes, b.strokes] });
      await tap('.hero-deck .deck-dots button:nth-child(1)');
      /* site.js swallows the click that ends a swipe for 400 ms (data-swiped): a tap is a new gesture after that */
      const swipedAtTap = await page.evaluate(() => document.querySelector('.hero-deck [data-deck-link]').hasAttribute('data-swiped'));
      await page.waitForFunction(() => !document.querySelector('.hero-deck [data-deck-link]').hasAttribute('data-swiped'), null, { timeout: 3000 });
      a = await S();
      await page.evaluate(() => { window.__ev.length = 0; });
      await tap('.hero-deck .screen');
      await sleep(400);
      b = await S();
      const ev2 = await page.evaluate(() => window.__ev.slice());
      if (b.lightbox) await vshot('lightbox');
      await page.keyboard.press('Escape'); await sleep(400);
      const afterEsc = await S();
      await tap('.hero-deck .screen'); await sleep(400);
      const re = await S();
      if (re.lightbox) { await tap('dialog.lightbox .lightbox-close'); await sleep(400); }
      const afterClose = await S();
      check(D, 'Magenta picked: tap opens the lightbox; Esc and close shut it', b.lightbox && !afterEsc.lightbox && re.lightbox && !afterClose.lightbox, { open: b.lightbox, esc: afterEsc.lightbox, reopen: re.lightbox, close: afterClose.lightbox, swipedAtTap, events: ev2.slice(0, 4) });
      const y1 = await page.evaluate(() => scrollY);
      s = await S();
      if (!dev.hasTouch) {
        await page.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await page.mouse.wheel(0, 400); await sleep(500);
        const wheelOff = (await page.evaluate(() => scrollY)) - y1;
        check(D, 'Magenta picked: page scrolls, touch-action untouched', wheelOff > 0 && s.touchAction === t0, { wheelOff, touchAction: s.touchAction });
      } else {
        const tOff = await page.evaluate(`${TOUCH}(${JSON.stringify({ x: bb.x + bb.width / 2, y: bb.y + bb.height / 2 })})`);
        check(D, 'Magenta picked: touch on the screen not held back, touch-action untouched', tOff.screen.every((v) => v === false) && tOff.outside.every((v) => v === false) && s.touchAction === t0 && t0 !== 'none', { ...tOff, touchAction: s.touchAction });
      }
      /* back to the top, then wait out the overlay scrollbar this scroll shows (about 1 s), so the checks below see
         only what the page itself does */
      const top0 = async () => { await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' })); await sleep(1500); };
      /* a tap or click where the visitor sees it: Playwright's own tap/click first scrolls the target into view, and
         that scroll shows the overlay scrollbar too (on desktop the hero's screen runs below the fold) */
      const tapAt = async (x, y) => { if (dev.hasTouch) await page.touchscreen.tap(x, y); else await page.mouse.click(x, y); await sleep(250); };
      await top0();

      /* the Lab tab right after Esc closed the lightbox (a keyboard visitor): when the close scrolled the page (the
         opener's focus), WebKit's overlay scrollbar showed for about a second over the tab and took the press (a page
         down, no click); site.js now gives focus back without scrolling, so the page stays and the tab opens */
      const yEsc = await page.evaluate(() => scrollY);
      const sp = await page.evaluate(() => { const r = document.querySelector('.hero-deck .screen').getBoundingClientRect(); return [r.left + r.width / 2, Math.min(r.top + r.height / 2, innerHeight - 60)]; });
      await tapAt(sp[0], sp[1]); await sleep(300);
      const lbo = (await S()).lightbox;
      await page.keyboard.press('Escape'); await sleep(400);
      const yClosed = await page.evaluate(() => scrollY);
      await tap('.lk-tab');
      const tAfter = await S();
      const yTab = await page.evaluate(() => scrollY);
      check(D, 'Lab tab opens right after Esc closes the lightbox', lbo && !tAfter.lightbox && tAfter.open && yClosed === yEsc && yTab === yEsc,
        { lightbox: lbo, open: tAfter.open, scrollY: [yEsc, yClosed, yTab] });
      if (tAfter.open) await tap('.lk-tab');

      /* the Lab tab pressed 0.2 s after the visitor scrolled (desktop: the wheel; touch: a smooth scroll): the overlay
         scrollbar shows over the tab's right 17 px (measured at 1440) and takes the press; look.js still toggles the
         card on the tab's mousedown and mouseup and puts back the page down */
      await top0();
      if (dev.hasTouch) await page.evaluate(() => window.scrollBy({ top: 300, behavior: 'smooth' }));
      else { await page.mouse.move(dev.viewport.width / 2, dev.viewport.height / 2); await page.mouse.wheel(0, 300); }
      for (let i = 0, last = -1; i < 40; i++) { const y = await page.evaluate(() => scrollY); if (y === last) break; last = y; await sleep(50); }
      await sleep(200);
      const yScr = await page.evaluate(() => scrollY);
      await tap('.lk-tab'); await sleep(500);
      const tScr = await S();
      check(D, 'Lab tab opens 0.2 s after a scroll, page stays', yScr > 0 && tScr.open && tScr.scrollY === yScr, { open: tScr.open, scrollY: [yScr, tScr.scrollY] });
      if (tScr.open) await tap('.lk-tab');
      await sleep(2000);

      /* Clear wipes the page pen's strokes */
      await tap('.lk-tab');
      if ((await S()).adv !== 'true') await tap('.lk-adv');
      const cst = await penStroke(41);
      a = cst.s;
      await tap('.lk-clear');
      b = await S();
      await tap('.lk-tab');
      check(D, "Clear wipes the page pen's ink", a.strokes > 0 && b.strokes === 0 && b.px.n === 0 && b.canvases === 0, { strokes: [a.strokes, b.strokes], px: [a.px.n, b.px.n] });
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' })); await sleep(300);
      /* 6. slide 2's hand-written labels */
      await tap('.hero-deck .deck-dots button:nth-child(2)');
      await sleep(900);
      const feats = await page.evaluate(() => {
        const f = document.querySelector('.hero-deck .hero-feats'), r = f.getBoundingClientRect(), cs = getComputedStyle(f);
        const uses = [...f.querySelectorAll('use')].filter((u) => { const q = u.getBoundingClientRect(); return q.width > 0 && q.height > 0; }).length;
        return { opacity: cs.opacity, color: cs.color, w: Math.round(r.width), h: Math.round(r.height), uses, all: f.querySelectorAll('use').length };
      });
      s = await S();
      const withL = await scrShot('slide2');
      await page.evaluate(() => { const f = document.querySelector('.hero-deck .hero-feats'); f.style.transition = 'none'; f.style.opacity = '0'; });
      await sleep(200);
      const noL = await scrShot(null);
      await page.evaluate(() => { const f = document.querySelector('.hero-deck .hero-feats'); f.style.opacity = ''; f.style.transition = ''; });
      const lSt = await stats(withL, noL);
      check(D, 'slide 2 labels render (SVG paths paint)', s.slide === 1 && feats.opacity === '1' && feats.uses === feats.all && feats.all > 50 && lSt.diff > 0.004, { feats, diff: lSt.diff, mad: lSt.mad });
      await sleep(300);
      await vshot('slide2-view');
      w = await page.evaluate(WIDE);
      check(D, 'no-sideways-scroll (slide 2)', w.sw <= w.vw && w.sx === 0, w);

      /* 7. a reload starts over, nothing stored */
      await tap('.lk-tab'); await tap('[data-preset="gray"]');
      if ((await S()).adv !== 'true') await tap('.lk-adv');
      await tap('[data-pen="magenta"]');
      if (dev.viewport.width < 600) await tap('.lk-tab');
      const pre = (await penStroke(31)).s;
      await page.reload({ waitUntil: 'load' });
      await sleep(5200);
      const post = await S();
      const ok7 = pre.pick && pre.swatch.join() === 'magenta' && pre.color === '#b5408e' && pre.strokes > 0 && pre.local.length === 0 && pre.session.length === 0 && pre.cookie === '' &&
        !post.pick && !post.pen && post.swatch.join() === 'black' && !post.cursor && !post.open && post.adv === 'false' && post.strokes === 0 && post.canvases === 0 && post.eink === 0 &&
        post.local.length === 0 && post.session.length === 0 && post.cookie === '' && post.filter === s0.filter;
      check(D, 'reload resets, nothing stored', ok7, { pre: { pick: pre.pick, pen: pre.pen, strokes: pre.strokes, local: pre.local, session: pre.session, cookie: pre.cookie },
        post: { pick: post.pick, pen: post.pen, swatch: post.swatch, open: post.open, adv: post.adv, strokes: post.strokes, filter: post.filter === s0.filter, local: post.local, session: post.session, cookie: post.cookie } });
      await vshot('after-reload');
      const nst = await penStroke(32);
      check(D, "after the reload a stroke takes the look's own ink", nst.s.color && nst.s.color === nst.s.look, { color: nst.s.color, look: nst.s.look });

      /* 8. a figure on the guide: a click or tap opens the lightbox, with no swatch and with Magenta */
      await page.goto(BASE + '/guide.html', { waitUntil: 'load' });
      await sleep(1500);
      z = await zoom(FIGSCR);
      check(D, `no swatch: ${dev.hasTouch ? 'tap' : 'click'} on a figure (guide) opens the lightbox`, z.lightbox, z);
      await tap('.lk-tab'); await tap('.lk-adv'); await tap('[data-pen="magenta"]');
      if (dev.viewport.width < 600) await tap('.lk-tab');
      z = await zoom(FIGSCR);
      check(D, `Magenta: ${dev.hasTouch ? 'tap' : 'click'} on a figure (guide) opens the lightbox`, z.lightbox, z);
      w = await page.evaluate(WIDE);
      check(D, 'no-sideways-scroll (guide)', w.sw <= w.vw && w.sx === 0, w);
      check(D, 'no page errors', errors.length === 0, errors.slice(0, 3));
      if (SHOTS) {
        const b64 = await ana.evaluate(`${SHEET}(${JSON.stringify(sheet)})`);
        fs.writeFileSync(path.join(SHOTS, `webkit-${D}-sheet.png`), Buffer.from(b64, 'base64'));
      }
      await ctx.close();
    }
  } catch (e) {
    check('run', 'no exception', false, String(e.stack || e).split('\n').slice(0, 14).join(' | '));
  } finally {
    await browser.close();
    srv.kill();
    clearTimeout(watchdog);
  }
  const bad = results.filter((r) => !r.ok);
  for (const r of results) console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.dev.padEnd(12)} ${r.name}`);
  if (process.env.OMK_WEBKIT_JSON) fs.writeFileSync(process.env.OMK_WEBKIT_JSON, JSON.stringify(results, null, 1));
  if (bad.length) { console.log(`test-lab-webkit: ${bad.length} failed`); process.exit(1); }
  console.log('test-lab-webkit: ok');
}
main();
