# Financial Tracker (local-first, Malaysia)

A personal finance dashboard that runs on your own PC, with an optional private online copy. You drop in bank / e-wallet / investment
statements and receipts; [Claude Code](https://claude.com/claude-code) reads them, categorises each transaction
(LHDN tax-relief categories first), removes duplicates across sources and builds a static dashboard:
Home, History, Yearly, Monthly, Transactions, Net Worth (with runway), Patterns, Fuel & Toll Map, Tax and Upload pages, in English and Bahasa Melayu.

[![Demo: Financial Tracker in 37 seconds (fake data)](video/preview.gif)](video/where-did-my-money-go.mp4)
*37-second demo with fake data. Click for the full-quality video with sound. It shows an earlier design.*

> **Not tax or financial advice.** Tax figures are a record-keeping guide based on public LHDN pages. Always confirm
> with LHDN or a licensed tax agent. See the disclaimer on the Tax page.

## Where did my money go?

How much did you spend last month? Most people can't say. Your finances probably live in many places: Maybank, CIMB, BSN,
Touch 'n Go, ShopeePay, ASNB, KWSP, plus a pile of receipts. Each uses a different format, so you never see one true picture,
the same spend gets counted twice (receipt + bank line), and tax season means digging for papers. Generic budgeting apps do not
know DuitNow QR, SPayLater, zakat or LHDN reliefs.

**Financial Tracker does one thing: you drop in your statements, and it organizes everything and shows where your money went.**

### How it works

1. **Upload.** Drag in bank, e-wallet, investment or EPF statements, or receipts (the Upload page, or just copy them into `statements/raw/`).
2. **Process.** Claude Code reads PDFs and images, identifies each document, categorises every line and removes duplicates across sources.
3. **See.** It builds a dashboard as plain static HTML. No server needed.

**Why you can trust the numbers:** every parser must pass a balance check (opening balance +/- transactions = closing balance). If the
numbers don't tie, the file is rejected, not silently imported. Every ledger row points back to the document it came from, and every
duplicate decision is visible (date + amount + description).

### A tour of the pages

| Page | The question it answers | What you see |
|---|---|---|
| **Home** | "How is this month going?" | Spending this month against the same days last month, top categories and the latest transactions. |
| **History** | "Am I doing okay lately?" | KPIs (spending, income, net, savings rate), a 12-month trend and a category list. Click a category to open its transactions. A freshness card shows when each account's last statement ends. |
| **Yearly / Monthly** | "Is my spending trending up or down?" | One screen, two columns: charts and categories. Charts have a Y-axis and clear month labels, on a phone too. Category group tabs (fixed, variable, debt), a year-over-year table and a spending calendar heatmap on History. |
| **Transactions** | "Where did that RM40 go?" | Forgiving search (`7-e` finds `7 e` too). Filters for category, date, direction and receipt status. |
| **Net Worth** | "What am I actually worth?" | Assets grouped by type with a composition bar, liabilities against assets, a net-worth trend, a month-end cash and wallets chart built from statement balances, and **runway**: how many months your reachable cash lasts without income, as meters per scenario. |
| **Patterns** | "When and where do I spend?" | A daily spending calendar with the biggest days, your top categories with a small bar per month, and toll trips by hour and by plaza. |
| **Fuel & Toll Map** | "Where do I fill up and pay tolls?" | A heat map of fuel and toll visits (counts, not amounts). Place coordinates come from a local file you build yourself; only the base map tiles load from OpenStreetMap. |
| **Tax** | "What can I claim?" | Malaysian income-tax reliefs by year of assessment, the zakat rebate, and an **e-Filing summary** that separates what is claimed with receipts from what is only potential. An **estimate card** applies the published LHDN rate table to your income, reliefs and rebates (a guide, not a tax computation). |
| **Upload** | "How do I get my data in?" | Drag and drop; the pipeline takes over. |

### What is different here

- **LHDN-first categories.** Every category carries its relief tag and cap, so the Tax page shows what each relief box needs and which receipts are still missing.
- **Receipts as evidence.** Receipts are matched to bank lines by amount, date and merchant, strictly one to one.
- **Split combined payments.** One buy-now-pay-later payment covering five orders becomes five rows, each with its own category. Nothing is counted twice.
- **Cash-basis counting.** Paying a credit-card bill or topping up a wallet is a transfer, not a second expense.
- **Runway.** Cash you can reach (after short-term debt such as credit cards and SPayLater) divided by monthly spending. Useful when income stops.
- **Audit trail.** Manual ledger changes are logged with a reason, and backups run automatically.
- **Local-first.** Statements, ledger and tax papers stay on your PC and out of git. No account, no cloud by default. For phone access there are two optional ways, both behind an email login: a Cloudflare Tunnel to your PC, or a copy of the finished pages on Cloudflare that opens with the PC off.
- **Made for daily use:** English and Bahasa Melayu, two themes, a privacy mode that blurs amounts and an installable phone app (PWA).

### Who it is for

- Employees who want to understand where their salary goes.
- Anyone who claims tax relief and dreads hunting for receipts.
- People with many accounts: banks, e-wallets, EPF, investments, pay-later.
- Freelancers and small business owners who keep personal and business spending apart.

### Questions people ask

| Question | Honest answer |
|---|---|
| Does it connect to my bank? | No, on purpose. You download your own statements, so no credentials are shared. |
| What about cash spending? | It only shows if there is a receipt. That is a known limit. |
| Is this tax advice? | No. It is a record-keeping guide, and the Tax page shows when each rule was last checked. |
| Will it read my bank's statements? | Probably not on day one. Ask Claude to write a parser for it; every parser needs the balance check. |

A one-page overview (EN/BM, with a runway calculator you can try) is in [`landing/index.html`](landing/index.html): open it in a browser.

### What is in the box

- Ledger in one CSV (`transactions_master.csv`), categories in one JSON (`categories.json`), no database.
- Tax page extras: income taxable/exempt table, receipt checklist, per-item Qualifies ticks, CSV export and print. Lifestyle items are auto-ticked only for phones, computers, tablets, books and own-name internet (keywords in `categories.json`).
- **Add spending** form: type an expense on your phone and every page updates at once, even with the PC off. Needs the optional Cloudflare setup; the button stays hidden without it. Receipt photos are not read automatically.
- **Monthly budgets** per category. With the optional Cloudflare setup, every device you sign in on shows the same limits; without it, they stay in that browser.
- **"Can I claim it?" search** on the Tax page: type an item and the year it was bought to see the LHDN relief, its limit, the conditions and the source. Covers 2025 to 2027; anything the sources do not settle says "Not confirmed".
- **Bills this week** on the Home page: regular payments found in your own records. Days are estimates from past payments, not due dates.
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

**Settings:** copy `profile.example.json` to `profile.json` (gitignored) for your name (`owner`, used in the greeting), account names, the first month with complete statements and the language of the update script. Every setting is explained in `scripts/ft_paths.py`.

**Tracking for someone else too?** Do not copy the app. Give each person a data folder with its own `categories.json` and `profile.json` (with a different `offsite_dir`), then set `FT_HOME` to that folder when you run a script:

```powershell
$env:FT_HOME = "D:\Trackers\Partner"; python scripts/update.py; Remove-Item Env:FT_HOME
```

**Without Claude (Windows):** once your statement formats are supported, drop the files in `statements/raw/` and double-click
**`Update Dashboard.bat`** (or run `python scripts/update.py` on any system). It imports, organises receipts, rebuilds the dashboard and audits the ledger.
It stops and names the file if a document cannot be read. Images and unknown formats stay in `raw/` and are listed for you.

**Overlapping documents:** the audit flags charges recorded from two documents (same account, date and amount), for example an online
transaction history and the official statement. It reports them after import and does not delete anything. It cannot see a repeat when the dates differ or one side was split into items.

**Fixing a category:** with Docker running, click a category on the Transactions page to suggest a new one, then run `python scripts/apply_suggestions.py` to review and `--apply` to update the ledger (a backup is made first).

### Supported formats out of the box

Maybank (savings/current/eAdvice/term financing), CIMB Clicks CSV, BSN credit card, Touch 'n Go eWallet, ASNB, KWSP, several receipt types.
**Your bank is probably not on the list** - that is normal. Ask Claude to write a parser for it. Rule: every new parser must include a **balance tally check**
(opening balance +/- transactions = closing balance, otherwise reject the file). See `CLAUDE.md`.

Employer-specific example: the payslip parser (`parse_payslip`) is an example built for one employer's PDF format. Replace or delete it for your own payslips.

## Privacy and safety

- **Encrypted backup on another disk (optional, Windows + 7-Zip).** Set `encrypted_backup_dir` in `profile.json`; `update.py` then makes one weekly. Run `python scripts/secure_backup.py copy-password` once and keep the password in a password manager: without it the copies cannot be opened.
- Your own account numbers show only their last four digits on the pages.
- Statements, ledger, tax documents, receipts and backups are **gitignored**. Check `git status` before every push.
- Nothing is sent to third parties unless you set up the optional online copy (`deploy/cloudflare/README.md`). That copy holds your transactions, on your own Cloudflare account. Do not paste your statements into online converters either.
- If you enable the Cloudflare Tunnel you **must** protect the hostname with Cloudflare Access (email login) first. See `deploy/README.md`.
- Upload endpoint accepts files only (never serves them back), with a file-type allow-list and a 25 MB limit.

## Folder map

```
scripts/        process_statements.py (main), update.py (one-click run, used by Update Dashboard.bat), ft_core/ft_parsers/ft_ledger/ft_render.py (layered modules), reconcile.py (scored receipt matching), ledger_edit.py (journaled manual edits), check.py + golden.py (quality checks), viz_common.py + assets/ (dashboard JS/CSS/i18n), pwa_assets.py (installable phone app: manifest, icons), tax_history.py, organize_receipts.py, backup_data.py
categories.json categories, keywords, tax-relief tags, income tax status, merchant labels
statements/     raw/ (drop here) -> parsed/ (renamed) ; tax/ (BE/EC/zakat statements)
dashboard/      generated pages (gitignored)
deploy/         docker-compose + nginx (+ Cloudflare Tunnel)
examples/       demo data generator
video/          37-second demo video (fake data) + the scripts that render it
```

## Bahasa Melayu (ringkas)

Berapa duit kau belanja bulan lepas? Kebanyakan orang tak tahu. Duit kau ada di banyak tempat: bank, e-wallet, kad kredit dan PayLater,
setiap satu dengan app sendiri. Time cukai pula, kau menyelongkar resit sampai pening.

**Financial Tracker buat satu benda: kau letak penyata, dia susun semuanya dan tunjuk duit pergi mana.** Letak penyata bank/e-wallet/resit
dalam `statements/raw/`, suruh Claude Code **"cek raw"**; dia baca, kategorikan (pelepasan cukai LHDN diutamakan), buang duplikat dan bina
dashboard EN/BM: Ringkasan, Sejarah, Tahunan, Bulanan, Transaksi, Net Worth (termasuk runway), Patterns, Peta minyak & tol, Tax (Ringkasan untuk e-Filing + anggaran cukai) dan Upload.

- **Boleh dipercayai:** setiap parser ada semakan tally (baki awal +/- transaksi = baki akhir); kalau tak padan, fail ditolak.
- **Kira sekali:** bayar kad kredit atau top-up dompet ialah pindahan, bukan belanja kedua; bayaran PayLater dipecah ikut item.
- **Privasi:** data kekal dalam PC (gitignored). Tiada akaun, dan tiada cloud melainkan kau hidupkan sendiri. Tak sambung terus ke bank; kau muat turun penyata sendiri.
- **Had:** belanja tunai hanya nampak kalau ada resit. Bukan nasihat cukai/kewangan.

Mula dengan data demo: `python examples/make_demo_data.py`.

## License

MIT (see `LICENSE`). Third-party libraries keep their own licenses (`pdfplumber` MIT, `pandas` BSD-3).
