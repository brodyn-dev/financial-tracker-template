# Pitch: Financial Tracker in two minutes

*A talk track for presenting the project. Every claim below is something the code or docs in this repo already do. Demo with the bundled fake data, never a real ledger.*

## Opening (30 seconds)

> "How much did you spend last month? Most people can't say. Your money sits in several places: banks, e-wallets, credit cards and buy-now-pay-later accounts. Each has its own app, and none shows the whole picture. Then tax season arrives and you're digging through months of receipts.
>
> **Financial Tracker** does one thing. You drop in your statements, and it organizes everything and shows where your money went."

## How it works

1. **Upload.** Drag in bank, e-wallet, investment or EPF statements, or receipts.
2. **Process.** It reads PDFs and images, identifies each document type, categorizes every line and removes duplicates across sources.
3. **See.** It generates a dashboard as plain static HTML.

**Why you can trust it:** every parser runs a balance check (opening balance ± transactions = closing balance). If the numbers don't tie, the file is rejected, not silently imported. Every ledger row points back to the document it came from.

## Page-by-page tour

| Page | The question it answers | What to show |
|---|---|---|
| **Overview** | "Am I doing okay lately?" | KPIs (spending, income, net, savings rate), a 12-month trend and a category list. Click a category to open its transactions. A freshness card shows when each account's last statement ends. |
| **Yearly / Monthly** | "Is my spending trending up or down?" | One screen, two columns: charts and categories. Charts have a Y-axis and clear month labels, also on a phone. |
| **Transactions** | "Where did that RM40 go?" | Forgiving search (`7-e` finds `7 e` too). Filters for category, date, direction and receipt status. |
| **Net Worth** | "What am I actually worth?" | Assets minus liabilities, a net-worth trend and a month-end cash and wallets chart built from statement balances. |
| **Tax** | "What can I claim?" | Malaysian income-tax reliefs by year of assessment, the zakat rebate, and a Filing Pack that separates what is claimed with receipts from what is only potential. |
| **Upload** | "How do I get my data in?" | Drag and drop; the pipeline takes over. |

## Under the hood

- **Flexible categories, tax-first.** New categories appear when new kinds of spending do, each mapped to Malaysian tax-relief rules.
- **Receipts as evidence.** Receipts are matched to bank lines by amount, date and merchant, strictly one to one.
- **Split combined payments.** One buy-now-pay-later payment covering five orders becomes five rows, each with its own category.
- **Cash-basis counting.** Paying a credit-card bill or topping up a wallet is a transfer, not a second expense.
- **Audit trail.** Manual ledger changes are logged with a reason, and backups run automatically.
- **Built for real use:** English and Bahasa Melayu, two themes, a privacy mode that blurs amounts and an installable phone app (PWA).

## The privacy close

> "Your data never leaves your computer. No account, no cloud, no company selling your habits. For phone access there is an optional tunnel you protect with email login, and that part is your choice."

## Who it's for

- Employees who want to understand where their salary goes.
- Anyone who claims tax relief and dreads hunting for receipts.
- People with many accounts: banks, e-wallets, EPF, investments, pay-later.
- Freelancers and small business owners who keep personal and business spending apart.

## Closing line

> "It doesn't ask you to change your habits. Download your statements like you always do, and the answers are already there."

## Likely questions

| Question | Honest answer |
|---|---|
| "Does it connect to my bank?" | No, on purpose. You download your own statements, so no credentials are shared. |
| "What about cash spending?" | It only shows if there is a receipt. That is a stated limit. |
| "Is this tax advice?" | No. It is a record-keeping guide, and the Tax page shows when each rule was last checked. |
| "Can I use it for my own banks?" | Yes. Parsers and categories need tuning to your banks; see the README. |

## Presenting tips

| Do | Don't |
|---|---|
| Demo with the sample data | Show a real ledger |
| Open with a striking question ("How much do your small RM1–15 purchases add up to each month?") | Open with a tech stack |
| State the limits plainly | Invent savings figures |
| End on privacy | End on a flat "thank you" |

A 33-second vertical demo video is in [`../video/`](../video/).
