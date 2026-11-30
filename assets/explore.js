/* The Spice Atlas: the library, flavor discovery and cooking pages. */
(function () {
  var A = window.ATLAS;
  if (!A) return;
  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function hash(key) { var m = location.hash.match(new RegExp(key + '=([a-z-]+)')); return m ? m[1] : null; }
  function setHash(v) { history.replaceState(null, '', v ? '#' + v : location.pathname); }
  function bySlug(slug) { return A.spices.filter(function (s) { return s.slug === slug; })[0]; }
  function tags(s) { return A.flavors.filter(function (f) { return s.profile[f] >= 3; }); }
  function press(buttons, fn) {
    buttons.forEach(function (b) { var on = fn(b); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
  }

  /* ---------- library ---------- */
  var results = $('[data-lib-results]');
  if (results) {
    var input = $('[data-lib-search]'), cats = $('[data-lib-cats]'), count = $('[data-lib-count]'), empty = $('[data-lib-empty]');
    var cat = '';
    A.spices.forEach(function (s) {
      s.hay = [s.name, s.botanical, s.category, s.part, s.origin.label, s.regions, s.summary, tags(s).join(' '),
        s.points.map(function (p) { return p.name + ' ' + p.country + ' ' + p.note; }).join(' '),
        s.pairings.map(function (p) { return p.name; }).join(' '),
        s.dishes.map(function (d) { return d.name; }).join(' ')].join(' ').toLowerCase();
    });
    var draw = function () {
      var words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      var hits = A.spices.filter(function (s) {
        return (!cat || s.category === cat) && words.every(function (w) { return s.hay.indexOf(w) >= 0; });
      });
      var html = '';
      A.categories.forEach(function (c) {
        var rows = hits.filter(function (s) { return s.category === c; });
        if (!rows.length) return;
        html += '<section class="lib-group"><h2>' + esc(c) + '</h2>' + rows.map(function (s) {
          return '<a class="lib-row" href="' + s.url + '">' +
            (s.thumb ? '<img src="' + esc(s.thumb) + '" alt="" loading="lazy">' : '<span class="none"></span>') +
            '<span><b>' + esc(s.name) + '</b><i>' + esc(s.botanical) + '</i></span>' +
            '<p>' + esc(s.summary) + '</p>' +
            '<small>' + esc(s.origin.label) + '<em>' + (s.full ? 'Full journey' : 'Field note') + '</em></small></a>';
        }).join('') + '</section>';
      });
      results.innerHTML = html;
      empty.hidden = hits.length > 0;
      count.textContent = hits.length === A.spices.length ? A.spices.length + ' spices on the shelf' : hits.length + ' of ' + A.spices.length + ' spices';
    };
    input.addEventListener('input', draw);
    cats.addEventListener('click', function (ev) {
      var b = ev.target.closest('button'); if (!b) return;
      cat = b.getAttribute('data-cat');
      press(cats.querySelectorAll('button'), function (x) { return x === b; });
      draw();
    });
    press(cats.querySelectorAll('button'), function (x) { return x.getAttribute('data-cat') === ''; });
    draw();
  }

  /* ---------- flavor discovery ---------- */
  var chips = $('[data-flavor-chips]');
  if (chips) {
    var out = $('[data-flavor-results]');
    var showFlavor = function (f) {
      press(chips.querySelectorAll('button'), function (b) { return b.getAttribute('data-flavor') === f; });
      if (!f) { out.innerHTML = '<p class="hint">Choose a character above to begin.</p>'; return; }
      var hits = A.spices.filter(function (s) { return s.profile[f] >= 2; }).sort(function (a, b) { return b.profile[f] - a.profile[f] || (b.full - a.full); });
      if (!hits.length) { out.innerHTML = '<p class="hint">No spice in the library leads with this yet.</p>'; return; }
      out.innerHTML = hits.map(function (s) {
        var v = s.profile[f], bars = '';
        for (var i = 1; i <= 5; i++) bars += '<i class="' + (i <= v ? 'f' : '') + '"></i>';
        var dishes = s.dishes.slice(0, 3).map(function (d) { return '<a href="' + d.url + '">' + esc(d.name) + '</a>'; }).join(', ');
        return '<div class="fr-row"><a class="name" href="' + s.url + '">' + esc(s.name) + '</a>' +
          '<span class="meter" role="img" aria-label="' + f + ' ' + v + ' of 5">' + bars + '</span>' +
          '<p>' + esc(s.summary.split('. ')[0]) + '.' + (dishes ? ' <b>Taste it in</b> ' + dishes + '.' : '') + '</p></div>';
      }).join('');
      setHash('flavor=' + f);
    };
    chips.addEventListener('click', function (ev) { var b = ev.target.closest('button'); if (b) showFlavor(b.getAttribute('data-flavor')); });

    var selS = $('[data-pair-spice]'), selI = $('[data-pair-ing]'), pout = $('[data-pair-results]');
    var ings = {};
    A.spices.forEach(function (s) {
      s.pairings.forEach(function (p) {
        var key = p.name.toLowerCase().replace(/s$/, '');
        (ings[key] = ings[key] || { name: p.name, with: [] }).with.push({ s: s, why: p.why });
      });
    });
    selS.innerHTML = '<option value="">Any spice</option>' + A.spices.map(function (s) { return '<option value="' + s.slug + '">' + esc(s.name) + '</option>'; }).join('');
    selI.innerHTML = '<option value="">Any ingredient</option>' + Object.keys(ings).sort().map(function (k) { return '<option value="' + esc(k) + '">' + esc(ings[k].name) + '</option>'; }).join('');
    var showSpice = function (slug) {
      var s = bySlug(slug);
      if (!s) { pout.innerHTML = '<p class="pair-hint">Choose a spice to see its long standing companions, or an ingredient to see which spices suit it.</p>'; return; }
      pout.innerHTML = '<div class="pr"><h3>' + esc(s.name) + '</h3><p class="sub">' + esc(s.regions) + '</p><ul class="pr-list">' +
        s.pairings.map(function (p) { return '<li><b>' + esc(p.name) + '</b><span>' + esc(p.why) + '</span></li>'; }).join('') + '</ul>' +
        (s.dishes.length ? '<h4>Where you can taste it</h4><p class="dl">' + s.dishes.map(function (d) { return '<a href="' + d.url + '">' + esc(d.name) + '</a>'; }).join('') + '</p>' : '') +
        '<p class="more"><a class="link" href="' + s.url + '">' + (s.full ? 'The full journey of ' + esc(s.name.toLowerCase()) : 'Field note on ' + esc(s.name.toLowerCase())) + '</a></p></div>';
    };
    var showIng = function (key) {
      var g = ings[key]; if (!g) return showSpice('');
      pout.innerHTML = '<div class="pr"><h3>' + esc(g.name) + '</h3><p class="sub">Spices with a tradition of meeting it</p><ul class="pr-list">' +
        g.with.map(function (w) { return '<li><b><a href="' + w.s.url + '">' + esc(w.s.name) + '</a></b><span>' + esc(w.why) + '</span></li>'; }).join('') + '</ul></div>';
    };
    selS.addEventListener('change', function () { selI.value = ''; showSpice(selS.value); if (selS.value) setHash('spice=' + selS.value); });
    selI.addEventListener('change', function () { selS.value = ''; showIng(selI.value); });
    showFlavor(hash('flavor'));
    var pre = hash('spice');
    if (pre && bySlug(pre)) { selS.value = pre; showSpice(pre); setTimeout(function () { $('#pairing').scrollIntoView(); }, 60); } else showSpice('');
  }

  /* ---------- cook ---------- */
  var cookD = $('[data-cook-dishes]');
  if (cookD) {
    var full = A.spices.filter(function (s) { return s.full; });
    var cs = $('[data-cook-spice]'), cc = $('[data-cook-course]'), rl = $('[data-cook-recipes]'), ce = $('[data-cook-empty]');
    var pick = { spice: hash('spice') || '', course: '' };
    var courses = [];
    full.forEach(function (s) { s.dishes.forEach(function (d) { if (d.course && courses.indexOf(d.course) < 0) courses.push(d.course); }); });
    cs.innerHTML = '<button type="button" data-v="">Any spice</button>' + full.map(function (s) { return '<button type="button" data-v="' + s.slug + '">' + esc(s.name) + '</button>'; }).join('');
    cc.innerHTML = '<button type="button" data-v="">Anything</button>' + courses.map(function (c) { return '<button type="button" data-v="' + esc(c) + '">' + esc(c) + '</button>'; }).join('') +
      '<button type="button" data-v="~trad">Traditional only</button>';
    var drawCook = function () {
      press(cs.querySelectorAll('button'), function (b) { return b.getAttribute('data-v') === pick.spice; });
      press(cc.querySelectorAll('button'), function (b) { return b.getAttribute('data-v') === pick.course; });
      var list = [], recs = [];
      full.forEach(function (s) {
        if (pick.spice && s.slug !== pick.spice) return;
        s.recipes.forEach(function (r) { recs.push({ s: s, r: r }); });
        s.dishes.forEach(function (d) {
          if (pick.course === '~trad' ? d.kind !== 'traditional' : (pick.course && d.course !== pick.course)) return;
          list.push({ s: s, d: d });
        });
      });
      rl.innerHTML = recs.map(function (x) {
        return '<li><a href="' + x.r.url + '"><b>' + esc(x.r.title) + '</b><em>' + esc(x.s.name) + '</em><small>' + esc(x.r.level) + ' · ' + esc(x.r.origin) + ' · ' + esc(x.r.time) + '</small></a></li>';
      }).join('');
      cookD.innerHTML = list.map(function (x) {
        var d = x.d;
        return '<a class="cd" href="' + d.url + '"><span class="ph' + (d.img ? '' : ' none') + '">' +
          (d.img ? '<img src="' + esc(d.img) + '" alt="' + esc(d.alt) + '" loading="lazy">' : '<span>' + esc(d.name) + '</span>') + '</span>' +
          '<small>' + esc(x.s.name) + ' · ' + esc(d.region) + ' · ' + (d.kind === 'traditional' ? 'Traditional' : 'Contemporary') + '</small>' +
          '<b>' + esc(d.name) + '</b><p>' + esc(d.text) + '</p></a>';
      }).join('');
      ce.hidden = list.length > 0;
      setHash(pick.spice ? 'spice=' + pick.spice : '');
    };
    cs.addEventListener('click', function (ev) { var b = ev.target.closest('button'); if (b) { pick.spice = b.getAttribute('data-v'); drawCook(); } });
    cc.addEventListener('click', function (ev) { var b = ev.target.closest('button'); if (b) { pick.course = b.getAttribute('data-v'); drawCook(); } });
    drawCook();
  }
})();
