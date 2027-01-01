"""Semua parser statement/resit/payslip + detect_pdf_format (dipecah dari process_statements.py)."""
import csv
import re

import pdfplumber

from reconcile import to_cents as _c
from ft_paths import PROFILE
from ft_core import categorize, clean_amount, clean_description, find_near_duplicate, make_txn_id, parse_date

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

        category, is_self = categorize(desc_clean, self_names, categories)
        dup = find_near_duplicate(master, date, amount, tol_days=3, tol_amt=0.05, desc=desc_clean, category=category)
        if dup:
            dup_count += 1
            continue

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
    CIMB Clicks. Akaun sama (...1234) -> bank_source "CIMB Clicks" supaya satu garis akaun.
    Lajur ikut kedudukan hujung-kanan (x1): pengeluaran <400, deposit <440, cukai <500, baki >=500.
    Keterangan sambung (rujukan/nama/nota) ada pada baris bawah tanpa tarikh.
    Penyata bertindih (tempoh sama muncul dlm >1 fail) -> txn_id sama (ada baki berjalan) -> auto dedupe.
    INTEGRITI: baki pembukaan - keluar + masuk MESTI = baki berjalan setiap baris DAN = baki penutup;
    kalau tak -> ValueError (fail tak diproses)."""
    bank_source = "CIMB Clicks"
    opening = closing = None
    raw_txns, cur = [], None
    started = False   # elak ambil baris mata ganjaran (sebelum OPENING BALANCE) sbg transaksi
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for line in cluster_words_into_lines(page.extract_words()):
                words = sorted(line, key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in words)
                if text.startswith("OPENING BALANCE"):
                    opening = clean_amount(words[-1]["text"]); cur = None; started = True; continue
                if not started:
                    continue
                if text.startswith(("Important Notice", "You can transfer funds", "MM/S")):
                    cur = None; continue   # teks kaki muka surat - jangan terlekat pada deskripsi transaksi terakhir
                if "CLOSING BALANCE" in text:
                    closing = clean_amount(words[-1]["text"]); cur = None; continue
                if "End of Statement" in text:
                    cur = None; continue
                if words[0]["x0"] < 60 and _CIMB_DATE_RE.match(words[0]["text"]):
                    cur = {"date": words[0]["text"], "desc": [], "wd": 0.0, "dep": 0.0, "bal": None}
                    raw_txns.append(cur)
                    first_desc = []
                    has_dr = any(w["text"] == "DR" and w["x0"] > 440 for w in words)
                    for w in words[1:]:
                        if _CIMB_AMT_RE.match(w["text"]) and w["x0"] > 300:
                            v = clean_amount(w["text"])
                            if w["x1"] < 400:
                                cur["wd"] = v
                            elif w["x1"] < 440:
                                cur["dep"] = v
                            elif w["x1"] >= 500:
                                cur["bal"] = v
                            elif has_dr:
                                cur["wd"] = round(cur["wd"] + v, 2)   # lajur cukai GST (era 2018) 'DR' = tambahan debit pada caj
                        elif w["text"] == "DR" and w["x0"] > 440:
                            continue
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
        if tx["bal"] is not None and _c(running) != _c(tx["bal"]):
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
    if _c(running) != _c(closing):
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


_CC_MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_CIMB_CC_TXN_RE = re.compile(r"^(\d{2}) ([A-Z]{3}) (\d{2}) ([A-Z]{3}) (.+?) ([\d,]+\.\d{2})(CR)?$")
_CIMB_CC_BAL_RE = re.compile(r"^(PREVIOUS BALANCE|STATEMENT BALANCE) ([\d,]+\.\d{2})(CR)?$")


def _cimb_cc_meta(path):
    """(tarikh penyata YYYYMMDD, 4 digit akhir kad) dari penyata kad kredit CIMB."""
    with pdfplumber.open(path) as pdf:
        text = pdf.pages[0].extract_text() or ""
    m = re.search(r"(\d{2}) ([A-Z]{3}) (\d{4}) (\d{2}) [A-Z]{3} \d{4}", text)
    c = re.search(r"\d{4}-\d{4}-\d{4}-(\d{4})", text)
    date = f"{m.group(3)}{_CC_MONTHS[m.group(2)]:02d}{m.group(1)}" if m else None
    return date, (c.group(1) if c else "0000")


def parse_cimb_credit_card(path, self_names, categories):
    """Penyata kad kredit CIMB (PDF). Baris: 'DD MON DD MON <keterangan> <amaun>[CR]' (tarikh pos, tarikh transaksi).
    CR = kredit (bayaran/bayar balik). Baki TIDAK ditulis ke ledger (kad dah ditamatkan - elak liabiliti basi).
    INTEGRITI: baki sebelum + belanja - kredit MESTI = baki penyata, kalau tak -> ValueError (fail tak diproses).
    Top-up dompet (TNG/ShopeePay/GrabPay) = pindahan sendiri: belanja dompet direkod lewat resit, penyata TNG & pasangan tuntutan majikan
    (kalau dikira belanja juga -> berganda). Akibat: belanja dompet tanpa resit tak nampak (anggaran rendah)."""
    stmt_date, suffix = _cimb_cc_meta(path)
    bank_source = f"CIMB Credit Card (...{suffix})"
    sy, sm = int(stmt_date[:4]), int(stmt_date[4:6])
    prev_bal = stmt_bal = None
    txns = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for line in (page.extract_text() or "").split("\n"):
                line = line.strip()
                m = _CIMB_CC_BAL_RE.match(line)
                if m:
                    v = clean_amount(m.group(2)) * (-1 if m.group(3) else 1)
                    if m.group(1) == "PREVIOUS BALANCE":
                        prev_bal = v
                    else:
                        stmt_bal = v
                    continue
                m = _CIMB_CC_TXN_RE.match(line)
                if m and m.group(2) in _CC_MONTHS and m.group(4) in _CC_MONTHS:
                    tm = _CC_MONTHS[m.group(4)]
                    ty = sy - 1 if tm > sm else sy
                    pm = _CC_MONTHS[m.group(2)]
                    py = sy - 1 if pm > sm else sy
                    txns.append({"date": f"{ty}-{tm:02d}-{int(m.group(3)):02d}", "posting": f"{py}-{pm:02d}-{int(m.group(1)):02d}",
                                 "desc": m.group(5).strip(), "amt": clean_amount(m.group(6)), "cr": bool(m.group(7))})
    if prev_bal is None or stmt_bal is None:
        raise ValueError(f"{path.name}: baki sebelum/penyata tak ditemui - penyata kad CIMB tak dibaca penuh")
    calc = round(prev_bal + sum(-t["amt"] if t["cr"] else t["amt"] for t in txns), 2)
    if _c(calc) != _c(stmt_bal):
        raise ValueError(f"{path.name}: tally kad CIMB tak padan (dikira {calc:,.2f} vs penyata {stmt_bal:,.2f})")
    print(f"  {path.name}: {len(txns)} baris, baki {prev_bal:,.2f} -> {stmt_bal:,.2f} tally OK.")
    rows = []
    seen = {}
    for t in txns:
        d_up = t["desc"].upper()
        is_credit = t["cr"]
        k = (t["date"], t["posting"], t["desc"], t["amt"], t["cr"])
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:   # transaksi serupa hari sama (cth 2 top-up RM50.50) - nombor urutan supaya txn_id unik
            t = dict(t, desc=f"{t['desc']} #{seen[k]}")
        money_in = t["amt"] if is_credit else 0.0
        money_out = 0.0 if is_credit else t["amt"]
        category, is_self = categorize(t["desc"], self_names, categories)
        if is_credit and any(k in d_up for k in ("DUITNOW", "PAYMENT", "I-PYMT", "CIMB CLICKS", "IBG", "TRANSFER", "PAYT")):
            category, is_self = "Pindahan Akaun Sendiri", True   # bayaran kad dari akaun sendiri (pasangan baris bank)
        elif "SHOPEEPAY TOP" in d_up or "GRABPAY" in d_up or "TNG-EWALLET" in d_up or "TNG EWALLET" in d_up:
            category, is_self = "Pindahan Akaun Sendiri", True   # top-up dompet; belanja sebenar direkod lewat resit/penyata dompet
        elif is_credit and category == "Lain-lain":
            category = "Pendapatan Lain"                          # cth cashback kempen
        rows.append({
            "txn_id": make_txn_id(t["date"], bank_source, f"{t['desc']} (posting {t['posting']})", money_in, money_out),
            "date": t["date"], "bank_source": bank_source, "source_file": path.name,
            "description_raw": f"{t['desc']} (posting {t['posting']})", "description_clean": t["desc"],
            "category": category, "money_in": money_in, "money_out": money_out,
            "amount_signed": round(money_in - money_out, 2), "balance": "", "is_self_transfer": is_self})
    return rows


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
        m = re.search(r"Tarikh Penyata[^\d]*(\d{2})/(\d{2})/(\d{4})", first)   # tarikh boleh di baris seterusnya (susun atur 2026)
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
        if abs(_c(expected) - _c(c["stmt"])) > 1:   # toleransi 1 sen (pembundaran penyata)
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
# Kunci = 4 digit TERAKHIR sahaja (nombor akaun penuh tak boleh ada dlm kod yg dikomit). Akaun lain = "Current Account" (lalai).
MAYBANK_ACCOUNT_TYPES = PROFILE["account_types"]


def maybank_account_type(acct_number):
    digits = re.sub(r"\D", "", acct_number or "")
    return MAYBANK_ACCOUNT_TYPES.get(digits[-4:], "Current Account")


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
    account_type = maybank_account_type(acct_number)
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
    # ASBF (ASB Financing): unit ASB dicagar sebagai cagaran;
    # ansuran bulanan didebit dari akaun simpanan Maybank (...1234).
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
    if "wiring" in note.lower() or any(p in recipient.lower() for p in PROFILE["renovation_payees"]):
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
    "ABSOLUTEGO",  # AbsoluteGO official receipt - teks tanpa ruang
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
    elif "RECEIPT OF PAYMENT FOR INVOICE" in upper:
        m_amt = re.search(r"Amount\s*:\s*MYR([\d,]+\.\d{2})", text)
        m_date = re.search(r"Date time\s*:\s*(\d{4})-(\d{2})-(\d{2})", text)
        if m_amt and m_date:
            amount = float(m_amt.group(1).replace(",", ""))
            date = f"{m_date.group(1)}-{m_date.group(2)}-{m_date.group(3)}"
            method = PROFILE["invoice_receipt_method"]
    elif "ABSOLUTEGO" in upper:  # AbsoluteGO official receipt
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


def parse_payslip(path, self_names, categories):
    """Slip gaji majikan (tetapan: profile.json -> payslip). Gaji biasa yang dah ada statement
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
    for kw in PROFILE["payslip"]["special"]:
        if kw in text.upper():
            special = kw.title()
            break
    description_raw = f"{PROFILE['payslip']['label']} | {month_label}" + (f" | {special}" if special else "")
    return {
        "date": date, "bank_source": PROFILE["payslip"]["account"],
        "description": description_raw, "category": "Bonus" if special in PROFILE["payslip"]["bonus"] else "Gaji",  # G13 = gaji (majikan anggap gaji); Festival Advance = pendahuluan BONUS (bonus masuk lepas raya)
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
        if "CREDIT CARD STATEMENT / PENYATA KAD KREDIT" in upper and "CIMB" in upper:
            return "cimb_credit_card"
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
