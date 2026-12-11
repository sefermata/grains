-- Contributors: Sarah Foster (sole author, all sections)
--
-- ImmunoLabs -- Epitope Provenance Database (EPD)
-- CSCI 52 final project.
--
-- 05_queries.sql -- the demonstration script.
--
-- Run after 01 through 04. Running the whole file prints the full
-- demonstration in order; it makes no permanent change to the data, because
-- the one section that writes rolls itself back.
--
-- To run a single section at the psql prompt, copy the statement under its
-- heading. The headings are numbered so they can be referred to in the demo.
--
-- The script runs a section at a time. Within a section each query prints,
-- then its results, then an explanation of what just happened; at the end of
-- the section it waits for Enter. That is seven pauses rather than one per
-- query, which would be twenty-nine. \set ECHO queries below is what makes
-- the SQL itself appear rather than only its output.
--
-- To run it straight through without stopping -- for a quick check, or to
-- capture the whole output to a file -- feed it blank lines:
--
--     yes '' | psql -f sql/05_queries.sql
--     yes '' | psql -f sql/05_queries.sql 2>&1 | tee demo_output.txt
--
-- Without that, a non-interactive run stops at the first pause.

SET search_path TO epd, public;

-- Print each query before its results, so the demonstration shows the SQL
-- and not only the output. 'queries' echoes statements sent to the server;
-- it does not echo the \echo and \prompt lines themselves.
\set ECHO queries

\echo
\echo ====================================================================
\echo  ImmunoLabs EPD -- demonstration
\echo ====================================================================


-- ###########################################################################
-- SECTION 1 -- WHAT IS IN THE DATABASE
-- ###########################################################################

\echo
\echo --- 1.1  Panel summary (user-defined function returning a row) ---
SELECT * FROM fn_panel_summary();

\echo
\echo


\echo
\echo --- 1.2  The central comparison: toxic vs safe grains ---
-- The research question as a single query. If the epitope evidence lines up
-- with the clinical toxicity, the toxic row should carry essentially all the
-- epitopes and the safe row almost none.
SELECT * FROM v_toxic_vs_safe;

\echo
\echo   The research question as a single query. If the epitope evidence
\echo   lines up with the clinical toxicity, the toxic row should carry
\echo   essentially all the epitopes and the safe row almost none.
\echo


\echo
\echo --- 1.3  Proteome coverage, including the grains with none ---
-- LEFT JOIN: teff and pearl millet returned no UniProt entries. An inner join
-- would silently drop them and the coverage would look complete.
SELECT common_name, species, status, n_proteins, n_reviewed, mean_length
FROM v_grain_coverage
ORDER BY n_proteins DESC, common_name;

\echo
\echo   LEFT JOIN: teff and pearl millet returned no UniProt entries. An
\echo   inner join would silently drop them and the coverage would look
\echo   complete.
\echo

\echo
\echo --- 1.4  ...and the gap stated on its own ---
SELECT common_name, species, family_name
FROM v_grain_coverage
WHERE has_no_coverage
ORDER BY common_name;

\echo
\echo   ==> Next:  SECTION 2 -- JOINS
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 2 -- JOINS
-- ###########################################################################

\echo
\echo --- 2.1  Five-table join: epitope to its grain through the accession ---
-- epitope -> protein -> grain -> protein_family, plus the receptor bridge.
-- Note there is no grain_id on epitope: the grain is REACHED, not stored.
SELECT
    e.epitope_id,
    e.canonical_name,
    e.core_9mer,
    g.common_name   AS grain,
    g.status,
    pf.family_name,
    a.allele_name   AS presented_by
FROM epitope e
JOIN protein             p  ON p.accession  = e.source_accession
JOIN grain               g  ON g.grain_id   = p.grain_id
JOIN protein_family      pf ON pf.family_id = p.family_id
JOIN epitope_restriction er ON er.epitope_id = e.epitope_id
JOIN hla_allele          a  ON a.allele_id   = er.allele_id
ORDER BY g.status, e.epitope_id;

\echo
\echo   epitope -> protein -> grain -> protein_family, plus the receptor
\echo   bridge. Note there is no grain_id on epitope: the grain is REACHED,
\echo   not stored.
\echo


\echo
\echo --- 2.2  Self-join: each epitope beside its native/deamidated partner ---
-- The pairing is derived, not stored: two rows pair when they cover the same
-- range of the same protein in opposite forms. fn_deamidation_sites counts
-- the Q->E changes between them, which is the chemistry the project is about.
SELECT
    d.epitope_id                       AS deamidated,
    d.extended_sequence                AS deamidated_seq,
    n.epitope_id                       AS native,
    n.extended_sequence                AS native_seq,
    fn_deamidation_sites(n.extended_sequence::text,
                         d.extended_sequence::text) AS q_to_e_sites
FROM epitope d
JOIN epitope n
  ON  n.source_accession = d.source_accession
  AND n.range_start      = d.range_start
  AND n.range_end        = d.range_end
  AND n.form             = 'native'
WHERE d.form = 'deamidated'
ORDER BY d.epitope_id;

\echo
\echo   The pairing is derived, not stored: two rows pair when they cover
\echo   the same range of the same protein in opposite forms.
\echo   fn_deamidation_sites counts the Q->E changes between them, which is
\echo   the chemistry the project is about.
\echo


\echo
\echo --- 2.3  The same thing through the UDF, for one epitope ---
SELECT * FROM fn_epitope_pair('E01');

\echo
\echo


\echo
\echo --- 2.4  LEFT JOIN: every structure and its chains, including unchained ---
SELECT
    s.pdb_id,
    s.has_tcr,
    s.resolution_a,
    sc.chain_letter,
    sc.role,
    sc.epitope_id,
    sc.sequence
FROM structure s
LEFT JOIN structure_chain sc ON sc.pdb_id = s.pdb_id
ORDER BY s.pdb_id, sc.chain_letter;

\echo
\echo   ==> Next:  SECTION 3 -- SUBQUERIES
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 3 -- SUBQUERIES
-- ###########################################################################

\echo
\echo --- 3.1  Correlated subquery: citation count per epitope ---
-- In the CSV these lived in one semicolon-separated cell -- the first-normal-
-- form violation the normalization write-up uses as its example.
SELECT
    e.epitope_id,
    e.canonical_name,
    (SELECT count(*) FROM epitope_publication ep
      WHERE ep.epitope_id = e.epitope_id)                 AS n_citations,
    (SELECT string_agg(ep.pmid::text, '; ' ORDER BY ep.pmid)
       FROM epitope_publication ep
      WHERE ep.epitope_id = e.epitope_id)                 AS pmids
FROM epitope e
ORDER BY n_citations DESC, e.epitope_id;

\echo
\echo   In the CSV these lived in one semicolon-separated cell -- the
\echo   first-normal- form violation the normalization write-up uses as its
\echo   example.
\echo


\echo
\echo --- 3.2  IN with a subquery: epitopes from grains that are toxic ---
SELECT epitope_id, canonical_name, core_9mer
FROM epitope
WHERE source_accession IN (
    SELECT accession
    FROM protein
    WHERE grain_id IN (
        SELECT grain_id FROM grain WHERE status = 'toxic'
    )
)
ORDER BY epitope_id;

\echo
\echo


\echo
\echo --- 3.3  NESTED subquery, three deep: proteins from grains whose family

\echo
\echo
\echo ---      is a prolamin and which carry at least one verified epitope ---
SELECT common_name, species, status
FROM grain
WHERE family_id IN (
    SELECT family_id
    FROM protein_family
    WHERE is_prolamin
      AND family_id IN (
          SELECT p.family_id
          FROM protein p
          WHERE p.accession IN (
              SELECT source_accession FROM epitope WHERE is_verified
          )
      )
)
ORDER BY status, common_name;

\echo
\echo


\echo
\echo --- 3.4  EXISTS: structures in the PANDORA template library ---
-- This is the circularity check. A structure used to VALIDATE a prediction
-- must not be one the predictor can copy from.
SELECT
    s.pdb_id,
    s.has_tcr,
    s.notes
FROM structure s
WHERE EXISTS (
    SELECT 1
    FROM tool_template tt
    JOIN software_tool t ON t.tool_id = tt.tool_id
    WHERE tt.pdb_id = s.pdb_id
      AND t.tool_name = 'PANDORA'
)
ORDER BY s.pdb_id;

\echo
\echo   This is the circularity check. A structure used to VALIDATE a
\echo   prediction must not be one the predictor can copy from.
\echo


\echo
\echo --- 3.5  Scalar subquery as a yardstick: every run against the floor ---
-- The within-crystal floor is how far two copies of the SAME complex in the
-- same crystal sit from each other. Nothing predicted should beat it; a run
-- that does is copying, not predicting.
SELECT
    condition_label,
    template_pdb,
    core_rmsd_best,
    within_crystal_floor,
    template_in_own_library,
    verdict
FROM v_circular_validation
ORDER BY core_rmsd_best NULLS LAST;

\echo
\echo   The within-crystal floor is how far two copies of the SAME complex
\echo   in the same crystal sit from each other. Nothing predicted should
\echo   beat it; a run that does is copying, not predicting.
\echo


\echo
\echo --- 3.6  Subquery in HAVING: families with above-average protein counts ---
SELECT
    pf.family_name,
    count(p.accession) AS n_proteins
FROM protein_family pf
JOIN protein p ON p.family_id = pf.family_id
GROUP BY pf.family_name
HAVING count(p.accession) > (
    SELECT avg(per_family.c)
    FROM (SELECT count(*) AS c FROM protein GROUP BY family_id) AS per_family
)
ORDER BY n_proteins DESC;

\echo
\echo   ==> Next:  SECTION 4 -- THE RESULT THAT CHANGED THE PROTOCOL
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 4 -- THE RESULT THAT CHANGED THE PROTOCOL
-- ###########################################################################

\echo
\echo --- 4.1  Accuracy by template-withholding condition ---
-- Four runs of the same peptide with different templates withheld. Read the
-- verdict column: the full_db run looks best and is worthless.
SELECT
    condition_label,
    template_pdb,
    binary_only,
    n_templates,
    n_measurements,
    core_rmsd_best,
    core_rmsd_worst,
    shared_run_len
FROM v_model_accuracy
WHERE tool_name = 'PANDORA'
ORDER BY core_rmsd_best;

\echo
\echo   Four runs of the same peptide with different templates withheld.
\echo   Read the verdict column: the full_db run looks best and is
\echo   worthless.
\echo


\echo
\echo --- 4.2  Binary vs ternary templates at matched similarity ---
-- A homology model inherits its template's peptide conformation. A template
-- with a T-cell receptor bound holds the peptide differently, so a model
-- built from one reproduces that difference -- even when the sequence match
-- is better. Compare no_exact (ternary 4OZI, 10 of 11 residues shared)
-- against no_exact_binary (binary 6MFG, also 10 of 11).
SELECT
    mr.condition_label,
    mr.template_pdb,
    s.has_tcr                       AS template_is_ternary,
    min(rm.shared_run_len)          AS residues_shared_with_target,
    round(min(rm.core_rmsd_a), 3)   AS core_rmsd_best
FROM model_run mr
JOIN structure s           ON s.pdb_id  = mr.template_pdb
JOIN rmsd_measurement rm   ON rm.run_id = mr.run_id
WHERE mr.condition_label IN ('no_exact', 'no_exact_binary')
GROUP BY mr.condition_label, mr.template_pdb, s.has_tcr
ORDER BY core_rmsd_best;

\echo
\echo   A homology model inherits its template's peptide conformation. A
\echo   template with a T-cell receptor bound holds the peptide differently,
\echo   so a model built from one reproduces that difference -- even when
\echo   the sequence match is better. Compare no_exact (ternary 4OZI, 10 of
\echo   11 residues shared) against no_exact_binary (binary 6MFG, also 10 of
\echo   11).
\echo


\echo
\echo --- 4.3  The crystal-versus-crystal yardstick ---
-- These four rows contain no model at all. They are the measurement of how
-- much two experiments disagree, which is what every prediction is judged
-- against. Note the exclusive arc: run_id is null on exactly these rows.
SELECT
    mobile_pdb || '_' || mobile_chain_set AS mobile,
    target_pdb || '_' || target_chain_set AS target,
    n_core_ca,
    core_rmsd_a,
    note
FROM rmsd_measurement
WHERE run_id IS NULL
ORDER BY core_rmsd_a;

\echo
\echo   These four rows contain no model at all. They are the measurement of
\echo   how much two experiments disagree, which is what every prediction is
\echo   judged against. Note the exclusive arc: run_id is null on exactly
\echo   these rows.
\echo
\echo   ==> Next:  SECTION 5 -- DML, INSIDE A TRANSACTION THAT ROLLS BACK
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 5 -- DML, INSIDE A TRANSACTION THAT ROLLS BACK
-- ###########################################################################
-- INSERT, UPDATE and DELETE demonstrated without leaving the database
-- changed. The ROLLBACK at the end is the point: a transaction is how you
-- try something and then decide not to keep it.

\echo
\echo --- 5.1  INSERT / UPDATE / DELETE inside a transaction ---

BEGIN;

-- INSERT: a new candidate epitope. Every constraint applies.
INSERT INTO epitope
    (epitope_id, canonical_name, source_accession, core_9mer,
     extended_sequence, spans_multiple_epitopes, range_start, range_end,
     form, category, is_immunodominant, is_verified, notes)
VALUES
    ('C03', 'demo-candidate-1', 'P04724', 'PFPQPELPY',
     'QLQPFPQPELPYPQPQL', false, 77, 93,
     'deamidated', 'candidate', false, false,
     'Demonstration row. Rolled back at the end of section 5.');

\echo   inserted C03:
SELECT epitope_id, canonical_name, category, is_verified FROM epitope
WHERE epitope_id = 'C03';

-- UPDATE: the notes column, which is the one column PUBLIC may update.
UPDATE epitope
   SET notes = notes || ' Updated by the demonstration script.'
 WHERE epitope_id = 'C03';

\echo   after UPDATE:
SELECT epitope_id, notes FROM epitope WHERE epitope_id = 'C03';

-- DELETE, and the row count it affected.
DELETE FROM epitope WHERE epitope_id = 'C03';

\echo   after DELETE (expect 0 rows):
SELECT count(*) AS c03_rows FROM epitope WHERE epitope_id = 'C03';

ROLLBACK;

\echo   rolled back -- panel is back to 17 rows:
SELECT count(*) AS n_epitopes FROM epitope;

\echo
\echo   INSERT, UPDATE and DELETE demonstrated without leaving the database
\echo   changed. The ROLLBACK at the end is the point: a transaction is how
\echo   you try something and then decide not to keep it. INSERT: a new
\echo   candidate epitope. Every constraint applies. UPDATE: the notes
\echo   column, which is the one column PUBLIC may update. DELETE, and the
\echo   row count it affected.
\echo
\echo   ==> Next:  SECTION 6 -- THE CONSTRAINTS REJECTING THE ERRORS THAT WERE REAL
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 6 -- THE CONSTRAINTS REJECTING THE ERRORS THAT WERE REAL
-- ###########################################################################
-- Each of these four INSERTs is a row that actually existed in the source
-- data at some point and was found by hand audit months later. The argument
-- of this whole design is that the database should reject them at insert
-- time instead.
--
-- Each is wrapped in a block that catches the rejection and prints it, so
-- the script runs to completion and you can see all four refusals in order.

\echo
\echo --- 6.1  FAILURE CLASS 2 -- form says deamidated, sequence is native ---
DO $$
BEGIN
    INSERT INTO epitope
        (epitope_id, canonical_name, source_accession, core_9mer,
         extended_sequence, range_start, range_end, form, category, is_verified)
    VALUES
        ('E99', 'demo-class-2', 'P04724', 'QGSFQPSQQ',
         'QGSFQPSQQNPQ', 239, 250, 'deamidated', 'canonical', false);
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo   Each of these four INSERTs is a row that actually existed in the
\echo   source data at some point and was found by hand audit months later.
\echo   The argument of this whole design is that the database should reject
\echo   them at insert time instead. Each is wrapped in a block that catches
\echo   the rejection and prints it, so the script runs to completion and
\echo   you can see all four refusals in order.
\echo


\echo
\echo --- 6.2  FAILURE CLASS 3 -- fabricated flanks: core not in the sequence ---
DO $$
BEGIN
    INSERT INTO epitope
        (epitope_id, canonical_name, source_accession, core_9mer,
         extended_sequence, range_start, range_end, form, category, is_verified)
    VALUES
        ('E98', 'demo-class-3', 'P06470', 'PIPEQPQPY',
         'FPIPEQPAPYPQQP', 26, 39, 'deamidated', 'canonical', false);
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo


\echo
\echo --- 6.3  FAILURE CLASS 3b -- stated range does not match the sequence ---
DO $$
BEGIN
    INSERT INTO epitope
        (epitope_id, canonical_name, source_accession, core_9mer,
         extended_sequence, range_start, range_end, form, category, is_verified)
    VALUES
        ('E97', 'demo-class-3b', 'P04724', 'PFPQPELPY',
         'QLQPFPQPELPYPQPQL', 77, 999, 'deamidated', 'canonical', false);
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo


\echo
\echo --- 6.4  FAILURE CLASS 1 -- a PMID that is not on file ---
-- The wrong-citation failure. 99999999 is a well-formed PubMed id and looks
-- entirely plausible; it is simply not a paper this database knows.
DO $$
BEGIN
    INSERT INTO epitope_publication (epitope_id, pmid, evidence_role)
    VALUES ('E01', 99999999, 'supporting');
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN foreign_key_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo   The wrong-citation failure. 99999999 is a well-formed PubMed id and
\echo   looks entirely plausible; it is simply not a paper this database
\echo   knows.
\echo


\echo
\echo --- 6.5  FAILURE CLASS 4 -- an RMSD of 62 angstroms ---
-- The reversed chain lettering in 4OZI produced a 62 angstrom peptide RMSD
-- where under 1 was expected, and it came back looking computed rather than
-- broken. The rmsd_angstrom domain caps the value, so the impossible number
-- cannot be stored at all.
DO $$
BEGIN
    INSERT INTO rmsd_measurement
        (mobile_pdb, mobile_chain_set, target_pdb, target_chain_set,
         n_peptide_ca, peptide_rmsd_a)
    VALUES ('4OZI', 'ABJ', '1S9V', 'ABC', 11, 620.0);
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo   The reversed chain lettering in 4OZI produced a 62 angstrom peptide
\echo   RMSD where under 1 was expected, and it came back looking computed
\echo   rather than broken. The rmsd_angstrom domain caps the value, so the
\echo   impossible number cannot be stored at all.
\echo
\echo   ==> Next:  SECTION 7 -- THE TRIGGERS
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 7 -- THE TRIGGERS
-- ###########################################################################

\echo
\echo --- 7.1  The licensing trigger ---
-- Run 5 is the AlphaFold Server validation model. Its license forbids feeding
-- the output to a binding predictor. The research code enforces this in one
-- assertion; here the database refuses the row.
DO $$
DECLARE
    af_run integer;
BEGIN
    SELECT mr.run_id INTO af_run
      FROM model_run mr
      JOIN software_tool t ON t.tool_id = mr.tool_id
     WHERE t.output_is_scorable = false
     LIMIT 1;

    CALL sp_record_binding_score(af_run, 'PRODIGY', -9.5, 42,
                                 'should never be stored');
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN integrity_constraint_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo   Run 5 is the AlphaFold Server validation model. Its license forbids
\echo   feeding the output to a binding predictor. The research code
\echo   enforces this in one assertion; here the database refuses the row.
\echo


\echo
\echo --- 7.2  ...and the same score against a PANDORA run is accepted ---
BEGIN;
DO $$
DECLARE
    pandora_run integer;
BEGIN
    SELECT mr.run_id INTO pandora_run
      FROM model_run mr
      JOIN software_tool t ON t.tool_id = mr.tool_id
     WHERE t.output_is_scorable
     ORDER BY mr.run_id
     LIMIT 1;

    CALL sp_record_binding_score(pandora_run, 'PRODIGY', -9.5, 42,
                                 'Demonstration score, rolled back.');
END;
$$;
SELECT bs.score_id, bs.run_id, t.tool_name AS scored_by, bs.delta_g_kcal_mol
FROM binding_score bs JOIN software_tool t ON t.tool_id = bs.tool_id;
ROLLBACK;

\echo
\echo


\echo
\echo --- 7.3  The cross-table trigger: core must be in the crystal peptide ---
-- A CHECK constraint cannot express this, because the core lives in a
-- different table from the chain being inserted.
DO $$
BEGIN
    INSERT INTO structure_chain
        (pdb_id, chain_letter, role, epitope_id, seq_length, sequence)
    VALUES ('1S9V', 'Z', 'peptide', 'E05', 11, 'LQPFPQPELPY');
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN integrity_constraint_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo
\echo   A CHECK constraint cannot express this, because the core lives in a
\echo   different table from the chain being inserted.
\echo


\echo
\echo --- 7.4  The audit trigger, through the stored procedure ---
BEGIN;

\echo   verification_audit before (expect 0 rows):
SELECT count(*) AS audit_rows FROM verification_audit;

-- A change with a reason and a paper behind it.
CALL sp_set_verification('E10', false, 22322673,
    'The Sollid 2012 table renders this epitope as DQ8-glia-gamma1a; our row '
    'says g1. Unverified pending the paywalled Sollid 2020 nomenclature update.');

\echo   verification_audit after:
SELECT epitope_id, old_verified, new_verified, evidence_pmid,
       changed_by, reason
FROM verification_audit;

\echo   and a change with no reason is refused:
DO $$
BEGIN
    CALL sp_set_verification('E10', true, NULL, '');
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN invalid_parameter_value THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

\echo   and a citation to a paper not on file is refused:
DO $$
BEGIN
    CALL sp_set_verification('E10', true, 99999999, 'citing a plausible pmid');
    RAISE WARNING 'NOT REJECTED -- this is a problem';
EXCEPTION WHEN foreign_key_violation THEN
    RAISE NOTICE 'REJECTED as designed: %', SQLERRM;
END;
$$;

ROLLBACK;

\echo   rolled back -- E10 is verified again, audit is empty:
SELECT is_verified FROM epitope WHERE epitope_id = 'E10';
SELECT count(*) AS audit_rows FROM verification_audit;

\echo
\echo   A change with a reason and a paper behind it.
\echo
\echo   ==> Next:  SECTION 8 -- SECURITY
\prompt '  [Enter] to continue... ' _step


-- ###########################################################################
-- SECTION 8 -- SECURITY
-- ###########################################################################

\echo
\echo --- 8.1  Who may do what ---
-- The owner is excluded: an owner holds every privilege on what they created,
-- and REVOKE ... FROM PUBLIC does not remove that. Those rows would be 27
-- lines of noise saying nothing about the policy.
SELECT grantee, table_name,
       string_agg(DISTINCT privilege_type, ', ' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE table_schema = 'epd'
  AND grantee <> CURRENT_USER
GROUP BY grantee, table_name
ORDER BY grantee, table_name;

\echo
\echo   The owner is excluded: an owner holds every privilege on what they
\echo   created, and REVOKE ... FROM PUBLIC does not remove that. Those rows
\echo   would be 27 lines of noise saying nothing about the policy.
\echo

\echo
\echo --- 8.2  Column-level: notes is updatable, is_verified is not ---
SELECT grantee, table_name, column_name, privilege_type
FROM information_schema.column_privileges
WHERE table_schema = 'epd' AND table_name = 'epitope'
  AND grantee <> CURRENT_USER
ORDER BY grantee, column_name, privilege_type;

\echo
\echo ====================================================================
\echo  End of demonstration.
\echo ====================================================================

\echo
\echo
