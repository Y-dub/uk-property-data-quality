"""Export the dbt marts to the CSV files the dashboards read.

    python export_tables.py                       # reads data/dq.duckdb
    python export_tables.py --db path --tableau-out tableau_data --powerbi-out powerbi_data

Same files and columns as prepare_data.py wrote before, plus dq_scorecard.csv, so the published
Tableau workbook keeps working: point its data sources at the new files.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb

DB = Path(os.environ.get("DQ_DUCKDB_PATH", "data/dq.duckdb"))

TABLEAU = {
    "dq_monthly.csv": """
        select month, county, property_type, records_checked, records_with_issues, rule_id, failures,
               rule_name, dimension, tolerance_pct
        from fct_dq_monthly order by month, county, property_type, rule_id""",
    "dq_failure_detail.csv": "select * from fct_dq_failures order by rule_id, transaction_id",
    "dq_rules.csv": "select * from dq_rules order by rule_id",
    "dq_scorecard.csv": "select * exclude (month) from fct_dq_scorecard order by period, rule_id",
}
POWERBI = {
    "transactions.csv": "select * from dim_transactions order by transaction_id",
    "dq_failures.csv": "select transaction_id, rule_id from int_dq_failures order by rule_id, transaction_id",
    "dq_rules.csv": "select * from dq_rules order by rule_id",
}


def export(db: Path, tableau_out: Path | None, powerbi_out: Path | None) -> None:
    con = duckdb.connect(str(db), read_only=True)
    for out, queries in ((tableau_out, TABLEAU), (powerbi_out, POWERBI)):
        if out is None:
            continue
        out.mkdir(parents=True, exist_ok=True)
        for name, sql in queries.items():
            con.execute(sql).df().to_csv(out / name, index=False)
        print(f"Wrote {', '.join(queries)} to {out}/")
    con.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", type=Path, default=DB)
    p.add_argument("--tableau-out", type=Path, default=Path("tableau_data"))
    p.add_argument("--powerbi-out", type=Path, default=Path("powerbi_data"))
    a = p.parse_args()
    if not a.db.exists():
        raise SystemExit(f"{a.db} not found: run `dbt build --project-dir dbt --profiles-dir dbt` first")
    export(a.db, a.tableau_out, a.powerbi_out)


if __name__ == "__main__":
    main()
