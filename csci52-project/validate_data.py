#!/usr/bin/env python3
"""Check the research project's CSVs against the constraints in sql/01_schema.sql.

Contributors: S. Foster (sole author)

    python3 validate_data.py

Every failure reported here is a row PostgreSQL would reject on load. Running
this before a load turns a failed server session into a two-second local check.

It found two real problems the first time it ran, and both were the schema being
wrong rather than the data: oat's toxicity confidence is recorded as 'contested',
which the status_confidence enum did not list, and the two 33-mer rows carry no
single 9-residue core because they span six overlapping epitopes, which the
NOT NULL on epitope.core_9mer did not allow for.

The checks are written out literally rather than parsed back out of the DDL. That
is deliberate: a checker that derives its rules from the same file it is checking
would agree with the schema by construction, including where the schema is wrong.
Stating them twice means a disagreement is visible.
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent  # the research project, whose CSVs are read only

REFERENCE = REPO / "data" / "reference"
PROCESSED = REPO / "data" / "processed"

AMINO_ACIDS = set("ACDEFGHIKLMNPQRSTVWY")

# Mirrors the uniprot_accession domain in 01_schema.sql.
ACCESSION_RE = re.compile(
    r"^[OPQ][0-9][A-Z0-9]{3}[0-9]$|^[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}$"
)
BINOMIAL_RE = re.compile(r"^[A-Z][a-z]+ [a-z]")

CELIAC_STATUS = {"toxic", "safe", "intermediate"}
STATUS_CONFIDENCE = {"established", "probable", "contested", "uncertain"}
# The source file's categories, and what each becomes in the database. The
# file's tokens pack two facts together -- a toxicity and a role -- and the
# toxicity half is already reachable through the accession, so only the role
# survives. 'toxic_context' maps to 'canonical' rather than to a category of
# its own: being a long multi-core peptide is an independent fact carried by
# epitope.spans_multiple_epitopes, because C02 is both a context peptide and
# a native control and one column cannot hold both.
CATEGORY_MAP = {
    "toxic_canonical": "canonical",
    "toxic_context": "canonical",
    "native_pair": "native_control",
    "intermediate_oat": "candidate",
}
EPITOPE_CATEGORY = set(CATEGORY_MAP)
PEPTIDE_FORM = {"native", "deamidated"}

failures = []


def check(label, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'}  {label}")
    if not ok:
        if detail:
            print(f"        {detail}")
        failures.append(label)


def read(path):
    if not path.exists():
        sys.exit(f"ERROR: {path} not found")
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def check_proteins():
    rows = read(PROCESSED / "proteome_index.csv")
    accessions = [r["accession"] for r in rows]

    duplicated = [a for a, n in Counter(accessions).items() if n > 1]
    check(
        f"protein.accession is unique ({len(accessions)} rows)",
        not duplicated,
        f"{len(duplicated)} duplicated, e.g. {duplicated[:5]}",
    )

    malformed = sorted(a for a in set(accessions) if not ACCESSION_RE.match(a))
    check(
        "protein.accession matches the uniprot_accession domain",
        not malformed,
        f"{len(malformed)} malformed, e.g. {malformed[:5]}",
    )

    overlong = sorted(a for a in set(accessions) if len(a) > 10)
    check("protein.accession fits varchar(10)", not overlong, f"e.g. {overlong[:5]}")

    out_of_range = [
        (r["accession"], r["length"]) for r in rows if not 20 <= int(r["length"]) <= 5000
    ]
    check(
        "protein.seq_length is between 20 and 5000",
        not out_of_range,
        f"{len(out_of_range)} outside, e.g. {out_of_range[:5]}",
    )
    return rows


def check_grains():
    rows = read(REFERENCE / "grains.csv")

    bad_species = [r["species"] for r in rows if not BINOMIAL_RE.match(r["species"])]
    check("grain.species looks binomial", not bad_species, f"{bad_species}")

    bad_status = sorted({r["celiac_status"] for r in rows} - CELIAC_STATUS)
    check("grain.status fits the celiac_status enum", not bad_status, f"unexpected: {bad_status}")

    bad_confidence = sorted({r["status_confidence"] for r in rows} - STATUS_CONFIDENCE)
    check(
        "grain.confidence fits the status_confidence enum",
        not bad_confidence,
        f"unexpected: {bad_confidence}",
    )

    missing_notes = [
        r["common_name"]
        for r in rows
        if r["status_confidence"] == "uncertain" and not r["notes"].strip()
    ]
    check("grains with uncertain status carry notes", not missing_notes, f"{missing_notes}")

    # grain_contested_needs_evidence. The CSV has no status_pmid column -- the
    # citations are in prose inside notes -- so this check reports what the
    # loader will have to supply rather than passing or failing on the file.
    contested = [r["common_name"] for r in rows if r["status_confidence"] == "contested"]
    pmids_in_notes = {
        r["common_name"]: re.findall(r"\b\d{7,8}\b", r["notes"]) for r in rows
    }
    unsourced = [n for n in contested if not pmids_in_notes.get(n)]
    check(
        f"every contested grain has a PMID available for status_pmid ({contested})",
        not unsourced,
        f"no PMID found in notes for: {unsourced} -- status_pmid must be supplied by hand",
    )
    return rows


def check_epitopes(protein_rows):
    rows = read(REFERENCE / "peptides.csv")
    known_accessions = {r["accession"] for r in protein_rows}

    bad_id = [r["epitope_id"] for r in rows if not re.match(r"^[ENC][0-9]{2}$", r["epitope_id"])]
    check("epitope_id matches ^[ENC][0-9]{2}$", not bad_id, f"{bad_id}")

    # A core may be absent, but when present it is exactly nine residues.
    bad_core = [
        r["epitope_id"]
        for r in rows
        if r["core_9mer"] and not re.match(r"^[ACDEFGHIKLMNPQRSTVWY]{9}$", r["core_9mer"])
    ]
    check("core_9mer, where present, is 9 standard residues", not bad_core, f"{bad_core}")

    coreless = [r["epitope_id"] for r in rows if not r["core_9mer"]]
    check(
        "coreless rows are the known multi-epitope context peptides",
        set(coreless) <= {"C01", "C02"},
        f"unexpected coreless rows: {sorted(set(coreless) - {'C01', 'C02'})}",
    )

    bad_extended = [r["epitope_id"] for r in rows if set(r["extended_sequence"]) - AMINO_ACIDS]
    check("extended_sequence uses standard residues only", not bad_extended, f"{bad_extended}")

    not_contained = [
        r["epitope_id"]
        for r in rows
        if r["core_9mer"] and r["core_9mer"] not in r["extended_sequence"]
    ]
    check("core_9mer occurs within extended_sequence", not not_contained, f"{not_contained}")

    deamidated_without_e = [
        r["epitope_id"]
        for r in rows
        if r["form"] == "deamidated" and "E" not in r["extended_sequence"]
    ]
    check(
        "deamidated rows contain at least one E",
        not deamidated_without_e,
        f"{deamidated_without_e}",
    )

    bad_form = sorted({r["form"] for r in rows} - PEPTIDE_FORM)
    check("epitope.form fits the peptide_form enum", not bad_form, f"{bad_form}")

    bad_category = sorted({r["category"] for r in rows} - EPITOPE_CATEGORY)
    check("epitope.category is an allowed value", not bad_category, f"{bad_category}")

    # epitope_native_control_is_native: a row mapping to 'native_control' must
    # carry form 'native'.
    wrong_form = [
        r["epitope_id"]
        for r in rows
        if CATEGORY_MAP.get(r["category"]) == "native_control" and r["form"] != "native"
    ]
    check("rows mapping to native_control carry form 'native'", not wrong_form, f"{wrong_form}")

    # The source grain column does not survive the load: 'wheat' matches no row
    # in grains.csv, and the grain is already determined by the accession.
    # This check proves the column is redundant rather than merely broken -- if
    # an accession ever resolved to a grain contradicting source_grain, the
    # column would be carrying information and dropping it would lose something.
    index_rows = read(PROCESSED / "proteome_index.csv")
    grain_of = {r["accession"]: r["common_name"] for r in index_rows}
    contradictions = []
    for r in rows:
        stated = r["source_grain"].strip()
        derived = grain_of.get(r["uniprot_accession"])
        if derived is None:
            continue
        # 'wheat' is a less specific name for either wheat species, not a
        # different claim; anything else must match exactly.
        if stated == derived or (stated == "wheat" and derived.endswith("wheat")):
            continue
        contradictions.append(f"{r['epitope_id']}: file says {stated!r}, accession says {derived!r}")
    check(
        "source_grain never contradicts the grain derived from the accession",
        not contradictions,
        "\n        ".join(contradictions),
    )

    # The constraint most likely to bite: the stated residue range has to
    # describe the sequence stored beside it.
    mismatched = []
    for r in rows:
        stated = r["uniprot_range"].strip()
        match = re.match(r"^(\d+)-(\d+)$", stated)
        if not match:
            mismatched.append(f"{r['epitope_id']}: unparsable range {stated!r}")
            continue
        start, end = int(match.group(1)), int(match.group(2))
        span = end - start + 1
        actual = len(r["extended_sequence"])
        if span != actual:
            mismatched.append(
                f"{r['epitope_id']}: range {stated} spans {span} but the sequence is {actual}"
            )
    check(
        "range_end - range_start + 1 equals length(extended_sequence)",
        not mismatched,
        "\n        ".join(mismatched),
    )

    lengths = sorted(len(r["extended_sequence"]) for r in rows)
    check(
        "extended_sequence length is between 9 and 40",
        lengths[0] >= 9 and lengths[-1] <= 40,
        f"observed range {lengths[0]}-{lengths[-1]}",
    )

    # Foreign key epitope.source_accession -> protein.accession.
    orphans = sorted(
        {r["uniprot_accession"] for r in rows if r["uniprot_accession"] not in known_accessions}
    )
    check(
        "every epitope's source accession exists in protein",
        not orphans,
        f"missing from proteome_index.csv: {orphans}",
    )
    return rows


def check_structures():
    rows = read(PROCESSED / "targets.csv")

    bad_pdb = [r["pdb_id"] for r in rows if not re.match(r"^[0-9][A-Za-z0-9]{3}$", r["pdb_id"])]
    check("structure.pdb_id matches the pdb_id domain", not bad_pdb, f"{bad_pdb}")

    bad_resolution = [
        (r["pdb_id"], r["resolution_A"])
        for r in rows
        if not 0.5 < float(r["resolution_A"]) <= 10.0
    ]
    check(
        "structure.resolution_a is within 0.5-10 angstroms",
        not bad_resolution,
        f"{bad_resolution}",
    )
    return rows


def main():
    print(f"Reading CSVs from {REPO}\n")
    proteins = check_proteins()
    check_grains()
    check_epitopes(proteins)
    check_structures()

    print()
    if failures:
        print(f"{len(failures)} constraint(s) the data would violate on load:")
        for f in failures:
            print("  -", f)
        print("\nFix the schema or the data before running 02_data.sql.")
        return 1
    print("All checked constraints hold. The data should load.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
