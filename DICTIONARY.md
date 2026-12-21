# DOL H-2B Disclosure Database (FY2026 Q4, scoped) Data Dictionary

The scoped release projection: 21 retained application fields and 9 retained Appendix A fields (plus row provenance on both), from the official DOL OFLC FY2026 Q4 H-2B disclosure workbooks.

## appendix_a_worksites

Appendix A: one row per additional worksite/crew entry - the 9 retained source fields (case, state, crew, per-worksite TOTAL_WORKERS = appearances of the application's positions, dates of need, wage range) plus row provenance

Rows: 143,710

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-25184-149902 | applications.case_number |
| worksite_state | VARCHAR | 0.0% | ALABAMA |  |
| crew_id | VARCHAR | 57.8% | 0 |  |
| total_workers | BIGINT | 52.1% | 0 |  |
| begin_date | DATE | 34.3% | 2025-09-30 |  |
| end_date | DATE | 34.2% | 2025-10-01 |  |
| basic_wage_rate_from | DOUBLE | 34.0% | 10.18 |  |
| basic_wage_rate_to | DOUBLE | 44.0% | 10.18 |  |
| per | VARCHAR | 0.6% | Bi-Weekly |  |
| edition | VARCHAR | 0.0% | FY2026Q4 |  |
| program | VARCHAR | 0.0% | H-2B |  |
| source_file | VARCHAR | 0.0% | H-2B_Appendix_A_FY2026_Q4.xlsx |  |
| source_row | BIGINT | 0.0% | 10 |  |

## applications

One row per H-2B application (ETA-9142B) in the FY2026 Q4 disclosure file: the 21 retained source fields (case, status, dates, SOC, worker counts, states, NAICS, wage range) plus row provenance; positions requested/certified are declared on the application and NULL where no determination issued a count (withdrawn/denied/rejected)

Rows: 20,741

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-23336-539003 | applications.case_number |
| case_status | VARCHAR | 0.0% | Determination Issued - Certification |  |
| received_date | DATE | 0.0% | 2023-12-02 |  |
| decision_date | DATE | 0.0% | 2025-11-03 |  |
| cap_subject_workers | BIGINT | 0.0% | 0 |  |
| cap_exempt_workers | BIGINT | 0.0% | 0 |  |
| soc_code | VARCHAR | 0.0% |  |  |
| soc_title | VARCHAR | 0.0% |  Landscaping and Groundskeeping Workers |  |
| total_workers_requested | BIGINT | 0.0% | 1 |  |
| total_workers_certified | BIGINT | 24.4% | 1 |  |
| requested_begin_date | DATE | 0.0% | 2024-03-01 |  |
| requested_end_date | DATE | 0.0% | 2024-12-15 |  |
| employment_begin_date | DATE | 24.4% | 2025-10-01 |  |
| employment_end_date | DATE | 24.4% | 2025-11-30 |  |
| nature_of_temporary_need | VARCHAR | 0.0% | Intermittent |  |
| employer_state | VARCHAR | 0.0% | AK |  |
| naics_code | VARCHAR | 0.0% | 11115 |  |
| worksite_state | VARCHAR | 0.0% | AK |  |
| basic_wage_rate_from | DOUBLE | 0.0% | 0.0 |  |
| basic_wage_rate_to | DOUBLE | 27.9% | 1.0 |  |
| per | VARCHAR | 0.1% | Bi-Weekly |  |
| edition | VARCHAR | 0.0% | FY2026Q4 |  |
| program | VARCHAR | 0.0% | H-2B |  |
| source_file | VARCHAR | 0.0% | H-2B_Disclosure_Data_FY2026_Q4.xlsx |  |
| source_row | BIGINT | 0.0% | 10 |  |

## sources

Provenance: the two parsed FY2026 Q4 workbooks plus three companion controls (record layouts, Selected Statistics) with URL, SHA-256, bytes, Last-Modified, retrieval date and the retained/excluded field scope (field names only)

Rows: 5

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| file_name | VARCHAR | 0.0% | H-2B_Appendix_A_FY2026_Q4.xlsx |  |
| role | VARCHAR | 0.0% | control |  |
| db_table | VARCHAR | 60.0% | appendix_a_worksites |  |
| url | VARCHAR | 0.0% | https://www.dol.gov/media/H-2B_Disclosure_Data_FY2026_Q4.xlsx |  |
| sha256 | VARCHAR | 0.0% | 205ea191adb17e042869ecdb526b88975ff0bdf29cc701ffb5707e89559641ea |  |
| bytes | BIGINT | 0.0% | 177084 |  |
| last_modified | VARCHAR | 0.0% | Thu, 12 Nov 2026 14:07:17 GMT |  |
| retrieved | DATE | 0.0% | 2026-12-20 |  |
| edition | VARCHAR | 0.0% | H-2B disclosure data, FY2026 Q4 (full fiscal year 2026; files posted 2026-11-12) |  |
| field_scope | VARCHAR | 60.0% | 21 of 125 source fields retained (CASE_NUMBER, CASE_STATUS, RECEIVED_DATE, DE... |  |
