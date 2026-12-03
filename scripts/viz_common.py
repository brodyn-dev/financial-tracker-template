"""Shared CSS/JS/shell for the dashboard pages. Tokens-only colour (dataviz
skill palette, validated light+dark), app-shell layout with a sidebar nav
(incl. a drill-down breadcrumb: Keseluruhan/Tahun/Bulan), and a vanilla-JS
render pipeline so the Transaksi page can filter by year/month client-side
(no backend - this is a local, single-user tool, so shipping the full
dataset to the page and rendering in JS is the simplest honest architecture).
"""
import html
import json
import re

# Palette Round 15 (fix) - sumber TERUS dari happyhues.co/palettes/8 (bukan
# reka/guess hex), ikut rule global "rujuk happyhues dulu, verify hex kat
# site". Cream + teal + coral - calm/trustworthy, bukan dark+orange dev-tool
# yg user tak suka, dan bukan juga rainbow 7-hue yg confuse (lihat
# PROGRESS.md Round 15: 2 kesilapan - custom hue order + tak rujuk happyhues
# - fix sekali gus kat sini). Kategori sekarang FLAT: SATU warna utk semua
# kategori belanja (series-2), SATU utk semua kategori pendapatan (series-1)
# - tiada lagi per-kategori rainbow (carta "Corak ikut Hari" pun dibuang).
# Dark variant: hue sama, lightness/chroma di-re-step (bukan reka hue baru)
# utk surface gelap, contrast di-check (semua >=4.5:1 teks, >=4.8:1 bar).
SERIES_1_LIGHT, SERIES_1_DARK = "#078080", "#2bb3ad"   # teal (happyhues #8 "Highlight") - income
SERIES_2_LIGHT, SERIES_2_DARK = "#c84227", "#e8664f"   # coral (happyhues #8 "Secondary", re-stepped darker utk contrast teks) - expense
DIVERGE_NEG_LIGHT, DIVERGE_NEG_DARK = "#c84227", "#e8664f"  # sama dgn expense - satu "merah/amaran" je, bukan 2

BASE_CSS = """
/* Hallmark · redesign: full (colour+theme pass, Round 15 fix) · scope: app screen · genre: modern-minimal
 * critique: cream+teal+coral sourced direct from happyhues.co/palettes/8 (bukan dark+orange dev-tool
 * lama, bukan jugak rainbow 7-hue - kategori flat, carta harian dibuang, fewer colour decisions
 * floor: 0 FAIL after fix (48 token literals, 56 judged false-positive below, 67 tracked-caps labels)
 * reflex: 24b (spacing scale), 26b (:active states) fixed · built: the project · shape: app screen */
:root {
  color-scheme: light;
  --surface-1:      #fffffe;
  --surface-2:      #eee8e2;
  --page-plane:     #f8f5f2;
  --text-primary:   #232323;
  --text-secondary: #4a4a48;
  --text-muted:     #6e6b64;
  --gridline:       #e4ddd5;
  --baseline:       #d2c9be;
  --border:         rgba(35,35,35,0.10);
  --focus-ring: """ + SERIES_1_LIGHT + """;
  --series-1: """ + SERIES_1_LIGHT + """;
  --series-2: """ + SERIES_2_LIGHT + """;
  --series-neg: """ + DIVERGE_NEG_LIGHT + """;
  --good: #1f7a46;
  --radius-lg: 14px;
  --radius-md: 10px;
  --radius-sm: 6px;
  --shadow-popover: 0 4px 16px rgba(0,0,0,0.25);
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --surface-1:      #242220;
  --surface-2:      #2d2a26;
  --page-plane:     #1c1a17;
  --text-primary:   #f3efe9;
  --text-secondary: #c9c2b8;
  --text-muted:     #93897d;
  --gridline:       #3a352f;
  --baseline:       #4b453d;
  --border:         rgba(255,255,255,0.10);
  --focus-ring: """ + SERIES_1_DARK + """;
  --series-1: """ + SERIES_1_DARK + """;
  --series-2: """ + SERIES_2_DARK + """;
  --series-neg: """ + DIVERGE_NEG_DARK + """;
  --good: #45b473;
}

html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
* { box-sizing: border-box; }
html, body { overflow-x: clip; }
body {
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  background: var(--page-plane); color: var(--text-primary);
  margin: 0; min-height: 100vh;
}
a { color: inherit; }
:focus-visible { outline: 2px solid var(--focus-ring); outline-offset: 2px; }

.app-shell { display: flex; min-height: 100vh; }
.app-sidebar {
  width: 216px; flex-shrink: 0; background: var(--surface-1);
  border-right: 1px solid var(--border); padding: 24px 16px;
  position: sticky; top: 0; height: 100vh;
}
.app-sidebar .brand { font-size: 15px; font-weight: 600; margin-bottom: 2px; }
.app-sidebar .brand-sub { font-size: 11px; color: var(--text-muted); margin-bottom: 24px; }
.app-sidebar nav { display: flex; flex-direction: column; gap: 2px; }
.app-sidebar nav a {
  display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: var(--radius-sm);
  font-size: 13.5px; text-decoration: none; color: var(--text-secondary);
}
.app-sidebar nav a svg { width: 16px; height: 16px; flex-shrink: 0; opacity: 0.75; }
.app-sidebar nav a.active svg { opacity: 1; }
.app-sidebar nav a:hover { background: var(--surface-2); color: var(--text-primary); }
.app-sidebar nav a:active { background: var(--gridline); color: var(--text-primary); }
.app-sidebar nav a.active { background: var(--surface-2); color: var(--text-primary); font-weight: 600; }
.app-sidebar .sidebar-foot { position: absolute; bottom: 20px; left: 16px; right: 16px;
  font-size: 11px; color: var(--text-muted); }

.app-main { flex: 1; min-width: 0; padding: 32px 40px 56px; max-width: 1680px; }
.grid-2 { display: grid; grid-template-columns: 1fr; gap: 28px; align-items: start; }
@media (min-width: 1160px) {
  .grid-2 { grid-template-columns: 1fr 1fr; }
}
h1 { font-size: 21px; margin: 0 0 4px; font-weight: 600; text-wrap: balance; }
h2 { font-size: 15px; margin: 32px 0 12px; color: var(--text-secondary); font-weight: 600; text-wrap: balance; }
.sub { color: var(--text-muted); margin-bottom: 20px; font-size: 13px; }

.filter-bar { display: flex; align-items: center; gap: 12px; margin-bottom: 24px; flex-wrap: wrap; }
.filter-bar select {
  background: var(--surface-1); color: var(--text-primary); border: 1px solid var(--border);
  border-radius: var(--radius-sm); padding: 8px 12px; font-size: 13px; font-family: inherit;
}
.filter-bar button {
  background: var(--surface-1); color: var(--text-secondary); border: 1px solid var(--border);
  border-radius: var(--radius-sm); padding: 8px 12px; font-size: 13px; font-family: inherit; cursor: pointer;
}
.filter-bar button:hover { color: var(--text-primary); background: var(--surface-2); }
.filter-bar button:active { background: var(--gridline); transform: translateY(1px); }
.filter-bar button.step { padding: 8px 12px; font-weight: 600; }
.filter-bar .filter-note { font-size: 12px; color: var(--text-muted); margin-left: auto; }

/* Mod privasi: kaburkan nombor (display sahaja - data tak berubah). Simpan dlm localStorage. */
html.privacy .kpi .value, html.privacy td.amt, html.privacy .amt, html.privacy .bar-amount,
html.privacy .narrative, html.privacy #claim-cap-note, html.privacy #rc-summary, html.privacy #tax-filed-note,
html.privacy #tax-relief-body td:nth-child(2), html.privacy #tax-filed-body td:nth-child(2),
html.privacy .month-col, html.privacy .trend-chart-wrap, html.privacy #cat-trend-stat, html.privacy .pct, html.privacy .delta,
html.privacy .cat-card .amt { filter: blur(7px); user-select: none; }
.chip-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }
.chip {
  background: var(--surface-1); border: 1px solid var(--border); color: var(--text-secondary);
  border-radius: 999px; padding: 8px 16px; font-size: 12.5px; font-family: inherit; cursor: pointer;
}
.chip:hover { background: var(--surface-2); color: var(--text-primary); }
.chip:active { background: var(--gridline); }
.chip.active { background: var(--text-primary); color: var(--surface-1); border-color: var(--text-primary); font-weight: 600; }

.narrative {
  background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-lg);
  padding: 20px 24px; font-size: 14.5px; line-height: 1.7; color: var(--text-secondary); margin-bottom: 24px;
}
.narrative p { margin: 0 0 12px; }
.narrative p:last-child { margin-bottom: 0; }
.narrative b { color: var(--text-primary); font-weight: 600; }
.narrative b.hi-pos { color: var(--series-1); }
.narrative b.hi-neg { color: var(--series-2); }

.avatar {
  width: 34px; height: 34px; border-radius: 50%; background: var(--surface-2); color: var(--text-primary);
  display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 600; flex-shrink: 0;
}
.avatar.sm { width: 26px; height: 26px; font-size: 11px; }

.cat-card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.cat-card {
  background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-md);
  padding: 16px; cursor: pointer; font: inherit; color: var(--text-primary); text-align: left; width: 100%; display: block;
}
.cat-card:hover { background: var(--surface-2); }
.cat-card:active { background: var(--gridline); }
.cat-card.active { border-color: var(--series-2); background: var(--surface-2); color: var(--text-primary); }
.cat-card .head { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
.cat-card .head .cat-name { font-size: 12.5px; font-weight: 600; overflow-wrap: break-word; min-width: 0; }
.cat-card .amt { font-size: 18px; font-weight: 600; font-variant-numeric: proportional-nums; }
.cat-card .pct { font-size: 12px; color: var(--text-muted); margin-top: 4px; }
.cat-card .mini-track { background: var(--gridline); border-radius: 3px; height: 5px; margin-top: 12px; overflow: hidden; color: var(--text-primary); }
.cat-card .mini-fill { height: 100%; background: var(--series-2); border-radius: 3px; }

.kpi-row { display: flex; gap: 16px; margin-bottom: 8px; flex-wrap: wrap; }
.kpi { background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-lg);
  padding: 16px 20px; min-width: 170px; flex: 1; }
.kpi .label { color: var(--text-muted); font-size: 12px; }
.kpi { container-type: inline-size; }
/* Nombor ikut lebar kad (bukan tetap 25px): kad sempit / fon dgn saiz teks besar tak lagi buat nombor terkeluar kotak. */
.kpi .value { font-size: 25px; font-size: clamp(16px, 7cqw, 25px); font-weight: 600; margin-top: 8px;
  font-variant-numeric: proportional-nums; white-space: nowrap; }
.kpi.pos .value { color: var(--series-1); }
.kpi.neg .value { color: var(--series-neg); }
.kpi.good .value { color: var(--good); }

.legend { display: flex; gap: 16px; margin-bottom: 12px; font-size: 12px; color: var(--text-secondary); }
.legend .key { display: inline-flex; align-items: center; gap: 8px; }
.legend .swatch { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }

.bar-row { display: flex; align-items: center; gap: 12px; margin-bottom: 4px; }
.bar-label { width: 220px; font-size: 13px; color: var(--text-secondary); flex-shrink: 0;
  white-space: normal; overflow-wrap: anywhere; line-height: 1.25; }
.bar-track { flex: 1; background: var(--gridline); border-radius: 4px; height: 20px; position: relative; }
.bar-fill { position: absolute; left: 0; top: 2px; bottom: 2px; border-radius: 4px;
  background: var(--series-1); cursor: pointer; }
.bar-fill.neg { background: var(--series-neg); }
.bar-fill:hover, .bar-fill:focus-visible { filter: brightness(1.12); }
.bar-amount { width: 112px; text-align: right; font-size: 13px; color: var(--text-secondary);
  flex-shrink: 0; font-variant-numeric: proportional-nums; }

.month-chart { display: flex; align-items: flex-end; gap: 4px; height: 180px;
  padding: 0 4px; border-bottom: 1px solid var(--baseline); position: relative; margin-bottom: 36px; }
.month-chart .gridline { position: absolute; left: 0; right: 0; border-top: 1px solid var(--gridline); }
.month-col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end;
  height: 100%; min-width: 0; cursor: pointer; }
.month-bars { display: flex; align-items: flex-end; gap: 2px; width: 100%; justify-content: center; height: 100%; }
.month-bars .mbar { width: 40%; max-width: 14px; border-radius: 3px 3px 0 0; cursor: pointer;
  opacity: 1; }
.month-bars .mbar.income { background: var(--series-1); }
.month-bars .mbar.expense { background: var(--series-2); }
.month-bars .mbar.dim { opacity: 0.28; }
.month-bars .mbar:hover, .month-bars .mbar:focus-visible, .month-bars .mbar:active { filter: brightness(1.15); }
.month-label { font-size: 10px; color: var(--text-muted); margin-top: 8px; white-space: nowrap;
  transform: rotate(-55deg); transform-origin: top right; height: 28px; }
.fund-row > span:last-child { white-space: nowrap; flex-shrink: 0; font-variant-numeric: tabular-nums; text-align: right; }
.month-label.selected { color: var(--text-primary); font-weight: 600; }
.chart-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; padding-bottom: 4px; }

.inline-select {
  background: var(--surface-1); color: var(--text-primary); border: 1px solid var(--border);
  border-radius: var(--radius-sm); padding: 8px 12px; font-size: 13px; font-family: inherit;
  max-width: 280px; display: block;
}
.trend-chart-wrap svg { width: 100%; height: 200px; overflow: visible; display: block; margin-top: 10px; }
.trend-line { fill: none; stroke-width: 2; }
.trend-month-label { font-size: 9.5px; fill: var(--text-muted); }

.cat-card .delta { font-size: 11px; margin-top: 4px; }
.cat-card .delta.up { color: var(--series-2); }
.cat-card .delta.down { color: var(--good); }
.cat-card.income .mini-fill { background: var(--series-1); }
.cat-card.income.active { border-color: var(--series-1); }
.cat-card.income .delta.up { color: var(--good); }
.cat-card.income .delta.down { color: var(--series-neg); }

table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
th, td { text-align: left; padding: 8px 12px; border-bottom: 1px solid var(--gridline); }
th { color: var(--text-muted); font-weight: 500; font-size: 12px; }
th[data-sort-key] { cursor: pointer; user-select: none; white-space: nowrap; }
th[data-sort-key]:hover { color: var(--text-primary); }
th[data-sort-key] .sort-arrow { font-size: 10px; margin-left: 2px; }
td.amt { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
/* Tarikh & nombor jangan dipecah ke baris baru ("2025-" / "11-05") - jadual skrol ke sisi pada skrin sempit. */
td:first-child { white-space: nowrap; }
.table-wrap td:nth-child(2) { min-width: 180px; }
tr.self-transfer { opacity: 0.45; }
tr.preauth { opacity: 0.55; }
.note { font-size: 12px; color: var(--text-muted); margin-top: 8px; }
.warn { color: var(--series-neg); }
.table-wrap { max-height: 560px; overflow-y: auto; border: 1px solid var(--border); border-radius: var(--radius-md); }
.table-wrap table { margin-top: 0; }
.table-wrap thead th { position: sticky; top: 0; background: var(--surface-1); }
.search-row { margin-bottom: 12px; }
.search-row input {
  width: 100%; max-width: 320px; background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 8px 12px;
  font-size: 13px; font-family: inherit;
}

.acct { background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-md);
  padding: 12px 16px; margin-bottom: 8px; color: var(--text-primary); }
.acct-main { display: flex; justify-content: space-between; font-size: 14px; gap: 12px; }
.acct-date { color: var(--text-muted); font-size: 11px; margin-top: 2px; }
.fund-row { display: flex; justify-content: space-between; gap: 12px; align-items: baseline; font-size: 12px; color: var(--text-secondary);
  padding: 4px 0 4px 12px; border-top: 1px solid var(--gridline); margin-top: 8px; }

#viz-tooltip {
  position: fixed; display: none; pointer-events: none; z-index: 50;
  background: var(--text-primary); color: var(--surface-1);
  font-size: 12px; padding: 8px 12px; border-radius: 6px; max-width: 280px;
  box-shadow: var(--shadow-popover);
}

@media (prefers-reduced-motion: no-preference) {
  .bar-fill, .mbar { transition: filter 120ms ease, opacity 150ms ease; }
  .filter-bar button { transition: background 120ms ease, transform 80ms ease; }
}

/* Round 16 (i18n) - language toggle, always top of page regardless of
   viewport (sidebar becomes a top bar under 60rem, so this sits above it). */
.lang-bar { display: flex; justify-content: flex-end; gap: 8px; flex-wrap: wrap; padding: 10px 20px 0; }
.lang-toggle { display: inline-flex; border: 1px solid var(--border); border-radius: var(--radius-sm); overflow: hidden; }
.lang-btn {
  font: inherit; font-size: 12px; font-weight: 600; letter-spacing: 0.02em;
  padding: 5px 12px; border: none; background: var(--surface-1); color: var(--text-secondary); cursor: pointer;
}
.lang-btn + .lang-btn { border-left: 1px solid var(--border); }
.lang-btn.active { background: var(--series-1); color: var(--surface-1); }
.lang-btn:focus-visible { outline: 2px solid var(--focus-ring); outline-offset: 2px; }

/* Sidebar collapses to a top bar under ~960px - a tool used mostly at a
   desk, but this keeps it usable on a narrow window. Dropping "position:
   sticky" here (rather than offsetting it) is deliberate: it removes the
   only place a second sticky top:0 element (.table-wrap thead) could ever
   sit underneath it, instead of papering over the overlap with a z-index. */
@media (max-width: 60rem) {
  .app-shell { flex-direction: column; }
  .app-sidebar {
    position: static; width: auto; height: auto; display: flex; align-items: center;
    flex-wrap: wrap; gap: 4px 16px; padding: 16px; border-right: none; border-bottom: 1px solid var(--border);
  }
  .app-sidebar .brand-sub { display: none; }
  .app-sidebar nav { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; width: 100%; }
  .app-sidebar nav a { min-width: 0; }
  .app-sidebar .sidebar-foot { position: static; width: 100%; margin-top: 8px; }
  .app-main { padding: 20px 16px 40px; max-width: none; }
  .bar-label { width: 140px; }
  /* Skrin sempit: label bulan tegak (bukan senget) - hanya setiap N-bulan dipapar, carta skrol ke sisi. */
  .month-col { position: relative; }
  .month-label { position: absolute; top: 100%; left: 50%; transform: translateX(-50%); height: auto;
    margin-top: 8px; }
}
"""

TOOLTIP_JS = """
<div id="viz-tooltip"></div>
<script>
(function () {
  var tip = document.getElementById('viz-tooltip');
  function show(el) {
    tip.textContent = el.getAttribute('data-tooltip') || '';
    tip.style.display = 'block';
  }
  function hide() { tip.style.display = 'none'; }
  function move(e) {
    var x = e.clientX, y = e.clientY;
    tip.style.left = Math.min(x + 14, window.innerWidth - 290) + 'px';
    tip.style.top = Math.max(y - 10, 8) + 'px';
  }
  function wire(root) {
    (root || document).querySelectorAll('[data-tooltip]').forEach(function (el) {
      if (el.dataset.ttWired) return;
      el.dataset.ttWired = '1';
      el.setAttribute('tabindex', '0');
      el.addEventListener('pointerenter', function () { show(el); });
      el.addEventListener('pointermove', move);
      el.addEventListener('pointerleave', hide);
      el.addEventListener('focus', function (e) { show(el); move(e); });
      el.addEventListener('blur', hide);
    });
  }
  window.wireTooltips = wire;
  wire();
})();
</script>
"""

# Round 16 (i18n) - EN default / MS toggle, client-side only (no backend to
# round-trip to - rule applies here too, see module docstring). Split in two:
# HEAD runs first so window.FT_LANG/ftT/ftCatLabel/ftFmt exist BEFORE
# DASHBOARD_JS's own first renderAll() call (no flash of the wrong language
# for JS-rendered content); BODY runs last, after everything is in the DOM,
# to localise the server-rendered data-i18n elements and wire the buttons.
# Category LABELS are translated (app-assigned taxonomy, not raw statement
# text) - the underlying category STRING used as state/filter key never
# changes language, only what's displayed (see ftCatLabel). Transaction
# `description` is never touched by any of this - that's the user's raw data.
LANG_JS_HEAD = """
<script>
(function () {
  window.FT_LANG = localStorage.getItem('fintrack_lang') || 'en';
  // Tema: default Light (bukan ikut OS). Pilihan user disimpan; dark hanya bila dipilih.
  document.documentElement.setAttribute('data-theme', localStorage.getItem('fintrack_theme') === 'dark' ? 'dark' : 'light');

  window.FT_CATEGORY_EN = {
    "Makanan & Minuman": "Food & Drinks",
    "Minyak/Petrol": "Fuel/Petrol",
    "Tol": "Toll",
    "Pengangkutan Lain": "Other Transport",
    "Bil Elektrik": "Electricity Bill",
    "Bil Air": "Water Bill",
    "Bil & Utiliti Lain": "Other Bills & Utilities",
    "Barangan Runcit": "Groceries",
    "Beli-belah": "Shopping",
    "Hiburan": "Entertainment",
    "Langganan & Perisian": "Subscriptions & Software",
    "Insurans Motor": "Motor Insurance",
    "Insurans Lain": "Other Insurance",
    "Insurans Hayat/Takaful": "Life Insurance/Takaful",
    "Insurans Perubatan/Pendidikan": "Medical/Education Insurance",
    "Kesihatan": "Health",
    "Penjagaan Diri": "Personal Care",
    "Simpanan & Pelaburan": "Savings & Investments",
    "Sewa/Perumahan": "Rent/Housing",
    "Zakat": "Zakat",
    "Derma": "Donations",
    "SSPN": "SSPN",
    "Sukan & Larian": "Sports & Races",
    "Nafkah Isteri": "Spousal Allowance",
    "ATM/Tunai": "ATM/Cash",
    "Gaji": "Salary",
    "Claim": "Claims",
    "Bonus": "Bonus",
    "Pendapatan Lain": "Other Income",
    "Hadiah": "Gift",
    "Dividen & Bonus Pelaburan": "Dividends & Investment Bonus",
    "Yuran Perniagaan/Kerajaan": "Business/Government Fees",
    "Pembaikan & Renovation Rumah": "Home Repairs & Renovation",
    "Pinjaman & Ansuran": "Loans & Installments",
    "Kos Faedah/Profit Pinjaman": "Loan Interest/Profit Charges",
    "Pindahan Akaun Sendiri": "Own Account Transfer",
    "Lain-lain": "Other"
  };
  window.ftCatLabel = function (cat) {
    return (window.FT_LANG === 'en' && window.FT_CATEGORY_EN[cat]) ? window.FT_CATEGORY_EN[cat] : cat;
  };

  window.FT_I18N = {
    en: {
      noData: "No data for this period.", noPriorMonth: "No prior month data",
      pctOfExpense: "% of expenses this period", pctOfIncome: "% of income this period",
      up: "up", down: "down", fromLastMonth: "from last month",
      currentMonth: "Current Month", currentYear: "Current Year", allCategoriesOpt: "All Categories (Income vs Expense)",
      income: "Income", expense: "Expense", filtering: "Filtering", category: "category",
      allYears: "(all years)", unidentified: "Unidentified", allTime: "all time",
      avgPerMonth: "Averaging {0}/month across {1} months tracked \\u00b7 peak {2} ({3})",
      avgPerDay: "Averaging {0}/day across {1} days this month \\u00b7 peak {2} ({3})",
      tfIncome: "Total income (BE)", tfChargeable: "Chargeable income", tfTaxBefore: "Tax before rebates",
      tfRebate: "Zakat rebate", tfPayable: "Tax payable", tfEcIncome: "Employment income (EC)",
      tfEcEpf: "EPF (employee, EC)", tfEcSocso: "SOCSO (employee, EC)", tfEcZakat: "Zakat via salary (EC)", tfEcPcb: "PCB withheld (EC)",
      tfNoFiled: "No filed return (Form BE) on record for this year.",
      tfEcOnly: "No Form BE on record for this year - employer statement (EC) shown below.",
      tfFromBe: "From your filed Form BE. Relief total RM{0}, checked against the form: {1}.",
      tfChecked: "matches", tfUnchecked: "NOT verified",
      ccAll: "Pick a single year to see the travel-claim exemption meter.",
      ccNote: "Claims received in {0}: {1} of the {2} exemption cap ({3}%). Remaining: {4}.",
      ccOver: "Over the cap by {0}. The excess is taxable unless you keep records of actual official-duty spending (keep 7 years).",
      ccNear: "Close to the cap - the next claim may push it over.",
      savingsRate: "Savings Rate", rcMissing: "Missing receipt ({0})", rcAll: "All ({0})",
      rcSummary: "{0} of {1} relief-related expenses have a receipt. Missing: {2}.",
      rcNone: "Nothing to show here.", rcHave: "Have receipt", rcAuto: "from receipt",
      privacyOn: "Show amounts", privacyOff: "Hide amounts",
      rcSynced: "Synced: ticks are saved on your server and shared across your devices.",
      rcLocalOnly: "Saved in this browser only (server file not reachable).",
      rcSyncFail: "Could not reach the server - this tick is saved in this browser only.", rcLoading: "Loading ticks...", rcOpen: "Open receipt", rcAllRelief: "All relief types",
      preauthLbl: "Hold/release (nets to zero)",
      srNone: "Spending was higher than income, so nothing was saved (shown as 0%).",
      upSending: "Sending...", upDone: "Uploaded", upFail: "Failed", upBadType: "File type not allowed (pdf, jpg, png, csv, xlsx, heic, webp only)",
      upTooBig: "Too big (max 25 MB)", upNoServer: "Upload only works through the dashboard server (http://127.0.0.1:8788 or your private link), not when the page is opened as a file.",
      covNote: "Bank statements only cover Nov 2025 onwards. Expenses before that are incomplete (receipts and tax documents only), so Net and Savings Rate for this period are overstated.",
      zkNoBe: "No BE on record",
      itTaxable: "Taxable", itExempt: "Exempt", itMixed: "Mixed", itReview: "Check", itNone: "No income this year",
      ccScope: "Counts mileage/petrol/toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only, not tax advice."
    },
    ms: {
      noData: "Tiada data untuk tempoh ni.", noPriorMonth: "Tiada bulan lepas",
      pctOfExpense: "% drpd belanja tempoh ni", pctOfIncome: "% drpd pendapatan tempoh ni",
      up: "naik", down: "turun", fromLastMonth: "drpd bulan lepas",
      currentMonth: "Bulan Semasa", currentYear: "Tahun Semasa", allCategoriesOpt: "Semua Kategori (Masuk vs Belanja)",
      income: "Masuk", expense: "Belanja", filtering: "Menapis", category: "kategori",
      allYears: "(semua tahun)", unidentified: "Tak Dikenal Pasti", allTime: "kesemua tempoh",
      avgPerMonth: "Purata {0}/bulan sepanjang {1} bulan direkod \\u00b7 tertinggi {2} ({3})",
      avgPerDay: "Purata {0}/hari sepanjang {1} hari bulan ni \\u00b7 tertinggi {2} ({3})",
      tfIncome: "Jumlah pendapatan (BE)", tfChargeable: "Pendapatan bercukai", tfTaxBefore: "Cukai sebelum rebat",
      tfRebate: "Rebat zakat", tfPayable: "Cukai kena dibayar", tfEcIncome: "Pendapatan penggajian (EC)",
      tfEcEpf: "KWSP (pekerja, EC)", tfEcSocso: "PERKESO (pekerja, EC)", tfEcZakat: "Zakat potongan gaji (EC)", tfEcPcb: "PCB dipotong (EC)",
      tfNoFiled: "Tiada rekod borang BE yang difile untuk tahun ni.",
      tfEcOnly: "Tiada Borang BE untuk tahun ni - penyata gaji majikan (EC) dipaparkan di bawah.",
      tfFromBe: "Daripada Borang BE yang awak file. Jumlah pelepasan RM{0}, semakan dengan borang: {1}.",
      tfChecked: "padan", tfUnchecked: "TAK disahkan",
      ccAll: "Pilih satu tahun untuk lihat meter pengecualian claim perjalanan.",
      ccNote: "Claim diterima dalam {0}: {1} daripada had pengecualian {2} ({3}%). Baki: {4}.",
      ccOver: "Melebihi had sebanyak {0}. Lebihan kena cukai kecuali awak simpan rekod perbelanjaan sebenar tugas rasmi (simpan 7 tahun).",
      ccNear: "Hampir had - claim seterusnya mungkin melepasi.",
      savingsRate: "Kadar Simpanan", rcMissing: "Belum ada resit ({0})", rcAll: "Semua ({0})",
      rcSummary: "{0} daripada {1} belanja berkaitan pelepasan ada resit. Belum ada: {2}.",
      rcNone: "Tiada apa nak dipaparkan di sini.", rcHave: "Ada resit", rcAuto: "dari resit",
      privacyOn: "Tunjuk nombor", privacyOff: "Sorok nombor",
      rcSynced: "Disegerak: tanda disimpan di server awak dan dikongsi merentas peranti.",
      rcLocalOnly: "Disimpan dalam browser ni sahaja (fail server tak dapat dicapai).",
      rcSyncFail: "Server tak dapat dicapai - tanda ni disimpan dalam browser ni sahaja.", rcLoading: "Memuatkan tanda...", rcOpen: "Buka resit", rcAllRelief: "Semua jenis pelepasan",
      preauthLbl: "Tahanan/lepas (bersih sifar)",
      srNone: "Belanja lebih daripada pendapatan, jadi tiada simpanan (dipaparkan 0%).",
      upSending: "Menghantar...", upDone: "Berjaya dimuat naik", upFail: "Gagal", upBadType: "Jenis fail tak dibenarkan (pdf, jpg, png, csv, xlsx, heic, webp sahaja)",
      upTooBig: "Terlalu besar (maks 25 MB)", upNoServer: "Muat naik hanya berfungsi melalui pelayan dashboard (http://127.0.0.1:8788 atau pautan peribadi), bukan bila halaman dibuka sebagai fail.",
      covNote: "Penyata bank hanya meliputi Nov 2025 ke atas. Belanja sebelum itu tak lengkap (resit dan dokumen cukai sahaja), jadi Net dan Kadar Simpanan tempoh ini terlebih.",
      zkNoBe: "Tiada BE dalam rekod",
      itTaxable: "Kena cukai", itExempt: "Dikecualikan", itMixed: "Campur", itReview: "Semak", itNone: "Tiada pendapatan tahun ni",
      ccScope: "Kira mileage/petrol/tol sahaja. Elaun makan (ikut kadar bertulis majikan) dan parkir dikecualikan berasingan, jadi tak dikira. Panduan sahaja, bukan nasihat cukai."
    }
  };
  window.ftT = function (key) {
    var d = window.FT_I18N[window.FT_LANG] || window.FT_I18N.en;
    return d[key] !== undefined ? d[key] : (window.FT_I18N.en[key] || key);
  };
  window.ftFmt = function (key, args) {
    var s = window.ftT(key);
    args.forEach(function (a, i) { s = s.replace('{' + i + '}', a); });
    return s;
  };

  window.ftApplyStaticI18n = function () {
    var lang = window.FT_LANG;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var val = lang === 'ms' ? el.dataset.ms : el.dataset.en;
      if (val === undefined) return;
      var target = el.dataset.i18nTarget;
      if (target === 'placeholder') el.placeholder = val;
      else if (target === 'ariaLabel') el.setAttribute('aria-label', val);
      else if (target === 'content') el.setAttribute('content', val);
      else if (el.dataset.i18nHtml) el.innerHTML = val;
      else el.textContent = val;
      if (el.hasAttribute('title')) el.title = val;
    });
    document.querySelectorAll('[data-tooltip-en]').forEach(function (el) {
      el.setAttribute('data-tooltip', lang === 'ms' ? el.dataset.tooltipMs : el.dataset.tooltipEn);
    });
  };

  window.ftSetLang = function (lang) {
    window.FT_LANG = lang;
    localStorage.setItem('fintrack_lang', lang);
    document.documentElement.lang = lang;
    document.querySelectorAll('.lang-btn[data-lang]').forEach(function (b) {
      b.classList.toggle('active', b.dataset.lang === lang);
    });
    window.ftApplyStaticI18n();
    if (typeof window.ftOnLangChange === 'function') window.ftOnLangChange();
  };

  document.documentElement.lang = window.FT_LANG;
})();
</script>
"""

LANG_JS_BODY = """
<script>
(function () {
  window.ftApplyStaticI18n();
  document.querySelectorAll('.lang-btn[data-lang]').forEach(function (b) {
    b.classList.toggle('active', b.dataset.lang === window.FT_LANG);
    b.addEventListener('click', function () { window.ftSetLang(this.dataset.lang); });
  });
  function syncTheme() {
    var t = document.documentElement.getAttribute('data-theme');
    document.querySelectorAll('.theme-btn').forEach(function (b) {
      b.classList.toggle('active', b.dataset.themeChoice === t);
    });
  }
  document.querySelectorAll('.theme-btn').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = this.dataset.themeChoice;
      localStorage.setItem('fintrack_theme', t);
      document.documentElement.setAttribute('data-theme', t);
      syncTheme();
    });
  });
  syncTheme();
  var pb = document.getElementById('privacy-btn');
  if (pb) {
    function syncPrivacy() {
      var on = document.documentElement.classList.contains('privacy');
      pb.classList.toggle('active', on); pb.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    pb.addEventListener('click', function () {
      var on = document.documentElement.classList.toggle('privacy');
      try { localStorage.setItem('ftPrivacy', on ? '1' : '0'); } catch (e) {}
      syncPrivacy();
    });
    syncPrivacy();
  }
})();
</script>
"""


def esc(s):
    return html.escape(str(s), quote=True)


_ACCT_SUFFIX_RE = re.compile(r"\(\.\.\.(\w+)\)")


def mask_acct(label):
    """Paparan je: '(...1234)' -> '(..1234)' tiada 3-titik berturut-turut
    (bukan prosa dipotong - ni notasi digit akaun disembunyikan, macam
    '.... 1234' kad bank). bank_source mentah (dipakai utk nama fail/dedup)
    TAK disentuh - hanya label yang dipaparkan kat UI."""
    return _ACCT_SUFFIX_RE.sub(lambda m: f"(..{m.group(1)})", label)


def to_json(data):
    return json.dumps(data, ensure_ascii=False)


_KEEP_UPPER = {"asb", "asnb", "kwsp", "epf", "ptptn", "sspn", "gst", "sst", "rm", "tng", "cimb", "bsn"}


def smart_title(s):
    """ASNB/KWSP fund names datang ALL CAPS terus dari statement asal (itu
    memang cara institusi print nama dana). Sentence-case je untuk paparan
    (lagi senang baca, bukan baca macam label SHOUTING) - kekalkan akronim
    pendek (ASNB, KWSP...) dan kod kelas tunggal huruf ("Class B") uppercase."""
    def fix(m):
        w = m.group(0)
        if len(w) == 1 or w.lower() in _KEEP_UPPER:
            return w.upper()
        return w[:1].upper() + w[1:].lower()
    return re.sub(r"[A-Za-z]+", fix, s)


_NAV_ICONS = {
    "overview": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><line x1="9" y1="8" x2="15" y2="8"/>'
           '<line x1="9" y1="12" x2="15" y2="12"/></svg>',
    "yearly": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<line x1="5" y1="20" x2="5" y2="12"/><line x1="12" y1="20" x2="12" y2="6"/>'
              '<line x1="19" y1="20" x2="19" y2="10"/><line x1="3" y1="20" x2="21" y2="20"/></svg>',
    "monthly": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               '<rect x="3" y="4" width="18" height="17" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/>'
               '<line x1="8" y1="2" x2="8" y2="6"/><line x1="16" y1="2" x2="16" y2="6"/></svg>',
    "profile": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
               '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18"/>'
               '<circle cx="16" cy="14" r="1"/></svg>',
    "upload": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v4h16v-4"/></svg>',
    "tax": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/>'
           '<line x1="9" y1="13" x2="16" y2="13"/><line x1="9" y1="17" x2="14" y2="17"/></svg>',
}


def app_shell(active, title, subtitle, body_html, extra_head=""):
    """title/subtitle: (english, malay) tuples - EN is baked as the literal
    default content (default language = EN, zero FOUC for first-time
    visitors), MS lives in data-ms for the toggle. See LANG_JS_HEAD/BODY."""
    title_en, title_ms = title
    sub_en, sub_ms = subtitle

    def link(href, label, key):
        cls = "active" if key == active else ""
        label_en, label_ms = label
        return (f'<a class="{cls}" href="{href}">{_NAV_ICONS[key]}'
                f'<span data-i18n data-en="{esc(label_en)}" data-ms="{esc(label_ms)}">{esc(label_en)}</span></a>')

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" data-i18n data-i18n-target="content"
      data-en="Local-only personal finance dashboard - transactions, categories and net worth."
      data-ms="Dashboard kewangan peribadi local-only - transaksi, kategori dan net worth."
      content="Local-only personal finance dashboard - transactions, categories and net worth.">
<meta name="robots" content="noindex, nofollow">
<title data-i18n data-en="{esc(title_en)} - Financial Tracker" data-ms="{esc(title_ms)} - Financial Tracker">{esc(title_en)} - Financial Tracker</title>
<style>{BASE_CSS}</style>
{LANG_JS_HEAD}
<script>try{{if(localStorage.getItem('ftPrivacy')==='1')document.documentElement.classList.add('privacy')}}catch(e){{}}</script>
{extra_head}
</head>
<body>
<div class="lang-bar">
  <div class="lang-toggle" role="group" aria-label="Theme">
    <button type="button" class="lang-btn theme-btn" data-theme-choice="light" data-i18n data-en="Light" data-ms="Cerah">Light</button>
    <button type="button" class="lang-btn theme-btn" data-theme-choice="dark" data-i18n data-en="Dark" data-ms="Gelap">Dark</button>
  </div>
  <div class="lang-toggle" role="group" aria-label="Privacy">
    <button type="button" class="lang-btn" id="privacy-btn" aria-pressed="false" data-i18n data-en="Hide amounts" data-ms="Sorok nombor">Hide amounts</button>
  </div>
  <div class="lang-toggle" role="group" aria-label="Language">
    <button type="button" class="lang-btn" data-lang="en">EN</button>
    <button type="button" class="lang-btn" data-lang="ms">BM</button>
  </div>
</div>
<div class="app-shell">
  <aside class="app-sidebar">
    <div class="brand">Financial Tracker</div>
    <div class="brand-sub" data-i18n data-en="Personal finance dashboard" data-ms="Dashboard kewangan peribadi">Personal finance dashboard</div>
    <nav>
      {link("index.html", ("Overview", "Ringkasan"), "overview")}
      {link("yearly.html", ("Yearly Expenses", "Perbelanjaan Tahunan"), "yearly")}
      {link("monthly.html", ("Monthly Expenses", "Perbelanjaan Bulanan"), "monthly")}
      {link("profile.html", ("Net Worth Profile", "Profil Net Worth"), "profile")}
      {link("tax.html", ("Tax", "Cukai"), "tax")}
      {link("upload.html", ("Upload documents", "Muat naik dokumen"), "upload")}
    </nav>
    <div class="sidebar-foot" data-i18n data-en="Your data stays local - nothing is ever sent anywhere." data-ms="Data kekal local - tiada dihantar ke mana-mana.">Your data stays local - nothing is ever sent anywhere.</div>
  </aside>
  <main class="app-main">
    <h1 data-i18n data-en="{esc(title_en)}" data-ms="{esc(title_ms)}">{esc(title_en)}</h1>
    <div class="sub" data-i18n data-en="{esc(sub_en)}" data-ms="{esc(sub_ms)}">{esc(sub_en)}</div>
    {body_html}
  </main>
</div>
{TOOLTIP_JS}
{LANG_JS_BODY}
{ALIGN_JS}
</body>
</html>
"""


ALIGN_JS = """<script>
// Lajur nombor (td.amt): tengahkan header DAN isi supaya selari (dulu header kiri, nombor kanan - senget).
(function () {
  function fix(t) {
    var head = t.tHead && t.tHead.rows[0]; var body = t.tBodies[0];
    if (!head || !body) return;
    var idx = {}, r, c, i;
    for (r = 0; r < body.rows.length; r++) {
      if (body.rows[r].cells.length !== head.cells.length) continue;
      for (c = 0; c < body.rows[r].cells.length; c++) if (body.rows[r].cells[c].classList.contains('amt')) idx[c] = true;
    }
    Object.keys(idx).forEach(function (k) {
      i = +k; head.cells[i].style.textAlign = 'center';
      for (r = 0; r < body.rows.length; r++) {
        if (body.rows[r].cells.length === head.cells.length) body.rows[r].cells[i].style.textAlign = 'center';
      }
    });
  }
  function run() {
    var ts = document.querySelectorAll('table');
    for (var n = 0; n < ts.length; n++) {
      fix(ts[n]);
      if (!ts[n].getAttribute('data-ctr') && window.MutationObserver) {
        ts[n].setAttribute('data-ctr', '1');
        (function (t) { new MutationObserver(function () { fix(t); }).observe(t, { childList: true, subtree: true }); })(ts[n]);
      }
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();
</script>
"""

DASHBOARD_JS = """(function () {
  var DATA = window.APP_DATA;
  // transactions ship as positional arrays (smaller JSON - no repeated key
  // names across ~2000+ rows); expand to objects once, up front.
  DATA.transactions = DATA.transactions.map(function (t) {
    return { date: t[0], category: t[1], money_in: t[2], money_out: t[3], description: t[4], is_self_transfer: t[5] };
  });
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
  function fmtRM(v) {
    // NBSP antara "RM" dan angka - elak ia terbelah 2 baris kat kad sempit (mobile).
    return 'RM ' + Math.abs(v).toLocaleString('en-MY', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  }
  var KEEP_UPPER = ['tng', 'cimb', 'bsn', 'asnb', 'asb', 'kwsp', 'epf', 'ptptn', 'sspn', 'tnb', 'fpx', 'gst', 'sst', 'rm'];
  function smartTitle(s) {
    // Nama merchant dari bank raw ALL CAPS - sentence-case utk senang baca
    // (bukan ubah data asal, display je - jadual "Semua Transaksi" kekal verbatim).
    return s.replace(/[A-Za-z]+/g, function (w) {
      if (w.length === 1 || KEEP_UPPER.indexOf(w.toLowerCase()) !== -1) return w.toUpperCase();
      return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
    });
  }

  var state = { category: null };
  // Sort klik-header utk jadual ("all"/"lain" - rujuk data-table kat
  // <table>). Tiada entri utk nama tabung tu = guna default order sedia
  // ada (reverse-by-date utk "all", as-given utk "lain") - klik SATU kali
  // je utk aktifkan sort explicit, klik sama column toggle asc/desc.
  var tableSort = {};
  var maxDate = DATA.transactions.reduce(function (m, t) { return t.date > m ? t.date : m; }, '0000-00-00');
  var LATEST_Y = maxDate.slice(0, 4), LATEST_M = maxDate.slice(5, 7);
  var ALL_YEARS = Array.from(new Set(DATA.transactions.map(function (t) { return yearOf(t.date); }))).sort();
  var MIN_Y = ALL_YEARS.length ? parseInt(ALL_YEARS[0], 10) : parseInt(LATEST_Y, 10);
  var MAX_Y = ALL_YEARS.length ? parseInt(ALL_YEARS[ALL_YEARS.length - 1], 10) : parseInt(LATEST_Y, 10);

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
      Object.keys(monthNames()).forEach(function (m) {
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
    // Expenses (f-month tiada) -> chip "Tahun Semasa" (m: 'all').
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

  function currentFilter() {
    // Overview tiada filter-bar langsung (sentiasa keseluruhan). Monthly
    // Expenses ada f-year+f-month. Yearly Expenses ada f-year je (m
    // kekal 'all' - matchesFilter() so cuma check tahun, bukan bulan).
    var yearSel = document.getElementById('f-year');
    if (!yearSel) return { y: 'all', m: 'all' };
    var monthSel = document.getElementById('f-month');
    return { y: yearSel.value, m: monthSel ? monthSel.value : 'all' };
  }

  function matchesFilter(t, f) {
    if (f.y !== 'all' && yearOf(t.date) !== f.y) return false;
    if (f.m !== 'all' && t.date.slice(5, 7) !== f.m) return false;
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
    var wrap = container.parentNode.classList.contains('chart-scroll') ? container.parentNode : null;
    if (!narrow || n <= 12) { container.style.minWidth = ''; return; }
    if (!wrap) {
      wrap = document.createElement('div'); wrap.className = 'chart-scroll';
      container.parentNode.insertBefore(wrap, container); wrap.appendChild(container);
    }
    container.style.minWidth = (n * 30 + 28) + 'px';
    wrap.scrollLeft = wrap.scrollWidth;
  }

  function renderKPIs(rows) {
    var income = 0, expense = 0;
    rows.forEach(function (r) { income += incOf(r); expense += expOf(r); });
    document.getElementById('kpi-income').textContent = fmtRM(income);
    document.getElementById('kpi-expense').textContent = fmtRM(expense);
    var net = income - expense;
    var netEl = document.getElementById('kpi-net');
    // fmtRM guna Math.abs - tanpa tanda, net negatif nampak macam untung. Letak "-" + warna merah.
    netEl.textContent = (net < -0.005 ? '-' : '') + fmtRM(net);
    var card = netEl.closest('.kpi');
    if (card) { card.classList.toggle('neg', net < -0.005); card.classList.toggle('good', net >= -0.005); }
    // Kadar simpanan = net / income, minimum 0%: negatif = belanja > pendapatan = tiada simpanan (papar 0%).
    // "-" hanya bila tiada pendapatan DAN net tak negatif (tiada apa nak dikira).
    var srEl = document.getElementById('kpi-savings');
    if (srEl) {
      var sr = income > 0.005 ? Math.max(0, Math.round(net / income * 100)) : (net < -0.005 ? 0 : null);
      srEl.textContent = sr === null ? '-' : sr + '%';
      srEl.title = (sr === 0 && net < -0.005) ? window.ftT('srNone') : '';
      var srCard = srEl.closest('.kpi');
      if (srCard) { srCard.classList.toggle('neg', net < -0.005); srCard.classList.toggle('good', net >= -0.005); }
      // Liputan data: penyata bank penuh bermula Nov 2025. Tempoh sebelum itu belanja tak lengkap -> Net/Kadar Simpanan terlebih.
      var incomplete = rows.some(function (r) { return r.date < '2025-11'; });
      var covEl = document.getElementById('kpi-coverage');
      if (!covEl && srCard && srCard.parentElement) {
        covEl = document.createElement('div'); covEl.id = 'kpi-coverage'; covEl.className = 'note';
        covEl.style.margin = '6px 0 0';
        srCard.parentElement.insertAdjacentElement('afterend', covEl);
      }
      if (covEl) { covEl.textContent = incomplete ? window.ftT('covNote') : ''; covEl.style.display = incomplete ? '' : 'none'; }
    }
  }

  function renderMonthChart(f) {
    var byIncome = {}, byExpense = {};
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer) return;
      var mk = t.date.slice(0, 7);
      byIncome[mk] = (byIncome[mk] || 0) + incOf(t);
      byExpense[mk] = (byExpense[mk] || 0) + expOf(t);
    });
    var months = Object.keys(Object.assign({}, byIncome, byExpense)).sort();
    var maxV = 1;
    months.forEach(function (m) { maxV = Math.max(maxV, byIncome[m] || 0, byExpense[m] || 0); });
    var container = document.getElementById('month-chart');
    container.innerHTML = '';
    [25, 50, 75, 100].forEach(function (p) {
      var g = document.createElement('div'); g.className = 'gridline'; g.style.bottom = p + '%';
      container.appendChild(g);
    });
    var anyFilter = f.y !== 'all' || f.m !== 'all';
    // Lebih 8 bulan - label tiap kolum jadi padat/bertindih pada skrin
    // sempit, jadi papar setiap-N label je (bar tetap render semua bulan).
    var labelEvery = months.length > 16 ? 3 : (months.length > 8 ? 2 : 1);
    months.forEach(function (mk, idx) {
      var yy = mk.slice(0, 4), mm = mk.slice(5, 7);
      var selected = (f.y === 'all' || f.y === yy) && (f.m === 'all' || f.m === mm);
      var inc = Math.max(byIncome[mk] || 0, 0), exp = Math.max(byExpense[mk] || 0, 0);
      var monthLabel = monthNames()[mm] + ' ' + yy;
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
      if (idx % labelEvery === 0 || (selected && anyFilter)) {
        label.textContent = monthLabel;
      }
      col.appendChild(label);
      container.appendChild(col);
    });
    scrollifyChart(container);
    if (window.wireTooltips) window.wireTooltips(container);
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
          if (target && target.scrollIntoView) {
            var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
          }
        }
      });
      container.appendChild(card);
    });
  }

  function renderCategoryCards(rows, f) {
    var byCat = categoryTotals(rows);
    var heading = document.getElementById('cat-section-period');
    var isSingleMonth = f.y !== 'all' && f.m !== 'all';
    if (heading) heading.textContent = isSingleMonth ? ' — ' + monthNames()[f.m] + ' ' + f.y : (f.y !== 'all' ? ' — ' + f.y : '');
    var prevByCat = {};
    if (isSingleMonth) {
      var prevYM = prevYearMonth(f.y, f.m);
      DATA.transactions.forEach(function (t) {
        if (t.is_self_transfer || INCOME_CATS.has(t.category) || t.date.slice(0, 7) !== prevYM) return;
        prevByCat[t.category] = (prevByCat[t.category] || 0) + (t.money_out - t.money_in);
      });
    }
    renderCategoryBarChart('expense-cat-chart', byCat, 'expense');
    buildCategoryCardGrid('category-cards', byCat, prevByCat, isSingleMonth, 'expense');
  }

  function renderIncomeCategoryCards(rows, f) {
    if (!document.getElementById('income-category-cards')) return;
    var byCat = incomeCategoryTotals(rows);
    var heading = document.getElementById('income-cat-section-period');
    var isSingleMonth = f.y !== 'all' && f.m !== 'all';
    if (heading) heading.textContent = isSingleMonth ? ' — ' + monthNames()[f.m] + ' ' + f.y : (f.y !== 'all' ? ' — ' + f.y : '');
    var prevByCat = {};
    if (isSingleMonth) {
      var prevYM = prevYearMonth(f.y, f.m);
      DATA.transactions.forEach(function (t) {
        if (t.is_self_transfer || !INCOME_CATS.has(t.category) || t.date.slice(0, 7) !== prevYM) return;
        prevByCat[t.category] = (prevByCat[t.category] || 0) + (t.money_in - t.money_out);
      });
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

    var p1 = document.createElement('p');
    if (lang === 'ms') {
      p1.appendChild(document.createTextNode('Dalam ' + periodLabel + ', anda masuk '));
      appendBold(p1, fmtRM(income), 'hi-pos');
      p1.appendChild(document.createTextNode(' dan belanja '));
      appendBold(p1, fmtRM(expense), 'hi-neg');
      p1.appendChild(document.createTextNode(', baki bersih '));
      appendBold(p1, fmtRM(income - expense));
      p1.appendChild(document.createTextNode('.'));
    } else {
      p1.appendChild(document.createTextNode('In ' + periodLabel + ', you brought in '));
      appendBold(p1, fmtRM(income), 'hi-pos');
      p1.appendChild(document.createTextNode(' and spent '));
      appendBold(p1, fmtRM(expense), 'hi-neg');
      p1.appendChild(document.createTextNode(', for a net of '));
      appendBold(p1, fmtRM(income - expense));
      p1.appendChild(document.createTextNode('.'));
    }
    el.appendChild(p1);

    if (topCat && topVal > 0.01) {
      var pct = expense > 0 ? Math.round(topVal / expense * 100) : 0;
      var p2 = document.createElement('p');
      var topLabel = window.ftCatLabel(topCat);
      if (lang === 'ms') {
        p2.appendChild(document.createTextNode('Perbelanjaan terbesar ialah '));
        appendBold(p2, topLabel);
        p2.appendChild(document.createTextNode(' (' + fmtRM(topVal) + ', ' + pct + '% drpd belanja).'));
      } else {
        p2.appendChild(document.createTextNode('Your biggest expense was '));
        appendBold(p2, topLabel);
        p2.appendChild(document.createTextNode(' (' + fmtRM(topVal) + ', ' + pct + '% of spending).'));
      }
      el.appendChild(p2);
    }

    if (f.y !== 'all' && f.m !== 'all') {
      var prevYM = prevYearMonth(f.y, f.m);
      var prevExpense = 0;
      DATA.transactions.forEach(function (t) { if (!t.is_self_transfer && t.date.slice(0, 7) === prevYM) prevExpense += expOf(t); });
      if (prevExpense > 1) {
        var diffPct = Math.round((expense - prevExpense) / prevExpense * 100);
        if (Math.abs(diffPct) >= 1) {
          var p3 = document.createElement('p');
          if (lang === 'ms') {
            p3.appendChild(document.createTextNode('Ni '));
            appendBold(p3, (diffPct > 0 ? 'naik ' : 'turun ') + Math.abs(diffPct) + '%', diffPct > 0 ? 'hi-neg' : 'hi-pos');
            p3.appendChild(document.createTextNode(' berbanding bulan sebelumnya.'));
          } else {
            p3.appendChild(document.createTextNode("That's "));
            appendBold(p3, Math.abs(diffPct) + '% ' + (diffPct > 0 ? 'higher' : 'lower'), diffPct > 0 ? 'hi-neg' : 'hi-pos');
            p3.appendChild(document.createTextNode(' than the previous month.'));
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

  // Satu seksyen, satu dropdown - gabung "Trend Bulanan" (masuk vs belanja,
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

    if (current === '') {
      barsWrap.style.display = ''; lineWrap.style.display = 'none';
      renderMonthChart(f);
      return;
    }
    barsWrap.style.display = 'none'; lineWrap.style.display = '';

    var svg = document.getElementById('cat-trend-chart');
    var statEl = document.getElementById('cat-trend-stat');

    var isIncome = INCOME_CATS.has(current);
    var seriesColor = isIncome ? 'var(--series-1)' : 'var(--series-2)';
    var byMonth = {};
    var months = [];
    DATA.transactions.forEach(function (t) {
      if (t.is_self_transfer || t.category !== current) return;
      var mk = t.date.slice(0, 7);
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
        statEl.textContent = window.ftFmt('avgPerMonth', [fmtRM(total / months.length), months.length,
          monthNames()[peakMk.slice(5, 7)] + ' ' + peakMk.slice(0, 4), fmtRM(byMonth[peakMk])]);
      } else {
        statEl.textContent = '';
      }
    }

    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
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
      var dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.setAttribute('cx', p[0].toFixed(1)); dot.setAttribute('cy', p[1].toFixed(1)); dot.setAttribute('r', '3.5');
      dot.setAttribute('style', 'fill:' + seriesColor);
      dot.setAttribute('data-tooltip', monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4) + ': ' + fmtRM(v));
      svg.appendChild(dot);
    });
    var labelEvery = months.length > 16 ? 3 : (months.length > 8 ? 2 : 1);
    months.forEach(function (mk, i) {
      if (i % labelEvery !== 0) return;
      var t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      t.setAttribute('x', xAt(i).toFixed(1)); t.setAttribute('y', H - 6);
      t.setAttribute('text-anchor', 'middle'); t.setAttribute('class', 'trend-month-label');
      t.textContent = monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4);
      svg.appendChild(t);
    });
    if (window.wireTooltips) window.wireTooltips(svg);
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
    [25, 50, 75, 100].forEach(function (p) {
      var g = document.createElement('div'); g.className = 'gridline'; g.style.bottom = p + '%';
      container.appendChild(g);
    });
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

    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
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
      var dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.setAttribute('cx', p[0].toFixed(1)); dot.setAttribute('cy', p[1].toFixed(1)); dot.setAttribute('r', '3.5');
      dot.setAttribute('style', 'fill:' + seriesColor);
      dot.setAttribute('data-tooltip', dk + ': ' + fmtRM(v));
      svg.appendChild(dot);
    });
    var labelEvery = days.length > 16 ? 3 : (days.length > 8 ? 2 : 1);
    days.forEach(function (dk, i) {
      if (i % labelEvery !== 0) return;
      var t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      t.setAttribute('x', xAt(i).toFixed(1)); t.setAttribute('y', H - 6);
      t.setAttribute('text-anchor', 'middle'); t.setAttribute('class', 'trend-month-label');
      t.textContent = String(parseInt(dk.slice(8, 10), 10));
      svg.appendChild(t);
    });
    if (window.wireTooltips) window.wireTooltips(svg);
  }

  // Versi "Yearly Trend" (page Yearly Expenses je) - sama struktur dgn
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
    [25, 50, 75, 100].forEach(function (p) {
      var g = document.createElement('div'); g.className = 'gridline'; g.style.bottom = p + '%';
      container.appendChild(g);
    });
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

    var W = 1000, H = 200, padBottom = 22;
    var plotH = H - padBottom;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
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
      var dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.setAttribute('cx', p[0].toFixed(1)); dot.setAttribute('cy', p[1].toFixed(1)); dot.setAttribute('r', '3.5');
      dot.setAttribute('style', 'fill:' + seriesColor);
      dot.setAttribute('data-tooltip', monthNames()[mk.slice(5, 7)] + ' ' + mk.slice(0, 4) + ': ' + fmtRM(v));
      svg.appendChild(dot);
    });
    months.forEach(function (mk, i) {
      var t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      t.setAttribute('x', xAt(i).toFixed(1)); t.setAttribute('y', H - 6);
      t.setAttribute('text-anchor', 'middle'); t.setAttribute('class', 'trend-month-label');
      t.textContent = monthNames()[mk.slice(5, 7)];
      svg.appendChild(t);
    });
    if (window.wireTooltips) window.wireTooltips(svg);
  }

  function txnRow(r) {
    var tr = document.createElement('tr');
    if (r.is_self_transfer) tr.className = 'self-transfer';
    // Pre-auth (tahanan kad/pam yg dilepaskan): keluar + masuk sama jumlah = bersih sifar. Pudarkan + label.
    var isPre = r.description.indexOf('PRE-AUTH') === 0;
    if (isPre) tr.className = (tr.className ? tr.className + ' ' : '') + 'preauth';
    var tdDate = document.createElement('td'); tdDate.textContent = r.date;
    var tdDesc = document.createElement('td'); tdDesc.textContent = (isPre ? window.ftT('preauthLbl') + ' - ' : '') + r.description;
    var tdCat = document.createElement('td'); tdCat.textContent = window.ftCatLabel(r.category);
    var tdAmt = document.createElement('td'); tdAmt.className = 'amt';
    var out = r.money_out > 0;
    tdAmt.textContent = (out ? '-' : '+') + fmtRM(out ? r.money_out : r.money_in);
    tr.appendChild(tdDate); tr.appendChild(tdDesc); tr.appendChild(tdCat); tr.appendChild(tdAmt);
    return tr;
  }

  function sortKeyValue(r, col) {
    if (col === 'date') return r.date;
    if (col === 'description') return r.description.toLowerCase();
    if (col === 'category') return window.ftCatLabel(r.category).toLowerCase();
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
    if (!items.length) {
      heading.style.display = 'none'; note.style.display = 'none'; wrap.style.display = 'none';
      return;
    }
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

  // Petunjuk pelepasan cukai (Yearly Expenses je - elemen tak wujud kat page
  // lain, jadi no-op). Jumlah ialah SELURUH kategori, bukan amaun layak, dan
  // sengaja TAK dijumlahkan merentas baris (satu belanja boleh masuk >1 pelepasan).
  function renderTaxRelief(rows, f) {
    var body = document.getElementById('tax-relief-body');
    if (!body) return;
    var tax = DATA.taxRelief || {};
    var byCat = categoryTotals(rows);
    var ms = window.FT_LANG === 'ms';
    body.innerHTML = '';
    var cats = Object.keys(tax).filter(function (c) { return !INCOME_CATS.has(c) && (byCat[c] || 0) > 0.01; })
      .sort(function (a, b) { return (byCat[b] || 0) - (byCat[a] || 0); });
    // Potongan gaji drpd payslip (KWSP/PERKESO/zakat) - gaji dlm ledger ialah BERSIH, jadi
    // potongan ni tak wujud sbg transaksi; ambil dr payslip_deductions (ikut tahun terpilih).
    var ps = (DATA.payslipDeductions || {})[f.y];
    var psRows = [];
    if (ps) {
      psRows = [
        { val: ps.kwsp, en: 'Payslip: EPF (employee)', ms: 'Payslip: KWSP (pekerja)',
          rEn: 'EPF mandatory contribution (with life insurance, max RM7,000 combined)', rMs: 'Caruman wajib KWSP (bersama insurans hayat, maks RM7,000 gabungan)', cap: 4000 },
        { val: ps.perkeso, en: 'Payslip: SOCSO (employee)', ms: 'Payslip: PERKESO (pekerja)',
          rEn: 'SOCSO contribution', rMs: 'Caruman PERKESO', cap: 350 },
        { val: ps.pcb, en: 'Payslip: PCB (tax withheld)', ms: 'Payslip: PCB (cukai dipotong)',
          rEn: 'Monthly tax deduction already paid - credited against final tax (not a relief)', rMs: 'Potongan cukai bulanan yang dah dibayar - ditolak daripada cukai akhir (bukan pelepasan)', cap: 0 }
      ].filter(function (r) { return r.val > 0.01; });
    }
    if (!cats.length && !psRows.length) {
      var tr0 = document.createElement('tr'), td0 = document.createElement('td');
      td0.colSpan = 4; td0.textContent = window.ftT('noData'); tr0.appendChild(td0); body.appendChild(tr0);
      return;
    }
    cats.forEach(function (c) {
      tax[c].forEach(function (r, i) {
        var tr = document.createElement('tr');
        var tdCat = document.createElement('td'), tdSpent = document.createElement('td');
        var tdRel = document.createElement('td'), tdCap = document.createElement('td');
        tdCat.textContent = i === 0 ? window.ftCatLabel(c) : '';
        tdSpent.textContent = i === 0 ? fmtRM(byCat[c]) : '';
        tdRel.textContent = ms ? r.relief : r.relief_en;
        var note = ms ? r.note : r.note_en;
        if (note) {
          var small = document.createElement('div'); small.className = 'note'; small.textContent = note;
          tdRel.appendChild(small);
        }
        tdCap.textContent = r.ya2025_cap_rm > 0 ? fmtRM(r.ya2025_cap_rm) : '-';
        tr.appendChild(tdCat); tr.appendChild(tdSpent); tr.appendChild(tdRel); tr.appendChild(tdCap);
        body.appendChild(tr);
      });
    });
    psRows.forEach(function (r) {
      var tr = document.createElement('tr');
      var cells = [ms ? r.ms : r.en, fmtRM(r.val), ms ? r.rMs : r.rEn, r.cap > 0 ? fmtRM(r.cap) : '-'];
      cells.forEach(function (txt) { var td = document.createElement('td'); td.textContent = txt; tr.appendChild(td); });
      body.appendChild(tr);
    });
  }

  // Zakat dibayar (penyata rasmi) vs dituntut (Borang BE) - semua tahun yg ada data (page Tax).
  function renderZakat() {
    var body = document.getElementById('zakat-body');
    if (!body) return;
    var th = DATA.taxHistory || {};
    var years = Object.keys(th).filter(function (y) { return th[y].zakat; }).sort().reverse();
    body.innerHTML = '';
    if (!years.length) {
      var tr0 = document.createElement('tr'), td0 = document.createElement('td');
      td0.colSpan = 6; td0.textContent = window.ftT('noData'); tr0.appendChild(td0); body.appendChild(tr0);
      return;
    }
    years.forEach(function (y) {
      var z = th[y].zakat, be = th[y].be, tr = document.createElement('tr');
      var claimed = be ? (be.zakat_rebate || 0) : null;
      var diff = claimed === null ? null : z.total - claimed;
      var cells = [y, fmtRM(z.salary), fmtRM(z.other), fmtRM(z.total),
        claimed === null ? window.ftT('zkNoBe') : fmtRM(claimed),
        diff === null ? '-' : (Math.abs(diff) < 0.005 ? fmtRM(0) : (diff > 0 ? '+' : '-') + fmtRM(diff))];
      cells.forEach(function (txt, i) {
        var td = document.createElement('td'); td.textContent = txt;
        if (i > 0) td.className = 'amt';
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  // Pendapatan: kena cukai atau dikecualikan (page Tax). Status drpd categories.json (income_tax).
  function renderIncomeTax(rows) {
    var body = document.getElementById('income-tax-body');
    if (!body) return;
    var info = DATA.incomeTax || {};
    var ms = window.FT_LANG === 'ms';
    var sums = {};
    rows.forEach(function (t) { if (INCOME_CATS.has(t.category)) sums[t.category] = (sums[t.category] || 0) + incOf(t); });
    var order = { taxable: 0, mixed: 1, review: 2, exempt: 3 };
    var cats = Object.keys(info).filter(function (c) { return Math.abs(sums[c] || 0) > 0.005; })
      .sort(function (a, b) { return (order[info[a].status] || 0) - (order[info[b].status] || 0) || (sums[b] || 0) - (sums[a] || 0); });
    body.innerHTML = '';
    if (!cats.length) {
      var tr0 = document.createElement('tr'), td0 = document.createElement('td');
      td0.colSpan = 4; td0.textContent = window.ftT('itNone'); tr0.appendChild(td0); body.appendChild(tr0);
      return;
    }
    var key = { taxable: 'itTaxable', exempt: 'itExempt', mixed: 'itMixed', review: 'itReview' };
    // Sumber dlm categories.json bahasa Melayu; papar versi EN bila bahasa EN (tiada backslash dlm JS ni).
    var SRC_EN = [['disemak', 'checked'], [' Dis ', ' Dec '], ['Sumber sekunder; belum disahkan LHDN', 'Secondary source; not confirmed by LHDN'],
      ['Laman Pendapatan Dikecualikan LHDN', 'LHDN exempt income page'], ['Borang EC YA 2025 bahagian B & F', 'Form EC YA 2025 sections B & F']];
    function srcEn(s) {
      SRC_EN.forEach(function (p) { s = s.split(p[0]).join(p[1]); });
      return s;
    }
    cats.forEach(function (c) {
      var x = info[c], tr = document.createElement('tr');
      var tdC = document.createElement('td'), tdA = document.createElement('td'), tdS = document.createElement('td'), tdN = document.createElement('td');
      tdC.textContent = window.ftCatLabel(c);
      tdA.className = 'amt'; tdA.textContent = fmtRM(sums[c]);
      var b = document.createElement('strong'); b.textContent = window.ftT(key[x.status] || 'itReview'); tdS.appendChild(b);
      tdN.textContent = ms ? x.note : x.note_en;
      var src = document.createElement('div'); src.className = 'note'; src.textContent = ms ? x.source : srcEn(x.source); tdN.appendChild(src);
      [tdC, tdA, tdS, tdN].forEach(function (td) { tr.appendChild(td); });
      body.appendChild(tr);
    });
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
  function renderClaimCap(f) {
    var note = document.getElementById('claim-cap-note');
    if (!note) return;
    var bar = document.getElementById('claim-cap-fill');
    var wrap = document.getElementById('claim-cap-bar');
    var warn = document.getElementById('claim-cap-warn');
    warn.textContent = '';
    if (f.y === 'all') { wrap.style.display = 'none'; note.textContent = window.ftT('ccAll'); return; }
    var total = 0;
    DATA.transactions.forEach(function (t) {
      if (t.category === 'Claim' && yearOf(t.date) === f.y) {
        total += incOf(t);
        var mi = t.description.indexOf('elaun makan RM');
        if (mi >= 0) { var meal = parseFloat(t.description.substring(mi + 14)); if (meal > 0) total -= meal; }
      }
    });
    var pct = Math.floor(total / CLAIM_CAP * 100);  // floor: 99.5% jangan nampak 100% (belum lebih)
    wrap.style.display = '';
    bar.style.width = Math.min(pct, 100) + '%';
    bar.style.background = total > CLAIM_CAP ? 'var(--series-neg)' : (pct >= 90 ? '#c98a00' : 'var(--series-1)');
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
  function renderReceipts(rows) {
    var body = document.getElementById('rc-body');
    if (!body) return;
    var tax = DATA.taxRelief || {};
    var store = rcStore();
    var syncEl = document.getElementById('rc-sync');
    if (syncEl) syncEl.textContent = window.ftT({ synced: 'rcSynced', local: 'rcLocalOnly', fail: 'rcSyncFail', pending: 'rcLoading' }[rcSync]);
    // Sembunyikan kategori yg SEMUA tagnya "NONE ..." (cth sewa rumah - bukan pelepasan). Zakat (rebat) & derma
    // (potongan berasingan) KEKAL kerana tuntutan mereka perlukan resit rasmi.
    var list = rows.filter(function (r) {
        return r.money_out > 0 && !INCOME_CATS.has(r.category) && tax[r.category] &&
          !tax[r.category].every(function (t) { return t.relief_en.indexOf('NONE') === 0; });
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
    // Penapis jenis pelepasan: pilihan dibina drpd senarai SEBELUM tapis (supaya pilihan lain tak hilang).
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
    document.getElementById('rc-missing').textContent = window.ftFmt('rcMissing', [missing.length]);
    document.getElementById('rc-all').textContent = window.ftFmt('rcAll', [list.length]);
    document.getElementById('rc-missing').classList.toggle('active', rcMode === 'missing');
    document.getElementById('rc-all').classList.toggle('active', rcMode === 'all');
    document.getElementById('rc-summary').textContent = window.ftFmt('rcSummary', [list.length - missing.length, list.length, fmtRM(missingSum)]);
    var s = tableSort.rc || { col: 'amount', dir: 'desc' };
    function rcVal(x) {
      if (s.col === 'amount') return x.r.money_out;
      if (s.col === 'receipt') return x.have ? 1 : 0;
      if (s.col === 'relief') return x.relief.toLowerCase();
      return sortKeyValue(x.r, s.col);
    }
    var shown = (rcMode === 'missing' ? missing : list).slice().sort(function (a, b) {
      var av = rcVal(a), bv = rcVal(b);
      var c = av < bv ? -1 : (av > bv ? 1 : 0);
      return s.dir === 'desc' ? -c : c;
    });
    var rcTable = document.getElementById('rc-table'); if (rcTable) { tableSort.rc = s; updateSortArrows(rcTable, 'rc'); }
    body.innerHTML = '';
    if (!shown.length) {
      var tr0 = document.createElement('tr'), td0 = document.createElement('td');
      td0.colSpan = 6; td0.textContent = window.ftT('rcNone'); tr0.appendChild(td0); body.appendChild(tr0); return;
    }
    shown.forEach(function (x) {
      var tr = document.createElement('tr');
      var tdChk = document.createElement('td');
      var cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = x.have; cb.disabled = x.auto;
      cb.setAttribute('aria-label', window.ftT('rcHave') + ': ' + x.r.description);
      if (x.links.length) cb.disabled = true;   // ada fail resit = sah, tak boleh nyah-tanda
      cb.addEventListener('change', function () {
        rcToggle(x.key, cb.checked);
      });
      tdChk.appendChild(cb);
      x.links.forEach(function (href, i) {
        var a = document.createElement('a'); a.href = encodeURI(href); a.target = '_blank'; a.rel = 'noopener';
        a.textContent = window.ftT('rcOpen') + (x.links.length > 1 ? ' ' + (i + 1) : '') + ' ↗';
        a.setAttribute('aria-label', window.ftT('rcOpen') + ': ' + x.r.description);
        a.style.display = 'block'; tdChk.appendChild(a);
      });
      if (x.auto && !x.links.length) { var sm = document.createElement('div'); sm.className = 'note'; sm.textContent = window.ftT('rcAuto'); tdChk.appendChild(sm); }
      var tdD = document.createElement('td'); tdD.textContent = x.r.date;
      var tdDesc = document.createElement('td'); tdDesc.textContent = x.r.description;
      var tdC = document.createElement('td'); tdC.textContent = window.ftCatLabel(x.r.category);
      var tdR = document.createElement('td'); tdR.textContent = x.relief;
      var tdA = document.createElement('td'); tdA.className = 'amt'; tdA.textContent = fmtRM(x.r.money_out);
      [tdChk, tdD, tdDesc, tdC, tdR, tdA].forEach(function (td) { tr.appendChild(td); });
      body.appendChild(tr);
    });
  }

  function renderAll() {
    var f = currentFilter();
    var filteredReal = DATA.transactions.filter(function (t) { return !t.is_self_transfer && matchesFilter(t, f); });
    if (document.getElementById('tax-page-marker')) {   // page Cukai: tax block je
      renderTaxFiled(f); renderZakat(); renderIncomeTax(filteredReal); renderClaimCap(f); renderTaxRelief(filteredReal, f); renderReceipts(filteredReal);
      updateChips(f); updateNote(f);
      return;
    }
    renderKPIs(filteredReal);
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
  setupSortableHeaders();
  on('f-year', 'change', renderAll);
  if (document.getElementById('rc-body')) rcInit();
  on('rc-relief', 'change', renderAll);
  on('rc-missing', 'click', function () { rcMode = 'missing'; renderAll(); });
  on('rc-all', 'click', function () { rcMode = 'all'; renderAll(); });
  on('f-month', 'change', renderAll);
  on('f-search', 'input', renderAll);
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
  renderAll();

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
    renderAll();
  };
})();
"""


def ranked_bars(items, negative=False):
    """items: list of (label_en, label_ms, value) or (..., value, as_at).
    One hue, ranked largest-first, hover tooltip, rounded 4px data-end (via
    CSS), value at the tip. Used for server-rendered pages (profile).
    label_en/label_ms differ only for the handful of app-assigned snapshot
    names (ASNB/KWSP/etc, see _label_pair()) - raw bank/account source
    names are identical in both and just pass through unchanged."""
    if not items:
        return "<div class='note' data-i18n data-en=\"No data.\" data-ms=\"Tiada data.\">No data.</div>"
    items = sorted(items, key=lambda it: -it[2])
    max_v = max(it[2] for it in items) or 1
    out = []
    for it in items:
        label_en, label_ms, value = mask_acct(it[0]), mask_acct(it[1]), it[2]
        as_at = it[3] if len(it) > 3 else None
        pct = max(value / max_v * 100, 1.5)
        cls = "neg" if negative else ""
        suffix = f" (as at {as_at})" if as_at else ""
        tooltip_en = f"{label_en}: RM {value:,.2f}{suffix}"
        tooltip_ms = f"{label_ms}: RM {value:,.2f}{suffix}"
        out.append(
            f'<div class="bar-row"><div class="bar-label" data-i18n data-en="{esc(label_en)}" '
            f'data-ms="{esc(label_ms)}" title="{esc(label_en)}">{esc(label_en)}</div>'
            f'<div class="bar-track"><div class="bar-fill {cls}" style="width:{pct:.1f}%" '
            f'data-tooltip-en="{esc(tooltip_en)}" data-tooltip-ms="{esc(tooltip_ms)}" '
            f'data-tooltip="{esc(tooltip_en)}"></div></div>'
            f'<div class="bar-amount">RM&nbsp;{value:,.2f}</div></div>'
        )
    return "\n".join(out)
