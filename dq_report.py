"""Summarise the latest data-quality results as Markdown, for the monthly job and for humans.

    python dq_report.py                   # prints the report, writes dq_report.md
    python dq_report.py --github          # also sets GitHub Actions outputs (breach, month, title)

Never exits non-zero for a breach: breaches are findings, reported in an issue, not job failures.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb
import pandas as pd

DB = Path(os.environ.get("DQ_DUCKDB_PATH", "data/dq.duckdb"))


def load(db: Path) -> pd.DataFrame:
    con = duckdb.connect(str(db), read_only=True)
    df = con.execute("select * from fct_dq_scorecard").df()
    con.close()
    return df


def build_report(sc: pd.DataFrame) -> tuple[str, bool, str]:
    months = sc[sc["period"] != "All months"]
    latest = months.loc[months["is_latest_complete_month"], "period"]
    if latest.empty:
        return "Not enough months of data for a complete month yet.\n", False, ""
    month = latest.iloc[0]
    prev = sorted(p for p in months["period"].unique() if p < month)
    prev_month = prev[-1] if prev else None

    cur = months[months["period"] == month].set_index("rule_id")
    before = months[months["period"] == prev_month].set_index("rule_id") if prev_month else None
    overall = sc[sc["period"] == "All months"].set_index("rule_id").sort_index()

    breaches = cur[cur["status"] == "Breach"]
    lines = [
        f"# Data-quality report: {month}",
        "",
        (
            f"Latest complete month **{month}**: {int(cur['records_checked'].iloc[0]):,} sales checked, "
            f"**{len(breaches)} of {len(cur)} rules breach tolerance**. "
            "Later months are provisional (still being registered) and are not alerted on."
        ),
        "",
        "| Rule | Dimension | Failures | Failure rate | Tolerance | vs previous month | Status |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rule_id, r in cur.sort_index().iterrows():
        change = ""
        if before is not None and rule_id in before.index:
            d = r["failure_rate_pct"] - before.loc[rule_id, "failure_rate_pct"]
            change = f"{d:+.2f} pts"
        status = f"**{r['status']}**" if r["status"] == "Breach" else r["status"]
        lines.append(
            f"| {rule_id} {r['rule_name']} | {r['dimension']} | {int(r['failures']):,} | "
            f"{r['failure_rate_pct']:.2f}% | {r['tolerance_pct']:.1f}% | {change} | {status} |"
        )
    lines += [
        "",
        f"Whole period ({months['period'].min()} to {months['period'].max()}): "
        f"{int(overall['records_checked'].iloc[0]):,} sales; rules breaching overall: "
        + (", ".join(f"{i} ({overall.loc[i, 'failure_rate_pct']:.2f}%)" for i in overall.index
                     if overall.loc[i, "status"] == "Breach") or "none")
        + ".",
        "",
        "The records behind each failure are in `tableau_data/dq_failure_detail.csv` (job artifact).",
    ]
    return "\n".join(lines) + "\n", not breaches.empty, month


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", type=Path, default=DB)
    p.add_argument("--out", type=Path, default=Path("dq_report.md"))
    p.add_argument("--github", action="store_true")
    a = p.parse_args()
    report, breach, month = build_report(load(a.db))
    a.out.write_text(report)
    print(report)
    if a.github:
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"breach={'true' if breach else 'false'}\nmonth={month}\n")
            fh.write(f"title=Data-quality breach: {month}\n")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(report)


if __name__ == "__main__":
    main()
