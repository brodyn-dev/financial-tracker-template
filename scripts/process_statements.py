"""Parse statements in statements/raw/, categorize, append to master ledger, generate dashboard.

Usage: .venv/Scripts/python.exe scripts/process_statements.py
"""
import csv
import hashlib
import json
import os
import re
import warnings
from pathlib import Path

import pdfplumber


def _install_pdf_password_fallback():
    """PDF berkunci (cth slip gaji berkunci): cuba buka tanpa password dulu, kalau gagal
    guna password dari fail `.payslip_password` (gitignored, root projek). Password TAK
    di-hardcode dalam kod."""
    pw_file = Path(__file__).resolve().parent.parent / ".payslip_password"
    original_open = pdfplumber.open

    def open_with_fallback(path, *args, **kwargs):
        try:
            return original_open(path, *args, **kwargs)
        except Exception as exc:
            if "Password" not in type(exc).__name__ + str(exc) or kwargs.get("password") or not pw_file.exists():
                raise
            return original_open(path, *args, password=pw_file.read_text().strip(), **kwargs)

    pdfplumber.open = open_with_fallback


_install_pdf_password_fallback()

from viz_common import DASHBOARD_JS, app_shell, esc, mask_acct, ranked_bars, smart_title, to_json

warnings.filterwarnings("ignore", module="pdfplumber")
warnings.filterwarnings("ignore", module="pdfminer")

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "statements" / "raw"
PARSED_DIR = ROOT / "statements" / "parsed"
CATEGORIES_PATH = ROOT / "categories.json"
MASTER_PATH = ROOT / "transactions_master.csv"
DASHBOARD_PATH = ROOT / "dashboard" / "index.html"
YEARLY_PATH = ROOT / "dashboard" / "yearly.html"
TAX_PATH = ROOT / "dashboard" / "tax.html"
MONTHLY_PATH = ROOT / "dashboard" / "monthly.html"
UPLOAD_PATH = ROOT / "dashboard" / "upload.html"
NET_WORTH_PATH = ROOT / "net_worth_snapshot.json"
PROFILE_PATH = ROOT / "dashboard" / "profile.html"

# bank_source yang representasi HUTANG (liability), bukan aset - balance
# terkini sumber ni dikira sebagai debt dalam profil net worth.
LIABILITY_SOURCE_HINTS = ["credit card", "term financing"]

MASTER_FIELDS = [
    "txn_id", "date", "bank_source", "source_file", "description_raw",
    "description_clean", "category", "money_in", "money_out", "amount_signed",
    "balance", "is_self_transfer",
]

# Kategori yang dikira "pendapatan" dalam dashboard - semua kategori lain
# dikira sebagai belanja (net money_out - money_in, supaya refund betul-betul
# mengurangkan belanja kategori tu, bukan dikira sebagai pendapatan berasingan).
INCOME_CATEGORIES = {"Gaji", "Claim", "Bonus", "Pendapatan Lain", "Dividen & Bonus Pelaburan", "Hadiah"}


def load_categories():
    with open(CATEGORIES_PATH, encoding="utf-8") as f:
        data = json.load(f)
    # force_internal_transfer_keywords digabung terus ke self_names - mekanisme
    # match dia sama (substring/squash check -> force "Pindahan Akaun Sendiri"),
    # jadi tak payah thread parameter baru merentasi semua fungsi parser.
    force_internal = data.get("force_internal_transfer_keywords", {}).get("keywords", [])
    self_names = [n.upper() for n in data["self_names"]["names"] + force_internal]
    categories = data["categories"]
    return self_names, categories


def clean_amount(raw):
    if not raw:
        return 0.0
    cleaned = raw.replace("MYR", "").replace("RM", "").replace(",", "").strip()
    return float(cleaned or 0)


def clean_description(raw):
    parts = [p.strip() for p in raw.split("|") if p.strip()]
    return " | ".join(parts)


# Exception kat self-transfer name-match: beberapa statement (Maybank IBK
# transfer utk bil/pinjaman) papar NAMA PEMILIK AKAUN tu sendiri sebagai
# label rujukan (cth "YOURNAMEHERE* | CARLOANPAYMENT") sebab akaun
# pinjaman/bil tu didaftar atas nama dia - BUKAN maksud duit tu pindah antara
# akaun dia sendiri. Kalau check nama je (self_names), transaksi ni silap
# jadi "Pindahan Akaun Sendiri" dan hilang terus dari belanja (bug sebenar
# jumpa bila user confirm bayaran kereta bulanan rupanya ADA dalam data
# tapi excluded). Keyword ni DIPERIKSA DULU sebelum self_names supaya
# kekecualian kekal sempit (tak sentuh "Card Payment"/"Creditcardpayment" -
# tu memang patut self-transfer, bayar kad kredit sendiri yang dah dikira
# kat sisi statement kad tu).
FORCE_EXTERNAL_PAYMENT_KEYWORDS = ["carloanpayment", "loankereta", "carpayment", "loanpayment"]


def keyword_matches(desc_lower, kw_entry):
    if isinstance(kw_entry, dict):
        kw, min_len = kw_entry["text"].lower().strip(), kw_entry.get("min_len", 6)
    else:
        kw, min_len = kw_entry.lower().strip(), 6
    # Match biasa: word-boundary KEDUA-DUA hujung, supaya "nasi" tak terpadan
    # dalam "nasional".
    if re.search(r"\b" + re.escape(kw) + r"\b", desc_lower):
        return True
    # Sesetengah sumber (contoh Maybank PDF) extract text tanpa space antara
    # perkataan ("TENAGANASIONALBERH", "TikTokShopSeller"). Untuk kes ni, cuba
    # match versi "squashed" (space dibuang) - tapi cuma guna boundary
    # permulaan je (bukan hujung) sebab suffix nama syarikat (BERH, SELLER)
    # selalu terus lekat. Hadkan kepada keyword cukup panjang (default >=6
    # huruf, boleh di-override per-keyword via min_len) supaya tak jadi
    # substring match longgar macam "nasi" balik.
    squashed_kw = kw.replace(" ", "")
    squashed_desc = desc_lower.replace(" ", "")
    # Keyword cukup panjang & spesifik (>=10 huruf) - substring longgar pun
    # selamat (boleh match walaupun terselit di TENGAH perkataan lain, contoh
    # "saloon" dalam "sdhairsaloon" - tiada boundary langsung kat situ).
    if len(squashed_kw) >= 10 and squashed_kw in squashed_desc:
        return True
    if len(squashed_kw) >= min_len:
        if re.search(r"\b" + re.escape(squashed_kw), squashed_desc):
            return True
    return False


def categorize(description_clean, self_names, categories):
    desc_upper = description_clean.upper()
    desc_upper_squashed = desc_upper.replace(" ", "")
    is_forced_external = any(kw in desc_upper_squashed.lower() for kw in FORCE_EXTERNAL_PAYMENT_KEYWORDS)
    if not is_forced_external:
        for name in self_names:
            # Sesetengah statement (contoh Maybank savings) tulis nama tanpa space
            # ("YOURNAMEHERE*") - check versi squashed juga.
            if name in desc_upper or name.replace(" ", "") in desc_upper_squashed:
                return "Pindahan Akaun Sendiri", True
    desc_lower = description_clean.lower()

    # Tiada lagi kategori generic "Pindahan Wang" sebagai fallback - keyword
    # luas macam "duitnow"/"transfer" cover SEMUA kaedah bayar (termasuk
    # belanja sebenar kat kedai/stall kecil via QR), so label "pindahan" kat
    # situ mengelirukan (nampak macam "bukan perbelanjaan" walhal ia memang
    # perbelanjaan). Transaksi yang tak match keyword kategori spesifik mana2
    # pun terus jatuh ke "Lain-lain" (tetap DIKIRA sebagai belanja - bukan
    # self-transfer, cuma kategori dia belum dikenal pasti).
    for cat_name in categories:
        for kw in categories[cat_name].get("keywords", []):
            if keyword_matches(desc_lower, kw):
                return cat_name, False
    return "Lain-lain", False


def parse_date(raw):
    # "30-Nov-2026" -> "2026-11-30" (sortable ISO format)
    from datetime import datetime
    return datetime.strptime(raw.strip('"'), "%d-%b-%Y").strftime("%Y-%m-%d")


def make_txn_id(date, bank_source, description_raw, money_in, money_out):
    key = f"{date}|{bank_source}|{description_raw}|{money_in}|{money_out}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def detect_format(header_row):
    if header_row == ["Date", "Transaction Details", "Money In", "Money Out", "Balance"]:
        return "cimb_clicks"
    if header_row and header_row[0].strip() == "Custom statement":
        return "setel_statement"
    return None


def parse_cimb_clicks(path, self_names, categories):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if detect_format(header) != "cimb_clicks":
            raise ValueError(f"{path.name}: header tak match format CIMB Clicks yang dikenali: {header}")
        for raw_row in reader:
            if not raw_row or not raw_row[0].strip():
                continue
            date_raw, detail_raw, money_in_raw, money_out_raw, balance_raw = raw_row
            date = parse_date(date_raw)
            desc_clean = clean_description(detail_raw)
            money_in = clean_amount(money_in_raw)
            money_out = clean_amount(money_out_raw)
            balance = clean_amount(balance_raw)
            category, is_self = categorize(desc_clean, self_names, categories)
            amount_signed = round(money_in - money_out, 2)
            txn_id = make_txn_id(date, "CIMB Clicks", detail_raw, money_in_raw, money_out_raw)
            rows.append({
                "txn_id": txn_id,
                "date": date,
                "bank_source": "CIMB Clicks",
                "source_file": path.name,
                "description_raw": detail_raw,
                "description_clean": desc_clean,
                "category": category,
                "money_in": money_in,
                "money_out": money_out,
                "amount_signed": amount_signed,
                "balance": balance,
                "is_self_transfer": is_self,
            })
    return rows


def parse_setel_statement(path, self_names, categories, master):
    """Setel app custom statement (export je, bukan statement bank rasmi) -
    fuel/kedai PETRONAS, dibayar via kad (VISA ...1111 - SAMA kad BSN credit
    card) atau Setel Wallet (prapabayar) atau cash. Kad charge yang period
    dia bertindih dengan statement BSN credit card yang DAH diproses akan
    muncul jugak kat situ - dedup ikut tarikh+amaun (bukan txn_id hash,
    sebab description/bank_source mesti beza antara 2 sumber untuk transaksi
    SAMA), sama konsep macam find_near_duplicate() resit MYTNB/water/shopee."""
    from datetime import datetime as _dt

    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        all_rows = list(reader)

    header_idx = next((i for i, r in enumerate(all_rows) if r and r[0].strip() == "When"), None)
    if header_idx is None:
        raise ValueError(f"{path.name}: tak jumpa baris header 'When' dalam Setel custom statement.")

    added_rows, dup_count, all_dates = [], 0, []
    for raw in all_rows[header_idx + 1:]:
        if not raw or not raw[0].strip():
            continue
        when_raw, detail1 = raw[0].strip(), raw[1].strip()
        detail_extra = [c.strip() for c in raw[2:7] if c.strip() and c.strip().lower() != "null"]
        # Index 2 selalu UUID/txn-id dalaman Setel - tak berguna utk deskripsi.
        detail_extra = detail_extra[1:] if len(detail_extra) > 1 else []
        payment_method = raw[7].replace("\n", " ").strip() if len(raw) > 7 else ""
        amount = abs(clean_amount(raw[8])) if len(raw) > 8 else 0.0
        date = _dt.strptime(when_raw.split(",")[0].strip(), "%d %b %Y").strftime("%Y-%m-%d")
        all_dates.append(date)
        desc_clean = clean_description(" | ".join([detail1] + detail_extra + [payment_method]))

        dup = find_near_duplicate(master, date, amount, tol_days=3, tol_amt=0.05)
        if dup:
            dup_count += 1
            continue

        category, is_self = categorize(desc_clean, self_names, categories)
        txn_id = make_txn_id(date, "Setel App", f"{when_raw}|{detail1}|{raw[2] if len(raw) > 2 else ''}", 0.0, amount)
        added_rows.append({
            "txn_id": txn_id,
            "date": date,
            "bank_source": "Setel App",
            "source_file": path.name,
            "description_raw": desc_clean,
            "description_clean": desc_clean,
            "category": category,
            "money_in": 0.0,
            "money_out": amount,
            "amount_signed": round(-amount, 2),
            "balance": "",
            "is_self_transfer": is_self,
        })
    return added_rows, dup_count, all_dates


_CIMB_DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
_CIMB_AMT_RE = re.compile(r"^[\d,]+\.\d{2}$")


def _cimb_statement_meta(path):
    """(tarikh penyata YYYYMMDD, 4 digit akhir no. akaun) dari penyata rasmi CIMB Savings."""
    with pdfplumber.open(path) as pdf:
        text = pdf.pages[0].extract_text() or ""
    m = re.search(r"Statement Date[^\n]*?(\d{2})/(\d{2})/(\d{4})", text)
    a = re.search(r"Account No[^\n]*?(\d{2}-\d{7}-\d)", text)
    date = f"{m.group(3)}{m.group(2)}{m.group(1)}" if m else None
    suffix = a.group(1).replace("-", "")[-4:] if a else "0000"
    return date, suffix


def parse_cimb_savings_statement(path, self_names, categories):
    """Penyata RASMI bulanan CIMB Savings Account (PDF "Statement of Account") - BEZA drpd export CSV
    CIMB Clicks. Akaun sama (...6304) -> bank_source "CIMB Clicks" supaya satu garis akaun.
    Lajur ikut kedudukan hujung-kanan (x1): pengeluaran <400, deposit <440, cukai <500, baki >=500.
    Keterangan sambung (rujukan/nama/nota) ada pada baris bawah tanpa tarikh.
    Penyata bertindih (tempoh sama muncul dlm >1 fail) -> txn_id sama (ada baki berjalan) -> auto dedupe.
    INTEGRITI: baki pembukaan - keluar + masuk MESTI = baki berjalan setiap baris DAN = baki penutup;
    kalau tak -> ValueError (fail tak diproses)."""
    bank_source = "CIMB Clicks"
    opening = closing = None
    raw_txns, cur = [], None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for line in cluster_words_into_lines(page.extract_words()):
                words = sorted(line, key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in words)
                if text.startswith("OPENING BALANCE"):
                    opening = clean_amount(words[-1]["text"]); cur = None; continue
                if "CLOSING BALANCE" in text:
                    closing = clean_amount(words[-1]["text"]); cur = None; continue
                if "End of Statement" in text:
                    cur = None; continue
                if words[0]["x0"] < 60 and _CIMB_DATE_RE.match(words[0]["text"]):
                    cur = {"date": words[0]["text"], "desc": [], "wd": 0.0, "dep": 0.0, "bal": None}
                    raw_txns.append(cur)
                    first_desc = []
                    for w in words[1:]:
                        if _CIMB_AMT_RE.match(w["text"]) and w["x0"] > 300:
                            v = clean_amount(w["text"])
                            if w["x1"] < 400:
                                cur["wd"] = v
                            elif w["x1"] < 440:
                                cur["dep"] = v
                            elif w["x1"] >= 500:
                                cur["bal"] = v
                        else:
                            first_desc.append(w["text"])
                    if first_desc:
                        cur["desc"].append(" ".join(first_desc))
                elif cur is not None and words[0]["x0"] < 300 and not text.startswith(("Date", "Tarikh", "(RM)")):
                    cur["desc"].append(text)
    if opening is None or closing is None:
        raise ValueError(f"{path.name}: tiada baki pembukaan/penutup (bukan penyata CIMB Savings?).")
    running, rows = opening, []
    for tx in raw_txns:
        running = round(running - tx["wd"] + tx["dep"], 2)
        if tx["bal"] is not None and abs(running - tx["bal"]) > 0.005:
            raise ValueError(f"{path.name}: {tx['date']} baki tak tally (kiraan {running:.2f} vs penyata {tx['bal']:.2f}).")
        d, mth, y = tx["date"].split("/")
        date = f"{y}-{mth}-{d}"
        description_raw = " | ".join(tx["desc"])
        desc_clean = clean_description(description_raw)
        money_in, money_out = tx["dep"], tx["wd"]
        category, is_self = categorize(desc_clean, self_names, categories)
        if desc_clean.upper().startswith("CREDIT INTEREST"):
            category, is_self = "Pendapatan Lain", False
        rows.append({
            "txn_id": make_txn_id(f"{date}|{running:.2f}", bank_source, description_raw, money_in, money_out),
            "date": date, "bank_source": bank_source, "source_file": path.name,
            "description_raw": description_raw, "description_clean": desc_clean,
            "category": category, "money_in": money_in, "money_out": money_out,
            "amount_signed": round(money_in - money_out, 2), "balance": running, "is_self_transfer": is_self,
        })
    if abs(running - closing) > 0.005:
        raise ValueError(f"{path.name}: baki akhir {running:.2f} != baki penutup {closing:.2f}.")
    print(f"  {path.name}: {len(rows)} baris, baki {opening:,.2f} -> {closing:,.2f} tally OK.")
    return rows



DATE_RE = re.compile(r"^\d{2}-[A-Za-z]{3}-\d{4}$")

# Column x0 boundaries khusus format "myBSN - Own Accounts" credit card export.
# Ditentukan dari posisi sebenar header "Debit(RM)"/"Credit(RM)" dalam sample PDF.
BSN_COL = {
    "txn_date": (60, 150),
    "posting_date": (150, 280),
    "description": (280, 560),
    "debit": (560, 615),
    "credit": (615, 700),
}


def cluster_words_into_lines(words, tol=2.5):
    words_sorted = sorted(words, key=lambda w: w["top"])
    lines = []
    current, current_top = [], None
    for w in words_sorted:
        if current_top is None or abs(w["top"] - current_top) <= tol:
            current.append(w)
            current_top = w["top"] if current_top is None else current_top
        else:
            lines.append(current)
            current, current_top = [w], w["top"]
    if current:
        lines.append(current)
    return lines


def words_in_range(line_words, x_range):
    return [w for w in sorted(line_words, key=lambda w: w["x0"]) if x_range[0] <= w["x0"] < x_range[1]]


def parse_bsn_credit_card(path, self_names, categories):
    rows = []
    with pdfplumber.open(path) as pdf:
        header_text = pdf.pages[0].extract_text() or ""
        m = re.search(r"Credit Card Number\s*:\s*([\dX-]+)", header_text)
        card_suffix = m.group(1)[-4:] if m else "????"
        bank_source = f"BSN Credit Card (...{card_suffix})"
        stmt_bal_m = re.search(r"Statement Balance \(RM\)\s*:\s*([\d,]+\.\d{2})", header_text)
        statement_balance = float(stmt_bal_m.group(1).replace(",", "")) if stmt_bal_m else None
        stmt_date_m = re.search(r"Account details as at:\s*(\d{2}-[A-Za-z]{3}-\d{4})", header_text)
        statement_as_at = parse_date(stmt_date_m.group(1)) if stmt_date_m else None

        for page in pdf.pages:
            lines = cluster_words_into_lines(page.extract_words())
            for line_words in lines:
                date_words = words_in_range(line_words, BSN_COL["txn_date"])
                if not date_words or not DATE_RE.match(date_words[0]["text"]):
                    continue  # bukan baris transaksi (header/footer/title)
                posting_words = words_in_range(line_words, BSN_COL["posting_date"])
                desc_words = words_in_range(line_words, BSN_COL["description"])
                debit_words = words_in_range(line_words, BSN_COL["debit"])
                credit_words = words_in_range(line_words, BSN_COL["credit"])

                txn_date = parse_date(date_words[0]["text"])
                posting_date = posting_words[0]["text"] if posting_words else ""
                description_raw = " ".join(w["text"] for w in desc_words)
                money_out = clean_amount(debit_words[0]["text"]) if debit_words else 0.0
                money_in = clean_amount(credit_words[0]["text"]) if credit_words else 0.0

                is_card_settlement = "card payment" in description_raw.lower()
                category, is_self = categorize(description_raw, self_names, categories)
                if is_card_settlement:
                    category, is_self = "Pindahan Akaun Sendiri", True

                amount_signed = round(money_in - money_out, 2)
                txn_id = make_txn_id(f"{txn_date}|{posting_date}", bank_source, description_raw, money_in, money_out)
                rows.append({
                    "txn_id": txn_id,
                    "date": txn_date,
                    "bank_source": bank_source,
                    "source_file": path.name,
                    "description_raw": f"{description_raw} (posting {posting_date})",
                    "description_clean": description_raw,
                    "category": category,
                    "money_in": money_in,
                    "money_out": money_out,
                    "amount_signed": amount_signed,
                    "balance": "",
                    "is_self_transfer": is_self,
                })

    if rows and statement_balance is not None:
        # BSN tak print baki running per baris - tapi header bagi baki
        # "as at" tarikh statement, yang representasi baki SELEPAS transaksi
        # terakhir. Letak kat row bertarikh terkini (atau tarikh statement
        # sendiri kalau takde transaksi) untuk profil net worth guna.
        latest_row = max(rows, key=lambda r: r["date"])
        if not statement_as_at or statement_as_at >= latest_row["date"]:
            latest_row["balance"] = statement_balance
    return rows


_MONTH_ABBR = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_ALAIMAN_AMT_RE = re.compile(r"^([\d,]+\.\d{2})(CR)?$")


def _alaiman_signed(token):
    """Baki dalam penyata: suffix CR = baki KREDIT (kad lebih bayar) -> negatif (hutang negatif)."""
    m = _ALAIMAN_AMT_RE.match(token)
    v = clean_amount(m.group(1))
    return -v if m.group(2) else v


def parse_bsn_alaiman_statement(path, self_names, categories):
    """Penyata RASMI bulanan Kad Kredit Al-Aiman BSN ("Penyata Kad Kredit Al-Aiman",
    dimuat turun dari myBSN) - BEZA daripada export "Own Accounts" (parse_bsn_credit_card).
    Satu PDF boleh ada >1 kad (cth VISA ...1111 + MASTERCARD ...2222), setiap kad ada seksyen
    AKTIVITI AKAUN sendiri. Lajur: tarikh pos | tarikh urusan | deskripsi | amaun (suffix 'CR' = kredit).
    Tahun tiada dalam baris -> diambil dari Tarikh Penyata (bulan > bulan penyata = tahun sebelumnya).
    INTEGRITI: per kad, baki sebelumnya + debit - kredit MESTI = baki penyata, kalau tak -> ValueError
    (fail TIDAK dipindah / ledger tak disentuh). Baki penyata sengaja TIDAK ditulis ke ledger supaya
    penyata lama tak jadi liability basi dalam Net Worth (baki terkini datang dari penyata terkini)."""
    rows, per_card = [], {}
    with pdfplumber.open(path) as pdf:
        first = pdf.pages[0].extract_text() or ""
        m = re.search(r"Tarikh Penyata[^\n]*?(\d{2})/(\d{2})/(\d{4})", first)
        if m:
            stmt_month, stmt_year = int(m.group(2)), int(m.group(3))
        else:
            fm = re.search(r"(\d{4})(\d{2})(\d{2})(?=[^\d]*\.pdf$)", path.name)
            if not fm:
                raise ValueError(f"{path.name}: tak jumpa Tarikh Penyata.")
            stmt_year, stmt_month = int(fm.group(1)), int(fm.group(2))
        card, seq, awaiting_balance = None, {}, False
        for page in pdf.pages:
            for line in cluster_words_into_lines(page.extract_words()):
                words = sorted(line, key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in words)
                cm = re.search(r"Account No:\s*[A-Z\- ]+?\s(\d{4})\s(\d{4})\s(\d{4})\s(\d{4})", text)
                if cm:
                    card = cm.group(4)
                    per_card[card] = {"prev": None, "debit": 0.0, "credit": 0.0, "stmt": None}
                    continue
                if card is None:
                    continue
                amt_word = next((w for w in reversed(words) if w["x0"] >= 500 and _ALAIMAN_AMT_RE.match(w["text"])), None)
                if "STATEMENT BALANCE" in text.upper() and "BAKI PENYATA" in text.upper():
                    if amt_word:
                        per_card[card]["stmt"] = _alaiman_signed(amt_word["text"])
                    else:
                        awaiting_balance = True
                    continue
                if awaiting_balance and amt_word and len(words) == 1:
                    per_card[card]["stmt"] = _alaiman_signed(amt_word["text"])
                    awaiting_balance = False
                    continue
                if "PREVIOUS BALANCE" in text.upper() and amt_word:
                    per_card[card]["prev"] = _alaiman_signed(amt_word["text"])
                    continue
                # baris transaksi: [DD MON] (pos) ... [DD MON] (urusan) ... deskripsi ... amaun
                if not (len(words) >= 5 and words[0]["x0"] < 100 and re.match(r"^\d{2}$", words[0]["text"])
                        and words[1]["text"].upper() in _MONTH_ABBR and amt_word):
                    continue
                date_words = [w for w in words if 130 <= w["x0"] < 200]
                if len(date_words) < 2 or date_words[1]["text"].upper() not in _MONTH_ABBR:
                    continue
                desc_words = [w for w in words if 200 <= w["x0"] and w is not amt_word and w["x0"] < 500]
                description_raw = " ".join(w["text"] for w in desc_words)

                def _iso(day, mon):
                    month = _MONTH_ABBR[mon.upper()]
                    return f"{stmt_year - (1 if month > stmt_month else 0):04d}-{month:02d}-{int(day):02d}"

                txn_date = _iso(date_words[0]["text"], date_words[1]["text"])
                posting_iso = _iso(words[0]["text"], words[1]["text"])
                amt_m = _ALAIMAN_AMT_RE.match(amt_word["text"])
                value = clean_amount(amt_m.group(1))
                is_credit = bool(amt_m.group(2))
                money_in, money_out = (value, 0.0) if is_credit else (0.0, value)
                per_card[card]["credit" if is_credit else "debit"] += value

                bank_source = f"BSN Credit Card (...{card})"
                category, is_self = categorize(description_raw, self_names, categories)
                if "card payment" in description_raw.lower():
                    category, is_self = "Pindahan Akaun Sendiri", True
                key = (card, txn_date, posting_iso, description_raw, money_in, money_out)
                seq[key] = seq.get(key, 0) + 1  # transaksi serupa sehari (cth 2x TNG RM101) jangan collapse
                txn_id = make_txn_id(f"{txn_date}|{posting_iso}|{seq[key]}", bank_source, description_raw, money_in, money_out)
                rows.append({
                    "txn_id": txn_id, "date": txn_date, "bank_source": bank_source,
                    "source_file": path.name,
                    "description_raw": f"{description_raw} (posting {posting_iso})",
                    "description_clean": description_raw, "category": category,
                    "money_in": money_in, "money_out": money_out,
                    "amount_signed": round(money_in - money_out, 2),
                    "balance": "", "is_self_transfer": is_self,
                })
    for card, c in per_card.items():
        if c["prev"] is None or c["stmt"] is None:
            raise ValueError(f"{path.name}: kad ...{card} tiada baki sebelumnya/baki penyata.")
        expected = round(c["prev"] + c["debit"] - c["credit"], 2)
        if abs(expected - c["stmt"]) > 0.01:
            raise ValueError(
                f"{path.name}: kad ...{card} TAK TALLY - sebelum {c['prev']:.2f} + debit {c['debit']:.2f} "
                f"- kredit {c['credit']:.2f} = {expected:.2f}, penyata {c['stmt']:.2f}. Fail tak diproses.")
        print(f"  {path.name}: kad ...{card} tally OK (baki penyata RM{c['stmt']:,.2f}).")
    return rows


MAYBANK_TXN_RE = re.compile(
    r"^(\d{2})/(\d{2})(?:/(\d{2}))?\s+(.+?)\s+([\d,]+\.\d{2})([+-])\s+([\d,]+\.\d{2})$"
)


_BOILERPLATE_MARKERS = [
    # Header/footer "fake bold" (double huruf) yang paling kerap muncul -
    # cover dulu walaupun bercampur dengan teks biasa (contoh alamat) dalam
    # baris sama, yang buat nisbah "doubled" keseluruhan baris jadi rendah.
    "NNOOMMBBOORR", "SSTTAATTEEMMEENNTT", "AACCCCOOUUNNTT", "TTAARRIIKKHH",
    "UURRUUSSNNIIAAGGAA", "EENNTTRRYYDDAATTEE", "MMUUKKAA", "PPEENNYYAATTAA",
    "MMaallaayyaann", "PPeerrhhaattii", "BBaakkii", "LLeeggaarr",
    # Notis PIDM & alamat surat-menyurat pemegang akaun - repeat tiap page,
    # bukan sebahagian butiran transaksi.
    "PROTECTEDBYPIDM", "PERSONALSAVER", "MutiaraVille", "Persiaran Multimedia",
    "Cyberjaya,CYBERJAYA", "SELANGOR,MYS", "KINRARA,SELANGOR",
]


def _is_boilerplate_line(line):
    """Maybank punya letterhead/footer (bank address, 'Perhatian/Note'
    disclaimer, nama+alamat pemegang akaun pada setiap page baru) ter-extract
    SEKALI SETIAP PAGE dalam full_text, dan 'fake bold' (setiap huruf
    di-double, contoh 'MMaallaayyaann'). Kalau transaksi jatuh di hujung page,
    baris sampah ni accidentally masuk dalam 'extra' continuation lines
    transaksi tu (termasuk nama pemegang akaun utk page SETERUSNYA - boleh
    false-trigger self-transfer detection). Filter sebelum append ke extra.
    """
    if any(ord(c) > 0x2e80 for c in line):  # aksara CJK (bahagian disclaimer)
        return True
    if any(marker in line for marker in _BOILERPLATE_MARKERS):
        return True
    letters = [c for c in line if c.isalpha()]
    if len(letters) >= 8:
        pairs = range(0, len(letters) - 1, 2)
        doubled = sum(1 for i in pairs if letters[i] == letters[i + 1])
        if doubled / len(pairs) > 0.6:
            return True
    return False


# Jenis akaun Maybank diketahui (nombor akaun -> label) - PENTING: jangan
# bergantung kat nama fail untuk ni (nama fail boleh ditukar/di-standardkan
# semula, dan regex atas nama fail asal bank akan pecah lepas tu). Nombor
# akaun sendiri yang jadi "source of truth", diekstrak dari KANDUNGAN PDF.
MAYBANK_ACCOUNT_TYPES = {
    # Contoh sahaja - ganti dgn nombor akaun Maybank sendiri (rujuk PDF statement):
    "000000-000000": "Savings Account (Example)",
    "000000000000": "Current Account (Example)",
}


def extract_maybank_account_number(full_text):
    """Nombor akaun Maybank muncul lepas header 'NOMBOR AKAUN' (fake-bold
    double-huruf, contoh 'NNOOMMBBOORRAAKKAAUUNN') - anchor ni konsisten
    merentasi current/savings/term financing, lagi reliable dari nama fail."""
    m = re.search(r"NNOOMMBBOORRAAKKAAUUNN[\s\S]{0,40}?[:：]\s*([\d-]{6,20})", full_text)
    return m.group(1) if m else None


def extract_statement_year(full_text):
    """Fallback tahun bila baris transaksi sendiri tak include tahun (format
    DD/MM je) - cungkil dari tarikh statement kat header (DD/MM/YY)."""
    m = re.search(r"(\d{2})/(\d{2})/(\d{2})\b", full_text[:700])
    return f"20{m.group(3)}" if m else "0000"


def extract_statement_date_yyyymmdd(full_text):
    """Macam extract_statement_year tapi pulangkan tarikh PENUH (YYYYMMDD) -
    dipakai untuk nama fail bila statement tiada transaksi (rows=[]), supaya
    tak fallback ke tarikh proses hari ini."""
    m = re.search(r"(\d{2})/(\d{2})/(\d{2})\b", full_text[:700])
    if not m:
        return None
    dd, mm, yy = m.groups()
    return f"20{yy}{mm}{dd}"


def parse_maybank_statement(path, self_names, categories):
    with pdfplumber.open(path) as pdf:
        full_text = "\n".join(p.extract_text() or "" for p in pdf.pages)

    acct_number = extract_maybank_account_number(full_text)
    acct_suffix = acct_number[-4:] if acct_number else "????"
    account_type = MAYBANK_ACCOUNT_TYPES.get(acct_number, "Current Account")
    bank_source = f"Maybank {account_type} (...{acct_suffix})"
    stmt_year = extract_statement_year(full_text)

    start = full_text.find("BEGINNINGBALANCE")
    end = full_text.find("ENDINGBALANCE:")
    lines = []
    if start != -1 and end != -1:
        lines = [l.strip() for l in full_text[start:end].splitlines() if l.strip()][1:]

    rows = []
    current = None

    def flush(cur):
        if not cur:
            return
        description_raw = " | ".join([cur["label"]] + cur["extra"])
        money_out = cur["amount"] if cur["sign"] == "-" else 0.0
        money_in = cur["amount"] if cur["sign"] == "+" else 0.0
        category, is_self = categorize(description_raw, self_names, categories)
        amount_signed = round(money_in - money_out, 2)
        txn_id = make_txn_id(cur["date"], bank_source, description_raw, money_in, money_out)
        rows.append({
            "txn_id": txn_id,
            "date": cur["date"],
            "bank_source": bank_source,
            "source_file": path.name,
            "description_raw": description_raw,
            "description_clean": description_raw,
            "category": category,
            "money_in": money_in,
            "money_out": money_out,
            "amount_signed": amount_signed,
            "balance": cur["balance"],
            "is_self_transfer": is_self,
        })

    for line in lines:
        m3 = MAYBANK_TXN_RE.match(line)
        if m3:
            flush(current)
            dd, mm, yy, label, amt, sign, bal = m3.groups()
            year = f"20{yy}" if yy else stmt_year
            current = {
                "date": f"{year}-{mm}-{dd}",
                "label": label,
                "amount": float(amt.replace(",", "")),
                "sign": sign,
                "balance": float(bal.replace(",", "")),
                "extra": [],
            }
        elif current and not _is_boilerplate_line(line):
            current["extra"].append(line)
    flush(current)
    return rows


TERM_LOAN_RE = re.compile(
    r"^(\d{2})/(\d{2})/(\d{4})\s+(.+?)\s+([\d,]+\.\d{2})([+-])\s+([\d,]+\.\d{2})DR$"
)


def parse_term_loan(path, self_names, categories):
    with pdfplumber.open(path) as pdf:
        full_text = "\n".join(p.extract_text() or "" for p in pdf.pages)

    acct_number = extract_maybank_account_number(full_text)
    acct_suffix = acct_number[-4:] if acct_number else "????"
    # ASBF (ASB Financing): unit ASB dicagar sebagai cagaran; ansuran bulanan
    # didebit dari akaun simpanan Maybank.
    bank_source = f"Maybank Islamic Term Financing - ASBF (...{acct_suffix})"

    start = full_text.find("BEGINNING BALANCE")
    end = full_text.find("ENDING BALANCE")
    lines = []
    if start != -1 and end != -1:
        lines = [l.strip() for l in full_text[start:end].splitlines() if l.strip()][1:]

    rows = []
    current = None

    def flush(cur):
        if not cur:
            return
        description_raw = " | ".join([cur["label"]] + cur["extra"])
        money_out = cur["amount"] if cur["sign"] == "-" else 0.0
        money_in = cur["amount"] if cur["sign"] == "+" else 0.0
        label_upper = cur["label"].upper()
        if "ESI PAYMENT" in label_upper:
            # Ansuran bulanan - duit sebenar dah keluar dari akaun simpanan/
            # semasa (dikira di sana sebagai "Pinjaman & Ansuran"). Entry ni
            # cuma sisi lain transaksi yang sama - exclude supaya tak
            # double-count.
            category, is_self = "Pindahan Akaun Sendiri", True
        elif "PROFIT CHARGED" in label_upper:
            category, is_self = "Kos Faedah/Profit Pinjaman", False
        else:
            category, is_self = categorize(description_raw, self_names, categories)
        txn_id = make_txn_id(cur["date"], bank_source, description_raw, money_in, money_out)
        rows.append({
            "txn_id": txn_id,
            "date": cur["date"],
            "bank_source": bank_source,
            "source_file": path.name,
            "description_raw": description_raw,
            "description_clean": description_raw,
            "category": category,
            "money_in": money_in,
            "money_out": money_out,
            "amount_signed": round(money_in - money_out, 2),
            "balance": cur["balance"],
            "is_self_transfer": is_self,
        })

    for line in lines:
        m3 = TERM_LOAN_RE.match(line)
        if m3:
            flush(current)
            dd, mm, yyyy, label, amt, sign, bal = m3.groups()
            current = {
                "date": f"{yyyy}-{mm}-{dd}",
                "label": label,
                "amount": float(amt.replace(",", "")),
                "sign": sign,
                "balance": float(bal.replace(",", "")),
                "extra": [],
            }
        elif current and not _is_boilerplate_line(line):
            current["extra"].append(line)
    flush(current)
    return rows


def parse_tng_wallet(path, self_names, categories):
    bank_source = "TNG eWallet"
    rows = []
    prev_balance = 0.0

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                for raw_row in table:
                    if not raw_row or raw_row[0] == "Date":
                        continue  # header row
                    if len(raw_row) < 8:
                        continue
                    date_str, status, txn_type, reference, description, details, amount_str, balance_str = raw_row[:8]
                    if status != "Success" or not date_str:
                        continue
                    d, m, y = date_str.strip().split("/")
                    date = f"{y}-{int(m):02d}-{int(d):02d}"
                    amount = clean_amount(amount_str)
                    balance = clean_amount(balance_str)
                    delta = round(balance - prev_balance, 2)
                    prev_balance = balance

                    description_raw = f"{txn_type} | {description.replace(chr(10), ' ')} | {details.replace(chr(10), ' ')}"
                    type_lower = txn_type.lower()
                    if "reload" in type_lower or "top up" in type_lower:
                        # Duit reload (termasuk via GO+ balance) dah dikira di
                        # sisi bank/kad bila wallet di-topup besar-besaran -
                        # exclude supaya tak double-count dengan RFID/payment.
                        category, is_self = "Pindahan Akaun Sendiri", True
                    elif "go+ cash in" in type_lower or "ewallet cash out" in type_lower:
                        # Pergerakan dalaman wallet<->GO+ (pelaburan dalam TNG)
                        # - bukan belanja, duit still dia punya.
                        category, is_self = "Pindahan Akaun Sendiri", True
                    elif "go+ daily earning" in type_lower or "cashback" in type_lower:
                        category, is_self = "Pendapatan Lain", False
                    elif "money packet" in type_lower:
                        category, is_self = "Pendapatan Lain", False
                    elif "card reload" in description.lower():
                        # Top-up fizikal TNG Card dari wallet - dalaman, duit
                        # belum "dibelanja" lagi (sama konsep macam reload).
                        category, is_self = "Pindahan Akaun Sendiri", True
                    else:
                        category, is_self = categorize(description_raw, self_names, categories)
                        if category == "Lain-lain" and "rfid payment" in type_lower:
                            # RFID (tag Touch 'n Go) di Malaysia khusus utk tol -
                            # banyak jenama highway (SILK, BESRAYA, SKVE, LDP,
                            # dll), tak praktikal senarai semua - default "Tol"
                            # ikut JENIS transaksi bila takde keyword match.
                            # NOTA: "paydirect" SENGAJA tak termasuk sini -
                            # PayDirect jenis TNG dipakai utk tol (plaza tertentu
                            # - cover via keyword highway kat categories.json)
                            # DAN POS biasa (contoh "Nu Sentral", "Movenpick
                            # Hotel") - kalau force "Tol" kat sini, POS bukan-tol
                            # tu silap kategori.
                            category = "Tol"

                    money_in = amount if delta >= 0 else 0.0
                    money_out = 0.0 if delta >= 0 else amount
                    ref_flat = reference.replace("\n", "")
                    txn_id = make_txn_id(date, bank_source, f"{ref_flat}|{description_raw}", money_in, money_out)
                    rows.append({
                        "txn_id": txn_id,
                        "date": date,
                        "bank_source": bank_source,
                        "source_file": path.name,
                        "description_raw": description_raw,
                        "description_clean": description_raw,
                        "category": category,
                        "money_in": money_in,
                        "money_out": money_out,
                        "amount_signed": round(money_in - money_out, 2),
                        "balance": balance,
                        "is_self_transfer": is_self,
                    })
    return rows


def parse_asnb_fund(path, self_names, categories):
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        header_text = page.extract_text() or ""
        tables = page.extract_tables()

    m = re.search(r"TRANSACTION DETAILS\s*\n\s*([A-Z0-9 /()\-]+)", header_text)
    fund_name = m.group(1).strip() if m else path.name
    bank_source = f"ASNB {fund_name}"

    rows = []
    for table in tables:
        for raw_row in table:
            if not raw_row or len(raw_row) < 7:
                continue
            date_str, label = raw_row[0], raw_row[1]
            if not date_str or not re.match(r"^\d{2}/\d{2}/\d{4}$", date_str.strip()):
                continue
            if label is None or "opening balance" in label.lower():
                continue  # bukan transaksi sebenar, cuma baki awal
            d, m2, y = date_str.strip().split("/")
            date = f"{y}-{m2}-{d}"
            net_amount_str = (raw_row[6] or "0").replace(",", "").replace(" ", "")
            net_amount = float(net_amount_str or 0)

            label_lower = label.lower()
            if "zakat" in label_lower:
                category = "Zakat"
            elif "distribution" in label_lower or "bonus" in label_lower:
                category = "Dividen & Bonus Pelaburan"
            else:
                category, _ = categorize(f"ASNB {label}", self_names, categories)

            money_in = net_amount if net_amount >= 0 else 0.0
            money_out = 0.0 if net_amount >= 0 else abs(net_amount)
            description_raw = f"{fund_name} | {label}"
            txn_id = make_txn_id(date, bank_source, description_raw, money_in, money_out)
            rows.append({
                "txn_id": txn_id,
                "date": date,
                "bank_source": bank_source,
                "source_file": path.name,
                "description_raw": description_raw,
                "description_clean": description_raw,
                "category": category,
                "money_in": money_in,
                "money_out": money_out,
                "amount_signed": round(money_in - money_out, 2),
                "balance": "",
                "is_self_transfer": False,
            })
    return rows


def parse_asnb_holdings(path):
    """Snapshot pegangan SEMUA dana ASNB (bukan transaksi) - untuk profil
    net worth, bukan transactions_master.csv."""
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        header_text = page.extract_text() or ""
        tables = page.extract_tables()

    m = re.search(r"AS AT (\d{2}/\d{2}/\d{4})", header_text.upper())
    as_at = m.group(1) if m else "?"

    funds = []
    for table in tables:
        for raw_row in table:
            if not raw_row or len(raw_row) < 2:
                continue
            last = raw_row[-1]
            if last is None or last.strip().lower() in ("", "total (rm)") or not re.match(r"^[\d,]+\.\d{2}$", last.strip()):
                continue
            name = " ".join(w for w in raw_row[0].split() if w) if raw_row[0] else ""
            if not name or "jumlah" in name.lower() or "total" in name.lower():
                continue
            value = float(last.replace(",", ""))
            funds.append({"fund": name, "value_rm": value})
    total = round(sum(f["value_rm"] for f in funds), 2)
    return {"as_at": as_at, "funds": funds, "total_value_rm": total, "source_file": path.name}


def _month_name_to_num(text):
    months = {m.lower(): f"{i:02d}" for i, m in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
    return months.get(text.lower()[:3])


def parse_mytnb_receipt(path, self_names, categories):
    """Resit bayaran myTNB (elektrik) - dokumen SATU transaksi, bukan
    statement penuh. Dipakai untuk isi gap bila tiada statement akaun
    bersangkutan untuk tempoh tu."""
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    amt_m = re.search(r"AMOUNT \(RM\)\s*\n?([\d,]+\.\d{2})", text)
    date_m = re.search(r"TRANSACTION DATE\s*\n?(\d{1,2})/(\d{1,2})/(\d{4})", text)
    acct_m = re.search(r"ACCOUNT NUMBER\s*\n?(\d+)", text)
    if not amt_m or not date_m:
        return None
    mm, dd, yyyy = date_m.groups()
    date = f"{yyyy}-{int(mm):02d}-{int(dd):02d}"
    amount = float(amt_m.group(1).replace(",", ""))
    acct = acct_m.group(1) if acct_m else "?"
    bank_source = f"Resit: myTNB (...{acct[-4:]})"
    description = f"Bayaran bil elektrik TNB (resit, bukan statement) | Akaun {acct}"
    return {
        "date": date, "bank_source": bank_source, "description": description,
        "category": "Bil Elektrik", "amount": amount,
    }


def parse_water_receipt(path, self_names, categories):
    """Resit bayaran Air Selangor via FPX/kad (format 'Payment receipt')."""
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    if "Water account" not in text:
        return None
    amt_m = re.search(r"RM\s*([\d,]+\.\d{2})", text)
    date_m = re.search(r"Transaction date & time\s*\n?(\d{1,2}) (\w+) (\d{4})", text)
    acct_m = re.search(r"Water account\(s\)\s*\n?(\d+)", text)
    if not amt_m or not date_m:
        return None
    dd, mon, yyyy = date_m.groups()
    mm = _month_name_to_num(mon)
    if not mm:
        return None
    date = f"{yyyy}-{mm}-{int(dd):02d}"
    amount = float(amt_m.group(1).replace(",", ""))
    acct = acct_m.group(1) if acct_m else "?"
    bank_source = f"Resit: Air Selangor (...{acct[-4:]})"
    description = f"Bayaran bil air (resit, bukan statement) | Akaun {acct}"
    return {
        "date": date, "bank_source": bank_source, "description": description,
        "category": "Bil Air", "amount": amount,
    }


def parse_shopee_receipt(path, self_names, categories):
    """Resit order Shopee/marketplace (format 'ORDER RECEIPT') - guna
    'Total Paid' (lepas voucher), bukan subtotal/harga asal."""
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    if "ORDER RECEIPT" not in text.upper():
        return None
    paid_m = re.search(r"Total Paid\s*RM\s*([\d,]+\.\d{2})", text)
    date_m = re.search(r"Order Paid Date:\s*(\d{2})/(\d{2})/(\d{4})", text)
    product_m = re.search(r"\n([^\n]+)\n\d+\.\d{2}\s+\d+\s+[\d,]+\.\d{2}\n", text)
    if not paid_m or not date_m:
        return None
    dd, mm, yyyy = date_m.groups()
    date = f"{yyyy}-{mm}-{dd}"
    amount = float(paid_m.group(1).replace(",", ""))
    bank_source = "Resit: Shopee"
    description = f"Order Shopee (resit, bukan statement) | {product_m.group(1).strip() if product_m else path.stem}"
    return {
        "date": date, "bank_source": bank_source, "description": description,
        "category": "Beli-belah", "amount": amount,
    }


def parse_transfer_receipt(path, self_names, categories):
    """Resit pemindahan bank (CIMB OCTO / Maybank2U - 'Successful' +
    amaun + penerima). Format pelbagai sikit (OCTO vs M2U vs Scan&Pay)."""
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    if "Successful" not in text or "computer generated" not in text:
        return None
    amt_m = re.search(r"(?:MYR|RM)\s*([\d,]+\.\d{2})", text)
    date_m = re.search(r"(\d{1,2}) (\w+) (\d{4})", text)
    to_m = re.search(r"(?:To |Beneficiary [Nn]ame\s*\n|Recipient Name\s*\n)([A-Z][A-Z ./()]+)", text)
    ref_m = re.search(r"Recipient Reference\s*\n?([^\n]+)", text)
    if not amt_m or not date_m:
        return None
    dd, mon, yyyy = date_m.groups()
    mm = _month_name_to_num(mon)
    if not mm:
        return None
    date = f"{yyyy}-{mm}-{int(dd):02d}"
    amount = float(amt_m.group(1).replace(",", ""))
    recipient = to_m.group(1).strip() if to_m else "?"
    note = ref_m.group(1).strip() if ref_m else ""
    bank_source = "Resit: Pemindahan Bank"
    description_raw = f"Transfer (resit, bukan statement) | To: {recipient} | {note}"
    if "wiring" in note.lower():
        category = "Pembaikan & Renovation Rumah"
    else:
        category, _ = categorize(description_raw, self_names, categories)
    return {
        "date": date, "bank_source": bank_source, "description": description_raw,
        "category": category, "amount": amount,
    }


RACE_RECEIPT_SIGNATURES = [
    "ONLINE REGISTRATION", "SHOW YOUR QR TO THE STAFF", "ORDER TOTAL", "PAYMENT RECEIPT",
    "ACKNOWLEDGEMENT RECEIPT", "RECEIPT OF PAYMENT FOR INVOICE", "FPX TRANSACTION ID",
    "CONFIRMATION SLIP", "IS CONFIRMED!", "FREE ORDER", "DIRIGO EVENTS",
    "ABSOLUTEGO",  # AbsoluteGO official receipt (contoh acara larian) - teks tanpa ruang
    "ADAPTIS PAYMENT SERVICES", "TICKET2U.COM.MY/TICKET/INVOICE",  # Ticket2u acknowledgement - teks berganda ("TTiicckkeett") jadi signature biasa tak match
]


def _undouble_lines(text):
    """Sesetengah PDF (Ticket2u) ekstrak teks dgn setiap aksara berganda ('TTiicckkeett22uu SSddnn',
    ruang TIDAK berganda). Baris yg SEMUA perkataannya (>=4 aksara) berpasangan sama dikecilkan
    balik per-perkataan; baris lain dibiar."""
    def dbl(w):
        return len(w) >= 4 and len(w) % 2 == 0 and w[0::2] == w[1::2]
    out = []
    for ln in text.split(chr(10)):
        words = ln.split(" ")
        if words and all(dbl(w) for w in words):
            ln = " ".join(w[0::2] for w in words)
        out.append(ln)
    return chr(10).join(out)


def _race_label(path):
    """Nama acara dari nama fail (buang tarikh depan + label 'receipt'/'Online Registration')."""
    s = re.sub(r"^\d{4}-\d{2}-\d{2} - ", "", path.stem)
    s = re.sub(r"^(Receipt|receipt|confirmation slip|Acknowledgement Receipt) - ", "", s, flags=re.I)
    s = re.sub(r"^\[\d+\]\s*", "", s)
    s = re.sub(r"\s*[_-]?\s*Online Registration$", "", s, flags=re.I)
    s = re.sub(r"\s*[—-]\s*Receipt$", "", s)
    s = re.sub(r"\s*\(1\)$", "", s)
    s = re.sub(r"^(Invoice|Confirmation Slip)\s*_\s*", "", s)  # "Invoice _ KLSCM" -> "KLSCM"
    s = re.sub(r"\s*_\s*Registration$", "", s)  # "KLSCM VR_ Registration" -> "KLSCM VR"
    s = re.sub(r"\s*-\s*Official Receipt\s*-\s*official-receipt-\w+$", "", s, flags=re.I)  # AbsoluteGO
    return s.replace("®", "").replace("™", "").strip(" -_")


def _parse_date_any(dd, mon, yyyy):
    from datetime import datetime as _dt
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return _dt.strptime(f"{dd} {mon.title()} {yyyy}", fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_race_receipt(path, self_names, categories):
    """Resit pendaftaran larian/acara (EGHL RaceXasia, Show-your-QR, Garmin Race
    Roster, KLSCM/IPAY88, Invoice TNG, FPX Maybank, Ticket2u). Format
    pelbagai - setiap format ada regex sendiri. Return None kalau tiada bukti
    bayaran (slip pendaftaran/percuma) - main() pindahkan ke INFO_."""
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    text = _undouble_lines(text)
    upper = text.upper()
    label = _race_label(path)
    amount = date = method = None
    note = ""

    if "ADAPTIS" in upper and "PAYMENT RECEIPT" in upper:  # eGHL/ADAPTIS email (HeyJom dll) - mesti SEBELUM cabang EGHL
        m_amt = re.search(r"Amount\s*:\s*MYR\s*([\d,]+\.\d{2})", text)
        m_date = re.search(r"Transaction Date\s*:\s*(\d{2}) (\w{3}) (\d{4})", text)
        m_prod = re.search(r"Product Description\s*:\s*(.+)", text)
        if m_prod:
            label = m_prod.group(1).strip()
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "eGHL/ADAPTIS (HeyJom)"
    elif "EGHL" in upper:  # RaceXasia (Circuit Dash, Grey Kaler, Larian Kastam)
        m_amt = re.search(r"TOTAL \(MYR\)\s*([\d,]+\.\d{2})", text)
        m_date = re.search(r"EGHL\s+(\d{4})-(\d{2})-(\d{2})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = f"{m_date.group(1)}-{m_date.group(2)}-{m_date.group(3)}"
            method = "EGHL (RaceXasia)"
    elif "SHOW YOUR QR" in upper:  # Deriv, Feet For Run, Shaftsbury, Taste Munchys
        m_amt = re.search(r"^Total MYR([\d,]+(?:\.\d+)?)\s*$", text, re.M)
        m_date = re.search(r"Date Time\s*\n(\d{1,2})(?:st|nd|rd|th) (\w{3}) (\d{4})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "Show QR (RaceXasia/Ticketing)"
            note = " - tarikh acara, tarikh bayaran tak tertera"
    elif "ORDER TOTAL" in upper:  # Garmin Race Roster
        m_amt = re.search(r"ORDER TOTAL MYR\s*([\d,]+\.\d{2})", text)
        m_date = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4}) \d{1,2}:\d{2} [AP]M", text)
        if m_amt and m_date:
            from datetime import datetime as _dt
            amount = float(m_amt.group(1).replace(",", ""))
            date = _dt.strptime(" ".join(m_date.groups()), "%B %d %Y").strftime("%Y-%m-%d")
            method = "Race Roster (Garmin)"
    elif "DIRIGO EVENTS" in upper and "PAYMENT RECEIPT" in upper:  # KLSCM VR 2021 (IPAY88)
        m_amt = re.search(r"Total Including SST\s+([\d,]+\.\d{2})", text)
        m_date = re.search(r"DATE:\s*(\d{2}) (\w{3}) (\d{4})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "IPAY88"
    elif "DIRIGO EVENTS" in upper:  # KLSCM invoice (bayar TNG eWallet)
        m_amt = re.search(r"Total Including SST RM\s*([\d,]+\.\d{2})", text)
        m_date = re.search(r"Date\s*:\s*(\d{2}) (\w{3}) (\d{4})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "TNG eWallet (invoice)"
    elif "FPX TRANSACTION ID" in upper:  # FPX Maybank2u (merchant luar, cth Stripe)
        m_amt = re.search(r"Amount:\s*RM([\d,]+\.\d{2})", text)
        m_date = re.search(r"Transaction date:\s*(\d{1,2}) (\w{3}) (\d{4})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "FPX Maybank2u"
    elif "ABSOLUTEGO" in upper:  # AbsoluteGO official receipt (contoh acara larian)
        # Teks PDF tiada ruang (cth "Totalpaid RM 95.04", "28Jul2026"). Tarikh pertama
        # (lajur DATE atas) = tarikh bayaran; tarikh acara kemudian ("Sun,06Dec2026") diabaikan.
        m_amt = re.search(r"Totalpaid\s*RM\s*([\d,]+\.\d{2})", text, re.I)
        m_date = re.search(r"(\d{1,2})([A-Za-z]{3})(\d{4})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = "AbsoluteGO (resit rasmi)"
    elif "ACKNOWLEDGEMENT RECEIPT" in upper:  # Ticket2u acknowledgement
        m_amt = re.search(r"payment\s*of\s*RM\s*([\d,]+\.\d{2})", text, re.I)
        m_date = re.search(r"Date\s*:?\s*(\d{2})\s*([A-Za-z]{3})\s*(\d{4})", text)
        m_pay = re.search(r"Payment Method\s*:\s*(\w+)", text, re.I)
        m_evt = re.search(r"^\[\d+\]\s*(.+)$", text, re.M)  # "[45523] EXAMPLE MARATHON 2026"
        if m_evt and label.lower().startswith("ticket2u"):  # nama fail generik -> guna nama acara
            label = m_evt.group(1).strip().title()
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = _parse_date_any(*m_date.groups())
            method = f"Ticket2u ({m_pay.group(1).upper()})" if m_pay else "Ticket2u (kad kredit)"

    if amount is None or date is None:
        return None
    return {
        "date": date, "bank_source": "Resit: Pendaftaran Larian",
        "description": f"{label} | {method} (resit, bukan statement){note}",
        "category": "Sukan & Larian", "amount": amount, "label": label,
    }


def drop_redundant_advice(master):
    """eAdvice (notis transaksi tunggal) = redundant sebaik statement bank yg sama masuk:
    buang baris eAdvice kalau ada baris SUMBER LAIN dgn arah+amaun sama dlm +-2 hari
    (statement lebih lengkap & dah dikategorikan). Cetak setiap yg dibuang (transparent)."""
    from datetime import date as _date
    removed = 0
    for tid, a in list(master.items()):
        if "eAdvice" not in a["bank_source"]:
            continue
        try:
            ad = _date.fromisoformat(a["date"])
        except ValueError:
            continue
        for o in master.values():
            if o is a or "eAdvice" in o["bank_source"]:
                continue
            try:
                od = _date.fromisoformat(o["date"])
            except ValueError:
                continue
            if (abs((od - ad).days) <= 2 and abs(float(o["money_in"]) - float(a["money_in"])) < 0.005
                    and abs(float(o["money_out"]) - float(a["money_out"])) < 0.005):
                del master[tid]
                removed += 1
                print(f"  -> eAdvice {a['date']} RM{float(a['money_in']) + float(a['money_out']):.2f} ({a['description_raw'][:50]}) "
                      f"redundant - dah ada dlm {o['bank_source']} ({o['category']}); baris eAdvice dibuang.")
                break
    return removed


def find_near_duplicate(master, date_str, amount, tol_days=4, tol_amt=1.5, field="money_out"):
    """Receipt tunggal (bukan statement) tak boleh dedup guna txn_id hash
    sebab bank_source/description MESTI beza dari entry statement untuk
    transaksi SAMA. Cross-check guna tarikh+amaun approximate sebaliknya -
    kalau dah ada dalam statement, resit ni redundant, skip. `field` boleh
    "money_out" (resit belanja) atau "money_in" (contoh payslip vs kredit gaji)."""
    from datetime import date as _date
    try:
        target = _date.fromisoformat(date_str)
    except ValueError:
        return None
    for r in master.values():
        try:
            rd = _date.fromisoformat(r["date"])
        except ValueError:
            continue
        if abs((rd - target).days) <= tol_days and abs(float(r[field]) - amount) < tol_amt:
            return r
    return None


def absorb_matching_receipt(master, bank_row, tol_days=3, tol_amt=0.05):
    """Baris dari STATEMENT bank sentiasa sumber utama. Kalau sebelum ni dah ada baris "Resit: ..." untuk
    transaksi SAMA (amaun sama, <= tol_days hari) - resit dimasukkan dulu sebab statement lama tak boleh
    dimuat turun - ia jadi pendua bila statement akhirnya masuk. Fungsi ni: (1) pindahkan kategori/nama
    dari resit ke baris bank kalau baris bank masih Lain-lain / belum dinamakan, (2) buang baris resit.
    Pulang baris resit yang dibuang (atau None)."""
    from datetime import date as _date
    amt = float(bank_row["money_out"] or 0)
    if amt <= 0 or bank_row["bank_source"].startswith("Resit"):
        return None
    try:
        target = _date.fromisoformat(bank_row["date"])
    except ValueError:
        return None
    for tid, r in list(master.items()):
        if not r["bank_source"].startswith("Resit:"):
            continue
        try:
            rd = _date.fromisoformat(r["date"])
        except ValueError:
            continue
        if abs((rd - target).days) <= tol_days and abs(float(r["money_out"] or 0) - amt) < tol_amt:
            if bank_row["category"] == "Lain-lain":
                bank_row["category"] = r["category"]
            if bank_row["description_clean"] == bank_row["description_raw"] or bank_row["category"] == r["category"]:
                if r["description_clean"] and not r["description_clean"].startswith("Transfer (resit"):
                    bank_row["description_clean"] = r["description_clean"]
            del master[tid]
            return r
    return None


def parse_payslip(path, self_names, categories):
    """Slip gaji majikan (CONTOH khusus satu format PDF - ganti utk majikan sendiri). Gaji biasa yang dah ada statement
    bank utk bulan tu REDUNDANT (dah tercatat sebagai kredit - main() check
    vs money_in guna find_near_duplicate, skip kalau match). Tapi kalau
    takde statement bank utk tempoh tu (contoh Jan-Okt 2025 sblm mula track
    akaun Maybank), slip ni jadi SATU-SATUNYA sumber - treat macam resit
    gap-detection (parse_transfer_receipt dkk), bukan auto-skip buta."""
    with pdfplumber.open(path) as pdf:
        text = pdf.pages[0].extract_text() or ""
    date_m = re.search(r"PAYMENT DATE\s*:\s*(\d{2})/(\d{2})/(\d{4})", text)
    net_m = re.search(r"NET INCOME\s+([\d,]+\.\d{2})", text)
    month_m = re.search(r"MONTH\s*:\s*([A-Z]+ \d{4})", text)
    if not date_m or not net_m:
        return None
    dd, mm, yyyy = date_m.groups()
    date = f"{yyyy}-{mm}-{dd}"
    amount = float(net_m.group(1).replace(",", ""))
    month_label = month_m.group(1).title() if month_m else ""
    special = None
    for kw in ("ADVANCE", "BONUS", "GANJARAN", "G13"):
        if kw in text.upper():
            special = kw.title()
            break
    description_raw = f"Payslip | {month_label}" + (f" | {special}" if special else "")
    return {
        "date": date, "bank_source": "Maybank Savings Account (FlexiSaver) (...XXXX)",
        "description": description_raw, "category": "Bonus" if special in ("Bonus Korporat", "Bonus") else "Gaji",  # G13 = gaji bulan ke-13
        "amount": amount,
    }


def parse_kwsp_holdings(path):
    """Snapshot KWSP (EPF) - 'Penyata Ahli' - bukan transaksi, untuk profil
    net worth je (caruman gaji tak masuk cashflow dashboard - duit tu dah
    potong pre-income, tak pernah lalu akaun bank/wallet dia)."""
    with pdfplumber.open(path) as pdf:
        header_text = pdf.pages[0].extract_text() or ""

    m = re.search(r"JUMLAH SIMPANAN\s*:\s*RM\s*([\d,]+\.\d{2})", header_text.upper())
    total = float(m.group(1).replace(",", "")) if m else 0.0
    d = re.search(r"Tarikh Penyata\s*:\s*(\d{2})/(\d{2})/(\d{4})", header_text)
    as_at = f"{d.group(1)}/{d.group(2)}/{d.group(3)}" if d else "?"

    accounts = []
    for acc_m in re.finditer(
        r"(Akaun (?:Persaraan|Sejahtera|Fleksibel) \(Akaun \d\))\s+"
        r"([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+-?([\d,]+\.\d{2})\s+[\d,.]+\s+([\d,]+\.\d{2})",
        header_text,
    ):
        name, _, _, _, ending = acc_m.groups()
        accounts.append({"fund": name.strip(), "value_rm": float(ending.replace(",", ""))})

    return {"as_at": as_at, "funds": accounts, "total_value_rm": total, "source_file": path.name}


def parse_asnb_annual_summary_meta(path):
    """Redundant dengan DTLstat (tak jana row), tapi perlu meta (nama dana +
    tarikh) untuk standard_parsed_name() bila fail ni dipindah ke parsed/."""
    with pdfplumber.open(path) as pdf:
        header_text = pdf.pages[0].extract_text() or ""
    m = re.search(r"DISTRIBUTION STATEMENT\s*\n\s*([A-Z0-9 /()\-]+)", header_text)
    fund_name = m.group(1).strip() if m else "fund"
    d = re.search(r"ENDING\s*(\d{2})/(\d{2})/(\d{4})", header_text.upper())
    as_at = f"{d.group(1)}/{d.group(2)}/{d.group(3)}" if d else "01/01/2026"
    return {"fund_name": fund_name, "as_at": as_at}


def parse_bank_advice(path, self_names, categories):
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)

    is_credit = "CREDIT ADVICE" in text
    date_m = re.search(r"Advice Date\s*:\s*(\d{2})/(\d{2})/(\d{4})", text)
    date = f"{date_m.group(3)}-{date_m.group(2)}-{date_m.group(1)}" if date_m else "0000-00-00"
    advice_type_m = re.search(r"Advice Type\s*:\s*(.+)", text)
    advice_type = advice_type_m.group(1).strip() if advice_type_m else "Advice"
    customer_m = re.search(r"Customer Name\s*:\s*(.+)", text)
    customer = customer_m.group(1).strip() if customer_m else "?"
    bank_m = re.search(r"Rem[ io]*t[ i]*ng Bank\s*:\s*(.+)", text)
    other_bank = bank_m.group(1).strip() if bank_m else ""
    amt_m = re.search(r"Total Amount\s*:\s*([\d,]+\.\d{2})", text)
    amount = float(amt_m.group(1).replace(",", "")) if amt_m else 0.0
    acct_m = re.search(r"Account No\s*:\s*(\d+)", text)
    acct_suffix = acct_m.group(1)[-4:] if acct_m else "????"

    bank_source = f"Maybank eAdvice (...{acct_suffix})"
    description_raw = f"{advice_type} | {'From' if is_credit else 'To'}: {customer}" + (f" via {other_bank}" if other_bank else "")
    money_in = amount if is_credit else 0.0
    money_out = 0.0 if is_credit else amount
    category = "Pendapatan Lain" if is_credit else categorize(description_raw, self_names, categories)[0]
    txn_id = make_txn_id(date, bank_source, description_raw, money_in, money_out)

    return [{
        "txn_id": txn_id,
        "date": date,
        "bank_source": bank_source,
        "source_file": path.name,
        "description_raw": description_raw,
        "description_clean": description_raw,
        "category": category,
        "money_in": money_in,
        "money_out": money_out,
        "amount_signed": round(money_in - money_out, 2),
        "balance": "",
        "is_self_transfer": False,
    }]


def detect_pdf_format(path):
    with pdfplumber.open(path) as pdf:
        first_page_text = pdf.pages[0].extract_text() or ""
        # Cek signature page pertama dulu SEBELUM extract semua page - fail
        # macam TNG wallet boleh beratus muka surat, mahal nak extract_text()
        # semua page dua kali (sekali detect, sekali parse).
        if "TNG WALLET TRANSACTION HISTORY" in first_page_text.upper():
            return "tng_wallet"
        if "UNIT TRUST INVESTMENT HOLDING STATEMENT" in first_page_text.upper():
            return "asnb_holdings"
        if "NO. AHLI KWSP" in first_page_text.upper() or "JUMLAH SIMPANAN" in first_page_text.upper():
            return "kwsp_holdings"
        if "ANNUAL INCOME DISTRIBUTION STATEMENT" in first_page_text.upper():
            return "asnb_annual_summary"  # redundant dgn DTLstat - skip
        if "THANK YOU FOR USING MYTNB" in first_page_text.upper():
            return "mytnb_receipt"
        if "WATER ACCOUNT" in first_page_text.upper() and "TOTAL AMOUNT PAID" in first_page_text.upper():
            return "water_receipt"
        if "ORDER RECEIPT" in first_page_text.upper():
            return "shopee_receipt"
        if "SUCCESSFUL" in first_page_text.upper() and "COMPUTER GENERATED" in first_page_text.upper():
            return "transfer_receipt"
        # Dokumen bukan transaksi - bil BELUM dibayar, kuota, invois kontrak
        # perkhidmatan. Flag eksplisit (bukan "format tak dikenali") supaya
        # user faham sebab tak diproses jadi transaksi.
        upper = first_page_text.upper()
        if "BIL ELEKTRIK" in upper or ("INVOIS" in upper and "BIL AIR" in upper):
            return "info_unpaid_bill"
        if "TM Technology Services".upper() in upper and "INVOICE" in upper:
            return "info_unpaid_bill"
        if "TT DOTCOM" in upper and "INVOICE" in upper:
            return "info_unpaid_bill"
        if "OFFICIAL RECEIPT" in upper and "BADAN PENGURUSAN" in upper:
            # Resit rasmi JMB (Joint Management Body) - perlu check nama
            # "Paid By" kat main() sebelum putuskan INFO vs transaksi sebenar
            # (unit ni disewakan - kalau tuan rumah yang bayar terus, bukan
            # transaksi user; kalau nama user sendiri yang tertera, lain cerita).
            return "info_jmb_receipt"
        if "CERTIFICATE OF" in upper.replace("C OMPLETION", "COMPLETION") and "COMPLETION" in upper.replace(" ", ""):
            return "info_certificate"  # sijil penyertaan/tamat larian - tiada amaun, bukan transaksi
        if "QUOTATION" in upper or "QUOTE" in upper:
            return "info_quotation"
        if "BORANG PESANAN PERKHIDMATAN" in upper or "PROGRESS INVOICE" in upper:
            return "info_service_contract"
        if "PAY SLIP" in upper and "PERTUBUHAN KESELAMATAN SOSIAL" in upper:
            # Jangan auto-skip di sini - main() kena gap-check vs money_in
            # dulu (statement bank utk bulan tu mungkin takde, contoh
            # tempoh sblm mula track akaun Maybank).
            return "payslip"
        if "TRANSACTION DETAILS" in first_page_text.upper() and (
            "AMANAH SAHAM" in first_page_text.upper() or "ASN " in first_page_text.upper()
        ):
            return "asnb_fund_detail"
        if "AL-AIMAN CREDIT CARD STATEMENT" in first_page_text.upper():
            return "bsn_alaiman_statement"
        if "SAVINGS ACCOUNT TRANSACTION DETAILS" in first_page_text.upper() and "CIMB BANK" in first_page_text.upper():
            return "cimb_savings_statement"
        if "TERM FINANCING" in first_page_text.upper():
            return "term_loan"
        if "CREDIT ADVICE" in first_page_text or "DEBIT ADVICE" in first_page_text:
            return "bank_advice"
        if any(sig in upper for sig in RACE_RECEIPT_SIGNATURES):
            return "race_receipt"  # parse_race_receipt() tentukan ada amaun atau tidak
        text = first_page_text +"\n".join(p.extract_text() or "" for p in pdf.pages[1:])
    if "Transaction Date Posting Date Description Debit(RM) Credit(RM)" in text:
        return "mybsn_credit_card"
    if "BEGINNINGBALANCE" in text and "ENDINGBALANCE" in text:
        return "maybank_current_account"
    return None


def load_master():
    if not MASTER_PATH.exists():
        return {}
    with open(MASTER_PATH, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return {row["txn_id"]: row for row in reader}


def add_zakat_receipts(master):
    """Bayaran zakat saluran LAIN (fitrah/pendapatan via portal) drpd penyata rasmi (tax_history.json) yang
    belum ada dlm ledger (statement bank lama tiada) -> masuk sbg baris 'Resit:' kategori Zakat.
    Zakat melalui POTONGAN GAJI TIDAK dimasukkan (gaji dlm ledger sudah BERSIH - elak kira dua kali).
    ASNB (KAUNTER PELABURAN) dilangkau (sudah ada dlm ledger). Bila statement bank sepadan masuk,
    absorb_matching_receipt() buang resit ni. Pulang bilangan baris ditambah."""
    from datetime import date as _date
    if not TAX_HISTORY_PATH.exists():
        return 0
    data = json.loads(TAX_HISTORY_PATH.read_text(encoding="utf-8"))
    added = 0
    for ta, y in sorted(data.items()):
        for it in (y.get("zakat") or {}).get("items", []):
            if it.get("c") != "lain" or "PELABURAN" in it["t"].upper():
                continue
            try:
                dd, mm, yy = it["d"].split("/")
                date_iso = f"{yy}-{mm}-{dd}"
                target = _date.fromisoformat(date_iso)
            except ValueError:
                continue
            amt = round(float(it["a"]), 2)
            dup = False
            for r in master.values():
                try:
                    rd = _date.fromisoformat(r["date"])
                except ValueError:
                    continue
                if (abs((rd - target).days) <= 14 and abs(float(r["money_out"] or 0) - amt) < 0.005
                        and (r["category"] == "Zakat" or "zakat" in (r["description_raw"] + r["description_clean"]).lower())):
                    dup = True
                    break
            if dup:
                continue
            src = "Resit: Penyata zakat rasmi (bukan statement bank)"
            desc = f"Resit: Zakat {it['t'].title()} (penyata rasmi {ta})"
            txn_id = make_txn_id(date_iso, src, desc, 0.0, amt)
            if txn_id in master:
                continue
            master[txn_id] = {
                "txn_id": txn_id, "date": date_iso, "bank_source": src, "source_file": f"{ta}_ZAKAT-penyata.pdf",
                "description_raw": desc, "description_clean": desc, "category": "Zakat",
                "money_in": 0.0, "money_out": amt, "amount_signed": -amt, "balance": "", "is_self_transfer": False,
            }
            added += 1
    return added


def add_payslip_zakat(master):
    """Zakat POTONGAN GAJI ialah duit user sendiri, tapi gaji dlm ledger ialah BERSIH jadi ia tak nampak.
    Dari payslip_deductions.csv: setiap payslip ada zakat > 0 -> 2 baris berpasangan (bersih sifar pada
    aliran tunai/simpanan, tapi zakat nampak sbg belanja & gaji nampak lebih dekat gaji kasar):
      (1) belanja kategori Zakat, (2) pendapatan kategori Gaji 'tambah balik'. Idempoten (txn_id).
    KWSP/PERKESO/PCB TIDAK diperlakukan begini (potongan berkanun, keputusan Round 2 Dis). Pulang bil baris ditambah."""
    if not PAYSLIP_DEDUCTIONS_PATH.exists():
        return 0
    added = 0
    src = "Payslip (potongan gaji)"
    with open(PAYSLIP_DEDUCTIONS_PATH, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            amt = round(float(r["zakat_salary"] or 0), 2)
            if amt <= 0:
                continue
            d = r["payment_date"]
            desc_out = f"Resit: Zakat potongan gaji {d[:7]} (payslip {r['payslip_no']})"
            desc_in = f"Payslip | {d[:7]} | tambah balik zakat potongan gaji (gaji kasar) | {r['payslip_no']}"
            for cat, desc, m_in, m_out in (("Zakat", desc_out, 0.0, amt), ("Gaji", desc_in, amt, 0.0)):
                tid = make_txn_id(d, src, desc, m_in, m_out)
                if tid in master:
                    continue
                master[tid] = {
                    "txn_id": tid, "date": d, "bank_source": src, "source_file": r["source_file"],
                    "description_raw": desc, "description_clean": desc, "category": cat,
                    "money_in": m_in, "money_out": m_out, "amount_signed": round(m_in - m_out, 2),
                    "balance": "", "is_self_transfer": False,
                }
                added += 1
    return added


def apply_merchant_labels(rows):
    """Tambah label info (cth 'Car wash') di depan description_clean ikut categories.json
    'merchant_labels'. Idempoten; description_raw tak disentuh."""
    try:
        with open(CATEGORIES_PATH, encoding="utf-8") as f:
            labels = json.load(f).get("merchant_labels", [])
    except (OSError, ValueError):
        return False
    changed = False
    for r in rows:
        hay = (r["description_raw"] + r["description_clean"]).lower().replace(" ", "")
        for m in labels:
            if m["match"].lower().replace(" ", "") in hay and not r["description_clean"].startswith(m["label"] + " - "):
                r["description_clean"] = m["label"] + " - " + r["description_clean"]
                changed = True
                break
    return changed


def save_master(records_by_id):
    # Tulis selamat: bina penuh dlm memori, tulis ke .tmp, os.replace (jangan kosongkan fail asal).
    import io
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    apply_merchant_labels(rows)
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=MASTER_FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue()
    data.encode("utf-8")
    tmp = MASTER_PATH.with_suffix(".csv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(data)
    os.replace(tmp, MASTER_PATH)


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


PAYSLIP_DEDUCTIONS_PATH = ROOT / "payslip_deductions.csv"
PAYSLIP_MANUAL_PATH = ROOT / "payslip_deductions_manual.csv"


def _payslip_deductions():
    """Potongan gaji drpd payslip PERKESO dlm statements/parsed/: KWSP pekerja, PERKESO pekerja,
    zakat potongan gaji. Gaji dalam ledger ialah gaji BERSIH, jadi potongan ni TAK ada dalam
    transaksi - tapi relevan utk pelepasan/rebat cukai. Nyahduplikasi ikut no. payslip
    (PY-PY-xxxx; fail bonus/INFO_ boleh jadi salinan sama). Tulis payslip_deductions.csv (gitignored)
    + return {tahun: {kwsp, perkeso, zakat, payslips}}."""
    import glob
    seen, rows = set(), []
    paths = sorted(set(glob.glob(str(PARSED_DIR / "*payslip.pdf"))))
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


TAX_HISTORY_PATH = ROOT / "tax_history.json"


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
            **(extra or {}),
        })
        + ";\n"
    )


_KPI_ROW_HTML = """
  <div class="kpi-row">
    <div class="kpi pos"><div class="label" data-i18n data-en="Total Income" data-ms="Jumlah Masuk">Total Income</div><div class="value" id="kpi-income">-</div></div>
    <div class="kpi neg"><div class="label" data-i18n data-en="Total Expenses (actual)" data-ms="Jumlah Belanja (sebenar)">Total Expenses (actual)</div><div class="value" id="kpi-expense">-</div></div>
    <div class="kpi good"><div class="label" data-i18n data-en="Net" data-ms="Net">Net</div><div class="value" id="kpi-net">-</div></div>
    <div class="kpi good"><div class="label" data-i18n data-en="Savings Rate" data-ms="Kadar Simpanan">Savings Rate</div><div class="value" id="kpi-savings">-</div></div>
  </div>
"""

_TXN_TABLE_HEADER_HTML = """<tr>
      <th data-sort-key="date"><span data-i18n data-en="Date" data-ms="Tarikh">Date</span><span class="sort-arrow"></span></th>
      <th data-sort-key="description"><span data-i18n data-en="Description" data-ms="Deskripsi">Description</span><span class="sort-arrow"></span></th>
      <th data-sort-key="category"><span data-i18n data-en="Category" data-ms="Kategori">Category</span><span class="sort-arrow"></span></th>
      <th data-sort-key="amount"><span data-i18n data-en="Amount" data-ms="Amaun">Amount</span><span class="sort-arrow"></span></th>
    </tr>"""

_LAIN_LAIN_HTML = f"""
  <h2 id="lain-lain-heading" class="warn" style="display:none"></h2>
  <div class="note warn" id="lain-lain-note" style="display:none" data-i18n
       data-en="These transactions fall under 'Other' because they did not match any keyword. Review them and tell Claude the correct category so categories.json can be updated."
       data-ms="Transaksi ni masuk 'Lain-lain' sebab tak match keyword apa-apa. Semak dan bagitau Claude kategori yang betul supaya categories.json boleh dikemaskini.">
    These transactions fall under 'Other' because they did not match any keyword. Review them and tell Claude the correct category so categories.json can be updated.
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


def generate_overview(records_by_id):
    """Data KESELURUHAN (semua tempoh, tiada filter bulan/tahun) - KPI,
    trend sejarah penuh, kategori, corak hari, jadual penuh boleh search.
    Drill ke satu bulan tertentu ada di page Monthly Expenses (monthly.html)."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows)

    body_html = f"""
  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}

  <h2 style="margin-top:32px" data-i18n data-en="Category Breakdown" data-ms="Pecahan Kategori">Category Breakdown</h2>
  <div class="note" data-i18n
       data-en="Ranked totals for the expense and income categories below."
       data-ms="Jumlah tersusun untuk kategori belanja dan pendapatan di bawah.">
    Ranked totals for the expense and income categories below.
  </div>
  <div id="expense-cat-chart" style="margin-top:12px"></div>
  <div id="income-cat-chart" style="margin-top:20px"></div>

  <section>
    <h2><span data-i18n data-en="Expenses by Category" data-ms="Duit Keluar ikut Kategori">Expenses by Category</span><span id="cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="All categories, sorted by amount (full history). Click a category to filter the charts and table below."
         data-ms="Semua kategori, disusun ikut amaun (sejarah penuh). Klik kategori untuk tapis graf dan jadual bawah.">
      All categories, sorted by amount (full history). Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="category-cards" style="margin-top:16px"></div>
  </section>

  <section style="margin-top:32px">
    <h2><span data-i18n data-en="Income by Category" data-ms="Duit Masuk ikut Kategori">Income by Category</span><span id="income-cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="All income sources, sorted by amount (full history). Click a category to filter the charts and table below."
         data-ms="Semua sumber pendapatan, disusun ikut amaun (sejarah penuh). Klik kategori untuk tapis graf dan jadual bawah.">
      All income sources, sorted by amount (full history). Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="income-category-cards" style="margin-top:16px"></div>
  </section>

  <h2 style="margin-top:32px" data-i18n data-en="Monthly Trend" data-ms="Trend Bulanan">Monthly Trend</h2>
  <div class="note" data-i18n
       data-en="All Categories: full history, income vs expenses by month. Select a category (or click a card above) to see its own trend over time."
       data-ms="Semua Kategori: sejarah penuh, masuk vs belanja tiap bulan. Pilih kategori (atau klik kad di atas) untuk tengok corak naik/turun dia sendiri ikut bulan.">
    All Categories: full history, income vs expenses by month. Select a category (or click a card above) to see its own trend over time.
  </div>
  <select id="trend-select" class="inline-select" style="margin-top:10px"></select>
  <div id="trend-bars-wrap" style="margin-top:12px">
    <div class="legend">
      <span class="key"><span class="swatch" style="background:var(--series-1)"></span><span data-i18n data-en="Income" data-ms="Masuk">Income</span></span>
      <span class="key"><span class="swatch" style="background:var(--series-2)"></span><span data-i18n data-en="Expense" data-ms="Belanja">Expense</span></span>
    </div>
    <div class="month-chart" id="month-chart" style="margin-top:12px"></div>
  </div>
  <div id="trend-line-wrap" style="margin-top:12px; display:none">
    <div class="note" id="cat-trend-stat"></div>
    <div class="trend-chart-wrap"><svg id="cat-trend-chart" viewBox="0 0 1000 200" preserveAspectRatio="none"></svg></div>
  </div>

  {_txn_table_html("All Transactions", "Semua Transaksi")}
  {_LAIN_LAIN_HTML}
  <script>
  {data_js_content}
  {DASHBOARD_JS}
  </script>
"""
    html_out = app_shell(
        "overview", ("Overview", "Ringkasan"),
        (
            f"{len(rows)} transactions from {len(set(r['source_file'] for r in rows))} statements, full history. "
            "Self-transfers are not counted as expenses.",
            f"{len(rows)} transaksi dari {len(set(r['source_file'] for r in rows))} statement, sejarah penuh. "
            "Pindahan akaun sendiri tak dikira dalam belanja.",
        ),
        body_html,
    )
    DASHBOARD_PATH.parent.mkdir(exist_ok=True)
    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(html_out)


def generate_yearly(records_by_id):
    """Perbelanjaan ikut SATU tahun je (default tahun terkini dalam data) -
    tiada mod "semua tempoh" (tu kat Overview), tiada mod "satu bulan" (tu
    kat Monthly Expenses). Design/struktur sama dgn Monthly Expenses (kad
    atas, graf tengah, senarai bawah - rujuk PROGRESS.md Round 20) - cuma
    filter-bar cuma f-year (tiada f-month), dan "trend" dia ikut BULAN
    dalam tahun tu (bukan hari dalam bulan)."""
    rows = sorted(records_by_id.values(), key=lambda r: r["date"])
    data_js_content = _txn_data_js(rows, {"taxRelief": _tax_relief_map(), "payslipDeductions": _payslip_deductions(), "taxHistory": _tax_history_payload()})

    body_html = f"""
  <div class="chip-row" id="quick-filters"></div>
  <div class="filter-bar">
    <button id="f-prev" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Previous year" data-ms="Tahun sebelum" aria-label="Previous year">&lsaquo;</button>
    <select id="f-year"></select>
    <button id="f-next" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Next year" data-ms="Tahun selepas" aria-label="Next year">&rsaquo;</button>
    <span class="filter-note" id="f-note"></span>
  </div>

  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}

  <h2 style="margin-top:32px" data-i18n data-en="Category Breakdown" data-ms="Pecahan Kategori">Category Breakdown</h2>
  <div class="note" data-i18n
       data-en="Ranked totals for the expense and income categories below."
       data-ms="Jumlah tersusun untuk kategori belanja dan pendapatan di bawah.">
    Ranked totals for the expense and income categories below.
  </div>
  <div id="expense-cat-chart" style="margin-top:12px"></div>
  <div id="income-cat-chart" style="margin-top:20px"></div>

  <section>
    <h2><span data-i18n data-en="Expenses by Category" data-ms="Duit Keluar ikut Kategori">Expenses by Category</span><span id="cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="This year's categories, sorted by amount. Click a category to filter the charts and table below."
         data-ms="Kategori tahun ni, disusun ikut amaun. Klik kategori untuk tapis graf dan jadual bawah.">
      This year's categories, sorted by amount. Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="category-cards" style="margin-top:16px"></div>
  </section>

  <section style="margin-top:32px">
    <h2><span data-i18n data-en="Income by Category" data-ms="Duit Masuk ikut Kategori">Income by Category</span><span id="income-cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="This year's income sources, sorted by amount. Click a category to filter the charts and table below."
         data-ms="Sumber pendapatan tahun ni, disusun ikut amaun. Klik kategori untuk tapis graf dan jadual bawah.">
      This year's income sources, sorted by amount. Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="income-category-cards" style="margin-top:16px"></div>
  </section>

  <h2 style="margin-top:32px" data-i18n data-en="Monthly Trend" data-ms="Trend Bulanan">Monthly Trend</h2>
  <div class="note" data-i18n
       data-en="All Categories: income vs expenses by month, this year. Select a category (or click a card above) to see its own trend over the year."
       data-ms="Semua Kategori: masuk vs belanja tiap bulan, tahun ni. Pilih kategori (atau klik kad di atas) untuk tengok corak naik/turun dia sendiri sepanjang tahun.">
    All Categories: income vs expenses by month, this year. Select a category (or click a card above) to see its own trend over the year.
  </div>
  <select id="trend-select-yearly" class="inline-select" style="margin-top:10px"></select>
  <div id="trend-bars-wrap-yearly" style="margin-top:12px">
    <div class="legend">
      <span class="key"><span class="swatch" style="background:var(--series-1)"></span><span data-i18n data-en="Income" data-ms="Masuk">Income</span></span>
      <span class="key"><span class="swatch" style="background:var(--series-2)"></span><span data-i18n data-en="Expense" data-ms="Belanja">Expense</span></span>
    </div>
    <div class="month-chart" id="year-month-chart" style="margin-top:12px"></div>
  </div>
  <div id="trend-line-wrap-yearly" style="margin-top:12px; display:none">
    <div class="note" id="cat-trend-stat-yearly"></div>
    <div class="trend-chart-wrap"><svg id="cat-trend-chart-yearly" viewBox="0 0 1000 200" preserveAspectRatio="none"></svg></div>
  </div>

  {_txn_table_html("This Year's Transactions", "Transaksi Tahun Ni")}
  {_LAIN_LAIN_HTML}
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
    data_js_content = _txn_data_js(rows, {"taxRelief": _tax_relief_map(), "payslipDeductions": _payslip_deductions(), "taxHistory": _tax_history_payload(), "receiptLinks": _receipt_links(rows), "incomeTax": _income_tax_map()})

    body_html = f"""
  <div id="tax-page-marker" hidden></div>
  <section class="card" aria-labelledby="tax-disc-h" style="padding:16px 20px;margin:0 0 16px;border:1px solid var(--gridline);border-radius:12px">
    <h2 id="tax-disc-h" style="margin:0 0 8px;font-size:15px" data-i18n data-en="Disclaimer and LHDN references" data-ms="Penafian dan rujukan LHDN">Disclaimer and LHDN references</h2>
    <p style="margin:0 0 8px;font-size:13px" data-i18n
       data-en="This page is a personal record-keeping guide built automatically from your own documents. It is NOT tax advice and NOT an official LHDN calculation. Caps, rebates and exemptions shown are for YA 2025 and may change; YA 2026 has not been verified. Matching a category to a relief is only a suggestion: not every item qualifies and official receipts are required. Your official figures are your Form EC (employer) and the LHDN assessment. Confirm with LHDN or a licensed tax agent before you file in MyTax (e-Filing)."
       data-ms="Page ni panduan rekod peribadi yang dijana auto daripada dokumen kau sendiri. Ia BUKAN nasihat cukai dan BUKAN pengiraan rasmi LHDN. Had, rebat dan pengecualian yang dipaparkan ialah untuk YA 2025 dan mungkin berubah; YA 2026 belum disahkan. Padanan kategori kepada pelepasan hanya cadangan: bukan semua item layak dan resit rasmi diperlukan. Angka rasmi kau ialah Borang EC (majikan) dan penilaian LHDN. Sahkan dengan LHDN atau ejen cukai berlesen sebelum failkan di MyTax (e-Filing).">This page is a personal record-keeping guide built automatically from your own documents. It is NOT tax advice and NOT an official LHDN calculation. Caps, rebates and exemptions shown are for YA 2025 and may change; YA 2026 has not been verified. Matching a category to a relief is only a suggestion: not every item qualifies and official receipts are required. Your official figures are your Form EC (employer) and the LHDN assessment. Confirm with LHDN or a licensed tax agent before you file in MyTax (e-Filing).</p>
    <div style="font-size:13px;font-weight:600;margin:8px 0 4px" data-i18n data-en="Sources (Lembaga Hasil Dalam Negeri Malaysia)" data-ms="Sumber (Lembaga Hasil Dalam Negeri Malaysia)">Sources (Lembaga Hasil Dalam Negeri Malaysia)</div>
    <ul style="margin:0;padding-left:20px;font-size:13px;line-height:1.6">
      <li><a href="https://www.hasil.gov.my/en/individu/pelepasan-cukai/" target="_blank" rel="noopener noreferrer" data-i18n data-en="LHDN: Individual tax reliefs (YA 2025 table, rebates, zakat and donations)" data-ms="LHDN: Pelepasan cukai individu (jadual YA 2025, rebat, zakat dan derma)">LHDN: Individual tax reliefs (YA 2025 table, rebates, zakat and donations)</a></li>
      <li><a href="https://www.hasil.gov.my/en/individu/" target="_blank" rel="noopener noreferrer" data-i18n data-en="LHDN: Individual portal (exempt income, filing guides)" data-ms="LHDN: Portal individu (pendapatan dikecualikan, panduan pemfailan)">LHDN: Individual portal (exempt income, filing guides)</a></li>
      <li data-i18n data-en="LHDN Public Ruling No. 5/2019 (employment income: travel/petrol/toll, parking and meal allowances) - search 'Public Ruling 5/2019' on hasil.gov.my" data-ms="Ketetapan Umum LHDN No. 5/2019 (pendapatan pekerjaan: perjalanan/petrol/tol, parkir dan elaun makan) - cari 'Public Ruling 5/2019' di hasil.gov.my">LHDN Public Ruling No. 5/2019 (employment income: travel/petrol/toll, parking and meal allowances) - search 'Public Ruling 5/2019' on hasil.gov.my</li>
      <li data-i18n data-en="Your own documents: Form EC (employer), Form BE and official zakat statements" data-ms="Dokumen kau sendiri: Borang EC (majikan), Borang BE dan penyata zakat rasmi">Your own documents: Form EC (employer), Form BE and official zakat statements</li>
    </ul>
    <div class="note" data-i18n data-en="Links checked 3 Dec 2026. LHDN may reorganise its website; if a link moves, search the title on hasil.gov.my." data-ms="Pautan disemak 3 Dis 2026. LHDN mungkin ubah susunan laman web; kalau pautan berubah, cari tajuk di hasil.gov.my.">Links checked 3 Dec 2026. LHDN may reorganise its website; if a link moves, search the title on hasil.gov.my.</div>
  </section>
  <div class="chip-row" id="quick-filters"></div>
  <div class="filter-bar">
    <button id="f-prev" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Previous year" data-ms="Tahun sebelum" aria-label="Previous year">&lsaquo;</button>
    <select id="f-year" aria-label="Year"></select>
    <button id="f-next" class="step" type="button" data-i18n data-i18n-target="ariaLabel"
      data-en="Next year" data-ms="Tahun selepas" aria-label="Next year">&rsaquo;</button>
    <span class="filter-note" id="f-note"></span>
  </div>

  <div class="note" style="margin-top:16px" data-i18n
       data-en="Guide only, not tax advice. Four steps: what you already filed, how close you are to the travel-claim cap, which spending might qualify for relief, then which receipts you still need to find."
       data-ms="Panduan sahaja, bukan nasihat cukai. Empat langkah: apa yang dah di-file, sejauh mana meter had claim perjalanan, belanja mana mungkin layak pelepasan, kemudian resit mana yang masih perlu dicari.">
    Guide only, not tax advice. Four steps: what you already filed, how close you are to the travel-claim cap, which spending might qualify for relief, then which receipts you still need to find.
  </div>

  <section id="tax-relief-section" style="margin-top:24px">
    <h2 id="tax-filed-title" style="margin-top:0" data-i18n data-en="What you filed with LHDN (Form BE / EC)" data-ms="Apa yang awak file dengan LHDN (Borang BE / EC)">What you filed with LHDN (Form BE / EC)</h2>
    <div class="note" id="tax-filed-note"></div>
    <div class="kpi-row" id="tax-filed-kpis" style="margin-top:12px"></div>
    <div class="table-wrap" id="tax-filed-wrap" style="margin-top:12px; display:none">
      <table><thead><tr>
        <th data-i18n data-en="Relief claimed" data-ms="Pelepasan dituntut">Relief claimed</th>
        <th data-i18n data-en="Claimed" data-ms="Dituntut">Claimed</th>
      </tr></thead>
      <tbody id="tax-filed-body"></tbody></table>
    </div>
    <h2 id="zakat-title" style="margin-top:32px" data-i18n data-en="Zakat: paid vs claimed" data-ms="Zakat: dibayar vs dituntut">Zakat: paid vs claimed</h2>
    <div class="note" data-i18n
         data-en="Paid = official zakat statements (valid for the LHDN rebate). Claimed = what you put in Form BE. A positive difference means zakat you paid but did not claim. It only changes your tax if tax is still payable after the other rebates."
         data-ms="Dibayar = penyata zakat rasmi (sah untuk rebat LHDN). Dituntut = apa yang awak isi dalam Borang BE. Beza positif bermaksud zakat yang dibayar tapi tak dituntut. Ia hanya ubah cukai kalau masih ada cukai kena dibayar selepas rebat lain.">
      Paid = official zakat statements (valid for the LHDN rebate). Claimed = what you put in Form BE. A positive difference means zakat you paid but did not claim. It only changes your tax if tax is still payable after the other rebates.
    </div>
    <div class="table-wrap" style="margin-top:12px">
      <table><thead><tr>
        <th data-i18n data-en="Year" data-ms="Tahun">Year</th>
        <th data-i18n data-en="Via salary" data-ms="Melalui gaji">Via salary</th>
        <th data-i18n data-en="Other channels" data-ms="Saluran lain">Other channels</th>
        <th data-i18n data-en="Total paid" data-ms="Jumlah dibayar">Total paid</th>
        <th data-i18n data-en="Claimed in BE" data-ms="Dituntut dalam BE">Claimed in BE</th>
        <th data-i18n data-en="Difference" data-ms="Beza">Difference</th>
      </tr></thead>
      <tbody id="zakat-body"></tbody></table>
    </div>

    <h2 id="income-tax-title" style="margin-top:32px" data-i18n data-en="Income: taxable or exempt?" data-ms="Pendapatan: kena cukai atau dikecualikan?">Income: taxable or exempt?</h2>
    <div class="note" data-i18n
         data-en="Guide only, not tax advice. Based on LHDN public rulings and exemption pages (checked 3 Dec 2026). Amounts are what hit your bank this year; the salary is NET. Refunds and withdrawals of your own money are not income and are excluded."
         data-ms="Panduan sahaja, bukan nasihat cukai. Berdasarkan ketetapan awam dan laman pengecualian LHDN (disemak 3 Dis 2026). Amaun ialah yang masuk bank tahun ni; gaji ialah BERSIH. Refund dan pengeluaran duit sendiri bukan pendapatan dan dikecualikan.">
      Guide only, not tax advice. Based on LHDN public rulings and exemption pages (checked 3 Dec 2026). Amounts are what hit your bank this year; the salary is NET. Refunds and withdrawals of your own money are not income and are excluded.
    </div>
    <div class="table-wrap" style="margin-top:12px">
      <table><thead><tr>
        <th data-i18n data-en="Income type" data-ms="Jenis pendapatan">Income type</th>
        <th data-i18n data-en="Received" data-ms="Diterima">Received</th>
        <th data-i18n data-en="Tax status" data-ms="Status cukai">Tax status</th>
        <th data-i18n data-en="Why / what to check" data-ms="Sebab / perlu semak">Why / what to check</th>
      </tr></thead>
      <tbody id="income-tax-body"></tbody></table>
    </div>

    <h2 id="claim-cap-title" style="margin-top:32px" data-i18n data-en="Travel claim exemption meter (LHDN PR 5/2019)" data-ms="Meter pengecualian claim perjalanan (LHDN PR 5/2019)">Travel claim exemption meter (LHDN PR 5/2019)</h2>
    <div class="note" id="claim-cap-note"></div>
    <div id="claim-cap-bar" style="height:12px; background:var(--border); border-radius:6px; overflow:hidden; margin-top:8px; max-width:560px" role="img" aria-label="Claim vs RM6,000 cap"><div id="claim-cap-fill" style="height:100%; width:0"></div></div>
    <div class="note" id="claim-cap-warn" style="margin-top:8px; font-weight:600"></div>
    <div class="note" style="margin-top:4px" data-i18n data-en="Counts mileage/petrol/toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only, not tax advice." data-ms="Kira mileage/petrol/tol sahaja. Elaun makan (ikut kadar bertulis majikan) dan parkir dikecualikan berasingan, jadi tak dikira. Panduan sahaja, bukan nasihat cukai.">Counts mileage/petrol/toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only, not tax advice.</div>

    <h2 style="margin-top:32px" data-i18n data-en="Tax Relief Hints (LHDN YA 2025)" data-ms="Petunjuk Pelepasan Cukai (LHDN YA 2025)">Tax Relief Hints (LHDN YA 2025)</h2>
    <div class="note" data-i18n
         data-en="Guide only, not tax advice. 'Spent' is the WHOLE category total this year, not the qualifying amount - only some items qualify, and receipts are needed. Caps are for YA 2025; YA 2026 is not yet verified. Figures are not added up."
         data-ms="Panduan sahaja, bukan nasihat cukai. 'Dibelanjakan' ialah jumlah PENUH kategori tahun ni, bukan amaun yang layak - hanya sebahagian item layak, dan resit diperlukan. Had ikut YA 2025; YA 2026 belum disahkan. Angka tak dijumlahkan.">
      Guide only, not tax advice. 'Spent' is the WHOLE category total this year, not the qualifying amount - only some items qualify, and receipts are needed. Caps are for YA 2025; YA 2026 is not yet verified. Figures are not added up.
    </div>
    <div class="table-wrap" style="margin-top:12px">
      <table><thead><tr>
        <th data-i18n data-en="Category" data-ms="Kategori">Category</th>
        <th data-i18n data-en="Spent this year" data-ms="Dibelanjakan tahun ni">Spent this year</th>
        <th data-i18n data-en="Possible relief" data-ms="Pelepasan berkaitan">Possible relief</th>
        <th data-i18n data-en="Cap (YA 2025)" data-ms="Had (YA 2025)">Cap (YA 2025)</th>
      </tr></thead>
      <tbody id="tax-relief-body"></tbody></table>
    </div>

  </section>

  <section id="receipt-section" style="margin-top:32px">
    <h2 data-i18n data-en="Receipt checklist" data-ms="Senarai semak resit">Receipt checklist</h2>
    <div class="note" data-i18n
         data-en="Candidates only: expenses in categories that may qualify for LHDN relief. Not every row qualifies, so check the &quot;Possible relief&quot; column and the cap. Tick the ones where you kept the receipt. Ticks are saved in a file on your own computer (shared across your devices through your private dashboard link), never sent to any third party. Rows that came from a receipt are ticked automatically."
         data-ms="Calon sahaja: belanja dalam kategori yang mungkin layak pelepasan LHDN. Tak semua baris layak, jadi semak lajur &quot;Pelepasan berkaitan&quot; dan had. Tandakan yang awak simpan resit. Tanda disimpan dalam fail di komputer awak sendiri (dikongsi merentas peranti melalui pautan dashboard peribadi), tiada dihantar kepada pihak ketiga. Baris yang datang dari resit ditanda automatik.">
      Candidates only: expenses in categories that may qualify for LHDN relief. Not every row qualifies, so check the &quot;Possible relief&quot; column and the cap. Tick the ones where you kept the receipt. Ticks are saved in a file on your own computer (shared across your devices through your private dashboard link), never sent to any third party. Rows that came from a receipt are ticked automatically.
    </div>
    <div class="note" data-i18n
         data-en="House rent is hidden here because it is not a tax relief. Zakat and donations stay: claiming them needs an official receipt."
         data-ms="Sewa rumah disembunyikan di sini kerana bukan pelepasan cukai. Zakat dan derma kekal: tuntutan mereka perlukan resit rasmi.">
      House rent is hidden here because it is not a tax relief. Zakat and donations stay: claiming them needs an official receipt.
    </div>
    <div class="chip-row" style="margin-top:12px">
      <button type="button" class="chip active" id="rc-missing">-</button>
      <button type="button" class="chip" id="rc-all">-</button>
      <select id="rc-relief" class="inline-select" aria-label="Relief type" data-i18n data-i18n-target="ariaLabel" data-en="Relief type" data-ms="Jenis pelepasan"></select>
    </div>
    <div class="note" id="rc-sync" role="status"></div>
    <div class="note" id="rc-summary"></div>
    <div class="table-wrap" style="margin-top:8px; max-height:420px; overflow:auto">
      <table id="rc-table" data-table="rc"><thead><tr>
        <th data-sort-key="receipt"><span data-i18n data-en="Receipt" data-ms="Resit">Receipt</span><span class="sort-arrow"></span></th>
        <th data-sort-key="date"><span data-i18n data-en="Date" data-ms="Tarikh">Date</span><span class="sort-arrow"></span></th>
        <th data-sort-key="description"><span data-i18n data-en="Description" data-ms="Keterangan">Description</span><span class="sort-arrow"></span></th>
        <th data-sort-key="category"><span data-i18n data-en="Category" data-ms="Kategori">Category</span><span class="sort-arrow"></span></th>
        <th data-sort-key="relief"><span data-i18n data-en="Possible relief" data-ms="Pelepasan berkaitan">Possible relief</span><span class="sort-arrow"></span></th>
        <th data-sort-key="amount"><span data-i18n data-en="Amount" data-ms="Amaun">Amount</span><span class="sort-arrow"></span></th>
      </tr></thead>
      <tbody id="rc-body"></tbody></table>
    </div>
  </section>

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

  <div class="narrative" id="narrative"></div>
  {_KPI_ROW_HTML}

  <h2 style="margin-top:32px" data-i18n data-en="Category Breakdown" data-ms="Pecahan Kategori">Category Breakdown</h2>
  <div class="note" data-i18n
       data-en="Ranked totals for the expense and income categories below."
       data-ms="Jumlah tersusun untuk kategori belanja dan pendapatan di bawah.">
    Ranked totals for the expense and income categories below.
  </div>
  <div id="expense-cat-chart" style="margin-top:12px"></div>
  <div id="income-cat-chart" style="margin-top:20px"></div>

  <section>
    <h2><span data-i18n data-en="Expenses by Category" data-ms="Duit Keluar ikut Kategori">Expenses by Category</span><span id="cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="Sorted by amount, with the change from last month. Click a category to filter the charts and table below."
         data-ms="Disusun ikut amaun, dengan naik/turun drpd bulan lepas. Klik kategori untuk tapis graf dan jadual bawah.">
      Sorted by amount, with the change from last month. Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="category-cards" style="margin-top:16px"></div>
  </section>

  <section style="margin-top:32px">
    <h2><span data-i18n data-en="Income by Category" data-ms="Duit Masuk ikut Kategori">Income by Category</span><span id="income-cat-section-period"></span></h2>
    <div class="note" data-i18n
         data-en="This month's income sources, with the change from last month. Click a category to filter the charts and table below."
         data-ms="Sumber pendapatan bulan ni, dengan naik/turun drpd bulan lepas. Klik kategori untuk tapis graf dan jadual bawah.">
      This month's income sources, with the change from last month. Click a category to filter the charts and table below.
    </div>
    <div class="cat-card-grid" id="income-category-cards" style="margin-top:16px"></div>
  </section>

  <h2 style="margin-top:32px" data-i18n data-en="Daily Trend" data-ms="Trend Harian">Daily Trend</h2>
  <div class="note" data-i18n
       data-en="All Categories: income vs expenses by day, this month. Select a category (or click a card above) to see its own trend over the month."
       data-ms="Semua Kategori: masuk vs belanja tiap hari, bulan ni. Pilih kategori (atau klik kad di atas) untuk tengok corak naik/turun dia sendiri sepanjang bulan.">
    All Categories: income vs expenses by day, this month. Select a category (or click a card above) to see its own trend over the month.
  </div>
  <select id="trend-select-daily" class="inline-select" style="margin-top:10px"></select>
  <div id="trend-bars-wrap-daily" style="margin-top:12px">
    <div class="legend">
      <span class="key"><span class="swatch" style="background:var(--series-1)"></span><span data-i18n data-en="Income" data-ms="Masuk">Income</span></span>
      <span class="key"><span class="swatch" style="background:var(--series-2)"></span><span data-i18n data-en="Expense" data-ms="Belanja">Expense</span></span>
    </div>
    <div class="month-chart" id="day-chart" style="margin-top:12px"></div>
  </div>
  <div id="trend-line-wrap-daily" style="margin-top:12px; display:none">
    <div class="note" id="cat-trend-stat-daily"></div>
    <div class="trend-chart-wrap"><svg id="cat-trend-chart-daily" viewBox="0 0 1000 200" preserveAspectRatio="none"></svg></div>
  </div>

  {_txn_table_html("This Month's Transactions", "Transaksi Bulan Ni")}
  {_LAIN_LAIN_HTML}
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


def _acct_suffix_from_bank_source(bank_source):
    m = re.search(r"\.\.\.(\w+)\)", bank_source)
    return m.group(1) if m else "0000"


def _slugify(text, max_len=24):
    slug = re.sub(r"[^a-z0-9]+", "", text.lower())
    return slug[:max_len] or "fund"


def _fallback_date_from_filename(path):
    """Statement tanpa transaksi (0 baris) tak ada row untuk ambil tarikh -
    cuba cungkil YYYYMMDD dari nama fail ASAL (bank biasanya letak kat
    hujung nama fail), fallback tarikh proses hari ni kalau tak jumpa."""
    m = re.search(r"(\d{8})(?=\.\w+$)", path.name)
    if m:
        return m.group(1)
    from datetime import date
    return date.today().strftime("%Y%m%d")


def _fallback_suffix_from_filename(path):
    m = re.search(r"[- ](\d{6,})[_.]", path.name)
    return m.group(1)[-4:] if m else "0000"


def standard_parsed_name(fmt, path, rows=None, snapshot=None):
    """Nama piawai bila fail dipindah ke statements/parsed/, supaya senang
    scan apa yang dah ada + fail baru automatik ikut format sama:
    <YYYYMMDD>_<institusi>_<jenis-akaun>[-<suffix>].<ext>
    YYYYMMDD = tarikh terkini dalam statement (bukan tarikh proses)."""
    if rows:
        ref_date = max(r["date"] for r in rows).replace("-", "")
    elif snapshot:
        dd, mm, yyyy = snapshot["as_at"].split("/")
        ref_date = f"{yyyy}{mm}{dd}"
    else:
        ref_date = _fallback_date_from_filename(path)

    if fmt == "cimb_clicks":
        return f"{ref_date}_cimb_current.csv"
    if fmt == "setel_statement":
        return f"{ref_date}_setel_statement.csv"
    if fmt == "mybsn_credit_card" or fmt == "bsn_alaiman_statement":
        suf = _acct_suffix_from_bank_source(rows[0]["bank_source"]) if rows else _fallback_suffix_from_filename(path)
        return f"{ref_date}_bsn_creditcard-{suf}.pdf"
    if fmt in ("maybank_current_account", "term_loan"):
        # Selalu cungkil terus dari KANDUNGAN pdf (bukan filename atau rows)
        # - robust walaupun 0 transaksi, dan tak pecah kalau fail dah
        # di-rename sebelum ni (idempotent).
        with pdfplumber.open(path) as pdf:
            text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        acct_number = extract_maybank_account_number(text)
        suf = acct_number[-4:] if acct_number else "0000"
        if not rows:
            ref_date = extract_statement_date_yyyymmdd(text) or ref_date
        if fmt == "term_loan":
            return f"{ref_date}_maybank_asbf-{suf}.pdf"
        acct_type = MAYBANK_ACCOUNT_TYPES.get(acct_number, "Current Account")
        acct = "savings" if "Savings" in acct_type else "current"
        return f"{ref_date}_maybank_{acct}-{suf}.pdf"
    if fmt == "cimb_savings_statement":
        stmt_date, suf = _cimb_statement_meta(path)
        return f"{stmt_date or ref_date}_cimb_savings-{suf}.pdf"
    if fmt == "bank_advice":
        suf = _acct_suffix_from_bank_source(rows[0]["bank_source"]) if rows else _fallback_suffix_from_filename(path)
        return f"{ref_date}_maybank_advice-{suf}.pdf"
    if fmt == "tng_wallet":
        return f"{ref_date}_tng_ewallet.pdf"
    if fmt == "asnb_fund_detail":
        fund_slug = _slugify(rows[0]["bank_source"].replace("ASNB ", "")) if rows else "fund"
        return f"{ref_date}_asnb_detail-{fund_slug}.pdf"
    if fmt == "asnb_annual_summary":
        fund_slug = _slugify(snapshot["fund_name"]) if snapshot else "fund"
        return f"{ref_date}_asnb_annual-{fund_slug}.pdf"
    if fmt == "asnb_holdings":
        return f"{ref_date}_asnb_holdings.pdf"
    if fmt == "kwsp_holdings":
        return f"{ref_date}_kwsp_statement.pdf"
    return path.name


def move_to_parsed(path, new_name):
    """Pindah ke parsed/ dengan nama piawai - elak overwrite kalau nama
    sama dah wujud (contoh dua statement period sama secara kebetulan)."""
    target = PARSED_DIR / new_name
    if target.exists() and target != (PARSED_DIR / path.name):
        stem, ext = new_name.rsplit(".", 1)
        n = 2
        while (PARSED_DIR / f"{stem}-{n}.{ext}").exists():
            n += 1
        target = PARSED_DIR / f"{stem}-{n}.{ext}"
    path.rename(target)
    return target.name


def save_net_worth_snapshot(key, data):
    snapshot = {}
    if NET_WORTH_PATH.exists():
        with open(NET_WORTH_PATH, encoding="utf-8") as f:
            snapshot = json.load(f)
    snapshot[key] = data
    with open(NET_WORTH_PATH, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)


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
# Unit ASB yang dicagar untuk pembiayaan ASBF (anggaran sendiri; 0 = tiada).
# BELUM disahkan dgn Maybank/ASNB - tukar nilai ni kalau berbeza.
ASBF_PLEDGED_UNITS_RM = 0.0   # anggaran unit ASB yg dicagar utk pembiayaan ASBF (set ikut keadaan sendiri)
RUNWAY_ESSENTIAL_CATS = {
    "Sewa/Perumahan", "Pinjaman & Ansuran", "Kos Faedah/Profit Pinjaman", "Insurans Motor", "Insurans Lain",
    "Insurans Hayat/Takaful", "Insurans Perubatan/Pendidikan", "Bil Elektrik", "Bil Air", "Bil & Utiliti Lain",
    "Barangan Runcit", "Makanan & Minuman", "Minyak/Petrol", "Tol", "Pengangkutan Lain", "Kesihatan",
}


def _runway_html(rows, assets, liabilities, net_worth_data):
    """Seksyen Runway untuk page Profile. Semua angka dikira auto drpd ledger + snapshot.
    Belanja = purata 2 bulan penuh terakhir (sebelum bulan baris terkini) + ansuran ASBF (pindahan
    akaun sendiri dlm ledger, tapi duit sebenar keluar). Panduan sahaja, bukan nasihat kewangan."""
    if not rows:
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
                   and not any(w in a["name"] for w in ("SSPN", "Kereta", "ASNB Ria"))]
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
        return f"{pool / spend:,.1f}" if spend > 0 else "-"
    scen = [
        ("Cash only (after credit card & SPayLater)", "Tunai sahaja (selepas kad kredit & SPayLater)", net_cash, 0.0),
        ("+ free ASNB + EPF Account 3", "+ ASNB bebas + KWSP Akaun 3", net_cash + asnb_free + kwsp3, 0.0),
        ("Settle ASBF, redeem all ASNB, + EPF Account 3", "Selesai ASBF, tebus semua ASNB, + KWSP Akaun 3",
         net_cash + max(asnb_total - asbf_bal, 0.0) + kwsp3, asbf_inst),
    ]
    trs = ""
    for en, ms, pool, drop in scen:
        trs += (f"<tr><td><span data-i18n data-en=\"{esc(en)}\" data-ms=\"{esc(ms)}\">{esc(en)}</span></td>"
                f"<td class='amt'>RM&nbsp;{pool:,.0f}</td>"
                f"<td class='amt'>{mo(pool, ess - drop)}</td><td class='amt'>{mo(pool, act - drop)}</td></tr>")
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
  <div class="table-wrap" style="margin-top:12px">
    <table><thead><tr>
      <th data-i18n data-en="Scenario" data-ms="Senario">Scenario</th>
      <th data-i18n data-en="Money available" data-ms="Duit tersedia">Money available</th>
      <th data-i18n data-en="Months (essentials)" data-ms="Bulan (asas)">Months (essentials)</th>
      <th data-i18n data-en="Months (actual)" data-ms="Bulan (sebenar)">Months (actual)</th>
    </tr></thead><tbody>{trs}</tbody></table>
  </div>
  <div class="note" data-i18n data-en="{esc(note_en)}" data-ms="{esc(note_ms)}">{esc(note_en)}</div>
"""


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

    asset_bar_items = [(*_label_pair(a["name"]), a["value"], a["as_at"]) for a in assets]
    liability_bar_items = [(*_label_pair(l["name"]), l["value"], l["as_at"]) for l in liabilities]

    fund_detail_html = ""
    for a in assets:
        if "detail" in a:
            rows_html = "".join(
                f"<div class='fund-row'><span>{esc(smart_title(f['fund']))}</span><span>RM {f['value_rm']:,.2f}</span></div>"
                for f in sorted(a["detail"], key=lambda d: d["value_rm"], reverse=True)
            )
            name_en, name_ms = _label_pair(a["name"])
            fund_detail_html += (
                f'<h2><span data-i18n data-en="Details:" data-ms="Butiran">Details:</span> '
                f'<span data-i18n data-en="{esc(name_en)}" data-ms="{esc(name_ms)}">{esc(name_en)}</span></h2>'
                f"<div class='acct'>{rows_html}</div>"
            )

    runway_html = _runway_html(rows, assets, liabilities, net_worth_data)

    narrative_bits_en, narrative_bits_ms = [], []
    if total_assets and total_liabilities:
        ratio = total_assets / total_liabilities
        narrative_bits_en.append(f"Your assets are <b>{ratio:,.1f}x</b> larger than your liabilities.")
        narrative_bits_ms.append(f"Aset anda <b>{ratio:,.1f}x</b> ganda lebih besar drpd hutang.")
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

    body_html = f"""
  {narrative_html}
  <div class="kpi-row">
    <div class="kpi pos"><div class="label" data-i18n data-en="Total Assets" data-ms="Jumlah Aset">Total Assets</div><div class="value">RM&nbsp;{total_assets:,.2f}</div></div>
    <div class="kpi neg"><div class="label" data-i18n data-en="Total Liabilities" data-ms="Jumlah Hutang">Total Liabilities</div><div class="value">RM&nbsp;{total_liabilities:,.2f}</div></div>
    <div class="kpi good"><div class="label" data-i18n data-en="Net Worth" data-ms="Net Worth">Net Worth</div><div class="value">RM&nbsp;{net_worth:,.2f}</div></div>
  </div>

  <h2 data-i18n data-en="Assets" data-ms="Aset">Assets</h2>
  {ranked_bars(asset_bar_items)}

  <h2 data-i18n data-en="Liabilities" data-ms="Hutang">Liabilities</h2>
  {ranked_bars(liability_bar_items, negative=True) if liability_bar_items else
    '<div class=\'note\' data-i18n data-en="No liabilities recorded." data-ms="Tiada hutang direkod.">No liabilities recorded.</div>'}

  {runway_html}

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


UPLOAD_BODY = """
  <div class="card" style="padding:20px">
    <div id="up-zone" style="border:2px dashed var(--gridline);border-radius:12px;padding:32px;text-align:center">
      <p style="margin:0 0 12px" data-i18n data-en="Drag files here, or choose files from this device." data-ms="Seret fail ke sini, atau pilih fail dari peranti ni.">Drag files here, or choose files from this device.</p>
      <input id="up-file" type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.csv,.xlsx,.heic,.webp" style="position:absolute;left:-9999px">
      <label for="up-file" class="filter-btn" style="display:inline-block;padding:10px 18px;border:1px solid var(--gridline);border-radius:8px;cursor:pointer;font-weight:600" data-i18n data-en="Choose files" data-ms="Pilih fail">Choose files</label>
    </div>
    <ul id="up-list" aria-live="polite" style="list-style:none;padding:0;margin:16px 0 0"></ul>
  </div>
  <div class="note" data-i18n data-en="Files go straight into statements/raw on your PC (nothing is sent to any third party). They are NOT processed automatically: after uploading, tell Claude 'check raw' and it will read, rename and add them to the ledger. Allowed: PDF, JPG, PNG, CSV, XLSX, HEIC, WEBP, up to 25 MB each. Uploaded files cannot be read back through this page."
       data-ms="Fail masuk terus ke statements/raw dalam PC kau (tiada dihantar ke pihak ketiga). Fail TAK diproses automatik: lepas upload, bagitahu Claude 'cek raw' dan dia akan baca, namakan semula dan masukkan ke ledger. Dibenarkan: PDF, JPG, PNG, CSV, XLSX, HEIC, WEBP, maks 25 MB setiap satu. Fail yang dimuat naik tak boleh dibaca balik melalui page ni.">Files go straight into statements/raw on your PC (nothing is sent to any third party). They are NOT processed automatically: after uploading, tell Claude 'check raw' and it will read, rename and add them to the ledger. Allowed: PDF, JPG, PNG, CSV, XLSX, HEIC, WEBP, up to 25 MB each. Uploaded files cannot be read back through this page.</div>
<script>
(function () {
  var MAX = 25 * 1024 * 1024, OK = ['pdf', 'jpg', 'jpeg', 'png', 'csv', 'xlsx', 'heic', 'webp'];
  var items = [], list = document.getElementById('up-list'), zone = document.getElementById('up-zone'), input = document.getElementById('up-file');
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function stamp() { var d = new Date(); return d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + '-' + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds()); }
  function render() {
    list.innerHTML = '';
    items.forEach(function (it) {
      var li = document.createElement('li');
      li.style.cssText = 'padding:8px 0;border-top:1px solid var(--gridline);display:flex;gap:12px;justify-content:space-between';
      var a = document.createElement('span'); a.textContent = it.name;
      var b = document.createElement('strong'); b.textContent = window.ftT(it.key);
      b.style.color = it.key === 'upDone' ? 'var(--good)' : (it.key === 'upSending' ? 'inherit' : 'var(--series-neg)');
      li.appendChild(a); li.appendChild(b); list.appendChild(li);
    });
  }
  window.ftOnLangChange = render;
  function send(file) {
    var dot = file.name.lastIndexOf('.'), ext = dot >= 0 ? file.name.slice(dot + 1).toLowerCase() : '';
    var base = (dot >= 0 ? file.name.slice(0, dot) : file.name).replace(/[^A-Za-z0-9._-]+/g, '_').slice(0, 80) || 'file';
    var it = { name: file.name, key: 'upSending' }; items.push(it); render();
    if (OK.indexOf(ext) < 0) { it.key = 'upBadType'; render(); return; }
    if (file.size > MAX) { it.key = 'upTooBig'; render(); return; }
    if (location.protocol === 'file:') { it.key = 'upNoServer'; render(); return; }
    var url = 'api/upload/up-' + stamp() + '_' + base + '.' + ext;
    fetch(url, { method: 'PUT', headers: { 'X-FT': '1', 'Content-Type': 'application/octet-stream' }, body: file })
      .then(function (r) { it.key = r.ok ? 'upDone' : 'upFail'; render(); })
      .catch(function () { it.key = 'upFail'; render(); });
  }
  function handle(files) { Array.prototype.forEach.call(files, send); }
  input.addEventListener('change', function () { handle(input.files); input.value = ''; });
  ['dragenter', 'dragover'].forEach(function (e) { zone.addEventListener(e, function (ev) { ev.preventDefault(); zone.style.background = 'var(--gridline)'; }); });
  ['dragleave', 'drop'].forEach(function (e) { zone.addEventListener(e, function (ev) { ev.preventDefault(); zone.style.background = ''; }); });
  zone.addEventListener('drop', function (ev) { handle(ev.dataTransfer.files); });
})();
</script>
"""


def generate_upload():
    html_out = app_shell(
        "upload", ("Upload documents", "Muat naik dokumen"),
        ("Send statements, receipts and tax documents to the raw folder from any device.",
         "Hantar penyata, resit dan dokumen cukai ke folder raw dari mana-mana peranti."),
        UPLOAD_BODY,
    )
    UPLOAD_PATH.parent.mkdir(exist_ok=True)
    tmp = UPLOAD_PATH.with_suffix(".tmp")
    data = html_out.encode("utf-8")
    tmp.write_bytes(data)
    os.replace(tmp, UPLOAD_PATH)


def main():
    try:   # sandaran data gitignored SEBELUM ubah apa-apa (gagal sandar tak patut henti proses)
        from backup_data import backup_data
        _d, _n = backup_data()
        print(f"Sandaran data: {_n} fail -> {_d.name}")
    except Exception as e:
        print(f"AMARAN: sandaran data gagal ({e}) - teruskan tanpa sandaran.")
    self_names, categories = load_categories()
    master = load_master()

    all_files = sorted(RAW_DIR.glob("*.csv")) + sorted(RAW_DIR.glob("*.pdf"))
    if not all_files:
        print("Tiada fail baru dalam statements/raw/.")
    processed_count = 0
    new_rows_count = 0
    for path in all_files:
        if path.suffix.lower() == ".csv":
            with open(path, encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                header = next(reader)
            fmt = detect_format(header)
            if fmt == "cimb_clicks":
                rows = parse_cimb_clicks(path, self_names, categories)
            elif fmt == "setel_statement":
                added_rows, dup_count, all_dates = parse_setel_statement(path, self_names, categories, master)
                for r in added_rows:
                    master[r["txn_id"]] = r
                rows_for_name = added_rows or [{"date": d} for d in all_dates]
                new_name = standard_parsed_name(fmt, path, rows=rows_for_name)
                for r in added_rows:
                    r["source_file"] = new_name
                final_name = move_to_parsed(path, new_name)
                print(
                    f"{path.name}: {len(added_rows)} transaksi baru ditambah, "
                    f"{dup_count} dah ada dlm statement lain (dedup tarikh+amaun) - skip. "
                    f"Disimpan sebagai {final_name}"
                )
                new_rows_count += len(added_rows)
                processed_count += 1
                continue
            else:
                print(f"SKIP {path.name}: format CSV tak dikenali ({header}). Perlu tambah parser baru.")
                continue
        else:  # .pdf
            fmt = detect_pdf_format(path)
            if fmt == "mybsn_credit_card":
                rows = parse_bsn_credit_card(path, self_names, categories)
            elif fmt == "bsn_alaiman_statement":
                rows = parse_bsn_alaiman_statement(path, self_names, categories)
            elif fmt == "maybank_current_account":
                rows = parse_maybank_statement(path, self_names, categories)
            elif fmt == "cimb_savings_statement":
                rows = parse_cimb_savings_statement(path, self_names, categories)
            elif fmt == "bank_advice":
                rows = parse_bank_advice(path, self_names, categories)
            elif fmt == "term_loan":
                rows = parse_term_loan(path, self_names, categories)
            elif fmt == "tng_wallet":
                rows = parse_tng_wallet(path, self_names, categories)
            elif fmt == "asnb_fund_detail":
                rows = parse_asnb_fund(path, self_names, categories)
            elif fmt == "asnb_annual_summary":
                # Redundant - ringkasan event yang sama dah ada dalam
                # DTLstat (asnb_fund_detail). Skip supaya tak double-count,
                # tapi tetap pindah fail ke parsed/ (nama piawai).
                meta = parse_asnb_annual_summary_meta(path)
                new_name = standard_parsed_name(fmt, path, snapshot=meta)
                final_name = move_to_parsed(path, new_name)
                print(f"{path.name}: skip - redundant dengan DTLstat (ringkasan tahunan event sama). Disimpan sebagai {final_name}")
                continue
            elif fmt == "asnb_holdings":
                snapshot = parse_asnb_holdings(path)
                new_name = standard_parsed_name(fmt, path, snapshot=snapshot)
                final_name = move_to_parsed(path, new_name)
                snapshot["source_file"] = final_name
                save_net_worth_snapshot("asnb_holdings", snapshot)
                print(f"{path.name}: snapshot pegangan ASNB disimpan (as at {snapshot['as_at']}, RM{snapshot['total_value_rm']:,.2f}). Disimpan sebagai {final_name}")
                continue
            elif fmt == "kwsp_holdings":
                snapshot = parse_kwsp_holdings(path)
                new_name = standard_parsed_name(fmt, path, snapshot=snapshot)
                final_name = move_to_parsed(path, new_name)
                snapshot["source_file"] = final_name
                save_net_worth_snapshot("kwsp_holdings", snapshot)
                print(f"{path.name}: snapshot KWSP disimpan (as at {snapshot['as_at']}, RM{snapshot['total_value_rm']:,.2f}). Disimpan sebagai {final_name}")
                continue
            elif fmt in ("mytnb_receipt", "water_receipt", "shopee_receipt", "transfer_receipt"):
                parser_fn = {
                    "mytnb_receipt": parse_mytnb_receipt,
                    "water_receipt": parse_water_receipt,
                    "shopee_receipt": parse_shopee_receipt,
                    "transfer_receipt": parse_transfer_receipt,
                }[fmt]
                receipt = parser_fn(path, self_names, categories)
                if not receipt:
                    print(f"SKIP {path.name}: resit dikenali tapi tak dapat extract amaun/tarikh - semak manual.")
                    continue
                dup = find_near_duplicate(master, receipt["date"], receipt["amount"])
                if dup:
                    print(f"{path.name}: RM{receipt['amount']:.2f} ({receipt['date']}) dah ada dalam data ({dup['bank_source']}) - resit redundant, skip tambah baris.")
                    path.rename(PARSED_DIR / f"REDUNDANT_{path.name}")
                    continue
                txn_id = make_txn_id(receipt["date"], receipt["bank_source"], receipt["description"], 0.0, receipt["amount"])
                row = {
                    "txn_id": txn_id, "date": receipt["date"], "bank_source": receipt["bank_source"],
                    "source_file": path.name, "description_raw": receipt["description"],
                    "description_clean": receipt["description"], "category": receipt["category"],
                    "money_in": 0.0, "money_out": receipt["amount"],
                    "amount_signed": -receipt["amount"], "balance": "", "is_self_transfer": False,
                }
                new_name = f"{receipt['date'].replace('-', '')}_{fmt.replace('_receipt','')}-receipt.pdf"
                for r in [row]:
                    r["source_file"] = new_name
                master[txn_id] = row
                final_name = move_to_parsed(path, new_name)
                print(f"{path.name}: GAP ditemui - RM{receipt['amount']:.2f} ({receipt['date']}) tiada dalam statement sedia ada, ditambah. Disimpan sebagai {final_name}")
                new_rows_count += 1
                processed_count += 1
                continue
            elif fmt == "race_receipt":
                receipt = parse_race_receipt(path, self_names, categories)
                if not receipt:
                    final_name = move_to_parsed(path, f"INFO_{path.name}")
                    print(f"{path.name}: skip - tiada amaun/bukti bayaran (slip pendaftaran/percuma). Disimpan sebagai {final_name} (rujukan je).")
                    continue
                dup = find_near_duplicate(master, receipt["date"], receipt["amount"])
                if dup:
                    print(f"{path.name}: RM{receipt['amount']:.2f} ({receipt['date']}) dah ada dalam data ({dup['bank_source']}) - resit redundant, skip tambah baris.")
                    # Semak silang: fungsi resit ialah IDENTIFY transaksi bank (description_raw bank kekal asal).
                    # (a) baris bank masih "Lain-lain" -> kategori + nama dari resit.
                    # (b) baris bank dah Sukan & Larian tapi description_clean masih teks mentah bank
                    #     (belum dinamakan) -> namakan acara dari resit.
                    label = receipt.get("label") or _race_label(path)
                    unlabelled = dup["description_clean"] == dup["description_raw"]
                    if dup["category"] == "Lain-lain":
                        dup["category"] = receipt["category"]
                        dup["description_clean"] = label
                        processed_count += 1  # paksa save_master() - baris sedia ada berubah
                        print(f"  -> baris bank {dup['date']} RM{receipt['amount']:.2f} dikenal pasti drpd resit: Lain-lain -> {receipt['category']} ({label}).")
                    elif dup["category"] == receipt["category"] and unlabelled:
                        dup["description_clean"] = label
                        processed_count += 1
                    path.rename(PARSED_DIR / f"REDUNDANT_{path.name}")
                    continue
                txn_id = make_txn_id(receipt["date"], receipt["bank_source"], receipt["description"], 0.0, receipt["amount"])
                new_name = f"{receipt['date'].replace('-', '')}_larian-{_slugify(_race_label(path))}.pdf"
                master[txn_id] = {
                    "txn_id": txn_id, "date": receipt["date"], "bank_source": receipt["bank_source"],
                    "source_file": new_name, "description_raw": receipt["description"],
                    "description_clean": receipt["description"], "category": receipt["category"],
                    "money_in": 0.0, "money_out": receipt["amount"],
                    "amount_signed": -receipt["amount"], "balance": "", "is_self_transfer": False,
                }
                final_name = move_to_parsed(path, new_name)
                print(f"{path.name}: RM{receipt['amount']:.2f} ({receipt['date']}) tiada dalam statement, ditambah sebagai Sukan & Larian. Disimpan sebagai {final_name}")
                new_rows_count += 1
                processed_count += 1
                continue
            elif fmt == "info_jmb_receipt":
                with pdfplumber.open(path) as pdf:
                    jmb_text = pdf.pages[0].extract_text() or ""
                m = re.search(r"PAID BY\s*:?\s*([A-Z][A-Z .]+)", jmb_text.upper())
                payer = m.group(1).strip() if m else ""
                payer_squashed = payer.replace(" ", "")
                is_self_payer = any(n in payer or n.replace(" ", "") in payer_squashed for n in self_names)
                if is_self_payer or not payer:
                    print(f"SKIP {path.name}: resit JMB tapi 'Paid By' ({payer or 'tak jumpa'}) ialah user sendiri/tak pasti - semak manual, bukan auto-skip.")
                    continue
                final_name = move_to_parsed(path, f"INFO_{path.name}")
                print(
                    f"{path.name}: skip - resit rasmi JMB (bil air unit disewa), dibayar terus oleh "
                    f"{payer.title()} (tuan rumah), bukan oleh user - bukan transaksi user. "
                    f"Disimpan sebagai {final_name} (rujukan je)."
                )
                continue
            elif fmt in ("info_unpaid_bill", "info_quotation", "info_service_contract", "info_certificate"):
                reason = {
                    "info_certificate": "sijil penyertaan/tamat - tiada amaun, bukan transaksi",
                    "info_unpaid_bill": "bil/invois BELUM dibayar (bukan resit bayaran) - tak boleh dikira transaksi tanpa bukti dah bayar",
                    "info_quotation": "kuota/sebut harga - bukan transaksi sebenar",
                    "info_service_contract": "borang pesanan/invois kontrak perkhidmatan - bukti bayaran sebenar ada dalam resit transfer berasingan",
                }[fmt]
                final_name = move_to_parsed(path, f"INFO_{path.name}")
                print(f"{path.name}: skip - {reason}. Disimpan sebagai {final_name} (rujukan je).")
                continue
            elif fmt == "payslip":
                slip = parse_payslip(path, self_names, categories)
                if not slip:
                    print(f"SKIP {path.name}: payslip dikenali tapi tak dapat extract tarikh/net income - semak manual.")
                    continue
                dup = find_near_duplicate(master, slip["date"], slip["amount"], field="money_in")
                if dup:
                    final_name = move_to_parsed(path, f"INFO_{path.name}")
                    print(
                        f"{path.name}: RM{slip['amount']:.2f} ({slip['date']}) dah ada sebagai kredit bank "
                        f"({dup['bank_source']}) - payslip redundant, skip tambah baris. "
                        f"Disimpan sebagai {final_name} (rujukan je)."
                    )
                    continue
                txn_id = make_txn_id(slip["date"], slip["bank_source"], slip["description"], slip["amount"], 0.0)
                row = {
                    "txn_id": txn_id, "date": slip["date"], "bank_source": slip["bank_source"],
                    "source_file": path.name, "description_raw": slip["description"],
                    "description_clean": slip["description"], "category": slip["category"],
                    "money_in": slip["amount"], "money_out": 0.0,
                    "amount_signed": slip["amount"], "balance": "", "is_self_transfer": False,
                }
                new_name = f"{slip['date'].replace('-', '')}_payslip.pdf"
                row["source_file"] = new_name
                master[txn_id] = row
                final_name = move_to_parsed(path, new_name)
                print(
                    f"{path.name}: GAP ditemui - RM{slip['amount']:.2f} ({slip['date']}) tiada statement bank "
                    f"utk tempoh ni, gaji ditambah terus dari payslip. Disimpan sebagai {final_name}"
                )
                new_rows_count += 1
                processed_count += 1
                continue
            else:
                print(f"SKIP {path.name}: format PDF tak dikenali. Perlu tambah parser baru.")
                continue

        new_name = standard_parsed_name(fmt, path, rows=rows)
        for r in rows:
            r["source_file"] = new_name

        added = 0
        for r in rows:
            if r["txn_id"] not in master:
                master[r["txn_id"]] = r
                added += 1
                gone = absorb_matching_receipt(master, r)
                if gone:
                    print(f"  -> resit {gone['bank_source']} RM{float(gone['money_out']):.2f} ({gone['date']}) = baris statement {r['date']}; resit dibuang (elak dobel), nama/kategori diwarisi.")
        final_name = move_to_parsed(path, new_name)
        print(f"{path.name}: {len(rows)} baris dibaca, {added} baru ({len(rows) - added} duplicate/skip). Disimpan sebagai {final_name}")
        new_rows_count += added
        processed_count += 1

    if drop_redundant_advice(master):
        processed_count += 1  # paksa save_master()

    if add_payslip_zakat(master):
        processed_count += 1  # paksa save_master() - zakat potongan gaji dr payslip

    if add_zakat_receipts(master):
        processed_count += 1  # paksa save_master() - zakat dr penyata rasmi

    if apply_merchant_labels(master.values()):
        processed_count += 1  # paksa save_master() - label info merchant baru

    if processed_count:
        save_master(master)
        print(f"Master ledger dikemaskini: {MASTER_PATH} ({len(master)} transaksi total, {new_rows_count} baru).")

    if master:
        generate_overview(master)
        print(f"Overview dijana: {DASHBOARD_PATH}")
        generate_yearly(master)
        print(f"Yearly Expenses dijana: {YEARLY_PATH}")
        generate_tax(master)
        print(f"Cukai dijana: {TAX_PATH}")
        generate_monthly(master)
        print(f"Monthly Expenses dijana: {MONTHLY_PATH}")
        generate_profile(master)
        print(f"Profil net worth dijana: {PROFILE_PATH}")
        generate_upload()
        print(f"Upload dijana: {UPLOAD_PATH}")


if __name__ == "__main__":
    main()
