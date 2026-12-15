# Financial Tracker (local-first, Malaysia)

A personal finance dashboard that runs **entirely on your own PC**. You drop in bank / e-wallet / investment
statements and receipts; [Claude Code](https://claude.com/claude-code) reads them, categorises each transaction
(LHDN tax-relief categories first), removes duplicates across sources and builds a static dashboard:
Overview, Yearly, Monthly, Net Worth (with runway), Tax and Upload pages, in English and Bahasa Melayu.

**Demo video (33 s, vertical, fake data):** [`video/where-did-my-money-go.mp4`](video/where-did-my-money-go.mp4)

**Presenting this project?** Talk track in [English](docs/PITCH.md) and [Bahasa Melayu](docs/PITCH.ms.md).

> **Not tax or financial advice.** Tax figures are a record-keeping guide based on public LHDN pages. Always confirm
> with LHDN or a licensed tax agent. See the disclaimer on the Tax page.

## Why this exists

Money in Malaysia is scattered: Maybank, CIMB, BSN, Touch 'n Go, ShopeePay, ASNB, KWSP, plus receipts. Each uses a different format,
so you never see one true picture, the same spend gets counted twice (receipt + bank line), and tax season means digging for papers.
Generic budgeting apps do not know DuitNow QR, SPayLater, zakat or LHDN reliefs.

What is different here:

- **LHDN-first categories.** Every category carries its relief tag and cap, so the Tax page shows what each relief box needs and which receipts are still missing.
- **Runway.** Cash you can reach (after short-term debt such as credit cards and SPayLater) divided by monthly spending, shown as a base and an actual figure. Useful when income stops.
- **Trust you can audit.** Every parser must pass a balance tally check, and every duplicate decision is visible (date + amount + description).
- **Local-first.** Statements, ledger and tax papers stay on your PC and out of git.

A one-page overview (EN/BM, with a runway calculator you can try) is in [`landing/index.html`](landing/index.html): open it in a browser.

## What you get

- Ledger in one CSV (`transactions_master.csv`), categories in one JSON (`categories.json`), no database.
- Duplicate / self-transfer detection that you can inspect (date + amount + description).
- Tax page: a **Filing pack** (reliefs grouped by LHDN cap: claimable with receipts today vs potential, per-item Qualifies ticks, CSV export and print), income taxable/exempt table, receipt checklist, zakat paid vs claimed. Lifestyle items are auto-ticked only for phones, computers, tablets, books and own-name internet (keywords in `categories.json`).
- Net Worth + Runway (months you can live without income).
- Optional Docker nginx (`127.0.0.1` only) + Cloudflare Tunnel for phone access, and an Upload page that drops files into `statements/raw/`.

## Requirements

| Need | Why |
|---|---|
| Python 3.10+ | `pip install -r requirements.txt` (`pdfplumber`, `pandas`) |
| Claude Code (your own account) | Reads statements, writes parsers for your banks, categorises |
| Docker (optional) | nginx server, Upload page, phone access. Without it you can still open `dashboard/*.html` as files |
| Git | Keep your scripts versioned (your data stays out of git, see `.gitignore`) |

## Quick start (demo, 2 minutes)

```powershell
pip install -r requirements.txt
python examples/make_demo_data.py        # fake data, nothing real
python scripts/process_statements.py     # builds dashboard/*.html
start dashboard/index.html
python examples/make_demo_data.py --clean   # remove demo data before using real data
```

## Using your own data

1. Open this folder in Claude Code. It reads `CLAUDE.md` automatically.
2. Edit `categories.json` -> `self_names` (your name exactly as printed on bank statements) so transfers between your own accounts are not counted as spending.
3. Put statements/receipts in `statements/raw/` (or use the Upload page), then tell Claude: **"check raw"**.
4. Claude parses, renames files into `statements/parsed/`, updates the ledger and rebuilds the dashboard.

### Supported formats out of the box

Maybank (savings/current/eAdvice/term financing), CIMB Clicks CSV, BSN credit card, Touch 'n Go eWallet, ASNB, KWSP, several receipt types.
**Your bank is probably not on the list** - that is normal. Ask Claude to write a parser for it. Rule: every new parser must include a **balance tally check**
(opening balance +/- transactions = closing balance, otherwise reject the file). See `CLAUDE.md`.

Employer-specific example: the payslip parser (`parse_payslip`) is an example built for one employer's PDF format. Replace or delete it for your own payslips.

## Privacy and safety

- Statements, ledger, tax documents, receipts and backups are **gitignored**. Check `git status` before every push.
- Nothing is sent to third parties by this project. Do not paste your statements into online converters either.
- If you enable the Cloudflare Tunnel you **must** protect the hostname with Cloudflare Access (email login) first. See `deploy/README.md`.
- Upload endpoint accepts files only (never serves them back), with a file-type allow-list and a 25 MB limit.

## Folder map

```
scripts/        process_statements.py (main), ft_core/ft_parsers/ft_ledger/ft_render.py (layered modules), reconcile.py (scored receipt matching), ledger_edit.py (journaled manual edits), check.py + golden.py (quality checks), viz_common.py + assets/ (dashboard JS/CSS/i18n), pwa_assets.py (installable phone app: manifest, icons), tax_history.py, organize_receipts.py, backup_data.py
categories.json categories, keywords, tax-relief tags, income tax status, merchant labels
statements/     raw/ (drop here) -> parsed/ (renamed) ; tax/ (BE/EC/zakat statements)
dashboard/      generated pages (gitignored)
deploy/         docker-compose + nginx (+ Cloudflare Tunnel)
examples/       demo data generator
```

## Bahasa Melayu (ringkas)

Dashboard kewangan peribadi yang jalan sepenuhnya dalam PC anda. Letak penyata bank/e-wallet/resit dalam `statements/raw/`,
suruh Claude Code **"cek raw"**; dia baca, kategorikan (kategori pelepasan cukai LHDN diutamakan), buang duplikat dan bina dashboard
EN/BM. Data kekal dalam PC (gitignored). Mula dengan data demo: `python examples/make_demo_data.py`. **Bukan nasihat cukai/kewangan.**

## License

MIT (see `LICENSE`). Third-party libraries keep their own licenses (`pdfplumber` MIT, `pandas` BSD-3).
