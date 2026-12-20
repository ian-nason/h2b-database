# DOL H-2B Disclosure Database (FY2026 Q4)

The U.S. Department of Labor OFLC **H-2B temporary non-agricultural program**
disclosure data for the latest complete period — **FY2026 Q4, i.e. full fiscal
year 2026** (files posted November 12, 2026; retrieved December 20, 2026) — as a
typed DuckDB database:

| Database table | Official workbook | Rows |
|---|---|---:|
| `applications` | H-2B_Disclosure_Data_FY2026_Q4.xlsx | 20,741 |
| `appendix_a_worksites` | H-2B_Appendix_A_FY2026_Q4.xlsx | 143,710 |
| `appendix_c_recruiters` | H-2B_Appendix_C_FY2026_Q4.xlsx | 178,394 |
| `appendix_d_employer_clients` | H-2B_Appendix_D_FY2026_Q4.xlsx | 69 |
| `sources` | provenance of all 9 pinned files | 9 |

`sources` also records the five companion controls (the four record-layout PDFs
and the FY2026 Selected Statistics PDF), hashed but not parsed.

Source page: [OFLC Performance Data](https://www.dol.gov/agencies/eta/foreign-labor/performance).
Note: dol.gov historically returns 403 to browser-like User-Agents but 200 to
plain requests (default `curl` / `requests`).

## A fresh implementation, reconciled to the lost RC2

The prior private "H-2B RC2" database is unrecoverable. This repository is a
new, from-source implementation; RC2's recorded figures are used as
**reconciliation targets** and every one of them agrees:

| RC2 recorded | This build | |
|---|---:|---|
| 20,741 applications | 20,741 | AGREES — identifies RC2's edition as this same FY2026 Q4 disclosure |
| 143,710 appendix rows | 143,710 (Appendix A) | AGREES |
| "35 bare forestry positions" retained | 35 | AGREES (see below) |

Divergences, stated explicitly:

- **Excluded fields.** RC2 verified "excluded-field absence", but its exclusion
  list is unrecoverable. This build keeps **all 125** published disclosure
  columns. (The data is DOL's public disclosure file; employer/attorney business
  contact columns appear exactly as DOL publishes them.)
- **Scope.** RC2's recorded gates covered the applications + appendix grain;
  this build additionally ingests Appendices C and D from the same edition.

## The forestry sentinel (GATE C)

The file contains **one application with the bare SOC code `45-4011`**
(Forest and Conservation Workers) carrying **35 certified positions**, alongside
314 applications under the dotted `45-4011.00` summing to **15,345** — which is
exactly the value DOL's published FY2026 Selected Statistics credit to the
occupation. The published summary therefore omits the 35 bare-code positions.
Both codes are kept verbatim and never merged; the build **fails** if the bare
code disappears, changes count, or gets normalized into the dotted code.

## Validation gates

- **GATE A** — all 9 pinned files match recorded SHA-256 + bytes; each workbook
  contains exactly one worksheet (no residual pages).
- **GATE B** — row counts, case-status distribution, and position totals match
  the pinned baseline; positions requested (355,550) and certified (266,330)
  equal DOL's published Selected Statistics; RC2 targets agree.
- **GATE C** — the forestry sentinel above.
- **GATE D** — the xlsx date trap: with `all_varchar`, DuckDB's `read_xlsx`
  returns Excel date serials (`'46268'`). Every date column is gated by a
  digits-only regex, cast explicitly from the 1899-12-30 epoch, and sample cells
  are verified against the raw worksheet XML.
- **Independent full-row comparison** (`tools/full_row_compare.py`) — every row
  of `applications` (20,741 × 125, keyed by CASE_NUMBER) and
  `appendix_a_worksites` (143,710 × 13, as a multiset) is re-read with a second
  engine (openpyxl) and compared cell-by-cell: **0 mismatches**, with 19
  typed-cell artifacts individually recorded (below). Receipt:
  `evidence/full-row-comparison.json`.

## Semantics and known artifacts

- **Grain.** Application-grain and appendix-grain stay in separate tables;
  nothing is joined, aggregated or deduplicated. Full-row duplicates are
  measured (0 in this edition) but equal rows would be kept — equal projected
  rows are never deleted.
- **Worker counts: declared positions, not people, and flow, not stock.**
  `total_workers_requested` / `total_workers_certified` are positions declared
  on each application for its period of need (NULL for withdrawn / denied /
  rejected cases — 5,055 rows). Appendix A `total_workers` are per-worksite
  *appearances* of those positions; summing Appendix A within a case can exceed
  the case's certified total, and a worker certified on two applications counts
  twice. None of these are counts of distinct people admitted (that is USCIS/
  State data).
- **Dates.** `received_date`, `decision_date`, `requested_begin/end_date`,
  `employment_begin/end_date`, Appendix A `begin/end_date` are DATE;
  `job_order_submit_date` is TIMESTAMP (fractional Excel serial, second
  resolution).
- **Wages/hours are DOUBLE.** The workbook stores IEEE doubles (e.g.
  `19.190000000000001`); DOUBLE preserves the stored value exactly instead of
  forcing the 2-decimal display rounding.
- **19 typed-cell artifacts.** 18 cells in `employer_poc_last_name` are Excel
  *boolean* cells (displayed TRUE) that DuckDB renders `'1'`, and 1 cell in
  `additional_wage_conditions` is a date-typed cell kept as its raw serial
  `'46188'` (= 2026-06-15). The database keeps DuckDB's native rendering;
  every occurrence is listed in `evidence/full-row-comparison.json`.
- Employer-submitted data: names, FEINs, SOC/NAICS codes and wages appear as
  filed, typos included.

## Relationship to the existing `dol-visas` datapond database

The registry's `dol-visas` database covers the **H-1B LCA and PERM** disclosure
programs (FY2015–FY2026, millions of rows, program-level grain). This database
is different: it is the **H-2B program only**, one **edition** (FY2026 Q4),
at **application + appendix grain** including worksites, recruiters and
employer-clients, with the RC2 reconciliation gates above. They do not overlap.

## Build

```bash
python build_database.py --data-dir data/source --out data/h2b.duckdb \
    --validation-out evidence/validation.json
# or fetch the pinned files first (plain requests; dol.gov 403s browser UAs)
python build_database.py --download --data-dir data/source
# independent second-engine verification (requires openpyxl)
python -I tools/full_row_compare.py --db data/h2b.duckdb \
    --disclosure data/source/H-2B_Disclosure_Data_FY2026_Q4.xlsx \
    --appendix-a data/source/H-2B_Appendix_A_FY2026_Q4.xlsx \
    --out evidence/full-row-comparison.json
```

Requires `duckdb` (>= 1.2, for `read_xlsx`), `requests` and
[`datapond-build`](https://github.com/datapond-db/datapond-build) 0.1.5.

## Query examples

```sql
ATTACH 'h2b.duckdb' AS db;
-- certified positions by state of primary worksite
SELECT worksite_state, sum(total_workers_certified) AS certified
FROM db.applications GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
-- all worksites for one case
SELECT a.case_number, a.employer_name, w.worksite_city, w.worksite_state, w.total_workers
FROM db.applications a JOIN db.appendix_a_worksites w USING (case_number)
WHERE a.case_number = 'H-400-25184-149902';
```

## License and citation

DOL OFLC disclosure data is a U.S. government work (public domain). Cite the
U.S. Department of Labor, Office of Foreign Labor Certification, H-2B
Disclosure Data FY2026, <https://www.dol.gov/agencies/eta/foreign-labor/performance>.
