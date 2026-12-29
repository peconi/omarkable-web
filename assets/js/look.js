/* assets/js/look.js: the Lab, for every visitor (the owner, 2026-12-29).
 *
 * "Leave the Lab tab on the right, and allow even users to pop it up, and show only three settings: 'Paper Pro color
 * e-ink' (true to life), 'LCD Screen' (vibrant/fake), 'Paper (gray)'. ... On the Lab tab add a small 'Advanced'
 * button/toggle which, when clicked, lets users re-adjust saturation, contrast and all that, but on page reload always
 * reset. Add color swatches with the colors the e-ink display supports, first black, so users can click Lab, click a
 * color, and their pen/mouse cursor draws on the screen in that color ... On reload or re-visit everything resets to
 * our defaults."
 *
 * - A tab at the middle of the right edge (the Project by tab's twin) opens a small panel: three presets for every
 *   tablet screenshot on the page (the hero, every row, the figures, the lightbox), an Advanced toggle with the
 *   sliders and the pen's colors. While it is open, Tab stays inside it and Esc closes it.
 * - Until the visitor picks something, the page is exactly what site.css draws (Color: the Paper Pro color e-ink
 *   look; Paper: plain gray). A pick (a preset or a slider) sets html.look-pick and draws every screenshot that way
 *   in every look (look.css), until the page is left.
 * - The pen: the swatches pick the ink of the site's own pen (site.js: a mouse or stylus drag on any plain part of
 *   the page draws, over the screens too, and fades). Black is the pen's own ink; another color inks its strokes and
 *   its cursor. The Lab draws nothing itself and never holds a click, a swipe or a touch: a click on any screenshot
 *   opens the lightbox (the owner, 2026-12-29). Clear wipes the pen's strokes.
 * - Nothing is stored: no localStorage, sessionStorage or cookie. A reload, a new visit or a page brought back from
 *   the back/forward cache starts again at Paper Pro color e-ink, Advanced closed, the pen's own ink.
 * window.OmkLook (for tools/check-paper.py): state, open(), close(), preset(id), set(key, value), pen(id) (the ink),
 * clear(), strokes() (the page pen's), reset().
 */
(function () {
  'use strict';
  if (window.OmkLook) return;
  var d = document.documentElement;

  /* The presets. Paper Pro color e-ink is what site.css ships in the Color looks (the owner's pick in the Lab,
     2026-12-29); LCD Screen is the capture as taken; Paper (gray) is the dev Lab's gray preset as the owner set it. */
  var PRESETS = [
    ['paperpro', 'Paper Pro color e-ink', { sat: 0.55, con: 0.92, bri: 1.02, warm: 0.08, hue: 0, grain: 0.06, eink: false, levels: 16, gamma: 1 }],
    ['lcd', 'LCD Screen', { sat: 1, con: 1, bri: 1, warm: 0, hue: 0, grain: 0, eink: false, levels: 16, gamma: 1 }],
    ['gray', 'Paper (gray)', { sat: 0, con: 0.9, bri: 1.03, warm: 0.03, hue: 0, grain: 0.08, eink: true, levels: 16, gamma: 1 }]
  ];
  var DEFAULT = 'paperpro';
  var SLIDERS = [   // key, label, min, max, step, digits, unit
    ['sat', 'Saturation', 0, 1.6, 0.01, 2, ''],
    ['con', 'Contrast', 0.6, 1.4, 0.01, 2, ''],
    ['bri', 'Brightness', 0.7, 1.3, 0.01, 2, ''],
    ['warm', 'Warmth', 0, 0.5, 0.01, 2, ''],
    ['hue', 'Hue shift', -30, 30, 1, 0, 'deg'],
    ['grain', 'Paper grain', 0, 0.3, 0.01, 2, '']
  ];
  var EINK = [['levels', 'Levels', 4, 32, 1, 0, ''], ['gamma', 'Gamma', 0.6, 1.6, 0.01, 2, '']];
  /* The pen's colors: the nine writing colors reMarkable lists for the Paper Pro, black first and in its order
     (support.remarkable.com, Knowledge: Writing tools, "reMarkable Paper Pro and Paper Pro Move ... black, gray,
     white, blue, red, green, yellow, cyan, and magenta"). The product's own panel notes agree on the inks the
     Gallery 3 screen draws: black, blue, red, green, yellow and white, plus four grays (omarkable docs/hardware.md,
     Color, and docs/bridge.md, pixel mode 16). The tones are muted the way the color e-ink shows them. */
  var PENS = [
    ['black', 'Black', '#1c1c1c'], ['gray', 'Gray', '#8a8a87'], ['white', 'White', '#ffffff'],
    ['blue', 'Blue', '#2f5fb3'], ['red', 'Red', '#c8352e'], ['green', 'Green', '#3f8f45'],
    ['yellow', 'Yellow', '#e2bd22'], ['cyan', 'Cyan', '#2a9fb5'], ['magenta', 'Magenta', '#b5408e']
  ];

  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function presetValues(id) { for (var i = 0; i < PRESETS.length; i++) if (PRESETS[i][0] === id) return PRESETS[i][2]; return null; }
  function same(a, b) { return Object.keys(b).every(function (k) { return a[k] === b[k]; }); }
  var state;
  function fresh() { return { picked: false, values: clone(presetValues(DEFAULT)), open: false, advanced: false, pen: null }; }
  state = fresh();

  /* ---------------------------------------------------------------- the screenshot look */
  var einkSvg = null;
  function einkFilter(v) {
    if (!einkSvg) {
      var box = document.createElement('div');
      box.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" aria-hidden="true" focusable="false" ' +
        'style="position:absolute;width:0;height:0;overflow:hidden"><filter id="omk-eink" color-interpolation-filters="sRGB">' +
        '<feComponentTransfer><feFuncR type="gamma" amplitude="1" offset="0" exponent="1"/><feFuncG type="gamma" amplitude="1" offset="0" exponent="1"/>' +
        '<feFuncB type="gamma" amplitude="1" offset="0" exponent="1"/></feComponentTransfer>' +
        '<feComponentTransfer><feFuncR type="discrete" tableValues="0 1"/><feFuncG type="discrete" tableValues="0 1"/>' +
        '<feFuncB type="discrete" tableValues="0 1"/></feComponentTransfer></filter></svg>';
      einkSvg = box.firstChild;
      document.body.appendChild(einkSvg);
    }
    var n = Math.max(2, Math.round(v.levels)), t = [];
    for (var i = 0; i < n; i++) t.push((i / (n - 1)).toFixed(4));
    Array.prototype.forEach.call(einkSvg.querySelectorAll('[type="gamma"]'), function (f) { f.setAttribute('exponent', String(v.gamma)); });
    Array.prototype.forEach.call(einkSvg.querySelectorAll('[type="discrete"]'), function (f) { f.setAttribute('tableValues', t.join(' ')); });
  }
  var VARS = ['--lk-sat', '--lk-con', '--lk-bri', '--lk-warm', '--lk-hue', '--lk-grain', '--lk-eink'];
  function apply() {
    var v = state.values, st = d.style;
    if (!state.picked) {
      d.classList.remove('look-pick', 'look-plain', 'look-nograin');
      VARS.forEach(function (k) { st.removeProperty(k); });
      return;
    }
    d.classList.add('look-pick');
    d.classList.toggle('look-plain', v.sat === 1 && v.con === 1 && v.bri === 1 && !v.warm && !v.hue && !v.eink);
    d.classList.toggle('look-nograin', !v.grain);
    st.setProperty('--lk-sat', String(v.sat));
    st.setProperty('--lk-con', String(v.con));
    st.setProperty('--lk-bri', String(v.bri));
    st.setProperty('--lk-warm', String(v.warm));
    st.setProperty('--lk-hue', v.hue + 'deg');
    st.setProperty('--lk-grain', String(v.grain));
    if (v.eink) { einkFilter(v); st.setProperty('--lk-eink', 'url("#omk-eink")'); } else st.removeProperty('--lk-eink');
  }

  /* ---------------------------------------------------------------- the panel */
  var root = null, tab = null, card = null, more = null, adv = null, inputs = {}, outs = {}, presetBtns = {}, penBtns = {};
  function fmt(def, val) { return Number(val).toFixed(def[5]) + (def[6] ? ' ' + def[6] : ''); }
  function slider(def) {
    var row = document.createElement('label');
    row.className = 'lk-sl';
    row.innerHTML = '<span>' + def[1] + '</span><input type="range" min="' + def[2] + '" max="' + def[3] + '" step="' + def[4] +
      '"><output aria-hidden="true"></output>';
    inputs[def[0]] = row.querySelector('input'); outs[def[0]] = row.querySelector('output');
    inputs[def[0]].addEventListener('input', function () { set(def[0], parseFloat(this.value)); });
    return row;
  }
  function sync() {
    if (!root) return;
    var v = state.values;
    SLIDERS.concat(EINK).forEach(function (def) {
      inputs[def[0]].value = v[def[0]];
      outs[def[0]].textContent = fmt(def, v[def[0]]);
      inputs[def[0]].setAttribute('aria-valuetext', fmt(def, v[def[0]]));
    });
    inputs.eink.checked = !!v.eink;
    EINK.forEach(function (def) { inputs[def[0]].disabled = !v.eink; inputs[def[0]].closest('.lk-sl').classList.toggle('is-off', !v.eink); });
    PRESETS.forEach(function (p) { presetBtns[p[0]].setAttribute('aria-pressed', same(v, p[2]) ? 'true' : 'false'); });
    PENS.forEach(function (p) { penBtns[p[0]].setAttribute('aria-pressed', (state.pen || PENS[0][0]) === p[0] ? 'true' : 'false'); });
    adv.setAttribute('aria-expanded', state.advanced ? 'true' : 'false');
    more.hidden = !state.advanced;
    tab.setAttribute('aria-expanded', state.open ? 'true' : 'false');
    card.hidden = !state.open;
    root.classList.toggle('is-open', state.open);
  }
  function set(k, val) {
    state.values[k] = k === 'eink' ? !!val : val;
    state.picked = true;
    apply(); sync();
  }
  function preset(id) {
    var v = presetValues(id);
    if (!v) return;
    state.values = clone(v);
    state.picked = true;
    apply(); sync();
  }
  function focusables() {
    return Array.prototype.filter.call(root.querySelectorAll('button, input, [tabindex]:not([tabindex="-1"])'), function (el) {
      return !el.disabled && el.offsetParent !== null;
    });
  }
  function open(on) {
    state.open = on !== false;
    sync();
    if (state.open) {
      var first = root.querySelector('.lk-presets [aria-pressed="true"]') || root.querySelector('.lk-presets button');
      if (first) first.focus({ preventScroll: true });
    }
  }
  function close(refocus) {
    var inside = root && root.contains(document.activeElement);
    open(false);
    if (refocus !== false && inside) tab.focus({ preventScroll: true });
  }
  function build() {
    root = document.createElement('aside');
    root.className = 'lk';
    root.setAttribute('aria-label', 'Lab');
    root.innerHTML =
      '<button class="lk-tab" type="button" aria-expanded="false" aria-controls="lk-card"><span>Lab</span></button>' +
      '<div class="lk-card" id="lk-card" role="dialog" aria-labelledby="lk-title" hidden>' +
      '<p class="lk-head"><strong id="lk-title">Lab</strong></p>' +
      '<p class="lk-help">How the screenshots look.</p>' +
      '<div class="lk-presets" role="group" aria-label="How the screenshots look"></div>' +
      '<button class="lk-adv" type="button" aria-expanded="false" aria-controls="lk-more">Advanced</button>' +
      '<div class="lk-more" id="lk-more" hidden>' +
      '<div data-sliders></div>' +
      '<label class="lk-check"><input type="checkbox"> E-ink (posterize, gamma)</label>' +
      '<div data-eink></div>' +
      '<div class="lk-penhead"><span id="lk-pen-label">Pen</span><button class="lk-btn lk-clear" type="button">Clear</button></div>' +
      '<div class="lk-pens" role="group" aria-labelledby="lk-pen-label"></div>' +
      '<p class="lk-help lk-penhelp">Pick the pen\'s ink. Draw anywhere on the page.</p>' +
      '</div></div>';
    tab = root.querySelector('.lk-tab');
    card = root.querySelector('.lk-card');
    more = root.querySelector('.lk-more');
    adv = root.querySelector('.lk-adv');
    var pr = root.querySelector('.lk-presets');
    PRESETS.forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'lk-btn'; b.textContent = p[1]; b.setAttribute('data-preset', p[0]);
      b.addEventListener('click', function () { preset(p[0]); });
      presetBtns[p[0]] = b; pr.appendChild(b);
    });
    var sl = root.querySelector('[data-sliders]');
    SLIDERS.forEach(function (def) { sl.appendChild(slider(def)); });
    var eb = root.querySelector('[data-eink]');
    EINK.forEach(function (def) { eb.appendChild(slider(def)); });
    inputs.eink = root.querySelector('.lk-check input');
    inputs.eink.addEventListener('change', function () { set('eink', this.checked); });
    var pens = root.querySelector('.lk-pens');
    PENS.forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'lk-sw'; b.setAttribute('data-pen', p[0]);
      b.setAttribute('aria-label', p[1]); b.title = p[1];
      b.style.setProperty('--sw', p[2]);
      b.addEventListener('click', function () { pen(p[0]); });
      penBtns[p[0]] = b; pens.appendChild(b);
    });
    root.querySelector('.lk-clear').addEventListener('click', clear);
    adv.addEventListener('click', function () { state.advanced = !state.advanced; sync(); });
    var toggle = function () { if (state.open) close(); else open(true); };
    tab.addEventListener('click', function () { if (press) press.clicked = true; toggle(); });
    /* Safari on a Mac: for about 1 s after any scroll, macOS's overlay scrollbar shows and takes a press in the
       page's right 17 px (measured at 1440), most of this tab: a page down, and WebKit drops the click, though the
       tab still gets its mousedown and mouseup. So a press that goes down and up on the tab with no click after it
       toggles the card all the same, and the page stays where it was (no look change: the tab stays flush). */
    var press = null;
    var keep = function () {
      if (!press || scrollY === press.y || performance.now() >= press.until) return;
      var hs = document.documentElement.style, sb = hs.scrollBehavior;
      hs.scrollBehavior = 'auto';   /* site.css scrolls smoothly; this goes back at once */
      window.scrollTo(press.x, press.y);
      hs.scrollBehavior = sb;
    };
    tab.addEventListener('mousedown', function (e) {
      press = e.button === 0 ? { x: scrollX, y: scrollY, until: Infinity, clicked: false } : null;
    });
    document.addEventListener('mouseup', function (e) {
      var p = press;
      if (!p) return;
      if (e.button !== 0 || !tab.contains(e.target)) { press = null; return; }
      setTimeout(function () {   /* a click, when there is one, comes right after its mouseup */
        if (press !== p) return;
        if (p.clicked) { press = null; return; }
        p.until = performance.now() + 700;   /* the page down's animation, when it is still running */
        keep();
        toggle();
      }, 0);
    }, true);
    addEventListener('scroll', keep, { passive: true });
    /* the page's own pen and its drags never start on the panel */
    ['pointerdown', 'mousedown'].forEach(function (t) { root.addEventListener(t, function (e) { e.stopPropagation(); }); });
    document.body.appendChild(root);
    sync();
    /* the lightbox is a modal dialog (the rest of the page goes inert): the panel moves into it while it is open */
    var lb = document.querySelector('dialog.lightbox');
    if (lb && window.MutationObserver) {
      new MutationObserver(function () {
        var host = lb.open ? lb : document.body;
        if (root.parentNode !== host) host.appendChild(root);
      }).observe(lb, { attributes: true, attributeFilter: ['open'] });
    }
  }
  /* Tab stays in the panel while it is open; Esc closes it (before a lightbox closes). */
  document.addEventListener('keydown', function (e) {
    if (!root) return;
    if (e.key === 'Escape' && state.open) {
      e.preventDefault(); e.stopPropagation();
      close();
      return;
    }
    if (e.key !== 'Tab' || !state.open) return;
    var f = focusables();
    if (!f.length) return;
    var i = f.indexOf(document.activeElement);
    if (i === -1) { e.preventDefault(); f[0].focus(); return; }
    if (e.shiftKey && i === 0) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
  }, true);

  /* ---------------------------------------------------------------- the pen's ink */
  /* The site's own pen (site.js) draws; the Lab only picks its ink: window.omkInk.ink(color), null for the look's
     own (Black), and the pen cursor (site.css --omk-pen) in that ink. Nothing here touches pointer, touch or click
     events, so every screenshot keeps its click to enlarge and its swipe. */
  function penColor(id) { for (var i = 0; i < PENS.length; i++) if (PENS[i][0] === id) return PENS[i][2]; return null; }
  function cursorFor(color) {
    /* the site's pen cursor with its tip and body in the chosen ink */
    var edge = color.toLowerCase() === '#ffffff' ? '%23555' : '%23fff', c = encodeURIComponent(color);
    return 'url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'24\' height=\'24\' viewBox=\'0 0 24 24\'%3E' +
      '%3Cg transform=\'rotate%28-45 3 21%29\' stroke-linejoin=\'round\'%3E%3Cpath d=\'M3 21L9 18.9V23.1Z\' fill=\'' + c + '\' stroke=\'' + edge +
      '\' stroke-width=\'1.3\'/%3E%3Cpath d=\'M9 18.9H21.2A1.4 1.4 0 0 1 22.6 20.3V21.7A1.4 1.4 0 0 1 21.2 23.1H9Z\' fill=\'' + c +
      '\' stroke=\'' + edge + '\' stroke-width=\'1.3\'/%3E%3C/g%3E%3C/svg%3E")';
  }
  function pen(id) {
    state.pen = id && id !== PENS[0][0] && penColor(id) ? id : null;
    var ink = window.omkInk, c = state.pen ? penColor(state.pen) : null;
    if (ink && ink.ink) ink.ink(c);
    if (c) d.style.setProperty('--omk-pen', cursorFor(c)); else d.style.removeProperty('--omk-pen');
    sync();
  }
  function clear() { var ink = window.omkInk; if (ink && ink.clear) ink.clear(); }

  /* ---------------------------------------------------------------- start, and start again */
  function reset() {
    state = fresh();
    window.OmkLook.state = state;
    pen(null); clear();
    apply(); sync();
  }
  /* a page brought back by the back button is a new visit: our defaults again */
  window.addEventListener('pageshow', function (e) { if (e.persisted) reset(); });

  window.OmkLook = { state: state, open: function () { open(true); }, close: function () { close(); }, preset: preset, set: set,
    pen: pen, clear: clear, reset: reset,
    strokes: function () { return window.omkInk ? window.omkInk.strokes() : 0; } };

  function start() { apply(); build(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
