# Progress Log - Financial Tracker

> Newest entries at the TOP of "Log Round". New session: read sections 1-3 first, then the latest log entries.

## Update (3 Jan 2027): receipts on your phone (optional)
- Linked receipts can now be published behind the same login as the dashboard. It is off by default: set `"online_receipts": true` in `profile.json`.
- Receipts that show an IC number or your own full account number, payslips, statements and files that could not be read stay on the PC. `python scripts/receipts_online.py` lists them. The check uses Windows OCR and can misread; see `deploy/cloudflare/README.md`.

## Update (2 Jan 2027): "Can I claim it?" search
- The Tax page has a search for 68 kinds of items and payments, in English and Malay. Type an item and choose the year it was bought (2025 to 2027) to see the matching LHDN relief, its limit, what is left of it in your own records, the conditions and the source.
- Answers come from LHDN's 2025 relief table, Public Ruling 5/2026 and the 2027 TP3 form. Anything those do not settle says "Not confirmed". The 2027 form is a short list, so full 2027 conditions are not included yet, and the tax estimate and e-Filing summary do not use the new 2027 limits.
- Nothing typed in the search is saved or sent. Hide amounts blurs your own balance and leaves LHDN's public limits readable.

## Update (2 Jan 2027): shared budgets and this week's bills
- Monthly budget limits are the same on every device you sign in on. Limits already set in a browser are sent the first time the Monthly page is opened there. Needs the optional Cloudflare setup and a new `cloud_sync.py push`; without it, limits stay on the device as before.
- Home shows the regular bills of the current part of the month: open on a wide screen, one line to tap on a phone. Days are estimates from past payments, not due dates. The card appears once regular bills are found.
- On a phone, the details of a transfer between your own accounts are easier to read in the Light theme.

## Update (1 Jan 2027): one app, many people
- Patterns page: three cards that give the answer first. A daily calendar with the biggest days, the top five categories with a bar per month, and toll trips by hour and plaza. The rest is folded. This replaces the plaza, category and toll heatmaps.
- Regular bills are grouped by part of the month, and the current part opens by itself. Days are estimates from past payments.
- Importing a statement that overlaps an earlier file no longer adds the same rows twice. A row is skipped only when account, date, amount and running balance all match.
- "How many months you can last without income" now gives one answer first (cash only, usual spending), then a small table. Open a row to see which money it counts. Rows for ASNB, EPF and ASBF appear only if you have them.
- Net worth: assets and debts are now two short cards, each with one bar and one row per kind. Open a row to see the accounts and funds inside it. The separate list of recurring payments is gone; the bill chart shows each last payment date instead.
- Faster menus: code, styles and fonts are now separate files the browser keeps, page data is smaller, and newly typed spending is added after the page appears. Chrome, Edge and Brave also fetch the next page while you point at the menu. Pages with your figures are still never stored by the browser. Run the import once after updating, and restart nginx if you use Docker.
- e-Filing summary: the PDF is now a one-page summary followed by the qualifying items only, and the CSV starts with totals after the LHDN caps. Cinema tickets and ASNB are no longer ticked as qualifying, and extra voluntary EPF contributions count under the life insurance cap instead of PRS.
- Malay and English terms checked against LHDN Form BE 2025 and the DBP dictionary, for example "chargeable income" and "nilai bersih". "Net" on the cards is now "Income minus spending". Labels use one capital letter at the start.
- The Budget box stays a small button until a budget is set. The receipt list and the "Year by year" table fit a phone screen.
- Plain wording on every page in both languages: for example "Filing pack" is now "e-Filing summary" and "Runway" is "How many months you can last without income". Long method notes moved behind "How this is worked out".
- Phone layout: five items in the bottom bar (the rest, theme and language are under "More"), Transactions as short rows grouped by day with filters behind one button, larger touch targets.
- Security: nginx updated to 1.30.9, own account numbers hidden on the pages, optional encrypted backup on another disk (`scripts/secure_backup.py`).
- "Add spending" form: type an expense on your phone and every page updates at once, without the PC. It can be edited or deleted on the Transactions page. Needs the Cloudflare setup; the button is hidden without it.
- `profile.json` can hold the owner's name: the app greets them and speaks to them by name. The app name, colours and icon stay the same for everyone.
- Transaction lists on a phone show the amount without sideways scrolling.
- Personal settings moved out of the code into `profile.json` (copy `profile.example.json`). `FT_HOME` runs the same app on another person's data folder.
- New Home page with a short summary of the latest month. The former Overview is now History.
- Optional online copy on Cloudflare that opens with the PC off (`deploy/cloudflare/`).
- Income minus spending and the savings rate stay hidden until income is recorded. Runway stays hidden until an asset is recorded.
- Light is now the default theme and Malay the default language; both can be switched at the top of each page.
- Medical relief is ticked only for items LHDN lists, such as dental and vaccination. Domestic tourism relief ends after YA 2026.
- New categories: baby supplies, breastfeeding equipment, childcare, education, car service, business, PTPTN, Unifi, U Mobile and Cuckoo.

## Update (31 Dec 2026): exact-match transfer keywords
- A keyword starting with `=` in `force_internal_transfer_keywords` or `merchant_labels` now matches the whole description only. Use it for short bank codes that also appear inside other descriptions, such as `=ESIPYMTDEBIT` for a standing instruction to your own savings. No such rule is enabled by default.
- `ledger_edit.py`: changing a category to or from own-account transfer now updates the transfer flag as well, so totals follow the category.

## Update (31 Dec 2026): recurring bill dates
- The recurring commitments list now uses the latest payment of a bill even when another document names it differently (for example a bank statement and a loan statement). Matching is by category and amount.

## Update (31 Dec 2026): category icons and bill timeline
- Every category has a line icon in the category lists and transaction tables. Icons are drawn for this project (`scripts/assets/cat_icons.js`); add new categories to its `MAP` (a test fails if one is missing).
- Net Worth: "When the bills go out" places each recurring payment on days 1 to 31, with the usual day, the range over the last 6 recorded months and a total per stretch. It is estimated from past payments, not official due dates.

## Update (31 Dec 2026): dashboard design refresh
- One headline KPI panel instead of four boxes, the summary as plain text, theme/language controls on the title row, category and trend columns as cards, larger donut and calendar, one select and scrollbar style, and phone tab labels that fit.
- Fixed: bars in the Monthly, Yearly and Daily Trend charts floated above the axis, so their heights did not match the gridlines (tooltips were correct). The calendar note no longer says "darker means more", which was reversed in the Midnight theme.
- The demo video and GIF still show the previous design.

## Update (31 Dec 2026, later): race photos are not sports relief
- The LHDN sports relief covers equipment, facility rental or entrance, registration for competitions by licensed organisers, and gym or training (checked on hasil.gov.my, 31 Dec 2026). Race photos are not listed, so rows labelled `gambar larian` or `race photo` are no longer ticked as qualifying. They still count as spending. Guide only, not tax advice.

## Update (31 Dec 2026): one-click update, overlap check
- `Update Dashboard.bat` (or `python scripts/update.py`) imports `statements/raw/`, organises receipts, rebuilds the dashboard and runs the audit. It stops at the first failure and names the document that caused it.
- `audit_data.py` now flags charges recorded from two documents (same account, date and amount). The older check needed a balance column, so credit cards were not covered.

## Update (25 Dec 2026): no more double-counted fuel
- A card-paid Setel purchase that later appears on the card statement is now merged into the statement row (station and litre detail kept). Wallet and cash purchases and wallet top-ups stay separate.
- Receipt files linked to a merged row now follow it, so merging no longer leaves broken links in `receipts/manual_links.json`.

## Update (22 Dec 2026): demo video refreshed
- The demo video and GIF preview were rebuilt from the current dashboard (37 seconds, adds a Patterns scene). The demo generator now builds the Patterns page, and screenshots use a throwaway Edge profile. On Windows, run `video/capture_shots.py` from PowerShell; from Git Bash the screenshots came out broken.

## Update (20 Dec 2026): new pages, redesigned Tax and Net Worth, audits
- New pages: **Patterns** (daily spending calendar, toll trips by weekday x hour, plazas x month, categories x month) and **Fuel & Toll Map** (Leaflet heat map of visit counts; coordinates live in a local `geo_places.json` you build, not in git).
- Overview, Yearly and Monthly: donut and running-net charts, category group tabs (`category_groups` in `categories.json`), a year-over-year table with delta pills and a spending calendar heatmap.
- Tax page redesigned around "claimable today": bullet meters for the Filing pack, zakat per year and income by tax status, plus an **estimate card** that applies the LHDN resident rate table (`income_tax` in `tax_rules.json`, checked against hasil.gov.my) with a what-if salary input.
- Net Worth: assets grouped by type with a composition bar, liabilities against assets, runway as month meters, and trend charts without the misleading filled area (the axis does not start at zero, so the chart says so).
- Quality: `audit_contrast.py` (WCAG text plus graphics, privacy-mode leak check), `audit_i18n.py` (untranslated BM text) and `audit_errors.py` (JS errors) run under `check.py --full`; `ledger_edit.py add-receipt` adds a duplicate-guarded receipt row.
- The map reads coordinates from a local `geo_places.json` (not shipped); `_FUEL_ALIAS` in `ft_geo.py` is empty by default so you can add your own station aliases.

## Update (15 Dec 2026): themes, charts, demo video
- Midnight (default) and Light themes share one set of component rules; a theme is only a block of tokens. DM Sans is bundled (self-hosted, OFL).
- Charts: Y-axis on the bar charts, all month labels on phones, the daily chart fits one screen, a redrawn Net Worth trend and a month-end Cash & wallets chart built from statement balances.
- Transactions search ignores symbols and spaces (`7-e` finds `7 eleven`). 7-Eleven is categorised as Food & Drinks.
- Fixes: two stray `}` in `base.css` made browsers silently drop rules (search box touching its table); vertical spacing now follows one scale (`--sp-1..6`); a test guards against stray braces. Hide amounts also blurs descriptions; the sticky table header no longer sits under faded rows.
- `video/`: a 33-second vertical demo video built from fake data, plus the scripts that render it. README now carries the full project pitch.

## Update (14 Dec 2026): engineering upgrades
- Added: atomic ingest, scored one-to-one receipt matching (`reconcile.py`), `ledger_edit.py` (journal), unit tests, `check.py`, `golden.py`, offsite zip backup + restore, cross-file duplicate audit, strict `source_file` rule, split into `ft_*` modules, dashboard assets in `scripts/assets/`. Demo data unaffected.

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

- Dec 2026: Filing pack on the Tax page, single-screen Overview/Monthly/Yearly/Tax layouts, relief-room bars, new categories (Perabot & Peralatan Rumah, Game & Hobi, Penginapan, CCTV & Rumah Pintar), receipt-linking improvements, landing page.

## 3. Open issues

| # | Item | Action |
|---|---|---|
| 1 | Set `self_names` in `categories.json` | First-run setup |
| 2 | Replace example Maybank account numbers | First-run setup |

## 4. Log Round (newest first)

## Round 1 - Template created
- Template created with a demo data generator (`examples/make_demo_data.py`).
