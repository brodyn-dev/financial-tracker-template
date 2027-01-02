# Open the dashboard with your PC off (optional)

A copy of the finished pages is kept on Cloudflare Workers behind an email login. Your PC is only needed to process documents and publish.

| What | Where |
|---|---|
| Dashboard pages (they contain all your transactions) | Cloudflare, behind the login |
| Files from the Upload page, category suggestions | A private inbox (KV) until your PC collects them, then deleted there |
| Receipt ticks, monthly budget limits | The same private storage (KV), with a copy on your PC each time it collects |
| Receipt files, statements, tax papers, the ledger | Your PC only, never sent |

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

## Limits

- Receipt images open only on the PC.
- Receipt ticks and budget limits can take about a minute to show on another device.
- `push` needs all three values and refuses to run without them. The Worker checks the login token itself as well.
