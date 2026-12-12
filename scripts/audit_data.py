"""Audit kesihatan data (BACA SAHAJA - tak ubah apa-apa). Jalan: python -X utf8 scripts/audit_data.py

Semak: integriti ledger, kategori vs categories.json / terjemahan EN, rujukan source_file, pautan resit
(index.json / manual_links.json), salinan yatim dalam receipts/, fail parsed/ tanpa rujukan, sandaran.
Keluar kod 1 kalau ada RALAT (data rosak); AMARAN = perlu perhatian tapi tak menghalang.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ERR, WARN = [], []


def files(d):
    """Senarai fail dlm folder; kosong kalau folder belum wujud (cth clone baru)."""
    return [p for p in d.iterdir() if p.is_file()] if d.is_dir() else []


def jload(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def err(msg):
    ERR.append(msg)
    print("  RALAT  ", msg)


def warn(msg):
    WARN.append(msg)
    print("  AMARAN ", msg)


def ok(msg):
    print("  ok     ", msg)


def main():
    d = pd.read_csv(ROOT / "transactions_master.csv", dtype=str, keep_default_na=False)
    for c in ("money_in", "money_out", "amount_signed"):
        d[c + "_f"] = pd.to_numeric(d[c], errors="coerce")
    print(f"== Ledger: {len(d)} baris ==")
    n = d.txn_id.duplicated().sum()
    err(f"txn_id duplikat: {n}") if n else ok("txn_id unik")
    n = ((d.amount_signed_f - (d.money_in_f - d.money_out_f)).abs() > 0.011).sum()
    err(f"amount_signed tak sepadan in-out: {n}") if n else ok("amount_signed = in - out")
    n = pd.to_datetime(d.date, errors="coerce").isna().sum()
    err(f"tarikh tak sah: {n}") if n else ok("semua tarikh sah")
    n = ((d.money_in_f > 0) & (d.money_out_f > 0)).sum()
    err(f"baris ada money_in DAN money_out: {n}") if n else ok("tiada baris in+out serentak")
    a = ((d.category == "Pindahan Akaun Sendiri") & (d.is_self_transfer != "True")).sum()
    b = ((d.category != "Pindahan Akaun Sendiri") & (d.is_self_transfer == "True")).sum()
    err(f"is_self_transfer tak selari kategori ({a}/{b})") if (a or b) else ok("is_self_transfer selari kategori")

    print("== Kategori ==")
    cats = json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))
    cats = cats.get("categories", cats)
    reserved = {"self_names", "merchant_labels", "force_internal_transfer_keywords"}
    known = {k for k in cats if not k.startswith("_") and k not in reserved}
    unk = {k: v for k, v in Counter(d.category).items() if k not in known}
    err(f"kategori ledger tiada dlm categories.json: {unk}") if unk else ok("semua kategori ledger wujud dlm categories.json")
    vz = (ROOT / "scripts" / "viz_common.py").read_text(encoding="utf-8")
    m = re.search(r"FT_CATEGORY_EN = \{(.*?)\}", vz, re.S)
    en = set(re.findall(r'"([^"]+)":', m.group(1))) if m else set()
    noen = sorted(k for k in set(d.category) if k not in en)
    err(f"kategori tiada terjemahan EN (FT_CATEGORY_EN): {noen}") if noen else ok("semua kategori ada terjemahan EN")
    orph_en = sorted(k for k in en if k not in known)
    warn(f"terjemahan EN yatim: {orph_en}") if orph_en else None
    empty = sorted(k for k in known if k not in set(d.category))
    warn(f"kategori tiada baris ledger (boleh dibiar): {empty}") if empty else None
    seen = {}
    for k in known:
        for kw in cats[k].get("keywords", []) if isinstance(cats[k], dict) else []:
            t = (kw["text"] if isinstance(kw, dict) else kw).lower()
            seen.setdefault(t, []).append(k)
    dup = {t: v for t, v in seen.items() if len(v) > 1}
    warn(f"keyword sama dlm >1 kategori (yg pertama menang): {dup}") if dup else ok("tiada keyword bertindih antara kategori")

    print("== Rujukan fail ==")
    parsed = {p.name for p in files(ROOT / "statements" / "parsed")}
    tax = {p.name for p in files(ROOT / "statements" / "tax")}
    sf = Counter(d.source_file)
    miss = {k: v for k, v in sf.items() if k and k.split(" (")[0] not in parsed | tax}
    warn(f"source_file tiada dlm parsed/ atau tax/: {list(miss)}") if miss else ok("semua source_file wujud")
    es = int((d.source_file == "").sum())
    ok(f"{es} baris tanpa source_file (anggaran/tuntutan - sah)") if es else None

    print("== Resit ==")
    idx = jload(ROOT / "receipts" / "index.json")
    ml = jload(ROOT / "receipts" / "manual_links.json")
    ids = set(d.txn_id)
    bad = [k for k in idx if k not in ids]
    err(f"index.json: txn_id tiada dlm ledger: {bad[:5]}") if bad else ok("index.json: semua txn_id wujud")
    gone = [x for v in idx.values() for x in v if not (ROOT / "receipts" / x).exists()]
    err(f"index.json: fail resit hilang: {gone[:5]}") if gone else ok("index.json: semua fail resit wujud")
    badm = [k for k in ml if (k not in parsed if not k.startswith("receipts/") else not (ROOT / k).is_file())]
    err(f"manual_links: fail tiada dlm parsed/: {badm}") if badm else ok("manual_links: semua fail wujud")
    badt = [(k, t) for k, v in ml.items() for t in v if t not in ids]
    err(f"manual_links: txn_id hilang dlm ledger: {badt[:5]}") if badt else ok("manual_links: semua txn_id wujud")
    used = {x for v in idx.values() for x in v}
    rf = [p for p in (ROOT / "receipts").rglob("*") if (ROOT / "receipts").is_dir() and p.is_file() and p.name not in ("index.json", "manual_links.json")
          and p.relative_to(ROOT / "receipts").as_posix() not in used]
    mb = sum(p.stat().st_size for p in rf) / 1e6
    warn(f"{len(rf)} fail dlm receipts/ tak dirujuk index ({mb:.0f} MB; salinan lama/_belum-dipadan)") if rf else ok("receipts/ bersih")

    print("== parsed/ ==")
    refs = set(sf) | {s.split(" (")[0] for s in sf} | set(ml)
    txt = ""
    for f in ("payslip_deductions.csv", "payslip_deductions_manual.csv", "net_worth_snapshot.json"):
        p = ROOT / f
        if p.exists():
            txt += p.read_text(encoding="utf-8", errors="ignore")
    refs |= set(re.findall(r"[\w\-\. \[\]\(\)]+\.(?:pdf|jpe?g|png)", txt))
    unref = sorted(n for n in parsed if n not in refs and not n.startswith("INFO_") and n != ".gitkeep")
    warn(f"{len(unref)} fail parsed/ tanpa rujukan & bukan INFO_ (cth {unref[:3]})") if unref else ok("semua fail parsed/ dirujuk")
    pat = re.compile(r"^(INFO_|REDUNDANT_)*[a-z0-9]+_\d{8}_.+\.(pdf|jpe?g|png)$", re.I)
    badn = [n for n in parsed if n != ".gitkeep" and not pat.match(n)]
    warn(f"{len(badn)} nama fail tak ikut format jenis_tarikh_butiran (kebanyakan INFO_ lama)") if badn else ok("nama fail piawai")
    dbl = [n for n in parsed if n.startswith("INFO_INFO_")]
    warn(f"{len(dbl)} fail awalan INFO_INFO_ berganda") if dbl else None
    left = [p.name for p in files(ROOT / "statements" / "raw") if p.name != ".gitkeep"]
    warn(f"raw/ tak kosong: {left}") if left else ok("raw/ kosong")

    print("== Sandaran ==")
    bk = [p for p in (ROOT / "backups").iterdir() if p.is_dir()] if (ROOT / "backups").is_dir() else []
    warn(f"{len(bk)} folder sandaran (sepatutnya <= 10; pemadaman gagal?)") if len(bk) > 10 else ok(f"{len(bk)} folder sandaran")

    print(f"\nRingkasan: {len(ERR)} RALAT, {len(WARN)} AMARAN")
    return 1 if ERR else 0


if __name__ == "__main__":
    sys.exit(main())
