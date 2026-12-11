# Database Normalization

ImmunoLabs · Epitope Provenance Database · CSCI 52 · Sarah Foster

Each table takes one source CSV from its raw columns to the tables it becomes. Read a line straight across to follow one field through the stages. A blank under *Remove Duplicates* means the field was dropped there; a blank under *Sort Data* means it is new. A trailing `*` marks a key field.

## grains.csv — 16 rows, one per grain

+------------------------+------------------------+-------------------------+--------------------------+----------------+
| Raw Data               | Sort Data              | Remove Duplicates       | Rename to Understandable | Tables         |
+========================+========================+=========================+==========================+================+
| common_name            | storage_protein_family | family_id*              | family_id*               | protein_family |
| species                |                        | family_name             | family_name              |                |
| ncbi_taxon_id          |                        | is_prolamin             | is_prolamin              |                |
| tribe_or_group         |                        | description             | description              |                |
| storage_protein_family |                        |                         |                          |                |
| celiac_status          |                        |                         |                          |                |
| status_confidence      |                        |                         |                          |                |
| notes                  |                        |                         |                          |                |
+------------------------+------------------------+-------------------------+--------------------------+----------------+
|                        |                        |                         | grain_id*                | grain          |
|                        | common_name            | common_name             | common_name              |                |
|                        | species                | species                 | species                  |                |
|                        | ncbi_taxon_id          | ncbi_taxon_id           | ncbi_taxon_id            |                |
|                        | tribe_or_group         | tribe_or_group          | tribe_or_group           |                |
|                        | storage_protein_family | storage_protein_family* | family_id*               |                |
|                        | celiac_status          | celiac_status           | status                   |                |
|                        | status_confidence      | status_confidence       | confidence               |                |
|                        |                        |                         | status_pmid              |                |
|                        | notes                  | notes                   | notes                    |                |
+------------------------+------------------------+-------------------------+--------------------------+----------------+

- `storage_protein_family` held two facts in one cell — `setarin (prolamin)`. It becomes `family_name` plus `is_prolamin`, in their own table.
- `status_pmid` is new: `status_confidence` said `established` on every row, with no author and no paper.

## peptides.csv — 17 rows, one per T-cell epitope

+-------------------+-------------------+--------------------+--------------------------+---------------------+
| Raw Data          | Sort Data         | Remove Duplicates  | Rename to Understandable | Tables              |
+===================+===================+====================+==========================+=====================+
| epitope_id        | epitope_id        | epitope_id*        | epitope_id*              | epitope             |
| canonical_name    | canonical_name    | canonical_name     | canonical_name           |                     |
| restriction       | uniprot_accession | uniprot_accession* | source_accession*        |                     |
| source_protein    | source_protein    |                    |                          |                     |
| source_grain      | source_grain      |                    |                          |                     |
| core_9mer         | core_9mer         | core_9mer          | core_9mer                |                     |
| extended_sequence | extended_sequence | extended_sequence  | extended_sequence        |                     |
| form              |                   |                    | spans_multiple_epitopes  |                     |
| category          | uniprot_range     | uniprot_range      | range_start              |                     |
| immunodominant    |                   |                    | range_end                |                     |
| source_pmid       | form              | form               | form                     |                     |
| uniprot_accession | category          | category           | category                 |                     |
| uniprot_range     | immunodominant    | immunodominant     | is_immunodominant        |                     |
| iedb_id           | iedb_id           | iedb_id            | iedb_id                  |                     |
| verified          | verified          | verified           | is_verified              |                     |
| notes             | notes             | notes              | notes                    |                     |
+-------------------+-------------------+--------------------+--------------------------+---------------------+
|                   | restriction       | allele_id*         | allele_id*               | hla_allele          |
|                   |                   | allele_name        | allele_name              |                     |
|                   |                   | alpha_chain        | alpha_chain              |                     |
|                   |                   | beta_chain         | beta_chain               |                     |
|                   |                   | mhc_class          | mhc_class                |                     |
+-------------------+-------------------+--------------------+--------------------------+---------------------+
|                   |                   | epitope_id*        | epitope_id*              | epitope_restriction |
|                   | restriction       | restriction*       | allele_id*               |                     |
|                   |                   | is_primary         | is_primary               |                     |
+-------------------+-------------------+--------------------+--------------------------+---------------------+
|                   | source_pmid       | source_pmid*       | pmid*                    | publication         |
|                   |                   | title              | title                    |                     |
|                   |                   | first_author       | first_author             |                     |
|                   |                   | journal            | journal                  |                     |
|                   |                   | pub_year           | pub_year                 |                     |
|                   |                   | doi                | doi                      |                     |
|                   |                   | is_paywalled       | is_paywalled             |                     |
+-------------------+-------------------+--------------------+--------------------------+---------------------+
|                   |                   | epitope_id*        | epitope_id*              | epitope_publication |
|                   | source_pmid       | source_pmid*       | pmid*                    |                     |
|                   |                   | evidence_role      | evidence_role            |                     |
+-------------------+-------------------+--------------------+--------------------------+---------------------+

- `source_pmid` held a list — `22322673;20650871`. Seven of 17 rows, 24 values. `restriction` held a list of alleles. Both become their own tables.
- `source_protein` and `source_grain` are reachable through `uniprot_accession`, so both go. Twelve rows said `wheat`, which matches no grain.
- `uniprot_range` held `123-145` in one cell; it becomes `range_start` and `range_end`.

## proteome_index.csv — 1,595 rows, one per protein

+---------------+---------------+-------------------+--------------------------+---------+
| Raw Data      | Sort Data     | Remove Duplicates | Rename to Understandable | Tables  |
+===============+===============+===================+==========================+=========+
| common_name   | accession     | accession*        | accession*               | protein |
| celiac_status | common_name   | common_name*      | grain_id*                |         |
| family        | celiac_status |                   |                          |         |
| accession     | family        | family*           | family_id*               |         |
| entry_name    | entry_name    | entry_name        | entry_name               |         |
| protein_name  | protein_name  | protein_name      | protein_name             |         |
| length        | length        | length            | seq_length               |         |
| reviewed      | reviewed      | reviewed          | is_reviewed              |         |
|               |               |                   | retrieved_on             |         |
+---------------+---------------+-------------------+--------------------------+---------+

- `celiac_status` describes the grain, not the protein, and repeated on all 1,595 rows. It moves to `grain`, reached by `grain_id`.

## targets.csv — one row per crystal structure

+--------------------+--------------------+---------------------+--------------------------+-----------------+
| Raw Data           | Sort Data          | Remove Duplicates   | Rename to Understandable | Tables          |
+====================+====================+=====================+==========================+=================+
| pdb_id             | pdb_id             | pdb_id*             | pdb_id*                  | structure       |
| allele             | allele             | allele*             | allele_id*               |                 |
| peptide_seq        | resolution_A       | resolution_A        | resolution_a             |                 |
| peptide_epitope_id | has_TCR            | has_TCR             | has_tcr                  |                 |
| resolution_A       |                    |                     | deposition_year          |                 |
| has_TCR            | reference_pmid     | reference_pmid*     | pmid*                    |                 |
| reference_pmid     |                    |                     | has_chain_breaks         |                 |
| notes              | notes              | notes               | notes                    |                 |
+--------------------+--------------------+---------------------+--------------------------+-----------------+
|                    | pdb_id             | pdb_id*             | pdb_id*                  | structure_chain |
|                    |                    | chain_letter*       | chain_letter*            |                 |
|                    |                    | role                | role                     |                 |
|                    | peptide_epitope_id | peptide_epitope_id* | epitope_id*              |                 |
|                    |                    | seq_length          | seq_length               |                 |
|                    | peptide_seq        | peptide_seq         | sequence                 |                 |
+--------------------+--------------------+---------------------+--------------------------+-----------------+

- A chain's role belongs to the chain, not to the structure holding it. In 4OZI chain J binds chains A and B — pairing by letter gave a 62 Å error.

## rmsd_validation.csv, rmsd_pandora.csv, rmsd_baseline.csv — 184 rows, identical headers

+--------------------+--------------------+--------------------+--------------------------+------------------+
| Raw Data           | Sort Data          | Remove Duplicates  | Rename to Understandable | Tables           |
+====================+====================+====================+==========================+==================+
| comparison         | comparison         | tool_id*           | tool_id*                 | software_tool    |
| mobile             |                    | tool_name          | tool_name                |                  |
| target             |                    | tool_version       | tool_version             |                  |
| n_mhc_ca           |                    | role               | role                     |                  |
| mhc_fit_rmsd_A     |                    | output_is_scorable | output_is_scorable       |                  |
| n_peptide_ca       |                    | license_note       | license_note             |                  |
| peptide_rmsd_A     |                    |                    |                          |                  |
| n_core_ca          |                    |                    |                          |                  |
| core_rmsd_A        |                    |                    |                          |                  |
| mobile_peptide_seq |                    |                    |                          |                  |
| target_peptide_seq |                    |                    |                          |                  |
| note               |                    |                    |                          |                  |
+--------------------+--------------------+--------------------+--------------------------+------------------+
|                    |                    | run_id*            | run_id*                  | model_run        |
|                    |                    | tool_id*           | tool_id*                 |                  |
|                    |                    | epitope_id*        | epitope_id*              |                  |
|                    |                    | template_pdb*      | template_pdb*            |                  |
|                    | comparison         | comparison         | condition_label          |                  |
|                    |                    | binary_only        | binary_only              |                  |
|                    |                    | n_templates        | n_templates              |                  |
|                    |                    | wall_clock_s       | wall_clock_s             |                  |
|                    |                    | disk_mb            | disk_mb                  |                  |
|                    |                    | run_date           | run_date                 |                  |
|                    |                    | notes              | notes                    |                  |
+--------------------+--------------------+--------------------+--------------------------+------------------+
|                    |                    |                    | measurement_id*          | rmsd_measurement |
|                    |                    | run_id*            | run_id*                  |                  |
|                    |                    | model_label        | model_label              |                  |
|                    | mobile             | mobile*            | mobile_pdb*              |                  |
|                    |                    |                    | mobile_chain_set         |                  |
|                    | target             | target*            | target_pdb*              |                  |
|                    |                    |                    | target_chain_set         |                  |
|                    | n_mhc_ca           | n_mhc_ca           | n_mhc_ca                 |                  |
|                    | mhc_fit_rmsd_A     | mhc_fit_rmsd_A     | mhc_fit_rmsd_a           |                  |
|                    | n_peptide_ca       | n_peptide_ca       | n_peptide_ca             |                  |
|                    | peptide_rmsd_A     | peptide_rmsd_A     | peptide_rmsd_a           |                  |
|                    | n_core_ca          | n_core_ca          | n_core_ca                |                  |
|                    | core_rmsd_A        | core_rmsd_A        | core_rmsd_a              |                  |
|                    |                    |                    | shared_run_len           |                  |
|                    | mobile_peptide_seq |                    |                          |                  |
|                    | target_peptide_seq |                    |                          |                  |
|                    | note               | note               | note                     |                  |
+--------------------+--------------------+--------------------+--------------------------+------------------+

- `comparison` packed the run, its template and its condition into one string, so nothing could be grouped. It becomes `model_run` plus `condition_label`.
- `mobile_peptide_seq` and `target_peptide_seq` duplicate `structure_chain.sequence`, so both go.

## Tables with no raw source

`binding_score`, `tool_template`, `verification_audit` hold rows the database writes itself, so they have no CSV to normalize.

**Result: 16 tables, 120 fields**, each related to at least two others. Types and constraints are in the data dictionary.
