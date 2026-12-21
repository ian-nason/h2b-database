#!/usr/bin/env python3
"""Independent full-cell comparison of the SCOPED database against the source
workbooks, read with a second engine (openpyxl instead of DuckDB's read_xlsx),
plus an excluded-value leak scan of every distributed file.

Comparison: every retained cell of ``applications`` (20,741 rows x 21 source
fields) and ``appendix_a_worksites`` (143,710 rows x 9 source fields) -
1,728,951 retained source cells - is re-read from the xlsx with openpyxl and
compared to the typed database values, keyed by ``source_row`` (the workbook
sheet row number). NULLs are compared as NULLs; dates as dates (openpyxl's
typed datetimes vs the database DATE columns, so the Excel-serial cast is
verified by a parser that never saw the serial); BIGINT exactly; DOUBLE
exactly (both engines parse the same stored decimal text). Row provenance
(edition / program / source_file) is verified for every row.

Leak scan: distinctive values are sampled from EXCLUDED workbook columns
(names, contacts, addresses, free text, Appendix A city/county/MSA/notes) and
every distributed file (database bytes, DICTIONARY.md, README/card text,
release manifest) is scanned for them. Values are never printed - the report
records only the source column, a SHA-256 prefix, and found/not-found.
A clean scan is supplementary evidence: the primary guarantee is the build
path (projection views; excluded columns are never materialized) plus the
catalog allowlist (tools/allowlist_audit.py).

Usage:
    python tools/full_row_compare.py --db data/h2b.duckdb \
        --disclosure .../H-2B_Disclosure_Data_FY2026_Q4.xlsx \
        --appendix-a .../H-2B_Appendix_A_FY2026_Q4.xlsx \
        --scan-file DICTIONARY.md --scan-file release-manifest.json \
        --out evidence/full-row-comparison.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_database as b  # noqa: E402

KINDS_APPLICATIONS = {}
KINDS_APPLICATIONS.update({c: "date" for c in b.APPLICATIONS_DATE_COLS})
KINDS_APPLICATIONS.update({c: "bigint" for c in b.APPLICATIONS_BIGINT_COLS})
KINDS_APPLICATIONS.update({c: "double" for c in b.APPLICATIONS_DOUBLE_COLS})
KINDS_APPENDIX_A = {}
KINDS_APPENDIX_A.update({c: "date" for c in b.APPENDIX_A_DATE_COLS})
KINDS_APPENDIX_A.update({c: "bigint" for c in b.APPENDIX_A_BIGINT_COLS})
KINDS_APPENDIX_A.update({c: "double" for c in b.APPENDIX_A_DOUBLE_COLS})


class CompareError(RuntimeError):
    pass


def canon_xlsx(v, kind: str):
    """openpyxl cell value -> canonical comparable value for ``kind``."""
    if v is None:
        return None
    if kind == "date":
        if isinstance(v, dt.datetime):
            return v.date()
        if isinstance(v, dt.date):
            return v
        return ("UNEXPECTED", type(v).__name__)
    if kind == "bigint":
        if isinstance(v, bool):
            return ("UNEXPECTED", "bool")
        if isinstance(v, int):
            return v
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return ("UNEXPECTED", type(v).__name__)
    if kind == "double":
        if isinstance(v, bool):
            return ("UNEXPECTED", "bool")
        if isinstance(v, (int, float)):
            return float(v)
        return ("UNEXPECTED", type(v).__name__)
    # varchar: the workbook stores these as text; a numeric-typed cell in a
    # text column is rendered the way DuckDB's all_varchar renders it.
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return ("UNEXPECTED", "date-in-text")
    return str(v)


def canon_db(v, kind: str):
    if v is None:
        return None
    if kind == "date":
        return v if isinstance(v, dt.date) else ("UNEXPECTED", type(v).__name__)
    if kind == "bigint":
        return int(v)
    if kind == "double":
        return float(v)
    return str(v)


def read_db_rows(con, table: str, retained: list[str], expected_file: str):
    cols = ", ".join(f'"{c.lower()}"' for c in retained)
    cur = con.execute(
        f"SELECT source_row, edition, program, source_file, {cols} "
        f"FROM {table} ORDER BY source_row")
    rows = {}
    while True:
        batch = cur.fetchmany(10000)
        if not batch:
            break
        for r in batch:
            source_row, edition, program, source_file = r[0], r[1], r[2], r[3]
            if edition != b.EDITION or program != b.PROGRAM or source_file != expected_file:
                raise CompareError(f"{table} source_row {source_row}: bad provenance "
                                   f"({edition!r}, {program!r}, {source_file!r})")
            rows[source_row] = r[4:]
    return rows


def compare_table(con, table: str, xlsx: Path, retained: list[str], kinds: dict) -> dict:
    import openpyxl

    db_rows = read_db_rows(con, table, retained, xlsx.name)
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    pos = {c: header.index(c) for c in retained}

    compared_rows = compared_cells = cell_mismatches = 0
    mismatch_examples = []
    unexpected = []
    for sheet_row, r in enumerate(rows, start=2):
        if all(v is None for v in r):
            continue  # the sheet's declared dimension pads past the data
        if len(r) < len(header):
            r = tuple(r) + (None,) * (len(header) - len(r))
        dbr = db_rows.pop(sheet_row, None)
        if dbr is None:
            raise CompareError(f"{table}: sheet row {sheet_row} missing from database")
        compared_rows += 1
        for i, c in enumerate(retained):
            kind = kinds.get(c, "varchar")
            xv = canon_xlsx(r[pos[c]], kind)
            dv = canon_db(dbr[i], kind)
            compared_cells += 1
            if isinstance(xv, tuple):
                unexpected.append({"row": sheet_row, "col": c, "why": xv[1]})
            if xv != dv:
                cell_mismatches += 1
                if len(mismatch_examples) < 5:
                    mismatch_examples.append({"row": sheet_row, "col": c,
                                              "xlsx": repr(xv), "db": repr(dv)})
    wb.close()
    if db_rows:
        raise CompareError(f"{table}: {len(db_rows)} database rows not present in the workbook")
    return {"table": table, "rows_compared": compared_rows,
            "retained_cells_compared": compared_cells,
            "cell_mismatches": cell_mismatches,
            "mismatch_examples": mismatch_examples,
            "unexpected_typed_cells": unexpected,
            "provenance_verified_rows": compared_rows}


# ---------------------------------------------------------------------------
# excluded-value leak scan

NAMEISH = re.compile(
    r"NAME|EMAIL|ADDRESS|PHONE|CITY|COUNTY|POSTAL|ZIP|ATTORNEY|AGENT|RECRUIT|"
    r"JOB_TITLE|CONTACT|FEIN|MSA|ADDITIONAL|INFO|OTHER|REMARKS|DBA", re.I)


def sample_excluded_values(xlsx: Path, retained: list[str], per_col: int = 1,
                           max_rows: int = 4000) -> list[dict]:
    """Distinctive values from EXCLUDED columns (never printed; hashed for the
    report). Only long, letter-bearing strings are used, so a hit in a scan is
    meaningful and a retained value cannot coincide with one by accident."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    excluded_idx = [(i, c) for i, c in enumerate(header)
                    if c not in retained and NAMEISH.search(c)]
    got: dict[str, list[str]] = {c: [] for _, c in excluded_idx}
    scanned = 0
    for r in rows:
        scanned += 1
        if scanned > max_rows or all(len(v) >= per_col for v in got.values()):
            break
        for i, c in excluded_idx:
            if len(got[c]) >= per_col:
                continue
            v = r[i] if i < len(r) else None
            if (isinstance(v, str) and len(v) >= 12 and any(ch.isalpha() for ch in v)
                    and v.upper() not in ("NOT APPLICABLE", "UNITED STATES OF AMERICA")):
                got[c].append(v)
    wb.close()
    out = []
    for c, vals in got.items():
        for v in vals:
            out.append({"workbook": xlsx.name, "column": c,
                        "sha256_prefix": hashlib.sha256(v.encode()).hexdigest()[:16],
                        "_value": v})
    return out


def scan_files_for_values(files: list[Path], samples: list[dict]) -> list[dict]:
    results = []
    blobs = []
    for f in files:
        data = f.read_bytes() if f.exists() else None
        blobs.append((f, data))
    for s in samples:
        needle = s["_value"].encode("utf-8")
        hits = [str(f) for f, data in blobs if data is not None and needle in data]
        results.append({"workbook": s["workbook"], "column": s["column"],
                        "sha256_prefix": s["sha256_prefix"], "value_bytes": len(needle),
                        "found_in": hits})
    return results


def main() -> int:
    import duckdb

    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--disclosure", required=True, type=Path)
    ap.add_argument("--appendix-a", required=True, type=Path)
    ap.add_argument("--scan-file", action="append", type=Path, default=[],
                    help="additional distributed files to scan for excluded values")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()

    con = duckdb.connect(str(a.db), read_only=True)
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    report = {
        "applications": compare_table(con, "applications", a.disclosure,
                                      b.RETAINED_APPLICATIONS, KINDS_APPLICATIONS),
        "appendix_a_worksites": compare_table(con, "appendix_a_worksites", a.appendix_a,
                                              b.RETAINED_APPENDIX_A, KINDS_APPENDIX_A),
    }
    con.close()

    samples = (sample_excluded_values(a.disclosure, b.RETAINED_APPLICATIONS)
               + sample_excluded_values(a.appendix_a, b.RETAINED_APPENDIX_A))
    scan = scan_files_for_values([a.db] + a.scan_file, samples)
    leaks = [s for s in scan if s["found_in"]]
    report["excluded_value_scan"] = {
        "samples": len(scan),
        "files_scanned": [str(a.db)] + [str(f) for f in a.scan_file],
        "leaks_found": len(leaks),
        "results": scan,
        "note": ("Supplementary check: values sampled from excluded workbook columns, "
                 "never printed (SHA-256 prefixes only). The primary no-leak guarantee "
                 "is the projection-view build path plus the catalog allowlist."),
    }

    total_cells = (report["applications"]["retained_cells_compared"]
                   + report["appendix_a_worksites"]["retained_cells_compared"])
    ok = (report["applications"]["cell_mismatches"] == 0
          and report["appendix_a_worksites"]["cell_mismatches"] == 0
          and report["applications"]["rows_compared"] == 20741
          and report["appendix_a_worksites"]["rows_compared"] == 143710
          and total_cells == 20741 * 21 + 143710 * 9  # 1,728,951
          and not report["applications"]["unexpected_typed_cells"]
          and not report["appendix_a_worksites"]["unexpected_typed_cells"]
          and len(leaks) == 0)
    report["total_retained_cells_compared"] = total_cells
    report["status"] = "ok" if ok else "MISMATCH"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps(report, indent=2, default=str)[:6000])
    print("COMPARISON", report["status"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
