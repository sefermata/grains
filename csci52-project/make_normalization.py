#!/usr/bin/env python3
"""Generate docs/NORMALIZATION.md from the source CSV headers and the schema.

Contributors: Sarah Foster (sole author)

    python3 make_normalization.py

The format follows the complete sample design the instructor supplied: one
table per source file, with the columns

    Raw Data | Sort Data | Remove Duplicates | Rename to Understandable | Tables

The point of the layout is that a reader can follow one field left to right,
so the three working columns are aligned row by row: line N of Sort Data,
Remove Duplicates and Rename to Understandable are the same field at three
stages. A blank in Remove Duplicates means the field was dropped there; a
blank in Sort Data means the field is new and has no raw source.

An earlier version of this document was a 1,500-word essay on 1NF, 2NF and
3NF. The sample does the same work as a worksheet, which is what this
produces instead.

Three things are checked rather than trusted, because all three have been
wrong by hand before:

  * every raw name used must really appear in that CSV's header row, and
    every header must be accounted for somewhere;
  * every renamed name must really exist in its table in sql/01_schema.sql;
  * every table in the schema must be accounted for by some section.

The script exits with an error rather than writing a document that disagrees
with the files it describes.
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCHEMA = HERE / "sql" / "01_schema.sql"
OUT = HERE / "docs" / "NORMALIZATION.md"

sys.path.insert(0, str(HERE))
from make_data_dictionary import parse  # noqa: E402

# ---------------------------------------------------------------------------
# The decomposition. Each source file has a list of groups, one per table it
# becomes, and each group is a list of (sort, dedup, rename) triples -- one
# triple per line of the finished table, so the columns line up.
#
#   ("celiac_status", "", "")       a raw column dropped at the dedup step
#   ("", "", "grain_id*")           a field added by the design
#   ("length", "length", "seq_length")   carried through and renamed
#
# A trailing "*" marks a key field, as the sample marks them.
# ---------------------------------------------------------------------------
SOURCES = [
    {
        "file": "data/reference/grains.csv",
        "title": "grains.csv — 16 rows, one per grain",
        "groups": [
            {"table": "protein_family", "rows": [
                ("storage_protein_family", "family_id*", "family_id*"),
                ("", "family_name", "family_name"),
                ("", "is_prolamin", "is_prolamin"),
                ("", "description", "description"),
            ]},
            {"table": "grain", "rows": [
                ("", "", "grain_id*"),
                ("common_name", "common_name", "common_name"),
                ("species", "species", "species"),
                ("ncbi_taxon_id", "ncbi_taxon_id", "ncbi_taxon_id"),
                ("tribe_or_group", "tribe_or_group", "tribe_or_group"),
                ("storage_protein_family", "storage_protein_family*",
                 "family_id*"),
                ("celiac_status", "celiac_status", "status"),
                ("status_confidence", "status_confidence", "confidence"),
                ("", "", "status_pmid"),
                ("notes", "notes", "notes"),
            ]},
        ],
        "dropped": [
            "`storage_protein_family` held two facts in one cell — "
            "`setarin (prolamin)`. It becomes `family_name` plus "
            "`is_prolamin`, in their own table.",
            "`status_pmid` is new: `status_confidence` said `established` on "
            "every row, with no author and no paper.",
        ],
    },
    {
        "file": "data/reference/peptides.csv",
        "title": "peptides.csv — 17 rows, one per T-cell epitope",
        "groups": [
            {"table": "epitope", "rows": [
                ("epitope_id", "epitope_id*", "epitope_id*"),
                ("canonical_name", "canonical_name", "canonical_name"),
                ("uniprot_accession", "uniprot_accession*",
                 "source_accession*"),
                ("source_protein", "", ""),
                ("source_grain", "", ""),
                ("core_9mer", "core_9mer", "core_9mer"),
                ("extended_sequence", "extended_sequence",
                 "extended_sequence"),
                ("", "", "spans_multiple_epitopes"),
                ("uniprot_range", "uniprot_range", "range_start"),
                ("", "", "range_end"),
                ("form", "form", "form"),
                ("category", "category", "category"),
                ("immunodominant", "immunodominant", "is_immunodominant"),
                ("iedb_id", "iedb_id", "iedb_id"),
                ("verified", "verified", "is_verified"),
                ("notes", "notes", "notes"),
            ]},
            {"table": "hla_allele", "rows": [
                ("restriction", "allele_id*", "allele_id*"),
                ("", "allele_name", "allele_name"),
                ("", "alpha_chain", "alpha_chain"),
                ("", "beta_chain", "beta_chain"),
                ("", "mhc_class", "mhc_class"),
            ]},
            {"table": "epitope_restriction", "rows": [
                ("", "epitope_id*", "epitope_id*"),
                ("restriction", "restriction*", "allele_id*"),
                ("", "is_primary", "is_primary"),
            ]},
            {"table": "publication", "rows": [
                ("source_pmid", "source_pmid*", "pmid*"),
                ("", "title", "title"),
                ("", "first_author", "first_author"),
                ("", "journal", "journal"),
                ("", "pub_year", "pub_year"),
                ("", "doi", "doi"),
                ("", "is_paywalled", "is_paywalled"),
            ]},
            {"table": "epitope_publication", "rows": [
                ("", "epitope_id*", "epitope_id*"),
                ("source_pmid", "source_pmid*", "pmid*"),
                ("", "evidence_role", "evidence_role"),
            ]},
        ],
        "dropped": [
            "`source_pmid` held a list — `22322673;20650871`. Seven of 17 "
            "rows, 24 values. `restriction` held a list of alleles. Both "
            "become their own tables.",
            "`source_protein` and `source_grain` are reachable through "
            "`uniprot_accession`, so both go. Twelve rows said `wheat`, "
            "which matches no grain.",
            "`uniprot_range` held `123-145` in one cell; it becomes "
            "`range_start` and `range_end`.",
        ],
    },
    {
        "file": "data/processed/proteome_index.csv",
        "title": "proteome_index.csv — 1,595 rows, one per protein",
        "groups": [
            {"table": "protein", "rows": [
                ("accession", "accession*", "accession*"),
                ("common_name", "common_name*", "grain_id*"),
                ("celiac_status", "", ""),
                ("family", "family*", "family_id*"),
                ("entry_name", "entry_name", "entry_name"),
                ("protein_name", "protein_name", "protein_name"),
                ("length", "length", "seq_length"),
                ("reviewed", "reviewed", "is_reviewed"),
                ("", "", "retrieved_on"),
            ]},
        ],
        "dropped": [
            "`celiac_status` describes the grain, not the protein, and "
            "repeated on all 1,595 rows. It moves to `grain`, reached by "
            "`grain_id`.",
        ],
    },
    {
        "file": "data/processed/targets.csv",
        "title": "targets.csv — one row per crystal structure",
        "groups": [
            {"table": "structure", "rows": [
                ("pdb_id", "pdb_id*", "pdb_id*"),
                ("allele", "allele*", "allele_id*"),
                ("resolution_A", "resolution_A", "resolution_a"),
                ("has_TCR", "has_TCR", "has_tcr"),
                ("", "", "deposition_year"),
                ("reference_pmid", "reference_pmid*", "pmid*"),
                ("", "", "has_chain_breaks"),
                ("notes", "notes", "notes"),
            ]},
            {"table": "structure_chain", "rows": [
                ("pdb_id", "pdb_id*", "pdb_id*"),
                ("", "chain_letter*", "chain_letter*"),
                ("", "role", "role"),
                ("peptide_epitope_id", "peptide_epitope_id*", "epitope_id*"),
                ("", "seq_length", "seq_length"),
                ("peptide_seq", "peptide_seq", "sequence"),
            ]},
        ],
        "dropped": [
            "A chain's role belongs to the chain, not to the structure "
            "holding it. In 4OZI chain J binds chains A and B — pairing by "
            "letter gave a 62 Å error.",
        ],
    },
    {
        "file": "data/processed/rmsd_validation.csv",
        "title": "rmsd_validation.csv, rmsd_pandora.csv, rmsd_baseline.csv "
                 "— 184 rows, identical headers",
        "groups": [
            {"table": "software_tool", "rows": [
                ("comparison", "tool_id*", "tool_id*"),
                ("", "tool_name", "tool_name"),
                ("", "tool_version", "tool_version"),
                ("", "role", "role"),
                ("", "output_is_scorable", "output_is_scorable"),
                ("", "license_note", "license_note"),
            ]},
            {"table": "model_run", "rows": [
                ("", "run_id*", "run_id*"),
                ("", "tool_id*", "tool_id*"),
                ("", "epitope_id*", "epitope_id*"),
                ("", "template_pdb*", "template_pdb*"),
                ("comparison", "comparison", "condition_label"),
                ("", "binary_only", "binary_only"),
                ("", "n_templates", "n_templates"),
                ("", "wall_clock_s", "wall_clock_s"),
                ("", "disk_mb", "disk_mb"),
                ("", "run_date", "run_date"),
                ("", "notes", "notes"),
            ]},
            {"table": "rmsd_measurement", "rows": [
                ("", "", "measurement_id*"),
                ("", "run_id*", "run_id*"),
                ("", "model_label", "model_label"),
                ("mobile", "mobile*", "mobile_pdb*"),
                ("", "", "mobile_chain_set"),
                ("target", "target*", "target_pdb*"),
                ("", "", "target_chain_set"),
                ("n_mhc_ca", "n_mhc_ca", "n_mhc_ca"),
                ("mhc_fit_rmsd_A", "mhc_fit_rmsd_A", "mhc_fit_rmsd_a"),
                ("n_peptide_ca", "n_peptide_ca", "n_peptide_ca"),
                ("peptide_rmsd_A", "peptide_rmsd_A", "peptide_rmsd_a"),
                ("n_core_ca", "n_core_ca", "n_core_ca"),
                ("core_rmsd_A", "core_rmsd_A", "core_rmsd_a"),
                ("", "", "shared_run_len"),
                ("mobile_peptide_seq", "", ""),
                ("target_peptide_seq", "", ""),
                ("note", "note", "note"),
            ]},
        ],
        "dropped": [
            "`comparison` packed the run, its template and its condition "
            "into one string, so nothing could be grouped. It becomes "
            "`model_run` plus `condition_label`.",
            "`mobile_peptide_seq` and `target_peptide_seq` duplicate "
            "`structure_chain.sequence`, so both go.",
        ],
    },
]

# Two tables hold no raw data at all; they exist for rows the database writes.
DERIVED = ["binding_score", "tool_template", "verification_audit"]


def grid_table(headers, blocks, widths):
    """Render a pandoc grid table. Each block is a list of columns of lines."""
    def rule(ch):
        return "+" + "+".join(ch * (w + 2) for w in widths) + "+"

    def render(cells):
        height = max(len(c) for c in cells)
        out = []
        for i in range(height):
            parts = []
            for cell, w in zip(cells, widths):
                text = cell[i] if i < len(cell) else ""
                if len(text) > w:
                    sys.exit(f"ERROR: cell wider than its column: {text!r}")
                parts.append(" " + text.ljust(w) + " ")
            out.append("|" + "|".join(parts) + "|")
        return out

    lines = [rule("-")]
    lines += render([[h] for h in headers])
    lines.append(rule("="))
    for cells in blocks:
        lines += render(cells)
        lines.append(rule("-"))
    return lines


def main():
    tables, *_ = parse(SCHEMA.read_text(encoding="utf-8"))
    schema = {t["name"]: {c["name"] for c in t["cols"]} for t in tables}

    problems = []
    covered = set(DERIVED)

    for src in SOURCES:
        path = REPO / src["file"]
        if not path.exists():
            problems.append(f"{src['file']}: file not found")
            continue
        with path.open(newline="", encoding="utf-8") as fh:
            src["header"] = next(csv.reader(fh))
        raw = set(src["header"])

        used = set()
        for g in src["groups"]:
            covered.add(g["table"])
            if g["table"] not in schema:
                problems.append(f"{src['file']}: no table '{g['table']}'")
                continue
            for sort, _dedup, rename in g["rows"]:
                if sort:
                    if sort not in raw:
                        problems.append(
                            f"{src['file']}: '{sort}' is not in the header row")
                    used.add(sort)
                if rename and rename.rstrip("*") not in schema[g["table"]]:
                    problems.append(
                        f"{src['file']}: renames to '{rename}', which "
                        f"{g['table']} does not have")

        for name in raw - used:
            problems.append(
                f"{src['file']}: header column '{name}' is unaccounted for")

    for name in DERIVED:
        if name not in schema:
            problems.append(f"DERIVED names '{name}', not a table")
    missing = sorted(set(schema) - covered)
    if missing:
        problems.append("tables no section accounts for: " + ", ".join(missing))

    if problems:
        sys.exit("ERROR:\n  " + "\n  ".join(problems))

    W = []
    w = W.append
    w("# Database Normalization")
    w("")
    w("ImmunoLabs · Epitope Provenance Database · CSCI 52 · Sarah Foster")
    w("")
    w("Each table takes one source CSV from its raw columns to the tables it "
      "becomes. Read a line straight across to follow one field through the "
      "stages. A blank under *Remove Duplicates* means the field was dropped "
      "there; a blank under *Sort Data* means it is new. A trailing `*` "
      "marks a key field.")
    w("")

    headers = ["Raw Data", "Sort Data", "Remove Duplicates",
               "Rename to Understandable", "Tables"]

    for src in SOURCES:
        w(f"## {src['title']}")
        w("")

        blocks = []
        for i, g in enumerate(src["groups"]):
            blocks.append([
                list(src["header"]) if i == 0 else [""],
                [r[0] for r in g["rows"]],
                [r[1] for r in g["rows"]],
                [r[2] for r in g["rows"]],
                [g["table"]],
            ])

        widths = [max([len(headers[i])]
                      + [len(line) for b in blocks for line in b[i]])
                  for i in range(5)]
        W.extend(grid_table(headers, blocks, widths))
        w("")
        for note in src["dropped"]:
            w(f"- {note}")
        w("")

    w("## Tables with no raw source")
    w("")
    w(", ".join(f"`{n}`" for n in DERIVED) + " hold rows the database writes "
      "itself, so they have no CSV to normalize.")
    w("")
    w(f"**Result: {len(schema)} tables, "
      f"{sum(len(c) for c in schema.values())} fields**, each related to at "
      "least two others. Types and constraints are in the data dictionary.")

    OUT.write_text("\n".join(W) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(HERE)}")
    print(f"  {len(SOURCES)} source files, {len(schema)} tables, all checked")


if __name__ == "__main__":
    main()
