"""One click: import documents in statements/raw/ -> organise receipts -> build the dashboard -> audit.
Run by `Update Dashboard.bat` (double-click) or: python scripts/update.py

Order matters: receipts imported just now only get linked by organize_receipts.py AFTER the import, so the
dashboard is rendered again when the receipt index changed. Every step runs the normal script; nothing here
writes the ledger. Full output of the last run: backups/last_update.log (gitignored)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import cloud_sync
import secure_backup

from ft_paths import CODE, PROFILE, ROOT

LANG = PROFILE["language"]
RAW = ROOT / "statements" / "raw"
INDEX = ROOT / "receipts" / "index.json"
LEDGER = ROOT / "transactions_master.csv"
LOG = ROOT / "backups" / "last_update.log"
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


def say(en, ms):
    return ms if LANG == "ms" else en


def raw_files():
    return sorted(p.name for p in RAW.iterdir() if p.is_file() and p.name != ".gitkeep") if RAW.is_dir() else []


def import_lines(output, names):
    """Lines of process_statements.py worth showing: the ones about the files just handed in, plus warnings/errors."""
    return [ln for ln in output.splitlines()
            if any(n in ln for n in names) or ln.lstrip().startswith(("RALAT", "AMARAN", "SKIP"))]


def left_reason(name):
    if Path(name).suffix.lower() in IMAGES:
        return say("image - scripts do not read images; ask Claude or enter it by hand",
            "gambar - skrip tak baca gambar; perlu Claude atau taip sendiri")
    return say("unknown or incomplete format - see the message above",
            "format tak dikenali atau tak lengkap - rujuk mesej di atas")


def lock():
    """Two double-clicks must not import at once. The OS frees the lock when this process ends, even on a crash."""
    f = open(Path(tempfile.gettempdir()) / "financial-tracker-update.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def step(script, log):
    r = subprocess.run([sys.executable, "-X", "utf8", str(CODE / "scripts" / script)], cwd=ROOT, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    log.append(f"===== {script} (kod {r.returncode})\n{r.stdout}\n{r.stderr}")
    return r


def failed(what, r):
    print(say(f"\n[FAILED] {what}. No further steps were run.", f"\n[GAGAL] {what}. Tiada langkah seterusnya dijalankan."))
    lines = [ln for ln in r.stdout.splitlines() if "RALAT" in ln or "ingest dibatalkan" in ln]
    for ln in lines or r.stderr.strip().splitlines()[-3:]:
        print("   " + ln.strip())
    return 1


def collect():
    """Bring in files uploaded from a phone. Offline is not a reason to stop: they stay online until next time."""
    print(say("[Cloudflare] Collect uploaded files ...", "[Cloudflare] Ambil fail yang dimuat naik ..."), flush=True)
    try:
        for p in cloud_sync.pull():
            print(f"   {p.name}")
    except (cloud_sync.CloudError, ValueError, OSError) as e:
        print(say(f"   WARNING: could not collect them, continuing without. {e}",
            f"   AMARAN: tak dapat ambil, diteruskan tanpa fail itu. {e}"))


def publish():
    print(say("\n[Cloudflare] Publish dashboard ...", "\n[Cloudflare] Hantar dashboard ..."), flush=True)
    try:
        cloud_sync.push()
    except (cloud_sync.CloudError, ValueError, OSError) as e:
        print(say(f"[FAILED] The dashboard on this PC is up to date, but the online copy is still the old one. {e}",
            f"[GAGAL] Dashboard di PC dah dikemas kini, tapi versi dalam talian masih yang lama. {e}"))
        return 1
    print(say("   Online dashboard updated.", "   Dashboard dalam talian dikemas kini."))
    return 0


def weekly_backup():
    """Encrypted copy on another disk, once a week. A missing disk is a warning, not a reason to fail the update."""
    if not secure_backup.due():
        return
    print(say("\n[Backup] Encrypted copy on the other disk ...", "\n[Sandaran] Salinan bersulit ke cakera lain ..."), flush=True)
    try:
        print(f"   {secure_backup.make()}")
    except (secure_backup.BackupError, OSError) as e:
        print(say(f"   WARNING: no encrypted backup was made. {e}", f"   AMARAN: sandaran bersulit tak dibuat. {e}"))


def run(log):
    online = cloud_sync.configured()
    if online:
        collect()
    before = raw_files()
    ledger_before = LEDGER.read_bytes() if LEDGER.exists() else b""
    index_before = INDEX.read_bytes() if INDEX.exists() else b""
    print(say(f"[1/4] Import: {len(before)} file(s) in raw/ ...", f"[1/4] Import: {len(before)} fail dalam raw/ ..."), flush=True)
    r = step("process_statements.py", log)
    if r.returncode:
        failed("Import", r)
        print(say("Move the named file out of raw/ and try again, or ask Claude to look at it.",
            "Pindahkan fail yang disebut keluar dari raw/ dan cuba lagi, atau minta Claude semak."))
        return 1
    for ln in import_lines(r.stdout, before):
        print("   " + ln.strip())

    print(say("[2/4] Organise receipts ...", "[2/4] Susun resit ..."), flush=True)
    r = step("organize_receipts.py", log)
    if r.returncode:
        return failed(say("Organise receipts", "Susun resit"), r)

    print(say("[3/4] Build dashboard ...", "[3/4] Jana dashboard ..."), flush=True)
    if (INDEX.read_bytes() if INDEX.exists() else b"") != index_before:
        r = step("process_statements.py", log)
        if r.returncode:
            return failed(say("Build dashboard", "Jana dashboard"), r)

    if not LEDGER.exists():   # fresh clone: nothing to audit yet
        print(say("\nNo transactions yet. Put your statements in statements/raw/ and run this again.",
            "\nBelum ada transaksi. Letak penyata dalam statements/raw/ dan jalankan semula."))
        return 0

    print("[4/4] Audit ...", flush=True)
    r = step("audit_data.py", log)
    problems = [ln.strip() for ln in r.stdout.splitlines() if ln.lstrip().startswith("RALAT") or "berganda:" in ln]
    if r.returncode and not problems:
        return failed("Audit", r)

    print("\n" + "=" * 60)
    changed = (LEDGER.read_bytes() if LEDGER.exists() else b"") != ledger_before
    print("Ledger: " + (say("updated." if changed else "no change.", "dikemas kini." if changed else "tiada perubahan.")))
    left = raw_files()
    if left:
        print(say(f"\nNot processed, still in raw/ ({len(left)}):", f"\nBelum diproses, masih dalam raw/ ({len(left)}):"))
        for n in left:
            print(f" - {n}\n     {left_reason(n)}")
    if problems:
        print(say("\n[NEEDS A LOOK]", "\n[PERLU DISEMAK]"))
        for ln in problems:
            print(" - " + ln)
        print(say("Do not delete ledger rows by hand. Ask Claude to check, or restore a backup (backups/).",
            "Jangan padam sendiri dalam ledger. Minta Claude semak, atau pulihkan sandaran (backups/)."))
    print(say("\nDONE. Open dashboard/index.html (or refresh http://127.0.0.1:8788 if Docker is running).",
              "\nSIAP. Refresh dashboard: http://127.0.0.1:8788") if not r.returncode
          else say("\nThe dashboard was built, but figures may be wrong until the items above are fixed.",
                   "\nDashboard dah dijana, tapi angka mungkin salah sehingga perkara di atas dibaiki."))
    if online and r.returncode:
        print(say("The online copy was NOT updated because the audit failed.",
            "Versi dalam talian TAK dikemas kini sebab audit gagal."))
    if r.returncode:
        return 1
    return publish() if online else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    held = lock()
    if held is None:
        print(say("Another update is already running. Wait for it to finish.", "Update lain sedang berjalan. Tunggu ia siap dulu."))
        return 1
    log = []
    try:
        code = run(log)
        weekly_backup()
        return code
    finally:
        LOG.parent.mkdir(exist_ok=True)
        LOG.write_text("\n".join(log), encoding="utf-8")
        held.close()


if __name__ == "__main__":
    sys.exit(main())
