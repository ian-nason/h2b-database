"""Unit tests for the SCOPED H-2B FY2026 Q4 build (synthetic fixtures, not DOL data)."""

import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_database as b  # noqa: E402
import full_row_compare as frc  # noqa: E402


def test_sources_pinned_and_roles_partition():
    names = [s[0] for s in b.SOURCES]
    assert len(names) == len(set(names)) == 5
    roles = [s[1] for s in b.SOURCES]
    assert roles.count("export") == 2 and roles.count("control") == 3
    for name, role, table, url, sha, size, lm in b.SOURCES:
        assert len(sha) == 64 and size > 0
        assert (table is None) == (role == "control")
        assert url.startswith("https://www.dol.gov/")


def test_recovered_projection_is_exact():
    # The permitted projection, exactly (recovered RC2 field contract).
    assert len(b.RETAINED_APPLICATIONS) == 21
    assert len(b.RETAINED_APPENDIX_A) == 9
    assert b.PROVENANCE_COLS == ["edition", "program", "source_file", "source_row"]
    assert b.RETAINED_APPLICATIONS[0] == "CASE_NUMBER"
    assert "PER" in b.RETAINED_APPLICATIONS and "PER" in b.RETAINED_APPENDIX_A
    # excluded Appendix A fields never appear in the retained list
    assert not set(b.EXCLUDED_APPENDIX_A) & set(b.RETAINED_APPENDIX_A)
    # no name-like / contact-like source field is retained
    for c in b.RETAINED_APPLICATIONS:
        assert not frc.NAMEISH.search(c) or c in ("NAICS_CODE",), c


def test_allowed_tables_catalog():
    assert set(b.ALLOWED_TABLES) == {"applications", "appendix_a_worksites", "sources",
                                     "_metadata", "_columns"}
    assert b.ALLOWED_TABLES["applications"] == (
        [c.lower() for c in b.RETAINED_APPLICATIONS] + b.PROVENANCE_COLS)
    assert b.ALLOWED_TABLES["appendix_a_worksites"] == (
        [c.lower() for c in b.RETAINED_APPENDIX_A] + b.PROVENANCE_COLS)
    assert len(b.ALLOWED_TABLES["applications"]) == 25
    assert len(b.ALLOWED_TABLES["appendix_a_worksites"]) == 13


def test_typed_column_lists_are_disjoint_and_retained():
    groups = [set(b.APPLICATIONS_DATE_COLS), set(b.APPLICATIONS_BIGINT_COLS),
              set(b.APPLICATIONS_DOUBLE_COLS)]
    union = set().union(*groups)
    assert sum(len(g) for g in groups) == len(union)
    assert union <= set(b.RETAINED_APPLICATIONS)
    a_union = (set(b.APPENDIX_A_DATE_COLS) | set(b.APPENDIX_A_BIGINT_COLS)
               | set(b.APPENDIX_A_DOUBLE_COLS))
    assert a_union <= set(b.RETAINED_APPENDIX_A)


def test_control_totals_pinned():
    assert b.BASELINE["applications"] == 20741
    assert b.BASELINE["appendix_a_worksites"] == 143710
    assert b.BASELINE["positions_requested"] == 355550
    assert b.BASELINE["positions_certified"] == 266330
    assert b.BASELINE["missing_certified"] == 5055
    assert b.BASELINE["decision_quarters"] == {"Q1": 1807, "Q2": 8541, "Q3": 6745, "Q4": 3648}
    assert sum(b.BASELINE["decision_quarters"].values()) == 20741
    assert b.BASELINE["cases_without_appendix_rows"] == 6844
    assert b.BASELINE["raw_left_join_rows"] == 150554  # the join trap, not a total
    assert sum(b.BASELINE["status_counts"].values()) == 20741


def test_forestry_sentinel_constants():
    assert b.BASELINE["forestry_bare_code"] == "45-4011"
    assert b.BASELINE["forestry_dotted_code"] == "45-4011.00"
    assert b.BASELINE["forestry_bare_certified"] == 35
    # the published summary equals the dotted subtotal only
    assert b.BASELINE["forestry_dotted_certified"] == 15345


def test_fiscal_quarter_sql_mapping():
    import duckdb
    con = duckdb.connect()
    rows = con.execute("""
        SELECT m, (((m + 2) % 12) // 3) + 1 FROM range(1, 13) t(m)""").fetchall()
    fq = {m: q for m, q in rows}
    assert fq[10] == fq[11] == fq[12] == 1   # Oct-Dec = FY Q1
    assert fq[1] == fq[2] == fq[3] == 2      # Jan-Mar = FY Q2
    assert fq[4] == fq[5] == fq[6] == 3
    assert fq[7] == fq[8] == fq[9] == 4


def test_validate_sources_fails_on_missing_and_tampered(tmp_path):
    with pytest.raises(b.BuildError, match="GATE A"):
        b.validate_sources(tmp_path)
    for name, *_ in b.SOURCES:
        (tmp_path / name).write_bytes(b"not the real file")
    with pytest.raises(b.BuildError, match="GATE A"):
        b.validate_sources(tmp_path)


def test_raw_cell_reads_sheet_xml(tmp_path):
    import zipfile
    x = tmp_path / "t.xlsx"
    with zipfile.ZipFile(x, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook><sheet name="S1"/></workbook>')
        z.writestr("xl/worksheets/sheet1.xml",
                   '<worksheet><row r="2"><c r="A2" s="1"><v>46268</v></c></row></worksheet>')
    assert b.raw_cell(x, "A2") == "46268"
    with pytest.raises(b.BuildError):
        b.raw_cell(x, "Z9")


def test_col_letter():
    assert b.col_letter(0) == "A"
    assert b.col_letter(2) == "C"
    assert b.col_letter(25) == "Z"
    assert b.col_letter(26) == "AA"
    assert b.col_letter(90) == "CM"


def test_canon_xlsx_dates_and_nulls():
    assert frc.canon_xlsx(None, "date") is None
    assert frc.canon_xlsx(dt.datetime(2026, 9, 3), "date") == dt.date(2026, 9, 3)
    assert frc.canon_xlsx(dt.date(2026, 9, 3), "date") == dt.date(2026, 9, 3)
    assert frc.canon_xlsx("46268", "date") == ("UNEXPECTED", "str")


def test_canon_xlsx_numbers_exact():
    assert frc.canon_xlsx(35, "bigint") == 35
    assert frc.canon_xlsx(35.0, "bigint") == 35
    assert frc.canon_xlsx(19.190000000000001, "double") == 19.190000000000001
    assert frc.canon_xlsx(True, "bigint") == ("UNEXPECTED", "bool")


def test_canon_xlsx_varchar_renderings():
    assert frc.canon_xlsx("Hour", "varchar") == "Hour"
    assert frc.canon_xlsx(561730, "varchar") == "561730"
    assert frc.canon_xlsx(561730.0, "varchar") == "561730"
    assert frc.canon_xlsx(True, "varchar") == "True"
    assert frc.canon_xlsx(None, "varchar") is None


def test_canon_db_matches_kinds():
    assert frc.canon_db(None, "date") is None
    assert frc.canon_db(dt.date(2026, 9, 3), "date") == dt.date(2026, 9, 3)
    assert frc.canon_db(35, "bigint") == 35
    assert frc.canon_db(19.19, "double") == 19.19
    assert frc.canon_db("45-4011", "varchar") == "45-4011"


def test_excluded_sampling_regex_targets_excluded_fields_only():
    # every explicitly excluded Appendix A field is name-like (sampled)
    for c in b.EXCLUDED_APPENDIX_A:
        assert frc.NAMEISH.search(c), c
    # retained appendix fields are never sampled
    for c in b.RETAINED_APPENDIX_A:
        assert not frc.NAMEISH.search(c), c


def test_download_mismatch_message_mentions_stop(tmp_path, monkeypatch):
    class FakeResp:
        content = b"tampered bytes"
        def raise_for_status(self):
            return None
    import types
    fake_requests = types.SimpleNamespace(get=lambda url, timeout: FakeResp())
    monkeypatch.setitem(sys.modules, "requests", fake_requests)
    with pytest.raises(b.BuildError, match="mutable"):
        b.download_all(tmp_path)
