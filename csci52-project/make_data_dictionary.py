#!/usr/bin/env python3
"""Generate docs/DATA_DICTIONARY.md from sql/01_schema.sql.

Contributors: Sarah Foster (sole author)

    python3 make_data_dictionary.py

The format follows the complete sample design the instructor supplied: one
small table per database table, with the columns

    P/F | Field Name | Caption | Data Type | Field Size | Notes

Two earlier versions of this script were more elaborate than the deliverable
asks for -- a 3,400-word per-column reference, then a one-row-per-table
summary with a design-summary block. The sample is plainer than both.

Nothing structural is hand-written here, so the dictionary cannot drift from
the database. Table descriptions come from COMMENT ON TABLE in the DDL. The
field captions are the one hand-written part, since a caption derived from a
column name only restates it; the generator refuses to run if any column is
missing one, so a new column cannot slip through undocumented.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "sql" / "01_schema.sql"
OUT = HERE / "docs" / "DATA_DICTIONARY.md"


def strip_comments(text):
    out = []
    for line in text.split("\n"):
        quoted, cut, i = False, len(line), 0
        while i < len(line) - 1:
            if line[i] == "'":
                quoted = not quoted
            elif line[i:i + 2] == "--" and not quoted:
                cut = i
                break
            i += 1
        out.append(line[:cut].rstrip())
    return "\n".join(out)


def split_top(text):
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def parse(sql):
    nc = strip_comments(sql)
    domains = dict(re.findall(r"CREATE DOMAIN (\w+) AS ([A-Za-z]+(?:\s*\([^)]*\))?)", nc))
    dchecks = dict(re.findall(r"CREATE DOMAIN (\w+) AS [^;]*?CHECK \((.*?)\);", nc, re.S))
    enums = {m.group(1): re.findall(r"'([^']*)'", m.group(2))
             for m in re.finditer(r"CREATE TYPE (\w+) AS ENUM\s*\(([^)]*)\)", nc, re.S)}
    udts = set(domains) | set(enums)

    tables = []
    for m in re.finditer(r"CREATE TABLE (\w+)\s*\((.*?)\n\);", nc, re.S):
        name, body = m.group(1), m.group(2)
        cols, pk, fks, uniq, checks, named = [], [], [], [], [], []
        for item in split_top(body):
            flat = " ".join(item.split())
            if not flat:
                continue
            if flat.upper().startswith(("CONSTRAINT", "PRIMARY KEY", "FOREIGN KEY",
                                        "UNIQUE", "CHECK")):
                cn = re.match(r"CONSTRAINT (\w+)\s+(.*)$", flat, re.I)
                cname, cbody = (cn.group(1), cn.group(2)) if cn else ("", flat)
                if cn:
                    named.append(cname)
                if re.search(r"\bCHECK\b", cbody, re.I):
                    checks.append((cname, cbody)); continue
                p = re.search(r"PRIMARY KEY\s*\(([^)]*)\)", cbody, re.I)
                if p:
                    pk = [c.strip() for c in p.group(1).split(",")]; continue
                f = re.search(
                    r"FOREIGN KEY\s*\(([^)]*)\)\s*REFERENCES (\w+)\s*\(([^)]*)\)",
                    cbody, re.I)
                if f:
                    fks.append(([c.strip() for c in f.group(1).split(",")],
                                f.group(2), [c.strip() for c in f.group(3).split(",")]))
                    continue
                u = re.search(r"\bUNIQUE\s*\(([^)]*)\)", cbody, re.I)
                if u:
                    uniq.append([c.strip() for c in u.group(1).split(",")])
                continue
            cm = re.match(r"^(\w+)\s+(.+)$", flat)
            if not cm:
                sys.exit(f"ERROR: cannot parse column in {name}: {flat}")
            col, rest = cm.group(1), cm.group(2)
            t = re.match(r"^([A-Za-z_]\w*(?:\s*\([^)]*\))?)", rest).group(1).strip()
            tail = rest[len(t):]
            nn = bool(re.search(r"\bNOT NULL\b", tail, re.I))
            if re.search(r"\bPRIMARY KEY\b", tail, re.I):
                pk = [col]; nn = True
            if re.search(r"\bUNIQUE\b", tail, re.I):
                uniq.append([col])
            cols.append({"name": col, "type": t, "nn": nn,
                         "udt": re.sub(r"\s*\(.*", "", t) in udts})
        tables.append({"name": name, "cols": cols, "pk": pk, "fks": fks,
                       "uniq": uniq, "checks": checks, "named": named})

    indexes = {}
    for m in re.finditer(
            r"CREATE (UNIQUE )?INDEX (\w+)\s+ON\s+(\w+)\s*\(([^)]*)\)([^;]*);", nc, re.I):
        u, iname, tname, icols, tail = m.groups()
        indexes.setdefault(tname, []).append(
            {"name": iname, "cols": [c.strip().split()[0] for c in icols.split(",")],
             "unique": bool(u)})

    comments = {}
    for m in re.finditer(r"COMMENT ON TABLE (\w+) IS\s*((?:'[^']*'\s*)+);", nc, re.S):
        comments[m.group(1)] = " ".join(re.findall(r"'([^']*)'", m.group(2))).strip()
    return tables, domains, dchecks, enums, indexes, comments


# ---------------------------------------------------------------------------
# Captions. The sample dictionary gives every field a short plain-English
# caption beside its name, which the column name alone does not supply.
# They are written here rather than derived, because a derived caption just
# restates the column name. The generator refuses to run if a column has no
# caption, so a new column cannot slip through undocumented.
# ---------------------------------------------------------------------------
# Domain rules in English. The CHECK expressions themselves are regular
# expressions, and a regular expression in a Word table is both unreadable and
# a formatting hazard -- markdown reads '^' as superscript and '~' as
# subscript, so pasting one in raw silently turns half of it into a floating
# footnote. The exact expressions stay in sql/01_schema.sql, which is where a
# reader who wants them should look.
DOMAIN_RULES = {
    "aa_sequence": "Amino-acid letters only, at least one",
    "aa_core_9": "Exactly 9 amino-acid letters",
    "pdb_id": "PDB identifier: a digit then three letters or digits",
    "uniprot_accession": "UniProt accession format",
    "pubmed_id": "Positive integer",
    "rmsd_angstrom": "0 to 500 angstroms",
    "resolution_angstrom": "Over 0.5 and up to 10.0 angstroms",
}

# Single-column CHECK constraints, in English, keyed by table.column.
# A CHECK that mentions one column is a fact about that field and belongs in
# its Notes cell. A CHECK spanning two or more columns has no single row to
# live on and stays in sql/01_schema.sql. The generator sorts them out itself
# and refuses to run if a single-column constraint has no entry here, so a new
# one cannot be added to the schema and quietly left out of the dictionary.
CHECK_NOTES = {
    "binding_score.n_contacts": "Positive if given",
    "binding_score.delta_g_kcal_mol": "Negative -- binding is favorable",
    "binding_score.predicted_kd_m": "Positive if given",
    "epitope.category": "One of: canonical, native_control, candidate",
    "epitope.epitope_id": "Format: E, N or C then two digits",
    "epitope.iedb_id": "Positive if given",
    "epitope.extended_sequence": "9 to 40 letters long",
    "epitope.range_start": "Greater than 0",
    "epitope_publication.evidence_role":
        "One of: first_description, supporting, structural, review, assay",
    "grain.species": "Capitalized genus then lowercase species",
    "grain.ncbi_taxon_id": "Positive",
    "hla_allele.alpha_chain": "Format: DQA1*nn:nn",
    "hla_allele.beta_chain": "Format: DQB1*nn:nn",
    "hla_allele.mhc_class": "One of: I, II",
    "model_run.disk_mb": "0 or more if given",
    "model_run.n_templates": "Positive if given",
    "model_run.wall_clock_s": "Positive if given",
    "protein.seq_length": "Between 20 and 5000",
    "protein_family.family_name": "Not blank",
    "publication.doi": "Starts with 10. and a registrant code",
    "publication.title": "Not blank",
    "publication.pub_year": "Between 1950 and 2100 if given",
    "rmsd_measurement.target_chain_set": "Letters and digits only",
    "rmsd_measurement.n_core_ca": "9 at most -- the core is a 9-mer",
    "structure.deposition_year": "Between 1975 and 2100 if given",
    "structure_chain.chain_letter": "A single letter or digit",
}

# Constraints that span two or more columns. These are facts about the table,
# not about any one field, so they get a single "Table rules" row at the foot
# of the table rather than a Constraints cell on a field.
#
# Only the three tables where the rule IS the design are listed. The other 13
# have multi-column constraints too; they are housekeeping, and the complete
# set is in sql/01_schema.sql, which is submitted alongside this document.
TABLE_RULES = {
    "epitope": [
        "Core must appear inside the extended sequence",
        "Range must match the sequence length, and end after start",
        "A deamidated peptide must contain an E",
        "A native control must be in native form",
        "A core is required unless the peptide spans several epitopes",
    ],
    "structure_chain": [
        "Only peptide chains carry an epitope",
        "Stated length must match the sequence",
    ],
    "rmsd_measurement": [
        "A measurement names a model or a crystal, never both",
        "A model comparison carries a model label; a crystal comparison "
        "carries a chain set",
        "Nothing is compared with itself",
        "Core atoms cannot outnumber peptide atoms",
        "Each deviation and its atom count are present or absent together",
    ],
}

CAPTIONS = {
    "publication": {
        "pmid": "", "title": "Article title",
        "first_author": "First author, surname first",
        "journal": "Journal name", "pub_year": "Year published",
        "doi": "Digital object identifier",
        "is_paywalled": "True if the full text is not freely readable",
    },
    "protein_family": {
        "family_id": "", "family_name": "Storage-protein family name",
        "is_prolamin": "True if the family is a prolamin",
        "description": "What the family is",
    },
    "grain": {
        "grain_id": "", "common_name": "Everyday name of the grain",
        "species": "Binomial species name",
        "ncbi_taxon_id": "NCBI Taxonomy identifier",
        "tribe_or_group": "Taxonomic tribe or informal group",
        "family_id": "Storage-protein family of this grain",
        "status": "Whether the grain is toxic in celiac disease",
        "confidence": "How settled that toxicity call is",
        "status_pmid": "Paper the toxicity call rests on",
        "notes": "Free-text remarks",
    },
    "hla_allele": {
        "allele_id": "", "allele_name": "HLA allele name",
        "alpha_chain": "Alpha-chain gene and allele",
        "beta_chain": "Beta-chain gene and allele",
        "mhc_class": "MHC class, I or II", "notes": "Free-text remarks",
    },
    "software_tool": {
        "tool_id": "", "tool_name": "Name of the program",
        "tool_version": "Version used",
        "role": "What the tool does in the pipeline",
        "output_is_scorable": "False if the license forbids scoring its output",
        "license_note": "License term that matters here",
    },
    "protein": {
        "accession": "", "grain_id": "Grain this protein comes from",
        "family_id": "Storage-protein family",
        "entry_name": "UniProt entry name",
        "protein_name": "Protein name as UniProt gives it",
        "seq_length": "Length in amino acids",
        "is_reviewed": "True for a reviewed (Swiss-Prot) entry",
        "retrieved_on": "Date fetched from UniProt",
    },
    "epitope": {
        "epitope_id": "", "canonical_name": "Published name of the epitope",
        "source_accession": "Protein the peptide was taken from",
        "core_9mer": "The 9-residue binding core",
        "extended_sequence": "Core plus its flanking residues",
        "spans_multiple_epitopes": "True if the sequence contains more than one epitope",
        "range_start": "Start position in the source protein",
        "range_end": "End position in the source protein",
        "form": "Native or deamidated",
        "category": "Role of the peptide in the panel",
        "is_immunodominant": "True if reported as immunodominant",
        "iedb_id": "Immune Epitope Database identifier",
        "is_verified": "True once checked against the literature",
        "notes": "Free-text remarks",
    },
    "epitope_restriction": {
        "epitope_id": "", "allele_id": "",
        "is_primary": "True for the allele the epitope is usually reported with",
    },
    "epitope_publication": {
        "epitope_id": "", "pmid": "",
        "evidence_role": "What this paper supplies for the epitope",
    },
    "structure": {
        "pdb_id": "", "allele_id": "HLA allele in the structure",
        "resolution_a": "Crystallographic resolution",
        "has_tcr": "True if a T-cell receptor is bound",
        "deposition_year": "Year deposited in the PDB",
        "pmid": "Paper describing the structure",
        "has_chain_breaks": "True if a chain has unmodeled gaps",
        "notes": "Free-text remarks",
    },
    "structure_chain": {
        "pdb_id": "", "chain_letter": "",
        "role": "What the chain is, stored rather than inferred",
        "epitope_id": "Epitope this chain is, for peptide chains",
        "seq_length": "Length in amino acids",
        "sequence": "Chain sequence",
    },
    "tool_template": {
        "tool_id": "", "pdb_id": "",
        "is_binary": "True if the template has no T-cell receptor",
    },
    "model_run": {
        "run_id": "", "tool_id": "Program that produced the model",
        "epitope_id": "Peptide modeled",
        "template_pdb": "Template chosen for the model",
        "condition_label": "Which withholding condition this run is",
        "binary_only": "True if only receptor-only templates were allowed",
        "n_templates": "Templates available to the run",
        "wall_clock_s": "Run time in seconds",
        "disk_mb": "Disk used, in megabytes",
        "run_date": "Date the model was built",
        "notes": "Free-text remarks",
    },
    "rmsd_measurement": {
        "measurement_id": "", "run_id": "Model being compared, if a model",
        "model_label": "Which model of the run",
        "mobile_pdb": "Crystal being compared, if a crystal",
        "mobile_chain_set": "Chains used from the mobile structure",
        "target_pdb": "Structure compared against",
        "target_chain_set": "Chains used from the target",
        "n_mhc_ca": "Receptor alpha carbons superposed",
        "mhc_fit_rmsd_a": "Receptor fit deviation",
        "n_peptide_ca": "Peptide alpha carbons compared",
        "peptide_rmsd_a": "Whole-peptide deviation",
        "n_core_ca": "Core alpha carbons compared",
        "core_rmsd_a": "Binding-core deviation, the headline number",
        "shared_run_len": "Longest stretch of residues present in both",
        "note": "Free-text remarks",
    },
    "binding_score": {
        "score_id": "", "run_id": "Model that was scored",
        "tool_id": "Program that did the scoring",
        "delta_g_kcal_mol": "Predicted binding free energy",
        "predicted_kd_m": "Predicted dissociation constant",
        "n_contacts": "Interface residue contacts",
        "scored_on": "Date scored", "notes": "Free-text remarks",
    },
    "verification_audit": {
        "audit_id": "", "epitope_id": "Epitope whose status changed",
        "old_verified": "Status before the change",
        "new_verified": "Status after the change",
        "evidence_pmid": "Paper the change rests on",
        "changed_by": "Database user who made the change",
        "changed_at": "When the change was made",
        "reason": "Why the status changed",
    },
}

# Field Size holds what the sample's does: the length or precision, with the
# base type beside it in Data Type. A domain keeps its own name as the data
# type -- that is what the column is declared as -- and borrows its base
# type's size.
def split_type(decl, domains, enums):
    base = re.sub(r"\s*\(.*", "", decl).strip()
    if base in domains:
        size = re.search(r"\(([^)]*)\)", domains[base])
        return base, (size.group(1).replace(",", ", ") if size else "")
    if base in enums:
        return base, ""
    size = re.search(r"\(([^)]*)\)", decl)
    return base.upper(), (size.group(1).replace(",", ", ") if size else "")


def main():
    if not SCHEMA.exists():
        sys.exit(f"ERROR: {SCHEMA} not found")
    tables, domains, dchecks, enums, indexes, comments = parse(
        SCHEMA.read_text(encoding="utf-8"))
    if not tables:
        sys.exit("ERROR: no CREATE TABLE statements found")

    names = {t["name"] for t in tables}
    links = {n: set() for n in names}
    nfk = 0
    for t in tables:
        for cols, target, _ in t["fks"]:
            nfk += 1
            if target not in names:
                sys.exit(f"ERROR: {t['name']} references unknown table '{target}'")
            if target != t["name"]:
                links[t["name"]].add(target); links[target].add(t["name"])
    under = sorted(n for n, v in links.items() if len(v) < 2)
    if under:
        sys.exit("ERROR: entities related to fewer than two others: " + ", ".join(under))

    # Every column needs a caption, or the dictionary has a blank cell in it.
    gaps = []
    for t in tables:
        caps = CAPTIONS.get(t["name"])
        if caps is None:
            gaps.append(f"{t['name']} (whole table)")
            continue
        for c in t["cols"]:
            if c["name"] not in caps:
                gaps.append(f"{t['name']}.{c['name']}")
        for extra in sorted(set(caps) - {c["name"] for c in t["cols"]}):
            gaps.append(f"{t['name']}.{extra} (caption for a column that no "
                        f"longer exists)")
    if gaps:
        sys.exit("ERROR: caption problems -- fix CAPTIONS in this script:\n  "
                 + "\n  ".join(gaps))

    # Same rule as the captions: a domain with no English description would
    # leave a blank cell, so refuse rather than ship one.
    undescribed = sorted(set(domains) - set(DOMAIN_RULES))
    if undescribed:
        sys.exit("ERROR: no plain-English rule for domain(s): "
                 + ", ".join(undescribed)
                 + "\n       Add them to DOMAIN_RULES in this script.")
    stale = sorted(set(DOMAIN_RULES) - set(domains))
    if stale:
        sys.exit("ERROR: DOMAIN_RULES describes domain(s) that no longer "
                 "exist: " + ", ".join(stale))

    # Work out which CHECK constraints name exactly one column; those are the
    # ones a Notes cell can carry.
    single = {}
    for t in tables:
        colnames = [c["name"] for c in t["cols"]]
        for cname, body in t["checks"]:
            used = [c for c in colnames if re.search(r"\b" + re.escape(c) + r"\b", body)]
            if len(used) == 1:
                single[f"{t['name']}.{used[0]}"] = cname
    undocumented = sorted(set(single) - set(CHECK_NOTES))
    if undocumented:
        sys.exit("ERROR: single-column CHECK constraints with no English note:\n  "
                 + "\n  ".join(f"{k}  ({single[k]})" for k in undocumented)
                 + "\n       Add them to CHECK_NOTES in this script.")
    stale_checks = sorted(set(CHECK_NOTES) - set(single))
    if stale_checks:
        sys.exit("ERROR: CHECK_NOTES describes constraints that no longer "
                 "exist: " + ", ".join(stale_checks))

    ncols = sum(len(t["cols"]) for t in tables)

    W = []
    w = W.append
    w("# Data Dictionary")
    w("")
    w("ImmunoLabs · Epitope Provenance Database · CSCI 52 · Sarah Foster")
    w("")
    w("> Generated from `sql/01_schema.sql` by `make_data_dictionary.py`. "
      "Edits here are overwritten; change the schema instead.")
    w("")
    w(f"{len(tables)} tables · {ncols} fields · {nfk} foreign keys · "
      f"{len(domains)} domains · {len(enums)} enumerated types")
    w("")
    w("**Key** — PK marks a primary key field, FK a foreign key field. "
      "**Notes** holds structural facts; **Constraints** holds the rules a "
      "value must satisfy. A rule spanning more than one field appears as a "
      "*Table rules* row at the foot of that table.")
    w("")

    for t in tables:
        caps = CAPTIONS[t["name"]]
        fkmap = {}
        for cols, target, tcols in t["fks"]:
            for c in cols:
                fkmap[c] = target
        ucols = {c for u in t["uniq"] for c in u}

        w(f"## {t['name']}")
        w("")
        w(f"{comments[t['name']]}")
        w("")
        w("| Key | Field Name | Caption | Data Type | Field Size | Notes "
          "| Constraints |")
        w("| --- | --- | --- | --- | --- | --- | --- |")
        for c in t["cols"]:
            key = []
            if c["name"] in t["pk"]:
                key.append("PK")
            if c["name"] in fkmap:
                key.append("FK")
            dtype, size = split_type(c["type"], domains, enums)

            # Notes: what the field is structurally.
            notes = []
            if c["name"] in fkmap:
                notes.append(f"FOREIGN KEY to {fkmap[c['name']]}")
            if c["nn"] and c["name"] not in t["pk"]:
                notes.append("NOT NULL")
            if c["name"] in ucols and c["name"] not in t["pk"]:
                notes.append("UNIQUE")

            # Constraints: what a value has to satisfy.
            rules = []
            if dtype in enums:
                rules.append("One of: " + ", ".join(enums[dtype]))
            elif dtype in DOMAIN_RULES:
                rules.append(DOMAIN_RULES[dtype])
            chk = CHECK_NOTES.get(f"{t['name']}.{c['name']}")
            if chk:
                rules.append(chk)

            w(f"| {', '.join(key)} | {c['name']} | {caps[c['name']]} | "
              f"{dtype} | {size} | {'; '.join(notes)} | {' · '.join(rules)} |")

        for rule_set in [TABLE_RULES.get(t["name"])]:
            if rule_set:
                w(f"|  |  | *Table rules* |  |  |  | "
                  + " · ".join(rule_set) + " |")
        w("")

    w("Constraints spanning more than one field are shown as *Table rules* "
      "for the three tables where the rule is the design. The complete set, "
      "with indexes and referential actions, is in `sql/01_schema.sql`.")

    OUT.write_text("\n".join(W) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(HERE)}")
    print(f"  {len(tables)} tables, {ncols} columns, {nfk} foreign keys, "
          f"{len(domains)} domains, {len(enums)} enums")


if __name__ == "__main__":
    main()
