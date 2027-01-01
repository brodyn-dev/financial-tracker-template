/* Page Patterns: kalendar haba belanja harian (gaya GitHub). Data: <script id="pt-data" type="application/json">
   {days: {"YYYY-MM-DD": belanja bersih hari itu}, latest: "YYYY-MM-DD"}. Belanja = keluar tolak masuk dlm kategori bukan-pendapatan,
   tanpa pindahan sendiri (selaras dashboard.js expOf). Warna = token CSS (kelas .lv0-.lv4). Mod privasi: tooltip yg ada 'RM' dibuang
   oleh lang_body.js (kita papar tarikh sahaja); nilai KPI/jadual dikaburkan oleh CSS (.value / .amt / .priv). */
(function () {
  var dataEl = document.getElementById('pt-data');
  var host = document.getElementById('pt-grid-wrap');
  if (!dataEl || !host) return;
  var DATA = JSON.parse(dataEl.textContent);
  window.ftMergeTotals(DATA);
  var DAYS, latest, CATS, yearList, firstKey;
  var rangeKey = 'last12';

  function T(k) { return window.ftT ? window.ftT(k) : k; }
  function loc() { return window.FT_LANG === 'ms' ? 'ms-MY' : 'en-GB'; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parse(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); }
  function addDays(d, n) { var x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }
  function mondayIdx(d) { return (d.getDay() + 6) % 7; }   // Isnin = 0
  function fmtRM(v) { return 'RM ' + v.toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function fmtDate(d) { return d.toLocaleDateString(loc(), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }); }

  function readData() {
    DAYS = DATA.days || {}; latest = DATA.latest; CATS = DATA.cats || {};
    var years = {};
    Object.keys(DAYS).forEach(function (k) { years[k.slice(0, 4)] = true; });
    yearList = Object.keys(years).sort().reverse();
    firstKey = Object.keys(DAYS).sort()[0] || latest;
  }
  readData();

  function rangeBounds() {
    var end = parse(latest), start;
    if (rangeKey === 'last12') { start = addDays(end, -364); }
    else if (rangeKey === 'all') { start = parse(firstKey); }
    else { start = new Date(+rangeKey, 0, 1); var ye = new Date(+rangeKey, 11, 31); end = ye < end ? ye : end; }
    return { start: start, end: end };
  }

  function levels(vals) {
    var s = vals.filter(function (v) { return v > 0; }).sort(function (a, b) { return a - b; });
    if (!s.length) return [0, 0, 0];
    function q(p) { return s[Math.min(s.length - 1, Math.floor(p * s.length))]; }
    return [q(0.25), q(0.5), q(0.75)];
  }

  function buildChips() {
    var row = document.getElementById('pt-range');
    var hadFocus = document.activeElement && document.activeElement.id === 'pt-year';
    row.textContent = '';
    [['last12', T('ptLast12')], ['all', T('ptAll')]].forEach(function (o) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'chip' + (o[0] === rangeKey ? ' active' : '');
      b.setAttribute('aria-pressed', o[0] === rangeKey ? 'true' : 'false');
      b.textContent = o[1];
      b.addEventListener('click', function () { rangeKey = o[0]; render(); });
      row.appendChild(b);
    });
    var sel = document.createElement('select'); sel.id = 'pt-year'; sel.className = 'inline-select';
    sel.setAttribute('aria-label', T('ptYear'));
    var ph = document.createElement('option'); ph.value = ''; ph.textContent = T('ptYear'); sel.appendChild(ph);
    yearList.forEach(function (y) { var o = document.createElement('option'); o.value = y; o.textContent = y; sel.appendChild(o); });
    sel.value = (rangeKey === 'last12' || rangeKey === 'all') ? '' : rangeKey;
    if (sel.value) sel.classList.add('active');
    sel.addEventListener('change', function () { if (sel.value) { rangeKey = sel.value; render(); } });
    row.appendChild(sel);
    if (hadFocus) sel.focus();
  }

  function showTip(el, e) {
    var tip = document.getElementById('viz-tooltip');   // dicari lazy: elemen ini ditambah selepas skrip halaman
    if (!tip) return;
    var t = el.getAttribute('data-tooltip') || el.getAttribute('data-date-label') || '';   // privasi: data-tooltip dibuang -> tarikh sahaja
    tip.textContent = t; tip.style.display = t ? 'block' : 'none';
    var r = el.getBoundingClientRect();
    var x = e && e.clientX ? e.clientX : r.left + r.width / 2, y = e && e.clientY ? e.clientY : r.top;
    tip.style.left = Math.min(x + 14, window.innerWidth - 290) + 'px';
    tip.style.top = Math.max(y - 10, 8) + 'px';
  }
  function hideTip() { var tip = document.getElementById('viz-tooltip'); if (tip) tip.style.display = 'none'; }

  function render() {
    buildChips();
    var b = rangeBounds();
    var cells = [], d = new Date(b.start.getTime());
    while (d <= b.end) { var k = iso(d); cells.push({ date: new Date(d.getTime()), key: k, v: Math.max(0, DAYS[k] || 0) }); d = addDays(d, 1); }
    var th = levels(cells.map(function (c) { return c.v; }));
    var lead = mondayIdx(b.start);
    var weeks = Math.ceil((cells.length + lead) / 7);

    // --- grid ---
    host.textContent = '';
    var wrap = document.createElement('div'); wrap.className = 'pt-scroll';
    var inner = document.createElement('div'); inner.className = 'pt-inner';
    var months = document.createElement('div'); months.className = 'pt-months';
    months.style.gridTemplateColumns = 'repeat(' + weeks + ', var(--pt-cell))';
    var wd = document.createElement('div'); wd.className = 'pt-wd';
    var base = new Date(2024, 0, 1);   // 1 Jan 2024 = Isnin
    for (var i = 0; i < 7; i++) {
      var s = document.createElement('span');
      s.textContent = addDays(base, i).toLocaleDateString(loc(), { weekday: 'short' });
      wd.appendChild(s);
    }
    var grid = document.createElement('div'); grid.className = 'pt-grid'; grid.setAttribute('role', 'group');
    grid.setAttribute('aria-label', T('ptAria'));
    grid.style.gridTemplateColumns = 'repeat(' + weeks + ', var(--pt-cell))';
    var focusables = [], lastMonthCol = -9;
    cells.forEach(function (c, idx) {
      var pos = idx + lead, col = Math.floor(pos / 7) + 1, row = (pos % 7) + 1;
      var lv = c.v <= 0 ? 0 : (c.v <= th[0] ? 1 : (c.v <= th[1] ? 2 : (c.v <= th[2] ? 3 : 4)));
      var el = document.createElement('div');
      el.className = 'pt-cell lv' + lv;
      el.style.gridColumn = col; el.style.gridRow = row;
      var label = fmtDate(c.date);
      el.setAttribute('data-date-label', label);
      el.setAttribute('data-tooltip', label + ' · ' + (c.v > 0 ? fmtRM(c.v) : T('ptNoSpend')));
      el.tabIndex = -1; el.setAttribute('role', 'img'); el.setAttribute('aria-label', label);
      el.addEventListener('pointerenter', function (e) { showTip(el, e); });
      el.addEventListener('pointermove', function (e) { showTip(el, e); });
      el.addEventListener('pointerleave', hideTip);
      el.addEventListener('focus', function () { showTip(el); });
      el.addEventListener('blur', hideTip);
      grid.appendChild(el); focusables.push(el);
      if ((c.date.getDate() === 1 || idx === 0) && col - lastMonthCol >= 3 && !(idx === 0 && c.date.getDate() > 7)) {
        var m = document.createElement('span'); m.className = 'pt-month';
        m.textContent = c.date.toLocaleDateString(loc(), { month: 'short' });
        m.style.gridColumn = col + ' / span 3'; m.style.gridRow = 1;
        months.appendChild(m); lastMonthCol = col;
      }
    });
    // roving tabindex: satu perhentian tab, anak panah gerak antara hari
    var cur = 0;
    function setCur(n) {
      n = Math.max(0, Math.min(focusables.length - 1, n));
      focusables[cur].tabIndex = -1; cur = n; focusables[cur].tabIndex = 0; focusables[cur].focus();
    }
    focusables[focusables.length - 1].tabIndex = 0; cur = focusables.length - 1;
    grid.addEventListener('keydown', function (e) {
      var m = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1, Home: -cur, End: focusables.length };
      if (m[e.key] !== undefined) { e.preventDefault(); setCur(cur + m[e.key]); }
    });
    inner.appendChild(months); inner.appendChild(grid);
    wrap.appendChild(inner);
    var body = document.createElement('div'); body.className = 'pt-body';
    body.appendChild(wd); body.appendChild(wrap); host.appendChild(body);
    wrap.scrollLeft = (rangeKey === 'last12' || rangeKey === 'all') ? wrap.scrollWidth : 0;

    // --- KPI ---
    var tot = 0, active = 0, best = null;
    cells.forEach(function (c) { tot += c.v; if (c.v > 0) { active++; if (!best || c.v > best.v) best = c; } });
    function set(id, txt) { var e = document.getElementById(id); if (e) e.textContent = txt; }
    function money(id, v, hero) {   // perpuluhan pudar seperti page lain; hero = "RM" kecil + nombor besar
      var e = document.getElementById(id); if (!e) return;
      var s = v.toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), i = s.lastIndexOf('.');
      e.textContent = '';
      if (hero) { var c = document.createElement('span'); c.className = 'cur'; c.textContent = 'RM'; e.appendChild(c); }
      else s = 'RM ' + s;
      i = s.lastIndexOf('.');
      e.appendChild(document.createTextNode(s.slice(0, i)));
      var d = document.createElement('span'); d.className = 'cents'; d.textContent = s.slice(i); e.appendChild(d);
    }
    money('pt-k-total', tot, true);
    set('pt-k-active', active + ' / ' + cells.length);
    if (active) { money('pt-k-avg', tot / active); money('pt-k-best', best.v); } else { set('pt-k-avg', '-'); set('pt-k-best', '-'); }
    set('pt-k-best-d', best ? fmtDate(best.date) : '');

    // --- 5 hari tertinggi ---
    var top = cells.filter(function (c) { return c.v > 0; }).sort(function (a, b2) { return b2.v - a.v; }).slice(0, 5);
    var tb = document.getElementById('pt-top-body'); tb.textContent = '';
    top.forEach(function (c) {
      var tr = document.createElement('tr');
      var a = document.createElement('td'); a.textContent = fmtDate(c.date);
      var v = document.createElement('td'); v.className = 'amt'; v.textContent = fmtRM(c.v);
      tr.appendChild(a); tr.appendChild(v); tb.appendChild(tr);
    });
    document.getElementById('pt-top-h').style.display = top.length ? '' : 'none';
    document.getElementById('pt-top-tbl').style.display = top.length ? '' : 'none';
    document.getElementById('pt-empty').style.display = active ? 'none' : '';
    document.getElementById('pt-incomplete').style.display = iso(b.start) < window.FT_PROFILE.fullFrom ? '' : 'none';
    renderToll(b);
    renderPlaza(b);
    renderCat(b);
  }

  // ---- Tol: hari x jam ----
  var TOLLS = DATA.tolls || [];
  function renderToll(b) {
    var hostT = document.getElementById('pt-toll-grid-wrap');
    if (!hostT) return;
    var s0 = iso(b.start), s1 = iso(b.end);
    var cnt = [], i, j;
    for (i = 0; i < 7; i++) { cnt.push([]); for (j = 0; j < 24; j++) cnt[i].push(0); }
    var total = 0;
    TOLLS.forEach(function (p) {
      if (p[0] < s0 || p[0] > s1) return;
      cnt[mondayIdx(parse(p[0]))][p[1]]++; total++;
    });
    var filled = [];
    cnt.forEach(function (r) { r.forEach(function (v) { if (v > 0) filled.push(v); }); });
    var th = levels(filled);
    hostT.textContent = '';
    document.getElementById('pt-toll-empty').style.display = total ? 'none' : '';
    document.getElementById('pt-t-total').textContent = String(total);
    var bestSlot = null, hourSum = [], dayLbl = [];
    for (j = 0; j < 24; j++) hourSum.push(0);
    var base = new Date(2024, 0, 1);
    for (i = 0; i < 7; i++) dayLbl.push(addDays(base, i).toLocaleDateString(loc(), { weekday: 'short' }));
    for (i = 0; i < 7; i++) for (j = 0; j < 24; j++) {
      hourSum[j] += cnt[i][j];
      if (cnt[i][j] > 0 && (!bestSlot || cnt[i][j] > bestSlot.v)) bestSlot = { d: i, h: j, v: cnt[i][j] };
    }
    var peak = 0; for (j = 1; j < 24; j++) if (hourSum[j] > hourSum[peak]) peak = j;
    function hh(h) { return pad(h) + ':00'; }
    document.getElementById('pt-t-slot').textContent = bestSlot ? dayLbl[bestSlot.d] + ' ' + hh(bestSlot.h) : '-';
    document.getElementById('pt-t-hour').textContent = total ? hh(peak) + '\u2013' + pad(peak) + ':59' : '-';
    if (!total) return;
    var wrap = document.createElement('div'); wrap.className = 'pt-scroll';
    var inner = document.createElement('div'); inner.className = 'pt-inner';
    var months = document.createElement('div'); months.className = 'pt-months';
    months.style.gridTemplateColumns = 'repeat(24, var(--pt-cw))';
    for (j = 0; j < 24; j += 3) {
      var l = document.createElement('span'); l.className = 'pt-month'; l.textContent = pad(j);
      l.style.gridColumn = (j + 1) + ' / span 3'; l.style.gridRow = 1; months.appendChild(l);
    }
    var wd = document.createElement('div'); wd.className = 'pt-wd';
    for (i = 0; i < 7; i++) { var w = document.createElement('span'); w.textContent = dayLbl[i]; wd.appendChild(w); }
    var grid = document.createElement('div'); grid.className = 'pt-grid'; grid.setAttribute('role', 'group');
    grid.setAttribute('aria-label', T('ptTollAria'));
    grid.style.gridTemplateColumns = 'repeat(24, var(--pt-cw))';
    for (i = 0; i < 7; i++) for (j = 0; j < 24; j++) {
      var v = cnt[i][j];
      var lv = v <= 0 ? 0 : (v <= th[0] ? 1 : (v <= th[1] ? 2 : (v <= th[2] ? 3 : 4)));
      var el = document.createElement('div'); el.className = 'pt-cell lv' + lv;
      el.style.gridColumn = j + 1; el.style.gridRow = i + 1;
      var txt = dayLbl[i] + ' ' + hh(j) + ' \u00b7 ' + v + ' ' + T(v === 1 ? 'ptTrip' : 'ptTrips');
      el.setAttribute('data-tooltip', txt); el.setAttribute('data-date-label', txt);
      el.setAttribute('role', 'img'); el.setAttribute('aria-label', txt);
      (function (e) {
        e.addEventListener('pointerenter', function (ev) { showTip(e, ev); });
        e.addEventListener('pointermove', function (ev) { showTip(e, ev); });
        e.addEventListener('pointerleave', hideTip);
      })(el);
      grid.appendChild(el);
    }
    inner.appendChild(months); inner.appendChild(grid); wrap.appendChild(inner);
    var body = document.createElement('div'); body.className = 'pt-body'; body.appendChild(wd); body.appendChild(wrap);
    hostT.appendChild(body);
  }

  // ---- Tol: plaza x bulan ----
  var PLAZA_MAX = 15;
  function plazaLabel(n) {   // "SKVE - AYER HITAM" -> "SKVE \u00b7 Ayer Hitam" (nama plaza = data pengguna, tak diterjemah)
    var p = n.split(' - ');
    function tc(s) { return s.toLowerCase().replace(/(^|[\s-])([a-z])/g, function (m, a, c) { return a + c.toUpperCase(); }); }
    return p.length > 1 ? p[0] + ' \u00b7 ' + tc(p.slice(1).join(' - ')) : tc(n);
  }
  // Julat bulan kalendar penuh utk grid bulanan: 12 terkini, semua (dari minIso), atau Jan-Dis tahun dipilih.
  function monthRange(b, minIso) {
    var first, last = new Date(b.end.getFullYear(), b.end.getMonth(), 1);
    if (rangeKey === 'last12') first = new Date(last.getFullYear(), last.getMonth() - 11, 1);
    else if (rangeKey === 'all') first = new Date(+minIso.slice(0, 4), +minIso.slice(5, 7) - 1, 1);
    else first = new Date(+rangeKey, 0, 1);
    var months = [], m = new Date(first.getTime());
    while (m <= last) { months.push(new Date(m.getTime())); m = new Date(m.getFullYear(), m.getMonth() + 1, 1); }
    return months;
  }
  // Grid baris x bulan generik (plaza, kategori): c = {host, countEl, emptyEl, months, by{nama:[nilai/bulan]}, tot{nama:jumlah},
  // label(nama), tip(nama, bulanIdx, nilai) -> [teks penuh, teks selamat-privasi], ariaKey, countKey, allKey}
  function renderMonthGrid(c) {
    var months = c.months, names = Object.keys(c.tot).sort(function (a, z) { return c.tot[z] - c.tot[a] || (a < z ? -1 : 1); });
    c.host.textContent = '';
    document.getElementById(c.emptyEl).style.display = names.length ? 'none' : '';
    var cnt = document.getElementById(c.countEl);
    var shown = names.slice(0, PLAZA_MAX);
    cnt.textContent = !names.length ? '' : (names.length > PLAZA_MAX ? window.ftFmt(c.countKey, [PLAZA_MAX, names.length]) : window.ftFmt(c.allKey, [names.length]));
    if (!names.length) return;
    var filled = [];
    shown.forEach(function (n) { c.by[n].forEach(function (v) { if (v > 0) filled.push(v); }); });
    var th = levels(filled);
    var wrap = document.createElement('div'); wrap.className = 'pt-scroll';
    var inner = document.createElement('div'); inner.className = 'pt-inner';
    var cols = 'repeat(' + months.length + ', var(--pt-cw))';
    var yrs = document.createElement('div'); yrs.className = 'pt-months'; yrs.style.gridTemplateColumns = cols;
    var mos = document.createElement('div'); mos.className = 'pt-months'; mos.style.gridTemplateColumns = cols;
    months.forEach(function (d, i) {
      var l = document.createElement('span'); l.className = 'pt-month'; l.textContent = pad(d.getMonth() + 1);
      l.style.gridColumn = i + 1; l.style.gridRow = 1; mos.appendChild(l);
      if (i === 0 || d.getMonth() === 0) {
        var y = document.createElement('span'); y.className = 'pt-month'; y.textContent = String(d.getFullYear());
        y.style.gridColumn = (i + 1) + ' / span ' + Math.min(months.length - i, d.getMonth() === 0 ? 12 : 12 - d.getMonth()); y.style.gridRow = 1; yrs.appendChild(y);
      }
    });
    var wd = document.createElement('div'); wd.className = 'pt-wd two';
    wd.style.gridTemplateRows = 'repeat(' + shown.length + ', var(--pt-cell))';
    shown.forEach(function (n) { var s = document.createElement('span'); s.textContent = c.label(n); wd.appendChild(s); });
    var grid = document.createElement('div'); grid.className = 'pt-grid'; grid.setAttribute('role', 'group');
    grid.setAttribute('aria-label', T(c.ariaKey));
    grid.style.gridTemplateColumns = cols; grid.style.gridTemplateRows = 'repeat(' + shown.length + ', var(--pt-cell))';
    shown.forEach(function (n, r) {
      months.forEach(function (d, k) {
        var v = c.by[n][k];
        var lv = v <= 0 ? 0 : (v <= th[0] ? 1 : (v <= th[1] ? 2 : (v <= th[2] ? 3 : 4)));
        var el = document.createElement('div'); el.className = 'pt-cell lv' + lv;
        el.style.gridColumn = k + 1; el.style.gridRow = r + 1;
        var tt = c.tip(n, k, v);
        el.setAttribute('data-tooltip', tt[0]); el.setAttribute('data-date-label', tt[1]);
        el.setAttribute('role', 'img'); el.setAttribute('aria-label', tt[1]);
        el.addEventListener('pointerenter', function (ev) { showTip(el, ev); });
        el.addEventListener('pointermove', function (ev) { showTip(el, ev); });
        el.addEventListener('pointerleave', hideTip);
        grid.appendChild(el);
      });
    });
    inner.appendChild(yrs); inner.appendChild(mos); inner.appendChild(grid); wrap.appendChild(inner);
    var body = document.createElement('div'); body.className = 'pt-body'; body.appendChild(wd); body.appendChild(wrap);
    c.host.appendChild(body);
    wrap.scrollLeft = (rangeKey === 'last12' || rangeKey === 'all') ? wrap.scrollWidth : 0;
  }
  function monthLabel(d) { return d.toLocaleDateString(loc(), { month: 'short', year: 'numeric' }); }
  function bucket(months, pairs) {   // pairs: [[ 'YYYY-MM', nilai ], ...] -> tatasusunan ikut bulan
    var idx = {}, arr = new Array(months.length).fill(0);
    months.forEach(function (d, i) { idx[iso(d).slice(0, 7)] = i; });
    pairs.forEach(function (p) { if (idx[p[0]] !== undefined) arr[idx[p[0]]] += p[1]; });
    return arr;
  }

  function renderPlaza(b) {
    var hostP = document.getElementById('pt-plaza-grid-wrap');
    if (!hostP) return;
    var minD = TOLLS.reduce(function (a, p) { return p[2] && p[0] < a ? p[0] : a; }, iso(b.end));
    var months = monthRange(b, minD), by = {}, tot = {}, pairs = {};
    TOLLS.forEach(function (p) { if (p[2]) (pairs[p[2]] = pairs[p[2]] || []).push([p[0].slice(0, 7), 1]); });
    Object.keys(pairs).forEach(function (n) {
      by[n] = bucket(months, pairs[n]); var s = by[n].reduce(function (a, v) { return a + v; }, 0); if (s > 0) tot[n] = s;
    });
    renderMonthGrid({ host: hostP, countEl: 'pt-plaza-count', emptyEl: 'pt-plaza-empty', months: months, by: by, tot: tot,
      label: plazaLabel, ariaKey: 'ptPlazaAria', countKey: 'ptPlazaCount', allKey: 'ptPlazaAll',
      tip: function (n, k, v) { var t = plazaLabel(n) + ' \u00b7 ' + monthLabel(months[k]) + ' \u00b7 ' + v + ' ' + T(v === 1 ? 'ptTrip' : 'ptTrips'); return [t, t]; } });
  }

  function renderCat(b) {
    var hostC = document.getElementById('pt-cat-grid-wrap');
    if (!hostC) return;
    var minM = '9999-99';
    Object.keys(CATS).forEach(function (n) { Object.keys(CATS[n]).forEach(function (m) { if (m < minM) minM = m; }); });
    var months = monthRange(b, minM + '-01'), by = {}, tot = {};
    Object.keys(CATS).forEach(function (n) {
      by[n] = bucket(months, Object.keys(CATS[n]).map(function (m) { return [m, CATS[n][m]]; }));
      var s = by[n].reduce(function (a, v) { return a + v; }, 0); if (s > 0) tot[n] = s;
    });
    renderMonthGrid({ host: hostC, countEl: 'pt-cat-count', emptyEl: 'pt-cat-empty', months: months, by: by, tot: tot,
      label: function (n) { return window.ftCatLabel ? window.ftCatLabel(n) : n; }, ariaKey: 'ptCatAria', countKey: 'ptCatCount', allKey: 'ptCatAll',
      tip: function (n, k, v) {
        var l = (window.ftCatLabel ? window.ftCatLabel(n) : n) + ' \u00b7 ' + monthLabel(months[k]);
        return [l + ' \u00b7 ' + (v > 0 ? fmtRM(v) : T('ptNoSpend')), l];   // privasi: hanya label (tiada RM)
      } });
  }

  window.ftOnLangChange = render;
  window.ftRedraw = function () { readData(); render(); };   // typed spending arrived (entries.js)
  render();
})();
