"""Ledger: muat/simpan, serap resit, zakat, label pedagang, redundant advice (dipecah dari process_statements.py)."""
import csv
import json
import os


from ft_paths import PROFILE
from ft_core import CATEGORIES_PATH, MASTER_FIELDS, MASTER_PATH, PARSED_DIR, ROOT, make_txn_id, PAYSLIP_DEDUCTIONS_PATH, TAX_HISTORY_PATH
from reconcile import best_receipt, best_setel_row, card_reload_fees

LEDGER_STATE = {"saved": False}   # True sebaik ledger disimpan (selepas itu ingest tak diundur)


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


def _link_absorbed_receipt(gone, bank_row):
    """A receipt or Setel row was merged into bank_row (and removed): keep its receipt files attached.
    Repoints every receipts/manual_links.json entry from the removed txn_id to the bank row, and links the
    removed row's own receipt file. organize_receipts.py reads this file. Written atomically."""
    path = ROOT / "receipts" / "manual_links.json"
    try:
        links = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except ValueError:
        return
    old_id, new_id = gone.get("txn_id"), bank_row["txn_id"]
    changed = False
    for name, ids in links.items():
        if old_id in ids:
            links[name] = list(dict.fromkeys(new_id if i == old_id else i for i in ids))
            changed = True
    src = gone.get("source_file") or ""
    if src and not src.lower().endswith(".csv") and (PARSED_DIR / src).exists() and new_id not in links.get(src, []):
        links[src] = sorted([*links.get(src, []), new_id])
        changed = True
    if not changed:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(links, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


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
    hit = best_receipt(master, bank_row, tol_days, tol_amt)   # berskor + 1:1 (lihat reconcile.py)
    if hit:
        tid, r = hit
        if bank_row["category"] in ("Lain-lain", "Beli-belah"):   # Beli-belah = lalai generik Shopee/TikTok; kategori resit lebih tepat
            bank_row["category"] = r["category"]
        if bank_row["description_clean"] == bank_row["description_raw"] or bank_row["category"] == r["category"]:
            if r["description_clean"] and not r["description_clean"].startswith("Transfer (resit"):
                bank_row["description_clean"] = r["description_clean"]
        del master[tid]
        return r
    hit = best_setel_row(master, bank_row)
    if hit:   # same card payment seen twice: keep the bank row, take Setel's station/litre detail
        tid, r = hit
        if bank_row["category"] in ("Lain-lain", "Beli-belah"):
            bank_row["category"] = r["category"]
        bank_row["description_clean"] = r["description_clean"]
        del master[tid]
        return r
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
    src = f"{PROFILE['payslip']['label']} (potongan gaji)"
    with open(PAYSLIP_DEDUCTIONS_PATH, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            amt = round(float(r["zakat_salary"] or 0), 2)
            if amt <= 0:
                continue
            d = r["payment_date"]
            desc_out = f"Resit: Zakat potongan gaji {d[:7]} (payslip {r['payslip_no']})"
            desc_in = f"{PROFILE['payslip']['label']} | {d[:7]} | tambah balik zakat potongan gaji (gaji kasar) | {r['payslip_no']}"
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


def split_reload_fees(master):
    """A card top-up of the e-wallet is a transfer, but the 1% the wallet charges for it is spending.
    The original row keeps its txn_id (so reading the same statement again adds nothing) and carries only the
    reloaded amount; the fee becomes its own row. Returns [(card_row, fee_row), ...]."""
    done = []
    for card, reload_cents, fee_cents in card_reload_fees(list(master.values())):
        reload_rm, fee = reload_cents / 100, fee_cents / 100
        raw = card["description_raw"] + " #caj"
        tid = make_txn_id(card["date"], card["bank_source"], raw, 0.0, fee)
        if tid in master:   # two equal top-ups on one day
            raw += " " + card["txn_id"]
            tid = make_txn_id(card["date"], card["bank_source"], raw, 0.0, fee)
        row = dict(card, txn_id=tid, description_raw=raw, description_clean=f"Caj 1% tambah nilai TNG eWallet RM{reload_rm:.2f} guna kad",
                   category="Lain-lain", money_in=0.0, money_out=fee, amount_signed=-fee, balance="", is_self_transfer=False)
        card["money_out"], card["amount_signed"] = reload_rm, -reload_rm
        master[tid] = row
        done.append((card, row))
    return done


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
            key = m["match"].lower().replace(" ", "")   # awalan "=" -> description_raw mesti SAMA TEPAT
            hit = r["description_raw"].lower().replace(" ", "") == key[1:] if key.startswith("=") else key in hay
            if hit and not r["description_clean"].startswith(m["label"] + " - "):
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
    LEDGER_STATE["saved"] = True
