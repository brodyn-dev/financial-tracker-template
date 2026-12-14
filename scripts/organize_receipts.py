"""Susun resit ke receipts/<tahun>/ (SALIN - fail asal dlm statements/parsed kekal) dan padankan ke baris ledger.

Output: receipts/index.json  = {txn_id: [relpath, ...]}  (dibaca process_statements utk pautan dlm page Tax)
Padanan: (1) baris ledger yg source_file = nama fail resit; (2) resit redundant -> parse tarikh+amaun, cari baris bank
sepadan (tarikh <=4 hari, amaun <= RM0.05). (3) receipts/manual_links.json = {nama_fail: [txn_id,...]} utk resit gabungan (1 resit -> banyak baris / bil SPayLater);
kunci "receipts/<tahun>/<fail>" = pautkan terus salinan dlm receipts/ yg fail asal parsed/-nya sudah dipadam.
Yang tak padan disalin ke receipts/_belum-dipadan/ (bukan diteka).
Jalan: python scripts/organize_receipts.py  (WAJIB sebelum process_statements.py)
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import process_statements as P  # noqa: E402

ROOT = P.ROOT
OUT = ROOT / "receipts"
PARSERS = {
    "mytnb_receipt": P.parse_mytnb_receipt, "water_receipt": P.parse_water_receipt,
    "shopee_receipt": P.parse_shopee_receipt, "transfer_receipt": P.parse_transfer_receipt,
    "race_receipt": P.parse_race_receipt,
}


def _slug(s):
    s = re.sub(r"\(?resit,? bukan statement\)?|resit: ", "", s.lower())
    parts = [p.strip() for p in s.split("|")]
    noise = re.compile(r"^(fpx|paymentfra|i-?payment|duitnow|ibk|ibfttrf|cfp|t?\d)")
    good = [p for p in parts if len(re.sub(r"[^a-z]", "", p)) >= 4 and not noise.match(p.replace(" ", ""))]
    pick = good[0] if good else parts[0]
    return re.sub(r"[^a-z0-9]+", "-", pick).strip("-")[:32].strip("-") or "resit"


def place(f, row, extra_rows=()):
    """Salin fail resit ke receipts/<tahun>/ (nama: tarikh_slug_amaun) dan daftar dlm index utk baris (+ baris tambahan)."""
    year = row["date"][:4]
    amt = float(row["money_out"] or 0) or float(row["money_in"] or 0)
    name = f"{row['date'].replace('-', '')}_{_slug(row['description_clean'])}_{amt:.2f}{f.suffix.lower()}"
    dest = OUT / year / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    n = 2
    while dest.exists() and dest.read_bytes() != f.read_bytes():
        dest = OUT / year / f"{dest.stem.rsplit('__', 1)[0]}__{n}{f.suffix.lower()}"
        n += 1
    if not dest.exists():
        shutil.copy2(f, dest)
    rel = dest.relative_to(OUT).as_posix()
    for r in (row, *extra_rows):
        INDEX.setdefault(r["txn_id"], [])
        if rel not in INDEX[r["txn_id"]]:
            INDEX[r["txn_id"]].append(rel)
    return rel


INDEX = {}


def main():
    self_names, categories = P.load_categories()
    master = P.load_master()
    by_source = {}
    for r in master.values():
        by_source.setdefault(r["source_file"], []).append(r)
    files = sorted(p for p in P.PARSED_DIR.iterdir()
                   if re.search(r"receipt|invoice|invois|resit|shopee-order|shopee_\d{8}_order|(^|_)(googleplay|larian)_", p.name, re.I) and not p.name.startswith("INFO_"))
    INDEX.clear()
    index, matched, unmatched, notes = INDEX, [], [], []
    mlp = OUT / "manual_links.json"
    manual = json.loads(mlp.read_text(encoding="utf-8")) if mlp.exists() else {}
    for f in files:
        row, how = None, ""
        direct = by_source.get(f.name)
        mrows = [master[t] for t in manual.get(f.name, []) if t in master]
        if mrows:
            row, how = mrows[0], "manual_links.json"
        elif direct:
            row, how = direct[0], "terus (source_file)"
        elif f.suffix.lower() == ".pdf":
            try:
                fmt = P.detect_pdf_format(f)
                parser = PARSERS.get(fmt)
                rec = parser(f, self_names, categories) if parser else None
            except Exception as e:  # satu fail rosak jangan henti semua
                rec, notes.append(f"{f.name}: gagal parse ({e})")
            if rec:
                row = P.find_near_duplicate(master, rec["date"], rec["amount"], tol_days=4, tol_amt=0.05, desc=rec.get("description", ""), category=rec.get("category"))
                how = f"padan tarikh+amaun ({rec['date']}, RM{rec['amount']:.2f})"
        if row is None:
            dest = OUT / "_belum-dipadan" / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(f, dest)
            unmatched.append(f.name)
            continue
        rel = place(f, row, mrows)
        matched.append((f.name, rel, how))
    # Bukti yg fail asalnya dlm parsed/ sudah dipadam (cth REDUNDANT_ dibuang) tapi salinannya kekal dlm receipts/:
    # manual_links.json kunci "receipts/<tahun>/<fail>" -> pautan terus (tanpa fail dlm parsed/).
    for k, ids in manual.items():
        if k.startswith("receipts/") and (ROOT / k).is_file():
            rel = Path(k).relative_to("receipts").as_posix()
            for t in ids:
                if t in master and rel not in index.setdefault(t, []):
                    index[t].append(rel)
                    matched.append((Path(k).name, rel, "pautan terus receipts/ (manual_links.json)"))
    # Baris Zakat yg dibina drpd dokumen rasmi (penyata zakat dlm statements/tax/, slip gaji) ATAU potongan zakat automatik ASNB
    # (penyata ASNB = bukti): pautkan fail sumber.
    for r in master.values():
        if r["category"] != "Zakat" or r["txn_id"] in index or not (r["description_clean"].startswith("Resit") or r["bank_source"].startswith("ASNB")):
            continue
        sf = r["source_file"].split(" (")[0]   # buang nota cth " (transkrip manual)"
        src = next((c for c in (ROOT / "statements" / "tax" / sf, P.PARSED_DIR / sf) if sf and c.is_file()), None)
        if src:
            matched.append((src.name, place(src, r), "dokumen sumber (zakat)"))
    # Caruman sukarela i-Simpan KWSP (baris `Resit: KWSP (penyata)`): penyata ahli KWSP (fail INFO_) = bukti. Sama ada LHDN terima
    # penyata KWSP sbg bukti pelepasan belum disahkan rasmi.
    for r in master.values():
        if r["bank_source"] != "Resit: KWSP (penyata)" or r["category"] != "Simpanan & Pelaburan" or r["txn_id"] in index:
            continue
        src = P.PARSED_DIR / r["source_file"].split(" (")[0]
        if src.is_file():
            matched.append((src.name, place(src, r), "dokumen sumber (i-Simpan KWSP)"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Dipadan: {len(matched)} fail -> {len(index)} baris ledger. Tak dipadan: {len(unmatched)}.")
    for m in matched:
        print("  OK ", m[0], "->", m[1], "|", m[2])
    for u in unmatched:
        print("  ?? ", u)
    for n in notes:
        print("  !! ", n)


if __name__ == "__main__":
    main()
