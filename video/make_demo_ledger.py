"""Bina ledger DEMO (rekaan, deterministik) + dashboard demo, TERASING dari data sebenar.
Salin scripts/ + categories.json + tax_rules.json ke video/demo_root/ (gitignored) supaya ROOT = demo_root.
Guna:  python video/make_demo_ledger.py
Semua nama peniaga ialah jenama awam/generik; TIADA data peribadi. Amaun & tarikh direka."""
import csv, hashlib, random, shutil, subprocess, sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEMO = HERE / "demo_root"
random.seed(2026)

BANK = "Demo Bank Savings (...1234)"
WALLET = "Demo eWallet"
CARD = "Demo Credit Card (...5678)"
FIELDS = ["txn_id", "date", "bank_source", "source_file", "description_raw", "description_clean",
          "category", "money_in", "money_out", "amount_signed", "balance", "is_self_transfer"]
rows = []


def add(d, src, desc, cat, out=0.0, inn=0.0, clean=None, sf=None):
    sf = sf or f"demo_{src.split()[1].lower()}_{d.strftime('%Y%m')}.pdf"
    tid = hashlib.sha256(f"{d}|{src}|{desc}|{inn}|{out}|{len(rows)}".encode()).hexdigest()[:16]
    rows.append({"txn_id": tid, "date": d.isoformat(), "bank_source": src, "source_file": sf,
                 "description_raw": desc, "description_clean": clean or desc, "category": cat,
                 "money_in": round(inn, 2), "money_out": round(out, 2), "amount_signed": round(inn - out, 2),
                 "balance": "", "is_self_transfer": "False"})


def rnd(a, b):
    return round(random.uniform(a, b), 2)


start, end = date(2025, 12, 1), date(2026, 12, 14)
d = start
while d <= end:
    wd = d.weekday()
    # bulanan
    if d.day == 25:
        add(d, BANK, "SALARY CREDIT | DEMO SDN BHD", "Gaji", inn=4800.00, clean="Payslip | Demo Sdn Bhd")
    if d.day == 1:
        add(d, BANK, "DUITNOW | HOUSE RENT", "Sewa/Perumahan", out=900.00, clean="House rent")
    if d.day == 3:
        add(d, BANK, "ASNB UNIT TRUST", "Simpanan & Pelaburan", out=300.00, clean="ASNB monthly saving")
    if d.day == 5:
        add(d, BANK, "TNB BILL PAYMENT", "Bil Elektrik", out=rnd(85, 140), clean="TNB electricity bill")
    if d.day == 7:
        add(d, BANK, "AIR SELANGOR", "Bil Air", out=rnd(18, 32), clean="Air Selangor water bill")
    if d.day == 9:
        add(d, BANK, "UNIFI HOME BILL", "Unifi", out=129.00, clean="Unifi home internet")
    if d.day == 12:
        add(d, BANK, "U MOBILE POSTPAID", "U Mobile", out=40.00, clean="U Mobile postpaid")
    if d.day == 15:
        add(d, CARD, "NETFLIX.COM", "Langganan & Perisian", out=55.00, clean="Netflix subscription")
        add(d, CARD, "SPOTIFY", "Langganan & Perisian", out=16.90, clean="Spotify Premium")
    if d.day == 20:
        add(d, BANK, "GREAT EASTERN TAKAFUL", "Insurans Hayat/Takaful", out=180.00, clean="Family takaful premium")
    # mingguan / harian
    if wd == 5 and random.random() < 0.9:
        add(d, WALLET, "Payment | MYDIN MOHAMED HOLDINGS", "Barangan Runcit", out=rnd(60, 160), clean="MYDIN")
    if wd == 2 and random.random() < 0.6:
        add(d, WALLET, "Payment | JAYA GROCER", "Barangan Runcit", out=rnd(25, 70), clean="Jaya Grocer")
    if wd in (0, 1, 2, 3, 4) and random.random() < 0.17:      # 7-Eleven: kopi + karipap
        label = random.choice(["7-ELEVEN MALAYSIA SDN BHD", "7 ELEVEN MALAYSIA SDN BHD"])
        add(d, WALLET, f"Payment | {label}", "Makanan & Minuman", out=rnd(3.9, 12.9), clean=f"Payment | {label}")
    if wd in (0, 1, 2, 3, 4) and random.random() < 0.3:
        m = random.choice([("ZUS COFFEE", 11, 19), ("KOPITIAM LUCKY", 7, 16), ("MCDONALD'S", 10, 24), ("NASI KANDAR PELITA", 12, 22)])
        add(d, WALLET, f"DuitNow QR | {m[0]}", "Makanan & Minuman", out=rnd(m[1], m[2]), clean=m[0].title())
    if wd == 6 and random.random() < 0.7:
        add(d, CARD, "RESTORAN SERI MELAYU", "Makanan & Minuman", out=rnd(45, 95), clean="Family dinner")
    if wd in (0, 3) and random.random() < 0.7:
        add(d, CARD, "PETRONAS STATION", "Minyak/Petrol", out=rnd(45, 70), clean="PETRONAS RON95")
    if wd in (0, 1, 2, 3, 4) and random.random() < 0.3:
        add(d, WALLET, "RFID Payment | PLUS HIGHWAY", "Tol", out=rnd(3, 12), clean="Toll (PLUS)")
    if wd in (1, 4) and random.random() < 0.4:
        add(d, WALLET, "Parking | CITY CENTRE", "Pengangkutan Lain", out=rnd(3, 9), clean="Parking")
    d += timedelta(days=1)

# kejadian sekali-sekala (cerita demo)
add(date(2026, 3, 14), CARD, "SHOPEE ORDER", "Beli-belah", out=89.90, clean="Shopee order")
add(date(2026, 4, 2), CARD, "POPULAR BOOKS", "Beli-belah", out=64.50, clean="Books")
add(date(2026, 5, 17), BANK, "KLINIK PERGIGIAN", "Kesihatan", out=180.00, clean="Dental check-up")
add(date(2026, 6, 6), CARD, "10K RUN REGISTRATION", "Sukan & Larian", out=85.00, clean="10K run registration")
add(date(2026, 8, 22), CARD, "HOTEL BOOKING", "Penginapan", out=420.00, clean="Hotel (weekend trip)")
add(date(2026, 10, 8), CARD, "LAPTOP RETAILER", "Beli-belah", out=2399.00, clean="Laptop")
add(date(2026, 11, 28), CARD, "ZAKAT FITRAH PORTAL", "Zakat", out=60.00, clean="Zakat")

rows.sort(key=lambda r: (r["date"], r["txn_id"]))
bal = {BANK: 6000.0, WALLET: 500.0, CARD: 0.0}
for r in rows:                       # baki berjalan ringkas utk bank sahaja
    if r["bank_source"] == BANK:
        bal[BANK] = round(bal[BANK] + r["amount_signed"], 2)
        r["balance"] = bal[BANK]

# ---- sediakan demo_root (salinan terasing)
if DEMO.exists():
    shutil.rmtree(DEMO, ignore_errors=True)
(DEMO / "scripts").mkdir(parents=True, exist_ok=True)
shutil.copytree(REPO / "scripts", DEMO / "scripts", dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "git_hooks"))
for f in ("categories.json", "tax_rules.json"):
    shutil.copy2(REPO / f, DEMO / f)
with open(DEMO / "transactions_master.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
print(f"Ledger demo: {len(rows)} baris -> {DEMO / 'transactions_master.csv'}")

code = ("import sys; sys.path.insert(0, 'scripts'); import process_statements as ps\n"
        "m = ps.load_master()\n"
        "for g in (ps.generate_overview, ps.generate_yearly, ps.generate_tax, ps.generate_monthly,\n"
        "          ps.generate_profile, ps.generate_transactions, ps.generate_patterns): g(m)\n"
        "ps.generate_upload()\n"
        "from pwa_assets import write_pwa_assets; write_pwa_assets(ps.UPLOAD_PATH.parent)\n"
        "print('Dashboard demo dijana:', ps.UPLOAD_PATH.parent)\n")
r = subprocess.run([sys.executable, "-I", "-c", code], cwd=DEMO, capture_output=True, text=True)
print(r.stdout[-600:], r.stderr[-1500:])
sys.exit(r.returncode)
