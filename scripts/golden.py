"""Ujian regresi 'golden' utk parser statement pada fail SEBENAR dlm statements/parsed/ (lokal sahaja).
Rekod cap jari tiap fail (jenis, bil baris, jumlah masuk/keluar, hash kandungan) ke golden.json (gitignored: dari data
peribadi). Selepas ubah parser/pemecahan kod: `python scripts/golden.py` -> semua mesti SAMA.
  python scripts/golden.py            semak (kod keluar 1 jika ada beza)
  python scripts/golden.py --update   rakam semula (hanya bila perubahan sengaja & disahkan)
Hanya parser statement (bukan resit/payslip); fail yg tak boleh diparse sekarang direkod sbg 'ralat' (stabil)."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import process_statements as ps  # noqa: E402

GOLDEN = ps.ROOT / "golden.json"
FMT = {
    "mybsn_credit_card": ps.parse_bsn_credit_card, "bsn_alaiman_statement": ps.parse_bsn_alaiman_statement,
    "maybank_current_account": ps.parse_maybank_statement, "cimb_savings_statement": ps.parse_cimb_savings_statement,
    "cimb_credit_card": ps.parse_cimb_credit_card, "bank_advice": ps.parse_bank_advice, "term_loan": ps.parse_term_loan,
    "tng_wallet": ps.parse_tng_wallet, "asnb_fund_detail": ps.parse_asnb_fund,
}


def fingerprint(rows):
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: (r["date"], r["description_raw"], str(r["money_in"]), str(r["money_out"]))):
        h.update(f'{r["date"]}|{r["bank_source"]}|{r["description_raw"]}|{r["category"]}|{r["money_in"]}|{r["money_out"]}\n'.encode())
    return h.hexdigest()[:16]


def snapshot():
    self_names, cats = ps.load_categories()
    out = {}
    for p in sorted(ps.PARSED_DIR.glob("*.pdf")):
        if p.name.startswith(("INFO_", "REDUNDANT_")):
            continue
        try:
            fmt = ps.detect_pdf_format(p)
        except Exception as e:  # noqa: BLE001
            out[p.name] = {"fmt": "?", "ralat": type(e).__name__}
            continue
        fn = FMT.get(fmt)
        if not fn:
            continue
        try:
            rows = fn(p, self_names, cats)
            out[p.name] = {"fmt": fmt, "n": len(rows), "in": round(sum(float(r["money_in"]) for r in rows), 4),
                           "out": round(sum(float(r["money_out"]) for r in rows), 4), "h": fingerprint(rows)}
        except Exception as e:  # noqa: BLE001
            out[p.name] = {"fmt": fmt, "ralat": type(e).__name__}
    return out


def main():
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        now = snapshot()
    if "--update" in sys.argv or not GOLDEN.exists():
        GOLDEN.write_text(json.dumps(now, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"Golden dirakam: {len(now)} fail -> {GOLDEN.name}")
        return 0
    old = json.loads(GOLDEN.read_text(encoding="utf-8"))
    diffs = [(k, old.get(k), now.get(k)) for k in sorted(set(old) | set(now)) if old.get(k) != now.get(k)]
    for k, a, b in diffs[:20]:
        print(f"BEZA {k}\n   dulu: {a}\n   kini: {b}")
    print(f"Golden: {len(now)} fail, {len(diffs)} beza")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
