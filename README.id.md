# solana-validator-health

Monitor kesehatan validator Solana lewat **JSON-RPC publik** — tanpa API berbayar, tanpa backend, tanpa
dependensi eksternal. Hanya Python standard library.

Satu perintah, jalan di laptop atau server mana pun.

## Kenapa alat ini ada

Solana punya 639 validator aktif dan 420 juta SOL ter-stake, tapi tidak ada alat gratis berbahasa
Indonesia yang menjawab: *validator mana yang delinquent, berapa stake yang mereka kuasai, dan seberapa
terkonsentrasi jaringan hari ini?*

Ada satu celah yang jarang ditampilkan UI mana pun: **validator yang memungut komisi 100%.** Delegator di
sana menerima nol reward, tanpa peringatan. Alat ini menampilkannya sebagai daftar, bukan disembunyikan.

## Hasil nyata (mainnet, 5 Des 2026, epoch 1105)

```
RPC ok · epoch 1105

Validator aktif      : 638
Delinquent           : 35 (5,20%)
Total stake          : 419.957.338,93 SOL
Stake delinquent     : 423.878,08 SOL

Konsentrasi stake
  33% dikuasai       : 18 validator
  50% dikuasai       : 39 validator
  66% dikuasai       : 74 validator
  share top-10       : 24,70%

Komisi validator
  0%                 : 209
  >10%               : 67
  100% (delegator 0) : 63
  median             : 5%
```

## Pakai

```bash
python3 validator_health.py                       # ringkasan teks
python3 validator_health.py --json out.json       # simpan JSON
python3 validator_health.py --html out.html       # dasbor HTML statis
python3 validator_health.py --rpc <URL>           # RPC lain (atau env SOLANA_RPC)
```

Kode keluar `0` bila sukses, `1` bila RPC gagal total. Tidak ada traceback ke pengguna.

## Test

Test offline, tanpa jaringan:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

```
Ran 12 tests in 0.002s
OK
```

Yang diuji: perhitungan konsentrasi stake (distribusi merata, satu validator dominan, monotonisitas antar
ambang, total nol), hitungan komisi, progres epoch, pengurutan delinquent, daftar kosong, dan render
teks/HTML.

## Ketahanan yang sudah diuji

| Uji | Hasil |
|---|---|
| RPC normal | exit 0, 24 metrik |
| Host RPC tidak ada (DNS gagal) | `GAGAL: getHealth: gagal setelah 3 percobaan (...)`, exit **1** |
| RPC hidup tapi path salah (HTTP 405) | `GAGAL: getHealth: HTTP 405`, exit **1** |
| HTTP 429 (rate-limit) | backoff eksponensial 3 percobaan sebelum menyerah |
| Override lewat `SOLANA_RPC` | jalan |

Prinsipnya: **gagal terang-terangan, bukan diam-diam menghasilkan angka salah.** Metrik yang tidak bisa
diambil tidak akan dikarang.

## Metrik yang dihasilkan (24)

- **Identitas & status** — `generated_at`, `rpc_health`, `slot`, `epoch`, `block_height`, `slot_index`,
  `slots_in_epoch`, `epoch_progress_pct`
- **Validator** — `validators_active`, `validators_delinquent`, `delinquent_pct`
- **Stake** — `total_stake_sol`, `delinquent_stake_sol`, `delinquent_stake_pct`, `stake_for_33_pct`,
  `stake_for_50_pct`, `stake_for_66_pct`, `top10_stake_pct`
- **Komisi** — `commission_zero`, `commission_above_10`, `commission_full`, `commission_median`
- **Daftar** — `worst_delinquent` (5 terbesar), `full_commission_validators` (5 terbesar)

## Deret waktu antar-epoch

`archive_epoch.py` menambahkan satu baris per epoch ke `data/epochs.csv`, sehingga Anda bisa membandingkan
kondisi jaringan dari waktu ke waktu alih-alih menebak dari satu snapshot.

```bash
python3 archive_epoch.py
```

```
epoch 1106: baris baru ditambahkan
total baris: 1
```

Sifatnya:

- **Idempoten** — dijalankan dua kali dalam epoch yang sama, tidak menambah baris duplikat.
- **Atomik** — ditulis lewat file sementara lalu `os.replace()`. Kalau RPC gagal, CSV tidak tersentuh.
- **Gagal keras** — RPC mati atau DNS gagal menghasilkan exit 1 tanpa tulisan sebagian, jadi celah data
  terlihat sebagai celah.

Skema lengkap 19 kolom ada di [data/SCHEMA.md](data/SCHEMA.md): satuan tiap kolom dan field RPC asalnya.
Arsip ini berjalan otomatis tiap jam di mesin saya, jadi `data/epochs.csv` di repo ini terus bertambah
selama proyek hidup.

## Dipakai di

- **Artikel Medium (Bahasa Indonesia)** — *62 Validator Solana Memungut Komisi 100%. Delegatornya Dapat
  Nol.* ([baca](https://medium.com/@agilbayusagita/62-validator-solana-memungut-komisi-100-delegatornya-dapat-nol-da845582d9a4))
  — menjelaskan komisi validator dan konsentrasi stake memakai angka dari alat ini.

Daftar lengkap konsumen dan integrasi ada di [INTEGRATIONS.md](INTEGRATIONS.md).

## Lisensi

MIT — lihat [LICENSE](LICENSE).
