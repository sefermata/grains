#!/usr/bin/env python3
"""Flatten sql/01_schema.sql into DDL that Lucidchart's ERD importer accepts.

Contributors: S. Foster (sole author)

    python3 make_erd_sql.py

Lucidchart builds an ERD from pasted CREATE TABLE statements, but its parser
handles a plain subset of SQL. The real schema uses PostgreSQL features it does
not read: CREATE DOMAIN, CREATE TYPE ... AS ENUM, GENERATED ALWAYS AS IDENTITY,
partial indexes, COMMENT ON. Pasting 01_schema.sql directly produces either an
error or, worse, a diagram silently missing tables.

So this writes docs/erd_lucidchart.sql, which keeps exactly what a diagram
needs -- tables, columns, types, primary keys, foreign keys, uniqueness -- and
drops what it does not: CHECK constraints, indexes, defaults, comments.

It is GENERATED, never edited. The ERD is a deliverable and the schema is the
thing being delivered; a hand-drawn diagram drifts from the database the moment
a column changes, and then the submission contradicts itself. Regenerate
instead, and re-import.

Domains are resolved to the base type they wrap, and enums become varchar wide
enough for their longest value, with the allowed values kept as a trailing
comment so the information is not lost on the way out.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "sql" / "01_schema.sql"
OUT = HERE / "docs" / "erd_lucidchart.sql"


def strip_comments(text):
    """Remove -- comments, leaving string literals alone."""
    out = []
    for line in text.split("\n"):
        quoted = False
        cut = len(line)
        i = 0
        while i < len(line) - 1:
            if line[i] == "'":
                quoted = not quoted
            elif line[i : i + 2] == "--" and not quoted:
                cut = i
                break
            i += 1
        out.append(line[:cut].rstrip())
    return "\n".join(out)


def split_top_level(text, separator=","):
    """Split on a separator that is not inside parentheses."""
    parts, depth, current = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == separator and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    if "".join(current).strip():
        parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def parse_domains(sql):
    """CREATE DOMAIN name AS basetype ... -> {name: basetype}"""
    found = {}
    for m in re.finditer(
        r"CREATE\s+DOMAIN\s+(\w+)\s+AS\s+([A-Za-z]+(?:\s*\([^)]*\))?)", sql, re.I
    ):
        found[m.group(1).lower()] = m.group(2).strip()
    return found


def parse_enums(sql):
    """CREATE TYPE name AS ENUM (...) -> {name: [values]}"""
    found = {}
    for m in re.finditer(
        r"CREATE\s+TYPE\s+(\w+)\s+AS\s+ENUM\s*\(([^)]*)\)", sql, re.I | re.S
    ):
        values = re.findall(r"'([^']*)'", m.group(2))
        found[m.group(1).lower()] = values
    return found


def resolve_type(declared, domains, enums):
    """Map a schema type onto something Lucidchart understands."""
    key = declared.lower().strip()
    bare = re.sub(r"\s*\(.*", "", key)
    if bare in domains:
        return domains[bare], f"domain {bare}"
    if bare in enums:
        values = enums[bare]
        width = max(len(v) for v in values)
        return f"varchar({width})", f"enum {bare}: {', '.join(values)}"
    return declared.strip(), None


def parse_tables(sql, domains, enums):
    tables = []
    for m in re.finditer(r"CREATE\s+TABLE\s+(\w+)\s*\((.*?)\n\);", sql, re.S | re.I):
        name, body = m.group(1), m.group(2)
        columns, pk, fks, uniques = [], [], [], []

        for item in split_top_level(body):
            flat = " ".join(item.split())
            if not flat:
                continue

            if flat.upper().startswith("CONSTRAINT") or flat.upper().startswith(
                ("PRIMARY KEY", "FOREIGN KEY", "UNIQUE", "CHECK")
            ):
                if re.search(r"\bCHECK\b", flat, re.I):
                    continue  # not shown on an ERD
                pkm = re.search(r"PRIMARY\s+KEY\s*\(([^)]*)\)", flat, re.I)
                if pkm:
                    pk = [c.strip() for c in pkm.group(1).split(",")]
                    continue
                fkm = re.search(
                    r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(\w+)\s*\(([^)]*)\)",
                    flat,
                    re.I,
                )
                if fkm:
                    fks.append(
                        (
                            [c.strip() for c in fkm.group(1).split(",")],
                            fkm.group(2),
                            [c.strip() for c in fkm.group(3).split(",")],
                        )
                    )
                    continue
                um = re.search(r"\bUNIQUE\s*\(([^)]*)\)", flat, re.I)
                if um:
                    uniques.append([c.strip() for c in um.group(1).split(",")])
                continue

            cm = re.match(r"^(\w+)\s+(.+)$", flat)
            if not cm:
                sys.exit(f"ERROR: cannot parse column in {name}:\n  {flat}")
            col, rest = cm.group(1), cm.group(2)

            tm = re.match(r"^([A-Za-z_]\w*(?:\s*\([^)]*\))?)", rest)
            declared = tm.group(1)
            sql_type, note = resolve_type(declared, domains, enums)

            tail = rest[len(declared) :]
            not_null = bool(re.search(r"\bNOT\s+NULL\b", tail, re.I))
            if re.search(r"\bPRIMARY\s+KEY\b", tail, re.I):
                pk = [col]
                not_null = True
            if re.search(r"\bUNIQUE\b", tail, re.I):
                uniques.append([col])

            columns.append(
                {"name": col, "type": sql_type, "not_null": not_null, "note": note}
            )

        if not pk:
            sys.exit(f"ERROR: no primary key found for table {name}")
        tables.append(
            {"name": name, "columns": columns, "pk": pk, "fks": fks, "uniques": uniques}
        )
    return tables


def main():
    if not SCHEMA.exists():
        sys.exit(f"ERROR: {SCHEMA} not found")
    raw = SCHEMA.read_text(encoding="utf-8")
    sql = strip_comments(raw)

    domains = parse_domains(sql)
    enums = parse_enums(sql)
    tables = parse_tables(sql, domains, enums)

    if not tables:
        sys.exit("ERROR: no CREATE TABLE statements parsed")

    # Every foreign key must name a table that is in the output, or the
    # imported diagram would be missing a relationship with no warning.
    names = {t["name"] for t in tables}
    n_fks = 0
    for t in tables:
        for cols, target, _ in t["fks"]:
            n_fks += 1
            if target not in names:
                sys.exit(f"ERROR: {t['name']} references unknown table '{target}'")

    out = []
    out.append("-- Contributors: Sarah Foster (sole author)")
    out.append("--")
    out.append("-- GENERATED by make_erd_sql.py from sql/01_schema.sql -- do not edit.")
    out.append("--")
    out.append("-- Flattened for Lucidchart's ERD importer, which reads a plain subset")
    out.append("-- of SQL. Domains are resolved to their base type and enums to varchar;")
    out.append("-- CHECK constraints, indexes, defaults and comments are omitted because")
    out.append("-- an ERD does not show them. The authoritative schema is 01_schema.sql.")
    out.append("--")
    out.append(f"-- {len(tables)} tables, {sum(len(t['columns']) for t in tables)} columns, {n_fks} foreign keys.")
    out.append("--")
    out.append("-- TYPES FLATTENED FOR IMPORT. The real column types are these; what")
    out.append("-- appears below is the base type each one wraps, because the importer")
    out.append("-- does not read CREATE DOMAIN or CREATE TYPE.")
    out.append("--")
    for name, base in sorted(domains.items()):
        out.append(f"--   DOMAIN {name:<22} -> {base}")
    for name, values in sorted(enums.items()):
        width = max(len(v) for v in values)
        out.append(f"--   ENUM   {name:<22} -> varchar({width})  ({', '.join(values)})")
    out.append("")

    for t in tables:
        out.append(f"CREATE TABLE {t['name']} (")
        lines = []
        width = max(len(c["name"]) for c in t["columns"])
        twidth = max(len(c["type"]) for c in t["columns"])
        for c in t["columns"]:
            # No inline comments. An earlier version put the domain/enum note
            # at the end of the line, and the comma that separates columns was
            # then appended AFTER it -- so the comment swallowed the comma and
            # the statement no longer parsed. The notes live in the header
            # legend instead, where no punctuation can be lost in them.
            line = f"    {c['name']:<{width}}  {c['type']:<{twidth}}"
            if c["not_null"]:
                line += " NOT NULL"
            lines.append(line.rstrip())
        lines.append(f"    PRIMARY KEY ({', '.join(t['pk'])})")
        for cols in t["uniques"]:
            lines.append(f"    UNIQUE ({', '.join(cols)})")
        for cols, target, tcols in t["fks"]:
            lines.append(
                f"    FOREIGN KEY ({', '.join(cols)}) "
                f"REFERENCES {target} ({', '.join(tcols)})"
            )
        out.append(",\n".join(lines))
        out.append(");")
        out.append("")

    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {OUT.relative_to(HERE)}")
    print(
        f"  {len(tables)} tables, {sum(len(t['columns']) for t in tables)} columns, "
        f"{n_fks} foreign keys, {len(domains)} domains resolved, {len(enums)} enums flattened"
    )


if __name__ == "__main__":
    sys.exit(main())
