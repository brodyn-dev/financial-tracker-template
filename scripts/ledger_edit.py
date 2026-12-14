"""Pintu tunggal utk ubah ledger secara manual: sandar -> ubah -> semak -> simpan selamat -> JURNAL.
Setiap perubahan direkod dlm ledger_changes.csv (gitignored: ada keterangan transaksi) dgn sebab + bukti.

Guna sbg pustaka (skrip sekali guna sepatutnya import ini, bukan tulis CSV sendiri):
    from ledger_edit import Edit
    with Edit("sebab: user sahkan ini servis kereta", evidence="statements/parsed/grab_....pdf") as e:
        e.set_category(txn_id, "Servis Kereta")
        e.set_label(txn_id, "Grab ke pusat servis kereta")
        e.split(txn_id, [("Item A", 10.00, "Beli-belah"), ("Item B", 5.50, "Makan")])
        e.drop(txn_id, why="resit diserap")
        e.add(row_dict)
Keluar `with` = semak (ID unik, source_file wujud, jumlah pecahan sama) -> simpan; ralat = ledger TAK disentuh.

CLI:  python scripts/ledger_edit.py set-category <txn_id> "<Kategori>" --why "..." [--evidence fail]
      python scripts/ledger_edit.py history [N]
"""
import argparse
import csv
import io
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import process_statements as ps  # noqa: E402
from backup_data import backup_data  # noqa: E402

ROOT = ps.ROOT
JOURNAL = ROOT / "ledger_changes.csv"
J_FIELDS = ["when", "action", "txn_id", "date", "amount", "field", "old", "new", "why", "evidence"]


def _amt(r):
    return round(float(r["money_in"] or 0) - float(r["money_out"] or 0), 2)


class Edit:
    def __init__(self, why, evidence="", backup=True):
        if not why or not why.strip():
            raise ValueError("'why' (sebab) wajib - setiap perubahan ledger mesti ada sebab.")
        self.why, self.evidence, self.do_backup = why.strip(), evidence, backup
        self.log = []

    def __enter__(self):
        if self.do_backup:
            backup_data()
        self.m = ps.load_master()
        self.before = len(self.m)
        return self

    def _j(self, action, r, field="", old="", new=""):
        self.log.append({"when": datetime.now().isoformat(timespec="seconds"), "action": action,
                         "txn_id": r["txn_id"], "date": r["date"], "amount": _amt(r), "field": field,
                         "old": old, "new": new, "why": self.why, "evidence": self.evidence})

    def _get(self, tid):
        if tid not in self.m:
            raise KeyError(f"txn_id {tid} tiada dlm ledger")
        return self.m[tid]

    def set_category(self, tid, cat):
        r = self._get(tid)
        self._j("set_category", r, "category", r["category"], cat)
        r["category"] = cat

    def set_label(self, tid, label):
        r = self._get(tid)
        self._j("set_label", r, "description_clean", r["description_clean"], label)
        r["description_clean"] = label

    def drop(self, tid, why=""):
        r = self.m.pop(self._get(tid)["txn_id"])
        self._j("drop", r, "row", f'{r["bank_source"]} | {r["description_clean"][:60]}', why or "-")

    def add(self, r):
        for k in ps.MASTER_FIELDS:
            r.setdefault(k, "")
        if r["txn_id"] in self.m:
            raise ValueError(f"txn_id {r['txn_id']} sudah ada")
        self.m[r["txn_id"]] = r
        self._j("add", r, "row", "", f'{r["bank_source"]} | {r["description_clean"][:60]}')

    def split(self, tid, parts):
        """parts = [(label, jumlah, kategori), ...]; jumlah mesti = jumlah baris asal (baki kekal)."""
        r = self._get(tid)
        total = round(float(r["money_out"] or 0) + float(r["money_in"] or 0), 2)
        if abs(sum(p[1] for p in parts) - total) > 0.005:
            raise ValueError(f"jumlah pecahan {sum(p[1] for p in parts):.2f} != baris asal {total:.2f}")
        is_out = float(r["money_out"] or 0) > 0
        self.drop(tid, why="dipecah")
        for i, (label, amt, cat) in enumerate(parts, 1):
            n = dict(r)
            n["description_raw"] = f'{r["description_raw"]} #pecahan{i}'
            n["description_clean"], n["category"] = label, cat
            n["money_out"], n["money_in"] = (round(amt, 2), 0.0) if is_out else (0.0, round(amt, 2))
            n["amount_signed"] = round(-amt if is_out else amt, 2)
            n["txn_id"] = ps.make_txn_id(n["date"], n["bank_source"], n["description_raw"], n["money_in"], n["money_out"])
            self.add(n)

    def _validate(self):
        bad = [t for t, r in self.m.items() if t != r["txn_id"]]
        if bad:
            raise ValueError(f"{len(bad)} baris: kunci != txn_id")
        for t, r in self.m.items():
            if not (r.get("source_file") or "").strip():
                raise ValueError(f"baris {t} ({r['date']}) tiada source_file - setiap baris WAJIB ada sumber")

    def __exit__(self, et, ev, tb):
        if et:
            print(f"Dibatalkan ({et.__name__}: {ev}) - ledger tak disentuh.")
            return False
        self._validate()
        ps.save_master(self.m)
        self._write_journal()
        print(f"Ledger dikemas: {self.before} -> {len(self.m)} baris; {len(self.log)} entri jurnal -> {JOURNAL.name}")
        return False

    def _write_journal(self):
        old = JOURNAL.read_text(encoding="utf-8") if JOURNAL.exists() else ""
        buf = io.StringIO(newline="")
        w = csv.DictWriter(buf, fieldnames=J_FIELDS)
        if not old.strip():
            w.writeheader()
        w.writerows(self.log)
        data = old + buf.getvalue()
        data.encode("utf-8")
        tmp = JOURNAL.with_suffix(".tmp")
        tmp.write_text(data, encoding="utf-8", newline="")
        os.replace(tmp, JOURNAL)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set-category")
    s.add_argument("txn_id"); s.add_argument("category"); s.add_argument("--why", required=True); s.add_argument("--evidence", default="")
    h = sub.add_parser("history"); h.add_argument("n", nargs="?", type=int, default=20)
    a = ap.parse_args()
    if a.cmd == "set-category":
        with Edit(a.why, a.evidence) as e:
            e.set_category(a.txn_id, a.category)
    else:
        if not JOURNAL.exists():
            print("Tiada jurnal lagi.")
            return
        for r in list(csv.DictReader(open(JOURNAL, encoding="utf-8", newline="")))[-a.n:]:
            print(f'{r["when"]} {r["action"]:<12} {r["date"]} RM{r["amount"]:>9} {r["field"]}: {r["old"]} -> {r["new"]} | {r["why"]}')


if __name__ == "__main__":
    main()
