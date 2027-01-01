# Papar dashboard di fon (Docker + Cloudflare Tunnel + Access)

Dashboard = fail HTML statik dalam `../dashboard/` (dijana `scripts/process_statements.py`). nginx serve folder tu;
`cloudflared` jadi pintu masuk dari internet tanpa buka port router. PC + Docker kena hidup.

## Langkah (sekali sahaja)

1. **Uji tempatan dulu** (PC ni sahaja): `docker compose up -d` dalam folder `deploy/` → buka `http://127.0.0.1:8788/index.html`.
2. **Cloudflare Zero Trust → Networks → Tunnels → Create tunnel** (jenis Cloudflared). Nama cth `fintracker`. Pilih **Docker**, salin token.
   Letak dalam `deploy/.env` sebagai `TUNNEL_TOKEN=...` (salin dari `.env.example`). Jangan tampal token dalam chat.
3. Tab **Published application / Public hostname**: hostname cth `fin.example.com` → Service `http://web:80`.
   Hostname yang sama MESTI ditambah dalam `server_name` di `nginx.conf` (Host lain ditolak), kemudian `docker compose restart web`.
4. **WAJIB sebelum hidupkan tunnel — Cloudflare Access:** Zero Trust → Access → Applications → Add → Self-hosted.
   Domain = hostname tadi. Policy: **Allow → Emails → emel anda sahaja**. Login method: One-time PIN (percuma).
5. Hidupkan tunnel: `docker compose --profile tunnel up -d`.
6. **Sahkan keselamatan:** buka hostname dalam tab **incognito** → mesti keluar halaman login Cloudflare, BUKAN dashboard.
   Kalau dashboard terus keluar, `docker compose --profile tunnel down` serta-merta dan semak policy Access.

## Harian
- Jana semula dashboard seperti biasa (`python scripts/process_statements.py`); fon nampak versi baharu bila refresh.
- Henti: `docker compose down`.

## Dos & don'ts
- Do: guna `127.0.0.1:8788` untuk uji; biar tunnel sahaja jadi laluan luar.
- Do: purge cache Cloudflare tak perlu - page dan data dihantar `Cache-Control: no-store`; hanya `assets/` (nama berubah ikut kandungan), `fonts/` dan `vendor/` disimpan pelayar.
- Don't: ubah port ke `0.0.0.0` / buka port di router.
- Don't: hidupkan tunnel sebelum Access siap.
- Don't: commit `deploy/.env`.
