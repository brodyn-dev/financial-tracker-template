"""Shared CSS/JS/shell for the dashboard pages. Tokens-only colour (dataviz
skill palette, validated light+dark), app-shell layout with a sidebar nav
(incl. a drill-down breadcrumb: Keseluruhan/Tahun/Bulan), and a vanilla-JS
render pipeline so the Transaksi page can filter by year/month client-side
(no backend - this is a local, single-user tool, so shipping the full
dataset to the page and rendering in JS is the simplest honest architecture).
"""
from pathlib import Path
import hashlib
import html
import json
import re

from ft_paths import PROFILE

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

def _asset(name):
    """Muat aset statik (CSS/JS) dari scripts/assets/ - disunting sbg fail biasa (tiada pantang backslash/escape Python)."""
    return (Path(__file__).resolve().parent / "assets" / name).read_text(encoding="utf-8")

SHARED = {}   # file name -> text, written to dashboard/assets/ by pwa_assets.write_shared()


def shared(name, *parts):
    """Register code every page shares and return its address. The name carries a hash of the content, so browsers
    may keep the file for good: changed code gets a new name. Code only - never put personal data in these files."""
    text = "\n".join(re.sub(r"</?script>", "", p) for p in parts)
    stem, ext = name.rsplit(".", 1)
    file = f"{stem}.{hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}.{ext}"
    SHARED[file] = text
    return f"assets/{file}"


BASE_CSS = _asset("base.css")

TOOLTIP_JS = _asset("tooltip.js")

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
LANG_JS_HEAD = _asset("lang_head.js")

LANG_JS_BODY = _asset("lang_body.js")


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
    """JSON for embedding inside an inline <script>. "<" is escaped so statement text such as
    "</script>" cannot close the tag and run as markup (stored XSS)."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


_KEEP_UPPER = {"asb", "asn", "asnb", "kwsp", "epf", "ptptn", "sspn", "gst", "sst", "rm", "tng", "cimb", "bsn"}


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
    "transactions": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                    '<circle cx="11" cy="11" r="7"/><line x1="16.5" y1="16.5" x2="21" y2="21"/></svg>',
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
    "patterns": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/>'
                '<rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/></svg>',
    "map": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<path d="M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/></svg>',
    "upload": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v4h16v-4"/></svg>',
    "tax": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/>'
           '<line x1="9" y1="13" x2="16" y2="13"/><line x1="9" y1="17" x2="14" y2="17"/></svg>',
}


OWNER = PROFILE["owner"]


def _who_js():
    """Name and settings the pages' own sentences use."""
    return (f"window.FT_PROFILE = {to_json({'fullFrom': PROFILE['full_records_from'], 'owner': OWNER})}; "
            f"Object.assign(window.FT_CATEGORY_EN, {to_json(PROFILE['category_labels_en'])});")


# Theme and language: in the top bar on a wide screen, in the "More" sheet on a phone (lang_body.js wires every copy).
_THEME_TOGGLE = """  <div class="lang-toggle" role="group" aria-label="Theme">
    <button type="button" class="lang-btn icon-btn theme-btn" data-theme-choice="light" data-i18n data-i18n-target="ariaLabel" data-en="Light theme" data-ms="Tema cerah" aria-label="Light theme" title="Light theme"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.5 1.5M17.2 17.2l1.5 1.5M18.7 5.3l-1.5 1.5M6.8 17.2l-1.5 1.5"/></svg></button>
    <button type="button" class="lang-btn icon-btn theme-btn" data-theme-choice="midnight" data-i18n data-i18n-target="ariaLabel" data-en="Dark theme" data-ms="Tema gelap" aria-label="Dark theme" title="Dark theme"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M19.5 14.5A8 8 0 1 1 9.5 4.5a6.5 6.5 0 0 0 10 10z"/></svg></button>
  </div>
"""
_LANG_TOGGLE = """  <div class="lang-toggle" role="group" aria-label="Language">
    <button type="button" class="lang-btn" data-lang="en">EN</button>
    <button type="button" class="lang-btn" data-lang="ms">BM</button>
  </div>
"""
_MORE_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
              '<path d="M4 7h16M4 12h16M4 17h16"/></svg>')
# A phone shows four pages in the bottom bar; the rest open from "More".
_MORE_PAGES = {"yearly": ("Yearly expenses", "Perbelanjaan tahunan"), "patterns": ("Patterns", "Corak belanja"),
               "map": ("Fuel & toll map", "Peta minyak & tol"), "tax": ("Tax", "Cukai"), "upload": ("Upload documents", "Muat naik dokumen")}


def _more_sheet(active):
    links = "".join(
        f'<a href="{key}.html"{" aria-current=" + chr(34) + "page" + chr(34) if key == active else ""}>{_NAV_ICONS[key]}'
        f'<span data-i18n data-en="{esc(en)}" data-ms="{esc(ms)}">{esc(en)}</span></a>'
        for key, (en, ms) in _MORE_PAGES.items())
    return f"""<dialog id="more-dlg" aria-labelledby="more-title">
  <div class="more-head"><h2 id="more-title" data-i18n data-en="More" data-ms="Lagi">More</h2>
    <button type="button" class="more-x" id="more-x" data-i18n data-i18n-target="ariaLabel" data-en="Close" data-ms="Tutup" aria-label="Close"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>
  <div class="more-links">{links}</div>
  <div class="more-set"><span data-i18n data-en="Theme" data-ms="Tema">Theme</span>{_THEME_TOGGLE}</div>
  <div class="more-set"><span data-i18n data-en="Language" data-ms="Bahasa">Language</span>{_LANG_TOGGLE}</div>
</dialog>"""


def app_shell(active, title, subtitle, body_html, extra_head=""):
    """title/subtitle: (english, malay) tuples - EN is baked as the literal
    default content (default language = EN, zero FOUC for first-time
    visitors), MS lives in data-ms for the toggle. See LANG_JS_HEAD/BODY."""
    title_en, title_ms = title
    sub_en, sub_ms = subtitle

    _SHORT = {"overview": ("Home", "Utama"), "yearly": ("Year", "Tahun"), "monthly": ("Month", "Bulan"),
              "profile": ("Net worth", "Nilai bersih"), "transactions": ("Transactions", "Transaksi"), "tax": ("Tax", "Cukai"), "upload": ("Upload", "Hantar"), "map": ("Map", "Peta"), "patterns": ("Habits", "Corak")}

    def link(href, label, key):
        short = _SHORT[key]
        cls = " ".join(c for c in ("active" if key == active else "", "nav-2" if key in _MORE_PAGES else "") if c)
        label_en, label_ms = label
        current = ' aria-current="page"' if key == active else ""
        return (f'<a class="{cls}" href="{href}"{current}>{_NAV_ICONS[key]}'
                f'<span class="nl-long" data-i18n data-en="{esc(label_en)}" data-ms="{esc(label_ms)}">{esc(label_en)}</span>'
                f'<span class="nl-short" aria-hidden="true" data-i18n data-en="{esc(short[0])}" data-ms="{esc(short[1])}">{esc(short[0])}</span></a>')

    tab = f"{esc(OWNER)}: " if OWNER else ""
    owner_html = f'<div class="brand-owner" data-user>{esc(OWNER)}</div>' if OWNER else ""
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" data-i18n data-i18n-target="content"
      data-en="Personal finance records: transactions, categories and net worth."
      data-ms="Rekod kewangan peribadi: transaksi, kategori dan nilai bersih."
      content="Personal finance records: transactions, categories and net worth.">
<meta name="robots" content="noindex, nofollow">
<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">
<meta name="theme-color" content="#ffffff">
<link rel="icon" type="image/png" href="icon-192.png">
<link rel="apple-touch-icon" href="icon-192.png">
<meta name="mobile-web-app-capable" content="yes">
<script>if('serviceWorker' in navigator)window.addEventListener('load',function(){{navigator.serviceWorker.register('sw.js').catch(function(){{}})}})</script>
<title data-i18n data-en="{tab}{esc(title_en)} - Financial Tracker" data-ms="{tab}{esc(title_ms)} - Financial Tracker">{tab}{esc(title_en)} - Financial Tracker</title>
<link rel="preload" href="fonts/dm-sans-latin-wght.woff2" as="font" type="font/woff2" crossorigin>
<script>{_LOST_JS}</script>
<link rel="stylesheet" href="{APP_CSS}" onerror="ftLost()">
<script src="{APP_JS}" onerror="ftLost()"></script>
<script>{_who_js()}</script>
<script async src="api/entries.js" onload="ftEntriesReady()" onerror="ftEntriesReady()"></script>
<script type="speculationrules">{_PREFETCH}</script>
<script>try{{if(localStorage.getItem('ftPrivacy')==='1')document.documentElement.classList.add('privacy')}}catch(e){{}}</script>
{extra_head}
</head>
<body>
<div class="lang-bar">
{_THEME_TOGGLE}  <div class="lang-toggle" role="group" aria-label="Privacy">
    <button type="button" class="lang-btn icon-btn" id="privacy-btn" aria-pressed="false" data-i18n data-i18n-target="ariaLabel" data-en="Hide amounts" data-ms="Sorok amaun" aria-label="Hide amounts" title="Hide amounts"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" class="ic-eye"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"/></svg><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" class="ic-eye-off"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM4 4l16 16"/></svg></button>
  </div>
{_LANG_TOGGLE}</div>
<div class="app-shell">
  <aside class="app-sidebar">
    <div class="brand"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="3" y="13" width="4.5" height="8" rx="1.2" opacity=".55"/><rect x="9.75" y="8" width="4.5" height="13" rx="1.2" opacity=".8"/><rect x="16.5" y="3" width="4.5" height="18" rx="1.2"/></svg>Financial Tracker</div>
    {owner_html}<div class="brand-sub" data-i18n data-en="Personal finance dashboard" data-ms="Dashboard kewangan peribadi">Personal finance dashboard</div>
    <nav>
      {link("index.html", ("Overview", "Ringkasan"), "overview")}
      {link("yearly.html", ("Yearly expenses", "Perbelanjaan tahunan"), "yearly")}
      {link("monthly.html", ("Monthly expenses", "Perbelanjaan bulanan"), "monthly")}
      {link("transactions.html", ("Transactions", "Transaksi"), "transactions")}
      {link("profile.html", ("Net worth", "Nilai bersih"), "profile")}
      {link("patterns.html", ("Patterns", "Corak belanja"), "patterns")}
      {link("map.html", ("Fuel & toll map", "Peta minyak & tol"), "map")}
      {link("tax.html", ("Tax", "Cukai"), "tax")}
      {link("upload.html", ("Upload documents", "Muat naik dokumen"), "upload")}
      <button type="button" id="nav-more" class="{'active' if active in _MORE_PAGES else ''}" aria-haspopup="dialog">{_MORE_ICON}<span data-i18n data-en="More" data-ms="Lagi">More</span></button>
    </nav>
    <div class="sidebar-foot" data-i18n data-en="Your data is private. Only the map images come from OpenStreetMap." data-ms="Data ini peribadi. Hanya gambar peta datang dari OpenStreetMap.">Your data is private. Only the map images come from OpenStreetMap.</div>
  </aside>
  <main class="app-main">
    <h1 data-i18n data-en="{esc(title_en)}" data-ms="{esc(title_ms)}">{esc(title_en)}</h1>
    <div class="sub" data-i18n data-en="{esc(sub_en)}" data-ms="{esc(sub_ms)}">{esc(sub_en)}</div>
    {body_html}
  </main>
</div>
{_more_sheet(active)}
<div id="viz-tooltip"></div>
<script src="{END_JS}" onerror="ftLost()"></script>
<div id="page-end" hidden></div>
</body>
</html>
"""


CAT_ICONS_JS = _asset("cat_icons.js")

ENTRIES_JS = _asset("entries.js")

ALIGN_JS = _asset("align.html")

# Pages are fetched when the pointer rests on a menu link or a finger touches it, so the click only has to draw them.
_PREFETCH = json.dumps({"prefetch": [{"eagerness": "moderate", "where": {"and": [
    {"href_matches": "/*"}, {"not": {"href_matches": "/api/*"}}, {"not": {"href_matches": "/receipts/*"}}]}}]})

# A shared file did not arrive (weak signal, or a page kept from before an update): load again once, then say so plainly.
_LOST_JS = """function ftLost(){var k='ftLost',t=0;try{t=+sessionStorage.getItem(k);sessionStorage.setItem(k,Date.now())}catch(e){t=Date.now()}
if(Date.now()-t>15000){location.reload();return}
document.documentElement.innerHTML='<body style="font:16px/1.5 system-ui;margin:15vh auto;max-width:20rem;padding:0 1rem"><p>Page tak dapat dibuka penuh. Semak internet, kemudian cuba lagi.</p><p lang="en">The page could not load fully. Check your internet and try again.</p><p><a href="">Cuba lagi / Try again</a></p>'}"""

APP_CSS = shared("app.css", BASE_CSS)
APP_JS = shared("app.js", LANG_JS_HEAD, CAT_ICONS_JS, ENTRIES_JS)
END_JS = shared("end.js", TOOLTIP_JS, LANG_JS_BODY, ALIGN_JS)
DASHBOARD_JS = shared("dashboard.js", _asset("dashboard.js"))
PATTERNS_JS = shared("patterns.js", _asset("patterns.js"))
MAP_JS = shared("map.js", _asset("map.js"))


def ranked_bars(items, negative=False, max_v=None, color=None):
    """items: list of (label_en, label_ms, value) or (..., value, as_at).
    One hue, ranked largest-first, hover tooltip, rounded 4px data-end (via
    CSS), value at the tip. Used for server-rendered pages (profile).
    label_en/label_ms differ only for the handful of app-assigned snapshot
    names (ASNB/KWSP/etc, see _label_pair()) - raw bank/account source
    names are identical in both and just pass through unchanged.
    max_v: skala bersama (bar antara beberapa panggilan boleh dibandingkan);
    color: token warna isian (cth var(--cat-1)), lalai = warna bar biasa."""
    if not items:
        return "<div class='note' data-i18n data-en=\"No data.\" data-ms=\"Tiada data.\">No data.</div>"
    items = sorted(items, key=lambda it: -it[2])
    max_v = max_v or max(it[2] for it in items) or 1
    out = []
    for it in items:
        label_en, label_ms, value = mask_acct(it[0]), mask_acct(it[1]), it[2]
        as_at = it[3] if len(it) > 3 else None
        pct = max(value / max_v * 100, 1.5)
        cls = "neg" if negative else ""
        fill = f";background:{color}" if color else ""
        tooltip_en = f"{label_en}: RM {value:,.2f}" + (f" (as at {as_at})" if as_at else "")
        tooltip_ms = f"{label_ms}: RM {value:,.2f}" + (f" (setakat {as_at})" if as_at else "")
        out.append(
            f'<div class="bar-row"><div class="bar-label" data-i18n data-en="{esc(label_en)}" '
            f'data-ms="{esc(label_ms)}" title="{esc(label_en)}">{esc(label_en)}</div>'
            f'<div class="bar-track"><div class="bar-fill {cls}" style="width:{pct:.1f}%{fill}" '
            f'data-tooltip-en="{esc(tooltip_en)}" data-tooltip-ms="{esc(tooltip_ms)}" '
            f'data-tooltip="{esc(tooltip_en)}"></div></div>'
            f'<div class="bar-amount">RM&nbsp;{value:,.2f}</div></div>'
        )
    return "\n".join(out)
