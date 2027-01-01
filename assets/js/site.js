/* omarkable.org: the look switch (Color / Paper, light / dark, T key), the wink, copy buttons, install tabs, the hero's carousel, the lightbox, the logo's pixels, the pen and its ink. */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'omk-theme';        /* Color or Paper */
  var MODE_KEY = 'omk-mode';    /* light or dark; unset: the system's preference */
  var LOOKS = ['color', 'paper'];
  var MODES = ['light', 'dark'];
  /* T walks all four: Color Light, Color Dark, Paper Light, Paper Dark. */
  var CYCLE = [['color', 'light'], ['color', 'dark'], ['paper', 'light'], ['paper', 'dark']];
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  var sysDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');

  /* ---------- the look: Color / Paper, light / dark ---------- */
  function current() { return root.getAttribute('data-theme') === 'paper' ? 'paper' : 'color'; }
  function currentMode() { return root.getAttribute('data-mode') === 'dark' ? 'dark' : 'light'; }
  function saved(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
  function save(key, v) { try { localStorage.setItem(key, v); } catch (e) {} }
  function paint(look, mode) {
    root.setAttribute('data-theme', look);
    root.setAttribute('data-mode', mode);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', mode === 'dark' ? '#131313' : '#ffffff');
    var cs = document.querySelector('meta[name="color-scheme"]');
    if (cs) cs.setAttribute('content', mode);
    document.querySelectorAll('[data-look]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-look') === look));
    });
    document.querySelectorAll('[data-shade]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-shade') === mode));
    });
  }
  function apply(look, mode) {
    if (look === current() && mode === currentMode()) return;
    if (document.startViewTransition && !(reduced && reduced.matches)) {
      document.startViewTransition(function () { paint(look, mode); });
    } else {
      paint(look, mode);
    }
  }
  function setLook(look) {
    if (LOOKS.indexOf(look) < 0) return;
    save(KEY, look);
    apply(look, currentMode());
  }
  function setMode(mode) {
    if (MODES.indexOf(mode) < 0) return;
    save(MODE_KEY, mode);
    apply(current(), mode);
  }
  paint(current(), currentMode());
  /* Focus on a look or light/dark button follows the choice, so an unchosen button never keeps a ring that reads
     as chosen: a button focused by a pointer drops its focus when T switches the look; one reached by the keyboard
     hands its focus to the newly chosen button of its own group. */
  var lastDown = 0;
  document.querySelectorAll('[data-look], [data-shade]').forEach(function (b) {
    b.addEventListener('pointerdown', function () { lastDown = Date.now(); });
    b.addEventListener('focus', function () { b.omkViaPointer = Date.now() - lastDown < 800; });
    b.addEventListener('click', function () {
      if (b.hasAttribute('data-look')) setLook(b.getAttribute('data-look'));
      else setMode(b.getAttribute('data-shade'));
    });
  });
  document.addEventListener('keydown', function (e) {
    if (e.defaultPrevented || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key !== 't' && e.key !== 'T') return;
    var t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
    var at = 0;
    CYCLE.forEach(function (c, i) { if (c[0] === current() && c[1] === currentMode()) at = i; });
    var next = CYCLE[(at + 1) % CYCLE.length];
    var focused = document.activeElement;
    var attr = focused && focused.hasAttribute ? (focused.hasAttribute('data-look') ? 'data-look' :
      focused.hasAttribute('data-shade') ? 'data-shade' : null) : null;
    var viaPointer = attr && focused.omkViaPointer;
    save(KEY, next[0]);
    save(MODE_KEY, next[1]);
    apply(next[0], next[1]);
    if (attr) {
      if (viaPointer) focused.blur();
      else {
        var chosen = focused.parentNode.querySelector('[' + attr + '="' + (attr === 'data-look' ? next[0] : next[1]) + '"]');
        if (chosen) chosen.focus();
      }
    }
  });
  /* Another tab changed the look: follow it. */
  window.addEventListener('storage', function (e) {
    if (e.key !== KEY && e.key !== MODE_KEY) return;
    var m = saved(MODE_KEY);
    paint(saved(KEY) === 'paper' ? 'paper' : 'color',
          m === 'dark' || m === 'light' ? m : (sysDark && sysDark.matches ? 'dark' : 'light'));
  });
  /* No light/dark chosen yet: follow the system when it changes (a Mac turning dark at sunset). */
  if (sysDark) {
    var onSys = function () {
      var m = saved(MODE_KEY);
      if (m !== 'dark' && m !== 'light') apply(current(), sysDark.matches ? 'dark' : 'light');
    };
    if (sysDark.addEventListener) sysDark.addEventListener('change', onSys);
    else if (sysDark.addListener) sysDark.addListener(onSys);
  }

  /* ---------- the Project by tab: hover (mouse), click, tap, Enter or Space opens it; Escape or a click outside closes ---------- */
  var sp = document.querySelector('[data-sp-tab]');
  if (sp) {
    var spBtn = sp.querySelector('.sp-tab-btn');
    var pinned = false;
    var setSp = function (open) {
      sp.classList.toggle('is-open', open);
      spBtn.setAttribute('aria-expanded', String(open));
      if (!open) pinned = false;
    };
    spBtn.addEventListener('click', function () {
      var open = !(sp.classList.contains('is-open') && pinned);
      setSp(open);
      pinned = open;
    });
    var hovering = false;
    sp.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { hovering = true; setSp(true); } });
    sp.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') { hovering = false; if (!pinned) setSp(false); } });
    /* The card shows itself once per browser session (the owner, 2026-12-27: it "advertises us sooner"): a moment
       after the page loads it opens for about 4 s, then closes. It never takes focus and lays nothing over the page
       (a click anywhere goes through and closes it). A visitor who opens it meanwhile (a click or tap on the tab, the
       mouse over it, focus inside) keeps it open. Reduced motion: it simply shows and hides (no slide, see the CSS).
       A page opened in a background tab waits until it is seen. sessionStorage remembers it for the session. */
    var PEEK_KEY = 'omk-sp-peek', PEEK_DELAY = 600, PEEK_MS = 4000;
    var spCard = sp.querySelector('.sp-card');
    /* It shows itself only where the open card has room beside the logo (the owner, 2026-12-29: "do not expand
       project on mobile devices. It covers the logo ... Only if enough room then auto expand"): never below 600 px
       wide, and never when the open card's box, with 16 px to spare, would meet the header or a logo (the header's
       mark and name, the hero's mark and wordmark, the footer's mark). Measured when it would open and again on any
       scroll or resize while it shows; a tap on the tab opens it everywhere as before. */
    var SP_MIN_W = 600, SP_ROOM = 16;
    var spFits = function () {
      if (window.innerWidth < SP_MIN_W) return false;
      var c = spCard.getBoundingClientRect();
      if (!c.width || !c.height) return false;
      /* the closed card sits 10 px left of where it opens (its slide): measure out to the open edge */
      var l = 0, t = c.top - SP_ROOM, r = c.right + 10 + SP_ROOM, b = c.bottom + SP_ROOM;
      var avoid = document.querySelectorAll('header, .brand, .lockup .mark-box, .lockup .wordmark');
      for (var i = 0; i < avoid.length; i++) {
        var a = avoid[i].getBoundingClientRect();
        if (a.width && a.height && a.left < r && a.right > l && a.top < b && a.bottom > t) return false;
      }
      return true;
    };
    var peekCheck = function () {
      if (!sp.classList.contains('is-peek') || pinned || hovering || sp.contains(document.activeElement)) return;
      if (!spFits()) { sp.classList.remove('is-peek'); setSp(false); }
    };
    window.addEventListener('scroll', peekCheck, { passive: true });
    window.addEventListener('resize', peekCheck);
    var peekSeen = '1';
    try { peekSeen = sessionStorage.getItem(PEEK_KEY); } catch (e) {}
    var peek = function () {
      if (sp.classList.contains('is-open')) return;   /* the visitor got there first */
      if (!spFits()) return;   /* no room beside the logo: the tab stays closed (a later page may have room) */
      try { sessionStorage.setItem(PEEK_KEY, '1'); } catch (e) {}
      setSp(true);
      sp.classList.add('is-peek');
      setTimeout(function () {
        if (!sp.classList.contains('is-peek')) return;
        sp.classList.remove('is-peek');
        if (pinned || hovering || sp.contains(document.activeElement)) return;
        setSp(false);
      }, PEEK_MS);
    };
    if (!peekSeen) {
      var whenSeen = function () {
        if (document.hidden) return;
        document.removeEventListener('visibilitychange', whenSeen);
        setTimeout(peek, PEEK_DELAY);
      };
      document.addEventListener('visibilitychange', whenSeen);
      whenSeen();
    }
    /* A swipe toward the left edge closes the open card at once on a touch screen or with a pen (the owner,
       2026-12-29: "users can swipe on mobile and tablets to dismiss it without waiting for it auto-hides"). The first
       10 px decide: mostly sideways is a swipe (the card follows the finger, leftward only), mostly up or down is the
       page's own scroll (touch-action: pan-y in the CSS, the browser then cancels the pointer). Let go past 30 px and
       it slides out and closes; short of that it springs back. A swipe never follows a link in the card. Reduced
       motion: the card does not follow, it simply closes past 30 px. */
    var SWIPE_PX = 30, SWIPE_DECIDE = 10;
    var sw = null, swipedAt = 0;
    var swipeReset = function () {
      sp.classList.remove('is-swiping');
      spCard.style.transform = ''; spCard.style.opacity = '';
    };
    spCard.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' || !sp.classList.contains('is-open')) return;
      sw = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, axis: '' };
    });
    spCard.addEventListener('pointermove', function (e) {
      if (!sw || e.pointerId !== sw.id) return;
      var dx = e.clientX - sw.x, dy = e.clientY - sw.y;
      if (!sw.axis) {
        if (Math.abs(dx) < SWIPE_DECIDE && Math.abs(dy) < SWIPE_DECIDE) return;
        sw.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
        if (sw.axis === 'y') { sw = null; return; }   /* the page scrolls; the card stays */
        sp.classList.add('is-swiping');
        try { spCard.setPointerCapture(e.pointerId); } catch (err) {}
      }
      sw.dx = Math.min(0, dx);
      if (!(reduced && reduced.matches)) {
        spCard.style.transform = 'translateX(' + sw.dx + 'px)';
        spCard.style.opacity = String(Math.max(0.35, 1 + sw.dx / (spCard.offsetWidth || 280)));
      }
    });
    var swipeEnd = function (e) {
      if (!sw || e.pointerId !== sw.id) return;
      var s = sw; sw = null;
      if (s.axis !== 'x') return;
      swipedAt = Date.now();
      if (s.dx > -SWIPE_PX || e.type === 'pointercancel') { swipeReset(); return; }   /* springs back (the CSS transition) */
      if (reduced && reduced.matches) { swipeReset(); sp.classList.remove('is-peek'); setSp(false); return; }
      sp.classList.remove('is-swiping');
      spCard.style.transform = 'translateX(calc(-100% - 40px))';
      spCard.style.opacity = '0';
      sp.classList.remove('is-peek');
      setSp(false);
      setTimeout(function () { if (!sp.classList.contains('is-open')) swipeReset(); }, 220);
    };
    spCard.addEventListener('pointerup', swipeEnd);
    spCard.addEventListener('pointercancel', swipeEnd);
    spCard.addEventListener('click', function (e) {
      if (Date.now() - swipedAt < 500) { e.preventDefault(); e.stopPropagation(); }
    }, true);
    sp.addEventListener('focusout', function (e) { if (e.relatedTarget && !sp.contains(e.relatedTarget)) setSp(false); });
    document.addEventListener('click', function (e) { if (!sp.contains(e.target)) setSp(false); });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || !sp.classList.contains('is-open')) return;
      var inside = sp.contains(document.activeElement);
      setSp(false);
      if (inside) spBtn.focus();
    });
  }

  /* ---------- the wink: once on load (CSS), again on hover or tap ---------- */
  var mark = document.querySelector('[data-wink]');
  var trigger = document.querySelector('[data-wink-trigger]');
  if (mark && trigger) {
    var busy = !(reduced && reduced.matches);
    var lastEnd = 0;
    mark.addEventListener('animationend', function (e) {
      if (e.animationName === 'omk-chevron') { busy = false; lastEnd = Date.now(); }
    });
    /* No animation can run (reduced motion): never wait for one. */
    if (!busy) mark.classList.remove('first');
    var wink = function () {
      if (busy || (reduced && reduced.matches) || Date.now() - lastEnd < 250) return;
      busy = true;
      mark.classList.remove('wink', 'first');
      void mark.getBoundingClientRect();
      mark.classList.add('wink');
    };
    trigger.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') wink(); });
    trigger.addEventListener('click', wink);
    /* Safety: if animationend never fires (tab hidden on load), free the wink after a while. */
    setTimeout(function () { busy = false; }, 2600);
  }

  /* ---------- copy buttons ---------- */
  var status = document.querySelector('[data-copy-status]');
  function copyFallback(text) {
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (err) { ok = false; }
      document.body.removeChild(ta);
      ok ? resolve() : reject(new Error('copy refused'));
    });
  }
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(function () { return copyFallback(text); });
    }
    return copyFallback(text);
  }
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    var label = btn.querySelector('[data-copy-label]');
    var timer;
    btn.addEventListener('click', function () {
      var src = document.querySelector(btn.getAttribute('data-copy'));
      if (!src) return;
      copyText(src.textContent.trim()).then(function () {
        label.textContent = 'Copied';
        btn.classList.add('done');
        if (status) status.textContent = 'Copied: ' + src.textContent.trim();
        clearTimeout(timer);
        timer = setTimeout(function () { label.textContent = 'Copy'; btn.classList.remove('done'); }, 1800);
      }, function () {
        label.textContent = 'Select it';
        var r = document.createRange(); r.selectNodeContents(src);
        var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      });
    });
  });

  /* ---------- install tabs (Light / Full) ---------- */
  document.querySelectorAll('[role="tablist"]').forEach(function (list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    function select(tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute('aria-selected', String(on));
        t.tabIndex = on ? 0 : -1;
        var panel = document.getElementById(t.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
      if (focus) tab.focus();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t, false); });
      t.addEventListener('keydown', function (e) {
        var n = null;
        if (e.key === 'ArrowRight') n = tabs[(i + 1) % tabs.length];
        else if (e.key === 'ArrowLeft') n = tabs[(i - 1 + tabs.length) % tabs.length];
        else if (e.key === 'Home') n = tabs[0];
        else if (e.key === 'End') n = tabs[tabs.length - 1];
        if (n) { e.preventDefault(); select(n, true); }
      });
    });
    select(tabs.filter(function (t) { return t.getAttribute('aria-selected') === 'true'; })[0] || tabs[0], false);
  });

  /* ---------- swipes: a horizontal touch or pen drag of 40 px or more ---------- */
  function onSwipe(el, fn) {
    var x0 = null, y0 = 0, id = null;
    el.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse') return;
      x0 = e.clientX; y0 = e.clientY; id = e.pointerId;
    });
    el.addEventListener('pointerup', function (e) {
      if (x0 === null || e.pointerId !== id) return;
      var dx = e.clientX - x0, dy = e.clientY - y0;
      x0 = null;
      if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy) * 1.3) {
        el.setAttribute('data-swiped', '1');
        setTimeout(function () { el.removeAttribute('data-swiped'); }, 400);
        fn(dx < 0 ? 1 : -1);
      }
    });
    el.addEventListener('pointercancel', function () { x0 = null; });
    /* A swipe is not a click: the tap that ends it must not open the lightbox. */
    el.addEventListener('click', function (e) {
      if (el.getAttribute('data-swiped')) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
  }
  function typing(t) {
    return t && t.getAttribute && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.getAttribute('role') === 'tab');
  }
  function dotsFor(holder, n, label, go) {
    holder.textContent = '';
    var list = [];
    for (var i = 0; i < n; i++) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dot-btn';
      b.setAttribute('aria-label', label(i));
      (function (k) { b.addEventListener('click', function () { go(k); }); })(i);
      holder.appendChild(b);
      list.push(b);
    }
    return list;
  }
  function chevron(dir) {
    return '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="' +
      (dir < 0 ? 'M15 5l-7 7 7 7' : 'M9 5l7 7-7 7') +
      '" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }

  /* ---------- a picture that fails to load tries again: a dropped connection (a busy server, a phone between
     networks) left tablets empty on the releases page, so a failed picture asks again up to three times, a little
     later each time, with ?r=N so the browser does not reuse the failed answer. ---------- */
  var retryImg = function (im) {
    if (!im || im.tagName !== 'IMG') return;
    var n = +(im.getAttribute('data-retry') || 0);
    if (n >= 3) return;
    im.setAttribute('data-retry', n + 1);
    var again = function (url) { return url.replace(/\?r=\d+$/, '') + '?r=' + (n + 1); };
    setTimeout(function () {
      var set = im.getAttribute('srcset');
      if (set) im.setAttribute('srcset', set.split(',').map(function (c) {
        var p = c.trim().split(/\s+/);
        p[0] = again(p[0]);
        return p.join(' ');
      }).join(', '));
      if (im.getAttribute('src')) im.setAttribute('src', again(im.getAttribute('src')));
    }, [600, 1500, 3000][n]);
  };
  document.addEventListener('error', function (e) { retryImg(e.target); }, true);
  /* one that failed before this script ran (complete, with no pixels) */
  document.querySelectorAll('img[src]').forEach(function (im) { if (im.complete && !im.naturalWidth) retryImg(im); });

  /* ---------- carousels: one drawn tablet whose screen changes (the hero and each feature) ---------- */
  var decks = [];
  function makeDeck(deck) {
    var link = deck.querySelector('[data-deck-link]');
    var imgs = Array.prototype.slice.call(deck.querySelectorAll('.deck-img'));
    var cap = deck.querySelector('figcaption');
    var prev = deck.querySelector('.deck-arrow.prev');
    var next = deck.querySelector('.deck-arrow.next');
    var dotsEl = deck.querySelector('.deck-dots');
    var at = 0;
    if (!imgs.length) return { el: deck, go: function () {}, at: function () { return 0; }, imgs: imgs };
    var hydrate = function (i) {
      var im = imgs[(i + imgs.length) % imgs.length];
      if (im.getAttribute('data-src')) {
        im.setAttribute('srcset', im.getAttribute('data-srcset') || '');
        im.setAttribute('src', im.getAttribute('data-src'));
        im.removeAttribute('data-src');
        im.removeAttribute('data-srcset');
      }
    };
    var dots = [];
    var show = function (i) {
      at = (i + imgs.length) % imgs.length;
      hydrate(at); hydrate(at + 1); hydrate(at - 1);
      imgs.forEach(function (im, k) {
        var on = k === at;
        im.classList.toggle('is-on', on);
        im.setAttribute('aria-hidden', on ? 'false' : 'true');
      });
      dots.forEach(function (d, k) { if (k === at) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current'); });
      link.setAttribute('href', imgs[at].getAttribute('data-big'));
      /* a portrait capture (releases.html: the tablet upright) turns the drawn tablet with it */
      link.classList.toggle('portrait', +imgs[at].getAttribute('height') > +imgs[at].getAttribute('width'));
      cap.innerHTML = imgs[at].getAttribute('data-caption');
    };
    var d = { el: deck, go: function (step) { show(at + step); }, at: function () { return at; }, imgs: imgs };
    if (imgs.length > 1) {
      dots = dotsFor(dotsEl, imgs.length, function (i) { return 'Screenshot ' + (i + 1) + ' of ' + imgs.length; }, function (k) { show(k); });
      prev.innerHTML = chevron(-1); next.innerHTML = chevron(1);
      prev.hidden = false; next.hidden = false; dotsEl.hidden = false;
      prev.addEventListener('click', function () { d.go(-1); });
      next.addEventListener('click', function () { d.go(1); });
      onSwipe(link, d.go);
      deck.classList.add('is-live');
    }
    show(0);
    return d;
  }
  document.querySelectorAll('[data-deck]').forEach(function (el) { decks.push(makeDeck(el)); });
  function deckOf(el) {
    for (var i = 0; i < decks.length; i++) if (decks[i].el === el) return decks[i];
    return null;
  }
  /* Arrow keys move the carousel nearest the middle of the screen, when nothing else wants them. */
  document.addEventListener('keydown', function (e) {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || typing(e.target)) return;
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    if (document.querySelector('dialog[open]')) return;
    var best = null, bestDist = Infinity, mid = window.innerHeight / 2;
    decks.forEach(function (d) {
      if (d.imgs.length < 2) return;
      var r = d.el.getBoundingClientRect();
      if (r.bottom < 80 || r.top > window.innerHeight - 80) return;
      var dist = Math.abs((r.top + r.bottom) / 2 - mid);
      if (dist < bestDist) { best = d; bestDist = dist; }
    });
    if (!best) return;
    e.preventDefault();
    best.go(e.key === 'ArrowLeft' ? -1 : 1);
  });

  /* ---------- lightbox: the screenshot in the drawn tablet, bigger, with its set ---------- */
  var box = document.querySelector('.lightbox');
  if (box && typeof box.showModal === 'function') {
    box.insertAdjacentHTML('afterbegin',
      '<div class="lb-stage">' +
      '<button class="deck-arrow lb-prev" type="button" aria-label="Previous screenshot">' + chevron(-1) + '</button>' +
      '<div class="tablet lb-tablet"><span class="screen"><img alt=""></span></div>' +
      '<button class="deck-arrow lb-next" type="button" aria-label="Next screenshot">' + chevron(1) + '</button>' +
      '</div><div class="deck-dots lb-dots" role="group" aria-label="Choose a screenshot"></div>' +
      '<p class="lb-caption" aria-live="polite"></p>');
    var frame = box.querySelector('.lb-tablet');
    var big = frame.querySelector('img');
    var lbCap = box.querySelector('.lb-caption');
    var lbDotsEl = box.querySelector('.lb-dots');
    var opener = null, set = [], pos = 0, lbDots = [];
    /* A set is the carousel the screenshot belongs to, or every other zoomable screenshot on the page. */
    var setOf = function (a) {
      var deckEl = a.hasAttribute('data-deck-link') ? a.closest('[data-deck]') : null;
      var out = [];
      if (deckEl) {
        deckEl.querySelectorAll('.deck-img').forEach(function (im) {
          out.push({ href: im.getAttribute('data-big'), alt: im.alt, w: +im.getAttribute('width'), h: +im.getAttribute('height'),
                     cap: im.getAttribute('data-caption') });
        });
        return out;
      }
      var seen = {};
      document.querySelectorAll('a.zoom:not([data-deck-link])').forEach(function (z) {
        var href = z.getAttribute('href');
        if (seen[href]) return;
        seen[href] = true;
        var im = z.querySelector('img');
        var fc = z.closest('figure') && z.closest('figure').querySelector('figcaption');
        out.push({ href: href, alt: im ? im.alt : '', w: im ? +im.getAttribute('width') : 4, h: im ? +im.getAttribute('height') : 3,
                   cap: fc ? fc.innerHTML : '' });
      });
      return out;
    };
    var paintBox = function (i) {
      pos = (i + set.length) % set.length;
      var it = set[pos];
      frame.classList.toggle('portrait', it.h > it.w);
      big.src = it.href;
      big.alt = it.alt;
      lbCap.innerHTML = it.cap;
      lbDots.forEach(function (d, k) { if (k === pos) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current'); });
      var many = set.length > 1;
      box.querySelector('.lb-prev').hidden = !many;
      box.querySelector('.lb-next').hidden = !many;
      lbDotsEl.hidden = !many;
    };
    document.querySelectorAll('a.zoom').forEach(function (a) {
      a.addEventListener('click', function (e) {
        if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
        e.preventDefault();
        opener = a;
        set = setOf(a);
        if (!set.length) return;
        var start = 0, href = a.getAttribute('href');
        set.forEach(function (it, k) { if (it.href === href) start = k; });
        lbDots = dotsFor(lbDotsEl, set.length, function (k) { return 'Screenshot ' + (k + 1) + ' of ' + set.length; }, paintBox);
        paintBox(start);
        box.classList.add('lb-on');
        box.showModal();
      });
    });
    box.querySelector('.lb-prev').addEventListener('click', function () { paintBox(pos - 1); });
    box.querySelector('.lb-next').addEventListener('click', function () { paintBox(pos + 1); });
    onSwipe(frame, function (step) { paintBox(pos + step); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { e.preventDefault(); paintBox(pos - 1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); paintBox(pos + 1); }
    });
    var close = function () { box.close(); };
    box.querySelector('.lightbox-close').addEventListener('click', close);
    box.addEventListener('click', function (e) { if (e.target === box) close(); });
    box.addEventListener('close', function () {
      big.removeAttribute('src');
      /* Back in a carousel, show the screenshot the visitor ended on. */
      var od = opener && opener.hasAttribute('data-deck-link') ? deckOf(opener.closest('[data-deck]')) : null;
      if (od) od.go(pos - od.at());
      /* Focus goes back without scrolling, as a dialog's own close does (HTML: "the viewport should not be scrolled"):
         the visitor clicked the opener where it is. A scroll here also shows macOS's overlay scrollbar for about 1 s,
         and Safari gives a press there to the scrollbar (a page down, no click), right where the Lab tab sits. */
      if (opener) opener.focus({ preventScroll: true });
    });
  }

  /* ---------- the logo's pixels (the owner, 2026-12-28, after omarchy.org) ---------- */
  /* On load the mark and the lettering settle in cell by cell, the bottom rows first, each cell dropping a few
     cells into place: a mask of grid cells over each SVG, taken away again once they have landed. The cells are
     the SVG's own grid (the mark's 80 units, the lettering's pixels two by two), found by drawing its shapes
     small on a canvas, one canvas pixel per cell. Reduced motion: nothing moves (the head script never sets fx). */
  var SVGNS = 'http://www.w3.org/2000/svg';
  function inkCells(svg, cell) {
    var vb = svg.viewBox && svg.viewBox.baseVal;
    if (!vb || !vb.width || typeof Path2D === 'undefined') return null;
    var cols = Math.ceil(vb.width / cell), rows = Math.ceil(vb.height / cell);
    var c = document.createElement('canvas');
    c.width = cols; c.height = rows;
    var g = c.getContext('2d');
    if (!g) return null;
    g.setTransform(1 / cell, 0, 0, 1 / cell, -vb.x / cell, -vb.y / cell);
    var shapes = svg.querySelectorAll('path, circle');
    for (var i = 0; i < shapes.length; i++) {
      var el = shapes[i], p;
      if (el.tagName.toLowerCase() === 'circle') {
        p = new Path2D();
        p.arc(+el.getAttribute('cx'), +el.getAttribute('cy'), +el.getAttribute('r'), 0, Math.PI * 2);
      } else {
        p = new Path2D(el.getAttribute('d'));
      }
      if (/-line\b/.test(el.getAttribute('class') || '')) {
        g.lineWidth = parseFloat(getComputedStyle(el).strokeWidth) || 80;
        g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke(p);
      } else {
        g.fill(p, el.getAttribute('fill-rule') === 'evenodd' ? 'evenodd' : 'nonzero');
      }
    }
    var px = g.getImageData(0, 0, cols, rows).data, out = [];
    for (var y = 0; y < rows; y++) for (var x = 0; x < cols; x++) if (px[(y * cols + x) * 4 + 3] > 24) out.push([x, y]);
    return { cells: out, rows: rows, x0: vb.x, y0: vb.y, w: vb.width, h: vb.height };
  }
  function settleIn(svg, cell, spread) {
    var r = inkCells(svg, cell);
    if (!r || !r.cells.length) return;
    var id = 'px-' + Math.random().toString(36).slice(2, 9);
    var mask = document.createElementNS(SVGNS, 'mask');
    mask.setAttribute('id', id);
    mask.setAttribute('maskUnits', 'userSpaceOnUse');
    mask.setAttribute('x', r.x0 - r.w); mask.setAttribute('y', r.y0 - r.h);
    mask.setAttribute('width', r.w * 3); mask.setAttribute('height', r.h * 3);
    var last = 0;
    r.cells.forEach(function (c) {
      var rect = document.createElementNS(SVGNS, 'rect');
      rect.setAttribute('x', r.x0 + c[0] * cell - 1); rect.setAttribute('y', r.y0 + c[1] * cell - 1);
      rect.setAttribute('width', cell + 2); rect.setAttribute('height', cell + 2);
      rect.setAttribute('fill', '#fff');
      rect.setAttribute('class', 'px-cell');
      var delay = (r.rows - 1 - c[1]) / r.rows * spread + Math.random() * spread * 0.6;
      last = Math.max(last, delay);
      rect.style.animationDelay = delay.toFixed(3) + 's';
      rect.style.setProperty('--fall', -(cell * (2 + Math.floor(Math.random() * 4))) + 'px');
      mask.appendChild(rect);
    });
    /* the mask goes on the SVG's own top-level shapes: nothing is moved in the DOM, so the wink's CSS animations
       keep their timing */
    var defs = document.createElementNS(SVGNS, 'defs');
    defs.appendChild(mask);
    var tops = Array.prototype.filter.call(svg.children, function (el) { return el.tagName.toLowerCase() !== 'defs'; });
    svg.appendChild(defs);
    tops.forEach(function (el) { el.setAttribute('mask', 'url(#' + id + ')'); });
    setTimeout(function () {
      tops.forEach(function (el) { el.removeAttribute('mask'); });
      svg.removeChild(defs);
    }, Math.round((last + 0.34) * 1000) + 120);
  }
  if (root.classList.contains('fx-wait')) {
    try {
      var lockMark = document.querySelector('.lockup .mark');
      var lockWord = document.querySelector('.wordmark .wm-letters');
      if (lockMark) settleIn(lockMark, 80, 0.32);
      if (lockWord) settleIn(lockWord, 100, 0.4);
    } catch (e) { /* the logo simply shows */ }
    root.classList.remove('fx-wait');
  }

  /* A light field of pixels in the hero's side margins: two small canvases (one CSS pixel per canvas pixel, drawn
     crisp), squares on a 20 px grid, denser toward the page's edges and lower down, never over the hero's words,
     buttons, note or tablet. They fade in on load; then now and then a few of them shimmer. Green in Color, ink in
     Paper (so gray only), redrawn when the look changes. Reduced motion: the same field, still. Runs only while the
     hero is on screen and the tab is visible, at about 15 frames a second. */
  var hero = document.querySelector('.hero');
  var heroIn = hero && hero.querySelector('.hero-in');
  if (hero && heroIn && document.createElement('canvas').getContext) {
    var still = !!(reduced && reduced.matches);
    var CELL = 20, SQ = 8;
    var sides = ['px-l', 'px-r'].map(function (cls) {
      var c = document.createElement('canvas');
      c.className = 'px-field ' + cls;
      c.setAttribute('aria-hidden', 'true');
      hero.insertBefore(c, hero.firstChild);
      return { c: c, g: c.getContext('2d'), dots: [], w: 0 };
    });
    hero.classList.add('px-host');
    var tones = ['#000', '#000'], fieldT0 = 0, fieldRaf = 0, fieldLast = 0, onScreen = true, twinkles = [], nextTw = 0;
    var heroW = 0, heroH = 0;
    /* the same squares at the same places each time the field is laid out: a hash of the cell, not Math.random */
    var hash = function (x, y, k) { var v = Math.sin(x * 12.9898 + y * 78.233 + k * 37.719) * 43758.5453; return v - Math.floor(v); };
    var readTones = function () {
      var s = getComputedStyle(root);
      tones = [s.getPropertyValue('--pen').trim() || '#000', s.getPropertyValue('--accent').trim() || '#000'];
      if (current() === 'paper') {   /* the ink, made a true gray (Paper Dark's ink is a touch warm) */
        var m = (s.getPropertyValue('--ink').trim() || '#000').match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i), v = 0;
        if (m) {
          var h = m[1].length === 3 ? m[1].replace(/./g, '$&$&') : m[1];
          v = Math.round((parseInt(h.slice(0, 2), 16) + parseInt(h.slice(2, 4), 16) + parseInt(h.slice(4, 6), 16)) / 3);
        }
        tones = ['rgb(' + v + ',' + v + ',' + v + ')', 'rgb(' + v + ',' + v + ',' + v + ')'];
      }
    };
    var layoutField = function () {
      var hr = hero.getBoundingClientRect();
      heroW = Math.round(hr.width); heroH = Math.round(hr.height);
      /* what the squares keep clear of: every block of the hero's column, the note, with 16 px to spare */
      var keep = [];
      Array.prototype.forEach.call(heroIn.children, function (el) { keep.push(el.getBoundingClientRect()); });
      var note = hero.querySelector('.hero-note');
      if (note && note.getClientRects().length) keep.push(note.getBoundingClientRect());
      var minL = heroW, maxR = 0;
      keep.forEach(function (k) { if (k.width) { minL = Math.min(minL, k.left - hr.left); maxR = Math.max(maxR, k.right - hr.left); } });
      var bandL = Math.floor(Math.max(0, minL - 16) / CELL) * CELL;
      var bandR = Math.floor(Math.max(0, heroW - maxR - 16) / CELL) * CELL;
      var H = Math.min(heroH, 2400);
      [[sides[0], bandL, 0], [sides[1], bandR, heroW - bandR]].forEach(function (a) {
        var sd = a[0], bw = a[1], off = a[2];
        sd.dots = []; sd.w = bw;
        sd.c.width = Math.max(1, bw); sd.c.height = Math.max(1, H);
        sd.c.style.width = bw + 'px'; sd.c.style.height = H + 'px';
        sd.c.hidden = bw < 2 * CELL;
        if (sd.c.hidden) return;
        for (var y = CELL; y < H - CELL; y += CELL) {
          for (var x = 0; x < bw; x += CELL) {
            var edge = sd === sides[0] ? x / bw : 1 - (x + CELL) / bw;   /* 0 at the page's edge, 1 inward */
            var p = 0.2 * Math.pow(1 - edge, 1.6) * (0.4 + 0.6 * Math.min(1, y / (H * 0.75)));
            var gx = Math.round((off + x) / CELL), gy = Math.round(y / CELL);
            if (hash(gx, gy, 1) >= p) continue;
            var sx = x + (CELL - SQ) / 2, sy = y + (CELL - SQ) / 2;
            var ax = hr.left + off + sx, ay = hr.top + sy;
            var clear = keep.every(function (k) {
              return ax + SQ < k.left - 16 || ax > k.right + 16 || ay + SQ < k.top - 16 || ay > k.bottom + 16;
            });
            if (!clear) continue;
            sd.dots.push({ x: sx, y: sy, a: 0.1 + hash(gx, gy, 2) * 0.22, t: hash(gx, gy, 3) < 0.5 ? 0 : 1, at: hash(gx, gy, 4) * 1100 });
          }
        }
      });
    };
    var drawField = function (now) {
      var age = still ? 1e9 : now - fieldT0;
      sides.forEach(function (sd) {
        if (sd.c.hidden) return;
        sd.g.clearRect(0, 0, sd.c.width, sd.c.height);
        sd.dots.forEach(function (d) {
          var a = d.a * Math.max(0, Math.min(1, (age - d.at) / 320));
          if (d.tw) {
            var k = (now - d.tw) / 1500;
            if (k >= 1) d.tw = 0; else a = Math.min(0.85, a * (1 + 2.2 * Math.sin(Math.PI * k)));
          }
          if (a <= 0.004) return;
          sd.g.globalAlpha = a;
          sd.g.fillStyle = tones[d.t];
          sd.g.fillRect(d.x, d.y, SQ, SQ);
        });
        sd.g.globalAlpha = 1;
      });
    };
    var tick = function (now) {
      fieldRaf = 0;
      if (!onScreen || document.hidden) return;
      if (now - fieldLast >= 66) {
        fieldLast = now;
        if (now - fieldT0 > 1400 && now >= nextTw) {
          /* two or three squares at a time, a new one every half second or so */
          var all = sides[0].dots.concat(sides[1].dots).filter(function (d) { return !d.tw; });
          if (all.length) all[Math.floor(Math.random() * all.length)].tw = now;
          nextTw = now + 380 + Math.random() * 520;
        }
        drawField(now);
      }
      fieldRaf = requestAnimationFrame(tick);
    };
    var startField = function () { if (!still && !fieldRaf) fieldRaf = requestAnimationFrame(tick); };
    readTones();
    layoutField();
    fieldT0 = performance.now();
    drawField(fieldT0);
    startField();
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; if (onScreen) startField(); }).observe(hero);
    }
    document.addEventListener('visibilitychange', function () { if (!document.hidden) startField(); });
    new MutationObserver(function () { readTones(); drawField(performance.now()); })
      .observe(root, { attributes: true, attributeFilter: ['data-theme', 'data-mode'] });
    var lastW = window.innerWidth, resizeT = 0;
    window.addEventListener('resize', function () {
      clearTimeout(resizeT);
      resizeT = setTimeout(function () {
        var hr = hero.getBoundingClientRect();
        if (window.innerWidth === lastW && Math.abs(hr.height - heroH) < 40) return;
        lastW = window.innerWidth;
        layoutField(); drawField(performance.now() + 1e6);
      }, 180);
    });
    /* fonts and pictures can move the hero's blocks after the first layout */
    window.addEventListener('load', function () { layoutField(); drawField(still ? 0 : performance.now()); });
    window.omkField = { sides: sides };   /* for tools/check-paper.py */
  }

  /* ---------- the pen: a stylus cursor, and ink on any plain part of the page (the owner, 2026-12-28) ---------- */
  /* Where a mouse is the main pointer, html.ink shows a small pen as the cursor (site.css), the hand on links and
     buttons, zoom-in on screenshots and the I-beam over words. A drag with the mouse or a pen that starts on the
     page itself (not on a link, button, field, code, a screenshot or a word) draws ink on a transparent canvas
     over the window. Smooth strokes: each point eases toward the pointer (input smoothing), the width follows
     the pen's pressure or, for a mouse, the speed (faster is thinner), both ends taper, and the outline is
     drawn with curves through the midpoints. The ink is the look's own (black on light, light gray on dark), or
     the color picked in the Lab's swatches (look.js, until the page is left), and it fades after a few seconds,
     so the page never stays scribbled on. Touch never draws (it scrolls as always);
     the keyboard is untouched; a click without a drag still clicks. */
  var fineQ = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)');
  var inkMouse = !!(fineQ && fineQ.matches);
  var setInkClass = function () { inkMouse = !!(fineQ && fineQ.matches); root.classList.toggle('ink', inkMouse); };
  setInkClass();
  if (fineQ) { if (fineQ.addEventListener) fineQ.addEventListener('change', setInkClass); else if (fineQ.addListener) fineQ.addListener(setInkClass); }
  var NO_INK = 'a[href], button, input, textarea, select, label, summary, [role="button"], [role="tab"], ' +
    '[tabindex]:not([tabindex="-1"]), [contenteditable="true"], [contenteditable=""], dialog, .tablet, .sp-tab, ' +
    '[data-wink-trigger], video, iframe, object, embed, img';
  var CODE = 'pre, code, kbd, .term';
  var overText = function (x, y) {
    var node = null, off = 0, r0;
    if (document.caretPositionFromPoint) {
      r0 = document.caretPositionFromPoint(x, y);
      if (r0) { node = r0.offsetNode; off = r0.offset; }
    } else if (document.caretRangeFromPoint) {
      r0 = document.caretRangeFromPoint(x, y);
      if (r0) { node = r0.startContainer; off = r0.startOffset; }
    }
    if (!node || node.nodeType !== 3 || !node.length) return false;
    var rg = document.createRange();
    for (var i = Math.max(0, off - 1); i <= Math.min(node.length - 1, off); i++) {
      rg.setStart(node, i); rg.setEnd(node, i + 1);
      var rs = rg.getClientRects();
      for (var k = 0; k < rs.length; k++) {
        var b = rs[k];
        if (x >= b.left - 2 && x <= b.right + 2 && y >= b.top - 3 && y <= b.bottom + 3) return true;
      }
    }
    return false;
  };
  /* 'ui' (its own cursor, never ink), 'text' (a word or code: the I-beam, a drag selects) or 'ink' */
  var inkAt = function (t, x, y) {
    if (!t || !t.closest) return 'ui';
    if (t.closest(CODE)) return t.closest('a[href], button') ? 'ui' : 'text';
    if (t.closest(NO_INK)) return 'ui';
    return overText(x, y) ? 'text' : 'ink';
  };
  var hoverRaf = 0, hoverEv = null;
  document.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'touch' || e.buttons || inkStroke) return;
    hoverEv = e;
    if (hoverRaf) return;
    hoverRaf = requestAnimationFrame(function () {
      hoverRaf = 0;
      var ev = hoverEv;
      if (!ev) return;
      var onText = inkAt(ev.target, ev.clientX, ev.clientY) === 'text';
      if (onText !== root.hasAttribute('data-ink-at')) {
        if (onText) root.setAttribute('data-ink-at', 'text'); else root.removeAttribute('data-ink-at');
      }
    });
  }, { passive: true });

  var inkCv = null, inkG = null, inkDpr = 1, inkStrokes = [], inkStroke = null, inkRaf = 0, inkSwallow = 0, inkPick = null, inkLast = '';
  var HOLD = 2600, FADE = 1400, SIZE = 3.8;
  var inkLayer = function () {
    if (!inkCv) {
      inkCv = document.createElement('canvas');
      inkCv.className = 'ink-layer';
      inkCv.setAttribute('aria-hidden', 'true');
      document.body.appendChild(inkCv);
      inkG = inkCv.getContext('2d');
      window.addEventListener('resize', function () { sizeInk(); drawInk(performance.now()); });
    }
    sizeInk();
  };
  var sizeInk = function () {
    inkDpr = Math.min(2, window.devicePixelRatio || 1);
    var w = Math.round(window.innerWidth * inkDpr), h = Math.round(window.innerHeight * inkDpr);
    if (inkCv.width !== w || inkCv.height !== h) { inkCv.width = w; inkCv.height = h; }
  };
  var addPoint = function (s, x, y, pressure, t) {
    if (!s.pts.length) { s.sx = x; s.sy = y; } else { s.sx += (x - s.sx) * 0.45; s.sy += (y - s.sy) * 0.45; }
    var last = s.pts[s.pts.length - 1];
    var d = last ? Math.hypot(s.sx - last.x, s.sy - last.y) : 0;
    if (last && d < 0.75) return;
    var target;
    if (s.pen && pressure > 0 && pressure !== 0.5) { s.real = true; target = pressure; }
    else if (s.real) target = s.p;
    else target = last ? Math.max(0.2, Math.min(1, 1.05 - 0.45 * d / Math.max(1, t - last.t))) : 0.75;
    s.p = last ? s.p + (target - s.p) * (s.real ? 0.5 : 0.22) : target;
    s.len += d;
    s.pts.push({ x: s.sx, y: s.sy, p: s.p, t: t, l: s.len });
  };
  var radii = function (s, done) {
    var out = [];
    for (var i = 0; i < s.pts.length; i++) {
      var q = s.pts[i];
      var r = SIZE / 2 * (s.real ? 0.25 + 1.0 * q.p : 0.45 + 0.75 * q.p);
      var a = Math.min(1, q.l / 10), b = done ? Math.min(1, (s.len - q.l) / 14) : 1;
      r *= (0.35 + 0.65 * (1 - (1 - a) * (1 - a))) * (0.3 + 0.7 * (1 - (1 - b) * (1 - b)));
      out.push(Math.max(0.35, r));
    }
    return out;
  };
  var curveThrough = function (g, pts) {
    for (var i = 1; i < pts.length - 1; i++) {
      g.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2);
    }
    g.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
  };
  var paintStroke = function (g, s, done) {
    var P = s.pts, n = P.length;
    if (!n) return;
    var R = radii(s, done), i;
    g.fillStyle = s.color;
    if (n < 3) {
      g.beginPath();
      for (i = 0; i < n; i++) { g.moveTo(P[i].x + R[i], P[i].y); g.arc(P[i].x, P[i].y, R[i], 0, Math.PI * 2); }
      g.fill();
      return;
    }
    var L = [], Rt = [], ang = [];
    for (i = 0; i < n; i++) {
      var a = P[Math.max(0, i - 1)], b = P[Math.min(n - 1, i + 1)];
      var dx = b.x - a.x, dy = b.y - a.y, m = Math.hypot(dx, dy) || 1, nx = -dy / m, ny = dx / m;
      L.push([P[i].x + nx * R[i], P[i].y + ny * R[i]]);
      Rt.push([P[i].x - nx * R[i], P[i].y - ny * R[i]]);
      ang.push(Math.atan2(ny, nx));
    }
    g.beginPath();
    g.moveTo(L[0][0], L[0][1]);
    curveThrough(g, L);
    g.arc(P[n - 1].x, P[n - 1].y, R[n - 1], ang[n - 1], ang[n - 1] + Math.PI, true);   /* the round end */
    curveThrough(g, Rt.slice().reverse());
    g.arc(P[0].x, P[0].y, R[0], ang[0] + Math.PI, ang[0], true);                       /* the round start */
    g.closePath();
    g.fill();
    /* sharp turns: a round joint, so the outline never pinches */
    for (i = 1; i < n - 1; i++) {
      var ux = P[i].x - P[i - 1].x, uy = P[i].y - P[i - 1].y, vx = P[i + 1].x - P[i].x, vy = P[i + 1].y - P[i].y;
      var c = (ux * vx + uy * vy) / ((Math.hypot(ux, uy) * Math.hypot(vx, vy)) || 1);
      if (c < 0.3) { g.beginPath(); g.arc(P[i].x, P[i].y, R[i], 0, Math.PI * 2); g.fill(); }
    }
  };
  /* A finished stroke is drawn once into a small canvas of its own; fading only changes how strongly it is laid
     over the page. */
  var bake = function (s) {
    var R = radii(s, true), x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    s.pts.forEach(function (q, i) {
      x0 = Math.min(x0, q.x - R[i]); y0 = Math.min(y0, q.y - R[i]); x1 = Math.max(x1, q.x + R[i]); y1 = Math.max(y1, q.y + R[i]);
    });
    x0 = Math.floor(x0 - 2); y0 = Math.floor(y0 - 2); x1 = Math.ceil(x1 + 2); y1 = Math.ceil(y1 + 2);
    var c = document.createElement('canvas');
    c.width = Math.max(1, Math.round((x1 - x0) * inkDpr)); c.height = Math.max(1, Math.round((y1 - y0) * inkDpr));
    var g = c.getContext('2d');
    g.setTransform(inkDpr, 0, 0, inkDpr, -x0 * inkDpr, -y0 * inkDpr);
    paintStroke(g, s, true);
    s.img = { c: c, x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  };
  var drawInk = function (now) {
    inkRaf = 0;
    if (!inkCv) return;
    inkG.setTransform(1, 0, 0, 1, 0, 0);
    inkG.clearRect(0, 0, inkCv.width, inkCv.height);
    inkG.setTransform(inkDpr, 0, 0, inkDpr, -window.scrollX * inkDpr, -window.scrollY * inkDpr);
    inkStrokes = inkStrokes.filter(function (s) {
      var age = now - s.done, a = age < HOLD ? 1 : 1 - (age - HOLD) / FADE;
      if (a <= 0) return false;
      inkG.globalAlpha = a;
      inkG.drawImage(s.img.c, s.img.x, s.img.y, s.img.w, s.img.h);
      return true;
    });
    inkG.globalAlpha = 1;
    if (inkStroke) paintStroke(inkG, inkStroke, false);
    if (inkStroke || inkStrokes.length) inkRaf = requestAnimationFrame(drawInk);
  };
  var inkLoop = function () { if (!inkRaf) inkRaf = requestAnimationFrame(drawInk); };
  var addEvent = function (s, e) {
    var list = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    if (!list || !list.length) list = [e];
    for (var i = 0; i < list.length; i++) {
      var c = list[i];
      addPoint(s, c.clientX + window.scrollX, c.clientY + window.scrollY, c.pressure, c.timeStamp || performance.now());
    }
    if (!s.moved && Math.hypot(e.clientX - s.x0, e.clientY - s.y0) > 3) s.moved = true;
  };
  document.addEventListener('pointerdown', function (e) {
    if (inkStroke || e.button !== 0 || e.isPrimary === false) return;
    if (!(e.pointerType === 'pen' || (e.pointerType === 'mouse' && inkMouse))) return;
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || document.querySelector('dialog[open]')) return;
    if (inkAt(e.target, e.clientX, e.clientY) !== 'ink') return;
    e.preventDefault();
    var sel = window.getSelection && window.getSelection();
    if (sel && sel.rangeCount && !sel.isCollapsed) sel.removeAllRanges();
    inkLayer();
    inkStroke = { id: e.pointerId, pen: e.pointerType === 'pen', real: false, pts: [], sx: 0, sy: 0, p: 0.75, len: 0,
                  x0: e.clientX, y0: e.clientY, moved: false,
                  color: inkPick || getComputedStyle(root).getPropertyValue('--ink').trim() || '#000' };
    root.classList.add('inking');
    addEvent(inkStroke, e);
    inkLoop();
  });
  window.addEventListener('pointermove', function (e) {
    if (!inkStroke || e.pointerId !== inkStroke.id) return;
    addEvent(inkStroke, e);
  });
  var endInk = function (e) {
    if (!inkStroke || (e && e.pointerId !== undefined && e.pointerId !== inkStroke.id)) return;
    var s = inkStroke;
    inkStroke = null;
    root.classList.remove('inking');
    if (e && e.clientX !== undefined && s.moved) {   /* catch up with where the pointer let go */
      var last = s.pts[s.pts.length - 1], x = e.clientX + window.scrollX, y = e.clientY + window.scrollY;
      if (last && Math.hypot(x - last.x, y - last.y) > 0.75) {
        s.len += Math.hypot(x - last.x, y - last.y);
        s.pts.push({ x: x, y: y, p: last.p, t: last.t + 8, l: s.len });
      }
    }
    if (s.moved && s.pts.length) {
      inkSwallow = Date.now();
      bake(s);
      s.done = performance.now();
      inkStrokes.push(s);
      inkLast = s.color;
    }
    inkLoop();
  };
  window.addEventListener('pointerup', endInk);
  window.addEventListener('pointercancel', endInk);
  window.addEventListener('blur', function () { endInk(null); });
  /* the click that ends a stroke clicks nothing; a click without a drag goes through as always, and so does any
     click after a new press (a stroke with a stylus ends with no click: its guard must not take the next tap) */
  document.addEventListener('pointerdown', function () { inkSwallow = 0; }, true);
  document.addEventListener('click', function (e) {
    if (inkSwallow && Date.now() - inkSwallow < 400) { inkSwallow = 0; e.preventDefault(); e.stopPropagation(); }
  }, true);
  document.addEventListener('dragstart', function (e) { if (inkStroke) e.preventDefault(); });
  document.addEventListener('selectstart', function (e) { if (inkStroke) e.preventDefault(); });
  /* iPad and Apple Pencil: Safari scrolls with the pencil unless its touch is held back; fingers still scroll. */
  if (navigator.maxTouchPoints > 0) {
    document.addEventListener('touchstart', function (e) {
      var t = e.touches[0];
      if (e.touches.length === 1 && t && t.touchType === 'stylus' &&
          inkAt(document.elementFromPoint(t.clientX, t.clientY), t.clientX, t.clientY) === 'ink') e.preventDefault();
    }, { passive: false });
  }

  /* ---------- a link to a section lands on it (index.html#faq, guide.html#switch, a shared link) ---------- */
  /* The browser's own jump to #section is not enough on a fresh load: under the page's smooth scrolling it is a
     smooth scroll, and the pictures loading stop it short (index.html#faq from the header ended about 700 px down,
     the section 13778 px down). So it lands here at once, again when the page has loaded (pictures above may move
     it) and once more a moment later, and never after the visitor has scrolled, clicked, touched or pressed a key.
     Back, forward and reload keep the browser's own place. Nothing is stored or sent. */
  (function () {
    var nav = performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
    if (nav && nav.type !== 'navigate') return;
    var h = '';
    try { h = decodeURIComponent(location.hash.slice(1)); } catch (e) { return; }
    var el = h ? document.getElementById(h) : null;
    if (!el) return;
    var moved = false;
    ['wheel', 'touchstart', 'keydown', 'mousedown'].forEach(function (t) {
      window.addEventListener(t, function () { moved = true; }, { once: true, passive: true });
    });
    var go = function () { if (!moved) el.scrollIntoView({ block: 'start', behavior: 'instant' }); };
    go();
    if (document.readyState === 'complete') setTimeout(go, 400);
    else window.addEventListener('load', function () { go(); setTimeout(go, 400); }, { once: true });
  })();

  /* for the Lab (look.js: ink(color) picks the ink, null for the look's own; clear() wipes the strokes) and for
     tools/check-paper.py (color() is the last stroke's ink) */
  window.omkInk = { strokes: function () { return inkStrokes.length + (inkStroke ? 1 : 0); }, at: inkAt,
                    color: function () { return inkLast; },
                    ink: function (c) { inkPick = c || null; },
                    clear: function () { inkStrokes.length = 0; inkLoop(); } };
})();
