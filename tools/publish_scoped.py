#!/usr/bin/env python3
"""Publish the scoped H-2B release to Hugging Face via datapond-build 0.1.6
``publish_release`` (exact-identity verification).

datapond-build 0.1.6 conventions relied on here:

* The card front matter carries ``viewer: false`` by default (the HF dataset
  viewer renders the DuckDB file's metadata JSON, not the data).
* The release manifest counts SUBSTANTIVE tables only; ``_metadata`` /
  ``_columns`` never appear in ``schema.tables`` / ``table_rows``.
* Construction provenance comes ONLY from the build receipt written by
  ``build_database.py --build-receipt-out`` at build time; publication never
  manufactures it.

The manifest's ``sources`` section records the workbook pins and the
retained/excluded field scope by NAME only; no excluded value appears anywhere
in the release. The card is dataset documentation only (no changelog appended).

Usage:
    python tools/publish_scoped.py --db data/h2b.duckdb \
        --build-receipt evidence/build-receipt.json \
        --manifest-out evidence/release-manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import build_database as b  # noqa: E402

import datapond_build.publish as pub  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=REPO / "data/h2b.duckdb")
    ap.add_argument("--build-receipt", type=Path, default=REPO / "evidence/build-receipt.json")
    ap.add_argument("--manifest-out", type=Path, default=REPO / "evidence/release-manifest.json")
    a = ap.parse_args()

    build = json.loads(a.build_receipt.read_text(encoding="utf-8"))
    if not isinstance(build, dict) or not build.get("built_at"):
        raise SystemExit(f"{a.build_receipt}: not a construction receipt with built_at")

    spec = pub.load_card_spec(REPO / "card.yaml")
    assert spec.viewer is False, "the dataset viewer must stay disabled"
    sources = {
        "edition": b.EDITION_LONG,
        "retrieved": b.RETRIEVED,
        "source_page": b.SOURCE_PAGE,
        "files": [
            {"file": name, "role": role, "table": table, "url": url,
             "sha256": sha, "bytes": size, "last_modified": lm}
            for name, role, table, url, sha, size, lm in b.SOURCES
        ],
        "field_scope": {
            "retained_applications": b.RETAINED_APPLICATIONS,
            "retained_appendix_a": b.RETAINED_APPENDIX_A,
            "provenance_columns": b.PROVENANCE_COLS,
            "excluded_application_categories": b.EXCLUDED_APPLICATION_CATEGORIES,
            "excluded_appendix_a": b.EXCLUDED_APPENDIX_A,
            "appendices_c_d": "out of scope entirely",
            "note": ("Excluded fields are NAMED here for documentation; their values "
                     "were never loaded into any table of this release."),
        },
    }
    coverage = {
        "data_date_range": "FY2026 (H-2B disclosure, FY2026 Q4 edition)",
        "last_rebuilt": build["built_at"][:10],  # UTC date of the actual build
    }
    result = pub.publish_release(
        a.db, spec,
        dictionary_path=REPO / "DICTIONARY.md",
        dataset_id="dol-h2b",
        sources=sources,
        coverage=coverage,
        build=build,
        changelog_path=None,
        manifest_out=a.manifest_out,
    )
    schema = result.manifest["schema"]
    assert schema["tables"] == 3, f"manifest must count substantive tables only, got {schema['tables']}"
    assert set(schema["table_rows"]) == {"applications", "appendix_a_worksites", "sources"}
    assert not any(t.startswith("_") for t in schema["table_rows"])
    assert result.manifest["build"]["built_at"] == build["built_at"]
    print(f"RELEASE revision={result.revision} data_revision={result.data_revision}")
    print(f"tables={schema['tables']} total_rows={schema['total_rows']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
