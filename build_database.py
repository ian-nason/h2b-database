#!/usr/bin/env python3
"""Build the SCOPED DOL OFLC H-2B disclosure database (FY2026 Q4 edition).

This build implements the recovered release scope of the original private
"RC2" H-2B database: a fixed projection of the official FY2026 Q4 disclosure
workbook and Appendix A workbook, nothing else.

Scope (the permitted projection, exactly):

* ``applications`` - 20,741 rows, the 21 retained source fields
  (RETAINED_APPLICATIONS below) plus row provenance
  (edition, program, source_file, source_row).
* ``appendix_a_worksites`` - 143,710 rows, the 9 retained source fields
  (RETAINED_APPENDIX_A below) plus the same row provenance.
* ``sources`` - pins (URL, SHA-256, bytes) of the two parsed workbooks and
  three companion control documents. Field-scope notes NAME excluded fields;
  no excluded value is ever copied.

Exclusions (named, never loaded): employer/person names, FEINs, contacts,
detailed addresses/postal fields, recruiter fields, employer-entered job
titles and open text on the application file; Appendix A additionally
excludes ADDITIONAL_EMPLOYMENT_INFORMATION, MSA_NAME_OES_AREA_TITLE,
WORKSITE_CITY and WORKSITE_COUNTY. Appendices C and D are out of scope
entirely.

Build provenance - excluded values never enter the output file:

* The database is built fresh from the pinned source workbooks; it is NOT
  derived from any previously published (broader) database file.
* Each workbook is exposed to DuckDB only through a projection VIEW that
  selects the retained columns; the typed tables are CREATE TABLE ... AS
  SELECT from those views. No table - temporary or persistent - ever
  materializes an excluded column, so no excluded value can reach the
  output file (including its free pages).
* ``source_row`` is the workbook sheet row number (header = row 1, first
  data row = 2); the independent verifier (tools/full_row_compare.py)
  re-reads both workbooks with openpyxl and compares every retained cell
  keyed by source_row, which also proves the ingestion order.

Grain and semantics (unchanged from the disclosure files):

* Application-grain and appendix-grain stay in separate tables; nothing is
  joined, aggregated, or deduplicated; equal projected rows are kept.
* TOTAL_WORKERS_REQUESTED / TOTAL_WORKERS_CERTIFIED are positions declared
  on the application (flow, not people; NULL where no determination issued
  a count - 5,055 cases). Appendix A TOTAL_WORKERS are per-worksite
  appearances of those positions; a raw left join has 150,554 rows and its
  sums are NOT position totals (GATE B records this trap).
* SOC codes are literal: the dotted '45-4011.00' subtotal (15,345 certified
  positions) is DISTINCT from the bare '45-4011' application (35 positions);
  both raw codes are kept verbatim and never merged (GATE C).
* xlsx date trap: with ``all_varchar`` DuckDB's read_xlsx returns Excel
  date serials ('46268'). Every date column is gated by a digits-only regex
  and cast explicitly via the 1899-12-30 epoch; sample cells are verified
  against the raw worksheet XML (GATE D) and every typed date is re-checked
  by the independent openpyxl comparison, including NULLs.

Usage:
    python build_database.py --data-dir data/source --out data/h2b.duckdb \
        --validation-out evidence/validation.json
    python build_database.py --download --data-dir data/source
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

SOURCE_PAGE = "https://www.dol.gov/agencies/eta/foreign-labor/performance"
EDITION_LONG = "H-2B disclosure data, FY2026 Q4 (full fiscal year 2026; files posted 2026-11-12)"
EDITION = "FY2026Q4"   # row-provenance value (matches the recovered RC2 convention)
PROGRAM = "H-2B"
RETRIEVED = "2026-12-20"

MEDIA = "https://www.dol.gov/media/"
PDFS = "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/FY26Q4/"

MAIN_XLSX = "H-2B_Disclosure_Data_FY2026_Q4.xlsx"
APPENDIX_A_XLSX = "H-2B_Appendix_A_FY2026_Q4.xlsx"

# (file, role, table, url, sha256, bytes, last_modified)
SOURCES = [
    (MAIN_XLSX, "export", "applications",
     MEDIA + MAIN_XLSX,
     "205ea191adb17e042869ecdb526b88975ff0bdf29cc701ffb5707e89559641ea", 76982574,
     "Thu, 12 Nov 2026 14:46:25 GMT"),
    (APPENDIX_A_XLSX, "export", "appendix_a_worksites",
     PDFS + APPENDIX_A_XLSX,
     "2c4f5e20ce75ee384e6c4a5203c846d682e70871e4400340a50c8bc47946714e", 7547779,
     "Thu, 12 Nov 2026 14:29:10 GMT"),
    ("H-2B_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Record_Layout_FY2026_Q4.pdf",
     "55ae8e966efe18cbed5aaa798f4c77c5bdd15cd9e2beb55f738323fb1c4c5176", 254630,
     "Thu, 12 Nov 2026 14:27:02 GMT"),
    ("H-2B_Appendix_A_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Appendix_A_Record_Layout_FY2026_Q4.pdf",
     "80e01a57602ab7020fc3e853ff17903c1e73bdc0f903524e3b6e7c690cfde3a9", 177084,
     "Thu, 12 Nov 2026 14:27:12 GMT"),
    ("H-2B_Selected_Statistics_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Selected_Statistics_FY2026_Q4.pdf",
     "cd527df129e20acdcb57da5b62615f3ee70b613cc20f515b657238caa0a4e229", 372698,
     "Thu, 12 Nov 2026 14:07:17 GMT"),
]

# ---------------------------------------------------------------------------
# The recovered release scope (the permitted projection, exactly).

RETAINED_APPLICATIONS = [
    "CASE_NUMBER", "CASE_STATUS", "RECEIVED_DATE", "DECISION_DATE",
    "CAP_SUBJECT_WORKERS", "CAP_EXEMPT_WORKERS", "SOC_CODE", "SOC_TITLE",
    "TOTAL_WORKERS_REQUESTED", "TOTAL_WORKERS_CERTIFIED",
    "REQUESTED_BEGIN_DATE", "REQUESTED_END_DATE",
    "EMPLOYMENT_BEGIN_DATE", "EMPLOYMENT_END_DATE",
    "NATURE_OF_TEMPORARY_NEED", "EMPLOYER_STATE", "NAICS_CODE",
    "WORKSITE_STATE", "BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO", "PER",
]
RETAINED_APPENDIX_A = [
    "CASE_NUMBER", "WORKSITE_STATE", "CREW_ID", "TOTAL_WORKERS",
    "BEGIN_DATE", "END_DATE", "BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO", "PER",
]
PROVENANCE_COLS = ["edition", "program", "source_file", "source_row"]

# Named exclusions (names only - values are never read into any table).
EXCLUDED_APPENDIX_A = [
    "WORKSITE_CITY", "WORKSITE_COUNTY", "MSA_NAME_OES_AREA_TITLE",
    "ADDITIONAL_EMPLOYMENT_INFORMATION",
]
EXCLUDED_APPLICATION_CATEGORIES = (
    "employer/person names, FEINs, contacts, detailed addresses/postal fields, "
    "recruiter fields, employer-entered job titles, open text"
)

# Typed columns within the retained projection.
APPLICATIONS_DATE_COLS = [
    "RECEIVED_DATE", "DECISION_DATE", "REQUESTED_BEGIN_DATE", "REQUESTED_END_DATE",
    "EMPLOYMENT_BEGIN_DATE", "EMPLOYMENT_END_DATE",
]
APPLICATIONS_BIGINT_COLS = [
    "CAP_SUBJECT_WORKERS", "CAP_EXEMPT_WORKERS",
    "TOTAL_WORKERS_REQUESTED", "TOTAL_WORKERS_CERTIFIED",
]
APPLICATIONS_DOUBLE_COLS = ["BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO"]
APPENDIX_A_DATE_COLS = ["BEGIN_DATE", "END_DATE"]
APPENDIX_A_BIGINT_COLS = ["TOTAL_WORKERS"]
APPENDIX_A_DOUBLE_COLS = ["BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO"]

EPOCH = "DATE '1899-12-30'"  # Excel 1900 date system as stored in xlsx

# ---------------------------------------------------------------------------
# Control totals (recovered from the RC2 receipts + DOL's published FY2026
# Selected Statistics; every number is re-measured by GATE B).

BASELINE = {
    "applications": 20741,
    "appendix_a_worksites": 143710,
    "status_counts": {
        "Determination Issued - Certification": 14035,
        "Withdrawn": 3749,
        "Determination Issued - Certification (Returned)": 1343,
        "Determination Issued - Denied": 1232,
        "Determination Issued - Partial Certification": 287,
        "Determination Issued - Rejected": 74,
        "Determination Issued - Partial Certification (Returned)": 21,
    },
    "positions_requested": 355550,   # equals the published Selected Statistics
    "positions_certified": 266330,   # equals the published Selected Statistics
    "missing_certified": 5055,       # cases with no certified-position count
    "decision_quarters": {"Q1": 1807, "Q2": 8541, "Q3": 6745, "Q4": 3648},
    "forestry_dotted_code": "45-4011.00",
    "forestry_dotted_certified": 15345,  # the published occupation summary value
    "forestry_bare_code": "45-4011",
    "forestry_bare_applications": 1,
    "forestry_bare_certified": 35,       # retained, NOT merged into the summary
    "appendix_orphan_case_numbers": 0,
    "cases_without_appendix_rows": 6844,
    "raw_left_join_rows": 150554,        # a trap, never a position total
}


class BuildError(RuntimeError):
    pass


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def validate_sources(data_dir: Path) -> dict:
    """GATE A: every pinned file present with the pinned sha256 + bytes, and each
    workbook holds exactly one worksheet (no residual pages)."""
    report, failures = {}, []
    for name, role, table, url, sha, size, _lm in SOURCES:
        p = data_dir / name
        if not p.exists():
            failures.append(f"missing source file: {name}")
            report[name] = {"present": False}
            continue
        actual_sha, actual_size = sha256_file(p)
        ok = actual_sha == sha and actual_size == size
        report[name] = {"present": True, "expected_sha256": sha, "actual_sha256": actual_sha,
                        "expected_bytes": size, "actual_bytes": actual_size, "match": ok}
        if not ok:
            failures.append(f"hash/size mismatch for {name}")
        if ok and name.endswith(".xlsx"):
            with zipfile.ZipFile(p) as z:
                sheets = re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode())
            report[name]["sheets"] = sheets
            if len(sheets) != 1:
                failures.append(f"{name}: expected exactly 1 worksheet, found {sheets!r}")
    if failures:
        raise BuildError("GATE A failed - sources do not match the pinned FY2026 Q4 "
                         "edition:\n  " + "\n  ".join(failures))
    return report


def raw_cell(xlsx: Path, ref: str) -> str:
    """Return the raw <v> value of one cell from the single worksheet's XML.

    Reads the sheet XML incrementally (the sampled cells sit in the first rows)
    so the large disclosure sheet is never fully decoded into memory.
    """
    pat = re.compile(rf'<c r="{ref}"[^>]*>(?:<[^v][^>]*>.*?)?<v>([^<]*)</v>'.encode())
    buf = b""
    with zipfile.ZipFile(xlsx) as z:
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _ in range(64):  # up to 64 MiB scanned
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                buf += chunk
                m = pat.search(buf)
                if m:
                    return m.group(1).decode()
                buf = buf[-4096:]
    raise BuildError(f"cell {ref} not found in {xlsx.name}")


def col_letter(idx0: int) -> str:
    """0-based column index -> xlsx column letter."""
    out = ""
    n = idx0 + 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def make_projection_views(con, data_dir: Path, report: dict) -> None:
    """Expose each workbook ONLY through a retained-column projection view.

    The full-width read_xlsx relation exists solely as a query-time source for
    these views; no table (temporary or persistent) ever materializes an
    excluded column, so excluded values cannot enter the output file.
    """
    specs = [
        ("m_raw", data_dir / MAIN_XLSX, RETAINED_APPLICATIONS, 125, None),
        ("a_raw", data_dir / APPENDIX_A_XLSX, RETAINED_APPENDIX_A, 13, EXCLUDED_APPENDIX_A),
    ]
    headers = {}
    for view, path, retained, expect_ncols, expect_excluded in specs:
        cols = [r[0] for r in con.execute(
            f"DESCRIBE SELECT * FROM read_xlsx('{path}', all_varchar=true)").fetchall()]
        if len(cols) != expect_ncols:
            raise BuildError(f"{path.name}: expected {expect_ncols} source columns, found {len(cols)}")
        missing = [c for c in retained if c not in cols]
        if missing:
            raise BuildError(f"{path.name}: retained columns missing from source: {missing}")
        if expect_excluded:
            absent = [c for c in expect_excluded if c not in cols]
            if absent:
                raise BuildError(f"{path.name}: expected excluded columns not in source: {absent}")
        sel = ", ".join(f'"{c}"' for c in retained)
        con.execute(f"CREATE VIEW {view} AS SELECT {sel} FROM "
                    f"read_xlsx('{path}', all_varchar=true)")
        headers[path.name] = {"source_columns": len(cols),
                              "retained": len(retained),
                              "retained_positions": {c: cols.index(c) for c in retained}}
    report["projection"] = headers
    report["projection"]["note"] = (
        "Workbooks are read only through retained-column projection views; "
        "no excluded column is ever materialized in any table.")


def build_tables(con) -> None:
    """Typed CTAS from the projection views, with row provenance."""
    def cast_expr(col: str, kind: str) -> str:
        q = f'"{col}"'
        if kind == "date":
            return f'CAST({EPOCH} + INTERVAL (CAST({q} AS INTEGER)) DAY AS DATE) AS "{col.lower()}"'
        if kind == "bigint":
            return f'CAST({q} AS BIGINT) AS "{col.lower()}"'
        if kind == "double":
            return f'CAST({q} AS DOUBLE) AS "{col.lower()}"'
        return f'{q} AS "{col.lower()}"'

    plans = [
        ("m_raw", "applications", MAIN_XLSX, RETAINED_APPLICATIONS,
         APPLICATIONS_DATE_COLS, APPLICATIONS_BIGINT_COLS, APPLICATIONS_DOUBLE_COLS),
        ("a_raw", "appendix_a_worksites", APPENDIX_A_XLSX, RETAINED_APPENDIX_A,
         APPENDIX_A_DATE_COLS, APPENDIX_A_BIGINT_COLS, APPENDIX_A_DOUBLE_COLS),
    ]
    for view, tname, fname, retained, dates, bigints, doubles in plans:
        kinds = {c: "date" for c in dates}
        kinds.update({c: "bigint" for c in bigints})
        kinds.update({c: "double" for c in doubles})
        select = ", ".join(cast_expr(c, kinds.get(c, "varchar")) for c in retained)
        # source_row = workbook sheet row (header = 1, first data row = 2);
        # ingest runs single-threaded so row_number() follows file order, and the
        # independent openpyxl comparison re-proves every row by this key.
        con.execute(
            f"CREATE TABLE db.{tname} AS SELECT {select}, "
            f"'{EDITION}' AS edition, '{PROGRAM}' AS program, "
            f"'{fname}' AS source_file, "
            f"row_number() OVER () + 1 AS source_row "
            f"FROM {view}")

    con.execute("""
        CREATE TABLE db.sources (
            file_name VARCHAR PRIMARY KEY,
            role VARCHAR NOT NULL,
            db_table VARCHAR,
            url VARCHAR NOT NULL,
            sha256 VARCHAR NOT NULL,
            bytes BIGINT NOT NULL,
            last_modified VARCHAR,
            retrieved DATE NOT NULL,
            edition VARCHAR NOT NULL,
            field_scope VARCHAR
        )""")
    scope_notes = {
        MAIN_XLSX: (f"{len(RETAINED_APPLICATIONS)} of 125 source fields retained "
                    f"({', '.join(RETAINED_APPLICATIONS)}); excluded categories (names only, "
                    f"values never loaded): {EXCLUDED_APPLICATION_CATEGORIES}."),
        APPENDIX_A_XLSX: (f"{len(RETAINED_APPENDIX_A)} of 13 source fields retained "
                          f"({', '.join(RETAINED_APPENDIX_A)}); excluded (names only, values "
                          f"never loaded): {', '.join(EXCLUDED_APPENDIX_A)}."),
    }
    for name, role, table, url, sha, size, lm in SOURCES:
        con.execute("INSERT INTO db.sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                    [name, role, table, url, sha, size, lm, RETRIEVED, EDITION_LONG,
                     scope_notes.get(name)])


def gate_dates(con, data_dir: Path, report: dict) -> None:
    """GATE D: date columns are digits-only serials, numeric columns match a
    decimal regex, and sample cells agree between the raw worksheet XML and the
    typed database values (fetched by source_row, not scan luck)."""
    for view, cols in (("m_raw", APPLICATIONS_DATE_COLS + APPLICATIONS_BIGINT_COLS),
                       ("a_raw", APPENDIX_A_DATE_COLS + APPENDIX_A_BIGINT_COLS)):
        for c in cols:
            n = con.execute(
                f"SELECT count(*) FROM {view} WHERE \"{c}\" IS NOT NULL "
                f"AND NOT regexp_matches(\"{c}\", '^[0-9]+$')").fetchone()[0]
            if n:
                raise BuildError(f"GATE D: non-integer values in {view}.{c}: {n}")
    for view, cols in (("m_raw", APPLICATIONS_DOUBLE_COLS), ("a_raw", APPENDIX_A_DOUBLE_COLS)):
        for c in cols:
            n = con.execute(
                f"SELECT count(*) FROM {view} WHERE \"{c}\" IS NOT NULL "
                f"AND NOT regexp_matches(\"{c}\", '^[0-9]+(\\.[0-9]+)?$')").fetchone()[0]
            if n:
                raise BuildError(f"GATE D: non-numeric values in {view}.{c}: {n}")

    # Sample verification against the raw workbook XML, located by header
    # position (not hardcoded letters), compared at source_row = 2.
    import datetime as dt
    epoch = dt.date(1899, 12, 30)
    checks = {}
    samples = [
        (MAIN_XLSX, "applications", "RECEIVED_DATE"),
        (MAIN_XLSX, "applications", "DECISION_DATE"),
        (APPENDIX_A_XLSX, "appendix_a_worksites", "BEGIN_DATE"),
        (APPENDIX_A_XLSX, "appendix_a_worksites", "END_DATE"),
    ]
    for fname, table, col in samples:
        pos = report["projection"][fname]["retained_positions"][col]
        ref = f"{col_letter(pos)}2"
        raw = raw_cell(data_dir / fname, ref)
        serial = int(float(raw))
        expected = epoch + dt.timedelta(days=serial)
        got = con.execute(
            f"SELECT \"{col.lower()}\" FROM db.{table} WHERE source_row = 2").fetchone()[0]
        checks[f"{fname}!{ref}"] = {"column": col, "raw_serial": raw,
                                    "converted": str(expected), "db_source_row_2": str(got),
                                    "match": str(expected) == str(got)}
        if str(expected) != str(got):
            raise BuildError(f"GATE D: sample date mismatch at {fname}!{ref}")
    report["date_gate"] = checks


def reconcile(con, report: dict) -> None:
    """GATE B/C: control totals from the recovered handoff + published summary,
    and the forestry sentinel. All queries run on the OUTPUT tables."""
    checks: dict = {}

    counts = {
        "applications": con.execute("SELECT count(*) FROM db.applications").fetchone()[0],
        "appendix_a_worksites": con.execute(
            "SELECT count(*) FROM db.appendix_a_worksites").fetchone()[0],
    }
    checks["row_counts"] = counts
    for k, v in counts.items():
        if v != BASELINE[k]:
            raise BuildError(f"GATE B: {k} rows {v} != pinned {BASELINE[k]}")

    distinct_cases = con.execute(
        "SELECT count(DISTINCT case_number) FROM db.applications").fetchone()[0]
    checks["distinct_case_numbers"] = distinct_cases
    if distinct_cases != BASELINE["applications"]:
        raise BuildError(f"GATE B: distinct case numbers {distinct_cases}")

    status = dict(con.execute(
        "SELECT case_status, count(*) FROM db.applications GROUP BY 1").fetchall())
    checks["status_counts"] = status
    if status != BASELINE["status_counts"]:
        raise BuildError(f"GATE B: status counts changed: {status}")

    req, cert = con.execute(
        "SELECT sum(total_workers_requested), sum(total_workers_certified) "
        "FROM db.applications").fetchone()
    checks["positions_requested"], checks["positions_certified"] = req, cert
    if req != BASELINE["positions_requested"] or cert != BASELINE["positions_certified"]:
        raise BuildError(f"GATE B: position totals changed: requested={req} certified={cert}")

    missing_cert = con.execute(
        "SELECT count(*) FROM db.applications WHERE total_workers_certified IS NULL").fetchone()[0]
    checks["missing_certified"] = missing_cert
    if missing_cert != BASELINE["missing_certified"]:
        raise BuildError(f"GATE B: missing certified-position values {missing_cert} "
                         f"!= {BASELINE['missing_certified']}")

    # Decision quarters (US federal fiscal year 2026: Q1 = Oct-Dec 2025 ...).
    quarters = dict(con.execute("""
        SELECT 'Q' || CAST((((month(decision_date) + 2) % 12) // 3) + 1 AS VARCHAR), count(*)
        FROM db.applications GROUP BY 1""").fetchall())
    checks["decision_quarters"] = quarters
    if quarters != BASELINE["decision_quarters"]:
        raise BuildError(f"GATE B: decision quarters changed: {quarters}")
    if sum(quarters.values()) != BASELINE["applications"]:
        raise BuildError("GATE B: decision quarters do not cover every application")

    # GATE C: the forestry sentinel. One application carries the bare SOC code
    # '45-4011' with 35 certified positions; the dotted code sums to the
    # published 15,345. Both literal codes are kept verbatim, never merged.
    bare = con.execute(
        "SELECT count(*), sum(total_workers_certified) FROM db.applications "
        "WHERE soc_code = ?", [BASELINE["forestry_bare_code"]]).fetchone()
    dotted = con.execute(
        "SELECT sum(total_workers_certified) FROM db.applications "
        "WHERE soc_code = ?", [BASELINE["forestry_dotted_code"]]).fetchone()[0]
    checks["forestry_sentinel"] = {
        "bare_code": BASELINE["forestry_bare_code"], "bare_applications": bare[0],
        "bare_certified_positions": bare[1],
        "dotted_code": BASELINE["forestry_dotted_code"], "dotted_certified_positions": dotted,
        "published_summary_value": BASELINE["forestry_dotted_certified"],
        "note": "The published Selected Statistics credit 15,345 forestry positions "
                "(dotted SOC only); the 35 bare-code positions are retained verbatim, "
                "not merged into the summary total.",
    }
    if (bare[0] != BASELINE["forestry_bare_applications"]
            or bare[1] != BASELINE["forestry_bare_certified"]
            or dotted != BASELINE["forestry_dotted_certified"]):
        raise BuildError(f"GATE C failed - forestry sentinel: {checks['forestry_sentinel']}")

    # Appendix grain: zero orphan case numbers; 6,844 cases without appendix
    # rows; the raw left join (150,554 rows) repeats case positions and is a
    # trap, never a position total.
    orphans = con.execute(
        "SELECT count(*) FROM db.appendix_a_worksites w "
        "WHERE NOT EXISTS (SELECT 1 FROM db.applications a "
        "WHERE a.case_number = w.case_number)").fetchone()[0]
    no_appendix = con.execute(
        "SELECT count(*) FROM db.applications a "
        "WHERE NOT EXISTS (SELECT 1 FROM db.appendix_a_worksites w "
        "WHERE w.case_number = a.case_number)").fetchone()[0]
    left_join = con.execute(
        "SELECT count(*) FROM db.applications a "
        "LEFT JOIN db.appendix_a_worksites w USING (case_number)").fetchone()[0]
    checks["appendix_grain"] = {
        "appearances": counts["appendix_a_worksites"],
        "orphan_case_numbers": orphans,
        "cases_without_appendix_rows": no_appendix,
        "raw_left_join_rows": left_join,
        "join_trap_note": ("A raw applications LEFT JOIN appendix_a_worksites has 150,554 "
                           "rows and repeats each case's position counts per worksite row; "
                           "never use its sums as position totals."),
    }
    if orphans != BASELINE["appendix_orphan_case_numbers"]:
        raise BuildError(f"GATE B: {orphans} orphan appendix case numbers")
    if no_appendix != BASELINE["cases_without_appendix_rows"]:
        raise BuildError(f"GATE B: cases without appendix rows {no_appendix}")
    if left_join != BASELINE["raw_left_join_rows"]:
        raise BuildError(f"GATE B: raw left join rows {left_join}")

    # Provenance integrity: source_row is the contiguous sheet-row sequence.
    for t in ("applications", "appendix_a_worksites"):
        lo, hi, nsr = con.execute(
            f"SELECT min(source_row), max(source_row), count(DISTINCT source_row) "
            f"FROM db.{t}").fetchone()
        checks.setdefault("provenance", {})[t] = {"source_row_min": lo, "source_row_max": hi,
                                                  "distinct_source_rows": nsr}
        if lo != 2 or nsr != counts[t] or hi != counts[t] + 1:
            raise BuildError(f"GATE B: {t} source_row sequence broken ({lo}..{hi}, {nsr})")
    report["reconciliation"] = checks


# The exact allowed catalog of the output file (GATE E and tools/allowlist_audit.py).
ALLOWED_TABLES = {
    "applications": [c.lower() for c in RETAINED_APPLICATIONS] + PROVENANCE_COLS,
    "appendix_a_worksites": [c.lower() for c in RETAINED_APPENDIX_A] + PROVENANCE_COLS,
    "sources": ["file_name", "role", "db_table", "url", "sha256", "bytes",
                "last_modified", "retrieved", "edition", "field_scope"],
    "_metadata": ["table_name", "description", "row_count", "column_count",
                  "source_url", "license", "built_at"],
    "_columns": ["table_name", "column_name", "data_type", "source_file",
                 "example_value", "join_hint", "null_pct"],
}


def gate_allowlist(con, report: dict) -> None:
    """GATE E: the output catalog contains EXACTLY the allowed tables/columns -
    no views, no extra schemas, nothing outside the permitted projection."""
    rows = con.execute(
        "SELECT table_name, table_type FROM information_schema.tables "
        "WHERE table_catalog = 'db' ORDER BY table_name").fetchall()
    tables = {r[0] for r in rows}
    if tables != set(ALLOWED_TABLES):
        raise BuildError(f"GATE E: table set {sorted(tables)} != allowed {sorted(ALLOWED_TABLES)}")
    bad_types = [r for r in rows if r[1] != "BASE TABLE"]
    if bad_types:
        raise BuildError(f"GATE E: non-base-table objects present: {bad_types}")
    for t, allowed in ALLOWED_TABLES.items():
        cols = [r[0] for r in con.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_catalog = 'db' AND table_name = ? "
            "ORDER BY ordinal_position", [t]).fetchall()]
        if cols != allowed:
            raise BuildError(f"GATE E: {t} columns {cols} != allowed {allowed}")
    report["allowlist"] = {t: len(c) for t, c in ALLOWED_TABLES.items()}


TABLE_DESCRIPTIONS = {
    "applications": ("One row per H-2B application (ETA-9142B) in the FY2026 Q4 disclosure "
                     "file: the 21 retained source fields (case, status, dates, SOC, worker "
                     "counts, states, NAICS, wage range) plus row provenance; positions "
                     "requested/certified are declared on the application and NULL where no "
                     "determination issued a count (withdrawn/denied/rejected)"),
    "appendix_a_worksites": ("Appendix A: one row per additional worksite/crew entry - the 9 "
                             "retained source fields (case, state, crew, per-worksite "
                             "TOTAL_WORKERS = appearances of the application's positions, dates "
                             "of need, wage range) plus row provenance"),
    "sources": ("Provenance: the two parsed FY2026 Q4 workbooks plus three companion controls "
                "(record layouts, Selected Statistics) with URL, SHA-256, bytes, Last-Modified, "
                "retrieval date and the retained/excluded field scope (field names only)"),
}


def finalize_metadata(con) -> dict:
    from datapond_build.metadata import (build_columns_table, ensure_metadata,
                                         export_dictionary, user_tables)
    con.execute("USE db")
    tbls = user_tables(con)
    ensure_metadata(con, descriptions=TABLE_DESCRIPTIONS, tables=tbls,
                    source_url=SOURCE_PAGE,
                    license="Public domain (US government work); employer-submitted disclosure data",
                    replace=True)
    build_columns_table(con, join_hints={"case_number": "applications.case_number"},
                        tables=tbls, quiet=True)
    export_dictionary(con, Path(__file__).resolve().parent / "DICTIONARY.md",
                      title="DOL H-2B Disclosure Database (FY2026 Q4, scoped) Data Dictionary",
                      intro=["The scoped release projection: 21 retained application fields and "
                             "9 retained Appendix A fields (plus row provenance on both), from "
                             "the official DOL OFLC FY2026 Q4 H-2B disclosure workbooks."],
                      tables=tbls, style="registry")
    return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tbls}


def download_all(data_dir: Path) -> None:
    import requests
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, role, table, url, sha, size, _lm in SOURCES:
        print(f"downloading {url}")
        # dol.gov historically 403s browser-like User-Agents; plain requests work.
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        (data_dir / name).write_bytes(r.content)
        actual_sha, actual_size = sha256_file(data_dir / name)
        if actual_sha != sha or actual_size != size:
            raise BuildError(
                f"{name}: downloaded bytes do not match the pinned release "
                f"(expected {sha}/{size}, got {actual_sha}/{actual_size}). The DOL "
                f"endpoint is mutable - STOP and record the mismatch; do not build.")


def main(argv=None) -> int:
    import duckdb

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", type=Path, default=Path("data/source"))
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--out", type=Path, default=Path("data/h2b.duckdb"))
    ap.add_argument("--validation-out", type=Path, default=None)
    ap.add_argument("--build-receipt-out", type=Path, default=None,
                    help="where to write the construction receipt (git commit, command, "
                         "environment, built_at) consumed by tools/publish_scoped.py")
    ap.add_argument("--temp-dir", type=Path, default=None)
    a = ap.parse_args(argv)

    report: dict = {"edition": EDITION_LONG, "source_page": SOURCE_PAGE,
                    "retrieved": RETRIEVED, "scope": {
                        "retained_applications": RETAINED_APPLICATIONS,
                        "retained_appendix_a": RETAINED_APPENDIX_A,
                        "provenance_columns": PROVENANCE_COLS,
                        "excluded_appendix_a": EXCLUDED_APPENDIX_A,
                        "excluded_application_categories": EXCLUDED_APPLICATION_CATEGORIES,
                        "appendices_c_d": "out of scope entirely",
                        "build_path_note": (
                            "Built fresh from the pinned source workbooks through "
                            "retained-column projection views; NOT derived from any "
                            "previously published database file."),
                    }}
    try:
        if a.download:
            download_all(a.data_dir)
        report["sources"] = validate_sources(a.data_dir)

        a.out.parent.mkdir(parents=True, exist_ok=True)
        if a.out.exists():
            a.out.unlink()
        con = duckdb.connect()
        con.execute("SET memory_limit='2GB'")
        con.execute("SET threads=1")  # deterministic scan order for source_row
        if a.temp_dir:
            a.temp_dir.mkdir(parents=True, exist_ok=True)
            con.execute(f"SET temp_directory='{a.temp_dir}'")
        con.execute(f"ATTACH '{a.out}' AS db")

        make_projection_views(con, a.data_dir, report)
        build_tables(con)
        gate_dates(con, a.data_dir, report)
        reconcile(con, report)
        report["table_counts"] = finalize_metadata(con)
        gate_allowlist(con, report)
        con.execute("CHECKPOINT db")
        con.close()
        report["output"] = str(a.out)
        report["status"] = "ok"
        if a.build_receipt_out:
            # Construction receipt (datapond-build >= 0.1.6): the provenance of
            # THIS build, captured at build time; publication never invents it.
            from datapond_build.publish import detect_build_provenance
            a.build_receipt_out.parent.mkdir(parents=True, exist_ok=True)
            a.build_receipt_out.write_text(
                json.dumps(detect_build_provenance(), indent=2) + "\n")
            report["build_receipt"] = str(a.build_receipt_out)
        rc = 0
    except BuildError as e:
        report["status"] = "failed"
        report["error"] = str(e)
        rc = 1
    if a.validation_out:
        a.validation_out.parent.mkdir(parents=True, exist_ok=True)
        a.validation_out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "sources"}, indent=2)[:8000])
    print("BUILD OK ->" if rc == 0 else "BUILD FAILED", a.out if rc == 0 else "",
          file=sys.stdout if rc == 0 else sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
