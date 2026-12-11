# Source data map — what goes into the database, and what doesn't

Which files from the research project become rows in the EPD, which table each
one feeds, and what is deliberately left out. Read this before drawing the ERD;
every table below is a box you will need to draw.

**The research project's files stay canonical.** The database reads them and
never writes back. `data/reference/*.csv` remains the source of truth for the
science; the database is a second representation of it, not a replacement.

---

## Two design decisions that make this portable

You want to run this locally later, not just on the school server. Two choices
follow from that, and one of them I had nearly got wrong.

**1. `INSERT` statements, not `COPY FROM`.**
PostgreSQL's fast bulk loader, `COPY table FROM '/path/to/file.csv'`, reads the
file **on the server**, not on your laptop. Your CSVs are not on the school
server, so that form would fail there — and pointing it at a local path would
only ever work on this one Mac. So `02_data.sql` will contain the data inline as
`INSERT` statements. One self-contained file, no external paths, identical
behavior on the school server today and on a local PostgreSQL later.

The cost is file size: 1,595 proteins as inline inserts is roughly 250 KB of SQL.
That is nothing for a database, and worth it for a file that runs anywhere.

**2. The SQL is generated, not hand-written.**
`make_data_sql.py` reads the CSVs and writes `02_data.sql`. When the research
data changes — and it will, since Checkpoint 3 and 4 are still to come — you
regenerate rather than hand-edit. This is the same pattern as
`make_data_dictionary.py`, and the reason both exist: a hand-maintained copy of
data that lives somewhere else drifts, silently, and then disagrees.

Nothing in the schema is specific to either server. The one thing that differs
between them is `CREATE ROLE`, because roles belong to the whole PostgreSQL
installation rather than to one database — so `04_security.sql` is written to be
re-runnable and to skip roles that already exist.

---

## Files that become rows

| Source file | Rows | Feeds table(s) | Notes |
| --- | --- | --- | --- |
| `data/reference/grains.csv` | 16 | `protein_family` (13), `grain` (16) | One file, two tables: the storage-protein family is split out because family name and prolamin status depend on the family, not the grain. This split *is* the second-normal-form step in the normalization write-up. |
| `data/reference/peptides.csv` | 17 | `epitope` (17), `epitope_restriction` (17), `epitope_publication` (24) | Also three tables from one file. `restriction` becomes the M:N link to `hla_allele`; `source_pmid` holds semicolon-separated PMIDs, which is the **first-normal-form violation** the write-up uses as its example. |
| `data/processed/proteome_index.csv` | 1,595 | `protein` | The bulk of the data. Accessions verified unique and all matching the UniProt format. |
| `data/processed/targets.csv` | 7 | `structure`, some `structure_chain` | Candidate crystal structures: PDB id, allele, resolution, whether a T-cell receptor is bound. |
| `data/processed/peptide_iedb_map.csv` | 17 | `epitope.iedb_id` | Cross-reference to the public immunology database. Merged into `epitope`, not its own table — it is one attribute per epitope. |
| `data/processed/peptide_uniprot_map.csv` | 17 | `epitope.range_start/range_end` | Where each peptide sits in its gene. Also merged. |
| `data/processed/rmsd_pandora.csv` | 160 | `model_run`, `rmsd_measurement` | The PANDORA gate results. |
| `data/processed/rmsd_validation.csv` | 20 | `model_run`, `rmsd_measurement` | The AlphaFold validation comparisons. |
| `data/processed/rmsd_baseline.csv` | 4 | `rmsd_measurement` | Crystal-versus-crystal agreement — the 0.24 Å floor and 1.16 Å ceiling every model is judged against. |
| `data/processed/pandora_gate.json` | 4 conditions | `model_run` | The four template-withholding conditions, each with its chosen template, shared-run length and RMSD range. This is what makes the circularity finding queryable. |
| `data/processed/pandora_db_build.json` | 1 | `software_tool`, `tool_template` | Records 136 templates parsed, 3.8 min, 0.24 GB. |
| *hand-entered* | 2 | `hla_allele` | DQ2.5 (DQA1\*05:01 + DQB1\*02:01) and DQ8. Only two rows, not in any CSV. |
| *hand-entered* | 5 | `software_tool` | AlphaFold Server, PANDORA, MODELLER, PRODIGY, NetMHCIIpan — with the `output_is_scorable` flag that the licensing trigger reads. |
| *fetched from PubMed* | ~8 | `publication` | Titles, authors, journals and years for the 8 cited PMIDs, pulled from the NCBI API. **Not typed by hand and not invented** — fake citations in an academic submission are not acceptable, and inventing them is exactly the silently-plausible-wrong-number failure this project is about. |

### Correction — and a correction to the correction

An earlier version of this section said "the proposal said 8 candidate crystal
structures and 180 structural accuracy measurements". **It did not.** The
submitted `PROPOSAL.docx` gives no counts at all; it names the kinds of data
("grain species, seed storage proteins, T-cell epitopes, crystal structures,
and accuracy measurements") and stops. The numbers came from `SCOPE_NOTES.md`,
the long unsubmitted draft, and were then attributed to the submission.

The counts, from the files: **7 structures** (`1S9V`, `2NNA`, `4OZF`, `4OZG`,
`4OZH`, `4OZI`, `4GG6`) and **184 measurements** (160 PANDORA + 20 validation +
4 crystal-versus-crystal baseline). Use those in the report. Nothing needs to
be reconciled against the submission, because the submission never claimed
otherwise.

**Running total: roughly 1,900 rows across 14 tables.** `binding_score` and
`verification_audit` start empty — the first because PRODIGY scoring is
Checkpoint 4 work that has not happened, the second because it is written by
trigger, so it fills as the database is used. Both are demonstrated with inserts
rather than loaded.

---

## Files deliberately left out

Listing these matters: "we didn't load it" should be a decision on record, not an
oversight.

| File | Why not |
| --- | --- |
| `data/processed/proteome_summary.csv` | Every column is derivable from `protein` and `grain` by a `GROUP BY`. Storing a count that can be computed is the classic denormalization, and recomputing it is a one-line **view** instead — which earns marks rather than losing them. |
| `data/processed/peptide_extended_PROPOSED.csv` | A superseded working file from the flank audit. Its proposals were already accepted into `peptides.csv`, so loading it would store the same peptides twice with conflicting sequences. |
| `data/processed/hla_dq25.fasta` | Two receptor chain sequences. Could go in `structure_chain.sequence`, and may later; not needed for any required query. |
| `data/processed/alphafold_validation_job.json` | The job submission file. Its useful content is already in `rmsd_validation.csv`. |
| `data/reference/peptides_NOTES.md`, `pdb_structures.md` | Prose documentation, not tabular data. A few facts are lifted into `notes` columns by hand. |
| `data/raw/*.fasta` | Full protein sequences, git-ignored and regenerable. `protein.seq_length` records the length, which is all any query needs. Loading megabytes of sequence would bloat the database for no marks. |

---

## For the hand-drawn ERD

**17 boxes, 27 lines, 4 bridges.** Draw the spine first, straight across the
middle, because it is the sentence the whole database is saying:

```
protein_family → grain → protein → epitope → model_run → rmsd_measurement
```

*A family of storage proteins, carried by a grain, as a specific protein,
containing an epitope, modeled by a run, producing accuracy measurements.*

Then hang the rest off it in five groups.

**Group 1 — reference (left)**
`protein_family` → `grain` → `publication`
`hla_allele`
`publication`
`software_tool`

**Group 2 — sequence (middle, on the spine)**
`protein` (points at `grain` and `protein_family`)
`epitope` (points at `protein` only — *not* at `grain`; see the 3NF note)

**Group 3 — bridges (small boxes drawn between the things they join)**
`epitope_restriction` — `epitope` ↔ `hla_allele`
`epitope_publication` — `epitope` ↔ `publication`
`tool_template` — `software_tool` ↔ `structure`
`model_run_withheld` — `model_run` ↔ `structure`

**Group 4 — structure (right)**
`structure` (points at `hla_allele` and `publication`)
`structure_chain` (points at `structure` and `epitope`) — a **weak entity**:
its key is (pdb_id, chain_letter), because chain A only means anything inside
its own structure. Mark it with a double border.

**Group 5 — results (bottom right)**
`model_run` (points at `software_tool`, `epitope`, `structure`)
`rmsd_measurement` (points at `model_run` and **twice** at `structure` —
once as the target, once as the mobile crystal)
`binding_score` (points at `model_run` and `software_tool`)
`verification_audit` (points at `epitope` and `publication`)

### The two hubs

`epitope` with 6 relationships and `structure` with 7. Give them the most room
and put them near the center of their groups; nearly every crossing line in a
first draft is one of these two placed in a corner.

### Notation

A crow's foot (three prongs) at the **many** end, a single bar at the **one**
end. A dashed line or an open circle marks an **optional** link, where the
pointing column may be null. Six are optional:

| Optional relationship | Why |
| --- | --- |
| `grain.status_pmid` | Safe grains rest on absence of reported reactivity, which no one paper asserts |
| `structure.pmid` | A deposited structure may have no paper, and template-only rows never do |
| `model_run.template_pdb` | A run can fail to choose a template |
| `structure_chain.epitope_id` | Most chains are receptor or TCR, not peptide |
| `verification_audit.evidence_pmid` | A correction can be a typo fix resting on no paper |
| `rmsd_measurement.run_id` / `.mobile_pdb` | Exactly one of the two is present — an exclusive arc |

That last one is worth drawing deliberately. A measurement compares a **mobile**
thing against a **target** crystal, and the mobile thing is either a model from
a run or a second crystal. Both lines leave `rmsd_measurement`, but only one is
ever used by a given row. Some notations draw an arc across the two lines; a
label saying "exactly one" is just as clear by hand.

The full list with cardinality worked out is the Relationships table in
[`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) — 27 foreign keys, eight of them
forming the four bridges. Draw from that; it is derived from the keys rather
than written by hand, so it cannot disagree with the schema.
