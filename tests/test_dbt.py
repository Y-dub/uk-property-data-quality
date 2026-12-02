"""The dbt project against the original pandas engine (prepare_data.py).

dbt is built once per module on (1) the planted rows from test_prepare_data.py and (2) a few thousand
random rows built to hit edge cases. Both engines must flag exactly the same (sale, rule) pairs, and the
exported dashboard tables must match. Also checks the tolerance tests warn only for complete months.
"""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_prepare_data import EXPECTED, ROWS, row

import prepare_data as pdq

pytestmark = pytest.mark.skipif(shutil.which("dbt") is None, reason="dbt not installed")


def random_rows(n: int = 3000, seed: int = 0) -> list[str]:
    """Rows designed to stress the rules: case, spacing, blanks, odd prices, duplicate groups, 'Other'."""
    rng = random.Random(seed)
    postcodes = ["NG7 2RD", "ng1 1aa", "DE1 1AA", "LE11 3TU", "NG72RD", "", " NG5 1AA ", "N1 9GU", "NG10 1A",
                 "DE22 3XB", "NOTAPOSTCODE"]
    streets = ["HIGH STREET", "", "  ", "MAIN ROAD", "STATION ROAD"]
    paons = ["1", "12", "", "FLAT 3", "THE COTTAGE"]
    counties = ["CITY OF NOTTINGHAM", "NOTTINGHAMSHIRE", "DERBYSHIRE", "CITY OF DERBY", "LEICESTERSHIRE",
                "LEICESTER", "GREATER LONDON"]
    out = []
    for i in range(n):
        if out and rng.random() < 0.05:  # copy an earlier sale's address, date and price under a new ID
            src = rng.choice(out).split('","')
            src[0] = f'"{{DUP-{i}}}'
            out.append('","'.join(src))
            continue
        price = rng.choice([150, 9999, 10000, 185000, 240000, 5000000, 5000001, 9000000, 210000])
        month = rng.randint(1, 12)
        out.append(row(
            f"RAND-{i}", price, f"2025-{month:02d}-{rng.randint(1, 28):02d}", rng.choice(postcodes),
            ptype=rng.choice("DSTFO"), paon=rng.choice(paons), street=rng.choice(streets),
            county=rng.choice(counties), cat=rng.choice("AAAB"),
        ))
    return out


def build(tmp: Path, rows: list[str], extra_vars: dict | None = None) -> Path:
    (tmp / "pp-test.csv").write_text("\n".join(rows) + "\n")
    db = tmp / "dq.duckdb"
    vars_ = {"raw_glob": str(tmp / "pp-*.csv"), "as_of": "2025-12-31", **(extra_vars or {})}
    res = subprocess.run(
        ["dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt", "--vars", json.dumps(vars_)],
        cwd=ROOT, env={**os.environ, "DQ_DUCKDB_PATH": str(db)}, capture_output=True, text=True, check=False,
    )
    assert res.returncode == 0, res.stdout[-3000:]
    (tmp / "dbt_stdout.txt").write_text(res.stdout)
    return db


@pytest.fixture(scope="module")
def planted(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("planted")
    return tmp, build(tmp, ROWS)


@pytest.fixture(scope="module")
def randomised(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("random")
    rows = random_rows()
    return tmp, build(tmp, rows)


def failures_from_dbt(db: Path) -> set[tuple[str, str]]:
    con = duckdb.connect(str(db), read_only=True)
    pairs = set(map(tuple, con.execute("select transaction_id, rule_id from int_dq_failures").fetchall()))
    con.close()
    return pairs


def failures_from_pandas(csv: Path) -> set[tuple[str, str]]:
    df = pdq.load([csv], pdq.DEFAULT_COUNTIES)
    f = pdq.run_checks(df)
    return set(zip(f["transaction_id"], f["rule_id"], strict=True))


def test_dbt_flags_the_planted_rows(planted):
    _, db = planted
    got = failures_from_dbt(db)
    expected = {(tid, rule) for rule, ids in EXPECTED.items() for tid in ids}
    assert got == expected


@pytest.mark.parametrize("case", ["planted", "randomised"])
def test_dbt_and_pandas_flag_the_same_records(case, request):
    tmp, db = request.getfixturevalue(case)
    pandas_pairs = failures_from_pandas(tmp / "pp-test.csv")
    assert failures_from_dbt(db) == pandas_pairs
    if case == "randomised":  # make sure the random data actually exercised every rule
        assert {r for _, r in pandas_pairs} == set(EXPECTED)


def test_rules_seed_matches_python_catalogue():
    seed = pd.read_csv(ROOT / "dbt" / "seeds" / "dq_rules.csv")
    py = pd.DataFrame(pdq.RULES, columns=seed.columns)
    pd.testing.assert_frame_equal(seed, py, check_dtype=False)


def test_exported_tables_match_pandas_outputs(randomised, tmp_path):
    from export_tables import export

    tmp, db = randomised
    export(db, tmp_path / "tableau", tmp_path / "powerbi")
    df = pdq.load([tmp / "pp-test.csv"], pdq.DEFAULT_COUNTIES)
    tx, failures, rules = pdq.build_tables(df)
    monthly, detail = pdq.build_tableau_tables(tx, failures, rules)

    keys = ["month", "county", "property_type", "rule_id"]
    got = pd.read_csv(tmp_path / "tableau" / "dq_monthly.csv", parse_dates=["month"]).sort_values(keys)
    want = monthly.assign(month=pd.to_datetime(monthly["month"])).sort_values(keys)
    assert list(got.columns) == list(want.columns)
    pd.testing.assert_frame_equal(got.reset_index(drop=True), want.reset_index(drop=True), check_dtype=False)

    got_detail = pd.read_csv(tmp_path / "tableau" / "dq_failure_detail.csv", dtype=str, keep_default_na=False)
    assert list(got_detail.columns) == list(detail.columns)
    assert len(got_detail) == len(detail)

    got_tx = pd.read_csv(tmp_path / "powerbi" / "transactions.csv", dtype={"transaction_id": str})
    assert list(got_tx.columns) == list(tx.columns)
    merged = got_tx.merge(tx, on="transaction_id", suffixes=("_dbt", "_py"))
    assert len(merged) == len(tx)
    assert (merged["dq_issue_count_dbt"] == merged["dq_issue_count_py"]).all()
    assert (merged["property_type_dbt"] == merged["property_type_py"]).all()


def test_tolerance_tests_warn_only_for_the_latest_complete_month(planted):
    tmp, db = planted
    out = (tmp / "dbt_stdout.txt").read_text()
    # planted rows: R1-R5 in January (latest complete month), R6-R7 in March (provisional)
    for rule in ["R1", "R2", "R3", "R4", "R5"]:
        assert f"WARN 1 dq_{rule}_within_tolerance" in out
    for rule in ["R6", "R7"]:
        assert f"PASS dq_{rule}_within_tolerance" in out
    con = duckdb.connect(str(db), read_only=True)
    status = dict(con.execute("select period, max(status) from fct_dq_scorecard where rule_id = 'R6' group by 1")
                  .fetchall())
    con.close()
    assert status["2025-03"] == "Provisional"


def test_a_broken_feed_fails_the_build(tmp_path):
    bad = [r.replace('"T"', '"X"') for r in ROWS]  # unknown property type code
    (tmp_path / "pp-bad.csv").write_text("\n".join(bad) + "\n")
    res = subprocess.run(
        ["dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt",
         "--vars", json.dumps({"raw_glob": str(tmp_path / "pp-*.csv"), "as_of": "2025-12-31"})],
        cwd=ROOT, env={**os.environ, "DQ_DUCKDB_PATH": str(tmp_path / "dq.duckdb")}, capture_output=True, text=True, check=False,
    )
    assert res.returncode != 0
    assert "accepted_values_stg_price_paid_property_type_code" in res.stdout


def test_report_flags_breaches_in_the_latest_complete_month(planted):
    from dq_report import build_report, load

    _, db = planted
    report, breach, month = build_report(load(db))
    assert month == "2025-01"
    assert breach
    assert "5 of 7 rules breach tolerance" in report
    assert "| R6 Suspected duplicate |" in report
