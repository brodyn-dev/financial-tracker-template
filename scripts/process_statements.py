"""Titik masuk: parse statements/raw/, kategorikan, kemas ledger, jana dashboard.

Usage: python scripts/process_statements.py

Kod dipecah (P2): ft_core (pemalar/kategori/ID) -> ft_parsers -> ft_ledger -> ft_render. Fail ini simpan
penamaan fail, pemindahan atomik, dan main(). Semua nama dimport semula di sini (serasi: process_statements.X)."""
import csv
import json
import os
import re
import sys
from pathlib import Path

import pdfplumber

import ft_core
import ft_ledger
import ft_parsers
import ft_render

# Eksport semula semua nama (termasuk _peribadi) supaya skrip/ujian lama (P.detect_pdf_format dll) terus berfungsi.
for _m in (ft_core, ft_parsers, ft_ledger, ft_render):
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
from ft_paths import PROFILE  # noqa: E402
from ft_core import *  # noqa: E402,F401,F403  (untuk pyflakes/IDE)
from reconcile import already_recorded
from ft_ledger import LEDGER_STATE  # noqa: E402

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


def type_first_name(name):
    """Nama parsed/ = JENIS dulu, kemudian tarikh: '<jenis>_<YYYYMMDD>_<butiran>.<ext>'.
    Terima nama format lama '<YYYYMMDD>_<jenis>[-_]<butiran>.<ext>' (boleh berawalan REDUNDANT_) dan
    tukar: 20210809_shopee-order-359339.png -> shopee_20210809_order-359339.png;
    20260408_bsn_creditcard-1111.pdf -> bsn_20260408_creditcard-1111.pdf. Idempoten; nama lain (INFO_*, dll) tak disentuh."""
    m = re.match(r"^((?:REDUNDANT_)*)(\d{8})_([^ ]+)\.(\w+)$", name)
    if not m:
        return name
    pre, date, rest, ext = m.groups()
    parts = re.split(r"[_-]", rest, maxsplit=1)
    if len(parts) == 1:
        return f"{pre}{rest}_{date}.{ext}"
    return f"{pre}{parts[0]}_{date}_{parts[1]}.{ext}"


def standard_parsed_name(fmt, path, rows=None, snapshot=None):
    return type_first_name(_standard_parsed_name_dated(fmt, path, rows, snapshot))


def _standard_parsed_name_dated(fmt, path, rows=None, snapshot=None):
    """Nama piawai bila fail dipindah ke statements/parsed/, supaya senang
    scan apa yang dah ada + fail baru automatik ikut format sama.
    Dijana dlm format dalaman <YYYYMMDD>_<institusi>_<jenis-akaun>[-<suffix>].<ext>, kemudian
    standard_parsed_name() tukar ke <institusi>_<YYYYMMDD>_<jenis-akaun>[-<suffix>].<ext> (jenis dulu).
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
        acct_type = maybank_account_type(acct_number)
        acct = "savings" if "Savings" in acct_type else "current"
        return f"{ref_date}_maybank_{acct}-{suf}.pdf"
    if fmt == "cimb_credit_card":
        stmt_date, suf = _cimb_cc_meta(path)
        return f"{stmt_date or ref_date}_cimb_creditcard-{suf}.pdf"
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
    _MOVE_LOG.append((target, path))
    return target.name


_CURRENT_FILE = []    # name of the raw/ file being read, so an error can say which document broke the import
_MOVE_LOG = []        # (lokasi baru, lokasi asal) bagi setiap fail dipindah dlm satu larian


def _rename_logged(path, target):
    """Rename + catat supaya boleh diundur (ingest atomik)."""
    path.rename(target)
    _MOVE_LOG.append((target, path))


def _rollback_moves():
    """Pulangkan fail yg dipindah ke parsed/ ke lokasi asal (kebalikan urutan). Pulang bilangan dipulihkan."""
    n = 0
    for target, orig in reversed(_MOVE_LOG):
        try:
            if target.exists() and not orig.exists():
                target.rename(orig)
                n += 1
        except OSError as e:
            print(f"AMARAN undur: {target.name} tak dapat dipulangkan ({e}) - semak manual.")
    _MOVE_LOG.clear()
    return n


def save_net_worth_snapshot(key, data):
    snapshot = {}
    if NET_WORTH_PATH.exists():
        with open(NET_WORTH_PATH, encoding="utf-8") as f:
            snapshot = json.load(f)
    snapshot[key] = data
    with open(NET_WORTH_PATH, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)


def main():
    """Ingest ATOMIK: jika ralat sebelum ledger disimpan, semua fail yg sudah dipindah dipulangkan ke raw/
    dan manual_links.json dipulihkan - tiada keadaan separuh jalan (pernah: 14 fail terpindah, ledger tak disimpan)."""
    _MOVE_LOG.clear()
    _CURRENT_FILE.clear()
    LEDGER_STATE["saved"] = False
    links_path = ROOT / "receipts" / "manual_links.json"
    links_before = links_path.read_bytes() if links_path.exists() else None
    try:
        _main_impl()
    except BaseException as e:
        if not LEDGER_STATE["saved"]:
            n = _rollback_moves()
            if links_before is not None:
                links_path.write_bytes(links_before)
            where = f" (semasa baca {_CURRENT_FILE[0]})" if _CURRENT_FILE else ""
            print(f"RALAT{where}: {type(e).__name__}: {e}\n  -> ingest dibatalkan; {n} fail dipulangkan ke raw/, ledger tak berubah.")
        raise


def _main_impl():
    try:   # sandaran data gitignored SEBELUM ubah apa-apa (gagal sandar tak patut henti proses)
        from backup_data import backup_data
        _d, _n = backup_data()
        print(f"Sandaran data: {_n} fail -> {_d.name}")
    except Exception as e:
        print(f"AMARAN: sandaran data gagal ({e}) - teruskan tanpa sandaran.")
    self_names, categories = load_categories()
    master = load_master()

    # Typed spending first, so a bank statement read below can absorb the matching row.
    import ft_entries
    typed, typed_files, typed_msgs = ft_entries.apply(master, categories)
    for m in typed_msgs:
        print(m)

    all_files = sorted(RAW_DIR.glob("*.csv")) + sorted(RAW_DIR.glob("*.pdf"))
    if not all_files:
        print("Tiada fail baru dalam statements/raw/.")
    processed_count = len(typed)   # paksa save_master() bila ada belanja ditaip
    new_rows_count = 0
    for path in all_files:
        _CURRENT_FILE[:] = [path.name]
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
            elif fmt == "cimb_credit_card":
                rows = parse_cimb_credit_card(path, self_names, categories)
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
                dup = find_near_duplicate(master, receipt["date"], receipt["amount"], desc=receipt["description"], category=receipt["category"])
                if dup:
                    print(f"{path.name}: RM{receipt['amount']:.2f} ({receipt['date']}) dah ada dalam data ({dup['bank_source']}) - resit redundant, skip tambah baris.")
                    _rename_logged(path, PARSED_DIR / f"REDUNDANT_{path.name}")
                    continue
                txn_id = make_txn_id(receipt["date"], receipt["bank_source"], receipt["description"], 0.0, receipt["amount"])
                row = {
                    "txn_id": txn_id, "date": receipt["date"], "bank_source": receipt["bank_source"],
                    "source_file": path.name, "description_raw": receipt["description"],
                    "description_clean": receipt["description"], "category": receipt["category"],
                    "money_in": 0.0, "money_out": receipt["amount"],
                    "amount_signed": -receipt["amount"], "balance": "", "is_self_transfer": False,
                }
                new_name = type_first_name(f"{receipt['date'].replace('-', '')}_{fmt.replace('_receipt','')}-receipt.pdf")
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
                dup = find_near_duplicate(master, receipt["date"], receipt["amount"], desc=receipt["description"], category=receipt["category"])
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
                    _rename_logged(path, PARSED_DIR / f"REDUNDANT_{path.name}")
                    continue
                txn_id = make_txn_id(receipt["date"], receipt["bank_source"], receipt["description"], 0.0, receipt["amount"])
                new_name = type_first_name(f"{receipt['date'].replace('-', '')}_larian-{_slugify(_race_label(path))}.pdf")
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
                new_name = type_first_name(f"{slip['date'].replace('-', '')}_{PROFILE['payslip']['file']}.pdf")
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
        known = already_recorded([r for r in rows if r["txn_id"] not in master], master.values())
        if known:
            print(f"  -> {len(known)} baris sama (akaun, tarikh, jumlah, baki) dah direkod dari fail lain; tak ditambah lagi.")
        for r in rows:
            if r["txn_id"] not in master and r["txn_id"] not in known:
                master[r["txn_id"]] = r
                added += 1
                gone = absorb_matching_receipt(master, r)
                if gone:
                    _link_absorbed_receipt(gone, r)   # fail resit kekal terpaut pd baris bank (resit tak boleh hilang)
                    print(f"  -> resit {gone['bank_source']} RM{float(gone['money_out']):.2f} ({gone['date']}) = baris statement {r['date']}; resit dibuang (elak dobel), nama/kategori diwarisi.")
        final_name = move_to_parsed(path, new_name)
        print(f"{path.name}: {len(rows)} baris dibaca, {added} baru ({len(rows) - added} duplicate/skip). Disimpan sebagai {final_name}")
        new_rows_count += added
        processed_count += 1

    _CURRENT_FILE.clear()   # every file read; later errors are not about a document
    if drop_redundant_advice(master):
        processed_count += 1  # paksa save_master()

    if add_payslip_zakat(master):
        processed_count += 1  # paksa save_master() - zakat potongan gaji dr payslip

    if add_zakat_receipts(master):
        processed_count += 1  # paksa save_master() - zakat dr penyata rasmi

    fees = split_reload_fees(master)
    if fees:
        processed_count += 1
        print(f"Caj tambah nilai e-wallet diasingkan: {len(fees)} baris, RM{sum(f['money_out'] for _, f in fees):.2f}.")

    if apply_merchant_labels(master.values()):
        processed_count += 1  # paksa save_master() - label info merchant baru

    if processed_count:
        save_master(master)
        ft_entries.remember(typed)
        print(f"Master ledger dikemaskini: {MASTER_PATH} ({len(master)} transaksi total, {new_rows_count} baru).")

    if master:
        from pwa_assets import drop_old_shared, write_pwa_assets, write_shared
        write_shared(UPLOAD_PATH.parent)
        generate_overview(master)
        print(f"Overview dijana: {DASHBOARD_PATH}")
        generate_history(master)
        generate_yearly(master)
        print(f"Yearly Expenses dijana: {YEARLY_PATH}")
        generate_tax(master)
        print(f"Cukai dijana: {TAX_PATH}")
        generate_monthly(master)
        print(f"Monthly Expenses dijana: {MONTHLY_PATH}")
        generate_profile(master)
        print(f"Profil net worth dijana: {PROFILE_PATH}")
        generate_transactions(master)
        print(f"Transaksi dijana: {TRANSACTIONS_PATH}")
        generate_patterns(master)
        print(f"Corak dijana: {PATTERNS_PATH}")
        generate_map(master)
        print(f"Peta dijana: {MAP_PATH}")
        generate_upload()
        print(f"Upload dijana: {UPLOAD_PATH}")
        write_pwa_assets(UPLOAD_PATH.parent)
        drop_old_shared(UPLOAD_PATH.parent)
        print("Aset PWA dijana (manifest, sw.js, ikon)")
    for p in typed_files:   # only now: the pages above already contain them
        p.unlink()


if __name__ == "__main__":
    main()

