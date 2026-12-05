#!/usr/bin/env python3
"""Append one row per Solana epoch to data/epochs.csv.

Idempotent: running twice in the same epoch does not duplicate the row.
Fails loudly with a non-zero exit and no partial writes when the RPC is
unavailable, because a silently missing row is worse than a visible gap.

This is the Milestone 1 deliverable (cross-epoch time series) running
ahead of the grant, so the repository can show real history instead of
promising one.
"""

from __future__ import annotations

import csv
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import validator_health as vh  # noqa: E402

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CSV_PATH = os.path.join(DATA_DIR, "epochs.csv")

# Column order is the schema. Documented in data/SCHEMA.md.
COLUMNS = [
    "epoch",
    "recorded_at_utc",
    "slot",
    "rpc_health",
    "epoch_progress_pct",
    "validators_active",
    "validators_delinquent",
    "delinquent_pct",
    "total_stake_sol",
    "delinquent_stake_sol",
    "delinquent_stake_pct",
    "stake_for_33_pct",
    "stake_for_50_pct",
    "stake_for_66_pct",
    "top10_stake_pct",
    "commission_zero",
    "commission_above_10",
    "commission_full",
    "commission_median",
]


def collect(rpc_url: str) -> dict:
    """Fetch raw RPC data and turn it into the metric dict."""
    health = vh.rpc(rpc_url, "getHealth")
    slot = vh.rpc(rpc_url, "getSlot")
    epoch = vh.rpc(rpc_url, "getEpochInfo")
    vote = vh.rpc(rpc_url, "getVoteAccounts", [{"keepUnstakedDelinquents": False}])
    return vh.analyze(vote, epoch, health, slot)


def read_existing(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def atomic_write(path: str, rows: list[dict]) -> None:
    """Write via temp file + rename so a crash never leaves a half CSV."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main() -> int:
    rpc_url = os.environ.get("SOLANA_RPC", vh.DEFAULT_RPC)

    try:
        m = collect(rpc_url)
    except RuntimeError as e:
        print(f"GAGAL: {e}", file=sys.stderr)
        return 1

    epoch = m.get("epoch")
    if epoch is None:
        print("GAGAL: epoch tidak ada di respons RPC", file=sys.stderr)
        return 1

    m["recorded_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    rows = read_existing(CSV_PATH)
    same = [r for r in rows if str(r.get("epoch")) == str(epoch)]

    if same:
        # Same epoch: keep the newest sample for that epoch, no duplicate row.
        rows = [r for r in rows if str(r.get("epoch")) != str(epoch)]
        rows.append(m)
        rows.sort(key=lambda r: int(r["epoch"]))
        atomic_write(CSV_PATH, rows)
        print(f"epoch {epoch}: diperbarui (tidak diduplikasi)")
    else:
        rows.append(m)
        rows.sort(key=lambda r: int(r["epoch"]))
        atomic_write(CSV_PATH, rows)
        print(f"epoch {epoch}: baris baru ditambahkan")

    print(f"total baris: {len(rows)}")
    if len(rows) >= 2:
        prev = rows[-2]
        d_del = m["validators_delinquent"] - int(prev["validators_delinquent"])
        d_stake = m["total_stake_sol"] - float(prev["total_stake_sol"])
        print(f"delta vs epoch {prev['epoch']}: delinquent {d_del:+d}, stake {d_stake:+,.2f} SOL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
