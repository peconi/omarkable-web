#!/usr/bin/env node
// Headless screenshots and frame sequences over the Chrome DevTools Protocol.
// Runs a Chromium browser (Brave or Chrome) with --headless=new, a throwaway
// profile and --mute-audio, so no window ever opens.
//
//   node tools/shoot.mjs --url URL --out shot.png [--w 1440 --h 900] [--dpr 1]
//        [--mobile] [--full] [--maxh 6000] [--theme paper|color[-light|-dark]] [--scheme light|dark]
//        [--reduced] [--wait 1200] [--eval "js"] [--scrollto "#id"]
//        [--frames DIR --every 40 --for 1600 [--from MS] [--virtual]]   (screenshots every N ms, from MS after
//                                         navigation; --virtual: on the page's paused animation clock, exact)
//        [--measure]                             (prints scrollWidth etc.)
//        [--pages]          (viewport-sized shots down the page: OUT-p00.png, OUT-p01.png, ...)
//        [--prewait MS] [--clicks '["sel"]']      (real CDP pointer clicks, after an optional wait)
//        [--swipes '[{"sel":"a.tablet","dx":-160}]'] (real CDP touch drags; with --mobile)
//        [--keys '["ArrowRight","Escape"]']    (key presses)
//        [--reload --after "js"]                  (reload the page, storage kept, then evaluate js: prints 'after:')
//        [--drags '[{"at":[300,400],"by":[[80,10],[160,-20]],"type":"pen"}]'] (real CDP mouse/pen drags; "dbl":true double-clicks)
//
// --serve DIR serves DIR from this process; job URLs written "serve:/path" point at it, so no
// background web server is needed:  node tools/shoot.mjs --serve . --url serve:/ --out shot.png
//
// Several shots in one browser: --batch jobs.json (an array of objects with
// the same keys as the flags, without the dashes).
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';

const BROWSERS = [
  process.env.CHROME,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  '/usr/bin/chromium', '/usr/bin/google-chrome',
].filter(Boolean);

function parseArgs(argv) {
  const o = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) continue;
    const k = a.slice(2);
    const v = argv[i + 1];
    if (v === undefined || v.startsWith('--')) o[k] = true; else { o[k] = v; i++; }
  }
  return o;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function launch() {
  const { existsSync } = await import('node:fs');
  const bin = BROWSERS.find((b) => existsSync(b));
  if (!bin) throw new Error('no Chromium browser found; set CHROME=/path');
  const base = process.env.SHOOT_TMP || join(process.env.HOME, '.hermes/cache/scratch');
  mkdirSync(base, { recursive: true });
  const profile = mkdtempSync(join(base, 'omk-web-profile-'));
  const port = 9300 + Math.floor(Math.random() * 500);
  const proc = spawn(bin, [
    '--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
    '--mute-audio', '--no-first-run', '--no-default-browser-check', '--disable-extensions',
    '--hide-scrollbars', '--disable-background-networking', '--disable-sync',
    '--window-size=1600,1200', 'about:blank',
  ], { stdio: ['ignore', 'ignore', 'pipe'] });
  let wsUrl;
  for (let i = 0; i < 100 && !wsUrl; i++) {
    await sleep(150);
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/list`);
      const list = await r.json();
      const page = list.find((t) => t.type === 'page');
      if (page) wsUrl = page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
  }
  if (!wsUrl) { proc.kill(); throw new Error('browser did not start'); }
  const ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const pending = new Map(); const listeners = [];
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id); pending.delete(msg.id);
      msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
    } else if (msg.method) listeners.forEach((l) => l(msg));
  };
  const send = (method, params = {}) => new Promise((res, rej) => {
    const n = ++id; pending.set(n, { res, rej }); ws.send(JSON.stringify({ id: n, method, params }));
  });
  const close = () => { try { ws.close(); } catch {} proc.kill('SIGTERM'); setTimeout(() => { try { rmSync(profile, { recursive: true, force: true }); } catch {} }, 600); };
  return { send, listeners, close };
}

async function evaluate(send, expr) {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) return { error: r.exceptionDetails.text + ' ' + (r.exceptionDetails.exception?.description || '') };
  return r.result.value;
}

async function runJob(b, job) {
  const { send, listeners } = b;
  const w = +(job.w || 1440), h = +(job.h || 900), dpr = +(job.dpr || 1);
  const mobile = !!job.mobile;
  await send('Page.enable'); await send('Runtime.enable');
  const errors = [];
  const onMsg = (m) => {
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text + ' ' + (m.params.exceptionDetails.exception?.description || ''));
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push('console: ' + m.params.args.map((a) => a.value || a.description).join(' '));
    if (m.method === 'Network.loadingFailed' && !m.params.canceled) errors.push('load failed: ' + m.params.errorText);
  };
  listeners.push(onMsg);
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile, screenWidth: w, screenHeight: h });
  if (mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  else await send('Emulation.setTouchEmulationEnabled', { enabled: false });
  await send('Emulation.setEmulatedMedia', { features: [
    { name: 'prefers-reduced-motion', value: job.reduced ? 'reduce' : 'no-preference' },
    { name: 'prefers-color-scheme', value: job.scheme || 'light' },
  ] });
  // Fresh storage per job, then the look to test (the page reads omk-theme and omk-mode): --theme color|paper, or
  // with the light/dark half too, color-dark, paper-light ... (no half: light/dark follows --scheme, default light).
  const [look, mode] = String(job.theme || '').split('-');
  const pre = `try{localStorage.clear();${look ? `localStorage.setItem('omk-theme',${JSON.stringify(look)});` : ''}${mode ? `localStorage.setItem('omk-mode',${JSON.stringify(mode)});` : ''}}catch(e){}`;
  const added = await send('Page.addScriptToEvaluateOnNewDocument', { source: `if(!sessionStorage.getItem('__shoot')){sessionStorage.setItem('__shoot','1');${pre}}` });
  const frames = [];
  let frameDir = job.frames;
  const loaded = new Promise((r) => { const l = (m) => { if (m.method === 'Page.loadEventFired') r(); }; listeners.push(l); });
  const t0 = Date.now();
  await send('Page.navigate', { url: job.url });
  if (frameDir) {
    // Frame sequence from the moment of navigation: capture as fast as asked.
    mkdirSync(frameDir, { recursive: true });
    const every = +(job.every || 40), total = +(job.for || 1600);
    if (job.afterload) await loaded;
    const from = +(job.from || 0);
    if (job.virtual) {
      // --virtual: exact frames on the page's own animation clock. After load, every animation (CSS, WAAPI) is
      // paused and set to each time in turn (ms since it was created, its delay included), so a short poke gets
      // a frame every N ms however slow a capture is.
      await loaded; await sleep(300);
      for (let t = from; t <= from + total; t += every) {
        await evaluate(send, `new Promise((r) => { document.getAnimations().forEach((a) => { a.pause(); a.currentTime = ${t}; }); requestAnimationFrame(() => requestAnimationFrame(() => r(1))); })`);
        const shot = await send('Page.captureScreenshot', { format: 'png', clip: job.clip ? { ...JSON.parse(job.clip), scale: 1 } : undefined });
        const name = join(frameDir, `f-${String(t).padStart(5, '0')}.png`);
        writeFileSync(name, Buffer.from(shot.data, 'base64')); frames.push(name);
      }
    }
    if (from && !job.virtual) await sleep(Math.max(0, t0 + from - Date.now()));
    const start = Date.now();
    while (!job.virtual && Date.now() - start < total) {
      const t = Date.now() - start + (job.afterload ? 0 : from);
      try {
        const shot = await send('Page.captureScreenshot', { format: 'png', clip: job.clip ? { ...JSON.parse(job.clip), scale: 1 } : undefined });
        const name = join(frameDir, `f-${String(t).padStart(5, '0')}.png`);
        writeFileSync(name, Buffer.from(shot.data, 'base64')); frames.push(name);
      } catch (e) { /* page not ready yet */ }
      const next = start + Math.ceil((Date.now() - start + 1) / every) * every;
      await sleep(Math.max(0, next - Date.now()));
    }
  } else {
    await Promise.race([loaded, sleep(15000)]);
  }
  await evaluate(send, 'document.fonts ? document.fonts.ready.then(()=>1) : 1');
  await evaluate(send, `Promise.race([Promise.all([...document.images].filter(i=>i.loading!=='lazy').map(i=>i.complete?1:new Promise(r=>{i.addEventListener('load',r);i.addEventListener('error',r)}))), new Promise(r=>setTimeout(r,5000))])`);
  if (job.scrollthrough) {
    await evaluate(send, `(async()=>{const s=ms=>new Promise(r=>setTimeout(r,ms)); for(let y=0;y<document.documentElement.scrollHeight;y+=Math.round(innerHeight*0.7)){scrollTo(0,y); await s(220);} scrollTo(0,0); await s(400); return 1})()`);
  }
  if (job.scrollto) {
    await evaluate(send, `(()=>{const e=document.querySelector(${JSON.stringify(job.scrollto)}); if(e){e.scrollIntoView({block:'start',behavior:'instant'});} return !!e})()`);
  }
  if (job.prewait) await sleep(+job.prewait);
  if (job.clicks) {
    // Real pointer clicks through CDP (user activation, unlike element.click() in an eval).
    for (const sel of (typeof job.clicks === 'string' ? JSON.parse(job.clicks) : job.clicks)) {
      const box = await evaluate(send, `(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return null; e.scrollIntoView({block:'center',behavior:'instant'}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
      if (!box) { console.log('click: not found', sel); continue; }
      await sleep(150);
      for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) {
        await send('Input.dispatchMouseEvent', { type, x: box.x, y: box.y, button: 'left', clickCount: 1 });
      }
      await sleep(+(job.clickwait || 300));
    }
  }
  if (job.swipes) {
    // Real touch drags through CDP (use with --mobile, which turns touch emulation on):
    // --swipes '[{"sel":"a.tablet","dx":-160}]' drags from the element's centre by dx (and dy) pixels.
    for (const sw of (typeof job.swipes === 'string' ? JSON.parse(job.swipes) : job.swipes)) {
      const box = await evaluate(send, `(()=>{const e=document.querySelector(${JSON.stringify(sw.sel)}); if(!e) return null; e.scrollIntoView({block:'center',behavior:'instant'}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
      if (!box) { console.log('swipe: not found', sw.sel); continue; }
      await sleep(150);
      const steps = 8, dx = +sw.dx || 0, dy = +sw.dy || 0;
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: box.x, y: box.y }] });
      for (let i = 1; i <= steps; i++) {
        await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: box.x + dx * i / steps, y: box.y + dy * i / steps }] });
        await sleep(16);
      }
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      await sleep(+(job.clickwait || 400));
    }
  }
  if (job.keys) {
    // Key presses through CDP: --keys '["ArrowRight","Escape"]'.
    const codes = { ArrowRight: 39, ArrowLeft: 37, ArrowUp: 38, ArrowDown: 40, Escape: 27, Enter: 13, Tab: 9, t: 84 };
    for (const key of (typeof job.keys === 'string' ? JSON.parse(job.keys) : job.keys)) {
      for (const type of ['keyDown', 'keyUp']) {
        await send('Input.dispatchKeyEvent', { type, key, code: key.length === 1 ? 'Key' + key.toUpperCase() : key, windowsVirtualKeyCode: codes[key] || 0 });
      }
      await sleep(+(job.clickwait || 300));
    }
  }
  if (job.drags) {
    // Real mouse or pen drags through CDP: --drags '[{"at":[x,y],"by":[[dx,dy],...],"type":"pen","force":0.6}]'
    // presses at "at" (viewport px), moves through each offset from there in small steps, lets go. "dbl": true
    // double-clicks at "at" instead; "sel" starts at an element's centre (scrolled into view) instead of "at".
    for (const d of (typeof job.drags === 'string' ? JSON.parse(job.drags) : job.drags)) {
      let [x, y] = d.at || [0, 0];
      if (d.sel) {
        const box = await evaluate(send, `(()=>{const e=document.querySelector(${JSON.stringify(d.sel)}); if(!e) return null; e.scrollIntoView({block:'center',behavior:'instant'}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
        if (!box) { console.log('drag: not found', d.sel); continue; }
        x = box.x; y = box.y; await sleep(150);
      }
      const pointerType = d.type || 'mouse', force = d.force === undefined ? 0.5 : +d.force;
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, pointerType });
      if (d.dbl) {
        for (const clickCount of [1, 2]) {
          await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount, pointerType });
          await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount, pointerType });
        }
        await sleep(+(job.clickwait || 300));
        continue;
      }
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1, pointerType, force });
      let px = x, py = y;
      for (const [dx, dy] of d.by || []) {
        const tx = x + dx, ty = y + dy, steps = Math.max(2, Math.ceil(Math.hypot(tx - px, ty - py) / 6));
        for (let i = 1; i <= steps; i++) {
          await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: px + (tx - px) * i / steps, y: py + (ty - py) * i / steps,
            button: 'left', buttons: 1, pointerType, force });
          await sleep(8);
        }
        px = tx; py = ty;
      }
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: px, y: py, button: 'left', buttons: 0, clickCount: 1, pointerType });
      await sleep(+(job.clickwait || 300));
    }
  }
  if (job.eval) {
    const v = await evaluate(send, job.eval);
    if (v !== undefined) console.log('eval:', JSON.stringify(v));
  }
  if (job.reload) {
    // --reload: reload the page as a visitor does (the browser's storage is kept), then run --after "js".
    const again = new Promise((r) => { const l = (m) => { if (m.method === 'Page.loadEventFired') r(); }; listeners.push(l); });
    await send('Page.reload', { ignoreCache: true });
    await Promise.race([again, sleep(15000)]);
    await sleep(+(job.reloadwait || 700));
    if (job.after) {
      const v = await evaluate(send, job.after);
      if (v !== undefined) console.log('after:', JSON.stringify(v));
    }
  }
  await sleep(+(job.wait || 900));
  let measure;
  if (job.measure) {
    measure = await evaluate(send, `(()=>{const d=document.documentElement; const wide=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect(); return r.right>d.clientWidth+1 && r.width>0}).slice(0,8).map(e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.split(' ').join('.'):'')+' r='+Math.round(e.getBoundingClientRect().right)); return {innerWidth:innerWidth, clientWidth:d.clientWidth, scrollWidth:d.scrollWidth, scrollHeight:d.scrollHeight, theme:d.dataset.theme, mode:d.dataset.mode, wide}})()`);
    console.log('measure:', JSON.stringify(measure));
  }
  if (job.out) {
    mkdirSync(dirname(job.out), { recursive: true });
    if (job.pages) {
      // Viewport-sized shots down the page (full-page capture under mobile emulation can repeat tiles).
      const H = await evaluate(send, 'document.documentElement.scrollHeight');
      const vh = await evaluate(send, 'innerHeight');
      const step = Math.round(vh * +(job.step || 0.92));
      const n = Math.min(job.pages === true ? 99 : (+job.pages || 99), Math.ceil((H - vh) / step) + 1);
      for (let i = 0; i < n; i++) {
        await evaluate(send, `window.scrollTo({top:${i * step},behavior:'instant'}); 1`);
        await sleep(+(job.pagewait || 450));
        const shot = await send('Page.captureScreenshot', { format: 'png' });
        const name = job.out.replace(/\.png$/, `-p${String(i).padStart(2, '0')}.png`);
        writeFileSync(name, Buffer.from(shot.data, 'base64'));
      }
      console.log(`pages: ${n} from ${job.out}`);
    } else {
    let clip;
    if (job.full) {
      const { contentSize } = await send('Page.getLayoutMetrics');
      const H = Math.min(Math.ceil(contentSize.height), +(job.maxh || 7000));
      clip = { x: 0, y: 0, width: w, height: H, scale: 1 };
    }
    const shot = await send('Page.captureScreenshot', { format: job.out.endsWith('.jpg') ? 'jpeg' : 'png', quality: job.out.endsWith('.jpg') ? 82 : undefined, captureBeyondViewport: !!job.full, clip });
    writeFileSync(job.out, Buffer.from(shot.data, 'base64'));
    console.log('shot:', job.out);
    }
  }
  if (frames.length) console.log(`frames: ${frames.length} in ${frameDir}`);
  if (errors.length) console.log('page errors:', JSON.stringify(errors.slice(0, 10)));
  await send('Page.removeScriptToEvaluateOnNewDocument', { identifier: added.identifier });
  listeners.length = 0;
  await evaluate(send, 'try{sessionStorage.clear()}catch(e){}');
  await send('Page.navigate', { url: 'about:blank' });
  await sleep(150);
  return { measure, errors, ms: Date.now() - t0 };
}

// --serve DIR: a static file server for DIR inside this process (no background server to manage);
// job URLs that start with "serve:" are resolved against it, e.g. "serve:/index.html".
async function serveDir(dir) {
  const http = await import('node:http');
  const { readFile, stat } = await import('node:fs/promises');
  const { resolve, extname } = await import('node:path');
  const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.json': 'application/json', '.txt': 'text/plain' };
  const rootDir = resolve(dir);
  const server = http.createServer(async (req, res) => {
    try {
      let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
      let f = resolve(rootDir, '.' + p);
      if (!f.startsWith(rootDir)) { res.writeHead(403); return res.end(); }
      if ((await stat(f)).isDirectory()) f = resolve(f, 'index.html');
      const body = await readFile(f);
      res.writeHead(200, { 'content-type': types[extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' });
      res.end(body);
    } catch { res.writeHead(404); res.end('not found'); }
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  return { base: `http://127.0.0.1:${server.address().port}`, close: () => server.close() };
}

const args = parseArgs(process.argv.slice(2));
const jobs = args.batch ? JSON.parse(readFileSync(args.batch, 'utf8')) : [args];
const srv = args.serve ? await serveDir(args.serve) : null;
if (srv) for (const j of jobs) if (typeof j.url === 'string' && j.url.startsWith('serve:')) j.url = srv.base + j.url.slice(6);
const b = await launch();
let failed = 0;
const watchdog = setTimeout(() => { console.log('watchdog: giving up'); b.close(); process.exit(2); }, +(args.watchdog || 60000 * jobs.length + 30000));
try {
  for (const j of jobs) {
    const t = +(j.timeout || 90000);
    try {
      await Promise.race([runJob(b, j), sleep(t).then(() => { throw new Error(`job timeout ${t} ms`); })]);
    } catch (e) { failed++; console.log('job failed:', j.out || j.url, e.message); }
  }
} finally { clearTimeout(watchdog); b.close(); if (srv) srv.close(); }
process.exit(failed ? 1 : 0);
