# DOL H-2B Disclosure Database (FY2026 Q4, scoped)

The U.S. Department of Labor OFLC **H-2B temporary non-agricultural program**
disclosure data for the latest complete period — **FY2026 Q4, i.e. full fiscal
year 2026** (files posted November 12, 2026; retrieved December 20, 2026) — as a
typed DuckDB database with a **fixed, documented field scope**:

| Database table | Official workbook | Rows | Columns |
|---|---|---:|---:|
| `applications` | H-2B_Disclosure_Data_FY2026_Q4.xlsx | 20,741 | 21 retained source fields + 4 provenance |
| `appendix_a_worksites` | H-2B_Appendix_A_FY2026_Q4.xlsx | 143,710 | 9 retained source fields + 4 provenance |
| `sources` | pins of the 2 workbooks + 3 control documents | 5 | |

Source page: [OFLC Performance Data](https://www.dol.gov/agencies/eta/foreign-labor/performance).
Note: dol.gov historically returns 403 to browser-like User-Agents but 200 to
plain requests (default `curl` / `requests`).

Published dataset: <https://huggingface.co/datasets/Nason/h2b-database>.

## The release scope (the permitted projection)

This build implements the recovered release scope of the original private
H-2B database ("RC2"): an exact field contract, not a judgment call.

Retained `applications` source fields (21):
`CASE_NUMBER, CASE_STATUS, RECEIVED_DATE, DECISION_DATE, CAP_SUBJECT_WORKERS,
CAP_EXEMPT_WORKERS, SOC_CODE, SOC_TITLE, TOTAL_WORKERS_REQUESTED,
TOTAL_WORKERS_CERTIFIED, REQUESTED_BEGIN_DATE, REQUESTED_END_DATE,
EMPLOYMENT_BEGIN_DATE, EMPLOYMENT_END_DATE, NATURE_OF_TEMPORARY_NEED,
EMPLOYER_STATE, NAICS_CODE, WORKSITE_STATE, BASIC_WAGE_RATE_FROM,
BASIC_WAGE_RATE_TO, PER`.

Retained `appendix_a_worksites` source fields (9):
`CASE_NUMBER, WORKSITE_STATE, CREW_ID, TOTAL_WORKERS, BEGIN_DATE, END_DATE,
BASIC_WAGE_RATE_FROM, BASIC_WAGE_RATE_TO, PER`.

Both tables add row provenance: `edition` (`FY2026Q4`), `program` (`H-2B`),
`source_file`, `source_row` (the workbook sheet row; header = row 1).

Excluded (named, never loaded): employer/person names, FEINs, contacts,
detailed addresses/postal fields, recruiter fields, employer-entered job
titles and open text on the application file; Appendix A additionally excludes
`ADDITIONAL_EMPLOYMENT_INFORMATION`, `MSA_NAME_OES_AREA_TITLE`,
`WORKSITE_CITY` and `WORKSITE_COUNTY`. **Appendices C and D are out of scope
entirely.** These selected public facts are not an anonymity guarantee; the
selection also does not permit person-level linkage. DOL's unfiltered
originals remain at the pinned source URLs for anyone who needs the full
column set.

### How the exclusion is enforced (build provenance)

- The database is built **fresh from the pinned source workbooks**, never by
  dropping columns from a previously published database file.
- Each workbook is exposed to DuckDB only through a **projection view** over
  `read_xlsx`; the typed tables are `CREATE TABLE ... AS SELECT` from those
  views. No table — temporary or persistent — ever materializes an excluded
  column, so excluded values cannot reach the output file (including its free
  pages).
- **GATE E / `tools/allowlist_audit.py`** asserts the final catalog holds
  exactly the allowed tables and columns (no views, sequences, macros or extra
  schemas).
- `tools/full_row_compare.py` additionally samples distinctive values from
  excluded workbook columns and scans every distributed file for them
  (reported as SHA-256 prefixes only, never printed): 0 hits.

## Validation gates

- **GATE A** — the pinned files match their recorded SHA-256 + byte sizes; each
  workbook contains exactly one worksheet (no residual pages). A re-download
  that hashes differently **stops the build** (the DOL endpoints are mutable).
- **GATE B** — control totals from the recovered release contract, all
  re-measured on the output tables: 20,741 applications (and distinct case
  numbers); 143,710 appendix appearances; positions requested/certified
  355,550 / 266,330 (equal to DOL's published Selected Statistics); 5,055
  applications without a certified-position count; decisions by fiscal quarter
  1,807 / 8,541 / 6,745 / 3,648; zero orphan appendix case numbers; 6,844
  cases without appendix rows; raw left join = 150,554 rows (recorded as a
  trap — never a position total); case-status distribution; contiguous
  `source_row` sequences.
- **GATE C** — the forestry sentinel: literal SOC codes kept distinct. The
  dotted `45-4011.00` sums to 15,345 certified positions (exactly DOL's
  published occupation-summary value); one application carries the bare
  `45-4011` with 35 positions. The build fails if the bare code disappears,
  changes count, or is normalized into the dotted code.
- **GATE D** — the xlsx date trap: with `all_varchar`, DuckDB's `read_xlsx`
  returns Excel date serials (`'46268'`). Every date column is gated by a
  digits-only regex, cast explicitly from the 1899-12-30 epoch, and sample
  cells are verified against the raw worksheet XML (located by header
  position, fetched by `source_row`).
- **GATE E** — catalog allowlist (above).
- **Independent full-cell comparison** (`tools/full_row_compare.py`) — every
  retained cell (20,741 × 21 + 143,710 × 9 = **1,728,951 source cells**,
  including NULLs and typed dates) is re-read with a second engine (openpyxl,
  which parses Excel dates itself and never sees the serial) and compared to
  the database keyed by `source_row` — which also proves ingestion order —
  plus per-row provenance checks: **0 mismatches**. Receipt:
  `evidence/full-row-comparison.json`.

## Grain and semantics

- Application-grain and appendix-grain stay in separate tables; nothing is
  joined, aggregated or deduplicated; equal projected rows would be kept.
- **Worker counts are declared positions (flow), not people.** Application
  totals are NULL for withdrawn/denied/rejected cases; Appendix A
  `total_workers` are per-worksite **appearances** of the application's
  positions. A raw left join repeats case counts per worksite row (150,554
  rows); aggregate the appendix per case before joining.
- Wages are IEEE DOUBLE exactly as stored by the workbook
  (e.g. `19.190000000000001`), not display-rounded.

## Build

```bash
python build_database.py --data-dir data/source --out data/h2b.duckdb \
    --validation-out evidence/validation.json
# or fetch the pinned files first (plain requests; dol.gov 403s browser UAs;
# any hash drift stops the build)
python build_database.py --download --data-dir data/source
# independent second-engine verification + excluded-value scan (openpyxl)
python tools/full_row_compare.py --db data/h2b.duckdb \
    --disclosure data/source/H-2B_Disclosure_Data_FY2026_Q4.xlsx \
    --appendix-a data/source/H-2B_Appendix_A_FY2026_Q4.xlsx \
    --scan-file DICTIONARY.md --out evidence/full-row-comparison.json
# catalog allowlist audit
python tools/allowlist_audit.py --db data/h2b.duckdb --out evidence/allowlist-audit.json
```

Requires `duckdb` (>= 1.2, for `read_xlsx`), `requests`, `openpyxl` (verifier
only) and [`datapond-build`](https://github.com/datapond-db/datapond-build)
0.1.6.

## Query examples

```sql
ATTACH 'h2b.duckdb' AS db;
-- certified positions by state of primary worksite
SELECT worksite_state, sum(total_workers_certified) AS certified
FROM db.applications GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
-- appendix aggregated per case BEFORE joining (grain-safe)
SELECT a.case_number, a.total_workers_certified, w.n_worksites
FROM db.applications a
LEFT JOIN (SELECT case_number, count(*) AS n_worksites
           FROM db.appendix_a_worksites GROUP BY 1) w USING (case_number)
WHERE a.soc_code = '45-4011.00' LIMIT 10;
```

## Relationship to prior revisions and to `dol-visas`

Dataset revisions published before December 21, 2026 carried all 125
application columns plus Appendix C/D tables. This repository now builds the
scoped projection above; the earlier revisions remain available at their
pinned `/resolve/<revision>/` URLs on the Hugging Face repository (nothing is
erased), and queries against removed columns must either migrate to the
retained fields or pin the revision they were written against.

The registry's `dol-visas` database covers the **H-1B LCA and PERM**
disclosure programs (FY2015–FY2026, millions of rows). This database is the
**H-2B program only**, one edition, at application + appendix grain. They do
not overlap.

## License and citation

DOL OFLC disclosure data is a U.S. government work (public domain). Cite the
U.S. Department of Labor, Office of Foreign Labor Certification, H-2B
Disclosure Data FY2026, <https://www.dol.gov/agencies/eta/foreign-labor/performance>.
