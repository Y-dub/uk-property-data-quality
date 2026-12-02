"""Download yearly Price Paid Data files into data/.

    python download_data.py                  # previous and current year (what the monthly job uses)
    python download_data.py --years 2024 2025

The current year's file is republished every month with the latest release.
Contains HM Land Registry data © Crown copyright and database right. Open Government Licence v3.0.
"""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://price-paid-data.publicdata.landregistry.gov.uk/pp-{year}.csv"
DATA = Path(__file__).parent / "data"


def download(year: int, out_dir: Path = DATA) -> Path:
    out_dir.mkdir(exist_ok=True)
    target = out_dir / f"pp-{year}.csv"
    tmp = target.with_suffix(".part")
    with urllib.request.urlopen(URL.format(year=year), timeout=120) as resp, tmp.open("wb") as fh:
        shutil.copyfileobj(resp, fh, length=1 << 20)
    tmp.replace(target)  # never leave a half-written file where dbt would read it
    print(f"Saved {target} ({target.stat().st_size / 1e6:.0f} MB)")
    return target


def main() -> None:
    this_year = dt.date.today().year
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--years", nargs="+", type=int, default=[this_year - 1, this_year])
    a = p.parse_args()
    saved = []
    for year in a.years:
        try:
            saved.append(download(year))
        except urllib.error.HTTPError as err:
            # Early in January the new year's file may not exist yet: skip it, but only that case.
            if err.code == 404 and year == this_year:
                print(f"pp-{year}.csv is not published yet; skipping")
                continue
            raise
    if not saved:
        raise SystemExit("No files downloaded")


if __name__ == "__main__":
    main()
