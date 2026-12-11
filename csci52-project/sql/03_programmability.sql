-- Contributors: Sarah Foster (sole author, all sections)
--
-- ImmunoLabs -- Epitope Provenance Database (EPD)
-- CSCI 52 final project.
--
-- 03_programmability.sql -- views, functions, triggers and transactions.
--
-- Run after 01_schema.sql and 02_data.sql.
--
-- What this file is for
-- ---------------------
-- 01_schema.sql states every rule it can as a CHECK constraint. Three kinds of
-- rule cannot be stated that way, and they are the three reasons this file
-- exists:
--
--   1. A CHECK may only read columns of its own row. Rules that compare two
--      TABLES need a trigger. ("The epitope's core must occur inside the
--      crystal's peptide chain" is such a rule.)
--   2. A rule about WHO may do something, rather than what may be stored,
--      needs a function that runs with its own privileges.
--   3. A rule about history -- "record what this value used to be" -- needs
--      something that fires on the change itself.
--
-- Everything here is re-runnable: CREATE OR REPLACE throughout, and the
-- triggers are dropped before being recreated.

SET search_path TO epd, public;


-- ===========================================================================
-- PART 1 -- VIEWS
-- ===========================================================================
-- Each view answers a question that would otherwise be retyped as a join
-- every time, and three of them answer questions the flat CSVs could not be
-- asked at all.


-- ---------------------------------------------------------------------------
-- v_epitope_provenance -- the headline view.
-- ---------------------------------------------------------------------------
-- Walks the whole spine in one row per epitope:
--     protein_family -> grain -> protein -> epitope
-- plus its receptor and its citations.
--
-- This is the view that justifies dropping source_grain from epitope. The CSV
-- carried a grain name on every peptide row and said "wheat" on 12 of them,
-- which matches neither 'bread wheat' nor 'durum wheat'. Here the grain is
-- REACHED rather than stored, so it cannot disagree with itself -- and the
-- answer comes back as the real species.
--
-- Demonstrates: five-table join, LEFT JOIN, correlated subquery, aggregate
-- subquery in the SELECT list.
CREATE OR REPLACE VIEW v_epitope_provenance AS
SELECT
    e.epitope_id,
    e.canonical_name,
    e.core_9mer,
    e.extended_sequence,
    e.form,
    e.category,
    e.is_immunodominant,
    e.is_verified,
    g.common_name   AS grain,
    g.species,
    g.status        AS grain_status,
    g.confidence    AS status_confidence,
    pf.family_name,
    pf.is_prolamin,
    p.accession     AS source_accession,
    p.protein_name,
    e.range_start,
    e.range_end,
    -- The receptor that presents it. An epitope may in principle be presented
    -- by more than one allele, so this is aggregated rather than joined flat.
    (SELECT string_agg(a.allele_name, ', ' ORDER BY a.allele_name)
       FROM epitope_restriction er
       JOIN hla_allele a ON a.allele_id = er.allele_id
      WHERE er.epitope_id = e.epitope_id)            AS presented_by,
    -- How many papers this claim rests on, and which. In the source file both
    -- of these lived in one semicolon-separated cell.
    (SELECT count(*)
       FROM epitope_publication ep
      WHERE ep.epitope_id = e.epitope_id)            AS n_citations,
    (SELECT string_agg(ep.pmid::text, '; ' ORDER BY ep.pmid)
       FROM epitope_publication ep
      WHERE ep.epitope_id = e.epitope_id)            AS cited_pmids
FROM epitope e
JOIN protein        p  ON p.accession  = e.source_accession
JOIN grain          g  ON g.grain_id   = p.grain_id
JOIN protein_family pf ON pf.family_id = p.family_id;

COMMENT ON VIEW v_epitope_provenance IS
    'One row per epitope with its grain, protein, family, receptor and '
    'citations. The grain is reached through the accession, never stored.';


-- ---------------------------------------------------------------------------
-- v_grain_coverage -- how much proteome data each grain actually has.
-- ---------------------------------------------------------------------------
-- Replaces proteome_summary.csv, which was deliberately NOT loaded: every
-- column in it is derivable by GROUP BY, and a stored count is a number that
-- can drift from the rows it counts.
--
-- The LEFT JOIN is the whole point. Two of the 16 grains -- teff and pearl
-- millet -- returned no UniProt entries at all. An inner join would hide
-- exactly the two rows that represent the known gap in the data, and the
-- result would look complete. Reporting the gap is the honest form.
--
-- Demonstrates: LEFT JOIN, GROUP BY, aggregate functions, HAVING-free
-- filtering via a derived column.
CREATE OR REPLACE VIEW v_grain_coverage AS
SELECT
    g.grain_id,
    g.common_name,
    g.species,
    g.status,
    pf.family_name,
    count(p.accession)                              AS n_proteins,
    count(*) FILTER (WHERE p.is_reviewed)           AS n_reviewed,
    round(avg(p.seq_length))                        AS mean_length,
    min(p.seq_length)                               AS shortest,
    max(p.seq_length)                               AS longest,
    (count(p.accession) = 0)                        AS has_no_coverage,
    -- How settled the toxicity call is. Appended rather than placed beside
    -- status, because CREATE OR REPLACE VIEW may only add columns at the end
    -- -- inserting one mid-list would need a DROP, and that would take the
    -- view's grants with it.
    --
    -- It belongs in the view at all because the views are the read surface:
    -- 04_security.sql revokes SELECT on the base tables, so a column missing
    -- here is a column a reader cannot reach by any route. Oat is the row
    -- that needs it -- 'contested' is the whole reason that enum value exists.
    g.confidence
FROM grain g
JOIN protein_family pf ON pf.family_id = g.family_id
LEFT JOIN protein p    ON p.grain_id   = g.grain_id
GROUP BY g.grain_id, g.common_name, g.species, g.status, g.confidence,
         pf.family_name;

COMMENT ON VIEW v_grain_coverage IS
    'Proteome coverage per grain. LEFT JOIN so the two grains with no data '
    'still appear -- the coverage gap is reported, not hidden.';


-- ---------------------------------------------------------------------------
-- v_model_accuracy -- how well each modeling run reproduced the crystal.
-- ---------------------------------------------------------------------------
-- The headline number of the whole research project is core RMSD: how far the
-- predicted binding core sits from the experimentally determined one, in
-- angstroms. Lower is closer.
--
-- Demonstrates: GROUP BY over a join, aggregate functions, and a scalar
-- subquery used as a constant.
CREATE OR REPLACE VIEW v_model_accuracy AS
SELECT
    mr.run_id,
    t.tool_name,
    t.tool_version,
    mr.epitope_id,
    mr.condition_label,
    mr.template_pdb,
    mr.binary_only,
    mr.n_templates,
    count(rm.measurement_id)        AS n_measurements,
    round(min(rm.core_rmsd_a), 3)   AS core_rmsd_best,
    round(max(rm.core_rmsd_a), 3)   AS core_rmsd_worst,
    round(avg(rm.core_rmsd_a), 3)   AS core_rmsd_mean,
    round(avg(rm.peptide_rmsd_a), 3) AS peptide_rmsd_mean,
    min(rm.shared_run_len)          AS shared_run_len
FROM model_run mr
JOIN software_tool t      ON t.tool_id = mr.tool_id
LEFT JOIN rmsd_measurement rm ON rm.run_id = mr.run_id
GROUP BY mr.run_id, t.tool_name, t.tool_version, mr.epitope_id,
         mr.condition_label, mr.template_pdb, mr.binary_only, mr.n_templates;

COMMENT ON VIEW v_model_accuracy IS
    'Per-run modeling accuracy in angstroms. Core RMSD is the headline number.';


-- ---------------------------------------------------------------------------
-- v_circular_validation -- the view the flat files could not produce.
-- ---------------------------------------------------------------------------
-- A homology model is built FROM a template. If the structure you are
-- validating against is itself in the tool's template library, the tool can
-- reproduce it by copying rather than predicting, and the accuracy number
-- that comes back is meaningless -- while looking excellent.
--
-- That is exactly what happened here: 1S9V, the validation structure, is one
-- of PANDORA's 136 templates. The run with nothing withheld scored 0.16-0.23
-- angstroms, BELOW the 0.24 angstrom floor set by two copies of the same
-- crystal disagreeing with each other. A model cannot legitimately beat the
-- experiment's own noise.
--
-- This view flags it mechanically, per run, by asking whether the run's
-- template is in the library of the tool that ran it.
--
-- Demonstrates: EXISTS subquery, nested subquery in the SELECT list, CASE.
CREATE OR REPLACE VIEW v_circular_validation AS
SELECT
    mr.run_id,
    t.tool_name,
    mr.condition_label,
    mr.template_pdb,
    round(min(rm.core_rmsd_a), 3) AS core_rmsd_best,
    -- The within-crystal noise floor: how far two copies of the same complex
    -- in the same crystal sit from each other. Nothing predicted should beat
    -- this. Computed from the data rather than written in as 0.24.
    (SELECT round(min(b.core_rmsd_a), 3)
       FROM rmsd_measurement b
      WHERE b.mobile_pdb IS NOT NULL
        AND b.mobile_pdb = b.target_pdb)            AS within_crystal_floor,
    EXISTS (
        SELECT 1
          FROM tool_template tt
         WHERE tt.tool_id = mr.tool_id
           AND tt.pdb_id  = mr.template_pdb
    )                                               AS template_in_own_library,
    CASE
        WHEN min(rm.core_rmsd_a) < (SELECT min(b.core_rmsd_a)
                                      FROM rmsd_measurement b
                                     WHERE b.mobile_pdb IS NOT NULL
                                       AND b.mobile_pdb = b.target_pdb)
            THEN 'CIRCULAR -- beats the experiment''s own noise floor'
        ELSE 'honest'
    END                                             AS verdict
FROM model_run mr
JOIN software_tool t          ON t.tool_id = mr.tool_id
LEFT JOIN rmsd_measurement rm ON rm.run_id = mr.run_id
GROUP BY mr.run_id, t.tool_name, mr.tool_id, mr.condition_label, mr.template_pdb;

COMMENT ON VIEW v_circular_validation IS
    'Flags modeling runs whose template sits in the tool''s own library, and '
    'runs whose accuracy beats the within-crystal noise floor. Both are the '
    'signature of copying rather than predicting.';


-- ---------------------------------------------------------------------------
-- v_toxic_vs_safe -- the research question, as a query.
-- ---------------------------------------------------------------------------
-- Do the grains with characterized epitopes line up with the grains that are
-- actually toxic? This is the comparison the whole project exists to make.
--
-- Demonstrates: aggregate over a three-table join, ORDER BY on an enum.
CREATE OR REPLACE VIEW v_toxic_vs_safe AS
SELECT
    g.status,
    count(DISTINCT g.grain_id)                      AS n_grains,
    count(DISTINCT p.accession)                     AS n_proteins,
    count(DISTINCT e.epitope_id)                    AS n_epitopes,
    count(DISTINCT e.epitope_id)
        FILTER (WHERE e.is_immunodominant)          AS n_immunodominant,
    string_agg(DISTINCT g.common_name, ', ' ORDER BY g.common_name) AS grains
FROM grain g
LEFT JOIN protein p ON p.grain_id       = g.grain_id
LEFT JOIN epitope e ON e.source_accession = p.accession
GROUP BY g.status
ORDER BY g.status;

COMMENT ON VIEW v_toxic_vs_safe IS
    'Epitope counts by celiac toxicity status. The project''s central comparison.';


-- ===========================================================================
-- PART 2 -- USER-DEFINED FUNCTIONS
-- ===========================================================================


-- ---------------------------------------------------------------------------
-- fn_deamidation_sites -- count the Q->E changes between two peptides.
-- ---------------------------------------------------------------------------
-- The chemistry this database is about, in one function. Tissue
-- transglutaminase converts specific glutamines (Q) to glutamates (E). That
-- single change is what turns a harmless gluten peptide into one the DQ2.5
-- groove binds tightly, because E is negatively charged and the groove's
-- pockets prefer it.
--
-- Returns -1 when the two sequences are not the same length, which means they
-- are not a native/deamidated pair at all and comparing them position by
-- position would produce a plausible-looking but meaningless count.
--
-- Demonstrates: scalar UDF, PL/pgSQL, loop, IMMUTABLE optimization hint.
CREATE OR REPLACE FUNCTION fn_deamidation_sites(
    native_seq     text,
    deamidated_seq text
) RETURNS integer
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    i      integer;
    sites  integer := 0;
BEGIN
    IF native_seq IS NULL OR deamidated_seq IS NULL THEN
        RETURN NULL;
    END IF;

    IF length(native_seq) <> length(deamidated_seq) THEN
        RETURN -1;
    END IF;

    FOR i IN 1 .. length(native_seq) LOOP
        IF substr(native_seq, i, 1) = 'Q'
           AND substr(deamidated_seq, i, 1) = 'E' THEN
            sites := sites + 1;
        END IF;
    END LOOP;

    RETURN sites;
END;
$$;

COMMENT ON FUNCTION fn_deamidation_sites(text, text) IS
    'Number of positions where a Q in the native peptide is an E in the '
    'deamidated one. Returns -1 if the lengths differ (not a real pair).';


-- ---------------------------------------------------------------------------
-- fn_epitope_pair -- find an epitope's native or deamidated partner.
-- ---------------------------------------------------------------------------
-- The panel is built in pairs: E01 is the deamidated form, N01 the native one,
-- and the pair is what isolates the effect of deamidation. The pairing is not
-- stored as a column, because it is derivable: two rows pair when they cover
-- the same range of the same protein in opposite forms.
--
-- Demonstrates: UDF returning a table, query inside a function.
CREATE OR REPLACE FUNCTION fn_epitope_pair(p_epitope_id varchar(4))
RETURNS TABLE (
    partner_id        varchar(4),
    partner_name      varchar(40),
    partner_form      peptide_form,
    partner_sequence  text,
    deamidation_sites integer
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        partner.epitope_id,
        partner.canonical_name,
        partner.form,
        partner.extended_sequence::text,
        CASE
            WHEN this.form = 'native'
                THEN fn_deamidation_sites(this.extended_sequence::text,
                                          partner.extended_sequence::text)
            ELSE fn_deamidation_sites(partner.extended_sequence::text,
                                      this.extended_sequence::text)
        END
    FROM epitope this
    JOIN epitope partner
      ON  partner.source_accession = this.source_accession
      AND partner.range_start      = this.range_start
      AND partner.range_end        = this.range_end
      AND partner.form            <> this.form
    WHERE this.epitope_id = p_epitope_id;
$$;

COMMENT ON FUNCTION fn_epitope_pair(varchar) IS
    'The native or deamidated partner of an epitope, found by shared protein '
    'and range rather than by a stored pairing column.';


-- ---------------------------------------------------------------------------
-- fn_panel_summary -- one-line status of the whole panel.
-- ---------------------------------------------------------------------------
-- Demonstrates: UDF returning a composite row, scalar subqueries.
CREATE OR REPLACE FUNCTION fn_panel_summary()
RETURNS TABLE (
    n_grains         bigint,
    n_toxic_grains   bigint,
    n_proteins       bigint,
    n_epitopes       bigint,
    n_verified       bigint,
    n_structures     bigint,
    n_measurements   bigint,
    best_core_rmsd   numeric
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        (SELECT count(*) FROM grain),
        (SELECT count(*) FROM grain WHERE status = 'toxic'),
        (SELECT count(*) FROM protein),
        (SELECT count(*) FROM epitope),
        (SELECT count(*) FROM epitope WHERE is_verified),
        (SELECT count(*) FROM structure),
        (SELECT count(*) FROM rmsd_measurement),
        (SELECT round(min(core_rmsd_a), 3) FROM rmsd_measurement
          WHERE run_id IS NOT NULL);
$$;

COMMENT ON FUNCTION fn_panel_summary() IS
    'One row describing the current contents of the database.';


-- ===========================================================================
-- PART 3 -- TRIGGERS
-- ===========================================================================
-- Three rules that a CHECK constraint cannot express, because each one reads
-- a table other than the row being written.


-- ---------------------------------------------------------------------------
-- TRIGGER 1 -- the licensing rule.
-- ---------------------------------------------------------------------------
-- One structure predictor's terms of service forbid its output being fed to a
-- binding-affinity predictor. In the research code this rule is a single
-- assertion, modeling.assert_scorable(), which only protects the one code path
-- that remembers to call it. Here it is enforced by the database itself, so
-- there is no path around it -- including a hand-typed INSERT at the psql
-- prompt months from now.
--
-- The rule reads software_tool through model_run, two tables away from the row
-- being inserted, which is precisely why it cannot be a CHECK.
CREATE OR REPLACE FUNCTION trg_binding_score_license()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    modeling_tool   software_tool%ROWTYPE;
BEGIN
    SELECT t.* INTO modeling_tool
      FROM model_run mr
      JOIN software_tool t ON t.tool_id = mr.tool_id
     WHERE mr.run_id = NEW.run_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'binding_score references run_id %, which does not exist',
            NEW.run_id;
    END IF;

    IF NOT modeling_tool.output_is_scorable THEN
        RAISE EXCEPTION
            'run % was modeled with % %, whose output may not be scored: %',
            NEW.run_id, modeling_tool.tool_name, modeling_tool.tool_version,
            coalesce(modeling_tool.license_note, 'no reason recorded')
            USING ERRCODE = 'integrity_constraint_violation',
                  HINT = 'Model this peptide with a tool whose '
                         'output_is_scorable is true, then score that model.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS binding_score_license_check ON binding_score;
CREATE TRIGGER binding_score_license_check
    BEFORE INSERT OR UPDATE ON binding_score
    FOR EACH ROW EXECUTE FUNCTION trg_binding_score_license();

COMMENT ON FUNCTION trg_binding_score_license() IS
    'Rejects a binding score attached to a model whose modeling tool is '
    'licensed against being scored.';


-- ---------------------------------------------------------------------------
-- TRIGGER 2 -- the epitope core must really be in the crystal's peptide.
-- ---------------------------------------------------------------------------
-- A peptide chain in a crystal structure is NOT the same string as the
-- epitope's extended_sequence, and confusing the two is an easy mistake:
-- crystallographers soak in whatever peptide they chose. Checked across all
-- seven target structures, none of the seven match. 1S9V's is shorter at both
-- ends, 2NNA's is longer, 4OZF's opens with an alanine found in no gliadin
-- gene at all.
--
-- What IS true of all seven, and is therefore the real relationship, is that
-- the epitope's nine-residue core occurs INSIDE the crystal peptide. That is
-- the rule worth enforcing, and it reads epitope from a row being written to
-- structure_chain -- a cross-table rule, so a trigger.
CREATE OR REPLACE FUNCTION trg_structure_chain_core()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    the_core  text;
BEGIN
    -- Only peptide chains that claim an epitope, and only when we have a
    -- sequence to check against.
    IF NEW.epitope_id IS NULL OR NEW.sequence IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT core_9mer INTO the_core
      FROM epitope
     WHERE epitope_id = NEW.epitope_id;

    -- A context peptide spanning several epitopes has no single core; there
    -- is nothing to check, and that is a legitimate state.
    IF the_core IS NULL THEN
        RETURN NEW;
    END IF;

    IF position(the_core IN NEW.sequence::text) = 0 THEN
        RAISE EXCEPTION
            'chain % of % is labeled epitope % but its sequence % does not '
            'contain that epitope''s core %',
            NEW.chain_letter, NEW.pdb_id, NEW.epitope_id, NEW.sequence, the_core
            USING ERRCODE = 'integrity_constraint_violation',
                  HINT = 'Identify the epitope from the deposited sequence, '
                         'not from the structure summary text or the chain letter.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS structure_chain_core_check ON structure_chain;
CREATE TRIGGER structure_chain_core_check
    BEFORE INSERT OR UPDATE ON structure_chain
    FOR EACH ROW EXECUTE FUNCTION trg_structure_chain_core();

COMMENT ON FUNCTION trg_structure_chain_core() IS
    'A peptide chain labeled with an epitope must actually contain that '
    'epitope''s nine-residue core.';


-- ---------------------------------------------------------------------------
-- TRIGGER 3 -- the verification audit.
-- ---------------------------------------------------------------------------
-- epitope.is_verified is the single most load-bearing claim in the database:
-- it says this row has been checked against the literature and against the
-- gene. It is also the easiest value to flip by accident with a careless
-- UPDATE.
--
-- So changes to it are RECORDED rather than overwritten, with who, when, and
-- -- through sp_set_verification below -- the paper the change rested on.
-- This is the one table nothing inserts into by hand.
CREATE OR REPLACE FUNCTION trg_epitope_verification_audit()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    -- Only an actual change is worth a row. An UPDATE that sets the value to
    -- what it already was is noise, and the audit table's own constraint
    -- rejects it anyway.
    IF NEW.is_verified IS DISTINCT FROM OLD.is_verified THEN
        INSERT INTO verification_audit
            (epitope_id, old_verified, new_verified, evidence_pmid, reason)
        VALUES
            (NEW.epitope_id, OLD.is_verified, NEW.is_verified,
             -- current_setting with the second argument true returns NULL
             -- rather than erroring when the setting was never set, which is
             -- what happens on a plain UPDATE outside sp_set_verification.
             nullif(current_setting('epd.evidence_pmid', true), '')::integer,
             coalesce(nullif(current_setting('epd.change_reason', true), ''),
                      'direct UPDATE; no reason recorded'));
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS epitope_verification_audit ON epitope;
CREATE TRIGGER epitope_verification_audit
    AFTER UPDATE OF is_verified ON epitope
    FOR EACH ROW EXECUTE FUNCTION trg_epitope_verification_audit();

COMMENT ON FUNCTION trg_epitope_verification_audit() IS
    'Writes a verification_audit row whenever epitope.is_verified changes.';


-- ===========================================================================
-- PART 4 -- STORED PROCEDURE
-- ===========================================================================


-- ---------------------------------------------------------------------------
-- sp_set_verification -- the supported way to change a verification status.
-- ---------------------------------------------------------------------------
-- A verification status should never change without a reason, and ideally not
-- without a paper. A bare UPDATE can give neither. This procedure takes both,
-- puts them where the audit trigger will find them, and makes the change.
--
-- It is SECURITY DEFINER, which means it runs with the privileges of the user
-- who created it rather than the user calling it. That is what lets
-- 04_security.sql revoke UPDATE on epitope from everyone while still allowing
-- a verification change -- through this one path, which always writes the
-- audit row.
--
-- Demonstrates: stored procedure, SECURITY DEFINER, transaction control,
-- exception handling, parameter validation.
CREATE OR REPLACE PROCEDURE sp_set_verification(
    p_epitope_id    varchar(4),
    p_verified      boolean,
    p_evidence_pmid integer DEFAULT NULL,
    p_reason        text    DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = epd, public
AS $$
DECLARE
    current_state boolean;
BEGIN
    IF p_reason IS NULL OR btrim(p_reason) = '' THEN
        RAISE EXCEPTION 'a verification change must state a reason'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    SELECT is_verified INTO current_state
      FROM epitope
     WHERE epitope_id = p_epitope_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'no epitope %', p_epitope_id
            USING ERRCODE = 'no_data_found';
    END IF;

    IF current_state = p_verified THEN
        RAISE NOTICE 'epitope % is already %, nothing changed',
            p_epitope_id, p_verified;
        RETURN;
    END IF;

    -- A paper cited as evidence has to be one on file. The foreign key on
    -- verification_audit would catch this too, but failing here names the
    -- problem in terms of the call rather than of the audit table.
    IF p_evidence_pmid IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM publication WHERE pmid = p_evidence_pmid) THEN
        RAISE EXCEPTION
            'pmid % is not in publication; add the paper before citing it',
            p_evidence_pmid
            USING ERRCODE = 'foreign_key_violation',
                  HINT = 'This is failure class 1: a citation that resolves to '
                         'a real paper is not the same as the right paper.';
    END IF;

    -- Hand the evidence to the audit trigger. set_config with is_local => true
    -- scopes these to the current transaction, so they cannot leak into an
    -- unrelated later change in the same session.
    PERFORM set_config('epd.evidence_pmid',
                       coalesce(p_evidence_pmid::text, ''), true);
    PERFORM set_config('epd.change_reason', p_reason, true);

    UPDATE epitope
       SET is_verified = p_verified
     WHERE epitope_id = p_epitope_id;

    RAISE NOTICE 'epitope %: is_verified % -> %, recorded in verification_audit',
        p_epitope_id, current_state, p_verified;
END;
$$;

COMMENT ON PROCEDURE sp_set_verification(varchar, boolean, integer, text) IS
    'The only supported way to change epitope.is_verified. Requires a reason, '
    'validates the cited paper, and always leaves an audit row.';


-- ---------------------------------------------------------------------------
-- sp_record_binding_score -- an insert that respects the licensing rule.
-- ---------------------------------------------------------------------------
-- Takes tool NAMES rather than ids, so a caller does not have to look up
-- surrogate keys by hand, and wraps the insert so the licensing trigger's
-- error arrives with the context of what was attempted.
CREATE OR REPLACE PROCEDURE sp_record_binding_score(
    p_run_id      integer,
    p_tool_name   varchar(60),
    p_delta_g     numeric,
    p_n_contacts  integer DEFAULT NULL,
    p_notes       text    DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_tool_id integer;
BEGIN
    SELECT tool_id INTO v_tool_id
      FROM software_tool
     WHERE tool_name = p_tool_name
       AND role = 'interface_scoring'
     ORDER BY tool_version DESC
     LIMIT 1;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'no interface-scoring tool named %', p_tool_name
            USING ERRCODE = 'no_data_found';
    END IF;

    INSERT INTO binding_score (run_id, tool_id, delta_g_kcal_mol,
                               n_contacts, notes)
    VALUES (p_run_id, v_tool_id, p_delta_g, p_n_contacts, p_notes);

    RAISE NOTICE 'recorded % kcal/mol for run % scored by %',
        p_delta_g, p_run_id, p_tool_name;
END;
$$;

COMMENT ON PROCEDURE sp_record_binding_score(integer, varchar, numeric, integer, text) IS
    'Records a binding score by tool name. The licensing trigger still applies.';
