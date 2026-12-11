-- Contributors: Sarah Foster (sole author, all sections)
--
-- ImmunoLabs -- Epitope Provenance Database (EPD)
-- CSCI 52 final project, deliverable 2 (Database Design)
--
-- 01_schema.sql -- Data Definition Language: types, tables, keys, constraints,
--                  indexes. Run this first, on an empty database.
--
-- Target: PostgreSQL 12 or later. Nothing here needs an extension.
--
-- Design note. Every CHECK constraint in this file exists for a reason that can
-- be named, and several of them exist because the source dataset once held the
-- exact row the constraint now rejects. Those are marked "FAILURE CLASS n" and
-- are listed together in the design document. The point of the schema is that
-- those rows become impossible to insert rather than things found by hand audit
-- months later.


-- ---------------------------------------------------------------------------
-- 0. Schema
-- ---------------------------------------------------------------------------
-- Everything lives in one schema so the whole project can be dropped and
-- rebuilt in one statement without touching anything else in the database.

DROP SCHEMA IF EXISTS epd CASCADE;
CREATE SCHEMA epd;
SET search_path TO epd, public;


-- ---------------------------------------------------------------------------
-- 1. User-defined types
-- ---------------------------------------------------------------------------
-- Domains are reusable column types carrying their own validation. Declaring
-- the rule once here means every column of that type is checked the same way,
-- and the rule is stated in one place rather than repeated per table.

-- The 20 standard amino acids, one letter each. Any length.
-- Rejects lowercase, gaps, digits, stop codons, and the ambiguity codes
-- (B, J, O, U, X, Z) that signal an unresolved sequence.
CREATE DOMAIN aa_sequence AS text
    CHECK (VALUE ~ '^[ACDEFGHIKLMNPQRSTVWY]+$');

-- A binding core is exactly nine residues. MHC class II grooves read nine
-- positions, so this is biology, not an arbitrary field width.
CREATE DOMAIN aa_core_9 AS text
    CHECK (VALUE ~ '^[ACDEFGHIKLMNPQRSTVWY]{9}$');

-- Protein Data Bank identifier: four characters, the first a digit. e.g. 1S9V.
CREATE DOMAIN pdb_id AS char(4)
    CHECK (VALUE ~ '^[0-9][A-Za-z0-9]{3}$');

-- UniProt accession, e.g. P04724. Pattern is UniProt's own published format.
CREATE DOMAIN uniprot_accession AS varchar(10)
    CHECK (VALUE ~ '^[OPQ][0-9][A-Z0-9]{3}[0-9]$|^[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}$');

-- PubMed identifier. A positive integer; 8 digits at present but not padded.
CREATE DOMAIN pubmed_id AS integer
    CHECK (VALUE > 0);

-- Root-mean-square deviation in angstroms: a distance, so never negative.
-- The upper bound is a sanity ceiling, not a quality threshold -- a correctly
-- superposed peptide-MHC pair cannot be 500 A apart, so a value above it means
-- the comparison itself is wrong. FAILURE CLASS 4: a chain-pairing error once
-- produced 62 A here where under 1 A was expected, and nothing rejected it.
CREATE DOMAIN rmsd_angstrom AS numeric(7,3)
    CHECK (VALUE >= 0 AND VALUE <= 500);

-- X-ray resolution in angstroms. Lower is sharper; below 0.5 is unphysical for
-- a protein crystal and above 10 is not a usable structure.
CREATE DOMAIN resolution_angstrom AS numeric(4,2)
    CHECK (VALUE > 0.5 AND VALUE <= 10.0);

-- Enumerated types. These are closed sets -- a value outside the list is an
-- error, not a new category -- so an ENUM states that better than a CHECK.

-- Whether a grain triggers celiac disease. 'intermediate' is not hedging:
-- oat genuinely sits between, with a small number of reactive individuals.
CREATE TYPE celiac_status AS ENUM ('toxic', 'safe', 'intermediate');

-- How well established that status is, kept separate from the status itself
-- so a confident call and a provisional one are distinguishable.
-- 'contested' is not hedging either: oat's status is actively disputed in the
-- literature, which is a different state from merely uncertain.
CREATE TYPE status_confidence AS ENUM
    ('established', 'probable', 'contested', 'uncertain');

-- Whether a peptide carries the glutamine-to-glutamate change that the human
-- enzyme TG2 makes. This is the single most consequential column in the
-- database: deamidation is what makes these peptides immunogenic.
CREATE TYPE peptide_form AS ENUM ('native', 'deamidated');

-- What a chain in a crystal structure actually is. FAILURE CLASS 4 again:
-- this is stored because it cannot be inferred from the chain letter.
CREATE TYPE chain_role AS ENUM (
    'mhc_alpha', 'mhc_beta', 'peptide', 'tcr_alpha', 'tcr_beta', 'other');

-- What a piece of software is for. Governs which tools may legally be used
-- where -- see the output_is_scorable column on software_tool.
CREATE TYPE tool_role AS ENUM (
    'structure_prediction', 'interface_scoring', 'sequence_prediction');
-- ---------------------------------------------------------------------------
-- 2. Reference entities
-- ---------------------------------------------------------------------------

-- Published literature. Separate table because FAILURE CLASS 1 was five wrong
-- PubMed identifiers, one of which was cited by every epitope row. Each
-- resolved to a real paper, just not the right one -- so the citation lived in
-- 17 places and was wrong in all of them at once. Here it lives in one row,
-- and a foreign key makes citing a paper that is not on file impossible.
CREATE TABLE publication (
    pmid           pubmed_id   PRIMARY KEY,
    title          text        NOT NULL,
    first_author   varchar(80) NOT NULL,
    journal        varchar(120),
    pub_year       smallint,
    doi            varchar(100),
    is_paywalled   boolean     NOT NULL DEFAULT false,

    CONSTRAINT pub_year_plausible
        CHECK (pub_year IS NULL OR pub_year BETWEEN 1950 AND 2100),
    CONSTRAINT pub_title_not_blank CHECK (btrim(title) <> ''),
    CONSTRAINT pub_doi_format CHECK (doi IS NULL OR doi ~ '^10\.[0-9]{4,}/')
);

CREATE INDEX publication_year_idx ON publication (pub_year);

COMMENT ON TABLE publication IS
    'Source papers. One row per paper, cited by foreign key from everywhere else.';


-- Seed storage protein families. Prolamins are the alcohol-soluble family that
-- gluten belongs to; globulins and albumins are the families that dominate in
-- the safe grains. Separated into its own table because family name, prolamin
-- membership and description depend on the family alone, not on the grain that
-- happens to carry it -- storing them on grain would repeat all three on every
-- grain sharing a family (second normal form).
CREATE TABLE protein_family (
    family_id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    family_name    varchar(60)  NOT NULL UNIQUE,
    is_prolamin    boolean      NOT NULL,
    description    text,

    CONSTRAINT family_name_not_blank CHECK (btrim(family_name) <> '')
);

COMMENT ON TABLE protein_family IS
    'Seed storage protein families. is_prolamin marks the gluten-containing class.';


-- The 16 grains in the panel.
CREATE TABLE grain (
    grain_id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    common_name       varchar(40)  NOT NULL UNIQUE,
    species           varchar(80)  NOT NULL,
    ncbi_taxon_id     integer      NOT NULL UNIQUE,
    tribe_or_group    varchar(40),
    family_id         integer      NOT NULL,
    status            celiac_status     NOT NULL,
    confidence        status_confidence NOT NULL,
    -- The paper the toxicity call rests on. An enum value on its own is an
    -- assertion with no author and no evidence -- 'established' says someone
    -- is confident without saying who, or why. The citations exist already;
    -- in the source file they sit in prose inside notes, where nothing can
    -- query them and nothing checks they name a real paper.
    -- Nullable because the safe grains are established by the absence of
    -- reported reactivity, which no single paper asserts. See the
    -- grain_contested_needs_evidence constraint below.
    status_pmid       integer,
    notes             text,

    CONSTRAINT grain_family_fk FOREIGN KEY (family_id)
        REFERENCES protein_family (family_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,

    -- ON DELETE RESTRICT: deleting a paper a toxicity call rests on would
    -- silently strip the evidence from the claim and leave the claim behind.
    CONSTRAINT grain_status_pmid_fk FOREIGN KEY (status_pmid)
        REFERENCES publication (pmid)
        ON UPDATE CASCADE ON DELETE RESTRICT,

    -- NCBI taxonomy identifiers are positive integers.
    CONSTRAINT grain_taxon_positive CHECK (ncbi_taxon_id > 0),

    -- A binomial species name has at least two words.
    CONSTRAINT grain_species_binomial CHECK (species ~ '^[A-Z][a-z]+ [a-z]'),

    -- An uncertain toxicity call must say why. Guards against a bare
    -- 'uncertain' with no explanation, which is not usable evidence.
    CONSTRAINT grain_uncertain_needs_notes
        CHECK (confidence <> 'uncertain' OR btrim(coalesce(notes, '')) <> ''),

    -- A disputed call is the one case where prose is not enough: if the
    -- literature disagrees, the row has to name a paper. Oat is the only
    -- 'contested' row in the panel, and it is the row most likely to be
    -- questioned by a reader, so it is the row that must carry its source.
    CONSTRAINT grain_contested_needs_evidence
        CHECK (confidence <> 'contested' OR status_pmid IS NOT NULL)
);

CREATE INDEX grain_status_idx  ON grain (status);
CREATE INDEX grain_family_idx  ON grain (family_id);
-- Partial: most grains have no single paper behind their status, so the index
-- only covers the rows that do.
CREATE INDEX grain_status_pmid_idx ON grain (status_pmid)
    WHERE status_pmid IS NOT NULL;

COMMENT ON TABLE grain IS
    'Cereal and pseudocereal species in the panel, with celiac toxicity status.';


-- HLA class II receptors. DQ2.5 is a heterodimer -- two separate gene
-- products, DQA1*05:01 and DQB1*02:01 -- which is why both chains are columns
-- here rather than one allele string.
CREATE TABLE hla_allele (
    allele_id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    allele_name    varchar(20) NOT NULL UNIQUE,
    alpha_chain    varchar(20) NOT NULL,
    beta_chain     varchar(20) NOT NULL,
    mhc_class      varchar(3)  NOT NULL DEFAULT 'II',
    notes          text,

    -- WHO nomenclature, e.g. DQA1*05:01.
    CONSTRAINT allele_alpha_format CHECK (alpha_chain ~ '^DQA1\*[0-9]{2}:[0-9]{2}$'),
    CONSTRAINT allele_beta_format  CHECK (beta_chain  ~ '^DQB1\*[0-9]{2}:[0-9]{2}$'),
    CONSTRAINT allele_class_valid  CHECK (mhc_class IN ('I', 'II')),

    -- A heterodimer's two chains are different gene products.
    CONSTRAINT allele_chains_differ CHECK (alpha_chain <> beta_chain)
);

COMMENT ON TABLE hla_allele IS
    'MHC class II receptors. DQ2.5 and DQ8 are the two the panel targets.';




-- Software used to predict or score structures.
--
-- output_is_scorable carries a licensing rule, not a technical one. One
-- structure predictor's terms of service forbid its output being fed to
-- binding-affinity predictors. In the research code that rule lives in a
-- single assertion; here the flag is data, and a trigger in 03_programmability
-- enforces it against binding_score.
CREATE TABLE software_tool (
    tool_id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tool_name           varchar(60) NOT NULL,
    tool_version        varchar(30) NOT NULL,
    role                tool_role   NOT NULL,
    output_is_scorable  boolean     NOT NULL,
    license_note        text,

    -- Name plus version identifies a tool; the same tool at two versions is
    -- two rows, because results are not comparable across versions.
    CONSTRAINT tool_name_version_unique UNIQUE (tool_name, tool_version),

    -- A tool whose output may not be scored has to say on whose authority.
    CONSTRAINT tool_restriction_needs_reason
        CHECK (output_is_scorable OR btrim(coalesce(license_note, '')) <> '')
);

COMMENT ON TABLE software_tool IS
    'Prediction and scoring programs, with the licensing flag that governs use.';

COMMENT ON COLUMN software_tool.output_is_scorable IS
    'False where the license forbids feeding this tool''s output to a binding predictor.';


-- ---------------------------------------------------------------------------
-- 3. Sequence entities
-- ---------------------------------------------------------------------------

-- Seed storage proteins retrieved from UniProt. ~1,595 rows.
CREATE TABLE protein (
    accession      uniprot_accession PRIMARY KEY,
    grain_id       integer      NOT NULL,
    family_id      integer      NOT NULL,
    entry_name     varchar(30),
    protein_name   text         NOT NULL,
    seq_length     integer      NOT NULL,
    is_reviewed    boolean      NOT NULL,
    retrieved_on   date         NOT NULL DEFAULT CURRENT_DATE,

    CONSTRAINT protein_grain_fk FOREIGN KEY (grain_id)
        REFERENCES grain (grain_id) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- A protein's own family, which is not always its grain's main family:
    -- wheat carries both gliadins and glutenins.
    CONSTRAINT protein_family_fk FOREIGN KEY (family_id)
        REFERENCES protein_family (family_id) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Shortest real storage protein is well over 50 residues; the longest
    -- glutenin subunits reach ~850. The ceiling catches a parse error.
    CONSTRAINT protein_length_plausible CHECK (seq_length BETWEEN 20 AND 5000)
);

CREATE INDEX protein_grain_idx    ON protein (grain_id);
CREATE INDEX protein_family_idx   ON protein (family_id);
CREATE INDEX protein_reviewed_idx ON protein (is_reviewed) WHERE is_reviewed;

COMMENT ON TABLE protein IS
    'Seed storage proteins from UniProt, one row per accession.';


-- T-cell epitopes: the short peptides the receptor actually binds. 17 rows,
-- and the most heavily constrained table in the schema, because this is where
-- every one of the four documented failure classes landed.
CREATE TABLE epitope (
    epitope_id         varchar(4)  PRIMARY KEY,
    canonical_name     varchar(40) NOT NULL UNIQUE,
    source_accession   uniprot_accession NOT NULL,
    -- There is deliberately no grain_id here. The source file carries a
    -- source_grain column, but the grain is already determined by the
    -- accession: epitope -> protein -> grain. Storing it again would be a
    -- transitive dependency (THIRD normal form) and would let the two
    -- disagree. The file's own copy proves the point -- it says 'wheat' for
    -- 12 rows, which matches neither 'bread wheat' nor 'durum wheat'; all 12
    -- resolve to bread wheat through their accession. Reach the grain with a
    -- join, or through the v_epitope_provenance view in 03_programmability.
    -- Nullable: a long context peptide spans several overlapping epitopes and
    -- so has no single core. See spans_multiple_epitopes below.
    core_9mer          aa_core_9,
    extended_sequence  aa_sequence NOT NULL,
    spans_multiple_epitopes boolean NOT NULL DEFAULT false,
    range_start        integer     NOT NULL,
    range_end          integer     NOT NULL,
    form               peptide_form NOT NULL,
    -- What this peptide is FOR in the panel, and nothing else.
    --
    -- The source file's values were 'toxic_canonical', 'toxic_context',
    -- 'native_pair' and 'intermediate_oat' -- each packing two facts into one
    -- token. The toxicity half ('toxic', 'intermediate') is already in
    -- grain.status, reachable through the accession, and the grain half
    -- ('oat') is already the grain. Keeping both copies lets them contradict
    -- each other, and the copy here is the one no constraint can check.
    -- So the toxicity is dropped and only the panel role is stored:
    --   canonical      -- a characterized epitope, the thing being tested
    --   native_control -- the undeamidated partner of a canonical row
    --   candidate      -- proposed but not established; the oat rows
    --
    -- There is no 'context' value, though the source file has one. Being a
    -- long multi-core peptide is an independent fact, already carried by
    -- spans_multiple_epitopes -- and C02 is BOTH a 33-mer context peptide
    -- and a native control, so a single column cannot hold both without
    -- repeating the original mistake one level down. Two orthogonal facts,
    -- two columns: C01 is ('canonical', spans=true), C02 is
    -- ('native_control', spans=true).
    -- Mapped at load time by make_data_sql.py; the file is not edited.
    category           varchar(20) NOT NULL,
    is_immunodominant  boolean     NOT NULL DEFAULT false,
    iedb_id            integer,
    is_verified        boolean     NOT NULL DEFAULT false,
    notes              text,

    CONSTRAINT epitope_id_format CHECK (epitope_id ~ '^[ENC][0-9]{2}$'),

    CONSTRAINT epitope_protein_fk FOREIGN KEY (source_accession)
        REFERENCES protein (accession) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- FAILURE CLASS 3: five rows carried flanking residues matching no real
    -- gene. Their nine-residue cores were correct, so nothing downstream
    -- noticed. The core must literally occur inside the extended sequence --
    -- the cheapest expression of "these two columns describe one peptide".
    CONSTRAINT epitope_core_within_extended
        CHECK (core_9mer IS NULL
               OR position(core_9mer IN extended_sequence) > 0),

    -- A core may only be absent when the row says why. The 33-mer carries six
    -- overlapping DQ2.5 epitopes, so no one 9-mer describes it; every other
    -- panel row must name its core.
    CONSTRAINT epitope_core_required_unless_multi
        CHECK (spans_multiple_epitopes OR core_9mer IS NOT NULL),

    -- The stated range must match the sequence it claims to describe.
    CONSTRAINT epitope_range_ordered CHECK (range_end > range_start),
    CONSTRAINT epitope_range_positive CHECK (range_start > 0),
    CONSTRAINT epitope_range_matches_length
        CHECK (range_end - range_start + 1 = length(extended_sequence)),

    -- FAILURE CLASS 2: one row was labeled 'deamidated' while carrying the
    -- native sequence -- two columns of one row contradicting each other.
    -- Deamidation converts glutamine (Q) to glutamate (E), so a deamidated
    -- peptide must contain at least one E. This is the weak form of the check;
    -- the strong form compares against the native partner and needs a trigger,
    -- which is in 03_programmability.sql.
    CONSTRAINT epitope_deamidated_has_glutamate
        CHECK (form <> 'deamidated' OR position('E' IN extended_sequence) > 0),

    -- IEDB accession numbers are positive.
    CONSTRAINT epitope_iedb_positive CHECK (iedb_id IS NULL OR iedb_id > 0),

    -- The three panel roles. A closed set: a new value is a schema decision,
    -- not a data entry.
    CONSTRAINT epitope_category_valid CHECK (category IN
        ('canonical', 'native_control', 'candidate')),

    -- A native control is exactly an undeamidated row, so the definition is
    -- stated once here rather than left to the loader to get right.
    -- Deliberately not asserted in the other direction: the panel's canonical
    -- rows all happen to be deamidated, but a canonical epitope that needs no
    -- deamidation is a real possibility and the schema should not forbid it.
    CONSTRAINT epitope_native_control_is_native
        CHECK (category <> 'native_control' OR form = 'native'),

    -- Panel peptide lengths run 12-18 residues. Length is a known confound for
    -- raw interface scores, so a row outside this band needs to be deliberate.
    CONSTRAINT epitope_length_in_panel_range
        CHECK (length(extended_sequence) BETWEEN 9 AND 40)
);

CREATE INDEX epitope_form_idx     ON epitope (form);
CREATE INDEX epitope_core_idx     ON epitope (core_9mer);
CREATE INDEX epitope_verified_idx ON epitope (is_verified);

COMMENT ON TABLE epitope IS
    'T-cell epitopes: the peptides presented in the groove. Panel is 17 rows.';
COMMENT ON COLUMN epitope.core_9mer IS
    'The nine residues read by the groove. Must occur within extended_sequence. '
    'Null only where spans_multiple_epitopes is true.';
COMMENT ON COLUMN epitope.spans_multiple_epitopes IS
    'True for context peptides holding several overlapping epitopes, such as the '
    'alpha-gliadin 33-mer, which contains six.';


-- Which receptor presents which epitope. M:N -- an epitope can be presented by
-- more than one allele, and each allele presents many epitopes. 15 of the 17
-- panel epitopes are DQ2.5-restricted and 2 are DQ8.
CREATE TABLE epitope_restriction (
    epitope_id   varchar(4) NOT NULL,
    allele_id    integer    NOT NULL,
    is_primary   boolean    NOT NULL DEFAULT true,

    CONSTRAINT epitope_restriction_pk PRIMARY KEY (epitope_id, allele_id),

    CONSTRAINT er_epitope_fk FOREIGN KEY (epitope_id)
        REFERENCES epitope (epitope_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT er_allele_fk FOREIGN KEY (allele_id)
        REFERENCES hla_allele (allele_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE INDEX er_allele_idx ON epitope_restriction (allele_id);

COMMENT ON TABLE epitope_restriction IS
    'M:N bridge. Which HLA allele presents which epitope.';


-- Citation evidence. M:N: a paper reports many epitopes, an epitope rests on
-- several papers. evidence_role records what each citation is actually for,
-- so "first described here" is distinguishable from "assay repeated here".
CREATE TABLE epitope_publication (
    epitope_id     varchar(4)  NOT NULL,
    pmid           pubmed_id   NOT NULL,
    evidence_role  varchar(30) NOT NULL DEFAULT 'supporting',

    CONSTRAINT epitope_publication_pk PRIMARY KEY (epitope_id, pmid),

    CONSTRAINT ep_epitope_fk FOREIGN KEY (epitope_id)
        REFERENCES epitope (epitope_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT ep_pub_fk FOREIGN KEY (pmid)
        REFERENCES publication (pmid) ON UPDATE CASCADE ON DELETE RESTRICT,

    CONSTRAINT ep_role_valid CHECK (evidence_role IN
        ('first_description', 'supporting', 'structural', 'review', 'assay'))
);

CREATE INDEX ep_pmid_idx ON epitope_publication (pmid);

COMMENT ON TABLE epitope_publication IS
    'M:N bridge carrying the provenance of every epitope claim.';


-- ---------------------------------------------------------------------------
-- 4. Structural entities
-- ---------------------------------------------------------------------------

-- Experimentally determined crystal structures from the Protein Data Bank.
CREATE TABLE structure (
    pdb_id             pdb_id  PRIMARY KEY,
    -- Nullable because the table holds two kinds of row. Seven structures were
    -- curated by hand, with resolution and allele checked against the PDB.
    -- Two more (6MFF, 6MFG) are here only because a modeling run chose them as
    -- its template, so model_run.template_pdb needs something to point at;
    -- nothing about them was verified. A null here means "not curated".
    allele_id          integer,
    resolution_a       resolution_angstrom,
    has_tcr            boolean NOT NULL,
    deposition_year    smallint,
    pmid               pubmed_id,
    has_chain_breaks   boolean NOT NULL DEFAULT false,
    notes              text,

    CONSTRAINT structure_allele_fk FOREIGN KEY (allele_id)
        REFERENCES hla_allele (allele_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT structure_pub_fk FOREIGN KEY (pmid)
        REFERENCES publication (pmid) ON UPDATE CASCADE ON DELETE SET NULL,

    CONSTRAINT structure_year_plausible
        CHECK (deposition_year IS NULL OR deposition_year BETWEEN 1975 AND 2100)
);

COMMENT ON TABLE structure IS
    'Deposited crystal structures used as modeling templates and references.';

CREATE INDEX structure_allele_idx ON structure (allele_id);
CREATE INDEX structure_tcr_idx    ON structure (has_tcr);

COMMENT ON COLUMN structure.has_tcr IS
    'True if a T-cell receptor is bound. Ternary structures hold the peptide in '
    'a different conformation than binary ones, which changes their value as '
    'modeling templates -- 8 of the 12 DQ2.5 templates available are ternary.';
COMMENT ON COLUMN structure.has_chain_breaks IS
    'True where the deposited model has gaps in its backbone. 1S9V chain B has '
    'a disordered 7-residue loop that a naive CA walk splices straight across.';


-- Individual molecule chains within a structure.
--
-- This table is the whole reason the design has 16 tables rather than 15.
-- FAILURE CLASS 4: in one structure the peptide chains were the reverse of
-- their chain lettering -- chain J bound the A/B heterodimer, not the J/K one
-- a reader would assume. Pairing chains by letter produced a 62 angstrom
-- peptide RMSD where under 1 was expected, and the number came back looking
-- computed rather than broken. A chain's role is therefore stored as data and
-- never inferred from its letter.
CREATE TABLE structure_chain (
    pdb_id       pdb_id      NOT NULL,
    chain_letter char(1)     NOT NULL,
    role         chain_role  NOT NULL,
    epitope_id   varchar(4),
    seq_length   integer,
    sequence     aa_sequence,

    CONSTRAINT structure_chain_pk PRIMARY KEY (pdb_id, chain_letter),

    CONSTRAINT sc_structure_fk FOREIGN KEY (pdb_id)
        REFERENCES structure (pdb_id) ON UPDATE CASCADE ON DELETE CASCADE,

    -- A peptide chain may be identified as a panel epitope.
    CONSTRAINT sc_epitope_fk FOREIGN KEY (epitope_id)
        REFERENCES epitope (epitope_id) ON UPDATE CASCADE ON DELETE SET NULL,

    CONSTRAINT sc_chain_letter_format CHECK (chain_letter ~ '^[A-Za-z0-9]$'),

    -- Only a peptide chain can carry an epitope identifier. A receptor chain
    -- or a TCR chain with one set is a labeling mistake.
    CONSTRAINT sc_only_peptides_have_epitopes
        CHECK (role = 'peptide' OR epitope_id IS NULL),

    CONSTRAINT sc_length_agrees
        CHECK (sequence IS NULL OR seq_length IS NULL
               OR seq_length = length(sequence))

    -- NOT ENFORCED HERE -- see sc_core_within_crystal_peptide in
    -- 03_programmability.sql.
    --
    -- This column holds the peptide as it appears in the crystal, which is
    -- NOT the same string as epitope.extended_sequence and must not be
    -- confused with it. Checked across all 7 target structures: none of the
    -- seven match their epitope's extended_sequence, and they should not --
    -- the crystallographers soaked in whatever peptide they chose. 1S9V's is
    -- shorter at both ends; 2NNA's is longer; 4OZF's opens with an alanine
    -- that is in no gliadin gene.
    --
    -- What IS true of all seven, and is therefore the real relationship, is
    -- that the epitope's 9-residue core occurs inside the crystal peptide.
    -- That cannot be a CHECK constraint: a CHECK may only read columns of
    -- its own row, and the core lives in epitope. Cross-table rules need a
    -- trigger, so it is deferred to 03_programmability.sql rather than
    -- written here in a form PostgreSQL would reject.
);

CREATE INDEX sc_role_idx    ON structure_chain (role);
CREATE INDEX sc_epitope_idx ON structure_chain (epitope_id);

COMMENT ON TABLE structure_chain IS
    'One row per chain per structure. Role is stored, never inferred from the letter.';


-- Which structures sit in which tool''s template library. M:N.
--
-- This exists because template availability is a confound. A homology model
-- inherits its template''s peptide conformation, so a model is only as good as
-- the template it was built from -- and a structure present in the library
-- cannot be used to validate a prediction of itself. The validation structure
-- 1S9V turned out to be one of the 136 templates in the library, which made a
-- naive accuracy measurement circular: it scored below the agreement between
-- two independent crystals of the same complex, the signature of copying
-- rather than predicting.
CREATE TABLE tool_template (
    tool_id    integer NOT NULL,
    pdb_id     pdb_id  NOT NULL,
    is_binary  boolean NOT NULL,

    CONSTRAINT tool_template_pk PRIMARY KEY (tool_id, pdb_id),

    CONSTRAINT tt_tool_fk FOREIGN KEY (tool_id)
        REFERENCES software_tool (tool_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT tt_structure_fk FOREIGN KEY (pdb_id)
        REFERENCES structure (pdb_id) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE INDEX tt_pdb_idx ON tool_template (pdb_id);

COMMENT ON TABLE tool_template IS
    'Which structures a prediction tool holds as templates. Needed to detect '
    'circular validation.';


-- ---------------------------------------------------------------------------
-- 5. Result entities
-- ---------------------------------------------------------------------------

-- One modeling job: build a structure for one peptide with one tool.
CREATE TABLE model_run (
    run_id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tool_id           integer     NOT NULL,
    epitope_id        varchar(4)  NOT NULL,
    template_pdb      pdb_id,
    condition_label   varchar(60) NOT NULL DEFAULT 'default',
    binary_only       boolean     NOT NULL DEFAULT false,
    n_templates       integer,
    wall_clock_s      numeric(9,1),
    disk_mb           numeric(9,2),
    run_date          date        NOT NULL DEFAULT CURRENT_DATE,
    notes             text,

    CONSTRAINT mr_tool_fk FOREIGN KEY (tool_id)
        REFERENCES software_tool (tool_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT mr_epitope_fk FOREIGN KEY (epitope_id)
        REFERENCES epitope (epitope_id) ON UPDATE CASCADE ON DELETE CASCADE,

    -- The template actually chosen. Recorded per run because if toxic peptides
    -- systematically draw better templates than safe ones, the comparison is
    -- measuring template availability rather than binding.
    CONSTRAINT mr_template_fk FOREIGN KEY (template_pdb)
        REFERENCES structure (pdb_id) ON UPDATE CASCADE ON DELETE SET NULL,

    CONSTRAINT mr_wall_clock_positive
        CHECK (wall_clock_s IS NULL OR wall_clock_s > 0),
    CONSTRAINT mr_disk_positive
        CHECK (disk_mb IS NULL OR disk_mb >= 0),
    CONSTRAINT mr_n_templates_positive
        CHECK (n_templates IS NULL OR n_templates > 0),

    -- Same tool, same peptide, same condition should not be recorded twice.
    CONSTRAINT mr_unique_run UNIQUE (tool_id, epitope_id, condition_label)
);

COMMENT ON TABLE model_run IS
    'One structure-prediction job: tool, peptide, template and conditions.';

CREATE INDEX mr_epitope_idx  ON model_run (epitope_id);
CREATE INDEX mr_tool_idx     ON model_run (tool_id);
CREATE INDEX mr_template_idx ON model_run (template_pdb);

COMMENT ON COLUMN model_run.condition_label IS
    'Which template-withholding condition this run used. Needed because a run '
    'with nothing withheld can be circular.';


-- Structural agreement between a model and a reference structure. ~180 rows.
CREATE TABLE rmsd_measurement (
    measurement_id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    -- THE MOBILE SIDE: the thing being measured. It is either a model
    -- produced by a run, or a second crystal. Exactly one, never both --
    -- see rm_mobile_is_model_xor_crystal.
    --
    -- A run emits many models (PANDORA builds 20 loop models per condition;
    -- the AlphaFold job returned 5), so run_id alone does not identify what
    -- was measured. model_label carries the model's own name --
    -- 'BL00010001', 'AF_model_0'. Without it the unique constraint below
    -- collapses all 20 models of a condition onto one key and rejects 19 of
    -- them; counted against the real files, 168 of 184 rows.
    run_id           integer,
    model_label      varchar(20),

    -- The crystal-versus-crystal form. These four rows are the yardstick --
    -- the 0.24 A within-crystal floor and the 1.16 A cross-deposition
    -- ceiling that every model is judged against -- and no model exists
    -- anywhere in them. Forcing a run_id would have meant inventing
    -- model_run rows for runs that never happened, inside a schema whose
    -- subject is provenance.
    mobile_pdb       pdb_id,
    mobile_chain_set varchar(10),

    -- THE TARGET SIDE: always a deposited crystal.
    target_pdb       pdb_id  NOT NULL,
    target_chain_set varchar(10),
    n_mhc_ca         integer,
    mhc_fit_rmsd_a   rmsd_angstrom,
    n_peptide_ca     integer,
    peptide_rmsd_a   rmsd_angstrom,
    n_core_ca        integer,
    core_rmsd_a      rmsd_angstrom,
    shared_run_len   integer,
    note             text,

    CONSTRAINT rm_run_fk FOREIGN KEY (run_id)
        REFERENCES model_run (run_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT rm_target_fk FOREIGN KEY (target_pdb)
        REFERENCES structure (pdb_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT rm_mobile_fk FOREIGN KEY (mobile_pdb)
        REFERENCES structure (pdb_id) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Exactly one mobile form. An "exclusive arc": the row points at a model
    -- or at a crystal, never both and never neither. Without this the
    -- nullable columns would allow a measurement of nothing.
    CONSTRAINT rm_mobile_is_model_xor_crystal
        CHECK ((run_id IS NOT NULL)::int + (mobile_pdb IS NOT NULL)::int = 1),

    -- Each form must be complete in itself.
    CONSTRAINT rm_model_has_label
        CHECK ((run_id IS NULL) = (model_label IS NULL)),
    CONSTRAINT rm_crystal_has_chain_set
        CHECK ((mobile_pdb IS NULL) = (mobile_chain_set IS NULL)),

    -- A structure is not compared against itself on the same chains. The
    -- 1S9V ABC-versus-DEF baseline is two different copies in one crystal,
    -- which is a real measurement; ABC against ABC is a mistake.
    CONSTRAINT rm_not_self_comparison
        CHECK (mobile_pdb IS NULL
               OR mobile_pdb <> target_pdb
               OR mobile_chain_set IS DISTINCT FROM target_chain_set),

    -- An RMSD over n atoms is meaningless without n, and a comparison over
    -- zero atoms is not a comparison.
    CONSTRAINT rm_mhc_atoms_present
        CHECK ((mhc_fit_rmsd_a IS NULL) = (n_mhc_ca IS NULL)),
    CONSTRAINT rm_peptide_atoms_present
        CHECK ((peptide_rmsd_a IS NULL) = (n_peptide_ca IS NULL)),
    CONSTRAINT rm_core_atoms_present
        CHECK ((core_rmsd_a IS NULL) = (n_core_ca IS NULL)),
    CONSTRAINT rm_atom_counts_positive
        CHECK (coalesce(n_mhc_ca, 1) > 0
           AND coalesce(n_peptide_ca, 1) > 0
           AND coalesce(n_core_ca, 1) > 0),

    -- The core is nine residues, so a core comparison spans at most nine
    -- alpha carbons and never more than the peptide comparison it sits inside.
    CONSTRAINT rm_core_at_most_nine CHECK (n_core_ca IS NULL OR n_core_ca <= 9),
    CONSTRAINT rm_core_within_peptide
        CHECK (n_core_ca IS NULL OR n_peptide_ca IS NULL
               OR n_core_ca <= n_peptide_ca),

    -- Uniqueness is NOT declared here. A table constraint would have to cover
    -- both mobile forms at once, and in SQL two NULLs are never equal -- so
    -- UNIQUE (run_id, model_label, mobile_pdb, ...) would silently permit
    -- duplicate crystal rows, where run_id and model_label are both null.
    -- Two partial unique indexes below state the two rules separately.

    -- The 'comparison' column in the source CSVs is not stored. It is exactly
    -- mobile || ' -> ' || target in all 184 rows, verified, so it is derived
    -- data: a value that can disagree with the columns it restates.
    CONSTRAINT rm_chain_set_format
        CHECK (target_chain_set IS NULL OR target_chain_set ~ '^[A-Za-z0-9]+$')
);

CREATE INDEX rm_run_idx    ON rmsd_measurement (run_id);
CREATE INDEX rm_target_idx ON rmsd_measurement (target_pdb);
CREATE INDEX rm_core_idx   ON rmsd_measurement (core_rmsd_a);
CREATE INDEX rm_mobile_idx ON rmsd_measurement (mobile_pdb);

-- One measurement per model, per target chain set.
CREATE UNIQUE INDEX rm_unique_model_comparison
    ON rmsd_measurement (run_id, model_label, target_pdb, target_chain_set)
    WHERE run_id IS NOT NULL;

-- One measurement per ordered pair of crystal chain sets.
CREATE UNIQUE INDEX rm_unique_crystal_comparison
    ON rmsd_measurement (mobile_pdb, mobile_chain_set, target_pdb, target_chain_set)
    WHERE mobile_pdb IS NOT NULL;

COMMENT ON TABLE rmsd_measurement IS
    'Model-versus-reference agreement in angstroms. Lower is closer.';


-- Predicted binding energies. Populated in the final phase.
--
-- The tool_id here is the scorer, not the modeler -- a different piece of
-- software from the one that built the structure. Keeping it as a foreign key
-- is what lets the trigger in 03_programmability.sql check the licensing rule:
-- a score may not be attached to a run whose modeling tool is flagged
-- output_is_scorable = false.
CREATE TABLE binding_score (
    score_id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id           integer NOT NULL,
    tool_id          integer NOT NULL,
    delta_g_kcal_mol numeric(7,3),
    predicted_kd_m   numeric(20,15),
    n_contacts       integer,
    scored_on        date    NOT NULL DEFAULT CURRENT_DATE,
    notes            text,

    CONSTRAINT bs_run_fk FOREIGN KEY (run_id)
        REFERENCES model_run (run_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT bs_tool_fk FOREIGN KEY (tool_id)
        REFERENCES software_tool (tool_id) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Binding is favorable, so a predicted free energy of binding is
    -- negative. A positive value means the sign convention was misread.
    CONSTRAINT bs_delta_g_negative
        CHECK (delta_g_kcal_mol IS NULL OR delta_g_kcal_mol < 0),

    -- A dissociation constant is a positive concentration.
    CONSTRAINT bs_kd_positive
        CHECK (predicted_kd_m IS NULL OR predicted_kd_m > 0),
    CONSTRAINT bs_contacts_positive
        CHECK (n_contacts IS NULL OR n_contacts > 0),

    CONSTRAINT bs_unique_score UNIQUE (run_id, tool_id)
);

CREATE INDEX bs_run_idx  ON binding_score (run_id);
CREATE INDEX bs_tool_idx ON binding_score (tool_id);

COMMENT ON TABLE binding_score IS
    'Interface scores per model. tool_id is the scorer, not the modeler.';


-- ---------------------------------------------------------------------------
-- 6. Audit
-- ---------------------------------------------------------------------------

-- Every change to an epitope's verification flag, with the evidence for it.
--
-- is_verified is the column that says "this row has been checked against the
-- literature and the gene". It is the single most load-bearing claim in the
-- database and the easiest to flip by accident, so changes to it are recorded
-- rather than overwritten. Populated by trigger, not by hand.
CREATE TABLE verification_audit (
    audit_id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    epitope_id    varchar(4)  NOT NULL,
    old_verified  boolean,
    new_verified  boolean     NOT NULL,
    evidence_pmid pubmed_id,
    changed_by    varchar(64) NOT NULL DEFAULT CURRENT_USER,
    changed_at    timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason        text,

    CONSTRAINT va_epitope_fk FOREIGN KEY (epitope_id)
        REFERENCES epitope (epitope_id) ON UPDATE CASCADE ON DELETE CASCADE,

    -- The paper the verification rested on, where there was one.
    CONSTRAINT va_pub_fk FOREIGN KEY (evidence_pmid)
        REFERENCES publication (pmid) ON UPDATE CASCADE ON DELETE SET NULL,

    -- An audit row that records no change is noise.
    CONSTRAINT va_actually_changed
        CHECK (old_verified IS NULL OR old_verified <> new_verified)
);

CREATE INDEX va_epitope_idx ON verification_audit (epitope_id);
CREATE INDEX va_changed_idx ON verification_audit (changed_at);

COMMENT ON TABLE verification_audit IS
    'Append-only history of epitope verification changes. Written by trigger.';
