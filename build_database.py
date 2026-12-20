#!/usr/bin/env python3
"""Build the DOL OFLC H-2B disclosure database (FY2026 Q4 edition, posted
November 12, 2026) from the official disclosure workbook plus the three appendix
workbooks on dol.gov.

This is a FRESH implementation. The prior private "H-2B RC2" database is
unrecoverable; its recorded figures are used here only as reconciliation targets:

* RC2 held 20,741 applications - this edition's disclosure file has exactly
  20,741 rows (AGREES; the counts identify RC2's edition as this same FY2026 Q4
  disclosure, posted 2026-11-12).
* RC2 held 143,710 appendix rows - Appendix A here has exactly 143,710 rows
  (AGREES).
* RC2 retained "the 35 bare forestry positions instead of forcing a published
  summary total": this file contains exactly one application with the bare SOC
  code '45-4011' (vs. the dotted '45-4011.00' on 314 applications) carrying 35
  certified positions. DOL's published FY2026 Selected Statistics credit
  Forest and Conservation Workers with 15,345 certified positions - the dotted
  code only. We keep both codes verbatim and never merge them (GATE C).
* RC2's excluded-field list is NOT recoverable. This build keeps all 125
  published disclosure columns; the divergence is documented, not hidden.

Grain and semantics:

* ``applications``   - one row per H-2B application (ETA-9142B), 20,741 rows.
* ``appendix_a_worksites`` - one row per additional worksite/crew entry
  (Appendix A), 143,710 rows. Application-grain and appendix-grain stay in
  separate tables; nothing is joined, aggregated, or deduplicated. Full-row
  duplicate counts are measured and recorded (0 in this edition) but equal rows
  would be KEPT - "do not delete equal projected rows".
* ``appendix_c_recruiters`` (178,394) and ``appendix_d_employer_clients`` (69)
  complete the published appendix set for the edition.
* Worker-count semantics: TOTAL_WORKERS_REQUESTED / TOTAL_WORKERS_CERTIFIED are
  positions declared on the application (a flow of requested/certified
  positions, not a stock of people; NULL for withdrawn/denied/rejected cases).
  Appendix A TOTAL_WORKERS are per-worksite appearances of those same
  positions; summing them across a case can exceed the case's certified total.
* xlsx date trap: with ``all_varchar`` DuckDB's read_xlsx returns Excel date
  serials ('46268'). Every date column is gated by a digits-only regex and cast
  explicitly via the 1899-12-30 epoch; sample cells are verified against the
  raw worksheet XML (GATE D). JOB_ORDER_SUBMIT_DATE is a fractional serial and
  becomes a TIMESTAMP (seconds resolution).
* Wages/hours are stored as DOUBLE: the workbook itself stores IEEE doubles
  (e.g. 19.190000000000001); DOUBLE preserves the stored value exactly rather
  than forcing the 2-decimal display rounding.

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
EDITION = "H-2B disclosure data, FY2026 Q4 (full fiscal year 2026; files posted 2026-11-12)"
RETRIEVED = "2026-12-20"

MEDIA = "https://www.dol.gov/media/"
PDFS = "https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/FY26Q4/"

# (file, role, table, url, sha256, bytes, last_modified)
SOURCES = [
    ("H-2B_Disclosure_Data_FY2026_Q4.xlsx", "export", "applications",
     MEDIA + "H-2B_Disclosure_Data_FY2026_Q4.xlsx",
     "205ea191adb17e042869ecdb526b88975ff0bdf29cc701ffb5707e89559641ea", 76982574,
     "Thu, 12 Nov 2026 14:46:25 GMT"),
    ("H-2B_Appendix_A_FY2026_Q4.xlsx", "export", "appendix_a_worksites",
     PDFS + "H-2B_Appendix_A_FY2026_Q4.xlsx",
     "2c4f5e20ce75ee384e6c4a5203c846d682e70871e4400340a50c8bc47946714e", 7547779,
     "Thu, 12 Nov 2026 14:29:10 GMT"),
    ("H-2B_Appendix_C_FY2026_Q4.xlsx", "export", "appendix_c_recruiters",
     PDFS + "H-2B_Appendix_C_FY2026_Q4.xlsx",
     "303495aca20859e78fd66be0d8282b9057dfef7c4ad8ae63184ea3845e6be539", 7883293,
     "Thu, 12 Nov 2026 14:28:46 GMT"),
    ("H-2B_Appendix_D_FY2026_Q4.xlsx", "export", "appendix_d_employer_clients",
     PDFS + "H-2B_Appendix_D_FY2026_Q4.xlsx",
     "bdfce5eecf88f1df350875543355ef9368d15418f432994df371e2d17a1d4bb2", 30356,
     "Thu, 12 Nov 2026 14:27:16 GMT"),
    ("H-2B_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Record_Layout_FY2026_Q4.pdf",
     "55ae8e966efe18cbed5aaa798f4c77c5bdd15cd9e2beb55f738323fb1c4c5176", 254630,
     "Thu, 12 Nov 2026 14:27:02 GMT"),
    ("H-2B_Appendix_A_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Appendix_A_Record_Layout_FY2026_Q4.pdf",
     "80e01a57602ab7020fc3e853ff17903c1e73bdc0f903524e3b6e7c690cfde3a9", 177084,
     "Thu, 12 Nov 2026 14:27:12 GMT"),
    ("H-2B_Appendix_C_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Appendix_C_Record_Layout_FY2026_Q4.pdf",
     "f8f66aec89755e46af8e1f45947f8123a67eb4d457b2a7e437454922ed442726", 177111,
     "Thu, 12 Nov 2026 14:27:11 GMT"),
    ("H-2B_Appendix_D_Record_Layout_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Appendix_D_Record_Layout_FY2026_Q4.pdf",
     "ac14d0880131b31dd98e517ffde80c9bc8337116601c142c6aa13f708cbd048a", 187295,
     "Thu, 12 Nov 2026 14:27:08 GMT"),
    ("H-2B_Selected_Statistics_FY2026_Q4.pdf", "control", None,
     PDFS + "H-2B_Selected_Statistics_FY2026_Q4.pdf",
     "cd527df129e20acdcb57da5b62615f3ee70b613cc20f515b657238caa0a4e229", 372698,
     "Thu, 12 Nov 2026 14:07:17 GMT"),
]

# Reconciliation targets recorded from the lost RC2 database (counts only; the
# implementation itself is unrecoverable).
RC2_TARGETS = {"applications": 20741, "appendix_rows": 143710}

# This edition's pinned structural baseline (fresh, measured 2026-12-20).
BASELINE = {
    "applications": 20741,
    "appendix_a_worksites": 143710,
    "appendix_c_recruiters": 178394,
    "appendix_d_employer_clients": 69,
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
    "forestry_dotted_code": "45-4011.00",
    "forestry_dotted_certified": 15345,  # the published occupation summary value
    "forestry_bare_code": "45-4011",
    "forestry_bare_applications": 1,
    "forestry_bare_certified": 35,       # retained, NOT merged into the summary
}

APPLICATIONS_DATE_COLS = [
    "RECEIVED_DATE", "DECISION_DATE", "REQUESTED_BEGIN_DATE", "REQUESTED_END_DATE",
    "EMPLOYMENT_BEGIN_DATE", "EMPLOYMENT_END_DATE",
]
APPLICATIONS_TS_COLS = ["JOB_ORDER_SUBMIT_DATE"]
APPLICATIONS_BIGINT_COLS = [
    "CAP_SUBJECT_WORKERS", "CAP_EXEMPT_WORKERS", "TOTAL_WORKERS_REQUESTED",
    "TOTAL_WORKERS_CERTIFIED", "SUPERVISE_HOW_MANY", "TRAINING_MONTHS",
    "WORK_EXPERIENCE_MONTHS",
]
APPLICATIONS_DOUBLE_COLS = [
    "ANTICIPATED_NUMBER_OF_HOURS", "BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO",
    "OVERTIME_RATE_FROM", "OVERTIME_RATE_TO",
]
APPENDIX_A_DATE_COLS = ["BEGIN_DATE", "END_DATE"]
APPENDIX_A_BIGINT_COLS = ["TOTAL_WORKERS"]
APPENDIX_A_DOUBLE_COLS = ["BASIC_WAGE_RATE_FROM", "BASIC_WAGE_RATE_TO"]

EPOCH = "DATE '1899-12-30'"  # Excel 1900 date system as stored in xlsx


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


def gate_dates(con, data_dir: Path, report: dict) -> None:
    """GATE D: date columns are digits-only serials; sample cells agree between the
    raw worksheet XML and the typed database values."""
    checks = {}
    for view, cols in (("m", APPLICATIONS_DATE_COLS + APPLICATIONS_BIGINT_COLS),
                       ("a", APPENDIX_A_DATE_COLS + APPENDIX_A_BIGINT_COLS)):
        for c in cols:
            n = con.execute(
                f"SELECT count(*) FROM {view} WHERE \"{c}\" IS NOT NULL "
                f"AND NOT regexp_matches(\"{c}\", '^[0-9]+$')").fetchone()[0]
            if n:
                raise BuildError(f"GATE D: non-integer values in {view}.{c}: {n}")
    for view, cols in (("m", APPLICATIONS_TS_COLS + APPLICATIONS_DOUBLE_COLS),
                       ("a", APPENDIX_A_DOUBLE_COLS)):
        for c in cols:
            n = con.execute(
                f"SELECT count(*) FROM {view} WHERE \"{c}\" IS NOT NULL "
                f"AND NOT regexp_matches(\"{c}\", '^[0-9]+(\\.[0-9]+)?$')").fetchone()[0]
            if n:
                raise BuildError(f"GATE D: non-numeric values in {view}.{c}: {n}")

    # Sample verification against the raw workbook XML. Column letters are fixed
    # by the pinned layouts: applications C=RECEIVED_DATE, D=DECISION_DATE;
    # appendix A I=BEGIN_DATE, J=END_DATE. Row 2 is the first data row.
    import datetime as dt
    epoch = dt.date(1899, 12, 30)
    samples = [
        ("H-2B_Disclosure_Data_FY2026_Q4.xlsx", "C2", "m", "RECEIVED_DATE"),
        ("H-2B_Disclosure_Data_FY2026_Q4.xlsx", "D2", "m", "DECISION_DATE"),
        ("H-2B_Appendix_A_FY2026_Q4.xlsx", "I2", "a", "BEGIN_DATE"),
        ("H-2B_Appendix_A_FY2026_Q4.xlsx", "J2", "a", "END_DATE"),
    ]
    for fname, ref, view, col in samples:
        raw = raw_cell(data_dir / fname, ref)
        serial = int(float(raw))
        expected = epoch + dt.timedelta(days=serial)
        got = con.execute(
            f"SELECT CAST({EPOCH} + INTERVAL (CAST(\"{col}\" AS INTEGER)) DAY AS DATE) "
            f"FROM {view} LIMIT 1").fetchone()[0]
        checks[f"{fname}!{ref}"] = {"raw_serial": raw, "converted": str(expected),
                                    "db_first_row": str(got), "match": str(expected) == str(got)}
        if str(expected) != str(got):
            raise BuildError(f"GATE D: sample date mismatch at {fname}!{ref}")
    report["date_gate"] = checks


def reconcile(con, report: dict) -> None:
    """GATE B/C: structural baseline, RC2 targets, published-summary agreement,
    and the forestry sentinel."""
    checks: dict = {"rc2_targets": dict(RC2_TARGETS), "baseline": {}}

    counts = {
        "applications": con.execute("SELECT count(*) FROM m").fetchone()[0],
        "appendix_a_worksites": con.execute("SELECT count(*) FROM a").fetchone()[0],
        "appendix_c_recruiters": con.execute("SELECT count(*) FROM c").fetchone()[0],
        "appendix_d_employer_clients": con.execute("SELECT count(*) FROM d").fetchone()[0],
    }
    checks["row_counts"] = counts
    for k, v in counts.items():
        if v != BASELINE[k]:
            raise BuildError(f"GATE B: {k} rows {v} != pinned {BASELINE[k]}")
    checks["rc2_reconciliation"] = {
        "applications": {"rc2": RC2_TARGETS["applications"],
                         "this_build": counts["applications"],
                         "agrees": counts["applications"] == RC2_TARGETS["applications"]},
        "appendix_rows": {"rc2": RC2_TARGETS["appendix_rows"],
                          "this_build": counts["appendix_a_worksites"],
                          "agrees": counts["appendix_a_worksites"] == RC2_TARGETS["appendix_rows"]},
    }
    if not all(v["agrees"] for v in checks["rc2_reconciliation"].values()):
        raise BuildError("GATE B: RC2 reconciliation targets do not agree "
                         f"({checks['rc2_reconciliation']})")

    status = dict(con.execute(
        "SELECT CASE_STATUS, count(*) FROM m GROUP BY 1").fetchall())
    checks["status_counts"] = status
    if status != BASELINE["status_counts"]:
        raise BuildError(f"GATE B: status counts changed: {status}")

    req = con.execute("SELECT sum(CAST(TOTAL_WORKERS_REQUESTED AS BIGINT)) FROM m").fetchone()[0]
    cert = con.execute("SELECT sum(CAST(TOTAL_WORKERS_CERTIFIED AS BIGINT)) FROM m").fetchone()[0]
    checks["positions_requested"] = req
    checks["positions_certified"] = cert
    if req != BASELINE["positions_requested"] or cert != BASELINE["positions_certified"]:
        raise BuildError(f"GATE B: position totals changed: requested={req} certified={cert}")

    # GATE C: the forestry sentinel. One application carries the bare SOC code
    # '45-4011' with 35 certified positions; the dotted code sums to the published
    # 15,345. Both are kept verbatim; merging them (or dropping the 35 to force
    # the published summary) fails the build.
    bare = con.execute(
        "SELECT count(*), sum(CAST(TOTAL_WORKERS_CERTIFIED AS BIGINT)) FROM m "
        "WHERE SOC_CODE = ?", [BASELINE["forestry_bare_code"]]).fetchone()
    dotted = con.execute(
        "SELECT sum(CAST(TOTAL_WORKERS_CERTIFIED AS BIGINT)) FROM m "
        "WHERE SOC_CODE = ?", [BASELINE["forestry_dotted_code"]]).fetchone()[0]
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

    # Duplicate-row measurement (kept, never deleted). This edition has none, but
    # equal rows would be preserved: the tables carry no uniqueness constraints.
    for view, name in (("a", "appendix_a_worksites"), ("c", "appendix_c_recruiters")):
        total = con.execute(f"SELECT count(*) FROM {view}").fetchone()[0]
        distinct = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT * FROM {view})").fetchone()[0]
        checks[f"{name}_full_row_duplicates"] = total - distinct
    checks["excluded_fields_note"] = (
        "RC2's excluded-field list is unrecoverable; all 125 published disclosure "
        "columns are kept. This is a documented divergence from the lost build.")
    report["reconciliation"] = checks


TABLE_DESCRIPTIONS = {
    "applications": "One row per H-2B application (ETA-9142B) in the FY2026 Q4 disclosure file: status, dates, employer, job, wage, worksite, representation and attachment-flag columns; positions requested/certified are declared on the application and NULL where no determination issued a count (withdrawn/denied/rejected)",
    "appendix_a_worksites": "Appendix A: one row per additional worksite/crew entry (place of employment, dates of need, wage range, per-worksite TOTAL_WORKERS = appearances of the application's positions, not additional people)",
    "appendix_c_recruiters": "Appendix C: one row per foreign labor recruiter/agent disclosed per application",
    "appendix_d_employer_clients": "Appendix D: one row per employer-client disclosed by job contractors per application",
    "sources": "Provenance: the four parsed FY2026 Q4 workbooks plus five companion controls (record layouts, Selected Statistics) with URL, SHA-256, bytes, Last-Modified and retrieval date",
}


def build_db(con, report: dict) -> dict:
    from datapond_build.metadata import (build_columns_table, ensure_metadata,
                                         export_dictionary, user_tables)

    def cast_expr(col: str, kind: str) -> str:
        q = f'"{col}"'
        if kind == "date":
            return f'CAST({EPOCH} + INTERVAL (CAST({q} AS INTEGER)) DAY AS DATE) AS "{col.lower()}"'
        if kind == "ts":
            return (f"CAST(TIMESTAMP '1899-12-30 00:00:00' + INTERVAL "
                    f"(CAST(round(CAST({q} AS DOUBLE) * 86400) AS BIGINT)) SECOND AS TIMESTAMP) "
                    f'AS "{col.lower()}"')
        if kind == "bigint":
            return f'CAST({q} AS BIGINT) AS "{col.lower()}"'
        if kind == "double":
            return f'CAST({q} AS DOUBLE) AS "{col.lower()}"'
        return f'{q} AS "{col.lower()}"'

    def kinds(view: str) -> dict:
        if view == "m":
            k = {c: "date" for c in APPLICATIONS_DATE_COLS}
            k.update({c: "ts" for c in APPLICATIONS_TS_COLS})
            k.update({c: "bigint" for c in APPLICATIONS_BIGINT_COLS})
            k.update({c: "double" for c in APPLICATIONS_DOUBLE_COLS})
            return k
        if view == "a":
            k = {c: "date" for c in APPENDIX_A_DATE_COLS}
            k.update({c: "bigint" for c in APPENDIX_A_BIGINT_COLS})
            k.update({c: "double" for c in APPENDIX_A_DOUBLE_COLS})
            return k
        return {}

    for view, tname in (("m", "applications"), ("a", "appendix_a_worksites"),
                        ("c", "appendix_c_recruiters"), ("d", "appendix_d_employer_clients")):
        cols = [r[0] for r in con.execute(f"DESCRIBE {view}").fetchall()]
        km = kinds(view)
        select = ", ".join(cast_expr(c, km.get(c, "varchar")) for c in cols)
        con.execute(f"CREATE TABLE db.{tname} AS SELECT {select} FROM {view}")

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
            edition VARCHAR NOT NULL
        )""")
    for name, role, table, url, sha, size, lm in SOURCES:
        con.execute("INSERT INTO db.sources VALUES (?,?,?,?,?,?,?,?,?)",
                    [name, role, table, url, sha, size, lm, RETRIEVED, EDITION])

    con.execute("USE db")
    tbls = user_tables(con)
    ensure_metadata(con, descriptions=TABLE_DESCRIPTIONS, tables=tbls,
                    source_url=SOURCE_PAGE,
                    license="Public domain (US government work); employer-submitted disclosure data",
                    replace=True)
    build_columns_table(con, join_hints={"case_number": "applications.case_number"},
                        tables=tbls, quiet=True)
    export_dictionary(con, Path(__file__).resolve().parent / "DICTIONARY.md",
                      title="DOL H-2B Disclosure Database (FY2026 Q4) Data Dictionary",
                      tables=tbls, style="registry")
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tbls}
    return counts


def download_all(data_dir: Path) -> None:
    import requests
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, role, table, url, sha, size, _lm in SOURCES:
        print(f"downloading {url}")
        # dol.gov historically 403s browser-like User-Agents; plain requests work.
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        (data_dir / name).write_bytes(r.content)


def main(argv=None) -> int:
    import duckdb

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", type=Path, default=Path("data/source"))
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--out", type=Path, default=Path("data/h2b.duckdb"))
    ap.add_argument("--validation-out", type=Path, default=None)
    a = ap.parse_args(argv)

    report: dict = {"edition": EDITION, "source_page": SOURCE_PAGE, "retrieved": RETRIEVED}
    try:
        if a.download:
            download_all(a.data_dir)
        report["sources"] = validate_sources(a.data_dir)

        a.out.parent.mkdir(parents=True, exist_ok=True)
        if a.out.exists():
            a.out.unlink()
        con = duckdb.connect()
        con.execute("SET memory_limit='2GB'")
        con.execute("SET threads=2")
        con.execute(f"ATTACH '{a.out}' AS db")
        d = str(a.data_dir)
        con.execute(f"CREATE TEMP TABLE m AS SELECT * FROM read_xlsx('{d}/H-2B_Disclosure_Data_FY2026_Q4.xlsx', all_varchar=true)")
        con.execute(f"CREATE TEMP TABLE a AS SELECT * FROM read_xlsx('{d}/H-2B_Appendix_A_FY2026_Q4.xlsx', all_varchar=true)")
        con.execute(f"CREATE TEMP TABLE c AS SELECT * FROM read_xlsx('{d}/H-2B_Appendix_C_FY2026_Q4.xlsx', all_varchar=true)")
        con.execute(f"CREATE TEMP TABLE d AS SELECT * FROM read_xlsx('{d}/H-2B_Appendix_D_FY2026_Q4.xlsx', all_varchar=true)")

        ncols = len(con.execute("DESCRIBE m").fetchall())
        if ncols != 125:
            raise BuildError(f"applications: expected 125 columns, found {ncols}")
        gate_dates(con, a.data_dir, report)
        reconcile(con, report)
        report["table_counts"] = build_db(con, report)
        con.execute("CHECKPOINT db")
        con.close()
        report["output"] = str(a.out)
        report["status"] = "ok"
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
