"""Sandaran data kewangan yg TIDAK ada dlm git (gitignored): ledger, net worth, tax history, tanda resit, payslip.
Salin ke backups/<tarikh-masa>/, simpan 10 terbaru sahaja. Dipanggil di AWAL process_statements.main()
(= keadaan sebelum sebarang perubahan). Boleh jalan sendiri: python scripts/backup_data.py"""
import os
import shutil
import stat
import zipfile
from datetime import datetime
from pathlib import Path

from ft_paths import PROFILE, ROOT  # noqa: E402
FILES = [
    "transactions_master.csv", "net_worth_snapshot.json", "net_worth_history.json", "tax_history.json",
    "payslip_deductions.csv", "payslip_deductions_manual.csv",
    "receipt_data/receipts.json", "receipt_data/budgets.json", "receipts/index.json", "receipts/manual_links.json", "receipts/verified_manual.json",
    "categories.json", "ledger_changes.csv", "statements/parsed/manual-entries.jsonl",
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
    try:   # sandaran KEDUA di luar folder projek (zip) - selamatkan dari kesilapan yg merebak melalui OneDrive/sync
        offsite_backup(root, dest.name)
    except Exception as e:  # noqa: BLE001  (gagal sandar luar tak patut henti kerja; lapor jelas)
        print(f"AMARAN sandaran luar gagal: {type(e).__name__}: {e}")
    return dest, copied


def offsite_dir():
    """Folder sandaran luar: env FT_OFFSITE_DIR, atau ~/<offsite_dir dlm profile.json> (di luar projek & OneDrive projek)."""
    return Path(os.environ.get("FT_OFFSITE_DIR") or Path.home() / PROFILE["offsite_dir"])


def offsite_backup(root, stamp):
    """Zip fail data (FILES) ke offsite_dir()/<stamp>.zip, simpan KEEP terkini. Tulis ke .tmp dulu kemudian os.replace.
    Data kekal LOKAL (mesin ini sahaja), tiada muat naik."""
    out = offsite_dir()
    out.mkdir(parents=True, exist_ok=True)
    target, tmp = out / f"{stamp}.zip", out / f"{stamp}.zip.tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in FILES:
            src = root / rel
            if src.is_file() and src.stat().st_size > 0:
                z.write(src, rel)
    with zipfile.ZipFile(tmp) as z:       # sahkan zip boleh dibaca sebelum dikira sandaran
        bad = z.testzip()
        if bad:
            raise OSError(f"zip rosak: {bad}")
    os.replace(tmp, target)
    for p in sorted(out.glob("[0-9]*-[0-9]*.zip"))[:-KEEP]:   # hanya sandaran bertarikh; arkib lain (redundant-*.zip) tak disentuh
        p.unlink()
    return target


def restore_from_zip(zip_path, root=ROOT, only=None):
    """Pulihkan fail dari zip ke root (tulis selamat .tmp + os.replace). `only` = senarai laluan relatif (lalai semua).
    Sandar keadaan semasa dulu (backup_data) - jangan terus timpa."""
    backup_data(root)
    done = []
    with zipfile.ZipFile(zip_path) as z:
        for rel in (only or z.namelist()):
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".tmp")
            tmp.write_bytes(z.read(rel))
            os.replace(tmp, dest)
            done.append(rel)
    return done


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
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "restore":   # python scripts/backup_data.py restore <zip> [laluan ...]
        print("Dipulihkan:", restore_from_zip(Path(sys.argv[2]), only=sys.argv[3:] or None))
    else:
        d, n = backup_data()
        print(f"Sandaran: {n} fail -> {d}; sandaran luar: {offsite_dir()}")
