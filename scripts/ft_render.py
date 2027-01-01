"""Penjana dashboard HTML + net worth/runway/recurring (dipecah dari process_statements.py)."""
import csv
import json
import os
import re
from pathlib import Path

import pdfplumber

from ft_paths import CODE, PROFILE
from ft_core import DASHBOARD_PATH, HISTORY_PATH, MAP_PATH, PATTERNS_PATH, INCOME_CATEGORIES, LIABILITY_SOURCE_HINTS, MONTHLY_PATH, NET_WORTH_HISTORY_PATH, NET_WORTH_PATH, PARSED_DIR, PROFILE_PATH, ROOT, TAX_PATH, TRANSACTIONS_PATH, UPLOAD_PATH, YEARLY_PATH, load_categories, load_category_groups, PAYSLIP_DEDUCTIONS_PATH, PAYSLIP_MANUAL_PATH, TAX_HISTORY_PATH
import ft_geo
from viz_common import HELPER, DASHBOARD_JS, app_shell, esc, mask_acct, ranked_bars, smart_title, to_json

def _income_tax_map():
    """{kategori pendapatan: {status, note, note_en, source}} dari categories.json.
    Status: taxable / exempt / mixed / review. Paparan sahaja (page Tax)."""
    _, categories = load_categories()
    return {k: v["income_tax"] for k, v in categories.items() if isinstance(v, dict) and v.get("income_tax")}


def _tax_relief_map():
    """{kategori: [tag tax_relief]} dari categories.json - cuma kategori yg ada tag.
    Metadata paparan sahaja (Yearly Expenses), tak mempengaruhi categorize()."""
    _, categories = load_categories()
    return {k: v["tax_relief"] for k, v in categories.items() if isinstance(v, dict) and v.get("tax_relief")}


def _tax_rules():
    """tax_rules.json -> peraturan pelepasan LHDN ikut YA (siling, kumpulan, tetingkap tarikh). {} kalau fail tiada."""
    p = CODE / "tax_rules.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))




def _payslip_deductions():
    """Potongan gaji drpd payslip dlm statements/parsed/: KWSP pekerja, PERKESO pekerja,
    zakat potongan gaji. Gaji dalam ledger ialah gaji BERSIH, jadi potongan ni TAK ada dalam
    transaksi - tapi relevan utk pelepasan/rebat cukai. Nyahduplikasi ikut no. payslip
    (PY-PY-xxxx; fail bonus/INFO_ boleh jadi salinan sama). Tulis payslip_deductions.csv (gitignored)
    + return {tahun: {kwsp, perkeso, zakat, payslips}}."""
    import glob
    seen, rows = set(), []
    paths = sorted({f for g in PROFILE["payslip"]["globs"] for f in glob.glob(str(PARSED_DIR / g))})
    num = r"([\d,]+\.\d{2})"
    for p in paths:
        try:
            with pdfplumber.open(p) as pdf:
                text = pdf.pages[0].extract_text() or ""
        except Exception as exc:  # fail rosak/berkunci tanpa password - jangan crash seluruh dashboard
            print(f"Payslip {Path(p).name}: tak boleh dibaca utk potongan ({type(exc).__name__}) - dilangkau.")
            continue
        sn = re.search(r"PY-PY-\d+", text)
        d = re.search(r"PAYMENT DATE\s*:\s*(\d{2})/(\d{2})/(\d{4})", text)
        if not sn or not d or sn.group(0) in seen:
            continue
        seen.add(sn.group(0))
        def pick(pattern):
            m = re.search(pattern, text)
            return float(m.group(1).replace(",", "")) if m else 0.0
        rows.append({
            "payslip_no": sn.group(0), "payment_date": f"{d.group(3)}-{d.group(2)}-{d.group(1)}",
            "kwsp_employee": pick(r"KWSP PEKERJA\s+" + num),
            "perkeso_employee": pick(r"CARUMAN PERKESO AKTA 4-PEKERJA\s+" + num),
            "zakat_salary": pick(r"PUSAT PUNGUTAN ZAKAT\s+" + num),
            "pcb": pick(r"CUKAI PENDAPATAN-PCB\s+" + num),
            "source_file": Path(p).name,
        })
    # Payslip SCAN (imej, tiada teks) tak boleh dibaca skrip - nilai ditranskrip manual dlm
    # payslip_deductions_manual.csv (gitignored, ruj. sama format) dan digabung di sini.
    if PAYSLIP_MANUAL_PATH.exists():
        with open(PAYSLIP_MANUAL_PATH, encoding="utf-8") as mf:
            for r in csv.DictReader(mf):
                if r["payslip_no"] in seen:
                    continue
                seen.add(r["payslip_no"])
                rows.append({k: (float(v) if k in ("kwsp_employee", "perkeso_employee", "zakat_salary", "pcb") else v) for k, v in r.items()})
    rows.sort(key=lambda r: r["payment_date"])
    with open(PAYSLIP_DEDUCTIONS_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["payslip_no", "payment_date", "kwsp_employee", "perkeso_employee", "zakat_salary", "pcb", "source_file"])
        w.writeheader()
        w.writerows(rows)
    by_year = {}
    for r in rows:
        y = by_year.setdefault(r["payment_date"][:4], {"kwsp": 0.0, "perkeso": 0.0, "zakat": 0.0, "pcb": 0.0, "payslips": 0})
        y["kwsp"] += r["kwsp_employee"]; y["perkeso"] += r["perkeso_employee"]
        y["zakat"] += r["zakat_salary"]; y["pcb"] += r["pcb"]; y["payslips"] += 1
    return {y: {k: round(v, 2) for k, v in d.items()} for y, d in by_year.items()}




def _receipt_links(rows):
    """receipts/index.json (dijana scripts/organize_receipts.py) = {txn_id: [fail,...]}. Tukar ke
    {kunci: [laluan]} - kunci SAMA dgn kunci tanda resit dlm JS: tarikh|deskripsi|amaun. Fail tiada -> {}."""
    idx_path = ROOT / "receipts" / "index.json"
    if not idx_path.exists():
        return {}
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    out = {}
    for r in rows:
        files = idx.get(r["txn_id"])
        if files:
            key = f'{r["date"]}|{r["description_clean"]}|{float(r["money_out"]):.2f}'
            out[key] = [f"receipts/{p}" for p in files]
    return out


def _tax_history_payload():
    """Ringkasan drpd tax_history.json (dijana scripts/tax_history.py) utk paparan Yearly Expenses.
    Cuma medan angka + nama pelepasan - TIADA IC/TIN/maklumat pasangan. Kosong kalau fail tiada."""
    if not TAX_HISTORY_PATH.exists():
        return {}
    data = json.loads(TAX_HISTORY_PATH.read_text(encoding="utf-8"))
    out = {}
    for ta, y in data.items():
        entry = {}
        be = y.get("be")
        if be:
            entry["be"] = {
                "income": be.get("jumlah_pendapatan"), "chargeable": be.get("pendapatan_bercukai"),
                "tax_before": be.get("jumlah_cukai_pendapatan"), "zakat_rebate": be.get("zakat_rebat"),
                "payable": be.get("cukai_kena_dibayar"), "reliefs_total": be.get("jumlah_pelepasan"),
                "check_ok": be.get("check_ok"),
                "reliefs": [{"ms": r["ms"], "en": r["en"], "claimed": r["claimed"]}
                            for r in be.get("reliefs", {}).values() if r["claimed"]],
            }
        ec = y.get("ec")
        if ec:
            entry["ec"] = {k: ec.get(k) for k in ("pendapatan_boleh_dicukai", "kwsp_pekerja", "perkeso_pekerja", "zakat_potongan_gaji", "pcb")}
        zk = y.get("zakat")
        if zk:
            entry["zakat"] = {"salary": zk.get("salary"), "other": zk.get("other"), "total": zk.get("total")}
        if entry:
            out[ta] = entry
    return out


def _ym_text(ym, malay):
    """'2025-11' -> 'Nov 2025' (empty stays empty)."""
    if not ym:
        return ""
    names = "Jan Feb Mac Apr Mei Jun Jul Ogo Sep Okt Nov Dis" if malay else "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec"
    return f"{names.split()[int(ym[5:7]) - 1]} {ym[:4]}"


def _txn_data_js(rows, extra=None):
    # Positional arrays, bukan objek {key: value} - elak ulang nama field
    # ribuan kali dalam JSON (~2000+ baris), supaya fail HTML kekal bawah had
    # saiz pane preview (data: URL tool ni gagal muat fail besar - diuji ~500KB+).
    # Urutan: [tarikh, kategori, masuk, keluar, deskripsi, pindahan_sendiri]
    txn_payload = [[
        r["date"], r["category"], round(float(r["money_in"]), 4), round(float(r["money_out"]), 4),
        r["description_clean"], r["is_self_transfer"] in (True, "True"),
    ] for r in rows]
    return (
        "window.APP_DATA = "
        + to_json({
            "transactions": txn_payload,
            "incomeCategories": sorted(INCOME_CATEGORIES),
            "categoryGroups": load_category_groups(),
            "receiptLinks": _receipt_links(rows),
            **(extra or {}),
        })
        + ";\n"
    )


from viz_common import _asset  # aset HTML/CSS/JS statik di scripts/assets/


_KPI_ROW_HTML = _asset("kpi_row.html")

_TXN_TABLE_HEADER_HTML = _asset("txn_table_header.html")

_ASK_EN = f"tell {esc(HELPER)} what each one was." if HELPER else "tell Claude the correct category so categories.json can be updated."
_ASK_MS = f"beritahu {esc(HELPER)} setiap satu itu untuk apa." if HELPER else "beritahu Claude kategori yang betul supaya categories.json boleh dikemas kini."
_LAIN_LAIN_HTML = f"""
  <h2 id="lain-lain-heading" class="warn" style="display:none"></h2>
  <div class="note warn" id="lain-lain-note" style="display:none" data-i18n
       data-en="These transactions fall under 'Other' because they did not match any keyword. Review them and {_ASK_EN}"
       data-ms="Transaksi ni masuk 'Lain-lain' sebab tak match keyword apa-apa. Semak dan {_ASK_MS}">
    These transactions fall under 'Other' because they did not match any keyword. Review them and {_ASK_EN}
  </div>
  <div class="table-wrap" id="lain-lain-wrap" style="display:none; margin-bottom:24px">
    <table data-table="lain"><thead>{_TXN_TABLE_HEADER_HTML}</thead>
    <tbody id="lain-lain-body"></tbody></table>
  </div>
"""


def _txn_table_html(heading_en, heading_ms):
    return f"""
  <h2 data-i18n data-en="{esc(heading_en)}" data-ms="{esc(heading_ms)}">{esc(heading_en)}</h2>
  <div class="search-row"><input type="text" id="f-search" data-i18n data-i18n-target="placeholder"
    data-en="Search description…" data-ms="Cari deskripsi…" placeholder="Search description…"></div>
  <div class="table-wrap">
    <table data-table="all"><thead>{_TXN_TABLE_HEADER_HTML}</thead>
    <tbody id="all-txn-body"></tbody></table>
  </div>
"""


_YOY_HTML = """
  <div class="tx-card" id="yoy-card">
    <h2 data-i18n data-en="Year by year" data-ms="Tahun demi tahun">Year by year</h2>
    <div class="note" data-i18n data-en="Each year against the one before. Dashed pills are approximate: one of the two years has incomplete bank statements." data-ms="Setiap tahun berbanding tahun sebelumnya. Pil bergaris putus ialah anggaran: salah satu tahun tiada penyata bank penuh.">Each year against the one before. Dashed pills are approximate: one of the two years has incomplete bank statements.</div>
    <div class="table-wrap"><table>
      <thead><tr>
        <th data-i18n data-en="Year" data-ms="Tahun">Year</th>
        <th data-i18n data-en="Income" data-ms="Masuk">Income</th>
        <th data-i18n data-en="Expenses" data-ms="Belanja">Expenses</th>
        <th data-i18n data-en="Net" data-ms="Net">Net</th>
        <th data-i18n data-en="Savings rate" data-ms="Kadar simpanan">Savings rate</th>
      </tr></thead>
      <tbody id="yoy-body"></tbody>
    </table></div>
  </div>
"""


_CAL_HTML = """
  <div class="tx-card" id="cal-card">
    <h2 data-i18n data-en="Spending calendar" data-ms="Kalendar belanja">Spending calendar</h2>
    <div class="note" data-i18n data-en="Each square is one day, shaded from less to more spending (net of refunds, excluding transfers between your own accounts). Days after the newest statement look empty because nothing is recorded yet." data-ms="Setiap petak ialah satu hari, warnanya ikut belanja dari kurang ke lebih (tolak bayar balik, tanpa pindahan antara akaun sendiri). Hari selepas penyata terkini nampak kosong sebab belum direkod.">Each square is one day, shaded from less to more spending (net of refunds, excluding transfers between your own accounts). Days after the newest statement look empty because nothing is recorded yet.</div>
    <div class="pt-wrap" id="cal-wrap"></div>
    <div class="pt-legend"><span data-i18n data-en="Less" data-ms="Kurang">Less</span>
      <i class="pt-cell lv0"></i><i class="pt-cell lv1"></i><i class="pt-cell lv2"></i><i class="pt-cell lv3"></i><i class="pt-cell lv4"></i>
      <span data-i18n data-en="More" data-ms="Lebih">More</span></div>
    <div class="note" id="cal-note"></div>
  </div>
"""


def _split_layout_html(exp_h, exp_note, inc_h, trend_h, trend_note, ids, txn_title, extra_html=""):
    """Susun atur kongsi Overview/Yearly/Monthly: kiri = senarai kategori belanja + pendapatan (klik = tapis),
    kanan = trend (sticky), bawah = jadual transaksi. Setiap argumen teks ialah (en, ms).
    ids = (select, bars_wrap, chart, line_wrap, stat, svg)."""
    sel, bars, chart, linew, stat, svg = ids
    def t(pair):
        return f'data-i18n data-en="{pair[0]}" data-ms="{pair[1]}"'
    return f"""
  <button type="button" class="lain-badge" id="lain-badge" hidden></button>
  <div class="chart-band">
    <div class="tx-card">
      <h2 data-i18n data-en="Where the money went" data-ms="Duit pergi mana">Where the money went</h2>
      <div class="note" data-i18n data-en="Top 6 categories. Click one to see its transactions." data-ms="6 kategori teratas. Klik satu untuk tengok transaksinya.">Top 6 categories. Click one to see its transactions.</div>
      <div id="mix-wrap"></div>
    </div>
    <div class="tx-card">
      <h2 data-i18n data-en="Running net" data-ms="Net terkumpul">Running net</h2>
      <div class="note" id="net-note"></div>
      <div class="trend-chart-wrap" id="net-wrap"><svg id="net-svg" viewBox="0 0 1000 200" preserveAspectRatio="none"></svg></div>
      <div id="net-stat"></div>
    </div>
  </div>
  {extra_html}
  <div class="mo-grid">
    <div class="mo-main">
      <div id="cat-view">
      <section>
        <h2><span {t(exp_h)}>{exp_h[0]}</span><span id="cat-section-period"></span></h2>
        <div class="note" {t(exp_note)}>{exp_note[0]}</div>
        <div class="chip-row grp-tabs" id="grp-tabs" role="group"></div>
        <div class="cat-list" id="expense-cat-list"></div>
      </section>
      <section style="margin-top:28px">
        <h2><span {t(inc_h)}>{inc_h[0]}</span><span id="income-cat-section-period"></span></h2>
        <div class="cat-list" id="income-cat-list"></div>
      </section>
      </div>
      <div id="txn-slot" hidden>
        <div class="txn-back">
          <button type="button" class="fp-btn" id="txn-back"><span aria-hidden="true">&lsaquo;</span> <span data-i18n data-en="All categories" data-ms="Semua kategori">All categories</span></button>
          <span class="tx-pill" id="txn-cat-pill"></span>
        </div>
      </div>
    </div>
    <div class="mo-side">
      <h2 {t(trend_h)}>{trend_h[0]}</h2>
      <div class="note" {t(trend_note)}>{trend_note[0]}</div>
      <select id="{sel}" class="inline-select" style="margin-top:10px"></select>
      <div id="{bars}" style="margin-top:12px">
        <div class="legend">
          <span class="key"><span class="swatch" style="background:var(--series-1)"></span><span data-i18n data-en="Income" data-ms="Masuk">Income</span></span>
          <span class="key"><span class="swatch" style="background:var(--series-2)"></span><span data-i18n data-en="Expense" data-ms="Belanja">Expense</span></span>
        </div>
        <div class="month-chart" id="{chart}" style="margin-top:12px"></div>
      </div>
      <div id="{linew}" style="margin-top:12px; display:none">
        <div class="note" id="{stat}"></div>
        <div class="trend-chart-wrap"><svg id="{svg}" viewBox="0 0 1000 200" preserveAspectRatio="none"></svg></div>
      </div>
    </div>
  </div>

  <div id="txn-home" style="margin-top:32px">
  <div id="txn-block">
  {_txn_table_html(txn_title[0], txn_title[1])}
  {_LAIN_LAIN_HTML}
  </div>
  </div>
"""


_FRESH_ACCT_RE = re.compile(r"^(Maybank|CIMB|BSN|Bank Rakyat|TNG eWallet|Setel)")
_FRESH_FILE_RE = re.compile(r"^(maybank|cimb|bsn|bankrakyat|tng|setel)_(\d{8})_")


def _statement_freshness(rows):
    """Tarikh penyata terakhir per akaun bulanan (dari tarikh dlm nama fail parsed/). Akaun yg penyata terakhirnya >180 hari
    sebelum penyata terbaru dlm data dianggap dorman (cth kad ditutup) dan tak disenaraikan. Dipakai kad 'kesegaran data' di Overview."""
    import datetime
    last = {}
    for r in rows:
        src = r["bank_source"]
        if not _FRESH_ACCT_RE.match(src):
            continue
        m = _FRESH_FILE_RE.match(r["source_file"])
        if not m:
            continue
        d = m.group(2)
        iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        if iso > last.get(src, ""):
            last[src] = iso
    if not last:
        return []
    newest = max(last.values())
    cutoff = (datetime.date.fromisoformat(newest) - datetime.timedelta(days=180)).isoformat()
    return [{"name": mask_acct(k), "last": v} for k, v in sorted(last.items()) if v >= cutoff]


_HOME_HTML = '<div class="narrative" id="hm-say"></div>\n' + _asset("home.html").replace("__EXTRA__", """<details class="fresh" id="freshness" hidden>
    <summary id="fresh-sum"></summary>
    <div class="fresh-list" id="fresh-list"></div>
    <a class="fresh-up" href="upload.html" data-i18n data-en="Upload a statement" data-ms="Muat naik penyata">Upload a statement</a>
  </details>""")


def generate_overview(records_by_id):
    """Home: a short summary of the latest month. Detail lives on the Monthly, Yearly and History pages.
    Only the months it needs are embedded (12 months plus the one before), so the page opens fast on a phone."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    freshness = _statement_freshness(rows)
    if rows:
        last = rows[-1]["date"]
        rows = [r for r in rows if r["date"] >= f"{int(last[:4]) - 1}{last[4:7]}-01"]
    data_js_content = _txn_data_js(rows, {"freshness": freshness})
    body_html = f"""
  {_HOME_HTML}
  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell("overview", ("Overview", "Ringkasan"), ("Transfers between your own accounts are not counted as spending.", "Pindahan akaun sendiri tak dikira dalam belanja."), body_html)
    DASHBOARD_PATH.parent.mkdir(exist_ok=True)
    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


def generate_history(records_by_id):
    """Last 12 months and the full history (linked from Home and the Yearly page)."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows, {"freshness": _statement_freshness(rows)})

    body_html = f"""
  <div class="chip-row" id="ov-range" role="group" aria-label="Period"></div>
  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}
  <details class="fresh" id="freshness" hidden>
    <summary id="fresh-sum"></summary>
    <div class="fresh-list" id="fresh-list"></div>
    <a class="fresh-up" href="upload.html" data-i18n data-en="Upload a statement" data-ms="Muat naik penyata">Upload a statement</a>
  </details>

  {_split_layout_html(
      ("Expenses by category", "Duit keluar ikut kategori"),
      ("For the selected period, ranked by amount. Click a row to see its transactions beside the trend.",
       "Untuk tempoh dipilih, disusun ikut amaun. Klik baris untuk tengok transaksinya di sebelah trend."),
      ("Income by category", "Duit masuk ikut kategori"),
      ("Monthly Trend", "Trend Bulanan"),
      ("All Categories: full history, income vs expenses by month. Pick a category (or click a row) to see its own trend.",
       "Semua Kategori: sejarah penuh, masuk vs belanja tiap bulan. Pilih kategori (atau klik baris) untuk tengok corak dia sendiri."),
      ("trend-select", "trend-bars-wrap", "month-chart", "trend-line-wrap", "cat-trend-stat", "cat-trend-chart"),
      ("All Transactions", "Semua Transaksi"),
      extra_html=_CAL_HTML)}

  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell(
        "yearly", ("12 Months and History", "12 Bulan dan Sejarah"),
        (
            f"{len(rows)} transactions from {len(set(r['source_file'] for r in rows))} statements. "
            "Self-transfers are not counted as expenses.",
            f"{len(rows)} transaksi dari {len(set(r['source_file'] for r in rows))} statement. "
            "Pindahan akaun sendiri tak dikira dalam belanja.",
        ),
        body_html,
    )
    HISTORY_PATH.parent.mkdir(exist_ok=True)
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


def generate_yearly(records_by_id):
    """Perbelanjaan ikut SATU tahun je (default tahun terkini dalam data) -
    tiada mod "semua tempoh" (tu kat Overview), tiada mod "satu bulan" (tu
    kat Monthly Expenses). Design/struktur sama dgn Monthly Expenses (kad
    atas, graf tengah, senarai bawah - rujuk PROGRESS.md Round 20) - cuma
    filter-bar cuma f-year (tiada f-month), dan "trend" dia ikut BULAN
    dalam tahun tu (bukan hari dalam bulan)."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows, {"taxRelief": _tax_relief_map(), "taxRules": _tax_rules(), "payslipDeductions": _payslip_deductions(), "taxHistory": _tax_history_payload()})

    body_html = f"""
  <div class="ctl-row">
  <div class="chip-row" id="quick-filters"></div>
  <div class="filter-bar">
    <button id="f-prev" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Previous year" data-ms="Tahun sebelum" aria-label="Previous year">&lsaquo;</button>
    <select id="f-year"></select>
    <button id="f-next" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Next year" data-ms="Tahun selepas" aria-label="Next year">&rsaquo;</button>
    <span class="filter-note" id="f-note"></span>
  </div>
  <a class="chip" href="history.html" data-i18n data-en="12 months and history ›" data-ms="12 bulan dan sejarah ›">12 months and history ›</a>
  </div>

  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}

  {_split_layout_html(
      ("Expenses by category", "Duit keluar ikut kategori"),
      ("This year, ranked by amount. Click a row to see its transactions beside the trend.",
       "Tahun ni, disusun ikut amaun. Klik baris untuk tengok transaksinya di sebelah trend."),
      ("Income by category", "Duit masuk ikut kategori"),
      ("Monthly Trend", "Trend Bulanan"),
      ("All Categories: income vs expenses by month, this year. Pick a category (or click a row) to see its own trend.",
       "Semua Kategori: masuk vs belanja tiap bulan, tahun ni. Pilih kategori (atau klik baris) untuk tengok corak dia sendiri."),
      ("trend-select-yearly", "trend-bars-wrap-yearly", "year-month-chart", "trend-line-wrap-yearly", "cat-trend-stat-yearly", "cat-trend-chart-yearly"),
      ("This Year's Transactions", "Transaksi Tahun Ni"),
      extra_html=_YOY_HTML)}

  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell(
        "yearly", ("Yearly Expenses", "Perbelanjaan Tahunan"),
        (
            f"{len(rows)} transactions from {len(set(r['source_file'] for r in rows))} statements. "
            "Defaults to the latest year in the data - navigate with the dropdown or ‹/›.",
            f"{len(rows)} transaksi dari {len(set(r['source_file'] for r in rows))} statement. "
            "Default tahun terkini dalam data - navigasi guna dropdown atau ‹/›.",
        ),
        body_html,
    )
    YEARLY_PATH.parent.mkdir(exist_ok=True)
    with open(YEARLY_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


def generate_tax(records_by_id):
    """Page Cukai (LHDN): apa yg dah di-file (BE/EC), meter claim RM6,000, dan
    petunjuk pelepasan ikut belanja. Satu tahun terpilih (default terkini).
    Semua render logic dlm DASHBOARD_JS (renderTaxFiled/renderClaimCap/
    renderTaxRelief) - page ni cuma sediakan elemen + filter tahun."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows, {"taxRelief": _tax_relief_map(), "taxRules": _tax_rules(), "payslipDeductions": _payslip_deductions(), "taxHistory": _tax_history_payload(), "receiptLinks": _receipt_links(rows), "incomeTax": _income_tax_map()})

    body_html = f"""
  <div id="tax-page-marker" hidden></div>
  <div class="tax-page">
  <details class="tax-disc">
    <summary data-i18n data-en="Not tax advice. Guide built from your own documents. Sources and limits" data-ms="Bukan nasihat cukai. Panduan daripada dokumen awak sendiri. Sumber dan had">Not tax advice. Guide built from your own documents. Sources and limits</summary>
    <div class="tax-disc-body">
    <p class="priv" style="margin:0 0 8px;font-size:13px" data-i18n
       data-en="This page is a personal record-keeping guide built automatically from your own documents. It is NOT tax advice and NOT an official LHDN calculation. Caps and relief groups follow LHDN's table for each year of assessment (YA 2019 to 2025 checked on hasil.gov.my on 4 Dec 2026 and kept in tax_rules.json); a year not recorded yet, such as YA 2026, uses the latest recorded year. Some YA rules, such as the extra RM2,500 for a PC, smartphone or tablet in YA 2021, should be confirmed in that year's Form BE notes. New YA 2026 items (tourism entrance fees, CCTV / food waste grinder, day-care and transit centres, NPRA vaccines) follow LHDN Public Ruling No. 5/2026 (4 Nov 2026); other YA 2026 changes are not verified. Matching a category to a relief is only a suggestion: not every item qualifies and official receipts are required. Your official figures are your Form EC (employer) and the LHDN assessment. Confirm with LHDN or a licensed tax agent before you file in MyTax (e-Filing)."
       data-ms="Page ni panduan rekod peribadi yang dijana auto daripada dokumen awak sendiri. Ia BUKAN nasihat cukai dan BUKAN pengiraan rasmi LHDN. Had dan kumpulan pelepasan ikut jadual LHDN bagi setiap tahun taksiran (YA 2019 hingga 2025 disemak di hasil.gov.my pada 4 Dis 2026 dan disimpan dalam tax_rules.json); tahun yang belum direkod, seperti YA 2026, guna tahun terkini yang direkod. Sesetengah peraturan YA, seperti tambahan RM2,500 untuk PC, telefon pintar atau tablet YA 2021, patut disahkan dalam nota Borang BE tahun itu. Item baru YA 2026 (fi masuk pelancongan, CCTV / mesin rincih sisa makanan, pusat jagaan harian dan transit, vaksin NPRA) ikut Ketetapan Umum LHDN No. 5/2026 (4 Nov 2026); perubahan YA 2026 lain belum disahkan. Padanan kategori kepada pelepasan hanya cadangan: bukan semua item layak dan resit rasmi diperlukan. Angka rasmi awak ialah Borang EC (majikan) dan penilaian LHDN. Sahkan dengan LHDN atau ejen cukai berlesen sebelum failkan di MyTax (e-Filing).">This page is a personal record-keeping guide built automatically from your own documents. It is NOT tax advice and NOT an official LHDN calculation. Caps and relief groups follow LHDN's table for each year of assessment (YA 2019 to 2025 checked on hasil.gov.my on 4 Dec 2026 and kept in tax_rules.json); a year not recorded yet, such as YA 2026, uses the latest recorded year. Some YA rules, such as the extra RM2,500 for a PC, smartphone or tablet in YA 2021, should be confirmed in that year's Form BE notes. New YA 2026 items (tourism entrance fees, CCTV / food waste grinder, day-care and transit centres, NPRA vaccines) follow LHDN Public Ruling No. 5/2026 (4 Nov 2026); other YA 2026 changes are not verified. Matching a category to a relief is only a suggestion: not every item qualifies and official receipts are required. Your official figures are your Form EC (employer) and the LHDN assessment. Confirm with LHDN or a licensed tax agent before you file in MyTax (e-Filing).</p>

    <div style="font-size:13px;font-weight:600;margin:8px 0 4px" data-i18n data-en="Sources (Lembaga Hasil Dalam Negeri Malaysia)" data-ms="Sumber (Lembaga Hasil Dalam Negeri Malaysia)">Sources (Lembaga Hasil Dalam Negeri Malaysia)</div>
    <ul style="margin:0;padding-left:20px;font-size:13px;line-height:1.6">
      <li><a href="https://www.hasil.gov.my/en/individu/pelepasan-cukai/" target="_blank" rel="noopener noreferrer" data-i18n data-en="LHDN: Individual tax reliefs (tables by year of assessment, rebates, zakat and donations)" data-ms="LHDN: Pelepasan cukai individu (jadual ikut tahun taksiran, rebat, zakat dan derma)">LHDN: Individual tax reliefs (tables by year of assessment, rebates, zakat and donations)</a></li>
      <li><a href="https://www.hasil.gov.my/wp-content/uploads/20261104-PR-5_Taxation-Of-A-Resident-Individualpart-I-Gifts-Or-Contributions-And-Allowable-Deductions.pdf" target="_blank" rel="noopener noreferrer" data-i18n data-en="LHDN Public Ruling No. 5/2026 (4 Nov 2026): resident individual reliefs, YA 2026 changes" data-ms="Ketetapan Umum LHDN No. 5/2026 (4 Nov 2026): pelepasan individu pemastautin, perubahan YA 2026">LHDN Public Ruling No. 5/2026 (4 Nov 2026): resident individual reliefs, YA 2026 changes</a></li>
      <li><a href="https://www.hasil.gov.my/en/individu/" target="_blank" rel="noopener noreferrer" data-i18n data-en="LHDN: Individual portal (exempt income, filing guides)" data-ms="LHDN: Portal individu (pendapatan dikecualikan, panduan pemfailan)">LHDN: Individual portal (exempt income, filing guides)</a></li>
      <li data-i18n data-en="LHDN Public Ruling No. 5/2019 (employment income: travel/petrol/toll, parking and meal allowances) - search 'Public Ruling 5/2019' on hasil.gov.my" data-ms="Ketetapan Umum LHDN No. 5/2019 (pendapatan pekerjaan: perjalanan/petrol/tol, parkir dan elaun makan) - cari 'Public Ruling 5/2019' di hasil.gov.my">LHDN Public Ruling No. 5/2019 (employment income: travel/petrol/toll, parking and meal allowances) - search 'Public Ruling 5/2019' on hasil.gov.my</li>
      <li data-i18n data-en="Your own documents: Form EC (employer), Form BE and official zakat statements" data-ms="Dokumen awak sendiri: Borang EC (majikan), Borang BE dan penyata zakat rasmi">Your own documents: Form EC (employer), Form BE and official zakat statements</li>
    </ul>
    <div class="note" data-i18n data-en="Links checked 3 Dec 2026. LHDN may reorganise its website; if a link moves, search the title on hasil.gov.my." data-ms="Pautan disemak 3 Dis 2026. LHDN mungkin ubah susunan laman web; kalau pautan berubah, cari tajuk di hasil.gov.my.">Links checked 3 Dec 2026. LHDN may reorganise its website; if a link moves, search the title on hasil.gov.my.</div>
    </div>
  </details>
  <div class="ctl-row">
  <div class="chip-row" id="quick-filters"></div>
  <div class="filter-bar">
    <button id="f-prev" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Previous year" data-ms="Tahun sebelum" aria-label="Previous year">&lsaquo;</button>
    <select id="f-year" aria-label="Year"></select>
    <button id="f-next" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Next year" data-ms="Tahun selepas" aria-label="Next year">&rsaquo;</button>
    <span class="filter-note" id="f-note"></span>
  </div>
  </div>

  <div class="kpi-row kpi-hero-row tax-sum" id="tax-sum">
    <div class="kpi hero th-card">
      <div class="label" data-i18n data-en="Relief you can claim today" data-ms="Pelepasan yang boleh dituntut hari ni">Relief you can claim today</div>
      <div class="value amt" id="th-now">-</div>
      <div class="th-sub priv" id="th-sub"></div>
      <div class="th-meter" id="th-meter" role="img" hidden><span class="th-m-now" id="th-m-now"></span><span class="th-m-pot" id="th-m-pot"></span></div>
      <div class="tx-legend th-leg" id="th-leg" hidden>
        <span><i class="tx-sw th-m-now"></i><span data-i18n data-en="Backed by receipts" data-ms="Disokong resit">Backed by receipts</span> <b class="priv" id="th-l-now"></b></span>
        <span><i class="tx-sw th-m-pot"></i><span data-i18n data-en="Still to find" data-ms="Masih perlu dicari">Still to find</span> <b class="priv" id="th-l-pot"></b></span>
      </div>
      <ul class="th-checks" id="th-checks"></ul>
    </div>
  </div>
  <section class="tx-card" id="tax-est">
    <h2 id="tax-est-title" data-i18n data-en="Tax estimate" data-ms="Anggaran cukai">Tax estimate</h2>
    <div class="note" data-i18n
         data-en="How much income tax you would owe, from LHDN's published resident rates and the reliefs in the Filing pack below. Estimate only, not an official LHDN calculation."
         data-ms="Berapa cukai pendapatan yang awak kena bayar, ikut kadar penduduk LHDN dan relief dalam Filing pack di bawah. Anggaran sahaja, bukan pengiraan rasmi LHDN.">How much income tax you would owe, from LHDN's published resident rates and the reliefs in the Filing pack below. Estimate only, not an official LHDN calculation.</div>
    <div class="te-in">
      <label for="te-salary" data-i18n data-en="What if my gross salary is (RM a month)" data-ms="Kalau gaji kasar saya (RM sebulan)">What if my gross salary is (RM a month)</label>
      <input id="te-salary" type="number" inputmode="decimal" min="0" step="100">
    </div>
    <div class="note" id="te-src"></div>
    <div class="te-t" id="te-table" role="table"></div>
    <div class="te-notes" id="te-notes"></div>
    <details class="te-how">
      <summary data-i18n data-en="How it is calculated" data-ms="Cara ia dikira">How it is calculated</summary>
      <ol class="note">
        <li data-i18n data-en="Income minus relief = taxable income. Relief = the automatic individual relief plus the reliefs in the Filing pack (solid = backed by receipts today)." data-ms="Pendapatan tolak relief = pendapatan bercukai. Relief = relief individu automatik tambah relief dalam Filing pack (penuh = disokong resit hari ni).">Income minus relief = taxable income. Relief = the automatic individual relief plus the reliefs in the Filing pack (solid = backed by receipts today).</li>
        <li data-i18n data-en="Tax comes from LHDN's progressive table for that year of assessment (hasil.gov.my, kept in tax_rules.json)." data-ms="Cukai datang daripada jadual progresif LHDN bagi tahun taksiran itu (hasil.gov.my, disimpan dalam tax_rules.json).">Tax comes from LHDN's progressive table for that year of assessment (hasil.gov.my, kept in tax_rules.json).</li>
        <li data-i18n data-en="Rebates come off the tax: the individual rebate when taxable income is at or below its ceiling, then zakat paid, never below zero." data-ms="Rebat ditolak daripada cukai: rebat individu bila pendapatan bercukai di bawah atau sama dengan siling, kemudian zakat dibayar, tak pernah bawah sifar.">Rebates come off the tax: the individual rebate when taxable income is at or below its ceiling, then zakat paid, never below zero.</li>
        <li data-i18n data-en="PCB already deducted (Form EC) is subtracted to show what is left to pay or get back." data-ms="PCB yang dah dipotong (Borang EC) ditolak untuk tunjuk baki kena bayar atau dapat balik.">PCB already deducted (Form EC) is subtracted to show what is left to pay or get back.</li>
      </ol>
    </details>
  </section>
  <section class="tx-card fp-card" id="filing-pack">
    <h2 data-i18n data-en="Filing pack" data-ms="Filing pack">Filing pack</h2>
    <div class="note" data-i18n
         data-en="Your reliefs grouped the way LHDN caps them. Spend is an upper limit: tick Qualifies only for items that meet LHDN rules. Guide only, not tax advice."
         data-ms="Pelepasan awak dikumpul ikut had LHDN. Belanja ialah siling: tanda Layak hanya untuk item yang menepati syarat LHDN. Panduan sahaja, bukan nasihat cukai.">Your reliefs grouped the way LHDN caps them. Spend is an upper limit: tick Qualifies only for items that meet LHDN rules. Guide only, not tax advice.</div>
    <div class="tx-legend fp-leg">
      <span><i class="tx-sw tx-fill-now"></i><span data-i18n data-en="Solid: claimable with receipts today" data-ms="Penuh: boleh dituntut dgn resit hari ni">Solid: claimable with receipts today</span></span>
      <span><i class="tx-sw tx-fill-pot"></i><span data-i18n data-en="Light: potential if the missing receipts are found" data-ms="Cerah: potensi kalau resit yang belum ada dijumpai">Light: potential if the missing receipts are found</span></span>
      <span data-i18n data-en="Full bar = the yearly cap" data-ms="Bar penuh = had tahunan">Full bar = the yearly cap</span>
    </div>
    <div class="fp-actions" id="fp-actions">
      <button type="button" class="fp-btn" id="fp-csv" data-i18n data-en="Download CSV" data-ms="Muat turun CSV">Download CSV</button>
      <button type="button" class="fp-btn" id="fp-print" data-i18n data-en="Print or save as PDF" data-ms="Cetak atau simpan PDF">Print or save as PDF</button>
    </div>
    <div id="fp-body"></div>
  </section>
  <section class="tx-card" id="receipt-section">
    <h2 data-i18n data-en="Receipts to find" data-ms="Resit untuk dicari">Receipts to find</h2>
    <div class="note" data-i18n
         data-en="Candidates only: expenses in categories that may qualify for LHDN relief. Tick the ones where you kept the receipt (ticks are shared between your devices). Rows from a receipt are ticked automatically. Rent is hidden; zakat and donations stay."
         data-ms="Calon sahaja: belanja dalam kategori yang mungkin layak pelepasan LHDN. Tandakan yang awak simpan resit (tanda dikongsi antara peranti awak). Baris dari resit ditanda auto. Sewa disembunyikan; zakat dan derma kekal.">
      Candidates only: expenses in categories that may qualify for LHDN relief. Tick the ones where you kept the receipt (ticks are shared between your devices). Rows from a receipt are ticked automatically. Rent is hidden; zakat and donations stay.
  </div>
    <div class="chip-row" style="margin-top:12px">
      <button type="button" class="chip active" id="rc-missing">-</button>
      <button type="button" class="chip" id="rc-all">-</button>
      <select id="rc-relief" class="inline-select" aria-label="Relief type" data-i18n data-i18n-target="ariaLabel" data-en="Relief type" data-ms="Jenis pelepasan"></select>
    </div>
    <div class="note" id="rc-sync" role="status"></div>
    <div class="note" id="rc-summary"></div>
    <div id="rc-groups" style="margin-top:8px"></div>
  </section>

    <section class="tx-card">
      <h2 id="claim-cap-title" data-i18n data-en="Travel claim cap" data-ms="Had claim perjalanan">Travel claim cap</h2>
      <div class="note" id="claim-cap-note"></div>
      <div id="claim-cap-bar" class="tx-track tx-track-lg" role="img" aria-label="Claim vs RM6,000 cap"><div id="claim-cap-fill" class="tx-fill"></div></div>
      <div class="note" id="claim-cap-warn" style="margin-top:8px; font-weight:600"></div>
      <details class="tx-more"><summary data-i18n data-en="How it is counted" data-ms="Cara dikira">How it is counted</summary>
        <div class="note" data-i18n data-en="LHDN PR 5/2019. Counts mileage, petrol and toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only."
             data-ms="LHDN PR 5/2019. Kira mileage, petrol dan tol sahaja. Elaun makan (ikut kadar bertulis majikan) dan parkir dikecualikan berasingan, jadi tak dikira. Panduan sahaja.">LHDN PR 5/2019. Counts mileage, petrol and toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only.</div>
      </details>
    </section>
  <div class="tx-grid">
      <section class="tx-card">
        <h2 id="zakat-title" data-i18n data-en="Zakat: paid vs claimed" data-ms="Zakat: dibayar vs dituntut">Zakat: paid vs claimed</h2>
        <div class="note" data-i18n
             data-en="Paid = official zakat statements. Claimed = Form BE. A difference only changes tax if tax is still payable after other rebates."
             data-ms="Dibayar = penyata zakat rasmi. Dituntut = Borang BE. Beza hanya ubah cukai kalau masih ada cukai kena dibayar selepas rebat lain.">
          Paid = official zakat statements. Claimed = Form BE. A difference only changes tax if tax is still payable after other rebates.
        </div>
        <div class="tx-legend fp-leg">
          <span><i class="tx-sw tx-fill-now"></i><span data-i18n data-en="Solid: claimed in Form BE" data-ms="Penuh: dituntut dlm Borang BE">Solid: claimed in Form BE</span></span>
          <span><i class="tx-sw tx-fill-pot"></i><span data-i18n data-en="Striped: paid but not claimed" data-ms="Belang: dibayar tapi belum dituntut">Striped: paid but not claimed</span></span>
          <span data-i18n data-en="Full bar = zakat paid" data-ms="Bar penuh = zakat dibayar">Full bar = zakat paid</span>
        </div>
        <div class="tx-list" id="zakat-bars"></div>
      </section>
    <section class="tx-card">
      <h2 id="income-tax-title" data-i18n data-en="Income: taxable or exempt?" data-ms="Pendapatan: kena cukai atau dikecualikan?">Income: taxable or exempt?</h2>
      <div class="note" data-i18n
           data-en="Guide only (LHDN rulings, checked 3 Dec 2026). Amounts are what hit your bank this year; salary is NET. Refunds and your own money are excluded. Tap a row for the reason."
           data-ms="Panduan sahaja (ketetapan LHDN, disemak 3 Dis 2026). Amaun ialah yang masuk bank tahun ni; gaji BERSIH. Refund dan duit sendiri dikecualikan. Tekan baris untuk sebab.">
        Guide only (LHDN rulings, checked 3 Dec 2026). Amounts are what hit your bank this year; salary is NET. Refunds and your own money are excluded. Tap a row for the reason.
      </div>
      <div id="income-tax-viz"></div>
    </section>
  </div>

  <details class="tx-card tx-filed" id="relief-card">
    <summary><h2 style="display:inline;margin:0" data-i18n data-en="Category spend vs cap (upper limit)" data-ms="Belanja kategori vs had (siling)">Category spend vs cap (upper limit)</h2></summary>
    <div class="note" style="margin-top:8px" data-i18n
         data-en="Spent in the whole category vs the yearly cap (tick). An upper limit only: not every item qualifies and receipts are needed. The Filing pack above is the claimable view. Tap a row for details."
         data-ms="Belanja seluruh kategori vs had tahunan (garis tanda). Siling sahaja: bukan semua item layak dan resit diperlukan. Filing pack di atas ialah paparan yang boleh dituntut. Tekan baris untuk butiran.">
      Spent in the whole category vs the yearly cap (tick). An upper limit only: not every item qualifies and receipts are needed. The Filing pack above is the claimable view. Tap a row for details.
    </div>
    <div class="tx-list" id="relief-room"></div>
  </details>

  <details class="tx-card tx-filed">
    <summary><h2 id="tax-filed-title" style="display:inline;margin:0" data-i18n data-en="What you filed with LHDN (Form BE / EC)" data-ms="Apa yang awak file dengan LHDN (Borang BE / EC)">What you filed with LHDN (Form BE / EC)</h2></summary>
    <div class="note" id="tax-filed-note" style="margin-top:8px"></div>
    <div class="kpi-row" id="tax-filed-kpis" style="margin-top:12px"></div>
    <div class="table-wrap" id="tax-filed-wrap" style="margin-top:12px; display:none">
      <table><thead><tr>
        <th data-i18n data-en="Relief claimed" data-ms="Pelepasan dituntut">Relief claimed</th>
        <th data-i18n data-en="Claimed" data-ms="Dituntut">Claimed</th>
      </tr></thead>
      <tbody id="tax-filed-body"></tbody></table>
    </div>
  </details>

  </div>

  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell(
        "tax", ("Tax", "Cukai"),
        (
            "LHDN tax view for one year: filed figures, claim cap meter and relief hints.",
            "Paparan cukai LHDN untuk satu tahun: angka yang di-file, meter had claim dan petunjuk pelepasan.",
        ),
        body_html,
    )
    TAX_PATH.parent.mkdir(exist_ok=True)
    with open(TAX_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)



def generate_monthly(records_by_id):
    """Perbelanjaan ikut SATU bulan je (default bulan terkini dalam data) -
    tiada mod "semua tempoh" (tu kat Overview). Navigasi guna dropdown atau
    </>/< ke bulan lain."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows)

    body_html = f"""
  <div class="ctl-row">
  <div class="chip-row" id="quick-filters"></div>
  <div class="filter-bar">
    <button id="f-prev" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Previous month" data-ms="Bulan sebelum" aria-label="Previous month">&lsaquo;</button>
    <select id="f-year"></select>
    <select id="f-month"></select>
    <button id="f-next" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Next month" data-ms="Bulan selepas" aria-label="Next month">&rsaquo;</button>
    <span class="filter-note" id="f-note"></span>
  </div>
  </div>

  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}
  <details class="fresh" id="budget" open>
    <summary id="bg-sum"></summary>
    <div class="bg-body">
      <div class="bg-form">
        <select id="bg-cat" class="inline-select" aria-label="Category"></select>
        <input type="number" id="bg-amt" min="1" step="1" inputmode="numeric" data-i18n data-i18n-target="placeholder" data-en="Monthly limit (RM)" data-ms="Had bulanan (RM)" placeholder="Monthly limit (RM)" aria-label="Limit">
        <button type="button" class="fp-btn" id="bg-set" data-i18n data-en="Set budget" data-ms="Tetapkan bajet">Set budget</button>
      </div>
      <div id="bg-list"></div>
      <div class="note" data-i18n data-en="Limits are set by you and saved only in this browser. They are not part of the ledger." data-ms="Had ditetapkan oleh awak dan disimpan dalam pelayar ni sahaja. Bukan sebahagian ledger.">Limits are set by you and saved only in this browser. They are not part of the ledger.</div>
    </div>
  </details>

  {_split_layout_html(
      ("Where the money went", "Ke mana duit pergi"),
      ("Ranked by amount, with the change from last month. Click a row to see its transactions beside the trend.",
       "Disusun ikut amaun, dengan naik/turun drpd bulan lepas. Klik baris untuk tengok transaksinya di sebelah trend."),
      ("Where it came from", "Dari mana datang"),
      ("Daily Trend", "Trend Harian"),
      ("All Categories: income vs expenses by day. Pick a category (or click a row) to see its own trend.",
       "Semua Kategori: masuk vs belanja tiap hari. Pilih kategori (atau klik baris) untuk tengok corak dia sendiri."),
      ("trend-select-daily", "trend-bars-wrap-daily", "day-chart", "trend-line-wrap-daily", "cat-trend-stat-daily", "cat-trend-chart-daily"),
      ("This Month's Transactions", "Transaksi Bulan Ni"))}

  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell(
        "monthly", ("Monthly Expenses", "Perbelanjaan Bulanan"),
        (
            f"{len(rows)} transactions from {len(set(r['source_file'] for r in rows))} statements. "
            "Defaults to the latest month in the data - navigate with the dropdowns or ‹/›.",
            f"{len(rows)} transaksi dari {len(set(r['source_file'] for r in rows))} statement. "
            "Default bulan terkini dalam data - navigasi guna dropdown atau ‹/›.",
        ),
        body_html,
    )
    MONTHLY_PATH.parent.mkdir(exist_ok=True)
    with open(MONTHLY_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


def _label_pair(name):
    """(en, ms) display label for an asset/liability name. Raw bank/account
    source names (e.g. "CIMB Clicks (...1234)") are already language-neutral
    proper nouns - identical in both. Only the handful of app-assigned
    snapshot names (built here in Python, not raw statement text) carry a
    Malay word that needs an English counterpart."""
    if name.startswith("ASNB Pelaburan ("):
        n_dana = name[len("ASNB Pelaburan ("):-len(" dana)")]
        return f"ASNB Investment ({n_dana} funds)", name
    return name, name


# ---- Runway (berapa lama simpanan tahan bila tiada gaji) ----
# Unit ASB yang dicagar untuk ASBF (Maybank). Pembiayaan RM10,240 ~ 10,000 unit (PROGRESS 2 Dis 2026).
# BELUM disahkan dgn Maybank/ASNB - tukar nilai ni kalau berbeza.
ASBF_PLEDGED_UNITS_RM = 10000.0
RUNWAY_ESSENTIAL_CATS = {
    "Sewa/Perumahan", "Pinjaman & Ansuran", "PTPTN", "Kos Faedah/Profit Pinjaman", "Insurans Motor", "Insurans Lain",
    "Insurans Hayat/Takaful", "Insurans Perubatan/Pendidikan", "Bil Elektrik", "Bil Air", "Bil & Utiliti Lain", "Unifi", "U Mobile", "Cuckoo",
    "Barangan Runcit", "Makanan & Minuman", "Minyak/Petrol", "Tol", "Pengangkutan Lain", "Servis Kereta", "Kesihatan",
}


def _runway_html(rows, assets, liabilities, net_worth_data):
    """Seksyen Runway untuk page Profile. Semua angka dikira auto drpd ledger + snapshot.
    Belanja = purata 2 bulan penuh terakhir (sebelum bulan baris terkini) + ansuran ASBF (pindahan
    akaun sendiri dlm ledger, tapi duit sebenar keluar). Panduan sahaja, bukan nasihat kewangan."""
    if not rows or not assets:   # nothing saved on record yet: a runway of RM 0 would only mislead
        return ""
    latest_date = max(r["date"] for r in rows)
    ly, lm = int(latest_date[:4]), int(latest_date[5:7])
    months = []
    for k in (1, 2):
        m = lm - k; y = ly
        while m <= 0:
            m += 12; y -= 1
        months.append(f"{y:04d}-{m:02d}")
    ess = act = 0.0
    for r in rows:
        if r["date"][:7] not in months or r.get("is_self_transfer") in (True, "True"):
            continue
        if r["category"] in INCOME_CATEGORIES:
            continue
        # Bayaran bil SPayLater = hutang terhad (ansuran 3 bulan) - ditolak dari duit tersedia sbg liabiliti, bukan run-rate bulanan (elak kira dua kali).
        if "spaylater" in (r.get("description_clean") or "").lower():
            continue
        net = float(r["money_out"] or 0) - float(r["money_in"] or 0)
        act += net
        if r["category"] in RUNWAY_ESSENTIAL_CATS:
            ess += net
    ess /= len(months); act /= len(months)
    # ansuran ASBF: baris kredit terkini dlm akaun pembiayaan (bukan faedah)
    asbf_rows = [r for r in rows if "ASBF" in r["bank_source"] and float(r["money_in"] or 0) > 0]
    asbf_inst = float(max(asbf_rows, key=lambda r: r["date"])["money_in"]) if asbf_rows else 0.0
    ess += asbf_inst; act += asbf_inst

    cash_assets = [a for a in assets if "detail" not in a and "ASNB" not in a["name"]
                   and not any(w in a["name"] for w in ("SSPN", "Kereta", "Bezza", "ASNB Ria"))]
    cash = sum(a["value"] for a in cash_assets)
    card = sum(l["value"] for l in liabilities if "credit card" in l["name"].lower())
    spl = sum(l["value"] for l in liabilities if "spaylater" in l["name"].lower())
    asbf_bal = sum(l["value"] for l in liabilities if "ASBF" in l["name"])
    asnb_total = next((a["value"] for a in assets if a["name"].startswith("ASNB Pelaburan")), 0.0)
    kwsp3 = 0.0
    for a in assets:
        if a["name"] == "KWSP":
            kwsp3 = sum(f["value_rm"] for f in a.get("detail", []) if "Akaun 3" in f["fund"])
    asnb_free = max(asnb_total - ASBF_PLEDGED_UNITS_RM, 0.0)
    net_cash = cash - card - spl
    stale = [a["name"] for a in cash_assets if (latest_date[:7] > a["as_at"][:7])]

    def mo(pool, spend):
        return pool / spend if spend > 0 and pool > 0 else None
    scen = [
        ("Cash only (after credit card & SPayLater)", "Tunai sahaja (selepas kad kredit & SPayLater)", net_cash, 0.0),
        ("+ free ASNB + EPF Account 3", "+ ASNB bebas + KWSP Akaun 3", net_cash + asnb_free + kwsp3, 0.0),
        ("Settle ASBF, redeem all ASNB, + EPF Account 3", "Selesai ASBF, tebus semua ASNB, + KWSP Akaun 3",
         net_cash + max(asnb_total - asbf_bal, 0.0) + kwsp3, asbf_inst),
    ]
    calc = [(en, ms, pool, mo(pool, ess - drop), mo(pool, act - drop)) for en, ms, pool, drop in scen]
    max_m = max([m for *_, me, ma in calc for m in (me, ma) if m] or [1.0])

    def rw_row(l_en, l_ms, months, color):
        if months is None:
            return (f'<div class="bar-row"><div class="bar-label" data-i18n data-en="{l_en}" data-ms="{l_ms}">{l_en}</div>'
                    f'<div class="bar-track"></div><div class="bar-amount">-</div></div>')
        pct = max(months / max_m * 100, 1.5)
        tip_en, tip_ms = f"{l_en}: {months:,.1f} months", f"{l_ms}: {months:,.1f} bulan"
        return (f'<div class="bar-row"><div class="bar-label" data-i18n data-en="{l_en}" data-ms="{l_ms}">{l_en}</div>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{color}" '
                f'data-tooltip-en="{tip_en}" data-tooltip-ms="{tip_ms}" data-tooltip="{tip_en}"></div></div>'
                f'<div class="bar-amount" data-i18n data-en="{months:,.1f} mo" data-ms="{months:,.1f} bln">{months:,.1f} mo</div></div>')
    trs = ""
    for en, ms, pool, m_ess, m_act in calc:
        trs += (f'<div class="pf-grp"><div class="tx-grp"><b data-i18n data-en="{esc(en)}" data-ms="{esc(ms)}">{esc(en)}</b>'
                f'<span class="priv">RM&nbsp;{pool:,.0f}</span></div>'
                f'{rw_row("Essentials", "Asas", m_ess, "var(--cat-1)")}{rw_row("Actual", "Sebenar", m_act, "var(--cat-2)")}</div>')
    stale_en = ("Stale balances (older than the latest month): " + ", ".join(mask_acct(s) for s in stale) + ".") if stale else ""
    stale_ms = ("Baki lapuk (lebih lama drpd bulan terkini): " + ", ".join(mask_acct(s) for s in stale) + ".") if stale else ""
    note_en = (f"Spending = average of {', '.join(months)} (excl. own-account transfers) plus the ASBF instalment "
               f"(RM{asbf_inst:,.0f}); Shopee SPayLater repayments are excluded from the monthly run-rate because the unpaid balance (RM{spl:,.0f}) is deducted from money available instead. 'Essentials' = loans, insurance, bills, groceries, food, fuel, toll, transport, health. "
               f"ASB units pledged for ASBF are assumed RM{ASBF_PLEDGED_UNITS_RM:,.0f} - confirm with Maybank/ASNB; they usually cannot be redeemed until the financing is settled. "
               f"ASBF balance used: RM{asbf_bal:,.0f} (last statement). {stale_en} Guide only, not financial advice.")
    note_ms = (f"Belanja = purata {', '.join(months)} (tolak pindahan akaun sendiri) tambah ansuran ASBF "
               f"(RM{asbf_inst:,.0f}); bayaran Shopee SPayLater dikecualikan drpd purata bulanan kerana baki belum bayar (RM{spl:,.0f}) ditolak dari duit tersedia. 'Asas' = pinjaman, insurans, bil, runcit, makan, minyak, tol, pengangkutan, kesihatan. "
               f"Unit ASB dicagar untuk ASBF dianggap RM{ASBF_PLEDGED_UNITS_RM:,.0f} - sahkan dgn Maybank/ASNB; biasanya tak boleh ditebus selagi pembiayaan belum selesai. "
               f"Baki ASBF digunakan: RM{asbf_bal:,.0f} (statement terakhir). {stale_ms} Panduan sahaja, bukan nasihat kewangan.")
    return f"""
  <h2 data-i18n data-en="Runway (months without income)" data-ms="Runway (bulan tanpa pendapatan)">Runway (months without income)</h2>
  <div class="kpi-row">
    <div class="kpi"><div class="label" data-i18n data-en="Essential spending / month" data-ms="Belanja asas / bulan">Essential spending / month</div><div class="value">RM&nbsp;{ess:,.0f}</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Actual spending / month" data-ms="Belanja sebenar / bulan">Actual spending / month</div><div class="value">RM&nbsp;{act:,.0f}</div></div>
  </div>
  <div style="margin-top:12px">{trs}</div>
  <div class="note priv" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>
"""


def _patterns_html(rows):
    """Page Patterns: kalendar haba belanja harian. Belanja = keluar tolak masuk dlm kategori bukan-pendapatan, tanpa
    pindahan sendiri (selaras expOf dlm dashboard.js). Hanya jumlah harian dihantar ke pelayar (bukan transaksi)."""
    days, cats = {}, {}
    for r in rows:
        if r.get("is_self_transfer") in (True, "True") or r["category"] in INCOME_CATEGORIES:
            continue
        net = float(r["money_out"] or 0) - float(r["money_in"] or 0)
        days[r["date"]] = days.get(r["date"], 0.0) + net
        cm = cats.setdefault(r["category"], {})
        cm[r["date"][:7]] = cm.get(r["date"][:7], 0.0) + net
    days = {k: round(v, 2) for k, v in days.items() if v > 0.005}
    cats = {c: {m: round(v, 2) for m, v in cm.items() if v > 0.005} for c, cm in cats.items()}
    cats = {c: cm for c, cm in cats.items() if cm}
    latest = max((r["date"] for r in rows), default="")
    payload = json.dumps({"days": days, "cats": cats, "latest": latest, "tolls": ft_geo.toll_passages(rows)}, ensure_ascii=False).replace("</", "<\\/")
    note_en = ("Each square is one day, coloured by how much you spent (net of refunds, excluding transfers between your own accounts). "
               "Shades are quartiles of the days in the chosen period, so one huge payment does not wash everything else out. "
               "Days after the newest processed statement look empty because nothing has been recorded yet, not because you spent nothing.")
    note_ms = ("Setiap petak ialah satu hari, diwarnakan ikut jumlah belanja (tolak bayar balik, tanpa pindahan antara akaun sendiri). "
               "Warna ialah kuartil hari dalam tempoh dipilih, supaya satu bayaran besar tak menenggelamkan hari lain. "
               "Hari selepas penyata terkini diproses nampak kosong sebab belum direkod, bukan sebab tiada belanja.")
    inc_en = f"Bank statements are complete only from {_ym_text(PROFILE['full_records_from'], False)}. Earlier days show receipts and manual entries only, so they look lighter than they were."
    inc_ms = f"Penyata bank penuh bermula {_ym_text(PROFILE['full_records_from'], True)} sahaja. Hari sebelum itu hanya ada resit dan rekod manual, jadi nampak lebih ringan daripada sebenar."
    toll_en = ("Counts toll passages (RFID/PayDirect) by the date and time printed on the Touch 'n Go record, not the day it was posted. "
               "Only passages with a recorded time are counted; hand-entered claim tolls have none. Shades are quartiles of the filled slots.")
    toll_ms = ("Kiraan lalu tol (RFID/PayDirect) ikut tarikh dan masa pada rekod Touch 'n Go, bukan hari ia diposkan. "
               "Hanya lalu tol yang ada masa direkod dikira; tol tuntutan yang ditaip tangan tiada masa. Warna ialah kuartil slot yang berisi.")
    plaza_en = ("Counts toll passages per plaza for each calendar month, using the date printed on the Touch 'n Go record. "
                "Shows the busiest plazas only; 'Last 12 months' means the latest 12 calendar months; 'All time' starts at the first recorded plaza. Shades are quartiles of the filled squares.")
    plaza_ms = ("Kiraan lalu tol setiap plaza bagi setiap bulan kalendar, ikut tarikh pada rekod Touch 'n Go. "
                "Hanya plaza tersibuk dipaparkan; '12 bulan terkini' bermaksud 12 bulan kalendar terkini; 'Semua masa' bermula dari plaza pertama direkod. Warna ialah kuartil petak yang berisi.")
    cat_en = ("Net spending per category for each calendar month (refunds subtracted, transfers between your own accounts excluded). "
              "Shows the biggest categories only. Shades are quartiles of the filled squares, so a big rent or loan month does not wash out small categories entirely; "
              "hover a square for the amount.")
    cat_ms = ("Belanja bersih setiap kategori bagi setiap bulan kalendar (tolak bayar balik, tanpa pindahan antara akaun sendiri). "
              "Hanya kategori terbesar dipaparkan. Warna ialah kuartil petak yang berisi; hover petak untuk lihat jumlah.")
    return f"""
  <div class="chip-row" id="pt-range" role="group" aria-label="Period"></div>
  <div class="kpi-row kpi-grid kpi-hero-row">
    <div class="kpi neg hero"><div class="label" data-i18n data-en="Total spent" data-ms="Jumlah belanja">Total spent</div><div class="value" id="pt-k-total">-</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Days with spending" data-ms="Hari ada belanja">Days with spending</div><div class="value" id="pt-k-active">-</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Average per spending day" data-ms="Purata sehari (hari berbelanja)">Average per spending day</div><div class="value" id="pt-k-avg">-</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Biggest day" data-ms="Hari terbesar">Biggest day</div><div class="value" id="pt-k-best">-</div><div class="note" id="pt-k-best-d"></div></div>
  </div>
  <div id="pt-grid-wrap" class="pt-wrap"></div>
  <div class="pt-legend"><span data-i18n data-en="Less" data-ms="Kurang">Less</span>
    <i class="pt-cell lv0"></i><i class="pt-cell lv1"></i><i class="pt-cell lv2"></i><i class="pt-cell lv3"></i><i class="pt-cell lv4"></i>
    <span data-i18n data-en="More" data-ms="Lebih">More</span></div>
  <div class="note" id="pt-empty" style="display:none" data-i18n data-en="No spending recorded in this period." data-ms="Tiada belanja direkod dalam tempoh ini.">No spending recorded in this period.</div>
  <div class="note warn" id="pt-incomplete" style="display:none" data-i18n data-en="{esc(inc_en)}" data-ms="{esc(inc_ms)}">{esc(inc_en)}</div>
  <div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>
  <h2 id="pt-top-h" data-i18n data-en="Biggest spending days" data-ms="Hari belanja terbesar">Biggest spending days</h2>
  <div class="table-wrap" id="pt-top-tbl"><table><thead><tr><th data-i18n data-en="Date" data-ms="Tarikh">Date</th>
    <th data-i18n data-en="Spent" data-ms="Belanja">Spent</th></tr></thead><tbody id="pt-top-body"></tbody></table></div>
  <h2 data-i18n data-en="Toll trips by day and hour" data-ms="Perjalanan tol ikut hari dan jam">Toll trips by day and hour</h2>
  <div class="kpi-row kpi-grid">
    <div class="kpi"><div class="label" data-i18n data-en="Toll trips" data-ms="Perjalanan tol">Toll trips</div><div class="value" id="pt-t-total">-</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Busiest slot" data-ms="Slot tersibuk">Busiest slot</div><div class="value" id="pt-t-slot">-</div></div>
    <div class="kpi"><div class="label" data-i18n data-en="Peak hour" data-ms="Jam puncak">Peak hour</div><div class="value" id="pt-t-hour">-</div></div>
  </div>
  <div id="pt-toll-grid-wrap" class="pt-hh-wrap"></div>
  <div class="note" id="pt-toll-empty" style="display:none" data-i18n data-en="No toll trips with a recorded time in this period." data-ms="Tiada perjalanan tol yang ada masa direkod dalam tempoh ini.">No toll trips with a recorded time in this period.</div>
  <div class="note" data-i18n data-en="{esc(toll_en)}" data-ms="{esc(toll_ms)}">{esc(toll_en)}</div>
  <h2 data-i18n data-en="Toll plazas by month" data-ms="Plaza tol ikut bulan">Toll plazas by month</h2>
  <div id="pt-plaza-grid-wrap" class="pt-hh-wrap"></div>
  <div class="note" id="pt-plaza-count"></div>
  <div class="note" id="pt-plaza-empty" style="display:none" data-i18n data-en="No toll trips with a plaza name in this period." data-ms="Tiada perjalanan tol yang ada nama plaza dalam tempoh ini.">No toll trips with a plaza name in this period.</div>
  <div class="note" data-i18n data-en="{esc(plaza_en)}" data-ms="{esc(plaza_ms)}">{esc(plaza_en)}</div>
  <h2 data-i18n data-en="Spending by category and month" data-ms="Belanja ikut kategori dan bulan">Spending by category and month</h2>
  <div id="pt-cat-grid-wrap" class="pt-hh-wrap"></div>
  <div class="note" id="pt-cat-count"></div>
  <div class="note" id="pt-cat-empty" style="display:none" data-i18n data-en="No spending in this period." data-ms="Tiada belanja dalam tempoh ini.">No spending in this period.</div>
  <div class="note" data-i18n data-en="{esc(cat_en)}" data-ms="{esc(cat_ms)}">{esc(cat_en)}</div>
  <script id="pt-data" type="application/json">{payload}</script>
  <script>{_asset('patterns.js')}</script>
"""


def _map_html(rows):
    """Seksyen peta haba minyak & tol (page Peta): bilangan lawatan ikut lokasi. Koordinat dari kamus tempatan
    `geo_places.json` (diisi `geocode_places.py`). Tiada amaun dalam data peta."""
    v = ft_geo.visit_counts(rows)
    mapped = sum(p["visits"] for p in v["points"])
    unm = sum(u["visits"] for u in v["unmapped"])
    payload = json.dumps({"points": [{k: p[k] for k in ("kind", "name", "lat", "lon", "visits", "approx")} for p in v["points"]]}, ensure_ascii=False).replace("</", "<\\/")
    note_en = (f"{mapped} of {v['total']} fuel and toll visits are on the map. {v['nameless']} have no station or plaza name "
               f"(e.g. card statement lines saying only 'SETEL') and {unm} are at places not yet located. "
               f"Heat = number of visits (not amount). Locations come from public place names looked up on OpenStreetMap; "
               f"some may be a few km off. Map tiles load from OpenStreetMap.")
    note_ms = (f"{mapped} daripada {v['total']} lawatan minyak dan tol ada di peta. {v['nameless']} tiada nama stesen atau plaza "
               f"(cth baris penyata kad yang hanya tulis 'SETEL') dan {unm} di tempat yang belum dikesan. "
               f"Haba = bilangan lawatan (bukan amaun). Lokasi dari nama tempat awam yang dicari di OpenStreetMap; "
               f"sesetengahnya mungkin tersasar beberapa km. Tile peta dimuat dari OpenStreetMap.")
    chips = "".join(
        f'<button type="button" class="chip{" active" if k == "all" else ""}" data-kind="{k}" aria-pressed="{"true" if k == "all" else "false"}" '
        f'data-i18n data-en="{en}" data-ms="{ms}">{en}</button>'
        for k, en, ms in (("all", "All", "Semua"), ("fuel", "Fuel", "Minyak"), ("toll", "Toll", "Tol")))
    section = f"""
  <div class="chip-row" id="ft-map-kind" role="group" aria-label="Map filter">{chips}</div>
  <div id="ft-map" class="ft-map" role="region" aria-label="Fuel and toll visits map"></div>
  <div class="map-legend"><span><i class="lg lg-fuel"></i><span data-i18n data-en="Fuel station" data-ms="Stesen minyak">Fuel station</span></span>
    <span><i class="lg lg-toll"></i><span data-i18n data-en="Toll plaza" data-ms="Plaza tol">Toll plaza</span></span></div>
  <div class="note" id="ft-map-status" role="status"></div>
  <div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>
  <script id="ft-map-data" type="application/json">{payload}</script>
"""
    scripts = ('<script src="vendor/leaflet/leaflet.js"></script><script src="vendor/leaflet/leaflet-heat.js"></script>'
               f"<script>{_asset('map.js')}</script>")
    return section + scripts


def _record_net_worth_history(assets, liabilities):
    """Rekod satu titik net worth per hari (hari yg sama ditimpa), supaya trend boleh dilukis. Tiada sejarah dicipta
    semula: snapshot lama tak diketahui, jadi graf bermula dari hari pertama rekod. Tulis selamat (.tmp + os.replace)."""
    import datetime
    hist = []
    if NET_WORTH_HISTORY_PATH.exists():
        with open(NET_WORTH_HISTORY_PATH, encoding="utf-8") as f:
            hist = json.load(f)
    ta = round(sum(a["value"] for a in assets), 2)
    tl = round(sum(l["value"] for l in liabilities), 2)
    point = {"date": datetime.date.today().isoformat(), "assets": ta, "liabilities": tl, "net_worth": round(ta - tl, 2)}
    hist = [h for h in hist if h["date"] != point["date"]] + [point]
    hist.sort(key=lambda h: h["date"])
    payload = json.dumps(hist, indent=2, ensure_ascii=False).encode("utf-8")
    tmp = NET_WORTH_HISTORY_PATH.with_suffix(".tmp")
    tmp.write_bytes(payload)
    os.replace(tmp, NET_WORTH_HISTORY_PATH)
    return hist


def _nice_ticks(lo, hi, want=4):
    """Julat paksi + tanda 'bulat' utk carta garis. Julat diberi bantalan supaya garis rata (nilai tak berubah) duduk
    di tengah dgn paksi bermakna, bukan melekat di dasar. Pulang (lo2, hi2, [tanda])."""
    import math
    span = hi - lo
    pad = max(span * 0.15, abs(hi) * 0.02, 1.0)
    lo2, hi2 = lo - pad, hi + pad
    raw = (hi2 - lo2) / want
    k = 10 ** math.floor(math.log10(raw))
    step = next(m * k for m in (1, 2, 2.5, 5, 10) if m * k >= raw)
    t = math.ceil(lo2 / step) * step
    ticks = []
    while t <= hi2 + 1e-9:
        ticks.append(round(t, 6))
        t += step
    return lo2, hi2, ticks


def _fmt_axis_rm(v):
    """Label paksi padat tanpa 'RM' (nilai penuh dlm tooltip): 82.5k / 83k / 950."""
    a = abs(v)
    if a >= 1000:
        t = f"{v / 1000:.1f}".rstrip("0").rstrip(".")
        return t + "k"
    return f"{v:.0f}"


def _line_chart_html(points, aria):
    """Carta garis kongsi: paksi-Y + tarikh = HTML bersaiz sebenar (teks SVG mengecil di telefon), garis SVG
    `preserveAspectRatio=none`. `points` = [(tarikh ISO, nilai, teks tooltip)], >=2. Titik hanya di sempadan perubahan nilai
    + hujung; x ikut tarikh sebenar. Pulang (html carta, perubahan pertama->akhir)."""
    import datetime
    vals = [v for _, v, _ in points]
    lo2, hi2, ticks = _nice_ticks(min(vals), max(vals))
    rng = (hi2 - lo2) or 1.0
    days = [datetime.date.fromisoformat(d).toordinal() for d, _, _ in points]
    d0, span_d = days[0], (days[-1] - days[0]) or 1
    xp = [(d - d0) / span_d * 100 for d in days]
    yp = [(v - lo2) / rng * 100 for v in vals]
    n = len(points)
    # titik bermakna: hujung + mana-mana nilai berbeza dgn jiran (sempadan perubahan)
    keep = [i for i in range(n) if i in (0, n - 1) or vals[i] != vals[i - 1] or vals[i] != vals[i + 1]]
    pts = " ".join(f"{xp[i]:.2f},{100 - yp[i]:.2f}" for i in keep)
    grid = "".join(f'<div class="nw-grid" style="bottom:{(t - lo2) / rng * 100:.2f}%"></div>' for t in ticks)
    tick_html = "".join(
        f'<span class="y-tick" style="bottom:{(t - lo2) / rng * 100:.2f}%">{_fmt_axis_rm(t)}</span>' for t in ticks)
    dots = "".join(
        f'<span class="nw-dot" style="left:{xp[i]:.2f}%;bottom:{yp[i]:.2f}%" data-tooltip="{esc(points[i][2])}"></span>' for i in keep)
    html = (
        f'<div class="nw-chart" role="img" aria-label="{esc(aria)}">'
        f'<div class="y-axis" aria-hidden="true">{tick_html}</div>'
        f'<div class="nw-plot">{grid}'
        f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        f'<polyline points="{pts}" class="trend-line" style="stroke:var(--series-1)"></polyline></svg>{dots}</div>'
        f'<div class="nw-dates"><span>{esc(points[0][0])}</span><span>{esc(points[-1][0])}</span></div></div>')
    return html, vals[-1] - vals[0]


def _trend_block(points, aria):
    """Nota perubahan + carta (dibalut utk dikaburkan dlm mod privasi)."""
    chart, delta = _line_chart_html(points, aria)
    sign = "+" if delta >= 0 else "-"
    # Paksi-Y dizum ke julat data (bukan bermula pada sifar): garis sahaja, tanpa kawasan berwarna (kawasan terpotong menggembungkan perubahan kecil).
    stat_en = f"Change since {points[0][0]}: {sign}RM {abs(delta):,.2f} \u00b7 axis does not start at zero"
    stat_ms = f"Perubahan sejak {points[0][0]}: {sign}RM {abs(delta):,.2f} \u00b7 paksi tak bermula pada sifar"
    return (f'<div class="trend-chart-wrap"><div class="note" data-i18n data-en="{esc(stat_en)}" data-ms="{esc(stat_ms)}">{esc(stat_en)}</div>'
            f'{chart}</div>')


def _net_worth_trend_html(hist):
    """Carta net worth dari net_worth_history.json (1 titik/hari jana). <2 titik = nota sahaja, bukan graf kosong."""
    head = ('<h2 data-i18n data-en="Net worth trend" data-ms="Trend net worth">Net worth trend</h2>')
    if len(hist) < 2:
        return head + (
            '<div class="note" data-i18n data-en="The trend starts building from today: each time the dashboard is regenerated on a new day, one point is saved. '
            'The chart appears once there are two dates."'
            ' data-ms="Trend mula direkod dari hari ni: setiap kali dashboard dijana pada hari baru, satu titik disimpan. Graf muncul bila ada dua tarikh.">'
            'The trend starts building from today: each time the dashboard is regenerated on a new day, one point is saved. The chart appears once there are two dates.</div>')
    pts = [(h["date"], h["net_worth"], f'{h["date"]}: RM {h["net_worth"]:,.2f}') for h in hist]
    return head + _trend_block(pts, "Net worth trend")


_CASH_TREND_FROM = PROFILE["full_records_from"]   # before this month not every account has statements


def _closing_balance(cands):
    """Baki penutup satu hari utk satu sumber. `cands` = baris sumber itu pada tarikh terakhir; urutan fail dlm satu hari tak
    selalu kronologi, jadi baris terakhir = yg TIADA pengikut dlm rantaian baki (b.balance == a.balance + b.amount_signed).
    Tak tentu (0 atau >1 calon) -> baris terakhir dlm fail."""
    if len(cands) == 1:
        return float(cands[0]["balance"])
    last = [a for a in cands
            if not any(b is not a and abs(float(a["balance"]) + float(b.get("amount_signed") or 0) - float(b["balance"])) < 0.015
                       for b in cands)]
    return float((last[0] if len(last) == 1 else cands[-1])["balance"])


def _cash_history(rows, today=None):
    """Jumlah baki akaun bank/e-wallet (bukan liabiliti) pada hujung setiap bulan, dari baki bertarikh dlm ledger (tiap baris
    ada source_file penyata). Akaun masuk bila baki pertamanya wujud, baki dibawa ke hadapan hingga baki baru (peraturan sama
    spt baki terkini profil). Titik akhir = hari ini. Pulang [(tarikh, jumlah, tooltip)]. KWSP/ASNB/kereta/pinjaman TIDAK
    termasuk: tiap satu cuma ada satu nilai bertarikh, sejarahnya tak boleh dibina tanpa menganggar."""
    import calendar
    import datetime
    by = {}
    for r in rows:
        if r.get("balance") in (None, ""):
            continue
        if any(h in r["bank_source"].lower() for h in LIABILITY_SOURCE_HINTS):
            continue
        by.setdefault(r["bank_source"], []).append(r)
    if not by:
        return []
    for lst in by.values():
        lst.sort(key=lambda r: r["date"])   # stabil: urutan fail dikekal dlm tarikh sama
    today = today or datetime.date.today()
    ym = max(_CASH_TREND_FROM, min(l[0]["date"][:7] for l in by.values()))
    y, m = int(ym[:4]), int(ym[5:7])
    ends = []
    while True:
        end = datetime.date(y, m, calendar.monthrange(y, m)[1])
        if end >= today:
            break
        ends.append(end.isoformat())
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    ends.append(today.isoformat())
    out = []
    for end in ends:
        total, n = 0.0, 0
        for lst in by.values():
            upto = [r for r in lst if r["date"] <= end]
            if not upto:
                continue
            d = upto[-1]["date"]
            total += _closing_balance([r for r in upto if r["date"] == d])
            n += 1
        if n:
            total = round(total, 2)
            out.append((end, total, f"{end}: RM {total:,.2f} ({n} " + ("account" if n == 1 else "accounts") + ")"))
    return out


def _cash_trend_html(rows):
    pts = _cash_history(rows)
    if len(pts) < 2:
        return ""
    head = '<h2 data-i18n data-en="Cash &amp; wallets (month-end)" data-ms="Tunai &amp; dompet (hujung bulan)">Cash &amp; wallets (month-end)</h2>'
    note_en = ("Month-end balance of the bank and e-wallet accounts that have statements; an account joins when its first statement starts. "
               "The last point is today. KWSP, ASNB, the car and loans are not here: each has a single dated value, "
               "so their history cannot be rebuilt without guessing.")
    note_ms = ("Baki hujung bulan akaun bank dan e-wallet yang ada penyata; akaun masuk bila penyata pertamanya bermula. "
               "Titik terakhir ialah hari ini. KWSP, ASNB, kereta dan pinjaman tiada di sini: setiap satu cuma ada satu nilai bertarikh, "
               "jadi sejarahnya tak boleh dibina tanpa menganggar.")
    return (head + _trend_block(pts, "Cash and wallets, month-end balance") +
            f'<div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>')


_RECUR_VARIABLE_CATS = {"Bil Elektrik", "Bil Air", "Bil & Utiliti Lain", "U Mobile", "Unifi", "Cuckoo", "Langganan & Perisian"}
# Komitmen = KEWAJIPAN tetap (ansuran, insurans, bil, langganan, simpanan berjadual, nafkah). BUKAN belanja pilihan yg kebetulan kerap
# (petrol, makan, runcit, beli-belah...) - user tegur 14 Dis 2026: petrol bayar tiap bulan tapi bukan komitmen.
# Bil satu penyedia per kategori: bayaran sama muncul dgn deskripsi berbeza ikut sumber (FPX Maybank, kad BSN, resit) -> kumpul ikut KATEGORI
# (bukan deskripsi) supaya Unifi / Bil Air dikesan; amaun = purata 3 bayaran terkini (bil lama/yuran awal tak menyimpang).
# Langganan baru (cth Claude Pro mula Okt 2026) cukup 2 bulan berturut untuk dikira komitmen; kategori lain 3 bulan.
_RECUR_MIN_MONTHS = {"Perniagaan": 2, "Langganan & Perisian": 2}
_RECUR_BY_CAT = {"Unifi", "Bil Air", "Bil Elektrik", "U Mobile", "Cuckoo"}
_RECUR_COMMIT_CATS = {"Pinjaman & Ansuran", "PTPTN", "Kos Faedah/Profit Pinjaman", "Insurans Motor", "Insurans Lain", "Insurans Hayat/Takaful",
                      "Insurans Perubatan/Pendidikan", "SSPN", "Simpanan & Pelaburan", "Sewa/Perumahan", "Bil Elektrik", "Bil Air", "Unifi",
                      "U Mobile", "Cuckoo", "Bil & Utiliti Lain", "Langganan & Perisian", "Perniagaan", "Nafkah Isteri", "Yuran Perniagaan/Kerajaan"}


# Kategori dgn banyak penerima berbeza: amaun hampir sama BUKAN bukti bil yang sama.
_RECUR_MANY_PAYEES = {"Perniagaan", "Langganan & Perisian"}


def _recent_days(rs, months=6):
    """Hari-dalam-bulan bayaran, satu setiap bulan (yang terkini), `months` bulan terakhir."""
    by_month = {r["date"][:7]: int(r["date"][8:10]) for r in sorted(rs, key=lambda r: r["date"])}
    return [by_month[m] for m in sorted(by_month)[-months:]]


def bill_day(days):
    """(hari biasa, paling awal, paling lewat) dari senarai hari. Jarak dikira membulat (30 hb dekat dgn 1 hb);
    awal/lewat = sisihan bertanda dari hari biasa (cth -2, +3)."""
    def dev(d, c):
        return (d - c + 15) % 31 - 15
    centre = min(sorted(set(days)), key=lambda c: (sum(abs(dev(d, c)) for d in days), -days.count(c)))
    devs = [dev(d, centre) for d in days]
    return centre, min(devs), max(devs)


_BILL_WEEKS = ((1, 7), (8, 14), (15, 21), (22, 31))


def _bill_timeline_html(items):
    """Garis masa bil: satu baris = satu bil, titik = hari biasa, jalur = julat 6 bulan terakhir. Anggaran dari ledger, bukan tarikh akhir rasmi."""
    rows = sorted(((*bill_day(i["days"]), i) for i in items), key=lambda t: (t[0], -t[3]["amount"]))
    sums = [sum(i["amount"] for d, _, _, i in rows if a <= d <= b) for a, b in _BILL_WEEKS]
    top = sums.index(max(sums))
    a, b = _BILL_WEEKS[top]
    total = sum(sums)
    head = "".join(f'<span class="{"on" if k == top else ""}"><small>{x}–{y}</small><span class="priv">RM {v:,.0f}</span></span>'
                   for k, ((x, y), v) in enumerate(zip(_BILL_WEEKS, sums)))
    out = []
    for day, lo, hi, i in rows:
        # Jalur yang melepasi hujung bulan dipecah dua (cth 28 hb hingga 3 hb).
        x0, x1 = day + lo, day + hi
        spans = [(x0, x1)] if 1 <= x0 and x1 <= 31 else [(x0 + 31, 31), (1, x1)] if x0 < 1 else [(x0, 31), (1, x1 - 31)]
        band = "".join(f'<i class="bl-band" style="left:{(p - 1) / 31 * 100:.2f}%;width:{(q - p + 1) / 31 * 100:.2f}%"></i>' for p, q in spans) if hi > lo else ""
        vary = hi - lo > 10
        # Kategori yang boleh ada beberapa bil ditunjuk dgn nama penerima; selebihnya nama kategori lebih mudah dibaca.
        many = i["category"] in ("Pinjaman & Ansuran", "Perniagaan", "Langganan & Perisian")
        name = f'<span data-user>{esc(i["name"])}</span>' if many else f'<span data-cat-label="{esc(i["category"])}">{esc(i["category"])}</span>'
        when = ("day varies", "hari berubah") if vary else (f"around day {day}", f"sekitar {day} hb") if hi > lo else (f"day {day}", f"{day} hb")
        out.append(f'<div class="bl-row"><span class="bl-name"><span data-cat-icon="{esc(i["category"])}"></span><span class="bl-txt">{name}'
                   f'<small data-i18n data-en="{when[0]}" data-ms="{when[1]}">{when[0]}</small></span></span>'
                   f'<span class="bl-track" aria-hidden="true">{band}<i class="bl-dot{" vary" if vary else ""}" style="left:{(day - 0.5) / 31 * 100:.2f}%"></i></span>'
                   f'<span class="bl-amt priv">{"~" if i["variable"] else ""}RM {i["amount"]:,.2f}</span></div>')
    end_en, end_ms = f"days {a} to {b if b < 31 else 'month end'}", f"{a} hb hingga {str(b) + ' hb' if b < 31 else 'hujung bulan'}"
    note_en = ("Dot = usual payment day, band = earliest to latest day in the last 6 months recorded, hollow dot = no fixed day, dashed line = today. "
               "Estimated from past payments, not official due dates.")
    note_ms = ("Titik = hari biasa bayar, jalur = hari paling awal hingga paling lewat dalam 6 bulan terakhir yang direkod, titik kosong = tiada hari tetap, garis putus = hari ini. "
               "Anggaran daripada bayaran lepas, bukan tarikh akhir rasmi.")
    return f"""<div class="tx-card" id="bill-line">
    <div class="bl-title" data-i18n data-en="When the bills go out" data-ms="Bila bil keluar">When the bills go out</div>
    <div class="bl-lead"><span data-i18n data-en="Heaviest stretch: {end_en}" data-ms="Paling berat: {end_ms}">Heaviest stretch: {end_en}</span><span class="priv">, RM {sums[top]:,.2f} / RM {total:,.2f}</span></div>
    <div class="bl-row bl-head"><span class="bl-name"></span><span class="bl-weeks">{head}</span><span class="bl-amt"></span></div>
    {"".join(out)}
    <div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>
  </div>
  <script>
  (function () {{
    var box = document.getElementById('bill-line');
    box.style.setProperty('--today', new Date().getDate()); box.classList.add('has-today');
    box.querySelectorAll('[data-cat-icon]').forEach(function (el) {{ el.replaceWith(window.ftCatIcon(el.getAttribute('data-cat-icon'))); }});
    function labels() {{ box.querySelectorAll('[data-cat-label]').forEach(function (el) {{ el.textContent = window.ftCatLabel(el.getAttribute('data-cat-label')); }}); }}
    window.ftOnLangChange = labels; labels();
  }})();
  </script>"""


def _detect_recurring(rows):
    """Komitmen berulang dari ledger (belanja sahaja, pindahan sendiri dibuang). Satu 'bil' = penerima yg sama (deskripsi dinormalkan)
    muncul >=3 bulan dlm 12 bulan akhir, ~1 transaksi/bulan, aktif (bulan terakhir <=2 bulan dari data terbaru), amaun purata >= RM5.
    Amaun mesti stabil (<=15% beza) kecuali kategori bil/telco (purata). Hanya kategori kewajipan tetap (_RECUR_COMMIT_CATS), bukan belanja pilihan spt petrol. Heuristik: panduan, bukan jadual rasmi."""
    import datetime
    import statistics
    live = [r for r in rows if r["is_self_transfer"] not in (True, "True") and float(r["money_out"] or 0) > 0]
    if not live:
        return []
    latest = max(r["date"] for r in live)[:7]
    def mi(ym):
        return int(ym[:4]) * 12 + int(ym[5:7])
    groups = {}
    for r in live:
        if mi(latest) - mi(r["date"][:7]) > 11 or r["category"] not in _RECUR_COMMIT_CATS:
            continue
        key = (r["category"], "" if r["category"] in _RECUR_BY_CAT else " ".join(re.sub(r"[^a-z# ]", " ", re.sub(r"\d+", "#", r["description_clean"].lower())).split())[:28])
        groups.setdefault(key, []).append(r)
    out = []
    for (cat, _), rs in groups.items():
        if cat in _RECUR_BY_CAT:   # satu bil sebulan: bayaran sama dilihat >1 sumber (resit + penyata) -> ambil yg terkini tiap bulan
            rs = list({r["date"][:7]: r for r in sorted(rs, key=lambda r: r["date"])}.values())
        months = sorted({r["date"][:7] for r in rs})
        if len(months) < _RECUR_MIN_MONTHS.get(cat, 3) or len(rs) > len(months) * 1.3 or mi(latest) - mi(months[-1]) > 2:
            continue
        amts = [float(r["money_out"]) for r in (sorted(rs, key=lambda r: r["date"])[-3:] if cat in _RECUR_BY_CAT else rs)]
        avg = statistics.mean(amts)
        if avg < 5:
            continue
        stable = max(amts) <= min(amts) * 1.15
        if not stable and cat not in _RECUR_VARIABLE_CATS:
            continue
        last = max(rs, key=lambda r: r["date"])
        y, m = int(last["date"][:4]), int(last["date"][5:7])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        day = min(int(last["date"][8:10]), 28)
        out.append({"name": re.sub(r"\s*\|\s*", " ", re.sub(r"\b[A-Za-z]*\d{6,}\w*", "", last["description_clean"])).strip()[:60] or last["description_clean"][:30], "category": cat, "amount": round(float(last["money_out"]) if stable else avg, 2),
                    "variable": not stable, "months": len(months), "last": last["date"], "next": f"{y}-{m:02d}-{day:02d}", "days": _recent_days(rs)})
    # Ansuran ASBF (RM106/bulan): dicatat sbg pindahan akaun sendiri, jadi tapisan belanja di atas tak nampak. Tetap KOMITMEN hutang (macam PTPTN).
    # Dua sumber: debit `ESIPYMTDEBIT ... 6538` dlm penyata simpanan Maybank (lebih terkini) + kredit dlm akaun pembiayaan ASBF (penyata lapuk).
    asbf = sorted((r for r in rows if r["is_self_transfer"] in (True, "True") and (
        ("ASBF" in r["bank_source"] and float(r["money_in"] or 0) > 0) or
        ("ESIPYMTDEBIT" in r["description_raw"] and r["description_raw"].rstrip().endswith("6538") and float(r["money_out"] or 0) > 0))),
        key=lambda r: r["date"])
    if len({r["date"][:7] for r in asbf}) >= 3:
        last = asbf[-1]
        y, m = int(last["date"][:4]), int(last["date"][5:7])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append({"name": "Ansuran pembiayaan ASBF (Maybank Islamic)", "category": "Pinjaman & Ansuran",
                    "amount": round(float(last["money_in"] or 0) or float(last["money_out"]), 2),
                    "variable": False, "months": len({r["date"][:7] for r in asbf}), "last": last["date"], "next": f"{y}-{m:02d}-{last['date'][8:10]}", "days": _recent_days(asbf)})
    # Bayaran sama dilihat dua cara (cth resit + penyata bank): kategori & amaun sama, bukan berubah-ubah -> satu sahaja (yg lebih banyak bulan).
    merged = []
    for o in sorted(out, key=lambda o: -o["months"]):
        if any(not o["variable"] and not m["variable"] and m["category"] == o["category"] and abs(m["amount"] - o["amount"]) < 0.5 for m in merged):
            continue
        merged.append(o)
    # Bil sama yg ditulis dgn nama lain (cth resit vs penyata bank) turut dikira, supaya hari, bilangan bulan & tarikh terakhir ikut bayaran terkini.
    for o in merged:
        same = [] if o["variable"] or o["category"] in _RECUR_MANY_PAYEES else [r for r in live if r["category"] == o["category"] and abs(float(r["money_out"]) - o["amount"]) < 0.5]
        if same:
            o["days"] = _recent_days(same)
            o["months"] = max(o["months"], len({r["date"][:7] for r in same if mi(latest) - mi(r["date"][:7]) <= 11}))
            o["last"] = max(r["date"] for r in same)
            y, m = divmod(int(o["last"][:4]) * 12 + int(o["last"][5:7]), 12)   # bulan selepas bayaran terakhir, pada hari biasa bil itu
            o["next"] = f"{y}-{m + 1:02d}-{min(bill_day(o['days'])[0], 28):02d}"
    return sorted(merged, key=lambda o: -o["amount"])


def _recurring_html(rows):
    import datetime
    today = datetime.date.today().isoformat()
    items = _detect_recurring(rows)
    head = '<h2 data-i18n data-en="Recurring commitments" data-ms="Komitmen berulang">Recurring commitments</h2>'
    if not items:
        return head + '<div class="note" data-i18n data-en="No recurring payments detected yet." data-ms="Tiada bayaran berulang dikesan lagi.">No recurring payments detected yet.</div>'
    total = sum(i["amount"] for i in items)
    fixed_total = sum(i["amount"] for i in items if not i["variable"])
    var_total = total - fixed_total
    note_en = ("Detected from the last 12 months of the ledger (paid in 3+ months, about once a month; new subscriptions count after 2 months). "
               "A guide only: variable bills show their average, and a payment can be missing if it stopped or the statement is not processed yet.")
    note_ms = ("Dikesan dari 12 bulan terkini ledger (dibayar 3+ bulan, lebih kurang sekali sebulan; langganan baru dikira selepas 2 bulan). "
               "Panduan sahaja: bil berubah-ubah papar purata, dan bayaran boleh tiada kalau dah berhenti atau penyata belum diproses.")
    rows_html = "".join(
        f"<div class='fund-row'><span><span data-user>{esc(i['name'])}</span><br><small class='acct-date'>{esc(i['category'])} · {i['months']}x · {esc(i['last'])}"
        f"{(' → ≈' + esc(i['next'])) if i['next'] >= today else ''}</small></span>"
        f"<span class='priv'>RM {i['amount']:,.2f}{' ~' if i['variable'] else ''}</span></div>"
        for i in items)
    # Gaya sama dgn ASNB/KWSP: <details> tertutup, "Details: ..." (bukan senarai terbuka panjang).
    n = len(items)
    det = (f'<details class="tax-disc" style="margin-top:16px"><summary><span data-i18n data-en="Details:" data-ms="Butiran">Details:</span> '
           f'<span data-i18n data-en="Recurring commitments ({n} payments)" data-ms="Komitmen berulang ({n} bayaran)">Recurring commitments ({n} payments)</span></summary>'
           f"<div class='tax-disc-body'><div class='acct'>{rows_html}</div></div></details>")
    sub_en = f"Fixed RM {fixed_total:,.2f} + variable bills (average) RM {var_total:,.2f}"
    sub_ms = f"Tetap RM {fixed_total:,.2f} + bil berubah-ubah (purata) RM {var_total:,.2f}"
    total_row = (f"<div class='fund-row'><span><b data-i18n data-en='Monthly commitment (total)' data-ms='Jumlah komitmen bulanan'>Monthly commitment (total)</b>"
                 f"<br><small class='acct-date priv' data-i18n data-en=\"{esc(sub_en)}\" data-ms=\"{esc(sub_ms)}\">{esc(sub_en)}</small></span>"
                 f"<span class='priv' style='font-size:18px;font-weight:600'>RM {total:,.2f}</span></div>")
    return (head + f"<div class='acct'>{total_row}</div>" + _bill_timeline_html(items) + f'<div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>' + det)


# Jenis aset utk page Profile. Padanan PERTAMA menang ('cash trade' pelaburan mesti sebelum 'maybank' simpanan).
# Warna ditetapkan ikut JENIS (bukan ikut saiz) supaya entiti sama sentiasa warna sama.
_ASSET_GROUPS = [
    ("retire", "Retirement", "Persaraan", "var(--cat-1)", ("kwsp",)),
    ("invest", "Investments", "Pelaburan", "var(--cat-2)", ("asnb", "cash trade")),
    ("cash", "Savings & cash", "Simpanan & tunai", "var(--cat-3)",
     ("savings", "current account", "bank rakyat", "cimb", "maybank", "tng", "ewallet", "sspn")),
    ("vehicle", "Vehicle", "Kenderaan", "var(--cat-4)", ("kereta",)),
]
_ASSET_GROUP_OTHER = ("other", "Other", "Lain-lain", "var(--bar-neutral)", ())


def _asset_group(name):
    low = name.lower()
    for g in _ASSET_GROUPS:
        if any(h in low for h in g[4]):
            return g
    return _ASSET_GROUP_OTHER


def _asset_groups_html(assets):
    """Aset dikumpul ikut jenis: bar komposisi bertindan + tajuk kumpulan (titik warna, jumlah, %) +
    baris bar pada skala SAMA merentas kumpulan (bar kecil kekal kecil)."""
    total = sum(max(a["value"], 0) for a in assets)
    items_all = [(*_label_pair(a["name"]), a["value"], a["as_at"]) for a in assets]
    if total <= 0:
        return ranked_bars(items_all)
    groups = {}
    for a in assets:
        groups.setdefault(_asset_group(a["name"]), []).append(a)
    order = sorted(groups.items(), key=lambda kv: -sum(x["value"] for x in kv[1]))
    max_v = max(a["value"] for a in assets)
    segs, blocks = [], []
    for g, members in order:
        gv = sum(x["value"] for x in members)
        pct = max(gv, 0) / total * 100
        tip_en, tip_ms = f"{g[1]}: RM {gv:,.2f} ({pct:.0f}%)", f"{g[2]}: RM {gv:,.2f} ({pct:.0f}%)"
        if gv > 0:
            segs.append(f'<span style="flex:{gv:.2f};background:{g[3]}" data-tooltip-en="{esc(tip_en)}" '
                        f'data-tooltip-ms="{esc(tip_ms)}" data-tooltip="{esc(tip_en)}"></span>')
        rows = ranked_bars([(*_label_pair(x["name"]), x["value"], x["as_at"]) for x in members], max_v=max_v, color=g[3])
        blocks.append(
            f'<div class="pf-grp"><div class="tx-grp"><i class="tx-dot" style="background:{g[3]}"></i>'
            f'<b data-i18n data-en="{esc(g[1])}" data-ms="{esc(g[2])}">{esc(g[1])}</b>'
            f'<span class="priv">RM&nbsp;{gv:,.2f} &middot; {pct:.0f}%</span></div>{rows}</div>')
    return f'<div class="tx-stack pf-stack" role="img" aria-label="Asset composition">{"".join(segs)}</div>' + "".join(blocks)


def _liabilities_html(liabilities, total_assets):
    """Hutang: jumlah + nisbah kepada aset (terbitan, bukan angka direka) + baris bar merah."""
    if not liabilities:
        return ('<div class=\'note\' data-i18n data-en="No liabilities recorded." '
                'data-ms="Tiada hutang direkod.">No liabilities recorded.</div>')
    total_l = sum(l["value"] for l in liabilities)
    rows = ranked_bars([(*_label_pair(l["name"]), l["value"], l["as_at"]) for l in liabilities], negative=True)
    ratio_en = ratio_ms = f"RM {total_l:,.2f}"
    if total_assets > 0:
        ratio_en = f"RM {total_l:,.2f} \u00b7 {total_l / total_assets * 100:.0f}% of assets"
        ratio_ms = f"RM {total_l:,.2f} \u00b7 {total_l / total_assets * 100:.0f}% daripada aset"
    return (f'<div class="pf-grp"><div class="tx-grp"><i class="tx-dot" style="background:var(--series-neg)"></i>'
            f'<b data-i18n data-en="Total liabilities" data-ms="Jumlah hutang">Total liabilities</b>'
            f'<span class="priv" data-i18n data-en="{esc(ratio_en)}" data-ms="{esc(ratio_ms)}">{esc(ratio_en)}</span></div>{rows}</div>')


def generate_profile(records_by_id):
    rows = list(records_by_id.values())

    # Baki terkini setiap akaun bank/wallet - row bertarikh paling baru yang
    # ada 'balance' bukan kosong, per bank_source.
    latest_by_source = {}
    for r in rows:
        if not r.get("balance") or r["balance"] in ("", None):
            continue
        src = r["bank_source"]
        if src not in latest_by_source or r["date"] > latest_by_source[src]["date"]:
            latest_by_source[src] = r

    assets, liabilities = [], []
    for src, r in sorted(latest_by_source.items()):
        bal = float(r["balance"])
        is_liability = any(h in src.lower() for h in LIABILITY_SOURCE_HINTS)
        (liabilities if is_liability else assets).append({"name": src, "value": bal, "as_at": r["date"]})

    net_worth_data = {}
    if NET_WORTH_PATH.exists():
        with open(NET_WORTH_PATH, encoding="utf-8") as f:
            net_worth_data = json.load(f)
    asnb = net_worth_data.get("asnb_holdings")
    if asnb:
        assets.append({
            "name": f"ASNB Pelaburan ({len(asnb['funds'])} dana)",
            "value": asnb["total_value_rm"],
            "as_at": asnb["as_at"],
            "detail": asnb["funds"],
        })
    kwsp = net_worth_data.get("kwsp_holdings")
    if kwsp:
        assets.append({
            "name": "KWSP",
            "value": kwsp["total_value_rm"],
            "as_at": kwsp["as_at"],
            "detail": kwsp["funds"],
        })
    # Snapshot generik lain (contoh PTPTN, SSPN) - masuk dari fail PDF scan
    # (tiada lapisan teks, dibaca manual via vision) atau sumber lain yang
    # bukan dari transactions_master.csv. "type" tentukan asset vs liability.
    for key, snap in net_worth_data.items():
        if key in ("asnb_holdings", "kwsp_holdings") or "type" not in snap:
            continue
        entry = {"name": snap["name"], "value": snap["total_value_rm"], "as_at": snap["as_at"]}
        (liabilities if snap["type"] == "liability" else assets).append(entry)

    total_assets = sum(a["value"] for a in assets)
    total_liabilities = sum(l["value"] for l in liabilities)
    net_worth = total_assets - total_liabilities

    fund_detail_html = ""
    for a in assets:
        if "detail" in a:
            rows_html = "".join(
                f"<div class='fund-row'><span>{esc(smart_title(f['fund']))}</span><span class='priv'>RM {f['value_rm']:,.2f}</span></div>"
                for f in sorted(a["detail"], key=lambda d: d["value_rm"], reverse=True)
            )
            name_en, name_ms = _label_pair(a["name"])
            fund_detail_html += (
                f'<details class="tax-disc" style="margin-top:16px"><summary><span data-i18n data-en="Details:" data-ms="Butiran">Details:</span> '
                f'<span data-i18n data-en="{esc(name_en)}" data-ms="{esc(name_ms)}">{esc(name_en)}</span></summary>'
                f"<div class='tax-disc-body'><div class='acct'>{rows_html}</div></div></details>"
            )

    runway_html = _runway_html(rows, assets, liabilities, net_worth_data)
    recurring_html = _recurring_html(rows)
    trend_html = _net_worth_trend_html(_record_net_worth_history(assets, liabilities))
    cash_trend_html = _cash_trend_html(rows)

    narrative_bits_en, narrative_bits_ms = [], []
    if total_assets and total_liabilities:
        ratio = total_assets / total_liabilities
        narrative_bits_en.append(f"Your assets are <b>{ratio:,.1f}x</b> larger than your liabilities.")
        narrative_bits_ms.append(f"Aset awak <b>{ratio:,.1f}x</b> ganda lebih besar drpd hutang.")
    elif total_assets and not total_liabilities:
        narrative_bits_en.append("No liabilities recorded yet - every balance below is an asset.")
        narrative_bits_ms.append("Tiada hutang direkod buat masa ni - semua baki di bawah ialah aset.")
    if assets:
        biggest = max(assets, key=lambda a: a["value"])
        share = (biggest["value"] / total_assets * 100) if total_assets else 0
        biggest_en, biggest_ms = _label_pair(mask_acct(biggest["name"]))
        narrative_bits_en.append(
            f"Your biggest asset is <b>{esc(biggest_en)}</b> ({share:,.0f}% of total assets)."
        )
        narrative_bits_ms.append(
            f"Komponen terbesar aset ialah <b>{esc(biggest_ms)}</b> ({share:,.0f}% drpd jumlah aset)."
        )
    narrative_text_en = " ".join(narrative_bits_en)
    narrative_text_ms = " ".join(narrative_bits_ms)
    narrative_html = (
        f'<div class="narrative"><p data-i18n data-i18n-html="1" '
        f'data-en="{esc(narrative_text_en)}" data-ms="{esc(narrative_text_ms)}">{narrative_text_en}</p></div>'
        if narrative_bits_en else ""
    )

    nw_int, nw_dec = f"{abs(net_worth):,.2f}".split(".")
    nw_sign = "-" if net_worth < -0.005 else ""
    nw_cls = "neg" if net_worth < -0.005 else "good"
    body_html = f"""
  {narrative_html}
  <div class="kpi-row kpi-grid kpi-hero-row two">
    <div class="kpi {nw_cls} hero"><div class="label" data-i18n data-en="Net Worth" data-ms="Net Worth">Net Worth</div><div class="value">{nw_sign}<span class="cur">RM</span>{nw_int}<span class="cents">.{nw_dec}</span></div></div>
    <div class="kpi pos"><div class="label" data-i18n data-en="Total Assets" data-ms="Jumlah Aset">Total Assets</div><div class="value">RM&nbsp;{total_assets:,.2f}</div></div>
    <div class="kpi neg"><div class="label" data-i18n data-en="Total Liabilities" data-ms="Jumlah Hutang">Total Liabilities</div><div class="value">RM&nbsp;{total_liabilities:,.2f}</div></div>
  </div>

  {trend_html}
  {cash_trend_html}

  <h2 data-i18n data-en="Assets" data-ms="Aset">Assets</h2>
  {_asset_groups_html(assets)}

  <h2 data-i18n data-en="Liabilities" data-ms="Hutang">Liabilities</h2>
  {_liabilities_html(liabilities, total_assets)}

  {runway_html}

  {recurring_html}

  {fund_detail_html}

  <div class="note" style="margin-top:24px" data-i18n data-i18n-html="1"
       data-en="{esc('Note: these balances follow the latest statement date processed so far for each account - not real-time. If an account has not had a statement processed in a while, the balance shown here will be stale too.')}"
       data-ms="{esc('Nota: baki ni ikut tarikh statement TERKINI yang diproses setakat ni untuk setiap akaun - bukan real-time. Kalau ada akaun yang statement dia dah lama tak di-update, baki yang ditunjuk di sini pun lama.')}">
    Note: these balances follow the latest statement date processed so far for each account - not real-time.
    If an account has not had a statement processed in a while, the balance shown here will be stale too.
  </div>
"""
    html_out = app_shell(
        "profile", ("Net Worth Profile", "Profil Net Worth"),
        (
            "The latest balance for every account/source found in the statements processed so far.",
            "Baki terkini setiap akaun/sumber yang ada dalam statement diproses.",
        ),
        body_html,
    )
    PROFILE_PATH.parent.mkdir(exist_ok=True)
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


UPLOAD_BODY = _asset("upload_body.html")
UPLOAD_SUB = ("Send statements, receipts and tax documents to the raw folder from any device.",
              "Hantar penyata, resit dan dokumen cukai ke folder raw dari mana-mana peranti.")
if HELPER:   # someone else processes the documents: say who, without the folder and command details
    UPLOAD_SUB = (f"Send your receipts and bills here. {HELPER} adds them to your records.",
                  f"Hantar resit dan bil awak di sini. {HELPER} akan masukkan ke dalam rekod awak.")
    _up = (f"Your files wait in a private inbox until {HELPER} collects them, so new spending does not appear straight away. "
           "Allowed: PDF, JPG, PNG, CSV, XLSX, HEIC, WEBP, up to 25 MB each. Uploaded files cannot be opened again from this page.",
           f"Fail awak menunggu dalam peti masuk peribadi sampai {HELPER} mengambilnya, jadi belanja baru tak terus muncul. "
           "Dibenarkan: PDF, JPG, PNG, CSV, XLSX, HEIC, WEBP, maks 25 MB setiap satu. Fail yang dihantar tak boleh dibuka semula dari page ni.")
    UPLOAD_BODY, _n = re.subn(r'<div class="note" data-i18n data-en="Opened on your PC.*?</div>',
                              lambda m: f'<div class="note" data-i18n data-en="{esc(_up[0])}" data-ms="{esc(_up[1])}">{esc(_up[0])}</div>',
                              UPLOAD_BODY, flags=re.S)
    assert _n == 1, "upload_body.html: note not found"


TXN_PAGE_BODY = _asset("txn_page_body.html")


def generate_transactions(records_by_id):
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    body = f"<script>{_txn_data_js(rows, {'ids': [r['txn_id'] for r in rows]})}</script>" + TXN_PAGE_BODY
    html_out = app_shell(
        "transactions", ("Transactions", "Transaksi"),
        ("Search and filter every transaction in the ledger.", "Cari dan tapis setiap transaksi dalam ledger."),
        body,
    )
    TRANSACTIONS_PATH.parent.mkdir(exist_ok=True)
    tmp = TRANSACTIONS_PATH.with_suffix(".tmp")
    tmp.write_bytes(html_out.encode("utf-8"))
    os.replace(tmp, TRANSACTIONS_PATH)


def generate_patterns(records_by_id):
    """Page Corak: kalendar haba belanja harian."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    html_out = app_shell(
        "patterns", ("Spending Patterns", "Corak Belanja"),
        ("Your spending day by day: which days were heavy, which were quiet.", "Belanja awak hari demi hari: hari mana berat, hari mana senyap."),
        _patterns_html(rows),
    )
    PATTERNS_PATH.parent.mkdir(exist_ok=True)
    tmp = PATTERNS_PATH.with_suffix(".tmp")
    tmp.write_bytes(html_out.encode("utf-8"))
    os.replace(tmp, PATTERNS_PATH)


def generate_map(records_by_id):
    """Page Peta: heat map lawatan stesen minyak & plaza tol (ikut bilangan lawatan)."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    html_out = app_shell(
        "map", ("Fuel & Toll Map", "Peta Minyak & Tol"),
        ("Where you fill up and pay toll, by number of visits.", "Tempat awak isi minyak dan bayar tol, ikut bilangan lawatan."),
        _map_html(rows),
        extra_head='<link rel="stylesheet" href="vendor/leaflet/leaflet.css">',
    )
    MAP_PATH.parent.mkdir(exist_ok=True)
    tmp = MAP_PATH.with_suffix(".tmp")
    tmp.write_bytes(html_out.encode("utf-8"))
    os.replace(tmp, MAP_PATH)


def generate_upload():
    html_out = app_shell(
        "upload", ("Upload documents", "Muat naik dokumen"),
        UPLOAD_SUB,
        UPLOAD_BODY,
    )
    UPLOAD_PATH.parent.mkdir(exist_ok=True)
    tmp = UPLOAD_PATH.with_suffix(".tmp")
    data = html_out.encode("utf-8")
    tmp.write_bytes(data)
    os.replace(tmp, UPLOAD_PATH)
