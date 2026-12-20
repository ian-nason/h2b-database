# DOL H-2B Disclosure Database (FY2026 Q4) Data Dictionary

## appendix_a_worksites

Appendix A: one row per additional worksite/crew entry (place of employment, dates of need, wage range, per-worksite TOTAL_WORKERS = appearances of the application's positions, not additional people)

Rows: 143,710

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-25184-149902 | applications.case_number |
| worksite_city | VARCHAR | 0.0% |  4101 N 4th Ave, Sioux Falls |  |
| worksite_state | VARCHAR | 0.0% | ALABAMA |  |
| worksite_county | VARCHAR | 0.0% | ABBEVILLE COUNTY |  |
| msa_name_oes_area_title | VARCHAR | 0.0% |  North Port–Bradenton–Sarasota |  |
| additional_employment_information | VARCHAR | 45.2% |     Pond sites within Cherokee County as needed for pond maintenance and serv... |  |
| crew_id | VARCHAR | 57.8% | 0 |  |
| total_workers | BIGINT | 52.1% | 0 |  |
| begin_date | DATE | 34.3% | 2025-09-30 |  |
| end_date | DATE | 34.2% | 2025-10-01 |  |
| basic_wage_rate_from | DOUBLE | 34.0% | 10.18 |  |
| basic_wage_rate_to | DOUBLE | 44.0% | 10.18 |  |
| per | VARCHAR | 0.6% | Bi-Weekly |  |

## appendix_c_recruiters

Appendix C: one row per foreign labor recruiter/agent disclosed per application

Rows: 178,394

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-25184-149902 | applications.case_number |
| recruiter_last_name | VARCHAR | 0.0% |  Espicio Sebastian |  |
| recruiter_first_name | VARCHAR | 0.0% | 	Blanca	 |  |
| recruiter_middle_name | VARCHAR | 66.7% |  Estefania |  |
| recruiter_employer_name | VARCHAR | 0.0% | 360 Agency Middle East FZ LLC |  |
| recruiter_employer_city | VARCHAR | 0.0% | APASEO EL ALTO |  |
| recruiter_employer_state | VARCHAR | 0.0% | ARIZONA |  |
| recruiter_employer_postal_code | VARCHAR | 0.4% |   |  |
| recruiter_employer_country | VARCHAR | 0.0% | ARGENTINA |  |
| recruiter_employer_province | VARCHAR | 41.4% |  Honduras |  |

## appendix_d_employer_clients

Appendix D: one row per employer-client disclosed by job contractors per application

Rows: 69

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-25309-377260 | applications.case_number |
| employer_client_legal_business_name | VARCHAR | 0.0% | AG Express LLC |  |
| employer_client_trade_name_dba | VARCHAR | 66.7% | 9 CRAFT KITCHEN AND BAR |  |
| employer_client_address1 | VARCHAR | 0.0% | 10 MT. PLEASANT ROAD |  |
| employer_client_address2 | VARCHAR | 89.9% | 114 |  |
| employer_client_city | VARCHAR | 0.0% | ASTON |  |
| employer_client_state | VARCHAR | 0.0% | ALASKA |  |
| employer_client_postal_code | VARCHAR | 0.0% | 02568 |  |
| employer_client_country | VARCHAR | 0.0% | UNITED STATES OF AMERICA |  |
| employer_client_province | VARCHAR | 95.7% | Grant |  |
| employer_client_phone | VARCHAR | 0.0% | 12072768221 |  |
| employer_client_phone_ext | VARCHAR | 98.6% | 2 |  |
| employer_client_fein | VARCHAR | 0.0% | 01-0373649 |  |
| employer_client_naics_code | VARCHAR | 0.0% | 236210 |  |
| employer_client_poc_last_name | VARCHAR | 0.0% | Aleman |  |
| employer_client_poc_first_name | VARCHAR | 0.0% | Aditya |  |
| employer_client_poc_middle_name | VARCHAR | 69.6% | A |  |
| employer_client_poc_job_title | VARCHAR | 0.0% | Admission |  |
| employer_client_poc_address1 | VARCHAR | 0.0% | 10 MT PLEASANT ROAD |  |
| employer_client_poc_address2 | VARCHAR | 91.3% | 114 |  |
| employer_client_poc_city | VARCHAR | 0.0% | ASTON |  |
| employer_client_poc_state | VARCHAR | 0.0% | ALASKA |  |
| employer_client_poc_postal_code | VARCHAR | 0.0% | 02539 |  |
| employer_client_poc_country | VARCHAR | 0.0% | UNITED STATES OF AMERICA |  |
| employer_client_poc_province | VARCHAR | 92.8% | Dallas |  |
| employer_client_poc_phone | VARCHAR | 0.0% | 12072768221 |  |
| employer_client_poc_phone_ext | VARCHAR | 98.6% | 2 |  |
| employer_client_poc_business_email | VARCHAR | 0.0% | 7elevenstore37121@gmail.com |  |

## applications

One row per H-2B application (ETA-9142B) in the FY2026 Q4 disclosure file: status, dates, employer, job, wage, worksite, representation and attachment-flag columns; positions requested/certified are declared on the application and NULL where no determination issued a count (withdrawn/denied/rejected)

Rows: 20,741

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| case_number | VARCHAR | 0.0% | H-400-23336-539003 | applications.case_number |
| case_status | VARCHAR | 0.0% | Determination Issued - Certification |  |
| received_date | DATE | 0.0% | 2023-12-02 |  |
| decision_date | DATE | 0.0% | 2025-11-03 |  |
| cap_subject_workers | BIGINT | 0.0% | 0 |  |
| cap_exempt_workers | BIGINT | 0.0% | 0 |  |
| job_title | VARCHAR | 0.0% |   Landscape Laborers |  |
| soc_code | VARCHAR | 0.0% |  |  |
| soc_title | VARCHAR | 0.0% |  Landscaping and Groundskeeping Workers |  |
| total_workers_requested | BIGINT | 0.0% | 1 |  |
| total_workers_certified | BIGINT | 24.4% | 1 |  |
| requested_begin_date | DATE | 0.0% | 2024-03-01 |  |
| requested_end_date | DATE | 0.0% | 2024-12-15 |  |
| employment_begin_date | DATE | 24.4% | 2025-10-01 |  |
| employment_end_date | DATE | 24.4% | 2025-11-30 |  |
| nature_of_temporary_need | VARCHAR | 0.0% | Intermittent |  |
| employer_name | VARCHAR | 0.0% |  CAMDEL CORPORATION |  |
| trade_name_dba | VARCHAR | 68.6% |   |  |
| employer_address1 | VARCHAR | 0.0% |  100 Cloister Drive |  |
| employer_address2 | VARCHAR | 78.4% |   |  |
| employer_city | VARCHAR | 0.0% |  Ignacio |  |
| employer_state | VARCHAR | 0.0% | AK |  |
| employer_postal_code | VARCHAR | 0.0% | 00680 |  |
| employer_country | VARCHAR | 0.0% | CANADA |  |
| employer_province | VARCHAR | 95.7% | 34145 |  |
| employer_phone | VARCHAR | 0.0% | (401) 466-2421 |  |
| employer_phone_ext | VARCHAR | 96.7% | 0 |  |
| employer_fein | VARCHAR | 0.0% |  |  |
| naics_code | VARCHAR | 0.0% | 11115 |  |
| employer_poc_last_name | VARCHAR | 0.0% |  DeGeest |  |
| employer_poc_first_name | VARCHAR | 0.0% |  Colby |  |
| employer_poc_middle_name | VARCHAR | 70.4% |  A. |  |
| employer_poc_job_title | VARCHAR | 0.0% |  COO |  |
| employer_poc_address1 | VARCHAR | 0.0% |   84204 545th Avenue |  |
| employer_poc_address2 | VARCHAR | 77.5% |  P O Box 30, Cody, WY 82414 |  |
| employer_poc_city | VARCHAR | 0.0% |  Boca Raton |  |
| employer_poc_state | VARCHAR | 0.0% | AK |  |
| employer_poc_postal_code | VARCHAR | 0.0% | 00680 |  |
| employer_poc_country | VARCHAR | 0.0% | CANADA |  |
| employer_poc_province | VARCHAR | 98.0% | "N/A" |  |
| employer_poc_phone | VARCHAR | 0.0% | (401) 466-2421 |  |
| employer_poc_phone_ext | VARCHAR | 96.0% | 0 |  |
| employer_poc_email | VARCHAR | 0.0% |  Apiskura88@gmail.com  |  |
| type_of_representation | VARCHAR | 5.5% | Agent |  |
| attorney_agent_last_name | VARCHAR | 5.5% | AKALAN |  |
| attorney_agent_first_name | VARCHAR | 5.5% | ABDALLAH |  |
| attorney_agent_middle_name | VARCHAR | 46.7% | A |  |
| attorney_agent_address1 | VARCHAR | 5.5% | #234, 998 S Main Street |  |
| attorney_agent_address2 | VARCHAR | 47.6% |  4th Floor |  |
| attorney_agent_city | VARCHAR | 5.5% | 14850 |  |
| attorney_agent_state | VARCHAR | 5.5% | AK |  |
| attorney_agent_postal_code | VARCHAR | 0.0% |  |  |
| attorney_agent_country | VARCHAR | 5.5% | UNITED STATES OF AMERICA |  |
| attorney_agent_province | VARCHAR | 92.6% | "N/A" |  |
| attorney_agent_phone | VARCHAR | 5.5% | (216) 312-4700 |  |
| attorney_agent_phone_ext | VARCHAR | 91.7% | 0 |  |
| attorney_agent_email_address | VARCHAR | 5.5% | AARON@PESUSA.COM |  |
| lawfirm_name_business_name | VARCHAR | 5.5% | 3A Immigration Law LLC DBA Wyngaard Law |  |
| lawfirm_business_fein | VARCHAR | 5.5% | 01-0753696 |  |
| state_of_highest_court | VARCHAR | 58.4% | AK |  |
| name_of_highest_state_court | VARCHAR | 58.8% | (561) 738-4903 |  |
| agent_agreement_attached | VARCHAR | 0.0% | N |  |
| agent_mspa_attached | VARCHAR | 46.7% | N |  |
| job_order_to_swa | VARCHAR | 0.0% | N |  |
| swa_state | VARCHAR | 0.0% | AK |  |
| job_order_submit_date | TIMESTAMP | 0.0% | 2023-11-30 19:00:00 |  |
| anticipated_number_of_hours | DOUBLE | 0.0% | 168.0 |  |
| sunday_hours | VARCHAR | 0.0% | 0 |  |
| monday_hours | VARCHAR | 0.0% | 0 |  |
| tuesday_hours | VARCHAR | 0.0% | 0 |  |
| wednesday_hours | VARCHAR | 0.0% | 0 |  |
| thursday_hours | VARCHAR | 0.0% | 0 |  |
| friday_hours | VARCHAR | 0.0% | 0 |  |
| saturday_hours | VARCHAR | 0.0% | 0 |  |
| hourly_schedule_begin | VARCHAR | 0.0% | 10:00 AM |  |
| hourly_schedule_end | VARCHAR | 0.0% | 10:00 AM |  |
| education_level | VARCHAR | 0.0% | Associate's |  |
| training_months | BIGINT | 0.0% | 0 |  |
| work_experience_months | BIGINT | 0.0% | 0 |  |
| supervise_other_emp | VARCHAR | 0.0% | N |  |
| supervise_how_many | BIGINT | 98.2% | 0 |  |
| special_requirements | VARCHAR | 0.0% | 	Ability to lead both by example and direction in a fast paced environment. E... |  |
| worksite_address1 | VARCHAR | 0.0% |  1000 S. Frontage Road W |  |
| worksite_address2 | VARCHAR | 88.9% |  Suite 220 |  |
| worksite_city | VARCHAR | 0.0% |  Awendaw |  |
| worksite_state | VARCHAR | 0.0% | AK |  |
| worksite_postal_code | VARCHAR | 0.0% | 00000 |  |
| worksite_county | VARCHAR | 0.0% | ACADIA PARISH |  |
| msa_name_oes_area_title | VARCHAR | 0.0% | Abilene, TX |  |
| basic_wage_rate_from | DOUBLE | 0.0% | 0.0 |  |
| basic_wage_rate_to | DOUBLE | 27.9% | 1.0 |  |
| per | VARCHAR | 0.1% | Bi-Weekly |  |
| overtime_available | VARCHAR | 0.0% | N |  |
| overtime_rate_from | DOUBLE | 7.8% | 0.0 |  |
| overtime_rate_to | DOUBLE | 34.4% | 0.0 |  |
| additional_wage_conditions | VARCHAR | 21.2% |  For tip-eligible roles, compensation is $12 USD per hour + tips. |  |
| 1st_pwd_case_number | VARCHAR | 0.0% |  P-400-25192-168792 |  |
| 2nd_pwd_case_number | VARCHAR | 99.5% | P-400-25160-070155 |  |
| 3rd_pwd_case_number | VARCHAR | 99.8% | P-400-25218-224850 |  |
| emergency_filing_pwd_attached | VARCHAR | 0.0% | N |  |
| other_worksite_location | VARCHAR | 0.0% | N |  |
| appendix_a_attached | VARCHAR | 0.0% | N |  |
| daily_transportation | VARCHAR | 0.0% | N/A |  |
| on_the_job_training_available | VARCHAR | 0.0% | N/A |  |
| emp_provided_tools_equipment | VARCHAR | 0.0% | N/A |  |
| board_lodging_other_facilities | VARCHAR | 0.0% | N/A |  |
| deductions_from_pay | VARCHAR | 0.0% |  At Employer’s sole discretion: possible cash advances (if applicable/request... |  |
| phone_to_apply | VARCHAR | 0.0% |  |  |
| email_to_apply | VARCHAR | 0.0% | 01Greenmountainsllc@gmail.com |  |
| website_to_apply | VARCHAR | 0.0% | ALABAMAWORKS.ALABAMA.GOV |  |
| type_of_employer | VARCHAR | 0.0% | Individual Employer |  |
| emp_mspa_attached | VARCHAR | 0.0% | N |  |
| appendix_d_completed | VARCHAR | 0.0% | N |  |
| job_contract_exists | VARCHAR | 0.0% | N |  |
| foreign_labor_recruiter | VARCHAR | 0.0% | N |  |
| agreements_attached | VARCHAR | 0.0% | N |  |
| appendix_c_attached | VARCHAR | 0.0% | N |  |
| employer_appendix_b_attached | VARCHAR | 0.0% | N |  |
| emp_client_appendix_b_attached | VARCHAR | 0.0% | N |  |
| preparer_last_name | VARCHAR | 88.5% | AJAYI |  |
| preparer_first_name | VARCHAR | 88.5% | ALI |  |
| preparer_middle_initial | VARCHAR | 96.5% | A |  |
| preparer_fein | VARCHAR | 88.5% | 01-0000000 |  |
| preparer_business_name | VARCHAR | 88.5% | 93-2389478 |  |
| preparer_email | VARCHAR | 88.5% | 2019locos@gmail.com |  |

## sources

Provenance: the four parsed FY2026 Q4 workbooks plus five companion controls (record layouts, Selected Statistics) with URL, SHA-256, bytes, Last-Modified and retrieval date

Rows: 9

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| file_name | VARCHAR | 0.0% | H-2B_Appendix_A_FY2026_Q4.xlsx |  |
| role | VARCHAR | 0.0% | control |  |
| db_table | VARCHAR | 55.6% | appendix_a_worksites |  |
| url | VARCHAR | 0.0% | https://www.dol.gov/media/H-2B_Disclosure_Data_FY2026_Q4.xlsx |  |
| sha256 | VARCHAR | 0.0% | 205ea191adb17e042869ecdb526b88975ff0bdf29cc701ffb5707e89559641ea |  |
| bytes | BIGINT | 0.0% | 177084 |  |
| last_modified | VARCHAR | 0.0% | Thu, 12 Nov 2026 14:07:17 GMT |  |
| retrieved | DATE | 0.0% | 2026-12-20 |  |
| edition | VARCHAR | 0.0% | H-2B disclosure data, FY2026 Q4 (full fiscal year 2026; files posted 2026-11-12) |  |
