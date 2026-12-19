"""Audit terjemahan BM yang tertinggal pada dashboard sebenar (Edge/Chrome tanpa kepala, mod BM). Baca sahaja.

  python scripts/audit_i18n.py                 # 9 page
  python scripts/audit_i18n.py --page tax -v   # satu page, senarai penuh

Tiga semakan (lihat scripts/audit_i18n.js): kamus FT_I18N (kunci ms tiada / nilai sama), HTML statik ([data-i18n] tanpa data-ms),
dan runtime (teks kelihatan yg sama dlm paparan EN & BM dan mengandungi perkataan Inggeris lazim). Data pengguna dikecualikan.
Runtime ialah HEURISTIK: boleh ada positif palsu (nama produk, istilah teknikal sengaja tak diterjemah) - semak sebelum betulkan.
Kod keluar 1 bila ada dapatan kamus/statik (pasti) ATAU runtime (heuristik)."""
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
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_contrast as ac  # noqa: E402  (guna semula pelayan sementara + suntikan)

ac.AUDIT_JS = (Path(__file__).resolve().parent / "audit_i18n.js").read_text(encoding="utf-8")


def run_one(browser, port, page):
    prof = tempfile.mkdtemp(prefix="ft-i18n-")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions",
               f"--user-data-dir={prof}", "--window-size=1280,900", "--virtual-time-budget=9000", "--dump-dom",
               f"http://127.0.0.1:{port}/{page}.html?theme=midnight&variant=ms"]
        m = None
        for _ in range(2):
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            m = re.search(r'<pre id="__audit_out">(.*?)</pre>', r.stdout, re.S)
            if m:
                break
        if not m:
            return {"page": page, "error": "tiada keputusan"}
        d = json.loads(html.unescape(m.group(1)))
        if d.get("lang") != "ms":
            return {"page": page, "error": "mod BM tak terpakai"}
        d["page"] = page
        return d
    except subprocess.TimeoutExpired:
        return {"page": page, "error": "tamat masa"}
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--page", choices=ac.PAGES)
    ap.add_argument("--selftest", action="store_true", help="suntik 3 terjemahan rosak & sahkan audit menangkapnya (mesti GAGAL)")
    ap.add_argument("--verbose", "-v", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        ac.EXTRA_JS = ("var k=Object.keys(window.FT_I18N.en)[0];delete window.FT_I18N.ms[k];"
                       "var p=document.createElement('p');p.textContent='Your spending was higher than last month';(document.querySelector('main')||document.body).appendChild(p);"
                       "var s=document.createElement('span');s.setAttribute('data-i18n','');s.dataset.en='Total income for this year';s.textContent='Total income for this year';(document.querySelector('main')||document.body).appendChild(s);")
    browser = ac.find_browser()
    if not browser or not (ac.DASH / "index.html").is_file():
        print("RALAT: Edge/Chrome tak dijumpai atau dashboard/ belum dijana.")
        return 1
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ac.Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pages = [a.page] if a.page else ac.PAGES
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda p: run_one(browser, port, p), pages))
    srv.shutdown()
    bad = 0
    seen_dict = set()
    for r in results:
        if "error" in r:
            print(f"  RALAT  {r['page']:<13} {r['error']}")
            bad += 1
            continue
        dict_new = [x for x in r["dict"] if x not in seen_dict]   # kamus sama pada setiap page: papar sekali
        seen_dict.update(r["dict"])
        if a.verbose:
            print(f"  [{r['page']}] statistik: {r.get('stats')}")
        n = len(dict_new) + len(r["static"]) + len(r["runtime"])
        if not n:
            print(f"  lulus  {r['page']}")
            continue
        bad += 1
        print(f"  GAGAL  {r['page']:<13} kamus {len(dict_new)} | statik {len(r['static'])} | runtime {len(r['runtime'])}")
        lim = None if a.verbose else 8
        for x in dict_new[:lim]:
            print(f"           [kamus]   {x}")
        for x in r["static"][:lim]:
            print(f"           [statik]  {x}")
        for x in r["runtime"][:lim]:
            print(f"           [runtime] {x['where']}  \"{x['text']}\"")
    cats = sorted({c for r in results if "cats" in r for c in r["cats"]})
    if cats:   # maklumat sahaja (bukan kegagalan): nama kategori yg sama dlm EN & BM = nama asal dlm categories.json
        print(f"\n  info: {len(cats)} nama kategori Inggeris kekal dlm mod BM (nama asal categories.json): " + ", ".join(cats))
    print(f"\n{len(results) - bad}/{len(results)} page tiada dapatan")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
