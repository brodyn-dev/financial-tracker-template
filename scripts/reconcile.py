"""Padanan resit <-> baris bank BERSKOR (gantikan 'padanan pertama menang').
Calon dinilai (jumlah, jarak hari, pedagang/kategori) -> ambil yg TERBAIK; calon yg gagal pintu semakan ditolak.
Fungsi tulen (tiada I/O) supaya mudah diuji."""
import re
from datetime import date as _date

GENERIC_CATS = {"Lain-lain", "Beli-belah"}   # kategori lalai: tak bercanggah dgn apa-apa resit
_STOP = {"the", "and", "sdn", "bhd", "payment", "resit", "receipt", "via", "dan", "bayaran", "transfer", "fpx",
         "online", "ibg", "debit", "credit", "card", "pos", "purchase", "order", "app", "wallet", "duitnow"}


def tokens(*texts):
    """Token pedagang bermakna (>=4 aksara, bukan perkataan umum/nombor)."""
    out = set()
    for t in texts:
        for w in re.findall(r"[a-z]{4,}", (t or "").lower()):
            if w not in _STOP:
                out.add(w)
    return out


def _days(a, b):
    try:
        return abs((_date.fromisoformat(a) - _date.fromisoformat(b)).days)
    except ValueError:
        return None


def match_score(receipt, bank, tol_days=3, tol_amt=0.05):
    """Skor padanan (lebih tinggi = lebih baik) atau None jika ditolak.
    Pintu: jumlah dlm tol_amt, tarikh dlm tol_days, DAN (kongsi token pedagang ATAU kategori serasi).
    Kategori serasi = sama, atau baris bank masih generik (Lain-lain/Beli-belah).
    Inilah pencegah kes SSPN RM50 vs Setel RM50: kategori beza + tiada token sama = ditolak."""
    amt_r, amt_b = float(receipt["money_out"] or 0), float(bank["money_out"] or 0)
    if amt_b <= 0 or abs(amt_r - amt_b) >= tol_amt:
        return None
    d = _days(receipt["date"], bank["date"])
    if d is None or d > tol_days:
        return None
    shared = tokens(receipt["description_raw"], receipt["description_clean"]) & \
        tokens(bank["description_raw"], bank["description_clean"])
    compatible = receipt["category"] == bank["category"] or bank["category"] in GENERIC_CATS
    if not shared and not compatible:
        return None
    return round(10 - d * 2 + (3 if shared else 0) + (1 if receipt["category"] == bank["category"] else 0)
                 - abs(amt_r - amt_b) * 10, 3)


def best_receipt(master, bank, tol_days=3, tol_amt=0.05):
    """Pulang (txn_id, baris) resit 'Resit:' terbaik utk baris bank, atau None. Seri -> tarikh terdekat, kemudian id (tentu)."""
    best, best_key = None, None
    for tid, r in master.items():
        if not r["bank_source"].startswith("Resit:"):
            continue
        s = match_score(r, bank, tol_days, tol_amt)
        if s is None:
            continue
        key = (s, tid)
        if best_key is None or key > best_key:
            best, best_key = (tid, r), key
    return best


def best_setel_row(master, bank, tol_days=1, tol_amt=0.05):
    """(txn_id, row) of the card-paid "Setel App" row that is the same purchase as this card statement row, or None.
    Wallet/cash Setel purchases and wallet top-ups never match: they are different money movements."""
    text = bank["description_raw"].upper()
    amt_b = float(bank["money_out"] or 0)
    if amt_b <= 0 or "SETEL" not in text or "TOP-UP" in text or "TOPUP" in text:
        return None
    hits = []
    for tid, r in master.items():
        if r["bank_source"] != "Setel App":
            continue
        card = r["description_raw"].upper().rsplit("|", 1)[-1]
        if "VISA" not in card or card.strip()[-4:] not in bank["bank_source"]:
            continue
        d = _days(r["date"], bank["date"])
        if d is None or d > tol_days or abs(float(r["money_out"] or 0) - amt_b) >= tol_amt:
            continue
        hits.append((d, tid))
    if not hits:
        return None
    tid = min(hits)[1]
    return tid, master[tid]


def to_cents(x):
    """Wang -> sen integer (elak ralat apungan). Terima float/str/int."""
    return int(round(float(str(x).replace(",", "") or 0) * 100))


def find_duplicate(master, date_str, amount, tol_days=4, tol_amt=1.5, field="money_out", desc="", category=None):
    """Cari baris ledger yg SAMA dgn dokumen baru (resit/payslip/baris Setel). Pulang calon TERBAIK atau None.
    Jumlah dlm tol_amt & tarikh dlm tol_days. Jika `desc`/`category` diberi, calon mesti kongsi token pedagang ATAU
    kategori serasi (sama / salah satu generik) - sama pintu dgn match_score. Tanpa kedua-duanya = tiada pintu pedagang
    (cth payslip). Calon terbaik = kongsi pedagang > tarikh terdekat > selisih jumlah terkecil > id (tentu)."""
    try:
        target = _date.fromisoformat(date_str)
    except ValueError:
        return None
    want = tokens(desc)
    gated = bool(want) or category is not None
    best, best_key = None, None
    for tid, r in master.items():
        try:
            d = abs((_date.fromisoformat(r["date"]) - target).days)
        except ValueError:
            continue
        diff = abs(float(r[field] or 0) - amount)
        if d > tol_days or diff >= tol_amt:
            continue
        shared = bool(want & tokens(r["description_raw"], r["description_clean"]))
        if gated and not shared:
            compat = category is not None and (r["category"] == category or r["category"] in GENERIC_CATS
                                               or category in GENERIC_CATS)
            if not compat:
                continue
        key = (shared, -d, -diff, tid)
        if best_key is None or key > best_key:
            best, best_key = r, key
    return best


def card_reload_fees(rows, tol_days=2):
    """Card charges that topped up the TNG eWallet, paired with the wallet row that shows how much arrived.
    The wallet adds 1% for credit cards, so a pair counts only when card = reload + 1% to the sen; with no wallet
    row there is no proof and the charge is left alone. One wallet row proves one charge, nearest date first.
    Returns [(card_row, reload_cents, fee_cents), ...]."""
    wallet = []
    for r in rows:
        text = r["description_raw"].lower()
        if r["bank_source"] == "TNG eWallet" and "go+" not in text and ("credit / debit card" in text or "quick payment card" in text):
            cents = to_cents(r["money_in"] or 0)
            if cents > 0:
                wallet.append((r["date"], cents))
    pairs = []
    for c in rows:
        if "credit card" not in c["bank_source"].lower() or "TNG-EWALLET" not in c["description_raw"].upper():
            continue
        out = to_cents(c["money_out"] or 0)
        for i, (day, cents) in enumerate(wallet):
            gap = abs((_date.fromisoformat(c["date"]) - _date.fromisoformat(day)).days)
            if gap <= tol_days and out > cents and abs(out * 100 - cents * 101) <= 50:
                pairs.append((gap, c["date"], c["txn_id"], i, c, cents, out - cents))
    used_cards, used_wallet, out_rows = set(), set(), []
    for _gap, _day, tid, i, c, cents, fee in sorted(pairs, key=lambda p: p[:4]):
        if tid not in used_cards and i not in used_wallet:
            used_cards.add(tid)
            used_wallet.add(i)
            out_rows.append((c, cents, fee))
    return out_rows


def already_recorded(new_rows, master_rows):
    """Rows of a new statement that another file already put in the ledger (e.g. an online history CSV, then the
    official PDF of the same months). Proof needed: same account, date, running balance AND amount; a row the user
    split into items counts when the parts of that day add up to it. Each ledger row is used once.
    Returns {txn_id of the new row: [ledger rows]}."""
    by_day = {}
    for r in master_rows:
        by_day.setdefault((r["bank_source"], r["date"]), []).append(r)
    def signed(r):
        return to_cents(r["money_in"] or 0) - to_cents(r["money_out"] or 0)
    found, used = {}, set()
    for n in new_rows:
        if n["balance"] in ("", None):
            continue
        day = [r for r in by_day.get((n["bank_source"], n["date"]), [])
               if r["txn_id"] not in used and r["source_file"] != n["source_file"]]
        last = next((r for r in day if r["balance"] not in ("", None) and to_cents(r["balance"]) == to_cents(n["balance"])), None)
        if last is None:
            continue
        match = [last]
        if signed(last) != signed(n):   # split into items: only the last part keeps the balance
            match += [r for r in day if r is not last and r["balance"] in ("", None)]
            if sum(map(signed, match)) != signed(n):
                continue
        used.update(r["txn_id"] for r in match)
        found[n["txn_id"]] = match
    return found


def cross_file_duplicates(rows):
    """Same account + date + amounts recorded from more than one source file (e.g. an online transaction
    history printout AND the official statement). txn_id differs because the text/source differs, so the
    ledger cannot notice by itself. Repeats inside ONE file are genuine (two equal purchases on one day).
    `Resit:` rows are skipped: each has its own file and find_near_duplicate already guards them.
    Returns {(file_a, file_b): [(row_a, row_b), ...]}, files sorted by name."""
    groups = {}
    for r in rows:
        money_in, money_out = to_cents(r["money_in"] or 0), to_cents(r["money_out"] or 0)
        if r["bank_source"].startswith("Resit:") or not (money_in or money_out):
            continue
        key = (r["bank_source"], r["date"], money_in, money_out)
        groups.setdefault(key, {}).setdefault(r["source_file"], []).append(r)
    out = {}
    for by_file in groups.values():
        names = sorted(by_file)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                out.setdefault((a, b), []).extend(zip(by_file[a], by_file[b]))
    return out
