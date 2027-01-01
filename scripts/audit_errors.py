"""Ujian ralat JavaScript pada dashboard sebenar (Edge/Chrome tanpa kepala). Baca sahaja.

  python scripts/audit_errors.py              # 9 page x (EN, BM, privasi) desktop + 9 page telefon
  python scripts/audit_errors.py --page index -v
  python scripts/audit_errors.py --selftest   # suntik 1 ralat sengaja; mesti GAGAL

Kenapa: `check.py` (pyflakes/ujian/audit) tidak menjalankan JS dashboard; ralat seperti `idx is not defined` (Round 176) lulus senyap
tetapi merosakkan page. Skrip ini memasang pengutip ralat SEBELUM skrip halaman (window.onerror termasuk ralat sintaks & sumber gagal dimuat,
unhandledrejection, console.error), memuatkan page, lalu mengklik kawalan utama (chip tempoh, baris kategori, pilihan bulan/tahun, susun jadual,
togol privasi/bahasa/tema) supaya laluan interaksi pun tercetus. Kod keluar 1 bila ada ralat."""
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

HEAD_JS = r"""
window.__ftErr = [];
window.addEventListener('error', function (e) {
  var t = e.target;
  if (t && t !== window && t.tagName) window.__ftErr.push('SUMBER GAGAL ' + t.tagName + ' ' + (t.src || t.href || ''));
  else window.__ftErr.push((e.message || 'error') + '  @' + String(e.filename || '').split('/').pop() + ':' + e.lineno);
}, true);
window.addEventListener('unhandledrejection', function (e) { window.__ftErr.push('REJECT ' + String((e.reason && e.reason.stack) || e.reason)); });
var __ce = console.error;
console.error = function () { window.__ftErr.push('console.error ' + [].slice.call(arguments).join(' ').slice(0, 200)); __ce.apply(console, arguments); };
"""

INTERACT_JS = r"""
(function () {
  function c(el) { try { if (el) el.click(); } catch (e) {} }
  document.querySelectorAll('button.chip').forEach(c);   // link chips and rows would leave the page
  var rows = document.querySelectorAll('button.cat-row');
  for (var i = 0; i < Math.min(3, rows.length); i++) c(rows[i]);
  c(document.getElementById('txn-back'));
  document.querySelectorAll('select').forEach(function (s) {
    if (s.options.length > 1) { s.selectedIndex = 1; s.dispatchEvent(new Event('change', { bubbles: true })); }
  });
  document.querySelectorAll('th[tabindex]').forEach(function (t, i) { if (i < 4) c(t); });
  document.querySelectorAll('.tx-open').forEach(function (t, i) { if (i < 3) c(t); });
  ['tx-fbtn', 'tx-clear', 'nav-more', 'more-x'].forEach(function (i) { c(document.getElementById(i)); });
  c(document.getElementById('privacy-btn')); c(document.getElementById('privacy-btn'));
  ['ms', 'en'].forEach(function (l) { c(document.querySelector('.lang-btn[data-lang="' + l + '"]')); });
  ['light', 'midnight'].forEach(function (t) { c(document.querySelector('.theme-btn[data-theme-choice="' + t + '"]')); });
})();
"""

READ_JS = "(function(){var e=window.__ftErr||[];return {lang:window.FT_LANG,n:e.length,errors:e.slice(0,15),controls:document.querySelectorAll('.chip,.cat-row,select,th[tabindex]').length};})();"


def run_one(browser, port, page, variant, width):
    prof = tempfile.mkdtemp(prefix="ft-err-")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions",
               f"--user-data-dir={prof}", f"--window-size={width},900", "--virtual-time-budget=9000", "--dump-dom",
               f"http://127.0.0.1:{port}/{page}.html?theme=midnight&variant={variant}"]
        m = None
        for _ in range(2):
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            m = re.search(r'<pre id="__audit_out">(.*?)</pre>', r.stdout, re.S)
            if m:
                break
        base = {"page": page, "variant": variant, "width": width}
        if not m:
            return {**base, "error": "tiada keputusan (page tak siap / pelayar gagal)"}
        d = json.loads(html.unescape(m.group(1)))
        if isinstance(d, dict) and d.get("error"):
            return {**base, "error": d["error"]}
        return {**base, **d}
    except subprocess.TimeoutExpired:
        return {"page": page, "variant": variant, "width": width, "error": "tamat masa"}
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--page", choices=ac.PAGES)
    ap.add_argument("--selftest", action="store_true", help="suntik ralat sengaja; audit mesti melaporkannya")
    ap.add_argument("--verbose", "-v", action="store_true")
    a = ap.parse_args()
    ac.HEAD_JS = HEAD_JS
    ac.AUDIT_JS = READ_JS
    ac.EXTRA_JS = INTERACT_JS + ("setTimeout(function(){throw new Error('selftest: ralat sengaja')},0);" if a.selftest else "")
    browser = ac.find_browser()
    if not browser or not (ac.DASH / "index.html").is_file():
        print("RALAT: Edge/Chrome tak dijumpai atau dashboard/ belum dijana.")
        return 1
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ac.Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pages = [a.page] if a.page else ac.PAGES
    jobs = [(p, v, 1280) for p in pages for v in ("base", "ms", "privacy")] + [(p, "base", 400) for p in pages]
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda j: run_one(browser, port, *j), jobs))
    srv.shutdown()
    bad = 0
    for r in results:
        tag = f"{r['page']:<13} {r['variant']:<8} {r['width']}px"
        if "error" in r:
            print(f"  RALAT  {tag}  {r['error']}")
            bad += 1
        elif r["n"]:
            bad += 1
            print(f"  GAGAL  {tag}  {r['n']} ralat JS")
            for e in (r["errors"] if a.verbose else r["errors"][:3]):
                print(f"           {e}")
        else:
            if a.verbose:
                print(f"  lulus  {tag}  ({r['controls']} kawalan diuji)")
            else:
                print(f"  lulus  {tag}")
    print(f"\n{len(results) - bad}/{len(results)} lulus")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
