# Building the report in Power BI (optional)

The published dashboard is built in Tableau from `tableau_data/`. The steps below build an equivalent
Power BI report from `powerbi_data/`, written by `python export_tables.py` after `dbt build` (see the main README).

## 1. Open Power BI in your browser

1. Go to **app.powerbi.com** and sign in with your **University of Nottingham account**. Personal emails
   (Gmail, Outlook.com) are not accepted. The free licence works in **My workspace**; you can't share
   reports with others, but you can build everything and take screenshots.
2. In **My workspace → Workspace settings → Power BI → General → Data model settings**, make sure
   **Users can edit data models in the Power BI service** is turned on.

If the university has blocked Power BI sign-up, see *Alternatives* at the end.

## 2. Load the three tables

1. **Create → Get data** (or **New item → Semantic model**) and choose **Text/CSV**.
   - If you can upload a local file, upload each CSV.
   - If only cloud locations are offered, put the three CSVs in your university **OneDrive** and connect
     to them from there.
2. In the Power Query editor, check column types before loading:
   - `transactions`: `transfer_date` → **Date**, `price` → **Whole number**, `dq_issue_count` → **Whole number**,
     everything else **Text** (keep `postcode` and `transaction_id` as text).
   - `dq_rules`: `tolerance_pct` → **Decimal number**.
   - `dq_failures`: both columns **Text**.
3. Name the tables exactly `transactions`, `dq_failures` and `dq_rules`, then load them.

## 3. Build the model

Open the semantic model and switch to **Model view**.

**Relationships** (drag one column onto the other):

| From (one side) | To (many side) | Direction |
| --- | --- | --- |
| `transactions[transaction_id]` | `dq_failures[transaction_id]` | Single |
| `dq_rules[rule_id]` | `dq_failures[rule_id]` | Single |
| `Date[Date]` | `transactions[transfer_date]` | Single |

Single direction matters: a rule filter must narrow the failures but not the number of records checked,
so failure rates use the right denominator.

**Date table** (New table):

```dax
Date =
ADDCOLUMNS (
    CALENDAR ( MIN ( transactions[transfer_date] ), MAX ( transactions[transfer_date] ) ),
    "Year", YEAR ( [Date] ),
    "Month start", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "Month", FORMAT ( [Date], "mmm yyyy" )
)
```

Create it before adding the `Date` relationship. Mark it as a date table if the option is offered, and set
`Month` to sort by `Month start`.

**Calculated columns on `dq_failures`** (for the drill-down table):

```dax
Rule = RELATED ( dq_rules[rule_name] )
Postcode = RELATED ( transactions[postcode] )
Street = RELATED ( transactions[street] )
Town = RELATED ( transactions[town] )
Price = RELATED ( transactions[price] )
Sale date = RELATED ( transactions[transfer_date] )
```

## 4. Measures

Create these on the `transactions` table (or a dedicated measures table). Format the rate measures as
percentages with 2 decimal places.

```dax
Records checked = COUNTROWS ( transactions )

Failures = COUNTROWS ( dq_failures )

Records with issues =
CALCULATE ( COUNTROWS ( transactions ), transactions[dq_issue_count] > 0 )

Clean record rate =
DIVIDE ( [Records checked] - [Records with issues], [Records checked] )

Failure rate = DIVIDE ( [Failures], [Records checked] )

Tolerance = DIVIDE ( SELECTEDVALUE ( dq_rules[tolerance_pct] ), 100 )

Status =
IF (
    HASONEVALUE ( dq_rules[rule_id] ),
    IF ( [Failure rate] > [Tolerance], "Breach", "Within tolerance" )
)

Rules breaching tolerance =
COUNTROWS ( FILTER ( VALUES ( dq_rules[rule_id] ), [Failure rate] > [Tolerance] ) )

Failure rate vs previous month =
VAR CurrentRate = [Failure rate]
VAR PreviousRate = CALCULATE ( [Failure rate], DATEADD ( 'Date'[Date], -1, MONTH ) )
RETURN IF ( NOT ISBLANK ( PreviousRate ), CurrentRate - PreviousRate )

Status colour = IF ( [Failure rate] > [Tolerance], "#B42318", "#2E7D32" )
```

`Failure rate` is per rule when sliced by rule. At dimension level (e.g. all three Completeness rules
together) it reads as *issues per record*.

## 5. Build the report

**Page 1: Overview**
- Cards: `Records checked`, `Clean record rate`, `Rules breaching tolerance`, `Failures`.
- Bar chart: `dq_rules[rule_name]` × `Failure rate`. Colour the bars with conditional formatting →
  *Field value* → `Status colour`.
- Table: `rule_id`, `rule_name`, `dimension`, `Failure rate`, `Tolerance`, `Status`.
- Slicers: `transactions[county]`, `transactions[property_type]`.

**Page 2: Trends**
- Line chart: `Date[Month start]` × `Failure rate`, legend `dq_rules[dimension]`.
- Matrix heatmap: rows `dq_rules[rule_name]`, columns `Date[Month]`, values `Failure rate`, with a
  background colour scale (conditional formatting). This shows when each issue started or stopped.
- Card or table: `Failure rate vs previous month`, to show whether each rule is improving.

**Page 3: Records to correct**
- Slicers: `dq_failures[Rule]`, `transactions[county]`.
- Bar chart: `transactions[town]` × `Records with issues` (top 10, using a Top N filter).
- Table from `dq_failures`: `transaction_id`, `Rule`, `Sale date`, `Postcode`, `Street`, `Town`, `Price`.
  This is the work list a data operations team would correct.

**Caveat to show on the report:** Land Registry says the two most recent months are incomplete because
registration lags the sale. Add a text box saying so, or a page filter excluding the last two months.

## Alternatives if the browser route is blocked

- **University PCs**: Power BI Desktop may be installed on university computers or remote desktops.
- **Windows virtual machine**: Power BI Desktop has supported Windows on ARM since the October 2025 release,
  so a free virtual machine (e.g. UTM) running Windows 11 on Apple Silicon can work. It needs plenty of memory
  and is slow on an 8 GB MacBook Air.

