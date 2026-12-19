/* Peta haba lawatan minyak & tol (page Profile). Data: <script id="ft-map-data" type="application/json"> (nama awam
   + koordinat + bilangan lawatan; TIADA amaun). Leaflet + leaflet-heat dihidang sendiri dari dashboard/vendor/leaflet/;
   hanya tile latar dimuat dari OpenStreetMap. Warna dibaca dari token CSS (ikut tema). */
(function () {
  var el = document.getElementById('ft-map');
  var dataEl = document.getElementById('ft-map-data');
  if (!el || !dataEl) return;
  var status = document.getElementById('ft-map-status');
  if (!window.L || !L.heatLayer) {
    if (status) status.textContent = window.ftT ? window.ftT('mapLibFail') : 'Map library failed to load.';
    return;
  }
  var data = JSON.parse(dataEl.textContent);
  var kind = 'all';
  var root = document.documentElement;
  function tok(n) { return getComputedStyle(root).getPropertyValue(n).trim(); }
  function T(s) { return window.ftT ? window.ftT(s) : s; }

  var map = L.map(el, { zoomControl: true, attributionControl: false, worldCopyJump: false });
  L.control.attribution({ prefix: 'Leaflet' }).addTo(map);
  var tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18, referrerPolicy: 'origin',
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>'
  }).addTo(map);
  var failed = 0;
  tiles.on('tileerror', function () {
    failed++;
    if (failed === 3 && status) status.textContent = T('mapTilesFail');
  });

  var heat = null, dots = L.layerGroup().addTo(map), fitted = false;

  function draw() {
    var pts = data.points.filter(function (p) { return kind === 'all' || p.kind === kind; });
    if (heat) { map.removeLayer(heat); heat = null; }
    dots.clearLayers();
    if (!pts.length) return;
    var max = Math.max.apply(null, pts.map(function (p) { return p.visits; }));
    var c1 = tok('--series-1'), c2 = tok('--series-2'), warn = tok('--warn');
    heat = L.heatLayer(pts.map(function (p) { return [p.lat, p.lon, p.visits / max]; }), {
      radius: 28, blur: 22, minOpacity: 0.28, max: 1.0,
      gradient: { 0.35: c1, 0.7: warn, 1.0: c2 }
    }).addTo(map);
    pts.forEach(function (p) {
      var col = p.kind === 'fuel' ? c2 : c1;
      var m = L.circleMarker([p.lat, p.lon], {
        radius: 3 + Math.min(9, Math.sqrt(p.visits)), color: tok('--surface-1'), weight: 1.5,
        fillColor: col, fillOpacity: 0.9
      });
      var label = p.name + ' · ' + p.visits + ' ' + T(p.visits === 1 ? 'mapVisit' : 'mapVisits') + (p.approx ? ' · ' + T('mapApprox') : '');
      m.bindTooltip(label, { direction: 'top' });
      dots.addLayer(m);
    });
    if (!fitted) {
      // Muat ke kawasan yg meliputi ~90% lawatan (titik jauh/sekali sahaja tak patut zum-keluar seluruh peta; pengguna boleh zum sendiri)
      var tot = pts.reduce(function (s, p) { return s + p.visits; }, 0);
      var cx = 0, cy = 0;
      pts.forEach(function (p) { cx += p.lat * p.visits / tot; cy += p.lon * p.visits / tot; });
      var near = pts.slice().sort(function (a, b) {
        return Math.hypot(a.lat - cx, a.lon - cy) - Math.hypot(b.lat - cx, b.lon - cy);
      });
      var acc = 0, core = [];
      for (var i = 0; i < near.length && acc < 0.9 * tot; i++) { core.push(near[i]); acc += near[i].visits; }
      map.fitBounds(L.latLngBounds(core.map(function (p) { return [p.lat, p.lon]; })).pad(0.2));
      fitted = true;
    }
  }

  var chips = document.querySelectorAll('#ft-map-kind .chip');
  chips.forEach(function (b) {
    b.addEventListener('click', function () {
      kind = b.getAttribute('data-kind');
      chips.forEach(function (x) { x.classList.toggle('active', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      draw();
    });
  });
  new MutationObserver(draw).observe(root, { attributes: true, attributeFilter: ['data-theme'] });

  if (!data.points.length) { map.setView([3.1, 101.6], 8); if (status) status.textContent = T('mapNone'); }
  draw();
  // kontena mungkin disorok semasa init (tab/skrol): betulkan saiz selepas muat
  setTimeout(function () { map.invalidateSize(); }, 300);
})();
