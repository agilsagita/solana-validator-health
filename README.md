# solana-validator-health

Solana validator health from **public JSON-RPC** — no paid API, no backend, no external
dependencies. Python standard library only.

One command, runs on any laptop or server.

## Why this exists

Solana has 638 active validators and roughly 416 million SOL staked, but no free tool that
answers three questions a delegator actually has: *which validators are delinquent, how
much stake do they hold, and how concentrated is the network today?*

There is one gap that per-validator dashboards do not surface as a number: **validators
charging 100% commission.** Delegators there earn nothing, with no warning. This tool lists
them explicitly instead of hiding them.

## Real output (mainnet, 6 December 2026, epoch 1106)

```
RPC ok · slot 478,052,065 · epoch 1106 (60.2% complete)

Active validators    : 638
Delinquent           : 36 (5.3412%)
Total stake          : 415,871,088.31 SOL
Stake delinquent     : 247,790.0235 SOL (0.0595%)

Stake concentration
  controlling 33%    : 18 validators
  controlling 50%    : 40 validators
  controlling 66%    : 75 validators
  top-10 share       : 24.7745%

Validator commission
  0%                 : 209
  >10%               : 67
  100% (0 delegators): 63
  median             : 5.0%
```

Reproduce with `python3 validator_health.py`.

## Usage

```bash
python3 validator_health.py                       # text summary
python3 validator_health.py --json out.json       # save JSON
python3 validator_health.py --html out.html       # static HTML dashboard
python3 validator_health.py --rpc <URL>           # alternate RPC (or env SOLANA_RPC)
```

Exit code `0` on success, `1` when the RPC fails completely. No traceback is shown to the
user.

## Tests

Offline, no network required:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

```
Ran 12 tests in 0.002s
OK
```

Covered: stake concentration math (even distribution, one dominant validator, monotonicity
across thresholds, zero total), commission counts, epoch progress, delinquent ordering,
empty input, and text/HTML rendering.

## Failure behaviour (tested, not asserted)

| Test | Result |
|---|---|
| Normal RPC | exit 0, 24 metrics |
| RPC host does not resolve | `GAGAL: getHealth: gagal setelah 3 percobaan (...)`, exit **1** |
| RPC alive, wrong path (HTTP 405) | `GAGAL: getHealth: HTTP 405`, exit **1** |
| HTTP 429 (rate limited) | exponential backoff, 3 attempts before giving up |
| Override via `SOLANA_RPC` | works |

The principle: **fail loudly rather than quietly produce a wrong number.** A metric that
cannot be fetched is never invented.

## Metrics produced (24)

- **Identity & status** — `generated_at`, `rpc_health`, `slot`, `epoch`, `block_height`,
  `slot_index`, `slots_in_epoch`, `epoch_progress_pct`
- **Validators** — `validators_active`, `validators_delinquent`, `delinquent_pct`,
  `delinquent_stake_sol`, `delinquent_stake_pct`
- **Concentration** — `total_stake_sol`, `stake_for_33_pct`, `stake_for_50_pct`,
  `stake_for_66_pct`, `top10_stake_pct`
- **Commission** — `commission_zero`, `commission_above_10`, `commission_full`,
  `commission_median`, `full_commission_validators`
- **Findings** — `worst_delinquent` (address, stake, commission)

## Cross-epoch time series

`archive_epoch.py` appends one row per Solana epoch to `data/epochs.csv`, so the tool reports how the
network *changed* instead of only what it looks like right now.

```bash
python3 archive_epoch.py
```

```
epoch 1106: baris baru ditambahkan
total baris: 1
```

- **Idempotent** — running it twice inside the same epoch updates that row instead of duplicating it.
- **Atomic** — written to a temp file, then `os.replace()`. A crash never leaves a half-written CSV.
- **Fail-loud** — a dead RPC or failed DNS exits 1 with no partial write, so a gap in the data shows up
  as a gap instead of as an invented number.

The schema (19 columns, units, and the RPC field each one comes from) is in [data/SCHEMA.md](data/SCHEMA.md).
This runs hourly on my machine, so `data/epochs.csv` keeps growing for as long as the project lives.

### Read `epoch_progress_pct` before comparing epochs

A row is a snapshot taken at a moment *inside* an epoch, not a summary of the whole epoch. Delinquency is
highest early in an epoch, because a validator that missed its leader slots has not voted yet — it is not
necessarily broken, just not caught up. Comparing a row from `epoch_progress_pct = 7.7%` against one from
`99.9%` measures the epoch clock, not the network.

On 6–12 December 2026 the archive shows delinquents going 35 → 45. That is almost entirely this artefact:
the last row was captured at 7.7% of epoch 1112, while every earlier row was captured above 96%. Measured
back-to-back at the *same* epoch phase, the figure moved by roughly one validator.

Anyone publishing a "the network is degrading" claim from this CSV without checking that column is
publishing a bug in their own analysis. That includes me — I nearly did.

## Build status

![tests](https://github.com/agilsagita/solana-validator-health/actions/workflows/tests.yml/badge.svg)

Two jobs run in GitHub Actions: unit tests on Python 3.11 / 3.12 / 3.13 (offline, no network) and one live
smoke test against the public RPC daily. The second job is `continue-on-error` on purpose — a public RPC
being down is a network condition, not a code failure.

CI also enforces the "stdlib only" claim mechanically: any non-stdlib `import` fails the build, so this
claim cannot quietly go stale.

## Used in

- **Medium article (Indonesian)** — *62 Validator Solana Memungut Komisi 100%. Delegatornya Dapat Nol.*
  ([read](https://medium.com/@agilbayusagita/62-validator-solana-memungut-komisi-100-delegatornya-dapat-nol-da845582d9a4))
  — explains validator commission and stake concentration using the figures from this tool.

The full list of consumers and third-party integrations is in [INTEGRATIONS.md](INTEGRATIONS.md).

## License

MIT — see [LICENSE](LICENSE).

## Bahasa Indonesia

Dokumentasi lengkap dalam Bahasa Indonesia ada di [README.id.md](README.id.md).
