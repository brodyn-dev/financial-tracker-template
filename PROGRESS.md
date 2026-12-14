# Progress Log - Financial Tracker

> Newest entries at the TOP of "Log Round". New session: read sections 1-3 first, then the latest log entries.

## Update (14 Dec 2026): engineering sync from the private repo
- Added: atomic ingest, scored one-to-one receipt matching (`reconcile.py`), `ledger_edit.py` (journal), unit tests (31), `check.py`, `golden.py`, offsite zip backup + restore, cross-file duplicate audit, strict `source_file` rule, split into `ft_*` modules, dashboard assets in `scripts/assets/`. Personal details were re-sanitised (names, account digits, employer-specific parsers/keywords). Demo data unaffected.

## Update (14 Dec 2026, later): tax footnote
- Sports shoes are not eligible for the LHDN sports relief up to YA 2026; from YA 2027 LHDN lists sports footwear (capped at RM300 inside the RM1,000). The `Sukan & Larian` tag now carries `auto_exclude` (kasut/shoe/footwear) and the Filing Pack honours `auto_exclude` without `auto_qualify` (`dashboard.js`). Guide only, not tax advice.

## 1. Current status

| Item | State |
|---|---|
| Ledger | empty (or demo data - run `python examples/make_demo_data.py --clean` before real use) |
| Parsers | Maybank, CIMB CSV, BSN card, TNG eWallet, ASNB, KWSP, receipts (see README) |
| Dashboard | 6 pages (Overview, Yearly, Monthly, Net Worth, Tax, Upload), EN/BM |

## 2. Standing decisions

- LHDN-first categories; guide only, not tax advice.
- Data stays local; safe-write + automatic backups.
- Every new parser has a tally check.

## 2b. Recent changes

- Synced from the private working repo (Dec 2026): Filing pack on the Tax page, single-screen Overview/Monthly/Yearly/Tax layouts, relief-room bars, new categories (Perabot & Peralatan Rumah, Game & Hobi, Penginapan, CCTV & Rumah Pintar), receipt-linking improvements, landing page.

## 3. Open issues

| # | Item | Action |
|---|---|---|
| 1 | Set `self_names` in `categories.json` | First-run setup |
| 2 | Replace example Maybank account numbers | First-run setup |

## 4. Log Round (newest first)

## Round 1 - Template created
- Sanitised from a working personal project: personal names, merchants, account numbers and history removed. Demo data generator added.
