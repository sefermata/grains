"""Generate the project notebooks from a single source of truth.

Produces four .ipynb files, kept in sync:

    project_datascience.ipynb    student, Berkeley `datascience` library
    project_pandas.ipynb         student, pandas
    solutions_datascience.ipynb  full solutions, datascience
    solutions_pandas.ipynb       full solutions, pandas

Each content function returns a list of cells for one (track, version) pair:
    track   in {"ds", "pd"}
    version in {"project", "solutions"}      # "project" == scaffolded blanks

Authoring rules (so the nested-string situation stays sane):
  * every snippet below is a raw triple-double-quoted string
  * inside a snippet, use 'single quotes' for all Python string literals and f-strings
  * never put a triple-double-quote or an f"double" string inside a snippet

Run:  python build_notebooks.py
Currently emits Parts 0-2 only (preview).
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent

NB_METADATA = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3"},
}


def _dedent(text: str) -> str:
    return textwrap.dedent(text).strip("\n") + "\n"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": _dedent(text).splitlines(keepends=True)}


def code(text: str) -> dict:
    return {
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": _dedent(text).splitlines(keepends=True),
    }


def solvable(version: str, *, scaffold: str, solution: str) -> dict:
    return code(solution if version == "solutions" else scaffold)


# --------------------------------------------------------------------------- #
#  front matter
# --------------------------------------------------------------------------- #

TITLE = r"""
# Identifying Gluten Grains from Protein Sequence

Wheat, barley, and rye trigger reactions in someone with celiac disease. Rice, maize, oats, quinoa, millet, and
buckwheat do not. In this project you'll test whether you can tell the two apart **from
protein sequence alone**, using only the tools from this course.
"""

OVERVIEW = r"""
## What you'll do

The project has five parts. Each one ends with something concrete you can check.

| Part | You will... | New skill |
|---|---|---|
| **0. Orientation** | Load the data and learn what one row means | Reading a data table |
| **1. Sequence to numbers** | Write functions that turn a protein string into numbers (how much of it is proline, how much is glutamine) | Functions, `apply` |
| **2. Exploration** | Compare gluten vs non-gluten grains with a histogram and a scatter plot; find which "safe" grains look suspicious | Grouped visualization |
| **3. Is the difference real?** | Run a permutation test on the gap between the two groups | Hypothesis testing |
| **4. A sharper feature** | Count a *repeating pattern* instead of raw amounts, and watch the borderline grains separate | More string logic |
| **5. Prediction** | Build a k-nearest-neighbors classifier, test it honestly on held-out data, and see where it fails | Classification |

"""

WHY = r"""
## Why this project

Some grains harm people with celiac disease because of a protein
called **gluten**. Gluten is hard to digest, and fragments of it set off an immune reaction
in the small intestine. Researchers study exactly how those fragments fit into an immune
receptor using 3D structure prediction. This project asks a simpler version of the same
question: *can the amino-acid makeup of a grain's proteins,
by itself, separate the harmful grains from the harmless ones?* And there's a built-in
answer key, that is, we already know which grains are which, so you can tell whether your method
works.

**This is bioinformatics.** Bioinformatics (also called computational biology) means
answering biological questions with code and statistics applied to large datasets, including
DNA, protein sequences, and clinical measurements. The core skills are the ones this course already
teaches: load and clean data, visualize it, test whether a pattern is real, and build a
model that predicts. The extra piece in this module is a little biology vocabulary, which this
notebook gives you as you go.

**As a career:** Roles that combine data skills with biology have grown alongside the size
of biological datasets, in biotechnology and pharmaceutical companies, hospital and
public-health laboratories, agricultural research, and academic labs. You do not need a
biology degree to enter the field; a data-science foundation plus curiosity is a
common path.
"""

BIOLOGY_MINIMUM = r"""
## The biology you need:

* A **protein** is a molecule built from a chain of small parts called **amino acids**.
  There are 20 kinds. Each is written as one capital letter:
  `A C D E F G H I K L M N P Q R S T V W Y`.
* So a protein can be written as a **string of letters**. For example, one real protein in
  our data begins:

  ```
  MAAKIFALLALHALLVSGTTAAIIPQCSLAPNAIIPQFIPPVTALGNEHLAVQAIRLQQ...
  ```

  It is a chain of 267 amino acids, one letter each, read left to right.

* Two of the letters matter here: **`P`** (the amino acid *proline*) and **`Q`**
  (*glutamine*). The storage protein in wheat, barley, and rye is unusually rich in `P`
  and `Q`, and chemically, that is why it triggers celiac disease.
* In our data, each row is one protein. The `sequence` column holds its string. The
  `gluten` column says whether that protein's grain is one of the three that trigger reactions in celiac
  disease. **Predicting `gluten` from `sequence` is the whole project.**
"""

TRACK_NOTE_PD = r"""
> **Track: `pandas`** — the library used outside the classroom. A parallel `datascience`
> version of this notebook exists; `datascience_vs_pandas.md` maps one to the other. The
> **pandas note** callouts flag places where pandas behaves differently from `datascience`.
"""

CHECKS_MD = r"""
## Setup - Run these first

The next cell loads the `check_*` helpers used after every question. They print `OK` when an
answer looks right and a short hint otherwise. They are guidance, not a grade.

They live in a separate file to keep this notebook readable. You can open it if you really
want to, but it holds the expected answers, so you will enjoy this more if you don't.
"""

# The check helpers are written to a module next to the notebooks rather than pasted into a
# cell: 260-odd lines of setup is a lot to scroll past before question 0.1, and the hints
# necessarily quote expected answers (0.468, the grain ordering, ...) which is not something
# to leave sitting open in the student's own notebook.
CHECKS_MODULE = {"ds": "checks_datascience", "pd": "checks_pandas"}

CHECKS_FILE_HEADER = '''"""Answer checks for the gluten-grains project ({track_name} track).

GENERATED by build_notebooks.py - edit that file, not this one.

Nothing here is a grade and nothing is recorded. Each check_ function prints OK or a
hint. Spoiler warning: the hints quote expected answers.
"""

import numpy as np
import matplotlib.pyplot as plt
{extra_imports}'''

SETUP_DS = r"""
from datascience import Table, are, make_array
import numpy as np
import matplotlib.pyplot as plt
%matplotlib inline

np.random.seed(8)   # keep every run reproducible (Data 8, naturally)
"""

SETUP_PD = r"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from IPython.display import display   # shows a table mid-cell, not just as the last line
%matplotlib inline

np.random.seed(8)   # keep every run reproducible (Data 8, naturally)
"""

# ---- checks that are pure Python (same in both tracks) -------------------- #
CHECKS_BASE = r"""
def _report(name, checks):
    for ok, hint in checks:
        if not ok:
            print('x  ' + name + ': ' + hint)
            return
    print('OK ' + name)


def check_written(name, text):
    bad = (not isinstance(text, str)) or len(text.strip()) < 15 or 'your answer' in text.lower()
    if bad:
        print('x  ' + name + ': write a sentence or two in the answer variable, replacing the placeholder')
    else:
        print('OK ' + name + '  (recorded - a person will read this one)')


def check_q0_1(n_rows, n_cols):
    _report('Q0.1', [
        (n_rows == 251, 'expected 251 rows, got ' + str(n_rows)),
        (n_cols == 6, 'expected 6 columns, got ' + str(n_cols)),
    ])


def check_q0_3(baseline_accuracy):
    ok = isinstance(baseline_accuracy, (int, float)) and 0.52 < baseline_accuracy < 0.54
    _report('Q0.3', [
        (ok, 'expected a fraction near 0.53 (133 of 251 rows), got ' + str(baseline_accuracy)),
    ])


def check_q1_1(fn):
    _report('Q1.1', [
        (fn('PQPQP', 'P') == 3, 'count_aa("PQPQP","P") should be 3, got ' + str(fn('PQPQP', 'P'))),
        (fn('PQPQP', 'Q') == 2, 'count_aa("PQPQP","Q") should be 2, got ' + str(fn('PQPQP', 'Q'))),
        (fn('AAAA', 'P') == 0, 'there is no P in "AAAA", so this should be 0'),
    ])


def check_q1_2(frac, pf, qf):
    try:
        got = [frac('PQPQ', 'P'), pf('PPPQ'), qf('PPPQ')]
    except Exception as e:
        print('x  Q1.2: a function raised an error - ' + str(e)); return
    if not all(isinstance(v, (int, float)) for v in got):
        print('x  Q1.2: each function should return a number (did you fill in the body?)'); return
    _report('Q1.2', [
        (abs(got[0] - 0.5) < 1e-9, 'aa_fraction("PQPQ","P") should be 0.5'),
        (abs(got[1] - 0.75) < 1e-9, 'proline_fraction("PPPQ") should be 0.75'),
        (abs(got[2] - 0.25) < 1e-9, 'glutamine_fraction("PPPQ") should be 0.25'),
    ])


def check_q1_4(longest_seq, shortest_seq, long_p_count, long_p_frac, short_p_count, short_p_frac):
    vals = [long_p_count, long_p_frac, short_p_count, short_p_frac]
    if not all(isinstance(v, (int, float)) for v in vals):
        print('x  Q1.4: set all four variables to numbers (use your Q1.1 / Q1.2 functions)'); return
    _report('Q1.4', [
        (long_p_count == longest_seq.count('P'), 'long_p_count should be the number of P in the longest sequence'),
        (short_p_count == shortest_seq.count('P'), 'short_p_count should be the number of P in the shortest sequence'),
        (abs(long_p_frac - longest_seq.count('P') / len(longest_seq)) < 1e-9, 'long_p_frac should be count / length'),
        (abs(short_p_frac - shortest_seq.count('P') / len(shortest_seq)) < 1e-9, 'short_p_frac should be count / length'),
    ])


def _current_axes():
    fig = plt.gcf()
    return fig.axes[0] if fig.axes else None


def _q2_1_report(my_bins, top):
    try:
        edges = np.array(my_bins, dtype=float)
    except Exception:
        print('x  Q2.1: my_bins should be a list of bin edges, for example np.arange(0, 0.5, 0.05)'); return
    ax = _current_axes()
    n_bars = len(ax.patches) if ax is not None else 0
    n_bins = len(edges) - 1
    _report('Q2.1', [
        (edges.ndim == 1 and n_bins >= 1, 'my_bins should be a list of bin edges, for example np.arange(0, 0.5, 0.05)'),
        (edges.min() <= 0, 'the first bin edge should be 0 (or lower)'),
        (edges.max() >= top, 'the last edge must be past the largest pq_frac (' + format(top, '.3f') + '), or some proteins are left out'),
        (10 <= n_bins <= 50, 'use between 10 and 50 bins; you have ' + str(n_bins)),
        (n_bars > 0, 'no histogram found: draw it in this same cell, after you set my_bins'),
    ])


def check_q2_2(grains):
    ax = _current_axes()
    n_dots = sum(len(c.get_offsets()) for c in ax.collections) if ax is not None else 0
    n_rows = grains.num_rows if hasattr(grains, 'num_rows') else len(grains)
    _report('Q2.2', [
        (n_dots == n_rows, 'expected one dot per protein (' + str(n_rows) + '), found ' + str(n_dots) + '. Draw the scatter in this same cell'),
    ])


def check_q3_3(simulated_diffs, observed_diff):
    arr = np.array(list(simulated_diffs), dtype=float)
    if arr.size == 0:
        print('x  Q3.3: simulated_diffs is empty - did the loop body run and append?'); return
    n_distinct = len(set(np.round(arr, 12)))
    _report('Q3.3', [
        (arr.size >= 5000, 'collect at least 5000 simulated differences; you have ' + str(arr.size)),
        (n_distinct > 50, 'your simulated differences are nearly all the same value. Reshuffle INSIDE the loop - if the shuffle happens once, every repetition recomputes the same number'),
        (abs(arr.mean()) < 0.02, 'under the null the differences should center near 0; yours center at ' + format(arr.mean(), '.3f') + '. If that is close to the observed difference, the labels are not actually being shuffled'),
        (arr.std() > 0.005, 'the simulated differences barely vary, which suggests the shuffle is not reaching the means'),
    ])


def check_q5_3(distance):
    cases = [
        ((np.array([0.0, 0.0]), np.array([3.0, 4.0])), 5.0),
        ((np.array([1.0, 2.0, 3.0]), np.array([4.0, 6.0, 3.0])), 5.0),
        ((np.array([2.5]), np.array([2.5])), 0.0),
        ((np.array([1.0, 1.0]), np.array([0.0, 0.0])), np.sqrt(2.0)),
    ]
    try:
        got = [float(distance(a, b)) for (a, b), _ in cases]
    except Exception as e:
        print('x  Q5.3: distance(point1, point2) raised ' + type(e).__name__ + ': ' + str(e)); return
    checks = []
    for ((a, b), want), g in zip(cases, got):
        hint = 'distance(' + str(list(a)) + ', ' + str(list(b)) + ') should be ' + format(want, '.4g') + ', got ' + format(g, '.4g')
        if abs(g - want ** 2) < 1e-9 and want > 0:
            hint += '. That is the squared distance - take the square root'
        checks.append((abs(g - want) < 1e-9, hint))
    _report('Q5.3', checks)


def check_q5_4(classify):
    # Five training points on a line. The three at 0 are 'no', the two at 10 are 'yes',
    # so with k=3 anything near 0 must come back 'no' and anything near 10 'yes'.
    train_points = np.array([[0.0], [0.1], [0.2], [10.0], [10.1]])
    train_labels = np.array(['no', 'no', 'no', 'yes', 'yes'])
    try:
        near_zero = classify(np.array([0.05]), train_points, train_labels, 3)
        near_ten = classify(np.array([10.05]), train_points, train_labels, 3)
        k1 = classify(np.array([9.0]), train_points, train_labels, 1)
    except Exception as e:
        print('x  Q5.4: classify(...) raised ' + type(e).__name__ + ': ' + str(e)); return
    _report('Q5.4', [
        (near_zero == 'no', "a point at 0.05 sits among the three 'no' points, so k=3 should give 'no', got " + repr(near_zero)),
        (near_ten == 'yes', "a point at 10.05 has two 'yes' neighbours and then a far 'no'; k=3 should still give 'yes', got " + repr(near_ten)),
        (k1 == 'yes', "with k=1 the single nearest point to 9.0 is at 10.0, which is 'yes', got " + repr(k1) + '. Are you using k, or a fixed number of neighbours?'),
    ])


def check_q5_5(test_accuracy):
    if not isinstance(test_accuracy, (int, float, np.floating)):
        print('x  Q5.5: test_accuracy should be a number between 0 and 1'); return
    _report('Q5.5', [
        (0 <= test_accuracy <= 1, 'an accuracy is a share, so it lands between 0 and 1; divide the number right by the number of rows'),
        (abs(test_accuracy - 75 / 76) < 1e-9,
         'with p_frac and q_frac, k=5, this split gives 75 of 76 correct (' + format(75 / 76, '.4f') + '), got ' + format(test_accuracy, '.4f')),
    ])


def check_q5_8(results):
    # results: {feature-set label -> (test accuracy, mystery accuracy)}
    want = {
        'length': (65 / 76, 14 / 18),
        'composition': (75 / 76, 15 / 18),
        'motif + composition': (70 / 76, 15 / 18),
    }
    if not isinstance(results, dict):
        print('x  Q5.8: results should be a dictionary of label -> (test accuracy, mystery accuracy)'); return
    missing = [k for k in want if k not in results]
    if missing:
        print('x  Q5.8: results is missing ' + str(missing) + '; use exactly the three labels ' + str(sorted(want))); return
    checks = []
    for label, (wt, wm) in want.items():
        try:
            gt, gm = results[label]
        except Exception:
            checks.append((False, label + ' should map to a pair (test accuracy, mystery accuracy)')); continue
        # Test accuracy is checked loosely on purpose. With one integer feature, 27 of the 76
        # test proteins have a distance tie right at the k=5 boundary, and np.argsort breaks
        # ties differently from sorted(), so two correct solutions can differ by ~0.05 here.
        # The mystery column has no such wobble, so it is checked exactly - and it is the
        # column this question is actually about.
        checks.append((abs(gt - wt) < 0.06,
                       label + ' test accuracy should be near ' + format(wt, '.3f') + ', got ' + format(gt, '.3f')))
        checks.append((abs(gm - wm) < 1e-9,
                       label + ' mystery accuracy should be ' + format(wm, '.4f') + ', got ' + format(gm, '.4f')))
    _report('Q5.8', checks)


def check_q5_9(std_test_accuracy, std_mystery_accuracy):
    _report('Q5.9', [
        (abs(std_test_accuracy - 74 / 76) < 1e-9,
         'standardized, test accuracy should be 74 of 76 (' + format(74 / 76, '.4f') + '), got ' + format(std_test_accuracy, '.4f')),
        (abs(std_mystery_accuracy - 16 / 18) < 1e-9,
         'standardized, mystery accuracy should be 16 of 18 (' + format(16 / 18, '.4f') + '), got ' + format(std_mystery_accuracy, '.4f')
         + '. Standardize using the TRAIN mean and SD, and apply that same transform to test and mystery'),
    ])


def check_q5_11(missed_ids):
    try:
        got = set(str(x) for x in missed_ids)
    except Exception:
        print('x  Q5.11: missed_ids should be a list of seq_id strings'); return
    want = {'M01', 'M10'}
    _report('Q5.11', [
        (got == want, 'the standardized model misses exactly ' + str(sorted(want)) + ', got ' + str(sorted(got))
         + '. Compare the predicted label with the true one from the key, and keep the seq_id where they differ'),
    ])


def check_q4_1(motif_rate):
    # Non-overlapping cases first, so a scaling mistake is reported as a scaling mistake.
    # Only once those pass does an overlap case fail, and then the overlap hint is the right one.
    cases = [
        (('PQPQ', 'PQ'), 50.0),
        (('PQ', 'PQ'), 50.0),
        (('AAAA', 'PQ'), 0.0),
        (('PQPQPQPQPQ', 'PQ'), 50.0),
        (('QQQ', 'QQ'), 200 / 3),
        (('QQQQ', 'QQ'), 75.0),
    ]
    try:
        got = [motif_rate(s, m) for (s, m), _ in cases]
    except Exception as e:
        print('x  Q4.1: motif_rate(seq, motif) raised ' + type(e).__name__ + ': ' + str(e)); return
    checks = []
    for ((s, m), want), g in zip(cases, got):
        ok = isinstance(g, (int, float, np.floating)) and abs(float(g) - want) < 1e-9
        hint = 'motif_rate(' + repr(s) + ', ' + repr(m) + ') should be ' + format(want, '.4g') + ', got ' + repr(g)
        if not ok and s in ('QQQ', 'QQQQ'):
            hint += '. Overlapping copies count separately: QQQ contains QQ twice, at positions 0 and 1. str.count only finds non-overlapping ones'
        checks.append((ok, hint))
    _report('Q4.1', checks)


def check_q3_4_plot(simulated_diffs):
    ax = _current_axes()
    n_bars = len(ax.patches) if ax is not None else 0
    n_marks = len(ax.collections) + len(ax.lines) if ax is not None else 0
    _report('Q3.4 step 1', [
        (n_bars > 0, 'no histogram found: draw it in this same cell, above the check'),
        (n_bars >= 10, 'only ' + str(n_bars) + ' bars drawn - did you pass the bins?'),
        (n_marks > 0, 'mark observed_diff on the plot (a scatter point or a vertical line) so you can see where it falls'),
    ])


def check_q3_4_p(p_value, n_at_least, simulated_diffs, observed_diff):
    arr = np.array(list(simulated_diffs), dtype=float)
    expected_n = int(np.count_nonzero(arr >= observed_diff))
    expected_p = expected_n / arr.size
    if not isinstance(p_value, (int, float, np.floating)) or not isinstance(n_at_least, (int, np.integer)):
        print('x  Q3.4: n_at_least should be a whole number and p_value a number'); return
    _report('Q3.4 step 2', [
        (n_at_least == expected_n, 'n_at_least should count the simulated differences >= observed_diff, which is ' + str(expected_n) + ' here'),
        (0 <= p_value <= 1, 'a p-value is a share, so it has to land between 0 and 1 - divide the count by the number of trials'),
        (abs(p_value - expected_p) < 1e-9, 'p_value should be n_at_least divided by the number of trials, which is ' + format(expected_p, '.4f') + ' here'),
    ])
"""

# ---- checks that touch the table / dataframe ---------------------------- #
CHECKS_DS_EXTRA = r"""
def check_q0_2(per_grain):
    try:
        n = per_grain.num_rows
        top = per_grain.sort('count', descending=True).column(0)[0]
    except Exception:
        print('x  Q0.2: per_grain should be a Table with one row per grain and a count column'); return
    _report('Q0.2', [
        (n == 10, 'expected 10 grains, got ' + str(n)),
        (top == 'wheat', 'the grain with the most proteins should be wheat, got ' + str(top)),
    ])


def check_q1_3(t):
    try:
        labels = set(t.labels)
    except Exception:
        print('x  Q1.3: run the column-adding code first'); return
    if not {'p_frac', 'q_frac', 'pq_frac'} <= labels:
        print('x  Q1.3: missing one of p_frac / q_frac / pq_frac'); return
    p, q, pq = t.column('p_frac'), t.column('q_frac'), t.column('pq_frac')
    gy = t.where('gluten', 'yes').column('pq_frac').mean()
    gn = t.where('gluten', 'no').column('pq_frac').mean()
    _report('Q1.3', [
        (p.min() >= 0 and p.max() <= 1, 'p_frac must be between 0 and 1'),
        (np.allclose(pq, p + q), 'pq_frac should equal p_frac + q_frac'),
        (0.40 < gy < 0.55, 'mean pq_frac for gluten grains looks off (' + format(gy, '.3f') + ', expect ~0.47)'),
        (gy > gn + 0.2, 'gluten grains should have a much higher mean pq_frac than the rest'),
    ])

def check_q2_1(my_bins, grains):
    _q2_1_report(my_bins, grains.column('pq_frac').max())


def check_q2_3(group_means):
    try:
        pq_label = [l for l in group_means.labels if 'pq_frac' in l][0]
        yes = group_means.where('gluten', 'yes').column(pq_label)[0]
        no = group_means.where('gluten', 'no').column(pq_label)[0]
        n = group_means.num_rows
    except Exception:
        print('x  Q2.3: group_means should be a Table with a gluten column and a mean column for each of p_frac, q_frac, pq_frac'); return
    _report('Q2.3', [
        (n == 2, 'expected 2 rows (one per gluten value), got ' + str(n)),
        (abs(yes - 0.468) < 0.01, 'mean pq_frac for gluten == yes should be about 0.47, got ' + format(yes, '.3f')),
        (abs(no - 0.180) < 0.01, 'mean pq_frac for gluten == no should be about 0.18, got ' + format(no, '.3f')),
    ])


def check_q2_4(by_grain):
    try:
        order = list(by_grain.column('grain'))
    except Exception:
        print('x  Q2.4: by_grain should be a Table with a grain column and a column of mean pq_frac'); return
    _report('Q2.4', [
        (len(order) == 10, 'expected 10 grains, got ' + str(len(order))),
        (set(order[:3]) == {'wheat', 'barley', 'rye'}, 'sorted largest first, the top three should be wheat, barley, and rye'),
        (set(order[3:6]) == {'oat', 'maize', 'sorghum'}, 'the next three should be oat, maize, and sorghum'),
    ])


def _true_motif(seqs):
    return np.array([sum(1 for i in range(len(s) - 1) if s[i:i + 2] == 'PQ') / len(s) * 100 for s in seqs])


def check_q4_2(grains):
    if 'pq_motif' not in grains.labels:
        print('x  Q4.2: grains has no pq_motif column yet - remember with_columns returns a NEW table'); return
    _report('Q4.2', [
        (np.allclose(grains.column('pq_motif'), _true_motif(grains.column('sequence'))),
         'pq_motif should be motif_rate(sequence, "PQ") for every row'),
    ])


def check_q4_3(motif_means):
    try:
        g = motif_means.where('gluten', are.equal_to('yes')).column('pq_motif mean').item(0)
        s = motif_means.where('gluten', are.equal_to('no')).column('pq_motif mean').item(0)
    except Exception:
        print('x  Q4.3: motif_means should be a Table grouped by gluten with mean columns for pq_frac and pq_motif'); return
    _report('Q4.3', [
        (motif_means.num_rows == 2, 'expected 2 rows (one per gluten value), got ' + str(motif_means.num_rows)),
        (abs(g - 6.05) < 0.1, 'mean pq_motif for gluten == yes should be about 6.0, got ' + format(g, '.2f')),
        (abs(s - 0.47) < 0.1, 'mean pq_motif for gluten == no should be about 0.5, got ' + format(s, '.2f')),
    ])


def check_q4_4(motif_by_grain):
    try:
        order = list(motif_by_grain.column('grain'))
        vals = list(motif_by_grain.column('pq_motif mean'))
    except Exception:
        print('x  Q4.4: motif_by_grain should be a Table with a grain column and mean columns for pq_frac and pq_motif'); return
    _report('Q4.4', [
        (len(order) == 10, 'expected 10 grains, got ' + str(len(order))),
        ('pq_frac mean' in motif_by_grain.labels, 'keep pq_frac in the table too - the point is to compare the two features side by side'),
        (order[:3] == ['rye', 'barley', 'wheat'], 'sorted by pq_motif largest first, the top three should be rye, barley, wheat; got ' + str(order[:3])),
        (vals == sorted(vals, reverse=True), 'sort by the pq_motif mean, largest first'),
    ])


def check_q3_1(observed_diff, grains):
    yes = grains.where('gluten', are.equal_to('yes')).column('pq_frac').mean()
    no = grains.where('gluten', are.equal_to('no')).column('pq_frac').mean()
    if not isinstance(observed_diff, (int, float, np.floating)):
        print('x  Q3.1: observed_diff should be a single number'); return
    _report('Q3.1', [
        (observed_diff > 0, 'subtract the non-gluten mean FROM the gluten mean, so the difference comes out positive'),
        (abs(observed_diff - (yes - no)) < 1e-9, 'observed_diff should be ' + format(yes - no, '.4f') + ', got ' + format(observed_diff, '.4f')),
    ])


def check_q5_1(train, test, grains):
    n = grains.num_rows
    try:
        tr, te = train.num_rows, test.num_rows
        ids = set(train.column('seq_id')) | set(test.column('seq_id'))
    except Exception:
        print('x  Q5.1: train and test should both be Tables with the same columns as grains'); return
    _report('Q5.1', [
        (tr == 175, 'train should hold 175 rows (70% of ' + str(n) + '), got ' + str(tr)),
        (te == 76, 'test should hold the remaining 76 rows, got ' + str(te)),
        (len(ids) == n, 'every protein should land in exactly one of train and test; found ' + str(len(ids)) + ' distinct seq_ids across the two'),
        (len(set(train.column('seq_id')) & set(test.column('seq_id'))) == 0, 'train and test overlap - they must be different rows'),
    ])


def check_q5_7(mystery):
    need = ['p_frac', 'q_frac', 'pq_motif', 'n_residues']
    have = [c for c in need if c in mystery.labels]
    if len(have) < len(need):
        print('x  Q5.7: mystery is missing ' + str([c for c in need if c not in have])); return
    seqs = mystery.column('sequence')
    _report('Q5.7', [
        (mystery.num_rows == 18, 'the mystery set holds 18 proteins, got ' + str(mystery.num_rows)),
        (np.allclose(mystery.column('n_residues'), [len(s) for s in seqs]), 'n_residues should be the length of the sequence'),
        (np.allclose(mystery.column('p_frac'), [s.count('P') / len(s) for s in seqs]), 'p_frac on mystery should use the same function as on grains'),
        (np.allclose(mystery.column('pq_motif'), _true_motif(seqs)), 'pq_motif on mystery should use the same function as on grains'),
    ])
"""

CHECKS_PD_EXTRA = r"""
def check_q0_2(per_grain):
    try:
        n = len(per_grain)
        top = per_grain.sort_values(ascending=False).index[0]
    except Exception:
        print('x  Q0.2: per_grain should be a Series of counts indexed by grain'); return
    _report('Q0.2', [
        (n == 10, 'expected 10 grains, got ' + str(n)),
        (top == 'wheat', 'the grain with the most proteins should be wheat, got ' + str(top)),
    ])


def check_q1_3(df):
    try:
        columns = set(df.columns)
    except Exception:
        print('x  Q1.3: run the column-adding code first'); return
    if not {'p_frac', 'q_frac', 'pq_frac'} <= columns:
        print('x  Q1.3: missing one of p_frac / q_frac / pq_frac'); return
    p, q, pq = df['p_frac'].to_numpy(), df['q_frac'].to_numpy(), df['pq_frac'].to_numpy()
    gy = df.loc[df['gluten'] == 'yes', 'pq_frac'].mean()
    gn = df.loc[df['gluten'] == 'no', 'pq_frac'].mean()
    _report('Q1.3', [
        (p.min() >= 0 and p.max() <= 1, 'p_frac must be between 0 and 1'),
        (np.allclose(pq, p + q), 'pq_frac should equal p_frac + q_frac'),
        (0.40 < gy < 0.55, 'mean pq_frac for gluten grains looks off (' + format(gy, '.3f') + ', expect ~0.47)'),
        (gy > gn + 0.2, 'gluten grains should have a much higher mean pq_frac than the rest'),
    ])

def check_q2_1(my_bins, grains):
    _q2_1_report(my_bins, grains['pq_frac'].max())


def check_q2_3(group_means):
    try:
        yes = group_means.loc['yes', 'pq_frac']
        no = group_means.loc['no', 'pq_frac']
        n = len(group_means)
    except Exception:
        print('x  Q2.3: group_means should be a DataFrame indexed by gluten, with columns p_frac, q_frac, pq_frac'); return
    _report('Q2.3', [
        (n == 2, 'expected 2 rows (one per gluten value), got ' + str(n)),
        (abs(yes - 0.468) < 0.01, 'mean pq_frac for gluten == yes should be about 0.47, got ' + format(yes, '.3f')),
        (abs(no - 0.180) < 0.01, 'mean pq_frac for gluten == no should be about 0.18, got ' + format(no, '.3f')),
    ])


def check_q2_4(by_grain):
    try:
        order = list(by_grain.index)
    except Exception:
        print('x  Q2.4: by_grain should be a Series of mean pq_frac indexed by grain'); return
    _report('Q2.4', [
        (len(order) == 10, 'expected 10 grains, got ' + str(len(order))),
        (set(order[:3]) == {'wheat', 'barley', 'rye'}, 'sorted largest first, the top three should be wheat, barley, and rye'),
        (set(order[3:6]) == {'oat', 'maize', 'sorghum'}, 'the next three should be oat, maize, and sorghum'),
    ])


def _true_motif(seqs):
    return np.array([sum(1 for i in range(len(s) - 1) if s[i:i + 2] == 'PQ') / len(s) * 100 for s in seqs])


def check_q4_2(grains):
    if 'pq_motif' not in grains.columns:
        print('x  Q4.2: grains has no pq_motif column yet'); return
    _report('Q4.2', [
        (np.allclose(grains['pq_motif'].values, _true_motif(grains['sequence'].values)),
         'pq_motif should be motif_rate(sequence, "PQ") for every row'),
    ])


def check_q4_3(motif_means):
    try:
        g = motif_means.loc['yes', 'pq_motif']
        s = motif_means.loc['no', 'pq_motif']
    except Exception:
        print('x  Q4.3: motif_means should be a DataFrame indexed by gluten, with pq_frac and pq_motif columns'); return
    _report('Q4.3', [
        (len(motif_means) == 2, 'expected 2 rows (one per gluten value), got ' + str(len(motif_means))),
        (abs(g - 6.05) < 0.1, 'mean pq_motif for gluten == yes should be about 6.0, got ' + format(g, '.2f')),
        (abs(s - 0.47) < 0.1, 'mean pq_motif for gluten == no should be about 0.5, got ' + format(s, '.2f')),
    ])


def check_q4_4(motif_by_grain):
    try:
        order = list(motif_by_grain.index)
        vals = list(motif_by_grain['pq_motif'])
    except Exception:
        print('x  Q4.4: motif_by_grain should be a DataFrame indexed by grain, with pq_frac and pq_motif columns'); return
    _report('Q4.4', [
        (len(order) == 10, 'expected 10 grains, got ' + str(len(order))),
        ('pq_frac' in motif_by_grain.columns, 'keep pq_frac in the table too - the point is to compare the two features side by side'),
        (order[:3] == ['rye', 'barley', 'wheat'], 'sorted by pq_motif largest first, the top three should be rye, barley, wheat; got ' + str(order[:3])),
        (vals == sorted(vals, reverse=True), 'sort by the pq_motif column, largest first'),
    ])


def check_q3_1(observed_diff, grains):
    yes = grains[grains['gluten'] == 'yes']['pq_frac'].mean()
    no = grains[grains['gluten'] == 'no']['pq_frac'].mean()
    if not isinstance(observed_diff, (int, float, np.floating)):
        print('x  Q3.1: observed_diff should be a single number'); return
    _report('Q3.1', [
        (observed_diff > 0, 'subtract the non-gluten mean FROM the gluten mean, so the difference comes out positive'),
        (abs(observed_diff - (yes - no)) < 1e-9, 'observed_diff should be ' + format(yes - no, '.4f') + ', got ' + format(observed_diff, '.4f')),
    ])


def check_q5_1(train, test, grains):
    n = len(grains)
    try:
        tr, te = len(train), len(test)
        ids = set(train['seq_id']) | set(test['seq_id'])
    except Exception:
        print('x  Q5.1: train and test should both be DataFrames with the same columns as grains'); return
    _report('Q5.1', [
        (tr == 175, 'train should hold 175 rows (70% of ' + str(n) + '), got ' + str(tr)),
        (te == 76, 'test should hold the remaining 76 rows, got ' + str(te)),
        (len(ids) == n, 'every protein should land in exactly one of train and test; found ' + str(len(ids)) + ' distinct seq_ids across the two'),
        (len(set(train['seq_id']) & set(test['seq_id'])) == 0, 'train and test overlap - they must be different rows'),
    ])


def check_q5_7(mystery):
    need = ['p_frac', 'q_frac', 'pq_motif', 'n_residues']
    have = [c for c in need if c in mystery.columns]
    if len(have) < len(need):
        print('x  Q5.7: mystery is missing ' + str([c for c in need if c not in have])); return
    seqs = mystery['sequence'].values
    _report('Q5.7', [
        (len(mystery) == 18, 'the mystery set holds 18 proteins, got ' + str(len(mystery))),
        (np.allclose(mystery['n_residues'].values, [len(s) for s in seqs]), 'n_residues should be the length of the sequence'),
        (np.allclose(mystery['p_frac'].values, [s.count('P') / len(s) for s in seqs]), 'p_frac on mystery should use the same function as on grains'),
        (np.allclose(mystery['pq_motif'].values, _true_motif(seqs)), 'pq_motif on mystery should use the same function as on grains'),
    ])
"""


# --------------------------------------------------------------------------- #
#  Part 0
# --------------------------------------------------------------------------- #

def part0(track: str, version: str) -> list[dict]:
    cells = [md("## Part 0 — Orientation")]

    if track == "ds":
        cells.append(md("Load the data into a `Table` and look at the first few rows."))
        cells.append(code("grains = Table.read_table('data/grains.csv')\ngrains.show(8)"))
    else:
        cells.append(md("Load the data into a `DataFrame` and look at the first few rows."))
        cells.append(code("grains = pd.read_csv('data/grains.csv')\ngrains.head(8)"))

    cells.append(md(r"""
        ### What each column means

        | column | what it is | do we compute from it? |
        |---|---|---|
        | `seq_id` | Our label for the row (`S001`, `S002`, ...) | No, it just lets us point at one specific protein. |
        | `grain` | The grain this protein comes from (`wheat`, `rice`, ...) | Used for grouping, and for error analysis in Part 5. |
        | `gluten` | `yes` if the grain is wheat, barley, or rye; otherwise `no` | **Yes! This is the label we try to predict.** |
        | `protein_name` | The name the source database gives this protein | No calculations from it. In Part 5 it helps explain *which* proteins the model gets wrong. Ignore it until then. |
        | `accession` | This is the protein's ID in **UniProt**, a public protein database | No, it's only a record of where the data came from. Paste it into uniprot.org to see the original record. |
        | `sequence` | The protein itself: a string of capital letters, one per amino acid | **Yes! Every number we build comes from this column.** |

        You'll see the same `protein_name` (and the same `grain`) on many rows. That's
        expected - a grain has many storage-protein genes and many database entries, and
        each row is one protein record.
    """))

    cells.append(md(r"""
        ### Question 0.1

        Set `n_rows` and `n_cols` to the number of rows and columns in `grains`.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold="n_rows = ...\nn_cols = ...\n\ncheck_q0_1(n_rows, n_cols)",
            solution="n_rows = grains.num_rows\nn_cols = grains.num_columns\n\ncheck_q0_1(n_rows, n_cols)",
        ))
    else:
        cells.append(solvable(
            version,
            scaffold="n_rows = ...\nn_cols = ...\n\ncheck_q0_1(n_rows, n_cols)",
            solution="n_rows = grains.shape[0]\nn_cols = grains.shape[1]\n\ncheck_q0_1(n_rows, n_cols)",
        ))

    cells.append(md(r"""
        ### Question 0.2

        Each row is one protein, so counting rows per grain tells you how many proteins we
        have for each. Build a 2-column table, `per_grain`: one column is `grain`, the other
        is the count of proteins for that grain, sorted so the largest count comes first.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold="per_grain = ...\nper_grain",
            solution="per_grain = grains.group('grain').sort('count', descending=True)\nper_grain",
        ))
    else:
        cells.append(solvable(
            version,
            scaffold="per_grain = ...\nper_grain",
            solution="per_grain = grains['grain'].value_counts()\nper_grain",
        ))
        cells.append(md(r"""
            > **pandas note.** `value_counts()` returns a `Series` indexed by grain, already
            > sorted largest first. The `datascience` version returns a two-column `Table`
            > (`grain`, `count`). Same information, different shape.
        """))
    cells.append(code("check_q0_2(per_grain)"))

    cells.append(md(r"""
        ### Question 0.3

        Before building any model, you need to find the **score to beat**.

        **Predict first.** A friend says, "I don't need to look at any protein. I'll just
        say `'no'` every time." Will your friend be right more than half the time, less than
        half, or about half?

        Suppose you ignored the `sequence` entirely and, for every row, just guessed whichever
        `gluten` value shows up more often. How often would that be right? Decide, then compute it below.

        Count the `'no'` rows and the `'yes'` rows, then set `baseline_accuracy` to the
        larger count divided by the total number of rows.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold=r"""
                n_no  = ...   # number of rows where gluten == 'no'
                n_yes = ...   # number of rows where gluten == 'yes'
                baseline_accuracy = ...   # bigger of the two counts, divided by the total number of rows

                print('gluten proteins    :', n_yes)
                print('non-gluten proteins:', n_no)
                print('always guess the majority label ->', baseline_accuracy)
                check_q0_3(baseline_accuracy)
            """,
            solution=r"""
                n_no  = grains.where('gluten', 'no').num_rows
                n_yes = grains.where('gluten', 'yes').num_rows
                baseline_accuracy = max(n_no, n_yes) / grains.num_rows

                print('gluten proteins    :', n_yes)
                print('non-gluten proteins:', n_no)
                print('always guess the majority label ->', baseline_accuracy)
                check_q0_3(baseline_accuracy)
            """,
        ))
    else:
        cells.append(solvable(
            version,
            scaffold=r"""
                n_no  = ...   # number of rows where gluten == 'no'
                n_yes = ...   # number of rows where gluten == 'yes'
                baseline_accuracy = ...   # bigger of the two counts, divided by the total number of rows

                print('gluten proteins    :', n_yes)
                print('non-gluten proteins:', n_no)
                print('always guess the majority label ->', baseline_accuracy)
                check_q0_3(baseline_accuracy)
            """,
            solution=r"""
                n_no  = (grains['gluten'] == 'no').sum()
                n_yes = (grains['gluten'] == 'yes').sum()
                baseline_accuracy = max(n_no, n_yes) / len(grains)

                print('gluten proteins    :', n_yes)
                print('non-gluten proteins:', n_no)
                print('always guess the majority label ->', baseline_accuracy)
                check_q0_3(baseline_accuracy)
            """,
        ))
    cells.append(md(r"""
        That number is called the **baseline** - the accuracy of a strategy that uses no real
        information. It is the score any real model has to beat. You'll
        compare your models to this baseline in the later parts.

        **Why not just look at accuracy by itself?** Imagine a dataset where only 1 protein
        in 100 is gluten. A "model" that always says `'no'` would be 99% accurate, but
        completely useless, because it never finds a single gluten protein. Our data is
        close to balanced, so our baseline is low, but not every dataset is like that.

        **In `answer_q0_3`, either finish this sentence or write the same idea in your own
        words — whichever is easier to think in:**

        *"If my model only got about this % accuracy, that would mean ______, because ______."*
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q0_3 = 'your answer here'\n\ncheck_written('Q0.3 written', answer_q0_3)",
        solution=(
            "# Either shape of answer is fine. Filling in the blanks:\n"
            "answer_q0_3 = (\n"
            "    'If my model only got about this % accuracy, that would mean it had learned nothing '\n"
            "    'from the sequence, because that is exactly the accuracy you get by ignoring the '\n"
            "    'sequence and always guessing whichever label is more common.'\n"
            ")\n\n"
            "# Or the same idea in your own words:\n"
            "answer_in_own_words = (\n"
            "    'It is the accuracy of a model that ignores the sequence completely, so any real '\n"
            "    'model has to beat it to be worth anything. Reaching only this number would mean '\n"
            "    'the model learned the class sizes, not the biology.'\n"
            ")\n\n"
            "check_written('Q0.3 written', answer_q0_3)"
        ),
    ))
    return cells


# --------------------------------------------------------------------------- #
#  Part 1
# --------------------------------------------------------------------------- #

def part1(track: str, version: str) -> list[dict]:
    cells = [md(r"""
        ## Part 1 — From a sequence to numbers

        A model can't work with the raw string `'MAAKIF...IF'`. It needs **features**:
        numbers that summarize a sequence. In this part you build three of them:

        * `p_frac`: the fraction of the protein that is proline (`P`)
        * `q_frac`: the fraction that is glutamine (`Q`)
        * `pq_frac`: the two added together

        Then you'll attach them to the table as new columns.

        You'll start with a general helper, `count_aa(seq, aa)`. The name `aa` is short for
        **amino acid**: it's just a parameter, so the one function works for any letter. In
        Q1.2 you'll call it with `'P'` and `'Q'` specifically.
    """)]

    # Q1.1
    cells.append(md(r"""
        ### Question 1.1 

        Write `count_aa(seq, aa)` that returns how many times the single character `aa` occurs in the string `seq`.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def count_aa(seq, aa):
                # number of times the character aa appears in the string seq
                ...

            check_q1_1(count_aa)
        """,
        solution=r"""
            def count_aa(seq, aa):
                # number of times the character aa appears in the string seq
                aa_count = 0
                for letter in seq:
                    if letter == aa:
                        aa_count = aa_count + 1
                return aa_count

            # (a one-line version, once the loop feels obvious: sum(letter == aa for letter in seq))
            check_q1_1(count_aa)
        """,
    ))

    # Q1.2
    cells.append(md(r"""
        ### Question 1.2

        Write `aa_fraction(seq, aa)`: the fraction of `seq` that is the character `aa` (a
        number between 0 and 1). Use `count_aa` in your function.

        Then write `proline_fraction(seq)` and `glutamine_fraction(seq)` by calling
        `aa_fraction` with the correct letter for each amino acid.

        **Hint:** string comparisons in Python are case-sensitive — `'P'` and `'p'` are
        different characters, so double-check which case the `sequence` column actually uses.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def aa_fraction(seq, aa):
                ...

            def proline_fraction(seq):
                ...

            def glutamine_fraction(seq):
                ...

            check_q1_2(aa_fraction, proline_fraction, glutamine_fraction)
        """,
        solution=r"""
            def aa_fraction(seq, aa):
                return count_aa(seq, aa) / len(seq)

            def proline_fraction(seq):
                return aa_fraction(seq, 'P')

            def glutamine_fraction(seq):
                return aa_fraction(seq, 'Q')

            check_q1_2(aa_fraction, proline_fraction, glutamine_fraction)
        """,
    ))

    # re-show the table before adding columns
    cells.append(md("Here is the table again, so the column names are fresh before you add to it:"))
    cells.append(code("grains.show(3)" if track == "ds" else "grains.head(3)"))

    # Q1.3
    if track == "ds":
        cells.append(md(r"""
            ### Question 1.3

            Add three columns to `grains`: `p_frac`, `q_frac`, and `pq_frac`
            (= `p_frac + q_frac`), computed from the `sequence` column with the functions
            you just wrote.

            **Hints:** `with_columns` on its own returns a *new* table rather than changing
            `grains` itself. Make sure the result actually gets saved back to `grains`! A
            `Table` also has an `apply` method that runs a function down every value in one
            column.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                grains = grains.with_columns(
                    'p_frac', ...,
                    'q_frac', ...,
                )
                grains = grains.with_columns('pq_frac', ...)

                grains.select('seq_id', 'grain', 'gluten', 'p_frac', 'q_frac', 'pq_frac').show(5)
                check_q1_3(grains)
            """,
            solution=r"""
                grains = grains.with_columns(
                    'p_frac', grains.apply(proline_fraction, 'sequence'),
                    'q_frac', grains.apply(glutamine_fraction, 'sequence'),
                )
                grains = grains.with_columns('pq_frac', grains.column('p_frac') + grains.column('q_frac'))

                grains.select('seq_id', 'grain', 'gluten', 'p_frac', 'q_frac', 'pq_frac').show(5)
                check_q1_3(grains)
            """,
        ))
    else:
        cells.append(md(r"""
            ### Question 1.3

            Add three columns to `grains`: `p_frac`, `q_frac`, and `pq_frac`
            (= `p_frac + q_frac`), computed from the `sequence` column with the functions
            you just wrote.

            **Hints:** a pandas `Series` (a single column) has an `apply` method that runs a
            function on every value in it. Assigning to `grains['a_new_column']` adds that
            column in place — no reassigning `grains` needed here, unlike the `datascience`
            track.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                grains['p_frac'] = ...
                grains['q_frac'] = ...
                grains['pq_frac'] = ...

                display(grains[['seq_id', 'grain', 'gluten', 'p_frac', 'q_frac', 'pq_frac']].head(5))
                check_q1_3(grains)
            """,
            solution=r"""
                grains['p_frac'] = grains['sequence'].apply(proline_fraction)
                grains['q_frac'] = grains['sequence'].apply(glutamine_fraction)
                grains['pq_frac'] = grains['p_frac'] + grains['q_frac']

                display(grains[['seq_id', 'grain', 'gluten', 'p_frac', 'q_frac', 'pq_frac']].head(5))
                check_q1_3(grains)
            """,
        ))

    # Q1.4 — concrete, then a one-sentence written follow-up
    seq_access = "grains.column('sequence')" if track == "ds" else "grains['sequence']"
    cells.append(md(r"""
        ### Question 1.4

        Here's why we used a *fraction* and not a raw count. The two cells below pick out the
        longest and the shortest protein in the dataset. For each, set the raw `P` count and
        the proline fraction, using your functions from Q1.1 and Q1.2.
    """))
    cells.append(code(f"longest_seq = max({seq_access}, key=len)\nshortest_seq = min({seq_access}, key=len)\nprint('lengths:', len(longest_seq), 'vs', len(shortest_seq))"))
    cells.append(solvable(
        version,
        scaffold=r"""
            long_p_count  = ...
            long_p_frac   = ...
            short_p_count = ...
            short_p_frac  = ...

            print('longest  protein:', len(longest_seq), 'residues,', long_p_count, 'are P  ->  proline fraction', round(long_p_frac, 3))
            print('shortest protein:', len(shortest_seq), 'residues,', short_p_count, 'are P  ->  proline fraction', round(short_p_frac, 3))
            check_q1_4(longest_seq, shortest_seq, long_p_count, long_p_frac, short_p_count, short_p_frac)
        """,
        solution=r"""
            long_p_count  = count_aa(longest_seq, 'P')
            long_p_frac   = proline_fraction(longest_seq)
            short_p_count = count_aa(shortest_seq, 'P')
            short_p_frac  = proline_fraction(shortest_seq)

            print('longest  protein:', len(longest_seq), 'residues,', long_p_count, 'are P  ->  proline fraction', round(long_p_frac, 3))
            print('shortest protein:', len(shortest_seq), 'residues,', short_p_count, 'are P  ->  proline fraction', round(short_p_frac, 3))
            check_q1_4(longest_seq, shortest_seq, long_p_count, long_p_frac, short_p_count, short_p_frac)
        """,
    ))
    cells.append(md(r"""
        Look at the four numbers you just printed. You want to say which of these two
        proteins is **more proline-rich**, and the two measures disagree. The raw count
        picks one protein; the proline fraction picks the other.

        So the question is not which protein wins, but which measure settles it fairly:
        the raw count, or the fraction? Write one sentence in `answer_q1_4` saying which one
        you would trust here, and why.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q1_4 = 'your answer here'\n\ncheck_written('Q1.4 written', answer_q1_4)",
        solution=(
            "answer_q1_4 = (\n"
            "    'The fraction, because it divides out length: a raw count is large for any long '\n"
            "    'protein and small for any short one, so it mostly measures size, not how P-rich '\n"
            "    'the protein is.'\n"
            ")\n\ncheck_written('Q1.4 written', answer_q1_4)"
        ),
    ))

    cells.append(md(r"""
        ---
        **Part 1 done.** `grains` now carries `p_frac`, `q_frac`, and `pq_frac`. Part 2
        uses them to compare gluten vs non-gluten grains with a histogram and a scatter
        plot, and to spot which "safe" grains look suspiciously gluten-like.
    """))
    return cells


# --------------------------------------------------------------------------- #
#  Part 2
# --------------------------------------------------------------------------- #

def part2(track: str, version: str) -> list[dict]:
    cells = [md(r"""
        ## Part 2 — Exploration

        Part 1 turned every protein into numbers. Before running any test or building any
        model, let's *look* at those numbers. Making pictures and summaries first is called
        **exploration** - you aren't proving anything yet, just seeing what the data looks like
        and noticing anything odd.
    """)]

    # ---- Q2.1: overlaid histogram ------------------------------------------
    cells.append(md(r"""
        ### Question 2.1

        A **histogram** shows how a set of numbers is spread out. It cuts the number line into
        **bins** (ranges) and shows how many values fall in each one. An **overlaid** histogram
        draws both groups on one chart, one set of bars per group, so you can compare them
        directly.

        Draw one for `pq_frac`, with one group per `gluten` value (`'yes'` and `'no'`).

        First choose your bins. `np.arange(start, stop, step)` makes a list of bin edges from
        `start` up to (but not including) `stop`, counting by `step`. For example,
        `np.arange(0, 1, 0.25)` gives `0, 0.25, 0.5, 0.75`.

        To pick the bins, first remember that `stop` has to land **past** the largest `pq_frac`, or the
        proteins above it get left out of the picture. Run the cell below to see the range
        the column actually covers so you know where `stop` should actually stop.

        For `step`, you're choosing the width of one bin. **There is no single correct width.**
        It's a choice about how to show the data, not a number you can solve for, so nothing
        here will tell you the answer. **Use `step = 0.02` to start.** 


        Once the plot works, come back and try `0.05` and `0.005` as your `step`. Too few bins and the two
        humps smear into one, but with too many, every bin holds only one or two proteins and the shape
        disappears into spikes. Seeing that trade-off is the point.
    """))
    pq_col = "grains.column('pq_frac')" if track == "ds" else "grains['pq_frac']"
    cells.append(code(
        f"# Run this first — it tells you what range your bins have to cover.\n"
        f"print('pq_frac runs from', round({pq_col}.min(), 3), 'to', round({pq_col}.max(), 3))"
    ))
    if track == "ds":
        cells.append(md(r"""
            **Hint:** `grains.hist(column, group=..., bins=...)` draws one histogram per value of
            the `group` column. It scales each group's bars so the total area is 1, which keeps
            the comparison fair when the groups have different numbers of proteins.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                my_bins = ...   # bin edges, made with np.arange(start, stop, step)

                ...   # draw the overlaid histogram of pq_frac, grouped by gluten, using my_bins

                check_q2_1(my_bins, grains)
            """,
            solution=r"""
                my_bins = np.arange(0, 0.76, 0.02)

                grains.hist('pq_frac', group='gluten', bins=my_bins)

                check_q2_1(my_bins, grains)
            """,
        ))
    else:
        cells.append(md(r"""
            **Hint:** pandas has no one-line grouped histogram, so use a loop. The loop below
            runs once per `gluten` value, with `label` set to `'no'` and then `'yes'`, and
            `subset` set to the rows for that value. In the loop, call
            `plt.hist(values, bins=..., alpha=0.5, density=True, label=label)`. Here,
            `alpha=0.5` makes the bars see-through so you can see where the groups overlap, and
            `density=True` scales each group's bars so the total area is 1, which keeps the
            comparison fair when the groups have different numbers of proteins.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                my_bins = ...   # bin edges, made with np.arange(start, stop, step)

                for label, subset in grains.groupby('gluten'):
                    ...   # one histogram of subset['pq_frac'] per group, using my_bins

                plt.xlabel('pq_frac')
                plt.legend(title='gluten')
                check_q2_1(my_bins, grains)
            """,
            solution=r"""
                my_bins = np.arange(0, 0.76, 0.02)

                for label, subset in grains.groupby('gluten'):
                    plt.hist(subset['pq_frac'], bins=my_bins, alpha=0.5, density=True, label=label)

                plt.xlabel('pq_frac')
                plt.legend(title='gluten')
                check_q2_1(my_bins, grains)
            """,
        ))

    # ---- Q2.2: scatter ------------------------------------------------------
    cells.append(md(r"""
        ### Question 2.2

        A **scatter plot** puts one dot on the page for each row, using one column for the
        horizontal position (x) and another for the vertical position (y). Make one with
        `p_frac` on the x-axis and `q_frac` on the y-axis, with the dots colored by `gluten`.
        Each dot is one protein.
    """))
    if track == "ds":
        cells.append(md(r"""
            **Hint:** `grains.scatter(x_column, y_column, group=...)` works like `hist`: the
            `group` column decides the colors.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                ...  

                check_q2_2(grains)
            """,
            solution=r"""
                grains.scatter('p_frac', 'q_frac', group='gluten')

                check_q2_2(grains)
            """,
        ))
    else:
        cells.append(md(r"""
            **Hint:** use the same kind of loop as in Q2.1, with
            `plt.scatter(x_values, y_values, s=10, alpha=0.6, label=label)` inside it. Here,
            `s=10` sets the dot size.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                for label, subset in grains.groupby('gluten'):
                    ...   # one scatter call per group: p_frac on x, q_frac on y

                plt.xlabel('p_frac')
                plt.ylabel('q_frac')
                plt.legend(title='gluten')
                check_q2_2(grains)
            """,
            solution=r"""
                for label, subset in grains.groupby('gluten'):
                    plt.scatter(subset['p_frac'], subset['q_frac'], s=10, alpha=0.6, label=label)

                plt.xlabel('p_frac')
                plt.ylabel('q_frac')
                plt.legend(title='gluten')
                check_q2_2(grains)
            """,
        ))
    cells.append(md(r"""
        Look at both plots together before you move on. Write one or two sentences in
        `answer_q2_2`: where do the two groups overlap, and do any dots from the `no` group
        sit up among the `yes` dots?
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q2_2 = 'your answer here'\n\ncheck_written('Q2.2 written', answer_q2_2)",
        solution=(
            "answer_q2_2 = (\n"
            "    'The two clusters do not separate cleanly: the yes group sits higher on both '\n"
            "    'p_frac and q_frac, but a band of no dots reaches up into its lower-left edge. '\n"
            "    'Those overlapping dots are almost all maize and sorghum, with a couple of oats.'\n"
            ")\n\ncheck_written('Q2.2 written', answer_q2_2)"
        ),
    ))

    # ---- Q2.3: group means --------------------------------------------------
    cells.append(md(r"""
        ### Question 2.3

        A picture shows the whole spread. A **group mean** squeezes each group down to a single
        number, which is easier to compare. Build a table `group_means` with one row for each
        `gluten` value (`'no'` and `'yes'`) and the mean of `p_frac`, `q_frac`, and `pq_frac`
        for each.
    """))
    if track == "ds":
        cells.append(md(r"""
            **Hint:** `table.group('column', np.mean)` takes the mean of every column in
            `table`, so use `select` first to keep just the columns you want. The new columns
            come back renamed with `mean` added, like `p_frac mean`.
        """))
        cells.append(solvable(
            version,
            scaffold="group_means = ...\ngroup_means.show()\n\ncheck_q2_3(group_means)",
            solution=(
                "group_means = grains.select('gluten', 'p_frac', 'q_frac', 'pq_frac').group('gluten', np.mean)\n"
                "group_means.show()\n\ncheck_q2_3(group_means)"
            ),
        ))
    else:
        cells.append(md(r"""
            **Hint:** `grains.groupby('gluten')` splits the rows by `gluten` value. Pick the
            columns you want in double square brackets, like `[['p_frac', 'q_frac']]`, then
            call `.mean()`.
        """))
        cells.append(solvable(
            version,
            scaffold="group_means = ...\ndisplay(group_means)\n\ncheck_q2_3(group_means)",
            solution=(
                "group_means = grains.groupby('gluten')[['p_frac', 'q_frac', 'pq_frac']].mean()\n"
                "display(group_means)\n\ncheck_q2_3(group_means)"
            ),
        ))

    # ---- Q2.4: per-grain means ----------------------------------------------
    cells.append(md(r"""
        ### Question 2.4

        The `no` group is really seven different grains lumped together (rice, maize, oats, and
        so on). Zoom in one level: build a table `by_grain` with the mean `pq_frac` for each
        `grain`, sorted so the largest mean comes first.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold="by_grain = ...\nby_grain.show()\n\ncheck_q2_4(by_grain)",
            solution=(
                "by_grain = grains.select('grain', 'pq_frac').group('grain', np.mean).sort('pq_frac mean', descending=True)\n"
                "by_grain.show()\n\ncheck_q2_4(by_grain)"
            ),
        ))
    else:
        cells.append(solvable(
            version,
            scaffold="by_grain = ...\ndisplay(by_grain)\n\ncheck_q2_4(by_grain)",
            solution=(
                "by_grain = grains.groupby('grain')['pq_frac'].mean().sort_values(ascending=False)\n"
                "display(by_grain)\n\ncheck_q2_4(by_grain)"
            ),
        ))
        cells.append(md(r"""
            > **pandas note.** Selecting one column with single brackets, `['pq_frac']`, gives a
            > `Series` (one labeled column), so `by_grain` is a `Series` indexed by `grain`, like
            > `per_grain` in Q0.2.
        """))

    # ---- Q2.5: written ------------------------------------------------------
    cells.append(md(r"""
        ### Question 2.5

        Wheat, barley, and rye are three grains known to trigger celiac disease. Which
        **non-gluten** grains come closest to those three gluten grains? Name them, using the
        table `by_grain` you just made.


        A **classifier** is a rule that predicts a label. Think about what a
        classifier like "high `pq_frac` means gluten" would say about these grains, and whether it
        would be right. Write one or two sentences in `answer_q2_5`.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q2_5 = 'your answer here'\n\ncheck_written('Q2.5 written', answer_q2_5)",
        solution=(
            "answer_q2_5 = (\n"
            "    'Oat, maize, and sorghum come closest. Their storage proteins are also rich in P and '\n"
            "    'Q, so a rule based on P and Q content alone would wrongly call them gluten grains '\n"
            "    '(false positives).'\n"
            ")\n\ncheck_written('Q2.5 written', answer_q2_5)"
        ),
    ))

    cells.append(md(r"""
        ---
        **Part 2 done.** Gluten proteins really do look different because they have a much higher share
        of `P` and `Q`. But three "safe" grains sit uncomfortably close. Part 3 asks whether the
        gap between the two groups is real or could have happened by chance.
    """))
    return cells


# --------------------------------------------------------------------------- #
#  Part 3
# --------------------------------------------------------------------------- #

def part3(track: str, version: str) -> list[dict]:
    cells = [md(r"""
        ## Part 3 — Is the difference real?

        Part 2 found a gap: gluten grains average a much higher `pq_frac` than the rest. But a
        gap in the data is not yet evidence. Split any 251 numbers into two piles at random and
        the piles will differ a little, just from which numbers happened to land where.

        So before reading anything into this gap, we have to rule out the dullest explanation:
        that the `gluten` label has nothing to do with `pq_frac`, and a gap this size is what
        random labeling produces anyway. The tool for that is a **permutation test**. We shuffle
        the labels thousands of times, measure the gap each time, and see where the real gap
        falls among them.
    """)]

    # ---- Q3.1: the observed difference --------------------------------------
    cells.append(md(r"""
        ### Question 3.1

        Start with the number we are trying to explain. Set `observed_diff` to the mean
        `pq_frac` of the gluten proteins **minus** the mean `pq_frac` of the rest.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold=r"""
                gluten_mean = ...
                safe_mean   = ...
                observed_diff = ...

                print('gluten mean    :', round(gluten_mean, 4))
                print('non-gluten mean:', round(safe_mean, 4))
                print('difference     :', round(observed_diff, 4))
                check_q3_1(observed_diff, grains)
            """,
            solution=r"""
                gluten_mean = grains.where('gluten', are.equal_to('yes')).column('pq_frac').mean()
                safe_mean   = grains.where('gluten', are.equal_to('no')).column('pq_frac').mean()
                observed_diff = gluten_mean - safe_mean

                print('gluten mean    :', round(gluten_mean, 4))
                print('non-gluten mean:', round(safe_mean, 4))
                print('difference     :', round(observed_diff, 4))
                check_q3_1(observed_diff, grains)
            """,
        ))
    else:
        cells.append(solvable(
            version,
            scaffold=r"""
                gluten_mean = ...
                safe_mean   = ...
                observed_diff = ...

                print('gluten mean    :', round(gluten_mean, 4))
                print('non-gluten mean:', round(safe_mean, 4))
                print('difference     :', round(observed_diff, 4))
                check_q3_1(observed_diff, grains)
            """,
            solution=r"""
                gluten_mean = grains[grains['gluten'] == 'yes']['pq_frac'].mean()
                safe_mean   = grains[grains['gluten'] == 'no']['pq_frac'].mean()
                observed_diff = gluten_mean - safe_mean

                print('gluten mean    :', round(gluten_mean, 4))
                print('non-gluten mean:', round(safe_mean, 4))
                print('difference     :', round(observed_diff, 4))
                check_q3_1(observed_diff, grains)
            """,
        ))

    # ---- Q3.2: written, the null hypothesis ---------------------------------
    cells.append(md(r"""
        ### Question 3.2

        A permutation test needs a **null hypothesis**: a specific, boring story about how the
        data could have come out this way with nothing interesting going on.

        The dataset holds 118 gluten proteins and 133 non-gluten ones. The null hypothesis is
        not about those counts; they are just how many of each we happened to collect, and they
        stay fixed no matter what. It is about the
        *gap* you measured in Q3.1.

        So the boring story goes: the `gluten` label tells you nothing about `pq_frac`. The 251
        values are what they are, and which ones ended up labeled `yes` was effectively a coin
        toss — so splitting these same numbers into a group of 118 and a group of 133 would
        throw up a gap like yours anyway.

        Write that null hypothesis in your own words in `answer_q3_2`, in one or two sentences.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q3_2 = 'your answer here'\n\ncheck_written('Q3.2 written', answer_q3_2)",
        solution=(
            "answer_q3_2 = (\n"
            "    'Null hypothesis: the gluten label is unrelated to pq_frac. The 251 pq_frac values '\n"
            "    'would look the same however they were split, and any gap between a group of 118 and '\n"
            "    'a group of 133 is just the luck of which values landed in which group.'\n"
            ")\n\ncheck_written('Q3.2 written', answer_q3_2)"
        ),
    ))

    # ---- Q3.3: the simulation -----------------------------------------------
    cells.append(md(r"""
        ### Question 3.3

        Now act out the null hypothesis. One **trial** is: shuffle the `gluten` labels among the
        proteins, leaving every `pq_frac` value exactly where it is, then recompute the
        difference in means the same way you did in Q3.1. That is one difference the null
        hypothesis could have produced.

        Do that 5,000 times and keep every answer. (5,000 is a convention, not a derived
        number. Just enough that the shape of the result settles down, few enough to finish
        while you wait. This part takes about ten seconds to run.)

        Write `one_simulated_difference()` so it returns a single trial's difference, then call
        it 5,000 times and collect the results in `simulated_diffs`.
    """))
    if track == "ds":
        cells.append(md(r"""
            **Hint:** `grains.sample(with_replacement=False)` returns the whole table with its
            rows in a random order. Called with no `k` it takes *all* 251 rows, and without
            replacement each row comes back exactly once.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                def one_simulated_difference():
                    shuffled_labels = ...
                    shuffled = grains.with_column('shuffled', shuffled_labels)
                    yes_mean = ...
                    no_mean  = ...
                    return ...

                simulated_diffs = ...   # 5000 trials, collected

                print('collected', len(simulated_diffs), 'simulated differences')
                check_q3_3(simulated_diffs, observed_diff)
            """,
            solution=r"""
                def one_simulated_difference():
                    shuffled_labels = grains.sample(with_replacement=False).column('gluten')
                    shuffled = grains.with_column('shuffled', shuffled_labels)
                    yes_mean = shuffled.where('shuffled', are.equal_to('yes')).column('pq_frac').mean()
                    no_mean  = shuffled.where('shuffled', are.equal_to('no')).column('pq_frac').mean()
                    return yes_mean - no_mean

                simulated_diffs = make_array()
                for i in np.arange(5000):
                    simulated_diffs = np.append(simulated_diffs, one_simulated_difference())

                print('collected', len(simulated_diffs), 'simulated differences')
                check_q3_3(simulated_diffs, observed_diff)
            """,
        ))
    else:
        cells.append(md(r"""
            **Hint:** `np.random.permutation(grains['gluten'].values)` gives you the labels in a
            random order as a plain array — every label exactly once, so the 118/133 split
            survives it untouched.

            > Use `.values` and not the `Series` itself. `grains['gluten'].sample(frac=1)` also
            > shuffles, but it carries each label's original index along with it, so pandas
            > quietly puts everything back where it started the moment you line it up against
            > another column. A plain array has no index to re-align on.
        """))
        cells.append(solvable(
            version,
            scaffold=r"""
                pq_values = grains['pq_frac'].values

                def one_simulated_difference():
                    shuffled_labels = ...
                    yes_mean = ...
                    no_mean  = ...
                    return ...

                simulated_diffs = ...   # 5000 trials, collected

                print('collected', len(simulated_diffs), 'simulated differences')
                check_q3_3(simulated_diffs, observed_diff)
            """,
            solution=r"""
                pq_values = grains['pq_frac'].values

                def one_simulated_difference():
                    shuffled_labels = np.random.permutation(grains['gluten'].values)
                    yes_mean = pq_values[shuffled_labels == 'yes'].mean()
                    no_mean  = pq_values[shuffled_labels == 'no'].mean()
                    return yes_mean - no_mean

                simulated_diffs = []
                for i in np.arange(5000):
                    simulated_diffs.append(one_simulated_difference())
                simulated_diffs = np.array(simulated_diffs)

                print('collected', len(simulated_diffs), 'simulated differences')
                check_q3_3(simulated_diffs, observed_diff)
            """,
        ))

    # ---- Q3.4: null distribution + p-value ----------------------------------
    cells.append(md(r"""
        ### Question 3.4

    """))

    # Step 1 — the null distribution
    cells.append(md(r"""
        **Step 1 — draw the null distribution.**

        Your 5,000 simulated differences *are* the null distribution: the whole range of gaps
        the boring story produces. Draw them as a histogram, using
        `bins=np.arange(-0.10, 0.10, 0.005)`. Everything else in the cell is written for you.

        Keep the plot and the check in this one cell — the check reads whatever figure the cell
        just drew.
    """))
    if track == "ds":
        step1_scaffold = (
            "# Don't change this line. The datascience library draws histograms from a table\n"
            "# column, so this wraps your array in a one-column table for it.\n"
            "simulated_table = Table().with_column('simulated difference', simulated_diffs)\n\n"
            "...   # histogram of simulated_table, using the bins above\n\n"
            "# This adds a red dot on the axis at the observed value.\n"
            "plt.scatter(observed_diff, 0, color='red', s=60, zorder=3)\n"
            "plt.xlabel('difference in mean pq_frac')\n"
            "check_q3_4_plot(simulated_diffs)"
        )
        step1_solution = (
            "# Don't change this line. The datascience library draws histograms from a table\n"
            "# column, so this wraps your array in a one-column table for it.\n"
            "simulated_table = Table().with_column('simulated difference', simulated_diffs)\n\n"
            "simulated_table.hist(bins=np.arange(-0.10, 0.10, 0.005))\n\n"
            "# This adds a red dot on the axis at the observed value.\n"
            "plt.scatter(observed_diff, 0, color='red', s=60, zorder=3)\n"
            "plt.xlabel('difference in mean pq_frac')\n"
            "check_q3_4_plot(simulated_diffs)"
        )
    else:
        step1_scaffold = (
            "...   # histogram of simulated_diffs, using the bins above\n\n"
            "# This adds a red dot on the axis at the observed value.\n"
            "plt.scatter(observed_diff, 0, color='red', s=60, zorder=3)\n"
            "plt.xlabel('difference in mean pq_frac')\n"
            "check_q3_4_plot(simulated_diffs)"
        )
        step1_solution = (
            "plt.hist(simulated_diffs, bins=np.arange(-0.10, 0.10, 0.005))\n\n"
            "# This adds a red dot on the axis at the observed value.\n"
            "plt.scatter(observed_diff, 0, color='red', s=60, zorder=3)\n"
            "plt.xlabel('difference in mean pq_frac')\n"
            "check_q3_4_plot(simulated_diffs)"
        )
    cells.append(solvable(version, scaffold=step1_scaffold, solution=step1_solution))

    cells.append(md(r"""
        Look at how far apart those two things are! The red dot is not out in
        the tail of the null distribution — it is off the end of it entirely! Every
        simulated difference is bunched near zero. Not one shuffle in 5,000 got anywhere close.

        **Step 2 — put a number on it.**

        The p-value is the share of simulated differences that are *at least as large as*
        `observed_diff`. It answers the the question, "if the null hypothesis were true, how often would I see
        a gap this big?"

        Compute it in two pieces: `n_at_least`, the count, and then `p_value`, that count
        divided by the number of trials. Keeping the count as its own variable is worth it —
        a p-value is a *share*, always between 0 and 1, and the raw count is what makes the
        paragraph after this one readable.
    """))
    cells.append(md(r"""
        **Hint:** `np.count_nonzero(condition)` counts how many entries of a True/False array
        are True.
    """))
    cells.append(solvable(
        version,
        scaffold=(
            "n_at_least = ...\n"
            "p_value = ...\n\n"
            "print('simulated differences at least as large as observed:', n_at_least, 'out of', len(simulated_diffs))\n"
            "print('p-value:', p_value)\n"
            "check_q3_4_p(p_value, n_at_least, simulated_diffs, observed_diff)"
        ),
        solution=(
            "n_at_least = np.count_nonzero(simulated_diffs >= observed_diff)\n"
            "p_value = n_at_least / len(simulated_diffs)\n\n"
            "print('simulated differences at least as large as observed:', n_at_least, 'out of', len(simulated_diffs))\n"
            "print('p-value:', p_value)\n"
            "check_q3_4_p(p_value, n_at_least, simulated_diffs, observed_diff)"
        ),
    ))
    cells.append(md(r"""
        Your count came out as zero out of 5,000, so the p-value is exactly `0.0`. Two things
        about that number are worth getting exactly right.

        **First: the probability of what?** This is the easiest thing in statistics to say
        backwards, so it is worth spelling out. A p-value is the probability of seeing a gap
        *at least as big as yours* **in a world where the null hypothesis is true**. Your 5,000
        shuffles were that world — 5,000 draws from it — and not one of them reached 0.2881.

        It is **not** the probability that the null hypothesis is true. The simulation cannot
        tell you that, because every trial it ran had the null built in as an assumption. You
        can ask a world "how often does this happen here?" You cannot ask it "are you real?"

        **Second: `0.0` does not mean impossible.** It means it did not happen in 5,000 tries.
        With 5,000 trials the smallest non-zero answer available is 1/5000 = 0.0002, so the
        honest way to report this is **p < 0.0002**, not **p = 0**. Running more trials would
        buy you a smaller ceiling, never a zero.
    """))

    # ---- Q3.5: written ------------------------------------------------------
    cells.append(md(r"""
        ### Question 3.5

        A p-value answers one narrow question and gets asked to answer several others. The
        paragraph above ruled out the first misreading — it is not the probability that the
        null hypothesis is true. Two more are worth ruling out, and both matter for where this
        project goes next.

        **Does a small p-value mean the difference is big?** You have two numbers in hand:
        a gap of `0.2881` and a p-value under 0.0002. They are separate facts. Which of the
        two is telling you the *size* of the gap, and what is the other one telling you?

        **Does it mean `pq_frac` can now identify which grain a new protein came from?** Look
        back at `by_grain` from Q2.4 before you answer this one.

        In `answer_q3_5`, write two or three sentences: what this result *does* let you
        conclude, and what it does not.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q3_5 = 'your answer here'\n\ncheck_written('Q3.5 written', answer_q3_5)",
        solution=(
            "answer_q3_5 = (\n"
            "    'It lets me rule out the boring explanation: a gap this big essentially never comes '\n"
            "    'out of random labeling, so the gluten label and pq_frac really are related. It does '\n"
            "    'not tell me how likely the null hypothesis is, because the simulation assumed the '\n"
            "    'null the whole way through. It does not tell me the gap is big either - that is '\n"
            "    'what observed_diff measures, and 0.2881 would have the same p-value here whether I '\n"
            "    'thought it was a lot or a little. And it says nothing about prediction: oat, maize, '\n"
            "    'and sorghum still sit close to the gluten grains in by_grain, so a rule based on '\n"
            "    'pq_frac alone can be clearly better than chance and still get those three wrong.'\n"
            ")\n\ncheck_written('Q3.5 written', answer_q3_5)"
        ),
    ))

    cells.append(md(r"""
        ---
        **Part 3 done.** The gap is real: random labeling does not produce it. But "real" is a
        low bar — it says the difference exists, not that it is useful. Part 4 goes after a
        sharper feature, one that counts not just *how much* P and Q a protein has but how they
        are arranged, and watches what that does to the three borderline grains.
    """))
    return cells


# --------------------------------------------------------------------------- #
#  Part 4
# --------------------------------------------------------------------------- #

def part4(track: str, version: str) -> list[dict]:
    cells = [md(r"""
        ## Part 4 — A sharper feature

        Part 3 settled that the gap is real. It did not make the gap *useful*, and Q2.4 showed
        why: oat, maize, and sorghum sit between the two groups. Their storage proteins are
        prolamins too, so they really are rich in P and Q, and any rule built on `pq_frac`
        alone has to either miss some gluten or wrongly flag them.

        So the problem is not the threshold, it's the feature. `pq_frac` counts **how much** P
        and Q a protein has and ignores **how they are arranged**, and it turns out arrangement is where
        gluten is actually distinctive. The immune-triggering stretches of gluten are built
        from tandem repeats, long runs of `...PQPQPQ...`, while maize and sorghum have
        P and Q scattered throughout the sequence instead.

        In this part you'll build a feature that can tell those apart, then watch what it does to
        the three borderline grains.
    """)]

    # ---- Q4.1: motif_rate ---------------------------------------------------
    cells.append(md(r"""
        ### Question 4.1

        Write `motif_rate(seq, motif)`: the number of times `motif` appears in `seq`, per 100
        residues. Dividing by length is the same move as in Q1.2 — it keeps long and short
        proteins comparable — and the ×100 helps keep the numbers readable.

        **Careful!** Slow down and make sure you **count overlapping copies separately.** The
        string `'QQQ'` contains `'QQ'` **twice**: once starting at position 0, once starting at
        position 1. They share a letter, and both count.

        Python's built-in `'QQQ'.count('QQ')` returns **1**, because `str.count` skips past
        each match it finds. So you cannot use it here — walk the positions yourself and check
        the slice at each one.
    """))
    cells.append(md(r"""
        > **Why this matters even though it looks like a technicality.** For the motif we
        > actually care about, `'PQ'`, two copies can never overlap — `P` and `Q` are different
        > letters — so `str.count` would give you the right answer on this dataset and you'd
        > never find out. The check below tests `'QQ'` on `'QQQ'` precisely because that is the
        > case that tells a correct function from a lucky one.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def motif_rate(seq, motif):
                count = 0
                last_start = len(seq) - len(motif)
                for i in np.arange(last_start + 1):
                    ...   # if the slice of seq starting at i matches motif, add 1 to count
                return ...   # count, per 100 residues

            check_q4_1(motif_rate)
        """,
        solution=r"""
            def motif_rate(seq, motif):
                count = 0
                last_start = len(seq) - len(motif)
                for i in np.arange(last_start + 1):
                    if seq[i:i + len(motif)] == motif:
                        count = count + 1
                return count / len(seq) * 100

            check_q4_1(motif_rate)
        """,
    ))

    # ---- Q4.2: the column ---------------------------------------------------
    cells.append(md(r"""
        ### Question 4.2

        Add a `pq_motif` column to `grains`: `motif_rate(sequence, 'PQ')` for every row.

        `apply` hands your function one argument — the value in the column — so it can't pass
        `'PQ'` along for you. Write a small one-argument helper that calls `motif_rate` with
        the motif already filled in, and apply that.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold=r"""
                def pq_motif_rate(seq):
                    return ...

                grains = ...   # add a pq_motif column built with pq_motif_rate

                grains.select('grain', 'gluten', 'pq_frac', 'pq_motif').show(5)
                check_q4_2(grains)
            """,
            solution=r"""
                def pq_motif_rate(seq):
                    return motif_rate(seq, 'PQ')

                grains = grains.with_columns('pq_motif', grains.apply(pq_motif_rate, 'sequence'))

                grains.select('grain', 'gluten', 'pq_frac', 'pq_motif').show(5)
                check_q4_2(grains)
            """,
        ))
    else:
        cells.append(solvable(
            version,
            scaffold=r"""
                def pq_motif_rate(seq):
                    return ...

                grains['pq_motif'] = ...

                display(grains[['grain', 'gluten', 'pq_frac', 'pq_motif']].head(5))
                check_q4_2(grains)
            """,
            solution=r"""
                def pq_motif_rate(seq):
                    return motif_rate(seq, 'PQ')

                grains['pq_motif'] = grains['sequence'].apply(pq_motif_rate)

                display(grains[['grain', 'gluten', 'pq_frac', 'pq_motif']].head(5))
                check_q4_2(grains)
            """,
        ))

    # ---- Q4.3: by gluten ----------------------------------------------------
    cells.append(md(r"""
        ### Question 4.3

        First the coarse view. Build `motif_means`: the mean `pq_frac` **and** the mean
        `pq_motif` for each `gluten` value. Keeping both columns is the point — you want to see
        the two features side by side, not one after the other.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold="motif_means = ...\nmotif_means.show()\n\ncheck_q4_3(motif_means)",
            solution=(
                "motif_means = grains.select('gluten', 'pq_frac', 'pq_motif').group('gluten', np.mean)\n"
                "motif_means.show()\n\ncheck_q4_3(motif_means)"
            ),
        ))
    else:
        cells.append(solvable(
            version,
            scaffold="motif_means = ...\ndisplay(motif_means)\n\ncheck_q4_3(motif_means)",
            solution=(
                "motif_means = grains.groupby('gluten')[['pq_frac', 'pq_motif']].mean()\n"
                "display(motif_means)\n\ncheck_q4_3(motif_means)"
            ),
        ))
    cells.append(md(r"""
        Compare the two columns as *ratios*, not differences, since they are in different units.
        On `pq_frac` the gluten group is a bit under 3× the rest. On `pq_motif` it is closer to
        13×. The second feature separates the two groups far more sharply than the first.
    """))

    # ---- Q4.4: by grain -----------------------------------------------------
    cells.append(md(r"""
        ### Question 4.4

        Now the view that matters. Build `motif_by_grain`: mean `pq_frac` and mean `pq_motif`
        for each `grain`, sorted by mean `pq_motif` with the largest first.

        This is Q2.4's table with one column added, and the added column is the whole argument
        of Part 4. Watch what happens to the three grains that were stuck in the middle.
    """))
    if track == "ds":
        cells.append(solvable(
            version,
            scaffold="motif_by_grain = ...\nmotif_by_grain.show()\n\ncheck_q4_4(motif_by_grain)",
            solution=(
                "motif_by_grain = grains.select('grain', 'pq_frac', 'pq_motif').group('grain', np.mean).sort('pq_motif mean', descending=True)\n"
                "motif_by_grain.show()\n\ncheck_q4_4(motif_by_grain)"
            ),
        ))
    else:
        cells.append(solvable(
            version,
            scaffold="motif_by_grain = ...\ndisplay(motif_by_grain)\n\ncheck_q4_4(motif_by_grain)",
            solution=(
                "motif_by_grain = grains.groupby('grain')[['pq_frac', 'pq_motif']].mean().sort_values('pq_motif', ascending=False)\n"
                "display(motif_by_grain)\n\ncheck_q4_4(motif_by_grain)"
            ),
        ))
    cells.append(md(r"""
        Read the two columns across for maize and sorghum. On `pq_frac` they sit at 0.27 and
        0.26 against roughly 0.47 for the gluten grains and 0.12–0.14 for the clearly safe
        ones — stranded in between, which is exactly the problem Q2.5 asked you to name. On
        `pq_motif` they drop to 0.8, down with buckwheat and quinoa and far below wheat's 5.0.
        They are not borderline on this feature at all.

        Oat is the honest exception. It falls from the middle too, but only to 1.5, still a few
        times higher than the safe grains. That is not a flaw in the feature — oat avenin
        genuinely does carry some repeat structure, which is part of why oat's safety in celiac
        disease is more contested than rice's. Hold onto that: two oat proteins are waiting in
        the mystery set in Part 5.
    """))

    # ---- Q4.5: written ------------------------------------------------------
    cells.append(md(r"""
        ### Question 4.5

        A feature is **specific** when a high value really does mean the thing you care about,
        rather than something that merely travels with it. `pq_frac` turned out not to be:
        plenty of maize protein scores high on it without being gluten.

        In `answer_q4_5`, write two or three sentences on why counting `PQ` repeats is more
        specific to real gluten than counting P and Q separately. What can the repeat rate
        see that the fraction cannot?
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q4_5 = 'your answer here'\n\ncheck_written('Q4.5 written', answer_q4_5)",
        solution=(
            "answer_q4_5 = (\n"
            "    'pq_frac only measures how much P and Q a protein contains, so any prolamin that '\n"
            "    'happens to be rich in those two amino acids scores high - which is why maize and '\n"
            "    'sorghum looked borderline. The motif rate measures arrangement instead of amount: '\n"
            "    'it only counts P and Q that sit next to each other in tandem repeats, which is the '\n"
            "    'structure the immunogenic gluten fragments are actually made of. Maize and sorghum '\n"
            "    'have the residues without that arrangement, so they drop to the safe cluster.'\n"
            ")\n\ncheck_written('Q4.5 written', answer_q4_5)"
        ),
    ))

    cells.append(md(r"""
        ---
        **Part 4 done.** You now have two features that disagree about three grains, and good
        reason to trust the second one. Part 5 stops arguing and tests it: build a classifier,
        feed it each feature set in turn, and see which one holds up on proteins it has never
        seen.
    """))
    return cells


# --------------------------------------------------------------------------- #
#  Part 5
# --------------------------------------------------------------------------- #

def part5(track: str, version: str) -> list[dict]:
    ds = track == "ds"
    cells = [md(r"""
        ## Part 5 — Prediction

        Everything so far described the data you already have. This part does something
        different: it builds a rule that takes a protein nobody has labeled and says *gluten*
        or *not gluten*. That rule is a **classifier**, and the one you are about to write is
        **k-nearest-neighbors**, or k-NN.

        The idea is almost too simple to need a name. To label a new protein, find the `k`
        proteins in your data that are most similar to it, and go with whatever most of them
        are. "Similar" means close together when you plot the features — which is why Part 4
        mattered, because it decided what close *means*.

        This part also contains the project's real lesson, and it is not about classifiers.
        You will measure the same model two ways, get two very different answers, and have to
        work out which one to believe.
    """)]

    # ---- 5a. Setup ----------------------------------------------------------
    cells.append(md(r"""
        ### 5a. Splitting the data

        ### Question 5.1

        You cannot judge a model on the same proteins you built it from — it has already seen
        the answers. So hold some back. Split `grains` into **`train`** (70%, the proteins the
        classifier may look at) and **`test`** (the other 30%, kept out of sight until you
        want a score).

        The shuffle matters as much as the split. `grains.csv` is ordered by grain, all the
        wheat together and all the rice together, so slicing it unshuffled would put entire
        grains on one side and none on the other.

        The first two lines are given, so everyone ends up with the same split and the same
        numbers for the rest of the part.
    """))
    if ds:
        split_given = (
            "# GIVEN - don't change these two lines. The seed fixes the shuffle so your numbers\n"
            "# match the ones quoted later in this part.\n"
            "np.random.seed(5)\n"
            "shuffled = grains.take(np.random.permutation(grains.num_rows))\n\n"
            "n_train = int(0.7 * shuffled.num_rows)\n"
        )
        cells.append(md(r"""
            **Hint:** `shuffled.take(np.arange(a, b))` gives you the rows from position `a` up
            to (but not including) `b`.
        """))
        scaffold = split_given + (
            "train = ...\n"
            "test  = ...\n\n"
            "print('train:', train.num_rows, ' test:', test.num_rows)\n"
            "check_q5_1(train, test, grains)"
        )
        solution = split_given + (
            "train = shuffled.take(np.arange(n_train))\n"
            "test  = shuffled.take(np.arange(n_train, shuffled.num_rows))\n\n"
            "print('train:', train.num_rows, ' test:', test.num_rows)\n"
            "check_q5_1(train, test, grains)"
        )
    else:
        split_given = (
            "# GIVEN - don't change these two lines. The seed fixes the shuffle so your numbers\n"
            "# match the ones quoted later in this part.\n"
            "np.random.seed(5)\n"
            "shuffled = grains.iloc[np.random.permutation(len(grains))].reset_index(drop=True)\n\n"
            "n_train = int(0.7 * len(shuffled))\n"
        )
        cells.append(md(r"""
            **Hint:** `shuffled.iloc[a:b]` gives you the rows from position `a` up to (but not
            including) `b`, and `shuffled.iloc[a:]` gives everything from `a` onward.
        """))
        scaffold = split_given + (
            "train = ...\n"
            "test  = ...\n\n"
            "print('train:', len(train), ' test:', len(test))\n"
            "check_q5_1(train, test, grains)"
        )
        solution = split_given + (
            "train = shuffled.iloc[:n_train]\n"
            "test  = shuffled.iloc[n_train:]\n\n"
            "print('train:', len(train), ' test:', len(test))\n"
            "check_q5_1(train, test, grains)"
        )
    cells.append(solvable(version, scaffold=scaffold, solution=solution))

    cells.append(md(r"""
        ### Question 5.2

        In `answer_q5_2`, write two or three sentences covering both halves of what you just
        did: why the split has to happen **before** you look at any accuracy number, and why
        the rows had to be **shuffled** first.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q5_2 = 'your answer here'\n\ncheck_written('Q5.2 written', answer_q5_2)",
        solution=(
            "answer_q5_2 = (\n"
            "    'The point of the test set is to stand in for proteins the model has never seen, so '\n"
            "    'it only means something while it stays unseen - if I look at it and then change the '\n"
            "    'model, I have started fitting it and the number stops being honest. The shuffle is '\n"
            "    'needed because grains.csv is ordered by grain, so an unshuffled 70/30 slice would '\n"
            "    'put whole grains entirely in train and others entirely in test, and I would be '\n"
            "    'measuring whether the model generalizes across grains rather than across proteins.'\n"
            ")\n\ncheck_written('Q5.2 written', answer_q5_2)"
        ),
    ))

    # ---- 5b. k-NN from scratch ---------------------------------------------
    cells.append(md(r"""
        ### 5b. Building k-NN from scratch

        Three small functions, each one a question. Before them, one given helper.

        A classifier works on **points**, not on table rows: each protein becomes a list of
        numbers, one per feature. The cell below turns a table and a list of feature names into
        an array with one row per protein and one column per feature. It is plumbing, so it is
        written for you — but run it and look at what it prints, because every function after
        this works on arrays shaped like that.
    """))
    if ds:
        fm_src = (
            "# GIVEN - just run this.\n"
            "def feature_matrix(t, features):\n"
            "    \"\"\"One row per protein, one column per feature.\"\"\"\n"
            "    return np.array([t.column(f) for f in features]).T\n\n"
            "def labels_of(t):\n"
            "    return t.column('gluten')\n\n"
            "example = feature_matrix(train, ['p_frac', 'q_frac'])\n"
            "print('shape:', example.shape, '  (proteins, features)')\n"
            "print('first three proteins:')\n"
            "print(example[:3])"
        )
    else:
        fm_src = (
            "# GIVEN - just run this.\n"
            "def feature_matrix(t, features):\n"
            "    \"\"\"One row per protein, one column per feature.\"\"\"\n"
            "    return t[features].values\n\n"
            "def labels_of(t):\n"
            "    return t['gluten'].values\n\n"
            "example = feature_matrix(train, ['p_frac', 'q_frac'])\n"
            "print('shape:', example.shape, '  (proteins, features)')\n"
            "print('first three proteins:')\n"
            "print(example[:3])"
        )
    cells.append(code(fm_src))

    cells.append(md(r"""
        ### Question 5.3

        Write `distance(point1, point2)`: the straight-line distance between two points, each
        given as an array of feature values.

        In two dimensions this is the Pythagorean theorem — square the gap along each axis, add
        the squares, take the square root. The same formula works for any number of features,
        which is the whole reason k-NN does not care how many you give it.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def distance(point1, point2):
                return ...

            check_q5_3(distance)
        """,
        solution=r"""
            def distance(point1, point2):
                return np.sqrt(np.sum((point1 - point2) ** 2))

            check_q5_3(distance)
        """,
    ))

    cells.append(md(r"""
        ### Question 5.4

        Write `classify(test_point, train_points, train_labels, k)`. It should measure the
        distance from `test_point` to every row of `train_points`, find the `k` smallest, and
        return whichever label is in the majority among those `k`.

        `np.argsort(values)` returns the *positions* that would sort the array, smallest first
        — so the first `k` of those are the positions of the `k` nearest training proteins.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def classify(test_point, train_points, train_labels, k):
                distances = ...   # one distance per training protein
                nearest = ...     # positions of the k smallest
                votes = train_labels[nearest]
                return ...        # 'yes' or 'no', whichever is in the majority

            check_q5_4(classify)
        """,
        solution=r"""
            def classify(test_point, train_points, train_labels, k):
                distances = np.array([distance(test_point, p) for p in train_points])
                nearest = np.argsort(distances)[:k]
                votes = train_labels[nearest]
                return 'yes' if np.count_nonzero(votes == 'yes') > k / 2 else 'no'

            check_q5_4(classify)
        """,
    ))

    cells.append(md(r"""
        ### Question 5.5

        Write `accuracy(train_points, train_labels, eval_points, eval_labels, k)`: classify
        every row of `eval_points` and return the share it gets right.

        Then use it to score the classifier on `test`, using `p_frac` and `q_frac` as the
        features and `k = 5`.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            def accuracy(train_points, train_labels, eval_points, eval_labels, k):
                predictions = ...   # one prediction per row of eval_points
                return ...          # the share that match eval_labels

            features = ['p_frac', 'q_frac']
            test_accuracy = accuracy(
                feature_matrix(train, features), labels_of(train),
                feature_matrix(test, features), labels_of(test), 5)

            print('test accuracy:', round(test_accuracy, 4))
            check_q5_5(test_accuracy)
        """,
        solution=r"""
            def accuracy(train_points, train_labels, eval_points, eval_labels, k):
                predictions = np.array([classify(p, train_points, train_labels, k) for p in eval_points])
                return np.count_nonzero(predictions == eval_labels) / len(eval_labels)

            features = ['p_frac', 'q_frac']
            test_accuracy = accuracy(
                feature_matrix(train, features), labels_of(train),
                feature_matrix(test, features), labels_of(test), 5)

            print('test accuracy:', round(test_accuracy, 4))
            check_q5_5(test_accuracy)
        """,
    ))

    cells.append(md(r"""
        98.7% — 75 of 76. Against the 53% baseline from Q0.3, that looks like a finished
        project.

        ### Question 5.6

        It is not. In `answer_q5_6`, give one concrete reason not to read that number as "how
        often this would be right about a protein from a grain that isn't in this dataset."

        Think about where the test proteins came from.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q5_6 = 'your answer here'\n\ncheck_written('Q5.6 written', answer_q5_6)",
        solution=(
            "answer_q5_6 = (\n"
            "    'Train and test are random draws from the same 10 grains and the same protein '\n"
            "    'families, so for almost every test protein there is a near-twin sitting in train - '\n"
            "    'often another storage protein from the same grain. The model can lean on those '\n"
            "    'grain-specific regularities instead of on anything about gluten, and none of that '\n"
            "    'transfers to a grain it has never seen.'\n"
            ")\n\ncheck_written('Q5.6 written', answer_q5_6)"
        ),
    ))

    # ---- 5c. Features and scaling ------------------------------------------
    cells.append(md(r"""
        ### 5c. A harder test, and what it exposes

        So you need proteins that are genuinely unlike the training data. `data/grains_mystery.csv`
        holds 18 of them, chosen to be awkward on purpose: short high-molecular-weight and
        D-type glutenins, which are gluten but do not look it, and oat avenins, which are not
        gluten but do.

        You do not get the labels. Those are in a separate file your instructor has, and the
        checks below use it so you can still see how you did.

        ### Question 5.7

        Load the mystery set and give it the same feature columns `grains` has, using the same
        functions from Parts 1 and 4. Then add `n_residues` — the protein's length — to
        `train`, `test`, **and** `mystery`, since the next question uses it as a feature.
    """))
    if ds:
        q57_scaffold = (
            "mystery = Table.read_table('data/grains_mystery.csv')\n\n"
            "mystery = mystery.with_columns(\n"
            "    'p_frac', ...,\n"
            "    'q_frac', ...,\n"
            "    'pq_motif', ...,\n"
            ")\n\n"
            "# n_residues on all three tables\n"
            "train   = train.with_columns('n_residues', ...)\n"
            "test    = test.with_columns('n_residues', ...)\n"
            "mystery = mystery.with_columns('n_residues', ...)\n\n"
            "mystery.select('seq_id', 'protein_name', 'p_frac', 'pq_motif', 'n_residues').show(5)\n"
            "check_q5_7(mystery)"
        )
        q57_solution = (
            "mystery = Table.read_table('data/grains_mystery.csv')\n\n"
            "mystery = mystery.with_columns(\n"
            "    'p_frac', mystery.apply(proline_fraction, 'sequence'),\n"
            "    'q_frac', mystery.apply(glutamine_fraction, 'sequence'),\n"
            "    'pq_motif', mystery.apply(pq_motif_rate, 'sequence'),\n"
            ")\n\n"
            "# n_residues on all three tables\n"
            "train   = train.with_columns('n_residues', train.apply(len, 'sequence'))\n"
            "test    = test.with_columns('n_residues', test.apply(len, 'sequence'))\n"
            "mystery = mystery.with_columns('n_residues', mystery.apply(len, 'sequence'))\n\n"
            "mystery.select('seq_id', 'protein_name', 'p_frac', 'pq_motif', 'n_residues').show(5)\n"
            "check_q5_7(mystery)"
        )
    else:
        q57_scaffold = (
            "mystery = pd.read_csv('data/grains_mystery.csv')\n\n"
            "mystery['p_frac'] = ...\n"
            "mystery['q_frac'] = ...\n"
            "mystery['pq_motif'] = ...\n\n"
            "# n_residues on all three frames\n"
            "train = train.copy()\n"
            "test = test.copy()\n"
            "train['n_residues']   = ...\n"
            "test['n_residues']    = ...\n"
            "mystery['n_residues'] = ...\n\n"
            "display(mystery[['seq_id', 'protein_name', 'p_frac', 'pq_motif', 'n_residues']].head(5))\n"
            "check_q5_7(mystery)"
        )
        q57_solution = (
            "mystery = pd.read_csv('data/grains_mystery.csv')\n\n"
            "mystery['p_frac'] = mystery['sequence'].apply(proline_fraction)\n"
            "mystery['q_frac'] = mystery['sequence'].apply(glutamine_fraction)\n"
            "mystery['pq_motif'] = mystery['sequence'].apply(pq_motif_rate)\n\n"
            "# n_residues on all three frames\n"
            "train = train.copy()\n"
            "test = test.copy()\n"
            "train['n_residues']   = train['sequence'].apply(len)\n"
            "test['n_residues']    = test['sequence'].apply(len)\n"
            "mystery['n_residues'] = mystery['sequence'].apply(len)\n\n"
            "display(mystery[['seq_id', 'protein_name', 'p_frac', 'pq_motif', 'n_residues']].head(5))\n"
            "check_q5_7(mystery)"
        )
    cells.append(solvable(version, scaffold=q57_scaffold, solution=q57_solution))

    cells.append(md(r"""
        ### Question 5.8

        Now score three different feature sets two ways each — on `test`, and on `mystery` —
        with `k = 5` throughout. Collect the six numbers in a dictionary called `results`,
        using exactly these three labels:

        | label | features |
        |---|---|
        | `'length'` | `['n_residues']` |
        | `'composition'` | `['p_frac', 'q_frac']` |
        | `'motif + composition'` | `['pq_motif', 'p_frac']` |

        Each value is a pair: `(test accuracy, mystery accuracy)`.

        The mystery set has no `gluten` column, so the given line below asks the checks
        module for the true labels, which is where they are kept. Scoring your predictions
        is the only thing they are used for — don't reach for them anywhere else.
    """))
    if ds:
        key_line = (
            "# GIVEN - the held-out answer key, used only to score your predictions.\n"
            "mystery_labels = mystery_answer_key()\n"
        )
        loop_body = (
            "for label, features in feature_sets.items():\n"
            "    tr_points = feature_matrix(train, features)\n"
            "    tr_labels = labels_of(train)\n"
            "    results[label] = (\n"
            "        accuracy(tr_points, tr_labels, feature_matrix(test, features), labels_of(test), 5),\n"
            "        accuracy(tr_points, tr_labels, feature_matrix(mystery, features), mystery_labels, 5),\n"
            "    )\n"
        )
        show_results = (
            "for label, (t, m) in results.items():\n"
            "    print(f'{label:22} test {t:.3f}   mystery {m:.3f}')\n"
        )
    else:
        key_line = (
            "# GIVEN - the held-out answer key, used only to score your predictions.\n"
            "mystery_labels = mystery_answer_key()\n"
        )
        loop_body = (
            "for label, features in feature_sets.items():\n"
            "    tr_points = feature_matrix(train, features)\n"
            "    tr_labels = labels_of(train)\n"
            "    results[label] = (\n"
            "        accuracy(tr_points, tr_labels, feature_matrix(test, features), labels_of(test), 5),\n"
            "        accuracy(tr_points, tr_labels, feature_matrix(mystery, features), mystery_labels, 5),\n"
            "    )\n"
        )
        show_results = (
            "for label, (t, m) in results.items():\n"
            "    print(f'{label:22} test {t:.3f}   mystery {m:.3f}')\n"
        )
    feature_sets_src = (
        "feature_sets = {\n"
        "    'length': ['n_residues'],\n"
        "    'composition': ['p_frac', 'q_frac'],\n"
        "    'motif + composition': ['pq_motif', 'p_frac'],\n"
        "}\n\n"
        "results = {}\n"
    )
    cells.append(solvable(
        version,
        scaffold=key_line + "\n" + feature_sets_src + "...   # fill results[label] = (test accuracy, mystery accuracy) for each set\n\n" + show_results + "check_q5_8(results)",
        solution=key_line + "\n" + feature_sets_src + loop_body + "\n" + show_results + "check_q5_8(results)",
    ))

    cells.append(md(r"""
        Read the two columns against each other.

        On `test`, composition looks best and length looks nearly respectable — somewhere
        around 0.86 to 0.91. If that were your only number you might well decide protein length
        is a reasonable way to detect gluten. On `mystery`, length collapses to 0.778 while
        composition holds 0.833. The test column barely separates the three; the mystery column
        shows that one of them does not generalize at all.

        (That range on the length row is not vagueness. With a single whole-number feature,
        dozens of training proteins sit at *exactly* the same distance from a given test
        protein, and which five you call "nearest" depends on how your sorting function happens
        to break ties. It is a small reminder that an accuracy figure can move for reasons that
        have nothing to do with whether the model is any good.)

        This is the reality check the project is built around. A test set drawn from the same
        grains mostly measures whether your model can recognize *neighbors of things it has
        already seen*. That is an easier question than the one you care about, and it flatters
        every feature set roughly equally.

        ### Question 5.9

        One thing is still wrong, and it is not the features. Look at the ranges: `pq_motif`
        runs from 0 to about 15, while `p_frac` runs from 0.03 to 0.29. In the distance formula
        those get squared and added as if they were the same kind of quantity, so a gap in
        `pq_motif` counts for hundreds of times more than a gap in `p_frac`. The second feature
        is barely being consulted.

        The fix is **standardizing**: for each feature, subtract its mean and divide by its
        standard deviation, so every feature arrives measured in standard deviations and gets
        an equal say.

        The means and SDs must come from **`train` only**, and the same numbers are then
        applied to `test` and `mystery`. Using the mystery set's own mean would be letting the
        model peek at data it is supposed to be judged on.

        Re-score `['pq_motif', 'p_frac']` standardized, on both `test` and `mystery`.
    """))
    cells.append(solvable(
        version,
        scaffold=r"""
            features = ['pq_motif', 'p_frac']
            train_points = feature_matrix(train, features)

            train_means = ...   # one mean per feature, from train
            train_sds   = ...   # one standard deviation per feature, from train

            def standardize(points):
                return ...

            std_test_accuracy = accuracy(
                standardize(train_points), labels_of(train),
                standardize(feature_matrix(test, features)), labels_of(test), 5)
            std_mystery_accuracy = accuracy(
                standardize(train_points), labels_of(train),
                standardize(feature_matrix(mystery, features)), mystery_labels, 5)

            print('standardized   test:', round(std_test_accuracy, 3),
                  '  mystery:', round(std_mystery_accuracy, 3))
            check_q5_9(std_test_accuracy, std_mystery_accuracy)
        """,
        solution=r"""
            features = ['pq_motif', 'p_frac']
            train_points = feature_matrix(train, features)

            train_means = train_points.mean(axis=0)
            train_sds   = train_points.std(axis=0)

            def standardize(points):
                return (points - train_means) / train_sds

            std_test_accuracy = accuracy(
                standardize(train_points), labels_of(train),
                standardize(feature_matrix(test, features)), labels_of(test), 5)
            std_mystery_accuracy = accuracy(
                standardize(train_points), labels_of(train),
                standardize(feature_matrix(mystery, features)), mystery_labels, 5)

            print('standardized   test:', round(std_test_accuracy, 3),
                  '  mystery:', round(std_mystery_accuracy, 3))
            check_q5_9(std_test_accuracy, std_mystery_accuracy)
        """,
    ))

    cells.append(md(r"""
        Mystery accuracy went from 0.833 to 0.889 — one more protein out of eighteen — without
        touching the features, the classifier, or `k`. All that changed was letting both
        features count equally.

        Notice too what happened on `test`: 0.921 to 0.974. Both numbers improved, but the test
        number would have told you this was a modest tweak. The mystery number says it fixed a
        real failure, and in a moment you will see exactly which protein it rescued.

        ### Question 5.10

        In `answer_q5_10`, say which feature set and scaling you would ship if someone had to
        use this tomorrow — and, just as importantly, **which of the two accuracy columns you
        based that on and why**.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q5_10 = 'your answer here'\n\ncheck_written('Q5.10 written', answer_q5_10)",
        solution=(
            "answer_q5_10 = (\n"
            "    'Standardized pq_motif + p_frac, chosen on the mystery-set accuracy of 0.889. I am '\n"
            "    'ignoring the test column on purpose: it sits at 0.92 to 0.99 for every option, "
            "which '\n"
            "    'is near enough saturated that it cannot tell a good feature set from a careless one. '\n"
            "    'The mystery set is the only column that moved when I changed something that mattered.'\n"
            ")\n\ncheck_written('Q5.10 written', answer_q5_10)"
        ),
    ))

    # ---- 5d. Error analysis -------------------------------------------------
    cells.append(md(r"""
        ### 5d. Looking at what it got wrong

        An accuracy is a summary, and summaries hide things. Two misses out of eighteen could
        be two near-misses or two proteins the model has no hope with. The only way to know is
        to look at them.

        ### Question 5.11

        Using the standardized model from Q5.9, classify every mystery protein and collect the
        `seq_id` of each one it gets wrong into a list called `missed_ids`. Print them with
        their true label and their features, so the next question has something to work with.
    """))
    if ds:
        q511_scaffold = (
            "std_train = standardize(feature_matrix(train, features))\n"
            "std_mystery = standardize(feature_matrix(mystery, features))\n"
            "train_labels = labels_of(train)\n\n"
            "missed_ids = []\n"
            "for i in np.arange(mystery.num_rows):\n"
            "    predicted = ...\n"
            "    truth = mystery_labels.item(i)\n"
            "    if ...:\n"
            "        missed_ids.append(mystery.column('seq_id').item(i))\n"
            "        print(f\"{mystery.column('seq_id').item(i)}  true={truth:4} predicted={predicted:4} \"\n"
            "              f\"pq_motif={mystery.column('pq_motif').item(i):5.2f} \"\n"
            "              f\"p_frac={mystery.column('p_frac').item(i):.3f}  \"\n"
            "              f\"{mystery.column('protein_name').item(i)}\")\n\n"
            "check_q5_11(missed_ids)"
        )
        q511_solution = (
            "std_train = standardize(feature_matrix(train, features))\n"
            "std_mystery = standardize(feature_matrix(mystery, features))\n"
            "train_labels = labels_of(train)\n\n"
            "missed_ids = []\n"
            "for i in np.arange(mystery.num_rows):\n"
            "    predicted = classify(std_mystery[i], std_train, train_labels, 5)\n"
            "    truth = mystery_labels.item(i)\n"
            "    if predicted != truth:\n"
            "        missed_ids.append(mystery.column('seq_id').item(i))\n"
            "        print(f\"{mystery.column('seq_id').item(i)}  true={truth:4} predicted={predicted:4} \"\n"
            "              f\"pq_motif={mystery.column('pq_motif').item(i):5.2f} \"\n"
            "              f\"p_frac={mystery.column('p_frac').item(i):.3f}  \"\n"
            "              f\"{mystery.column('protein_name').item(i)}\")\n\n"
            "check_q5_11(missed_ids)"
        )
    else:
        q511_scaffold = (
            "std_train = standardize(feature_matrix(train, features))\n"
            "std_mystery = standardize(feature_matrix(mystery, features))\n"
            "train_labels = labels_of(train)\n\n"
            "missed_ids = []\n"
            "for i in np.arange(len(mystery)):\n"
            "    predicted = ...\n"
            "    truth = mystery_labels[i]\n"
            "    row = mystery.iloc[i]\n"
            "    if ...:\n"
            "        missed_ids.append(row['seq_id'])\n"
            "        print(f\"{row['seq_id']}  true={truth:4} predicted={predicted:4} \"\n"
            "              f\"pq_motif={row['pq_motif']:5.2f} p_frac={row['p_frac']:.3f}  \"\n"
            "              f\"{row['protein_name']}\")\n\n"
            "check_q5_11(missed_ids)"
        )
        q511_solution = (
            "std_train = standardize(feature_matrix(train, features))\n"
            "std_mystery = standardize(feature_matrix(mystery, features))\n"
            "train_labels = labels_of(train)\n\n"
            "missed_ids = []\n"
            "for i in np.arange(len(mystery)):\n"
            "    predicted = classify(std_mystery[i], std_train, train_labels, 5)\n"
            "    truth = mystery_labels[i]\n"
            "    row = mystery.iloc[i]\n"
            "    if predicted != truth:\n"
            "        missed_ids.append(row['seq_id'])\n"
            "        print(f\"{row['seq_id']}  true={truth:4} predicted={predicted:4} \"\n"
            "              f\"pq_motif={row['pq_motif']:5.2f} p_frac={row['p_frac']:.3f}  \"\n"
            "              f\"{row['protein_name']}\")\n\n"
            "check_q5_11(missed_ids)"
        )
    cells.append(solvable(version, scaffold=q511_scaffold, solution=q511_solution))

    cells.append(md(r"""
        **The reveal.** Both misses are gluten proteins called gluten-free, and both are the
        same kind of protein: **M01, a D-hordein from barley**, and **M10, a
        high-molecular-weight glutenin from wheat**. Look at their numbers. M10's `pq_motif` is
        `0.00` — not one `PQ` pair in the entire sequence — and its `p_frac` is 0.076, lower
        than some rice proteins.

        These are real gluten proteins. They are just the wrong *kind* of gluten protein. The
        HMW and D-type subunits are glycine-rich structural proteins that give dough its
        elasticity, and they carry almost none of the tandem `PQ` repeats that Part 4 taught
        your feature to look for. A model built on `PQ` repeats is close to blind to them, and
        no amount of tuning `k` will fix that — the information simply is not in the feature.

        And one protein you did **not** miss: **M18, an oat avenin**. The unstandardized model
        from Q5.8 called it gluten, because its `pq_motif` of 2.67 is high for a safe grain.
        Standardizing let `p_frac` back into the decision, and at 0.084 its proline content is
        clearly in safe-grain territory. That is the protein the rescaling rescued — and it is
        the same oat borderline you met at the end of Part 4.

        ### Question 5.12

        Pick one of the two misses. In `answer_q5_12`, explain what it is about that protein's
        sequence that caused the model to get it wrong — not "the model is bad", but what the
        features did and did not see.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q5_12 = 'your answer here'\n\ncheck_written('Q5.12 written', answer_q5_12)",
        solution=(
            "answer_q5_12 = (\n"
            "    'M10, the high-molecular-weight glutenin, has a pq_motif of 0.00 and a p_frac of '\n"
            "    '0.076. It is genuinely gluten, but HMW subunits are glycine-rich elastic proteins '\n"
            "    'rather than the proline- and glutamine-rich repeat proteins the immune reaction is '\n"
            "    'about, so neither of my two features registers anything. Its nearest neighbours in '\n"
            "    'feature space are rice and maize proteins, and it gets their label. The feature is '\n"
            "    'not wrong about PQ repeats; this protein just does not have any.'\n"
            ")\n\ncheck_written('Q5.12 written', answer_q5_12)"
        ),
    ))

    # ---- 5e. Open-ended close ----------------------------------------------
    cells.append(md(r"""
        ### 5e. What would you do next?

        ### Question 5.13

        The last question has no checkable answer. In `answer_q5_13`, about 150 words:

        1. **Propose one more feature** that might raise mystery-set accuracy. Be concrete
           enough that someone could code it — a rate, a count, a fraction of something
           specific — not "use machine learning".
        2. **Name which proteins it should help and why.** Tie it to something real about the
           sequences, the way `pq_motif` ties to tandem repeats.
        3. **Say how you would check it genuinely helps** rather than merely sounding
           plausible. This is the hard part, and Q5.9 is the warning: the test column moved
           for a change that barely mattered.
    """))
    cells.append(solvable(
        version,
        scaffold="answer_q5_13 = 'your answer here'\n\ncheck_written('Q5.13 written', answer_q5_13)",
        solution=(
            "answer_q5_13 = (\n"
            "    'I would add the rate of the tripeptide QQQ per 100 residues. The two proteins the '\n"
            "    'model misses, M01 and M10, are HMW and D-type subunits that carry almost no tandem '\n"
            "    'PQ repeats, but they are still glutamine-rich in long runs, so a glutamine-run '\n"
            "    'feature could catch what the PQ feature cannot while staying specific to gluten - '\n"
            "    'rice and maize storage proteins are not built from glutamine runs either. '\n"
            "    'To check it, I would not just add it and rerun the mystery set, because with 18 '\n"
            "    'proteins one lucky protein is a 5.6 point swing and I would be choosing the feature '\n"
            "    'on the same number I then quote. I would instead cross-validate on train alone: '\n"
            "    'split it into folds, compare mystery-free accuracy with and without the feature, '\n"
            "    'and only look at the mystery set once, at the end, to report the result.'\n"
            ")\n\ncheck_written('Q5.13 written', answer_q5_13)"
        ),
    ))

    # ---- 5f. The library version -------------------------------------------
    other = "pandas and scikit-learn" if ds else "scikit-learn"
    cells.append(md(f"""
        ### 5f. The same thing, the way you would actually do it

        Optional, and nothing below is checked.

        You just built k-NN from its definition, which is the only way to really know what it
        does. In practice nobody writes that loop — they call a library. The cell below does
        the whole of 5b through 5c in about six lines with **{other}**, on the same split, and
        should land on the same numbers you got by hand.

        Two things worth noticing. `StandardScaler` is Q5.9: fit on train, applied to
        everything else, for exactly the reason you worked out there. And the library makes it
        just as easy to compute a saturated test accuracy as a meaningful mystery one — it has
        no opinion about which number deserves your trust. That judgment stays yours, and it is
        the part of this project worth keeping.
    """))
    if ds:
        sk_src = (
            "from sklearn.neighbors import KNeighborsClassifier\n"
            "from sklearn.preprocessing import StandardScaler\n\n"
            "features = ['pq_motif', 'p_frac']\n"
            "scaler = StandardScaler().fit(feature_matrix(train, features))\n\n"
            "model = KNeighborsClassifier(n_neighbors=5)\n"
            "model.fit(scaler.transform(feature_matrix(train, features)), labels_of(train))\n\n"
            "print('sklearn test   :', round(model.score(scaler.transform(feature_matrix(test, features)), labels_of(test)), 3))\n"
            "print('sklearn mystery:', round(model.score(scaler.transform(feature_matrix(mystery, features)), mystery_labels), 3))\n"
            "print('yours          :', round(std_test_accuracy, 3), '/', round(std_mystery_accuracy, 3))"
        )
    else:
        sk_src = (
            "from sklearn.neighbors import KNeighborsClassifier\n"
            "from sklearn.preprocessing import StandardScaler\n\n"
            "features = ['pq_motif', 'p_frac']\n"
            "scaler = StandardScaler().fit(train[features])\n\n"
            "model = KNeighborsClassifier(n_neighbors=5)\n"
            "model.fit(scaler.transform(train[features]), train['gluten'])\n\n"
            "print('sklearn test   :', round(model.score(scaler.transform(test[features]), test['gluten']), 3))\n"
            "print('sklearn mystery:', round(model.score(scaler.transform(mystery[features]), mystery_labels), 3))\n"
            "print('yours          :', round(std_test_accuracy, 3), '/', round(std_mystery_accuracy, 3))"
        )
    cells.append(code(sk_src))

    cells.append(md(r"""
        ---
        **Project done.**

        You started with strings of letters and ended with a classifier you can defend, which
        is a different thing from a classifier that scores well. Along the way the honest
        answer kept being less tidy than the number suggested: a gap that was real but not
        useful, a feature that looked fine until you asked it about maize, a 98.7% that meant
        much less than it sounded like, and two proteins that are gluten and simply do not look
        it.

        The part worth carrying out of here is not k-NN. It is the habit of asking what a
        number was measured on before deciding what it means.
    """))
    return cells


# --------------------------------------------------------------------------- #
#  assembly
# --------------------------------------------------------------------------- #

def mystery_key_source() -> str:
    """Embed the mystery-set labels into the generated checks module.

    Part 5 needs the true labels to score predictions against, but the key CSV is
    instructor-only and `package.py` keeps it out of the student zip. Reading the CSV
    from the notebook therefore fails for every student. The labels are baked in here
    instead, because the checks module *is* shipped - and it already quotes expected
    answers in its hints, so this gives nothing away that was being withheld.

    Order is positional: row i of grains_mystery.csv gets label i. Asserted below
    against the seq_id columns, because a silent misalignment here would show up only
    as a slightly wrong accuracy - a plausible-looking wrong number.
    """
    import csv

    with open(HERE / "data" / "grains_mystery_key.csv", newline="") as f:
        key_rows = list(csv.DictReader(f))
    with open(HERE / "data" / "grains_mystery.csv", newline="") as f:
        mystery_rows = list(csv.DictReader(f))

    key_ids = [r["seq_id"] for r in key_rows]
    mystery_ids = [r["seq_id"] for r in mystery_rows]
    if key_ids != mystery_ids:
        raise SystemExit(
            "grains_mystery_key.csv and grains_mystery.csv are not in the same seq_id "
            f"order:\n  key:     {key_ids}\n  mystery: {mystery_ids}"
        )

    labels = [r["gluten"] for r in key_rows]
    if not set(labels) <= {"yes", "no"}:
        raise SystemExit(f"unexpected gluten labels in the key: {sorted(set(labels))}")

    rendered = ", ".join("'" + label + "'" for label in labels)
    return (
        "\n\ndef mystery_answer_key():\n"
        '    """The true labels for data/grains_mystery.csv, in file order.\n'
        "\n"
        "    Part 5 scores predictions against these. Baked in rather than read from a\n"
        "    CSV so the student package does not need the instructor-only key file.\n"
        '    """\n'
        "    return np.array([" + rendered + "])\n"
    )


def checks_source(track: str) -> str:
    """The full text of the generated checks_*.py module for one track."""
    header = CHECKS_FILE_HEADER.format(
        track_name="datascience" if track == "ds" else "pandas",
        extra_imports="from datascience import Table, are\n" if track == "ds" else "",
    )
    body = CHECKS_BASE + "\n" + (CHECKS_DS_EXTRA if track == "ds" else CHECKS_PD_EXTRA)
    return header + body + mystery_key_source()


def build(track: str, version: str) -> dict:
    cells = [
        md(TITLE),
        md(OVERVIEW),
        md(WHY),
        md(BIOLOGY_MINIMUM),
        *([] if track == "ds" else [md(TRACK_NOTE_PD)]),
        md(CHECKS_MD),
        code(SETUP_DS if track == "ds" else SETUP_PD),
        code(f"from {CHECKS_MODULE[track]} import *"),
        *part0(track, version),
        *part1(track, version),
        *part2(track, version),
        *part3(track, version),
        *part4(track, version),
        *part5(track, version),
    ]
    return {"cells": cells, "metadata": NB_METADATA, "nbformat": 4, "nbformat_minor": 4}


def main() -> None:
    targets = {
        ("ds", "project"): "project_datascience.ipynb",
        ("pd", "project"): "project_pandas.ipynb",
        ("ds", "solutions"): "solutions_datascience.ipynb",
        ("pd", "solutions"): "solutions_pandas.ipynb",
    }
    for track, module in CHECKS_MODULE.items():
        text = checks_source(track)
        (HERE / f"{module}.py").write_text(text)
        print(f"wrote {module}.py  ({len(text.splitlines())} lines)")

    for (track, version), fname in targets.items():
        nb = build(track, version)
        (HERE / fname).write_text(json.dumps(nb, indent=1))
        print(f"wrote {fname}  ({len(nb['cells'])} cells)")


if __name__ == "__main__":
    main()
