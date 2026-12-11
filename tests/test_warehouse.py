"""Facts about the real data that the finished warehouse must show.
Skipped until the pipeline has run (python -m goldseam.run)."""
import json
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "warehouse.duckdb"
SITE = ROOT / "site" / "data"

pytestmark = pytest.mark.skipif(not DB.exists(), reason="run the pipeline first")


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchall()[0][0]


def test_every_file_landed_once(con):
    assert one(con, "select count(*) from raw.landing_manifest") == 1143
    assert one(con, "select count(*) from raw.daily_reports") == 4_287_473


def test_five_layouts_in_date_order(con):
    got = con.execute("select schema_version, first_day::varchar from audit.audit_schema_versions").fetchall()
    assert got == [("v1", "2020-01-22"), ("v2", "2020-03-01"), ("v3", "2020-03-22"), ("v4", "2020-05-29"), ("v5", "2020-11-09")]


def test_early_files_were_rewritten_after_the_fact(con):
    # The file for 22 January 2020 lists the 2022 Winter Olympics: it was regenerated later.
    assert one(con, "select count(*) from raw.daily_reports where report_date='2020-01-22' and country_region='Winter Olympics 2022'") == 1


def test_mainland_china_is_china(con):
    assert one(con, "select count(*) from marts.fct_country_daily where country='Mainland China'") == 0
    assert one(con, "select confirmed from marts.fct_country_daily where country='China' and report_date='2020-02-01'") > 10_000


def test_us_city_rows_retire_when_states_begin(con):
    # Before 10 March 2020 the US was reported city by city; after, state by state.
    assert one(con, "select places from marts.fct_country_daily where country='US' and report_date='2020-03-09'") > 100
    assert one(con, "select places from marts.fct_country_daily where country='US' and report_date='2020-03-10'") < 60


def test_world_total_on_the_last_day(con):
    total = one(con, "select sum(confirmed) from marts.fct_country_daily where report_date='2023-03-09'")
    assert 676_000_000 < total < 677_000_000


def test_exported_console_data(con):
    doc = json.loads((SITE / "goldseam.json").read_text())
    s = doc["stats"]
    assert s["files"] == 1143 and s["schema_versions"] == 5 and s["timestamp_formats"] == 5
    assert s["tests"] == s["tests_passed"] > 30
    assert s["agree_share"] >= 0.985
    assert len(doc["days"]) == 1143
    countries = json.loads((SITE / "countries.json").read_text())
    us = next(c for c in countries["countries"] if c["name"] == "US")
    assert sum(us["nc"]) == us["total"][0]
