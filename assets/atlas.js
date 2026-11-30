/* The Spice Atlas: navigation, reveals, chapter rail, timeline filters. */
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
