"""Lokasi lawatan minyak & tol: ekstrak nama tempat drpd baris ledger + kira bilangan lawatan.
Lapisan: bergantung pada stdlib sahaja (tiada import ke atas). Koordinat dlm `geo_places.json` (kamus tempatan,
hanya nama awam plaza/stesen + lat/lon; tiada data peribadi). Baris tanpa nama lokasi (cth 'SETEL SELANGOR MY')
TIDAK boleh dipeta - dikira sbg 'tak dapat dipeta' supaya peta tak nampak lengkap padahal tak."""
import json
import re
from pathlib import Path

GEO_PATH = Path(__file__).resolve().parent / "geo_places.json"

_TOLL_RE = re.compile(r"^(?:RFID|PayDirect) Payment \| (?P<n>[^|]+?) \|", re.I)
_FUEL_RES = (
    re.compile(r"^Petrol RON\d+ [\d.]+ L - (?P<n>PETRONAS .+?) \((?:Setel|resit)", re.I),
    re.compile(r"^Fuel - (?P<n>PETRONAS .+?) \| PRIMAX", re.I),
)
# Baris bank mentah (tiada resit) -> nama stesen piawai. Kunci = huruf besar, padanan 'mengandungi'.
_FUEL_ALIAS = ()   # add (KEY, "Standard station name") pairs for raw bank lines that carry no station name


def place_of(row):
    """(jenis, kunci) utk baris minyak/tol yg ada nama lokasi, atau None. jenis: 'toll'|'fuel'."""
    cat = row.get("category")
    d = (row.get("description_clean") or "").strip()
    if cat == "Tol":
        m = _TOLL_RE.match(d)
        if m:
            return "toll", re.sub(r"\s+", " ", m.group("n")).strip().upper()
    elif cat == "Minyak/Petrol":
        for rx in _FUEL_RES:
            m = rx.match(d)
            if m:
                return "fuel", re.sub(r"\s+", " ", m.group("n")).strip()
        up = d.upper()
        for k, v in _FUEL_ALIAS:
            if k in up:
                return "fuel", v
    return None


def _counted(row):
    """Lawatan = baris belanja sebenar (bukan pre-auth/bayar balik)."""
    d = (row.get("description_clean") or "").upper()
    if "PRE-AUTH" in d or "PREAUTH" in (row.get("description_raw") or "").upper():
        return False
    try:
        return float(row.get("money_out") or 0) > 0
    except ValueError:
        return False


def load_places(path=GEO_PATH):
    if not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def visit_counts(rows, places=None):
    """Kira lawatan per lokasi. Pulang dict:
    points: [{kind,name,lat,lon,visits,spend}] (ada koordinat), unmapped: [{kind,name,visits}] (nama ada, koordinat tiada),
    nameless: bil baris minyak/tol tanpa nama (tak boleh dipeta), total: jumlah baris dikira."""
    places = load_places() if places is None else places
    agg, nameless, total = {}, 0, 0
    for r in rows:
        if r.get("category") not in ("Tol", "Minyak/Petrol") or not _counted(r):
            continue
        d = (r.get("description_clean") or "")
        if d.startswith("Bayar balik") or "PERKESO" in (r.get("bank_source") or "").upper():
            continue
        p = place_of(r)
        if p is None:
            # Tol bertulis tangan (anggaran tuntutan) & minyak tanpa stesen: tak boleh dipeta
            if r["category"] == "Minyak/Petrol" or d.startswith(("RFID Payment", "PayDirect")):
                total += 1; nameless += 1
            continue
        total += 1
        a = agg.setdefault(p, {"visits": 0, "spend": 0.0})
        a["visits"] += 1
        a["spend"] += float(r["money_out"] or 0)
    points, unmapped = [], []
    for (kind, name), a in sorted(agg.items(), key=lambda kv: -kv[1]["visits"]):
        g = places.get(f"{kind}:{name}")
        if g and g.get("lat") is not None:
            points.append({"kind": kind, "name": name, "lat": g["lat"], "lon": g["lon"],
                           "visits": a["visits"], "spend": round(a["spend"], 2), "approx": bool(g.get("approx"))})
        else:
            unmapped.append({"kind": kind, "name": name, "visits": a["visits"]})
    return {"points": points, "unmapped": unmapped, "nameless": nameless, "total": total}


_PASSAGE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4}) (\d{1,2}):\d{2} ?(AM|PM)", re.I)


def toll_passages(rows):
    """[[YYYY-MM-DD, jam 0-23, nama plaza], ...] utk lalu tol yg ada tarikh+masa pada teks rekod (dd/mm/yyyy hh:mm AM/PM).
    Guna tarikh/masa pada teks (lalu sebenar), bukan tarikh pos ledger (boleh beza beberapa hari). Tiada amaun."""
    out = []
    for r in rows:
        if r.get("category") != "Tol" or not _counted(r):
            continue
        m = _PASSAGE_RE.search(r.get("description_clean") or "") or _PASSAGE_RE.search(r.get("description_raw") or "")
        if not m:
            continue
        d, mo, y, h, ap = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5).upper()
        if not (1 <= d <= 31 and 1 <= mo <= 12 and 1 <= h <= 12):
            continue
        h = (h % 12) + (12 if ap == "PM" else 0)
        p = place_of(r)
        out.append([f"{y:04d}-{mo:02d}-{d:02d}", h, p[1] if p else ""])
    return out
