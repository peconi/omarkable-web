#!/usr/bin/env node
/* tools/test-credittab.mjs: the Project by tab (site.js) in headless Chrome and WebKit (Playwright), at 360, 390, 430
 * (phones, touch), 768, 834, 1024 (tablets, touch) and 1280, 1440 (desktop, mouse).
 *
 *   OMK_PLAYWRIGHT=<folder holding node_modules/playwright> node tools/test-credittab.mjs [--root DIR] [--url URL]
 *     [--engine chromium|webkit] [--only 390]     (Chrome: CHROME=<binary>, default Google Chrome; WebKit: npx playwright install webkit)
 *
 * Per engine and width, in a fresh session (the peek has not run yet):
 *  - the card shows itself only where it fits: if it is open 2 s after load, its box meets neither the logo (the
 *    header's mark and name, the hero's mark and wordmark) nor the header; on phones (below 600 px) it never opens
 *    by itself;
 *  - a tap (touch) or a click (mouse) on the tab still opens it, Esc closes it;
 *  - touch widths: with the card open, a left swipe of 80 px closes it at once (started on a link, which must not
 *    follow), a 15 px left drag leaves it open and springs back, a vertical swipe leaves it open (Chrome: a real
 *    touch scroll that moves the page; WebKit: the card's touch-action is pan-y), a tap on a link in the card still
 *    reaches the link; reduced motion: the swipe closes it and the card never follows the finger.
 * Chrome drags are real CDP touches; WebKit drags are dispatched PointerEvents (Playwright has no touch drag in WebKit),
 * so they prove site.js's handling there, not iOS Safari's own gesture recognisers.
 * Prints one line per check, 'test-credittab: ok' and exit 0; else the failures and exit 1.
 */
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import path from 'node:path';
import net from 'node:net';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const HERE = path.dirname(new URL(import.meta.url).pathname);
const ROOT = path.resolve(opt('--root', path.join(HERE, '..')));
const URL0 = opt('--url', '');
const ONLY = opt('--only', '');
const ENGINE = opt('--engine', '');
const pwDir = process.env.OMK_PLAYWRIGHT;
const require = createRequire(pwDir ? path.join(path.resolve(pwDir), 'package.json') : import.meta.url);
let pw;
try { pw = require('playwright'); } catch (e) {
  console.error('test-credittab: needs playwright; set OMK_PLAYWRIGHT to the folder holding it'); process.exit(2);
}
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const watchdog = setTimeout(() => { console.error('test-credittab: watchdog (330 s)'); process.exit(3); }, 330000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const iphone = pw.devices['iPhone 15'].userAgent, ipad = pw.devices['iPad Pro 11'].userAgent;
const SIZES = [
  { w: 360, h: 780, touch: true, ua: iphone, dpr: 3 }, { w: 390, h: 844, touch: true, ua: iphone, dpr: 3 },
  { w: 430, h: 932, touch: true, ua: iphone, dpr: 3 }, { w: 768, h: 1024, touch: true, ua: ipad, dpr: 2 },
  { w: 834, h: 1194, touch: true, ua: ipad, dpr: 2 }, { w: 1024, h: 1366, touch: true, ua: ipad, dpr: 2 },
  { w: 1280, h: 800, touch: false, dpr: 2 }, { w: 1440, h: 900, touch: false, dpr: 2 },
].filter((s) => !ONLY || String(s.w) === ONLY);

const INIT = `try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.setItem('omk-theme','color');localStorage.setItem('omk-mode','light');}}catch(e){}
window.__clicks=[];document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.sp-card a');if(a){window.__clicks.push(a.textContent.trim());e.preventDefault();}});`;

const GEOM = `(() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (!b.width || !b.height || cs.visibility === 'hidden' || cs.display === 'none') return null;
    return { l: Math.round(b.left), t: Math.round(b.top), r: Math.round(b.right), b: Math.round(b.bottom) }; };
  const sp = document.querySelector('[data-sp-tab]'), card = sp.querySelector('.sp-card');
  return { open: sp.classList.contains('is-open'), card: r(card), tab: r(sp.querySelector('.sp-tab-btn')),
    logos: { brand: r(document.querySelector('.top .brand')), mark: r(document.querySelector('.lockup .mark-box')),
             wordmark: r(document.querySelector('.lockup .wordmark')), header: r(document.querySelector('header.top')) },
    transform: getComputedStyle(card).transform, inline: card.style.transform, touchAction: getComputedStyle(card).touchAction,
    y: Math.round(scrollY), clicks: window.__clicks.slice() };
})()`;
const meets = (a, b) => a && b && a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;

let fails = 0;
const check = (ok, name, info) => { if (!ok) fails++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${info ? '  ' + info : ''}`); };

async function freePort() {
  return new Promise((res) => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); }); });
}

/* A drag on the card: Chrome = real CDP touches, WebKit = dispatched PointerEvents (with the pointercancel a browser
   sends when it takes a vertical move for scrolling). */
async function drag(page, cdp, from, dx, dy, steps = 8) {
  if (cdp) {
    const tp = (x, y) => [{ x, y, id: 1, radiusX: 4, radiusY: 4, force: 1 }];
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: tp(from.x, from.y) });
    for (let i = 1; i <= steps; i++) {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: tp(from.x + dx * i / steps, from.y + dy * i / steps) });
      await sleep(16);
    }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    return;
  }
  await page.evaluate(async ({ from, dx, dy, steps }) => {
    const el = document.elementFromPoint(from.x, from.y);
    const ev = (type, x, y) => el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, composed: true,
      pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: x, clientY: y, buttons: type === 'pointerup' ? 0 : 1 }));
    ev('pointerdown', from.x, from.y);
    const vertical = Math.abs(dy) > Math.abs(dx);
    for (let i = 1; i <= steps; i++) {
      ev('pointermove', from.x + dx * i / steps, from.y + dy * i / steps);
      if (vertical && Math.abs(dy * i / steps) > 12) { ev('pointercancel', from.x, from.y + dy * i / steps); return; }
      await new Promise((r) => setTimeout(r, 16));
    }
    ev('pointerup', from.x + dx, from.y + dy);
  }, { from, dx, dy, steps });
}

async function openByTap(page, size) {
  const b = await page.locator('.sp-tab-btn').boundingBox();
  if (size.touch) await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
  else await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
  await sleep(350);
}

async function run(engineName) {
  const browser = engineName === 'chromium' ? await pw.chromium.launch({ executablePath: CHROME, headless: true })
    : await pw.webkit.launch({ headless: true });
  for (const size of SIZES) {
    const id = `${engineName} ${size.w}`;
    for (const reduced of size.w === 390 ? [false, true] : [false]) {
      const ctx = await browser.newContext({ viewport: { width: size.w, height: size.h }, deviceScaleFactor: size.dpr,
        isMobile: engineName === 'chromium' ? size.touch : size.touch, hasTouch: size.touch, userAgent: size.ua,
        reducedMotion: reduced ? 'reduce' : 'no-preference' });
      await ctx.addInitScript(INIT);
      const page = await ctx.newPage();
      const cdp = engineName === 'chromium' && size.touch ? await ctx.newCDPSession(page) : null;
      await page.goto(BASE + 'index.html', { waitUntil: 'load' });
      const tag = reduced ? `${id} reduced` : id;
      if (!reduced) {
        await sleep(2000);
        const g = await page.evaluate(GEOM);
        const hit = Object.entries(g.logos).filter(([, v]) => g.open && meets(g.card, v)).map(([k]) => k);
        check(!hit.length, `${id}: an auto-opened card covers no logo and not the header`,
          `open=${g.open} card=${JSON.stringify(g.card)} ${hit.length ? 'covers ' + hit.join(',') + ' ' + JSON.stringify(g.logos) : ''}`);
        if (size.w < 600) check(!g.open, `${id}: a phone never auto-opens the card`, `open=${g.open}`);
        console.log(`info ${id}: auto-open=${g.open}`);
        if (g.open) { await page.keyboard.press('Escape'); await sleep(300); }
        await openByTap(page, size);
        let s = await page.evaluate(GEOM);
        check(s.open, `${id}: a ${size.touch ? 'tap' : 'click'} on the tab opens the card`);
        await page.keyboard.press('Escape'); await sleep(300);
        s = await page.evaluate(GEOM);
        check(!s.open, `${id}: Esc closes it`);
      }
      if (size.touch) {
        await openByTap(page, size);
        let s = await page.evaluate(GEOM);
        const mid = { x: Math.round((s.card.l + s.card.r) / 2), y: Math.round((s.card.t + s.card.b) / 2) };
        if (!reduced) {
          check(s.touchAction.includes('pan-y'), `${tag}: the card's touch-action lets the page scroll (pan-y)`, s.touchAction);
          await drag(page, cdp, mid, -15, 0);
          for (let i = 0; i < 10; i++) {   /* the spring back is a .18 s transition: wait until it has settled (at most 1.3 s) */
            await sleep(i ? 100 : 350);
            s = await page.evaluate(GEOM);
            if (s.transform === 'none' || !s.open) break;
          }
          check(s.open && s.transform === 'none' && !s.inline, `${tag}: a 15 px left drag leaves it open and springs back`, `open=${s.open} transform=${s.transform} inline=${s.inline}`);
          const y0 = s.y;
          await drag(page, cdp, mid, 2, -160, 10); await sleep(500);
          s = await page.evaluate(GEOM);
          check(s.open && (!cdp || s.y > y0), `${tag}: a vertical swipe leaves it open${cdp ? ' and scrolls the page' : ''}`, `open=${s.open} y ${y0} -> ${s.y}`);
          await page.evaluate(() => scrollTo(0, 0)); await sleep(200);
          s = await page.evaluate(GEOM);
          if (!s.open) { await openByTap(page, size); s = await page.evaluate(GEOM); }
          const link = await page.locator('.sp-card .sp-links a').last().boundingBox();
          await page.touchscreen.tap(link.x + link.width / 2, link.y + link.height / 2); await sleep(300);
          s = await page.evaluate(GEOM);
          check(s.clicks.length === 1, `${tag}: a tap on a link in the card reaches the link`, JSON.stringify(s.clicks));
          await page.evaluate(() => { window.__clicks.length = 0; });
          if (!s.open) await openByTap(page, size);
          await drag(page, cdp, { x: Math.round(link.x + link.width / 2), y: Math.round(link.y + link.height / 2) }, -80, 4); await sleep(350);
          s = await page.evaluate(GEOM);
          check(!s.open && s.clicks.length === 0, `${tag}: an 80 px left swipe (from a link) closes it at once, the link not followed`, `open=${s.open} clicks=${JSON.stringify(s.clicks)}`);
        } else {
          const seen = await page.evaluate(() => { const c = document.querySelector('.sp-card'); window.__inl = []; new MutationObserver(() => window.__inl.push(c.style.transform)).observe(c, { attributes: true, attributeFilter: ['style'] }); return true; });
          await drag(page, cdp, mid, -80, 3); await sleep(350);
          s = await page.evaluate(GEOM);
          const inl = await page.evaluate(() => window.__inl.filter((t) => t && t !== 'none'));
          check(seen && !s.open && inl.length === 0, `${tag}: the swipe closes it with no follow animation`, `open=${s.open} transforms=${JSON.stringify(inl.slice(0, 3))}`);
        }
      }
      await ctx.close();
    }
  }
  await browser.close();
}

let BASE = URL0, srv = null;
if (!BASE) {
  const port = await freePort();
  srv = spawn('python3', ['-m', 'http.server', String(port), '--bind', '127.0.0.1', '--directory', ROOT], { stdio: 'ignore' });
  BASE = `http://127.0.0.1:${port}/`;
  for (let i = 0; i < 50; i++) { try { await fetch(BASE); break; } catch (e) { await sleep(100); } }
}
if (!BASE.endsWith('/')) BASE += '/';
try {
  for (const e of ENGINE ? [ENGINE] : ['chromium', 'webkit']) await run(e);
} catch (e) { fails++; console.log('FAIL exception ' + (e && e.stack || e)); }
if (srv) srv.kill();
clearTimeout(watchdog);
console.log(fails ? `test-credittab: ${fails} failed` : 'test-credittab: ok');
process.exit(fails ? 1 : 0);
