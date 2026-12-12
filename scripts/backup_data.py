"""Sandaran data kewangan yg TIDAK ada dlm git (gitignored): ledger, net worth, tax history, tanda resit, payslip.
Salin ke backups/<tarikh-masa>/, simpan 10 terbaru sahaja. Dipanggil di AWAL process_statements.main()
(= keadaan sebelum sebarang perubahan). Boleh jalan sendiri: python scripts/backup_data.py"""
import os
import shutil
import stat
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "transactions_master.csv", "net_worth_snapshot.json", "tax_history.json",
    "payslip_deductions.csv", "payslip_deductions_manual.csv",
    "receipt_data/receipts.json", "receipts/index.json", "receipts/manual_links.json", "categories.json",
]
KEEP = 10


def backup_data(root=ROOT):
    dest = root / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S")
    copied = 0
    for rel in FILES:
        src = root / rel
        if src.is_file() and src.stat().st_size > 0:   # jangan sandar fail kosong/rosak sbg "sandaran"
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)
            copied += 1
    old = sorted(p for p in (root / "backups").glob("*") if p.is_dir())
    for p in old[:-KEEP]:
        _padam(p)
    return dest, copied


def _padam(p):
    """Padam folder sandaran lama. Windows/OneDrive sering tolak (atribut baca-sahaja): chmod + cuba semula.
    Jangan ignore_errors senyap (pernah 200+ sandaran terkumpul sebab gagal senyap) - lapor kalau masih gagal."""
    def _fix(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    try:
        shutil.rmtree(p, onexc=_fix)
    except Exception as e:  # noqa: BLE001
        print(f"AMARAN sandaran lama tak dapat dipadam: {p.name} ({type(e).__name__}: {e})")


if __name__ == "__main__":
    d, n = backup_data()
    print(f"Sandaran: {n} fail -> {d}")
