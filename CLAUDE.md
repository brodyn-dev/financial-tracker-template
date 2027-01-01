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
3. Copy `profile.example.json` to `profile.json` and fill it in with the user (all settings: `scripts/ft_paths.py` -> `DEFAULTS`). Personal values go there, never in the code. Review `ASBF_PLEDGED_UNITS_RM`.
4. Set `payslip` in `profile.json`, and adapt `parse_payslip` if the user's payslips use another format.
5. Remove demo data: `python examples/make_demo_data.py --clean`.

## 3. Commands
```powershell
python scripts/process_statements.py   # parse raw/ -> ledger -> regenerate dashboard
python scripts/update.py               # one-click run (Update Dashboard.bat): import -> organise receipts -> render -> audit
python scripts/tax_history.py          # parse Form BE/EC/zakat statements in statements/tax/
python scripts/organize_receipts.py    # organise receipts + index
python scripts/backup_data.py          # manual backup (also automatic at start of process_statements; also a zip outside the project in ~/FinancialTracker-backups/)
python scripts/check.py [--full]       # pyflakes + unit tests + data audit (--full: parser golden test, amount verification, contrast, BM-translation and JS-error audits in headless Edge/Chrome)
python scripts/golden.py [--update]    # parser regression fingerprints on YOUR real statements (golden.json is gitignored)
python -m unittest discover -s tests   # unit tests (synthetic data only)
```

## 4. Data and safety rules
- One app, many people: `FT_HOME` selects the data folder. Never copy the code for another person.
- Online copy (only if `deploy/cloudflare/wrangler.jsonc` exists): `cloud_sync.py pull` before processing, `push` after the audit passes.
- Sensitive data stays LOCAL. Never upload statements to third-party services (incl. OCR) without asking the user.
- Never copy IC numbers, tax numbers (TIN), full account numbers or passwords into docs, code or output.
- **Safe file writes:** back up -> build full content in memory -> `.encode()` check -> write `.tmp` -> `os.replace`. Never `open(p,'w')` directly on files you cannot rebuild.
- Ledger/data files are gitignored; git does not protect them. Rely on `backups/` and commit scripts often.
- `categories.json`: edit with exact text replacement and validate with `json.loads`; dict order matters (first keyword match wins).
- Dashboard CSS/JS/HTML templates are plain files in `scripts/assets/` (loaded by `viz_common._asset()`); after editing, regenerate and compare output if the change should have no effect.
- **Atomic ingest:** `main()` rolls moved files back to `raw/` if anything fails before the ledger is saved. Manual ledger edits go through `scripts/ledger_edit.py` (`Edit(why=...)`: backup, validation, journal `ledger_changes.csv`), not ad-hoc CSV writes.
- Code layers (no upward imports): `ft_core` (paths, categories, ids) -> `ft_parsers` -> `ft_ledger` -> `ft_render`; `process_statements.py` holds `main()` and re-exports every name. Receipt<->bank matching is scored and one-to-one (`reconcile.py`); a same amount/date alone is not enough (merchant token or compatible category required).

## 5. Ledger and parsing rules
- Categories are stored in the ledger at parse time; fixing a category = edit ledger rows (with backup) AND update keywords.
- Dedupe must be transparent (date + amount + similar description).
- **Every ledger row must have a `source_file`** pointing to a real document (statement, receipt, tax form). `audit_data.py` errors otherwise (demo rows marked `demo` are exempt in this template only).
- **Every new statement parser needs a tally check** (opening +/- transactions = closing, else raise ValueError and skip the file).
- Receipts in `raw/` are cross-checks: identify the matching bank row. A legit receipt may become a ledger row (`Resit: ...`) when the bank statement is unavailable; `absorb_matching_receipt()` removes it when the real statement arrives. Never invent transactions without a document.
- Screenshots of bank/BNPL apps: read manually, put balances in `net_worth_snapshot.json`, transactions in the ledger (cash basis: unpaid debt = liability, not expense). Move originals to `statements/parsed/` with the standard name.
- Parsed file names: `<YYYYMMDD>_<institution>_<account-type>[-<suffix>].<ext>` (latest date in the document). `raw/` must be empty after processing.
- `merchant_labels` in `categories.json`: when the user tells you what a merchant is, add a label so the info is not lost.

- **Category suggestions:** the Transactions page writes small files to `suggestions/` and never touches the ledger. Run `python scripts/apply_suggestions.py` to list them, show the user, then `--apply` and update the keywords in `categories.json`.

## 6. Category and tax rules
- LHDN first: prefer categories that map to LHDN reliefs (`tax_relief`, `income_tax` in `categories.json`). Cite source + check date; mark "unverified" if the Year of Assessment is not published yet. Guide only, not tax advice. Do not invent caps or rules.
- Zakat is an expense. EPF/SOCSO are contributions, not expenses. Employer's Form EC is the official income figure.
- Tax documents (BE/EC/zakat) go in `statements/tax/`, not `raw/`.

## 7. UI rules
- Dashboard is bilingual EN/BM (default EN). Static HTML: `data-i18n data-en="..." data-ms="..."`; dynamic JS: `window.ftT()` / `window.ftFmt()` / `window.ftCatLabel()`; add keys to both language blocks. Raw user data (descriptions, bank names) stays untranslated.
- Spacing uses one scale (`--sp-1..6` = 4/8/12/16/24/32 px in `base.css`): top-level blocks 24, consecutive notices 16, sections (`h2`) 32. Do not set your own margins on top-level blocks; add the class to the shared rule. When auditing spacing, measure nested siblings and look at the real page, not only top-level blocks.
- Never leave a stray `}` in CSS: the browser silently drops the rule after it. `tests/test_core.py::TestDashboardCss` guards `base.css`; after CSS changes run `check.py`, then confirm in the browser.
- "Hide amounts" blurs numbers and transaction descriptions: any new description cell needs the `desc` class.
- Accessibility: contrast >= 4.5:1, keyboard operable, semantic HTML.
- Disclaimers on tax pages must stay.

## 8. Workflow
- After a decision/correction: add a Round entry at the TOP of the "Log Round" section in PROGRESS.md.
- End of session: `git status` -> health check -> tidy CLAUDE.md/PROGRESS.md (status, decisions, open issues; archive old log entries to `docs/PROGRESS-ARCHIVE.md`) -> commit -> push if a remote exists (never `--force` / `--no-verify`).
