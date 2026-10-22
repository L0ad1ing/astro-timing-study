"""src/robust.py on synthetic data: no-signal sets where 30% of events share a date, scored by a model that only
memorises each date's sky (the leak), or by a model smooth in time (counts training events / controls within +-W
days; shared dates jittered by +-1 day). Month CV with its boundary buffer must give chance; the old person +
event-month folds give less (the reverse leak). Leak assertions are on means over several seeds: a single seed of
the exact-date memoriser is too noisy (review 2026-10-19: mean 0.4935 over 30 seeds, only 13% below 0.48)."""
from datetime import date, timedelta

import numpy as np

from scripts.harmonic_date_leak_check import grouped_folds
from src import models as Mo
from src import preprocessing as P
from src import robust as R


def _sets(n=600, shared=0.3, seed=0):
    rng = np.random.default_rng(seed)
    pool = [date(1950, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, 20000, 40)]
    sets = []
    for i in range(n):
        d = pool[rng.integers(len(pool))] if rng.random() < shared else \
            date(1950, 1, 1) + timedelta(days=int(rng.integers(0, 20000)))
        dates = [d] + [d + timedelta(days=round(k * P.YEAR)) for k in (-3, -1, 1, 3)]
        sets.append({"name": f"p{i // 2}", "jds": [P.jd_noon(x) for x in dates], "mask": [True] * 5})
    return sets


def _sky(sets):
    """Feature 0 = an id of the date: everyone on that date sees the same sky."""
    ids = {}
    X = np.array([[[ids.setdefault(jd, len(ids))] for jd in s["jds"]] for s in sets], float)
    return X, np.array([s["mask"] for s in sets])


def _jittered_sets(n=800, seed=0, shared=0.3, jitter=1):
    """Like _sets, but each person has one set and shared dates are recorded +-`jitter` days apart."""
    rng = np.random.default_rng(seed)
    pool = [date(1950, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, 20000, 60)]
    sets = []
    for i in range(n):
        if rng.random() < shared:
            d = pool[rng.integers(len(pool))] + timedelta(days=int(rng.integers(-jitter, jitter + 1)))
        else:
            d = date(1950, 1, 1) + timedelta(days=int(rng.integers(0, 20000)))
        dates = [d] + [d + timedelta(days=round(k * P.YEAR)) for k in (-3, -1, 1, 3)]
        sets.append({"name": f"p{i}", "jds": [P.jd_noon(x) for x in dates], "mask": [True] * 5})
    return sets


def _smooth(W):
    """(fit, score) of a no-signal-aware 'model' smooth in time: +1 per training event and -1/4 per training control
    within +-W days of the date. Feature 0 must be the JD."""
    def fit(X, M, columns, params=None):
        return np.sort(X[:, 0, 0][M[:, 0]]), np.sort(X[:, 1:, 0][M[:, 1:]])

    def score(w, X, M, columns):
        v = X[..., 0]

        def near(a):
            return np.searchsorted(a, v + W, "right") - np.searchsorted(a, v - W, "left")
        return np.where(M, near(w[0]) - 0.25 * near(w[1]), -np.inf)
    return fit, score


def _jd(sets):
    return np.array([[[jd] for jd in s["jds"]] for s in sets], float), np.array([s["mask"] for s in sets])


def _month_c(X, M, g, names, fit, score):
    oof = R.month_cv_scores(X, M, g, names, None, fit=fit, score=score)
    return np.where(g >= 0, Mo.per_set_c(np.where(M, oof, -np.inf), M), np.nan)


def _old_c(X, M, folds, fit, score):
    oof = np.full(M.shape, -np.inf)
    for k in np.unique(folds):
        oof[folds == k] = score(fit(X[folds != k], M[folds != k], None), X[folds == k], M[folds == k], None)
    return Mo.per_set_c(oof, M)


def _memorise(X, M, columns, params=None):
    """+1 for a date seen as a case in training, -1/4 for one seen as a control: pure date leakage."""
    w = {}
    for x, m in zip(X, M):
        for j in np.where(m)[0]:
            w[x[j, 0]] = w.get(x[j, 0], 0.0) + (1.0 if j == 0 else -0.25)
    return w


def _score(w, X, M, columns):
    return np.where(M, np.vectorize(lambda v: w.get(v, 0.0))(X[..., 0]), -np.inf)


def test_jd_date_round_trip():
    for d in (date(1900, 3, 1), date(2000, 2, 29), date(2026, 9, 30)):
        assert R.jd_date(P.jd_noon(d)) == d
        assert R.jd_date(P.jd_noon(d) - 0.5) == d          # midnight UT


def test_month_cv_shares_nothing_and_is_at_chance():
    sets = _sets()
    X, M = _sky(sets)
    g = R.month_groups(sets)
    audit = R.cv_audit(sets, g)
    assert audit["shared_with_training"] == {"persons": 0, "dates": 0, "year_months": 0}
    assert audit["dropped_spanning_groups"] < len(sets) * 0.1
    assert audit["dropped_buffer"] < len(sets) * 0.6
    assert audit["min_train_val_days"] >= 15                 # 2 * buffer_days + 1
    oof = R.month_cv_scores(X, M, g, [s["name"] for s in sets], None, fit=_memorise, score=_score)
    c = Mo.per_set_c(oof[g >= 0], M[g >= 0])
    assert abs(c.mean() - 0.5) < 1e-9


def test_event_month_folds_leak_below_chance():
    fit, score = _smooth(3)
    cs = []
    for seed in range(5):
        sets = _jittered_sets(seed=seed)
        X, M = _jd(sets)
        cs.append(_old_c(X, M, grouped_folds(sets), fit, score).mean())
    assert np.mean(cs) < 0.47                                # review simulation: 0.4375 over 12 seeds


def test_month_cv_buffer_removes_boundary_leak():
    """Without the buffer a model smooth in time links 31 Jan to 1 Feb across folds (C > 0.5 at no signal); with
    buffer_days = 7 month CV is at chance for neighbourhoods up to +-14 days."""
    fit7, score7 = _smooth(7)
    nobuf, buf = [], []
    for seed in range(6):
        sets = _jittered_sets(seed=seed)
        X, M = _jd(sets)
        names = [s["name"] for s in sets]
        nobuf.append(np.nanmean(_month_c(X, M, R.month_groups(sets, buffer_days=0), names, fit7, score7)))
        for W in (3, 7, 14):
            buf.append(np.nanmean(_month_c(X, M, R.month_groups(sets), names, *_smooth(W))))
    assert np.mean(nobuf) > 0.503                            # review simulation: 0.5124 over 12 seeds
    assert abs(np.mean(buf) - 0.5) < 0.002


def test_month_groups_buffer_and_invariance():
    d = date(2001, 3, 1)
    assert R.boundary_distance(d) == 1 and R.boundary_distance(date(2001, 3, 31)) == 1
    assert R.boundary_distance(date(2001, 3, 8)) == 8 and R.boundary_distance(date(2001, 12, 25)) == 7
    s = {"jds": [P.jd_noon(x) for x in (date(2001, 3, 9), date(2000, 3, 9), date(2002, 3, 23))], "mask": [True] * 3}
    assert R.month_groups([s])[0] == 0
    assert R.month_groups([{**s, "jds": s["jds"][:2] + [P.jd_noon(date(2002, 3, 25))]}])[0] == -2
    assert R.month_groups([{**s, "jds": s["jds"][:2] + [P.jd_noon(date(2002, 4, 24))]}])[0] == -1
    sets = _jittered_sets(n=300)
    g = R.month_groups(sets)
    rng = np.random.default_rng(0)
    perm = [{**x, "jds": [x["jds"][j] for j in o]} for x in sets for o in [rng.permutation(5)]]
    assert (R.month_groups(perm) == g).all()                 # the null moves the case, not the set's dates


def test_date_clusters():
    days = [date(2000, 1, 10), date(2000, 1, 11), date(2000, 1, 14), date(2000, 1, 20), date(2001, 1, 19)]
    sets = [{"jds": [P.jd_noon(d), P.jd_noon(d.replace(year=d.year - 1))], "mask": [True, True]} for d in days]
    c = R.date_clusters(sets, days=3)
    assert c[0] == c[1] == c[2] and len({c[2], c[3], c[4]}) == 3
    cl = R.date_clusters(sets, days=3, lattice=True)        # set 4's control 2000-01-19 is a day from set 3's event
    assert cl[3] == cl[4] and cl[0] != cl[3]
    assert R.cluster_summary(c) == {"sets": 5, "clusters": 3, "largest": 3, "sets_in_shared_clusters": 3}


def test_null_permutation_moves_shared_dates_together():
    sets = _sets(n=200)
    X, M = _sky(sets)
    keys = [s["jds"][0] for s in sets]
    Xn, Mn, picked = R.null_permutation(X, M, keys, seed=3)
    assert (Mn.sum(1) == M.sum(1)).all()
    assert (Xn[np.arange(len(X)), 0, 0] == X[np.arange(len(X)), picked, 0]).all()
    assert sorted(Xn[5, :, 0]) == sorted(X[5, :, 0])
    moved = {}
    for i, k in enumerate(keys):
        j = int(np.where(X[i, :, 0] == Xn[i, 0, 0])[0][0])
        moved.setdefault(k, set()).add(j)
    assert all(len(v) == 1 for v in moved.values())
    assert len({j for v in moved.values() for j in v}) > 1


def test_null_calibration_of_month_cv():
    sets = _sets()
    X, M = _sky(sets)
    g = R.month_groups(sets)
    names = [s["name"] for s in sets]

    def cv(Xn, Mn, picked):
        oof = R.month_cv_scores(Xn, Mn, g, names, None, fit=_memorise, score=_score)
        return np.where(g >= 0, Mo.per_set_c(np.where(Mn, oof, -np.inf), Mn), np.nan)
    r = R.null_calibration(cv, X, M, [s["jds"][0] for s in sets], reps=2)
    assert abs(r["null_c_mean"] - 0.5) < 1e-9


def test_null_of_old_folds_needs_refolding():
    """Old folds built from the REAL event months hide their bias in the null (the moved case no longer sits in
    the month the fold was grouped by); rebuilt from the null's event dates they show it."""
    fit, score = _smooth(3)
    stale, refolded = [], []
    for seed in range(4):
        sets = _jittered_sets(seed=seed)
        X, M = _jd(sets)
        folds = grouped_folds(sets)

        def cv_stale(Xn, Mn, picked):
            return _old_c(Xn, Mn, folds, fit, score)

        def cv_refold(Xn, Mn, picked):
            return _old_c(Xn, Mn, grouped_folds([{"name": s["name"], "jds": [s["jds"][j]]}
                                                 for s, j in zip(sets, picked)]), fit, score)
        keys = R.date_clusters(sets)
        stale.append(R.null_calibration(cv_stale, X, M, keys, reps=1, seed=seed)["null_c_mean"])
        refolded.append(R.null_calibration(cv_refold, X, M, keys, reps=1, seed=seed)["null_c_mean"])
    assert np.mean(stale) > 0.49 and np.mean(refolded) < 0.48


def test_cluster_ci_is_wider_than_iid_when_clustered():
    rng = np.random.default_rng(0)
    persons = np.repeat(np.arange(150), 4)
    dates = rng.integers(0, 60, len(persons))
    v = rng.normal(0, 1, 150)[persons] + rng.normal(0, 1, 60)[dates] + rng.normal(0, 1, len(persons))
    lo, hi = R.cluster_ci(v, persons, dates)
    lo_iid, hi_iid = Mo.bootstrap_ci(v, n=2000)
    assert lo < v.mean() < hi
    assert hi - lo > 1.5 * (hi_iid - lo_iid)
    plo, phi = R.pigeonhole_ci(v, persons, dates)
    assert 0.7 < (phi - plo) / (hi - lo) < 2
    d = R.cluster_delta(np.zeros_like(v), v, persons, dates, n_tests=3)
    assert d["ci_bonferroni"][0] <= d["ci95"][0] and d["ci95"][1] - d["ci95"][0] > d["ci95_iid"][1] - d["ci95_iid"][0]


def test_cluster_ci_matches_iid_without_clustering():
    rng = np.random.default_rng(1)
    v = rng.normal(0, 1, 800)
    lo, hi = R.cluster_ci(v, np.arange(800), np.arange(800))
    lo_iid, hi_iid = Mo.bootstrap_ci(v, n=2000)
    assert 0.85 < (hi - lo) / (hi_iid - lo_iid) < 1.15
    plo, phi = R.pigeonhole_ci(v, np.arange(800), np.arange(800))
    assert (phi - plo) > (hi - lo)                          # the conservative check is wider
