"""Susun resit ke receipts/<tahun>/ (SALIN - fail asal dlm statements/parsed kekal) dan padankan ke baris ledger.

Output: receipts/index.json  = {txn_id: [relpath, ...]}  (dibaca process_statements utk pautan dlm page Tax)
Padanan: (1) baris ledger yg source_file = nama fail resit; (2) resit redundant -> parse tarikh+amaun, cari baris bank
sepadan (tarikh <=4 hari, amaun <= RM0.05). (3) receipts/manual_links.json = {nama_fail: [txn_id,...]} utk resit gabungan (1 resit -> banyak baris / bil SPayLater).
Yang tak padan disalin ke receipts/_belum-dipadan/ (bukan diteka).
Jalan: .venv/Scripts/python.exe scripts/organize_receipts.py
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


def main():
    self_names, categories = P.load_categories()
    master = P.load_master()
    by_source = {}
    for r in master.values():
        by_source.setdefault(r["source_file"], []).append(r)
    files = sorted(p for p in P.PARSED_DIR.iterdir()
                   if re.search(r"receipt|invoice|invois|resit|shopee-order", p.name, re.I) and not p.name.startswith("INFO_"))
    index, matched, unmatched, notes = {}, [], [], []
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
                row = P.find_near_duplicate(master, rec["date"], rec["amount"], tol_days=4, tol_amt=0.05)
                how = f"padan tarikh+amaun ({rec['date']}, RM{rec['amount']:.2f})"
        if row is None:
            dest = OUT / "_belum-dipadan" / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(f, dest)
            unmatched.append(f.name)
            continue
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
        index.setdefault(row["txn_id"], [])
        if rel not in index[row["txn_id"]]:
            index[row["txn_id"]].append(rel)
        for extra in mrows:
            index.setdefault(extra["txn_id"], [])
            if rel not in index[extra["txn_id"]]:
                index[extra["txn_id"]].append(rel)
        matched.append((f.name, rel, how))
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
