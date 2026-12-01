/* The Spice: maps. Drawn with d3 from Natural Earth outlines, styled as an old chart. */
(function () {
  var A = window.SPICE;
  var ROOT = document.currentScript ? document.currentScript.src.replace(/assets\/map\.js.*$/, '') : '';
  var cache = {};
  var KIND = { origin: 'Origin', historic: 'Historic centre', modern: 'Grown today' };
  var SEA = /\b(sea|ocean|gulf|strait|bay|channel|atlantic|pacific|cape|passage)\b/i;

  function world(res) {
    if (!cache[res]) {
      cache[res] = fetch('https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-' + res + '.json')
        .then(function (r) { if (!r.ok) throw new Error('map data'); return r.json(); });
    }
    return cache[res];
  }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function create(el, opt) {
    if (!window.d3 || !window.topojson) { el.innerHTML = '<p class="map-msg">The map could not be loaded. The places are listed alongside.</p>'; return null; }
    var W = 960, H = Math.round(W * (el.clientHeight / Math.max(el.clientWidth, 1) || 0.625));
    var pts = opt.points || [], routes = opt.routes || [];
    var svg = d3.select(el).append('svg').attr('viewBox', '0 0 ' + W + ' ' + H).attr('preserveAspectRatio', 'xMidYMid slice').attr('aria-hidden', 'true');
    var root = svg.append('g');
    var gBase = root.append('g'), gRoutes = root.append('g'), gLabels = root.append('g'), gPts = root.append('g');
    var tip = d3.select(el).append('div').attr('class', 'map-tip');
    var msg = d3.select(el).append('p').attr('class', 'map-msg').text('Drawing the map');
    el.insertAdjacentHTML('beforeend', '<svg class="compass" viewBox="0 0 60 60" aria-hidden="true"><circle cx="30" cy="30" r="20" fill="none" stroke="#6B5E4C" stroke-width=".8"/><circle cx="30" cy="30" r="15" fill="none" stroke="#6B5E4C" stroke-width=".4"/><path d="M30 6 L33.5 30 L30 54 L26.5 30Z" fill="#6B5E4C"/><path d="M6 30 L30 27 L54 30 L30 33Z" fill="none" stroke="#6B5E4C" stroke-width=".8"/><text x="30" y="5" text-anchor="middle" font-family="Cormorant Garamond,serif" font-size="8" fill="#4A433C">N</text></svg>');

    // projection: the whole world, or fitted to the places that matter
    var coords = pts.map(function (p) { return [p.lon, p.lat]; });
    routes.forEach(function (r) { (r.points || []).forEach(function (p) { coords.push([p[1], p[0]]); }); });
    var lons = coords.map(function (c) { return c[0]; });
    var span = lons.length ? Math.max.apply(null, lons) - Math.min.apply(null, lons) : 360;
    var proj = d3.geoNaturalEarth1();
    if (opt.world || span > 170 || !coords.length) {
      proj.fitExtent([[10, 14], [W - 10, H - 14]], { type: 'Sphere' });
      if (H / W < 0.5) proj.fitWidth(W - 20, { type: 'Sphere' }).translate([W / 2, H / 2 + 20]);
    } else {
      var mid = (Math.max.apply(null, lons) + Math.min.apply(null, lons)) / 2;
      proj.rotate([-mid, 0]);
      var mp = { type: 'MultiPoint', coordinates: coords };
      proj.fitExtent([[W * 0.14, H * 0.16], [W * 0.86, H * 0.84]], mp);
      var maxScale = 1500;
      if (proj.scale() > maxScale) {
        var b = d3.geoBounds(mp), c = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2];
        proj.scale(maxScale); var p0 = proj(c), tr = proj.translate();
        proj.translate([tr[0] + W / 2 - p0[0], tr[1] + H / 2 - p0[1]]);
      }
    }
    var path = d3.geoPath(proj);
    var k = 1, features = [];

    gBase.append('path').attr('class', 'sphere').attr('d', path({ type: 'Sphere' }));
    gBase.append('path').attr('class', 'graticule').attr('d', path(d3.geoGraticule().step([15, 15])()));

    function unscale() {
      gPts.selectAll('g.pt').attr('transform', function (d) { return 'translate(' + d.x + ',' + d.y + ') scale(' + 1 / k + ')'; });
      gLabels.selectAll('text').attr('transform', function (d) { return 'translate(' + d.x + ',' + d.y + ') scale(' + 1 / k + ')'; });
    }

    var zoom = d3.zoom().scaleExtent([1, 14]).translateExtent([[0, 0], [W, H]])
      .filter(function (ev) {
        if (opt.fixed) return false;
        if (ev.type === 'wheel') return !!opt.wheel || ev.ctrlKey || ev.metaKey;
        if (ev.type === 'touchstart') return ev.touches.length > 1 || !!opt.wheel;
        return !ev.button;
      })
      .on('zoom', function (ev) { k = ev.transform.k; root.attr('transform', ev.transform); unscale(); layoutLabels(); });
    svg.call(zoom).on('dblclick.zoom', null);
    if (!opt.wheel) svg.style('touch-action', 'pan-y');

    if (!opt.fixed) {
      var ui = d3.select(el).append('div').attr('class', 'map-ui');
      ui.append('button').attr('type', 'button').attr('aria-label', 'Zoom in').text('+').on('click', function () { svg.transition().duration(350).call(zoom.scaleBy, 1.7); });
      ui.append('button').attr('type', 'button').attr('aria-label', 'Zoom out').text('−').on('click', function () { svg.transition().duration(350).call(zoom.scaleBy, 1 / 1.7); });
    }

    // routes
    var routeSel = gRoutes.selectAll('path').data(routes).enter().append('path').attr('class', 'route')
      .attr('d', function (r) { return path({ type: 'LineString', coordinates: (r.points || []).map(function (p) { return [p[1], p[0]]; }) }); });

    // labels and points
    var labels = [];
    routes.forEach(function (r, ri) {
      (r.points || []).forEach(function (p) {
        if (!p[2]) return;
        var xy = proj([p[1], p[0]]); if (!xy) return;
        labels.push({ x: xy[0], y: xy[1], text: p[2], sea: SEA.test(p[2]), route: ri, spice: r.spice });
      });
    });
    var stops = labels.filter(function (l) { return !l.sea; });
    if (opt.routeLabels === false) labels = [];
    gRoutes.selectAll('circle').data(stops).enter().append('circle').attr('class', 'stop')
      .attr('cx', function (d) { return d.x; }).attr('cy', function (d) { return d.y; }).attr('r', 3)
      .attr('fill', '#F6F0E1').attr('stroke', '#A9502F').attr('stroke-width', 1.4).attr('vector-effect', 'non-scaling-stroke');

    var pdata = pts.map(function (p, i) { var xy = proj([p.lon, p.lat]) || [-99, -99]; return Object.assign({}, p, { i: i, x: xy[0], y: xy[1] }); });
    if (opt.labels !== false) pdata.forEach(function (p) { labels.push({ x: p.x, y: p.y, text: p.name, pt: p.i, spice: p.spice }); });

    var ptSel = gPts.selectAll('g.pt').data(pdata).enter().append('g')
      .attr('class', function (d) { return 'pt k-' + d.kind; }).attr('tabindex', opt.fixed ? null : 0).attr('role', 'button')
      .attr('aria-label', function (d) { return d.name + ', ' + (KIND[d.kind] || '') + (d.spiceName ? ', ' + d.spiceName : ''); });
    ptSel.each(function (d) {
      var gsel = d3.select(this);
      gsel.append('circle').attr('r', 13).attr('fill', 'transparent');
      if (d.kind === 'origin') gsel.append('rect').attr('class', 'shape').attr('x', -5).attr('y', -5).attr('width', 10).attr('height', 10).attr('transform', 'rotate(45)').attr('fill', d.color || 'var(--accent)');
      else if (d.kind === 'historic') gsel.append('circle').attr('class', 'shape').attr('r', 5).attr('fill', '#F6F0E1').attr('stroke', d.color || 'var(--accent)').attr('style', 'stroke:' + (d.color || 'var(--accent)') + ';stroke-width:2.4px');
      else gsel.append('circle').attr('class', 'shape').attr('r', 4.6).attr('fill', '#2F4A3A');
    });

    function showTip(d) {
      if (!d) { tip.html(''); return; }
      tip.html('<small>' + esc(KIND[d.kind] || '') + (d.spiceName ? ' · ' + esc(d.spiceName) : '') + '</small><b>' + esc(d.name) + (d.country ? ', ' + esc(d.country) : '') + '</b>' + esc(d.note || ''));
    }
    function select(i, quiet) {
      ptSel.classed('on', function (d) { return d.i === i; });
      var d = pdata[i]; showTip(d);
      if (d && opt.onPoint && !quiet) opt.onPoint(d);
    }
    ptSel.on('mouseenter', function (ev, d) { showTip(d); })
      .on('mouseleave', function () { var on = gPts.select('g.pt.on'); showTip(on.empty() ? null : on.datum()); })
      .on('click', function (ev, d) { ev.stopPropagation(); select(d.i); })
      .on('keydown', function (ev, d) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); select(d.i); } });

    var lblSel = gLabels.selectAll('text').data(labels).enter().append('text')
      .attr('class', function (d) { return 'lbl' + (d.sea ? ' sea' : ''); })
      .attr('font-size', function (d) { return d.sea ? 11 : 14.5; })
      .attr('text-anchor', function (d) { return d.sea ? 'middle' : 'start'; })
      .attr('dx', function (d) { return d.sea ? 0 : 9; }).attr('dy', function (d) { return d.sea ? -8 : 4.5; })
      .text(function (d) { return d.sea ? d.text.toUpperCase() : d.text; });

    var visible = function () { return true; };
    function layoutLabels() {
      // hide a label when it would sit on top of one already placed
      var placed = [];
      lblSel.each(function (d) {
        var show = visible(d);
        if (show) {
          var w = d.text.length * (d.sea ? 8 : 7.2) / k, h = 16 / k;
          var x0 = d.sea ? d.x - w / 2 : d.x + 9 / k, y0 = d.y - h;
          var box = [x0, y0, x0 + w, y0 + h * 1.4];
          for (var j = 0; j < placed.length; j++) {
            var q = placed[j];
            if (box[0] < q[2] && box[2] > q[0] && box[1] < q[3] && box[3] > q[1]) { show = false; break; }
          }
          if (show) placed.push(box);
        }
        this.style.display = show ? '' : 'none';
      });
    }
    unscale(); layoutLabels();

    world(opt.res || '50m').then(function (topo) {
      features = topojson.feature(topo, topo.objects.countries).features.filter(function (f) { return f.id !== '010'; });
      gBase.append('path').attr('class', 'land-glow').attr('d', path(topojson.merge(topo, topo.objects.countries.geometries.filter(function (g) { return g.id !== '010'; }))));
      var cs = gBase.selectAll('path.country').data(features).enter().append('path').attr('class', 'country').attr('d', path);
      if (opt.onCountry) {
        cs.on('click', function (ev, f) { gBase.selectAll('path.country').classed('sel', function (x) { return x === f; }); opt.onCountry(f); });
        cs.append('title').text(function (f) { return f.properties.name; });
      }
      msg.remove();
    }).catch(function () {
      msg.text('The map outlines could not be loaded. Check your connection and reload. The places are listed alongside.');
    });

    svg.on('click', function () { if (opt.onClear) opt.onClear(); });

    return {
      select: select,
      features: function () { return features; },
      clearCountry: function () { gBase.selectAll('path.country').classed('sel', false); },
      filter: function (fn, labelFn) {
        ptSel.classed('dim', function (d) { return !fn(d); }).attr('tabindex', function (d) { return fn(d) ? 0 : -1; });
        routeSel.classed('dim', function (r) { return !fn({ spice: r.spice, kind: 'routes', route: true }); });
        gRoutes.selectAll('circle.stop').style('display', function (d) { return fn({ spice: d.spice, kind: 'routes', route: true }) ? '' : 'none'; });
        visible = labelFn || function () { return true; };
        layoutLabels();
      },
      fit: function (list) {
        if (!list || !list.length) { svg.transition().duration(700).call(zoom.transform, d3.zoomIdentity); return; }
        var xs = list.map(function (p) { return p.x; }), ys = list.map(function (p) { return p.y; });
        var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
        var s = Math.max(1, Math.min(7, 0.72 / Math.max((x1 - x0) / W, (y1 - y0) / H, 0.02)));
        svg.transition().duration(800).call(zoom.transform, d3.zoomIdentity.translate(W / 2, H / 2).scale(s).translate(-(x0 + x1) / 2, -(y0 + y1) / 2));
      },
      points: pdata
    };
  }

  function bySlug(slug) { return A.spices.filter(function (s) { return s.slug === slug; })[0]; }
  function allPoints(kinds) {
    var out = [];
    A.spices.forEach(function (s) {
      s.points.forEach(function (p) {
        if (kinds && kinds.indexOf(p.kind) < 0) return;
        out.push(Object.assign({}, p, { spice: s.slug, spiceName: s.name, color: '#A9502F' }));
      });
    });
    return out;
  }
  function hashValue(key) { var m = location.hash.match(new RegExp(key + '=([a-z-]+)')); return m ? m[1] : null; }

  function start(el) {
    var kind = el.getAttribute('data-map'), s = bySlug(el.getAttribute('data-slug'));
    if (kind === 'land' && s) {
      var list = el.parentNode.querySelectorAll('[data-point]');
      var m = create(el, { points: s.points, onPoint: function (d) { mark(d.i); } });
      var mark = function (i) { list.forEach(function (b) { b.classList.toggle('on', +b.getAttribute('data-point') === i); }); };
      list.forEach(function (b) {
        var i = +b.getAttribute('data-point');
        b.addEventListener('click', function () { if (m) m.select(i, true); mark(i); });
        b.addEventListener('mouseenter', function () { if (m) m.select(i, true); });
      });
    } else if (kind === 'journey' && s) {
      create(el, { routes: s.routes.map(function (r) { return Object.assign({ spice: s.slug }, r); }) });
    } else if (kind === 'preview') {
      var pr = [];
      A.spices.forEach(function (s) { s.routes.forEach(function (r) { pr.push(Object.assign({ spice: s.slug }, r)); }); });
      var pm = create(el, { points: allPoints(['origin']), routes: pr, routeLabels: false, world: true, res: '110m', fixed: true, labels: true,
        onPoint: function (d) { location.href = ROOT + 'map.html#spice=' + d.spice; } });
      d3.select(el).selectAll('text.lbl').text(function (d) { var p = pm.points[d.pt]; return p ? p.spiceName : d.text; });
    } else if (kind === 'world') {
      worldMap(el);
    }
  }

  function worldMap(el) {
    var detail = document.querySelector('[data-wm-detail]');
    var listEl = document.querySelector('[data-wm-list]');
    var layers = { origin: true, modern: true, routes: true };
    var chosen = null;
    var routes = [];
    A.spices.forEach(function (s) { s.routes.forEach(function (r) { routes.push(Object.assign({ spice: s.slug }, r)); }); });
    var m = create(el, { points: allPoints(), routes: routes, world: true, wheel: true,
      onPoint: function (d) { choose(d.spice, d); },
      onCountry: country });
    if (!m) return;

    listEl.innerHTML = A.spices.map(function (s) {
      return '<li><button type="button" data-s="' + s.slug + '"><b>' + esc(s.name) + '</b><small>' + esc(s.origin.label) + '</small></button></li>';
    }).join('');
    listEl.addEventListener('click', function (ev) { var b = ev.target.closest('button'); if (b) choose(b.getAttribute('data-s') === chosen ? null : b.getAttribute('data-s')); });

    function layerOn(d) { return d.route ? layers.routes : (d.kind === 'modern' ? layers.modern : layers.origin); }
    function apply() {
      m.filter(function (d) { return layerOn(d) && (!chosen || d.spice === chosen); },
        function (l) { return !!chosen && l.spice === chosen && (l.pt != null ? layerOn(m.points[l.pt]) : layers.routes); });
      listEl.querySelectorAll('button').forEach(function (b) { b.classList.toggle('on', b.getAttribute('data-s') === chosen); b.setAttribute('aria-pressed', b.getAttribute('data-s') === chosen); });
    }
    function choose(slug, pt) {
      chosen = slug; m.clearCountry(); apply();
      if (!slug) { detail.innerHTML = ''; m.fit(null); history.replaceState(null, '', location.pathname); return; }
      var s = bySlug(slug);
      var mine = m.points.filter(function (p) { return p.spice === slug; });
      if (!pt) m.fit(mine);
      var places = s.points.map(function (p) { return '<li><b>' + esc(p.name) + (p.country ? ', ' + esc(p.country) : '') + '</b> ' + esc(KIND[p.kind]) + '</li>'; }).join('');
      var dishes = s.dishes.slice(0, 4).map(function (d) { return '<li><b>' + esc(d.name) + '</b> ' + esc(d.region) + '</li>'; }).join('');
      var rts = s.routes.map(function (r) { return '<li><b>' + esc(r.name) + '</b> ' + esc(r.era) + '</li>'; }).join('');
      var ph = s.photo && s.photo.src ? '<figure class="detail-fig"><img src="' + esc(s.photo.src) + '" alt="' + esc(s.photo.alt) + '" loading="lazy" decoding="async"><figcaption><span>' + esc(s.photo.caption) + '</span> <a class="credit" href="' + esc(s.photo.source) + '" rel="noopener" target="_blank">Photo: ' + esc(s.photo.credit) + '</a></figcaption></figure>' : '';
      var land = (s.land || []).map(function (f) { return '<div><dt>' + esc(f.label) + '</dt><dd>' + esc(f.value) + '</dd></div>'; }).join('');
      detail.innerHTML = '<div class="detail"><button type="button" class="close" data-close>Clear</button><h3>' + esc(s.name) + '</h3><p class="bot">' + esc(s.botanical) + '</p>' + ph +
        '<h4>Origin' + (s.origin.certainty === 'debated' ? ', debated' : '') + '</h4><p>' + esc(s.origin.label) + '</p>' +
        (pt ? '<h4>' + esc(KIND[pt.kind]) + '</h4><p><b>' + esc(pt.name) + '.</b> ' + esc(pt.note) + '</p>' : '') +
        '<h4>On the map</h4><ul>' + places + '</ul>' +
        (rts ? '<h4>Routes on record</h4><ul>' + rts + '</ul>' : '') +
        (land ? '<h4>The homeland' + (s.place ? ': ' + esc(s.place) : '') + '</h4><dl class="detail-land">' + land + '</dl>' : '') +
        (dishes ? '<h4>On the table</h4><ul>' + dishes + '</ul>' : '') +
        '<a class="link" href="' + s.url + '">' + (s.full ? 'The full journey' : 'Read the field note') + '</a></div>';
      history.replaceState(null, '', '#spice=' + slug);
    }
    function country(f) {
      chosen = null; apply();
      var name = f.properties.name, hits = {};
      m.points.forEach(function (p) {
        var inside = d3.geoContains(f, [p.lon, p.lat]) || (p.country && p.country.toLowerCase() === name.toLowerCase()) || (p.name || '').toLowerCase().indexOf(name.toLowerCase()) >= 0;
        if (inside) (hits[p.spice] = hits[p.spice] || []).push(p);
      });
      var keys = Object.keys(hits);
      var body = keys.length ? '<ul>' + keys.map(function (k) {
        var s = bySlug(k);
        return '<li><a href="#spice=' + k + '" data-pick="' + k + '"><b>' + esc(s.name) + '</b></a> ' + hits[k].map(function (p) { return esc(p.name) + ' (' + KIND[p.kind].toLowerCase() + ')'; }).join(', ') + '</li>';
      }).join('') + '</ul>' : '<p>None of the twenty spices in the library is plotted here yet.</p>';
      detail.innerHTML = '<div class="detail"><button type="button" class="close" data-close>Clear</button><h4>Spices of</h4><h3>' + esc(name) + '</h3>' + body + '</div>';
    }
    detail.addEventListener('click', function (ev) {
      var pick = ev.target.closest('[data-pick]');
      if (pick) { ev.preventDefault(); choose(pick.getAttribute('data-pick')); }
      if (ev.target.closest('[data-close]')) choose(null);
    });
    document.querySelectorAll('[data-layer]').forEach(function (cb) {
      cb.addEventListener('change', function () { layers[cb.getAttribute('data-layer')] = cb.checked; apply(); });
    });
    var reset = document.querySelector('[data-wm-reset]');
    if (reset) reset.addEventListener('click', function () { choose(null); });
    apply();
    var first = hashValue('spice');
    if (first && bySlug(first)) setTimeout(function () { choose(first); }, 400);
  }

  function boot() {
    var maps = document.querySelectorAll('[data-map]');
    if (!maps.length || !A) return;
    if (!('IntersectionObserver' in window)) { maps.forEach(start); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { io.unobserve(en.target); start(en.target); } });
    }, { rootMargin: '600px 0px' });
    maps.forEach(function (el) { io.observe(el); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
