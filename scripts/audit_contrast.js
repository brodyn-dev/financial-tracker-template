/* Audit kontras teks WCAG utk satu page dashboard (disuntik oleh scripts/audit_contrast.py; boleh juga ditampal dlm konsol pelayar).
   Semak setiap nod teks yg kelihatan: warna teks (campur opacity semua leluhur) vs latar berlapis.
   Had: 4.5:1 (teks biasa), 3:1 (>=24px, atau >=18.66px tebal). Teks gradien (background-clip:text) disemak pada setiap hentian warna.
   <details> dibuka dulu (Round 194: kandungan tertutup dulu dilangkau & kebocoran amaun dlm ASNB/KWSP/Berulang tak tertangkap).
   Dikecualikan: [hidden], <dialog> tertutup, kawalan disabled.
   Mod privasi (html.privacy): teks yg dikaburkan (filter:blur) dilangkau dari semakan kontras, dan SEMUA teks berbentuk amaun
   (RM 1,234 / 12.34) yg TIDAK dikaburkan dilaporkan sbg `leaks` (kebocoran Hide amounts).
   GRAFIK (Round 202, WCAG 1.4.11): objek grafik yg perlu utk faham carta (kepingan donut, garis/titik Net, petak kalendar) disemak >= 3:1
   terhadap latar kad (senarai GRAPHICS di bawah; tambah baris utk carta baru). Warna `color-mix()` dibaca sbg `color(srgb ...)` oleh pelayar.
   Pulangan: {contrast: [{ratio, need, size, where, text, fg, bg}], graphics: [{ratio, need, where, what, fg, bg}], leaks: [{where, text}]}. */
(function () {
  function parse(c) {
    var s = c && c.match(/color\(srgb\s+([^)]+)\)/);   // color-mix() dlm Chrome terkini: color(srgb 0.1 0.2 0.3 / 0.5), komponen 0..1
    if (s) { var q = s[1].split(/[\s/]+/).filter(Boolean).map(parseFloat); return { r: q[0] * 255, g: q[1] * 255, b: q[2] * 255, a: q.length > 3 ? q[3] : 1 }; }
    var m = c && c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    var p = m[1].split(/[,/ ]+/).filter(Boolean).map(parseFloat);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function lum(c) { function f(v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); } return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); }
  function blend(t, b) { var a = t.a; return { r: t.r * a + b.r * (1 - a), g: t.g * a + b.g * (1 - a), b: t.b * a + b.b * (1 - a), a: 1 }; }
  function ratioOf(fg, bg) { var A = lum(blend(fg, bg)), B = lum(bg); return (Math.max(A, B) + 0.05) / (Math.min(A, B) + 0.05); }
  // Latar berkesan: lapisan dari leluhur (warna pepejal + hentian terakhir gradien), dicampur di atas warna badan.
  function bgOf(el) {
    var layers = [];
    for (var e = el; e; e = e.parentElement) {
      var cs = getComputedStyle(e), c = parse(cs.backgroundColor);
      if (c && c.a > 0) layers.push(c);
      if (c && c.a >= 1) break;
      if (/gradient/.test(cs.backgroundImage) && cs.webkitBackgroundClip !== 'text') {
        var cols = cs.backgroundImage.match(/rgba?\([^)]+\)/g);
        if (cols) { var cc = parse(cols[cols.length - 1]); if (cc && cc.a > 0) layers.push(cc); }
      }
    }
    var base = { r: 255, g: 255, b: 255, a: 1 };
    for (var i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
    return base;
  }
  function opacityOf(el) { var o = 1; for (var e = el; e; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; }

  var privacy = document.documentElement.classList.contains('privacy');
  Array.prototype.forEach.call(document.querySelectorAll('details:not([open])'), function (d) { if (!d.closest('[hidden]')) d.open = true; });
  var claim = document.querySelectorAll('#cl-try button')[3];   // Tax page: fill in the "Can I claim it?" answer so it is checked too
  if (claim) claim.click();
  // Phone: also check the "More" sheet, the filter panel and an opened transaction row.
  var moreBtn = document.getElementById('nav-more');
  if (moreBtn && moreBtn.offsetWidth) {
    var sheet = document.getElementById('more-dlg'); sheet.style.animation = 'none'; sheet.show();
    var fb = document.getElementById('tx-fbtn'); if (fb && fb.offsetWidth) fb.click();
    Array.prototype.slice.call(document.querySelectorAll('.tx-open'), 0, 5).forEach(function (t) { t.click(); });
  }
  function blurred(el) { for (var e = el; e; e = e.parentElement) { if (/blur/.test(getComputedStyle(e).filter)) return true; } return false; }
  function whereOf(el) { return (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : el.tagName.toLowerCase()); }
  var MONEY = /(^|[^\w])[-+]?RM\s?-?[\d]|\d[\d,]*\.\d{2}(?!\d)/;
  var out = [], leaks = [], seen = {}, seenLeak = {};
  var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    var n = w.currentNode;
    if (!n.textContent.trim()) continue;
    var el = n.parentElement;
    if (!el || el.closest('script,style,noscript,[hidden],dialog:not([open]),details:not([open]) > :not(summary),:disabled,[aria-disabled="true"],#__audit_out')) continue;
    var r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    var cs = getComputedStyle(el);
    if (cs.visibility === 'hidden') continue;
    if (privacy) {
      if (blurred(el)) continue;
      if (MONEY.test(n.textContent)) {
        var lw = whereOf(el), lk = lw + '|' + n.textContent.trim().slice(0, 20);
        if (!seenLeak[lk] && !el.closest('.cl-limit')) { seenLeak[lk] = 1; leaks.push({ where: lw, text: n.textContent.trim().slice(0, 40) }); }
      }
    }
    var size = parseFloat(cs.fontSize);
    var need = (size >= 24 || (size >= 18.66 && parseInt(cs.fontWeight, 10) >= 700)) ? 3 : 4.5;
    var op = opacityOf(el), bg, fgs = [], worst = Infinity, worstFg = null;
    // Teks gradien: elemen itu sendiri atau leluhur dgn background-clip:text (anak span mewarisi isian telus).
    var clipEl = null;
    for (var ce = el; ce && !clipEl; ce = ce.parentElement) {
      var ccs = getComputedStyle(ce);
      if (ccs.webkitBackgroundClip === 'text' && /gradient/.test(ccs.backgroundImage)) clipEl = ce;
    }
    if (clipEl) {
      (getComputedStyle(clipEl).backgroundImage.match(/rgba?\([^)]+\)/g) || []).forEach(function (s) { var p = parse(s); if (p) fgs.push(p); });
      bg = bgOf(clipEl.parentElement || clipEl);
    } else {
      var f = parse(cs.color); if (!f) continue; fgs.push(f); bg = bgOf(el);
    }
    fgs.forEach(function (f) {
      var c = { r: f.r, g: f.g, b: f.b, a: (f.a == null ? 1 : f.a) * op };
      var q = ratioOf(c, bg); if (q < worst) { worst = q; worstFg = c; }
    });
    if (worst < need) {
      var where = whereOf(el);
      var key = where + '|' + n.textContent.trim().slice(0, 20);
      if (seen[key]) continue; seen[key] = 1;
      out.push({ ratio: +worst.toFixed(2), need: need, size: size, where: where, text: n.textContent.trim().slice(0, 40),
                 fg: 'rgb(' + [worstFg.r, worstFg.g, worstFg.b].map(Math.round) + ')@' + worstFg.a.toFixed(2),
                 bg: 'rgb(' + [bg.r, bg.g, bg.b].map(Math.round) + ')' });
    }
  }
  // ---- Grafik (>= 3:1): [selektor, sifat CSS warna, label]. Hanya objek yg PERLU utk faham carta; teks pelengkap (label/legenda) diaudit di atas. ----
  var GRAPHICS = [
    ['.mix-seg', 'stroke', 'donut slice'], ['.mix-sw', 'backgroundColor', 'donut legend swatch'],
    ['#net-svg .trend-line', 'stroke', 'running-net line'], ['#net-wrap .trend-dot', 'backgroundColor', 'running-net point'],
    ['#cal-wrap .pt-cell.lv1', 'backgroundColor', 'calendar level 1'], ['#cal-wrap .pt-cell.lv2', 'backgroundColor', 'calendar level 2'],
    ['#cal-wrap .pt-cell.lv3', 'backgroundColor', 'calendar level 3'], ['#cal-wrap .pt-cell.lv4', 'backgroundColor', 'calendar level 4'],
    ['#cal-card .pt-legend .pt-cell.lv1', 'backgroundColor', 'calendar legend 1'], ['#cal-card .pt-legend .pt-cell.lv4', 'backgroundColor', 'calendar legend 4'],
    ['.pt-bar', 'backgroundColor', 'patterns bar'], ['#pt-cal-card .pt-grid .pt-cell.lv1', 'backgroundColor', 'patterns calendar level 1'],
    ['#th-meter .th-m-now', 'backgroundColor', 'tax hero meter (backed)'], ['#th-meter .th-m-pot', 'backgroundColor', 'tax hero meter (to find)'],
    ['#filing-pack .tx-fill-now', 'backgroundColor', 'relief meter (claimable)'], ['#filing-pack .tx-fill-pot', 'backgroundColor', 'relief meter (potential)'],
    ['#th-leg .tx-sw', 'backgroundColor', 'tax hero legend swatch'], ['.fp-leg .tx-sw', 'backgroundColor', 'filing pack legend swatch'],
    ['.pf-stack > span', 'backgroundColor', 'asset composition segment'], ['.pf-grp .bar-fill', 'backgroundColor', 'profile bar'], ['.pf-grp .tx-dot', 'backgroundColor', 'profile group dot'],
    ['#zakat-bars .tx-fill-now', 'backgroundColor', 'zakat meter (claimed)'], ['#zakat-bars .tx-fill-pot', 'backgroundColor', 'zakat meter (unclaimed)'],
    ['#income-tax-viz .tx-stack > span', 'backgroundColor', 'income status segment'], ['#income-tax-viz .tx-fill', 'backgroundColor', 'income share bar'], ['#income-tax-viz .tx-dot', 'backgroundColor', 'income status dot']
  ];
  var gfx = [], gseen = {};
  GRAPHICS.forEach(function (g) {
    Array.prototype.forEach.call(document.querySelectorAll(g[0]), function (el) {
      if (el.closest('[hidden],details:not([open]) > :not(summary)')) return;
      var r = el.getBoundingClientRect(); if (r.width < 1 && r.height < 1) return;
      if (privacy && blurred(el)) return;   // dikaburkan sengaja oleh Hide amounts
      var cs = getComputedStyle(el), fg = parse(cs[g[1]]); if (!fg) return;
      var c = { r: fg.r, g: fg.g, b: fg.b, a: fg.a * opacityOf(el) }, bg = bgOf(el.parentElement || el), q = ratioOf(c, bg);   // latar = INDUK (elemen itu sendiri ialah objek yg diuji)
      var key = g[2] + '|' + [c.r, c.g, c.b, c.a].map(function (n) { return Math.round(n * 100); });
      if (q >= 3 || gseen[key]) return; gseen[key] = 1;
      gfx.push({ ratio: +q.toFixed(2), need: 3, where: whereOf(el), what: g[2],
                 fg: 'rgb(' + [c.r, c.g, c.b].map(Math.round) + ')@' + c.a.toFixed(2), bg: 'rgb(' + [bg.r, bg.g, bg.b].map(Math.round) + ')' });
    });
  });
  if (privacy) {   // tooltip (title / data-tooltip) yg masih memuatkan amaun = bocor bila hover
    document.querySelectorAll('[title],[data-tooltip]').forEach(function (el) {
      var t = (el.getAttribute('title') || '') + ' ' + (el.getAttribute('data-tooltip') || '');
      if (el.id !== 'viz-tooltip' && MONEY.test(t)) leaks.push({ where: 'tooltip:' + whereOf(el), text: t.trim().slice(0, 40) });
    });
  }
  return { lang: window.FT_LANG, privacy: privacy, contrast: out, graphics: gfx, leaks: leaks };
})();
