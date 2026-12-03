# Financial Tracker - Project Rules

**MANDATORY:** read [PROGRESS.md](PROGRESS.md) first, and update it after important decisions/corrections.
Reply in the user's language (many users write Bahasa Melayu). Be direct, explain the why briefly.

## 1. What this project is
Local-first personal finance tracker for Malaysian users. Statements/receipts -> parse -> categorise (LHDN tax-relief categories first)
-> dedupe across sources -> static dashboard (`dashboard/*.html`). Categories live in `categories.json` (source of truth).

## 2. First-run setup (do this with the user)
1. Ask the user for their full name as printed on bank statements -> `categories.json` -> `self_names` (squashed, uppercase variants).
2. Ask which banks/e-wallets/investments they use. Existing parsers: Maybank, CIMB CSV, BSN card, TNG eWallet, ASNB, KWSP.
   For others write a new parser with a **tally check** (see 5).
3. Replace example account numbers in `MAYBANK_ACCOUNT_TYPES` (process_statements.py) with the user's, and review `ASBF_PLEDGED_UNITS_RM`.
4. Delete or adapt the employer-specific payslip parser (`parse_payslip`) so it matches the user's payslips.
5. Remove demo data: `python examples/make_demo_data.py --clean`.

## 3. Commands
```powershell
python scripts/process_statements.py   # parse raw/ -> ledger -> regenerate dashboard
python scripts/tax_history.py          # parse Form BE/EC/zakat statements in statements/tax/
python scripts/organize_receipts.py    # organise receipts + index
python scripts/backup_data.py          # manual backup (also automatic at start of process_statements)
```

## 4. Data and safety rules
- Sensitive data stays LOCAL. Never upload statements to third-party services (incl. OCR) without asking the user.
- Never copy IC numbers, tax numbers (TIN), full account numbers or passwords into docs, code or output.
- **Safe file writes:** back up -> build full content in memory -> `.encode()` check -> write `.tmp` -> `os.replace`. Never `open(p,'w')` directly on files you cannot rebuild.
- Ledger/data files are gitignored; git does not protect them. Rely on `backups/` and commit scripts often.
- `categories.json`: edit with exact text replacement and validate with `json.loads`; dict order matters (first keyword match wins).
- JS inside Python strings (`DASHBOARD_JS`, `LANG_JS_*`) is non-raw: avoid backslashes (use `indexOf`, literal characters).

## 5. Ledger and parsing rules
- Categories are stored in the ledger at parse time; fixing a category = edit ledger rows (with backup) AND update keywords.
- Dedupe must be transparent (date + amount + similar description).
- **Every new statement parser needs a tally check** (opening +/- transactions = closing, else raise ValueError and skip the file).
- Receipts in `raw/` are cross-checks: identify the matching bank row. A legit receipt may become a ledger row (`Resit: ...`) when the bank statement is unavailable; `absorb_matching_receipt()` removes it when the real statement arrives. Never invent transactions without a document.
- Screenshots of bank/BNPL apps: read manually, put balances in `net_worth_snapshot.json`, transactions in the ledger (cash basis: unpaid debt = liability, not expense). Move originals to `statements/parsed/` with the standard name.
- Parsed file names: `<YYYYMMDD>_<institution>_<account-type>[-<suffix>].<ext>` (latest date in the document). `raw/` must be empty after processing.
- `merchant_labels` in `categories.json`: when the user tells you what a merchant is, add a label so the info is not lost.

## 6. Category and tax rules
- LHDN first: prefer categories that map to LHDN reliefs (`tax_relief`, `income_tax` in `categories.json`). Cite source + check date; mark "unverified" if the Year of Assessment is not published yet. Guide only, not tax advice. Do not invent caps or rules.
- Zakat is an expense. EPF/SOCSO are contributions, not expenses. Employer's Form EC is the official income figure.
- Tax documents (BE/EC/zakat) go in `statements/tax/`, not `raw/`.

## 7. UI rules
- Dashboard is bilingual EN/BM (default EN). Static HTML: `data-i18n data-en="..." data-ms="..."`; dynamic JS: `window.ftT()` / `window.ftFmt()` / `window.ftCatLabel()`; add keys to both language blocks. Raw user data (descriptions, bank names) stays untranslated.
- Accessibility: contrast >= 4.5:1, keyboard operable, semantic HTML.
- Disclaimers on tax pages must stay.

## 8. Workflow
- After a decision/correction: add a Round entry at the TOP of the "Log Round" section in PROGRESS.md.
- End of session: `git status` -> health check -> tidy CLAUDE.md/PROGRESS.md (status, decisions, open issues; archive old log entries to `docs/PROGRESS-ARCHIVE.md`) -> commit -> push if a remote exists (never `--force` / `--no-verify`).
