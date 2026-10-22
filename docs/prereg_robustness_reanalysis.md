# Pre-registration - robustness re-analysis (committed 2026-10-19, before any run on real data)

Prompted by a code review (2026-10-19) that found two problems in how results were tested. Script:
`scripts/reanalyse_robust.py`; tools: `src/robust.py`; synthetic tests: `tests/test_robust.py`.

## The two problems
1. **Intervals assume independent sets.** `models.bootstrap_ci` and `run_harmonic_pipeline.paired_delta` resample
   sets iid. But one person can have several sets, and many people share an event date (award nights,
   co-defendants, spouses), so the intervals are too narrow. This matters most where a verdict sits on a narrow
   margin: the half-1 KP-modern Arrest confirmation (dC +0.032, 95% [+0.0045, +0.0591]; C 0.520 [0.5035, 0.5396]).
2. **The date-leak check had a leak of its own.** `harmonic_date_leak_check.grouped_folds` groups by person and by
   *event* year-month. Controls sit on the same calendar date in other years. So a date that is one set's event can
   be another set's control in a different fold, and a model that recognises a date's sky marks it as a "control"
   when it is a validation event. That pushes C *below* 0.5. In a simulation with no signal and 30% of events on
   shared dates, this gave C 0.45-0.49. The published grouped-CV results (SKY C 0.336 Death, 0.340 Marriage,
   0.388 Death_of_relative) are consistent with this bias, not with an anti-signal.

## Methods (fixed now)
- **Two-way clustered intervals.** Cameron-Gelbach-Miller variance of a mean, clustered by person and by event
  date (calendar day of the case), with G/(G-1) corrections, and never below either one-way variance. Normal 95%
  interval; Bonferroni intervals use z at 0.05/(2 x n_tests). Owen's pigeonhole bootstrap (conservative, about
  sqrt 2 too wide without clustering) and the old iid interval are also reported. They do not decide anything.
- **Calendar-month CV.** Fold = calendar month % 3 of every valid date of the set. Sets spanning two folds are
  dropped. Each validation fold is scored by a model trained on the other folds, minus every person with a set in
  the validation fold. Training and validation therefore share no person, exact date or year-month; this is
  checked and reported per type (`month_cv.shared_with_training`, which must be all zero). The cost: no transfer of
  annual-cycle (Sun-season) information between folds. Under whole-year controls, that information is constant
  within a set anyway.
- **Null calibration.** The case is moved to a random valid date of each set. All sets sharing an event date move
  by the same offset, so the null keeps the shared-date structure. The same CV is then rerun. Three repetitions
  per type and scheme (`--null-reps 3`).

## Part A - KP-modern Arrest, half 1 (the existing data; no new rules, types or score variants)
Same sets, rules and weighted engine score as `scripts/confirm_kp_modern_arrest.py`. Only the intervals change.
- **CONFIRMED stands** only if all three original criteria hold with two-way clustered 95% intervals:
  - dC lower bound > 0;
  - C(actual) lower bound > 0.5;
  - placebo dC lower bound <= 0.
- **Otherwise** the result is reported as "not confirmed under clustered inference", and every claim citing
  `results_kp_modern_arrest_confirm_20261004_0621.json` is downgraded to "suggestive".
- Whether the pigeonhole interval agrees is reported, as a footnote.

## Part B - harmonic model, half 0 (training half only; half 1 is not touched)
Every type in `run_harmonic_pipeline.CATS`. AGE, HARMONIC and SKY run under (i) the old event-month folds and
(ii) calendar-month CV, on the same sets (those kept by (ii)).
1. **Leak diagnosis.** The old folds' null C (HARMONIC model) is below 0.48 in a majority of types → the reverse
   leak is confirmed, and the grouped-CV numbers in `results_harmonic_leakcheck_20261001_1130.json` are withdrawn
   as evidence of anything (in either direction).
2. **Scheme check.** Calendar-month CV is accepted only if its null C is within 0.5 +- 0.02 in every type. A type
   that fails this gets no verdict.
3. **Candidates.** A type is a candidate only if, under calendar-month CV:
   - HARMONIC beats AGE with the two-way Bonferroni lower bound > 0 (n_tests = len(CATS)); and
   - HARMONIC C exceeds that type's null C mean.

   A candidate is not a finding: it needs its own pre-registered test on data never used. That excludes half 1,
   which the lock-box confirmation already used.
4. SKY C under calendar-month CV is reported with its two-way interval. A sky-only C whose interval excludes 0.5
   in either direction is flagged for review, not interpreted.

## Expectation (mine, before running)
- Part A: the two-way interval for dC widens; the lower bound likely still sits near zero. I expect "not confirmed"
  slightly more often than not.
- Part B: the old folds' null sits below 0.5, and calendar-month CV gives null ~0.5. SKY C under it is ~0.5. No
  harmonic candidates.

## Amendment 2026-10-19 (before any run)
A second review of the code above (same day, still before any run on real data) found that the design could
not see some of its own failure modes. What changed, and why:

1. **Old folds' null now uses folds built from the null's event dates.** `grouped_folds` groups by the *event*
   month. The null moves the case to another year (and by up to a day), but the folds were built once from the
   real event months, so in the null they no longer group by the event the model sees and the reverse leak
   disappears from it. Simulation (no signal, smooth +-3-day model, +-1-day jittered shared dates, 12 seeds):
   old folds 0.4375 on the data, 0.507 in the null with the stale folds, 0.456 with folds rebuilt per null
   repetition. `null_permutation` now returns the column moved into the case slot; the script rebuilds
   `grouped_folds` from it. `month_groups` uses every valid date of a set, so it is identical under the null
   (tested) and is not rebuilt.
2. **Month CV gets a boundary buffer.** Grouping by calendar month still let a validation date on 31 January sit
   one day from a training date on 1 February; a model that is smooth in time treats them as one sky. With no
   signal and +-1-day jitter on shared dates, month CV without a buffer gave C 0.5067 (+-3-day model) and 0.5124
   (+-7-day), and the null with exact-date keys (0.4998) could not show it. Now every set with a valid date within
   `buffer_days` = 7 of a boundary with another month group is dropped, so training and validation dates are at
   least 15 days apart. `cv_audit` reports that distance (`min_train_val_days`, must be >= 15) and the sets
   dropped by the buffer (`dropped_buffer`). Simulation, 12 seeds: C 0.5000 (+-3 days), 0.5000 (+-7), 0.5018
   (+-15, whose window just reaches the 15-day gap), null 0.4997-0.5000; cost: about 48% of sets are dropped.
   The scheme check of Part B (null C within 0.5 +- 0.02) is unchanged.
3. **Shared dates are date clusters.** The null keys and the date dimension of the two-way intervals (Parts A
   and B) were the exact event day, so the same awards night recorded as the 14th by one source and the 15th by
   another counted as two dates. Now: connected components of event dates within +-3 days (`date_clusters`,
   `CLUSTER_DAYS = 3`). Three days covers +-1-day recording jitter with margin; at this study's density event-only
   chains stay short (simulated 3,000 sets over 74 years: largest cluster 8). Also linking a set's control dates
   to other sets' events (the whole-year lattice) was tried and rejected: it chains into one giant cluster
   (largest 1,035 of 3,000 sets at +-3 days; 7,999 of 8,000), which leaves no between-cluster variation to
   measure. Cluster counts are reported per analysis.
4. **Part A must reproduce the published confirmation first.** If the recomputed n, C(actual), C(mismatched) or
   dC differ from `results_kp_modern_arrest_confirm_20261004_0621.json` (4 decimals), the rules, the engine code,
   the data or the cache changed since; the output records the mismatch prominently and gives no verdict
   (`confirmed_two_way: null`) instead of a verdict on a different analysis.
5. **Part B loading.** (a) Prize sets whose event falls during an Olympic Games are dropped, as
   `run_bphs_engine.load` always did and the harmonic pipeline did not (`sets_for(..., drop_games=True)`); the
   Games table now covers 1924-2026 (it covered 1948-2022 only, though events run to 2026-09-30). (b) Rows are read
   in a fixed order (`ORDER BY name, event_date, event_category, event_label`; `sets_for(..., ordered=True)`), so
   the 3,000-set Death subsample does not depend on the database file's physical row order. Both are opt-in;
   the published harmonic numbers are not recomputed.
6. Not changed: the criteria, the thresholds, `--null-reps 3`, `k = 3`, the types, half 1 untouched in Part B.

Limitation, stated before running: month CV removes date and boundary leakage, not era effects. If events of a
type cluster in particular years across months (wars, crackdowns), a model can learn "eventful years" and give
C > 0.5 without any astrology; the null destroys that clustering, so it would show as actual > null. A Part B
candidate therefore still needs its own pre-registered test.
