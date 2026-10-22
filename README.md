# astro-timing-study

**Can astrology tell *when* something will happen in a person's life?**

This repository is a large, pre-registered test of that question. It uses about 75,000 dated life events
(marriages, divorces, prizes, arrests, illnesses, deaths…) of famous people with recorded birth times. It tests
23 classical timing techniques from seven traditions, a published marriage-timing rulebook, a practitioner's own
method, machine learning on raw planetary geometry, and an automated search for new rules. Later, seven classical
books (BPHS, Phaladeepika, Saravali, the KP Readers and later KP books, Vettius Valens and William Lilly) were each
encoded in full, about 9,700 cited rules, and tested the same way (section 4b).

**The answer, in one line:** once the test was airtight, almost nothing did better than chance. Not a single
technique, not combinations of techniques, not the machine. The closest call was a set of later Krishnamurti
Paddhati (KP) rules for arrests, which passed a pre-registered check on held-back data at C = 0.52 but no longer
passes once the intervals allow for people and dates that recur in the data (section 4b; correction below). It is a
lead for an independent dataset at most. Twice, something looked like a real signal; both times it turned
out to be a quirk of the data, and both are explained below because they are the most useful part of the study.

> **Correction (2026-10-04).** An earlier version of this README reported a small within-person signal of
> C ≈ 0.53–0.55 for the 706-feature model (Experiment 1). That number is withdrawn. It was measured with
> cross-validation folds grouped by person only; 13–41% of events share an exact date with another person in the
> data (award nights, co-defendants, spouses), so those folds let the model recognise dates it had seen in training.
> The same mechanism produced the "harmonic" false alarm in section 5. Re-run with folds grouped by person **and**
> event month, the same 706-feature model scores **0.472–0.510** across 11 event types, and the version given a
> random other person's chart scores the same (0.487–0.523). There is no within-person signal left to explain.
> Later pre-registered tests, summarised in section 4b, are also null.

> **Correction (2026-10-22): robustness re-analysis.** A code review on 2026-10-19 found two problems, and a
> re-analysis was pre-registered before running (`docs/prereg_robustness_reanalysis.md`; results in
> `docs/results_robust_reanalysis.md`).
> 1. **The KP arrest "pass" does not survive clustered intervals.** Its intervals treated every case as independent,
>    but one person can have several arrests and co-defendants share dates. With intervals clustered by person and by
>    event date, C is 0.520 [0.499, 0.541]: the lower bound is no longer above 0.5, so the result is **not
>    confirmed** and is downgraded to suggestive. (dC against a wrong chart stays +0.032 [+0.002, +0.062].)
> 2. **Folds grouped by person and event month leak in reverse.** Control dates sit on the same calendar day in other
>    years, so one set's event date can be another set's control in a different fold; a model that recognises a date
>    then calls a validation event a control, pushing C *below* 0.5. With no signal at all (a null with the event date
>    moved at random) these folds give 0.39-0.49 in every event type (below 0.48 in 11 of 12). Numbers quoted under that scheme (the
>    706-feature model's 0.472-0.510 above, the "leak blocked" column in Experiment 5) are therefore biased low; they
>    are not evidence of an anti-signal. A leak-free scheme (calendar-month folds with a 15-day gap between training
>    and validation dates) gives a null of about 0.5 and finds no event type where the geometry model beats age.
>    Comparisons inside one scheme (real vs wrong chart, model vs age) share the bias, so none of the null conclusions
>    reverses. The rule-engine tests fit no model and are unaffected.

---

## Contents

1. [The question and why it is testable](#1-the-question-and-why-it-is-testable)
2. [The data](#2-the-data)
3. [How the test works](#3-how-the-test-works)
4. [The experiments, in the order they were run](#4-the-experiments-in-the-order-they-were-run), and
   [later tests of seven classical books](#4b-later-pre-registered-tests-2026-10-02-to-2026-10-05)
5. [The two things that looked real and weren't](#5-the-two-things-that-looked-real-and-werent)
6. [What it adds up to](#6-what-it-adds-up-to)
7. [Limitations](#7-limitations)
8. [FAQ](#8-faq)
9. [Repository layout and how to run it](#9-repository-layout-and-how-to-run-it)

---

## 1. The question and why it is testable

Astrological timing techniques make a concrete claim: given a birth chart, certain periods are "activated" for
certain areas of life. In Vedic astrology, a dasha of the 7th-house lord brings marriage. In Hellenistic astrology,
a profection to the 10th brings career events. Transiting Saturn on a sensitive point brings hardship.

If that is true, then across thousands of real lives, **a person's actual event dates should be "activated"
more often than that same person's ordinary dates.** That is something you can count.

## 2. The data

- **Source:** [Astro-Databank](https://www.astro.com/astro-databank), the best-known collection of birth data for
  public figures. Each record has a birth date, time and place, a reliability rating for the birth time (Rodden
  ratings AA, A, B…), and often a list of dated life events.
- **Size:** about 75,000 usable dated events after cleaning.
- **Cleaning, before any test:**
  - A parser bug that read some coordinates as zero, which gave 28% of people wrong birth times, was fixed and the
    data rebuilt.
  - Events falling within 1.5 days of a birthday were dropped. These are mostly placeholder dates: 7% of events,
    against under 1% expected by chance.
  - "Death" was split into the person's own death and the death of a relative.
  - Scraped non-events, such as page footers and cross-references, were removed.
  - Six extra event types were added from the source's "Other" bucket: prize, job start, job end, trial,
    relationship begin and relationship end.
- **Split:** people are divided into two halves by a hash of their name. Models are only ever fit on one half.
- **Not included in this repository:** the data itself, because Astro-Databank's terms apply. See
  [`data/README.md`](data/README.md).

## 3. How the test works

### Each person is compared only with themselves

For every event, the comparison ("control") dates are **the same person's same calendar date 1 and 3 years before
and after.** For someone's own death the controls are 1 to 4 years *before*, since there are no dates after it.

> Example: a wedding on 11 October 1975 is compared with 11 October 1972, 1974, 1976 and 1978 in the same
> person's life.

This removes almost everything that could fake a result:

| Held constant | Why it matters |
|---|---|
| Birth chart | The same natal chart is used on every date |
| Birth-time accuracy | The same person, so the same rating |
| Fame, era, culture | The same life |
| Season and the Sun's position | The same calendar date |

The only thing that differs between the event date and the controls is **where the planets were.** If a technique
works, it should "fire" on the event date more often than on the controls.

### The score

- For rule-based techniques, the score is how often a rule fires on event dates versus control dates. It is
  reported as a matched odds ratio, where 1.0 means no difference.
- For models, the score is the probability that the real date ranks above a control date, where **0.50 is a coin
  flip.** This is a C-index (concordance).

### Rules that kept the test honest

- **Pre-registration:** before each experiment, the hypothesis, the target houses and planets, the statistic, the
  pass bar and the author's *expected* result were written down and committed (`docs/prereg_*.md`). Nothing was
  adjusted after seeing results.
- **Out-of-sample only:** every reported model score comes from people the model never saw.
- **Falsification tests**, which a real effect must survive:

| Check | What it does | What a real effect does |
|---|---|---|
| **Fake event date** | A control date is treated as if it were the event | Scores about 0.50 |
| **Shifted window** | The whole test is moved two years earlier, where nothing happened | Finds nothing |
| **Swapped chart** | The features are recomputed with a random stranger's birth chart | Loses its signal |
| **Age-only baseline** | A model that knows only age (later also calendar year and sex) | Is beaten by the astrology model |
| **Replication** | The result is checked again in the other half of the data | Holds up there too |
| **Multiple testing** | Many tests are run at once (Bonferroni) | Still clears the corrected bar |

## 4. The experiments, in the order they were run

### Experiment 1: classical features plus machine learning

- **What was tested:** 706 yes/no features per date. They cover:
  - transits to the birth chart
  - Vimshottari maha-, antar- and pratyantar-dashas
  - Jaimini Chara dasha and Yogini dasha
  - the Tajika annual chart
  - Ashtakavarga, Sade Sati and double transit
  - transits to the D9 and D10 charts

  These were fed into a gradient-boosted ranking model (LightGBM).
- **Result (corrected 2026-10-04):** first reported as a small within-person signal of about 0.53–0.55 that
  passed the fake-date and swapped-chart checks. That figure came from person-grouped folds, which leak shared event
  dates (see the correction at the top and section 5). With folds grouped by person and event month the model scores
  0.472–0.510, the same as with a wrong chart. **It never translated into usable timing either.** When asked to pick which of 20
  three-month windows an event fell in, the model ranked the right one first 5–7% of the time, against 5% for
  guessing.
- **A caught false alarm:** an early model seemed to time *own death* well (11.8% top-window hits, against 5%).
  The shifted-window check scored the same, because the model was simply recognising the *latest* dasha period of a
  life. That is why the shifted-window check is mandatory.
- **New event types** (training half, person-grouped folds, so subject to the same leak): Prize 0.531, Trial 0.545,
  Job start 0.513, Job end 0.518 (Job end failed the swapped-chart check). None picked windows above chance in a way
  that held up.

### Experiment 2: K.N. Rao's marriage-timing rules

- **What was tested:** the eight parameters and three observations from *Astrology and Timing of Marriage*
  (K.N. Rao, Bharatiya Vidya Bhavan). The code was checked against the book's own worked case studies before
  running. The book reports that "six or more" parameters apply in about 86% of the 218 marriages it studied, but it
  never checked ordinary dates.
- **Data:** 3,663 marriages with known birth times.

| | Wedding dates | Same people, other dates |
|---|---|---|
| Six or more of the eight parameters apply | **34.3%** | **34.3%** |
| P1 (dasha lords connected to marriage) | 99.6% | 99.6% |
| P4 (Jupiter and Saturn double transit) | 81.4% | 81.8% |

Every parameter came out the same on wedding dates and ordinary dates. Models built on the Rao features scored
0.500. **The rules aren't wrong about weddings; they're true of almost any date.**

### Experiment 3: a practitioner's Bhrigu Chakra "chain" method

- **What was tested:** a method described by the author.
  1. Each year of life activates one house (age 1 is the 1st house, age 12 the 12th, then the cycle repeats).
  2. The method then follows links outward: the house leads to its lord and the planets in it, and each planet leads
     to the house it sits in and the houses it rules.
  3. Houses closer to the start of the chain count more.
- **Two counting conventions were tested:** completed age and running year.
- **Result:** marriage **0.501** (n = 7,349), prize 0.505, arrest 0.498. Every type was between 0.47 and 0.52,
  except relationship end at 0.559 (n = 110, interval 0.502–0.618). With 18 event types per convention, one interval
  just clearing 0.50 is what chance produces. The running-year convention gave the same picture.
- **A separate small blind test** used the consultation engine (`scripts/blind_test.py`) on one volunteer with a
  verified birth time. The engine wrote readings for a real past period and for decoy years, and the volunteer picked
  the real one 1 time out of 4, which is chance.

### Experiment 4: 23 techniques, each on its own, then combined

- **What was tested:** each technique says which houses and planets are "activated" on a date. An event counts as
  flagged if its target house or natural significator is activated: the 7th house or Venus for marriage, the 10th
  house or the Sun for career, and so on, all fixed in advance.

| Tradition | Techniques |
|---|---|
| Vedic | Vimshottari dasha, the BCP chain, Chara dasha, Tajika Muntha, double transit, Jupiter transit |
| Tajika | Annual Lagna, Mudda dasha |
| Nakshatra | Tara from the birth star, birth-star transits, star lord |
| Western | Secondary progressions, solar arc, solar return, outer-planet transits |
| Hellenistic | Annual profections, zodiacal releasing from Spirit and from Fortune |
| Medieval | Firdaria, distribution through the bounds, Lord of the Year by transit |
| Medical | Saturn and Mars to the vital points, maraka and 6th/8th-lord dasha periods |

- **Results:**
  - **Each technique alone:** 15 of 300 technique × event combinations looked significant, which is exactly what
    luck produces at the 5% level. **None replicated** in the other half of the data.
  - **Combined:** counting how many techniques agree didn't help. On wedding dates an average of **6.25** techniques
    flagged marriage; on the same people's other dates, **6.22**. Consensus scores were 0.49–0.52 for every event
    type.
  - **Built-in agreement:** some techniques agree because they share machinery, not because they confirm each
    other. Double transit and Jupiter transit correlate at 0.46, and Tajika Muntha and annual profections at 0.46
    (both advance one sign a year). More techniques agreeing is not more evidence.

### Experiment 5: let the machine find the geometry itself

- **The idea:** maybe signs, houses and hand-written rules are the problem. So throw them out and give a model the
  raw geometry.
- **What was tested:** 2,480 continuous features per date.
  - Every angle between every pair of planets, and between today's planets and the birth chart, encoded as smooth
    waves that peak on the classical aspects: conjunction, opposition, trine, square, sextile, quintile, octile.
  - Planetary speeds, stations and declinations.
  - The model had to beat an **age-only model**, because slow-moving planets quietly encode age, and events cluster
    by age. The 84 purest "age clock" features, such as Saturn's angle to its own birth position, were removed.
- **First result:** five event types appeared to pass, with Prize scoring **0.71** against 0.51 for age alone.
- **Why it wasn't real:** the "sky-only" features, which are identical for everyone on a given day and therefore
  cannot know anything about a person, did as well as the personal ones. Swapping in a stranger's birth chart barely
  mattered. See [Section 5](#5-the-two-things-that-looked-real-and-werent): this was **shared-date leakage.** With it
  blocked:

| Event type | First run | Leak blocked | Age only |
|---|---|---|---|
| Prize | 0.713 | 0.512 | 0.500 |
| Arrest | 0.607 | 0.484 | 0.467 |
| Career peak | 0.602 | 0.506 | 0.494 |
| Trial | 0.611 | 0.473 | 0.499 |
| Death of relative | 0.573 | 0.440 | 0.492 |

The "leak blocked" column used folds grouped by person and event month, which a later re-analysis showed are biased
below 0.5 (see the 2026-10-22 correction at the top); with leak-free calendar-month folds the geometry model beat
age in no event type.

The other half of the data told the same story. The gain over age was +0.15 to +0.30 for events in months the model
had seen during training, and −0.10 to −0.01 for months it hadn't.

### Experiment 6: an automated, interpretable rule miner

- **What was tested:** a search for readable rules, such as "Mars within 5° of a square to natal Venus".
- **The search, on the training months only:**
  - About 10,300 candidate rules per event type: single thresholds, plus two-condition rules from shallow
    decision trees.
  - The top 20 per type went forward, 220 rules across 11 event types.
- **Holdout, used once:** events in **February, May, August and November.**
  - No person, month or date was shared with training, and an audit confirmed it.
  - Comparison dates were also cleaned of any year with another recorded event nearby.
  - Each rule had to beat a baseline that knows **age, calendar year and sex**, at p < 0.01 / 220.
- **Result:** **17 rules survived, all of them for prizes.** The strongest had p = 10⁻²⁹. Nearly all of them
  depended on the angle between Mars and Saturn. The other 10 event types produced nothing, and the best rule often
  flipped direction on the holdout.
- **Why it wasn't real:** it was **the Olympic Games.** See [Section 5](#5-the-two-things-that-looked-real-and-werent).
  Each correction removed more rules:

| Correction | Rules still passing (of 17) |
|---|---|
| None (pre-registered result) | 17 |
| Adjust for even/odd year | 9 |
| Adjust for each calendar year and the Olympic season pattern | 1 |
| **Remove events that took place during an Olympic Games** | **0** |

## 4b. Later pre-registered tests (2026-10-02 to 2026-10-05)

These were run after the first release, each pre-registered before running, with the design then believed leak-proof
(folds grouped by person and month where a model is fitted, a scheme later found to bias C downward: see the
2026-10-22 correction at the top; event dates against the same person's other dates; a random other
person's chart as the null).

- **Planetary strength and dignity.** 613 features (dignity in D1/D9 with compound friendship, Shadbala and its
  components, ishta/kashta, combustion, planetary war, avasthas, functional nature) attached to every timing-activated
  planet. 0 of 11 event types improved on the base model (dC −0.064 to +0.024).
- **Classical texts encoded in full as a rule engine.** Every predictive statement of Brihat Parasara Hora Sastra
  (both volumes), Mantreswara's Phaladeepika (all 28 chapters), Kalyana Varma's Saravali (both volumes, all 55
  chapters), K.S. Krishnamurti's KP Readers I–VI and, as a separate set, the later KP literature, Vettius Valens'
  *Anthologies* (books I–IX) and William Lilly's *Christian Astrology* Book III (1647), was turned into a cited rule
  (about 9,700 rules, 3,800 of them timing rules), with each book's own strength weighting and cancellations. Each
  book's own timing machinery was built as written: Vimshottari and the other dashas, Ashtakavarga and Shadbala, KP
  star and sub lords, Saravali's Moola dasa, Valens' zodiacal releasing, operative year and 10-year-9-month periods,
  and Lilly's Regiomontanus primary directions (Naibod key), profections and solar revolutions. Where a book has worked
  examples, the code reproduces them. Each book was scored on about 27,000 case-control sets across 18 event types.
  The primary statistic is dC: the C-index with the real chart minus the C-index with a random other person's chart on
  the same dates (2,000 bootstraps, Bonferroni over the 18 types; a pass also needs C > 0.5 and a clean placebo):

  | Rule set | Types passing (of 18) | Single rules significant after FDR |
  |---|---|---|
  | BPHS | 0 | 0 |
  | Phaladeepika | 0 | 0 in its favour, 2 against |
  | BPHS + Phaladeepika | 0 | 0 |
  | KP Readers (core, then full read) | 0, 0 | 0, 0 |
  | Later KP books | 0 (arrest: failed on half 0, passed on half 1, not confirmed with clustered intervals — see below) | 0 |
  | Saravali (vol. I, then complete) | 0, 0 | 0, 0 |
  | BPHS + Phaladeepika + KP Readers together | 0 | 0 |
  | Valens | 0 | 0 |
  | Lilly | 0 | 0 |
  | All seven books in one score | 0 | 0 |

  The closest call was the later KP books on arrests: on the first half they beat the wrong chart after correction
  but not chance, so they failed. A single pre-registered check on the held-back half (615 arrests) then **passed**:
  C 0.520 [0.504, 0.540] against 0.488 for a wrong chart, dC +0.032 [+0.005, +0.059], clean placebo. Post-hoc checks
  (not part of the verdict): it survives a bootstrap clustered by event date (dC [+0.005, +0.062]) and by person
  ([+0.003, +0.059]), but on held-back dates that never occur in the first half the interval touches zero
  (+0.030 [−0.001, +0.063]). It is carried by two "12th-house" dasha-period rules (imprisonment). It is one result
  among several dozen rule-set × event tests, sits at the edge of every interval, and both halves of the data are now
  used, so it should be treated as a lead for an independent dataset, not as a finding. **Update 2026-10-22:** the
  pre-registered robustness re-analysis recomputed the intervals clustered by person and by event date (two-way).
  C becomes 0.520 [0.499, 0.541], below the pass bar of a lower bound above 0.5, so the half-1 check is **not
  confirmed** under clustered inference (dC +0.032 [+0.002, +0.062], placebo clean). See
  `docs/results_robust_reanalysis.md`. Per-rule results went the
  books' way about as often as against them (for BPHS, 143 for and 143 against at p < .05; for the complete Saravali,
  13 for and 7 against out of 545). Saravali's closest type was illness (dC +0.054, Bonferroni interval
  [−0.041, +0.142]). Valens: death dC −0.001 [−0.011, +0.011]; 25 rules for and 31 against at p < .05. Lilly: death
  dC +0.005 [−0.006, +0.015], marriage +0.006 [−0.018, +0.030]; 53 for and 57 against.
- **Every rule, every check** (`prereg_full_programme.md`, 390 type-level tests). The design's blind spots were listed
  first, then each was tested: AA-rated births only (birth-time quality); control dates at half-year offsets (so
  rules tied to the Sun's place or the season are no longer identical on event and control dates); Lilly with a
  ±1-year direction window and with Ptolemy's 1°-a-year key; and all seven books in a single score. **None passed.**
  In the all-books run, 14,562 single-rule tests went 322 for and 338 against at p < .05, none after correction
  (all-books death dC +0.004).
- **The natal rules**, tested for the first time: 1,914 rules whose outcome Astro-Databank records (age at death for
  15,816 people, violent vs natural death for 5,511, marriage, several marriages, divorce, age at first marriage,
  widowhood, early loss of a parent, children, a child's death, arrest, illness), each person's real chart against the
  chart of someone born within two years. No test passed. One rule crossed the FDR line (BPHS 45.74, short life;
  z 4.3), but its mechanism (Saturn combust) is partly a season-of-birth marker and it has not been checked on the
  held-back half. The other ~4,000 natal rules (wealth, status, character, fame…) have no outcome in this data and
  remain untested.
- **A fresh, book-free search** (`prereg_discovery_v3.md`). 654 transit, progression and Vimshottari features;
  candidates mined on one half, then confirmed on the other. A recurrence test (are a person's repeated same-type
  events more alike against their own chart than against a donor's?) found nothing: +0.003 [−0.005, +0.012]. 166
  candidates were frozen before the confirmation half was opened, and **0 of 166 confirmed.**

  The engine code (`src/rules/`), the runners, every pre-registration and every results file are in this repository.
  The rule base itself (`rules/`, the paraphrased and cited rules) is not, because it paraphrases copyrighted
  translations; the two tests that need it skip without it. Reviewers can ask for access.

## 5. The two things that looked real and weren't

These apply to any machine-learning study on dated records, not only astrology.

### Shared-date leakage

**13–41% of events share their exact date with another person in the database:** the same awards night,
co-defendants at one trial, both spouses' divorce, siblings losing the same parent.

Splitting the data by person is the standard safeguard against leakage, but here it isn't enough. If person A is in
training and person B in testing, and both have an event on Oscar night, the model learns "the sky on that night
means an event" from A and recognises it for B. The sky is the same for everyone on a given day, so any feature
that can pin down the date becomes a memorisation channel.

**The fix:** group the split by event date (here, by month) as well as by person. Also include a "sky-only" feature
set as a tripwire: if features that know nothing about individuals score as well as personal ones, the model is
reading the calendar.

### Periodic features meet periodic controls

**64.5% of prize events fall in even years,** compared with about 50% for every other event type. The top years
are 1996, 2021, 2012, 2008 and 2000: Olympic years. A large share of "prizes" in the data are Olympic medals.

- Mars and Saturn line up every **2.01 years.**
- The control dates were 1 and 3 years away, both odd numbers.
- So on every control date, the Mars–Saturn cycle was in the *opposite* phase from the event. A two-year planetary
  cycle became a perfect even-year detector.
- The holdout months happened to include February (Winter Games) and August (Summer Games). **41%** of held-out
  prize events took place during an Olympic Games.

**The lesson:** if a feature has a cycle and your controls are spaced on a cycle, check whether the two line up. Any
regular rhythm in the data (Olympics, elections, biennial awards, fiscal years) can become a huge fake effect.

## 6. What it adds up to

| Approach | Result |
|---|---|
| 706 classical features + machine learning | Chance once shared-date leakage is blocked (0.47–0.51) |
| K.N. Rao's marriage rules | Chance (34.3% vs 34.3%) |
| BCP chain method | Chance (0.50) |
| 23 techniques, alone | Chance; nothing replicated |
| 23 techniques, combined | Chance (6.25 vs 6.22 techniques agreeing) |
| Continuous geometry + machine learning | Date memorisation |
| Automated rule mining | The Olympic calendar |
| Seven classical books encoded in full (~9,700 rules) | 0 of 18 event types for every book, alone and together |
| Robustness variants (AA only, half-year controls, Lilly variants) | 0 of 390 tests |
| Natal rules against recorded outcomes | No test passed; one unconfirmed rule |
| Book-free search, confirmed on held-back half | 0 of 166 |

On this evidence, astrological techniques don't time life events better than chance. That holds for every technique
tested, every way of combining them, and every rule a machine could find in the geometry.

What this study does **not** address is why many people find a birth chart useful as a mirror for reflection.
That's a different claim, and it isn't about prediction.

## 7. Limitations

- **Famous people only.** Their lives and records may differ from everyone else's.
- **Data quality varies.** Birth-time ratings range from AA (birth certificate) to A (memory), and event dates
  range from exact to approximate.
- **Event times are unknown,** so the planets are computed at noon on the event date. Methods that depend on the
  fast-moving Moon (about 13° a day) are the least reliable here.
- **One target convention per event** (one house set and one significator). Other traditional mappings weren't
  tested.
- **Noise can hide a small effect.** It's harder to see noise producing a clean null everywhere while the artifacts
  above were detected clearly and traced to their causes.
- **Redactions:** the pre-registration files have the author's personal details redacted in this public copy;
  methods and pass bars are unchanged. Commit hashes mentioned in the docs refer to the private development history.

## 8. FAQ

**Wasn't there a 0.53–0.55 signal?**
No. That figure was withdrawn on 2026-10-04. It came from cross-validation folds grouped only by person, and many
events share exact dates with other people's events, so the model could recognise dates it had trained on. With folds
grouped by person and month the same model scores 0.47–0.51, no better than with a wrong chart. (Those folds turned
out to push scores slightly below 0.5; see the 2026-10-22 correction. The wrong-chart comparison shares that bias.)

**Didn't the KP arrest rules pass?**
They passed a pre-registered check on held-back data with ordinary bootstrap intervals. Many arrests share people
and dates, so the intervals were too narrow. With intervals clustered by person and date (pre-registered on
2026-10-19, run on 2026-10-22) the lower bound for C is 0.499, so it no longer passes. It is a lead for an
independent dataset, not a finding.

**Why not use ordinary people's data?**
There is no large public dataset of ordinary people's birth times with dated life events. Astro-Databank is the
standard source.

**Did you pick techniques that were set up to fail?**
The techniques, target houses and significators come from standard practice. They were fixed in advance and
published here. If you think a mapping is wrong, the code makes it easy to change and rerun, and that's exactly the
kind of audit this repository is meant for.

**Couldn't a skilled astrologer do better than rules?**
Possibly. This study tests techniques, not people. A blind test of practitioners is a different design, and the
personal blind tests here are too small to say anything about it.

**What is the consultation engine for, then?**
`src/consultation_agent.py` is a grounded language-model layer that explains a chart's current state. Its own code
caps confidence and refuses dates that weren't computed. It's built as a reflection tool, not a predictor.

## 9. Repository layout and how to run it

```
src/preprocessing.py          Astro-Databank parsing, event cleaning, case-control sets, splits
src/features.py               ephemeris (Swiss Ephemeris, Lahiri), dashas, Tajika, Ashtakavarga, the 706 features
src/methods.py                the 23 isolated techniques
src/rao.py                    K.N. Rao's marriage parameters (benchmarked on the book's case studies)
src/bcp_chain.py              the Bhrigu Chakra chain method
src/models.py, validation.py  ranking models, C-index, fake-date / shifted-window / swapped-chart tests, lock-box
src/harmonic_features.py      continuous harmonic features, age baseline, SHAP importance
src/discovery_v2/             matched controls, leak-free month split, rule miner, conditional-logit evaluator
src/strength.py               planetary strength and dignity features
src/rules/                    the classical rule engine: condition language, each book's own calculations (BPHS,
                              Phaladeepika, Saravali, KP; Valens and Lilly in west.py / lilly.py), the reader
src/context_builder.py, consultation_agent.py, interactive_cli.py, knowledge_base/
                              the reflection-only consultation layer
scripts/                      one script per pre-registered experiment (run_*.py) plus the post-hoc checks
docs/                         pre-registrations, every results file, ARCHITECTURE.md (full technical description)
tests/                        unit tests on synthetic data and public example charts
```

| Experiment | Pre-registration | Script | Results |
|---|---|---|---|
| New event types (ML) | `prereg_new_events.md` | `run_pipeline.py` | `results_20260930_*.json` |
| K.N. Rao | `prereg_rao.md` | `run_rao.py` | `results_rao_*.json` |
| BCP chain | `prereg_bcp_chain.md` | `bcp_chain_test.py` | `results_bcp_chain_*.json` |
| 23 techniques | `prereg_methods.md` | `run_methods.py` | `results_methods_*.json` |
| Continuous geometry | `prereg_harmonic.md` | `run_harmonic_pipeline.py`, `harmonic_date_leak_check.py` | `results_harmonic_*.json` |
| Rule mining | `prereg_discovery_v2.md` | `run_discovery_v2.py`, `discovery_v2_parity_check.py` | `results_discovery_v2_*.json` |
| Strength and dignity | `prereg_strength.md` | `run_strength.py` | `results_strength_*.json` |
| Classical books (one per book) | `prereg_bphs_engine.md`, `prereg_phaladeepika_engine.md`, `prereg_kp_engine.md`, `prereg_kp_modern_engine.md`, `prereg_saravali_full_engine.md`, `prereg_valens_engine.md`, `prereg_lilly_engine.md` | `run_bphs_engine.py` | `results_engine_*.json`; write-up `writeup_classical_rule_engine.md` |
| KP checks on the held-back half | `prereg_kp_modern_arrest_confirm.md`, `prereg_kp_relative_confirm.md` | `confirm_kp_*.py`, `diag_kp_modern_arrest.py` | `results_kp_*.json` |
| Every rule, every check | `prereg_full_programme.md` | `run_programme.sh`, `run_natal.py` | `results_engine_*_{AA,halfyear,window1,ptolemy}_*.json`, `results_natal_*.json` |
| Book-free search | `prereg_discovery_v3.md` | `run_discovery_v3.py` | `results_discovery_v3_*.json`, `discovery_v3_candidates.json` |
| Robustness re-analysis | `prereg_robustness_reanalysis.md` | `reanalyse_robust.py`, `reanalyse_robust_kp_games1948.py` | `results_robust_*.json`; write-up `results_robust_reanalysis.md`; known-stale files `stale_results.md` |

**Running it:**
1. Install the dependencies (Python 3.11+): `pip install -r requirements.txt`
2. Run the tests: `python -m pytest tests`. They need no data; the parity tests skip without it.
3. For the experiments, build the Astro-Databank extract (see [`data/README.md`](data/README.md)) and set
   `ASTRO_SOURCE_DB` to its path. Then run, for example, `python -m scripts.run_methods`.
4. The consultation layer also needs [Ollama](https://ollama.com) with `qwen3:8b`.

Audits, corrections and replications are welcome. Please open an issue.

## License

Code: MIT (see [`LICENSE`](LICENSE)). Data © Astrodienst / Astro-Databank, not included.
