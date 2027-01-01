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
    host.textContent = ''; host.style.setProperty('--pt-weeks', Math.min(weeks, 53));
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
      var r = add(tb, 'div', 'pt-day'); add(r, 'span', '', fmtDate(c.date)); add(r, 'span', 'pf-amt priv', fmtRM(c.v));
    });
    document.getElementById('pt-top').style.display = top.length ? '' : 'none';
    document.getElementById('pt-empty').style.display = active ? 'none' : '';
    document.getElementById('pt-incomplete').style.display = iso(b.start) < window.FT_PROFILE.fullFrom ? '' : 'none';
    renderCat(b);
    renderToll(b);
  }

  // ---- Bahagian senarai: jawapan dulu, 5 teratas, selebihnya dilipat ----
  var TOP = 5;
  function add(parent, tag, cls, txt) {
    var e = document.createElement(tag); if (cls) e.className = cls; if (txt !== undefined) e.textContent = txt;
    parent.appendChild(e); return e;
  }
  function byId(id) { return document.getElementById(id); }
  function show(id, on) { byId(id).style.display = on ? '' : 'none'; }
  function sum(a) { return a.reduce(function (x, v) { return x + v; }, 0); }
  function whole(v) { return 'RM ' + Math.round(v).toLocaleString('en-MY'); }
  function ranked(tot) { return Object.keys(tot).sort(function (a, z) { return tot[z] - tot[a] || (a < z ? -1 : 1); }); }
  // Bar kecil: paling tinggi digelapkan. tip(i, nilai) -> [teks penuh, teks selamat-privasi]
  function bars(el, vals, tip, aria, flat) {
    var max = Math.max.apply(null, vals);
    el.textContent = ''; el.setAttribute('role', 'img'); el.setAttribute('aria-label', aria);
    vals.forEach(function (v, i) {
      var slot = add(el, 'span', 'pt-slot'), t = tip(i, v);
      var bar = add(slot, 'i', 'pt-bar' + (v === max && !flat ? ' top' : '') + (v > 0 ? '' : ' none'));
      bar.style.height = (v > 0 ? Math.max(4, v / max * 100) : 0) + '%';
      slot.setAttribute('data-tooltip', t[0]); slot.setAttribute('data-date-label', t[1]);
      slot.addEventListener('pointerenter', function (ev) { showTip(slot, ev); });
      slot.addEventListener('pointermove', function (ev) { showTip(slot, ev); });
      slot.addEventListener('pointerleave', hideTip);
    });
  }

  // ---- Kategori: satu bar sebulan; 'Semua masa' = satu bar setahun ----
  function catPeriods(b) {
    var out = [], y, m;
    if (rangeKey === 'all') {
      var minY = +iso(b.end).slice(0, 4);
      Object.keys(CATS).forEach(function (n) { Object.keys(CATS[n]).forEach(function (k) { minY = Math.min(minY, +k.slice(0, 4)); }); });
      for (y = minY; y <= b.end.getFullYear(); y++) out.push({ key: String(y), axis: String(y), name: String(y) });
      return out;
    }
    var last = new Date(b.end.getFullYear(), b.end.getMonth(), 1);
    m = rangeKey === 'last12' ? new Date(last.getFullYear(), last.getMonth() - 11, 1) : new Date(+rangeKey, 0, 1);
    while (m <= last) {
      out.push({ key: iso(m).slice(0, 7), axis: m.toLocaleDateString(loc(), { month: 'short' }), name: m.toLocaleDateString(loc(), { month: 'short', year: 'numeric' }) });
      m = new Date(m.getFullYear(), m.getMonth() + 1, 1);
    }
    return out;
  }
  function catRow(box, n, vals, total, per) {
    var label = window.ftCatLabel(n), row = add(box, 'div', 'pt-row'), left = add(row, 'div', 'pt-name');
    add(left, 'span', 'pf-name', label);
    var used = vals.filter(function (v) { return v > 0; }), max = Math.max.apply(null, vals), at = per[vals.indexOf(max)];
    var flat = per.length > 1 && used.length === per.length && Math.min.apply(null, used) >= max * 0.98;
    var sub = add(left, 'span', 'pf-sub', flat ? T(rangeKey === 'all' ? 'ptSameYear' : 'ptSameMonth') : window.ftFmt('ptHighest', [rangeKey === 'all' ? at.name : at.axis]));
    sub.appendChild(document.createTextNode(' ')); add(sub, 'span', 'priv', whole(flat ? total / per.length : max));
    bars(add(row, 'div', 'pt-bars'), vals, function (i, v) {
      var l = label + ' \u00b7 ' + per[i].name; return [l + ' \u00b7 ' + (v > 0 ? fmtRM(v) : T('ptNoSpend')), l];
    }, label + '. ' + sub.firstChild.textContent, flat);
    add(row, 'span', 'pf-amt priv', whole(total));
  }
  function renderCat(b) {
    var per = catPeriods(b), by = {}, tot = {};
    Object.keys(CATS).forEach(function (n) {
      by[n] = per.map(function (p) {
        return p.key.length === 7 ? CATS[n][p.key] || 0 : sum(Object.keys(CATS[n]).map(function (k) { return k.slice(0, 4) === p.key ? CATS[n][k] : 0; }));
      });
      var s = sum(by[n]); if (s > 0) tot[n] = s;
    });
    var names = ranked(tot), rest = names.slice(TOP), box = byId('pt-cat-rows'), more = byId('pt-cat-rest');
    show('pt-cat-empty', !names.length); show('pt-cat-main', names.length);
    box.textContent = ''; more.textContent = '';
    if (!names.length) return;
    var head = byId('pt-cat-head'); head.textContent = window.ftCatLabel(names[0]) + ', '; add(head, 'span', 'priv', whole(tot[names[0]]));
    var ax = add(box, 'div', 'pt-row pt-axis'); ax.setAttribute('aria-hidden', 'true');
    var al = add(ax, 'div', 'pt-bars'); per.forEach(function (p) { add(al, 'span', 'pt-slot', p.axis); });
    names.slice(0, TOP).forEach(function (n) { catRow(box, n, by[n], tot[n], per); });
    rest.forEach(function (n) { catRow(more, n, by[n], tot[n], per); });
    show('pt-cat-more', rest.length);
    byId('pt-cat-more-n').textContent = window.ftFmt(rest.length === 1 ? 'ptMoreCat' : 'ptMoreCats', [rest.length]);
    byId('pt-cat-more-v').textContent = whole(sum(rest.map(function (n) { return tot[n]; })));
  }

  // ---- Tol: bila (jam) dan di mana (plaza) ----
  var TOLLS = DATA.tolls || [];
  function plazaLabel(n) {   // "SKVE - AYER HITAM" -> ["SKVE", "Ayer Hitam"] (nama plaza = data pengguna, tak diterjemah)
    var p = n.split(' - ');
    function tc(s) { return s.toLowerCase().replace(/(^|[\s-])([a-z])/g, function (m, a, c) { return a + c.toUpperCase(); }); }
    return p.length > 1 ? [p[0], tc(p.slice(1).join(' - '))] : ['', tc(n)];
  }
  function hourName(h) {
    var n = h % 12 || 12;
    if (window.FT_LANG !== 'ms') return n + (h < 12 ? ' am' : ' pm');
    return n + (h === 0 ? ' malam' : h < 12 ? ' pagi' : h === 12 ? ' tengah hari' : h < 19 ? ' petang' : ' malam');
  }
  function trips(v) { return v + ' ' + T(v === 1 ? 'ptTrip' : 'ptTrips'); }
  function plazaRow(box, n, v, max) {
    var l = plazaLabel(n), r = add(box, 'div', 'pt-plaza');
    add(r, 'span', '', (l[0] ? l[0] + ' \u00b7 ' : '') + l[1]); add(r, 'span', 'pf-amt', String(v));
    if (max) add(r, 'i', 'pt-bar').style.width = Math.max(1, v / max * 100) + '%';
  }
  function renderToll(b) {
    var s0 = iso(b.start), s1 = iso(b.end), hours = new Array(24).fill(0), days = new Array(7).fill(0), tot = {};
    var list = TOLLS.filter(function (p) { return p[0] >= s0 && p[0] <= s1; });
    list.forEach(function (p) { hours[p[1]]++; days[mondayIdx(parse(p[0]))]++; if (p[2]) tot[p[2]] = (tot[p[2]] || 0) + 1; });
    show('pt-toll-empty', !list.length); show('pt-toll-main', list.length);
    if (!list.length) return;
    var peak = hours.indexOf(Math.max.apply(null, hours)), day = days.indexOf(Math.max.apply(null, days));
    byId('pt-t-head').textContent = window.ftFmt('ptPeakHour', [hourName(peak)]);
    bars(byId('pt-t-hours'), hours, function (i, v) { var t = hourName(i) + ' \u00b7 ' + trips(v); return [t, t]; }, byId('pt-t-head').textContent + ', ' + trips(hours[peak]));
    var ax = byId('pt-t-axis'); ax.textContent = ''; [0, 6, 12, 18].forEach(function (h) { add(ax, 'span', '', hourName(h)); });
    byId('pt-t-sub').textContent = window.ftFmt('ptPeakSub', [hours[peak], list.length, addDays(new Date(2024, 0, 1), day).toLocaleDateString(loc(), { weekday: 'long' })]);
    var names = ranked(tot), rest = names.slice(TOP), box = byId('pt-p-rows'), more = byId('pt-p-rest');
    show('pt-p', names.length); box.textContent = ''; more.textContent = '';
    if (!names.length) return;
    byId('pt-p-head').textContent = plazaLabel(names[0])[1];
    names.forEach(function (n, i) { plazaRow(i < TOP ? box : more, n, tot[n], i < TOP ? tot[names[0]] : 0); });
    show('pt-p-more', rest.length);
    byId('pt-p-more-n').textContent = window.ftFmt(rest.length === 1 ? 'ptMorePlaza' : 'ptMorePlazas', [rest.length]);
    byId('pt-p-more-v').textContent = String(sum(rest.map(function (n) { return tot[n]; })));
  }

  window.ftOnLangChange = render;
  window.ftRedraw = function () { readData(); render(); };   // typed spending arrived (entries.js)
  render();
})();
