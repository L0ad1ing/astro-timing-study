"""
src/robust.py — inference that survives shared people and shared dates (review 2026-10-19).

Three tools, used by scripts/reanalyse_robust.py (docs/prereg_robustness_reanalysis.md):

1. cluster_ci / cluster_delta: intervals clustered two ways, by person and by event date (Cameron-Gelbach-
   Miller variance; Owen's pigeonhole bootstrap as a conservative check). The iid bootstrap of
   models.bootstrap_ci / run_harmonic_pipeline.paired_delta treats sets as independent, but one person has
   several sets and many people share an event date (award nights, co-defendants, spouses), so its
   intervals are too narrow.
2. month_groups / month_cv_scores: cross-validation by calendar month-of-year. Fold = month % k of every valid
   date in the set (sets spanning two groups are dropped), and each validation fold is scored by a model
   trained on the other groups WITHOUT any validation person. No exact date, year-month or person is shared
   between training and validation. With k = 3 a month m and m + 6 share a group, so the half-year control
   offsets (ASTRO_OFFSETS=half) stay inside one group too.
   Why not scripts/harmonic_date_leak_check.grouped_folds: it groups by person and EVENT month only. A date
   that is one set's event is another set's control in a different fold, so validation events meet their own
   sky as training controls: a reverse leak that pushes C below 0.5 (simulated 0.45-0.49 at no signal when
   30% of events share a date). The old function stays as it was, so published numbers reproduce.
3. null_permutation: the case is reassigned to a random valid date of each set, the SAME offset for every set
   sharing an event date, so the null keeps the shared-date structure. Rerunning a CV on it shows what that
   CV gives with no signal: ~0.5 for a sound scheme; grouped_folds should show its bias here.

Amendment 2026-10-19 (second review, before any run): month groups alone still leaked across month boundaries
(a validation date on 31 Jan and a training date on 1 Feb are one day apart; a model that is smooth in time
sees them as the same sky). month_groups now also drops every set with a valid date within `buffer_days` of a
month-group boundary, so training and validation dates are always >= 2 * buffer_days + 1 days apart
(cv_audit reports the minimum). Shared dates are keyed by date_clusters (event dates within +-days of each
other, so +-1-day recording jitter counts as one date) for the null and for the two-way clustering.
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np

_JD_ORDINAL = 1721424.5          # JD of 0001-01-01 00:00 UT minus one day (preprocessing.jd_noon is +1721425.0)


def jd_date(jd: float) -> date:
    return date.fromordinal(int(math.floor(jd - _JD_ORDINAL)))


# ── 1. Two-way clustered intervals ───────────────────────────────────────────

def _codes(keys) -> np.ndarray:
    _, inv = np.unique(np.asarray(keys, dtype=object).astype(str), return_inverse=True)
    return inv


def two_way_se(values, persons, dates) -> float:
    """Standard error of the mean, clustered by person and by date (Cameron, Gelbach & Miller 2011):
    V = V_person + V_date - V_person&date, each with a G/(G-1) correction, never below either one-way V.
    Equals the usual iid standard error when every set has its own person and date."""
    v = np.asarray(values, float)
    e, n = v - v.mean(), len(v)

    def V(codes):
        g = codes.max() + 1
        return np.square(np.bincount(codes, weights=e, minlength=g)).sum() / n ** 2 * (g / (g - 1) if g > 1 else 1)
    p, d = _codes(persons), _codes(dates)
    vp, vd, vpd = V(p), V(d), V(_codes([f"{a}|{b}" for a, b in zip(p, d)]))
    return float(math.sqrt(max(vp + vd - vpd, vp, vd)))


def cluster_ci(values, persons, dates, z: float = 1.959964) -> list[float]:
    m, se = float(np.mean(values)), two_way_se(values, persons, dates)
    return [round(m - z * se, 4), round(m + z * se, 4)]


def cluster_weights(persons, dates, n: int = 2000, seed: int = 0) -> np.ndarray:
    """(n, sets) pigeonhole bootstrap weights (Owen 2007): persons and dates each resampled with replacement,
    weight = draws of the person x draws of the date. Conservative: about sqrt(2) too wide with no clustering."""
    p, d = _codes(persons), _codes(dates)
    rng = np.random.default_rng(seed)
    wp = rng.multinomial(p.max() + 1, np.full(p.max() + 1, 1 / (p.max() + 1)), size=n)
    wd = rng.multinomial(d.max() + 1, np.full(d.max() + 1, 1 / (d.max() + 1)), size=n)
    return (wp[:, p] * wd[:, d]).astype(float)


def pigeonhole_ci(values, persons, dates, n: int = 2000, seed: int = 0) -> list[float]:
    """Percentile interval of the pigeonhole bootstrap: the conservative sensitivity check."""
    W = cluster_weights(persons, dates, n, seed)
    tot = W.sum(1)
    b = (W[tot > 0] @ np.asarray(values, float)) / tot[tot > 0]
    return [round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)]


def cluster_delta(ca, cb, persons, dates, n_tests: int = 1, seed: int = 0) -> dict:
    """paired_delta (dC = mean(cb - ca)) with two-way clustered intervals; same keys, plus the iid and the
    pigeonhole intervals for comparison."""
    from scipy.stats import norm
    d = np.asarray(cb, float) - np.asarray(ca, float)
    m, se = float(d.mean()), two_way_se(d, persons, dates)
    zb = float(norm.ppf(1 - 0.05 / n_tests / 2))
    rng = np.random.default_rng(seed)
    iid = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)])
    return {"delta_c": round(m, 4), "se_two_way": round(se, 5),
            "ci95": cluster_ci(d, persons, dates),
            "ci_bonferroni": [round(m - zb * se, 4), round(m + zb * se, 4)],
            "ci95_iid": [round(float(np.percentile(iid, 2.5)), 4), round(float(np.percentile(iid, 97.5)), 4)],
            "ci95_pigeonhole": pigeonhole_ci(d, persons, dates, seed=seed),
            "persons": int(_codes(persons).max() + 1), "dates": int(_codes(dates).max() + 1)}


def date_clusters(sets: list[dict], days: int = 3, lattice: bool = False) -> np.ndarray:
    """Cluster id per set: connected components of EVENT dates within +-`days` of each other (single linkage), so
    an awards night recorded as the 14th by one source and the 15th by another is one shared date.
    lattice=True also links a set whose valid CONTROL date lies within +-`days` of another set's event date
    (sets that share a sky without sharing an event). Off by default: with five dates per set the lattice links
    chain into a few giant components in dense types, and a clustering with one cluster has no between-cluster
    variance left to measure. Default days = 3: covers +-1-day recording jitter (time zones, the date line,
    off-by-one sources) with margin, while event-only chains stay short at this study's density
    (cluster_summary reports the largest component)."""
    ev = np.array([s["jds"][0] for s in sets], float)
    parent = np.arange(len(sets))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    order = np.argsort(ev, kind="stable")
    for a, b in zip(order[:-1], order[1:]):
        if ev[b] - ev[a] <= days:
            union(a, b)
    if lattice:
        srt = ev[order]
        for i, s in enumerate(sets):
            for jd, ok in zip(s["jds"][1:], s["mask"][1:]):
                if ok:
                    lo, hi = np.searchsorted(srt, jd - days, "left"), np.searchsorted(srt, jd + days, "right")
                    for j in order[lo:hi]:
                        union(i, j)
    return _codes([find(i) for i in range(len(sets))])


def cluster_summary(labels) -> dict:
    sizes = np.bincount(np.asarray(labels, int))
    return {"sets": int(sizes.sum()), "clusters": int(len(sizes)), "largest": int(sizes.max()) if len(sizes) else 0,
            "sets_in_shared_clusters": int(sizes[sizes > 1].sum())}


# ── 2. Calendar-month cross-validation ───────────────────────────────────────

def boundary_distance(d: date, k: int = 3) -> int:
    """Days from d to the nearest date in a month of a DIFFERENT group (month % k): 1 on the first or last day
    of a month whose neighbour is in another group. With k = 3 every neighbouring month is in another group."""
    nxt = date(d.year + d.month // 12, d.month % 12 + 1, 1)
    prev_m, next_m = (d.month - 2) % 12 + 1, nxt.month
    out = 10 ** 6
    if prev_m % k != d.month % k:
        out = min(out, d.day)
    if next_m % k != d.month % k:
        out = min(out, (nxt - d).days)
    return out


def month_groups(sets: list[dict], k: int = 3, buffer_days: int = 7) -> np.ndarray:
    """Fold per set = calendar month % k of all its valid dates. -1 if they fall in more than one group; -2 if
    any valid date lies within `buffer_days` of a boundary with another group (boundary_distance <= buffer_days),
    so a kept date is >= buffer_days + 1 days from every date of another group and two kept dates in different
    groups are >= 2 * buffer_days + 1 days apart. buffer_days = 0 gives the first version (no buffer).
    Depends only on each set's valid dates, not on which of them is the case, so it is the same under
    null_permutation."""
    out = np.full(len(sets), -1, int)
    for i, s in enumerate(sets):
        ds = [jd_date(jd) for jd, ok in zip(s["jds"], s["mask"]) if ok]
        g = {d.month % k for d in ds}
        if len(g) != 1:
            continue
        out[i] = -2 if buffer_days and min(boundary_distance(d, k) for d in ds) <= buffer_days else g.pop()
    return out


def month_cv_scores(X, M, groups, names, columns, params=None, fit=None, score=None) -> np.ndarray:
    """Out-of-fold scores; -inf for dropped sets (group -1). Training for fold g: other groups, minus every
    person who has a set in g."""
    if fit is None or score is None:
        from src import models as Mo
        fit, score = fit or Mo.fit, score or Mo.score
    names = np.asarray(names, dtype=object)
    out = np.full(M.shape, -np.inf)
    for g in np.unique(groups[groups >= 0]):
        va = groups == g
        tr = (groups >= 0) & ~va & ~np.isin(names, names[va])
        m = fit(X[tr], M[tr], columns, params)
        out[va] = score(m, X[va], M[va], columns)
    return out


def cv_audit(sets: list[dict], groups: np.ndarray) -> dict:
    """What validation fold g shares with its own training data (all zero for month_cv_scores), and the
    smallest distance in days between any validation date and any training date (min_train_val_days; at least
    2 * buffer_days + 1 under month_groups' buffer)."""
    names = np.array([s["name"] for s in sets], dtype=object)
    shared = {"persons": 0, "dates": 0, "year_months": 0}
    min_days = None
    for g in np.unique(groups[groups >= 0]):
        va = groups == g
        tr = (groups >= 0) & ~va & ~np.isin(names, names[va])
        dv = {jd_date(jd) for i in np.where(va)[0] for jd, ok in zip(sets[i]["jds"], sets[i]["mask"]) if ok}
        dt = {jd_date(jd) for i in np.where(tr)[0] for jd, ok in zip(sets[i]["jds"], sets[i]["mask"]) if ok}
        shared["persons"] += len(set(names[va]) & set(names[tr]))
        shared["dates"] += len(dv & dt)
        shared["year_months"] += len({(d.year, d.month) for d in dv} & {(d.year, d.month) for d in dt})
        if dv and dt:
            a, b = np.array(sorted(x.toordinal() for x in dv)), np.array(sorted(x.toordinal() for x in dt))
            pos = np.searchsorted(b, a)
            near = np.minimum(np.abs(a - b[np.clip(pos - 1, 0, len(b) - 1)]), np.abs(a - b[np.clip(pos, 0, len(b) - 1)]))
            min_days = int(near.min()) if min_days is None else min(min_days, int(near.min()))
    return {"dropped_spanning_groups": int((groups == -1).sum()), "dropped_buffer": int((groups == -2).sum()),
            "fold_sizes": np.bincount(groups[groups >= 0]).tolist(), "shared_with_training": shared,
            "min_train_val_days": min_days}


# ── 3. Null calibration ──────────────────────────────────────────────────────

def null_permutation(X, M, event_keys, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Copy of (X, M) with the case moved to a random valid date: column 0 swapped with column j, where j is
    drawn once per event key (sets sharing an event date - use date_clusters - move together) and redrawn per
    set if not valid. Also returns j per set (the original column now in slot 0), so a CV whose folds depend on
    the event date (grouped_folds) can rebuild them from the null's event dates."""
    rng = np.random.default_rng(seed)
    keys = _codes(event_keys)
    pick = rng.integers(0, M.shape[1], keys.max() + 1)
    Xn, Mn = X.copy(), M.copy()
    picked = np.zeros(len(M), int)
    for i in range(len(M)):
        j = pick[keys[i]]
        if not M[i, j]:
            j = rng.choice(np.where(M[i])[0])
        picked[i] = j
        if j:
            Xn[i, [0, j]] = X[i, [j, 0]]
            Mn[i, [0, j]] = M[i, [j, 0]]
    return Xn, Mn, picked


def null_calibration(cv, X, M, event_keys, reps: int = 5, seed: int = 0) -> dict:
    """cv(Xn, Mn, picked) -> per-set C (NaN for dropped sets); picked = null_permutation's column per set.
    Mean C of `reps` null permutations."""
    cs = []
    for r in range(reps):
        Xn, Mn, picked = null_permutation(X, M, event_keys, seed + r)
        c = cv(Xn, Mn, picked)
        cs.append(float(np.nanmean(c)))
    return {"reps": reps, "null_c": [round(c, 4) for c in cs], "null_c_mean": round(float(np.mean(cs)), 4)}
