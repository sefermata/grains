===========================================================================
 ImmunoLabs -- Epitope Provenance Database (EPD)
 CSCI 52 Final Project, Fall 2026
===========================================================================

 Contributor:  Sarah Foster (sole author, all files)
 Database:     PostgreSQL 16 (written against 12+; nothing needs an extension)


---------------------------------------------------------------------------
 1. WHAT THIS IS
---------------------------------------------------------------------------

A database for a celiac-disease immunology dataset: which grains are toxic to
people with celiac disease, which short protein fragments ("epitopes") from
those grains are recognized by the immune receptor HLA-DQ2.5, and how well a
computer model of that binding reproduces the real crystal structure.

The data is real and comes from a research project of mine. It had been
living in flat CSV files, and a hand audit of those files turned up four
classes of silent error -- wrong citations, a row contradicting itself, five
rows with fabricated sequence flanks, and a structural measurement off by a
factor of sixty.

That is the problem this database solves. Each of those four errors is now a
constraint that rejects the bad row at insert time instead of leaving it to
be discovered months later by hand. Section 6 of the demonstration script
attempts all four inserts and shows the database refusing each one.

  16 tables | 120 columns | 97 constraints (25 foreign keys)
  7 domains | 5 enums | 30 indexes | 5 views | 6 functions
  3 triggers | 2 stored procedures | 1,915 rows of real data

  Counted from sql/01_schema.sql, not kept by hand. The 97 is primary keys,
  unique, foreign key and CHECK constraints; the 66 NOT NULLs and the 7
  domain-level CHECKs are counted separately rather than folded in. The 6
  functions are 3 user-defined plus 3 trigger functions.


---------------------------------------------------------------------------
 2. HOW TO RUN IT -- THE SHORT VERSION
---------------------------------------------------------------------------

From a shell on a machine with psql, in the directory holding this file:

    bash run.sh

Then choose option 1, "Build the whole database". That runs all four build
scripts in order and stops at the first error. When it finishes, option 13
runs the full demonstration.

run.sh uses whatever psql connection your environment already provides. On
the school server that is your own account's database; no connection string
needs editing.


---------------------------------------------------------------------------
 3. HOW TO RUN IT -- WITHOUT THE MENU
---------------------------------------------------------------------------

The scripts are numbered in the order they must run. Each depends on the one
before it:

    psql -f sql/01_schema.sql           # tables, types, keys, constraints
    psql -f sql/02_data.sql             # the data
    psql -f sql/03_programmability.sql  # views, functions, triggers
    psql -f sql/04_security.sql         # privileges
    psql -f sql/05_queries.sql          # the demonstration

To capture the output for review, add:  2>&1 | tee 01.log

All five are re-runnable. 01 drops and recreates the schema; 02 empties every
table before loading; 03 and 04 use CREATE OR REPLACE throughout. Running the
whole sequence twice leaves exactly the same database as running it once.

IMPORTANT -- psql runs on the SERVER, not on your own machine. If you are
connecting from a laptop, copy the sql/ directory to the server first:

    scp -r sql run.sh youruser@theserver:~/

This is also why the data is loaded with INSERT statements rather than
COPY FROM: COPY reads the file on the server, so a path to a local CSV would
fail there and only ever work on one machine.


---------------------------------------------------------------------------
 4. FILES
---------------------------------------------------------------------------

  run.sh                     Menu-driven front end. The user interface.
  README.txt                 This file.

  sql/00_probe.sql           Reports what the server permits. Run first on an
                             unfamiliar server; changes nothing.
  sql/01_schema.sql          DDL. Domains, enums, 16 tables, keys, CHECK
                             constraints, indexes. Every constraint carries a
                             comment saying why it exists.
  sql/02_data.sql            DML. 1,915 rows. GENERATED -- see section 6.
  sql/03_programmability.sql Views, user-defined functions, triggers, stored
                             procedures.
  sql/04_security.sql        DCL. GRANT and REVOKE, column-level privileges,
                             default privileges, and the privilege-separation
                             model.
  sql/05_queries.sql         The demonstration. Joins, subqueries, nested
                             subqueries, transactions, and every constraint
                             and trigger shown rejecting a real error.
  sql/erd_export.sql         Reads the catalog and emits the ER diagram
                             source. Used to generate the design document.

  docs/DATA_DICTIONARY.md    Data dictionary, generated from the DDL.
  docs/NORMALIZATION.md      The normalization write-up, 1NF through 3NF.
  docs/SOURCE_DATA_MAP.md    Which source file becomes which table, and what
                             was deliberately left out.
  docs/Database Design Sarah Foster.pdf
                             Deliverable 2 as submitted: ERD, data
                             dictionary, normalization.

  make_data_sql.py           Generates sql/02_data.sql from the source CSVs.
  make_data_dictionary.py    Generates the data dictionary from the DDL.
  make_erd_sql.py            Generates the ERD source.
  data/publications.csv      Citation metadata, fetched from the PubMed API.

  PROPOSAL.docx              Deliverable 1 as submitted.


---------------------------------------------------------------------------
 5. WHAT TO LOOK AT FIRST
---------------------------------------------------------------------------

If you only run one thing, run sql/05_queries.sql. It is organized in eight
sections and prints a heading before each query.

The three that carry the argument of the design:

  Section 6  -- The four documented failure classes, each attempted as an
                INSERT and each refused. These are not hypothetical rows;
                every one of them existed in the source data and was found by
                hand months after it was created.

  Section 7  -- The three triggers. One enforces a software LICENSE as a
                database rule: one structure-prediction tool's terms forbid
                its output being fed to a binding-affinity predictor, and the
                database refuses to store such a score. One checks a rule
                spanning two tables, which a CHECK constraint cannot do. One
                writes an audit row on every change to a verification status.

  Section 3.4 and 3.5 -- The circularity check. A prediction validated
                against a structure that the predictor already holds in its
                template library is not a prediction; it is a copy. The query
                detects this mechanically by comparing the model's accuracy
                against the disagreement between two copies of the same
                crystal. A model that beats the experiment's own measurement
                noise is reporting a result it did not earn.


---------------------------------------------------------------------------
 6. TWO THINGS THAT ARE GENERATED, NOT WRITTEN
---------------------------------------------------------------------------

sql/02_data.sql and docs/DATA_DICTIONARY.md are both produced by scripts and
should not be edited by hand -- the next regeneration would overwrite the
edit.

This is deliberate, and for the same reason as the rest of the project. The
data dictionary is generated FROM the DDL, so it cannot describe a column
that does not exist. The DML is generated FROM the research project's CSVs,
which remain the source of truth for the science; this database reads them
and never writes back. A hand-maintained second copy of data that lives
somewhere else drifts, silently, and then disagrees -- which is the failure
this whole design is arguing against.

To regenerate after the source data changes:

    python3 make_data_sql.py          # rewrites sql/02_data.sql
    python3 make_data_dictionary.py   # rewrites docs/DATA_DICTIONARY.md

make_data_sql.py checks the source data against the schema's constraints
before writing anything, and refuses to produce a file it knows the database
will reject.


---------------------------------------------------------------------------
 7. NOTES FOR THE REVIEWER
---------------------------------------------------------------------------

CREATE ROLE. 04_security.sql defines three roles -- reader, curator, and an
unattended pipeline role -- but the account this was developed on does not
have the CREATEROLE attribute, so the server refuses to create them. Rather
than drop the section, the role statements are wrapped in a block that
catches the refusal and reports it; the script runs to completion either way
and the privilege model is demonstrated against PUBLIC and the login role
instead. Roles are server administration rather than DCL, and every GRANT and
REVOKE in the file does run.

Empty tables. binding_score and verification_audit load with zero rows, on
purpose. The scoring step they would hold has not been run yet, and inventing
plausible numbers to fill a table is precisely the failure this database
exists to prevent. Both are demonstrated with live inserts in section 7 of
the demonstration script instead, inside transactions that roll back.

Coverage gaps. Two of the sixteen grains (teff and pearl millet) have no
protein data, because the public database has no entries for them. The
v_grain_coverage view uses a LEFT JOIN specifically so those two still
appear. An inner join would have hidden them and made the coverage look
complete.
