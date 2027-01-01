"""Encrypted copy of the whole data folder on another disk (7-Zip, AES-256, file names hidden too).

backup_data.py protects against mistakes: small, frequent, same PC. This one protects against a dead or stolen disk:
it also holds the statements, receipts and tax documents. Set "encrypted_backup_dir" in profile.json to switch it on.

  python scripts/secure_backup.py                   make one now
  python scripts/secure_backup.py copy-password     put the password on the clipboard (never printed)
  python scripts/secure_backup.py check             test that the newest copy opens and is complete

The password is random and made on first use. Windows keeps it readable for this Windows account only, so a new PC
cannot read it: save it in a password manager. Without it the copies cannot be opened by anyone.
To restore: open the .7z in 7-Zip with that password."""
import base64
import ctypes
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from ft_paths import PROFILE, ROOT

KEY = Path.home() / ".financial-tracker" / "backup.key"   # outside the project and OneDrive
KEEP = 4
MAX_AGE = timedelta(days=7)
# Rebuilt by the scripts, or already a copy of something else here.
SKIP = [".venv", ".wrangler", "__pycache__", ".hallmark", "dashboard", "backups", "node_modules"]


class BackupError(Exception):
    pass


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _dpapi(name, data):
    """Windows ties the result to this Windows account (CryptProtectData / CryptUnprotectData)."""
    if os.name != "nt":
        raise BackupError("encrypted backup needs Windows")
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = _Blob(len(data), ctypes.addressof(buf)), _Blob()
    if not getattr(ctypes.windll.crypt32, name)(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):
        raise BackupError("Windows could not read the backup password (other account or PC?)")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.data))


def password():
    if KEY.exists():
        return _dpapi("CryptUnprotectData", base64.b64decode(KEY.read_bytes())).decode("ascii")
    words = "abcdefghijkmnpqrstuvwxyz23456789"   # no 0/o/1/l: it may have to be typed by hand
    new = "-".join("".join(secrets.choice(words) for _ in range(5)) for _ in range(6))   # 150 bits
    KEY.parent.mkdir(parents=True, exist_ok=True)
    with open(KEY, "xb") as f:
        f.write(base64.b64encode(_dpapi("CryptProtectData", new.encode("ascii"))))
    return new


def seven_zip():
    for p in (shutil.which("7z"), r"C:\Program Files\7-Zip\7z.exe"):
        if p and Path(p).exists():
            return p
    raise BackupError("7-Zip is not installed")


def run(*args, cwd=None):
    """The password goes in through stdin, so it never shows in the list of running programs.
    Only "a" takes a bare -p (ask for one); when reading, a bare -p would mean an empty password."""
    ask = ["-p"] if args[0] == "a" else []
    r = subprocess.run([seven_zip(), *args, *ask, "-bd", "-bso0", "-sccUTF-8"], cwd=cwd, input=(password() + "\n") * 2,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise BackupError(f"7-Zip stopped (code {r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def folder():
    return Path(PROFILE["encrypted_backup_dir"]) if PROFILE["encrypted_backup_dir"] else None


def copies():
    d = folder()
    return sorted(d.glob("[0-9]*-[0-9]*.7z")) if d and d.is_dir() else []


def due():
    c = copies()
    return bool(folder()) and (not c or datetime.now() - datetime.strptime(c[-1].stem, "%Y%m%d-%H%M%S") > MAX_AGE)


def make():
    d = folder()
    if not d:
        raise BackupError('set "encrypted_backup_dir" in profile.json first')
    if not Path(d.anchor).exists():
        raise BackupError(f"disk {d.anchor} is not connected")
    d.mkdir(parents=True, exist_ok=True)
    target = d / (datetime.now().strftime("%Y%m%d-%H%M%S") + ".7z")
    tmp = target.with_suffix(".part")
    try:
        run("a", "-t7z", "-mhe=on", "-mx=1", "-ms=off", *[f"-xr!{s}" for s in SKIP], str(tmp), ".", cwd=ROOT)
        run("t", str(tmp))   # read every byte back before it counts as a backup
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    for old in copies()[:-KEEP]:
        old.unlink()
    return target


def main(args):
    if args == ["copy-password"]:
        subprocess.run("clip", input=password(), text=True, check=True, shell=True)
        print("Password copied. Paste it into your password manager now, then copy something else.")
    elif args == ["check"]:
        if not copies():
            raise BackupError("no encrypted backup yet")
        run("t", str(copies()[-1]))
        print(f"OK: {copies()[-1]} opens and every file in it is intact.")
    elif not args:
        t = make()
        print(f"Encrypted backup: {t} ({t.stat().st_size / 1e6:.0f} MB, tested)")
    else:
        raise BackupError("unknown command; see the top of this file")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (BackupError, OSError) as e:
        sys.exit(f"FAILED: {e}")
