"""Bina tax_history.json drpd dokumen cukai sebenar user dalam statements/tax/:
  <TA>_BE.pdf        Borang BE (nyata cukai akhir - pelepasan yg DITUNTUT)
  <TA>_EC.pdf        Borang EC (penyata gaji tahunan majikan - gaji, KWSP, PERKESO, zakat, PCB)
  <TA>_eBE-slip.pdf  pengesahan e-Filing (jumlah pendapatan / cukai)
  <TA>_ZAKAT-penyata.pdf  penyata rasmi bayaran zakat (amaun sahaja; IC/alamat tidak disimpan)
Versi *_BE-draf.pdf & salinan -2 diabaikan. Output: tax_history.json (gitignored; TIADA no. IC/TIN).

Semakan integriti: jumlah pelepasan yg diekstrak MESTI sama dgn "Jumlah pelepasan" dlm borang -
kalau tak sama, tahun tu ditandakan check_ok = false (jangan percaya baris pelepasan tahun tu).

Run: .venv/Scripts/python.exe scripts/tax_history.py"""
import json
import os
import re
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
TAX_DIR = ROOT / "statements" / "tax"
OUT = ROOT / "tax_history.json"

# (kunci, nama BM, nama EN, teks pengenal dalam borang). Urutan = urutan dalam borang.
RELIEF_ANCHORS = [
    ("individu", "Individu dan saudara tanggungan", "Individual & dependants", "Individu dan saudara tanggungan"),
    ("ibu_bapa_perubatan", "Perubatan ibu bapa", "Parents' medical", "Rawatan perubatan, rawatan pergigian, keperluan khas"),
    ("individu_oku", "Individu kurang upaya", "Disabled individual", "Individu yang kurang upaya"),
    ("pengajian_sarjana", "Yuran pengajian sarjana/PhD", "Education fees (masters/PhD)", "Peringkat sarjana atau doktor falsafah"),
    ("perubatan_sendiri", "Perubatan (penyakit serius/vaksin/pergigian)", "Medical (serious/vaccination/dental)", "Pemvaksinan ke atas diri sendiri"),
    ("gaya_hidup", "Gaya hidup", "Lifestyle", "Gaya hidup - Perbelanjaan"),
    ("gaya_hidup_sukan", "Gaya hidup tambahan (sukan)", "Lifestyle additional (sports)", "pelepasan tambahan"),
    ("taska", "Yuran taska/tadika", "Childcare fees", "Yuran penghantaran anak"),
    ("sspn", "SSPN (tabungan bersih)", "SSPN (net savings)", "Tabungan bersih dalam Skim Simpanan Pendidikan"),
    ("pasangan", "Suami/isteri/alimoni", "Spouse/alimony", "Suami /Isteri /Bayaran alimoni"),
    ("insurans_nyawa", "Insurans nyawa / KWSP sukarela", "Life insurance / voluntary EPF", "Premium insurans nyawa"),
    ("kwsp", "KWSP (wajib/sukarela)", "EPF (mandatory/voluntary)", ["Caruman kepada KWSP (Sukarela atau wajib)", "(ii) Caruman"]),
    ("prs", "PRS / anuiti tertangguh", "PRS / deferred annuity", "Skim persaraan swasta"),
    ("insurans_pendidikan_perubatan", "Insurans pendidikan & perubatan", "Education & medical insurance", "Insurans pendidikan dan perubatan"),
    ("perkeso", "PERKESO / EIS", "SOCSO / EIS", "Caruman kepada Pertubuhan Keselamatan Sosial"),
    ("ev_kompos", "Caj EV / mesin kompos", "EV charging / composter", "Perbelanjaan bayaran pemasangan, sewaan"),
    ("faedah_rumah", "Faedah pinjaman rumah pertama", "First-home loan interest", "Bayaran faedah pinjaman rumah"),
]


def _text(path):
    with pdfplumber.open(path) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def _num(s):
    return float(s.replace(",", ""))


def _clean_footer(text):
    keep = []
    for line in text.split("\n"):
        if line.startswith(("Tarikh dan masa cetakan", "Nama ")) or "Muka surat" in line:
            continue
        keep.append(line)
    return "\n".join(keep)


def parse_be(path):
    text = _clean_footer(_text(path))
    out = {"reliefs": {}}
    start = text.find("PELEPASAN")
    end = text.find("RUMUSAN CUKAI")
    seg = text[start:end if end > 0 else None]
    # lokasi anchor dlm segmen (ikut urutan kemunculan sebenar)
    found = []
    for key, ms, en, needle in RELIEF_ANCHORS:
        for nd in ([needle] if isinstance(needle, str) else needle):
            i = seg.find(nd)
            if i >= 0:
                found.append((i, key, ms, en))
                break
    found.sort()
    for idx, (i, key, ms, en) in enumerate(found):
        chunk = seg[i:(found[idx + 1][0] if idx + 1 < len(found) else None)]
        # jumlah dituntut = nombor selepas "Terhad N" terakhir; kalau tiada "Terhad", nombor terakhir.
        # Pengecualian ikut susun atur borang (nombor dituntut boleh sebelum/selepas "Terhad", atau melekat pada baris "Akta").
        m = list(re.finditer(r"Terhad\s+([\d,]+)\s+([\d,]+)", chunk))
        if key == "individu":
            mi = re.search(r"tanggungan\s+([\d,]+)", chunk)
            claimed = _num(mi.group(1)) if mi else 0.0
        elif key == "perkeso":
            mp = re.search(r"Terhad\s+350\s+([\d,]+)", chunk) or re.search(r"Akta(?: Sistem)?\s+([\d,]+)[ \t]*\n", chunk)
            claimed = _num(mp.group(1)) if mp else 0.0
        elif key == "ev_kompos":
            me = re.search(r"Terhad\s+2,500\s+([\d,]+)", chunk) or re.search(r"(?<![\d,])([\d,]*\d)\s*\n?\s*Terhad\s+2,500", chunk)
            claimed = _num(me.group(1)) if me else 0.0
        elif key == "pengajian_sarjana" and m:
            claimed = _num(m[0].group(2))  # baris sendiri dulu - "Terhad" selepasnya milik baris perubatan (2022)
        elif m:
            claimed = _num(m[-1].group(2))
        else:
            m2 = list(re.finditer(r"(?<![\d/])([\d,]*\d)\s*$", chunk.strip(), re.M))
            claimed = _num(m2[-1].group(1)) if m2 else 0.0
        out["reliefs"][key] = {"ms": ms, "en": en, "claimed": claimed}
    g = lambda pat: (_num(re.search(pat, text).group(1)) if re.search(pat, text) else None)
    out.update({
        "jumlah_pendapatan": g(r"JUMLAH PENDAPATAN\s+([\d,]+)\n(?:Pendapatan|TOLAK|Jumlah pelepasan)"),
        "jumlah_pelepasan": g(r"Jumlah pelepasan\s+([\d,]+)"),
        "pendapatan_bercukai": g(r"PENDAPATAN BERCUKAI\s+([\d,]+)"),
        "jumlah_cukai_pendapatan": g(r"JUMLAH CUKAI PENDAPATAN\s+([\d,\.]+)"),
        "zakat_rebat": g(r"Zakat dan fitrah\s+([\d,\.]+)"),
        "cukai_kena_dibayar": g(r"CUKAI KENA DIBAYAR TAHUN TAKSIRAN \d{4}\s+([\d,\.]+)"),
    })
    return out


def parse_ec(path):
    text = _text(path)
    g = lambda pat: (_num(re.search(pat, text).group(1)) if re.search(pat, text) else None)
    return {
        "pendapatan_boleh_dicukai": g(r"\( B1 \+ B2 \+ B3 \+ B4 \)\s+([\d,\.]+)"),
        "pcb": g(r"dibayar kepada LHDNM\s+([\d,\.]+)"),
        "zakat_potongan_gaji": g(r"Zakat yang dibayar melalui potongan gaji\s+([\d,\.]+)"),
        "kwsp_pekerja": g(r"KWSP: RM\s*([\d,\.]+)"),
        "perkeso_pekerja": g(r"PERKESO: RM\s*([\d,\.]+)"),
    }


def parse_slip(path):
    text = _text(path)
    g = lambda pat: (_num(re.search(pat, text).group(1)) if re.search(pat, text) else None)
    return {"jumlah_pendapatan": g(r"Jumlah Pendapatan RM ([\d,]+)"), "pendapatan_bercukai": g(r"Pendapatan Bercukai RM ([\d,]+)"),
            "cukai_dikenakan": g(r"Jumlah Cukai Yang Dikenakan RM ([\d,\.]+)")}


def parse_zakat(path):
    """Penyata rasmi zakat (zakat2u): jumlah ikut saluran + senarai bayaran. Hanya amaun & jenis - IC/alamat TIDAK disimpan."""
    text = _text(path)
    m_sal = re.search(r"SALURAN POTONGAN GAJI(.*?)BAYARAN ZAKAT MELALUI LAIN-LAIN SALURAN", text, re.S)
    m_oth = re.search(r"LAIN-LAIN SALURAN(.*?)JUMLAH KESELURUHAN", text, re.S)
    tot = re.search(r"JUMLAH KESELURUHAN RM([\d,\.]+)", text)

    def jumlah(block):
        m = re.search(r"JUMLAH RM([\d,\.]+)", block or "")
        return _num(m.group(1)) if m else 0.0
    sal_blk = m_sal.group(1) if m_sal else ""
    oth_blk = m_oth.group(1) if m_oth else ""
    items = []
    for blk, chan in ((sal_blk, "gaji"), (oth_blk, "lain")):
        for line in blk.split("\n"):
            m = re.match(r"(?:(\d{2}/\d{2}/\d{4})|([A-Za-z]{3}))\s+(\S+)\s+(.+?)\s+RM([\d,\.]+)$", line.strip())
            if m:
                items.append({"d": m.group(1) or m.group(2), "t": m.group(4).replace("PORTAL PPZ ", "").strip(), "a": _num(m.group(5)), "c": chan})
    salary, other = jumlah(sal_blk), jumlah(oth_blk)
    total = _num(tot.group(1)) if tot else round(salary + other, 2)
    return {"salary": salary, "other": other, "total": total, "items": items,
            "check_ok": abs(round(salary + other, 2) - total) < 0.01}


def build():
    years = {}
    for p in sorted(TAX_DIR.glob("*.pdf")):
        m = re.match(r"(\d{4})_(BE|EC|eBE-slip|ZAKAT-penyata)\.pdf$", p.name)  # abaikan -draf & salinan -2
        if not m:
            continue
        ta, kind = m.group(1), m.group(2)
        y = years.setdefault(ta, {})
        y[{"BE": "be", "EC": "ec", "eBE-slip": "slip", "ZAKAT-penyata": "zakat"}[kind]] = {"BE": parse_be, "EC": parse_ec, "eBE-slip": parse_slip, "ZAKAT-penyata": parse_zakat}[kind](p)
    for ta, y in years.items():
        be = y.get("be")
        if be:
            claimed_sum = sum(r["claimed"] for r in be["reliefs"].values())
            be["claimed_sum"] = claimed_sum
            be["check_ok"] = be["jumlah_pelepasan"] is not None and abs(claimed_sum - be["jumlah_pelepasan"]) < 1.01
    return years


if __name__ == "__main__":
    data = build()
    _out = json.dumps(data, ensure_ascii=False, indent=2)
    _out.encode("utf-8")   # tulis selamat: .tmp lalu os.replace
    _tmp = OUT.with_suffix(".json.tmp")
    _tmp.write_text(_out, encoding="utf-8")
    os.replace(_tmp, OUT)
    for ta in sorted(data):
        be = data[ta].get("be")
        if be:
            print(f"TA {ta}: pelepasan form {be['jumlah_pelepasan']} vs ekstrak {be['claimed_sum']} -> {'OK' if be['check_ok'] else 'TAK PADAN'}")
            for k, r in be["reliefs"].items():
                if r["claimed"]:
                    print(f"    {r['en']}: {r['claimed']:,.0f}")
    for ta in sorted(data):
        z = data[ta].get("zakat")
        if z:
            print(f"TA {ta}: zakat gaji {z['salary']:.2f} + lain {z['other']:.2f} = {z['total']:.2f} ({'OK' if z['check_ok'] else 'TAK PADAN'})")
    print(f"Ditulis: {OUT}")
