# Changelog

## 2026-12-21 — scoped release (FY2026 Q4 edition, recovered field contract)

- **Schema change.** The recovered release scope of the original private RC2
  build is now applied exactly: `applications` keeps 21 retained source fields
  and `appendix_a_worksites` keeps 9 (each plus `edition`, `program`,
  `source_file`, `source_row` provenance). Employer/person names, FEINs,
  contacts, addresses/postal fields, recruiter fields, employer-entered job
  titles, free text, and Appendix A city/county/MSA/notes columns are excluded;
  Appendices C and D are out of scope entirely.
- Built fresh from the pinned FY2026 Q4 workbooks through retained-column
  projection views (excluded values are never materialized in any table);
  never derived from the previously published broader database file.
- New gates: catalog allowlist (GATE E + `tools/allowlist_audit.py`),
  recovered control totals (decision quarters 1,807/8,541/6,745/3,648; 5,055
  missing certified counts; 6,844 cases without appendix rows; left-join trap
  150,554), excluded-value leak scan, and a full retained-cell openpyxl
  comparison (1,728,951 cells, 0 mismatches) keyed by `source_row`.
- Prior revisions (125 columns + Appendices C/D) remain available at their
  pinned Hugging Face revision URLs; nothing is erased.

## 2026-12-20 — initial release (FY2026 Q4 edition)

- Fresh implementation (the prior private RC2 build is unrecoverable); RC2's
  recorded counts (20,741 applications; 143,710 appendix rows; the 35 bare
  forestry positions) all reconcile exactly against this FY2026 Q4 edition.
- Four workbooks ingested at separate grains (applications, Appendix A
  worksites, Appendix C recruiters, Appendix D employer-clients); five
  companion controls hashed and recorded in `sources`.
- Gates: pinned hashes (A), structural baseline + published-summary agreement
  (B), forestry sentinel (C), date-serial casting with raw-XML sample
  verification (D), plus an independent openpyxl full-row comparison
  (0 mismatches; 19 typed-cell artifacts recorded).
