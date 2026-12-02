# UK Property Sales: Data Quality Monitor

A data-quality monitor for HM Land Registry Price Paid Data in the East Midlands (Nottinghamshire,
Derbyshire, Leicestershire and their cities). Seven rules check every recorded sale for completeness,
validity, uniqueness and consistency.

- The rules run as a **dbt project on DuckDB**, where they are **tested data-quality checks with
  tolerances**.
- A **monthly GitHub Action** downloads the latest Land Registry release, runs them, and **opens an issue**
  when a rule breaches its tolerance.
- A three-page **Tableau dashboard** tracks each rule against its tolerance, shows trends month by month,
  and drills down to the individual records that need correcting.

**Live dashboard:** [Land Registry data quality monitor on Tableau Public](https://public.tableau.com/app/profile/yash.dubey7502/viz/LandRegistrydataqualitymonitor/Scorecard)

![Rule scorecard](docs/scorecard.png)

## Results (2024–2025)

102,033 transactions checked; 98.87% of records pass every rule; 1,209 rule failures in total.
**1 of 7 rules breaches its tolerance.**

| Rule | Dimension | Failure rate | Tolerance | Failures | Status |
| --- | --- | --- | --- | --- | --- |
| R4 Street missing | Completeness | 0.40% | 1.0% | 405 | Within |
| R6 Suspected duplicate | Uniqueness | 0.34% | 0.1% | 348 | **Breach** |
| R5 Price outside expected range | Validity | 0.26% | 1.0% | 269 | Within |
| R1 Postcode missing | Completeness | 0.18% | 0.5% | 187 | Within |
| R2 Postcode invalid format | Validity | 0.00% | 0.1% | 0 | Within |
| R3 House number/name missing | Completeness | 0.00% | 0.1% | 0 | Within |
| R7 Property type inconsistent with category | Consistency | 0.00% | 0.1% | 0 | Within |

**Findings**

- **Duplicates breach tolerance every month,** at 0.2–0.5% against a 0.1% target. The worst month is
  April 2025 at 1.21%, twelve times the tolerance. Drilling into that month, 20 of its 28 flagged records
  are in Worksop, almost all flats at one development sold on 4 April 2025 as Category B (additional
  price paid) entries: a bulk transaction that appears to have been lodged twice.
- **Missing postcodes are mostly legitimate.** Nearly all R1 failures are Category B sales of plots,
  garages and land, which often have no postcode. The next step would be to scope R1 to Category A sales
  or give Category B its own tolerance, rather than sending these records for correction.

![Trends](docs/trends.png)
![Records to correct](docs/records_to_correct.png)

## Data quality rules

| Rule | Dimension | Check | Tolerance |
| --- | --- | --- | --- |
| R1 | Completeness | Postcode is blank | 0.5% |
| R2 | Validity | Postcode present but not a valid UK postcode format | 0.1% |
| R3 | Completeness | House number/name (PAON) is blank | 0.1% |
| R4 | Completeness | Street is blank | 1.0% |
| R5 | Validity | Price below £10,000 or above £5,000,000 (flag for review) | 1.0% |
| R6 | Uniqueness | Same address, date and price as another sale with a different ID | 0.1% |
| R7 | Consistency | Property type "Other" recorded as a standard (Category A) sale | 0.1% |

Tolerances are illustrative targets set for this project, not Land Registry standards. R7 follows Land
Registry's own definitions: "Other" property types belong to Category B (additional price paid entries).
The catalogue lives in one file, `dbt/seeds/dq_rules.csv`: changing a tolerance there changes the
tests, the scorecard and the dashboard.

## How it works

```
Land Registry ──► download_data.py ──► dbt build (DuckDB) ─────────────► export_tables.py ──► Tableau
pp-YYYY.csv        (monthly job)        staging    integrity tests: FAIL      tableau_data/
                                        rules      R1–R7 as SQL               powerbi_data/
                                        marts      tolerance tests: WARN
                                                        │
                                                        └──► dq_report.py ──► job summary + GitHub issue
```

### Two kinds of test, on purpose

| | Integrity tests | Data-quality tests |
| --- | --- | --- |
| **What** | Unique transaction IDs, parseable dates, known property-type / tenure / category / status codes, file not empty, totals reconcile | The seven rules against their tolerances, in the latest complete month |
| **Means** | The feed or its format has changed; nothing downstream can be trusted | The data has a problem someone should correct |
| **On failure** | `dbt build` fails, the job goes red | Warning; scorecard status "Breach"; issue opened |

A breach is a finding to report, not a broken pipeline. Failing the build every month because
duplicates are above 0.1% would train everyone to ignore the alert.

**Provisional months are never alerted on.** Land Registry says the latest two months are incomplete,
because registration lags the sale, so the scorecard marks them Provisional. The tolerance tests look
only at the latest *complete* month.

### dbt models

```
dbt/seeds/dq_rules.csv                  rule catalogue: dimension, description, tolerance
dbt/models/staging/stg_price_paid       yearly files read directly (no header), area filter, typed
dbt/models/intermediate/int_dq_failures one row per (sale, rule) failed: the seven rules in SQL
dbt/models/marts/dim_transactions       one row per sale, labels, issue count
dbt/models/marts/fct_dq_failures        the correction work list
dbt/models/marts/fct_dq_monthly         month × county × property type × rule (Tableau's main source)
dbt/models/marts/fct_dq_scorecard       rate, tolerance and status per rule, per month and overall
dbt/tests/                              within_tolerance (generic, one per rule), reconciliation,
                                        freshness, min_row_count, unique_combination
```

### The monthly job

`.github/workflows/monitor.yml` runs on the 3rd of each month. Land Registry publishes on the 20th
working day, so the previous month's release is out by then. The job:

1. Downloads the previous and current year's files. The current year's file is republished every month.
2. Runs `dbt build`.
3. Writes the report to the job summary.
4. Uploads the dashboard tables as an artifact.
5. If a rule breaches tolerance, opens an issue titled *Data-quality breach: YYYY-MM*, or comments on it
   if it is already open.

It can also be started by hand for chosen years.

### How the dbt version is checked

The rules were first written in pandas (`prepare_data.py`), which is kept as an independent second
implementation. `tests/test_dbt.py` builds the dbt project on two inputs:
- one planted failure per rule
- 3,000 random rows built to hit the edge cases: lower-case and padded postcodes, blank streets, prices
  exactly on the limits, duplicate groups and "Other" property types

It checks that **dbt and pandas flag exactly the same (sale, rule) pairs** and that the exported
dashboard tables match column for column. Further tests check that:
- the tolerance tests warn only for the latest complete month
- a corrupted feed (an unknown property-type code) fails the build

CI runs all of it on every push.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python download_data.py --years 2024 2025            # ~290 MB into data/
dbt build --project-dir dbt --profiles-dir dbt --vars '{as_of: 2025-12-31}'
python dq_report.py                                  # scorecard for the latest complete month
python export_tables.py                              # tableau_data/ and powerbi_data/
pytest -q
```

Run dbt from the repo root. `as_of` is only needed when checking past years: without it, the freshness
test warns that the newest sale is old.

To change the area, pass `--vars '{counties: [NOTTINGHAM, DERBY]}'` (substring match on county).

**Tableau:** the workbook reads `tableau_data/dq_monthly.csv`, `dq_failure_detail.csv` and `dq_rules.csv`,
which have the same columns as before. `dq_scorecard.csv` is new: it has each rule's status per month,
for a scorecard that no longer needs its own tolerance logic. To build the same report in Power BI, see
[`docs/powerbi_guide.md`](docs/powerbi_guide.md).

## Repository

| Path | What it is |
| --- | --- |
| `dbt/` | dbt project: seeds, models, generic and singular tests |
| `download_data.py` | Downloads yearly Price Paid files |
| `dq_report.py` | Markdown report for the latest complete month; sets GitHub Actions outputs |
| `export_tables.py` | Writes the Tableau and Power BI tables from the dbt marts |
| `prepare_data.py` | The original pandas rules engine, kept as a cross-check for the dbt version |
| `tests/` | pandas engine tests; dbt vs pandas equality, alerting and broken-feed tests |
| `.github/workflows/` | `ci.yml` (tests on every push), `monitor.yml` (monthly run) |
| `docs/powerbi_guide.md` | Step-by-step Power BI build (model, DAX measures, pages) |

## Data and licence

Contains HM Land Registry data © Crown copyright and database right 2026. Licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
