ImmunoLabs -- Epitope Provenance Database
CSCI 52 Final Project Solution
Sarah Foster

HOW TO RUN

Run "bash run.sh" from the folder containing sql/. Option 1 builds the
database; option 13 runs the full demonstration. The scripts can also be run
directly in the order 01 through 05.

FILES

  run.sh                        Menu-driven interface. SQL is the backend.
  sql/01_schema.sql             DDL -- tables, domains, keys, constraints.
  sql/02_data.sql               DML -- the data.
  sql/03_programmability.sql    Views, functions, triggers, procedures.
  sql/04_security.sql           DCL -- GRANT and REVOKE.
  sql/05_queries.sql            The demonstration: joins, subqueries,
                                transactions, and the constraints at work.
  Database Design Sarah Foster.pdf   ERD, data dictionary, normalization.
  PROPOSAL.docx                 Requirements specification.

PostgreSQL runs on the school server, so copy this folder there and run it
from a shell on that machine.
