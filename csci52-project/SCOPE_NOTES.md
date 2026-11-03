# Scope notes — CSCI 52 Final Database Project

**Working notes, not a deliverable.** This is the long first draft of the proposal, kept
because most of what was cut from the submitted two-page version is material the later
phases need verbatim: the advanced-features list feeds the 11/30 solution, and the
normalization note feeds the 11/16 design document.

The submitted proposal is `PROPOSAL.docx`, written and edited directly in Word. Where it and
these notes disagree, the `.docx` wins. (`PROPOSAL.md` is the earlier markdown draft and is
also not authoritative.)

---

## 1. Project and Company Name

**Prolamin Labs** is a fictional computational-immunology lab. Its product is the
**Epitope Provenance Database (EPD)**: a PostgreSQL system that tracks grain-derived
peptides, the immune-system receptor they are tested against, the 3-D structural models
built from them, and — critically — the evidence backing every single row.

*Prolamins* are the alcohol-soluble seed storage proteins of cereal grains. Gluten is a
prolamin. The name states the subject matter.

## 2. Project Team and Roles

I am completing this project individually, which the project guidelines permit without
penalty. Responsibilities are therefore divided by **function** rather than by person, and
I am the coordinator and submitter for all three phases:

| Function | Responsibilities |
| --- | --- |
| **Data architect** | ER diagram, normalization to 3NF, data dictionary, key and index selection |
| **DDL / schema developer** | Table, domain, constraint, view, function, and trigger definitions |
| **DML / data engineer** | Load scripts converting existing curated CSV files into relational inserts; transaction design |
| **QA and reporting** | Query suite, referential-integrity tests, front-end tool, final report and demo |
| **DBA / security** | Role definitions, privilege grants, audit logging |

**Coordinator and point of contact for all phases: S. Foster.**

## 3. Problem Statement

### Background

Celiac disease is an immune reaction to gluten. The reaction begins when a short fragment
of a grain protein — a **peptide** of roughly 9 to 17 amino acids — is bound by a
receptor on immune cells called **HLA-DQ2.5**, which then presents it to T cells. Wheat,
barley, and rye produce peptides that bind this receptor; rice, maize, sorghum, and millet
appear not to. Which peptides bind, and how tightly, is an active research question.

I maintain a research dataset addressing that question: 16 grain species, 1,595 seed
storage proteins retrieved from the UniProt protein database, 17 experimentally confirmed
T-cell epitopes, 8 candidate crystal structures, and roughly 180 structural accuracy
measurements from 3-D modeling runs.

### The business/technical problem

**All of it currently lives in flat CSV files, and flat files cannot enforce or answer
questions about provenance.** Each epitope row carries a published-paper citation, a
protein accession number, a sequence range within that protein, a cross-reference to a
public immunology database, and a verification status. Nothing checks that these agree with
one another.

The cost of this is documented rather than hypothetical. Four distinct classes of silent
error have already been found and corrected in the dataset by hand:

1. **Five incorrect publication identifiers** across two audits — including one cited by
   *every* epitope row. Each identifier resolved to a real paper, just the wrong one.
2. **One epitope labeled as chemically modified while carrying the unmodified sequence** —
   a contradiction between two columns of the same row.
3. **Five rows whose flanking residues matched no real gene sequence**, while their
   central cores were correct.
4. **One structure file whose peptide chains were the reverse of their chain labeling** —
   pairing them by label produced a 62 Å error where under 1 Å was expected.

Every one of these was a *silently plausible wrong number*: a value that looked computed
rather than broken, and so survived review. All four are expressible as database
constraints. A declared sequence domain rejects a malformed peptide at insert time. A
foreign key makes a citation to a nonexistent publication impossible. A trigger can reject
a row whose "chemically modified" label contradicts its own sequence. A check constraint
can refuse a structural measurement outside a physically plausible range.

**The project, stated as a DBA would state it: migrate a provenance-critical scientific
dataset from flat files into a normalized PostgreSQL schema whose constraints make the
dataset's known failure modes unrepresentable, and expose it through queries and views
that answer provenance questions the files cannot.**

A second requirement is a genuine licensing constraint rather than a stylistic one. Two
different structure-prediction tools are in use, and one of them is licensed such that its
output **may not** be fed into downstream binding-prediction software. In the current file
layout this rule lives in a comment and in one line of application code. In the database it
becomes a trigger: an attempt to attach a binding score to a model produced by the
restricted method is rejected by the database itself.

## 4. Target Audience

| Audience | Benefit |
| --- | --- |
| **Primary — computational immunology / celiac research groups** | Anyone running a peptide-to-receptor modeling panel faces the same bookkeeping: which peptide came from which protein, under which citation, modeled against which template, with what accuracy. The schema is a reusable pattern for that, not specific to one lab. |
| **Secondary — the curator (myself)** | Converts a manual verification checklist into enforced constraints and queryable views. Catches at insert time what currently takes a hand audit to find. |
| **Tertiary — graduate admissions reviewers** | This dataset is part of a research portfolio submitted with PhD applications. A reviewer's first question about any curated dataset is how its provenance is tracked. "A normalized database with enforced constraints and an audit trail" is a better answer than "a folder of spreadsheets." |

The general audience point: **scientific data management is a database problem that
scientists routinely solve with spreadsheets.** This project is a small, concrete argument
for doing it properly, on a dataset whose errors are already catalogued.

## 5. High-Level Plan and Schedule

### Scope — planned entities

Fourteen entities, comfortably exceeding the eight-table and forty-attribute minimums,
with every entity related to at least two others:

| # | Entity | Holds | Approx. rows |
| --- | --- | --- | --- |
| 1 | `grain` | Species, taxonomy identifier, botanical group, celiac status | 16 |
| 2 | `protein_family` | Storage-protein family (gliadin, hordein, secalin, zein, …) | 13 |
| 3 | `protein` | Protein accession, name, length, review status | 1,595 |
| 4 | `epitope` | Peptide sequence, core, chemical form, verification status | 17 |
| 5 | `hla_allele` | Receptor type and its two protein chains | 2 |
| 6 | `epitope_restriction` | Which receptor each epitope is bound by (**M:N**) | 17 |
| 7 | `publication` | Source papers by identifier | ~10 |
| 8 | `epitope_publication` | Citation evidence per epitope (**M:N**) | 24 |
| 9 | `structure` | Experimental crystal structures, resolution, completeness flags | 8 |
| 10 | `structure_chain` | Individual molecule chains within a structure and their roles | ~30 |
| 11 | `modeling_method` | Prediction tool, version, and whether its output may be scored | 3 |
| 12 | `model_run` | One modeling job: method, peptide, template, runtime, disk usage | ~40 |
| 13 | `rmsd_measurement` | Structural agreement measurements between model and reference | ~180 |
| 14 | `binding_score` | Predicted binding energies (populated in the final phase) | ~34 |

Entity 10 exists specifically because of failure class 4 above: chain role is data, not
something to be inferred from a chain's label.

### Planned advanced features

Chosen to map onto the graded components rather than added decoratively:

- **User-defined domains** for amino-acid sequence, structure identifier, and non-negative
  measurement values — the sequence domain is what rejects a malformed peptide.
- **Functions** to count chemical modifications between a native and a modified sequence,
  and to compute summary accuracy statistics by grain toxicity class.
- **Triggers** for (a) the licensing rule described above, (b) rejecting a row whose
  chemical-form label contradicts its sequence, and (c) an audit table recording every
  change to a verification status, with who changed it and when.
- **Views** for epitope provenance (peptide joined through protein, grain, and citation),
  and for per-grain modeling coverage.
- **Transactions** around the bulk protein load, so a partial import cannot leave the
  database in a half-populated state.
- **Roles and grants**: a read-only analyst role limited to views, a curator role able to
  insert and update, and an owner role. Read access does not imply the ability to change a
  verification flag.
- **Front-end**: a small Python command-line and browser tool for lookup, search, and
  report export.

### Schedule

| Dates | Phase | Deliverable |
| --- | --- | --- |
| 11/02 | **Proposal** | This document — **due 11/02** |
| 11/03 – 11/08 | Logical design | ER diagram; data dictionary; normalization write-up showing the pre-normalization flat-file structure and its decomposition to 3NF |
| 11/09 – 11/14 | Physical design | DDL scripts: tables, domains, keys, indexes, constraints |
| 11/16 | **Database Design** | ERD + data dictionary + normalization + DDL — **due 11/16** |
| 11/17 – 11/20 | Data load | DML scripts converting the existing CSV files; referential-integrity verification |
| 11/21 – 11/25 | Programmability | Views, functions, triggers, transactions, roles and grants |
| 11/26 – 11/28 | Queries and front-end | Query suite (joins, subqueries, nested queries); Python front-end; captured outputs |
| 11/29 | Report and packaging | 5-page report; README; zipped submission |
| 11/30 | **Demo + Solution + Report** | Final deliverables — **due 11/30** |

### Normalization note

The existing CSV layout is a useful "before" case for the 3NF write-up, because its
denormalization is real rather than manufactured. The epitope file carries a
semicolon-separated list of publication identifiers in a single column (violating first
normal form), repeats grain-level attributes such as botanical group and storage-protein
family on every protein row (second normal form), and stores a receptor's component protein
chains as attributes of the structure that contains them rather than of the receptor itself
(third normal form). Each of those decomposes into one of the entities listed above.

### Risks

- **Scope.** Fourteen entities is above the minimum. The last two — binding scores and the
  full chain inventory — are the ones I would reduce first if the schedule tightens; the
  core twelve are sufficient for every graded requirement.
- **Front-end weight.** The front-end is worth 10 of 100 points. It stays deliberately
  small: lookup, search, and export, with the substance of the project in the schema.
- **Calendar.** An unrelated research deadline falls on 11/07, so the logical design phase
  is the one most likely to compress. It is scheduled first and against data I already
  know well, which is the mitigation.
