-- Contributors: Sarah Foster (sole author)
--
-- 00_probe.sql -- Find out what this server allows, before trying to build on it.
--
-- Safe to run. Everything that could change the database is inside a
-- transaction that is rolled back at the end, so this leaves no trace; it only
-- reports. Run it first and send the output back.
--
-- Copy and paste this into psql, pgAdmin, or any web SQL console. It uses no
-- psql-only backslash commands, so it behaves the same in all three.
--
-- If it stops partway, that is the useful result: the last 'step' row printed
-- tells us which capability the server refused.


SELECT '=== 1. Server version ===' AS step;

SELECT version();
SELECT current_setting('server_version_num') AS version_number;


SELECT '=== 2. Who am I, and where ===' AS step;

SELECT current_user       AS connected_as,
       session_user       AS login_role,
       current_database() AS database,
       current_schema()   AS default_schema;


SELECT '=== 3. What am I allowed to do ===' AS step;

-- rolcreaterole is the privilege the security deliverable needs.
SELECT rolname,
       rolsuper      AS is_superuser,
       rolcreaterole AS can_create_roles,
       rolcreatedb   AS can_create_databases
FROM pg_roles
WHERE rolname = current_user;

-- Can I create objects in this database at all? If this is false, nothing else
-- can proceed and the plan has to change.
SELECT has_database_privilege(current_user, current_database(), 'CREATE')
           AS can_create_schema_here,
       has_schema_privilege(current_user, 'public', 'CREATE')
           AS can_create_in_public;


SELECT '=== 4. Live capability tests, all rolled back ===' AS step;

BEGIN;

-- Does CREATE SCHEMA work? 01_schema.sql needs a schema named epd; this test
-- uses a different name so it cannot collide with a real run.
CREATE SCHEMA probe_scratch;
SELECT 'CREATE SCHEMA: ok' AS step;

-- Domains and enums are the user-defined types the design depends on.
CREATE DOMAIN probe_scratch.probe_domain AS text CHECK (VALUE ~ '^[A-Z]+$');
CREATE TYPE probe_scratch.probe_enum AS ENUM ('a', 'b');
SELECT 'CREATE DOMAIN and CREATE TYPE: ok' AS step;

-- Identity columns need PostgreSQL 10 or later. If this fails, the schema has
-- to be rewritten to use serial instead -- worth knowing now, not on 11/29.
CREATE TABLE probe_scratch.probe_table (
    id    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label probe_scratch.probe_domain
);
SELECT 'GENERATED ALWAYS AS IDENTITY: ok' AS step;

-- Trigger functions are written in PL/pgSQL. It is usually present, but it is
-- technically an extension and can be absent.
CREATE FUNCTION probe_scratch.probe_fn() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RETURN NEW;
END;
$$;
SELECT 'PL/pgSQL functions: ok' AS step;

-- EXECUTE FUNCTION in CREATE TRIGGER needs PostgreSQL 11+; older servers want
-- EXECUTE PROCEDURE. Another thing better discovered here.
CREATE TRIGGER probe_trg BEFORE INSERT ON probe_scratch.probe_table
FOR EACH ROW EXECUTE FUNCTION probe_scratch.probe_fn();
SELECT 'CREATE TRIGGER with EXECUTE FUNCTION: ok' AS step;

-- The security deliverable needs a role and a grant. If CREATE ROLE is
-- refused, the design shifts to column-level grants on an owned schema.
CREATE ROLE probe_scratch_reader;
GRANT USAGE ON SCHEMA probe_scratch TO probe_scratch_reader;
SELECT 'CREATE ROLE and GRANT: ok' AS step;

ROLLBACK;

SELECT '=== Rolled back. Nothing above was kept. ===' AS step;
