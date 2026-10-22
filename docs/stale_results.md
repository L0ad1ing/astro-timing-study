# Stale results (do not cite)

Result files kept for the record that are known to be wrong. They are not renamed or edited, so links and
hashes to them stay valid; this list is the warning.

| File | Problem | Use instead |
|---|---|---|
| `results_engine_KP Readers_20261004_0555.json` | Phase 1 was read from a stale cache (`phase1_seconds: 3`). The old cache key fingerprinted only each rule's id, `when` and `predicts` and each set's name, type and event date, so engine-code or rule changes since the cache was written did not invalidate it. A rerun one minute later on recomputed phase 1 differs (e.g. Arrest dC -0.0090 here vs +0.0093). Found in the 2026-10-19 review; the cache key now covers every input (`run_bphs_engine.cache_key`). | `results_engine_KP Readers_20261004_0556.json` |

Other files whose phase 1 also came from a cache (`phase1_seconds` <= 6): the `--ratings AA` runs
`results_engine_KP Readers_AA_20261003_1722`, `..._KP Readers_AA_20261005_0117`, `..._KP modern_AA_20261004_0554`,
`..._KP modern_AA_20261005_0117`, `..._Lilly_AA_20261005_0119`, `..._Saravali_AA_20261005_0118` and
`..._Valens_AA_20261005_0118`. That is by design (an AA run reuses the cache of the full run of the same book
just before it), and none is known to be stale, but none has been checked against a recomputation either.
