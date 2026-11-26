#!/usr/bin/env python3
"""Generate the data dictionary from sql/01_schema.sql.

Contributors: S. Foster (sole author)

The dictionary is a required deliverable, and a hand-written one drifts from the
schema the first time a column changes. So it is generated: the DDL is the single
source of truth and this script reads it.

    python3 make_data_dictionary.py        # writes docs/DATA_DICTIONARY.md

This is a small purpose-built reader for the SQL *this project* writes, not a
general PostgreSQL parser. That is a deliberate limit, and the reason the script
asserts rather than guesses: if it meets a construct it does not understand it
stops and says so, instead of quietly emitting a dictionary with a column
missing. A dictionary that is confidently incomplete is worse than no dictionary,
because nothing downstream would notice.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "sql" / "01_schema.sql"
OUTPUT = HERE / "docs" / "DATA_DICTIONARY.md"

# Column definitions start with an identifier; table-level constraints start
# with the CONSTRAINT keyword. Anything else in a table body is unexpected.
CONSTRAINT_RE = re.compile(r"^CONSTRAINT\s+(\w+)\s+(.*)$", re.S | re.I)
COLUMN_RE = re.compile(
    r"""^(?P<name>\w+)\s+                 # column name
         (?P<type>.+?)                    # type, possibly multi-word
         (?P<flags>(\s+(NOT\s+NULL|NULL|PRIMARY\s+KEY|UNIQUE
                        |DEFAULT\s+.+?|GENERATED\s+ALWAYS\s+AS\s+IDENTITY))*)
         \s*$""",
    re.S | re.I | re.X,
)


def strip_comments(text):
    """Remove -- comments without touching -- inside string literals."""
    out_lines = []
    for line in text.split("\n"):
        out, i, in_string = [], 0, False
        while i < len(line):
            ch = line[i]
            if in_string:
                if ch == "'":
                    if i + 1 < len(line) and line[i + 1] == "'":
                        out.append("''")
                        i += 2
                        continue
                    in_string = False
                out.append(ch)
            elif ch == "'":
                in_string = True
                out.append(ch)
            elif ch == "-" and i + 1 < len(line) and line[i + 1] == "-":
                break
            else:
                out.append(ch)
            i += 1
        out_lines.append("".join(out))
    return "\n".join(out_lines)


def split_top_level(text, separator):
    """Split on a separator that is outside both parentheses and strings."""
    parts, current, depth, in_string = [], [], 0, False
    for ch in text:
        if in_string:
            current.append(ch)
            if ch == "'":
                in_string = False
            continue
        if ch == "'":
            in_string = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == separator and depth == 0:
            parts.append("".join(current).strip())
            current = []
            continue
        current.append(ch)
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def normalize(text):
    """Collapse whitespace so multi-line definitions read as one line."""
    return re.sub(r"\s+", " ", text).strip()


def parse(sql):
    code = strip_comments(sql)
    statements = split_top_level(code, ";")

    tables = {}
    order = []

    for statement in statements:
        match = re.match(r"\s*CREATE TABLE (\w+)\s*\((.*)\)\s*$", statement, re.S | re.I)
        if not match:
            continue
        name, body = match.group(1), match.group(2)
        order.append(name)
        columns, constraints = [], []

        for part in split_top_level(body, ","):
            flat = normalize(part)
            con = CONSTRAINT_RE.match(flat)
            if con:
                constraints.append({"name": con.group(1), "body": con.group(2)})
                continue
            col = COLUMN_RE.match(flat)
            if not col:
                # Refuse to guess. An unparsed line means a silently missing row.
                sys.exit(f"ERROR: cannot parse this definition in {name}:\n  {flat}")
            columns.append(
                {
                    "name": col.group("name"),
                    "type": normalize(col.group("type")),
                    "flags": normalize(col.group("flags") or ""),
                }
            )

        tables[name] = {"columns": columns, "constraints": constraints, "indexes": []}

    # Indexes, attached to the table they cover.
    for m in re.finditer(
        r"CREATE INDEX (\w+)\s+ON\s+(\w+)\s*\(([^)]*)\)([^;]*)", code, re.I
    ):
        index, table, cols, extra = m.group(1), m.group(2), m.group(3), m.group(4)
        if table in tables:
            tables[table]["indexes"].append(
                {"name": index, "columns": normalize(cols), "partial": normalize(extra)}
            )

    domains = [
        {"name": n, "base": normalize(b), "check": normalize(c)}
        for n, b, c in re.findall(
            r"CREATE DOMAIN (\w+) AS ([\w()\d, ]+?)\s*CHECK\s*\((.*?)\);", code, re.S | re.I
        )
    ]
    enums = [
        {"name": n, "values": [v.strip().strip("'") for v in vals.split(",")]}
        for n, vals in re.findall(
            r"CREATE TYPE (\w+) AS ENUM\s*\((.*?)\);", code, re.S | re.I
        )
    ]

    # Table and column comments, used as the description text.
    comments = {}
    for m in re.finditer(
        r"COMMENT ON (TABLE|COLUMN) ([\w.]+) IS\s*((?:'(?:[^']|'')*'\s*)+);", code, re.I
    ):
        pieces = re.findall(r"'((?:[^']|'')*)'", m.group(3))
        comments[m.group(2)] = "".join(pieces).replace("''", "'")

    return order, tables, domains, enums, comments


def key_label(table, column, constraints, flags):
    """Work out what kind of key a column is, for the Key column."""
    labels = []
    if re.search(r"PRIMARY\s+KEY", flags, re.I):
        labels.append("PK")
    for c in constraints:
        body = c["body"]
        pk = re.match(r"PRIMARY\s+KEY\s*\(([^)]*)\)", body, re.I)
        if pk and column in [x.strip() for x in pk.group(1).split(",")]:
            labels.append("PK")
        fk = re.match(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(\w+)\s*\(([^)]*)\)", body, re.I)
        if fk and column in [x.strip() for x in fk.group(1).split(",")]:
            labels.append(f"FK → {fk.group(2)}.{fk.group(3).strip()}")
        uq = re.match(r"UNIQUE\s*\(([^)]*)\)", body, re.I)
        if uq and column in [x.strip() for x in uq.group(1).split(",")]:
            labels.append("UQ")
    if re.search(r"\bUNIQUE\b", flags, re.I):
        labels.append("UQ")
    # Preserve order, drop duplicates.
    seen, unique = set(), []
    for label in labels:
        if label not in seen:
            seen.add(label)
            unique.append(label)
    return ", ".join(unique)


def relationships(tables):
    """Every foreign key as a relationship, with its cardinality.

    A foreign key is 1:N by default: many rows on the referencing side point at
    one row on the referenced side. It is 1:1 instead when the referencing
    column is itself unique. A table whose primary key is exactly two foreign
    keys is a bridge, which means the two tables it joins are M:N.
    """
    rels = []
    for name in tables:
        table = tables[name]
        pk_cols = []
        fk_cols = {}
        unique_cols = set()

        for col in table["columns"]:
            if re.search(r"PRIMARY\s+KEY", col["flags"], re.I):
                pk_cols = [col["name"]]
            if re.search(r"\bUNIQUE\b", col["flags"], re.I):
                unique_cols.add(col["name"])

        for c in table["constraints"]:
            body = c["body"]
            pk = re.match(r"PRIMARY\s+KEY\s*\(([^)]*)\)", body, re.I)
            if pk:
                pk_cols = [x.strip() for x in pk.group(1).split(",")]
            uq = re.match(r"UNIQUE\s*\(([^)]*)\)", body, re.I)
            if uq:
                cols = [x.strip() for x in uq.group(1).split(",")]
                if len(cols) == 1:
                    unique_cols.add(cols[0])
            fk = re.match(
                r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(\w+)\s*\(([^)]*)\)", body, re.I
            )
            if fk:
                local = [x.strip() for x in fk.group(1).split(",")]
                fk_cols[tuple(local)] = (fk.group(2), fk.group(3).strip(), c["name"])

        is_bridge = len(pk_cols) == 2 and all((c,) in fk_cols for c in pk_cols)

        for local, (target, target_col, cname) in fk_cols.items():
            if is_bridge and len(local) == 1 and local[0] in pk_cols:
                other = [c for c in pk_cols if c != local[0]][0]
                partner = fk_cols.get((other,), (None,))[0]
                card = f"M:N with `{partner}`" if partner else "M:N"
            elif len(local) == 1 and local[0] in unique_cols:
                card = "1:1"
            else:
                card = "1:N"
            optional = not any(
                re.search(r"NOT\s+NULL", col["flags"], re.I)
                for col in table["columns"]
                if col["name"] == local[0]
            )
            rels.append(
                {
                    "child": name,
                    "child_cols": ", ".join(local),
                    "parent": target,
                    "parent_col": target_col,
                    "cardinality": card,
                    "optional": optional,
                    "constraint": cname,
                }
            )
    return rels


def main():
    if not SCHEMA.exists():
        sys.exit(f"ERROR: {SCHEMA} not found")

    order, tables, domains, enums, comments = parse(SCHEMA.read_text(encoding="utf-8"))

    if not tables:
        sys.exit("ERROR: no CREATE TABLE statements found — is the schema file right?")

    # Fail loudly on the two things the rubric checks that are easy to break:
    # a foreign key pointing at a table that does not exist, and an entity
    # related to fewer than two others.
    links = {n: set() for n in tables}
    for name, table in tables.items():
        for c in table["constraints"]:
            m = re.search(r"REFERENCES\s+(\w+)", c["body"], re.I)
            if not m:
                continue
            target = m.group(1)
            if target not in tables:
                sys.exit(f"ERROR: {name}.{c['name']} references unknown table '{target}'")
            if target != name:
                links[name].add(target)
                links[target].add(name)

    underlinked = sorted(n for n, v in links.items() if len(v) < 2)
    if underlinked:
        sys.exit(
            "ERROR: these entities are related to fewer than two others, which the\n"
            "       assignment requires: " + ", ".join(underlinked)
        )

    total_columns = sum(len(t["columns"]) for t in tables.values())
    total_constraints = sum(len(t["constraints"]) for t in tables.values())
    total_indexes = sum(len(t["indexes"]) for t in tables.values())
    foreign_keys = sum(
        1
        for t in tables.values()
        for c in t["constraints"]
        if re.search(r"FOREIGN\s+KEY", c["body"], re.I)
    )

    out = []
    w = out.append

    w("# Data Dictionary — Epitope Provenance Database (EPD)")
    w("")
    w("Prolamin Labs · CSCI 52 final project, deliverable 2 · S. Foster")
    w("")
    w("> **Generated file — do not edit by hand.**")
    w("> Produced from `sql/01_schema.sql` by `make_data_dictionary.py`.")
    w("> Change the schema and regenerate; edits made here are overwritten.")
    w("")
    w("## Summary")
    w("")
    w("| | Count | Rubric minimum |")
    w("| --- | --- | --- |")
    w(f"| Tables | {len(tables)} | 8 |")
    w(f"| Columns (attributes) | {total_columns} | 40 |")
    w(f"| Table-level constraints | {total_constraints} | — |")
    w(f"| of which foreign keys | {foreign_keys} | — |")
    w(f"| Indexes | {total_indexes} | — |")
    w(f"| User-defined domains | {len(domains)} | — |")
    w(f"| Enumerated types | {len(enums)} | — |")
    w("")

    # --- user-defined types
    w("## User-defined types")
    w("")
    w("Domains are reusable column types that carry their own validation, so a")
    w("rule is written once and applied everywhere that type is used.")
    w("")
    w("| Domain | Base type | Validation |")
    w("| --- | --- | --- |")
    for d in domains:
        check = d["check"].replace("|", "\\|")
        w(f"| `{d['name']}` | `{d['base']}` | `{check}` |")
    w("")
    w("Enumerated types are closed sets: a value outside the list is an error,")
    w("not a new category.")
    w("")
    w("| Type | Permitted values |")
    w("| --- | --- |")
    for e in enums:
        values = ", ".join(f"`{v}`" for v in e["values"])
        w(f"| `{e['name']}` | {values} |")
    w("")

    # --- relationships and cardinality
    rels = relationships(tables)
    w("## Relationships")
    w("")
    w("One row per foreign key. Cardinality is read off the keys: a foreign key is")
    w("1:N unless its column is unique (1:1), and a table whose primary key is two")
    w("foreign keys is a bridge, making the pair it joins M:N. \"Optional\" means the")
    w("referencing column is nullable, so a child may exist with no parent.")
    w("")
    w("| Child table | Column(s) | Parent table | Cardinality | Optional |")
    w("| --- | --- | --- | --- | --- |")
    for r in sorted(rels, key=lambda x: (x["child"], x["child_cols"])):
        w(
            f"| `{r['child']}` | `{r['child_cols']}` | `{r['parent']}.{r['parent_col']}` "
            f"| {r['cardinality']} | {'yes' if r['optional'] else 'no'} |"
        )
    w("")
    bridges = sorted({r["child"] for r in rels if r["cardinality"].startswith("M:N")})
    if bridges:
        w("**M:N bridge tables:** " + ", ".join(f"`{b}`" for b in bridges) + ".")
        w("")
    w(f"Every entity is related to at least two others; verified by "
      f"`make_data_dictionary.py`, which refuses to generate otherwise.")
    w("")

    # --- per-table detail
    w("## Tables")
    w("")
    for name in order:
        table = tables[name]
        w(f"### `{name}`")
        w("")
        if name in comments:
            w(comments[name])
            w("")

        w("| Column | Type | Null | Key | Default |")
        w("| --- | --- | --- | --- | --- |")
        for col in table["columns"]:
            flags = col["flags"]
            nullable = "no" if re.search(r"NOT\s+NULL", flags, re.I) else "yes"
            if re.search(r"PRIMARY\s+KEY", flags, re.I):
                nullable = "no"
            key = key_label(name, col["name"], table["constraints"], flags)
            default = ""
            dm = re.search(r"DEFAULT\s+(.+?)(?:\s+(?:NOT\s+NULL|UNIQUE|PRIMARY)|$)", flags, re.I)
            if dm:
                default = f"`{dm.group(1).strip()}`"
            if re.search(r"GENERATED\s+ALWAYS\s+AS\s+IDENTITY", flags, re.I):
                default = "identity"
                nullable = "no"
            qualified = f"{name}.{col['name']}"
            type_cell = f"`{col['type']}`"
            w(f"| `{col['name']}` | {type_cell} | {nullable} | {key} | {default} |")
        w("")

        # Column-level notes from COMMENT ON COLUMN.
        notes = [
            (c["name"], comments[f"{name}.{c['name']}"])
            for c in table["columns"]
            if f"{name}.{c['name']}" in comments
        ]
        if notes:
            for col_name, note in notes:
                w(f"- **`{col_name}`** — {note}")
            w("")

        checks = [c for c in table["constraints"] if re.match(r"CHECK", c["body"], re.I)]
        if checks:
            w("**Constraints**")
            w("")
            w("| Name | Rule |")
            w("| --- | --- |")
            for c in checks:
                body = c["body"].replace("|", "\\|")
                w(f"| `{c['name']}` | `{body}` |")
            w("")

        if table["indexes"]:
            w("**Indexes**: " + ", ".join(
                f"`{i['name']}` on ({i['columns']})"
                + (f" {i['partial']}" if i["partial"] else "")
                for i in table["indexes"]
            ))
            w("")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(out) + "\n", encoding="utf-8")

    print(f"wrote {OUTPUT.relative_to(HERE)}")
    print(
        f"  {len(tables)} tables, {total_columns} columns, {total_constraints} constraints "
        f"({foreign_keys} FKs), {total_indexes} indexes, "
        f"{len(domains)} domains, {len(enums)} enums"
    )


if __name__ == "__main__":
    main()
