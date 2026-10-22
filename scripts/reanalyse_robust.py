"""
scripts/reanalyse_robust.py — the robustness re-analysis of docs/prereg_robustness_reanalysis.md. Needs the data
(data/astro_master_data.db); run on the owner's PC.

  python scripts/reanalyse_robust.py --part kp [--workers N]           # KP-modern Arrest, half 1, clustered CIs
  python scripts/reanalyse_robust.py --part harmonic [--null-reps 3]   # harmonic model, half 0: old folds vs month CV

Part kp re-scores the half-1 KP-modern Arrest confirmation (docs/results_kp_modern_arrest_confirm_*.json) with
intervals clustered by person and event date; no new data, rules or score variants. Part harmonic reruns AGE /
HARMONIC / SKY per event type under the old person + event-month folds and under calendar-month CV, each with a
null calibration (the same CV on data with the case date reassigned at random). Writes docs/results_robust_*.json.

Amendment 2026-10-19 (before any run; prereg section of the same name): shared dates are date clusters (event dates
within +-CLUSTER_DAYS days) for the two-way intervals and the null; month CV drops sets within --buffer-days of a
month boundary; the old folds' null rebuilds grouped_folds from the null's event dates; Part A must reproduce the
published confirmation (n, C, mismatched C, dC) or it gives no verdict; Part B loads rows in a fixed order and drops
Prize sets during an Olympic Games (as run_bphs_engine does).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src import models as Mo   # noqa: E402
from src import robust as RO   # noqa: E402

CLUSTER_DAYS = 3                # date_clusters: event dates within +-3 days are one shared date
PUBLISHED_KP = ROOT / "docs" / "results_kp_modern_arrest_confirm_20261004_0621.json"


def reproduction(r: dict) -> dict:
    """Part A's recomputed n, C, mismatched C and dC against the published confirmation (4 decimals, as written)."""
    w = json.loads(PUBLISHED_KP.read_text())["Arrest"]["weighted"]
    pub = {"n": w["n"], "c_actual": w["c_actual"], "c_mismatched": w["c_mismatched"], "delta_c": w["delta"]["delta_c"]}
    now = {"n": r["n"], "c_actual": r["c_actual"], "c_mismatched": r["c_mismatched"], "delta_c": r["delta"]["delta_c"]}
    return {"published_file": PUBLISHED_KP.name, "published": pub, "recomputed": now,
            "matches": all(pub[k] == now[k] for k in pub)}


def kp_arrest(workers: int) -> dict:
    import run_bphs_engine as RB
    from src.rules import engine as E
    src = ("KP modern",)
    rules = [r for r in E.load_rules()[0] if r["kind"] == "timing" and RB._src_ok(r, src)]
    sets, fired = RB.compute(1, workers, 0, src)
    rel = RB.relevance(rules)
    dirs = np.array([1 if r["predicts"]["direction"] == "+" else -1 for r in rules], np.float32)
    ids = RB.sets_of("Arrest", sets)
    Sa, Ma, ka = RB.scores(ids, sets, fired, "Arrest", rel, "actual", "weighted", dirs)
    Sm, Mm, km = RB.scores(ids, sets, fired, "Arrest", rel, "mismatched", "weighted", dirs)
    k = ka & km
    kept = [sets[i] for i, ok in zip(ids, k) if ok]
    persons, dates = [s["name"] for s in kept], RO.date_clusters(kept, CLUSTER_DAYS)
    ca, cm = Mo.per_set_c(Sa[k], Ma[k]), Mo.per_set_c(Sm[k], Mm[k])
    Spa, Mpa, kpa = RB.placebo(Sa, Ma, "Arrest")
    Spm, Mpm, kpm = RB.placebo(Sm, Mm, "Arrest")
    kp = kpa & kpm
    pkept = [sets[i] for i, ok in zip(ids, kp) if ok]
    pa, pm = Mo.per_set_c(Spa[kp], Mpa[kp]), Mo.per_set_c(Spm[kp], Mpm[kp])
    delta = RO.cluster_delta(cm, ca, persons, dates, 1)
    placebo = RO.cluster_delta(pm, pa, [s["name"] for s in pkept], RO.date_clusters(pkept, CLUSTER_DAYS), 1)
    c_ci = RO.cluster_ci(ca, persons, dates)
    checks = {"beats_mismatched": delta["ci95"][0] > 0, "above_chance": c_ci[0] > 0.5,
              "placebo_clean": placebo["ci95"][0] <= 0}
    r = {"timing_rules": len(rules), "half": 1, "n": int(k.sum()), "c_actual": round(float(ca.mean()), 4),
         "c_actual_ci_two_way": c_ci, "c_actual_ci_iid": Mo.bootstrap_ci(ca),
         "c_actual_ci_pigeonhole": RO.pigeonhole_ci(ca, persons, dates),
         "c_mismatched": round(float(cm.mean()), 4), "delta": delta, "placebo_delta": placebo,
         "date_clusters": {"days": CLUSTER_DAYS, **RO.cluster_summary(dates)}, "checks": checks,
         "pigeonhole_agrees": delta["ci95_pigeonhole"][0] > 0 and RO.pigeonhole_ci(ca, persons, dates)[0] > 0.5}
    # The prereg re-scores the PUBLISHED result. If the rules, engine code, data or cache changed since, this is a
    # different analysis, and its verdict would silently replace the published one: refuse it (None).
    r["reproduction"] = rep = reproduction(r)
    r["confirmed_two_way"] = all(checks.values()) if rep["matches"] else None
    if not rep["matches"]:
        r["WARNING"] = ("does not reproduce the published confirmation (see reproduction): no verdict; find the "
                        "difference (rules, engine code, data, cache) before interpreting anything here")
    return r


def _cv_old(X, M, folds, cols):
    return Mo.per_set_c(Mo.cross_validated_scores(X, M, folds, cols)[0], M)


def _cv_month(X, M, g, names, cols):
    oof = RO.month_cv_scores(X, M, g, names, cols)
    return np.where(g >= 0, Mo.per_set_c(np.where(M, oof, -np.inf), M), np.nan)


def harmonic(cats, null_reps: int, k: int, buffer_days: int, out: Path, report: dict) -> None:
    import run_harmonic_pipeline as R
    from harmonic_date_leak_check import grouped_folds
    from src import harmonic_features as H
    hf, ab = H.HarmonicFeaturizer(), H.AgeBaseline()
    cols, sky = hf.default_columns(), np.intersect1d(hf.groups()["sky"], hf.default_columns())
    # rows in a fixed order (the Death subsample no longer depends on the file's row order) and no Prize sets during
    # an Olympic Games, as in run_bphs_engine.load; the published harmonic runs used neither
    train = R.sets_for((0,), ordered=True, drop_games=True)
    report["loader"] = {"ordered_rows": True, "prize_olympics_dropped": True}
    for cat in cats or R.CATS:
        t0 = time.time()
        cs = [s for s in train if s["category"] == cat]
        names = persons = [s["name"] for s in cs]
        dates = RO.date_clusters(cs, CLUSTER_DAYS)               # shared-date key: null and two-way intervals
        folds, g = grouped_folds(cs), RO.month_groups(cs, k, buffer_days)
        keep = g >= 0
        Xa, Ma = Mo.matrix(cs, featurizer=ab)
        X, M = Mo.matrix(cs, featurizer=hf)
        r = {"sets": len(cs), "month_cv": RO.cv_audit(cs, g),
             "date_clusters": {"days": CLUSTER_DAYS, **RO.cluster_summary(dates)}}

        def old_cv(X_, M_, c, picked=None):
            # null: grouped_folds rebuilt from the null's event dates (the case moved to column `picked`), so the
            # folds group by the event month the null actually has. month_groups uses every valid date of a set,
            # so it is the same under the null and is not rebuilt.
            f = folds if picked is None else grouped_folds([{"name": s["name"], "jds": [s["jds"][j]]}
                                                            for s, j in zip(cs, picked)])
            return _cv_old(X_, M_, f, c)

        for scheme, cv in (("event_month_folds", old_cv),
                           ("calendar_month_cv", lambda X_, M_, c, picked=None: _cv_month(X_, M_, g, names, c))):
            ca, ch, cs_ = cv(Xa, Ma, ab.default_columns()), cv(X, M, cols), cv(X, M, sky)
            ca, ch, cs_ = ca[keep], ch[keep], cs_[keep]          # the same sets under both schemes
            p, d = [x for x, ok in zip(persons, keep) if ok], dates[keep]
            r[scheme] = {"age_c": round(float(ca.mean()), 4), "harmonic_c": round(float(ch.mean()), 4),
                         "sky_c": round(float(cs_.mean()), 4), "sky_c_ci_two_way": RO.cluster_ci(cs_, p, d),
                         "delta_harmonic_vs_age": RO.cluster_delta(ca, ch, p, d, len(R.CATS)),
                         "null": RO.null_calibration(lambda Xn, Mn, pk: cv(Xn, Mn, cols, pk)[keep], X, M, dates,
                                                     null_reps)}
        r["seconds"] = round(time.time() - t0)
        report["harmonic"][cat] = r
        out.write_text(json.dumps(report, indent=2))
        o, n = r["event_month_folds"], r["calendar_month_cv"]
        print(f"{cat:18s} n={len(cs):5d} kept={int(keep.sum())} | old: SKY {o['sky_c']} null {o['null']['null_c_mean']}"
              f" | month CV: SKY {n['sky_c']} HARM {n['harmonic_c']} AGE {n['age_c']} null {n['null']['null_c_mean']}"
              f" dC {n['delta_harmonic_vs_age']['delta_c']} bonf {n['delta_harmonic_vs_age']['ci_bonferroni']}",
              flush=True)
        del X, M


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=("kp", "harmonic", "all"), default="all")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--null-reps", type=int, default=3)
    ap.add_argument("--month-groups", type=int, default=3)
    ap.add_argument("--buffer-days", type=int, default=7, help="month CV: drop sets within this many days of a boundary")
    ap.add_argument("--cats", nargs="*", help="harmonic: event types (default: all of run_harmonic_pipeline.CATS)")
    a = ap.parse_args()
    out = ROOT / "docs" / f"results_robust_{a.part}_{datetime.now():%Y%m%d_%H%M}.json"
    report = {"run_at": datetime.now(timezone.utc).isoformat(), "prereg": "docs/prereg_robustness_reanalysis.md",
              "month_groups": a.month_groups, "buffer_days": a.buffer_days, "cluster_days": CLUSTER_DAYS,
              "null_reps": a.null_reps, "harmonic": {}}
    if a.part in ("kp", "all"):
        report["kp_modern_arrest"] = r = kp_arrest(a.workers)
        out.write_text(json.dumps(report, indent=2))
        print(f"KP Arrest half 1: n={r['n']} C {r['c_actual']} two-way {r['c_actual_ci_two_way']} "
              f"(iid {r['c_actual_ci_iid']}) dC {r['delta']['delta_c']} {r['delta']['ci95']} placebo "
              f"{r['placebo_delta']['ci95']} -> " + {True: "CONFIRMED", False: "not confirmed",
                                                     None: "NO VERDICT"}[r["confirmed_two_way"]], flush=True)
        if not r["reproduction"]["matches"]:
            print("!! Part A does NOT reproduce the published confirmation:", r["reproduction"], flush=True)
    if a.part in ("harmonic", "all"):
        harmonic(a.cats, a.null_reps, a.month_groups, a.buffer_days, out, report)
    print("written", out)


if __name__ == "__main__":
    main()
