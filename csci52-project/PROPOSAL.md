# Project Proposal — CSCI 52 Final Database Project

> **This is the markdown draft, not the submitted proposal.**
> The proposal is now written and edited directly in **`PROPOSAL.docx`**, which is the
> authoritative copy — where the two disagree, the `.docx` is right and this file is stale.
> Nothing regenerates `PROPOSAL.docx` from this file, and `rebuild.sh` deliberately leaves
> it alone. This draft is kept only because it is the text the first `.docx` was built from.

**Project / Organization name:** Prolamin Labs — *Epitope Provenance Database (EPD)*

**Submitted by:** S. Foster (solo) · Proposal due 11/02/2026

---

## 1. Project and Company Name

**Prolamin Labs** is a fictional computational-immunology lab. Its product is the
**Epitope Provenance Database (EPD)**, a PostgreSQL system that tracks grain-derived
peptides, the immune receptor they are tested against, the 3-D structural models built
from them, and the published evidence backing every row.

*Prolamins* are the alcohol-soluble seed storage proteins of cereal grains. Gluten is a
prolamin.

## 2. Project Team and Roles

I am completing this project individually, which the guidelines permit without penalty.
**I am the coordinator and submitting point of contact for all three phases.**
Responsibilities are divided by function rather than by person: *data architecture* (ER
diagram, normalization to 3NF, data dictionary, key and index selection); *schema
development* (tables, domains, constraints, views, functions, triggers); *data
engineering* (load scripts converting the existing curated CSV files, transaction design);
*quality assurance and reporting* (query suite, integrity testing, front-end tool, final
report and demo); and *administration* (roles, privilege grants, audit logging).

## 3. Problem Statement

Celiac disease is an immune reaction to gluten. It begins when a short fragment of a grain
protein — a **peptide** of roughly 9 to 17 amino acids — is bound by a receptor on immune
cells called **HLA-DQ2.5**, which presents it to T cells. Wheat, barley, and rye produce
peptides that bind this receptor; rice, maize, sorghum, and millet appear not to. Which
peptides bind, and how tightly, is an active research question.

I maintain a research dataset addressing it: 16 grain species, 1,595 seed storage proteins
retrieved from the UniProt protein database, 17 experimentally confirmed T-cell epitopes, 8
candidate crystal structures, and 180 structural accuracy measurements from 3-D modeling
runs.

**All of it currently lives in flat CSV files, and flat files can neither enforce nor
answer questions about provenance.** Each epitope row carries a published-paper citation, a
protein accession number, a sequence range within that protein, a cross-reference to a
public immunology database, and a verification status. Nothing checks that these agree with
one another.

The cost is documented rather than hypothetical. Four classes of silent error have already
been found by hand audit: publication identifiers that resolved to a real but wrong paper;
an epitope labeled chemically modified while carrying the unmodified sequence; rows whose
flanking residues matched no real gene; and a structure whose peptide chains were the
reverse of their labeling, producing a 62 Å error where under 1 Å was expected. Each was a
*silently plausible wrong number* — a value that looked computed rather than broken, and so
survived review. Each is expressible as a database constraint.

**Stated as a statement of work: migrate a provenance-critical scientific dataset from flat
files into a normalized PostgreSQL schema whose constraints make the dataset's known
failure modes unrepresentable, and expose it through queries and views that answer
provenance questions the files cannot.**

One further requirement is a real licensing constraint. Two structure-prediction tools are
in use, and one is licensed such that its output may not be fed into downstream
binding-prediction software. Today that rule lives in a code comment; in the database it
becomes a trigger, and the database itself refuses the operation.

## 4. Target Audience

**Primary — computational immunology and celiac research groups.** Anyone running a
peptide-to-receptor modeling panel faces the same bookkeeping: which peptide came from
which protein, under which citation, modeled against which template, with what accuracy.
The schema is a reusable pattern for that rather than something specific to one lab.

**Secondary — the curator.** Converts a manual verification checklist into enforced
constraints and queryable views.

**Tertiary — graduate admissions reviewers.** This dataset is part of a research portfolio
submitted with PhD applications, and a reviewer's first question about any curated dataset
is how its provenance is tracked. "A normalized database with constraints and an audit
trail" is a better answer than "a folder of spreadsheets."

Scientific data management is a database problem that scientists routinely solve with
spreadsheets. This project is a concrete argument for doing it properly, on a dataset whose
errors are already catalogued.

## 5. High-Level Plan and Schedule

**Planned scope — fourteen entities**, exceeding the eight-table and forty-attribute
minimums, with every entity related to at least two others:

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
| 10 | `structure_chain` | Molecule chains within a structure and their roles | ~30 |
| 11 | `modeling_method` | Prediction tool, version, whether its output may be scored | 3 |
| 12 | `model_run` | One modeling job: method, peptide, template, runtime, disk | ~40 |
| 13 | `rmsd_measurement` | Structural agreement between a model and a reference | 180 |
| 14 | `binding_score` | Predicted binding energies, populated in the final phase | ~34 |

Entity 10 exists because of the chain-labeling error above: a chain's role is data, not an
inference from its letter.

The database will use user-defined domains, functions, triggers, views, transactions, and
role-based privilege grants, plus a small Python front-end for lookup, search, and report
export. Those choices are detailed in the 11/16 design document.

### Schedule

| Dates | Phase | Deliverable |
| --- | --- | --- |
| 11/02 | **Proposal** | This document — **due 11/02** |
| 11/03 – 11/08 | Logical design | ER diagram; data dictionary; normalization write-up from flat file to 3NF |
| 11/09 – 11/14 | Physical design | DDL scripts: tables, domains, keys, indexes, constraints |
| 11/16 | **Database Design** | ERD + data dictionary + normalization + DDL — **due 11/16** |
| 11/17 – 11/20 | Data load | DML scripts converting existing CSV files; integrity verification |
| 11/21 – 11/25 | Programmability | Views, functions, triggers, transactions, roles and grants |
| 11/26 – 11/28 | Queries and front-end | Joins, subqueries, nested queries; Python front-end; captured outputs |
| 11/29 | Report and packaging | 5-page report; README; zipped submission |
| 11/30 | **Demo + Solution + Report** | Final deliverables — **due 11/30** |

### Risks

Fourteen entities is above the minimum; binding scores and the full chain inventory are
the first I would reduce, as the core twelve satisfy every graded requirement. The
front-end is worth 10 of 100 points and stays deliberately small, with the substance of
the project in the schema. An unrelated research deadline on 11/07 makes the logical-design
week the most likely to compress; it is scheduled first, against data I already know well.
