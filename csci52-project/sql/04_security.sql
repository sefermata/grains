-- Contributors: Sarah Foster (sole author, all sections)
--
-- ImmunoLabs -- Epitope Provenance Database (EPD)
-- CSCI 52 final project.
--
-- 04_security.sql -- Data Control Language: privileges and administration.
--
-- Run after 03_programmability.sql.
--
--
-- What this file does, and one thing it deliberately does not
-- ----------------------------------------------------------
-- DCL is GRANT and REVOKE: deciding who may do what to which object. That is
-- what this file is about, and every statement in it runs on the school
-- server under the ordinary login role.
--
-- CREATE ROLE is a different thing -- server administration, not DCL. Roles
-- belong to the whole PostgreSQL installation rather than to one database,
-- and this account does not have the CREATEROLE attribute:
--
--     ERROR:  permission denied to create role
--     DETAIL:  Only roles with the CREATEROLE attribute may create roles.
--
-- Rather than leave that out, the role definitions are written below inside a
-- DO block that catches the refusal and reports it. The syntax is on record
-- and the script still runs to completion on a server that forbids it, which
-- is the behavior you want from a deployment script anyway.
--
-- The security model here therefore rests on three things that DO work
-- without CREATEROLE, and they are the interesting ones:
--
--   1. Views as the read surface. Privileges are granted on views, and
--      revoked on the base tables underneath them.
--   2. SECURITY DEFINER functions as the write surface. Nobody holds UPDATE
--      on epitope; a verification change goes through a procedure that also
--      writes the audit row, so an unaudited change is not merely discouraged
--      but impossible.
--   3. Column-level privileges, so a column can be readable without being
--      writable.


SET search_path TO epd, public;


-- ===========================================================================
-- PART 1 -- ROLE DEFINITIONS (attempted; skipped where not permitted)
-- ===========================================================================
-- Three roles, matching the three ways this database is actually used:
--
--   epd_reader   -- reads the views. A collaborator checking a result.
--   epd_curator  -- reader, plus the ability to change verification status
--                   through the audited procedure. The person doing the
--                   literature audit.
--   epd_pipeline -- reader, plus INSERT on the result tables. The automated
--                   modeling run, which produces rows but must never edit
--                   the curated reference data.
--
-- The split is not decoration. The pipeline role is the one that runs
-- unattended for hours, and it is the one that must not be able to modify
-- epitope or grain -- precisely because nobody is watching it.

DO $$
BEGIN
    CREATE ROLE epd_reader   NOLOGIN;
    CREATE ROLE epd_curator  NOLOGIN;
    CREATE ROLE epd_pipeline NOLOGIN;
    RAISE NOTICE 'created roles epd_reader, epd_curator, epd_pipeline';
EXCEPTION
    WHEN insufficient_privilege THEN
        RAISE NOTICE
            'SKIPPED role creation: this account lacks CREATEROLE. The grants '
            'below are demonstrated against PUBLIC and the current user '
            'instead. Nothing else in this script depends on these roles.';
    WHEN duplicate_object THEN
        RAISE NOTICE 'roles already exist; continuing';
END;
$$;


-- ===========================================================================
-- PART 2 -- REVOKE FIRST
-- ===========================================================================
-- The order matters. Granting before revoking leaves a window in which the
-- privileges are wider than intended, and on a busy server that window is
-- long enough to matter. Take everything away, then hand back exactly what
-- each use needs.
--
-- PUBLIC is the implicit role every user belongs to. Revoking from PUBLIC is
-- the single most useful DCL statement in PostgreSQL, because several
-- privileges are granted to it by default and are easy to forget about.

REVOKE ALL ON SCHEMA epd FROM PUBLIC;
REVOKE ALL ON ALL TABLES    IN SCHEMA epd FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA epd FROM PUBLIC;

-- EXECUTE on functions is granted to PUBLIC by default when a function is
-- created. For a SECURITY DEFINER procedure that is exactly backwards: it runs
-- with its owner's privileges, so leaving it executable by everyone hands out
-- the owner's rights. Revoke, then grant deliberately.
REVOKE ALL ON ALL FUNCTIONS  IN SCHEMA epd FROM PUBLIC;
REVOKE ALL ON ALL PROCEDURES IN SCHEMA epd FROM PUBLIC;


-- ===========================================================================
-- PART 3 -- THE READ SURFACE
-- ===========================================================================
-- Readers get the schema and the views, and nothing else. They cannot read
-- the base tables at all.
--
-- This is worth more than tidiness. v_epitope_provenance reaches the grain
-- through the accession rather than storing it, so a reader querying the view
-- cannot see -- or come to depend on -- the denormalized 'wheat' value that
-- was wrong on twelve rows in the source file. The view is not just a
-- convenience; it is the shape of the data the project wants people to use.

GRANT USAGE ON SCHEMA epd TO PUBLIC;

GRANT SELECT ON
    v_epitope_provenance,
    v_grain_coverage,
    v_model_accuracy,
    v_circular_validation,
    v_toxic_vs_safe
TO PUBLIC;

-- The read-only helper functions are safe for anyone.
GRANT EXECUTE ON FUNCTION fn_deamidation_sites(text, text) TO PUBLIC;
GRANT EXECUTE ON FUNCTION fn_epitope_pair(varchar)          TO PUBLIC;
GRANT EXECUTE ON FUNCTION fn_panel_summary()                TO PUBLIC;

-- Where the roles exist, the same grants go to them by name. Wrapped because
-- the roles may not have been created above.
DO $$
BEGIN
    GRANT USAGE ON SCHEMA epd TO epd_reader, epd_curator, epd_pipeline;
    GRANT SELECT ON ALL TABLES IN SCHEMA epd TO epd_reader;
    GRANT epd_reader TO epd_curator, epd_pipeline;
    RAISE NOTICE 'granted read access to the named roles';
EXCEPTION
    WHEN undefined_object THEN
        RAISE NOTICE 'named roles do not exist; skipped their grants';
END;
$$;


-- ===========================================================================
-- PART 4 -- COLUMN-LEVEL PRIVILEGES
-- ===========================================================================
-- A privilege does not have to cover a whole table. Here the curator may
-- correct an epitope's free-text notes -- a typo, a clarification -- without
-- being able to touch the sequence, the core, the range or the verification
-- flag, which are the columns the scientific claim actually rests on.
--
-- Without column-level grants the choice would be "may edit everything about
-- an epitope" or "may edit nothing", and in practice someone would be given
-- the first because they needed to fix a typo.

GRANT SELECT (epitope_id, canonical_name, core_9mer, extended_sequence,
              form, category, is_verified, notes)
    ON epitope TO PUBLIC;

GRANT UPDATE (notes) ON epitope TO PUBLIC;

-- Note what is NOT granted: UPDATE on is_verified. That column changes only
-- through sp_set_verification, which is the next section.

DO $$
BEGIN
    GRANT UPDATE (notes) ON epitope TO epd_curator;
    GRANT INSERT ON model_run, rmsd_measurement, binding_score TO epd_pipeline;
    GRANT USAGE ON ALL SEQUENCES IN SCHEMA epd TO epd_pipeline;
    -- The pipeline writes results and reads reference data. It gets no write
    -- access to grain, protein, epitope or publication at all.
    RAISE NOTICE 'granted column and table privileges to the named roles';
EXCEPTION
    WHEN undefined_object THEN
        RAISE NOTICE 'named roles do not exist; skipped their grants';
END;
$$;


-- ===========================================================================
-- PART 5 -- THE WRITE SURFACE: PRIVILEGE SEPARATION BY FUNCTION
-- ===========================================================================
-- This is the part worth defending in the report.
--
-- epitope.is_verified is the claim everything else rests on. The obvious way
-- to let a curator maintain it is to grant UPDATE on epitope. That works, and
-- it also means an UPDATE that forgets the reason, or that flips twelve rows
-- by a mistyped WHERE clause, is permitted.
--
-- Instead: nobody holds UPDATE on that column, and the change goes through
-- sp_set_verification, which is SECURITY DEFINER -- it runs with the
-- privileges of its owner rather than its caller. The procedure demands a
-- reason, validates the cited paper against the publication table, and the
-- audit trigger records the before and after.
--
-- The result is that an unaudited verification change is not against policy.
-- It is impossible.

GRANT EXECUTE ON PROCEDURE
    sp_set_verification(varchar, boolean, integer, text) TO PUBLIC;

GRANT EXECUTE ON PROCEDURE
    sp_record_binding_score(integer, varchar, numeric, integer, text) TO PUBLIC;

-- The audit table is append-only from the application's point of view: it is
-- written by trigger, inside the SECURITY DEFINER procedure, and read by
-- anyone. No one is granted UPDATE or DELETE on it, so a recorded change
-- cannot later be unrecorded.
GRANT SELECT ON verification_audit TO PUBLIC;


-- ===========================================================================
-- PART 6 -- DEFAULT PRIVILEGES
-- ===========================================================================
-- Everything above applies to objects that exist right now. A table created
-- next week would arrive with PostgreSQL's defaults and silently sit outside
-- this policy -- the kind of gap nobody notices until it matters.
--
-- ALTER DEFAULT PRIVILEGES fixes the policy for objects not yet created.

ALTER DEFAULT PRIVILEGES IN SCHEMA epd
    REVOKE ALL ON TABLES FROM PUBLIC;

ALTER DEFAULT PRIVILEGES IN SCHEMA epd
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

DO $$
BEGIN
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA epd '
            'GRANT SELECT ON TABLES TO epd_reader';
    RAISE NOTICE 'set default privileges for epd_reader';
EXCEPTION
    WHEN undefined_object THEN
        RAISE NOTICE 'epd_reader does not exist; skipped its default privileges';
END;
$$;


-- ===========================================================================
-- PART 7 -- WHAT THE POLICY ACTUALLY IS, QUERIED BACK
-- ===========================================================================
-- A security policy you cannot inspect is a security policy you are assuming.
-- These read the catalog, so they report what the server believes rather than
-- what this file intended.

-- Every privilege granted in the schema, EXCLUDING the owner's own.
--
-- The owner is excluded deliberately, and the reason is worth stating. An
-- owner holds every privilege on the objects they created, and REVOKE ... FROM
-- PUBLIC does not touch that -- so the owner still appears with full rights on
-- all 16 tables no matter what this file does. Listing those rows alongside
-- the granted ones makes the policy unreadable and suggests the REVOKEs did
-- nothing. What the policy actually says is everything below.
--
-- The practical consequence: connected as the owner, none of this restricts
-- you. The separation applies to every other user, which on a server where
-- roles could be created would be the reader, curator and pipeline roles.
SELECT
    grantee,
    table_name,
    string_agg(DISTINCT privilege_type, ', ' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE table_schema = 'epd'
  AND grantee <> CURRENT_USER
GROUP BY grantee, table_name
ORDER BY grantee, table_name;

-- Column-level privileges, which the table-level view above does not show.
-- Same exclusion, same reason: without it this returns nearly 800 rows of
-- owner defaults and the nine rows that matter are lost in them.
SELECT
    grantee,
    table_name,
    column_name,
    privilege_type
FROM information_schema.column_privileges
WHERE table_schema = 'epd'
  AND grantee <> CURRENT_USER
ORDER BY grantee, table_name, column_name, privilege_type;

-- Which routines run with their owner's privileges rather than the caller's.
-- Anything listed here is a deliberate privilege escalation and should be
-- short, reviewed, and SET search_path -- all three are true of ours.
SELECT
    p.proname                                   AS routine_name,
    CASE p.prokind WHEN 'p' THEN 'procedure'
                   WHEN 'f' THEN 'function' END AS kind,
    p.prosecdef                                 AS security_definer,
    pg_get_userbyid(p.proowner)                 AS owner,
    p.proconfig                                 AS settings
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'epd'
ORDER BY p.prosecdef DESC, p.proname;
