-- Contributors: Sarah Foster (sole author)
--
-- erd_export.sql -- produce the CSV that Lucidchart's "import from database"
-- flow asks for.
--
-- Lucidchart hands you a long introspection query and asks you to run it and
-- give back the results. This file is that query, with two changes:
--
--   1. It is restricted to the epd schema. Lucidchart's version excludes only
--      information_schema and pg_catalog, so it would also pull in everything
--      in public -- on this account that is the class exercise tables
--      (artists, book, author, ...), which would appear in the ERD as if they
--      were part of the project.
--
--   2. The result is written as CSV rather than psql's aligned table format,
--      because the aligned format's padding and +----+ rules are not parseable.
--
-- Run it with:   \i ~/sql/erd_export.sql
-- It writes:     erd_export.csv, in whatever directory psql was started from.
--                psql is not a shell and does not expand ~, so the path here
--                is deliberately relative. Check where that is with:  \! pwd
--
-- Then copy that file back to the Mac and upload it to Lucidchart:
--   scp youruser@theserver:erd_export.csv ~/Downloads/

-- Lucidchart's own planner hint, kept as given.
SET enable_nestloop = 0;

-- \copy writes to the filesystem of the machine running psql, which is the
-- server. One line, because \copy cannot be split across lines.
\copy (SELECT 'postgresql' AS dbms, t.table_catalog, t.table_schema, t.table_name, c.column_name, c.ordinal_position, c.data_type, c.character_maximum_length, n.constraint_type, k2.table_schema, k2.table_name, k2.column_name FROM information_schema.tables t NATURAL LEFT JOIN information_schema.columns c LEFT JOIN (information_schema.key_column_usage k NATURAL JOIN information_schema.table_constraints n NATURAL LEFT JOIN information_schema.referential_constraints r) ON c.table_catalog = k.table_catalog AND c.table_schema = k.table_schema AND c.table_name = k.table_name AND c.column_name = k.column_name LEFT JOIN information_schema.key_column_usage k2 ON k.position_in_unique_constraint = k2.ordinal_position AND r.unique_constraint_catalog = k2.constraint_catalog AND r.unique_constraint_schema = k2.constraint_schema AND r.unique_constraint_name = k2.constraint_name WHERE t.TABLE_TYPE = 'BASE TABLE' AND t.table_schema = 'epd') TO 'erd_export.csv' WITH (FORMAT csv, HEADER)

\echo 'Wrote erd_export.csv in the directory psql started from (\! pwd to see it).'
