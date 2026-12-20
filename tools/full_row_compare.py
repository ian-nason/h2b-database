#!/usr/bin/env python3
"""Independent full-row comparison of the built DuckDB database against the source
workbooks, read with a second engine (openpyxl instead of DuckDB's read_xlsx).

Honors the RC2 gate "independent full-row comparison": every row of
``applications`` (20,741 x 125) and ``appendix_a_worksites`` (143,710 x 13) is
re-read from the xlsx with openpyxl and compared cell-by-cell to the database.

Canonical form per cell (applied identically on both sides):
* dates/datetimes -> ISO (timestamps compared at 1-second tolerance)
* numbers, and strings that look like plain decimal numbers -> float
  (this makes DuckDB's raw '19.190000000000001' equal openpyxl's 19.19 double)
* everything else -> exact string

applications rows are keyed by CASE_NUMBER (unique); appendix A has no key and
its rows are compared as a multiset.

Usage:
    python -I tools/full_row_compare.py --db data/h2b.duckdb \
        --disclosure .../H-2B_Disclosure_Data_FY2026_Q4.xlsx \
        --appendix-a .../H-2B_Appendix_A_FY2026_Q4.xlsx \
        --out evidence/full-row-comparison.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

_NUM = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def canon(v):
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        if v.time() == dt.time(0, 0):
            return ("d", v.date().isoformat())
        return ("t", v)
    if isinstance(v, dt.date):
        return ("d", v.isoformat())
    if isinstance(v, bool):
        return ("s", str(v))
    if isinstance(v, (int, float)):
        return ("n", float(v))
    s = str(v)
    if _NUM.match(s):
        return ("n", float(s))
    return ("s", s)


EXCEL_EPOCH = dt.date(1899, 12, 30)


def explained_typed_cell(x, d) -> str | None:
    """DuckDB's read_xlsx renders typed cells inside free-text columns differently
    from their Excel display: booleans become '1'/'0' and date-typed cells keep
    their raw serial. These are source-workbook typing artifacts (an employer
    entered TRUE or a date into a text field); the database keeps DuckDB's native
    rendering and this comparison records each occurrence instead of hiding it.
    """
    if (isinstance(x, tuple) and x[0] == "s" and x[1] in ("True", "False")
            and isinstance(d, tuple) and d[0] == "n"
            and d[1] == (1.0 if x[1] == "True" else 0.0)):
        return "xlsx boolean vs db '1'/'0'"
    if (isinstance(x, tuple) and x[0] == "d" and isinstance(d, tuple) and d[0] == "n"):
        serial = (dt.date.fromisoformat(x[1]) - EXCEL_EPOCH).days
        if float(serial) == d[1]:
            return "xlsx date-typed cell vs db raw serial"
    return None


def cells_equal(a, b) -> bool:
    if a == b:
        return True
    if (isinstance(a, tuple) and isinstance(b, tuple)
            and a[0] == "t" and b[0] == "t"):
        return abs((a[1] - b[1]).total_seconds()) <= 1.0
    # date vs timestamp-at-midnight (either side)
    if (isinstance(a, tuple) and isinstance(b, tuple)
            and {a[0], b[0]} == {"d", "t"}):
        da = a[1] if a[0] == "d" else a[1].date().isoformat()
        db_ = b[1] if b[0] == "d" else b[1].date().isoformat()
        return da == db_
    return False


def row_key(row_canon):
    out = []
    for c in row_canon:
        if c is None:
            out.append("\x00")
        elif c[0] == "t":
            out.append("t" + c[1].replace(microsecond=0).isoformat())
        else:
            out.append(c[0] + str(c[1]))
    return "\x1f".join(out)


def read_xlsx_rows(path: Path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    for r in rows:
        if all(v is None for v in r):
            continue  # the sheet's declared dimension pads far past the data
        # read_only mode can emit short rows; pad to header width
        if len(r) < len(header):
            r = tuple(r) + (None,) * (len(header) - len(r))
        yield header, r


def compare_keyed(con, table: str, xlsx: Path, key_col: str) -> dict:
    db_cols = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
    db_rows = {}
    for row in con.execute(f"SELECT * FROM {table}").fetchall():
        c = [canon(v) for v in row]
        db_rows[c[db_cols.index(key_col.lower())]] = c
    header = None
    compared = cell_mismatches = row_mismatches = missing = 0
    col_mismatch = Counter()
    examples = []
    explained = []
    for hdr, r in read_xlsx_rows(xlsx):
        header = hdr
        xc = [canon(v) for v in r]
        key = xc[hdr.index(key_col)]
        dbr = db_rows.pop(key, None)
        compared += 1
        if dbr is None:
            missing += 1
            continue
        bad = []
        for i in range(len(hdr)):
            if cells_equal(xc[i], dbr[i]):
                continue
            reason = explained_typed_cell(xc[i], dbr[i])
            if reason is not None:
                explained.append({"key": key[1], "col": hdr[i], "xlsx": repr(xc[i]),
                                  "db": repr(dbr[i]), "reason": reason})
            else:
                bad.append(i)
        if bad:
            row_mismatches += 1
            cell_mismatches += len(bad)
            for i in bad:
                col_mismatch[hdr[i]] += 1
            if len(examples) < 5:
                examples.append({"key": key, "cols": [
                    {"col": hdr[i], "xlsx": repr(xc[i]), "db": repr(dbr[i])} for i in bad[:4]]})
    assert header is not None and [h.lower() for h in header] == db_cols, \
        f"column order mismatch for {table}"
    return {"table": table, "mode": "keyed", "rows_compared": compared,
            "xlsx_rows_missing_in_db": missing, "db_rows_unmatched": len(db_rows),
            "row_mismatches": row_mismatches, "cell_mismatches": cell_mismatches,
            "mismatching_columns": dict(col_mismatch), "examples": examples,
            "explained_typed_cell_artifacts": explained,
            "explained_typed_cell_count": len(explained)}


def compare_multiset(con, table: str, xlsx: Path) -> dict:
    db_cols = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
    db_keys = Counter(row_key([canon(v) for v in row])
                      for row in con.execute(f"SELECT * FROM {table}").fetchall())
    x_keys = Counter()
    header = None
    n = 0
    for hdr, r in read_xlsx_rows(xlsx):
        header = hdr
        x_keys[row_key([canon(v) for v in r])] += 1
        n += 1
    assert header is not None and [h.lower() for h in header] == db_cols, \
        f"column order mismatch for {table}"
    only_x = x_keys - db_keys
    only_db = db_keys - x_keys
    return {"table": table, "mode": "multiset", "rows_compared": n,
            "rows_only_in_xlsx": sum(only_x.values()),
            "rows_only_in_db": sum(only_db.values()),
            "examples_only_in_xlsx": list(only_x)[:2],
            "examples_only_in_db": list(only_db)[:2]}


def main() -> int:
    import duckdb

    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--disclosure", required=True, type=Path)
    ap.add_argument("--appendix-a", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()

    con = duckdb.connect(str(a.db), read_only=True)
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    report = {
        "applications": compare_keyed(con, "applications", a.disclosure, "CASE_NUMBER"),
        "appendix_a_worksites": compare_multiset(con, "appendix_a_worksites", a.appendix_a),
    }
    ok = (report["applications"]["row_mismatches"] == 0
          and report["applications"]["xlsx_rows_missing_in_db"] == 0
          and report["applications"]["db_rows_unmatched"] == 0
          and report["appendix_a_worksites"]["rows_only_in_xlsx"] == 0
          and report["appendix_a_worksites"]["rows_only_in_db"] == 0)
    report["status"] = "ok" if ok else "MISMATCH"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps(report, indent=2, default=str))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
