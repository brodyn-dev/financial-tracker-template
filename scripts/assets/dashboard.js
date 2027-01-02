(function () {
  var DATA = window.APP_DATA;
  var INCOME_CATS = new Set(DATA.incomeCategories);
  // Aliran bersih ikut jenis kategori (selaras kad kategori): income = masuk tolak keluar dlm kategori
  // pendapatan; belanja = keluar tolak masuk dlm kategori lain (refund/bayar balik KURANGKAN belanja,
  // bukan jadi pendapatan). Jumlah (income - belanja) sama spt kaedah kasar lama - cuma refund tak lagi
  // menggemukkan kad "Masuk" tanpa kad kategori untuk ditapis.
  function incOf(r) { return INCOME_CATS.has(r.category) ? (r.money_in - r.money_out) : 0; }
  function expOf(r) { return INCOME_CATS.has(r.category) ? 0 : (r.money_out - r.money_in); }
  var MONTH_NAMES_EN = {'01':'Jan','02':'Feb','03':'Mar','04':'Apr','05':'May','06':'Jun',
    '07':'Jul','08':'Aug','09':'Sep','10':'Oct','11':'Nov','12':'Dec'};
  var MONTH_NAMES_MS = {'01':'Jan','02':'Feb','03':'Mac','04':'Apr','05':'Mei','06':'Jun',
    '07':'Jul','08':'Ogo','09':'Sep','10':'Okt','11':'Nov','12':'Dis'};
  function monthNames() { return window.FT_LANG === 'ms' ? MONTH_NAMES_MS : MONTH_NAMES_EN; }

  function yearOf(d) { return d.slice(0, 4); }
  // Perpuluhan pudar (Round 176): "RM 7,171" + ".44" dlm span.cents. Guna textContent/DOM sahaja.
  function setMoney(el, text) {
    var i = text.lastIndexOf('.');
    el.textContent = '';
    if (i < 0) { el.textContent = text; return; }
    el.appendChild(document.createTextNode(text.slice(0, i)));
    var c = document.createElement('span'); c.className = 'cents'; c.textContent = text.slice(i); el.appendChild(c);
  }
  function fmtRM(v) {
    // NBSP antara "RM" dan angka - elak ia terbelah 2 baris kat kad sempit (mobile).
    return 'RM ' + Math.abs(v).toLocaleString('en-MY', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  }
  // Paksi-Y carta bar: maksimum "bulat" supaya 4 garisan grid jatuh pada nilai cantik (cth 2k/4k/6k/8k).
  function niceMax(v) {
    var k = Math.pow(10, Math.floor(Math.log10(v / 4)));
    var steps = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];
    for (var i = 0; i < steps.length; i++) { if (steps[i] * k * 4 >= v) return steps[i] * k * 4; }
    return 10 * k * 4;
  }
  function fmtAxis(v) {
    if (v >= 1000) { return (Math.round(v / 100) / 10).toString().replace(/\.0$/, '') + 'k'; }
    return String(Math.round(v));
  }
  // Garisan grid + label paksi-Y (di lajur kiri .y-axis; label = nilai pada garisan, tanpa 'RM' - nilai dlm tooltip).
  function renderGrid(container, maxV) {
    var axis = document.createElement('div'); axis.className = 'y-axis'; axis.setAttribute('aria-hidden', 'true');
    [25, 50, 75, 100].forEach(function (p) {
      var g = document.createElement('div'); g.className = 'gridline'; g.style.bottom = p + '%';
      container.appendChild(g);
      var t = document.createElement('span'); t.className = 'y-tick'; t.style.bottom = p + '%';
      t.textContent = fmtAxis(maxV * p / 100);
      axis.appendChild(t);
    });
    container.appendChild(axis);
  }
  // Paksi-Y carta garis kategori (SVG regang preserveAspectRatio=none, jadi teks TIDAK boleh dalam SVG): garisan grid = <line> dlm SVG,
  // label nilai = HTML .trend-yaxis di lajur kiri (sama gaya dgn carta bar). Dipanggil lepas svg dikosongkan, sebelum luas/garis dilukis.
  // Titik data = HTML (bukan <circle>): dlm SVG regang bulatan jadi elips tirus di telefon. Lapisan .trend-dots selari dgn kotak SVG.
  function addTrendDot(svg, fx, fy, color, tip) {
    var l = svg.parentNode.querySelector('.trend-dots'); if (!l) return;
    var d = document.createElement('span'); d.className = 'trend-dot';
    d.style.left = (fx * 100).toFixed(2) + '%'; d.style.top = (fy * 100).toFixed(2) + '%'; d.style.background = color;
    d.setAttribute('data-tooltip', tip); l.appendChild(d);
  }
  // Label X = HTML (bukan teks SVG): SVG diregang preserveAspectRatio=none, jadi teks di telefon (lebar ~330 vs viewBox 1000) tersempit ~3x.
  function addXLabel(svg, frac, text) {
    var x = svg.parentNode.querySelector('.trend-xaxis'); if (!x) return;
    var l = document.createElement('span'); l.className = 'trend-xlabel'; l.style.left = (frac * 100).toFixed(2) + '%';
    l.textContent = text; x.appendChild(l);
  }
  function drawTrendAxis(svg, maxV, W, H, plotH) {
    var wrap = svg.parentNode;
    var old = wrap.querySelector('.trend-yaxis'); if (old) old.remove();
    var oldx = wrap.querySelector('.trend-xaxis'); if (oldx) oldx.remove();
    var oldd = wrap.querySelector('.trend-dots'); if (oldd) oldd.remove();
    var dl = document.createElement('div'); dl.className = 'trend-dots'; wrap.appendChild(dl);
    var xax = document.createElement('div'); xax.className = 'trend-xaxis'; xax.setAttribute('aria-hidden', 'true'); wrap.appendChild(xax);
    wrap.classList.add('has-yaxis');
    var axis = document.createElement('div'); axis.className = 'trend-yaxis'; axis.setAttribute('aria-hidden', 'true');
    [0, 25, 50, 75, 100].forEach(function (p) {
      var y = plotH - plotH * p / 100;
      var ln = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      ln.setAttribute('x1', 0); ln.setAttribute('x2', 1000); ln.setAttribute('y1', y.toFixed(1)); ln.setAttribute('y2', y.toFixed(1));
      ln.setAttribute('class', p === 0 ? 'trend-base' : 'trend-grid');
      svg.appendChild(ln);
      if (p === 0) return;
      var t = document.createElement('span'); t.className = 'y-tick'; t.style.top = (y / H * 100).toFixed(2) + '%';
      t.textContent = fmtAxis(maxV * p / 100);
      axis.appendChild(t);
    });
    wrap.appendChild(axis);
  }
  var KEEP_UPPER = ['tng', 'cimb', 'bsn', 'asnb', 'asb', 'kwsp', 'epf', 'ptptn', 'sspn', 'tnb', 'fpx', 'gst', 'sst', 'rm'];
  function smartTitle(s) {
    // Nama merchant dari bank raw ALL CAPS - sentence-case utk senang baca
    // (bukan ubah data asal, display je - jadual "Semua transaksi" kekal verbatim).
    return s.replace(/[A-Za-z]+/g, function (w) {
      if (w.length === 1 || KEEP_UPPER.indexOf(w.toLowerCase()) !== -1) return w.toUpperCase();
      return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
    });
  }

  var state = { category: null, group: 'all' };
  var ovRange = '12m';   // Overview sahaja: '12m' (default) atau 'all'. Sejarah penuh bercampur bulan tanpa penyata = angka mengelirukan.
  // Sort klik-header utk jadual ("all"/"lain" - rujuk data-table kat
  // <table>). Tiada entri utk nama tabung tu = guna default order sedia
  // ada (reverse-by-date utk "all", as-given utk "lain") - klik SATU kali
  // je utk aktifkan sort explicit, klik sama column toggle asc/desc.
  var tableSort = {};
  // Tempoh "terkini" = bulan TERAKHIR yg ada aktiviti bermakna (>= RM1 masuk+keluar, bukan pindahan sendiri).
  // Tanpa ni, 2 baris faedah RM0.01 pada 1-2 Dis jadikan Dis (kosong) bulan default di Monthly.
  var maxDate, LATEST_Y, LATEST_M, ALL_YEARS, MIN_Y, MAX_Y, NO_INCOME;
  function readData() {
  // Rows arrive as arrays [date, category, in, out, description, own transfer]; the functions below use objects.
  DATA.transactions = DATA.transactions.map(function (t) {
    return { date: t[0], category: t[1], money_in: t[2], money_out: t[3], description: t[4], is_self_transfer: t[5] };
  });
  var monthActivity = {};
  DATA.transactions.forEach(function (t) {
    if (t.is_self_transfer) return;
    var ym = t.date.slice(0, 7);
    monthActivity[ym] = (monthActivity[ym] || 0) + (t.money_in || 0) + (t.money_out || 0);
  });
  maxDate = DATA.transactions.reduce(function (m, t) { return t.date > m && monthActivity[t.date.slice(0, 7)] >= 1 ? t.date : m; }, '0000-00-00');
  if (maxDate === '0000-00-00') maxDate = DATA.transactions.reduce(function (m, t) { return t.date > m ? t.date : m; }, '0000-00-00');
  LATEST_Y = maxDate.slice(0, 4); LATEST_M = maxDate.slice(5, 7);
  ALL_YEARS = Array.from(new Set(DATA.transactions.map(function (t) { return yearOf(t.date); }))).sort();
  MIN_Y = ALL_YEARS.length ? parseInt(ALL_YEARS[0], 10) : parseInt(LATEST_Y, 10);
  MAX_Y = ALL_YEARS.length ? parseInt(ALL_YEARS[ALL_YEARS.length - 1], 10) : parseInt(LATEST_Y, 10);
  NO_INCOME = !DATA.transactions.some(function (t) { return !t.is_self_transfer && INCOME_CATS.has(t.category) && t.money_in > 0; });
  }
  readData();

  // Dipanggil kat page yang ada filter-bar - Monthly Expenses (f-year +
  // f-month, SATU bulan terpilih) DAN Yearly Expenses (f-year je, SATU
  // tahun terpilih, tiada f-month). Overview tiada filter-bar langsung
  // (sentiasa keseluruhan). Default bila load: tempoh TERKINI dalam data.
  function populateFilters() {
    var yearSel = document.getElementById('f-year');
    ALL_YEARS.forEach(function (y) {
      var o = document.createElement('option'); o.value = y; o.textContent = y; yearSel.appendChild(o);
    });
    yearSel.value = LATEST_Y;
    var monthSel = document.getElementById('f-month');
    if (monthSel) {
      // Susunan eksplisit: kunci objek '10','11','12' (seperti nombor) disusun dulu oleh Object.keys, jadi dropdown jadi 10,11,12,01..09.
      ['01','02','03','04','05','06','07','08','09','10','11','12'].forEach(function (m) {
        var o = document.createElement('option'); o.value = m; o.textContent = monthNames()[m]; monthSel.appendChild(o);
      });
      monthSel.value = LATEST_M;
    }
  }

  function applyPeriod(y, m) {
    document.getElementById('f-year').value = y;
    var monthSel = document.getElementById('f-month');
    if (monthSel) monthSel.value = m;
    renderAll();
  }

  function renderChips() {
    var row = document.getElementById('quick-filters');
    if (!row) return;
    row.innerHTML = '';
    // Satu chip je - "kembali ke tempoh semasa" (bukan tukar skop macam
    // dulu, sebab page ni sentiasa satu tempoh je, tiada mod "semua").
    // Monthly Expenses (f-month wujud) -> chip "Bulan Semasa"; Yearly
    // Expenses (f-month tiada) -> chip "Tahun semasa" (m: 'all').
    var hasMonth = !!document.getElementById('f-month');
    var defs = hasMonth
      ? [{ label: window.ftT('currentMonth') + ' (' + monthNames()[LATEST_M] + ' ' + LATEST_Y + ')', y: LATEST_Y, m: LATEST_M }]
      : [{ label: window.ftT('currentYear') + ' (' + LATEST_Y + ')', y: LATEST_Y, m: 'all' }];
    defs.forEach(function (d) {
      var chip = document.createElement('button'); chip.type = 'button';
      chip.className = 'chip'; chip.textContent = d.label;
      chip.dataset.y = d.y; chip.dataset.m = d.m;
      chip.addEventListener('click', function () { applyPeriod(d.y, d.m); });
      row.appendChild(chip);
    });
  }

  function updateChips(f) {
    var row = document.getElementById('quick-filters');
    if (!row) return;
    row.querySelectorAll('.chip').forEach(function (chip) {
      chip.classList.toggle('active', chip.dataset.y === f.y && chip.dataset.m === f.m);
    });
  }

  function ovFrom() {
    var y = parseInt(LATEST_Y, 10), m = parseInt(LATEST_M, 10) - 11;
    if (m < 1) { m += 12; y -= 1; }
    return y + '-' + (m < 10 ? '0' : '') + m + '-01';
  }

  // Penyata bank penuh bermula Nov 2025: tempoh yg ada tarikh lebih awal = belanja tak lengkap.
  // Net needs both sides. It stays hidden for months before the bank statements are complete (profile.json) and for a ledger with no income yet.
  var FULL_FROM = window.FT_PROFILE.fullFrom;
  function isIncomplete(rows) { return NO_INCOME || rows.some(function (r) { return r.date < FULL_FROM; }); }
  function netHiddenTxt(key) {
    if (NO_INCOME) return window.ftT('noIncomeNote');
    return window.ftFmt(key, [monthNames()[FULL_FROM.slice(5, 7)] + ' ' + FULL_FROM.slice(0, 4)]);
  }

  function renderOvChips() {
    var row = document.getElementById('ov-range');
    if (!row) return;
    row.innerHTML = '';
    [['12m', 'ovLast12'], ['all', 'ovAll']].forEach(function (d) {
      var chip = document.createElement('button'); chip.type = 'button';
      chip.className = 'chip' + (ovRange === d[0] ? ' active' : ''); chip.textContent = window.ftT(d[1]);
      chip.setAttribute('aria-pressed', ovRange === d[0] ? 'true' : 'false');
      chip.addEventListener('click', function () { ovRange = d[0]; state.category = null; renderOvChips(); renderAll(); });
      row.appendChild(chip);
    });
  }

  function currentFilter() {
    // Overview tiada filter-bar langsung (sentiasa keseluruhan). Monthly
    // Expenses ada f-year+f-month. Yearly Expenses ada f-year je (m
    // kekal 'all' - matchesFilter() so cuma check tahun, bukan bulan).
    var yearSel = document.getElementById('f-year');
    if (!yearSel) return { y: 'all', m: 'all', from: (document.getElementById('ov-range') && ovRange === '12m') ? ovFrom() : '' };
    var monthSel = document.getElementById('f-month');
    return { y: yearSel.value, m: monthSel ? monthSel.value : 'all' };
  }

  function matchesFilter(t, f) {
    if (f.y !== 'all' && yearOf(t.date) !== f.y) return false;
    if (f.m !== 'all' && t.date.slice(5, 7) !== f.m) return false;
    if (f.from && t.date < f.from) return false;
    return true;
  }

  function matchesCategory(t) {
    return !state.category || t.category === state.category;
  }

  // Skrin sempit + banyak lajur: bagi setiap lajur lebar minimum & carta boleh skrol ke sisi
  // (kalau tak, 85 bulan dimampat ke ~340px -> bar halus tak nampak). Skrol ke hujung (terkini).
  function scrollifyChart(container) {
    var narrow = window.matchMedia('(max-width: 60rem)').matches;
    var n = container.querySelectorAll('.month-col').length;
    // Carta harian (<=31 lajur): MUAT SATU SKRIN (bar nipis), tiada skrol ke sisi - keputusan user (Round 166).
    if (container.id === 'day-chart') { container.style.minWidth = ''; return; }
    var wrap = container.parentNode.classList.contains('chart-scroll') ? container.parentNode : null;
    if (!narrow || n <= 12) { container.style.minWidth = ''; return; }
    if (!wrap) {
      wrap = document.createElement('div'); wrap.className = 'chart-scroll';
      container.parentNode.insertBefore(wrap, container); wrap.appendChild(container);
    }
    container.style.minWidth = (n * 30 + 28 + 32) + 'px';
    wrap.scrollLeft = wrap.scrollWidth;
  }

  function renderKPIs(rows) {
    var income = 0, expense = 0;
    rows.forEach(function (r) { income += incOf(r); expense += expOf(r); });
    setMoney(document.getElementById('kpi-income'), fmtRM(income));
    setMoney(document.getElementById('kpi-expense'), fmtRM(expense));
    var net = income - expense;
    var hideNet = isIncomplete(rows);   // tempoh ada bulan tanpa penyata penuh: Net/Kadar Simpanan terlebih, jadi sorok
    var netEl = document.getElementById('kpi-net');
    // fmtRM guna Math.abs - tanpa tanda, net negatif nampak macam untung. Letak "-" + warna merah.
    if (hideNet) { netEl.textContent = '–'; }
    else {
      // Hero: "RM" kecil, perpuluhan pudar. textContent (bukan innerHTML dgn data) - hanya nombor terformat.
      var parts = fmtRM(net).replace(/^RM\s*/, '').split('.');
      netEl.textContent = '';
      if (net < -0.005) netEl.appendChild(document.createTextNode('-'));
      var cur = document.createElement('span'); cur.className = 'cur'; cur.textContent = 'RM'; netEl.appendChild(cur);
      netEl.appendChild(document.createTextNode(parts[0]));
      var cents = document.createElement('span'); cents.className = 'cents'; cents.textContent = '.' + (parts[1] || '00'); netEl.appendChild(cents);
    }
    netEl.title = hideNet ? netHiddenTxt('hiddenIncomplete') : '';
    var card = netEl.closest('.kpi');
    if (card) { card.classList.toggle('neg', !hideNet && net < -0.005); card.classList.toggle('good', !hideNet && net >= -0.005); }
    // Kadar simpanan = net / income, minimum 0%: negatif = belanja > pendapatan = tiada simpanan (papar 0%).
    // "-" hanya bila tiada pendapatan DAN net tak negatif (tiada apa nak dikira).
    var srEl = document.getElementById('kpi-savings');
    if (srEl) {
      var sr = income > 0.005 ? Math.max(0, Math.round(net / income * 100)) : (net < -0.005 ? 0 : null);
      srEl.textContent = hideNet ? '–' : (sr === null ? '-' : sr + '%');
      srEl.title = hideNet ? netHiddenTxt('hiddenIncomplete') : ((sr === 0 && net < -0.005) ? window.ftT('srNone') : '');
      var srCard = srEl.closest('.kpi');
      if (srCard) { srCard.classList.toggle('neg', !hideNet && net < -0.005); srCard.classList.toggle('good', !hideNet && net >= -0.005); }
      // Liputan data: penyata bank penuh bermula Nov 2025. Tempoh sebelum itu belanja tak lengkap -> Net/Kadar Simpanan disorok.
      var incomplete = hideNet;
      var covEl = document.getElementById('kpi-coverage');
      if (!covEl && srCard && srCard.parentElement) {
        covEl = document.createElement('div'); covEl.id = 'kpi-coverage'; covEl.className = 'note';
        covEl.style.margin = '6px 0 0';
        srCard.parentElement.insertAdjacentElement('afterend', covEl);
      }
      if (covEl) { covEl.textContent = incomplete ? netHiddenTxt('covNote') : ''; covEl.style.display = incomplete ? '' : 'none'; }
    }
  }

  // Overview + 'Semua sejarah' (10 tahun lebih): bar bulanan terlalu nipis, jadi trend kanan dipaparkan ikut TAHUN.
  function yearlyTrend() {
    return !!document.getElementById('ov-range') && ovRange === 'all';
  }

  function renderMonthChart(f) {
    var byIncome = {}, byExpense = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer) return;
      if (f.from && t.date.slice(0, 7) < f.from.slice(0, 7)) return;
      var mk = yearlyTrend() ? t.date.slice(0, 4) : t.date.slice(0, 7);
      byIncome[mk] = (byIncome[mk] || 0) + incOf(t);
      byExpense[mk] = (byExpense[mk] || 0) + expOf(t);
    });
    var months = Object.keys(Object.assign({}, byIncome, byExpense)).sort();
    var maxV = 1;
    months.forEach(function (m) { maxV = Math.max(maxV, byIncome[m] || 0, byExpense[m] || 0); });
    var container = document.getElementById('month-chart');
    container.innerHTML = '';
    maxV = niceMax(maxV);
    renderGrid(container, maxV);
    var anyFilter = f.y !== 'all' || f.m !== 'all' || !!f.from;
    // Lebih 8 bulan - label tiap kolum jadi padat/bertindih pada skrin
    // sempit, jadi papar setiap-N label je (bar tetap render semua bulan).
    var labelEvery = yearlyTrend() ? 1 : (months.length > 16 ? 3 : (months.length > 8 ? 2 : 1));
    // Nama bulan PENDEK ("Jan") utk semua bulan; tahun di baris kedua pada bulan pertama dan setiap Januari.
    var shortLabels = !yearlyTrend();
    months.forEach(function (mk, idx) {
      var yy = mk.slice(0, 4), mm = mk.slice(5, 7);
      var selected = (f.y === 'all' || f.y === yy) && (f.m === 'all' || f.m === mm) && (!f.from || mk >= f.from.slice(0, 7));
      var inc = Math.max(byIncome[mk] || 0, 0), exp = Math.max(byExpense[mk] || 0, 0);
      var monthLabel = yearlyTrend() ? yy : monthNames()[mm] + ' ' + yy;
      var col = document.createElement('div'); col.className = 'month-col';
      var bars = document.createElement('div'); bars.className = 'month-bars';
      var incBar = document.createElement('div');
      incBar.className = 'mbar income' + (anyFilter && !selected ? ' dim' : '');
      incBar.style.height = Math.max(inc / maxV * 100, inc ? 1 : 0) + '%';
      incBar.setAttribute('data-tooltip', monthLabel + ' - ' + window.ftT('income') + ': ' + fmtRM(inc));
      var expBar = document.createElement('div');
      expBar.className = 'mbar expense' + (anyFilter && !selected ? ' dim' : '');
      expBar.style.height = Math.max(exp / maxV * 100, exp ? 1 : 0) + '%';
      expBar.setAttribute('data-tooltip', monthLabel + ' - ' + window.ftT('expense') + ': ' + fmtRM(exp));
      bars.appendChild(incBar); bars.appendChild(expBar);
      col.appendChild(bars);
      var label = document.createElement('div');
      label.className = 'month-label' + (selected && anyFilter ? ' selected' : '');
      if (shortLabels) {
        label.textContent = monthNames()[mm] + (idx === 0 || mm === '01' ? '\n' + yy : '');
      } else if (idx % labelEvery === 0 || (selected && anyFilter)) {
        label.textContent = monthLabel;
      }
      col.appendChild(label);
      container.appendChild(col);
    });
    scrollifyChart(container);
    if (window.wireTooltips) window.wireTooltips(container);
  }

  // ---- Jalur carta Overview/Yearly/Monthly (#chart-band): donut campuran belanja + garis Net terkumpul ----
  var NS = 'http://www.w3.org/2000/svg';
  function signedRM(v) { return (v < -0.005 ? '-' : '') + fmtRM(v); }

  // Donut: 6 kategori belanja teratas + "selebihnya". Satu hue (--bar-neutral) berperingkat, kategori dibezakan oleh LABEL dlm senarai
  // (selaras keputusan 'warna kategori flat'). Klik kepingan/baris = tapis kategori (sama spt senarai kategori).
  function renderMix(rows) {
    var wrap = document.getElementById('mix-wrap');
    if (!wrap) return;
    var byCat = {}, total = 0;
    rows.forEach(function (r) {
      var v = expOf(r);
      if (v !== 0) byCat[r.category] = (byCat[r.category] || 0) + v;
    });
    var list = Object.keys(byCat).filter(function (c) { return byCat[c] > 0.005; })
      .sort(function (a, b) { return byCat[b] - byCat[a]; });
    list.forEach(function (c) { total += byCat[c]; });
    wrap.textContent = '';
    if (!list.length) { wrap.textContent = window.ftT('chartEmpty'); wrap.className = 'note'; return; }
    wrap.className = 'mix';
    var TOP = 6, items = list.slice(0, TOP).map(function (c) { return { cat: c, v: byCat[c] }; });
    if (list.length > TOP) {
      var rest = 0; list.slice(TOP).forEach(function (c) { rest += byCat[c]; });
      items.push({ cat: null, v: rest });
    }
    var R = 46, C = 2 * Math.PI * R, GAP = items.length > 1 ? 1.5 : 0, acc = 0;
    var ring = document.createElement('div'); ring.className = 'mix-ring';
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 120 120'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', window.ftT('mixTitle'));
    items.forEach(function (it, i) {
      var share = it.v / total, len = Math.max(share * C - GAP, 0.5);
      var seg = document.createElementNS(NS, 'circle');
      seg.setAttribute('cx', 60); seg.setAttribute('cy', 60); seg.setAttribute('r', R);
      seg.setAttribute('class', 'mix-seg ' + (it.cat ? 'mix-s' + i : 'mix-other') + (it.cat && state.category === it.cat ? ' on' : '') + ' priv');
      seg.setAttribute('stroke-dasharray', len.toFixed(2) + ' ' + (C - len).toFixed(2));
      seg.setAttribute('stroke-dashoffset', (-acc * C).toFixed(2));
      seg.setAttribute('transform', 'rotate(-90 60 60)');
      var name = it.cat ? window.ftCatLabel(it.cat) : window.ftT('mixOther');
      seg.setAttribute('data-tooltip', name + ': ' + fmtRM(it.v) + ' (' + Math.round(share * 100) + '%)');
      if (it.cat) seg.addEventListener('click', function () { state.category = (state.category === it.cat) ? null : it.cat; renderAll(); });
      svg.appendChild(seg);
      acc += share;
      it.share = share; it.name = name; it.idx = i;
    });
    ring.appendChild(svg);
    var ctr = document.createElement('div'); ctr.className = 'mix-center';
    var amt = document.createElement('b'); amt.className = 'priv'; amt.textContent = 'RM ' + fmtAxis(total);
    var lab = document.createElement('span'); lab.textContent = window.ftT('mixSpent');
    ctr.appendChild(amt); ctr.appendChild(lab); ring.appendChild(ctr);
    var leg = document.createElement('div'); leg.className = 'mix-legend';
    items.forEach(function (it) {
      var el = document.createElement(it.cat ? 'button' : 'div');
      if (it.cat) { el.type = 'button'; el.setAttribute('aria-pressed', state.category === it.cat ? 'true' : 'false'); }
      el.className = 'mix-row' + (it.cat && state.category === it.cat ? ' active' : '');
      var sw = document.createElement('span'); sw.className = 'mix-sw ' + (it.cat ? 'mix-s' + it.idx : 'mix-other'); sw.setAttribute('aria-hidden', 'true');
      var nm = document.createElement('span'); nm.className = 'mix-name'; nm.textContent = it.name; nm.title = it.name;
      var pc = document.createElement('span'); pc.className = 'mix-pct pct'; pc.textContent = Math.round(it.share * 100) + '%';
      el.appendChild(sw); el.appendChild(nm); el.appendChild(pc);
      if (it.cat) el.addEventListener('click', function () { state.category = (state.category === it.cat) ? null : it.cat; renderAll(); });
      leg.appendChild(el);
    });
    wrap.appendChild(ring); wrap.appendChild(leg);
    if (window.wireTooltips) window.wireTooltips(wrap);
  }

  // Garis Net terkumpul (masuk tolak belanja, dijumlah): bawah garis sifar = belanja lebih daripada masuk setakat itu.
  // Satu bulan dipilih = harian; selain itu = bulanan. Tempoh yg ada bulan tanpa penyata penuh disorok (sama polisi KPI Net).
  function renderNetLine(rows, f) {
    var wrap = document.getElementById('net-wrap');
    if (!wrap) return;
    var svg = document.getElementById('net-svg'), note = document.getElementById('net-note'), stat = document.getElementById('net-stat');
    ['.trend-yaxis', '.trend-xaxis', '.trend-dots'].forEach(function (s) { var o = wrap.querySelector(s); if (o) o.remove(); });
    svg.textContent = ''; stat.textContent = '';
    var daily = f.m !== 'all';
    if (isIncomplete(rows)) { note.textContent = netHiddenTxt('hiddenIncomplete'); wrap.style.display = 'none'; return; }
    var bucket = {}, keys = [];
    rows.forEach(function (r) {
      var k = daily ? r.date : r.date.slice(0, 7);
      if (!(k in bucket)) { bucket[k] = 0; keys.push(k); }
      bucket[k] += incOf(r) - expOf(r);
    });
    if (!keys.length) { note.textContent = window.ftT('chartEmpty'); wrap.style.display = 'none'; return; }
    keys.sort();
    var series = [];   // [{label, v, x label}] berterusan (tiada jurang): hari 1..akhir, atau bulan pertama..akhir
    var run = 0, i;
    if (daily) {
      var ym = keys[0].slice(0, 7), last = parseInt(keys[keys.length - 1].slice(8, 10), 10);
      for (i = 1; i <= last; i++) {
        var dk = ym + '-' + (i < 10 ? '0' : '') + i;
        run += bucket[dk] || 0;
        series.push({ v: run, text: i + ' ' + monthNames()[ym.slice(5, 7)], tick: String(i) });
      }
    } else {
      var y = parseInt(keys[0].slice(0, 4), 10), m = parseInt(keys[0].slice(5, 7), 10), endK = keys[keys.length - 1];
      for (;;) {
        var mk = y + '-' + (m < 10 ? '0' : '') + m;
        run += bucket[mk] || 0;
        series.push({ v: run, text: monthNames()[mk.slice(5, 7)] + ' ' + y, mon: monthNames()[mk.slice(5, 7)], jan: m === 1, yr: y });
        if (mk >= endK) break;
        m++; if (m > 12) { m = 1; y++; }
      }
    }
    note.textContent = window.ftT('netNote');
    wrap.style.display = '';
    var lo = 0, hi = 0;
    series.forEach(function (p) { lo = Math.min(lo, p.v); hi = Math.max(hi, p.v); });
    var span = (hi - lo) || 1, raw = span / 4, k10 = Math.pow(10, Math.floor(Math.log10(raw))), step = 10 * k10;
    [1, 2, 2.5, 5, 10].some(function (s) { if (s * k10 >= raw) { step = s * k10; return true; } return false; });
    var lo2 = Math.floor(lo / step) * step, hi2 = Math.ceil(hi / step) * step;
    if (hi2 === lo2) hi2 = lo2 + step;
    var W = 1000, H = 200, plotH = H - 22;
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    var dl = document.createElement('div'); dl.className = 'trend-dots'; wrap.appendChild(dl);
    var xax = document.createElement('div'); xax.className = 'trend-xaxis'; xax.setAttribute('aria-hidden', 'true'); wrap.appendChild(xax);
    var axis = document.createElement('div'); axis.className = 'trend-yaxis'; axis.setAttribute('aria-hidden', 'true');
    wrap.classList.add('has-yaxis');
    function yAt(v) { return plotH - (v - lo2) / (hi2 - lo2) * plotH; }
    function line(x1, y1, x2, y2, cls) {
      var l = document.createElementNS(NS, 'line');
      l.setAttribute('x1', x1.toFixed(1)); l.setAttribute('x2', x2.toFixed(1)); l.setAttribute('y1', y1.toFixed(1)); l.setAttribute('y2', y2.toFixed(1));
      l.setAttribute('class', cls); svg.appendChild(l); return l;
    }
    for (var t = lo2; t <= hi2 + step / 2; t += step) {
      var yy = yAt(t);
      line(0, yy, W, yy, Math.abs(t) < step / 2 ? 'trend-base' : 'trend-grid');
      var tk = document.createElement('span'); tk.className = 'y-tick'; tk.style.top = (yy / H * 100).toFixed(2) + '%';
      tk.textContent = (t < -0.005 ? '-' : '') + fmtAxis(Math.abs(t));
      axis.appendChild(tk);
    }
    wrap.appendChild(axis);
    function xAt(j) { return series.length > 1 ? j / (series.length - 1) * W : W / 2; }
    function seg(x0, v0, x1, v1) {
      var neg = v0 < -0.005 || v1 < -0.005, col = neg ? 'var(--series-2)' : 'var(--series-1)';
      var a = document.createElementNS(NS, 'polygon');
      a.setAttribute('points', [[x0, yAt(v0)], [x1, yAt(v1)], [x1, yAt(0)], [x0, yAt(0)]]
        .map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
      a.setAttribute('style', 'fill:' + col + '; opacity:0.12'); svg.appendChild(a);
      var l = line(x0, yAt(v0), x1, yAt(v1), 'trend-line'); l.setAttribute('style', 'stroke:' + col);
    }
    for (i = 1; i < series.length; i++) {
      var a0 = series[i - 1].v, a1 = series[i].v, xa = xAt(i - 1), xb = xAt(i);
      if ((a0 < -0.005 && a1 > 0.005) || (a0 > 0.005 && a1 < -0.005)) {
        var tz = a0 / (a0 - a1), xm = xa + tz * (xb - xa);
        seg(xa, a0, xm, 0); seg(xm, 0, xb, a1);
      } else { seg(xa, a0, xb, a1); }
    }
    series.forEach(function (p, j) {
      addTrendDot(svg, xAt(j) / W, yAt(p.v) / H, p.v < -0.005 ? 'var(--series-2)' : 'var(--series-1)', p.text + ': ' + signedRM(p.v));
    });
    var every = daily ? 5 : (series.length > 16 ? 3 : (series.length > 6 ? 3 : 1));
    var multiYear = !daily && series[0].yr !== series[series.length - 1].yr;   // tahun pada label hanya bila tempoh merentas tahun
    series.forEach(function (p, j) { if (!daily) p.tick = p.mon + (multiYear && (p.jan || j === 0) ? ' ' + p.yr : ''); });
    series.forEach(function (p, j) {
      if (daily ? (j === 0 || (j + 1) % every === 0) : (j % every === 0)) {
        addXLabel(svg, xAt(j) / W, p.tick);
        if (j === 0) { var fl = xax.lastChild; if (fl) fl.style.transform = 'none'; }   // label pertama sejajar kiri, tak langgar paksi-Y
      }
    });
    var end = series[series.length - 1].v;
    stat.textContent = window.ftFmt('netEnd', [signedRM(end)]);
    stat.className = 'note priv';
    if (window.wireTooltips) window.wireTooltips(wrap);
  }

  // ---- Jadual tahun-ke-tahun (page Yearly, #yoy-body): setiap tahun vs tahun sebelumnya, pil delta ----
  // Penyata bank penuh bermula Nov 2025: tahun yg bermula sebelum itu tak lengkap. Net/Kadar Simpanan disorok utk tahun itu (polisi KPI);
  // delta Masuk/Belanja tetap dipapar tetapi bertanda anggaran (pil garis putus) bila salah satu tahun tak lengkap. Tahun terkini (belum
  // habis) dibanding dgn tahun lepas pada bulan yg sama (Jan..bulan terkini), bukan tahun penuh.
  function yoyComplete(y) { return !NO_INCOME && y + '-01' >= FULL_FROM; }
  function renderYoY() {
    var tb = document.getElementById('yoy-body');
    if (!tb) return;
    var agg = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer) return;
      var y = yearOf(t.date), m = parseInt(t.date.slice(5, 7), 10);
      var a = agg[y] || (agg[y] = { inc: [], exp: [] });
      a.inc[m] = (a.inc[m] || 0) + incOf(t); a.exp[m] = (a.exp[m] || 0) + expOf(t);
    });
    function sum(y, k, upto) { var s = 0, a = agg[y] ? agg[y][k] : []; for (var m = 1; m <= upto; m++) s += a[m] || 0; return s; }
    function pill(cls, text, tip) {
      var p = document.createElement('span'); p.className = 'dl-pill ' + cls; p.textContent = text;
      if (tip) p.setAttribute('data-tooltip', tip);
      return p;
    }
    // good = 'naik baik' (masuk/net/simpanan naik) atau 'turun baik' (belanja turun)
    function deltaPill(cur, prev, upIsGood, est, kind) {
      var diff = cur - prev, flat = kind === 'pct' ? Math.abs(diff) < 0.005 * Math.max(Math.abs(prev), 1) : Math.abs(diff) < 0.5;
      var txt, arrow = flat ? '' : (diff > 0 ? '\u25B2 ' : '\u25BC ');
      if (kind === 'pct') {
        if (prev <= 0.005) return pill('est', window.ftT('yoyNew'));
        txt = arrow + Math.abs(Math.round(diff / prev * 100)) + '%';
      } else if (kind === 'pp') { txt = arrow + Math.abs(Math.round(diff)) + ' ' + window.ftT('yoyPP'); }
      else { txt = arrow + fmtRM(diff); }
      var cls = flat ? 'flat' : ((diff > 0) === upIsGood ? 'good' : 'bad');
      return pill(cls + (est ? ' est' : ''), txt, est ? window.ftT('yoyApprox') : '');
    }
    var years = ALL_YEARS.slice().sort().reverse();
    tb.textContent = '';
    years.forEach(function (y) {
      var py = String(parseInt(y, 10) - 1), hasPrev = !!agg[py];
      var upto = (y === LATEST_Y) ? parseInt(LATEST_M, 10) : 12;
      var comp = yoyComplete(y), pcomp = hasPrev && yoyComplete(py), est = !comp || !pcomp;
      var inc = sum(y, 'inc', upto), exp = sum(y, 'exp', upto);
      var tr = document.createElement('tr');
      // Phone layout: the last two columns become labelled lines, left out for years where they are unknown.
      if (comp) { tr.className = 'yoy-full'; ['net', 'rate'].forEach(function (k, i) { var h = tb.parentNode.tHead.rows[0].cells[3 + i]; tr.setAttribute('data-' + k, window.FT_LANG === 'ms' ? h.dataset.ms : h.dataset.en); }); }
      var th = document.createElement('td'); th.textContent = y;
      var tag = (y === LATEST_Y ? window.ftT('yoyToDate') : '') + (!comp ? (y === LATEST_Y ? ' · ' : '') + window.ftT('yoyPartial') : '');
      if (tag) { var n = document.createElement('div'); n.className = 'note'; n.style.margin = '2px 0 0'; n.textContent = tag; th.appendChild(n); }
      tr.appendChild(th);
      function cell(text, pillEl) {
        var td = document.createElement('td'); td.className = 'amt';
        var v = document.createElement('div'); setMoney(v, text); td.appendChild(v);
        if (pillEl) td.appendChild(pillEl);
        tr.appendChild(td);
      }
      cell(fmtRM(inc), hasPrev ? deltaPill(inc, sum(py, 'inc', upto), true, est, 'pct') : null);
      cell(fmtRM(exp), hasPrev ? deltaPill(exp, sum(py, 'exp', upto), false, est, 'pct') : null);
      var net = inc - exp, pinc = hasPrev ? sum(py, 'inc', upto) : 0, pexp = hasPrev ? sum(py, 'exp', upto) : 0, pnet = pinc - pexp;
      var sr = inc > 0.005 ? Math.max(0, net / inc * 100) : null, psr = pinc > 0.005 ? Math.max(0, pnet / pinc * 100) : null;
      if (!comp) {
        cell('\u2013', null);
        var d = document.createElement('td'); d.className = 'amt'; d.textContent = '\u2013'; d.title = netHiddenTxt('hiddenIncomplete'); tr.appendChild(d);
      } else {
        var np = (hasPrev && pcomp) ? deltaPill(net, pnet, true, false, 'rm') : null;
        var nTd = document.createElement('td'); nTd.className = 'amt';
        var nv = document.createElement('div'); nv.textContent = (net < -0.005 ? '-' : '') + fmtRM(net); nTd.appendChild(nv); if (np) nTd.appendChild(np); tr.appendChild(nTd);
        var sTd = document.createElement('td'); sTd.className = 'amt';
        var sv = document.createElement('div'); sv.textContent = sr === null ? '-' : Math.round(sr) + '%'; sTd.appendChild(sv);
        if (hasPrev && pcomp && sr !== null && psr !== null) sTd.appendChild(deltaPill(sr, psr, true, false, 'pp'));
        tr.appendChild(sTd);
      }
      tb.appendChild(tr);
    });
    if (window.wireTooltips) window.wireTooltips(tb);
  }

  // ---- Kalendar haba belanja harian (Overview, #cal-wrap): gaya & kelas sama dgn page Patterns (.pt-*), tetingkap = 12 bulan Overview ----
  // Belanja harian = jumlah expOf (keluar tolak masuk, bukan pendapatan, tanpa pindahan sendiri). Warna = kuartil hari berbelanja.
  // Petak TIDAK guna data-tooltip dgn wireTooltips (365 perhentian tab); pengendali sendiri + roving tabindex seperti Patterns.
  function renderCalendar() {
    var host = document.getElementById('cal-wrap');
    if (!host) return;
    var startKey = ovFrom(), endKey = maxDate, spend = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || t.date < startKey || t.date > endKey) return;
      spend[t.date] = (spend[t.date] || 0) + expOf(t);
    });
    function pad(n) { return (n < 10 ? '0' : '') + n; }
    function isoD(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
    function parseD(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); }
    var loc = window.FT_LANG === 'ms' ? 'ms-MY' : 'en-GB';
    var cells = [], d = parseD(startKey), end = parseD(endKey);
    while (d <= end) { var k = isoD(d); cells.push({ date: new Date(d.getTime()), v: Math.max(0, spend[k] || 0) }); d.setDate(d.getDate() + 1); }
    host.textContent = '';
    var noteEl = document.getElementById('cal-note');
    if (noteEl) noteEl.textContent = ovRange === 'all' ? window.ftT('calCap') : '';
    if (!cells.length) return;
    var pos = cells.filter(function (c) { return c.v > 0; }).map(function (c) { return c.v; }).sort(function (a, b) { return a - b; });
    function q(p) { return pos.length ? pos[Math.min(pos.length - 1, Math.floor(p * pos.length))] : 0; }
    var th = [q(0.25), q(0.5), q(0.75)];
    var lead = (cells[0].date.getDay() + 6) % 7, weeks = Math.ceil((cells.length + lead) / 7);
    var body = document.createElement('div'); body.className = 'pt-body'; body.style.setProperty('--pt-weeks', weeks);
    var wd = document.createElement('div'); wd.className = 'pt-wd';
    for (var i = 0; i < 7; i++) {
      var s = document.createElement('span'); s.textContent = new Date(2024, 0, 1 + i).toLocaleDateString(loc, { weekday: 'short' }); wd.appendChild(s);
    }
    var wrap = document.createElement('div'); wrap.className = 'pt-scroll';
    var inner = document.createElement('div'); inner.className = 'pt-inner';
    var months = document.createElement('div'); months.className = 'pt-months'; months.style.gridTemplateColumns = 'repeat(' + weeks + ', var(--pt-cell))';
    var grid = document.createElement('div'); grid.className = 'pt-grid'; grid.setAttribute('role', 'group');
    grid.setAttribute('aria-label', window.ftT('ptAria')); grid.style.gridTemplateColumns = 'repeat(' + weeks + ', var(--pt-cell))';
    var tip = document.getElementById('viz-tooltip'), focusables = [], lastCol = -9;
    function showTip(el, e) {
      if (!tip) return;
      // Teks penuh dlm data-cal-tip (BUKAN data-tooltip: tooltip.js akan beri tabindex=0 pada setiap petak = 365 perhentian tab). Mod privasi: tarikh sahaja.
      var t = document.documentElement.classList.contains('privacy') ? (el.getAttribute('data-date-label') || '') : (el.getAttribute('data-cal-tip') || '');
      tip.textContent = t; tip.style.display = t ? 'block' : 'none';
      var r = el.getBoundingClientRect(), x = e && e.clientX ? e.clientX : r.left + r.width / 2, y = e && e.clientY ? e.clientY : r.top;
      tip.style.left = Math.min(x + 14, window.innerWidth - 290) + 'px'; tip.style.top = Math.max(y - 10, 8) + 'px';
    }
    function hideTip() { if (tip) tip.style.display = 'none'; }
    cells.forEach(function (c, idx) {
      var p = idx + lead, col = Math.floor(p / 7) + 1, row = (p % 7) + 1;
      var lv = c.v <= 0 ? 0 : (c.v <= th[0] ? 1 : (c.v <= th[1] ? 2 : (c.v <= th[2] ? 3 : 4)));
      var el = document.createElement('div'); el.className = 'pt-cell lv' + lv; el.style.gridColumn = col; el.style.gridRow = row;
      var label = c.date.toLocaleDateString(loc, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
      el.setAttribute('data-date-label', label);
      el.setAttribute('data-cal-tip', label + ' \u00B7 ' + (c.v > 0 ? fmtRM(c.v) : window.ftT('ptNoSpend')));
      el.tabIndex = -1; el.setAttribute('role', 'img'); el.setAttribute('aria-label', label);
      el.addEventListener('pointerenter', function (e) { showTip(el, e); });
      el.addEventListener('pointermove', function (e) { showTip(el, e); });
      el.addEventListener('pointerleave', hideTip);
      el.addEventListener('focus', function () { showTip(el); });
      el.addEventListener('blur', hideTip);
      grid.appendChild(el); focusables.push(el);
      if ((c.date.getDate() === 1 || idx === 0) && col - lastCol >= 3 && !(idx === 0 && c.date.getDate() > 7)) {
        var m = document.createElement('span'); m.className = 'pt-month';
        m.textContent = c.date.toLocaleDateString(loc, { month: 'short' });
        m.style.gridColumn = col + ' / span 3'; m.style.gridRow = 1; months.appendChild(m); lastCol = col;
      }
    });
    var cur = focusables.length - 1; focusables[cur].tabIndex = 0;
    grid.addEventListener('keydown', function (e) {
      var mv = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1, Home: -cur, End: focusables.length };
      if (mv[e.key] === undefined) return;
      e.preventDefault();
      var n = Math.max(0, Math.min(focusables.length - 1, cur + mv[e.key]));
      focusables[cur].tabIndex = -1; cur = n; focusables[cur].tabIndex = 0; focusables[cur].focus();
    });
    inner.appendChild(months); inner.appendChild(grid); wrap.appendChild(inner);
    body.appendChild(wd); body.appendChild(wrap); host.appendChild(body);
    wrap.scrollLeft = wrap.scrollWidth;   // paling terkini kelihatan
  }

  // Warna kategori FLAT sengaja - satu hue utk semua kategori belanja
  // (--series-2), satu hue utk semua kategori pendapatan (--series-1). Pernah
  // cuba bagi setiap kategori hue sendiri (palette 7-slot) - terlalu banyak
  // keputusan warna (custom hue order boleh jadi terlalu dekat secara
  // perceptual - lihat PROGRESS.md Round 15) utk faedah yang kecil. Flat
  // lagi senang "identify": expense = satu warna konsisten, income = satu
  // warna konsisten, kategori dibezakan oleh LABEL bukan kaler.

  function categoryTotals(rows) {
    var byCat = {};
    rows.forEach(function (r) {
      if (INCOME_CATS.has(r.category)) return;
      byCat[r.category] = (byCat[r.category] || 0) + (r.money_out - r.money_in);
    });
    return byCat;
  }

  // Bulan semasa belum habis: banding dgn bulan lepas HANYA setakat hari yg sama (hari terakhir ada data), bukan bulan penuh.
  // Pulang '' (banding penuh) utk bulan lampau; kalau bulan dipilih = bulan kalendar semasa, pulang 'DD' hari data terakhir.
  function partialCutoff(y, m) {
    var now = new Date();
    if (parseInt(y, 10) !== now.getFullYear() || parseInt(m, 10) !== now.getMonth() + 1) return '';
    var ym = y + '-' + m, last = '';
    DATA.transactions.forEach(function (t) { if (t.date.slice(0, 7) === ym && t.date > last) last = t.date; });
    return last ? last.slice(8, 10) : '';
  }

  function prevYearMonth(y, m) {
    var mNum = parseInt(m, 10) - 1, yNum = parseInt(y, 10);
    if (mNum < 1) { mNum = 12; yNum -= 1; }
    return yNum + '-' + (mNum < 10 ? '0' : '') + mNum;
  }

  function incomeCategoryTotals(rows) {
    var byCat = {};
    rows.forEach(function (r) {
      if (!INCOME_CATS.has(r.category)) return;
      byCat[r.category] = (byCat[r.category] || 0) + (r.money_in - r.money_out);
    });
    return byCat;
  }

  function renderCategoryBarChart(containerId, byCat, kind) {
    var container = document.getElementById(containerId);
    if (!container) return;
    var items = Object.entries(byCat).filter(function (kv) { return kv[1] > 0.01; })
      .sort(function (a, b) { return b[1] - a[1]; });
    container.innerHTML = '';
    if (!items.length) {
      var note = document.createElement('div'); note.className = 'note';
      note.textContent = window.ftT('noData'); container.appendChild(note); return;
    }
    var maxV = items[0][1];
    items.forEach(function (kv) {
      var cat = kv[0], val = kv[1], label_text = window.ftCatLabel(cat);
      var row =document.createElement('div'); row.className = 'bar-row';
      var label = document.createElement('div'); label.className = 'bar-label'; label.title = label_text; label.textContent = label_text;
      var track = document.createElement('div'); track.className = 'bar-track';
      var fill = document.createElement('div'); fill.className = 'bar-fill';
      if (kind === 'expense') fill.style.background = 'var(--series-2)';
      fill.style.width = Math.max(val / maxV * 100, 1.5) + '%';
      fill.setAttribute('data-tooltip', label_text + ': ' + fmtRM(val));
      track.appendChild(fill);
      var amount = document.createElement('div'); amount.className = 'bar-amount'; amount.textContent = fmtRM(val);
      row.appendChild(label); row.appendChild(track); row.appendChild(amount);
      container.appendChild(row);
    });
    if (window.wireTooltips) window.wireTooltips(container);
  }

  function buildCategoryCardGrid(containerId, byCat, prevByCat, isSingleMonth, kind) {
    var container = document.getElementById(containerId);
    if (!container) return;
    var items = Object.entries(byCat).filter(function (kv) { return kv[1] > 0.01; })
      .sort(function (a, b) { return b[1] - a[1]; });
    container.innerHTML = '';
    if (!items.length) {
      var note = document.createElement('div'); note.className = 'note';
      note.textContent = window.ftT('noData'); container.appendChild(note); return;
    }
    var total = items.reduce(function (s, kv) { return s + kv[1]; }, 0);
    var maxV = items[0][1];
    var pctSuffix = kind === 'income' ? window.ftT('pctOfIncome') : window.ftT('pctOfExpense');
    items.forEach(function (kv) {
      var cat = kv[0], val = kv[1], label_text = window.ftCatLabel(cat);
      var card = document.createElement('button'); card.type = 'button';
      card.className = 'cat-card' + (kind === 'income' ? ' income' : '') + (state.category === cat ? ' active' : '');
      var head = document.createElement('div'); head.className = 'head';
      var avatar = document.createElement('div'); avatar.className = 'avatar sm'; avatar.textContent = label_text.charAt(0).toUpperCase();
      var name = document.createElement('div'); name.className = 'cat-name'; name.textContent = label_text;
      head.appendChild(avatar); head.appendChild(name);
      var amt = document.createElement('div'); amt.className = 'amt'; amt.textContent = fmtRM(val);
      var pct = document.createElement('div'); pct.className = 'pct';
      pct.textContent = (total > 0 ? Math.round(val / total * 100) : 0) + pctSuffix;
      card.appendChild(head); card.appendChild(amt); card.appendChild(pct);
      if (isSingleMonth) {
        var prevVal = prevByCat[cat] || 0;
        if (prevVal > 0.01) {
          var diffPct = Math.round((val - prevVal) / prevVal * 100);
          var delta = document.createElement('div');
          delta.className = 'delta ' + (diffPct > 0 ? 'up' : 'down');
          delta.textContent = (diffPct > 0 ? '↑ ' : '↓ ') + window.ftT(diffPct > 0 ? 'up' : 'down')
            + ' ' + Math.abs(diffPct) + '% ' + window.ftT('fromLastMonth');
          card.appendChild(delta);
        } else {
          var delta2 = document.createElement('div'); delta2.className = 'delta';
          delta2.textContent = window.ftT('noPriorMonth');
          card.appendChild(delta2);
        }
      }
      var track = document.createElement('div'); track.className = 'mini-track';
      var fill = document.createElement('div'); fill.className = 'mini-fill'; fill.style.width = Math.max(val / maxV * 100, 2) + '%';
      track.appendChild(fill);
      card.appendChild(track);
      card.addEventListener('click', function () {
        state.category = (state.category === cat) ? null : cat;
        renderAll();
        if (state.category) {
          var tsel = document.getElementById('trend-select') || document.getElementById('trend-select-daily') || document.getElementById('trend-select-yearly');
          var th = tsel && tsel.previousElementSibling && tsel.previousElementSibling.previousElementSibling;
          var target = (th && th.tagName === 'H2') ? th : tsel;
          if (target && window.ftShowTabFor) window.ftShowTabFor(target);
          if (target && target.scrollIntoView) {
            var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
          }
        }
      });
      container.appendChild(card);
    });
  }

  // Senarai tersusun satu-baris (Monthly). Klik baris = tapis trend + jadual; klik lagi = nyahtapis.
  function buildCategoryList(containerId, byCat, prevByCat, isSingleMonth, kind) {
    var container = document.getElementById(containerId);
    if (!container) return;
    var items = Object.entries(byCat).filter(function (kv) { return kv[1] > 0.01; })
      .sort(function (a, b) { return b[1] - a[1]; });
    container.innerHTML = '';
    container.classList.toggle('no-delta', !isSingleMonth);
    if (!items.length) {
      var note = document.createElement('div'); note.className = 'note';
      note.textContent = window.ftT('noData'); container.appendChild(note); return;
    }
    var total = items.reduce(function (s, kv) { return s + kv[1]; }, 0);
    var maxV = items[0][1];
    var pctSuffix = kind === 'income' ? window.ftT('pctOfIncome') : window.ftT('pctOfExpense');
    items.forEach(function (kv, idx) {
      var cat = kv[0], val = kv[1], label_text = window.ftCatLabel(cat);
      var pctNum = total > 0 ? Math.round(val / total * 100) : 0;
      var row = document.createElement('button'); row.type = 'button';
      row.className = 'cat-row' + (kind === 'income' ? ' income' : '') + (idx >= 3 ? ' tail' : '') + (state.category === cat ? ' active' : '');
      row.setAttribute('aria-pressed', state.category === cat ? 'true' : 'false');
      var name = document.createElement('span'); name.className = 'cr-name'; name.textContent = label_text; name.title = label_text;
      name.insertBefore(window.ftCatIcon(cat), name.firstChild);
      var track = document.createElement('span'); track.className = 'cr-track';
      var fill = document.createElement('span'); fill.className = 'cr-fill'; fill.style.display = 'block';
      fill.style.width = Math.max(val / maxV * 100, 2) + '%'; track.appendChild(fill);
      var amt = document.createElement('span'); amt.className = 'cr-amt amt'; setMoney(amt, fmtRM(val));
      var pct = document.createElement('span'); pct.className = 'cr-pct'; pct.textContent = pctNum + '%'; pct.title = pctNum + pctSuffix;
      var delta = document.createElement('span'); delta.className = 'cr-delta';
      if (isSingleMonth) {
        var prevVal = prevByCat[cat] || 0;
        if (prevVal > 0.01) {
          var diffPct = Math.round((val - prevVal) / prevVal * 100);
          delta.className += diffPct > 0 ? ' up' : (diffPct < 0 ? ' down' : '');
          delta.textContent = (diffPct > 0 ? '↑' : (diffPct < 0 ? '↓' : '=')) + Math.abs(diffPct) + '%';
          delta.title = window.ftT(diffPct >= 0 ? 'up' : 'down') + ' ' + Math.abs(diffPct) + '% ' + window.ftT('fromLastMonth');
        } else {
          delta.textContent = '-'; delta.title = window.ftT('noPriorMonth');
        }
      }
      row.appendChild(name); row.appendChild(track); row.appendChild(amt); row.appendChild(pct); row.appendChild(delta);
      row.addEventListener('click', function () {
        state.category = (state.category === cat) ? null : cat;
        renderAll();
      });
      container.appendChild(row);
    });
    // Kategori belanja yg bersih NEGATIF (bayar balik/refund > belanja) tak muat dlm bar: tunjuk satu baris
    // + jumlah, supaya senarai sentiasa padan dgn kad KPI.
    var negSum = 0;
    Object.keys(byCat).forEach(function (k) { if (byCat[k] < -0.01) negSum += byCat[k]; });
    function sumRow(cls, label, value) {
      var r = document.createElement('div'); r.className = 'cat-row cat-sum ' + cls;
      var a = document.createElement('span'); a.className = 'cr-name'; a.textContent = label;
      var b = document.createElement('span'); b.className = 'cr-track';
      var c = document.createElement('span'); c.className = 'cr-amt amt'; c.textContent = (value < -0.005 ? '-' : '') + fmtRM(value);
      r.appendChild(a); r.appendChild(b); r.appendChild(c);
      container.appendChild(r);
    }
    if (kind === 'expense' && negSum < -0.01) sumRow('cat-neg', window.ftT('refundsNet'), negSum);
    if (kind === 'expense') sumRow('cat-total', window.ftT('catTotal'), total + negSum);
  }

  // Tab kumpulan (tetap / boleh ubah / hutang) di atas senarai belanja: tapis senarai + jumlah. Pemetaan = categories.json -> category_groups.
  var GROUP_ORDER = ['fixed', 'variable', 'debt'], GROUP_KEY = { fixed: 'grpFixed', variable: 'grpVariable', debt: 'grpDebt' };
  function groupOf(cat) { return (DATA.categoryGroups || {})[cat] || 'variable'; }
  function renderGroupTabs(byCat) {
    var bar = document.getElementById('grp-tabs');
    if (!bar) return;
    var sums = { fixed: 0, variable: 0, debt: 0 }, total = 0;
    Object.keys(byCat).forEach(function (c) { if (byCat[c] > 0.01) { sums[groupOf(c)] += byCat[c]; total += byCat[c]; } });
    if (state.group !== 'all' && sums[state.group] <= 0.01) state.group = 'all';   // kumpulan kosong utk tempoh ni
    bar.textContent = '';
    bar.setAttribute('aria-label', window.ftT('grpLabel'));
    var defs = [['all', window.ftT('grpAll'), '']].concat(GROUP_ORDER.filter(function (g) { return sums[g] > 0.01; }).map(function (g) {
      return [g, window.ftT(GROUP_KEY[g]) + ' ' + Math.round(sums[g] / total * 100) + '%', window.ftT(GROUP_KEY[g] + 'Tip')];
    }));
    defs.forEach(function (d) {
      var b = document.createElement('button'); b.type = 'button';
      b.className = 'chip' + (state.group === d[0] ? ' active' : '');
      b.textContent = d[1]; if (d[2]) b.title = d[2];
      b.setAttribute('aria-pressed', state.group === d[0] ? 'true' : 'false');
      b.addEventListener('click', function () { state.group = d[0]; renderAll(); });
      bar.appendChild(b);
    });
  }

  function renderCategoryCards(rows, f) {
    var byCat = categoryTotals(rows);
    var heading = document.getElementById('cat-section-period');
    var isSingleMonth = f.y !== 'all' && f.m !== 'all';
    if (heading) heading.textContent = isSingleMonth ? ' — ' + monthNames()[f.m] + ' ' + f.y : (f.y !== 'all' ? ' — ' + f.y : '');
    var prevByCat = {};
    if (isSingleMonth) {
      var prevYM = prevYearMonth(f.y, f.m), cut = partialCutoff(f.y, f.m);
      DATA.transactions.forEach(function (t) {
        if (t.is_self_transfer || INCOME_CATS.has(t.category) || t.date.slice(0, 7) !== prevYM || (cut && t.date.slice(8, 10) > cut)) return;
        prevByCat[t.category] = (prevByCat[t.category] || 0) + (t.money_out - t.money_in);
      });
    }
    if (document.getElementById('expense-cat-list')) {
      renderGroupTabs(byCat);
      if (state.group !== 'all') {
        [byCat, prevByCat].forEach(function (o) { Object.keys(o).forEach(function (c) { if (groupOf(c) !== state.group) delete o[c]; }); });
      }
      buildCategoryList('expense-cat-list', byCat, prevByCat, isSingleMonth, 'expense');
      return;
    }
    renderCategoryBarChart('expense-cat-chart', byCat, 'expense');
    buildCategoryCardGrid('category-cards', byCat, prevByCat, isSingleMonth, 'expense');
  }

  function renderIncomeCategoryCards(rows, f) {
    if (!document.getElementById('income-category-cards') && !document.getElementById('income-cat-list')) return;
    var byCat = incomeCategoryTotals(rows);
    var heading = document.getElementById('income-cat-section-period');
    var isSingleMonth = f.y !== 'all' && f.m !== 'all';
    if (heading) heading.textContent = isSingleMonth ? ' — ' + monthNames()[f.m] + ' ' + f.y : (f.y !== 'all' ? ' — ' + f.y : '');
    var prevByCat = {};
    if (isSingleMonth) {
      var prevYM = prevYearMonth(f.y, f.m), cut = partialCutoff(f.y, f.m);
      DATA.transactions.forEach(function (t) {
        if (t.is_self_transfer || !INCOME_CATS.has(t.category) || t.date.slice(0, 7) !== prevYM || (cut && t.date.slice(8, 10) > cut)) return;
        prevByCat[t.category] = (prevByCat[t.category] || 0) + (t.money_in - t.money_out);
      });
    }
    if (document.getElementById('income-cat-list')) {
      buildCategoryList('income-cat-list', byCat, prevByCat, isSingleMonth, 'income');
      return;
    }
    renderCategoryBarChart('income-cat-chart', byCat, 'income');
    buildCategoryCardGrid('income-category-cards', byCat, prevByCat, isSingleMonth, 'income');
  }

  function appendBold(parent, text, cls) {
    var b = document.createElement('b');
    if (cls) b.className = cls;
    b.textContent = text;
    parent.appendChild(b);
  }

  function renderNarrative(rows, f) {
    var el = document.getElementById('narrative');
    if (!el) return;
    el.innerHTML = '';
    var lang = window.FT_LANG;
    var income = 0, expense = 0;
    rows.forEach(function (r) { income += incOf(r); expense += expOf(r); });
    var byCat = categoryTotals(rows);
    var topCat = null, topVal = 0;
    Object.keys(byCat).forEach(function (c) { if (byCat[c] > topVal) { topVal = byCat[c]; topCat = c; } });
    var periodLabel = (f.m !== 'all' ? monthNames()[f.m] + ' ' : '') + (f.y !== 'all' ? f.y : window.ftT('allTime'));
    // Semua tempoh: papar julat sebenar dari data (bulan paling awal - paling akhir ada aktiviti).
    var spanFrom = '', spanTo = '';
    if (f.y === 'all' && f.m === 'all') {
      rows.forEach(function (r) {
        if (incOf(r) + expOf(r) <= 0 || !r.date) return;
        if (!spanFrom || r.date < spanFrom) spanFrom = r.date;
        if (!spanTo || r.date > spanTo) spanTo = r.date;
      });
      if (spanFrom) {
        var mn = monthNames();
        periodLabel = mn[spanFrom.slice(5, 7)] + ' ' + spanFrom.slice(0, 4) +
          (lang === 'ms' ? ' hingga ' : ' to ') +
          mn[spanTo.slice(5, 7)] + ' ' + spanTo.slice(0, 4);
      }
    }

    // Empty state: bulan tanpa aktiviti bermakna (< RM1) - jangan tunjuk "RM0.00 ... 100% lower".
    if (f.m !== 'all' && income + expense < 1) {
      var pe = document.createElement('p');
      pe.textContent = lang === 'ms'
        ? 'Belum ada transaksi untuk ' + periodLabel + '. Guna anak panah atau pilihan bulan untuk lihat bulan lain.'
        : 'No transactions for ' + periodLabel + ' yet. Use the arrows or month picker to view another month.';
      el.appendChild(pe);
      return;
    }

    // Round 176: nombor Masuk/Belanja/Net sudah ada pada hero + kad KPI -> ayat ini hanya beri tempoh + arah (tanpa ulang nombor).
    var p1 = document.createElement('p'), who = window.FT_PROFILE.owner;
    var dirKnown = !isIncomplete(rows) && Math.abs(income - expense) >= 0.005;
    var overspent = expense > income;
    if (lang === 'ms') {
      p1.appendChild(document.createTextNode(!who ? (spanFrom ? 'Dari ' : 'Dalam ') + periodLabel + (dirKnown ? ', ' : '.')
        : dirKnown ? who + (spanFrom ? ', dari ' : ', dalam ') + periodLabel + ' ' : 'Ini belanja ' + who + (spanFrom ? ' dari ' : ' dalam ') + periodLabel + '.'));
      if (dirKnown) {
        appendBold(p1, overspent ? (who ? 'belanja awak melebihi pendapatan' : 'belanja melebihi pendapatan') : (who ? 'pendapatan awak melebihi belanja' : 'pendapatan melebihi belanja'), overspent ? 'hi-neg' : 'hi-pos');
        p1.appendChild(document.createTextNode('.'));
      }
    } else {
      p1.appendChild(document.createTextNode(!who ? (spanFrom ? 'From ' : 'In ') + periodLabel + (dirKnown ? ', ' : '.')
        : dirKnown ? who + (spanFrom ? ', from ' : ', in ') + periodLabel + ' ' : 'This is ' + who + "'s spending " + (spanFrom ? 'from ' : 'in ') + periodLabel + '.'));
      if (dirKnown) {
        appendBold(p1, overspent ? 'you spent more than you brought in' : 'you brought in more than you spent', overspent ? 'hi-neg' : 'hi-pos');
        p1.appendChild(document.createTextNode('.'));
      }
    }
    el.appendChild(p1);

    if (topCat && topVal > 0.01) {
      var pct = expense > 0 ? Math.round(topVal / expense * 100) : 0;
      var p2 = document.createElement('p');
      var topLabel = window.ftCatLabel(topCat);
      if (lang === 'ms') {
        p2.appendChild(document.createTextNode('Perbelanjaan terbesar ialah '));
        appendBold(p2, topLabel);
        p2.appendChild(document.createTextNode(' (' + fmtRM(topVal) + ', ' + pct + '% daripada belanja).'));
      } else {
        p2.appendChild(document.createTextNode('Your biggest expense was '));
        appendBold(p2, topLabel);
        p2.appendChild(document.createTextNode(' (' + fmtRM(topVal) + ', ' + pct + '% of spending).'));
      }
      el.appendChild(p2);
    }

    if (f.y !== 'all' && f.m !== 'all') {
      var prevYM = prevYearMonth(f.y, f.m);
      var prevExpense = 0, cutN = partialCutoff(f.y, f.m);
      DATA.transactions.forEach(function (t) { if (!t.is_self_transfer && t.date.slice(0, 7) === prevYM && !(cutN && t.date.slice(8, 10) > cutN)) prevExpense += expOf(t); });
      if (prevExpense > 1) {
        var diffPct = Math.round((expense - prevExpense) / prevExpense * 100);
        if (Math.abs(diffPct) >= 1) {
          var p3 = document.createElement('p');
          if (lang === 'ms') {
            p3.appendChild(document.createTextNode('Belanja '));
            appendBold(p3, (diffPct > 0 ? 'naik ' : 'turun ') + Math.abs(diffPct) + '%', diffPct > 0 ? 'hi-neg' : 'hi-pos');
            p3.appendChild(document.createTextNode(cutN ? ' berbanding hari yang sama (1-' + parseInt(cutN, 10) + ') bulan sebelumnya.' : ' berbanding bulan sebelumnya.'));
          } else {
            p3.appendChild(document.createTextNode("That's "));
            appendBold(p3, Math.abs(diffPct) + '% ' + (diffPct > 0 ? 'higher' : 'lower'), diffPct > 0 ? 'hi-neg' : 'hi-pos');
            p3.appendChild(document.createTextNode(cutN ? ' than the same days (1-' + parseInt(cutN, 10) + ') of the previous month.' : ' than the previous month.'));
          }
          el.appendChild(p3);
        }
      }
    }
  }

  function categoryTrendList() {
    // Expense DAN income category - dua-dua boleh dipilih utk trend garis
    // (kad "Income by Category" pun klik-to-trend, bukan expense je).
    var totalByCat = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer) return;
      var isIncome = INCOME_CATS.has(t.category);
      var v = isIncome ? (t.money_in - t.money_out) : (t.money_out - t.money_in);
      totalByCat[t.category] = (totalByCat[t.category] || 0) + v;
    });
    return Object.entries(totalByCat).filter(function (kv) { return kv[1] > 0.01; })
      .sort(function (a, b) { return b[1] - a[1]; }).map(function (kv) { return kv[0]; });
  }

  // Satu seksyen, satu dropdown - gabung "Trend bulanan" (masuk vs belanja,
  // bar) dengan "Trend ikut Kategori" (satu kategori, garis) jadi SATU carta
  // bertukar mod (bukan 2 carta bersebelahan macam sebelum ni). "" = Semua
  // Kategori -> bar masuk/belanja (boleh klik bulan utk tapis terus). Pilih
  // kategori -> garis+kawasan satu kategori tu sepanjang sejarah (bukan
  // top-4+"Lain-lain" - kategori yang user nak lihat selalunya BUKAN top-4
  // by total, jadi terlipat masuk "Lain-lain" dan "hilang" bila diklik - bug
  // asal yang user komplen). Dropdown di sini DAN klik kad kategori bawah
  // dua-dua sync kat `state.category`.
  function renderTrendSection(f) {
    var select = document.getElementById('trend-select');
    var barsWrap = document.getElementById('trend-bars-wrap');
    var lineWrap = document.getElementById('trend-line-wrap');
    if (!select || !barsWrap || !lineWrap) return;
    var cats = categoryTrendList();
    var optionsKey = window.FT_LANG + '|' + cats.join('|');
    if (select.dataset.built !== optionsKey) {
      select.innerHTML = '';
      var allOpt = document.createElement('option');
      allOpt.value = ''; allOpt.textContent = window.ftT('allCategoriesOpt');
      select.appendChild(allOpt);
      cats.forEach(function (c) {
        var o = document.createElement('option'); o.value = c; o.textContent = window.ftCatLabel(c); select.appendChild(o);
      });
      select.dataset.built = optionsKey;
    }
    var current = (state.category && cats.indexOf(state.category) !== -1) ? state.category : '';
    select.value = current;

    var side = barsWrap.parentNode, sideH = side && side.querySelector('h2'), sideN = side && side.querySelector('.note');
    if (sideH && sideN) {
      var yrly = yearlyTrend();
      if (sideH.dataset.enMonthly === undefined) {
        sideH.dataset.enMonthly = sideH.getAttribute('data-en'); sideH.dataset.msMonthly = sideH.getAttribute('data-ms');
        sideN.dataset.enMonthly = sideN.getAttribute('data-en'); sideN.dataset.msMonthly = sideN.getAttribute('data-ms');
      }
      var en1 = yrly ? 'Yearly trend' : sideH.dataset.enMonthly, ms1 = yrly ? 'Trend tahunan' : sideH.dataset.msMonthly;
      var en2 = (!yrly && f.from) ? 'Income and spending every month. Pick a category to see just one.' : yrly ? 'Income and spending every year. Earlier years only have receipts and tax documents, so they look smaller. Pick a category to see just one.' : sideN.dataset.enMonthly;
      var ms2 = (!yrly && f.from) ? 'Duit masuk dan belanja setiap bulan. Pilih kategori untuk tengok satu sahaja.' : yrly ? 'Duit masuk dan belanja setiap tahun. Tahun awal hanya ada resit dan dokumen cukai, jadi nampak kecil. Pilih kategori untuk tengok satu sahaja.' : sideN.dataset.msMonthly;
      sideH.setAttribute('data-en', en1); sideH.setAttribute('data-ms', ms1);
      sideN.setAttribute('data-en', en2); sideN.setAttribute('data-ms', ms2);
      sideH.textContent = window.FT_LANG === 'ms' ? ms1 : en1;
      sideN.textContent = window.FT_LANG === 'ms' ? ms2 : en2;
    }

    if (current === '') {
      barsWrap.style.display = ''; lineWrap.style.display = 'none';
      renderMonthChart(f);
      return;
    }
    barsWrap.style.display = 'none'; lineWrap.style.display = '';

    var svg = document.getElementById('cat-trend-chart');
    var statEl = document.getElementById('cat-trend-stat');
    var yrlyCat = yearlyTrend();

    var isIncome = INCOME_CATS.has(current);
    var seriesColor = isIncome ? 'var(--series-1)' : 'var(--series-2)';
    var byMonth = {};
    var months = [];
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || t.category !== current) return;
      if (f.from && t.date.slice(0, 7) < f.from.slice(0, 7)) return;
      var mk = yrlyCat ? t.date.slice(0, 4) : t.date.slice(0, 7);
      if (months.indexOf(mk) === -1) months.push(mk);
      var v = isIncome ? (t.money_in - t.money_out) : (t.money_out - t.money_in);
      byMonth[mk] = (byMonth[mk] || 0) + v;
    });
    months.sort();
    var maxV = 1;
    months.forEach(function (mk) { maxV = Math.max(maxV, byMonth[mk] || 0); });

    if (statEl) {
      if (months.length) {
        var total = months.reduce(function (s, mk) { return s + (byMonth[mk] || 0); }, 0);
        var peakMk = months.reduce(function (p, mk) { return (byMonth[mk] || 0) > (byMonth[p] || 0) ? mk : p; }, months[0]);
        if (yrlyCat) {
          statEl.textContent = window.FT_LANG === 'ms'
            ? ('Purata ' + fmtRM(total / months.length) + ' setahun (' + months.length + ' tahun); tertinggi ' + peakMk + ': ' + fmtRM(byMonth[peakMk]))
            : ('Average ' + fmtRM(total / months.length) + ' per year (' + months.length + ' years); peak ' + peakMk + ': ' + fmtRM(byMonth[peakMk]));
        } else {
          statEl.textContent = window.ftFmt('avgPerMonth', [fmtRM(total / months.length), months.length,
            monthNames()[peakMk.slice(5, 7)] + ' ' + peakMk.slice(0, 4), fmtRM(byMonth[peakMk])]);
        }
      } else {
        statEl.textContent = '';
      }
    }

    maxV = niceMax(maxV);   // skala "bulat" supaya garisan grid jatuh pada nilai cantik (paksi-Y)
    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    drawTrendAxis(svg, maxV, W, H, plotH);
    function xAt(i) { return months.length > 1 ? (i / (months.length - 1)) * W : W / 2; }
    var pts = months.map(function (mk, i) { return [xAt(i), Math.min(plotH, plotH - ((byMonth[mk] || 0) / maxV) * plotH)]; });

    if (pts.length) {
      var areaPts = [[pts[0][0], plotH]].concat(pts).concat([[pts[pts.length - 1][0], plotH]]);
      var area = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
      area.setAttribute('points', areaPts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
      area.setAttribute('style', 'fill:' + seriesColor + '; opacity:0.12');
      svg.appendChild(area);

      var line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      line.setAttribute('points', pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
      line.setAttribute('class', 'trend-line');
      line.setAttribute('style', 'stroke:' + seriesColor);
      svg.appendChild(line);
    }
    pts.forEach(function (p, i) {
      var mk = months[i], v = byMonth[mk] || 0;
      addTrendDot(svg, p[0] / W, p[1] / H, seriesColor, (yrlyCat ? mk : monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4)) + ': ' + fmtRM(v));
    });
    var labelEvery = yrlyCat ? 1 : (months.length > 16 ? 3 : (months.length > 8 ? 2 : 1));
    months.forEach(function (mk, i) {
      if (i % labelEvery !== 0) return;
      addXLabel(svg, xAt(i) / W, yrlyCat ? mk : monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4));
    });
    if (window.wireTooltips) window.wireTooltips(svg.parentNode);
  }

  // Versi "dalam SATU tempoh terfilter" (Daily Trend kat Monthly Expenses,
  // Yearly Trend kat Yearly Expenses - elemen masing2 tak wujud kat page
  // lain, so fungsi ni no-op di situ) - konsep sama macam
  // renderTrendSection/categoryTrendList di atas, cuma skop filter `f`
  // (hari dalam SATU bulan, ATAU bulan dalam SATU tahun), bukan merentas
  // sejarah penuh. Kongsi `state.category` yang sama dgn kad kategori +
  // dropdown Monthly Trend - klik kad pun terus tukar carta ni.
  function categoryTrendListPeriod(f) {
    var totalByCat = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || !matchesFilter(t, f)) return;
      var isIncome = INCOME_CATS.has(t.category);
      var v = isIncome ? (t.money_in - t.money_out) : (t.money_out - t.money_in);
      totalByCat[t.category] = (totalByCat[t.category] || 0) + v;
    });
    return Object.entries(totalByCat).filter(function (kv) { return kv[1] > 0.01; })
      .sort(function (a, b) { return b[1] - a[1]; }).map(function (kv) { return kv[0]; });
  }

  function renderDayChart(f) {
    var container = document.getElementById('day-chart');
    if (!container) return;
    var byIncome = {}, byExpense = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || !matchesFilter(t, f)) return;
      byIncome[t.date] = (byIncome[t.date] || 0) + incOf(t);
      byExpense[t.date] = (byExpense[t.date] || 0) + expOf(t);
    });
    var daysInMonth = new Date(parseInt(f.y, 10), parseInt(f.m, 10), 0).getDate();
    var days = [];
    for (var d = 1; d <= daysInMonth; d++) {
      days.push(f.y + '-' + f.m + '-' + (d < 10 ? '0' : '') + d);
    }
    var maxV = 1;
    days.forEach(function (dk) { maxV = Math.max(maxV, byIncome[dk] || 0, byExpense[dk] || 0); });
    container.innerHTML = '';
    maxV = niceMax(maxV);
    renderGrid(container, maxV);
    var labelEvery = days.length > 20 ? 5 : (days.length > 10 ? 2 : 1);
    days.forEach(function (dk, idx) {
      var dayNum = parseInt(dk.slice(8, 10), 10);
      var inc = Math.max(byIncome[dk] || 0, 0), exp = Math.max(byExpense[dk] || 0, 0);
      var col = document.createElement('div'); col.className = 'month-col';
      var bars = document.createElement('div'); bars.className = 'month-bars';
      var incBar = document.createElement('div'); incBar.className = 'mbar income';
      incBar.style.height = Math.max(inc / maxV * 100, inc ? 1 : 0) + '%';
      incBar.setAttribute('data-tooltip', dk + ' - ' + window.ftT('income') + ': ' + fmtRM(inc));
      var expBar = document.createElement('div'); expBar.className = 'mbar expense';
      expBar.style.height = Math.max(exp / maxV * 100, exp ? 1 : 0) + '%';
      expBar.setAttribute('data-tooltip', dk + ' - ' + window.ftT('expense') + ': ' + fmtRM(exp));
      bars.appendChild(incBar); bars.appendChild(expBar);
      col.appendChild(bars);
      var label = document.createElement('div'); label.className = 'month-label';
      if (idx % labelEvery === 0) label.textContent = String(dayNum);
      col.appendChild(label);
      container.appendChild(col);
    });
    scrollifyChart(container);
    if (window.wireTooltips) window.wireTooltips(container);
  }

  function renderDailyTrendSection(f) {
    var select = document.getElementById('trend-select-daily');
    var barsWrap = document.getElementById('trend-bars-wrap-daily');
    var lineWrap = document.getElementById('trend-line-wrap-daily');
    if (!select || !barsWrap || !lineWrap) return;
    var cats = categoryTrendListPeriod(f);
    var optionsKey = window.FT_LANG + '|' + f.y + f.m + '|' + cats.join('|');
    if (select.dataset.built !== optionsKey) {
      select.innerHTML = '';
      var allOpt = document.createElement('option');
      allOpt.value = ''; allOpt.textContent = window.ftT('allCategoriesOpt');
      select.appendChild(allOpt);
      cats.forEach(function (c) {
        var o = document.createElement('option'); o.value = c; o.textContent = window.ftCatLabel(c); select.appendChild(o);
      });
      select.dataset.built = optionsKey;
    }
    var current = (state.category && cats.indexOf(state.category) !== -1) ? state.category : '';
    select.value = current;

    if (current === '') {
      barsWrap.style.display = ''; lineWrap.style.display = 'none';
      renderDayChart(f);
      return;
    }
    barsWrap.style.display = 'none'; lineWrap.style.display = '';

    var svg = document.getElementById('cat-trend-chart-daily');
    var statEl = document.getElementById('cat-trend-stat-daily');
    var isIncome = INCOME_CATS.has(current);
    var seriesColor = isIncome ? 'var(--series-1)' : 'var(--series-2)';

    var byDay = {};
    var days = [];
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || t.category !== current || !matchesFilter(t, f)) return;
      if (days.indexOf(t.date) === -1) days.push(t.date);
      var v = isIncome ? (t.money_in - t.money_out) : (t.money_out - t.money_in);
      byDay[t.date] = (byDay[t.date] || 0) + v;
    });
    days.sort();
    var maxV = 1;
    days.forEach(function (dk) { maxV = Math.max(maxV, byDay[dk] || 0); });

    if (statEl) {
      if (days.length) {
        var total = days.reduce(function (s, dk) { return s + (byDay[dk] || 0); }, 0);
        var peakDk = days.reduce(function (p, dk) { return (byDay[dk] || 0) > (byDay[p] || 0) ? dk : p; }, days[0]);
        var peakLabel = parseInt(peakDk.slice(8, 10), 10) + ' ' + monthNames()[peakDk.slice(5, 7)] + ' ' + peakDk.slice(0, 4);
        statEl.textContent = window.ftFmt('avgPerDay', [fmtRM(total / days.length), days.length, peakLabel, fmtRM(byDay[peakDk])]);
      } else {
        statEl.textContent = '';
      }
    }

    maxV = niceMax(maxV);   // skala "bulat" supaya garisan grid jatuh pada nilai cantik (paksi-Y)
    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    drawTrendAxis(svg, maxV, W, H, plotH);
    function xAt(i) { return days.length > 1 ? (i / (days.length - 1)) * W : W / 2; }
    var pts = days.map(function (dk, i) { return [xAt(i), Math.min(plotH, plotH - ((byDay[dk] || 0) / maxV) * plotH)]; });

    if (pts.length) {
      var areaPts = [[pts[0][0], plotH]].concat(pts).concat([[pts[pts.length - 1][0], plotH]]);
      var area = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
      area.setAttribute('points', areaPts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
      area.setAttribute('style', 'fill:' + seriesColor + '; opacity:0.12');
      svg.appendChild(area);

      var line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      line.setAttribute('points', pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
      line.setAttribute('class', 'trend-line');
      line.setAttribute('style', 'stroke:' + seriesColor);
      svg.appendChild(line);
    }
    pts.forEach(function (p, i) {
      var dk = days[i], v = byDay[dk] || 0;
      addTrendDot(svg, p[0] / W, p[1] / H, seriesColor, dk + ': ' + fmtRM(v));
    });
    var labelEvery = days.length > 16 ? 3 : (days.length > 8 ? 2 : 1);
    days.forEach(function (dk, i) {
      if (i % labelEvery !== 0) return;
      addXLabel(svg, xAt(i) / W, String(parseInt(dk.slice(8, 10), 10)));
    });
    if (window.wireTooltips) window.wireTooltips(svg.parentNode);
  }

  // Versi "Yearly trend" (page Yearly Expenses je) - sama struktur dgn
  // renderDayChart/renderDailyTrendSection atas, cuma bucket BULAN dalam
  // SATU tahun terpilih (f.y, f.m sentiasa 'all' kat page ni) bukan hari
  // dalam SATU bulan. 12 bucket fixed (Jan..Dis tahun tu), bukan ikut
  // transaksi sedia ada je - supaya bulan kosong pun nampak gap dlm carta.
  function renderYearMonthChart(f) {
    var container = document.getElementById('year-month-chart');
    if (!container) return;
    var byIncome = {}, byExpense = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || !matchesFilter(t, f)) return;
      var mk = t.date.slice(0, 7);
      byIncome[mk] = (byIncome[mk] || 0) + incOf(t);
      byExpense[mk] = (byExpense[mk] || 0) + expOf(t);
    });
    var months = [];
    for (var mm = 1; mm <= 12; mm++) { months.push(f.y + '-' + (mm < 10 ? '0' : '') + mm); }
    var maxV = 1;
    months.forEach(function (mk) { maxV = Math.max(maxV, byIncome[mk] || 0, byExpense[mk] || 0); });
    container.innerHTML = '';
    maxV = niceMax(maxV);
    renderGrid(container, maxV);
    months.forEach(function (mk) {
      var mmk = mk.slice(5, 7);
      var inc = Math.max(byIncome[mk] || 0, 0), exp = Math.max(byExpense[mk] || 0, 0);
      var col = document.createElement('div'); col.className = 'month-col';
      var bars = document.createElement('div'); bars.className = 'month-bars';
      var incBar = document.createElement('div'); incBar.className = 'mbar income';
      incBar.style.height = Math.max(inc / maxV * 100, inc ? 1 : 0) + '%';
      incBar.setAttribute('data-tooltip', monthNames()[mmk] + ' ' + f.y + ' - ' + window.ftT('income') + ': ' + fmtRM(inc));
      var expBar = document.createElement('div'); expBar.className = 'mbar expense';
      expBar.style.height = Math.max(exp / maxV * 100, exp ? 1 : 0) + '%';
      expBar.setAttribute('data-tooltip', monthNames()[mmk] + ' ' + f.y + ' - ' + window.ftT('expense') + ': ' + fmtRM(exp));
      bars.appendChild(incBar); bars.appendChild(expBar);
      col.appendChild(bars);
      var label = document.createElement('div'); label.className = 'month-label';
      label.textContent = monthNames()[mmk];
      col.appendChild(label);
      container.appendChild(col);
    });
    if (window.wireTooltips) window.wireTooltips(container);
  }

  function renderYearlyTrendSection(f) {
    var select = document.getElementById('trend-select-yearly');
    var barsWrap = document.getElementById('trend-bars-wrap-yearly');
    var lineWrap = document.getElementById('trend-line-wrap-yearly');
    if (!select || !barsWrap || !lineWrap) return;
    var cats = categoryTrendListPeriod(f);
    var optionsKey = window.FT_LANG + '|' + f.y + '|' + cats.join('|');
    if (select.dataset.built !== optionsKey) {
      select.innerHTML = '';
      var allOpt = document.createElement('option');
      allOpt.value = ''; allOpt.textContent = window.ftT('allCategoriesOpt');
      select.appendChild(allOpt);
      cats.forEach(function (c) {
        var o = document.createElement('option'); o.value = c; o.textContent = window.ftCatLabel(c); select.appendChild(o);
      });
      select.dataset.built = optionsKey;
    }
    var current = (state.category && cats.indexOf(state.category) !== -1) ? state.category : '';
    select.value = current;

    if (current === '') {
      barsWrap.style.display = ''; lineWrap.style.display = 'none';
      renderYearMonthChart(f);
      return;
    }
    barsWrap.style.display = 'none'; lineWrap.style.display = '';

    var svg = document.getElementById('cat-trend-chart-yearly');
    var statEl = document.getElementById('cat-trend-stat-yearly');
    var isIncome = INCOME_CATS.has(current);
    var seriesColor = isIncome ? 'var(--series-1)' : 'var(--series-2)';

    var months = [];
    for (var mm = 1; mm <= 12; mm++) { months.push(f.y + '-' + (mm < 10 ? '0' : '') + mm); }
    var byMonth = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || t.category !== current || !matchesFilter(t, f)) return;
      var mk = t.date.slice(0, 7);
      var v = isIncome ? (t.money_in - t.money_out) : (t.money_out - t.money_in);
      byMonth[mk] = (byMonth[mk] || 0) + v;
    });
    var maxV = 1;
    months.forEach(function (mk) { maxV = Math.max(maxV, byMonth[mk] || 0); });

    if (statEl) {
      var activeMonths = months.filter(function (mk) { return (byMonth[mk] || 0) > 0.01; });
      if (activeMonths.length) {
        var total = activeMonths.reduce(function (s, mk) { return s + (byMonth[mk] || 0); }, 0);
        var peakMk = activeMonths.reduce(function (p, mk) { return (byMonth[mk] || 0) > (byMonth[p] || 0) ? mk : p; }, activeMonths[0]);
        statEl.textContent = window.ftFmt('avgPerMonth', [fmtRM(total / activeMonths.length), activeMonths.length,
          monthNames()[peakMk.slice(5, 7)] + ' ' + peakMk.slice(0, 4), fmtRM(byMonth[peakMk])]);
      } else {
        statEl.textContent = '';
      }
    }

    maxV = niceMax(maxV);   // skala "bulat" supaya garisan grid jatuh pada nilai cantik (paksi-Y)
    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    drawTrendAxis(svg, maxV, W, H, plotH);
    function xAt(i) { return (i / (months.length - 1)) * W; }
    var pts = months.map(function (mk, i) { return [xAt(i), Math.min(plotH, plotH - ((byMonth[mk] || 0) / maxV) * plotH)]; });

    var areaPts = [[pts[0][0], plotH]].concat(pts).concat([[pts[pts.length - 1][0], plotH]]);
    var area = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
    area.setAttribute('points', areaPts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
    area.setAttribute('style', 'fill:' + seriesColor + '; opacity:0.12');
    svg.appendChild(area);

    var line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    line.setAttribute('points', pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
    line.setAttribute('class', 'trend-line');
    line.setAttribute('style', 'stroke:' + seriesColor);
    svg.appendChild(line);

    pts.forEach(function (p, i) {
      var mk = months[i], v = byMonth[mk] || 0;
      addTrendDot(svg, p[0] / W, p[1] / H, seriesColor, monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4) + ': ' + fmtRM(v));
    });
    months.forEach(function (mk, i) {
      addXLabel(svg, xAt(i) / W, monthNames()[mk.slice(5, 7)]);
    });
    if (window.wireTooltips) window.wireTooltips(svg.parentNode);
  }

  function txnRow(r) {
    var tr = document.createElement('tr');
    if (r.is_self_transfer) tr.className = 'self-transfer';
    // Pre-auth (tahanan kad/pam yg dilepaskan): keluar + masuk sama jumlah = bersih sifar. Pudarkan + label.
    var isPre = r.description.indexOf('PRE-AUTH') === 0;
    if (isPre) tr.className = (tr.className ? tr.className + ' ' : '') + 'preauth';
    var tdDate = document.createElement('td'); tdDate.textContent = r.date;
    var tdDesc = document.createElement('td'); tdDesc.className = 'desc'; tdDesc.textContent = (isPre ? window.ftT('preauthLbl') + ' - ' : '') + r.description;
    var tdRc = document.createElement('td'); tdRc.className = 'rc-cell';
    window.ftReceiptChips(tdRc, r.date, r.description, r.money_out);
    var tdCat = document.createElement('td'); window.ftCatCell(tdCat, r.category);
    var tdAmt = document.createElement('td'); tdAmt.className = 'amt';
    var out = r.money_out > 0;
    tdAmt.textContent = (out ? '-' : '+') + fmtRM(out ? r.money_out : r.money_in);
    tr.appendChild(tdDate); tr.appendChild(tdDesc); tr.appendChild(tdCat); tr.appendChild(tdRc); tr.appendChild(tdAmt);
    return tr;
  }

  function sortKeyValue(r, col) {
    if (col === 'date') return r.date;
    if (col === 'description') return r.description.toLowerCase();
    if (col === 'category') return window.ftCatLabel(r.category).toLowerCase();
    if (col === 'receipt') return window.ftReceiptSortKey(r.date, r.description, r.money_out);
    if (col === 'amount') return r.money_out > 0 ? -r.money_out : r.money_in;
    return '';
  }

  // Pulangkan rows (copy) tersusun ikut klik header tersimpan dlm
  // `tableSort[tableName]`. `fallback()` bagi order DEFAULT (sebelum user
  // klik header apa-apa) - setiap jadual ada default order sendiri.
  function sortRows(rows, tableName, fallback) {
    var s = tableSort[tableName];
    if (!s || !s.col) return fallback ? fallback(rows) : rows;
    var sorted = rows.slice().sort(function (a, b) {
      var av = sortKeyValue(a, s.col), bv = sortKeyValue(b, s.col);
      if (av < bv) return -1;
      if (av > bv) return 1;
      return 0;
    });
    if (s.dir === 'desc') sorted.reverse();
    return sorted;
  }

  function updateSortArrows(table, tableName) {
    var s = tableSort[tableName];
    table.querySelectorAll('th[data-sort-key]').forEach(function (th) {
      var arrow = th.querySelector('.sort-arrow');
      th.setAttribute('aria-sort', (s && s.col === th.dataset.sortKey) ? (s.dir === 'desc' ? 'descending' : 'ascending') : 'none');
      if (!arrow) return;
      arrow.textContent = (s && s.col === th.dataset.sortKey) ? (s.dir === 'desc' ? ' ▼' : ' ▲') : '';
    });
  }

  function setupSortableHeaders() {
    document.querySelectorAll('table[data-table] th[data-sort-key]').forEach(function (th) {
      th.tabIndex = 0; th.setAttribute('role', 'columnheader');
      th.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); th.click(); } });
      th.addEventListener('click', function () {
        var table = th.closest('table');
        var tableName = table.dataset.table;
        var col = th.dataset.sortKey;
        var s = tableSort[tableName];
        tableSort[tableName] = (s && s.col === col) ? { col: col, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { col: col, dir: 'asc' };
        updateSortArrows(table, tableName);
        renderAll();
      });
    });
  }

  function renderLainLain(rows) {
    var body = document.getElementById('lain-lain-body');
    body.innerHTML = '';
    var items = rows.filter(function (r) { return r.category === 'Lain-lain'; });
    var heading = document.getElementById('lain-lain-heading');
    var note = document.getElementById('lain-lain-note');
    var wrap = document.getElementById('lain-lain-wrap');
    var badge = document.getElementById('lain-badge');
    if (badge && !badge.dataset.bound) {
      badge.dataset.bound = '1';
      // Buka page Transaksi yg sudah ditapis ke 'Lain-lain' (tapis, susun dan carian tersedia di situ).
      badge.addEventListener('click', function () { window.location.href = 'transactions.html?cat=' + encodeURIComponent('Lain-lain'); });
    }
    if (!items.length) {
      heading.style.display = 'none'; note.style.display = 'none'; wrap.style.display = 'none';
      if (badge) badge.hidden = true;
      return;
    }
    if (badge) { badge.hidden = false; badge.textContent = window.ftT('unidentified') + ' (' + items.length + ')'; }
    heading.textContent = window.ftT('unidentified') + ' (' + items.length + ')';
    heading.style.display = ''; note.style.display = ''; wrap.style.display = '';
    sortRows(items, 'lain').forEach(function (r) { body.appendChild(txnRow(r)); });
  }

  function renderTable(rows) {
    var body = document.getElementById('all-txn-body');
    var q = document.getElementById('f-search').value.trim().toLowerCase();
    body.innerHTML = '';
    var filtered = q ? rows.filter(function (r) {
      return r.description.toLowerCase().indexOf(q) !== -1 || r.category.toLowerCase().indexOf(q) !== -1;
    }) : rows;
    sortRows(filtered, 'all', function (rs) { return rs.slice().reverse(); }).forEach(function (r) { body.appendChild(txnRow(r)); });
  }

  function updateNote(f) {
    var note = document.getElementById('f-note');
    if (!note) return;
    var parts = [];
    if (f.y !== 'all' || f.m !== 'all') {
      parts.push((f.m !== 'all' ? monthNames()[f.m] + ' ' : '') + (f.y !== 'all' ? f.y : window.ftT('allYears')));
    }
    if (state.category) parts.push(window.ftT('category') + ': ' + window.ftCatLabel(state.category));
    note.textContent = parts.length ? window.ftT('filtering') + ' ' + parts.join(' · ') : '';
  }

  function stepMonth(delta) {
    var f = currentFilter();
    var y = f.y === 'all' ? parseInt(LATEST_Y, 10) : parseInt(f.y, 10);
    var m = f.m === 'all' ? parseInt(LATEST_M, 10) : parseInt(f.m, 10);
    m += delta;
    if (m < 1) { m = 12; y -= 1; } else if (m > 12) { m = 1; y += 1; }
    // Clamp kat sempadan tahun yg ADA data - tanpa ni, "next" lepas bulan
    // terakhir cuba set f-year ke tahun yg tiada <option> (contoh 2027 kalau
    // data abis 2026), <select>.value jadi "" senyap (bug asal yg jumpa
    // semasa test page Yearly - sama struktur, pre-existing kat Monthly jugak).
    if (y < MIN_Y) { y = MIN_Y; m = 1; } else if (y > MAX_Y) { y = MAX_Y; m = 12; }
    // Langkau tahun tanpa data (gap, contoh 2023) - tiada <option> utk tahun tu.
    while (ALL_YEARS.indexOf(String(y)) === -1) {
      y += delta < 0 ? -1 : 1;
      m = delta < 0 ? 12 : 1;
    }
    applyPeriod(String(y), (m < 10 ? '0' : '') + m);
  }

  function stepYear(delta) {
    var f = currentFilter();
    // Langkah ikut senarai tahun yg BENAR2 ada data (ALL_YEARS), bukan y+delta -
    // tahun tanpa data (contoh 2023, antara 2022 dan 2024) tiada <option>, jadi
    // <select>.value jadi "" senyap -> page kosong & butang "next" terkunci (NaN).
    var idx = ALL_YEARS.indexOf(f.y === 'all' ? String(LATEST_Y) : f.y);
    if (idx === -1) idx = ALL_YEARS.length - 1;
    idx = Math.max(0, Math.min(ALL_YEARS.length - 1, idx + delta));
    applyPeriod(ALL_YEARS[idx], 'all');
  }

  // Petunjuk pelepasan cukai (page Tax): bar "ruang pelepasan" = belanja SELURUH kategori vs had (siling, bukan amaun layak).
  // Sengaja TAK dijumlahkan (satu belanja boleh masuk >1 pelepasan). Baris tanpa had / bukan pelepasan dilipat.
  // opts (pilihan): {potPct: segmen 'potensi' di belakang isian (meter bullet), noBar: tanpa bar (tiada had), flag: baris kecil bawah nama}
  function txRow(name, valText, fillPct, tickPct, color, detailFn, opts) {
    opts = opts || {};
    var row = document.createElement('div'); row.className = 'tx-item';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'tx-row' + (opts.noBar ? ' nobar' : '');
    btn.setAttribute('aria-expanded', 'false');
    var n = document.createElement('span'); n.className = 'tx-name'; n.textContent = name; n.title = name;
    if (opts.flag) { var fg = document.createElement('small'); fg.className = 'tx-flag'; fg.textContent = opts.flag; n.appendChild(fg); }
    var v = document.createElement('span'); v.className = 'tx-val amt'; v.textContent = valText;
    btn.appendChild(n);
    if (!opts.noBar) {
      var tr = document.createElement('span'); tr.className = 'tx-track';
      if (opts.potPct != null) { var pt = document.createElement('span'); pt.className = 'tx-fill tx-fill-pot'; pt.style.width = Math.max(opts.potPct, opts.potPct > 0 ? 2 : 0) + '%'; tr.appendChild(pt); }
      var fl = document.createElement('span'); fl.className = 'tx-fill' + (opts.potPct != null ? ' tx-fill-now' : ''); fl.style.width = Math.max(fillPct, fillPct > 0 ? 2 : 0) + '%'; if (!opts.potPct && opts.potPct !== 0) fl.style.background = color;
      tr.appendChild(fl);
      if (tickPct !== null) { var tk = document.createElement('span'); tk.className = 'tx-tick'; tk.style.left = tickPct + '%'; tr.appendChild(tk); }
      btn.appendChild(tr);
    }
    btn.appendChild(v);
    row.appendChild(btn);
    var det = document.createElement('div'); det.className = 'tx-detail'; det.hidden = true;
    detailFn(det);
    row.appendChild(det);
    btn.addEventListener('click', function () {
      var open = det.hidden; det.hidden = !open; btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    return row;
  }
  function renderTaxRelief(rows, f) {
    var box = document.getElementById('relief-room');
    if (!box) return;
    var tax = DATA.taxRelief || {};
    var byCat = categoryTotals(rows);
    var ms = window.FT_LANG === 'ms';
    box.innerHTML = '';
    var cats = Object.keys(tax).filter(function (c) { return !INCOME_CATS.has(c) && (byCat[c] || 0) > 0.01 && ftCatActive(c, f.y); })
      .sort(function (a, b) { return (byCat[b] || 0) - (byCat[a] || 0); });
    var items = [];
    cats.forEach(function (c) {
      tax[c].forEach(function (r, ri) {
        var rl = ms ? r.relief : r.relief_en;
        var nm = tax[c].length > 1 ? window.ftCatLabel(c) + ' - ' + rl.split(':')[0].split('/')[0].trim().slice(0, 30) : window.ftCatLabel(c);
        items.push({ name: nm, spent: byCat[c], cap: ftCap(c, ri, r.ya2025_cap_rm, f.y),
          relief: ms ? r.relief : r.relief_en, note: ms ? r.note : r.note_en, none: (r.relief_en || '').indexOf('NONE') === 0 });
      });
    });
    // Potongan gaji drpd payslip (KWSP/PERKESO/PCB): gaji dlm ledger BERSIH, jadi ambil dr payslip_deductions.
    var ps = (DATA.payslipDeductions || {})[f.y];
    if (ps) {
      [{ val: ps.kwsp, en: 'Payslip: EPF (employee)', ms: 'Slip gaji: KWSP (pekerja)', rEn: 'EPF mandatory contribution (with life insurance, max RM7,000 combined)', rMs: 'Caruman wajib KWSP (bersama insurans nyawa, maks RM7,000 gabungan)', cap: ftCap('Gaji:EPF', 0, 4000, f.y) },
       { val: ps.perkeso, en: 'Payslip: SOCSO (employee)', ms: 'Slip gaji: PERKESO (pekerja)', rEn: 'SOCSO contribution', rMs: 'Caruman PERKESO', cap: ftCap('Gaji:SOCSO', 0, 350, f.y) },
       { val: ps.pcb, en: 'Payslip: PCB (tax withheld)', ms: 'Slip gaji: PCB (cukai dipotong)', rEn: 'Monthly tax deduction already paid - credited against final tax (not a relief)', rMs: 'Potongan cukai bulanan yang dah dibayar - ditolak daripada cukai akhir (bukan pelepasan)', cap: 0 }
      ].forEach(function (r) {
        if (r.val > 0.01) items.push({ name: ms ? r.ms : r.en, spent: r.val, cap: r.cap, relief: ms ? r.rMs : r.rEn, note: '', none: false });
      });
    }
    if (!items.length) { var nd = document.createElement('div'); nd.className = 'note'; nd.textContent = window.ftT('noData'); box.appendChild(nd); return; }
    var capped = items.filter(function (x) { return x.cap > 0 && !x.none; });
    var rest = items.filter(function (x) { return !(x.cap > 0 && !x.none); });
    function detail(x) {
      return function (det) {
        var p = document.createElement('div'); p.className = 'priv'; p.textContent = x.relief; det.appendChild(p);
        if (x.note) { var s = document.createElement('div'); s.className = 'note priv'; s.textContent = x.note; det.appendChild(s); }
        if (x.cap > 0) { var c = document.createElement('div'); c.className = 'note'; c.textContent = window.ftT('rrCap') + ' ' + fmtRM(x.cap); det.appendChild(c); }
      };
    }
    capped.forEach(function (x) {
      var scale = Math.max(x.spent, x.cap);
      var over = x.spent > x.cap;
      box.appendChild(txRow(x.name, fmtRM(x.spent) + ' / ' + fmtRM(x.cap), x.spent / scale * 100, x.cap / scale * 100,
        over ? 'var(--warn)' : 'var(--series-1)', detail(x)));
    });
    if (rest.length) {
      var dd = document.createElement('details'); dd.className = 'tx-more';
      var sm = document.createElement('summary'); sm.textContent = window.ftFmt('rrNoCap', [rest.length]); dd.appendChild(sm);
      rest.forEach(function (x) {
        var line = document.createElement('div'); line.className = 'tx-plain';
        var a = document.createElement('span'); a.className = 'tx-name'; a.textContent = x.name;
        var b = document.createElement('span'); b.className = 'tx-val amt'; b.textContent = fmtRM(x.spent);
        var c = document.createElement('div'); c.className = 'note priv'; c.textContent = x.relief;
        line.appendChild(a); line.appendChild(b); line.appendChild(c); dd.appendChild(line);
      });
      box.appendChild(dd);
    }
  }

  // Zakat dibayar (penyata rasmi) vs dituntut (Borang BE): dua bar mini setiap tahun (page Tax).
  function renderZakat() {
    var box = document.getElementById('zakat-bars');
    if (!box) return;
    var th = DATA.taxHistory || {};
    var years = Object.keys(th).filter(function (y) { return th[y].zakat; }).sort().reverse();
    box.innerHTML = '';
    if (!years.length) { var nd = document.createElement('div'); nd.className = 'note'; nd.textContent = window.ftT('noData'); box.appendChild(nd); return; }
    // Meter bullet per tahun (bahasa sama dgn Filing pack): trek = zakat dibayar (penyata rasmi), pekat = dituntut dlm Borang BE, belang = dibayar tapi belum dituntut.
    // Setiap tahun pada skala sendiri (soalan = 'berapa % dah dituntut'), BUKAN dibandingkan antara tahun.
    years.forEach(function (y) {
      var z = th[y].zakat, be = th[y].be;
      var claimed = be ? (be.zakat_rebate || 0) : null;
      var diff = claimed === null ? null : z.total - claimed;
      var paid = Math.max(z.total, 0.01);
      var row = document.createElement('div'); row.className = 'tx-item';
      var r = document.createElement('div'); r.className = 'tx-row static';
      var n = document.createElement('span'); n.className = 'tx-name'; n.textContent = y;
      var fg = document.createElement('small'); fg.className = 'tx-flag';
      if (diff === null) fg.textContent = window.ftT('zkNoBe');
      else if (Math.abs(diff) < 0.005) fg.textContent = window.ftT('zkFull');
      else if (diff > 0) { fg.className += ' priv'; fg.textContent = window.ftFmt('zkUnclaimed', [fmtRM(diff)]); }
      else { fg.className += ' priv'; fg.textContent = window.ftFmt('zkOver', [fmtRM(-diff)]); }
      n.appendChild(fg);
      var t = document.createElement('span'); t.className = 'tx-track';
      if (claimed !== null && diff > 0.005) { var pt = document.createElement('span'); pt.className = 'tx-fill tx-fill-pot'; pt.style.width = '100%'; t.appendChild(pt); }
      if (claimed !== null && claimed > 0) { var fl = document.createElement('span'); fl.className = 'tx-fill tx-fill-now'; fl.style.width = Math.max(Math.min(claimed / paid, 1) * 100, 2) + '%'; t.appendChild(fl); }
      var v = document.createElement('span'); v.className = 'tx-val amt'; v.textContent = (claimed === null ? '-' : fmtRM(claimed)) + ' / ' + fmtRM(z.total);
      r.appendChild(n); r.appendChild(t); r.appendChild(v); row.appendChild(r); box.appendChild(row);
    });
  }

  // Pendapatan: kena cukai atau dikecualikan (page Tax): bar bertindan + senarai boleh dibuka. Status drpd categories.json (income_tax).
  function renderIncomeTax(rows) {
    var box = document.getElementById('income-tax-viz');
    if (!box) return;
    var info = DATA.incomeTax || {};
    var ms = window.FT_LANG === 'ms';
    var sums = {};
    rows.forEach(function (t) { if (INCOME_CATS.has(t.category)) sums[t.category] = (sums[t.category] || 0) + incOf(t); });
    var order = { taxable: 0, mixed: 1, review: 2, exempt: 3 };
    var cats = Object.keys(info).filter(function (c) { return Math.abs(sums[c] || 0) > 0.005; })
      .sort(function (a, b) { return (order[info[a].status] || 0) - (order[info[b].status] || 0) || (sums[b] || 0) - (sums[a] || 0); });
    box.innerHTML = '';
    if (!cats.length) { var nd = document.createElement('div'); nd.className = 'note'; nd.textContent = window.ftT('itNone'); box.appendChild(nd); return; }
    var key = { taxable: 'itTaxable', exempt: 'itExempt', mixed: 'itMixed', review: 'itReview' };
    var color = { taxable: 'var(--series-1)', exempt: 'var(--good)', mixed: 'var(--warn)', review: 'var(--text-muted)' };
    var SRC_EN = [['disemak', 'checked'], [' Dis ', ' Dec '], ['Sumber sekunder; belum disahkan LHDN', 'Secondary source; not confirmed by LHDN'],
      ['Laman Pendapatan Dikecualikan LHDN', 'LHDN exempt income page'], ['Borang EC YA 2025 bahagian B & F', 'Form EC YA 2025 sections B & F']];
    function srcEn(s) { SRC_EN.forEach(function (p) { s = s.split(p[0]).join(p[1]); }); return s; }
    var byStatus = {}, total = 0;
    cats.forEach(function (c) { var v = Math.max(sums[c], 0); byStatus[info[c].status] = (byStatus[info[c].status] || 0) + v; total += v; });
    if (total > 0.005) {   // bar bertindan = ringkasan; tajuk kumpulan di bawah (titik warna + jumlah + %) jadi legenda
      var st = document.createElement('div'); st.className = 'tx-stack'; st.setAttribute('role', 'img');
      Object.keys(order).forEach(function (k) {
        if (!(byStatus[k] > 0.005)) return;
        var seg = document.createElement('span'); seg.style.flex = String(byStatus[k]); seg.style.background = color[k];
        seg.title = window.ftT(key[k]) + ': ' + fmtRM(byStatus[k]); st.appendChild(seg);
      });
      box.appendChild(st);
    }
    // Kumpulan ikut status (Kena cukai / Campuran / Semak / Dikecualikan): tajuk + baris meter 'kongsi daripada jumlah pendapatan'.
    var list = document.createElement('div'); list.className = 'tx-list'; list.style.marginTop = '12px';
    Object.keys(order).forEach(function (k) {
      var members = cats.filter(function (c) { return info[c].status === k; });
      if (!members.length) return;
      var gh = document.createElement('div'); gh.className = 'tx-grp';
      var dot = document.createElement('i'); dot.className = 'tx-dot'; dot.style.background = color[k];
      var gn = document.createElement('b'); gn.textContent = window.ftT(key[k]);
      var gv = document.createElement('span'); gv.className = 'priv'; gv.textContent = fmtRM(byStatus[k] || 0) + (total > 0.005 ? ' \u00B7 ' + Math.round((byStatus[k] || 0) / total * 100) + '%' : '');
      gh.appendChild(dot); gh.appendChild(gn); gh.appendChild(gv); list.appendChild(gh);
      members.forEach(function (c) {
        var x = info[c];
        var row = txRow(window.ftCatLabel(c), fmtRM(sums[c]), total > 0.005 ? Math.max(sums[c], 0) / total * 100 : 0, null, color[x.status], function (det) {
          var p = document.createElement('div'); p.textContent = ms ? x.note : x.note_en; det.appendChild(p);
          var src = document.createElement('div'); src.className = 'note'; src.textContent = ms ? x.source : srcEn(x.source); det.appendChild(src);
        });
        list.appendChild(row);
      });
    });
    box.appendChild(list);
  }

  // Apa yg user file dgn LHDN utk tahun terpilih (Yearly sahaja) - drpd tax_history.json
  // (Borang BE = pelepasan dituntut, EC = potongan gaji). Tiada IC/TIN dlm data ni.
  function renderTaxFiled(f) {
    var kpis = document.getElementById('tax-filed-kpis');
    if (!kpis) return;
    var note = document.getElementById('tax-filed-note');
    var wrap = document.getElementById('tax-filed-wrap');
    var body = document.getElementById('tax-filed-body');
    var h = (DATA.taxHistory || {})[f.y];
    var ms = window.FT_LANG === 'ms';
    kpis.innerHTML = ''; body.innerHTML = ''; wrap.style.display = 'none'; note.textContent = '';
    function kpi(label, val) {
      var d = document.createElement('div'); d.className = 'kpi';
      var l = document.createElement('div'); l.className = 'label'; l.textContent = label;
      var v = document.createElement('div'); v.className = 'value'; v.textContent = fmtRM(val);
      d.appendChild(l); d.appendChild(v); kpis.appendChild(d);
    }
    if (!h || (!h.be && !h.ec)) { note.textContent = window.ftT('tfNoFiled'); return; }
    if (h.be) {
      note.textContent = window.ftFmt('tfFromBe', [fmtRM(h.be.reliefs_total).replace('RM', '').trim(),
        window.ftT(h.be.check_ok ? 'tfChecked' : 'tfUnchecked')]);
      kpi(window.ftT('tfIncome'), h.be.income); kpi(window.ftT('tfChargeable'), h.be.chargeable);
      kpi(window.ftT('tfTaxBefore'), h.be.tax_before); kpi(window.ftT('tfRebate'), h.be.zakat_rebate || 0);
      kpi(window.ftT('tfPayable'), h.be.payable || 0);
      (h.be.reliefs || []).forEach(function (r) {
        var tr = document.createElement('tr');
        [ms ? r.ms : r.en, fmtRM(r.claimed)].forEach(function (txt) {
          var td = document.createElement('td'); td.textContent = txt; tr.appendChild(td);
        });
        body.appendChild(tr);
      });
      wrap.style.display = '';
    } else {
      note.textContent = window.ftT('tfEcOnly');
    }
    if (h.ec) {
      kpi(window.ftT('tfEcIncome'), h.ec.pendapatan_boleh_dicukai || 0); kpi(window.ftT('tfEcEpf'), h.ec.kwsp_pekerja || 0);
      kpi(window.ftT('tfEcSocso'), h.ec.perkeso_pekerja || 0); kpi(window.ftT('tfEcZakat'), h.ec.zakat_potongan_gaji || 0);
      kpi(window.ftT('tfEcPcb'), h.ec.pcb || 0);
    }
  }

  // Meter had pengecualian elaun perjalanan/petrol/tol RM6,000/thn (LHDN PR 5/2019 para 7.2.1).
  // Kira mileage/petrol/tol sahaja: elaun makan (ikut kadar bertulis majikan, PR 5/2019 7.2.3) dikecualikan
  // berasingan, jadi ditolak. Amaun makan dibaca drpd description ("elaun makan RMxx"); tanpa pecahan = kira penuh (konservatif).
  var CLAIM_CAP = 6000;
  function claimTotalFor(y) {
    var total = 0;
    DATA.transactions.forEach(function (t) {
      if (t.category === 'Claim' && yearOf(t.date) === y) {
        total += incOf(t);
        var mi = t.description.indexOf('elaun makan RM');
        if (mi >= 0) { var meal = parseFloat(t.description.substring(mi + 14)); if (meal > 0) total -= meal; }
      }
    });
    return total;
  }
  // Kad ringkasan atas page Cukai (4 angka): dibaca drpd data sama dgn seksyen di bawah.
  var rcStats = null;
  // Ringkasan atas page Cukai: jawab "berapa boleh dituntut hari ni" + senarai kesediaan (ikon + teks, bukan warna sahaja). Data dari fpLast (Filing pack) & rcStats.
  function renderTaxSummary(f) {
    var box = document.getElementById('tax-sum');
    if (!box) return;
    function $(id) { return document.getElementById(id); }
    function money(el, v) {   // RM kecil + nombor besar + perpuluhan pudar (gaya hero KPI lain)
      var s = v.toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), i = s.lastIndexOf('.');
      el.textContent = '';
      var c = document.createElement('span'); c.className = 'cur'; c.textContent = 'RM'; el.appendChild(c);
      el.appendChild(document.createTextNode(s.slice(0, i)));
      var d = document.createElement('span'); d.className = 'cents'; d.textContent = s.slice(i); el.appendChild(d);
    }
    var sub = $('th-sub'), meter = $('th-meter'), leg = $('th-leg'), list = $('th-checks');
    list.textContent = '';
    var m = (fpLast && fpLast.y === f.y) ? fpLast.m : null;
    if (f.y === 'all' || !m) {
      $('th-now').textContent = '-'; sub.textContent = window.ftT('thPick'); meter.hidden = true; leg.hidden = true; return;
    }
    var tt = fpTotals(m), now = tt.now, pot = tt.pot, missN = tt.missN;
    money($('th-now'), now);
    var more = Math.max(0, pot - now);
    sub.textContent = more > 0.005 ? window.ftFmt('thSubMore', [fmtRM(pot), fmtRM(more), missN]) : window.ftT(pot > 0.005 ? 'thSubAll' : 'thNone');
    meter.hidden = pot <= 0; leg.hidden = pot <= 0;
    if (pot > 0) {
      $('th-m-now').style.width = (now / pot * 100) + '%'; $('th-m-pot').style.width = (more / pot * 100) + '%';
      $('th-l-now').textContent = fmtRM(now); $('th-l-pot').textContent = fmtRM(more);
      meter.setAttribute('aria-label', window.ftFmt('thMeterAria', [Math.round(now / pot * 100)]));
    }
    function check(state, label, detail, href) {   // state: ok | todo | none
      var li = document.createElement('li'), a = document.createElement('a'); a.href = href; a.className = 'th-chk ' + state;
      var ic = document.createElement('span'); ic.className = 'th-ic'; ic.setAttribute('aria-hidden', 'true'); ic.textContent = state === 'ok' ? '\u2713' : (state === 'todo' ? '!' : '\u2013');
      var lb = document.createElement('span'); lb.className = 'th-lb'; lb.textContent = label;
      var dt = document.createElement('span'); dt.className = 'th-dt priv'; dt.textContent = detail;
      a.appendChild(ic); a.appendChild(lb); a.appendChild(dt); li.appendChild(a); list.appendChild(li);
    }
    var h = (DATA.taxHistory || {})[f.y];
    if (h && h.be) check('ok', window.ftT('thBe'), window.ftFmt('thBeDet', [fmtRM(h.be.reliefs_total)]), '#tax-filed-title');
    else check('none', window.ftT('thBe'), window.ftT('thBeNone'), '#tax-filed-title');
    if (rcStats) {
      if (rcStats.total > 0 && rcStats.have >= rcStats.total) check('ok', window.ftT('thRc'), window.ftFmt('thRcOk', [rcStats.total]), '#receipt-section');
      else check('todo', window.ftT('thRc'), window.ftFmt('thRcDet', [rcStats.have, rcStats.total, fmtRM(rcStats.missingSum)]), '#receipt-section');
    }
    var used = claimTotalFor(f.y), room = Math.max(0, CLAIM_CAP - used);
    check(room > 0 ? 'ok' : 'todo', window.ftT('thCap'), window.ftFmt('thCapDet', [Math.floor(used / CLAIM_CAP * 100), fmtRM(room)]), '#claim-cap-title');
  }
  // Jumlah relief dari Filing pack: now = disokong resit hari ni, pot = potensi kalau semua resit dijumpai.
  function fpTotals(m) {
    var now = 0, pot = 0, missN = 0;
    m.capped.forEach(function (g) { now += g.now; pot += g.pot; missN += g.missing; });
    m.rebates.forEach(function (g) { missN += g.missing; });
    return { now: now, pot: pot, missN: missN };
  }
  // ---- Anggaran cukai (page Tax) ----
  // Kadar progresif penduduk LHDN (tax_rules.json -> income_tax) + relief individu + relief Filing pack + rebat + zakat + PCB.
  // Anggaran sahaja: tak masuk pendapatan berkadar khas (cth dividen 2%) atau relief yg tak dijejak (pasangan/anak/ibu bapa).
  var estF = null, estTouched = false;
  function fmtRM0(v) { return (v < 0 ? '\u2212' : '') + 'RM\u00A0' + Math.round(Math.abs(v)).toLocaleString('en-MY'); }
  function itRules(y) {
    var R = (DATA.taxRules || {}).income_tax;
    if (!R || !R.year_table) return null;
    var ya = String(y), exact = !!R.year_table[ya];
    if (!exact) { var ks = Object.keys(R.year_table).sort(); ya = ks[ks.length - 1]; }
    return { bands: R.tables[R.year_table[ya]], ya: ya, exact: exact, R: R };
  }
  function itTax(bands, inc) {
    if (!(inc > 0)) return { tax: 0, rate: 0 };
    var i = 0;
    while (i + 1 < bands.length && inc > bands[i + 1][0]) i++;
    return { tax: bands[i][2] + (inc - bands[i][0]) * bands[i][1] / 100, rate: bands[i][1] };
  }
  function itCalc(income, relief, rl, zakat) {
    var chargeable = Math.max(0, income - relief), t = itTax(rl.bands, chargeable), rb = rl.R.rebate;
    var rebate = chargeable <= rb.ceiling ? Math.min(rb.amount, t.tax) : 0;   // rebat individu: hanya bila pendapatan bercukai <= siling
    var zk = Math.min(zakat || 0, Math.max(0, t.tax - rebate));               // zakat = rebat, tak lebih cukai dikenakan
    return { income: income, relief: relief, chargeable: chargeable, tax: t.tax, rate: t.rate, rebate: rebate + zk, payable: Math.max(0, t.tax - rebate - zk) };
  }
  function renderTaxEstimate(f) {
    var tbl = document.getElementById('te-table');
    if (!tbl) return;
    estF = f;
    var inp = document.getElementById('te-salary'), srcEl = document.getElementById('te-src'), notes = document.getElementById('te-notes');
    inp.placeholder = window.ftT('tePh');
    if (!inp.dataset.bound) {
      inp.dataset.bound = '1';
      inp.addEventListener('input', function () { estTouched = true; if (estF) renderTaxEstimate(estF); });
    }
    tbl.textContent = ''; notes.textContent = ''; srcEl.textContent = ''; srcEl.className = 'note';
    function note(txt, priv) { var d = document.createElement('div'); d.className = 'note' + (priv ? ' priv' : ''); d.textContent = txt; notes.appendChild(d); }
    var rl = f.y === 'all' ? null : itRules(f.y);
    var m = (fpLast && fpLast.y === f.y) ? fpLast.m : null;
    if (!rl || !m) { note(window.ftT('thPick')); return; }
    var h = (DATA.taxHistory || {})[f.y] || {}, be = h.be, ec = h.ec;
    if (!estTouched) inp.value = (be && be.income) ? '' : '5000';   // tahun tanpa BE: contoh RM5,000 (andaian, bukan data kau)
    var sal = parseFloat(inp.value), what = sal > 0;
    var income = what ? sal * 12 : ((be && be.income) || 0);
    if (!(income > 0)) { note(window.ftT('teNoIncome')); return; }
    srcEl.className = 'note priv';
    srcEl.textContent = what ? window.ftFmt('teSrcWhat', [fmtRM0(sal), fmtRM0(income)]) : window.ftFmt('teSrcFiled', [fmtRM0(income)]);
    var tt = fpTotals(m), rb = rl.R.rebate, zk = (h.zakat && h.zakat.total) || 0;
    var pcb = (!what && ec && ec.pcb !== null && ec.pcb !== undefined) ? ec.pcb : null;
    var cols = [];
    if (be && !what) cols.push({ k: 'teFiled', income: be.income, relief: be.reliefs_total, chargeable: be.chargeable, tax: be.tax_before, rebate: be.tax_before - be.payable, payable: be.payable, pcb: pcb });
    function scen(k, relief) { var c = itCalc(income, relief, rl, zk); c.k = k; c.pcb = pcb; cols.push(c); return c; }
    var today = scen('teToday', rl.R.individual_relief + tt.now);
    var pot = (tt.pot - tt.now > 0.005) ? scen('tePot', rl.R.individual_relief + tt.pot) : null;
    tbl.style.setProperty('--te-n', cols.length);
    function row(cls, label, vals, isAmt) {
      var r = document.createElement('div'); r.className = 'te-r ' + cls; r.setAttribute('role', 'row');
      var l = document.createElement('span'); l.textContent = label; r.appendChild(l);
      vals.forEach(function (v) { var c = document.createElement('span'); c.className = isAmt ? 'amt' : ''; c.textContent = v; r.appendChild(c); });
      tbl.appendChild(r);
    }
    row('h', '', cols.map(function (c) { return window.ftT(c.k); }), false);
    [['teIncome', 'income', ''], ['teRelief', 'relief', ''], ['teChargeable', 'chargeable', 'tot'], ['teTax', 'tax', ''], ['teRebates', 'rebate', ''], ['tePayable', 'payable', 'tot']].forEach(function (d) {
      row(d[2], window.ftT(d[0]), cols.map(function (c) { return fmtRM0(c[d[1]]); }), true);
    });
    if (pcb !== null) {
      row('', window.ftT('tePcb'), cols.map(function (c) { return fmtRM0(c.pcb); }), true);
      row('tot', window.ftT('teBal'), cols.map(function (c) { return fmtRM0(c.payable - c.pcb); }), true);
    }
    if (be) {   // semakan: jadual menghasilkan semula cukai Borang BE kau?
      var chk = itTax(rl.bands, be.chargeable).tax;
      if (Math.abs(chk - be.tax_before) < 0.5) note(window.ftFmt('teChkOk', [fmtRM(be.tax_before)]), true);
      else note(window.ftFmt('teChkDiff', [fmtRM(chk), fmtRM(be.tax_before)]), true);
    }
    if (pot) {
      if (today.payable < 0.5) note(window.ftFmt('teZero', [fmtRM(today.payable)]), true);
      else if (today.payable - pot.payable > 0.5) note(window.ftFmt('teSave', [fmtRM(today.payable - pot.payable)]), true);
    }
    if (today.payable > 0.5 && today.rate > 0) note(window.ftFmt('teMarg', [fmtRM(today.rate * 10), today.rate]), true);
    if (today.chargeable > rb.ceiling && today.chargeable - rb.ceiling <= 10000) note(window.ftFmt('teCliff', [fmtRM(today.chargeable - rb.ceiling), fmtRM(rb.ceiling), fmtRM(rb.amount)]), true);
    if (what) note(window.ftT('teWhatNote'), true);
    if (!rl.exact) note(window.ftFmt('teYa', [f.y, rl.ya]));
  }
  // Tab page Cukai (role=tablist): klik atau anak panah kiri/kanan.
  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.pg-tab'));
    if (!tabs.length) return;
    function show(tab, focus) {
      tabs.forEach(function (b) {
        var on = b === tab;
        b.classList.toggle('active', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); b.tabIndex = on ? 0 : -1;
        var p = document.getElementById(b.getAttribute('aria-controls')); if (p) p.hidden = !on;
      });
      if (focus) tab.focus();
    }
    tabs.forEach(function (b, i) {
      b.addEventListener('click', function () { show(b, false); });
      b.addEventListener('keydown', function (e) {
        var n = e.key === 'ArrowRight' ? i + 1 : (e.key === 'ArrowLeft' ? i - 1 : -1);
        if (n < 0) return;
        e.preventDefault(); show(tabs[(n + tabs.length) % tabs.length], true);
      });
    });
    show(tabs[0], false);
    // Buka tab yg memuatkan elemen (cth klik kad kategori -> tab Trend, atau lencana Unidentified -> tab Transaksi).
    window.ftShowTabFor = function (el) {
      var panel = el && el.closest ? el.closest('.pg-panel') : null;
      if (!panel) return;
      var b = document.querySelector('.pg-tab[aria-controls="' + panel.id + '"]');
      if (b) show(b, false);
    };
  }
  function renderClaimCap(f) {
    var note = document.getElementById('claim-cap-note');
    if (!note) return;
    var bar = document.getElementById('claim-cap-fill');
    var wrap = document.getElementById('claim-cap-bar');
    var warn = document.getElementById('claim-cap-warn');
    warn.textContent = '';
    if (f.y === 'all') { wrap.style.display = 'none'; note.textContent = window.ftT('ccAll'); return; }
    var total = claimTotalFor(f.y);
    var pct = Math.floor(total / CLAIM_CAP * 100);  // floor: 99.5% jangan nampak 100% (belum lebih)
    wrap.style.display = '';
    bar.style.width = Math.min(pct, 100) + '%';
    bar.style.background = total > CLAIM_CAP ? 'var(--series-neg)' : (pct >= 90 ? 'var(--warn)' : 'var(--series-1)');
    note.textContent = window.ftFmt('ccNote', [f.y, fmtRM(total), fmtRM(CLAIM_CAP), pct, fmtRM(Math.max(CLAIM_CAP - total, 0))]);
    if (total > CLAIM_CAP) warn.textContent = window.ftFmt('ccOver', [fmtRM(total - CLAIM_CAP)]);
    else if (pct >= 90) warn.textContent = window.ftT('ccNear');
  }

  // Senarai semak resit (page Cukai): belanja dlm kategori yg ada tag pelepasan LHDN.
  // Tanda "ada resit" disimpan dlm localStorage browser ni SAHAJA (tak dihantar ke mana-mana).
  // Baris yg memang bermula "Resit:" (sumber resit) auto-ditanda.
  var rcMode = 'missing';
  // Sumber utama = server (api/receipts.json -> fail receipt_data/receipts.json, sama utk PC & fon).
  // localStorage = simpanan sandaran bila server tak ada (cth buka fail terus). rcSync: 'pending'|'synced'|'local'|'fail'.
  var rcCache = null, rcSync = 'pending';
  function rcLocal() { try { return JSON.parse(localStorage.getItem('ftReceipts') || '{}'); } catch (e) { return {}; } }
  function rcLocalSave(o) { try { localStorage.setItem('ftReceipts', JSON.stringify(o)); } catch (e) {} }
  function rcStore() { return rcCache || rcLocal(); }
  function rcFetch() {
    return fetch('api/receipts.json', { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('nf'); return r.json();
    });
  }
  function rcPut(obj) {
    return fetch('api/receipts.json', { method: 'PUT', headers: { 'X-FT': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(obj) })
      .then(function (r) { if (!r.ok) throw new Error('put'); });
  }
  // Muat sekali bila page dibuka; gabung tanda lama dlm browser (kalau ada) ke server, kemudian render semula.
  function rcInit() {
    rcFetch().then(function (remote) {
      var loc = rcLocal(), merged = Object.assign({}, remote, loc), changed = Object.keys(merged).length !== Object.keys(remote).length;
      rcCache = merged;
      if (!changed) { rcSync = 'synced'; renderAll(); return; }
      return rcPut(merged).then(function () { rcSync = 'synced'; rcLocalSave({}); renderAll(); });
    }).catch(function () { rcCache = rcLocal(); rcSync = rcCache && Object.keys(rcCache).length >= 0 ? 'local' : 'local'; renderAll(); });
  }
  // Ubah SATU tanda: ambil versi terkini server dulu supaya tanda dari peranti lain tak tertimpa.
  function rcToggle(key, on) {
    function apply(o) { var n = Object.assign({}, o); if (on) n[key] = 1; else delete n[key]; return n; }
    rcCache = apply(rcStore()); renderAll();
    if (rcSync === 'local') { rcLocalSave(rcCache); return; }
    rcFetch().then(function (remote) { var n = apply(remote); rcCache = n; return rcPut(n).then(function () { rcSync = 'synced'; renderAll(); }); })
      .catch(function () { rcLocalSave(rcCache); rcSync = 'fail'; renderAll(); });
  }
  var rcOpen = {};
  function renderReceipts(rows) {
    var host = document.getElementById('rc-groups');
    if (!host) return;
    var tax = DATA.taxRelief || {};
    var store = rcStore();
    var syncEl = document.getElementById('rc-sync');
    if (syncEl) syncEl.textContent = window.ftT({ synced: 'rcSynced', local: 'rcLocalOnly', fail: 'rcSyncFail', pending: 'rcLoading' }[rcSync]);
    // Sembunyikan kategori yg SEMUA tagnya "NONE ..." (cth sewa). Zakat (rebat) & derma KEKAL (perlu resit rasmi). Tag `no_receipt` (cth Nafkah Isteri: pindahan bank, penyata = bukti) pun disembunyikan.
    var list = rows.filter(function (r) {
        return r.money_out > 0 && !INCOME_CATS.has(r.category) && tax[r.category] && !ftCatEnded(r.category, yearOf(r.date)) &&
          !tax[r.category].every(function (t) { return t.relief_en.indexOf('NONE') === 0 || t.no_receipt; });
      })
      .map(function (r) {
        var key = r.date + '|' + r.description + '|' + r.money_out.toFixed(2);
        var auto = /^resit/i.test(r.description);
        var links = (DATA.receiptLinks || {})[key] || [];
        var ms0 = window.FT_LANG === 'ms';
        var relief = tax[r.category].map(function (t) { return ms0 ? t.relief : t.relief_en; }).join('; ');
        var reliefKeys = tax[r.category].map(function (t) { return t.relief_en; });
        return { r: r, key: key, auto: auto, links: links, relief: relief, reliefKeys: reliefKeys, have: auto || links.length > 0 || !!store[key] };
      });
    var relSel = document.getElementById('rc-relief');
    if (relSel) {
      var opts = {};
      list.forEach(function (x) { tax[x.r.category].forEach(function (t) { opts[t.relief_en] = (window.FT_LANG === 'ms' ? t.relief : t.relief_en); }); });
      var keep = relSel.value;
      relSel.innerHTML = '';
      var o0 = document.createElement('option'); o0.value = ''; o0.textContent = window.ftT('rcAllRelief'); relSel.appendChild(o0);
      Object.keys(opts).sort(function (a, b) { return opts[a].localeCompare(opts[b]); }).forEach(function (k) {
        var o = document.createElement('option'); o.value = k; o.textContent = opts[k]; relSel.appendChild(o);
      });
      relSel.value = opts[keep] !== undefined ? keep : '';
      if (relSel.value) list = list.filter(function (x) { return x.reliefKeys.indexOf(relSel.value) !== -1; });
    }
    var missing = list.filter(function (x) { return !x.have; });
    var missingSum = missing.reduce(function (s, x) { return s + x.r.money_out; }, 0);
    rcStats = { have: list.length - missing.length, total: list.length, missingSum: missingSum };
    document.getElementById('rc-missing').textContent = window.ftFmt('rcMissing', [missing.length]);
    document.getElementById('rc-all').textContent = window.ftFmt('rcAll', [list.length]);
    document.getElementById('rc-missing').classList.toggle('active', rcMode === 'missing');
    document.getElementById('rc-all').classList.toggle('active', rcMode === 'all');
    document.getElementById('rc-summary').textContent = window.ftFmt('rcSummary', [list.length - missing.length, list.length, fmtRM(missingSum)]);
    // Kumpul ikut kategori: yg paling banyak belum ada resit di atas.
    var groups = {};
    list.forEach(function (x) { (groups[x.r.category] = groups[x.r.category] || []).push(x); });
    var gnames = Object.keys(groups).map(function (c) {
      var g = groups[c], miss = g.filter(function (x) { return !x.have; });
      return { cat: c, items: g, miss: miss, missSum: miss.reduce(function (s, x) { return s + x.r.money_out; }, 0) };
    }).sort(function (a, b) { return b.missSum - a.missSum || b.items.length - a.items.length; });
    host.innerHTML = '';
    var hiddenDone = 0, shownGroups = 0;
    gnames.forEach(function (g) {
      if (rcMode === 'missing' && !g.miss.length) { hiddenDone++; return; }
      shownGroups++;
      var d = document.createElement('details'); d.className = 'rc-group';
      d.open = !!rcOpen[g.cat];
      d.addEventListener('toggle', function () { rcOpen[g.cat] = d.open; });
      var sm = document.createElement('summary');
      var ring = document.createElement('span'); ring.className = 'rc-ring' + (g.miss.length ? ' warn' : ' ok');
      ring.textContent = (g.items.length - g.miss.length) + '/' + g.items.length;
      var nm = document.createElement('span'); nm.className = 'tx-name'; nm.textContent = window.ftCatLabel(g.cat);
      var rt = document.createElement('span'); rt.className = 'rc-right priv';
      if (g.miss.length) rt.textContent = window.ftFmt('rcGroupMissing', [fmtRM(g.missSum)]);
      else { rt.textContent = window.ftT('rcDone'); rt.className += ' ok'; }
      sm.appendChild(ring); sm.appendChild(nm); sm.appendChild(rt); d.appendChild(sm);
      var rel = document.createElement('div'); rel.className = 'note'; rel.style.margin = '4px 0 8px';
      rel.textContent = g.items[0].relief; d.appendChild(rel);
      var wrap = document.createElement('div'); wrap.className = 'table-wrap';
      var tbl = document.createElement('table'); var tb = document.createElement('tbody');
      var rs = tableSort.receipts || { col: 'date', dir: 'desc' };
      function rcVal(x) {
        if (rs.col === 'have') return x.have ? 1 : 0;
        if (rs.col === 'desc') return String(x.r.description).toLowerCase();
        if (rs.col === 'amt') return x.r.money_out;
        if (rs.col === 'link') return x.links.length ? String(x.links[0]).toLowerCase() : '~~~~';
        return x.r.date;
      }
      var show = (rcMode === 'missing' ? g.miss : g.items).slice().sort(function (a, b) {
        var av = rcVal(a), bv = rcVal(b), c = av < bv ? -1 : (av > bv ? 1 : 0);
        if (!c) c = a.r.date < b.r.date ? 1 : (a.r.date > b.r.date ? -1 : 0);
        return rs.dir === 'desc' ? -c : c;
      });
      var th0 = document.createElement('thead'), hr = document.createElement('tr');
      [['have', 'rcColHave'], ['date', 'rcColDate'], ['desc', 'rcColDesc'], ['amt', 'rcColAmt'], ['link', 'rcColLink']].forEach(function (c) {
        var th = document.createElement('th'); th.scope = 'col';
        th.appendChild(document.createTextNode(window.ftT(c[1])));
        if (c[0]) {
          th.setAttribute('data-sort-key', c[0]); th.tabIndex = 0;
          var ar = document.createElement('span'); ar.className = 'sort-arrow';
          ar.textContent = rs.col === c[0] ? (rs.dir === 'desc' ? ' ▼' : ' ▲') : '';
          th.appendChild(ar);
          th.setAttribute('aria-sort', rs.col === c[0] ? (rs.dir === 'desc' ? 'descending' : 'ascending') : 'none');
          var go = function () {
            var cur = tableSort.receipts || { col: 'date', dir: 'desc' };
            tableSort.receipts = cur.col === c[0] ? { col: c[0], dir: cur.dir === 'asc' ? 'desc' : 'asc' } : { col: c[0], dir: 'asc' };
            renderAll();
          };
          th.addEventListener('click', go);
          th.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
        }
        if (c[0] === 'amt') th.style.textAlign = 'center';
        if (c[0] === 'link') th.className = 'rc-linkcol';
        hr.appendChild(th);
      });
      th0.appendChild(hr); tbl.appendChild(th0);
      show.forEach(function (x) {
        var tr = document.createElement('tr');
        var tdChk = document.createElement('td');
        var cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = x.have; cb.disabled = x.auto;
        cb.setAttribute('aria-label', window.ftT('rcHave') + ': ' + x.r.description);
        if (x.links.length) cb.disabled = true;   // ada fail resit = sah, tak boleh nyah-tanda
        cb.addEventListener('change', function () { rcToggle(x.key, cb.checked); });
        var tick = document.createElement('label'); tick.className = 'rc-tick'; tick.appendChild(cb); tdChk.appendChild(tick);   // the label gives a 44px touch area on a phone
        var tdL = document.createElement('td'); tdL.className = 'rc-linkcol';
        x.links.forEach(function (href, i) {
          var a = document.createElement('a'); a.href = encodeURI(href); a.target = '_blank'; a.rel = 'noopener';
          a.textContent = window.ftT('rcOpen') + (x.links.length > 1 ? ' ' + (i + 1) : '') + ' ↗';
          a.setAttribute('aria-label', window.ftT('rcOpen') + ': ' + x.r.description);
          a.style.display = 'block'; tdL.appendChild(a);
        });
        if (x.auto && !x.links.length) { var sm2 = document.createElement('div'); sm2.className = 'note'; sm2.textContent = window.ftT('rcAuto'); tdL.appendChild(sm2); }
        var tdD = document.createElement('td'); tdD.textContent = x.r.date;
        var tdDesc = document.createElement('td'); tdDesc.className = 'desc'; tdDesc.textContent = x.r.description;
        var tdA = document.createElement('td'); tdA.className = 'amt'; tdA.style.textAlign = 'center'; tdA.textContent = fmtRM(x.r.money_out);
        [tdChk, tdD, tdDesc, tdA, tdL].forEach(function (td) { tr.appendChild(td); });
        tb.appendChild(tr);
      });
      tbl.appendChild(tb); wrap.appendChild(tbl); d.appendChild(wrap);
      host.appendChild(d);
    });
    if (!shownGroups) { var nn = document.createElement('div'); nn.className = 'note'; nn.textContent = window.ftT('rcNone'); host.appendChild(nn); }
    else if (hiddenDone) { var hn = document.createElement('div'); hn.className = 'note'; hn.style.marginTop = '8px'; hn.textContent = window.ftFmt('rcDoneHidden', [hiddenDone]); host.appendChild(hn); }
  }

  // Filing Pack (page Cukai): pelepasan dikumpul ikut jenis LHDN. "Boleh dituntut sekarang" = item yg ditanda layak DAN ada resit,
  // dihad pada siling; "Potensi" = kalau semua resit dijumpai. Tanda layak/resit disimpan dlm store sama dgn senarai semak resit.
  // Gaya hidup LHDN: hanya telefon/komputer/tablet (bukan aksesori), buku dan internet atas nama sendiri. Senarai kata kunci
  // (auto_qualify / auto_exclude) dlm categories.json; padanan = auto-tanda, selebihnya user tanda sendiri.
  function fpAutoQualifies(tag, desc) {
    if (!tag.auto_qualify && !tag.auto_exclude) return true;
    var d = ' ' + String(desc).toLowerCase() + ' ';
    var bad = (tag.auto_exclude || []).some(function (k) { return d.indexOf(k) !== -1; });
    if (bad) return false;
    if (!tag.auto_qualify) return true;
    return tag.auto_qualify.some(function (k) { return d.indexOf(k) !== -1; });
  }
  // Peraturan LHDN ikut Tahun Taksiran (tax_rules.json -> DATA.taxRules). YA di luar jadual -> guna YA terkini (exact=false).
  function ftRules(y) {
    var R = DATA.taxRules || {}, ys = R.years || {};
    if (ys[y]) return { r: ys[y], ya: String(y), exact: true, meta: R };
    var ks = Object.keys(ys).sort(), last = ks[ks.length - 1];
    return { r: last ? ys[last] : null, ya: last || null, exact: false, meta: R };
  }
  function ftCap(cat, idx, tagCap, y) {
    var rl = ftRules(y).r;
    if (!rl || !rl.caps) return tagCap || 0;
    var c = rl.caps[cat];
    if (Array.isArray(c)) c = c[idx || 0];
    return (c === undefined || c === null) ? (tagCap || 0) : c;
  }
  function ftCatActive(cat, y) {
    var nb = ((DATA.taxRules || {}).category_not_before_ya || {})[cat];
    return !(nb && /^[0-9]+$/.test(String(y)) && Number(y) < nb) && !ftCatEnded(cat, y);
  }
  // Relief that LHDN has only confirmed up to a given year (tax_rules.json -> category_not_after_ya).
  function ftCatEnded(cat, y) {
    var na = ((DATA.taxRules || {}).category_not_after_ya || {})[cat];
    return !!(na && /^[0-9]+$/.test(String(y)) && Number(y) > na);
  }
  function fpHasKey(desc, keys) {
    var d = ' ' + String(desc).toLowerCase() + ' ';
    return keys.some(function (k) { return d.indexOf(k) !== -1; });
  }
  var fpOpen = {};
  var fpLast = null;
  function fpIsNone(t) { return (t.relief_en || '').indexOf('NONE') === 0; }
  function fpBuild(rows, f) {
    var tax = DATA.taxRelief || {}, store = rcStore(), ms = window.FT_LANG === 'ms';
    var groups = {}, order = [], unverified = 0;
    rows.forEach(function (r) {
      if (!(r.money_out > 0) || INCOME_CATS.has(r.category) || !tax[r.category] || !ftCatActive(r.category, f.y)) return;
      var tags = tax[r.category];
      if (tags.every(fpIsNone)) return;
      var t = tags[0];
      if ((t.relief_en || '').indexOf('UNVERIFIED') === 0) { unverified++; return; }
      var ve = (DATA.taxRules || {}).epf_voluntary, capCat = r.category;
      // Extra voluntary EPF contributions share the life insurance cap; they are not PRS.
      if (ve && r.category === ve.category && Number(f.y) >= ve.from_ya && fpHasKey(r.description, ve.keywords) && tax[ve.group_category]) { capCat = ve.group_category; t = tax[capCat][0]; }
      var key = r.date + '|' + r.description + '|' + r.money_out.toFixed(2);
      var links = (DATA.receiptLinks || {})[key] || [];
      var auto = /^resit/i.test(r.description);
      var defInc = fpAutoQualifies(t, r.description);
      var item = { r: r, key: key, links: links, auto: auto, have: auto || links.length > 0 || !!store[key],
        defInc: defInc, inc: defInc ? !store['exc|' + key] : !!store['inc|' + key] };
      var gid = t.relief_en;
// Insurans hayat/takaful + KWSP kongsi RM7,000 (KWSP RM4,000 dikira berasingan dr payslip), jadi baris ni had RM3,000 supaya tak dikira dua kali.
      var capV = ftCap(capCat, 0, t.ya2025_cap_rm, f.y); if (capCat === 'Insurans Hayat/Takaful') capV = 3000;
      if (!groups[gid]) { groups[gid] = { id: gid, name: ms ? t.relief : t.relief_en, cap: capV, items: [] }; order.push(gid); }
      groups[gid].items.push(item);
    });
    var ps = (DATA.payslipDeductions || {})[f.y];
    var fixedRows = [];
    if (ps) {
      if (ps.kwsp > 0.01) fixedRows.push({ name: ms ? 'Slip gaji: KWSP (pekerja)' : 'Payslip: EPF (employee)', cap: ftCap('Gaji:EPF', 0, 4000, f.y), amt: ps.kwsp });
      if (ps.perkeso > 0.01) fixedRows.push({ name: ms ? 'Slip gaji: PERKESO (pekerja)' : 'Payslip: SOCSO (employee)', cap: ftCap('Gaji:SOCSO', 0, 350, f.y), amt: ps.perkeso });
    }
    // Gaya hidup ikut YA: sukan/gim dlm RM2,500 utama (<=YA 2023) + tambahan sukan; PC/telefon/tablet tambahan (YA 2020-2022); limpahan masuk kumpulan utama.
    var rl = ftRules(f.y), lf = rl.r && rl.r.lifestyle, meta = rl.meta || {}, spill = [];
    function ensure(gid, nameEn, nameMs, cap) {
      if (!groups[gid]) { groups[gid] = { id: gid, name: ms ? nameMs : nameEn, cap: cap, items: [] }; order.push(gid); }
      return groups[gid];
    }
    function relocate(fromId, pred, toId) {
      var g = groups[fromId]; if (!g) return;
      var keep = [];
      g.items.forEach(function (x) { if (pred(x)) groups[toId].items.push(x); else keep.push(x); });
      g.items = keep;
    }
    if (lf && (groups['Lifestyle'] || groups['Lifestyle: sports'])) {
      var mainG = ensure('Lifestyle', 'Lifestyle', 'Gaya hidup', lf.main_cap || 2500);
      mainG.cap = lf.main_cap || mainG.cap;
      var dev = meta.lifestyle_device_keywords || [], gym = meta.lifestyle_gym_keywords || [];
      if (lf.device_extra_cap > 0) {
        var dg = ensure('Lifestyle: device', window.ftT('fpExtraDev'), window.ftT('fpExtraDev'), lf.device_extra_cap);
        relocate('Lifestyle', function (x) {
          return x.defInc && fpHasKey(x.r.description, dev) && (!lf.device_extra_from || x.r.date >= lf.device_extra_from) && (!lf.device_extra_to || x.r.date <= lf.device_extra_to);
        }, 'Lifestyle: device');
        spill.push(['Lifestyle: device', 'Lifestyle']);
      }
      if (lf.sports_in_main && groups['Lifestyle: sports']) {
        if (lf.sports_extra_cap > 0) {
          ensure('Lifestyle: sports+', window.ftT('fpExtraSport'), window.ftT('fpExtraSport'), lf.sports_extra_cap);
          relocate('Lifestyle: sports', function (x) { return !fpHasKey(x.r.description, gym); }, 'Lifestyle: sports+');
          spill.push(['Lifestyle: sports+', 'Lifestyle']);
        }
        relocate('Lifestyle: sports', function () { return true; }, 'Lifestyle');
        delete groups['Lifestyle: sports'];
        order = order.filter(function (g) { return g !== 'Lifestyle: sports'; });
      }
    }
    var capped = [], rebates = [];
    order.forEach(function (gid) {
      var g = groups[gid];
      g.pool = 0; g.withRc = 0; g.missing = 0; g.missSum = 0;
      var subs = gid.indexOf('Medical') === 0 ? (meta.medical_sub_limits || []) : [], part = {};
      g.items.forEach(function (x) {
        if (!x.inc) return;
        // Vaccination, dental and check-ups each have their own RM1,000 limit inside the medical cap.
        var k = -1;
        subs.forEach(function (sl, n) { if (k < 0 && fpHasKey(x.r.description, sl.keywords)) k = n; });
        var p = part[k] = part[k] || { cap: k < 0 ? Infinity : subs[k].cap, pool: 0, rc: 0 };
        p.pool += x.r.money_out;
        if (x.have) p.rc += x.r.money_out; else { g.missing++; g.missSum += x.r.money_out; }
      });
      Object.keys(part).forEach(function (k) { g.pool += Math.min(part[k].pool, part[k].cap); g.withRc += Math.min(part[k].rc, part[k].cap); });
    });
    spill.forEach(function (sp) {
      var a = groups[sp[0]], b = groups[sp[1]];
      if (!a || !b) return;
      b.pool += Math.max(0, a.pool - a.cap);
      b.withRc += Math.max(0, a.withRc - a.cap);
    });
    order.forEach(function (gid) {
      var g = groups[gid];
      g.now = g.cap > 0 ? Math.min(g.withRc, g.cap) : g.withRc;
      g.pot = g.cap > 0 ? Math.min(g.pool, g.cap) : g.pool;
      (g.cap > 0 ? capped : rebates).push(g);
    });
    fixedRows.forEach(function (x) {
      var a = Math.min(x.amt, x.cap);
      capped.push({ id: 'fixed:' + x.name, name: x.name, cap: x.cap, items: [], pool: x.amt, withRc: x.amt, missing: 0, missSum: 0, now: a, pot: a, fixedSrc: true });
    });
    capped.sort(function (a, b) { return b.pot - a.pot; });
    rebates.sort(function (a, b) { return b.pool - a.pool; });
    return { capped: capped, rebates: rebates, unverified: unverified };
  }
  // One summary for the CSV and the printed page: amounts after the LHDN caps, reliefs first, then rebates.
  function fpSummary(model) {
    function used(g) { return g.pool > 0.005; }
    var reliefs = model.capped.filter(used), rebates = model.rebates.filter(used);
    return { reliefs: reliefs, rebates: rebates, total: reliefs.reduce(function (s, g) { return s + g.now; }, 0) };
  }
  function fpItemOrder(a, b) { return a.r.date < b.r.date ? -1 : (a.r.date > b.r.date ? 1 : 0); }
  function fpCsvText(model, y) {
    var NL = String.fromCharCode(13, 10), Q = String.fromCharCode(34), T = window.ftT, yes = T('fpYes'), no = T('fpNo');
    // A leading = + - @ (or tab/CR) would run as a formula in Excel: prefix an apostrophe.
    function cell(s) { s = String(s === null || s === undefined ? '' : s); if (/^[=+\-@\t\r]/.test(s) && isNaN(Number(s))) s = "'" + s; return Q + s.split(Q).join(Q + Q) + Q; }
    function rm(v) { return v.toFixed(2); }
    var sm = fpSummary(model), rows = [[T('fpDocTitle') + ' ' + y], [fpRuleText(y)], [T('fpIndiv')], []];
    rows.push([T('fpcRelief'), T('fpcCap'), T('fpcCounted'), T('fpcWithRc'), T('fpcClaim')]);
    sm.reliefs.forEach(function (g) { rows.push([g.name, rm(g.cap), rm(g.pool), rm(g.withRc), rm(g.now)]); });
    rows.push([T('fpcTotal'), '', '', '', rm(sm.total)]);
    sm.rebates.forEach(function (g) { rows.push([g.name, '', rm(g.pool), rm(g.withRc), rm(g.now)]); });
    rows.push([], [T('fpcRelief'), T('fpcCat'), T('fpcDate'), T('fpcItem'), T('fpcAmt'), T('fpQual'), T('fpWithRc'), T('fpcFile')]);
    var all = [];
    model.capped.concat(model.rebates).forEach(function (g) {
      if (g.fixedSrc) { rows.push([g.name, '', '', T('fpcPayslip'), rm(g.pool), yes, T('fpcNotNeeded'), '']); return; }
      g.items.forEach(function (x) { all.push([g, x]); });
    });
    [true, false].forEach(function (inc) {   // qualifying items first
      all.filter(function (p) { return p[1].inc === inc; }).forEach(function (p, i, list) {
        if (i && list[i - 1][0] === p[0]) return;
        list.filter(function (q) { return q[0] === p[0]; }).map(function (q) { return q[1]; }).sort(fpItemOrder).forEach(function (x) {
          rows.push([p[0].name, window.ftCatLabel(x.r.category), x.r.date, x.r.description, rm(x.r.money_out), x.inc ? yes : no, x.have ? yes : no, x.links.join(' ; ')]);
        });
      });
    });
    return String.fromCharCode(0xFEFF) + rows.map(function (r) { return r.map(cell).join(','); }).join(NL) + NL;
  }
  function fpDownloadCsv(model, y) {
    var blob = new Blob([fpCsvText(model, y)], { type: 'text/csv;charset=utf-8' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = window.ftT('fpFile') + '-' + y + '.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  // Printed page (also "Save as PDF"): a one-page summary, then only the items that qualify.
  function fpPrintDoc(model, y) {
    var T = window.ftT, sm = fpSummary(model), old = document.getElementById('fp-doc');
    if (old) old.remove();
    function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt !== undefined) e.textContent = txt; return e; }
    function table(heads, body, cls) {
      var t = el('table', cls), th = el('thead'), hr = el('tr'), tb = el('tbody');
      heads.forEach(function (h) { var c = el('th', h[1], h[0]); c.scope = 'col'; hr.appendChild(c); });
      th.appendChild(hr); t.appendChild(th);
      body.forEach(function (r) { var tr = el('tr', r.cls); r.cells.forEach(function (v, i) { tr.appendChild(el('td', heads[i][1], v)); }); tb.appendChild(tr); });
      t.appendChild(tb); return t;
    }
    var d = el('div'); d.id = 'fp-doc';
    var who = (window.FT_PROFILE || {}).owner;
    d.appendChild(el('h1', '', T('fpDocTitle') + ' ' + y));
    d.appendChild(el('p', '', (who ? who + ' \u00B7 ' : '') + window.ftFmt('fpMade', [new Date().toLocaleDateString(window.FT_LANG === 'ms' ? 'ms-MY' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric' })])));
    d.appendChild(el('p', '', fpRuleText(y)));
    function line(g) { return { cells: [g.name, g.cap > 0 ? fmtRM(g.cap) : '\u2013', fmtRM(g.pool), fmtRM(g.withRc), fmtRM(g.now)] }; }
    var body = sm.reliefs.map(line);
    body.push({ cls: 'tot', cells: [T('fpcTotal'), '', '', '', fmtRM(sm.total)] });
    sm.rebates.forEach(function (g) { body.push(line(g)); });
    d.appendChild(table([[T('fpcRelief'), ''], [T('rrCap'), 'amt'], [T('fpPool'), 'amt'], [T('fpWithRc'), 'amt'], [T('fpcClaimH'), 'amt']], body, 'fp-doc-sum'));
    d.appendChild(el('p', '', T('fpIndiv')));
    var groups = sm.reliefs.concat(sm.rebates).filter(function (g) { return !g.fixedSrc && g.items.some(function (x) { return x.inc; }); });
    if (groups.length) { var h = el('h2', 'fp-doc-items', T('fpDocItems')); d.appendChild(h); }
    groups.forEach(function (g) {
      d.appendChild(el('h3', '', g.name));
      d.appendChild(table([[T('fpcDate'), 'date'], [T('fpcItem'), 'desc'], [T('fpWithRc'), 'rc'], [T('fpcAmtH'), 'amt']],
        g.items.filter(function (x) { return x.inc; }).sort(fpItemOrder).map(function (x) {
          return { cells: [x.r.date, x.r.description, x.have ? T('fpYes') : T('fpNotYet'), fmtRM(x.r.money_out)] };
        }), 'fp-doc-list'));
    });
    document.body.appendChild(d);
  }
  function fpItemsTable(g) {
    var tbl = document.createElement('table'); tbl.className = 'fp-items'; var tb = document.createElement('tbody');
    g.items.slice().sort(function (a, b) { return (a.have === b.have ? 0 : (a.have ? 1 : -1)) || (a.r.date < b.r.date ? 1 : -1); }).forEach(function (x) {
      var tr = document.createElement('tr');
      if (x.inc && !x.have) tr.className = 'fp-miss';
      if (!x.inc) tr.className = 'fp-off';
      var t1 = document.createElement('td');
      var l1 = document.createElement('label'); l1.className = 'fp-chk';
      var c1 = document.createElement('input'); c1.type = 'checkbox'; c1.checked = x.inc;
      c1.addEventListener('change', function () { rcToggle((x.defInc ? 'exc|' : 'inc|') + x.key, x.defInc ? !c1.checked : c1.checked); });
      l1.appendChild(c1); l1.appendChild(document.createTextNode(window.ftT('fpQual'))); t1.appendChild(l1);
      var t2 = document.createElement('td');
      if (x.links.length) {
        x.links.forEach(function (href, i) {
          var a = document.createElement('a'); a.href = encodeURI(href); a.target = '_blank'; a.rel = 'noopener';
          a.textContent = window.ftT('rcOpen') + (x.links.length > 1 ? ' ' + (i + 1) : '') + ' ↗';
          a.style.display = 'block'; t2.appendChild(a);
        });
      } else if (x.auto) { t2.textContent = window.ftT('rcAuto'); }
      else {
        var l2 = document.createElement('label'); l2.className = 'fp-chk';
        var c2 = document.createElement('input'); c2.type = 'checkbox'; c2.checked = x.have;
        c2.addEventListener('change', function () { rcToggle(x.key, c2.checked); });
        l2.appendChild(c2); l2.appendChild(document.createTextNode(window.ftT('rcHave'))); t2.appendChild(l2);
      }
      var t3 = document.createElement('td'); t3.textContent = x.r.date;
      var t4 = document.createElement('td'); t4.className = 'desc'; t4.textContent = x.r.description;
      var t5 = document.createElement('td'); t5.className = 'amt'; t5.textContent = fmtRM(x.r.money_out);
      [t1, t2, t3, t4, t5].forEach(function (td) { tr.appendChild(td); });
      tb.appendChild(tr);
    });
    tbl.appendChild(tb);
    var wrap = document.createElement('div'); wrap.className = 'table-wrap'; wrap.appendChild(tbl);
    return wrap;
  }
  function fpRow(host, g) {
    // Meter bullet: trek penuh = had tahunan (semua baris sejajar pada skala sendiri); isian pekat = boleh dituntut dgn resit; segmen cerah = potensi.
    // Baris tanpa had (rebat): tiada bar (bar penuh tanpa makna), hanya nilai.
    var capped = g.cap > 0, scale = capped ? g.cap : 1;
    var valText = capped ? fmtRM(g.now) + ' / ' + fmtRM(g.cap) : fmtRM(g.now);
    var row = txRow(g.name, valText, capped ? g.now / scale * 100 : 0, null, 'var(--series-1)', function (det) {
        var s = document.createElement('div'); s.className = 'fp-sum';
        [[window.ftT('fpPool'), g.pool], [window.ftT('fpWithRc'), g.withRc], [window.ftT('fpPot'), g.pot]].forEach(function (p) {
          var sp = document.createElement('span'); sp.appendChild(document.createTextNode(p[0] + ': '));
          var b = document.createElement('b'); b.className = 'amt'; b.textContent = fmtRM(p[1]); sp.appendChild(b); s.appendChild(sp);
        });
        det.appendChild(s);
        if (g.fixedSrc) { var n0 = document.createElement('div'); n0.className = 'note'; n0.textContent = window.ftT('fpPayslip'); det.appendChild(n0); return; }
        var n1 = document.createElement('div'); n1.className = 'note';
        n1.textContent = window.ftFmt('fpItemsLine', [g.items.length, g.missing]); det.appendChild(n1);
        det.appendChild(fpItemsTable(g));
      }, { potPct: capped ? g.pot / scale * 100 : null, noBar: !capped, flag: g.missing ? window.ftFmt('rcGroupMissing', [g.missing]) : '' });
    var btn = row.querySelector('.tx-row'), det = row.querySelector('.tx-detail');
    if (fpOpen[g.id]) { det.hidden = false; btn.setAttribute('aria-expanded', 'true'); }
    btn.addEventListener('click', function () { fpOpen[g.id] = !det.hidden; });
    host.appendChild(row);
  }
  // "Can I claim it?" (Tax page): looks the words up in claim_items.json. Nothing typed here is saved or sent.
  var CL_SKIP = /^(a|an|the|for|my|of|and|new|buy|pay|untuk|beli|bayar|dan|yang|saya|baru|nak)$/;
  function clWords(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().split(' ').filter(Boolean); }
  function clSearch(q) {
    var want = clWords(q).filter(function (w) { return w.length > 1 && !CL_SKIP.test(w); });
    if (!want.length) return [];
    var hits = DATA.claim.items.map(function (it, i) {
      var name = clWords(it.n.join(' ')), all = name.concat(clWords(it.k)), score = 0;
      want.forEach(function (w) {
        if (all.indexOf(w) >= 0) score += 10 + (name.indexOf(w) >= 0 ? 1 : 0);
        else if (w.length > 2 && all.some(function (k) { return k.indexOf(w) === 0; })) score += 6;
      });
      return { it: it, i: i, score: score };
    }).filter(function (h) { return h.score; }).sort(function (a, b) { return b.score - a.score || a.i - b.i; });
    return hits.filter(function (h) { return h.score >= hits[0].score - 3; }).slice(0, 4).map(function (h) { return h.it; });
  }
  function clFor(v, y) { return v && typeof v === 'object' && !Array.isArray(v) ? v[y] : v; }   // one value for all years, or one per year
  function clInit() {
    var q = document.getElementById('cl-q'), ySel = document.getElementById('cl-y'), ys = DATA.claim.years;
    ys.slice().reverse().forEach(function (y) { var o = document.createElement('option'); o.value = y; o.textContent = y; ySel.appendChild(o); });
    var now = String(new Date().getFullYear()); ySel.value = ys.indexOf(now) >= 0 ? now : ys[ys.length - 1];
    q.addEventListener('input', renderClaim); ySel.addEventListener('change', renderClaim);
  }
  function renderClaim() {
    var out = document.getElementById('cl-out');
    if (!out) return;
    var q = document.getElementById('cl-q'), tryBox = document.getElementById('cl-try'), ySel = document.getElementById('cl-y');
    if (!ySel.options.length) clInit();
    var C = DATA.claim, y = ySel.value, L = window.FT_LANG === 'ms' ? 1 : 0;
    function add(host, tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; e.textContent = text; host.appendChild(e); return e; }
    tryBox.textContent = '';
    window.ftT('clTry').split('|').forEach(function (w) {
      var b = add(tryBox, 'button', 'chip', w); b.type = 'button';
      b.addEventListener('click', function () { q.value = w; renderClaim(); });
    });
    tryBox.hidden = !!q.value.trim();
    out.textContent = '';
    if (q.value.trim().length < 2) return;
    var found = clSearch(q.value);
    if (!found.length) { add(out, 'p', 'cl-none', window.ftT('clNone')); }
    var model = null;
    found.forEach(function (it) {
      var s = clFor(it.s, y), g = C.groups[clFor(it.g, y)], sub = clFor(it.sub, y), note = clFor(it.note, y);
      var box = document.createElement('div'); box.className = 'cl-item'; out.appendChild(box);
      var head = document.createElement('div'); head.className = 'cl-head'; box.appendChild(head);
      add(head, 'strong', '', it.n[L]);
      add(head, 'span', 'cl-tag cl-' + s, window.ftT({ yes: 'clYes', ask: 'clAsk', unlisted: 'clUnlisted', no: 'clNo' }[s]));
      if (s === 'yes' && g) {
        var cap = g.cap[y], line = g.n[L];
        if (cap) line = window.ftFmt('clCap', [line, fmtRM(cap).replace(/\.00$/, '')]);
        else if (cap === undefined) line = window.ftFmt('clCapUnknown', [line]);
        add(box, 'div', 'cl-line cl-limit', line);   // cl-limit: LHDN's public limit, not hidden by Hide amounts
        if (sub) add(box, 'div', 'cl-line cl-limit', window.ftFmt('clSub', [fmtRM(sub).replace(/\.00$/, '')]));
        var tag = cap && g.cat && (DATA.taxRelief || {})[g.cat] && ftCatActive(g.cat, y) ? DATA.taxRelief[g.cat][0].relief_en : '';
        if (tag) {
          if (!model) model = fpBuild(DATA.transactions.filter(function (t) { return !t.is_self_transfer && t.date.slice(0, 4) === y; }), { y: y });
          var used = model.capped.filter(function (x) { return x.id === tag; }).reduce(function (n, x) { return n + x.pool; }, 0);
          add(box, 'div', 'cl-line priv', window.ftFmt('clLeft', [fmtRM(used), fmtRM(Math.max(0, cap - used)), g.n[L]]));
        }
      }
      var later = s === 'unlisted' && C.years.filter(function (n) { return n > y && clFor(it.s, n) === 'yes'; })[0];
      if (later) add(box, 'div', 'cl-line', window.ftFmt('clFrom', [later]));
      if (note) add(box, 'div', 'note', note[L]);
      if (s === 'yes') add(box, 'div', 'note', window.ftT('clKeep'));
    });
    var src = add(out, 'div', 'note cl-src', window.ftT('clSource') + ' ');
    var a = add(src, 'a', '', C.sources[y].n[L]); a.href = C.sources[y].url; a.target = '_blank'; a.rel = 'noopener noreferrer';
    src.appendChild(document.createTextNode('. ' + window.ftFmt('clChecked', [parseInt(C.checked.slice(8), 10) + ' ' + monthNames()[C.checked.slice(5, 7)] + ' ' + C.checked.slice(0, 4)])));
    if (y === '2027') add(out, 'div', 'note', window.ftT('clNew'));
  }
  function fpRuleText(y) {
    var rr = ftRules(y);
    return !rr.ya ? '' : (rr.exact ? window.ftFmt('fpRules', [rr.ya, (rr.meta || {}).checked || '']) : window.ftFmt('fpRulesNone', [y, rr.ya]));
  }
  function renderFilingPack(rows, f) {
    fpLast = null;
    var host = document.getElementById('fp-body');
    if (!host) return;
    var acts = document.getElementById('fp-actions');
    host.innerHTML = '';
    function note(t) { var d = document.createElement('div'); d.className = 'note'; d.textContent = t; host.appendChild(d); }
    if (f.y === 'all') { acts.hidden = true; note(window.ftT('fpPickYear')); return; }
    var m = fpBuild(rows, f); fpLast = { m: m, y: f.y };
    acts.hidden = false;
    if (!m.capped.length && !m.rebates.length) { note(window.ftT('fpNone')); return; }
    if (ftRules(f.y).ya) note(fpRuleText(f.y));
    if (m.capped.length) {
      var t1 = document.createElement('div'); t1.className = 'fp-sub'; t1.textContent = window.ftT('fpCapped'); host.appendChild(t1);
      var l1 = document.createElement('div'); l1.className = 'tx-list'; host.appendChild(l1);
      m.capped.forEach(function (g) { fpRow(l1, g); });
    }
    if (m.rebates.length) {
      var t2 = document.createElement('div'); t2.className = 'fp-sub'; t2.textContent = window.ftT('fpRebates'); host.appendChild(t2);
      var l2 = document.createElement('div'); l2.className = 'tx-list'; host.appendChild(l2);
      m.rebates.forEach(function (g) { fpRow(l2, g); });
    }
    if (m.unverified) note(window.ftFmt('fpUnverified', [m.unverified]));
  }
  (function () {
    var csv = document.getElementById('fp-csv'), pr = document.getElementById('fp-print');
    if (csv) csv.addEventListener('click', function () { if (fpLast) fpDownloadCsv(fpLast.m, fpLast.y); });
    if (pr) pr.addEventListener('click', function () { window.print(); });
    var root = document.documentElement, theme = null;
    window.addEventListener('beforeprint', function () {
      if (!document.getElementById('filing-pack') || !fpLast) return;
      fpPrintDoc(fpLast.m, fpLast.y);
      theme = root.getAttribute('data-theme'); root.setAttribute('data-theme', 'light');   // dark ink on white paper
      document.body.classList.add('print-fp');
    });
    window.addEventListener('afterprint', function () {
      var d = document.getElementById('fp-doc'); if (d) d.remove();
      if (theme !== null) { root.setAttribute('data-theme', theme); theme = null; }
      document.body.classList.remove('print-fp');
    });
  })();

  // Kesegaran data: tarikh penyata terakhir per akaun (dari nama fail), banding dgn hujung bulan lepas. Hari ini ikut jam pelayar.
  function renderFreshness() {
    var box = document.getElementById('freshness');
    var list = DATA.freshness;
    if (!box || !list || !list.length) { if (box) box.hidden = true; return; }
    var now = new Date();
    var ey = now.getFullYear(), em = now.getMonth();   // em 0-based = bulan semasa; hujung bulan lepas = bulan em (1-based) sebelumnya
    if (now.getDate() < 3) { em -= 1; if (em < 0) { em = 11; ey -= 1; } }   // 2 hari pertama: penyata bulan lepas belum tentu keluar lagi
    var expIdx = ey * 12 + em;   // indeks bulan penyata yg dijangka sudah ada (bulan lepas, 1-based = em)
    var mn = monthNames();
    var items = list.map(function (a) {
      var ly = parseInt(a.last.slice(0, 4), 10), lm = parseInt(a.last.slice(5, 7), 10);
      var behind = Math.max(0, expIdx - (ly * 12 + lm));
      return { name: a.name, last: a.last, behind: behind,
               lastTxt: parseInt(a.last.slice(8, 10), 10) + ' ' + mn[a.last.slice(5, 7)] + ' ' + a.last.slice(0, 4) };
    });
    items.sort(function (x, y) { return y.behind - x.behind || (x.name < y.name ? -1 : 1); });
    var nBehind = items.filter(function (i) { return i.behind > 0; }).length;
    box.hidden = false;
    box.classList.toggle('behind', nBehind > 0);
    var sum = document.getElementById('fresh-sum');
    sum.textContent = nBehind ? window.ftFmt('frBehind', [nBehind, items.length]) : window.ftFmt('frAllOk', [items.length]);
    var host = document.getElementById('fresh-list');
    host.innerHTML = '';
    items.forEach(function (i) {
      var row = document.createElement('div'); row.className = 'fresh-row' + (i.behind ? ' behind' : '');
      var dot = document.createElement('span'); dot.className = 'fr-dot'; dot.setAttribute('aria-hidden', 'true');
      var nm = document.createElement('span'); nm.className = 'fr-name'; nm.textContent = i.name; nm.title = i.name;
      var info = document.createElement('span'); info.className = 'fr-info';
      info.textContent = window.ftFmt('frLast', [i.lastTxt]) + ' · ' + (i.behind ? (i.behind === 1 ? window.ftT('frBehindBy1') : window.ftFmt('frBehindBy', [i.behind])) : window.ftT('frOkTxt'));
      row.appendChild(dot); row.appendChild(nm); row.appendChild(info); host.appendChild(row);
    });
  }

  // Monthly limits (Monthly page only), compared with the spending of the chosen month. Never part of the ledger.
  // { category: [limit, rev] }: the higher rev wins for each category, limit 0 = removed. Kept in this browser and, when the
  // online server answers, in api/budgets.json so every device shows the same limits. bgSync: 'wait'|'online'|'local'|'fail'.
  var rowsCache = [], bgSync = 'wait';
  function loadBudgets() {
    var b = {};
    try {
      var o = JSON.parse(localStorage.getItem('ftBudgets') || '{}') || {};
      Object.keys(o).forEach(function (c) { b[c] = Array.isArray(o[c]) ? o[c] : [o[c], 1]; });   // plain numbers: saved before limits were shared
    } catch (e) { /* no limits kept here */ }
    return b;
  }
  function saveBudgets(b) { try { localStorage.setItem('ftBudgets', JSON.stringify(b)); } catch (e) {} }
  function mergeBudgets(a, b) {
    var out = Object.assign({}, a);
    Object.keys(b).forEach(function (c) { if (!out[c] || b[c][1] > out[c][1]) out[c] = b[c]; });
    return out;
  }
  function bgCall(options) {
    return fetch('api/budgets.json', Object.assign({ cache: 'no-store' }, options)).then(function (r) { if (!r.ok) throw new Error('budgets'); return r.json(); });
  }
  function bgShow(remote) {
    var had = Object.keys(loadBudgets()).length;
    saveBudgets(mergeBudgets(remote, loadBudgets()));
    if (!had) delete document.getElementById('budget').dataset.ready;   // first limits on this device: open the card as on a normal load
    renderBudget(rowsCache);
  }
  function bgSend() {
    return bgCall({ method: 'PUT', headers: { 'X-FT': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(loadBudgets()) })
      .then(function (remote) { bgSync = 'online'; bgShow(remote); })
      .catch(function () { bgSync = 'fail'; renderBudget(rowsCache); });
  }
  function bgFetch() {
    return bgCall().then(function (remote) {
      var mine = loadBudgets();
      if (Object.keys(mine).some(function (c) { return !remote[c] || mine[c][1] > remote[c][1]; })) { bgShow(remote); return bgSend(); }
      bgSync = 'online'; bgShow(remote);
    }).catch(function () { if (bgSync !== 'fail') bgSync = 'local'; renderBudget(rowsCache); });
  }
  function setBudget(cat, limit) {
    var b = loadBudgets();
    b[cat] = [limit, Math.max(Date.now(), b[cat] ? b[cat][1] + 1 : 0)];
    saveBudgets(b); renderBudget(rowsCache);
    if (bgSync !== 'local') bgSend();
  }
  function renderBudget(rows) {
    var box = document.getElementById('budget');
    if (!box) return;
    rowsCache = rows;
    var saved = loadBudgets(), budgets = {}, spent = categoryTotals(rows);
    Object.keys(saved).forEach(function (c) { if (saved[c][0] > 0) budgets[c] = saved[c][0]; });
    document.getElementById('bg-note').textContent = bgSync === 'wait' ? '' : window.ftT({ online: 'bgOnline', local: 'bgLocal', fail: 'bgFail' }[bgSync]);
    var sel = document.getElementById('bg-cat');
    if (sel.dataset.built !== window.FT_LANG) {
      var cur = sel.value; sel.innerHTML = '';
      var cats = {}; DATA.transactions.forEach(function (t) { if (!t.is_self_transfer && !INCOME_CATS.has(t.category)) cats[t.category] = 1; });
      Object.keys(cats).sort(function (a, b) { return window.ftCatLabel(a) < window.ftCatLabel(b) ? -1 : 1; }).forEach(function (c) {
        var o = document.createElement('option'); o.value = c; o.textContent = window.ftCatLabel(c); sel.appendChild(o);
      });
      if (cur) sel.value = cur;
      sel.dataset.built = window.FT_LANG;
    }
    var setBtn = document.getElementById('bg-set');
    if (!setBtn.dataset.bound) {
      setBtn.dataset.bound = '1';
      setBtn.addEventListener('click', function () {
        var v = Math.round(parseFloat(document.getElementById('bg-amt').value));
        if (!(v > 0 && v <= 1000000) || !sel.value) return;
        document.getElementById('bg-amt').value = ''; setBudget(sel.value, v);
      });
    }
    var host = document.getElementById('bg-list'); host.innerHTML = '';
    var keys = Object.keys(budgets).sort(function (a, b) { return budgets[b] - budgets[a]; });
    var totLimit = 0, totSpent = 0;
    keys.forEach(function (c) {
      var limit = budgets[c], used = Math.max(spent[c] || 0, 0), over = used > limit;
      totLimit += limit; totSpent += used;
      var row = document.createElement('div'); row.className = 'bg-row' + (over ? ' over' : '');
      var top = document.createElement('div'); top.className = 'bg-top';
      var nm = document.createElement('span'); nm.className = 'bg-name'; nm.textContent = window.ftCatLabel(c);
      var st = document.createElement('span'); st.className = 'bg-state';
      st.textContent = over ? window.ftFmt('bgOver', [fmtRM(used - limit), fmtRM(limit)]) : window.ftFmt('bgLeft', [fmtRM(limit - used), fmtRM(limit)]);
      var rm = document.createElement('button'); rm.type = 'button'; rm.className = 'bg-rm'; rm.textContent = '×';
      rm.setAttribute('aria-label', window.ftT('bgRemove') + ' ' + window.ftCatLabel(c));
      rm.addEventListener('click', function () { setBudget(c, 0); });
      top.appendChild(nm); top.appendChild(st); top.appendChild(rm);
      var track = document.createElement('div'); track.className = 'bg-track';
      var fill = document.createElement('div'); fill.className = 'bg-fill'; fill.style.width = Math.min(used / limit * 100, 100) + '%';
      track.appendChild(fill); row.appendChild(top); row.appendChild(track); host.appendChild(row);
    });
    var sum = document.getElementById('bg-sum');
    // No budget yet: a small closed button. With budgets: open on load, then the user's own open/close is kept.
    box.classList.toggle('none', !keys.length);
    if (!box.dataset.ready) { box.dataset.ready = '1'; box.open = keys.length > 0; }
    if (!keys.length) {
      sum.textContent = window.ftT('bgTitle');
      var n = document.createElement('div'); n.className = 'note'; n.textContent = window.ftT('bgNone'); host.appendChild(n);
      box.classList.remove('behind'); return;
    }
    var over2 = totSpent > totLimit;
    sum.textContent = window.ftFmt(over2 ? 'bgSumOver' : 'bgSum', [fmtRM(Math.abs(totLimit - totSpent)), fmtRM(totLimit)]);
    box.classList.toggle('behind', over2);
  }

  // ---- Home (#home-kpi): a short summary of the latest month. Detail lives on Monthly, Yearly and History. ----
  function renderHome() {
    function $(id) { return document.getElementById(id); }
    function hero(el, v) {
      var p = fmtRM(v).replace(/^RM\s*/, '').split('.');
      el.textContent = v < -0.005 ? '-' : '';
      var cur = document.createElement('span'); cur.className = 'cur'; cur.textContent = 'RM'; el.appendChild(cur);
      el.appendChild(document.createTextNode(p[0]));
      var c = document.createElement('span'); c.className = 'cents'; c.textContent = '.' + p[1]; el.appendChild(c);
    }
    function dayTxt(d) { return parseInt(d.slice(8, 10), 10) + ' ' + monthNames()[d.slice(5, 7)] + ' ' + d.slice(0, 4); }
    function ymTxt(ym) { return monthNames()[ym.slice(5, 7)] + ' ' + ym.slice(0, 4); }
    function spent(rs) { return rs.reduce(function (s, r) { return s + expOf(r); }, 0); }
    var ym = LATEST_Y + '-' + LATEST_M, prevYM = prevYearMonth(LATEST_Y, LATEST_M), cut = partialCutoff(LATEST_Y, LATEST_M);
    var real = DATA.transactions.filter(function (t) { return !t.is_self_transfer; });
    var rows = real.filter(function (t) { return t.date.slice(0, 7) === ym; });
    // An unfinished month is compared with the same days of the month before, never with the whole month.
    var prev = real.filter(function (t) { return t.date.slice(0, 7) === prevYM && !(cut && t.date.slice(8, 10) > cut); });
    var now = spent(rows), before = spent(prev);
    var who = window.FT_PROFILE.owner, h1 = document.querySelector('.app-main h1');
    if (who && h1) {
      var hr = new Date().getHours(); h1.removeAttribute('data-i18n');   // the greeting replaces the page name
      h1.textContent = window.ftT(hr < 12 ? 'hiMorning' : hr < 14 ? 'hiNoon' : hr < 19 ? 'hiAfternoon' : 'hiEvening') + ', ' + who;
    }
    $('hm-label').textContent = window.ftFmt('hmSpent', [ymTxt(ym)]);
    hero($('hm-spent'), now);
    $('hm-asof').textContent = rows.length ? window.ftFmt('hmAsOf', [dayTxt(rows[rows.length - 1].date)]) : window.ftT('noData');
    $('hm-vs-label').textContent = window.ftFmt('hmVs', [(cut ? (cut === '01' ? '1 ' : '1-' + parseInt(cut, 10) + ' ') : '') + ymTxt(prevYM)]);
    var vs = $('hm-vs'), pct = before > 1 ? Math.round((now - before) / before * 100) : null;
    vs.textContent = pct === null ? '\u2013' : (pct > 0 ? '\u2191 ' : (pct < 0 ? '\u2193 ' : '')) + Math.abs(pct) + '%';
    $('hm-vs-card').classList.toggle('neg', pct > 0);
    $('hm-vs-card').classList.toggle('good', pct !== null && pct < 0);
    $('hm-vs-note').textContent = pct === null ? window.ftT('hmNoPrev') : (pct === 0 ? window.ftT('hmSame') : window.ftFmt(now > before ? 'hmMore' : 'hmLess', [fmtRM(now - before)]));
    if ($('hm-income')) setMoney($('hm-income'), fmtRM(rows.reduce(function (s, r) { return s + incOf(r); }, 0)));
    var byCat = categoryTotals(rows), prevCat = categoryTotals(prev), list = $('hm-cats');
    var top = Object.keys(byCat).filter(function (k) { return byCat[k] > 0.01; }).sort(function (a, b) { return byCat[b] - byCat[a]; }).slice(0, 5);
    var say = $('hm-say'); say.textContent = '';
    if (top.length) {
      var p = document.createElement('p'), bits = window.ftT('hmSay').split('{1}');
      p.appendChild(document.createTextNode(bits[0].replace('{0}', ymTxt(ym))));
      var b = document.createElement('b'); b.textContent = window.ftCatLabel(top[0]); p.appendChild(b);
      p.appendChild(document.createTextNode(bits[1].replace('{2}', Math.round(byCat[top[0]] / Math.max(now, 0.01) * 100))
        + ' ' + window.ftT(DATA.transactions[0].date.slice(0, 7) === ym ? 'hmFirst' : pct === null || pct === 0 ? 'hmSameSay' : pct > 0 ? 'hmUpSay' : 'hmDownSay')));
      say.appendChild(p);
    }
    list.textContent = '';
    top.forEach(function (cat) {
      var a = document.createElement('a'); a.className = 'cat-row'; a.href = 'monthly.html#cat=' + encodeURIComponent(cat);
      function part(cls) { var e = document.createElement('span'); e.className = cls; a.appendChild(e); return e; }
      var name = part('cr-name'); name.textContent = window.ftCatLabel(cat); name.insertBefore(window.ftCatIcon(cat), name.firstChild);
      var fill = document.createElement('span'); fill.className = 'cr-fill'; fill.style.display = 'block';
      fill.style.width = Math.max(byCat[cat] / byCat[top[0]] * 100, 2) + '%'; part('cr-track').appendChild(fill);
      setMoney(part('cr-amt amt'), fmtRM(byCat[cat]));
      list.appendChild(a);
    });
    var recent = $('hm-recent'); recent.textContent = '';
    rows.filter(function (r) { return r.description.indexOf('PRE-AUTH') !== 0 && r.money_in + r.money_out >= 0.1; }).slice(-5).reverse().forEach(function (r) {
      var row = document.createElement('div'); row.className = 'hm-tx';
      row.appendChild(window.ftCatIcon(r.category));
      var mid = document.createElement('div'); mid.className = 'hm-tx-mid';
      var d = document.createElement('div'); d.className = 'desc'; d.textContent = r.description.replace(/\s*\|\s*[A-Za-z]*\d{8,}.*$/, ''); mid.appendChild(d);
      var n = document.createElement('div'); n.className = 'note'; n.textContent = dayTxt(r.date) + ' \u00B7 ' + window.ftCatLabel(r.category); mid.appendChild(n);
      var out = r.money_out > 0, amt = document.createElement('div'); amt.className = 'amt'; amt.textContent = (out ? '-' : '+') + fmtRM(out ? r.money_out : r.money_in);
      row.appendChild(mid); row.appendChild(amt); recent.appendChild(row);
    });
    var from = ovFrom(), year = real.filter(function (t) { return t.date >= from; }), ys = spent(year);
    setMoney($('hm-year'), fmtRM(ys));
    var first = year.length ? year[0].date.slice(0, 7) : ym;
    $('hm-range').textContent = first === ym ? ymTxt(ym) : window.ftFmt('hmTo', [ymTxt(first), ymTxt(ym)]);
    if ($('hm-net')) {
      var net = year.reduce(function (s, r) { return s + incOf(r); }, 0) - ys;
      $('hm-net').textContent = isIncomplete(year) ? '' : window.ftFmt('hmNet', [(net < -0.005 ? '-' : '') + fmtRM(net)]);
    }
    renderFreshness();
  }

  function renderAll() {
    if (document.getElementById('home-kpi')) { renderHome(); return; }
    var f = currentFilter();
    var filteredReal = DATA.transactions.filter(function (t) { return !t.is_self_transfer && matchesFilter(t, f); });
    if (document.getElementById('tax-page-marker')) {   // page Cukai: tax block je
      renderClaim(); renderFilingPack(filteredReal, f); renderTaxFiled(f); renderZakat(); renderIncomeTax(filteredReal); renderClaimCap(f); renderTaxRelief(filteredReal, f); renderReceipts(filteredReal); renderTaxSummary(f); renderTaxEstimate(f);
      updateChips(f); updateNote(f);
      return;
    }
    renderKPIs(filteredReal);
    renderMix(filteredReal);
    renderNetLine(filteredReal, f);
    renderYoY();
    renderCalendar();
    renderFreshness();
    renderBudget(filteredReal);
    renderNarrative(filteredReal, f);
    renderTrendSection(f);
    renderDailyTrendSection(f);
    renderYearlyTrendSection(f);
    renderTaxRelief(filteredReal, f);
    renderTaxFiled(f);
    renderClaimCap(f);
    renderCategoryCards(filteredReal, f);
    renderIncomeCategoryCards(filteredReal, f);
    updateChips(f);
    updateNote(f);
    var allFiltered = DATA.transactions.filter(function (t) { return matchesFilter(t, f); });
    var catFiltered = allFiltered.filter(matchesCategory);
    renderLainLain(catFiltered);
    renderTable(catFiltered);
    syncCategoryView();
  }

  // Overview/Yearly/Monthly: pilih kategori = lajur kiri tukar ke senarai transaksi kategori tu (jadual dialih ke #txn-slot),
  // trend kekal sticky di kanan. Batal = balik ke senarai kategori + jadual di bawah. Elemen yg sama dialih (bukan salinan).
  var lastViewCat = null;
  function syncCategoryView() {
    var slot = document.getElementById('txn-slot');
    if (!slot) return;
    var view = document.getElementById('cat-view'), block = document.getElementById('txn-block'), home = document.getElementById('txn-home');
    var cat = state.category;
    if (cat) {
      if (block.parentNode !== slot) slot.appendChild(block);
      slot.hidden = false; view.hidden = true; home.hidden = true;
      var pill = document.getElementById('txn-cat-pill'); if (pill) pill.textContent = window.ftCatLabel(cat);
    } else {
      if (block.parentNode !== home) home.appendChild(block);
      slot.hidden = true; view.hidden = false; home.hidden = false;
    }
    if (lastViewCat !== cat) {
      var g = document.querySelector('.mo-grid');
      if (g && g.scrollIntoView) g.scrollIntoView({ block: 'start' });   // lompat terus (smooth tak konsisten merentas pelayar)
    }
    lastViewCat = cat;
  }

  // Elemen filter-bar (f-year/f-prev/f-next/quick-filters) wujud kat
  // Monthly Expenses (+f-month) DAN Yearly Expenses (f-month tiada) -
  // Overview tiada langsung (sentiasa keseluruhan, tiada apa nak difilter).
  function on(id, evt, fn) {
    var el = document.getElementById(id);
    if (el) el.addEventListener(evt, fn);
  }
  if (document.getElementById('f-year')) {
    populateFilters();
    renderChips();
  }
  renderOvChips();
  setupSortableHeaders();
  on('f-year', 'change', renderAll);
  if (document.querySelector('.pg-tab')) initTabs();
  if (document.getElementById('rc-groups')) rcInit();
  on('rc-relief', 'change', renderAll);
  on('rc-missing', 'click', function () { rcMode = 'missing'; renderAll(); });
  on('rc-all', 'click', function () { rcMode = 'all'; renderAll(); });
  on('f-month', 'change', renderAll);
  on('f-search', 'input', renderAll);
  on('txn-back', 'click', function () { state.category = null; renderAll(); });
  on('trend-select', 'change', function () {
    state.category = this.value || null;
    renderAll();
  });
  on('trend-select-daily', 'change', function () {
    state.category = this.value || null;
    renderAll();
  });
  on('trend-select-yearly', 'change', function () {
    state.category = this.value || null;
    renderAll();
  });
  var hasMonthFilter = !!document.getElementById('f-month');
  on('f-prev', 'click', function () { (hasMonthFilter ? stepMonth : stepYear)(-1); });
  on('f-next', 'click', function () { (hasMonthFilter ? stepMonth : stepYear)(1); });
  // Home links to monthly.html#cat=<category>: open that category straight away.
  var wanted = '';
  if (hasMonthFilter && location.hash.indexOf('#cat=') === 0) { try { wanted = decodeURIComponent(location.hash.slice(5)); } catch (e) {} }
  function openWanted() {
    if (wanted && DATA.transactions.some(function (t) { return t.category === wanted; })) { state.category = wanted; wanted = ''; }
  }
  openWanted();
  renderAll();
  if (document.getElementById('budget')) {
    bgFetch();
    document.addEventListener('visibilitychange', function () { if (!document.hidden) bgFetch(); });   // an app left open on a phone
  }

  // Typed spending arrived after the first drawing (entries.js). Stay on the chosen period; someone on the latest one stays on the latest.
  window.ftRedraw = function () {
    var ys = document.getElementById('f-year'), ms = document.getElementById('f-month');
    var y = ys && ys.value, m = ms && ms.value, latest = y === LATEST_Y && (!ms || m === LATEST_M);
    readData();
    if (ys) {
      ys.textContent = ''; if (ms) ms.textContent = '';
      populateFilters();
      if (!latest && ALL_YEARS.indexOf(y) >= 0) { ys.value = y; if (ms) ms.value = m; }
      renderChips();
    }
    openWanted(); renderOvChips(); renderAll();
  };

  // Called by LANG_JS_HEAD's ftSetLang() after a toggle click - the
  // <option> labels built once by populateFilters()/renderChips() carry
  // language-specific text baked at creation, so they need relabelling
  // (renderAll() alone only re-renders the render* functions below it).
  window.ftOnLangChange = function () {
    var monthSel = document.getElementById('f-month');
    if (monthSel) {
      Array.prototype.forEach.call(monthSel.options, function (o) { o.textContent = monthNames()[o.value]; });
    }
    renderChips();
    renderOvChips();
    renderAll();
  };
})();
