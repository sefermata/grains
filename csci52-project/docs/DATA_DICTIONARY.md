# Data Dictionary — Epitope Provenance Database (EPD)

Prolamin Labs · CSCI 52 final project, deliverable 2 · S. Foster

> **Generated file — do not edit by hand.**
> Produced from `sql/01_schema.sql` by `make_data_dictionary.py`.
> Change the schema and regenerate; edits made here are overwritten.

## Summary

| | Count | Rubric minimum |
| --- | --- | --- |
| Tables | 16 | 8 |
| Columns (attributes) | 117 | 40 |
| Table-level constraints | 73 | — |
| of which foreign keys | 24 | — |
| Indexes | 27 | — |
| User-defined domains | 7 | — |
| Enumerated types | 5 | — |

## User-defined types

Domains are reusable column types that carry their own validation, so a
rule is written once and applied everywhere that type is used.

| Domain | Base type | Validation |
| --- | --- | --- |
| `aa_sequence` | `text` | `VALUE ~ '^[ACDEFGHIKLMNPQRSTVWY]+$'` |
| `aa_core_9` | `text` | `VALUE ~ '^[ACDEFGHIKLMNPQRSTVWY]{9}$'` |
| `pdb_id` | `char(4)` | `VALUE ~ '^[0-9][A-Za-z0-9]{3}$'` |
| `uniprot_accession` | `varchar(10)` | `VALUE ~ '^[OPQ][0-9][A-Z0-9]{3}[0-9]$\|^[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}$'` |
| `pubmed_id` | `integer` | `VALUE > 0` |
| `rmsd_angstrom` | `numeric(7,3)` | `VALUE >= 0 AND VALUE <= 500` |
| `resolution_angstrom` | `numeric(4,2)` | `VALUE > 0.5 AND VALUE <= 10.0` |

Enumerated types are closed sets: a value outside the list is an error,
not a new category.

| Type | Permitted values |
| --- | --- |
| `celiac_status` | `toxic`, `safe`, `intermediate` |
| `status_confidence` | `established`, `probable`, `contested`, `uncertain` |
| `peptide_form` | `native`, `deamidated` |
| `chain_role` | `mhc_alpha`, `mhc_beta`, `peptide`, `tcr_alpha`, `tcr_beta`, `other` |
| `tool_role` | `structure_prediction`, `interface_scoring`, `sequence_prediction` |

## Relationships

One row per foreign key. Cardinality is read off the keys: a foreign key is
1:N unless its column is unique (1:1), and a table whose primary key is two
foreign keys is a bridge, making the pair it joins M:N. "Optional" means the
referencing column is nullable, so a child may exist with no parent.

| Child table | Column(s) | Parent table | Cardinality | Optional |
| --- | --- | --- | --- | --- |
| `binding_score` | `run_id` | `model_run.run_id` | 1:N | no |
| `binding_score` | `tool_id` | `software_tool.tool_id` | 1:N | no |
| `epitope` | `grain_id` | `grain.grain_id` | 1:N | no |
| `epitope` | `source_accession` | `protein.accession` | 1:N | no |
| `epitope_publication` | `epitope_id` | `epitope.epitope_id` | M:N with `publication` | no |
| `epitope_publication` | `pmid` | `publication.pmid` | M:N with `epitope` | no |
| `epitope_restriction` | `allele_id` | `hla_allele.allele_id` | M:N with `epitope` | no |
| `epitope_restriction` | `epitope_id` | `epitope.epitope_id` | M:N with `hla_allele` | no |
| `grain` | `family_id` | `protein_family.family_id` | 1:N | no |
| `model_run` | `epitope_id` | `epitope.epitope_id` | 1:N | no |
| `model_run` | `template_pdb` | `structure.pdb_id` | 1:N | yes |
| `model_run` | `tool_id` | `software_tool.tool_id` | 1:N | no |
| `protein` | `family_id` | `protein_family.family_id` | 1:N | no |
| `protein` | `grain_id` | `grain.grain_id` | 1:N | no |
| `rmsd_measurement` | `run_id` | `model_run.run_id` | 1:N | no |
| `rmsd_measurement` | `target_pdb` | `structure.pdb_id` | 1:N | no |
| `structure` | `allele_id` | `hla_allele.allele_id` | 1:N | no |
| `structure` | `pmid` | `publication.pmid` | 1:N | yes |
| `structure_chain` | `epitope_id` | `epitope.epitope_id` | 1:N | yes |
| `structure_chain` | `pdb_id` | `structure.pdb_id` | 1:N | no |
| `tool_template` | `pdb_id` | `structure.pdb_id` | M:N with `software_tool` | no |
| `tool_template` | `tool_id` | `software_tool.tool_id` | M:N with `structure` | no |
| `verification_audit` | `epitope_id` | `epitope.epitope_id` | 1:N | no |
| `verification_audit` | `evidence_pmid` | `publication.pmid` | 1:N | yes |

**M:N bridge tables:** `epitope_publication`, `epitope_restriction`, `tool_template`.

Every entity is related to at least two others; verified by `make_data_dictionary.py`, which refuses to generate otherwise.

## Tables

### `protein_family`

Seed storage protein families. is_prolamin marks the gluten-containing class.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `family_id` | `integer` | no | PK | identity |
| `family_name` | `varchar(60)` | no | UQ |  |
| `is_prolamin` | `boolean` | no |  |  |
| `description` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `family_name_not_blank` | `CHECK (btrim(family_name) <> '')` |

### `grain`

Cereal and pseudocereal species in the panel, with celiac toxicity status.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `grain_id` | `integer` | no | PK | identity |
| `common_name` | `varchar(40)` | no | UQ |  |
| `species` | `varchar(80)` | no |  |  |
| `ncbi_taxon_id` | `integer` | no | UQ |  |
| `tribe_or_group` | `varchar(40)` | yes |  |  |
| `family_id` | `integer` | no | FK → protein_family.family_id |  |
| `status` | `celiac_status` | no |  |  |
| `confidence` | `status_confidence` | no |  |  |
| `notes` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `grain_taxon_positive` | `CHECK (ncbi_taxon_id > 0)` |
| `grain_species_binomial` | `CHECK (species ~ '^[A-Z][a-z]+ [a-z]')` |
| `grain_uncertain_needs_notes` | `CHECK (confidence <> 'uncertain' OR btrim(coalesce(notes, '')) <> '')` |

**Indexes**: `grain_status_idx` on (status), `grain_family_idx` on (family_id)

### `hla_allele`

MHC class II receptors. DQ2.5 and DQ8 are the two the panel targets.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `allele_id` | `integer` | no | PK | identity |
| `allele_name` | `varchar(20)` | no | UQ |  |
| `alpha_chain` | `varchar(20)` | no |  |  |
| `beta_chain` | `varchar(20)` | no |  |  |
| `mhc_class` | `varchar(3)` | no |  | `'II'` |
| `notes` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `allele_alpha_format` | `CHECK (alpha_chain ~ '^DQA1\*[0-9]{2}:[0-9]{2}$')` |
| `allele_beta_format` | `CHECK (beta_chain ~ '^DQB1\*[0-9]{2}:[0-9]{2}$')` |
| `allele_class_valid` | `CHECK (mhc_class IN ('I', 'II'))` |
| `allele_chains_differ` | `CHECK (alpha_chain <> beta_chain)` |

### `publication`

Source papers. One row per paper, cited by foreign key from everywhere else.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `pmid` | `pubmed_id` | no | PK |  |
| `title` | `text` | no |  |  |
| `first_author` | `varchar(80)` | no |  |  |
| `journal` | `varchar(120)` | yes |  |  |
| `pub_year` | `smallint` | yes |  |  |
| `doi` | `varchar(100)` | yes |  |  |
| `is_paywalled` | `boolean` | no |  | `false` |

**Constraints**

| Name | Rule |
| --- | --- |
| `pub_year_plausible` | `CHECK (pub_year IS NULL OR pub_year BETWEEN 1950 AND 2100)` |
| `pub_title_not_blank` | `CHECK (btrim(title) <> '')` |
| `pub_doi_format` | `CHECK (doi IS NULL OR doi ~ '^10\.[0-9]{4,}/')` |

**Indexes**: `publication_year_idx` on (pub_year)

### `software_tool`

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `tool_id` | `integer` | no | PK | identity |
| `tool_name` | `varchar(60)` | no | UQ |  |
| `tool_version` | `varchar(30)` | no | UQ |  |
| `role` | `tool_role` | no |  |  |
| `output_is_scorable` | `boolean` | no |  |  |
| `license_note` | `text` | yes |  |  |

- **`output_is_scorable`** — False where the license forbids feeding this tool's output to a binding predictor.

**Constraints**

| Name | Rule |
| --- | --- |
| `tool_restriction_needs_reason` | `CHECK (output_is_scorable OR btrim(coalesce(license_note, '')) <> '')` |

### `protein`

Seed storage proteins from UniProt, one row per accession.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `accession` | `uniprot_accession` | no | PK |  |
| `grain_id` | `integer` | no | FK → grain.grain_id |  |
| `family_id` | `integer` | no | FK → protein_family.family_id |  |
| `entry_name` | `varchar(30)` | yes |  |  |
| `protein_name` | `text` | no |  |  |
| `seq_length` | `integer` | no |  |  |
| `is_reviewed` | `boolean` | no |  |  |
| `retrieved_on` | `date` | no |  | `CURRENT_DATE` |

**Constraints**

| Name | Rule |
| --- | --- |
| `protein_length_plausible` | `CHECK (seq_length BETWEEN 20 AND 5000)` |

**Indexes**: `protein_grain_idx` on (grain_id), `protein_family_idx` on (family_id), `protein_reviewed_idx` on (is_reviewed) WHERE is_reviewed

### `epitope`

T-cell epitopes: the peptides presented in the groove. Panel is 17 rows.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `epitope_id` | `varchar(4)` | no | PK |  |
| `canonical_name` | `varchar(40)` | no | UQ |  |
| `source_accession` | `uniprot_accession` | no | FK → protein.accession |  |
| `grain_id` | `integer` | no | FK → grain.grain_id |  |
| `core_9mer` | `aa_core_9` | yes |  |  |
| `extended_sequence` | `aa_sequence` | no |  |  |
| `spans_multiple_epitopes` | `boolean` | no |  | `false` |
| `range_start` | `integer` | no |  |  |
| `range_end` | `integer` | no |  |  |
| `form` | `peptide_form` | no |  |  |
| `category` | `varchar(30)` | no |  |  |
| `is_immunodominant` | `boolean` | no |  | `false` |
| `iedb_id` | `integer` | yes |  |  |
| `is_verified` | `boolean` | no |  | `false` |
| `notes` | `text` | yes |  |  |

- **`core_9mer`** — The nine residues read by the groove. Must occur within extended_sequence. Null only where spans_multiple_epitopes is true.
- **`spans_multiple_epitopes`** — True for context peptides holding several overlapping epitopes, such as the alpha-gliadin 33-mer, which contains six.

**Constraints**

| Name | Rule |
| --- | --- |
| `epitope_id_format` | `CHECK (epitope_id ~ '^[ENC][0-9]{2}$')` |
| `epitope_core_within_extended` | `CHECK (core_9mer IS NULL OR position(core_9mer IN extended_sequence) > 0)` |
| `epitope_core_required_unless_multi` | `CHECK (spans_multiple_epitopes OR core_9mer IS NOT NULL)` |
| `epitope_range_ordered` | `CHECK (range_end > range_start)` |
| `epitope_range_positive` | `CHECK (range_start > 0)` |
| `epitope_range_matches_length` | `CHECK (range_end - range_start + 1 = length(extended_sequence))` |
| `epitope_deamidated_has_glutamate` | `CHECK (form <> 'deamidated' OR position('E' IN extended_sequence) > 0)` |
| `epitope_iedb_positive` | `CHECK (iedb_id IS NULL OR iedb_id > 0)` |
| `epitope_category_valid` | `CHECK (category IN ('toxic_canonical', 'toxic_context', 'native_pair', 'intermediate_oat'))` |
| `epitope_length_in_panel_range` | `CHECK (length(extended_sequence) BETWEEN 9 AND 40)` |

**Indexes**: `epitope_grain_idx` on (grain_id), `epitope_form_idx` on (form), `epitope_core_idx` on (core_9mer), `epitope_verified_idx` on (is_verified)

### `epitope_restriction`

M:N bridge. Which HLA allele presents which epitope.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `epitope_id` | `varchar(4)` | no | PK, FK → epitope.epitope_id |  |
| `allele_id` | `integer` | no | PK, FK → hla_allele.allele_id |  |
| `is_primary` | `boolean` | no |  | `true` |

**Indexes**: `er_allele_idx` on (allele_id)

### `epitope_publication`

M:N bridge carrying the provenance of every epitope claim.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `epitope_id` | `varchar(4)` | no | PK, FK → epitope.epitope_id |  |
| `pmid` | `pubmed_id` | no | PK, FK → publication.pmid |  |
| `evidence_role` | `varchar(30)` | no |  | `'supporting'` |

**Constraints**

| Name | Rule |
| --- | --- |
| `ep_role_valid` | `CHECK (evidence_role IN ('first_description', 'supporting', 'structural', 'review', 'assay'))` |

**Indexes**: `ep_pmid_idx` on (pmid)

### `structure`

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `pdb_id` | `pdb_id` | no | PK |  |
| `allele_id` | `integer` | no | FK → hla_allele.allele_id |  |
| `resolution_a` | `resolution_angstrom` | no |  |  |
| `has_tcr` | `boolean` | no |  |  |
| `deposition_year` | `smallint` | yes |  |  |
| `pmid` | `pubmed_id` | yes | FK → publication.pmid |  |
| `has_chain_breaks` | `boolean` | no |  | `false` |
| `notes` | `text` | yes |  |  |

- **`has_tcr`** — True if a T-cell receptor is bound. Ternary structures hold the peptide in a different conformation than binary ones, which changes their value as modeling templates -- 8 of the 12 DQ2.5 templates available are ternary.
- **`has_chain_breaks`** — True where the deposited model has gaps in its backbone. 1S9V chain B has a disordered 7-residue loop that a naive CA walk splices straight across.

**Constraints**

| Name | Rule |
| --- | --- |
| `structure_year_plausible` | `CHECK (deposition_year IS NULL OR deposition_year BETWEEN 1975 AND 2100)` |

**Indexes**: `structure_allele_idx` on (allele_id), `structure_tcr_idx` on (has_tcr)

### `structure_chain`

One row per chain per structure. Role is stored, never inferred from the letter.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `pdb_id` | `pdb_id` | no | PK, FK → structure.pdb_id |  |
| `chain_letter` | `char(1)` | no | PK |  |
| `role` | `chain_role` | no |  |  |
| `epitope_id` | `varchar(4)` | yes | FK → epitope.epitope_id |  |
| `seq_length` | `integer` | yes |  |  |
| `sequence` | `aa_sequence` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `sc_chain_letter_format` | `CHECK (chain_letter ~ '^[A-Za-z0-9]$')` |
| `sc_only_peptides_have_epitopes` | `CHECK (role = 'peptide' OR epitope_id IS NULL)` |
| `sc_length_agrees` | `CHECK (sequence IS NULL OR seq_length IS NULL OR seq_length = length(sequence))` |

**Indexes**: `sc_role_idx` on (role), `sc_epitope_idx` on (epitope_id)

### `tool_template`

M:N. Which structures a prediction tool holds as templates -- needed to detect circular validation.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `tool_id` | `integer` | no | PK, FK → software_tool.tool_id |  |
| `pdb_id` | `pdb_id` | no | PK, FK → structure.pdb_id |  |
| `is_binary` | `boolean` | no |  |  |

**Indexes**: `tt_pdb_idx` on (pdb_id)

### `model_run`

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `run_id` | `integer` | no | PK | identity |
| `tool_id` | `integer` | no | FK → software_tool.tool_id, UQ |  |
| `epitope_id` | `varchar(4)` | no | FK → epitope.epitope_id, UQ |  |
| `template_pdb` | `pdb_id` | yes | FK → structure.pdb_id |  |
| `condition_label` | `varchar(60)` | no | UQ | `'default'` |
| `binary_only` | `boolean` | no |  | `false` |
| `n_templates` | `integer` | yes |  |  |
| `wall_clock_s` | `numeric(9,1)` | yes |  |  |
| `disk_mb` | `numeric(9,2)` | yes |  |  |
| `run_date` | `date` | no |  | `CURRENT_DATE` |
| `notes` | `text` | yes |  |  |

- **`condition_label`** — Which template-withholding condition this run used. Needed because a run with nothing withheld can be circular.

**Constraints**

| Name | Rule |
| --- | --- |
| `mr_wall_clock_positive` | `CHECK (wall_clock_s IS NULL OR wall_clock_s > 0)` |
| `mr_disk_positive` | `CHECK (disk_mb IS NULL OR disk_mb >= 0)` |
| `mr_n_templates_positive` | `CHECK (n_templates IS NULL OR n_templates > 0)` |

**Indexes**: `mr_epitope_idx` on (epitope_id), `mr_tool_idx` on (tool_id), `mr_template_idx` on (template_pdb)

### `rmsd_measurement`

Model-versus-reference agreement in angstroms. Lower is closer.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `measurement_id` | `integer` | no | PK | identity |
| `run_id` | `integer` | no | FK → model_run.run_id, UQ |  |
| `target_pdb` | `pdb_id` | no | FK → structure.pdb_id, UQ |  |
| `target_chain_set` | `varchar(10)` | yes | UQ |  |
| `n_mhc_ca` | `integer` | yes |  |  |
| `mhc_fit_rmsd_a` | `rmsd_angstrom` | yes |  |  |
| `n_peptide_ca` | `integer` | yes |  |  |
| `peptide_rmsd_a` | `rmsd_angstrom` | yes |  |  |
| `n_core_ca` | `integer` | yes |  |  |
| `core_rmsd_a` | `rmsd_angstrom` | yes |  |  |
| `shared_run_len` | `integer` | yes |  |  |
| `note` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `rm_mhc_atoms_present` | `CHECK ((mhc_fit_rmsd_a IS NULL) = (n_mhc_ca IS NULL))` |
| `rm_peptide_atoms_present` | `CHECK ((peptide_rmsd_a IS NULL) = (n_peptide_ca IS NULL))` |
| `rm_core_atoms_present` | `CHECK ((core_rmsd_a IS NULL) = (n_core_ca IS NULL))` |
| `rm_atom_counts_positive` | `CHECK (coalesce(n_mhc_ca, 1) > 0 AND coalesce(n_peptide_ca, 1) > 0 AND coalesce(n_core_ca, 1) > 0)` |
| `rm_core_at_most_nine` | `CHECK (n_core_ca IS NULL OR n_core_ca <= 9)` |
| `rm_core_within_peptide` | `CHECK (n_core_ca IS NULL OR n_peptide_ca IS NULL OR n_core_ca <= n_peptide_ca)` |

**Indexes**: `rm_run_idx` on (run_id), `rm_target_idx` on (target_pdb), `rm_core_idx` on (core_rmsd_a)

### `binding_score`

Interface scores per model. tool_id is the scorer, not the modeler.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `score_id` | `integer` | no | PK | identity |
| `run_id` | `integer` | no | FK → model_run.run_id, UQ |  |
| `tool_id` | `integer` | no | FK → software_tool.tool_id, UQ |  |
| `delta_g_kcal_mol` | `numeric(7,3)` | yes |  |  |
| `predicted_kd_m` | `numeric(20,15)` | yes |  |  |
| `n_contacts` | `integer` | yes |  |  |
| `scored_on` | `date` | no |  | `CURRENT_DATE` |
| `notes` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `bs_delta_g_negative` | `CHECK (delta_g_kcal_mol IS NULL OR delta_g_kcal_mol < 0)` |
| `bs_kd_positive` | `CHECK (predicted_kd_m IS NULL OR predicted_kd_m > 0)` |
| `bs_contacts_positive` | `CHECK (n_contacts IS NULL OR n_contacts > 0)` |

**Indexes**: `bs_run_idx` on (run_id), `bs_tool_idx` on (tool_id)

### `verification_audit`

Append-only history of epitope verification changes. Written by trigger.

| Column | Type | Null | Key | Default |
| --- | --- | --- | --- | --- |
| `audit_id` | `integer` | no | PK | identity |
| `epitope_id` | `varchar(4)` | no | FK → epitope.epitope_id |  |
| `old_verified` | `boolean` | yes |  |  |
| `new_verified` | `boolean` | no |  |  |
| `evidence_pmid` | `pubmed_id` | yes | FK → publication.pmid |  |
| `changed_by` | `varchar(64)` | no |  | `CURRENT_USER` |
| `changed_at` | `timestamptz` | no |  | `CURRENT_TIMESTAMP` |
| `reason` | `text` | yes |  |  |

**Constraints**

| Name | Rule |
| --- | --- |
| `va_actually_changed` | `CHECK (old_verified IS NULL OR old_verified <> new_verified)` |

**Indexes**: `va_epitope_idx` on (epitope_id), `va_changed_idx` on (changed_at)

