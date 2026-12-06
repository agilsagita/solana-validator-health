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

## License

MIT — see [LICENSE](LICENSE).

## Bahasa Indonesia

Dokumentasi lengkap dalam Bahasa Indonesia ada di [README.id.md](README.id.md).
