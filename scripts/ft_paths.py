"""One app, many people. The code lives in one folder; each person's data lives in their own.

CODE = this app (scripts, tax_rules.json, tests). ROOT = the data folder in use: FT_HOME if set, otherwise CODE.
A data folder holds categories.json, the ledger, statements/, receipts/, dashboard/, backups/ and an optional
profile.json with the few settings that differ between people (see DEFAULTS). Keep person-specific values there,
never in the code."""
import json
import os
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("FT_HOME") or CODE).resolve()
if not (ROOT / "categories.json").is_file():   # a typo must never create a second, empty ledger somewhere
    raise SystemExit(f"RALAT: FT_HOME bukan folder data (categories.json tiada): {ROOT}")

DEFAULTS = {
    "owner": "",                    # whose money this is: greeted by name, shown under the app name. "" = no name
    "full_records_from": "",        # "YYYY-MM": first month with complete bank statements; earlier Net is hidden
    "language": "en",               # messages of update.py: "en" or "ms" (pages switch language by themselves)
    "offsite_dir": "FinancialTracker-backups",   # second backup, inside the user's home folder. One per person.
    "encrypted_backup_dir": "",     # folder on ANOTHER disk for scripts/secure_backup.py (needs 7-Zip). "" = off
    "online_receipts": False,       # publish receipt files behind the login too (scripts/receipts_online.py decides which)
    "account_types": {},            # last 4 digits -> account label
    "fuel_alias": [],               # [text in the bank line, standard station name]
    "renovation_payees": [],        # transfer recipients that are renovation work
    "invoice_receipt_method": "FPX",   # payment method written for "Receipt of payment for invoice" PDFs
    "category_labels_en": {},       # English label for a category, when it differs from the built-in one
    "payslip": {"label": "Payslip", "file": "payslip", "globs": ["*payslip.pdf"], "account": "Savings Account",
                "special": ["ADVANCE", "BONUS", "GANJARAN", "G13"], "bonus": ["Bonus", "Ganjaran", "Advance"]},
}


def load_profile(path):
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    unknown = set(data) - set(DEFAULTS)
    if unknown:
        raise SystemExit(f"RALAT: tetapan tak dikenali dalam {path}: {', '.join(sorted(unknown))}")
    return {**DEFAULTS, **data}


PROFILE = load_profile(ROOT / "profile.json")
