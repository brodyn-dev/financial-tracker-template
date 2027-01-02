"""Hantar dashboard ke Cloudflare (boleh dibuka tanpa PC) dan ambil fail yang menunggu di sana.

  python scripts/cloud_sync.py pull   # upload -> statements/raw, belanja ditaip -> entries/, cadangan -> suggestions/, tanda resit + bajet -> receipt_data/
  python scripts/cloud_sync.py push   # hantar dashboard/ (senarai fail dibenarkan sahaja)

update.py runs both once Cloudflare is set up (deploy/cloudflare/README.md). Receipt files, the ledger and the
statements are never sent: push copies an allow-list out of dashboard/ and nothing else. The one exception is opt-in:
with "online_receipts": true in profile.json, receipts that pass receipts_online.py are sent too."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import ft_entries
import receipts_online
from ft_core import own_account_re
from ft_paths import PROFILE, ROOT  # noqa: E402
CONFIG = ROOT / "deploy" / "cloudflare" / "wrangler.jsonc"
DASH = ROOT / "dashboard"
RAW = ROOT / "statements" / "raw"
SUGG = ROOT / "suggestions"
TICKS = ROOT / "receipt_data" / "receipts.json"
WRANGLER = "wrangler@4.177.0"   # pinned; test before raising

PAGES = ("index", "monthly", "yearly", "history", "transactions", "profile", "patterns", "map", "tax", "upload")
FILES = tuple(f"{p}.html" for p in PAGES) + ("manifest.webmanifest", "sw.js", "icon-192.png", "icon-512.png", "icon-maskable-512.png")
FOLDERS = ("assets", "fonts", "vendor")
# Same names the Worker accepts. Checked again here because they become file names on this PC.
UPLOAD_RE = re.compile(r"upload/([A-Za-z0-9_-][A-Za-z0-9._-]{0,149}\.(?:pdf|jpe?g|png|csv|xlsx|heic|webp))", re.I)
SUGGEST_RE = re.compile(r"suggest/(sg-\d{8}-\d{6}-[A-Za-z0-9]{4,10}\.json)")
ENTRY_RE = re.compile(r"entry/(en-\d{14}-[a-z0-9]{6})\.(\d{13})")
IC_RE = re.compile(r"(?<!\d)\d{6}-\d{2}-\d{4}(?!\d)")


class CloudError(Exception):
    pass


def config():
    text = "\n".join(ln for ln in CONFIG.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("//"))
    return json.loads(text)


def configured():
    if not CONFIG.exists():
        return False
    c = config()
    return bool(c["vars"]["TEAM_DOMAIN"] and c["vars"]["POLICY_AUD"] and c["kv_namespaces"][0]["id"])


def wrangler(*args):
    """Run Cloudflare's CLI and return raw stdout (bytes: uploads are binary)."""
    npx = shutil.which("npx")
    if not npx:
        raise CloudError("npx (Node.js) tak dijumpai")
    env = {**os.environ, "WRANGLER_SEND_METRICS": "false", "WRANGLER_HIDE_BANNER": "true"}
    r = subprocess.run([npx, "--yes", WRANGLER, *args, "--config", str(CONFIG)], cwd=tempfile.gettempdir(), env=env,
                       stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode:
        raise CloudError((r.stderr or r.stdout).decode("utf-8", "replace").strip()[-600:])
    return r.stdout


def kv(action, *args):
    return wrangler("kv", "key", action, *args, "--binding", "INBOX", "--remote")


def write_new(folder, name, data):
    """Write without ever replacing a file: a taken name gets _2, _3, ... Returns the path, verified on disk."""
    folder.mkdir(parents=True, exist_ok=True)
    stem, ext = os.path.splitext(name)
    path, n = folder / name, 1
    while path.exists():
        n += 1
        path = folder / f"{stem}_{n}{ext}"
    tmp = folder / (path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    if path.read_bytes() != data:
        raise CloudError(f"{path.name} tak sama selepas ditulis")
    return path


def pull_entries(keys):
    """Copy typed spending that is not in the ledger yet to entries/. It stays online until push() has published it."""
    done, n = {ft_entries.key(o) for o in ft_entries.logged()}, 0
    for k in keys:
        m = ENTRY_RE.fullmatch(k["name"])
        path = m and ft_entries.INBOX / f"{m[1]}.{m[2]}.json"
        if not m or f"{m[1]}.{m[2]}" in done or path.exists():
            continue
        op = {**(k.get("metadata") or json.loads(kv("get", k["name"]))), "id": m[1], "rev": int(m[2])}
        write_new(ft_entries.INBOX, path.name, json.dumps(op, ensure_ascii=False).encode("utf-8"))
        n += 1
    if n:
        print(f"   {n} belanja ditaip diambil.")


def clear_entries():
    """Remove typed spending online once the published pages contain it (logged, and no longer waiting in entries/)."""
    done = {ft_entries.key(o) for o in ft_entries.logged()} - {ft_entries.key(o) for _, o in ft_entries.pending()}
    names = [k["name"] for k in json.loads(kv("list", "--prefix", "entry/")) if k["name"][6:] in done] if done else []
    if names:
        with tempfile.TemporaryDirectory(prefix="ft-keys-") as t:
            f = Path(t) / "keys.json"
            f.write_text(json.dumps(names), encoding="utf-8")
            wrangler("kv", "bulk", "delete", str(f), "--binding", "INBOX", "--remote", "--force")


def pull():
    """Collect the online inbox. A file is removed online only after its copy here is verified."""
    got, keys = [], json.loads(kv("list"))
    pull_entries(keys)
    for name in [k["name"] for k in keys]:
        up, sg = UPLOAD_RE.fullmatch(name), SUGGEST_RE.fullmatch(name)
        if name in ("receipts.json", "budgets.json"):   # stay online; the copy here is for backups
            data = kv("get", name)
            if not isinstance(json.loads(data), dict):
                raise CloudError(f"{name} dalam talian bukan format yang betul")
            path = TICKS.with_name(name)
            path.parent.mkdir(exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
        elif up or sg:
            path = write_new(RAW if up else SUGG, (up or sg).group(1), kv("get", name))
            kv("delete", name)
            got.append(path)
        elif not ENTRY_RE.fullmatch(name):
            print(f"   AMARAN: {name!r} dalam peti masuk dilangkau (nama tak dikenali)")
    return got


def build(dest):
    """Copy the allow-listed dashboard files to dest."""
    accounts = own_account_re()
    for name in FILES:
        src = DASH / name
        if not src.exists():
            raise CloudError(f"dashboard/{name} tiada; jana dashboard dulu")
        if name.endswith(".html"):
            text = src.read_text(encoding="utf-8")
            if IC_RE.search(text):
                raise CloudError(f"dashboard/{name} ada corak nombor IC; tiada apa-apa dihantar")
            if accounts and accounts.search(text):
                raise CloudError(f"dashboard/{name} ada nombor akaun penuh; tiada apa-apa dihantar")
            lost = [a for a in re.findall(r'"(assets/[^"]+)"', text) if not (DASH / a).is_file()]
            if lost:
                raise CloudError(f"dashboard/{name} perlukan {lost[0]} yang tiada; jana dashboard semula")
        shutil.copyfile(src, dest / name)
    for name in FOLDERS:
        if (DASH / name).is_dir():
            shutil.copytree(DASH / name, dest / name)


def add_receipts(dest):
    """Copy the receipts that may go online. Each deploy replaces the whole set, so turning this off removes them."""
    if not PROFILE["online_receipts"]:
        return
    ok, held = receipts_online.select(lambda s: print(s, flush=True))
    for f in ok:
        (dest / "receipts" / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(receipts_online.RECEIPTS / f, dest / "receipts" / f)
    print(f"   Resit: {len(ok)} dalam talian, {len(held)} kekal di PC (senarai: receipts_online.py).")


def push():
    if not configured():
        raise CloudError("login Cloudflare belum disediakan (deploy/cloudflare/README.md); tiada apa-apa dihantar")
    with tempfile.TemporaryDirectory(prefix="ft-site-") as t:
        build(Path(t))
        add_receipts(Path(t))
        wrangler("deploy", "--assets", t)
    try:   # the site is already right: pages skip records they contain
        clear_entries()
    except (CloudError, ValueError, OSError) as e:
        print(f"   AMARAN: belanja ditaip belum dikosongkan dalam talian, dicuba lagi nanti. {e}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cmd = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        if cmd == "pull":
            got = pull()
            print(f"{len(got)} fail diambil." + "".join(f"\n - {p.relative_to(ROOT)}" for p in got))
        elif cmd == "push":
            push()
            print("Dashboard dihantar: https://" + config()["routes"][0]["pattern"].removesuffix("/*"))
        else:
            print(__doc__)
            return 2
    except (CloudError, ValueError, OSError) as e:
        print(f"RALAT: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
