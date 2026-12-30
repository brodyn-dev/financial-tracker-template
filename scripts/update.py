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

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "statements" / "raw"
INDEX = ROOT / "receipts" / "index.json"
LEDGER = ROOT / "transactions_master.csv"
LOG = ROOT / "backups" / "last_update.log"
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


def raw_files():
    return sorted(p.name for p in RAW.iterdir() if p.is_file() and p.name != ".gitkeep") if RAW.is_dir() else []


def import_lines(output, names):
    """Lines of process_statements.py worth showing: the ones about the files just handed in, plus warnings/errors."""
    return [ln for ln in output.splitlines()
            if any(n in ln for n in names) or ln.lstrip().startswith(("RALAT", "AMARAN", "SKIP"))]


def left_reason(name):
    if Path(name).suffix.lower() in IMAGES:
        return "image - scripts do not read images; ask Claude or enter it by hand"
    return "unknown or incomplete format - see the message above"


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
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / script)], cwd=ROOT, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    log.append(f"===== {script} (exit {r.returncode})\n{r.stdout}\n{r.stderr}")
    return r


def failed(what, r):
    print(f"\n[FAILED] {what}. No further steps were run.")
    lines = [ln for ln in r.stdout.splitlines() if "RALAT" in ln or "ingest dibatalkan" in ln]
    for ln in lines or r.stderr.strip().splitlines()[-3:]:
        print("   " + ln.strip())
    return 1


def run(log):
    before = raw_files()
    ledger_before = LEDGER.read_bytes() if LEDGER.exists() else b""
    index_before = INDEX.read_bytes() if INDEX.exists() else b""
    print(f"[1/4] Import: {len(before)} file(s) in raw/ ...", flush=True)
    r = step("process_statements.py", log)
    if r.returncode:
        failed("Import", r)
        print("Move the named file out of raw/ and try again, or ask Claude to look at it.")
        return 1
    for ln in import_lines(r.stdout, before):
        print("   " + ln.strip())

    print("[2/4] Organise receipts ...", flush=True)
    r = step("organize_receipts.py", log)
    if r.returncode:
        return failed("Organise receipts", r)

    print("[3/4] Build dashboard ...", flush=True)
    if (INDEX.read_bytes() if INDEX.exists() else b"") != index_before:
        r = step("process_statements.py", log)
        if r.returncode:
            return failed("Build dashboard", r)

    if not LEDGER.exists():   # fresh clone: nothing to audit yet
        print("\nNo transactions yet. Put your statements in statements/raw/ and run this again.")
        return 0

    print("[4/4] Audit ...", flush=True)
    r = step("audit_data.py", log)
    problems = [ln.strip() for ln in r.stdout.splitlines() if ln.lstrip().startswith("RALAT") or "berganda:" in ln]
    if r.returncode and not problems:
        return failed("Audit", r)

    print("\n" + "=" * 60)
    changed = (LEDGER.read_bytes() if LEDGER.exists() else b"") != ledger_before
    print("Ledger: " + ("updated." if changed else "no change."))
    left = raw_files()
    if left:
        print(f"\nNot processed, still in raw/ ({len(left)}):")
        for n in left:
            print(f" - {n}\n     {left_reason(n)}")
    if problems:
        print("\n[NEEDS A LOOK]")
        for ln in problems:
            print(" - " + ln)
        print("Do not delete ledger rows by hand. Ask Claude to check, or restore a backup (backups/).")
    print("\nDONE. Open dashboard/index.html (or refresh http://127.0.0.1:8788 if Docker is running)." if not r.returncode
          else "\nThe dashboard was built, but figures may be wrong until the items above are fixed.")
    return 1 if r.returncode else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    held = lock()
    if held is None:
        print("Another update is already running. Wait for it to finish.")
        return 1
    log = []
    try:
        return run(log)
    finally:
        LOG.parent.mkdir(exist_ok=True)
        LOG.write_text("\n".join(log), encoding="utf-8")
        held.close()


if __name__ == "__main__":
    sys.exit(main())
