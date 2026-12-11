# Data Dictionary

ImmunoLabs · Epitope Provenance Database · CSCI 52 · Sarah Foster

> Generated from `sql/01_schema.sql` by `make_data_dictionary.py`. Edits here are overwritten; change the schema instead.

16 tables · 120 fields · 25 foreign keys · 7 domains · 5 enumerated types

**Key** — PK marks a primary key field, FK a foreign key field. **Notes** holds structural facts; **Constraints** holds the rules a value must satisfy. A rule spanning more than one field appears as a *Table rules* row at the foot of that table.

## publication

Source papers. One row per paper, cited by foreign key from everywhere else.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | pmid |  | pubmed_id |  |  | Positive integer |
|  | title | Article title | TEXT |  | NOT NULL | Not blank |
|  | first_author | First author, surname first | VARCHAR | 80 | NOT NULL |  |
|  | journal | Journal name | VARCHAR | 120 |  |  |
|  | pub_year | Year published | SMALLINT |  |  | Between 1950 and 2100 if given |
|  | doi | Digital object identifier | VARCHAR | 100 |  | Starts with 10. and a registrant code |
|  | is_paywalled | True if the full text is not freely readable | BOOLEAN |  | NOT NULL |  |

## protein_family

Seed storage protein families. is_prolamin marks the gluten-containing class.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | family_id |  | INTEGER |  |  |  |
|  | family_name | Storage-protein family name | VARCHAR | 60 | NOT NULL; UNIQUE | Not blank |
|  | is_prolamin | True if the family is a prolamin | BOOLEAN |  | NOT NULL |  |
|  | description | What the family is | TEXT |  |  |  |

## grain

Cereal and pseudocereal species in the panel, with celiac toxicity status.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | grain_id |  | INTEGER |  |  |  |
|  | common_name | Everyday name of the grain | VARCHAR | 40 | NOT NULL; UNIQUE |  |
|  | species | Binomial species name | VARCHAR | 80 | NOT NULL | Capitalized genus then lowercase species |
|  | ncbi_taxon_id | NCBI Taxonomy identifier | INTEGER |  | NOT NULL; UNIQUE | Positive |
|  | tribe_or_group | Taxonomic tribe or informal group | VARCHAR | 40 |  |  |
| FK | family_id | Storage-protein family of this grain | INTEGER |  | FOREIGN KEY to protein_family; NOT NULL |  |
|  | status | Whether the grain is toxic in celiac disease | celiac_status |  | NOT NULL | One of: toxic, safe, intermediate |
|  | confidence | How settled that toxicity call is | status_confidence |  | NOT NULL | One of: established, probable, contested, uncertain |
| FK | status_pmid | Paper the toxicity call rests on | INTEGER |  | FOREIGN KEY to publication |  |
|  | notes | Free-text remarks | TEXT |  |  |  |

## hla_allele

MHC class II receptors. DQ2.5 and DQ8 are the two the panel targets.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | allele_id |  | INTEGER |  |  |  |
|  | allele_name | HLA allele name | VARCHAR | 20 | NOT NULL; UNIQUE |  |
|  | alpha_chain | Alpha-chain gene and allele | VARCHAR | 20 | NOT NULL | Format: DQA1*nn:nn |
|  | beta_chain | Beta-chain gene and allele | VARCHAR | 20 | NOT NULL | Format: DQB1*nn:nn |
|  | mhc_class | MHC class, I or II | VARCHAR | 3 | NOT NULL | One of: I, II |
|  | notes | Free-text remarks | TEXT |  |  |  |

## software_tool

Prediction and scoring programs, with the licensing flag that governs use.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | tool_id |  | INTEGER |  |  |  |
|  | tool_name | Name of the program | VARCHAR | 60 | NOT NULL; UNIQUE |  |
|  | tool_version | Version used | VARCHAR | 30 | NOT NULL; UNIQUE |  |
|  | role | What the tool does in the pipeline | tool_role |  | NOT NULL | One of: structure_prediction, interface_scoring, sequence_prediction |
|  | output_is_scorable | False if the license forbids scoring its output | BOOLEAN |  | NOT NULL |  |
|  | license_note | License term that matters here | TEXT |  |  |  |

## protein

Seed storage proteins from UniProt, one row per accession.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | accession |  | uniprot_accession | 10 |  | UniProt accession format |
| FK | grain_id | Grain this protein comes from | INTEGER |  | FOREIGN KEY to grain; NOT NULL |  |
| FK | family_id | Storage-protein family | INTEGER |  | FOREIGN KEY to protein_family; NOT NULL |  |
|  | entry_name | UniProt entry name | VARCHAR | 30 |  |  |
|  | protein_name | Protein name as UniProt gives it | TEXT |  | NOT NULL |  |
|  | seq_length | Length in amino acids | INTEGER |  | NOT NULL | Between 20 and 5000 |
|  | is_reviewed | True for a reviewed (Swiss-Prot) entry | BOOLEAN |  | NOT NULL |  |
|  | retrieved_on | Date fetched from UniProt | DATE |  | NOT NULL |  |

## epitope

T-cell epitopes: the peptides presented in the groove. Panel is 17 rows.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | epitope_id |  | VARCHAR | 4 |  | Format: E, N or C then two digits |
|  | canonical_name | Published name of the epitope | VARCHAR | 40 | NOT NULL; UNIQUE |  |
| FK | source_accession | Protein the peptide was taken from | uniprot_accession | 10 | FOREIGN KEY to protein; NOT NULL | UniProt accession format |
|  | core_9mer | The 9-residue binding core | aa_core_9 |  |  | Exactly 9 amino-acid letters |
|  | extended_sequence | Core plus its flanking residues | aa_sequence |  | NOT NULL | Amino-acid letters only, at least one · 9 to 40 letters long |
|  | spans_multiple_epitopes | True if the sequence contains more than one epitope | BOOLEAN |  | NOT NULL |  |
|  | range_start | Start position in the source protein | INTEGER |  | NOT NULL | Greater than 0 |
|  | range_end | End position in the source protein | INTEGER |  | NOT NULL |  |
|  | form | Native or deamidated | peptide_form |  | NOT NULL | One of: native, deamidated |
|  | category | Role of the peptide in the panel | VARCHAR | 20 | NOT NULL | One of: canonical, native_control, candidate |
|  | is_immunodominant | True if reported as immunodominant | BOOLEAN |  | NOT NULL |  |
|  | iedb_id | Immune Epitope Database identifier | INTEGER |  |  | Positive if given |
|  | is_verified | True once checked against the literature | BOOLEAN |  | NOT NULL |  |
|  | notes | Free-text remarks | TEXT |  |  |  |
|  |  | *Table rules* |  |  |  | Core must appear inside the extended sequence · Range must match the sequence length, and end after start · A deamidated peptide must contain an E · A native control must be in native form · A core is required unless the peptide spans several epitopes |

## epitope_restriction

M:N bridge. Which HLA allele presents which epitope.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK, FK | epitope_id |  | VARCHAR | 4 | FOREIGN KEY to epitope |  |
| PK, FK | allele_id |  | INTEGER |  | FOREIGN KEY to hla_allele |  |
|  | is_primary | True for the allele the epitope is usually reported with | BOOLEAN |  | NOT NULL |  |

## epitope_publication

M:N bridge carrying the provenance of every epitope claim.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK, FK | epitope_id |  | VARCHAR | 4 | FOREIGN KEY to epitope |  |
| PK, FK | pmid |  | pubmed_id |  | FOREIGN KEY to publication | Positive integer |
|  | evidence_role | What this paper supplies for the epitope | VARCHAR | 30 | NOT NULL | One of: first_description, supporting, structural, review, assay |

## structure

Deposited crystal structures used as modeling templates and references.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | pdb_id |  | pdb_id | 4 |  | PDB identifier: a digit then three letters or digits |
| FK | allele_id | HLA allele in the structure | INTEGER |  | FOREIGN KEY to hla_allele |  |
|  | resolution_a | Crystallographic resolution | resolution_angstrom | 4, 2 |  | Over 0.5 and up to 10.0 angstroms |
|  | has_tcr | True if a T-cell receptor is bound | BOOLEAN |  | NOT NULL |  |
|  | deposition_year | Year deposited in the PDB | SMALLINT |  |  | Between 1975 and 2100 if given |
| FK | pmid | Paper describing the structure | pubmed_id |  | FOREIGN KEY to publication | Positive integer |
|  | has_chain_breaks | True if a chain has unmodeled gaps | BOOLEAN |  | NOT NULL |  |
|  | notes | Free-text remarks | TEXT |  |  |  |

## structure_chain

One row per chain per structure. Role is stored, never inferred from the letter.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK, FK | pdb_id |  | pdb_id | 4 | FOREIGN KEY to structure | PDB identifier: a digit then three letters or digits |
| PK | chain_letter |  | CHAR | 1 |  | A single letter or digit |
|  | role | What the chain is, stored rather than inferred | chain_role |  | NOT NULL | One of: mhc_alpha, mhc_beta, peptide, tcr_alpha, tcr_beta, other |
| FK | epitope_id | Epitope this chain is, for peptide chains | VARCHAR | 4 | FOREIGN KEY to epitope |  |
|  | seq_length | Length in amino acids | INTEGER |  |  |  |
|  | sequence | Chain sequence | aa_sequence |  |  | Amino-acid letters only, at least one |
|  |  | *Table rules* |  |  |  | Only peptide chains carry an epitope · Stated length must match the sequence |

## tool_template

Which structures a prediction tool holds as templates. Needed to detect  circular validation.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK, FK | tool_id |  | INTEGER |  | FOREIGN KEY to software_tool |  |
| PK, FK | pdb_id |  | pdb_id | 4 | FOREIGN KEY to structure | PDB identifier: a digit then three letters or digits |
|  | is_binary | True if the template has no T-cell receptor | BOOLEAN |  | NOT NULL |  |

## model_run

One structure-prediction job: tool, peptide, template and conditions.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | run_id |  | INTEGER |  |  |  |
| FK | tool_id | Program that produced the model | INTEGER |  | FOREIGN KEY to software_tool; NOT NULL; UNIQUE |  |
| FK | epitope_id | Peptide modeled | VARCHAR | 4 | FOREIGN KEY to epitope; NOT NULL; UNIQUE |  |
| FK | template_pdb | Template chosen for the model | pdb_id | 4 | FOREIGN KEY to structure | PDB identifier: a digit then three letters or digits |
|  | condition_label | Which withholding condition this run is | VARCHAR | 60 | NOT NULL; UNIQUE |  |
|  | binary_only | True if only receptor-only templates were allowed | BOOLEAN |  | NOT NULL |  |
|  | n_templates | Templates available to the run | INTEGER |  |  | Positive if given |
|  | wall_clock_s | Run time in seconds | NUMERIC | 9, 1 |  | Positive if given |
|  | disk_mb | Disk used, in megabytes | NUMERIC | 9, 2 |  | 0 or more if given |
|  | run_date | Date the model was built | DATE |  | NOT NULL |  |
|  | notes | Free-text remarks | TEXT |  |  |  |

## rmsd_measurement

Model-versus-reference agreement in angstroms. Lower is closer.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | measurement_id |  | INTEGER |  |  |  |
| FK | run_id | Model being compared, if a model | INTEGER |  | FOREIGN KEY to model_run |  |
|  | model_label | Which model of the run | VARCHAR | 20 |  |  |
| FK | mobile_pdb | Crystal being compared, if a crystal | pdb_id | 4 | FOREIGN KEY to structure | PDB identifier: a digit then three letters or digits |
|  | mobile_chain_set | Chains used from the mobile structure | VARCHAR | 10 |  |  |
| FK | target_pdb | Structure compared against | pdb_id | 4 | FOREIGN KEY to structure; NOT NULL | PDB identifier: a digit then three letters or digits |
|  | target_chain_set | Chains used from the target | VARCHAR | 10 |  | Letters and digits only |
|  | n_mhc_ca | Receptor alpha carbons superposed | INTEGER |  |  |  |
|  | mhc_fit_rmsd_a | Receptor fit deviation | rmsd_angstrom | 7, 3 |  | 0 to 500 angstroms |
|  | n_peptide_ca | Peptide alpha carbons compared | INTEGER |  |  |  |
|  | peptide_rmsd_a | Whole-peptide deviation | rmsd_angstrom | 7, 3 |  | 0 to 500 angstroms |
|  | n_core_ca | Core alpha carbons compared | INTEGER |  |  | 9 at most -- the core is a 9-mer |
|  | core_rmsd_a | Binding-core deviation, the headline number | rmsd_angstrom | 7, 3 |  | 0 to 500 angstroms |
|  | shared_run_len | Longest stretch of residues present in both | INTEGER |  |  |  |
|  | note | Free-text remarks | TEXT |  |  |  |
|  |  | *Table rules* |  |  |  | A measurement names a model or a crystal, never both · A model comparison carries a model label; a crystal comparison carries a chain set · Nothing is compared with itself · Core atoms cannot outnumber peptide atoms · Each deviation and its atom count are present or absent together |

## binding_score

Interface scores per model. tool_id is the scorer, not the modeler.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | score_id |  | INTEGER |  |  |  |
| FK | run_id | Model that was scored | INTEGER |  | FOREIGN KEY to model_run; NOT NULL; UNIQUE |  |
| FK | tool_id | Program that did the scoring | INTEGER |  | FOREIGN KEY to software_tool; NOT NULL; UNIQUE |  |
|  | delta_g_kcal_mol | Predicted binding free energy | NUMERIC | 7, 3 |  | Negative -- binding is favorable |
|  | predicted_kd_m | Predicted dissociation constant | NUMERIC | 20, 15 |  | Positive if given |
|  | n_contacts | Interface residue contacts | INTEGER |  |  | Positive if given |
|  | scored_on | Date scored | DATE |  | NOT NULL |  |
|  | notes | Free-text remarks | TEXT |  |  |  |

## verification_audit

Append-only history of epitope verification changes. Written by trigger.

| Key | Field Name | Caption | Data Type | Field Size | Notes | Constraints |
| --- | --- | --- | --- | --- | --- | --- |
| PK | audit_id |  | INTEGER |  |  |  |
| FK | epitope_id | Epitope whose status changed | VARCHAR | 4 | FOREIGN KEY to epitope; NOT NULL |  |
|  | old_verified | Status before the change | BOOLEAN |  |  |  |
|  | new_verified | Status after the change | BOOLEAN |  | NOT NULL |  |
| FK | evidence_pmid | Paper the change rests on | pubmed_id |  | FOREIGN KEY to publication | Positive integer |
|  | changed_by | Database user who made the change | VARCHAR | 64 | NOT NULL |  |
|  | changed_at | When the change was made | TIMESTAMPTZ |  | NOT NULL |  |
|  | reason | Why the status changed | TEXT |  |  |  |

Constraints spanning more than one field are shown as *Table rules* for the three tables where the rule is the design. The complete set, with indexes and referential actions, is in `sql/01_schema.sql`.
