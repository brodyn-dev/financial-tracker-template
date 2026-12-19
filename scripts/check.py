"""Satu arahan semak sebelum commit/tutup kerja:  python scripts/check.py [--full]
1) pyflakes (nama tak ditakrif; langkau jika tak dipasang)  2) ujian unittest  3) audit_data
--full tambah: golden parser pada penyata sebenar (lambat ~2 min), semakan amaun (lambat) dan audit kontras UI + audit terjemahan BM (Edge/Chrome tanpa kepala, ~15s + ~10s).
Kod keluar 1 jika mana-mana gagal."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, "-X", "utf8"]


def run(label, cmd, ok_codes=(0,), show_tail=0):
    print(f"\n== {label}")
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout + r.stderr).strip().splitlines()
    for line in (out[-show_tail:] if show_tail else out):
        print("  " + line)
    good = r.returncode in ok_codes
    print(f"  -> {'LULUS' if good else 'GAGAL'}")
    return good


def main():
    full = "--full" in sys.argv
    results = []
    try:
        import pyflakes  # noqa: F401
        scripts = [str(p.relative_to(ROOT)) for p in sorted((ROOT / "scripts").glob("*.py")) if p.name != "process_statements.py"]  # hab eksport semula (nama dinamik)
        r = subprocess.run(PY[:1] + ["-m", "pyflakes"] + scripts, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        bad = [l for l in r.stdout.splitlines() if "undefined name" in l or "syntax" in l.lower() or "redefinition" in l]
        print("\n== pyflakes\n" + "\n".join("  " + l for l in bad) + f"\n  -> {'LULUS' if not bad else 'GAGAL'}")
        results.append(not bad)
    except ImportError:
        print("\n== pyflakes: dilangkau (pip install pyflakes)")
    results.append(run("ujian unittest", PY + ["-m", "unittest", "discover", "-s", "tests"], show_tail=4))
    results.append(run("audit_data", PY + ["scripts/audit_data.py"], show_tail=2))
    if full:
        results.append(run("golden parser", PY + ["scripts/golden.py"], show_tail=8))
        results.append(run("semakan amaun", PY + ["scripts/verify_amounts.py"], show_tail=9))
        results.append(run("audit kontras (Midnight + Light)", PY + ["scripts/audit_contrast.py", "--mobile"], show_tail=12))
        results.append(run("audit terjemahan BM", PY + ["scripts/audit_i18n.py"], show_tail=12))
        results.append(run("ralat JS dashboard", PY + ["scripts/audit_errors.py"], show_tail=12))
    print("\nKEPUTUSAN:", "SEMUA LULUS" if all(results) else "ADA YANG GAGAL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
