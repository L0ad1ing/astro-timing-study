"""
scripts/reanalyse_robust_kp_games1948.py — Part A of docs/prereg_robustness_reanalysis.md on the published sets.

reanalyse_robust --part kp did not reproduce the published confirmation (mismatched C 0.4925, not 0.4881): the
Olympic table extended to 1924-2026 on 2026-10-19 drops more Prize sets in run_bphs_engine.load, which changes
len(sets) and so every mismatched-chart donor draw (seed 7). This runs the same Part A with the old table
(GAMES_1948_2022), which reproduces n, C, mismatched C and dC exactly, so the pre-registered verdict applies.
Writes docs/results_robust_kp_games1948_reproduction.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import run_bphs_engine as RB                              # noqa: E402
from scripts import discovery_v2_parity_check as DV       # noqa: E402

RB.games = lambda jd, slack=3: DV.games(jd, slack, table=DV.GAMES_1948_2022)

import reanalyse_robust as RR                             # noqa: E402  (imports run_bphs_engine, patched above)

if __name__ == "__main__":
    r = RR.kp_arrest(4)
    out = ROOT / "docs" / "results_robust_kp_games1948_reproduction.json"
    out.write_text(json.dumps(r, indent=1))
    print(json.dumps({k: r.get(k) for k in ("n", "c_actual", "c_actual_ci_two_way", "c_mismatched", "checks",
                                            "reproduction", "confirmed_two_way")}))
    print("delta", r["delta"]["delta_c"], r["delta"]["ci95"], "placebo", r["placebo_delta"]["ci95"])
