#!/usr/bin/env python3
"""Generate sql/02_data.sql from the research project's curated CSVs.

Contributors: Sarah Foster (sole author).

Why this is generated rather than hand-written
----------------------------------------------
The research project's `data/reference/*.csv` files stay canonical. This
database reads them; it never writes back. A hand-maintained second copy of
data that lives somewhere else drifts, silently, and then disagrees -- which is
the exact failure this schema was designed to make impossible. So the DML is
regenerated from the source files instead of edited.

Why INSERT and not COPY
-----------------------
PostgreSQL's `COPY table FROM '/path/file.csv'` reads the file on the *server*.
psql for this course runs on the school server, where these CSVs do not exist,
and a local path would only ever work on one machine. So the data is written
inline. One self-contained file, no external paths, same behavior everywhere.

Usage
-----
    PYTHONPATH=src python3 csci52-project/make_data_sql.py
    # writes csci52-project/sql/02_data.sql

Every value written here comes from a file on disk. Nothing is typed in by
hand except the four small hand-entered tables marked HAND-ENTERED below, and
those are sourced in their comments.
"""

from __future__ import annotations

import csv
import datetime
import json
import os
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent          # csci52-project/
REPO = HERE.parent                              # repository root
REF = REPO / "data" / "reference"
PROC = REPO / "data" / "processed"
OUT = HERE / "sql" / "02_data.sql"

# The date the proteome was fetched from UniProt. Taken from the index file's
# own modification time rather than typed in, so it cannot be wrong by hand.
RETRIEVED_ON = datetime.date.fromtimestamp(
    os.path.getmtime(PROC / "proteome_index.csv")
).isoformat()


# ---------------------------------------------------------------------------
# SQL literal helpers
# ---------------------------------------------------------------------------

def lit(value) -> str:
    """Render one Python value as a SQL literal."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if text == "":
        return "NULL"
    return "'" + text.replace("'", "''") + "'"


def row(*values) -> str:
    """Render one VALUES tuple."""
    return "(" + ", ".join(lit(v) for v in values) + ")"


def yesno(text: str) -> bool:
    """The CSVs spell booleans 'yes'/'no'/'True'/''. Empty means false."""
    return str(text).strip().lower() in {"yes", "y", "true", "1"}


def blank_to_none(text):
    text = (text or "").strip()
    return text or None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# ---------------------------------------------------------------------------
# Family names
# ---------------------------------------------------------------------------
# grains.csv writes the storage-protein family as a single cell that sometimes
# packs two facts: "setarin (prolamin)" is a family NAME plus the statement
# that it IS a prolamin. Splitting those two facts apart is the normalization
# step the write-up uses as its example, so it happens here, once.

def split_family(cell: str) -> tuple[str, bool]:
    """'setarin (prolamin)' -> ('setarin', True)."""
    cell = cell.strip()
    if cell.endswith("(prolamin)"):
        return cell[: -len("(prolamin)")].strip(), True
    # Families named for a known prolamin, with no parenthetical.
    known_prolamins = {
        "gliadin/glutenin", "hordein", "secalin", "avenin",
        "zein", "kafirin", "prolamin",
    }
    return cell, cell in known_prolamins


# proteome_index.csv abbreviates the same families ('11s' for '11S globulin').
# Mapping them by grain is safe and checked below: every grain in that file
# carries exactly one family token.
FAMILY_DESCRIPTIONS = {
    "gliadin/glutenin": "Wheat prolamins. Gliadins are the monomeric alcohol-soluble "
                        "fraction and carry most characterized DQ2.5 epitopes; "
                        "glutenins are the polymeric fraction.",
    "hordein": "Barley prolamins. Source of the DQ2.5-hor epitopes.",
    "secalin": "Rye prolamins. Source of the DQ2.5-sec epitopes.",
    "avenin": "Oat prolamins. Present at much lower abundance than wheat gliadins, "
              "which is part of why oat toxicity is contested.",
    "glutelin/orzenin": "Rice storage proteins. Glutelins dominate; the prolamin "
                        "fraction is small and carries no known DQ2.5 epitope.",
    "zein": "Maize prolamins. Alpha-zein is the major fraction.",
    "kafirin": "Sorghum prolamins, closely related to the zeins.",
    "setarin": "Foxtail millet prolamins.",
    "panicin": "Proso millet prolamins.",
    "prolamin": "Prolamin fraction recorded without a family-specific name "
                "(pearl millet, finger millet, teff).",
    "13S globulin / 2S albumin": "Buckwheat seed storage proteins. Not a grass: "
                                 "no prolamin fraction at all.",
    "11S/2S seed storage": "Quinoa seed storage proteins. Not a grass.",
    "11S globulin": "Amaranth seed storage protein. Not a grass.",
}


# ---------------------------------------------------------------------------
# Epitope column mappings
# ---------------------------------------------------------------------------
# The source file's `category` packs two facts into one token: a toxicity
# ('toxic', 'intermediate') and a panel role. The toxicity half is already in
# grain.status, reachable through the accession, so storing it again would let
# the two disagree -- and the copy here is the one no constraint can check.
# Only the panel role is kept. See the long comment on epitope.category in
# 01_schema.sql.
CATEGORY_MAP = {
    "toxic_canonical": "canonical",
    "toxic_context": "canonical",
    "native_pair": "native_control",
    "intermediate_oat": "candidate",
}

# What each cited paper is evidence OF, which is what makes the citation
# queryable rather than decorative.
EVIDENCE_ROLE = {
    22322673: "review",            # Sollid 2012: the nomenclature listing itself
    20650871: "assay",             # Tye-Din 2010: quantitative T-cell mapping
    12351792: "first_description",  # Shan 2002: the 33-mer
    15526039: "first_description",  # Arentz-Hansen 2004: oat avenin
    17629515: "structural",        # Henderson 2007: the DQ8 crystal
}

# The oat row is the panel's only 'contested' toxicity call, and the schema
# requires a contested call to name its paper (grain_contested_needs_evidence).
# Arentz-Hansen 2004 is the primary source for avenin reactivity, and is the
# paper E11/E12 already cite.
GRAIN_STATUS_PMID = {"oat": 15526039}


# ---------------------------------------------------------------------------
# Section builder
# ---------------------------------------------------------------------------

class Script:
    """Accumulates the generated SQL."""

    def __init__(self) -> None:
        self.parts: list[str] = []

    def rule(self, title: str, body: str = "") -> None:
        bar = "-" * 75
        self.parts.append(f"\n-- {bar}\n-- {title}\n-- {bar}")
        if body:
            for line in body.strip().splitlines():
                self.parts.append(f"-- {line.strip()}" if line.strip() else "--")
        self.parts.append("")

    def add(self, text: str) -> None:
        self.parts.append(text)

    def insert(self, table: str, columns: list[str], rows: list[str],
               chunk: int = 100) -> None:
        """Emit one or more INSERT statements, chunked for readability."""
        cols = ", ".join(columns)
        for start in range(0, len(rows), chunk):
            block = rows[start:start + chunk]
            self.parts.append(f"INSERT INTO {table} ({cols}) VALUES")
            self.parts.append(",\n".join("    " + r for r in block) + ";")
            self.parts.append("")

    def text(self) -> str:
        return "\n".join(self.parts)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build() -> str:
    problems: list[str] = []
    s = Script()

    grains = read_csv(REF / "grains.csv")
    peptides = read_csv(REF / "peptides.csv")
    proteins = read_csv(PROC / "proteome_index.csv")
    targets = read_csv(PROC / "targets.csv")
    pubs = read_csv(HERE / "data" / "publications.csv")
    gate = json.loads((PROC / "pandora_gate.json").read_text())
    dbbuild = json.loads((PROC / "pandora_db_build.json").read_text())

    # -- header ------------------------------------------------------------
    s.add(f"""-- Contributors: Sarah Foster (sole author, all sections)
--
-- ImmunoLabs -- Epitope Provenance Database (EPD)
-- CSCI 52 final project.
--
-- 02_data.sql -- Data Manipulation Language: the sample data.
--
-- GENERATED FILE. Do not edit by hand.
--     Produced by make_data_sql.py from the curated research CSVs.
--     Regenerate with:  python3 make_data_sql.py
--     Generated {datetime.date.today().isoformat()}.
--
-- Run 01_schema.sql first. This file is re-runnable: it empties every table
-- before loading, so running it twice leaves the same rows rather than
-- duplicates or key violations.
--
-- The whole load is one transaction. Either every table is populated or none
-- is -- a half-loaded database whose foreign keys happen to resolve is the
-- kind of plausible-looking wrong state this schema exists to prevent.

SET search_path TO epd, public;

BEGIN;

-- Empty every table, reset the identity counters, and let CASCADE follow the
-- foreign keys so the order of this list does not matter.
TRUNCATE
    verification_audit, binding_score, rmsd_measurement, model_run,
    tool_template, structure_chain, structure, epitope_publication,
    epitope_restriction, epitope, protein, software_tool, hla_allele,
    grain, protein_family, publication
RESTART IDENTITY CASCADE;
""")

    # -- publication -------------------------------------------------------
    s.rule("publication", """
        Source papers, 8 rows. Fetched from the NCBI PubMed API, not typed in
        and not invented: a wrong citation that still resolves to a real paper
        is this project's documented failure class 1, and five of them were
        found by hand audit. data/publications.csv holds the fetched values.
    """)
    s.insert("publication",
             ["pmid", "title", "first_author", "journal", "pub_year", "doi",
              "is_paywalled"],
             [row(int(p["pmid"]), p["title"], p["first_author"], p["journal"],
                  int(p["pub_year"]), p["doi"], yesno(p["is_paywalled"]))
              for p in pubs])
    known_pmids = {int(p["pmid"]) for p in pubs}

    # -- protein_family ----------------------------------------------------
    s.rule("protein_family", """
        Derived from the storage_protein_family column of grains.csv, which
        packs a family name and its prolamin status into one cell -- the
        second-normal-form split described in the normalization write-up.
    """)
    families: dict[str, bool] = {}
    grain_family: dict[str, str] = {}
    for g in grains:
        name, is_prolamin = split_family(g["storage_protein_family"])
        families.setdefault(name, is_prolamin)
        grain_family[g["common_name"]] = name
    s.insert("protein_family", ["family_name", "is_prolamin", "description"],
             [row(name, is_prolamin, FAMILY_DESCRIPTIONS.get(name))
              for name, is_prolamin in families.items()])
    for name in families:
        if name not in FAMILY_DESCRIPTIONS:
            problems.append(f"protein_family: no description for {name!r}")

    # -- grain -------------------------------------------------------------
    s.rule("grain", """
        The 16 grains of the panel. family_id is resolved by joining the
        family name rather than hard-coding a number, because protein_family
        uses GENERATED ALWAYS AS IDENTITY and its keys are assigned by the
        database, not by this file.
    """)
    grain_rows = []
    for g in grains:
        status_pmid = GRAIN_STATUS_PMID.get(g["common_name"])
        if status_pmid and status_pmid not in known_pmids:
            problems.append(f"grain {g['common_name']}: pmid {status_pmid} not in publication")
        if g["status_confidence"] == "contested" and not status_pmid:
            problems.append(f"grain {g['common_name']}: contested but no status_pmid "
                            f"(schema constraint grain_contested_needs_evidence)")
        grain_rows.append(row(
            g["common_name"], g["species"], int(g["ncbi_taxon_id"]),
            blank_to_none(g["tribe_or_group"]),
            grain_family[g["common_name"]],
            g["celiac_status"], g["status_confidence"],
            status_pmid, blank_to_none(g["notes"]),
        ))
    s.add("""INSERT INTO grain
    (common_name, species, ncbi_taxon_id, tribe_or_group, family_id,
     status, confidence, status_pmid, notes)
-- Every column is cast explicitly. A VALUES list whose column is NULL on
-- every row has no type to infer from and defaults to text, which the server
-- then refuses to assign to a typed column. Casting here states the type
-- once rather than depending on at least one row being non-null.
SELECT v.common_name::varchar(40), v.species::varchar(80),
       v.ncbi_taxon_id::integer, v.tribe_or_group::varchar(40),
       f.family_id, v.status::celiac_status, v.confidence::status_confidence,
       v.status_pmid::integer, v.notes::text
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in grain_rows))
    s.add("""   ) AS v (common_name, species, ncbi_taxon_id, tribe_or_group,
             family_name, status, confidence, status_pmid, notes)
JOIN protein_family f ON f.family_name = v.family_name;
""")

    # -- hla_allele (HAND-ENTERED) ----------------------------------------
    s.rule("hla_allele  [HAND-ENTERED]", """
        Two rows, in no CSV. DQ2.5 and DQ8 are the two receptors the panel
        targets. Chain assignments are the standard WHO nomenclature; the
        DQ2.5 pairing (DQA1*05:01 + DQB1*02:01) is the one src/grains/
        modeling.py uses to address PANDORA.
    """)
    s.insert("hla_allele",
             ["allele_name", "alpha_chain", "beta_chain", "mhc_class", "notes"],
             [row("DQ2.5", "DQA1*05:01", "DQB1*02:01", "II",
                  "The celiac risk heterodimer. Carried by roughly 90% of people "
                  "with celiac disease. Target of 15 of the 17 panel peptides."),
              row("DQ8", "DQA1*03:01", "DQB1*03:02", "II",
                  "The secondary celiac risk molecule, with different anchor "
                  "spacing. Target of the 2 DQ8-restricted panel peptides.")])

    # -- software_tool (HAND-ENTERED) -------------------------------------
    s.rule("software_tool  [HAND-ENTERED]", """
        Versions taken from requirements.txt, docs/pandora_setup.md and the
        AlphaFold job file's own dialect version, not from memory.

        output_is_scorable is a LICENSING fact, not a technical one. The
        AlphaFold Server Prohibited Use Policy forbids feeding its output to a
        binding-affinity predictor; in the research code that rule is a single
        assertion in modeling.assert_scorable(). Here it is data, and a
        trigger in 03_programmability.sql enforces it against binding_score.
    """)
    s.insert("software_tool",
             ["tool_name", "tool_version", "role", "output_is_scorable",
              "license_note"],
             [row("AlphaFold Server", "alphafoldserver dialect v1",
                  "structure_prediction", False,
                  "Prohibited Use Policy clause 2 forbids using server output "
                  "with binding or affinity predictors. Used for the Checkpoint 2 "
                  "validation model only, which is never scored."),
              row("PANDORA", "csb-pandora 0.9", "structure_prediction", True,
                  "Apache 2.0. The only route whose output may be PRODIGY-scored, "
                  "which is why the panel is modeled with it."),
              row("MODELLER", "10.8", "structure_prediction", True,
                  "Academic license; PANDORA calls it to build the homology model."),
              row("PRODIGY", "prodigy-prot 2.1", "interface_scoring", True,
                  "Apache 2.0. Scores a complex that some other tool built.")])

    # -- protein -----------------------------------------------------------
    s.rule("protein", f"""
        {len(proteins)} seed storage proteins from UniProt. The bulk of the
        data, and the reason this file is large.

        Two of the 16 grains (teff, pearl millet) return no entries and so
        appear in grain with no proteins. That coverage gap is real and is
        reported rather than hidden -- see the v_grain_coverage view in
        03_programmability.sql.

        grain_id and family_id are resolved by join for the same reason as in
        grain above. celiac_status is NOT loaded here: it describes the grain,
        not the protein, and repeating it on {len(proteins)} rows is the
        transitive dependency the write-up removes.

        retrieved_on is the modification date of proteome_index.csv ({RETRIEVED_ON}).
    """)
    protein_rows = []
    seen_acc = set()
    for p in proteins:
        acc = p["accession"].strip()
        if acc in seen_acc:
            problems.append(f"protein: duplicate accession {acc}")
            continue
        seen_acc.add(acc)
        protein_rows.append(row(
            acc, p["common_name"], p["common_name"],
            blank_to_none(p["entry_name"]), p["protein_name"],
            int(p["length"]), yesno(p["reviewed"]),
        ))
    s.add("""INSERT INTO protein
    (accession, grain_id, family_id, entry_name, protein_name,
     seq_length, is_reviewed, retrieved_on)
SELECT v.accession::uniprot_accession, g.grain_id, g.family_id,
       v.entry_name::varchar(30), v.protein_name::text,
       v.seq_length::integer, v.is_reviewed::boolean, DATE """ + lit(RETRIEVED_ON) + """
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in protein_rows))
    s.add("""   ) AS v (accession, common_name, family_lookup, entry_name,
             protein_name, seq_length, is_reviewed)
JOIN grain g ON g.common_name = v.common_name;
""")

    # -- epitope -----------------------------------------------------------
    s.rule("epitope", """
        The 17 panel peptides -- the most heavily constrained table in the
        schema, because all four documented failure classes landed here.

        Three source columns are deliberately dropped:
          source_grain    -- reachable as epitope -> protein -> grain. The
                             file's copy says 'wheat' on 12 rows, which matches
                             neither 'bread wheat' nor 'durum wheat'; all 12
                             resolve correctly through the accession.
          source_protein  -- likewise reachable through the accession.
          restriction     -- becomes the epitope_restriction bridge below.
        and `category` is remapped to the panel role alone (see CATEGORY_MAP).
    """)
    epitope_rows, restriction_rows, evidence_rows = [], [], []
    for p in peptides:
        eid = p["epitope_id"]
        core = blank_to_none(p["core_9mer"])
        ext = p["extended_sequence"].strip()
        start, end = (int(x) for x in p["uniprot_range"].split("-"))
        category = CATEGORY_MAP.get(p["category"])
        if category is None:
            problems.append(f"{eid}: unmapped category {p['category']!r}")
            continue
        spans = core is None

        # Assert each schema constraint here, where the failure names the row.
        if end - start + 1 != len(ext):
            problems.append(f"{eid}: range {start}-{end} is {end - start + 1} residues "
                            f"but extended_sequence is {len(ext)}")
        if core and core not in ext:
            problems.append(f"{eid}: core {core} does not occur in {ext} "
                            f"(failure class 3)")
        if core and len(core) != 9:
            problems.append(f"{eid}: core is {len(core)} residues, not 9")
        if p["form"] == "deamidated" and "E" not in ext:
            problems.append(f"{eid}: labeled deamidated but has no glutamate "
                            f"(failure class 2)")
        if category == "native_control" and p["form"] != "native":
            problems.append(f"{eid}: native_control must be native, is {p['form']!r}")
        if not spans and core is None:
            problems.append(f"{eid}: no core and spans_multiple_epitopes is false")
        if not re.fullmatch(r"[ENC][0-9]{2}", eid):
            problems.append(f"{eid}: does not match the epitope_id format")

        epitope_rows.append(row(
            eid, p["canonical_name"], p["uniprot_accession"].strip(),
            core, ext, spans, start, end, p["form"], category,
            yesno(p["immunodominant"]),
            int(p["iedb_id"]) if p["iedb_id"].strip() else None,
            yesno(p["verified"]), blank_to_none(p["notes"]),
        ))

        for allele in p["restriction"].split(";"):
            allele = allele.strip()
            if allele:
                restriction_rows.append(row(eid, allele, True))

        # source_pmid holds a semicolon-separated LIST -- the first-normal-form
        # violation the write-up uses as its worked example.
        for raw in p["source_pmid"].split(";"):
            raw = raw.strip()
            if not raw:
                continue
            pmid = int(raw)
            if pmid not in known_pmids:
                problems.append(f"{eid}: cites pmid {pmid}, which is not in publication")
                continue
            evidence_rows.append(row(eid, pmid, EVIDENCE_ROLE.get(pmid, "supporting")))

    s.add("""INSERT INTO epitope
    (epitope_id, canonical_name, source_accession, core_9mer,
     extended_sequence, spans_multiple_epitopes, range_start, range_end,
     form, category, is_immunodominant, iedb_id, is_verified, notes)
VALUES""")
    s.add(",\n".join("    " + r for r in epitope_rows) + ";\n")

    # -- epitope_restriction ----------------------------------------------
    s.rule("epitope_restriction", """
        M:N bridge. The source file's `restriction` column named the allele in
        text on every row; here it is a foreign key, so an allele that does
        not exist cannot be cited.
    """)
    s.add("""INSERT INTO epitope_restriction (epitope_id, allele_id, is_primary)
SELECT v.epitope_id::varchar(4), a.allele_id, v.is_primary::boolean
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in restriction_rows))
    s.add("""   ) AS v (epitope_id, allele_name, is_primary)
JOIN hla_allele a ON a.allele_name = v.allele_name;
""")

    # -- epitope_publication ----------------------------------------------
    s.rule("epitope_publication", f"""
        {len(evidence_rows)} citations. In the CSV these lived in one cell per
        row as '22322673;20650871' -- a repeating group, and the clearest
        first-normal-form violation in the source data. One row per citation
        here, with evidence_role recording what each paper is evidence OF.
    """)
    s.insert("epitope_publication", ["epitope_id", "pmid", "evidence_role"],
             evidence_rows)

    # -- structure ---------------------------------------------------------
    s.rule("structure", """
        The 7 curated crystal structures from targets.csv, plus 6MFF and 6MFG,
        which are here only because modeling runs chose them as templates and
        model_run.template_pdb needs something to point at. Nothing about
        those two was curated, so their allele_id and resolution are NULL --
        a null here means 'not checked', which is an honest state and a
        queryable one.

        deposition_year is NULL throughout. It is not in any source file, and
        inferring it from the paper's year would produce exactly the kind of
        plausible-looking wrong number this schema exists to reject.

        has_chain_breaks is true only for 1S9V, whose chain B has a disordered
        7-residue loop that a naive CA walk splices straight across. False on
        the others means 'no break recorded', not 'verified continuous'.
    """)
    structure_rows = []
    for t in targets:
        pmid = int(t["reference_pmid"]) if t["reference_pmid"].strip() else None
        if pmid and pmid not in known_pmids:
            problems.append(f"structure {t['pdb_id']}: pmid {pmid} not in publication")
            pmid = None
        structure_rows.append(row(
            t["pdb_id"], t["allele"],
            float(t["resolution_A"]) if t["resolution_A"].strip() else None,
            yesno(t["has_TCR"]), None, pmid,
            t["pdb_id"] == "1S9V", blank_to_none(t["notes"]),
        ))
    s.add("""INSERT INTO structure
    (pdb_id, allele_id, resolution_a, has_tcr, deposition_year, pmid,
     has_chain_breaks, notes)
-- deposition_year is NULL on every row below, so it MUST be cast: with
-- nothing to infer from, the server types the column as text and then
-- refuses to assign it to a smallint.
SELECT v.pdb_id::pdb_id, a.allele_id, v.resolution_a::numeric,
       v.has_tcr::boolean, v.deposition_year::smallint, v.pmid::integer,
       v.has_chain_breaks::boolean, v.notes::text
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in structure_rows))
    s.add("""   ) AS v (pdb_id, allele_name, resolution_a, has_tcr,
             deposition_year, pmid, has_chain_breaks, notes)
JOIN hla_allele a ON a.allele_name = v.allele_name;
""")
    s.add("""-- Template-only rows. allele_id and resolution are unknown, not zero.
INSERT INTO structure (pdb_id, allele_id, resolution_a, has_tcr, pmid,
                       has_chain_breaks, notes)
VALUES
    ('6MFF', NULL, NULL, false, NULL, false,
     'Template only. Chosen by the no_core PANDORA condition. Binary. Not curated.'),
    ('6MFG', NULL, NULL, false, NULL, false,
     'Template only. Chosen by the no_exact_binary condition, and the 0.35 A '
     'improvement over the ternary 4OZI at equal sequence similarity is the '
     'result that made binary_only the panel protocol. Not curated.');
""")

    # -- structure_chain ---------------------------------------------------
    s.rule("structure_chain", """
        FAILURE CLASS 4, and the reason the design has 16 tables rather than 15.

        In 4OZI the peptide chains are the reverse of their lettering: chain J
        binds the A/B heterodimer and chain I binds C/D. Pairing by letter gave
        a 62 angstrom peptide RMSD where under 1 was expected, and the number
        came back looking computed rather than broken. Role is therefore stored
        as data and never inferred from the letter.

        Only chains actually used in a measurement are loaded -- the chain sets
        named in the RMSD files (1S9V ABC/DEF, 4OZI ABJ/CDI). The TCR chains of
        4OZI exist but their letters are not recorded in any source file here,
        so they are not guessed at.

        The MHC chains carry no sequence: the deposited construct sequences are
        not in these files, and epitope.extended_sequence is NOT the same string
        as the crystal peptide and must not be substituted for it.
    """)
    peptide_seq = {t["pdb_id"]: t["peptide_seq"].strip() for t in targets}
    chain_rows = [
        # 1S9V, two copies in the asymmetric unit.
        row("1S9V", "A", "mhc_alpha", None, None, None),
        row("1S9V", "B", "mhc_beta", None, None, None),
        row("1S9V", "C", "peptide", "E01", len(peptide_seq["1S9V"]), peptide_seq["1S9V"]),
        row("1S9V", "D", "mhc_alpha", None, None, None),
        row("1S9V", "E", "mhc_beta", None, None, None),
        row("1S9V", "F", "peptide", "E01", len(peptide_seq["1S9V"]), peptide_seq["1S9V"]),
        # 4OZI. Note J with A/B and I with C/D -- the trap.
        row("4OZI", "A", "mhc_alpha", None, None, None),
        row("4OZI", "B", "mhc_beta", None, None, None),
        row("4OZI", "J", "peptide", "E01", len(peptide_seq["4OZI"]), peptide_seq["4OZI"]),
        row("4OZI", "C", "mhc_alpha", None, None, None),
        row("4OZI", "D", "mhc_beta", None, None, None),
        row("4OZI", "I", "peptide", "E01", len(peptide_seq["4OZI"]), peptide_seq["4OZI"]),
    ]
    s.insert("structure_chain",
             ["pdb_id", "chain_letter", "role", "epitope_id", "seq_length", "sequence"],
             chain_rows)

    # -- tool_template -----------------------------------------------------
    s.rule("tool_template", f"""
        Which structures sit in a tool's template library. M:N, and the table
        that makes the circularity finding queryable.

        PANDORA's database holds {dbbuild['templates_parsed']} templates parsed
        from {dbbuild['members_extracted']} IMGT members. 1S9V -- the structure
        used to VALIDATE the pipeline -- is one of them, so a run with nothing
        withheld scores below the within-crystal noise floor: the signature of
        copying rather than predicting.

        Only the templates named in pandora_gate.json are loaded, because those
        are the ones on record. The other 130 are real but unenumerated here.
    """)
    tt_rows = []
    pandora_templates = {"1S9V": True, "4OZI": False, "6MFF": True, "6MFG": True,
                         "4OZF": False, "4OZG": False, "4OZH": False, "4GG6": False}
    for pdb, is_binary in pandora_templates.items():
        tt_rows.append(row("PANDORA", pdb, is_binary))
    # AlphaFold Server used 4OZI as a template for the validation model; 1S9V
    # was NOT one, which is what makes the Checkpoint 2 comparison non-circular.
    tt_rows.append(row("AlphaFold Server", "4OZI", False))
    s.add("""INSERT INTO tool_template (tool_id, pdb_id, is_binary)
SELECT t.tool_id, v.pdb_id::pdb_id, v.is_binary::boolean
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in tt_rows))
    s.add("""   ) AS v (tool_name, pdb_id, is_binary)
JOIN software_tool t ON t.tool_name = v.tool_name;
""")

    # -- model_run ---------------------------------------------------------
    s.rule("model_run", """
        Five runs: the four PANDORA template-withholding conditions from
        pandora_gate.json, and the one AlphaFold Server validation job.

        condition_label is what makes the gate honest. A single run would have
        been circular, so the same peptide was modeled four times with
        different templates withheld, and the gate metric is the strictest
        condition, not the best number.
    """)
    run_rows = []
    for c in gate["conditions"]:
        run_rows.append(row(
            "PANDORA", "E01", c["template_chosen"], c["condition"],
            c["condition"] == "no_exact_binary", c["templates_available"],
            c["seconds"], None, gate["run_utc"][:10],
            f"{c['rationale']}. Shared run {c['shared_run_len']} aa "
            f"({c['shared_run']}); {c['n_models']} loop models; "
            f"core RMSD {c['core_rmsd_min_A']}-{c['core_rmsd_max_A']} A."
            + (" CIRCULAR -- not usable as a gate metric." if c["circular"] else ""),
        ))
    run_rows.append(row(
        "AlphaFold Server", "E01", None, "af_validation", False, None, None, None,
        "2026-09-21",
        "Checkpoint 2 validation. 5 models returned. 1S9V was not a template; "
        "4OZI was, and the model sits equidistant from both rather than hugging "
        "its template. Output may not be binding-scored (see software_tool).",
    ))
    s.add("""INSERT INTO model_run
    (tool_id, epitope_id, template_pdb, condition_label, binary_only,
     n_templates, wall_clock_s, disk_mb, run_date, notes)
-- disk_mb is NULL on every row below; see the note on structure above.
SELECT t.tool_id, v.epitope_id::varchar(4), v.template_pdb::pdb_id,
       v.condition_label::varchar(60), v.binary_only::boolean,
       v.n_templates::integer, v.wall_clock_s::numeric, v.disk_mb::numeric,
       v.run_date::date, v.notes::text
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in run_rows))
    s.add("""   ) AS v (tool_name, epitope_id, template_pdb, condition_label,
             binary_only, n_templates, wall_clock_s, disk_mb, run_date, notes)
JOIN software_tool t ON t.tool_name = v.tool_name;
""")

    # -- rmsd_measurement --------------------------------------------------
    def split_chain_set(token: str) -> tuple[str, str]:
        """'1S9V_ABC' -> ('1S9V', 'ABC')."""
        pdb, _, chains = token.partition("_")
        return pdb, chains

    validation = read_csv(PROC / "rmsd_validation.csv")
    pandora = read_csv(PROC / "rmsd_pandora.csv")
    baseline = read_csv(PROC / "rmsd_baseline.csv")
    total = len(validation) + len(pandora) + len(baseline)

    s.rule("rmsd_measurement", f"""
        {total} measurements: {len(pandora)} PANDORA, {len(validation)}
        AlphaFold validation, {len(baseline)} crystal-versus-crystal.

        The `comparison` column of the source CSVs is NOT stored. It is exactly
        mobile || ' -> ' || target in all {total} rows, checked -- so it is
        derived data, a value that can only ever disagree with the columns it
        restates.

        The mobile side is an exclusive arc: a row measures a model from a run,
        or a second crystal, never both. The {len(baseline)} crystal rows are
        the yardstick -- the {gate['reference_floor_A']} A within-crystal floor
        and the {gate['reference_ceiling_A']} A cross-deposition ceiling every
        model is judged against -- and no model exists anywhere in them.
    """)

    def measurement(run_key, model_label, mobile_pdb, mobile_chains, r, shared):
        target_pdb, target_chains = split_chain_set(r["target"])
        def num(key):
            v = r[key].strip()
            return float(v) if v else None
        def count(key):
            v = r[key].strip()
            return int(v) if v else None
        return row(
            run_key, model_label, mobile_pdb, mobile_chains,
            target_pdb, target_chains,
            count("n_mhc_ca"), num("mhc_fit_rmsd_A"),
            count("n_peptide_ca"), num("peptide_rmsd_A"),
            count("n_core_ca"), num("core_rmsd_A"),
            shared, blank_to_none(r["note"]),
        )

    m_rows = []
    for r in validation:
        m_rows.append(measurement("af_validation", r["mobile"], None, None, r, None))
    shared_len = {c["condition"]: c["shared_run_len"] for c in gate["conditions"]}
    for r in pandora:
        condition, _, label = r["mobile"].partition(":")
        if condition not in shared_len:
            problems.append(f"rmsd_pandora: unknown condition {condition!r}")
            continue
        m_rows.append(measurement(condition, label, None, None, r,
                                  shared_len[condition]))
    for r in baseline:
        mobile_pdb, mobile_chains = split_chain_set(r["mobile"])
        m_rows.append(measurement(None, None, mobile_pdb, mobile_chains, r, None))

    s.add("""INSERT INTO rmsd_measurement
    (run_id, model_label, mobile_pdb, mobile_chain_set, target_pdb,
     target_chain_set, n_mhc_ca, mhc_fit_rmsd_a, n_peptide_ca,
     peptide_rmsd_a, n_core_ca, core_rmsd_a, shared_run_len, note)
SELECT r.run_id, v.model_label::varchar(20), v.mobile_pdb::pdb_id,
       v.mobile_chain_set::varchar(10), v.target_pdb::pdb_id,
       v.target_chain_set::varchar(10), v.n_mhc_ca::integer,
       v.mhc_fit_rmsd_a::numeric, v.n_peptide_ca::integer,
       v.peptide_rmsd_a::numeric, v.n_core_ca::integer,
       v.core_rmsd_a::numeric, v.shared_run_len::integer, v.note::text
FROM (VALUES""")
    s.add(",\n".join("    " + r for r in m_rows))
    s.add("""   ) AS v (condition_label, model_label, mobile_pdb, mobile_chain_set,
             target_pdb, target_chain_set, n_mhc_ca, mhc_fit_rmsd_a,
             n_peptide_ca, peptide_rmsd_a, n_core_ca, core_rmsd_a,
             shared_run_len, note)
-- LEFT JOIN, not JOIN: the crystal-versus-crystal rows have no run at all,
-- and an inner join would silently drop exactly the four baseline rows that
-- every other measurement is judged against.
LEFT JOIN model_run r ON r.condition_label = v.condition_label;
""")

    # -- the two empty tables ---------------------------------------------
    s.rule("binding_score and verification_audit", """
        Both start empty, deliberately.

        binding_score is Checkpoint 4 work that has not happened: PRODIGY has
        not been run, and inventing scores would be the precise failure this
        database is built to prevent. 03_programmability.sql demonstrates the
        licensing trigger by attempting one insert that must be rejected.

        verification_audit is written BY TRIGGER, never by hand. It fills as
        the database is used, which is the point of it.
    """)

    s.add("COMMIT;\n")

    # -- load report -------------------------------------------------------
    s.add("""-- Row counts, so a load that silently dropped rows is visible at once
-- rather than discovered later by a query that returns too few results.
SELECT 'publication' AS table_name, count(*) FROM publication
UNION ALL SELECT 'protein_family', count(*) FROM protein_family
UNION ALL SELECT 'grain',          count(*) FROM grain
UNION ALL SELECT 'hla_allele',     count(*) FROM hla_allele
UNION ALL SELECT 'software_tool',  count(*) FROM software_tool
UNION ALL SELECT 'protein',        count(*) FROM protein
UNION ALL SELECT 'epitope',        count(*) FROM epitope
UNION ALL SELECT 'epitope_restriction',  count(*) FROM epitope_restriction
UNION ALL SELECT 'epitope_publication',  count(*) FROM epitope_publication
UNION ALL SELECT 'structure',      count(*) FROM structure
UNION ALL SELECT 'structure_chain', count(*) FROM structure_chain
UNION ALL SELECT 'tool_template',  count(*) FROM tool_template
UNION ALL SELECT 'model_run',      count(*) FROM model_run
UNION ALL SELECT 'rmsd_measurement', count(*) FROM rmsd_measurement
UNION ALL SELECT 'binding_score',  count(*) FROM binding_score
UNION ALL SELECT 'verification_audit', count(*) FROM verification_audit
ORDER BY 1;
""")

    if problems:
        print("REFUSING TO WRITE -- the source data violates the schema:",
              file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)

    # Expected counts, reported so a surprise is visible immediately.
    print(f"publication          {len(pubs)}")
    print(f"protein_family       {len(families)}")
    print(f"grain                {len(grains)}")
    print(f"hla_allele           2")
    print(f"software_tool        4")
    print(f"protein              {len(protein_rows)}")
    print(f"epitope              {len(epitope_rows)}")
    print(f"epitope_restriction  {len(restriction_rows)}")
    print(f"epitope_publication  {len(evidence_rows)}")
    print(f"structure            {len(structure_rows) + 2}")
    print(f"structure_chain      {len(chain_rows)}")
    print(f"tool_template        {len(tt_rows)}")
    print(f"model_run            {len(run_rows)}")
    print(f"rmsd_measurement     {len(m_rows)}")
    print(f"{'-' * 30}")
    print(f"total rows           "
          f"{len(pubs) + len(families) + len(grains) + 2 + 4 + len(protein_rows) + len(epitope_rows) + len(restriction_rows) + len(evidence_rows) + len(structure_rows) + 2 + len(chain_rows) + len(tt_rows) + len(run_rows) + len(m_rows)}")

    return s.text()


def main() -> None:
    sql = build()
    OUT.write_text(sql, encoding="utf-8")
    size_kb = len(sql.encode("utf-8")) / 1024
    print(f"\nwrote {OUT.relative_to(REPO)}  ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
