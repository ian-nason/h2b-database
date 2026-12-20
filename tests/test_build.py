"""Unit tests for the H-2B FY2026 Q4 build (synthetic fixtures, not DOL data)."""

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
    assert len(names) == len(set(names)) == 9
    roles = [s[1] for s in b.SOURCES]
    assert roles.count("export") == 4 and roles.count("control") == 5
    for name, role, table, url, sha, size, lm in b.SOURCES:
        assert len(sha) == 64 and size > 0
        assert (table is None) == (role == "control")
        assert url.startswith("https://www.dol.gov/")


def test_rc2_targets_match_pinned_baseline():
    assert b.BASELINE["applications"] == b.RC2_TARGETS["applications"] == 20741
    assert b.BASELINE["appendix_a_worksites"] == b.RC2_TARGETS["appendix_rows"] == 143710


def test_forestry_sentinel_constants():
    assert b.BASELINE["forestry_bare_code"] == "45-4011"
    assert b.BASELINE["forestry_dotted_code"] == "45-4011.00"
    assert b.BASELINE["forestry_bare_certified"] == 35
    # the published summary excludes the bare positions
    assert b.BASELINE["forestry_dotted_certified"] == 15345


def test_typed_column_lists_are_disjoint():
    groups = [set(b.APPLICATIONS_DATE_COLS), set(b.APPLICATIONS_TS_COLS),
              set(b.APPLICATIONS_BIGINT_COLS), set(b.APPLICATIONS_DOUBLE_COLS)]
    union = set().union(*groups)
    assert sum(len(g) for g in groups) == len(union)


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


def test_canon_number_string_equals_float():
    assert frc.canon("19.190000000000001") == frc.canon(19.19)
    assert frc.canon("8") == frc.canon(8.0)
    assert frc.canon("032543") == frc.canon("032543")  # consistent both sides


def test_canon_dates_and_timestamps():
    assert frc.canon(dt.datetime(2026, 9, 3)) == ("d", "2026-09-03")
    a = frc.canon(dt.datetime(2026, 9, 3, 20, 0, 0))
    bb = frc.canon(dt.datetime(2026, 9, 3, 20, 0, 0, 500000))
    assert frc.cells_equal(a, bb)  # 1-second tolerance


def test_explained_typed_cell_boolean_and_date():
    assert frc.explained_typed_cell(frc.canon(True), frc.canon("1")) is not None
    serial = (dt.date(2026, 6, 15) - frc.EXCEL_EPOCH).days
    assert frc.explained_typed_cell(frc.canon(dt.datetime(2026, 6, 15)),
                                    frc.canon(str(serial))) is not None
    assert frc.explained_typed_cell(frc.canon("Smith"), frc.canon("Jones")) is None
