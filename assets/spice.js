/* The Spice: navigation, reveals, chapter rail, timeline filters. */
(function () {
  var doc = document.documentElement;
  var head = document.querySelector('[data-head]');
  var hero = document.querySelector('.hero');
  var rail = document.querySelector('[data-chapters]');

  // header: clear over the hero, solid afterwards; on spice pages it steps aside for the chapter rail
  var lastY = window.scrollY;
  function onScroll() {
    var y = window.scrollY;
    var limit = hero ? hero.offsetHeight - 90 : 10;
    head.classList.toggle('solid', y > limit);
    if (rail) {
      if (y <= limit) { document.body.classList.remove('head-up'); head.classList.remove('down'); }
      else if (y > lastY + 4) { document.body.classList.remove('head-up'); head.classList.add('down'); }
      else if (y < lastY - 4) { document.body.classList.add('head-up'); head.classList.remove('down'); }
    }
    lastY = y;
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // mobile menu
  var btn = document.querySelector('.menu-btn');
  if (btn) {
    btn.addEventListener('click', function () {
      var open = document.body.classList.toggle('nav-open');
      btn.setAttribute('aria-expanded', open);
      btn.textContent = open ? 'Close' : 'Menu';
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && document.body.classList.contains('nav-open')) btn.click();
    });
  }

  // header menus: each heading opens a list of what is inside it
  var navItems = document.querySelectorAll('.nav-item.has-drop');
  function closeDrops(except) {
    navItems.forEach(function (it) {
      if (it === except) return;
      it.classList.remove('open');
      var b = it.querySelector('.nav-more'); if (b) b.setAttribute('aria-expanded', 'false');
    });
  }
  navItems.forEach(function (it) {
    var more = it.querySelector('.nav-more');
    more.addEventListener('click', function (ev) {
      ev.stopPropagation();
      var open = !it.classList.contains('open');
      closeDrops(it); it.classList.toggle('open', open); more.setAttribute('aria-expanded', open);
    });
    it.addEventListener('mouseenter', function () { closeDrops(it); });
  });
  document.addEventListener('click', function (ev) { if (!ev.target.closest('.nav-item')) closeDrops(null); });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') closeDrops(null); });
  // a menu link to a different choice on the page you are already on
  window.addEventListener('hashchange', function () {
    if (/^#(spice|flavor)=/.test(location.hash)) location.reload();
    else if (document.body.classList.contains('nav-open') && btn) btn.click();
  });

  // reveals
  var items = document.querySelectorAll('[data-reveal]');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add('in'); });
  }
  window.SpiceReveal = function (root) {
    (root || document).querySelectorAll('[data-reveal]:not(.in)').forEach(function (el) {
      if (window.IntersectionObserver && io) io.observe(el); else el.classList.add('in');
    });
  };

  // chapter rail: mark the chapter being read
  if (rail && 'IntersectionObserver' in window) {
    var links = {};
    rail.querySelectorAll('a').forEach(function (a) { links[a.getAttribute('href').slice(1)] = a; });
    var current = null;
    var so = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var a = links[en.target.id];
        if (!a || a === current) return;
        if (current) { current.classList.remove('on'); current.removeAttribute('aria-current'); }
        a.classList.add('on'); a.setAttribute('aria-current', 'true'); current = a;
        var r = a.getBoundingClientRect();
        if (r.left < 0 || r.right > window.innerWidth) rail.scrollTo({ left: a.offsetLeft - 40, behavior: 'smooth' });
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    Object.keys(links).forEach(function (id) { var s = document.getElementById(id); if (s) so.observe(s); });
  }

  // weekly features: the browser picks one of the prepared items by week number, changing each Monday.
  // Without script the first item stays visible under its plain label.
  var now = new Date();
  var day = Math.floor(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 864e5);
  var week = Math.floor((day + 3) / 7); // 1 January 1970 was a Thursday, so weeks turn over on Mondays
  var monday = new Date((day - ((day + 3) % 7)) * 864e5);
  var weekOf = 'Week of ' + monday.getUTCDate() + ' ' + ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][monday.getUTCMonth()];
  document.querySelectorAll('[data-week-pick]').forEach(function (box) {
    var list = box.querySelectorAll('[data-week-item]');
    if (!list.length) return;
    var pick = week % list.length;
    list.forEach(function (el, i) {
      el.hidden = i !== pick;
      var lab = el.querySelector('[data-week-label]');
      if (lab) lab.textContent = lab.getAttribute('data-week-label');
      var dt = el.querySelector('[data-week-date]');
      if (dt) { dt.textContent = weekOf; dt.className = 'week-date'; }
    });
    var note = box.querySelector('[data-week-note]');
    if (note) note.hidden = false;
  });

  // the stage reel on the homepage: arrow buttons step one stage at a time
  var track = document.querySelector('[data-reel-track]');
  var reelNav = document.querySelector('[data-reel-nav]');
  if (track && reelNav) {
    reelNav.hidden = false;
    var stepReel = function (dir) {
      var kids = track.children, left = track.scrollLeft, pad = kids.length ? kids[0].offsetLeft : 0, target = null;
      for (var i = 0; i < kids.length; i++) {
        var x = kids[i].offsetLeft - pad;
        if (dir > 0 && x > left + 4) { target = x; break; }
        if (dir < 0 && x < left - 4) target = x;
      }
      if (target === null) target = dir > 0 ? track.scrollWidth : 0;
      track.scrollTo({ left: target, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    };
    var sync = function () {
      var bs = reelNav.querySelectorAll('button');
      bs[0].disabled = track.scrollLeft < 4;
      bs[1].disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
    };
    reelNav.addEventListener('click', function (ev) { var b = ev.target.closest('[data-reel]'); if (b) stepReel(+b.getAttribute('data-reel')); });
    track.addEventListener('scroll', function () { window.requestAnimationFrame(sync); }, { passive: true });
    window.addEventListener('resize', sync);
    sync();
  }

  // the spice passport: kept in this browser only. If storage is unavailable, nothing is shown.
  var KEY = 'theSpicePassport';
  var store = null;
  try { localStorage.setItem(KEY + '.test', '1'); localStorage.removeItem(KEY + '.test'); store = localStorage; } catch (err) { store = null; }
  var ROOT = (document.querySelector('.wordmark') || {}).getAttribute ? document.querySelector('.wordmark').getAttribute('href').replace(/index\.html$/, '') : '';
  function readPass() { try { var v = JSON.parse(store.getItem(KEY) || '[]'); return Array.isArray(v) ? v : []; } catch (err) { return []; } }
  function writePass(list) { try { store.setItem(KEY, JSON.stringify(list)); return true; } catch (err) { return false; } }
  function has(id) { return readPass().some(function (x) { return x.id === id; }); }
  function paintStamps() {
    document.querySelectorAll('[data-stamp]').forEach(function (b) {
      var on = has(b.getAttribute('data-stamp'));
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.textContent = on ? 'Kept in my passport' : 'Keep in my passport';
    });
  }
  function escH(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function paintPassport() {
    var box = document.querySelector('[data-passport]');
    if (!box) return;
    var list = readPass(), ul = box.querySelector('[data-passport-list]');
    box.hidden = false;
    box.querySelector('[data-passport-empty]').hidden = list.length > 0;
    ul.innerHTML = list.map(function (x) {
      return '<li><a href="' + escH(ROOT + x.href) + '"><small>' + escH(x.kind) + '</small>' + escH(x.title) + '</a>' +
        '<button type="button" data-unstamp="' + escH(x.id) + '" aria-label="Remove ' + escH(x.title) + ' from your passport">Remove</button></li>';
    }).join('');
  }
  if (store) {
    document.querySelectorAll('[data-stamp]').forEach(function (b) {
      b.hidden = false;
      b.addEventListener('click', function () {
        var id = b.getAttribute('data-stamp'), list = readPass();
        if (has(id)) list = list.filter(function (x) { return x.id !== id; });
        else list.push({ id: id, title: b.getAttribute('data-title'), kind: b.getAttribute('data-kind'), href: b.getAttribute('data-href') });
        writePass(list); paintStamps(); paintPassport();
      });
    });
    var pbox = document.querySelector('[data-passport]');
    if (pbox) pbox.addEventListener('click', function (ev) {
      var r = ev.target.closest('[data-unstamp]');
      if (!r) return;
      var id = r.getAttribute('data-unstamp');
      writePass(readPass().filter(function (x) { return x.id !== id; }));
      paintStamps(); paintPassport();
      var first = pbox.querySelector('[data-unstamp]');
      if (first) first.focus();
    });
    window.addEventListener('storage', function (ev) { if (ev.key === KEY) { paintStamps(); paintPassport(); } });
    paintStamps(); paintPassport();
  }

  // the sensory opening: each aroma word shows its picture and a short explanation
  document.querySelectorAll('[data-sense]').forEach(function (sec) {
    var layers = sec.querySelectorAll('.sense-layer'), btns = sec.querySelectorAll('[data-word]');
    var says = sec.querySelectorAll('[data-say]'), cred = sec.querySelector('[data-sense-credit]');
    var current = -1;
    function load(l) {
      var im = l.querySelector('img[data-src]');
      if (!im) return;
      if (im.getAttribute('data-srcset')) im.setAttribute('srcset', im.getAttribute('data-srcset'));
      im.src = im.getAttribute('data-src'); im.removeAttribute('data-src');
    }
    function layerFor(i) { for (var k = 0; k < layers.length; k++) if (+layers[k].getAttribute('data-layer') === i) return layers[k]; return null; }
    function show(i) {
      current = i;
      var target = layerFor(i), wash = target && target.classList.contains('wash');
      if (target) load(target);
      layers.forEach(function (l) {
        var n = +l.getAttribute('data-layer');
        l.classList.toggle('on', n === i || (n === -1 && (wash || !target)));
      });
      var src = (target && !wash) ? target : layerFor(-1);
      if (cred && src) cred.innerHTML = src.getAttribute('data-credit') || '';
      btns.forEach(function (b) { b.setAttribute('aria-pressed', +b.getAttribute('data-word') === i ? 'true' : 'false'); });
      says.forEach(function (p) { p.classList.toggle('on', +p.getAttribute('data-say') === i); });
      sec.classList.toggle('worded', i >= 0);
    }
    btns.forEach(function (b) {
      var i = +b.getAttribute('data-word');
      b.addEventListener('click', function () { show(current === i ? -1 : i); });
      var warm = function () { var l = layerFor(i); if (l) load(l); };
      b.addEventListener('mouseenter', warm); b.addEventListener('focus', warm);
    });
  });

  // the life of a spice: one state at a time
  document.querySelectorAll('[data-life]').forEach(function (box) {
    var tabs = box.querySelectorAll('[data-life-step]'), panels = box.querySelectorAll('[data-life-panel]');
    tabs.forEach(function (b) {
      b.addEventListener('click', function () {
        var i = b.getAttribute('data-life-step');
        tabs.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        panels.forEach(function (p) { p.classList.toggle('on', p.getAttribute('data-life-panel') === i); });
      });
    });
  });

  // the aroma landscape: the whole room changes colour with the family
  document.querySelectorAll('[data-aroma-root]').forEach(function (root) {
    var tabs = root.querySelectorAll('[data-aroma]'), panels = root.querySelectorAll('[data-aroma-panel]');
    tabs.forEach(function (b) {
      b.addEventListener('click', function () {
        var key = b.getAttribute('data-aroma');
        tabs.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        panels.forEach(function (p) {
          var on = p.getAttribute('data-aroma-panel') === key;
          p.classList.toggle('on', on);
          if (on) {
            root.style.setProperty('--a-bg', p.getAttribute('data-bg'));
            root.style.setProperty('--a-fg', p.getAttribute('data-fg'));
            root.style.setProperty('--a-hi', p.getAttribute('data-hi'));
          }
        });
      });
    });
  });

  // timeline filters
  document.querySelectorAll('.timeline').forEach(function (tl) {
    var buttons = tl.querySelectorAll('[data-tl]');
    var empty = tl.querySelector('.tl-empty');
    buttons.forEach(function (b) {
      b.setAttribute('aria-pressed', b.classList.contains('on'));
      b.addEventListener('click', function () {
        var want = b.getAttribute('data-tl'), shown = 0;
        buttons.forEach(function (x) { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); });
        tl.querySelectorAll('.tl-item').forEach(function (li) {
          var ok = want === 'all' || li.getAttribute('data-status') === want;
          li.hidden = !ok; if (ok) { shown++; li.classList.add('in'); }
        });
        if (empty) empty.hidden = shown > 0;
      });
    });
  });
})();
