# Instructor Guide — Spotting Gluten Grains from Protein Sequence

## Summary

Students build, from scratch, a pipeline that predicts whether a seed-storage protein comes
from a gluten grain (wheat / barley / rye) using only its amino-acid sequence. The project
walks from "turn a string into features" through a permutation test to a hand-built
k-nearest-neighbors classifier with error analysis and a held-out mystery set.

**Scope decision, 2026-09-16:** the bootstrap-CI part (originally Part 4) is cut, to fit a month of build/review
time with room left for proofreading. The course already drills bootstrap elsewhere, and
cutting it doesn't touch the core narrative — Part 3 already covers "is this real," and
the last two parts (sharper feature, prediction: the heaviest, most novel ones) are untouched.
The remaining parts are numbered 0-5.
Also decided: a short "now write it in pandas" translation exercise gets added in **Part 1**
and **Part 5** only (not all five parts) — enough to teach the transferable skill without
doubling the content to write and review. See the note at each of those parts below.

It is a scoped-down version of a real research project (structural modeling of gluten
peptides against the HLA-DQ2.5 immune receptor). Students see the "just count the amino
acids" version of a question that researchers attack with 3D structure prediction.

**No biology background required.** Everything students need is stated in Part 0.

## Learning objectives

By the end, a student can:

1. Write pure-Python functions that compute summary features from a string, and apply them
   across a whole table (`Table.apply` / `df.apply`).
2. Compare two groups with overlaid histograms, a scatter, and group means, and describe the
   overlap in words.
3. Run a permutation test: state the null, shuffle labels, build the null distribution,
   compute an empirical p-value, and interpret it correctly (including what it does *not* say).
4. Explain why a repeat-motif rate can be a more *specific* feature than raw composition,
   and demonstrate it on the borderline grains.
5. Implement k-NN classification from its definition: a distance function, a classifier that
   takes a majority vote of the `k` nearest training rows, a train/test split, and accuracy.
6. Compare classifiers against a majority-class baseline, compare feature sets on held-out
   accuracy, do error analysis by group, and apply the final model to new unlabeled data.
7. (pandas track) recognize the same operations in `datascience` and `pandas`, and use
   `scikit-learn`'s `KNeighborsClassifier` as the "in practice" version of the hand-built one.

## Format

Between fill-in-the-blank and from-scratch — modeled on the Data 8 projects (Movie
Classification, etc.), not the weekly labs. Each part has a short narrative, numbered
questions, some starter code, and written-answer cells. Roughly 60% code the student writes
with a function signature or one line of scaffolding given, 40% they structure themselves.

Lightweight self-checks run after every question (`check_q1_2()` prints `OK` / a hint) so the
notebook works without `otter-grader`.

**The checks live in a generated module, not in a cell** (2026-10-08). `build_notebooks.py`
writes `checks_datascience.py` and `checks_pandas.py` beside the notebooks, and the setup cell
is one line: `from checks_datascience import *`. Inline they were 266 lines and 13 KB that a
student scrolled past before question 0.1, and the hints necessarily quote expected answers —
`0.468` and `0.180` for Q2.3, the grain ordering for Q2.4 and Q4.4 — which is not something to
leave open in the student's own notebook. This is not security: the file ships with the
notebook and anyone can open it, and it says so at the top. It just stops the answers being
the first thing in view. Notebook size dropped ~50 KB → 37 KB; lines before Q0.1, 358 → 92.

This also lands the module most of the way to `otter-grader`: each `check_*` body moves to a
`tests/qN_M.py` file and the calls become `grader.check("qN_M")`.

## Timing

| Use | Parts | Time |
|---|---|---|
| One long lab | 0–3 | 2–3 h |
| Checkpoint (due mid-project) | 0–3, 4 | first week |
| Full project | 0–5 | 8–12 h over ~2 weeks |

(The bootstrap part was cut, 2026-09-16 — see the section below.)

## Dataset notes

- `grains.csv`: 251 rows, **118 gluten / 133 gluten-free** → majority-class baseline **53%**.
  Built with a fixed seed (`build_dataset.py`, `SEED = 8`); re-running reproduces it exactly.
- Grain-level mean P+Q fraction (what students will rediscover). Each cell is the mean of
  the per-protein fractions, rounded once to 2 dp — the same number `by_grain` prints in Q2.4:

  | grain | n | P+Q frac | "PQ" per 100 aa |
  |---|--:|--:|--:|
  | rye | 3 | 0.53 | 11.4 |
  | barley | 35 | 0.47 | 7.9 |
  | wheat | 80 | 0.47 | 5.0 |
  | **oat** | 3 | **0.30** | **1.5** |
  | **maize** | 25 | **0.27** | 0.8 |
  | **sorghum** | 20 | **0.26** | 0.8 |
  | foxtail_millet | 20 | 0.14 | 0.2 |
  | quinoa | 20 | 0.12 | 0.3 |
  | buckwheat | 20 | 0.12 | 0.4 |
  | rice | 25 | 0.12 | 0.2 |

- **The teaching tension:** maize, sorghum, and oat have P/Q-rich storage proteins too
  (P+Q ≈ 0.26–0.30 vs ≈ 0.47 gluten, ≈ 0.12–0.14 other safe). On a random test split the classes
  still separate cleanly, so composition looks perfect — the cost only shows on the harder
  **mystery set**. The **"PQ" motif rate** (Part 4) pulls maize/sorghum down to the safe
  cluster (≈ 0.8 vs ≈ 6.0 for gluten) because their P and Q are not in the tandem
  `...PQ PQ PQ...` repeats characteristic of true gluten. Oat avenin stays mildly elevated —
  a genuine biological borderline, not a bug.
- `rye` has only 3 sequences (public databases under-annotate the rye genome). Enough that the
  gluten class is not purely wheat; small enough to mention as a real-world data limitation.
- Sequences are cleaned to the 20 standard amino acids, length 50–600, de-duplicated.
- Mystery set (18): 10 gluten (wheat LMW/HMW glutenin, gliadin, B/D/B3 hordein) + 8 gluten-free
  (rice glutelin, alpha-zein, and **two oat avenins, M07 & M18** — the intended "hmm" cases).

---

# The five parts, question by question

The module is unscored: no point values anywhere. The bootstrap part is cut (see Scope decision above), so the parts run 0-5.

## Part 0 — Orientation

Narrative gives students these facts: proteins are strings over a 20-letter amino-acid
alphabet; seeds store protein to feed the sprout; in wheat/barley/rye a large share of that
storage protein is gluten, which is proline- and glutamine-rich and hard to digest; that
same chemistry is what makes gluten reactive in celiac disease; the goal is to predict the
`gluten` label from `sequence`.

- **Q0.1** Load `data/grains.csv`. How many rows? How many columns?
  *Answer: 251 rows, 6 columns.*
- **Q0.2** Make a table of the number of proteins per `grain`, sorted descending.
  *Answer: wheat 80, barley 35, rice 25, maize 25, … rye 3, oat 3.*
- **Q0.3** *(written)* If a classifier ignored the sequence entirely and always guessed
  the more common label, what accuracy would it get? *Answer: 133/251 ≈ 53%. This is the
  baseline every later model must beat.* The cell now **prints `n_yes` and `n_no`** (118 and
  133) alongside the accuracy. Students always computed both into variables, but only the
  accuracy was printed, so the class sizes never appeared on screen — a reviewer reaching Q3.2
  asked where 118 and 133 had come from and did not remember seeing them. Same defect class as
  the Q2.3/Q2.4 display bug: computed, correct, invisible.

## Part 1 — Sequence features

- **Q1.1** Write `count_aa(seq, aa)` → number of times character `aa` appears in `seq`.
- **Q1.2** Write `aa_fraction(seq, aa)` → `count_aa / len(seq)`. Use it to define
  `proline_fraction(seq)` and `glutamine_fraction(seq)`.
- **Q1.3** Add three columns to the table: `p_frac`, `q_frac`, `pq_frac`
  (= `p_frac + q_frac`), via `apply`.
- **Q1.4** Set the raw `P` count and the proline fraction for the longest and the shortest
  protein in the dataset, then *(written)* say which of the two **measures** fairly answers
  "more proline-rich." The given cell prints both proteins labeled, because the two measures
  genuinely disagree and students need to see it: longest = 565 residues, 21 P, fraction
  0.037; shortest = 62 residues, 10 P, fraction 0.161. The raw count picks the longest, the
  fraction picks the shortest. *Answer: the fraction, because it divides out length — a raw
  count is large for any long protein, so it mostly measures size, not composition.*
  The question deliberately asks which *measure* wins, not which protein; an earlier wording
  ("which number answers that question") read as a choice between the two proteins.

Common mistakes: using Python's `str.count` is fine here (non-overlapping is OK for single
characters); forgetting to divide by length; adding columns without reassigning the table in
the `datascience` track (`t = t.with_columns(...)`).

**Planned addition (2026-09-16, not yet built):** a short "now write it in pandas" exercise
after Q1.3 — students who did this part in the `datascience` track redo the column-adding
step in pandas (or vice versa for the `pandas` track), pointed at `datascience_vs_pandas.md`.
Goal: the transferable skill of recognizing the same operation across tools, kept small (one
exercise, not a parallel Part 1).

## Part 2 — Exploration

- **Q2.1** Overlaid histogram of `pq_frac`, one curve per `gluten` value. Reasonable bins.
  A given cell above it prints the column's range (`0.051` to `0.706`) so students can size
  their bins from the data rather than recall. The question then **hands them `step = 0.02`**
  (≈ 35 bins) and says outright that no single bin width is correct, with an invitation to
  retry at `0.05` and `0.005` afterward. Earlier drafts asked students to pick a step against
  a "10–50 bins" target, which is under-determined — a reviewer reasonably read it as an
  equation with two unknowns and assumed they had forgotten how bins work. Bin width is a
  display choice; don't let it become the hard part of a question that is really about reading
  an overlaid histogram.
- **Q2.2** Scatter `p_frac` (x) vs `q_frac` (y), colored by `gluten`, then *(written)* where
  the groups overlap and whether `no` dots sit among the `yes` dots. *Answer: the clusters do
  not separate cleanly — the `yes` group runs higher on both axes, but a band of `no` dots
  reaches into its lower-left edge. 42 of the 133 `no` proteins fall inside the `yes`
  bounding box: 24 maize, 15 sorghum, 2 oat, 1 rice.* This sets up Q2.5, which names them.
- **Q2.3** Table of mean `p_frac`, `q_frac`, `pq_frac` grouped by `gluten`.
  *Answer: gluten yes ≈ 0.47; no ≈ 0.18.*
- **Q2.4** Table of mean `pq_frac` per `grain`, sorted largest first (`by_grain`).
  *Answer: rye, barley, wheat (≈ 0.47–0.53), then oat 0.30, maize 0.27, sorghum 0.26, then
  the rest ≈ 0.12–0.14.* Gives Q2.5 evidence to point at instead of guessing from the plots.
- **Q2.5** *(written)* Name the non-gluten grains whose points sit closest to the gluten
  cluster, and say why that matters for a classifier. **Answer it from `by_grain`, not the
  plots** — and the question now says so. Both Part 2 plots color by `gluten` only, so they can
  show *that* the groups overlap but cannot name which grains are in the overlap; an earlier
  draft said "look at `by_grain` and your two plots", and a reviewer correctly asked how the
  scatter was supposed to identify a grain when it plots `p_frac` against `q_frac`. The
  question turns that into the point: the display that reveals a problem and the one that
  identifies it are often not the same display. *Answer: maize and sorghum (and oat).
  Their storage proteins (zein, kafirin, avenin) are also prolamins — P/Q-rich — so
  composition alone will produce false positives.*

Notes: plots must be drawn in the same cell as their `check_q2_*` call (the checks inspect the
current figure, and Jupyter closes it when the cell ends). Q2.1's bins must reach past the
largest `pq_frac` (≈ 0.71); the check flags edges that cut off the top proteins.

**Showing a table mid-cell.** Every answer cell ends with its `check_` call, so a bare
variable name on an earlier line renders nothing — Jupyter only auto-displays the *last*
expression. Tables therefore need `by_grain.show()` in the `datascience` track and
`display(by_grain)` in `pandas` (`display` is imported in the pandas setup cell). This bit
Q1.3, Q2.3 and Q2.4, which all looked correct but printed nothing. Parts 3–5 must follow the
same convention.

## Part 3 — Is the difference real?

- **Q3.1** Compute the observed difference `mean(pq_frac | gluten) − mean(pq_frac | not)`.
- **Q3.2** *(written)* State the null hypothesis for a permutation test here.
  *Answer: the `gluten` label is unrelated to `pq_frac`; the observed gap is what you'd get
  from a random split of these same numbers into groups of 118 and 133.*
  **The counts are 118 gluten / 133 non-gluten** — easy to state backwards, and a draft of this
  question did. They are *proteins*, not grains; there are only 10 grains. The question also
  makes clear that the null is **not** about those group sizes, which are fixed facts of the
  dataset, but about the gap: a reviewer read an earlier draft as asking for a null hypothesis
  that explains the 118/133 split itself.
- **Q3.3** Write a simulation: shuffle the `gluten` column, recompute the difference in
  means, repeat ≥ 5000 times, collect the results. The scaffold gives the *shape* of
  `one_simulated_difference()` (ellipses for the body) and then only
  `simulated_diffs = ...   # 5000 trials, collected` — students write the loop themselves.
  Hints are trimmed to what a Data 8 student would not already have: the `datascience` hint
  keeps only the `sample` behavior, the pandas hint only the `.values` index trap.
- **Q3.4** Split into **two cells** after review: *step 1* draws the null distribution
  (`bins=np.arange(-0.10, 0.10, 0.005)`, given) with the observed value marked by a red scatter
  point, checked by `check_q3_4_plot`; *step 2* computes the p-value, checked by
  `check_q3_4_p`. The checks had to split with it — the plot check reads the current figure, so
  it has to sit in the cell that drew it. A reader found the single combined cell was too much
  instruction at once; the paragraph between the two steps now asks them to *look* at the plot
  before putting a number on it. In the `datascience` track the
  `Table().with_column(...)` wrapper is labeled `# GIVEN - just run this`, because it read as
  part of the problem rather than as boilerplate for `hist`. The p-value is still computed
  **in two pieces** — `n_at_least` (the count) and `p_value` (that count over the number of
  trials). *Answer: the
  null distribution spans about −0.086 to +0.078, sd ≈ 0.021; the observed 0.2881 is ~13.8 null
  SDs out, so `n_at_least` is 0 and `p_value` is exactly 0.0.* A follow-up cell makes the point
  that `0.0` means "below what 5,000 trials can measure", so it is reported as **p < 0.0002**.
  The two-step split is deliberate: with the correct p-value being exactly 0, a student who
  forgets to divide also gets 0, and the check cannot tell the two apart from the value alone.
  Splitting it gives the check a count to verify and gives the "< 1/5000" paragraph a number
  to point at.
- **Q3.5** *(written)* What does this p-value let you conclude, and what does it **not**
  tell you? *Answer: the composition gap is not plausibly due to chance labeling; it does
  **not** tell you the effect is large, nor that composition will classify well.*

Common mistakes: shuffling `pq_frac` instead of the label (equivalent here, but muddles the
logic); recomputing against the *shuffled* group sizes wrong; using `np.random.shuffle`
in place on a shared array without copying.

**What the checks do and don't catch (tested against each mistake).** `check_q3_3` catches a
shuffle that happens *outside* the loop or not at all — both make every trial identical, which
it flags by distinct-value count — plus fewer than 5,000 trials and a null that fails to center
near 0. `check_q3_4` catches a missing plot, an unmarked observed value, a miscounted
`n_at_least`, a p-value outside [0, 1], and the wrong tail. **It cannot catch shuffling
`pq_frac` instead of the label**, because that is statistically the same test and produces an
indistinguishable null — if that matters to you, it has to be caught by reading the code.

**Runtime.** The `datascience` track uses the canonical `tbl.sample(with_replacement=False)`
permutation idiom, which costs ≈ 2.3 ms per trial, so Q3.3 takes about 11 seconds. The pandas
track shuffles with `np.random.permutation` and finishes in well under a second. The question
says the wait is expected, so nobody assumes it has hung.

**The pandas index trap.** The pandas hint tells students to shuffle `.values`, not the
`Series`. `grains['gluten'].sample(frac=1)` does shuffle, but it carries each label's original
index along, so pandas silently re-aligns it back into the original order the moment it meets
another column — the simulation then returns the observed difference 5,000 times. The hint
calls this out explicitly because the failure is invisible rather than noisy.

## Cut: the bootstrap part (2026-09-16)

Was originally Part 4, "How big is the difference?" — a bootstrap confidence interval on the `pq_frac` gap
(B1 bootstrap, B2 the 95% CI, B3 written contrast with Part 3). Cut for build/
review time; the course already drills bootstrap elsewhere and this didn't carry unique
concept weight. Kept here, struck through, in case it's worth restoring later — the original
three questions are simple to re-add if time allows:

- ~~**B1** Bootstrap the difference in mean `pq_frac` (resample rows with replacement,
  ≥ 5000 times).~~
- ~~**B2** Report a 95% confidence interval from the 2.5th / 97.5th percentiles.~~
- ~~**B3** *(written)* One sentence: how is the bootstrap question different from Part 3?
  *Answer: Part 3 asks "could this be nothing?"; the bootstrap asks "given it's something, how large,
  with what uncertainty?"*~~

## Part 4 — A sharper feature

**Built as five questions, not four** — the spec's Q4.3 ("group means by `gluten`, and by
`grain`") became two, because the by-grain table is the part that carries the argument and it
deserved its own question with its own reading. Old Q4.4 (written) is now Q4.5.

- **Q4.1** Write `motif_rate(seq, motif)` = number of **overlapping** occurrences of
  `motif` per 100 residues, walking the positions rather than using `str.count`.
  **This is the one question in Part 4 where the check is load-bearing.** For `"PQ"`, copies
  can never overlap (different letters), so `str.count` returns *identical values on all 251
  proteins* — verified. A student who uses it gets every downstream number right and never
  finds out. `check_q4_1` therefore tests the function directly, with `"QQ"` on `"QQQ"` (must
  give 2, not 1). The test cases are deliberately **ordered non-overlapping first**, so a
  forgotten `/len` or `*100` is reported as a scaling error; the overlap-specific hint only
  appears once scaling is known good. Tested against `str.count`, a missing `*100`, a missing
  divide, and an off-by-one on the last position.
- **Q4.2** Add a `pq_motif` column = `motif_rate(seq, "PQ")`. Students write a one-argument
  `pq_motif_rate(seq)` helper first, since `apply` passes only the column value and cannot
  supply the motif.
- **Q4.3** `motif_means`: mean `pq_frac` **and** mean `pq_motif` by `gluten` — both columns,
  so the two features sit side by side. *Answer: gluten 0.468 / 6.05, non-gluten 0.180 / 0.47.*
  The follow-up asks students to compare as **ratios** (≈ 2.6× on `pq_frac`, ≈ 13× on
  `pq_motif`), since the two features are in different units and a difference is meaningless.
- **Q4.4** `motif_by_grain`: the same two columns per `grain`, sorted by mean `pq_motif`
  descending. *Answer: rye 11.41, barley 7.94, wheat 5.03, then oat 1.49, sorghum 0.83, maize
  0.78, buckwheat 0.42, quinoa 0.30, foxtail millet 0.17, rice 0.17.* This is Q2.4's table
  with one column added and it is the payoff of the part: maize and sorghum go from stranded
  between the groups on `pq_frac` (0.27, 0.26 vs 0.47 and 0.12–0.14) to sitting with the safe
  grains on `pq_motif`. The reading note calls out **oat as the honest exception** — it only
  falls to 1.5, still several times the safe grains, which is real biology rather than a
  defect, and it sets up the two oat avenins in the Part 5 mystery set.
- **Q4.5** *(written)* Why is a repeat-dipeptide rate more *specific* to true gluten than
  the P+Q fraction? *Answer: zein/kafirin are P/Q-rich but their residues are not in tandem
  `PQ` repeats; the immunogenic gluten peptides come precisely from long `...PQ-PQ-PQ...`
  repeat tracts, so the motif rate captures arrangement, not just amount.* The question
  defines **specific** first — a feature whose high values really do mean the thing you care
  about — because the word is doing real work and students will not have met it this way.

## Part 5 — Prediction

**Built 2026-10-28, five sub-sections, 13 questions + an optional sklearn close.** Both tracks
execute clean; 39 checks pass across the whole notebook.

> Reality check baked into this part: on a random test split from the **same grains**, a
> composition classifier is already near-perfect, so test accuracy barely separates good
> features from bad. The **mystery set** — deliberately made of atypical proteins (short
> HMW/D glutenins, oat avenins) — is where feature choice and feature scaling actually show.
> Students should come away trusting the mystery-set number over the test-set number.

**Design notes for the built version.**

*The split is seeded and given.* `np.random.seed(5)` plus
`np.random.permutation` is handed to students in Q5.1, deliberately **not** `tbl.sample()` or
`df.sample()`: those consume the RNG differently, so the two tracks would get different splits
and the whole part would need two answer keys. With a shared permutation both tracks produce
identical numbers. Re-seeding also makes Part 5 independent of Part 3's 5,000 shuffles, which
would otherwise leave the RNG in a state that depends on how many times a student re-ran a cell.
Result: **train 175 / test 76**, train 85 gluten / 90 not, test 33 / 43.

*`feature_matrix` and `labels_of` are given.* They are the only track-specific plumbing; with
them in place, `distance`, `classify`, `accuracy` and `standardize` are pure numpy and
**identical in both tracks**, which is why the two notebooks' Part 5 answers match line for line.

*k = 5, 70/30 and the seed are all handed over,* per the rule that came out of the Q2.1 bin-width
review: never ask a student to derive a number that has no derivation.

### The numbers (recomputed from the data — several spec figures were off)

| features | test | mystery |
|---|--:|--:|
| `['n_residues']` | 0.855–0.908 | **0.778** |
| `['p_frac','q_frac']` | 0.987 | **0.833** |
| `['pq_motif','p_frac']` raw | 0.921 | **0.833** |
| `['pq_motif','p_frac']` standardized | 0.974 | **0.889** |

The spec predicted 0.67 mystery for length; it is **0.778**. Q5.5's headline is **75/76 =
0.9868**.

**The length row's test accuracy genuinely is a range, and this is not sloppiness.** With one
whole-number feature, **27 of the 76** test proteins have a distance tie exactly at the k=5
boundary. `np.argsort` defaults to quicksort, which is *not* stable, so it breaks those ties
differently from `sorted()` — 0.9079 versus 0.8553 from two equally correct solutions. The
other feature sets have ties too (5 and 10 proteins) but they do not change any vote, and the
**mystery column is identical under both**. So `check_q5_8` is tolerant (±0.06) on test and
exact on mystery — which is the column the question is about anyway. The notebook tells students
about the tie, as a live example of an accuracy moving for reasons unrelated to model quality.

### 5a. Setup

- **Q5.1** Split 70/30 into `train` / `test`, with the seeded shuffle given.
- **Q5.2** *(written)* Why the split must precede any accuracy figure, and why shuffle first.
  *Answer: the test set only means something while unseen; and `grains.csv` is grain-blocked,
  so an unshuffled slice would put whole grains on one side.*

### 5b. k-NN from scratch

- **Q5.3** `distance(point1, point2)` — Euclidean over two feature arrays. The check hints
  specifically at the squared-distance mistake, which is the common one.
- **Q5.4** `classify(test_point, train_points, train_labels, k)`. Checked on a synthetic
  5-point line, which catches a hard-coded `5` in place of `k`, a flipped vote, and sorting
  farthest-first.
- **Q5.5** `accuracy(...)`, reported on `test` for `['p_frac','q_frac']`, `k=5`. *0.9868.*
- **Q5.6** *(written)* Why not to trust ~99%. *Answer: train and test are draws from the same
  10 grains and protein families, so most test proteins have a near-twin in train.*

### 5c. Features and scaling — judged on the mystery set

- **Q5.7** Load the mystery set, give it the same features, add `n_residues` to all three
  tables.
- **Q5.8** The six-number comparison above, collected in a `results` dict under the three
  labels `'length'`, `'composition'`, `'motif + composition'`.
- **Q5.9** Standardize using the **train** mean and SD, applied unchanged to test and mystery.
  *Mystery 0.833 → 0.889.* The check catches standardizing each set with its own statistics,
  which is the mistake the question warns about.
- **Q5.10** *(written)* Which model would you ship, and on which column did you decide?

### 5d. Error analysis and the reveal

- **Q5.11** Collect the misclassified mystery `seq_id`s. **Always exactly `M01` and `M10`** —
  a D-hordein and an HMW glutenin, both gluten called gluten-free. M10's `pq_motif` is `0.00`:
  not one `PQ` pair in the sequence. These are glycine-rich structural subunits, so the feature
  is not wrong, the information simply is not there.
- **The oat detail worth not skipping:** the *unstandardized* model (Q5.8) also misses **M18**,
  an oat avenin, calling it gluten. Standardizing lets `p_frac` back into the decision and
  rescues it. So the +1 protein between 0.833 and 0.889 has a name, and it is the same oat
  borderline flagged at the end of Part 4.
- **Q5.12** *(written)* Explain one miss in terms of what the features did and did not see.

### 5e. Open-ended close

- **Q5.13** *(written, ~150 words)* Propose a feature, name who it should help and why, and say
  how you would check it genuinely helps. The model answer refuses to re-score on the mystery
  set — with 18 proteins one protein is 5.6 points — and cross-validates on `train` instead.

### 5f. The library version (optional, unchecked)

The planned "now do it with the real tools" step, built. Six lines of `KNeighborsClassifier`
plus `StandardScaler` reproduce the hand-built numbers exactly (0.974 / 0.889), on the same
split. Framed so `StandardScaler` is recognisably Q5.9, and closing on the point that a library
computes a saturated test accuracy just as cheerfully as a meaningful one — the judgment is
what the project was teaching. Requires scikit-learn (1.7.2 here); it is the last cell, so if
it is missing nothing else breaks.

## Reviewing answers (unscored)

Nothing in this module is graded. When you read a student's work, look for:

- **Written:** a correct claim **and** a correct reason that addresses what was asked. Coach
  answers that have the right idea but skip the "why," or that just restate the question.
- **Code:** correct output that matches the required signature and approach. Coach
  off-by-one errors, wrong axes, and code that doesn't run or uses the wrong method.

If 5c–5d work, don't hold up a student over 5b being imperfect but reasonable: the point is the
prediction workflow, not a flawless distance function.

## Common student mistakes (collected)

- Adding a column in the `datascience` track without reassigning (`t.with_columns` returns a
  new table).
- `str.count` for overlapping motifs (Q4.1) — the deliberate trap; test on `"QQQ"`.
- Permutation test: shuffling a feature not the label; not enough repetitions; comparing to a
  one-sided vs two-sided threshold without saying which.
- Train/test leakage: computing `pq_motif` or picking `k` after peeking at `test`.
- Reporting accuracy without the 53% baseline next to it.
- Trusting the ~99% test accuracy — the point of Q5.6 / the mystery set is that it doesn't
  generalise.
- Q5.9 scaling: computing the mean/SD from the *whole* dataset or from `test`/`mystery`
  instead of from `train` only (a leak); forgetting to apply the same transform to
  `test`/`mystery`; standardizing the label column by accident.
- Euclidean distance left on raw features of different scales (`pq_motif` ~0–12 vs `p_frac`
  ~0–0.2) so the classifier effectively only sees `pq_motif`.
