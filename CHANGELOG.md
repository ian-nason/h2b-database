# Changelog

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
