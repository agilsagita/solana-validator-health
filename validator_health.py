#!/usr/bin/env python3
"""solana-validator-health — monitor kesehatan validator Solana lewat JSON-RPC publik.

Tanpa dependensi eksternal (stdlib saja). Menghasilkan teks, JSON, dan HTML statis.

Pakai:
    python3 validator_health.py                 # ringkasan teks
    python3 validator_health.py --json out.json # simpan JSON
    python3 validator_health.py --html out.html # dasbor statis
    python3 validator_health.py --rpc <url>     # RPC lain

Lisensi: MIT
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
LAMPORTS = 1_000_000_000
SOL = 1_000_000_000  # stake dilaporkan dalam lamports


# --------------------------------------------------------------------------- RPC

def rpc(url: str, method: str, params=None, timeout: float = 25.0, retries: int = 3):
    """Panggil JSON-RPC dengan backoff. Melempar RuntimeError bila gagal total."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode()
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json", "User-Agent": "validator-health/1.0"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                payload = json.loads(r.read().decode())
            if "error" in payload:
                raise RuntimeError(f"{method}: {payload['error']}")
            return payload["result"]
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 429:  # rate-limited: backoff
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"{method}: {last}") from e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = str(e)
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{method}: gagal setelah {retries} percobaan ({last})")


# --------------------------------------------------------------------- analisis

def _stake(v: dict) -> int:
    return int(v.get("activatedStake") or 0)


def concentration(stakes: list[int], pct: float) -> int:
    """Berapa validator yang bersama-sama menguasai `pct` dari total stake."""
    total = sum(stakes)
    if total <= 0:
        return 0
    cum = 0
    for i, s in enumerate(sorted(stakes, reverse=True), 1):
        cum += s
        if cum / total >= pct:
            return i
    return len(stakes)


def analyze(vote: dict, epoch: dict, health: str, slot: int) -> dict:
    cur = vote.get("current") or []
    delinq = vote.get("delinquent") or []
    stakes = [_stake(v) for v in cur]
    total = sum(stakes)
    d_stake = sum(_stake(v) for v in delinq)
    comms = [int(v.get("commission") or 0) for v in cur]
    top10 = sum(sorted(stakes, reverse=True)[:10])

    def pct(a, b):
        return round(100.0 * a / b, 4) if b else 0.0

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rpc_health": health,
        "slot": slot,
        "epoch": epoch.get("epoch"),
        "block_height": epoch.get("blockHeight"),
        "slot_index": epoch.get("slotIndex"),
        "slots_in_epoch": epoch.get("slotsInEpoch"),
        "epoch_progress_pct": round(
            100.0 * (epoch.get("slotIndex") or 0) / (epoch.get("slotsInEpoch") or 1), 2
        ),
        "validators_active": len(cur),
        "validators_delinquent": len(delinq),
        "delinquent_pct": pct(len(delinq), len(cur) + len(delinq)),
        "total_stake_sol": round(total / SOL, 4),
        "delinquent_stake_sol": round(d_stake / SOL, 4),
        "delinquent_stake_pct": pct(d_stake, total + d_stake),
        "stake_for_33_pct": concentration(stakes, 1 / 3),
        "stake_for_50_pct": concentration(stakes, 0.5),
        "stake_for_66_pct": concentration(stakes, 2 / 3),
        "top10_stake_pct": pct(top10, total),
        "commission_zero": comms.count(0),
        "commission_full": comms.count(100),
        "commission_above_10": sum(1 for c in comms if c > 10),
        "commission_median": statistics.median(comms) if comms else 0,
        "worst_delinquent": sorted(
            ({"vote_account": v.get("votePubkey"), "stake_sol": round(_stake(v) / SOL, 4),
              "commission": v.get("commission")} for v in delinq),
            key=lambda x: -x["stake_sol"],
        )[:5],
        "full_commission_validators": sorted(
            ({"vote_account": v.get("votePubkey"), "stake_sol": round(_stake(v) / SOL, 2)}
             for v in cur if int(v.get("commission") or 0) == 100),
            key=lambda x: -x["stake_sol"],
        )[:5],
    }


# ----------------------------------------------------------------------- output

def render_text(m: dict) -> str:
    L = [
        f"Solana validator health — {m['generated_at']}",
        f"RPC {m['rpc_health']} · slot {m['slot']:,} · epoch {m['epoch']} "
        f"({m['epoch_progress_pct']}% selesai)",
        "",
        f"Validator aktif      : {m['validators_active']:,}",
        f"Delinquent           : {m['validators_delinquent']} ({m['delinquent_pct']}%)",
        f"Total stake          : {m['total_stake_sol']:,.2f} SOL",
        f"Stake delinquent     : {m['delinquent_stake_sol']:,.4f} SOL ({m['delinquent_stake_pct']}%)",
        "",
        "Konsentrasi stake",
        f"  33% dikuasai       : {m['stake_for_33_pct']} validator",
        f"  50% dikuasai       : {m['stake_for_50_pct']} validator",
        f"  66% dikuasai       : {m['stake_for_66_pct']} validator",
        f"  share top-10       : {m['top10_stake_pct']}%",
        "",
        "Komisi validator",
        f"  0%                 : {m['commission_zero']}",
        f"  >10%               : {m['commission_above_10']}",
        f"  100% (delegator 0) : {m['commission_full']}",
        f"  median             : {m['commission_median']}%",
    ]
    if m["worst_delinquent"]:
        L += ["", "Delinquent terbesar"]
        for v in m["worst_delinquent"]:
            L.append(f"  {v['stake_sol']:>12,.4f} SOL  komisi {v['commission']}%  {v['vote_account']}")
    return "\n".join(L)


def render_html(m: dict) -> str:
    rows = "".join(
        f"<tr><td class=k>{k}</td><td class=v>{v}</td></tr>"
        for k, v in [
            ("Epoch", f"{m['epoch']} ({m['epoch_progress_pct']}%)"),
            ("Validator aktif", f"{m['validators_active']:,}"),
            ("Delinquent", f"{m['validators_delinquent']} ({m['delinquent_pct']}%)"),
            ("Total stake", f"{m['total_stake_sol']:,.2f} SOL"),
            ("Stake delinquent", f"{m['delinquent_stake_sol']:,.4f} SOL"),
            ("33% stake", f"{m['stake_for_33_pct']} validator"),
            ("50% stake", f"{m['stake_for_50_pct']} validator"),
            ("66% stake", f"{m['stake_for_66_pct']} validator"),
            ("Share top-10", f"{m['top10_stake_pct']}%"),
            ("Komisi 100%", f"{m['commission_full']} validator"),
        ]
    )
    return f"""<!doctype html><meta charset=utf-8>
<title>Solana validator health</title>
<style>
:root{{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b949e;--acc:#7ee787;--warn:#ffa657}}
body{{background:var(--bg);color:var(--fg);font:15px/1.6 ui-sans-serif,system-ui,sans-serif;
margin:0;padding:40px 24px;max-width:760px;margin:0 auto}}
h1{{font-size:20px;margin:0 0 4px}}
.sub{{color:var(--dim);font-size:13px;margin-bottom:28px}}
table{{width:100%;border-collapse:collapse;margin-bottom:8px}}
td{{padding:9px 0;border-bottom:1px solid #1f2937}}
.k{{color:var(--dim)}} .v{{text-align:right;font-variant-numeric:tabular-nums}}
.warn{{color:var(--warn)}}
footer{{color:var(--dim);font-size:12px;margin-top:28px}}
</style>
<h1>Solana validator health</h1>
<div class=sub>{m['generated_at']} · RPC {m['rpc_health']} · slot {m['slot']:,}</div>
<table>{rows}
<tr><td class=k>Komisi &gt;10%</td><td class="v warn">{m['commission_above_10']}</td></tr>
</table>
<footer>Sumber: JSON-RPC publik Solana. Data mentah, tanpa API berbayar. MIT.</footer>
"""


def main() -> int:
    p = argparse.ArgumentParser(description="Monitor kesehatan validator Solana")
    p.add_argument("--rpc", default=os.environ.get("SOLANA_RPC", DEFAULT_RPC))
    p.add_argument("--json", metavar="FILE")
    p.add_argument("--html", metavar="FILE")
    a = p.parse_args()

    try:
        health = rpc(a.rpc, "getHealth")
        slot = rpc(a.rpc, "getSlot")
        epoch = rpc(a.rpc, "getEpochInfo")
        vote = rpc(a.rpc, "getVoteAccounts", [{"keepUnstakedDelinquents": False}])
    except RuntimeError as e:
        print(f"GAGAL: {e}", file=sys.stderr)
        return 1

    m = analyze(vote, epoch, health, slot)
    print(render_text(m))

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=2, ensure_ascii=False)
        print(f"\nJSON -> {a.json}")
    if a.html:
        with open(a.html, "w", encoding="utf-8") as f:
            f.write(render_html(m))
        print(f"HTML -> {a.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
