# Pitch: Financial Tracker dalam dua minit (BM)

*Skrip untuk membentang projek ini. Setiap dakwaan di bawah memang dibuat oleh kod atau dokumen dalam repo ini. Demo guna data rekaan yang disertakan, jangan guna ledger sebenar.*

## Pembukaan (30 saat)

> "Berapa duit kau belanja bulan lepas? Kebanyakan orang tak tahu. Duit kau ada di banyak tempat: bank, e-wallet, kad kredit dan PayLater. Setiap satu ada app sendiri, tiada gambaran penuh. Time cukai pula, kau menyelongkar resit sampai pening.
>
> **Financial Tracker** buat satu benda: kau letak penyata, dia susun semuanya dan tunjuk duit pergi mana."

## Cara ia berfungsi

1. **Upload:** seret penyata bank, e-wallet, pelaburan atau KWSP, atau resit.
2. **Proses:** sistem baca PDF dan gambar, kenal pasti jenis, kategorikan setiap baris dan buang duplicate merentas sumber.
3. **Lihat:** dashboard dijana sebagai HTML statik biasa.

**Kenapa boleh dipercayai:** setiap parser ada semakan tally (baki awal ± transaksi = baki akhir). Kalau tak padan, fail ditolak, bukan dimasukkan senyap. Setiap baris ledger menunjuk ke dokumen asalnya.

## Tur page demi page

| Page | Soalan yang dijawab | Apa ditunjuk |
|---|---|---|
| **Overview** | "Aku okay ke bulan-bulan ni?" | KPI (belanja, pendapatan, net, savings rate), trend 12 bulan, senarai kategori. Klik kategori untuk buka transaksinya. Kad kesegaran data tunjuk bila penyata terakhir setiap akaun. |
| **Yearly / Monthly** | "Trend aku naik atau turun?" | Satu skrin dua lajur: carta dan kategori. Carta ada paksi-Y dan label bulan yang jelas, di telefon juga. |
| **Transactions** | "Mana duit RM40 tu pergi?" | Carian longgar (`7-e` jumpa `7 e` juga). Tapis ikut kategori, tarikh, arah dan status resit. |
| **Net Worth** | "Aku sebenarnya bernilai berapa?" | Aset tolak liabiliti, trend net worth dan carta tunai dan dompet hujung bulan daripada baki penyata. |
| **Tax** | "Apa boleh aku tuntut?" | Pelepasan cukai pendapatan Malaysia ikut tahun taksiran, rebat zakat, dan Filing Pack yang asingkan apa yang dituntut dengan resit daripada yang cuma potensi. |
| **Upload** | "Macam mana nak masuk data?" | Seret dan lepas; pipeline ambil alih. |

## Di belakang tabir

- **Kategori fleksibel, LHDN dulu.** Kategori baru muncul bila jenis belanja baru muncul, setiap satu dipetakan ke pelepasan cukai Malaysia.
- **Resit sebagai bukti.** Resit dipadankan dengan baris bank ikut jumlah, tarikh dan pedagang, 1:1.
- **Pecah bayaran gabungan.** Satu bayaran PayLater untuk lima pesanan jadi lima baris, setiap satu dengan kategori sendiri.
- **Kira asas tunai.** Bayar kad kredit atau top-up dompet ialah pindahan, bukan belanja kedua.
- **Jejak audit.** Perubahan ledger manual direkod dengan sebab, dan sandaran berjalan automatik.
- **Untuk kegunaan sebenar:** BM dan EN, dua tema, mod privasi yang kaburkan jumlah dan app telefon yang boleh dipasang (PWA).

## Penutup privasi

> "Data kau tak keluar dari komputer kau. Tiada akaun, tiada cloud, tiada syarikat jual tabiat kau. Untuk akses telefon ada tunnel pilihan yang kau lindungi dengan login emel, dan itu pilihan kau."

## Siapa sesuai

- Pekerja yang nak faham ke mana gaji pergi.
- Yang tuntut pelepasan cukai dan malas cari resit.
- Yang ada banyak akaun: bank, e-wallet, KWSP, pelaburan, PayLater.
- Freelancer dan peniaga kecil yang perlu asingkan belanja peribadi dan perniagaan.

## Ayat penutup

> "Bukan app yang suruh kau tukar tabiat. Kau muat turun penyata macam biasa, dan jawapan dah tersedia."

## Soalan lazim

| Soalan | Jawapan jujur |
|---|---|
| "Boleh sambung terus ke bank?" | Tak, sengaja. Kau muat turun penyata sendiri, jadi tiada kata laluan dikongsi. |
| "Belanja tunai?" | Cuma nampak kalau ada resit. Itu had yang diakui. |
| "Ini nasihat cukai?" | Bukan. Ia panduan rekod, dan page Tax tunjuk bila setiap peraturan disemak. |
| "Boleh guna untuk bank aku?" | Boleh. Parser dan kategori perlu disesuaikan; lihat README. |

## Tip membentang

| Do | Don't |
|---|---|
| Demo dengan data rekaan | Tunjuk ledger sebenar |
| Buka dengan satu soalan mengejut ("Belanja kecil RM1–15 kau berapa sebulan?") | Buka dengan senarai teknologi |
| Akui had dengan jelas | Reka angka jimat |
| Tutup dengan privasi | Tutup dengan "terima kasih" kosong |

Video demo menegak 33 saat ada dalam [`../video/`](../video/).
