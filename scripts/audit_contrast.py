"""Audit UI dashboard sebenar dlm Edge/Chrome tanpa kepala. Baca sahaja. Tiga varian x 2 tema (Midnight/Light) x 9 page:
  base = EN; ms = Bahasa Melayu (teks lebih panjang/lain); privacy = Hide amounts (kontras teks yg masih nampak + KEBOCORAN amaun tak dikaburkan).
Kontras teks WCAG 2.x (4.5:1; 3:1 teks besar).

  python scripts/audit_contrast.py             # 9 page x 2 tema, saiz desktop (1280px)
  python scripts/audit_contrast.py --mobile    # tambah saiz telefon (400px)
  python scripts/audit_contrast.py --variant privacy      # hanya semak Hide amounts (bocor amaun?)
  # history/yearly/monthly juga diaudit dgn kategori DIPILIH (varian '+cat'; --no-cat utk langkau)
  python scripts/audit_contrast.py --theme light --page profile --verbose
  python scripts/audit_contrast.py --css ".amt .cents{opacity:.4}"   # uji 'bagaimana kalau' (mesti GAGAL)

Cara: pelayan HTTP sementara menyajikan `dashboard/` (bukan nginx) dan menyuntik (1) tema ke localStorage sebelum skrip
halaman jalan, (2) `scripts/audit_contrast.js` selepas dimuat. Keputusan dibaca dari `--dump-dom`. Tiada fail ditulis.
Kod keluar 1 bila ada teks di bawah had (4.5:1; 3:1 utk teks besar) atau pelayar tak dijumpai/ralat.
Kaitan skill dashboard-ui: kontras >= 4.5:1 dlm semua tema. Jalankan selepas ubah warna/opacity/tema/komponen baru."""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ft_paths import ROOT  # noqa: E402
DASH = ROOT / "dashboard"
AUDIT_JS = (Path(__file__).resolve().parent / "audit_contrast.js").read_text(encoding="utf-8")
EXTRA_CSS = ""
HEAD_JS = ""   # JS disuntik awal <head>, sebelum skrip halaman
EXTRA_JS = ""   # uji sendiri: JS disuntik 600ms selepas dimuat, SEBELUM audit (1200ms)
VARIANTS = ["base", "ms", "privacy"]
PAGES = ["index", "history", "yearly", "monthly", "transactions", "profile", "patterns", "map", "tax", "upload"]
THEMES = ["midnight", "light"]
BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser():
    for p in BROWSERS:
        if Path(p).exists():
            return p
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        p = shutil.which(name)
        if p:
            return p
    return None


# What the online server would answer: one typed expense, so the audits also cover the merge and the "Add spending" form.
ENTRIES_REPLY = ('window.FT_ENTRIES=[{"id":"en-20261230120000-audit0","rev":1,"date":"2026-12-30","amount":1,"desc":"Audit","cat":"Lain-lain","pay":"cash"}];'
                 "window.addEventListener('load',function(){setTimeout(function(){var b=document.getElementById('en-add');if(b)b.click()},700)});")


class Server(ThreadingHTTPServer):
    request_queue_size = 128   # several browsers each ask for a page and its shared files at once; the default of 5 refuses some


class Handler(SimpleHTTPRequestHandler):
    """Sajikan dashboard/ + suntik tema (awal <head>) dan skrip audit (hujung <body>) pada .html."""

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(DASH), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/entries.js":
            data = ENTRIES_REPLY.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return None
        if not u.path.endswith(".html"):
            return super().do_GET()
        f = DASH / u.path.lstrip("/")
        if not f.is_file():
            return super().do_GET()
        q = parse_qs(u.query)
        theme = (q.get("theme") or ["midnight"])[0]
        variant = (q.get("variant") or ["base"])[0]
        page = f.read_text(encoding="utf-8")
        if EXTRA_CSS:   # --css: uji "bagaimana kalau" tanpa ubah fail (cth `.cents{opacity:.4}` mesti gagal)
            page = page.replace("</head>", "<style>" + EXTRA_CSS + "</style></head>", 1)
        lang = "ms" if variant == "ms" else "en"
        priv = "1" if variant == "privacy" else "0"
        head = (f"<script>try{{localStorage.setItem('fintrack_defaults','2');localStorage.setItem('fintrack_theme','{theme}');localStorage.setItem('fintrack_lang','{lang}');"
                f"localStorage.setItem('ftPrivacy','{priv}')}}catch(e){{}}</script>")
        if HEAD_JS:   # dipasang SEBELUM skrip halaman (cth pengutip ralat awal utk audit_errors.py)
            head += "<script>" + HEAD_JS + "</script>"
        page = re.sub(r"<head[^>]*>", lambda m: m.group(0) + head, page, count=1, flags=re.I)
        if (q.get("sel") or ["0"])[0] == "1":   # keadaan 'kategori dipilih': graf garis + paksi/titik/tooltip muncul hanya selepas klik
            page = page.replace("</body>", "<script>window.addEventListener('load',function(){setTimeout(function(){var r=document.querySelector('.cat-row');if(r)r.click()},600)});</script></body>", 1)
        if EXTRA_JS:
            page = page.replace("</body>", "<script>window.addEventListener('load',function(){setTimeout(function(){" + EXTRA_JS + "},600)});</script></body>", 1)
        tail = ("<script>window.addEventListener('load',function(){setTimeout(function(){var out;try{out=JSON.stringify(("
                + AUDIT_JS.rstrip().rstrip(";") + "))}catch(e){out=JSON.stringify({error:String(e)})}"
                "var p=document.createElement('pre');p.id='__audit_out';p.textContent=out;document.body.appendChild(p);},1200)});</script>")
        page = page.replace("</body>", tail + "</body>") if "</body>" in page else page + tail
        data = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def audit_one(browser, port, page, theme, variant, width, height, sel=False):
    prof = tempfile.mkdtemp(prefix="ft-audit-")
    variant_tag = variant + ("+cat" if sel else "")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions",
               f"--user-data-dir={prof}", f"--window-size={width},{height}", "--virtual-time-budget=9000", "--dump-dom",
               f"http://127.0.0.1:{port}/{page}.html?theme={theme}&variant={variant}&sel={int(sel)}"]
        m = None
        for _ in range(2):
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            m = re.search(r'<pre id="__audit_out">(.*?)</pre>', r.stdout, re.S)
            if m:
                break
        if not m:
            return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "error": "tiada keputusan (halaman tak siap / pelayar gagal)"}
        data = json.loads(html.unescape(m.group(1)))
        if isinstance(data, dict) and "contrast" in data:   # sahkan varian benar-benar terpakai (bukan lulus palsu)
            if variant == "ms" and data.get("lang") != "ms":
                return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "error": "bahasa ms tak terpakai"}
            if variant == "privacy" and not data.get("privacy"):
                return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "error": "mod privasi tak terpakai"}
        if isinstance(data, dict) and "error" in data:
            return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "error": data["error"]}
        return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "issues": data.get("contrast", []),
                "graphics": data.get("graphics", []), "leaks": data.get("leaks", [])}
    except subprocess.TimeoutExpired:
        return {"page": page, "theme": theme, "variant": variant_tag, "width": width, "error": "tamat masa"}
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mobile", action="store_true", help="tambah saiz telefon 400px")
    ap.add_argument("--theme", choices=THEMES)
    ap.add_argument("--page", choices=PAGES)
    ap.add_argument("--variant", choices=VARIANTS, help="lalai: semua (base, ms, privacy)")
    ap.add_argument("--no-cat", action="store_true", help="langkau keadaan 'kategori dipilih' (history/yearly/monthly, base+privacy)")
    ap.add_argument("--css", default="", help="CSS tambahan disuntik utk uji (tanpa ubah fail)")
    ap.add_argument("--verbose", "-v", action="store_true", help="senarai semua teks yg gagal (lalai: 5 pertama per page)")
    a = ap.parse_args()
    global EXTRA_CSS
    EXTRA_CSS = a.css
    browser = find_browser()
    if not browser:
        print("RALAT: Edge/Chrome tak dijumpai.")
        return 1
    if not (DASH / "index.html").is_file():
        print("RALAT: dashboard/index.html tiada - jalan process_statements.py dulu.")
        return 1
    srv = Server(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    sizes = [(1280, 900)] + ([(400, 900)] if a.mobile else [])
    jobs = [(p, t, v, w, h) for p in ([a.page] if a.page else PAGES) for t in ([a.theme] if a.theme else THEMES)
            for v in ([a.variant] if a.variant else VARIANTS) for (w, h) in sizes]
    if not a.no_cat:   # graf garis kategori (paksi-Y/titik/tooltip) hanya wujud selepas klik baris kategori
        jobs += [(p, t, v, w, h, True) for p in ["history", "yearly", "monthly"] if not a.page or a.page == p
                 for t in ([a.theme] if a.theme else THEMES) for v in ["base", "privacy"] if not a.variant or a.variant == v
                 for (w, h) in sizes]
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda j: audit_one(browser, port, *j), jobs))
    srv.shutdown()
    bad = 0
    for r in results:
        tag = f"{r['page']:<12} {r['theme']:<9} {r['variant']:<12} {r['width']}px"
        if "error" in r:
            print(f"  RALAT  {tag}  {r['error']}")
            bad += 1
            continue
        if not r["issues"] and not r["leaks"] and not r["graphics"]:
            print(f"  lulus  {tag}")
            continue
        bad += 1
        if r["graphics"]:
            print(f"  GAGAL  {tag}  {len(r['graphics'])} grafik bawah 3:1 (WCAG 1.4.11)")
            for g in (r["graphics"] if a.verbose else r["graphics"][:5]):
                print(f"           {g['ratio']}:1 (perlu {g['need']}) {g['what']}  {g['where']}  fg={g['fg']} bg={g['bg']}")
        if r["issues"]:
            print(f"  GAGAL  {tag}  {len(r['issues'])} teks bawah had kontras")
            for i in (r["issues"] if a.verbose else r["issues"][:5]):
                print(f"           {i['ratio']}:1 (perlu {i['need']}) {i['size']:g}px  {i['where']}  \"{i['text']}\"  fg={i['fg']} bg={i['bg']}")
        if r["leaks"]:
            print(f"  BOCOR  {tag}  {len(r['leaks'])} amaun tak dikaburkan dlm mod Hide amounts")
            for k in (r["leaks"] if a.verbose else r["leaks"][:5]):
                print(f"           {k['where']}  \"{k['text']}\"")
    print(f"\n{len(results) - bad}/{len(results)} lulus")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
