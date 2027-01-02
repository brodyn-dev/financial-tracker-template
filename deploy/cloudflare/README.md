# Open the dashboard with your PC off (optional)

A copy of the finished pages is kept on Cloudflare Workers behind an email login. Your PC is only needed to process documents and publish.

| What | Where |
|---|---|
| Dashboard pages (they contain all your transactions) | Cloudflare, behind the login |
| Files from the Upload page, category suggestions | A private inbox (KV) until your PC collects them, then deleted there |
| Receipt ticks, monthly budget limits | The same private storage (KV), with a copy on your PC each time it collects |
| Receipt files | Your PC only, unless you turn on "Receipts on your phone" below |
| Statements, payslips, tax papers, the ledger | Your PC only, never sent |

Skip this folder if you want everything to stay on your PC.

## Set up

You need a Cloudflare account with a domain on it, and Node.js.

1. Cloudflare Zero Trust -> Access -> Applications -> add a self-hosted app for your address. Allow only your own email, by one-time PIN.
2. Copy `wrangler.example.jsonc` to `wrangler.jsonc` and change the address.
3. Open the address. The login page URL holds both values: `https://<team>.cloudflareaccess.com/...?kid=<AUD>`. Put them in `TEAM_DOMAIN` and `POLICY_AUD`.
4. `npx wrangler@4.177.0 login`, then `npx wrangler@4.177.0 kv namespace create fintracker-inbox`. Copy the id into `wrangler.jsonc`.
5. `python scripts/cloud_sync.py push`
6. Open the address in a private window. It must show the login page, not the dashboard.

After that, `Update Dashboard.bat` collects uploads and publishes by itself. If the audit fails, the online copy is left unchanged.

## Receipts on your phone (off by default)

Add `"online_receipts": true` to `profile.json` and publish again. Linked receipts then open from any device, behind the same login.

- Kept on the PC: receipts that show an IC number or one of your own full account numbers, payslips and statements linked as proof, and anything that could not be read. Run `python scripts/receipts_online.py` to see the list before you publish.
- The check reads every page with the OCR built into Windows, on your PC. OCR can misread, so look through your receipts if that worries you. On Mac and Linux there is no OCR, so nothing is published.
- Receipts can still show your name, address or phone number. Anyone who can open your login email can open them.
- To take them offline, remove the setting and publish again.

## Limits

- A new receipt opens on your phone only after your PC has processed and published it.
- Receipt ticks and budget limits can take about a minute to show on another device.
- `push` needs all three values and refuses to run without them. The Worker checks the login token itself as well.
