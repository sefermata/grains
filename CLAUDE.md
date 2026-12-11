# CLAUDE.md

Orientation for a session picking this repo up. Three projects live here, all drawing on the
same grain/gluten data: the research project (1) is the substantive one, and (2) and (3) are
coursework built on top of its data.

## 1. Research project (repo root) — grain peptides × HLA-DQ2.5

**Question:** do grain-derived peptides that bind HLA-DQ2.5 explain which cereals are toxic in
celiac disease? Model known gluten epitopes + matched control peptides from safe grains in the
DQ2.5 groove, score binding, test whether it separates toxic (wheat/barley/rye) from safe.
This is the user's comp-bio PhD-application portfolio piece. **Not applying in the Nov 2026
cycle — decided 2026-11-02**; the piece is being finished and parked complete by **2026-12-31**,
then re-aimed at a later cycle from a finished state.

**Framing that keeps getting muddled — hold it:**
- No "gluten receptor". Target = the **HLA-DQ2.5 peptide-binding groove** (MHC class II).
- Model short **peptides** (~9–17 aa), not whole proteins.
- Genome models (Evo2 etc.) are the wrong tool — this is peptide–MHC immunology. Use
  AlphaFold Server / PANDORA for structure, PRODIGY for scoring, IEDB API for a sequence
  baseline. All CPU-only friendly.

**Layout**
```
data/reference/    curated, version-controlled inputs
  grains.csv          16 grains: species, NCBI taxon id, storage-protein family, toxic/safe
  peptides.csv        17 gluten T-cell epitopes; `verified` column tracks checking status
  peptides_NOTES.md   verification checklist against Sollid et al. 2012 / 2020 + IEDB
  pdb_structures.md   candidate HLA-DQ2.5 crystal structures (e.g. 4OZF) to validate against
data/raw/          downloaded proteomes (git-ignored; regenerate with proteomes.py)
data/processed/    proteome_index.csv, proteome_summary.csv
src/grains/        config.py, proteomes.py, fetch_hla.py, render_structure.py,
                   superpose.py (RMSD), modeling.py (AlphaFold/PANDORA routes)
tests/             pytest smoke tests for the reference data + structure handling
docs/background.md    the biology, the question, what each pipeline stage is for — written to
                      be read cold; becomes the report's introduction
docs/pandora_setup.md what was broken in csb-pandora 0.9 and how it's patched — read before
                      touching the PANDORA route
docs/checkpoints.md   the 5-checkpoint plan, dated 2026-09-08 → 2026-12-31 (re-dated 11-02)
```

**PANDORA needs a compatibility layer** (`src/grains/pandora_compat.py`, imported *before*
PANDORA; `src/grains/pandora_db.py` for the template database). `csb-pandora` 0.9 is the only
PyPI release and is broken two ways: three Biopython APIs removed since 1.80, and IMGT now
being https-only while PANDORA requests http. Both patched at import time — nothing in
`site-packages` is edited, so a reinstall can't silently undo it. Requires
`muscle=3.8.1551` **specifically** (v5 renamed `-in`/`-out` and would write no alignment while
exiting 0). Full account in `docs/pandora_setup.md`; 25 tests in `tests/test_pandora.py`.

**Explaining this project to the user:** they are learning the immunology alongside the code and
have asked twice for a simpler, deeper explanation — pitch at the level of `docs/background.md`,
which was written for exactly that and is the shared reference. Define terms on first use, build
from the biology up rather than from the tooling down, and don't assume MHC/peptide vocabulary.

**Run**
```bash
pip install -r requirements.txt          # adds biopython to the Anaconda base env
python -m grains.proteomes               # fetch seed-storage proteins from UniProt
python -m pytest -q                      # 80 tests, currently green
```
Python is Anaconda at `/opt/anaconda3/bin/python3` (3.13). `PYTHONPATH=src` for the module,
or rely on `pyproject.toml`'s `pythonpath`.

**State (2026-11-02):** **Checkpoints 1 and 2 done, and Checkpoint 3's gate passed.** What
remains is the back half of CP3 — `build_controls.py`, modeling the ~40–50 complexes, `scoring.py`,
`scores.csv` — then CP4 and CP5, none of them started. The project has not moved since 10-06;
attention went to the teaching and database projects.

**Timeline re-dated 2026-11-02 — not applying this cycle.** Target is now a complete, parked
piece by **2026-12-31**: CP3 → **12-07**, CP4 → **12-17**, CP5 (complete draft) → **12-30**, and
the finishing-touches window becomes **undated** (2027, before any application) rather than
revision scheduled across Christmas for an application that isn't happening.

**The constraint that actually shapes it is CSCI 52, not this project.** Hard graded deadlines,
no late submission — November *and the first third of December* belong to project (3). The
final deadlines were **extended on 2026-11-30**: demo **12-09 7:00 pm**, report and solution
**12-11**. So the December window for this project is **~3 weeks, not 4.5** — 12-12 to 12-31 —
and the 12-31 target now has no slack at all. The one research task worth taking out of that
CSCI 52 stretch is `build_controls.py`, because it unblocks the panel modeling run, which is
one to four hours of *unattended* compute the machine can do while attention is elsewhere.
Treat **12-12** as this project's real restart date.

**Risk being managed by the 12-31 target:** not a missed application — drift. A complete draft
can be re-aimed at any cycle; a project stalled mid-Checkpoint-3 goes stale and costs re-learning.

*Checkpoint 1.* Reference data built; proteome fetcher run (1,595 proteins; coverage gap for
teff/pearl-millet/amaranth is real, note it, don't hide it). All 17 peptide rows are now
verified, IEDB-identified (`iedb_id`, 12/15 cored rows) and mapped to a UniProt
accession+range — and **gene-faithful**: 13 deamidated rows each need ≥1 Q→E against the gene,
4 native rows match literally. Four classes of silent error were found and fixed along the
way: five wrong PMIDs across two audits (incl. `22371225`, cited by *every* epitope row);
**E09** carrying a native `extended_sequence` under a `deamidated` label; and **five rows with
fabricated flanks** whose cores were fine but whose surrounding residues matched no gene.
Only open item: the E10 `γ1a`/`g1` naming question, which needs the paywalled Sollid 2020.

*Checkpoint 2 — the pipeline reproduces a known complex.* Validation structure is **`1S9V`**,
not 4OZF (all of 4OZF–4OZI are TCR-bound); its peptide is panel epitope E01 exactly. The
AlphaFold Server model hits **core RMSD 0.59–0.73 Å**, better than two independent crystals of
the same complex agree with each other (0.91–1.16 Å), against a 0.24 Å within-crystal floor.
Checked for circularity rather than assumed: 1S9V wasn't a template, 4OZI was, and the model
is equidistant from both rather than hugging its template. Figure in
`results/figures/af_vs_1S9V_overlay.png`. **MODELLER + PANDORA are installed and licensed.**

*Checkpoint 3 — gate PASSED 2026-10-06; the panel is cleared to run.* PANDORA on E01 under four
template-withholding conditions (`grains.validate_pandora`, `data/processed/pandora_gate.json`).
**1S9V is itself one of PANDORA's 136 templates**, so a single run would have been circular —
with nothing withheld it scores 0.16–0.23 Å, *below* the 0.24 Å within-crystal floor, which is
the signature of copying rather than predicting. Gate metric is the honest condition (every
E01-core-bearing template withheld): **0.69 Å**, inside the 1.16 Å cross-deposition ceiling.
Time and disk are both non-issues: 136 templates in 3.8 min / 0.24 GB, ~75 s–5 min per peptide.

**Protocol consequence — model the panel with `load_database(binary_only=True)`.** Template
*conformational state* turned out to matter more than sequence similarity: a 7/11-similar binary
template beat a 10/11-similar ternary one (0.68 vs 0.90 Å), because a homology model inherits
its template's peptide conformation and so reproduced the TCR-bound 4OZI *including* 4OZI's own
offset from binary 1S9V. Isolated with similarity held constant: 6MFG, binary, 10/11 → 0.56 Å,
a **0.35 Å** gain. PANDORA ranks templates by peptide alignment alone, blind to TCR presence,
and **8 of the 12 DQ2.5 templates are ternary**. n=1 (one peptide), so re-check a panel peptide
that models oddly. Also record the chosen template + shared-run length per complex — if toxic
peptides systematically get better templates, the comparison measures template availability
rather than binding.

*Standing constraint:* Checkpoint 3 locks **PANDORA as the only route** for complexes that get
PRODIGY-scored (AlphaFold Server ToS bars its output from binding predictors);
`modeling.assert_scorable()` enforces it in code.

**The recurring failure mode in this project is the silently plausible wrong number** — a
result that arrives looking computed rather than erroneous. Paid for so far: a disordered
7-residue loop gap in 1S9V chain B that a naive CA walk splices across; **4OZI's peptide chains
being the reverse of their chain lettering** (J binds A/B — pairing by letter gives a 62 Å
peptide RMSD); wrong PMIDs that still resolve to real papers; a readiness check that passed on
an unvalidated MODELLER license. The habit that catches these: assert the assumption in code
and keep the bad case as a regression test. 80 tests, green.

Two carry-forwards into Checkpoint 3/4 statistics: **E03 and E06 overlap by 7 of 9 residues**
(wheat ω-gliadin vs rye secalin — the same motif, which is itself part of why rye is toxic) so
they are not independent observations; and panel peptide lengths run 12–18 aa, so length is a
confound for any raw interface score.

**`git` is initialized**
(2026-09-14, initial commit `d3e9ba8`) — this Mac has no Xcode Command Line Tools and is
low on disk space, so git commands use GitHub Desktop's bundled binary instead:
`/Applications/GitHub Desktop.app/Contents/Resources/app/git/bin/git`. Alias or invoke by
full path; the system `git` at `/usr/bin/git` still just triggers the CLT install prompt.
That bundled git is a relocated build: invoked directly it resolves its own support dirs to
`//libexec/git-core` and `//share/git-core/templates`, so it can't find its helper
subcommands, falls back to `PATH`, hits the `/usr/bin/git` stub, and pops the CLT installer
mid-commit (the commit still succeeds). `GIT_EXEC_PATH` and `GIT_TEMPLATE_DIR` are now set
to the bundle's real `libexec/git-core` and `share/git-core/templates` in
`~/.claude/settings.json` `env`, which silences it. Outside Claude Code — a bare terminal,
a script — set them there too, or the prompt comes back.

## 2. Teaching project — `teaching/data8-project/`

A five-part intro-data-science project for the user's Sierra College Tutor Center role:
*can you spot a gluten grain by counting amino acids?* Scoped-down slice of project 1.

- `INSTRUCTOR.md` — full spec: 5 parts, per-question answers, review guidance, common mistakes.
- `TUTOR_PROJECT.md` — rubric-facing rationale (audience, purpose, CRLA alignment, APA sources).
- `datascience_vs_pandas.md` — side-by-side reference for the two notebook tracks.
- `build_dataset.py` → `data/grains.csv` (251 proteins) + `data/grains_mystery*.csv` (18).
- `build_notebooks.py` → the 4 `.ipynb` (datascience/pandas × project/solutions).

**Conventions:** prediction-focused (Part 5). Two parallel tracks (`datascience` +
`pandas`) generated from one source file. Judged on the held-out **mystery set**, not a
random split (random split is near-saturated). A `check_*` helper after every question,
including written ones.

**State (2026-10-28):** spec + dataset + rationale done. **All five parts (0–5) built in both tracks**; solutions execute clean, 39 checks pass.
Parts 0–3 reviewed and revised; Parts 4–5 await the user's read-through.
(Bootstrap part cut; parts run 0–5. The module is unscored.) Regenerate *and verify* with
`./rebuild.sh`, which runs `build_notebooks.py` and then executes both solutions notebooks —
Part 3's simulation makes the `datascience` run take ~11 s, which is expected.

## 3. Database project — `csci52-project/`

CSCI 52 (PostgreSQL class) final project, **solo**. Migrates the research project's curated
CSVs into a normalized PostgreSQL schema — *ImmunoLabs: Epitope Provenance Database*.

The framing: the research data is provenance-critical and lives in flat files, so the four
classes of silent error already found by hand audit (wrong PMIDs, E09's form/sequence
contradiction, the fabricated flanks, 4OZI's reversed chain lettering) become database
constraints that reject the bad row at insert time. **This reuses the research project's data
read-only — it is not a new source of truth for it.** `data/reference/*.csv` stays canonical.

- **`PROPOSAL.docx` — the submitted proposal, and the authoritative copy** (deliverable 1,
  due 11/02/2026). The user writes and edits this **directly in Word**. It is a source file,
  not a build artifact: nothing regenerates it, nothing may overwrite it, and it is tracked
  in git for that reason. Reading it means unzipping it — it is a zip of XML.
- `PROPOSAL.md` — the earlier markdown draft the first `.docx` was built from. **Stale by
  design.** Kept for reference; don't edit it expecting the submission to change, and don't
  rebuild the `.docx` from it.
- `SCOPE_NOTES.md` — working notes; the long first draft. Holds the advanced-features list
  (for the 12/11 solution) and the normalization write-up (for the design doc) that
  were cut from the proposal for length. Not authoritative either.
- `rebuild.sh` — builds Word files from markdown for *later* deliverables (`REPORT.md`,
  not yet written). **`PROPOSAL.md` is deliberately not in its source list**; adding it
  would overwrite the hand-edited `PROPOSAL.docx`. This already happened once while the
  file was open in Word.
- `reference.docx` — pandoc style template: 12pt, double-spaced, 1" margins, which the
  **final report** explicitly requires. Applied to `REPORT.md` only — double-spacing the
  proposal would have run it from ~3 pages to ~5 against a 2-page brief.

**Assignment contradicts itself on report length:** the Overview says "at least 5 pages,
double-spaced", the Final Report section says "maximum 5-page". Ask the instructor before
12/11 — the demo on 12/09 is a natural chance to ask in person.

**Schema: 16 tables, 120 columns, 97 constraints (25 FKs), 7 domains, 5 enums, 30 indexes.**
(Counted from the DDL 2026-12-11. The old 116/72/24/27 predated the two schema fixes the
data exposed and had been repeated into README.txt; 97 is PK + UNIQUE + FK + CHECK, with the
66 NOT NULLs and 7 domain CHECKs counted separately.)
Rubric minimums are 8 tables / 40 attributes / every entity linked to ≥2 others — all cleared,
and the link count is checked mechanically, not by eye. `sql/01_schema.sql`.

The proposal said 14 entities; it is 16, because two of the proposed tables failed the
connected-to-two-others rule and the fixes were substantive:
- `modeling_method` became **`software_tool`**, covering scorers as well as modelers, so
  `binding_score.tool_id` names the scorer by FK — which is what makes the AlphaFold-ToS
  trigger enforceable at all.
- **`tool_template`** (M:N, tool ↔ structure) is new: it records which structures sit in a
  tool's template library, making the CP3 circularity finding queryable (1S9V is itself one of
  PANDORA's 136 templates).
- **`verification_audit`** gained `evidence_pmid` → `publication`, so a verification change
  records the paper it rested on.

`structure_chain` is its own entity *because of* the 4OZI bug — chain role is data, never
inferred from the chain letter.

**The four documented failure classes are now constraints**, which is the design's actual
argument: `publication` as its own table + FK (wrong PMIDs); `CHECK (form <> 'deamidated' OR
position('E' IN extended_sequence) > 0)` (E09); `CHECK (position(core_9mer IN
extended_sequence) > 0)` plus range-equals-length (fabricated flanks); stored
`structure_chain.role` + an `rmsd_angstrom` domain capped at 500 Å (4OZI's 62 Å).

Two project rules worth carrying into the schema: the AlphaFold-ToS constraint that
`modeling.assert_scorable()` enforces in code becomes a **trigger** on `binding_score`, and
`verified` status changes get an **audit table**.

**Remaining deliverables.** Database Design (ERD + data dictionary + 3NF + DDL) was extended
**11/16 → 11/22**. The three final ones were then **extended again on 2026-11-30**:

| Deliverable | Was | Now |
| --- | --- | --- |
| Demo | 11/30 | **Wednesday 12/09, 7:00 pm** |
| Final Report | 11/30 | **Friday 12/11** |
| Final Solution | 11/30 | **Friday 12/11** |

No late submissions — a minute past the cutoff is zero. The demo is a fixed wall-clock
appointment, not a midnight deadline, so **12-09 is the real date to build toward**: the
solution has to be demonstrable two days before it is due.

**PostgreSQL runs on a school server**, not this Mac — there is no `psql`, server, Docker or
pgAdmin locally. **01 through 04 have now been run on the server** (2026-12-11), so the
long-standing "never executed" caveat is retired. Locally, `01_schema.sql` passes only
an offline structural check (balanced parens/quotes, terminated statements, every FK naming a
real table, connectivity counts); that is not the same as running. Run it on the server first
and see what it rejects.

**Server probed 2026-11-29 (`sql/00_probe.sql`), and the answers are in.** The server is
**PostgreSQL 16.15** (Ubuntu, aarch64) — well past the PG 12 the schema targets. Account
`youruser`, own database `youruser`, default schema `public`. Not superuser;
`rolcreatedb = f`. `CREATE SCHEMA` and creating objects in `public` are both allowed.
Verified working: `CREATE SCHEMA`, `CREATE DOMAIN`, `CREATE TYPE ... AS ENUM`,
`GENERATED ALWAYS AS IDENTITY`, PL/pgSQL, `CREATE TRIGGER ... EXECUTE FUNCTION`.

**The one refusal: `CREATE ROLE` — `rolcreaterole = f`.** "Only roles with the CREATEROLE
attribute may create roles."

**This is not a graded problem, and an earlier version of this file said it was.** Checked
against the assignment PDF 2026-11-29: the word "role" appears nowhere in it. The rubric
asks for *"SQL scripts (DDL, DML, DCL)"* (25 pts) and *"Security and administration (based
on Ch. 6)"* (**5 pts** of the 100-point solution — about 0.45% of the course grade). DCL
is `GRANT`/`REVOKE`, which this account can do. `CREATE ROLE` is server administration,
not DCL. **The three-roles plan came from our own proposal, not the assignment**, and was
then repeated here as if it were a requirement — same failure mode as the "8 structures"
and "180 measurements" numbers.

So `04_security.sql` demonstrates DCL against `PUBLIC` and the existing login role:
`GRANT`/`REVOKE` (including column-level), `ALTER DEFAULT PRIVILEGES`, views as the read
surface with base tables revoked, and `SECURITY DEFINER` functions for privilege
separation — a verification change goes through a function that also writes the audit row,
rather than through `UPDATE` rights on `epitope`. The `CREATE ROLE` statements are still
written, wrapped in a `DO` block that traps `insufficient_privilege` and reports, so the
file shows the syntax without aborting on a server that forbids it.

**psql runs ON the school server, not on this Mac (no local psql).** So `\i`, `\copy` and
`COPY FROM` all read the *server's* filesystem — a local path fails with "No such file or
directory". `scp` the `sql/` directory over first, or paste file contents in. This is the
same client/server split that made `COPY FROM` unusable and forced inline `INSERT`s.

**State (2026-12-11, submission day):** proposal, design doc and demo all delivered. The
solution is built and running on the server: `run.sh` plus `sql/01`–`05`, README.txt, data
dictionary, normalization write-up and ERD. 1,915 rows load.

Today: **report and solution due 12-11, 11:55 pm.** `REPORT.md` → `REPORT.docx` is a complete
draft awaiting the user's edit and four screenshots; it runs ~1,570 words, which is long
against the 5-page limit, and the assignment's at-least-5 / at-most-5 contradiction is still
unresolved. The user zips and submits.

Two fixes made today, both worth remembering. `v_grain_coverage` never selected
`grain.confidence`, so `run.sh` option 8 failed with "column confidence does not exist" — the
first thing to ask the view for that column. Fixed in the view, not the query, because
`04_security.sql` makes views the read surface. And `05_queries.sql` now steps by section:
`\set ECHO queries` prints the SQL, seven `\prompt` pauses stop at each section end, and the
explanations that had been invisible `--` comments are re-emitted as `\echo` after each
query. `yes '' | psql -f` runs it straight through.

## Priority

**No fixed order between the three (set 2026-11-02)** — ask or pick per session. Note the hard
external dates though: CSCI 52 (3) has graded deadlines with no late submission — design was
due 11-22, and the demo (**12-09, 7:00 pm**), report and solution (**12-11**) were extended
from 11-30 on 2026-11-30 — the teaching project (2) has a real Tutor Center audience and is
mid-flight with Parts 4–5 awaiting the user's read-through, and the research project (1) is
self-imposed and restarts **12-12**.

## Conventions (all three projects)

- **American spelling everywhere** — code, comments, docstrings, prose.
- Teaching code: explicit step-by-step, not clever one-liners.
- The user reviews closely and iterates; build in visible stages, explain terms on first use.
- Attribution for commits/PRs is set in the session; end commit messages with the
  `Co-Authored-By` / `Claude-Session` trailer already configured.

## Published

Visual overview of both projects (private artifact, user shares manually):
https://claude.ai/code/artifact/0af628d9-1263-452f-9698-e21c061b44b8
