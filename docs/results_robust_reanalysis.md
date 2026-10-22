# Robustness re-analysis - results (run 2026-10-22)

Pre-registration: `docs/prereg_robustness_reanalysis.md` (2026-10-19, amended the same day, both before any run).
Results: `results_robust_all_20261022_0802.json` (`scripts/reanalyse_robust.py --part all`) and
`results_robust_kp_games1948_reproduction.json` (`scripts/reanalyse_robust_kp_games1948.py`).
The verdicts below apply the pre-registered rules; nothing was tuned after seeing the data.

## Part A - KP-modern Arrest, half 1: NOT CONFIRMED under clustered inference

**First run: no verdict, by the reproduction rule.** `reanalyse_robust --part kp` recomputed n 615 and C 0.5201
exactly, but a mismatched C of 0.4925 (published 0.4881), so dC 0.0276 instead of 0.032.

**Cause found.** On 2026-10-19 the Olympic table was extended from 1948-2022 to 1924-2026. `run_bphs_engine.load`
drops Prize sets during a Games, so it now keeps fewer sets (27,291 in half 1), and the mismatched-chart donors are
drawn by index over all sets (`draw_donors`, seed 7). Every donor therefore changed, Arrest included.
`reanalyse_robust_kp_games1948.py` reruns Part A with the old table (`GAMES_1948_2022`) and nothing else changed. It
reproduces n, C, mismatched C and dC to 4 decimals (`reproduction.matches: true`), so the pre-registered verdict
applies to it.

| | Published (iid bootstrap) | Two-way clustered (person x date cluster) | Criterion |
|---|---|---|---|
| C(actual) | 0.520 [0.5035, 0.5396] | 0.520 **[0.499, 0.541]** | lower bound > 0.5: **fails** |
| dC vs mismatched | +0.032 [+0.0045, +0.0591] | +0.032 [+0.0022, +0.0617] | lower bound > 0: passes |
| Placebo dC | | [-0.038, +0.029] | lower bound <= 0: passes |

615 sets, 511 people, 483 date clusters (largest 18; 210 sets share a cluster). Pigeonhole interval for C:
[0.486, 0.556] (does not agree with a pass either).

**Verdict:** "not confirmed under clustered inference". As pre-registered, every claim citing
`results_kp_modern_arrest_confirm_20261004_0621.json` is downgraded to "suggestive".

The run with the new table (different donors, so a different analysis, reported for completeness) gives
dC +0.0276 [-0.0003, +0.0554], also failing.

## Part B - harmonic model, half 0

Sets kept by calendar-month CV: about half of each type (the 7-day boundary buffer). The audit is clean in every
type: no person, date or year-month shared with training, and training and validation dates at least 15 days apart.

1. **Leak diagnosis: reverse leak confirmed.** The old person + event-month folds give a null C (no signal by
   construction) below 0.48 in 11 of 12 types (0.388 Death to 0.479 Illness; Accident 0.487). The grouped-CV numbers
   in `results_harmonic_leakcheck_20261001_1130.json` are withdrawn as evidence in either direction.
2. **Scheme check** (calendar-month null C within 0.5 +- 0.02): passes for Death 0.496, Marriage 0.497,
   Death_of_relative 0.489, Prize 0.508, Career_Peak 0.505, Divorce 0.495. Fails for Arrest 0.525, Job_Start 0.530,
   Job_End 0.542, Trial 0.542, Illness 0.537, Accident 0.472. These six get no verdict (all are small types,
   121-316 kept sets, with 3 null repetitions).
3. **Candidates: none.** No type's HARMONIC-minus-AGE Bonferroni lower bound is above 0 (largest: Career_Peak
   +0.065 [-0.022, +0.153]). Death (-0.294), Marriage (-0.052) and Prize (-0.108) are significantly *worse* than age.
4. **SKY flags** (two-way interval excludes 0.5; flagged for review, not interpreted): Death SKY C 0.537
   [0.515, 0.560] and Prize 0.438 [0.377, 0.499]. A sky-only model knows the season, and deaths are seasonal
   (winter excess mortality); the Prize sets are award dates with a fixed calendar. Neither is a personal-chart effect.

## What this changes

- The one "passed" result of the study, KP-modern arrests on half 1, does not pass with intervals that respect shared
  people and dates. It stays a suggestive lead at most.
- The person + event-month folds used for model-based results since 2026-10-04 are biased towards C < 0.5, because a
  date that is one set's event can be another set's control in a different fold. Results quoted under that scheme
  (the 706-feature model's 0.472-0.510, the harmonic "leak blocked" column) are biased low. Comparisons inside one
  scheme (real vs wrong chart, model vs age) share the bias, and the leak-free rerun of the harmonic model also finds
  nothing, so no null conclusion reverses.
- Rule-engine results (fixed rules, no fitted model) are unaffected by the fold problem.

The cloud reviewer's expectation, written before the run: Part A "not confirmed" slightly more often than not; Part
B old null below 0.5, month CV null ~0.5, no candidates. All of these held.
