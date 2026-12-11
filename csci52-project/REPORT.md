# ImmunoLabs: Epitope Provenance Database

**Final Report — CSCI 52, Fall 2026**

**Sarah Foster** (sole author, all files)

## Background and Purpose

Celiac disease is an autoimmune reaction to gluten, a family of proteins found in wheat, barley, and rye. The reaction begins when a short fragment of a gluten protein, called a peptide, binds to a groove on an immune receptor named HLA-DQ2.5. That groove presents the peptide to T cells, which treat it as a threat and signal an attack on the body's own tissue. Grains without gluten — rice, corn, millet — produce peptides that do not bind the groove in the same way. Which peptides bind, and how tightly, is an active research question.

My research project maintains a dataset built to study that question: sixteen grain species, their seed-storage proteins, seventeen T-cell epitopes from the published literature, crystal structures of the receptor, and accuracy measurements from three-dimensional modeling of the peptide in the groove. The dataset lived in flat CSV files.

A hand audit of those files turned up four classes of error, and every one of them had been sitting there for months looking perfectly ordinary:

1. **Wrong citations.** Five incorrect PubMed IDs, including one cited by every epitope row. Each resolved to a real paper — just not the right one.
2. **A row contradicting itself.** One epitope was labeled as chemically modified while carrying the unmodified sequence.
3. **Fabricated flanks.** Five rows whose central nine residues were correct but whose surrounding residues matched no real gene.
4. **A measurement wrong by a factor of sixty.** Two structures were compared by pairing their chains alphabetically, but in one of them the chain lettering runs backwards. The result was 62 ångströms where under 1 was expected.

None of these announced itself. Each arrived looking computed rather than broken, which is exactly what makes this class of error expensive: the cost is paid later, by whoever trusts the number.

The purpose of this database is to make the file refuse the error instead of storing it. Each of the four failure classes above is now a constraint that rejects the bad row at insert time.

## Summary of the Solution

The database is a normalized PostgreSQL schema in 3NF, built and managed entirely with SQL scripts and driven from a Bash menu.

| | |
| --- | --- |
| 16 tables, 120 columns | 97 constraints, 25 of them foreign keys |
| 7 domains, 5 enumerated types | 30 indexes |
| 5 views, 6 functions | 3 triggers, 2 stored procedures |
| 1,915 rows of real data | 5 numbered, re-runnable SQL scripts |

The rubric's minimums are 8 tables, 40 attributes, and every entity connected to at least two others. All three are cleared, and the connectivity requirement is checked mechanically by the script that generates the data dictionary rather than confirmed by eye.

The four failure classes map onto database features directly. Publications became their own table, so a citation is a foreign key and cannot name a paper the database has never heard of. A CHECK constraint requires that a sequence labeled as deamidated actually contain the residue deamidation produces. A second CHECK requires the nine-residue core to occur literally inside the extended sequence it claims to sit in, and a third requires the stated position range to match the sequence length. A custom domain caps structural distances at a physically possible value.

Three rules could not be written as constraints, because each reads a table other than the row being written, and all three became triggers. One enforces a software license: one modeling tool's terms of service forbid feeding its output to a binding-affinity predictor, so the database refuses to store such a score at all. One checks that an epitope's core really appears in the crystal peptide it is linked to. The third writes an audit row every time a verification status changes, so that a change to the project's most provenance-sensitive column is recorded rather than overwritten.

The front end is `run.sh`, a menu that builds the database, loads it, runs the demonstration, and answers the common questions without the operator needing to recall any SQL. It also offers a plain `psql` prompt for anything the menu does not cover.

## Key Query Outputs

> **[SCREENSHOT 1 — `run.sh` main menu]**

> **[SCREENSHOT 2 — Section 1.2, the toxic-versus-safe comparison, and 1.3's coverage table showing the two grains with no data]**

> **[SCREENSHOT 3 — Section 6, all four failure classes refused in order]**

> **[SCREENSHOT 4 — Section 7.4, the audit trigger recording a verification change]**

## Lessons Learned and Challenges

**A check derived from the thing it checks will always pass.** I wrote a validator for the source CSVs and had it restate the schema's rules literally rather than parse them out of the DDL. A checker generated from a file agrees with that file by construction, including where the file is wrong. On its first run it found two violations, and both turned out to be the schema being wrong rather than the data: an enumerated type was missing a real value, and a NOT NULL encoded an assumption about the biology that is false for two rows.

**Generate anything that would otherwise drift.** The data dictionary is generated from the DDL and the data script is generated from the source CSVs, so neither can describe something that does not exist. Where I had instead maintained a second copy by hand — in the proposal, which named fourteen entities — it drifted, and the real count is sixteen.

**The client and the server are different machines.** PostgreSQL runs on the school server, and `psql` runs there too. `COPY FROM` reads the server's filesystem, so a path to a CSV on my laptop fails. That is why the data loads as INSERT statements: slower, but portable to any machine.

**Write the schema expecting the first real run to fail.** The DDL passed an offline structural check for weeks before it ever met a server, and a structural check is not a run. Probing the server's permissions first, with a script that changes nothing, was worth the half hour it took.

## Benefits and Use Cases

For this dataset, the benefit is that four known classes of silent error are now unrepresentable, and that provenance is reachable by query: any epitope can be traced to its protein, its grain, and the papers behind it in a single join, and any model can be traced to the template it was built from.

That last point generalizes. Any group running a peptide-modeling panel faces the same bookkeeping — which peptide came from which protein, from which paper, modeled against which template, at what accuracy — and the schema is a reusable shape for it rather than something specific to one lab.

It also answers a question the data could not answer before. A prediction validated against a structure that the predictor already holds in its own template library is not a prediction; it is a copy. Because the database records tool template libraries as data, that circularity is now detectable with an `EXISTS` subquery instead of by remembering to check.

## AI Disclosure

Per the CSCI 52 syllabus AI Use Policy, this project was developed with the assistance of **Claude** (Anthropic), used through Claude Code, a terminal-based coding assistant.

**Why it was used here.** This database is not a sample built to satisfy the assignment. It is a working tool for an existing computational biology project of mine, and it holds that project's real data. That research project is built around computational tools, and Claude Code is already part of how it is developed and maintained — the curated CSV files this database loads from, the pipeline that produces them, and the analysis code around them were all built the same way. Choosing the same toolchain for the database was consistency with an established workflow, not a way of avoiding the work. Had the assignment called for a sample database with invented data, I would have written it myself; there would have been nothing to stay consistent with.

**How it contributed.** I used it as a working partner across the build: talking through design decisions, drafting and revising SQL for the schema, views, functions, triggers and security scripts, writing the Python generators that produce the DML and the data dictionary from their sources, building the Bash menu interface, and drafting this report. Commits in the project's git history that had AI assistance carry a `Co-Authored-By` trailer recording it.

**What I directed and verified.** The topic, the dataset and the domain knowledge behind it are my own. The design decisions are mine, and I reviewed and edited the output and ran and tested everything against the PostgreSQL server myself. Verification caught real errors in AI-assisted work: schema counts carried forward in the README that no longer matched the DDL, and a view that omitted a column the interface queried. Both were found by checking generated claims against the source rather than trusting them — which is the same argument this database makes about data, applied to the tools that built it.

**Documentation.** I have retained the conversation transcripts, including prompts and outputs, and can provide them or screenshots on request. I am prepared to explain, test and justify any part of the submitted solution.
