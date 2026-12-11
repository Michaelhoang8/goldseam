"""Landing: copy each day's raw file into data/landing untouched.

The landing zone is the pipeline's record of exactly what arrived. Files are
never edited here; everything downstream reads from these copies.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LANDING = DATA / "landing"

REPO = "https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data"
DAILY_URL = REPO + "/csse_covid_19_daily_reports/{name}"
REFERENCE = {
    "time_series_confirmed.csv": REPO + "/csse_covid_19_time_series/time_series_covid19_confirmed_global.csv",
    "time_series_deaths.csv": REPO + "/csse_covid_19_time_series/time_series_covid19_deaths_global.csv",
    "uid_lookup.csv": REPO + "/UID_ISO_FIPS_LookUp_Table.csv",
}
FIRST_DAY = dt.date(2020, 1, 22)
LAST_DAY = dt.date(2023, 3, 9)


def file_name(day: dt.date) -> str:
    return day.strftime("%m-%d-%Y") + ".csv"


def days(first: dt.date = FIRST_DAY, last: dt.date = LAST_DAY):
    d = first
    while d <= last:
        yield d
        d += dt.timedelta(days=1)


def _fetch(url: str, dest: Path) -> Path:
    tmp = dest.with_suffix(".part")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            tmp.replace(dest)
            return dest
        except OSError:
            if attempt == 3:
                raise
    return dest


def land(through: dt.date = LAST_DAY, source: Path | None = None, refresh: bool = False) -> list[Path]:
    """Land every daily file up to `through`, from `source` if given, else from GitHub."""
    (LANDING / "daily").mkdir(parents=True, exist_ok=True)
    (LANDING / "reference").mkdir(parents=True, exist_ok=True)
    jobs = []
    for d in days(FIRST_DAY, through):
        name = file_name(d)
        dest = LANDING / "daily" / name
        if dest.exists() and not refresh:
            continue
        if source:
            src = source / "daily" / name
            if src.exists():
                shutil.copyfile(src, dest)
        else:
            jobs.append((DAILY_URL.format(name=name), dest))
    for name, url in REFERENCE.items():
        dest = LANDING / "reference" / name
        if dest.exists() and not refresh:
            continue
        if source and (source / "reference" / name).exists():
            shutil.copyfile(source / "reference" / name, dest)
        else:
            jobs.append((url, dest))
    with cf.ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda j: _fetch(*j), jobs))
    return sorted((LANDING / "daily").glob("*.csv"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--through", type=dt.date.fromisoformat, default=LAST_DAY)
    p.add_argument("--source", type=Path, help="folder with daily/ and reference/ to copy from instead of downloading")
    p.add_argument("--refresh", action="store_true", help="land files again even if already present")
    a = p.parse_args(argv)
    files = land(a.through, a.source, a.refresh)
    print(f"landed {len(files)} daily files", file=sys.stderr)


if __name__ == "__main__":
    main()
