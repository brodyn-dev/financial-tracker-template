"""Terap cadangan kategori dari page Transaksi (peti cadangan `suggestions/`).

UI hanya MENULIS fail cadangan kecil (nginx PUT) - ia tak pernah sentuh ledger. Skrip ni yang menyemak dan mengubah ledger.

  python scripts/apply_suggestions.py           # tunjuk senarai (baca sahaja, tiada perubahan)
  python scripts/apply_suggestions.py --apply   # sandar dulu, ubah kategori dlm ledger, pindah fail ke suggestions/applied/

Peraturan: txn_id mesti wujud dlm ledger; kategori baru mesti wujud dlm categories.json; cadangan tak sah dipindah ke
suggestions/rejected/ (tak dipadam). Cadangan terakhir menang bila satu transaksi dicadangkan berkali-kali.
TIDAK mengemas keyword categories.json: itu perlukan pertimbangan (susunan, padanan pertama menang) - lihat peringatan di hujung.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
SUGG = ROOT / "suggestions"
NAME_RE = re.compile(r"^sg-\d{8}-\d{6}-[A-Za-z0-9]{4,10}\.json$")
MAX_BYTES = 4096


def read_suggestions(valid_cats, ledger):
    """Pulang (sah, ditolak): sah = [(fail, txn_id, kategori_baru, nota)], ditolak = [(fail, sebab)]."""
    good, bad = [], []
    for p in sorted(SUGG.glob("*.json")):
        if not NAME_RE.match(p.name):
            bad.append((p, "nama fail tak sah"))
            continue
        if p.stat().st_size > MAX_BYTES:
            bad.append((p, "fail terlalu besar"))
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            bad.append((p, "bukan JSON sah"))
            continue
        tid, to = d.get("txn_id"), d.get("to")
        note = re.sub(r"[^\w\s.,;:!?()/+'-]", "", str(d.get("note") or ""))[:200]   # nota = data tak dipercayai: buang aksara kawalan/escape sebelum dicetak
        if not isinstance(tid, str) or tid not in ledger:
            bad.append((p, "txn_id tiada dalam ledger"))
        elif not isinstance(to, str) or to not in valid_cats:
            bad.append((p, f"kategori tak wujud dalam categories.json: {to!r}"))
        else:
            good.append((p, tid, to, note))
    return good, bad


def main():
    apply = "--apply" in sys.argv
    import process_statements as ps
    if not SUGG.is_dir():
        print("Tiada folder suggestions/ - belum ada cadangan.")
        return 0
    ledger = ps.load_master()
    with open(ps.CATEGORIES_PATH, encoding="utf-8") as f:
        cats = set(json.load(f)["categories"].keys()) | set(ps.INCOME_CATEGORIES)
    good, bad = read_suggestions(cats, ledger)
    latest = {}
    for p, tid, to, note in good:           # urutan nama fail = urutan masa; terakhir menang
        latest[tid] = (p, to, note)
    if not good and not bad:
        print("Tiada cadangan menunggu.")
        return 0
    print(f"{len(good)} cadangan sah ({len(latest)} transaksi), {len(bad)} ditolak.\n")
    changes = []
    for tid, (p, to, note) in latest.items():
        r = ledger[tid]
        if r["category"] == to:
            print(f"  (sama) {r['date']} {r['description_clean'][:50]} - sudah {to}")
            continue
        amt = float(r["money_out"] or 0) or -float(r["money_in"] or 0)
        warn = ""
        if (r["category"] in ps.INCOME_CATEGORIES) != (to in ps.INCOME_CATEGORIES):
            warn = "  [!] beza jenis pendapatan/belanja - semak"
        print(f"  {r['date']}  RM{amt:>9,.2f}  {r['description_clean'][:48]}\n      {r['category']} -> {to}" + (f"   nota: {note}" if note else "") + warn)
        changes.append((tid, to))
    for p, why in bad:
        print(f"  DITOLAK {p.name}: {why}")
    if not apply:
        print("\nBaca sahaja. Jalankan dgn --apply untuk terap (sandaran dibuat dulu).")
        return 0

    from backup_data import backup_data
    dest, n = backup_data()
    print(f"\nSandaran: {dest} ({n} fail)")
    for tid, to in changes:
        ledger[tid]["category"] = to
    if changes:
        ps.save_master(ledger)
    done, rej = SUGG / "applied", SUGG / "rejected"
    done.mkdir(exist_ok=True)
    rej.mkdir(exist_ok=True)
    for p, *_ in good:
        p.replace(done / p.name)
    for p, _ in bad:
        p.replace(rej / p.name)
    print(f"Terap {len(changes)} perubahan. Fail dipindah ke suggestions/applied/ dan suggestions/rejected/.")
    if changes:
        print("\nPERINGATAN: kemas keyword dlm categories.json supaya transaksi akan datang masuk kategori betul,\n"
              "kemudian: python scripts/process_statements.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
