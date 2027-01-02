"""Teras: laluan, pemalar, kategori, ID transaksi, semak pendua dokumen (dipecah dari process_statements.py)."""
import csv
import hashlib
import json
import re
import warnings
from pathlib import Path

import pdfplumber

from reconcile import find_duplicate as _find_duplicate
def _install_pdf_password_fallback():
    """PDF berkunci (cth slip gaji berkunci, penyata BN24): cuba buka tanpa password dulu, kalau gagal
    cuba password dari `.payslip_password` + `.pdf_passwords` (satu setiap baris). Kedua-dua fail gitignored (root projek).
    Password TAK di-hardcode dalam kod."""
    root = Path(__file__).resolve().parent.parent
    pw_files = [root / ".payslip_password", root / ".pdf_passwords"]
    original_open = pdfplumber.open

    def open_with_fallback(path, *args, **kwargs):
        try:
            return original_open(path, *args, **kwargs)
        except Exception as exc:
            if "Password" not in type(exc).__name__ + str(exc) or kwargs.get("password"):
                raise
            pws = [ln.strip() for f in pw_files if f.exists() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for pw in pws:
                try:
                    return original_open(path, *args, password=pw, **kwargs)
                except Exception as exc2:
                    if "Password" not in type(exc2).__name__ + str(exc2):
                        raise
            raise

    pdfplumber.open = open_with_fallback


_install_pdf_password_fallback()


warnings.filterwarnings("ignore", module="pdfplumber")
warnings.filterwarnings("ignore", module="pdfminer")

from ft_paths import ROOT  # noqa: E402
RAW_DIR = ROOT / "statements" / "raw"
PARSED_DIR = ROOT / "statements" / "parsed"
CATEGORIES_PATH = ROOT / "categories.json"
MASTER_PATH = ROOT / "transactions_master.csv"
DASHBOARD_PATH = ROOT / "dashboard" / "index.html"
YEARLY_PATH = ROOT / "dashboard" / "yearly.html"
HISTORY_PATH = ROOT / "dashboard" / "history.html"
TAX_PATH = ROOT / "dashboard" / "tax.html"
MONTHLY_PATH = ROOT / "dashboard" / "monthly.html"
UPLOAD_PATH = ROOT / "dashboard" / "upload.html"
MAP_PATH = ROOT / "dashboard" / "map.html"
PATTERNS_PATH = ROOT / "dashboard" / "patterns.html"
NET_WORTH_PATH = ROOT / "net_worth_snapshot.json"
NET_WORTH_HISTORY_PATH = ROOT / "net_worth_history.json"
PROFILE_PATH = ROOT / "dashboard" / "profile.html"
TRANSACTIONS_PATH = ROOT / "dashboard" / "transactions.html"

# bank_source yang representasi HUTANG (liability), bukan aset - balance
# terkini sumber ni dikira sebagai debt dalam profil net worth.
LIABILITY_SOURCE_HINTS = ["credit card", "term financing"]

MASTER_FIELDS = [
    "txn_id", "date", "bank_source", "source_file", "description_raw",
    "description_clean", "category", "money_in", "money_out", "amount_signed",
    "balance", "is_self_transfer",
]

# Kategori yang dikira "pendapatan" dalam dashboard - semua kategori lain
# dikira sebagai belanja (net money_out - money_in, supaya refund betul-betul
# mengurangkan belanja kategori tu, bukan dikira sebagai pendapatan berasingan).
INCOME_CATEGORIES = {"Gaji", "Claim", "Bonus", "Pendapatan Lain", "Dividen & Bonus Pelaburan", "Hadiah"}


def load_categories():
    with open(CATEGORIES_PATH, encoding="utf-8") as f:
        data = json.load(f)
    # force_internal_transfer_keywords digabung terus ke self_names - mekanisme
    # match dia sama (substring/squash check -> force "Pindahan Akaun Sendiri"),
    # jadi tak payah thread parameter baru merentasi semua fungsi parser.
    force_internal = data.get("force_internal_transfer_keywords", {}).get("keywords", [])
    self_names = [n.upper() for n in data["self_names"]["names"] + force_internal]
    categories = data["categories"]
    return self_names, categories


def load_category_groups():
    """{kategori: 'fixed'|'variable'|'debt'} dari categories.json -> category_groups (tab senarai belanja)."""
    with open(CATEGORIES_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return {cat: grp for grp, cats in data.get("category_groups", {}).items() for cat in cats}


def clean_amount(raw):
    if not raw:
        return 0.0
    cleaned = raw.replace("MYR", "").replace("RM", "").replace(",", "").strip()
    return float(cleaned or 0)


def clean_description(raw):
    parts = [p.strip() for p in raw.split("|") if p.strip()]
    return " | ".join(parts)


# Exception kat self-transfer name-match: beberapa statement (Maybank IBK
# transfer utk bil/pinjaman) papar NAMA PEMILIK AKAUN tu sendiri sebagai
# label rujukan (cth "YOURNAMEHERE* | CARLOANPAYMENT") sebab akaun
# pinjaman/bil tu didaftar atas nama dia - BUKAN maksud duit tu pindah antara
# akaun dia sendiri. Kalau check nama je (self_names), transaksi ni silap
# jadi "Pindahan Akaun Sendiri" dan hilang terus dari belanja (bug sebenar
# jumpa bila user confirm bayaran kereta bulanan rupanya ADA dalam data
# tapi excluded). Keyword ni DIPERIKSA DULU sebelum self_names supaya
# kekecualian kekal sempit (tak sentuh "Card Payment"/"Creditcardpayment" -
# tu memang patut self-transfer, bayar kad kredit sendiri yang dah dikira
# kat sisi statement kad tu).
FORCE_EXTERNAL_PAYMENT_KEYWORDS = ["carloanpayment", "loankereta", "carpayment", "loanpayment"]


def keyword_matches(desc_lower, kw_entry):
    if isinstance(kw_entry, dict):
        kw, min_len = kw_entry["text"].lower().strip(), kw_entry.get("min_len", 6)
    else:
        kw, min_len = kw_entry.lower().strip(), 6
    # Match biasa: word-boundary KEDUA-DUA hujung, supaya "nasi" tak terpadan
    # dalam "nasional".
    if re.search(r"\b" + re.escape(kw) + r"\b", desc_lower):
        return True
    # Sesetengah sumber (contoh Maybank PDF) extract text tanpa space antara
    # perkataan ("TENAGANASIONALBERH", "TikTokShopSeller"). Untuk kes ni, cuba
    # match versi "squashed" (space dibuang) - tapi cuma guna boundary
    # permulaan je (bukan hujung) sebab suffix nama syarikat (BERH, SELLER)
    # selalu terus lekat. Hadkan kepada keyword cukup panjang (default >=6
    # huruf, boleh di-override per-keyword via min_len) supaya tak jadi
    # substring match longgar macam "nasi" balik.
    squashed_kw = kw.replace(" ", "")
    squashed_desc = desc_lower.replace(" ", "")
    # Keyword cukup panjang & spesifik (>=10 huruf) - substring longgar pun
    # selamat (boleh match walaupun terselit di TENGAH perkataan lain, contoh
    # "saloon" dalam "sdhairsaloon" - tiada boundary langsung kat situ).
    if len(squashed_kw) >= 10 and squashed_kw in squashed_desc:
        return True
    if len(squashed_kw) >= min_len:
        if re.search(r"\b" + re.escape(squashed_kw), squashed_desc):
            return True
    return False


def categorize(description_clean, self_names, categories):
    desc_upper = description_clean.upper()
    desc_upper_squashed = desc_upper.replace(" ", "")
    is_forced_external = any(kw in desc_upper_squashed.lower() for kw in FORCE_EXTERNAL_PAYMENT_KEYWORDS)
    if not is_forced_external:
        for name in self_names:
            if name.startswith("="):   # padanan TEPAT (cth "=ESIPYMTDEBIT": eSI tanpa nama penerima), bukan substring
                if desc_upper_squashed.strip() == name[1:].replace(" ", ""):
                    return "Pindahan Akaun Sendiri", True
                continue
            # Sesetengah statement (contoh Maybank savings) tulis nama tanpa space
            # ("YOURNAMEHERE*") - check versi squashed juga.
            if name in desc_upper or name.replace(" ", "") in desc_upper_squashed:
                return "Pindahan Akaun Sendiri", True
    desc_lower = description_clean.lower()

    # Tiada lagi kategori generic "Pindahan Wang" sebagai fallback - keyword
    # luas macam "duitnow"/"transfer" cover SEMUA kaedah bayar (termasuk
    # belanja sebenar kat kedai/stall kecil via QR), so label "pindahan" kat
    # situ mengelirukan (nampak macam "bukan perbelanjaan" walhal ia memang
    # perbelanjaan). Transaksi yang tak match keyword kategori spesifik mana2
    # pun terus jatuh ke "Lain-lain" (tetap DIKIRA sebagai belanja - bukan
    # self-transfer, cuma kategori dia belum dikenal pasti).
    for cat_name in categories:
        for kw in categories[cat_name].get("keywords", []):
            if keyword_matches(desc_lower, kw):
                return cat_name, False
    return "Lain-lain", False


def parse_date(raw):
    # "30-Nov-2026" -> "2026-11-30" (sortable ISO format)
    from datetime import datetime
    return datetime.strptime(raw.strip('"'), "%d-%b-%Y").strftime("%Y-%m-%d")


def own_account_re(rows=()):
    """Matches a full number of one of the owner's own accounts, known from the "(...1234)" endings in the ledger
    (the saved ledger too, because some pages hold only the latest months). None when there are no accounts."""
    sources = {r["bank_source"] for r in rows}
    if MASTER_PATH.exists():
        with open(MASTER_PATH, encoding="utf-8", newline="") as f:
            sources |= {r["bank_source"] for r in csv.DictReader(f)}
    ends = sorted({m for s in sources for m in re.findall(r"\(\.\.\.(\d{4})\)", s)})
    return re.compile(r"(?<!\d)\d{6,15}(" + "|".join(ends) + r")(?!\d)") if ends else None


# Files in statements/parsed/ that are receipts, by name (organize_receipts.py, receipts_online.py).
RECEIPT_NAME_RE = re.compile(r"receipt|invoice|invois|resit|shopee-order|shopee_\d{8}_order|(^|_)(googleplay|larian)_", re.I)

# An identity number written without dashes: birth date (1940-1999), state code, four digits.
IC_PLAIN_RE = re.compile(r"(?<!\d)[4-9]\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?:0[1-9]|1[0-6]|[2-5]\d)\d{4}(?!\d)")


def hide_numbers(text, accounts):
    """Statement text for a page: own account numbers and identity numbers keep only their last four digits."""
    if accounts:
        text = accounts.sub(r"****\1", text)
    return IC_PLAIN_RE.sub("****", text)


def make_txn_id(date, bank_source, description_raw, money_in, money_out):
    key = f"{date}|{bank_source}|{description_raw}|{money_in}|{money_out}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]



def find_near_duplicate(master, date_str, amount, tol_days=4, tol_amt=1.5, field="money_out", desc="", category=None):
    """Receipt tunggal (bukan statement) tak boleh dedup guna txn_id hash sebab bank_source/description MESTI beza
    dari entry statement untuk transaksi SAMA -> cross-check tarikh+amaun, kini BERSKOR + pintu pedagang/kategori
    (reconcile.find_duplicate): beri `desc` & `category` dokumen baru supaya jumlah sama sahaja tak cukup.
    `field` "money_out" (resit belanja) atau "money_in" (payslip vs kredit gaji)."""
    return _find_duplicate(master, date_str, amount, tol_days, tol_amt, field, desc, category)

PAYSLIP_DEDUCTIONS_PATH = ROOT / "payslip_deductions.csv"
PAYSLIP_MANUAL_PATH = ROOT / "payslip_deductions_manual.csv"
TAX_HISTORY_PATH = ROOT / "tax_history.json"
