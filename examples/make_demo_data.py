"""Jana data DEMO (rekaan, bukan data sebenar) supaya anda boleh lihat dashboard sebelum guna data sendiri.

    python examples/make_demo_data.py          # tulis transactions_master.csv + net_worth_snapshot.json
    python scripts/process_statements.py       # jana dashboard/*.html
    python examples/make_demo_data.py --clean  # buang data demo sebelum mula dgn data sebenar
"""
import csv, hashlib, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "transactions_master.csv"); SNAP = os.path.join(ROOT, "net_worth_snapshot.json")
SRC = "Demo Bank (contoh)"
COLS = ["txn_id", "date", "bank_source", "source_file", "description_raw", "description_clean", "category",
        "money_in", "money_out", "amount_signed", "balance", "is_self_transfer"]


def rows():
    out = []
    def add(date, desc, cat, inn=0.0, outv=0.0, self_t=False):
        tid = hashlib.sha1(f"{date}|{desc}|{inn}|{outv}".encode()).hexdigest()[:16]
        out.append({"txn_id": tid, "date": date, "bank_source": SRC, "source_file": "demo", "description_raw": desc,
                    "description_clean": desc, "category": cat, "money_in": inn, "money_out": outv,
                    "amount_signed": round(inn - outv, 2), "balance": "", "is_self_transfer": self_t})
    for m in range(1, 12):
        mm = f"2026-{m:02d}"
        add(f"{mm}-25", "SALARY ACME SDN BHD", "Gaji", inn=4500.00)
        add(f"{mm}-01", "RENT DUITNOW LANDLORD EXAMPLE", "Sewa/Perumahan", outv=800.00)
        add(f"{mm}-03", "TNB BILL PAYMENT", "Bil Elektrik", outv=90.00 + m * 2)
        add(f"{mm}-04", "AIR SELANGOR BILL", "Bil Air", outv=22.50)
        add(f"{mm}-05", "SPOTIFY SUBSCRIPTION", "Langganan & Perisian", outv=15.90)
        add(f"{mm}-06", "SSPN AUTO DEBIT", "SSPN", outv=100.00)
        add(f"{mm}-08", "PETRONAS FUEL STATION", "Minyak/Petrol", outv=60.00 + (m % 3) * 10)
        add(f"{mm}-10", "LOTUS'S GROCERY", "Barangan Runcit", outv=210.00 + (m % 4) * 15)
        add(f"{mm}-12", "MCDONALD'S DRIVE THRU", "Makanan & Minuman", outv=24.80)
        add(f"{mm}-15", "KOPITIAM BREAKFAST", "Makanan & Minuman", outv=13.50)
        add(f"{mm}-18", "TOUCH N GO RFID TOLL", "Tol", outv=11.40)
        add(f"{mm}-20", "TRANSFER TO OWN SAVINGS", "Pindahan Akaun Sendiri", outv=300.00, self_t=True)
        add(f"{mm}-20", "TRANSFER FROM OWN CURRENT", "Pindahan Akaun Sendiri", inn=300.00, self_t=True)
    add("2026-03-20", "ZAKAT PENDAPATAN ONLINE", "Zakat", outv=120.00)
    add("2026-04-30", "ANNUAL BONUS ACME", "Bonus", inn=3000.00)
    add("2026-06-15", "ASNB DIVIDEND", "Dividen & Bonus Pelaburan", inn=85.00)
    add("2026-09-02", "GADGET STORE LAPTOP", "Beli-belah", outv=2499.00)
    return sorted(out, key=lambda r: r["date"])


def main():
    if "--clean" in sys.argv:
        if os.path.exists(LEDGER):
            with open(LEDGER, encoding="utf-8", newline="") as f:
                srcs = {r["bank_source"] for r in csv.DictReader(f)}
            if srcs and srcs != {SRC}:
                raise SystemExit("transactions_master.csv mengandungi data sebenar - TIDAK dipadam.")
            os.remove(LEDGER)
        if os.path.exists(SNAP): os.remove(SNAP)
        print("Data demo dibuang."); return
    if os.path.exists(LEDGER):
        raise SystemExit("transactions_master.csv sudah ada - tidak ditimpa.")
    with open(LEDGER, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows())
    snap = {"demo_savings": {"name": "Demo Savings Account (contoh)", "as_at": "2026-11-30", "total_value_rm": 5200.00,
                              "type": "asset", "source_file": "demo", "note": "Data rekaan."},
            "demo_loan": {"name": "Demo Car Loan (contoh)", "as_at": "2026-11-30", "total_value_rm": 18000.00,
                          "type": "liability", "source_file": "demo", "note": "Data rekaan."}}
    with open(SNAP, "w", encoding="utf-8") as f: json.dump(snap, f, indent=2)
    print("Data demo ditulis. Seterusnya: python scripts/process_statements.py")


if __name__ == "__main__":
    main()
