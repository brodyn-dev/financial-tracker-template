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
# Tema "Sandstone" (Round 117): happyhues #11 (bg #f9f4ef, headline #020826, para #716040, Highlight #8c7851, Tertiary #f25042),
# hex disahkan terus di happyhues.co 4 Dis 2026. Nilai asal yg gagal 4.5:1 digelapkan (income navy, expense merah #c93a2e = 4.65:1 atas page).
# Dark = re-step lightness dari hue sama (bukan reka hue baru); semua teks >= 5.4:1 atas surface/page gelap.
SERIES_1_LIGHT, SERIES_1_DARK = "#1f3a6e", "#8da6e3"   # navy (happyhues #11 headline family) - income
SERIES_2_LIGHT, SERIES_2_DARK = "#c93a2e", "#f07a6e"   # merah (happyhues #11 "Tertiary" #f25042, digelapkan) - expense
DIVERGE_NEG_LIGHT, DIVERGE_NEG_DARK = "#c93a2e", "#f07a6e"  # sama dgn expense - satu "merah/amaran" je, bukan 2

BASE_CSS = """
/* Hallmark · redesign: full (colour+theme pass, Round 15 fix) · scope: app screen · genre: modern-minimal
 * critique: cream+teal+coral sourced direct from happyhues.co/palettes/8 (bukan dark+orange dev-tool
 * lama, bukan jugak rainbow 7-hue - kategori flat, carta harian dibuang, fewer colour decisions
 * floor: 0 FAIL after fix (48 token literals, 56 judged false-positive below, 67 tracked-caps labels)
 * reflex: 24b (spacing scale), 26b (:active states) fixed · built: the project · shape: app screen */
:root {
  color-scheme: light;
  --surface-1:      #fffffe;
  --surface-2:      #f1e8dd;
  --page-plane:     #f9f4ef;
  --text-primary:   #020826;
  --text-secondary: #3d3526;
  --text-muted:     #5f5033;
  --gridline:       #eaddcf;
  --baseline:       #d9c9b5;
  --border:         rgba(2,8,38,0.10);
  --warn:           #a86b00;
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
  --surface-1:      #231e18;
  --surface-2:      #2d261e;
  --page-plane:     #1a1612;
  --text-primary:   #f3ece2;
  --text-secondary: #cfc3b0;
  --text-muted:     #a89a82;
  --gridline:       #3a3228;
  --baseline:       #4d4335;
  --border:         rgba(255,255,255,0.10);
  --warn:           #e0a52a;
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
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 13px;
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
.app-sidebar .brand { font-size: 16px; font-weight: 600; margin-bottom: 2px; }
.app-sidebar .brand-sub { font-size: 11px; color: var(--text-muted); margin-bottom: 24px; }
.app-sidebar nav { display: flex; flex-direction: column; gap: 2px; }
.app-sidebar nav a {
  display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: var(--radius-sm);
  font-size: 13px; text-decoration: none; color: var(--text-secondary);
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
h2 { font-size: 16px; margin: 32px 0 12px; color: var(--text-secondary); font-weight: 600; text-wrap: balance; }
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
  border-radius: 999px; padding: 8px 16px; font-size: 12px; font-family: inherit; cursor: pointer;
}
.chip:hover { background: var(--surface-2); color: var(--text-primary); }
.chip:active { background: var(--gridline); }
.chip.active { background: var(--text-primary); color: var(--surface-1); border-color: var(--text-primary); font-weight: 600; }

.narrative {
  background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-lg);
  padding: 20px 24px; font-size: 14px; line-height: 1.7; color: var(--text-secondary); margin-bottom: 24px;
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
.cat-card .head .cat-name { font-size: 12px; font-weight: 600; overflow-wrap: break-word; min-width: 0; }
.cat-card .amt { font-size: 18px; font-weight: 600; font-variant-numeric: proportional-nums; }
.cat-card .pct { font-size: 12px; color: var(--text-muted); margin-top: 4px; }
.cat-card .mini-track { background: var(--gridline); border-radius: 3px; height: 5px; margin-top: 12px; overflow: hidden; color: var(--text-primary); }
.cat-card .mini-fill { height: 100%; background: var(--series-2); border-radius: 3px; }

/* Senarai kategori tersusun (Monthly): satu baris = nama | bar | RM | % | naik/turun. Gantikan graf bar + kad berganda. */
.cat-list { display: flex; flex-direction: column; gap: 2px; margin-top: 10px; }
.cat-row {
  display: grid; grid-template-columns: minmax(110px, 190px) minmax(40px, 1fr) 92px 40px 62px; align-items: center; gap: 10px;
  width: 100%; padding: 7px 10px; border: 1px solid transparent; border-radius: var(--radius-md); background: transparent;
  font: inherit; font-size: 13px; color: var(--text-primary); text-align: left; cursor: pointer;
}
.cat-list.no-delta .cat-row { grid-template-columns: minmax(120px, 190px) minmax(40px, 1fr) 92px 40px; }
}
.cat-row.cat-sum { cursor: default; font-size: 13px; }
.cat-row.cat-sum:hover { background: transparent; }
.cat-row.cat-sum .cr-track { background: transparent; }
.cat-row.cat-neg .cr-name { font-weight: 400; color: var(--text-muted); }
.cat-row.cat-total { border-top: 1px solid var(--border); border-radius: 0; margin-top: 4px; }
.cat-row:hover { background: var(--surface-2); }
.cat-row.active { background: var(--surface-2); border-color: var(--series-2); }
.cat-row.income.active { border-color: var(--series-1); }
.cat-row .cr-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.cat-row .cr-track { background: var(--gridline); border-radius: 3px; height: 8px; overflow: hidden; }
.cat-row .cr-fill { height: 100%; background: var(--series-2); border-radius: 3px; }
.cat-row.income .cr-fill { background: var(--series-1); }
.cat-row .cr-amt { text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
.cat-row .cr-pct { text-align: right; color: var(--text-muted); font-size: 12px; }
.cat-row .cr-delta { text-align: right; font-size: 12px; color: var(--text-muted); }
.cat-row .cr-delta.up { color: var(--series-2); }
.cat-row .cr-delta.down { color: var(--good); }
.cat-row.income .cr-delta.up { color: var(--good); }
.cat-row.income .cr-delta.down { color: var(--series-neg); }
html.privacy .cat-row .cr-amt { filter: blur(7px); user-select: none; }
.mo-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 32px; align-items: start; margin-top: 24px; }
.mo-grid { scroll-margin-top: 12px; }
.mo-grid h2 { margin-top: 0; }
.txn-back { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.mo-side { position: sticky; top: 16px; }
@media (max-width: 80rem) {
  .mo-grid { grid-template-columns: minmax(0, 1fr); gap: 8px; }
  .mo-side { position: static; }
}
@media (max-width: 60rem) {
  /* Telefon: baris 2 tingkat - nama | RM | naik/turun, dan bar nipis penuh lebar di bawah. */
  .cat-row { grid-template-columns: minmax(0, 1fr) auto auto; grid-template-areas: "n a d" "t t t"; row-gap: 5px; padding: 9px 10px; }
  .cat-row .cr-name { grid-area: n; }
  .cat-row .cr-amt { grid-area: a; }
  .cat-row .cr-delta { grid-area: d; min-width: 40px; }
  .cat-row .cr-track { grid-area: t; height: 5px; }
  .cat-row .cr-pct { display: none; }
  .cat-list.no-delta .cat-row { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "n a" "t t"; }
  .cat-list.no-delta .cat-row .cr-delta { display: none; }
  .cat-row.cat-sum { grid-template-areas: "n a"; grid-template-columns: minmax(0, 1fr) auto; }
  .cat-row.cat-sum .cr-track { display: none; }
}
.kpi-row { display: flex; gap: 16px; margin-bottom: 8px; flex-wrap: wrap; }
/* Page Tax: kad + bar (ganti jadual & tab). tx-row = nama | bar | nilai; boleh dibuka utk butiran. */
.tx-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 16px; align-items: start; margin-top: 20px; }
.tx-col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.tx-card { background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: 16px 18px; margin-top: 16px; min-width: 0; }
.tx-grid .tx-card, .tx-col .tx-card { margin-top: 0; }
.tx-card h2 { margin: 0 0 6px; font-size: 16px; }
.tx-list { display: flex; flex-direction: column; gap: 2px; margin-top: 10px; }
.tx-row { display: grid; grid-template-columns: minmax(90px, 160px) minmax(40px, 1fr) auto; align-items: center; gap: 10px; width: 100%; padding: 7px 6px;
  border: 0; border-radius: var(--radius-md); background: transparent; font: inherit; font-size: 13px; color: var(--text-primary); text-align: left; cursor: pointer; }
.tx-row:hover { background: var(--surface-2); }
.tx-row[aria-expanded="true"] { background: var(--surface-2); }
.tx-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; min-width: 0; }
.tx-track { position: relative; display: block; height: 8px; background: var(--gridline); border-radius: 4px; }
.tx-track-lg { height: 12px; border-radius: 6px; margin-top: 8px; overflow: hidden; }
.tx-fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 4px; display: block; }
.tx-tick { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--text-primary); margin-left: -1px; }
.tx-val { font-variant-numeric: tabular-nums; color: var(--text-secondary); text-align: right; white-space: nowrap; }
.tx-detail { padding: 4px 8px 10px 8px; font-size: 13px; color: var(--text-secondary); }
.tx-more { margin-top: 10px; }
.tx-more > summary { cursor: pointer; font-size: 13px; color: var(--text-secondary); }
.tx-plain { padding: 6px 6px; display: grid; grid-template-columns: 1fr auto; gap: 2px 10px; }
.tx-plain .note { grid-column: 1 / -1; margin: 0; }
.tx-zk { padding: 8px 0; border-top: 1px solid var(--gridline); }
.tx-zk:first-child { border-top: 0; }
.tx-zk-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.tx-mini { display: grid; grid-template-columns: 70px minmax(40px, 1fr) auto; align-items: center; gap: 10px; padding: 2px 0; font-size: 12px; }
.tx-pill { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; background: var(--surface-2); color: var(--text-secondary); border: 1px solid var(--border); white-space: nowrap; }
.tx-pill.warn, .tx-pill.st-mixed { border-color: var(--warn); color: var(--text-primary); }
.tx-pill.ok, .tx-pill.st-exempt { border-color: var(--good); color: var(--text-primary); }
.tx-pill.st-taxable { border-color: var(--series-1); color: var(--text-primary); }
.tx-row-inc { grid-template-columns: minmax(90px, 1fr) auto auto; }
.tx-stack { display: flex; height: 16px; border-radius: 8px; overflow: hidden; background: var(--gridline); margin-top: 10px; }
.tx-stack > span { display: block; height: 100%; }
.tx-legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 8px; font-size: 12px; color: var(--text-secondary); }
.tx-dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }
.tx-filed > summary { cursor: pointer; }
.fp-card h2 { font-size: 16px; }
.fp-actions[hidden] { display: none; }
.fp-actions { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 4px; }
.fp-btn { font: inherit; font-size: 13px; padding: 8px 14px; min-height: 40px; border-radius: var(--radius-md); border: 1px solid var(--baseline); background: var(--surface-1); color: var(--text-primary); cursor: pointer; }
.fp-btn:hover { background: var(--surface-2); }
.fp-btn:focus-visible { outline: 3px solid var(--focus-ring); outline-offset: 2px; }
.fp-sub { margin: 14px 0 2px; font-size: 13px; font-weight: 600; color: var(--text-secondary); }
.fp-items { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 13px; }
.fp-items td { padding: 6px 8px; border-top: 1px solid var(--gridline); vertical-align: top; }
.fp-items td.amt { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.fp-items tr.fp-miss td { background: var(--surface-2); }
.fp-items tr.fp-off td { color: var(--text-muted); }
.fp-chk { display: inline-flex; align-items: center; gap: 6px; min-height: 28px; }
.fp-sum { display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 13px; color: var(--text-secondary); margin-bottom: 4px; }
@media print {
  body.print-fp .app-sidebar, body.print-fp .lang-bar, body.print-fp .fp-actions { display: none !important; }
  body.print-fp .tax-page > *:not(#filing-pack) { display: none !important; }
  body.print-fp .app-shell { display: block; }
  body.print-fp .tx-card { break-inside: avoid; border-color: var(--baseline); }
}
.rc-group { border-top: 1px solid var(--gridline); padding: 2px 0; }
.rc-group:first-child { border-top: 0; }
.rc-group > summary { display: flex; align-items: center; gap: 10px; padding: 10px 4px; cursor: pointer; font-size: 13px; list-style: none; }
.rc-group > summary::-webkit-details-marker { display: none; }
.rc-group > summary .tx-name { flex: 1; }
.rc-ring { min-width: 40px; text-align: center; padding: 4px 6px; border-radius: 999px; font-size: 12px; font-weight: 600; border: 1px solid var(--border); }
.rc-ring.warn { border-color: var(--warn); }
.rc-ring.ok { border-color: var(--good); }
.rc-right { font-size: 12px; color: var(--text-secondary); white-space: nowrap; }
.rc-right.ok { color: var(--good); }
.rc-linkcol { text-align: right; white-space: nowrap; }
.rc-group .table-wrap { overflow-x: auto; }
.rc-group th[data-sort-key]:focus-visible { outline: 3px solid var(--focus-ring); outline-offset: 2px; }
@media (max-width: 80rem) {
  .tx-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 60rem) {
  .tx-row { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "n v" "t t"; row-gap: 5px; padding: 9px 6px; }
  .tx-row > .tx-name { grid-area: n; } .tx-row > .tx-val { grid-area: v; } .tx-row > .tx-track { grid-area: t; }
  .tx-row-inc { grid-template-columns: minmax(0, 1fr) auto auto; grid-template-areas: none; }
  .tx-row-inc > .tx-name, .tx-row-inc > .tx-val { grid-area: auto; }
}
/* Kad ringkasan: satu baris bila muat, 2x2 bila sempit (bukan 3+1 yatim). */
.kpi-row.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); gap: 12px; }
.kpi-row.kpi-grid .kpi { min-width: 0; padding: 14px 16px; }
.lain-badge { display: inline-flex; align-items: center; gap: 8px; margin: 12px 0 0; padding: 8px 14px; border: 1px solid var(--warn); border-radius: 999px;
  background: var(--surface-1); color: var(--text-primary); font: inherit; font-size: 13px; cursor: pointer; }
.lain-badge::before { content: ''; width: 8px; height: 8px; border-radius: 50%; background: var(--warn); }
.lain-badge:hover { background: var(--surface-2); }
.lain-badge:focus-visible { outline: 2px solid var(--text-primary); outline-offset: 2px; }
.kpi { background: var(--surface-1); border: 1px solid var(--border); border-radius: var(--radius-lg);
  padding: 16px 20px; min-width: 170px; flex: 1; }
.kpi .label { color: var(--text-muted); font-size: 12px; }
.kpi { container-type: inline-size; }
/* Nombor KPI seragam 18px semua page (dulu clamp ikut lebar kad = saiz berbeza antara kad). 18px muat RM 125,513.93 dlm kad 170px. */
.kpi .value { font-size: 18px; font-weight: 600; margin-top: 8px;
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
.month-label { font-size: 11px; color: var(--text-muted); margin-top: 8px; white-space: nowrap;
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
.trend-month-label { font-size: 11px; fill: var(--text-muted); }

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
th[data-sort-key] .sort-arrow { font-size: 11px; margin-left: 2px; }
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
/* Page Cukai: tab + kad ringkasan + penafian boleh lipat; jadual tak scroll dalam scroll (kecuali senarai resit). */
.tax-page .table-wrap { max-height: none; overflow-y: visible; }
.tax-page .table-wrap thead th { position: static; }
.tax-page .table-wrap.rc-scroll { max-height: 420px; overflow-y: auto; }
.tax-page .table-wrap.rc-scroll thead th { position: sticky; }
.tax-disc { margin: 0 0 16px; border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--surface-1); }
.tax-disc > summary { cursor: pointer; padding: 12px 16px; font-size: 13px; color: var(--text-secondary); }
.tax-disc > summary:hover { color: var(--text-primary); }
.tax-disc > summary:focus-visible, .pg-tab:focus-visible { outline: 2px solid var(--text-primary); outline-offset: 2px; }
.tax-disc .tax-disc-body { padding: 0 16px 14px; }
.tax-sum { margin: 20px 0 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); gap: 12px; }
.tax-sum .kpi { min-width: 0; padding: 14px 16px; }
.pg-tabs { display: flex; gap: 8px; flex-wrap: wrap; margin: 20px 0 20px; padding-bottom: 12px; border-bottom: 1px solid var(--border); }
.pg-panel[hidden] { display: none; }
.pg-panel > h2:first-child, .pg-panel > section > h2:first-child { margin-top: 0 !important; }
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
    "Perabot & Peralatan Rumah": "Home Furnishing & Appliances",
    "Game & Hobi": "Games & Hobbies",
    "Pembaikan & Renovation Rumah": "Home Repairs & Renovation",
    "Pinjaman & Ansuran": "Loans & Installments",
    "Kos Faedah/Profit Pinjaman": "Loan Interest/Profit Charges",
    "Pindahan Akaun Sendiri": "Own Account Transfer",
    "Penginapan": "Accommodation",
    "CCTV & Rumah Pintar": "CCTV & Smart Home",
    "Lain-lain": "Other"
  };
  window.ftCatLabel = function (cat) {
    return (window.FT_LANG === 'en' && window.FT_CATEGORY_EN[cat]) ? window.FT_CATEGORY_EN[cat] : cat;
  };

  window.FT_I18N = {
    en: {
      noData: "No data for this period.", refundsNet: "Refunds & reimbursements (net)", catTotal: "Total", noPriorMonth: "No prior month data",
      pctOfExpense: "% of expenses this period", pctOfIncome: "% of income this period",
      up: "up", down: "down", fromLastMonth: "from last month",
      currentMonth: "Latest Month", currentYear: "Current Year", allCategoriesOpt: "All Categories (Income vs Expense)",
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
      rcColHave: "Have", rcColDate: "Date", rcColDesc: "Description", rcColAmt: "Amount", rcColLink: "Receipt",
      privacyOn: "Show amounts", privacyOff: "Hide amounts",
      rcSynced: "Synced: ticks are saved on your server and shared across your devices.",
      rcLocalOnly: "Saved in this browser only (server file not reachable).",
      rcSyncFail: "Could not reach the server - this tick is saved in this browser only.", rcLoading: "Loading ticks...", rcOpen: "Open receipt", rcAllRelief: "All relief types",
      preauthLbl: "Hold/release (nets to zero)",
      srNone: "Spending was higher than income, so nothing was saved (shown as 0%).",
      upSending: "Sending...", upDone: "Uploaded", upFail: "Failed", upBadType: "File type not allowed (pdf, jpg, png, csv, xlsx, heic, webp only)",
      upTooBig: "Too big (max 25 MB)", upNoServer: "Upload only works through the dashboard server (http://127.0.0.1:8788 or your private link), not when the page is opened as a file.",
      covNote: "Bank statements only cover Nov 2025 onwards. Expenses before that are incomplete (receipts and tax documents only), so Net and Savings Rate for this period are overstated.",
      zkNoBe: "No BE on record", zkPaid: "Paid", zkClaimed: "Claimed", rrCap: "Yearly cap", rrNoCap: "No cap or not a relief ({0})", rcDone: "Complete", rcGroupMissing: "{0} missing", rcDoneHidden: "{0} complete categories hidden", fpNow: "Claimable with receipts today", fpPotKpi: "Potential if all receipts found", fpMissKpi: "Receipts still to find", fpFiled: "Filed in Form BE", fpPickYear: "Pick a single year to build the filing pack.", fpQual: "Qualifies", fpPool: "Counted spend", fpWithRc: "With receipt", fpPot: "Potential", fpCapped: "Reliefs with a yearly cap", fpRebates: "Rebates and deductions (no cap)", fpPayslip: "From your payslip deductions: no receipt needed.", fpItemsLine: "{0} items, {1} still without a receipt. Untick Qualifies for anything that does not meet LHDN rules. Lifestyle is auto-ticked only for phones, computers, tablets, books and own-name internet; tick anything else yourself.", fpUnverified: "{0} items in unverified reliefs are left out.", fpNone: "No relief-related spending for this year.", fpRules: "Caps and groups follow the LHDN table for YA {0} (checked {1}). Guide only, not tax advice.", fpRulesNone: "The LHDN table for YA {0} is not recorded here yet, so the latest recorded year (YA {1}) is used. Confirm with LHDN.", fpExtraDev: "Lifestyle: additional PC / smartphone / tablet", fpExtraSport: "Lifestyle: additional sports",
      itTaxable: "Taxable", itExempt: "Exempt", itMixed: "Mixed", itReview: "Check", itNone: "No income this year",
      ccScope: "Counts mileage/petrol/toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only, not tax advice."
    },
    ms: {
      noData: "Tiada data untuk tempoh ni.", refundsNet: "Bayar balik & refund (bersih)", catTotal: "Jumlah", noPriorMonth: "Tiada bulan lepas",
      pctOfExpense: "% drpd belanja tempoh ni", pctOfIncome: "% drpd pendapatan tempoh ni",
      up: "naik", down: "turun", fromLastMonth: "drpd bulan lepas",
      currentMonth: "Bulan Terkini", currentYear: "Tahun Semasa", allCategoriesOpt: "Semua Kategori (Masuk vs Belanja)",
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
      rcColHave: "Ada", rcColDate: "Tarikh", rcColDesc: "Deskripsi", rcColAmt: "Jumlah", rcColLink: "Resit",
      privacyOn: "Tunjuk nombor", privacyOff: "Sorok nombor",
      rcSynced: "Disegerak: tanda disimpan di server awak dan dikongsi merentas peranti.",
      rcLocalOnly: "Disimpan dalam browser ni sahaja (fail server tak dapat dicapai).",
      rcSyncFail: "Server tak dapat dicapai - tanda ni disimpan dalam browser ni sahaja.", rcLoading: "Memuatkan tanda...", rcOpen: "Buka resit", rcAllRelief: "Semua jenis pelepasan",
      preauthLbl: "Tahanan/lepas (bersih sifar)",
      srNone: "Belanja lebih daripada pendapatan, jadi tiada simpanan (dipaparkan 0%).",
      upSending: "Menghantar...", upDone: "Berjaya dimuat naik", upFail: "Gagal", upBadType: "Jenis fail tak dibenarkan (pdf, jpg, png, csv, xlsx, heic, webp sahaja)",
      upTooBig: "Terlalu besar (maks 25 MB)", upNoServer: "Muat naik hanya berfungsi melalui pelayan dashboard (http://127.0.0.1:8788 atau pautan peribadi), bukan bila halaman dibuka sebagai fail.",
      covNote: "Penyata bank hanya meliputi Nov 2025 ke atas. Belanja sebelum itu tak lengkap (resit dan dokumen cukai sahaja), jadi Net dan Kadar Simpanan tempoh ini terlebih.",
      zkNoBe: "Tiada BE dalam rekod", zkPaid: "Dibayar", zkClaimed: "Dituntut", rrCap: "Had tahunan", rrNoCap: "Tiada had atau bukan pelepasan ({0})", rcDone: "Lengkap", rcGroupMissing: "{0} belum ada", rcDoneHidden: "{0} kategori lengkap disembunyikan", fpNow: "Boleh dituntut dgn resit hari ni", fpPotKpi: "Potensi kalau semua resit dijumpai", fpMissKpi: "Resit belum ada", fpFiled: "Difile dlm Borang BE", fpPickYear: "Pilih satu tahun untuk bina filing pack.", fpQual: "Layak", fpPool: "Belanja dikira", fpWithRc: "Ada resit", fpPot: "Potensi", fpCapped: "Pelepasan ada had tahunan", fpRebates: "Rebat dan potongan (tiada had)", fpPayslip: "Daripada potongan payslip: tak perlu resit.", fpItemsLine: "{0} item, {1} belum ada resit. Nyahtanda Layak untuk apa-apa yg tak menepati syarat LHDN. Gaya hidup auto-ditanda hanya untuk telefon, komputer, tablet, buku dan internet nama sendiri; tanda sendiri yang lain.", fpUnverified: "{0} item dlm pelepasan belum disahkan ditinggalkan.", fpNone: "Tiada belanja berkaitan pelepasan untuk tahun ni.", fpRules: "Had dan kumpulan ikut jadual LHDN untuk YA {0} (disemak {1}). Panduan sahaja, bukan nasihat cukai.", fpRulesNone: "Jadual LHDN untuk YA {0} belum direkod di sini, jadi tahun terkini yang direkod (YA {1}) dipakai. Sahkan dgn LHDN.", fpExtraDev: "Gaya hidup: tambahan PC / telefon / tablet", fpExtraSport: "Gaya hidup: tambahan sukan",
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
<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">
<meta name="theme-color" content="#f9f4ef" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1a1612" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/png" href="icon-192.png">
<link rel="apple-touch-icon" href="icon-192.png">
<meta name="mobile-web-app-capable" content="yes">
<script>if('serviceWorker' in navigator)window.addEventListener('load',function(){{navigator.serviceWorker.register('sw.js').catch(function(){{}})}})</script>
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
  // Tempoh "terkini" = bulan TERAKHIR yg ada aktiviti bermakna (>= RM1 masuk+keluar, bukan pindahan sendiri).
  // Tanpa ni, 2 baris faedah RM0.01 pada 1-2 Dis jadikan Dis (kosong) bulan default di Monthly.
  var monthActivity = {};
  DATA.transactions.forEach(function (t) {
    if (t.is_self_transfer) return;
    var ym = t.date.slice(0, 7);
    monthActivity[ym] = (monthActivity[ym] || 0) + (t.money_in || 0) + (t.money_out || 0);
  });
  var maxDate = DATA.transactions.reduce(function (m, t) { return t.date > m && monthActivity[t.date.slice(0, 7)] >= 1 ? t.date : m; }, '0000-00-00');
  if (maxDate === '0000-00-00') maxDate = DATA.transactions.reduce(function (m, t) { return t.date > m ? t.date : m; }, '0000-00-00');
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
    items.forEach(function (kv) {
      var cat = kv[0], val = kv[1], label_text = window.ftCatLabel(cat);
      var pctNum = total > 0 ? Math.round(val / total * 100) : 0;
      var row = document.createElement('button'); row.type = 'button';
      row.className = 'cat-row' + (kind === 'income' ? ' income' : '') + (state.category === cat ? ' active' : '');
      row.setAttribute('aria-pressed', state.category === cat ? 'true' : 'false');
      var name = document.createElement('span'); name.className = 'cr-name'; name.textContent = label_text; name.title = label_text;
      var track = document.createElement('span'); track.className = 'cr-track';
      var fill = document.createElement('span'); fill.className = 'cr-fill'; fill.style.display = 'block';
      fill.style.width = Math.max(val / maxV * 100, 2) + '%'; track.appendChild(fill);
      var amt = document.createElement('span'); amt.className = 'cr-amt amt'; amt.textContent = fmtRM(val);
      var pct = document.createElement('span'); pct.className = 'cr-pct'; pct.textContent = pctNum + '%'; pct.title = pctNum + pctSuffix;
      var delta = document.createElement('span'); delta.className = 'cr-delta';
      if (isSingleMonth) {
        var prevVal = prevByCat[cat] || 0;
        if (prevVal > 0.01) {
          var diffPct = Math.round((val - prevVal) / prevVal * 100);
          delta.className += diffPct > 0 ? ' up' : (diffPct < 0 ? ' down' : '');
          delta.textContent = (diffPct > 0 ? '\u2191' : (diffPct < 0 ? '\u2193' : '=')) + Math.abs(diffPct) + '%';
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
    if (document.getElementById('expense-cat-list')) {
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
      var prevYM = prevYearMonth(f.y, f.m);
      DATA.transactions.forEach(function (t) {
        if (t.is_self_transfer || !INCOME_CATS.has(t.category) || t.date.slice(0, 7) !== prevYM) return;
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
        ? 'Belum ada transaksi bermakna untuk ' + periodLabel + '. Guna anak panah atau pilihan bulan untuk lihat bulan lain.'
        : 'No meaningful transactions for ' + periodLabel + ' yet. Use the arrows or month picker to view another month.';
      el.appendChild(pe);
      return;
    }

    var p1 = document.createElement('p');
    if (lang === 'ms') {
      p1.appendChild(document.createTextNode((spanFrom ? 'Dari ' : 'Dalam ') + periodLabel + ', anda masuk '));
      appendBold(p1, fmtRM(income), 'hi-pos');
      p1.appendChild(document.createTextNode(' dan belanja '));
      appendBold(p1, fmtRM(expense), 'hi-neg');
      p1.appendChild(document.createTextNode(', baki bersih '));
      appendBold(p1, ((income - expense) < -0.005 ? '-' : '') + fmtRM(income - expense));
      p1.appendChild(document.createTextNode('.'));
    } else {
      p1.appendChild(document.createTextNode((spanFrom ? 'From ' : 'In ') + periodLabel + ', you brought in '));
      appendBold(p1, fmtRM(income), 'hi-pos');
      p1.appendChild(document.createTextNode(' and spent '));
      appendBold(p1, fmtRM(expense), 'hi-neg');
      p1.appendChild(document.createTextNode(', for a net of '));
      appendBold(p1, ((income - expense) < -0.005 ? '-' : '') + fmtRM(income - expense));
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
    var badge = document.getElementById('lain-badge');
    if (badge && !badge.dataset.bound) {
      badge.dataset.bound = '1';
      badge.addEventListener('click', function () {
        var h = document.getElementById('lain-lain-heading');
        if (window.ftShowTabFor) window.ftShowTabFor(h);
        var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        h.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
      });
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
  function txRow(name, valText, fillPct, tickPct, color, detailFn) {
    var row = document.createElement('div'); row.className = 'tx-item';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'tx-row';
    btn.setAttribute('aria-expanded', 'false');
    var n = document.createElement('span'); n.className = 'tx-name'; n.textContent = name; n.title = name;
    var tr = document.createElement('span'); tr.className = 'tx-track';
    var fl = document.createElement('span'); fl.className = 'tx-fill'; fl.style.width = Math.max(fillPct, fillPct > 0 ? 2 : 0) + '%'; fl.style.background = color;
    tr.appendChild(fl);
    if (tickPct !== null) { var tk = document.createElement('span'); tk.className = 'tx-tick'; tk.style.left = tickPct + '%'; tr.appendChild(tk); }
    var v = document.createElement('span'); v.className = 'tx-val amt'; v.textContent = valText;
    btn.appendChild(n); btn.appendChild(tr); btn.appendChild(v);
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
      [{ val: ps.kwsp, en: 'Payslip: EPF (employee)', ms: 'Payslip: KWSP (pekerja)', rEn: 'EPF mandatory contribution (with life insurance, max RM7,000 combined)', rMs: 'Caruman wajib KWSP (bersama insurans hayat, maks RM7,000 gabungan)', cap: ftCap('Gaji:EPF', 0, 4000, f.y) },
       { val: ps.perkeso, en: 'Payslip: SOCSO (employee)', ms: 'Payslip: PERKESO (pekerja)', rEn: 'SOCSO contribution', rMs: 'Caruman PERKESO', cap: ftCap('Gaji:SOCSO', 0, 350, f.y) },
       { val: ps.pcb, en: 'Payslip: PCB (tax withheld)', ms: 'Payslip: PCB (cukai dipotong)', rEn: 'Monthly tax deduction already paid - credited against final tax (not a relief)', rMs: 'Potongan cukai bulanan yang dah dibayar - ditolak daripada cukai akhir (bukan pelepasan)', cap: 0 }
      ].forEach(function (r) {
        if (r.val > 0.01) items.push({ name: ms ? r.ms : r.en, spent: r.val, cap: r.cap, relief: ms ? r.rMs : r.rEn, note: '', none: false });
      });
    }
    if (!items.length) { var nd = document.createElement('div'); nd.className = 'note'; nd.textContent = window.ftT('noData'); box.appendChild(nd); return; }
    var capped = items.filter(function (x) { return x.cap > 0 && !x.none; });
    var rest = items.filter(function (x) { return !(x.cap > 0 && !x.none); });
    function detail(x) {
      return function (det) {
        var p = document.createElement('div'); p.textContent = x.relief; det.appendChild(p);
        if (x.note) { var s = document.createElement('div'); s.className = 'note'; s.textContent = x.note; det.appendChild(s); }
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
        var c = document.createElement('div'); c.className = 'note'; c.textContent = x.relief;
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
    years.forEach(function (y) {
      var z = th[y].zakat, be = th[y].be;
      var claimed = be ? (be.zakat_rebate || 0) : null;
      var diff = claimed === null ? null : z.total - claimed;
      var scale = Math.max(z.total, claimed || 0, 1);
      var blk = document.createElement('div'); blk.className = 'tx-zk';
      var head = document.createElement('div'); head.className = 'tx-zk-head';
      var yy = document.createElement('b'); yy.textContent = y; head.appendChild(yy);
      var dd = document.createElement('span'); dd.className = 'tx-pill';
      if (diff === null) dd.textContent = window.ftT('zkNoBe');
      else if (Math.abs(diff) < 0.005) { dd.textContent = '= 0'; dd.className += ' ok'; }
      else { dd.textContent = (diff > 0 ? '+' : '-') + fmtRM(diff); if (diff > 0) dd.className += ' warn'; }
      head.appendChild(dd); blk.appendChild(head);
      function line(label, val, color) {
        var r = document.createElement('div'); r.className = 'tx-mini';
        var l = document.createElement('span'); l.className = 'tx-name'; l.textContent = label;
        var t = document.createElement('span'); t.className = 'tx-track';
        var fl = document.createElement('span'); fl.className = 'tx-fill'; fl.style.width = (val === null ? 0 : Math.max(val / scale * 100, val > 0 ? 2 : 0)) + '%'; fl.style.background = color; t.appendChild(fl);
        var v = document.createElement('span'); v.className = 'tx-val amt'; v.textContent = val === null ? '-' : fmtRM(val);
        r.appendChild(l); r.appendChild(t); r.appendChild(v); blk.appendChild(r);
      }
      line(window.ftT('zkPaid'), z.total, 'var(--series-1)');
      line(window.ftT('zkClaimed'), claimed, 'var(--good)');
      box.appendChild(blk);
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
    if (total > 0.005) {
      var st = document.createElement('div'); st.className = 'tx-stack'; st.setAttribute('role', 'img');
      var lg = document.createElement('div'); lg.className = 'tx-legend';
      Object.keys(order).forEach(function (k) {
        if (!(byStatus[k] > 0.005)) return;
        var seg = document.createElement('span'); seg.style.flex = String(byStatus[k]); seg.style.background = color[k];
        seg.title = window.ftT(key[k]) + ': ' + fmtRM(byStatus[k]); st.appendChild(seg);
        var li = document.createElement('span'); var dot = document.createElement('i'); dot.className = 'tx-dot'; dot.style.background = color[k];
        li.appendChild(dot); li.appendChild(document.createTextNode(window.ftT(key[k]) + ' ' + fmtRM(byStatus[k]) + ' (' + Math.round(byStatus[k] / total * 100) + '%)'));
        lg.appendChild(li);
      });
      box.appendChild(st); box.appendChild(lg);
    }
    var list = document.createElement('div'); list.className = 'tx-list'; list.style.marginTop = '12px';
    cats.forEach(function (c) {
      var x = info[c];
      var row = document.createElement('div'); row.className = 'tx-item';
      var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'tx-row tx-row-inc'; btn.setAttribute('aria-expanded', 'false');
      var n = document.createElement('span'); n.className = 'tx-name'; n.textContent = window.ftCatLabel(c);
      var pill = document.createElement('span'); pill.className = 'tx-pill st-' + x.status; pill.textContent = window.ftT(key[x.status] || 'itReview');
      var v = document.createElement('span'); v.className = 'tx-val amt'; v.textContent = fmtRM(sums[c]);
      btn.appendChild(n); btn.appendChild(pill); btn.appendChild(v); row.appendChild(btn);
      var det = document.createElement('div'); det.className = 'tx-detail'; det.hidden = true;
      var p = document.createElement('div'); p.textContent = ms ? x.note : x.note_en; det.appendChild(p);
      var src = document.createElement('div'); src.className = 'note'; src.textContent = ms ? x.source : srcEn(x.source); det.appendChild(src);
      row.appendChild(det);
      btn.addEventListener('click', function () { var open = det.hidden; det.hidden = !open; btn.setAttribute('aria-expanded', open ? 'true' : 'false'); });
      list.appendChild(row);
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
  function renderTaxSummary(f) {
    var box = document.getElementById('tax-sum');
    if (!box) return;
    function put(id, txt) { var el = document.getElementById(id); if (el) el.textContent = txt; }
    var h = (DATA.taxHistory || {})[f.y];
    put('ts-filed', h && h.be ? fmtRM(h.be.reliefs_total) : '-');
    put('ts-cap', f.y === 'all' ? '-' : Math.floor(claimTotalFor(f.y) / CLAIM_CAP * 100) + '%');
    put('ts-rc', rcStats ? rcStats.have + ' / ' + rcStats.total : '-');
    put('ts-miss', rcStats ? fmtRM(rcStats.missingSum) : '-');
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
        return r.money_out > 0 && !INCOME_CATS.has(r.category) && tax[r.category] &&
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
      var rt = document.createElement('span'); rt.className = 'rc-right';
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
        tdChk.appendChild(cb);
        var tdL = document.createElement('td'); tdL.className = 'rc-linkcol';
        x.links.forEach(function (href, i) {
          var a = document.createElement('a'); a.href = encodeURI(href); a.target = '_blank'; a.rel = 'noopener';
          a.textContent = window.ftT('rcOpen') + (x.links.length > 1 ? ' ' + (i + 1) : '') + ' ↗';
          a.setAttribute('aria-label', window.ftT('rcOpen') + ': ' + x.r.description);
          a.style.display = 'block'; tdL.appendChild(a);
        });
        if (x.auto && !x.links.length) { var sm2 = document.createElement('div'); sm2.className = 'note'; sm2.textContent = window.ftT('rcAuto'); tdL.appendChild(sm2); }
        var tdD = document.createElement('td'); tdD.textContent = x.r.date;
        var tdDesc = document.createElement('td'); tdDesc.textContent = x.r.description;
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
    if (!tag.auto_qualify) return true;
    var d = ' ' + String(desc).toLowerCase() + ' ';
    var bad = (tag.auto_exclude || []).some(function (k) { return d.indexOf(k) !== -1; });
    if (bad) return false;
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
    return !(nb && /^[0-9]+$/.test(String(y)) && Number(y) < nb);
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
      var key = r.date + '|' + r.description + '|' + r.money_out.toFixed(2);
      var links = (DATA.receiptLinks || {})[key] || [];
      var auto = /^resit/i.test(r.description);
      var defInc = fpAutoQualifies(t, r.description);
      var item = { r: r, key: key, links: links, auto: auto, have: auto || links.length > 0 || !!store[key],
        defInc: defInc, inc: defInc ? !store['exc|' + key] : !!store['inc|' + key] };
      var gid = t.relief_en;
// Insurans hayat/takaful + KWSP kongsi RM7,000 (KWSP RM4,000 dikira berasingan dr payslip), jadi baris ni had RM3,000 supaya tak dikira dua kali.
      var capV = ftCap(r.category, 0, t.ya2025_cap_rm, f.y); if (r.category === 'Insurans Hayat/Takaful') capV = 3000;
      if (!groups[gid]) { groups[gid] = { id: gid, name: ms ? t.relief : t.relief_en, cap: capV, items: [] }; order.push(gid); }
      groups[gid].items.push(item);
    });
    var ps = (DATA.payslipDeductions || {})[f.y];
    var fixedRows = [];
    if (ps) {
      if (ps.kwsp > 0.01) fixedRows.push({ name: ms ? 'Payslip: KWSP (pekerja)' : 'Payslip: EPF (employee)', cap: ftCap('Gaji:EPF', 0, 4000, f.y), amt: ps.kwsp });
      if (ps.perkeso > 0.01) fixedRows.push({ name: ms ? 'Payslip: PERKESO (pekerja)' : 'Payslip: SOCSO (employee)', cap: ftCap('Gaji:SOCSO', 0, 350, f.y), amt: ps.perkeso });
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
      g.items.forEach(function (x) {
        if (!x.inc) return;
        g.pool += x.r.money_out;
        if (x.have) g.withRc += x.r.money_out; else { g.missing++; g.missSum += x.r.money_out; }
      });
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
  function fpDownloadCsv(model, y) {
    var NL = String.fromCharCode(10), Q = String.fromCharCode(34);
    function cell(s) { s = String(s === null || s === undefined ? '' : s); return Q + s.split(Q).join(Q + Q) + Q; }
    var lines = [['relief', 'yearly_cap_rm', 'category', 'date', 'description', 'amount_rm', 'qualifies', 'has_receipt', 'receipt_file'].map(cell).join(',')];
    model.capped.concat(model.rebates).forEach(function (g) {
      if (!g.items.length) { lines.push([g.name, g.cap, '', '', 'payslip', g.pool.toFixed(2), 'yes', 'yes', ''].map(cell).join(',')); return; }
      g.items.slice().sort(function (a, b) { return a.r.date < b.r.date ? -1 : 1; }).forEach(function (x) {
        lines.push([g.name, g.cap || '', x.r.category, x.r.date, x.r.description, x.r.money_out.toFixed(2), x.inc ? 'yes' : 'no', x.have ? 'yes' : 'no', x.links.join(' ; ')].map(cell).join(','));
      });
    });
    var blob = new Blob([String.fromCharCode(0xFEFF) + lines.join(NL)], { type: 'text/csv;charset=utf-8' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'filing-pack-' + y + '.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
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
      var t4 = document.createElement('td'); t4.textContent = x.r.description;
      var t5 = document.createElement('td'); t5.className = 'amt'; t5.textContent = fmtRM(x.r.money_out);
      [t1, t2, t3, t4, t5].forEach(function (td) { tr.appendChild(td); });
      tb.appendChild(tr);
    });
    tbl.appendChild(tb);
    var wrap = document.createElement('div'); wrap.className = 'table-wrap'; wrap.appendChild(tbl);
    return wrap;
  }
  function fpRow(host, g) {
    var scale = Math.max(g.cap || 0, g.pot, 1);
    var valText = g.cap > 0 ? fmtRM(g.now) + ' / ' + fmtRM(g.cap) : fmtRM(g.now);
    var row = txRow(g.name, valText, g.now / scale * 100, g.cap > 0 ? g.pot / scale * 100 : null,
      g.missing ? 'var(--warn)' : 'var(--series-1)', function (det) {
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
      });
    var btn = row.querySelector('.tx-row'), det = row.querySelector('.tx-detail');
    if (fpOpen[g.id]) { det.hidden = false; btn.setAttribute('aria-expanded', 'true'); }
    btn.addEventListener('click', function () { fpOpen[g.id] = !det.hidden; });
    host.appendChild(row);
  }
  function renderFilingPack(rows, f) {
    var host = document.getElementById('fp-body');
    if (!host) return;
    var kp = document.getElementById('fp-kpis'), acts = document.getElementById('fp-actions');
    host.innerHTML = ''; kp.innerHTML = '';
    function note(t) { var d = document.createElement('div'); d.className = 'note'; d.textContent = t; host.appendChild(d); }
    if (f.y === 'all') { acts.hidden = true; note(window.ftT('fpPickYear')); return; }
    var m = fpBuild(rows, f); fpLast = { m: m, y: f.y };
    acts.hidden = false;
    var h = (DATA.taxHistory || {})[f.y];
    var now = 0, pot = 0, miss = 0, missN = 0;
    m.capped.forEach(function (g) { now += g.now; pot += g.pot; miss += g.missSum; missN += g.missing; });
    m.rebates.forEach(function (g) { miss += g.missSum; missN += g.missing; });
    [[window.ftT('fpNow'), fmtRM(now)], [window.ftT('fpPotKpi'), fmtRM(pot)], [window.ftT('fpMissKpi'), fmtRM(miss) + ' (' + missN + ')'],
     [window.ftT('fpFiled'), h && h.be ? fmtRM(h.be.reliefs_total) : '-']].forEach(function (p) {
      var d = document.createElement('div'); d.className = 'kpi';
      var l = document.createElement('div'); l.className = 'label'; l.textContent = p[0];
      var v = document.createElement('div'); v.className = 'value amt'; v.textContent = p[1];
      d.appendChild(l); d.appendChild(v); kp.appendChild(d);
    });
    if (!m.capped.length && !m.rebates.length) { note(window.ftT('fpNone')); return; }
    var rr = ftRules(f.y);
    if (rr.ya) note(rr.exact ? window.ftFmt('fpRules', [rr.ya, (rr.meta || {}).checked || '']) : window.ftFmt('fpRulesNone', [f.y, rr.ya]));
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
    var opened = [];
    window.addEventListener('beforeprint', function () {
      document.body.classList.add('print-fp');
      opened = [];
      Array.prototype.forEach.call(document.querySelectorAll('#filing-pack .tx-detail'), function (d) { if (d.hidden) { d.hidden = false; opened.push(d); } });
    });
    window.addEventListener('afterprint', function () {
      document.body.classList.remove('print-fp');
      opened.forEach(function (d) { d.hidden = true; });
    });
  })();

  function renderAll() {
    var f = currentFilter();
    var filteredReal = DATA.transactions.filter(function (t) { return !t.is_self_transfer && matchesFilter(t, f); });
    if (document.getElementById('tax-page-marker')) {   // page Cukai: tax block je
      renderFilingPack(filteredReal, f); renderTaxFiled(f); renderZakat(); renderIncomeTax(filteredReal); renderClaimCap(f); renderTaxRelief(filteredReal, f); renderReceipts(filteredReal); renderTaxSummary(f);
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
  setupSortableHeaders();
  on('f-year', 'change', renderAll);
  if (document.querySelector('.pg-tab')) initTabs();
  if (document.getElementById('rc-body')) rcInit();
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
