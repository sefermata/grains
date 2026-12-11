#!/usr/bin/env python3
"""Build docs/erd_page.html: the ERD and the data dictionary on one page.

Contributors: Sarah Foster (sole author)

    python3 make_erd_page.py

Reads sql/01_schema.sql. Nothing here is hand-repeated from the schema, so the
diagram, the relationship list and the per-table dictionary cannot drift apart.
The diagram is Mermaid, which Artifacts render natively -- no library needed.
"""

import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "sql" / "01_schema.sql"
OUT = HERE / "docs" / "erd_page.html"
E = html.escape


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
                f = re.search(r"FOREIGN KEY\s*\(([^)]*)\)\s*REFERENCES (\w+)\s*\(([^)]*)\)",
                              cbody, re.I)
                if f:
                    fks.append(([c.strip() for c in f.group(1).split(",")], f.group(2),
                                [c.strip() for c in f.group(3).split(",")]))
                    continue
                u = re.search(r"\bUNIQUE\s*\(([^)]*)\)", cbody, re.I)
                if u:
                    uniq.append([c.strip() for c in u.group(1).split(",")])
                continue
            cm = re.match(r"^(\w+)\s+(.+)$", flat)
            if not cm:
                sys.exit(f"ERROR: cannot parse column in {name}: {flat}")
            col, rest = cm.group(1), cm.group(2)
            t = re.match(r"^([A-Za-z_]\w*(?:\s*\([^)]*\))?)", rest).group(1)
            tail = rest[len(t):]
            nn = bool(re.search(r"\bNOT NULL\b", tail, re.I))
            if re.search(r"\bPRIMARY KEY\b", tail, re.I):
                pk = [col]; nn = True
            if re.search(r"\bUNIQUE\b", tail, re.I):
                uniq.append([col])
            cols.append({"name": col, "type": t.strip(), "nn": nn,
                         "ident": bool(re.search(r"GENERATED ALWAYS", tail, re.I))})
        tables.append({"name": name, "cols": cols, "pk": pk, "fks": fks,
                       "uniq": uniq, "checks": checks, "named": named})

    indexes = {}
    for m in re.finditer(r"CREATE (UNIQUE )?INDEX (\w+)\s+ON (\w+)\s*\(([^)]*)\)([^;]*);",
                         nc, re.I):
        u, iname, tname, icols, tail = m.groups()
        w = re.search(r"WHERE (.+)", tail, re.S)
        indexes.setdefault(tname, []).append(
            {"name": iname, "cols": " ".join(icols.split()), "unique": bool(u),
             "where": " ".join(w.group(1).split()) if w else ""})

    return tables, domains, dchecks, enums, indexes


def relationships(tables):
    nullable = {(t["name"], c["name"]): not c["nn"] for t in tables for c in t["cols"]}
    rels = []
    for t in tables:
        fkcols = [c for cols, _, _ in t["fks"] for c in cols]
        bridge = len(t["pk"]) == 2 and all(c in fkcols for c in t["pk"])
        for cols, target, tcols in t["fks"]:
            rels.append({"child": t["name"], "cols": cols, "parent": target,
                         "pcols": tcols,
                         "bridge": bridge and all(c in t["pk"] for c in cols),
                         "optional": any(nullable.get((t["name"], c), False) for c in cols)})
    return rels


def mermaid(tables, rels):
    lines = ["erDiagram"]
    for t in tables:
        fkcols = {c for cols, _, _ in t["fks"] for c in cols}
        ucols = {c[0] for c in t["uniq"] if len(c) == 1}
        lines.append(f"  {t['name']} {{")
        for c in t["cols"]:
            base = re.sub(r"\s*\(.*", "", c["type"])
            marks = []
            if c["name"] in t["pk"]:
                marks.append("PK")
            if c["name"] in fkcols:
                marks.append("FK")
            if c["name"] in ucols and c["name"] not in t["pk"]:
                marks.append("UK")
            lines.append(f"    {base} {c['name']}" + (" " + ",".join(marks) if marks else ""))
        lines.append("  }")
    seen = set()
    for r in rels:
        left = "|o" if r["optional"] else "||"
        label = ",".join(r["cols"])
        if (r["parent"], r["child"], label) in seen:
            continue
        seen.add((r["parent"], r["child"], label))
        lines.append(f'  {r["parent"]} {left}--o{{ {r["child"]} : "{label}"')
    return "\n".join(lines)


CSS = """
/* One reading column; diagram and wide tables get their own scroll surfaces. */
:root{
  --bg:#faf8f3; --surface:#fffefb; --surface-2:#f2ece0;
  --fg:#241f18; --fg-dim:#5e564a; --fg-faint:#8c8273;
  --rule:#ddd4c4; --rule-soft:#ece5d9;
  --accent:#8a5a14; --accent-soft:#f1e4cd;
  --teal:#1f5f58; --teal-soft:#dcebe8;
  --warn:#8a3a1e; --warn-soft:#f6e2d9;
  --font-display:"IBM Plex Serif",Georgia,serif;
  --font-body:"IBM Plex Sans",system-ui,sans-serif;
  --font-mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#16140f; --surface:#1f1c15; --surface-2:#282318;
  --fg:#f0eade; --fg-dim:#b6ab98; --fg-faint:#887e6e;
  --rule:#3a3429; --rule-soft:#2c271e;
  --accent:#d9a64a; --accent-soft:#3a2d16;
  --teal:#6fb3a8; --teal-soft:#16302c;
  --warn:#d98a66; --warn-soft:#3a241b;
  color-scheme:dark;
}}
:root[data-theme="dark"]{
  --bg:#16140f; --surface:#1f1c15; --surface-2:#282318;
  --fg:#f0eade; --fg-dim:#b6ab98; --fg-faint:#887e6e;
  --rule:#3a3429; --rule-soft:#2c271e;
  --accent:#d9a64a; --accent-soft:#3a2d16;
  --teal:#6fb3a8; --teal-soft:#16302c;
  --warn:#d98a66; --warn-soft:#3a241b;
  color-scheme:dark;
}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);font-family:var(--font-body);
  font-size:15px;line-height:1.6;margin:0}
.wrap{max-width:1080px;margin:0 auto;
  padding-left:max(16px,env(safe-area-inset-left,0px));
  padding-right:max(16px,env(safe-area-inset-right,0px));
  padding-block:40px 72px}
h1,h2,h3{font-family:var(--font-display);text-wrap:balance;margin:0}
h1{font-size:clamp(28px,5vw,40px);font-weight:600;letter-spacing:-.01em}
h2{font-size:24px;font-weight:600;margin-block:56px 6px;padding-top:20px;
  border-top:1px solid var(--rule)}
h3{font-size:17px;font-weight:600}
p{margin:10px 0;max-width:68ch;color:var(--fg-dim)}
code,.mono{font-family:var(--font-mono);font-size:.92em}
a{color:var(--accent)}
.eyebrow{font-size:11px;letter-spacing:.14em;text-transform:uppercase;
  color:var(--fg-faint);font-weight:600;margin:0 0 10px}
.lede{font-size:17px;color:var(--fg-dim);max-width:62ch;margin-top:12px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));
  gap:1px;background:var(--rule);border:1px solid var(--rule);margin-top:28px}
.stat{background:var(--surface);padding:14px 16px;min-width:0}
.stat b{display:block;font-family:var(--font-mono);font-size:24px;font-weight:500;
  color:var(--accent);font-variant-numeric:tabular-nums}
.stat span{display:block;font-size:11px;color:var(--fg-faint);margin-top:2px;
  letter-spacing:.04em}
.stat em{font-style:normal;color:var(--teal);font-size:11px}
.scroll{overflow-x:auto;border:1px solid var(--rule);background:var(--surface);
  margin-top:16px}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{text-align:left;padding:7px 12px;border-bottom:1px solid var(--rule-soft);
  vertical-align:top;white-space:nowrap}
th{font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:var(--fg-faint);
  font-weight:600;background:var(--surface-2);position:sticky;top:0}
td.wrap-cell{white-space:normal;min-width:260px}
tr:last-child td{border-bottom:0}
.tag{font-family:var(--font-mono);font-size:10.5px;padding:1px 5px;border-radius:2px;
  letter-spacing:.03em;white-space:nowrap}
.pk{background:var(--accent-soft);color:var(--accent);font-weight:500}
.fk{background:var(--teal-soft);color:var(--teal)}
.uk{background:var(--surface-2);color:var(--fg-dim)}
.null{color:var(--fg-faint)}
.req{color:var(--warn)}
.mermaid{background:var(--surface);padding:20px;min-width:900px}
.diagram{overflow-x:auto;border:1px solid var(--rule);margin-top:18px}
.note{background:var(--surface-2);border-left:3px solid var(--accent);
  padding:12px 16px;margin-top:18px;font-size:13.5px;color:var(--fg-dim)}
.note b{color:var(--fg)}
.toc{display:flex;flex-wrap:wrap;gap:6px;margin-top:18px}
.toc a{font-family:var(--font-mono);font-size:12px;text-decoration:none;
  padding:3px 8px;border:1px solid var(--rule);background:var(--surface);
  color:var(--fg-dim)}
.toc a:hover{border-color:var(--accent);color:var(--accent)}
.tbl{margin-top:34px;scroll-margin-top:16px}
.tbl-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.tbl-head h3{font-family:var(--font-mono);font-size:16px;color:var(--accent)}
.tbl-head .meta{font-size:12px;color:var(--fg-faint)}
.sub{font-size:11px;letter-spacing:.08em;text-transform:uppercase;
  color:var(--fg-faint);font-weight:600;margin:14px 0 4px}
ul.plain{margin:4px 0;padding-left:18px;font-size:13px;color:var(--fg-dim)}
ul.plain li{margin:3px 0}
ul.plain code{color:var(--fg)}
footer{margin-top:64px;padding-top:18px;border-top:1px solid var(--rule);
  font-size:12px;color:var(--fg-faint)}
@media (max-width:560px){
  th,td{padding:6px 9px;font-size:12.5px}
  .stat b{font-size:20px}
}
"""


def main():
    tables, domains, dchecks, enums, indexes = parse(SCHEMA.read_text(encoding="utf-8"))
    rels = relationships(tables)

    ncols = sum(len(t["cols"]) for t in tables)
    # Count named table-level CONSTRAINT clauses -- the same definition
    # make_data_dictionary.py uses, so the two documents agree.
    nconstraints = sum(len(t["named"]) for t in tables)
    nidx = sum(len(v) for v in indexes.values())
    bridges = sorted({r["child"] for r in rels if r["bridge"]})
    optional = [r for r in rels if r["optional"]]

    links = {t["name"]: set() for t in tables}
    for r in rels:
        if r["child"] != r["parent"]:
            links[r["child"]].add(r["parent"]); links[r["parent"]].add(r["child"])
    under = sorted(n for n, v in links.items() if len(v) < 2)
    if under:
        sys.exit(f"ERROR: entities linked to fewer than two others: {under}")
    hubs = sorted(links.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:2]

    P = []
    A = P.append
    A("<title>Epitope Provenance Database</title>")
    A('<meta name="claude:viewport-fit-sides" content="cover">')
    A('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
      "family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&"
      'family=IBM+Plex+Serif:wght@500;600&display=swap">')
    A(f"<style>{CSS}</style>")
    A('<div class="wrap">')

    A('<p class="eyebrow">ImmunoLabs · CSCI 52 · Deliverable 2</p>')
    A("<h1>Epitope Provenance Database</h1>")
    A('<p class="lede">Entity-relationship diagram and data dictionary for the '
      "PostgreSQL schema that holds ImmunoLabs' grain-peptide dataset: which "
      "peptide came from which protein, under which citation, modeled against "
      "which template, with what accuracy.</p>")

    A('<div class="stats">')
    for label, value, minimum in [
        ("Tables", len(tables), "min 8"), ("Attributes", ncols, "min 40"),
        ("Relationships", len(rels), ""), ("Constraints", nconstraints, ""),
        ("Indexes", nidx, ""), ("Domains", len(domains), ""),
        ("Enum types", len(enums), ""),
    ]:
        A(f'<div class="stat"><b>{value}</b><span>{label}'
          + (f' <em>{minimum}</em>' if minimum else "") + "</span></div>")
    A("</div>")

    A("<h2>Entity-relationship diagram</h2>")
    A("<p>Crow's foot at the <em>many</em> end. A single bar means exactly one; "
      "a bar with a circle means zero or one, which marks an "
      f"<strong>optional</strong> relationship. {len(optional)} of the "
      f"{len(rels)} are optional.</p>")
    A('<div class="diagram"><pre class="mermaid">')
    A(E(mermaid(tables, rels)))
    A("</pre></div>")

    A('<div class="note"><b>Reading it.</b> The spine runs '
      "<code>protein_family → grain → protein → epitope → model_run → "
      "rmsd_measurement</code>: a family of storage proteins, carried by a grain, "
      "as a specific protein, containing an epitope, modeled by a run, producing "
      "accuracy measurements. The hubs are <code>"
      + "</code> and <code>".join(h[0] for h in hubs)
      + f"</code>, with {hubs[0][1].__len__()} and {hubs[1][1].__len__()} "
      "relationships.</div>")

    A("<h2>Relationships</h2>")
    A("<p>One row per foreign key, derived from the keys rather than written by "
      "hand. A key is 1:N unless its column is unique; a table whose primary key "
      "is two foreign keys is a bridge, which makes the pair it joins M:N.</p>")
    A('<div class="scroll"><table><thead><tr>'
      "<th>Child</th><th>Column</th><th>Parent</th><th>Cardinality</th>"
      "<th>Optional</th></tr></thead><tbody>")
    for r in sorted(rels, key=lambda r: (r["child"], r["cols"][0])):
        card = ("M:N bridge" if r["bridge"] else "1:N")
        opt = ('<span class="null">yes</span>' if r["optional"] else "no")
        A(f'<tr><td><code>{E(r["child"])}</code></td>'
          f'<td><code>{E(", ".join(r["cols"]))}</code></td>'
          f'<td><code>{E(r["parent"])}.{E(", ".join(r["pcols"]))}</code></td>'
          f"<td>{card}</td><td>{opt}</td></tr>")
    A("</tbody></table></div>")
    if bridges:
        A(f'<p><strong>Bridge tables:</strong> <code>'
          + "</code>, <code>".join(bridges) + "</code>.</p>")

    A("<h2>User-defined types</h2>")
    A("<p>Domains are reusable column types that carry their own validation, so "
      "a rule is written once and applied everywhere that type is used.</p>")
    A('<div class="scroll"><table><thead><tr><th>Domain</th><th>Base type</th>'
      "<th>Validation</th></tr></thead><tbody>")
    for name, base in domains.items():
        chk = " ".join(dchecks.get(name, "").split())
        A(f'<tr><td><code>{E(name)}</code></td><td><code>{E(base)}</code></td>'
          f'<td class="wrap-cell"><code>{E(chk)}</code></td></tr>')
    A("</tbody></table></div>")
    A("<p>Enumerated types are closed sets: a value outside the list is an error, "
      "not a new category.</p>")
    A('<div class="scroll"><table><thead><tr><th>Type</th><th>Permitted values</th>'
      "</tr></thead><tbody>")
    for name, values in enums.items():
        A(f'<tr><td><code>{E(name)}</code></td><td class="wrap-cell"><code>'
          + "</code>, <code>".join(E(v) for v in values) + "</code></td></tr>")
    A("</tbody></table></div>")

    A("<h2>Data dictionary</h2>")
    A(f"<p>All {len(tables)} tables, {ncols} attributes. "
      '<span class="tag pk">PK</span> primary key, '
      '<span class="tag fk">FK</span> foreign key, '
      '<span class="tag uk">UK</span> unique.</p>')
    A('<div class="toc">')
    for t in tables:
        A(f'<a href="#t-{t["name"]}">{E(t["name"])}</a>')
    A("</div>")

    for t in tables:
        fkmap = {c: (tgt, tc) for cols, tgt, tc in t["fks"]
                 for c, tc in zip(cols, tc)}
        ucols = {c[0] for c in t["uniq"] if len(c) == 1}
        A(f'<div class="tbl" id="t-{t["name"]}">')
        A('<div class="tbl-head">')
        A(f"<h3>{E(t['name'])}</h3>")
        A(f'<span class="meta">{len(t["cols"])} columns · '
          f'PK ({E(", ".join(t["pk"]))})</span>')
        A("</div>")
        A('<div class="scroll"><table><thead><tr><th>Column</th><th>Type</th>'
          "<th>Null</th><th>Key</th><th>References</th></tr></thead><tbody>")
        for c in t["cols"]:
            tags = []
            if c["name"] in t["pk"]:
                tags.append('<span class="tag pk">PK</span>')
            if c["name"] in fkmap:
                tags.append('<span class="tag fk">FK</span>')
            if c["name"] in ucols and c["name"] not in t["pk"]:
                tags.append('<span class="tag uk">UK</span>')
            ref = ""
            if c["name"] in fkmap:
                tgt, tc = fkmap[c["name"]]
                ref = f"<code>{E(tgt)}.{E(tc)}</code>"
            nul = ('<span class="req">no</span>' if c["nn"]
                   else '<span class="null">yes</span>')
            typ = E(c["type"]) + (" <em>identity</em>" if c["ident"] else "")
            A(f'<tr><td><code>{E(c["name"])}</code></td><td><code>{typ}</code></td>'
              f"<td>{nul}</td><td>{' '.join(tags)}</td><td>{ref}</td></tr>")
        A("</tbody></table></div>")

        if t["checks"]:
            A('<p class="sub">Check constraints</p><ul class="plain">')
            for cname, cbody in t["checks"]:
                body = " ".join(cbody.split())
                A(f"<li><code>{E(cname or '(unnamed)')}</code> — <code>{E(body)}</code></li>")
            A("</ul>")
        if t["uniq"]:
            A('<p class="sub">Unique</p><ul class="plain">')
            for u in t["uniq"]:
                A(f"<li><code>({E(', '.join(u))})</code></li>")
            A("</ul>")
        if indexes.get(t["name"]):
            A('<p class="sub">Indexes</p><ul class="plain">')
            for ix in indexes[t["name"]]:
                extra = f" <em>where {E(ix['where'])}</em>" if ix["where"] else ""
                kind = "unique index" if ix["unique"] else "index"
                A(f"<li><code>{E(ix['name'])}</code> — {kind} on "
                  f"<code>({E(ix['cols'])})</code>{extra}</li>")
            A("</ul>")
        A("</div>")

    A("<footer>Generated from <code>sql/01_schema.sql</code> by "
      "<code>make_erd_page.py</code>. Regenerate rather than editing: a "
      "hand-maintained diagram disagrees with the database the first time a "
      "column moves. · ImmunoLabs · Sarah Foster</footer>")
    A("</div>")

    OUT.write_text("\n".join(P), encoding="utf-8")
    print(f"wrote {OUT.relative_to(HERE)}")
    print(f"  {len(tables)} tables, {ncols} columns, {len(rels)} relationships "
          f"({len(optional)} optional, {len(bridges)} bridges), "
          f"{nconstraints} constraints, {nidx} indexes")


if __name__ == "__main__":
    main()
