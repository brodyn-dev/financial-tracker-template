"""Tangkap skrin dashboard DEMO (port 8790, dari demo_root) ikut saiz telefon 500x1000 @2x -> video/shots/*.png
Interaksi disuntik sbg skrip kecil dlm salinan sementara HTML (dalam folder dashboard demo sahaja)."""
import subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASH = HERE / "demo_root" / "dashboard"
OUT = HERE / "shots"
OUT.mkdir(exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 8790
SHOTS = {
    "overview": ("index.html", ""),
    "overview_cat": ("index.html", "var t=[].filter.call(document.querySelectorAll('button'),function(b){return /Groceries/.test(b.textContent)})[0];"
                     "if(t){t.click();setTimeout(function(){var n=document.getElementById('txn-slot');var m=document.querySelector('main');"
                     "while(n&&n.parentElement&&n!==m){var p=n.parentElement;var s=n.previousElementSibling;while(s){s.style.display='none';s=s.previousElementSibling;}n=p;if(p===m)break;}"
                     "window.scrollTo(0,0);document.documentElement.scrollTop=0;document.body.scrollTop=0;var mm=document.querySelector('main');if(mm)mm.scrollTop=0;},400);}"),
    "overview_list": ("index.html", "var n=[].filter.call(document.querySelectorAll('h2'),function(h){return /Expenses by category/.test(h.textContent)})[0];var m=document.querySelector('main');"
                      "while(n&&n!==m){var p=n.parentElement;var s=n.previousElementSibling;while(s){s.style.display='none';s=s.previousElementSibling;}n=p;}"
                      "window.scrollTo(0,0);document.documentElement.scrollTop=0;"),
    "txn_empty": ("transactions.html", ""),
    "txn_q": ("transactions.html?q=7-e", ""),
    "profile": ("profile.html", ""),
    "tax": ("tax.html", ""),
    "patterns": ("patterns.html", ""),
    "yearly": ("yearly.html", ""),
    "privacy": ("index.html", "document.documentElement.classList.add('privacy');"),
}
import os
ONLY=os.environ.get("ONLY")
for name, (page, js) in SHOTS.items():
    if ONLY and name!=ONLY: continue
    src = page.split("?")[0]
    html = (DASH / src).read_text(encoding="utf-8")
    tmp = DASH / f"_s_{name}.html"
    if js:
        inj = "<script>window.addEventListener('load',function(){setTimeout(function(){" + js + "},500)});</script>"
        html = html.replace("</body>", inj + "</body>")
    tmp.write_text(html, encoding="utf-8")
    url = f"http://127.0.0.1:{PORT}/{tmp.name}" + ("?" + page.split("?")[1] if "?" in page else "")
    subprocess.run([EDGE, "--headless=new", "--user-data-dir=" + tempfile.mkdtemp(prefix="edge-shot-"), "--disable-gpu", "--hide-scrollbars", "--window-size=500,1000",
                    "--force-device-scale-factor=2", "--virtual-time-budget=8000", f"--screenshot={OUT / (name + '.png')}", url],
                   capture_output=True, timeout=90)
    tmp.unlink()
    print(name, (OUT / (name + ".png")).exists())
