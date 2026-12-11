"""The bronze loader: schema detection, refusal of unknown headers, and loads
that are safe to repeat and replace a corrected file's day whole."""
import datetime as dt

import duckdb
import pytest

from goldseam import load
from goldseam.load import SchemaDriftError, header_of, version_of

V1 = "Province/State,Country/Region,Last Update,Confirmed,Deaths,Recovered\nAnhui,Mainland China,1/22/2020 17:00,1,,\n,Japan,1/22/2020 17:00,2,,\n"
V3 = ("FIPS,Admin2,Province_State,Country_Region,Last_Update,Lat,Long_,Confirmed,Deaths,Recovered,Active,Combined_Key\n"
      '36061,New York City,New York,US,3/22/20 23:45,40.7,-73.9,9654,63,0,9591,"New York City, New York, US"\n')
V5 = ("FIPS,Admin2,Province_State,Country_Region,Last_Update,Lat,Long_,Confirmed,Deaths,Recovered,Active,Combined_Key,Incident_Rate,Case_Fatality_Ratio\n"
      ",,,Afghanistan,2023-03-10 04:21:03,33.9,67.7,209451,7896,,,Afghanistan,538.04,3.77\n")


def landing(tmp_path, files):
    daily = tmp_path / "landing" / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (daily / name).write_text(text, encoding="utf-8")
    return tmp_path / "landing"


@pytest.fixture
def con(tmp_path):
    c = load.connect(tmp_path / "w.duckdb")
    yield c
    c.close()


@pytest.mark.parametrize("version", ["v1", "v2", "v3", "v4", "v5"])
def test_every_registered_header_is_recognised(version):
    header = load.SCHEMAS["versions"][version]["header"]
    assert version_of(header) == version


def test_header_with_byte_order_mark_and_padding():
    assert version_of(header_of("﻿" + V1)) == "v1"
    assert version_of([" Province/State", "Country/Region ", "Last Update", "Confirmed", "Deaths", "Recovered"]) == "v1"


def test_unknown_header_stops_the_load(con, tmp_path):
    drifted = V5.replace("Case_Fatality_Ratio", "Case_Fatality_Rate")
    land = landing(tmp_path, {"03-09-2023.csv": drifted})
    with pytest.raises(SchemaDriftError, match="Case_Fatality_Rate"):
        load.load(con, land)
    assert con.execute("select count(*) from raw.daily_reports").fetchall()[0][0] == 0


def test_columns_land_under_canonical_names(con, tmp_path):
    land = landing(tmp_path, {"01-22-2020.csv": V1, "03-22-2020.csv": V3, "03-09-2023.csv": V5})
    r = load.load(con, land)
    assert r.rows == 4 and len(r.loaded) == 3
    got = con.execute("""select report_date, country_region, province_state, admin2, confirmed, deaths, lon, case_fatality_ratio, schema_version
                         from raw.daily_reports order by report_date, source_row""").fetchall()
    assert got[0] == (dt.date(2020, 1, 22), "Mainland China", "Anhui", None, "1", None, None, None, "v1")
    assert got[2] == (dt.date(2020, 3, 22), "US", "New York", "New York City", "9654", "63", "-73.9", None, "v3")
    assert got[3][-2:] == ("3.77", "v5")


def test_second_load_changes_nothing(con, tmp_path):
    land = landing(tmp_path, {"01-22-2020.csv": V1, "03-22-2020.csv": V3})
    load.load(con, land)
    before = con.execute("select * from raw.daily_reports order by all").fetchall()
    again = load.load(con, land)
    assert again.loaded == [] and again.skipped == 2
    assert con.execute("select * from raw.daily_reports order by all").fetchall() == before


def test_corrected_file_replaces_its_day_only(con, tmp_path):
    land = landing(tmp_path, {"01-22-2020.csv": V1, "03-22-2020.csv": V3})
    load.load(con, land)
    (land / "daily" / "01-22-2020.csv").write_text(V1.replace("Anhui,Mainland China,1/22/2020 17:00,1", "Anhui,Mainland China,1/22/2020 17:00,4"))
    r = load.load(con, land)
    assert r.loaded == ["01-22-2020.csv"]
    assert con.execute("select count(*) from raw.daily_reports").fetchall()[0][0] == 3
    assert con.execute("select confirmed from raw.daily_reports where province_state='Anhui'").fetchall() == [("4",)]
    assert con.execute("select times_loaded from raw.landing_manifest where report_date='2020-01-22'").fetchall() == [(2,)]
    assert con.execute("select times_loaded from raw.landing_manifest where report_date='2020-03-22'").fetchall() == [(1,)]


def test_loading_in_batches_equals_loading_at_once(tmp_path):
    files = {"01-22-2020.csv": V1, "03-22-2020.csv": V3, "03-09-2023.csv": V5}
    whole = load.connect(tmp_path / "a.duckdb")
    load.load(whole, landing(tmp_path / "a", files))
    parts = load.connect(tmp_path / "b.duckdb")
    for i in range(1, 4):
        load.load(parts, landing(tmp_path / "b", dict(list(files.items())[:i])))
    q = "select * from raw.daily_reports order by report_date, source_row"
    assert whole.execute(q).fetchall() == parts.execute(q).fetchall()
    assert parts.execute("select sum(files_loaded) from raw.load_runs").fetchall() == [(3,)]
