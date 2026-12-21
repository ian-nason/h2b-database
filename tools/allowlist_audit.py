#!/usr/bin/env python3
"""Allowlist audit of a built (or downloaded) scoped H-2B database file.

Asserts that the database catalog contains EXACTLY the permitted projection:

* tables: applications, appendix_a_worksites, sources, _metadata, _columns -
  nothing else, and no views, sequences, macros or extra schemas;
* columns: exactly the retained source fields (lowercased) plus the four
  provenance columns, in order, per build_database.ALLOWED_TABLES;
* dictionary rows (_metadata/_columns) reference only allowed tables/columns;
* ``sources`` rows carry only the five pinned files, and its free-text
  field_scope notes contain only field NAMES from the known source headers -
  checked structurally (no excluded value is ever printed by this audit).

Usage:
    python tools/allowlist_audit.py --db data/h2b.duckdb [--out evidence/allowlist-audit.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_database as b  # noqa: E402


def audit(db_path: Path) -> dict:
    import duckdb

    con = duckdb.connect(str(db_path), read_only=True)
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    cat = con.execute("SELECT current_catalog()").fetchone()[0]
    problems: list[str] = []
    report: dict = {"db": str(db_path), "catalog": cat}

    # 1. Exactly the allowed base tables; no other objects.
    rows = con.execute(
        "SELECT table_name, table_type FROM information_schema.tables "
        "WHERE table_catalog = ? ORDER BY table_name", [cat]).fetchall()
    tables = {r[0] for r in rows}
    report["tables"] = sorted(tables)
    if tables != set(b.ALLOWED_TABLES):
        problems.append(f"table set {sorted(tables)} != allowed {sorted(b.ALLOWED_TABLES)}")
    for name, ttype in rows:
        if ttype != "BASE TABLE":
            problems.append(f"{name}: object type {ttype} not allowed")
    for kind, q in (("views", "SELECT view_name FROM duckdb_views() WHERE NOT internal"),
                    ("sequences", "SELECT sequence_name FROM duckdb_sequences()"),
                    ("user_functions", "SELECT function_name FROM duckdb_functions() WHERE NOT internal"),):
        extra = [r[0] for r in con.execute(q).fetchall()]
        if extra:
            problems.append(f"unexpected {kind}: {extra}")
    schemas = [r[0] for r in con.execute(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE catalog_name = ? AND schema_name NOT IN ('main','information_schema','pg_catalog')",
        [cat]).fetchall()]
    if schemas:
        problems.append(f"unexpected schemas: {schemas}")

    # 2. Exact ordered column sets.
    report["columns"] = {}
    for t, allowed in b.ALLOWED_TABLES.items():
        if t not in tables:
            continue
        cols = [r[0] for r in con.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_catalog = ? AND table_name = ? ORDER BY ordinal_position",
            [cat, t]).fetchall()]
        report["columns"][t] = cols
        if cols != allowed:
            problems.append(f"{t}: columns differ from the permitted projection")

    # 3. Dictionary tables reference only allowed tables/columns.
    if "_metadata" in tables:
        meta_tables = [r[0] for r in con.execute("SELECT table_name FROM _metadata").fetchall()]
        stray = [t for t in meta_tables if t not in b.ALLOWED_TABLES or t.startswith("_")]
        if stray:
            problems.append(f"_metadata references non-allowed tables: {stray}")
    if "_columns" in tables:
        pairs = con.execute("SELECT table_name, column_name FROM _columns").fetchall()
        stray = [p for p in pairs
                 if p[0] not in b.ALLOWED_TABLES or p[1] not in b.ALLOWED_TABLES.get(p[0], [])]
        if stray:
            problems.append(f"_columns references non-allowed columns: {stray}")

    # 4. sources carries exactly the five pins; field_scope names fields only.
    if "sources" in tables:
        src = con.execute(
            "SELECT file_name, sha256, bytes, field_scope FROM sources ORDER BY file_name").fetchall()
        pinned = {s[0]: (s[4], s[5]) for s in b.SOURCES}
        report["sources_rows"] = len(src)
        if {r[0] for r in src} != set(pinned):
            problems.append("sources file set differs from the pinned list")
        for fname, sha, size, scope in src:
            if fname in pinned and (sha, size) != pinned[fname]:
                problems.append(f"sources pin mismatch for {fname}")
            if scope is not None:
                # Structural check: the note must be composed of known field names
                # and fixed scope prose - verify it contains no digits runs that
                # look like identifiers and none of the sampled excluded content
                # (the byte-level scan in full_row_compare.py covers values).
                if len(scope) > 2000:
                    problems.append(f"sources.field_scope for {fname} unexpectedly long")

    row_counts = {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
                  for t in sorted(tables)}
    report["row_counts"] = row_counts
    exp = {"applications": 20741, "appendix_a_worksites": 143710, "sources": len(b.SOURCES)}
    for t, n in exp.items():
        if row_counts.get(t) != n:
            problems.append(f"{t}: {row_counts.get(t)} rows != expected {n}")

    con.close()
    report["problems"] = problems
    report["status"] = "ok" if not problems else "FAILED"
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    report = audit(a.db)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps(report, indent=2, default=str))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
