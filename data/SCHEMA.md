# SCHEMA — `data/epochs.csv`

Satu baris per epoch Solana. Ditulis oleh `archive_epoch.py`.

## Sifat file

- **Idempoten.** Menjalankan skrip dua kali dalam epoch yang sama tidak menambah baris; sampel terbaru
  untuk epoch itu yang disimpan.
- **Atomik.** Ditulis ke file sementara lalu `os.replace()`. Kalau RPC gagal, file tidak tersentuh sama
  sekali — tidak ada baris separuh jadi.
- **Gagal keras.** RPC mati, DNS gagal, HTTP 4xx/5xx → exit 1 dan tidak ada tulisan. Celah data harus
  terlihat sebagai celah, bukan sebagai angka yang dikarang.

## Kolom

| # | Kolom | Tipe | Satuan | Sumber RPC |
|---|---|---|---|---|
| 1 | `epoch` | int | — | `getEpochInfo.epoch` |
| 2 | `recorded_at_utc` | ISO-8601 | UTC | waktu skrip dijalankan |
| 3 | `slot` | int | — | `getSlot` |
| 4 | `rpc_health` | string | — | `getHealth` (`ok` bila sehat) |
| 5 | `epoch_progress_pct` | float | persen | `slotIndex / slotsInEpoch × 100` |
| 6 | `validators_active` | int | validator | panjang `current` di `getVoteAccounts` |
| 7 | `validators_delinquent` | int | validator | panjang `delinquent` di `getVoteAccounts` |
| 8 | `delinquent_pct` | float | persen | delinquent ÷ (aktif + delinquent) |
| 9 | `total_stake_sol` | float | SOL | Σ stake aktif (lamports ÷ 1e9) |
| 10 | `delinquent_stake_sol` | float | SOL | Σ stake delinquent |
| 11 | `delinquent_stake_pct` | float | persen | stake delinquent ÷ (aktif + delinquent) |
| 12 | `stake_for_33_pct` | int | validator | validator terkecil yang cukup menahan ⅓ stake |
| 13 | `stake_for_50_pct` | int | validator | sama, ambang 50% |
| 14 | `stake_for_66_pct` | int | validator | sama, ambang ⅔ |
| 15 | `top10_stake_pct` | float | persen | pangsa 10 validator terbesar |
| 16 | `commission_zero` | int | validator | jumlah validator komisi 0% |
| 17 | `commission_above_10` | int | validator | jumlah validator komisi >10% |
| 18 | `commission_full` | int | validator | jumlah validator komisi 100% |
| 19 | `commission_median` | float | persen | median komisi seluruh validator aktif |

## Peringatan: jangan bandingkan lintas-epoch tanpa melihat `epoch_progress_pct`

Satu baris adalah potret pada satu titik **di dalam** sebuah epoch, bukan ringkasan epoch itu.

Angka delinquent paling tinggi di awal epoch, karena validator yang melewatkan slot kepemimpinannya belum
memutuskan vote — belum tentu rusak, hanya belum mengejar. Membandingkan baris pada `epoch_progress_pct`
7% dengan baris pada 99% mengukur jam epoch, bukan kesehatan jaringan.

Contoh nyata dari arsip ini (6–12 Des 2026): delinquent tercatat naik 35 → 45. Hampir seluruhnya artefak —
baris terakhir diambil pada 7,7% epoch 1112, sedangkan semua baris sebelumnya di atas 96%. Diukur pada fase
epoch yang sama, angkanya bergerak sekitar satu validator.

## Catatan pembulatan

- Stake dibulatkan 4 desimal SOL. Presisi ini cukup untuk agregat ratusan juta SOL tanpa memotong stake
  kecil menjadi nol.
- Persentase dibulatkan 4 desimal.
- Angka stake berasal dari `activatedStake` yang dilaporkan node. Node yang tertinggal (stale) akan
  menghasilkan angka stale — karena itu `rpc_health` dan `slot` ikut dicatat, supaya kondisi itu
  terlihat, bukan tersembunyi.

## Kompatibilitas

Penambahan kolom baru di akhir file aman untuk pembaca lama. Menghapus atau mengubah urutan kolom
**tidak** aman; versi berikutnya yang melakukannya wajib menyertakan kolom `schema_version`.
