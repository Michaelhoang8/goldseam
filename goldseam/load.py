"""Bronze load: read landed files into the warehouse, one partition per day.

* Each file is fingerprinted (SHA-256). A file is loaded when it is new or its
  fingerprint changed, and its day's partition is replaced whole, so running the
  load twice changes nothing and a corrected file replaces the old copy.
* The header decides the schema version (schemas.yml). An unknown header stops
  the load: drift is surfaced, never guessed.
* Values stay as text here, exactly as written. Typing and repair happen in dbt.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import time
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

from .land import DATA, LANDING, ROOT

DB = DATA / "warehouse.duckdb"
SCHEMAS = yaml.safe_load((ROOT / "schemas.yml").read_text())
CANONICAL: list[str] = SCHEMAS["canonical"]


class SchemaDriftError(Exception):
    """A file arrived with a header no registered schema version matches."""


@dataclass
class LoadResult:
    loaded: list[str]
    skipped: int
    rows: int


def header_of(text: str) -> list[str]:
    first = text.split("\n", 1)[0].lstrip("﻿").rstrip("\r")
    return next(csv.reader([first]))


def version_of(header: list[str]) -> str:
    cols = [h.strip() for h in header]
    for name, v in SCHEMAS["versions"].items():
        if cols == v["header"]:
            return name
    raise SchemaDriftError(f"unrecognised header: {cols}")


def report_date(path: Path) -> dt.date:
    return dt.datetime.strptime(path.stem, "%m-%d-%Y").date()


DDL = f"""
create schema if not exists raw;
create table if not exists raw.landing_manifest (
    report_date date primary key,
    file_name varchar,
    sha256 varchar,
    bytes bigint,
    row_count integer,
    schema_version varchar,
    header varchar,
    loaded_at timestamp,
    times_loaded integer
);
create table if not exists raw.daily_reports (
    report_date date,
    source_row integer,
    {", ".join(c + " varchar" for c in CANONICAL)},
    schema_version varchar,
    file_sha256 varchar
);
create table if not exists raw.load_runs (
    run_id integer,
    started_at timestamp,
    seconds double,
    files_seen integer,
    files_loaded integer,
    files_unchanged integer,
    rows_loaded bigint
);
"""


def connect(db: Path = DB) -> duckdb.DuckDBPyConnection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db))
    con.execute(DDL)
    return con


def _rows(text: str, version: str):
    mapping = SCHEMAS["versions"][version]["map"]
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = [h.strip() for h in next(reader)]
    idx = {mapping[h]: i for i, h in enumerate(header)}
    for n, rec in enumerate(reader, start=1):
        if not any(rec):
            continue
        yield n, [rec[idx[c]] if c in idx and idx[c] < len(rec) and rec[idx[c]] != "" else None for c in CANONICAL]


def load(con: duckdb.DuckDBPyConnection | None = None, landing: Path = LANDING) -> LoadResult:
    con = con or connect()
    started = time.time()
    known = dict(con.execute("select report_date, sha256 from raw.landing_manifest").fetchall())
    files = sorted((landing / "daily").glob("*.csv"), key=report_date)
    loaded, skipped, total = [], 0, 0
    for path in files:
        blob = path.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()
        day = report_date(path)
        if known.get(day) == sha:
            skipped += 1
            continue
        text = blob.decode("utf-8-sig")
        header = header_of(text)
        version = version_of(header)
        rows = [(day, n, *vals, version, sha) for n, vals in _rows(text, version)]
        con.execute("begin")
        con.execute("delete from raw.daily_reports where report_date = ?", [day])
        if rows:
            _bulk(con, rows)
        con.execute(
            """insert into raw.landing_manifest values (?,?,?,?,?,?,?, now(), 1)
               on conflict (report_date) do update set sha256=excluded.sha256, bytes=excluded.bytes,
               row_count=excluded.row_count, schema_version=excluded.schema_version, header=excluded.header,
               loaded_at=excluded.loaded_at, times_loaded=raw.landing_manifest.times_loaded + 1""",
            [day, path.name, sha, len(blob), len(rows), version, ",".join(header)],
        )
        con.execute("commit")
        loaded.append(path.name)
        total += len(rows)
    run_id = con.execute("select coalesce(max(run_id), 0) + 1 from raw.load_runs").fetchall()[0][0]
    con.execute(
        "insert into raw.load_runs values (?, to_timestamp(?), ?, ?, ?, ?, ?)",
        [run_id, started, time.time() - started, len(files), len(loaded), skipped, total],
    )
    return LoadResult(loaded, skipped, total)


def load_reference(con: duckdb.DuckDBPyConnection, landing: Path = LANDING) -> None:
    """The lookup table and JHU's own time series, kept as text like the daily files."""
    for name in ("time_series_confirmed", "time_series_deaths", "uid_lookup"):
        path = landing / "reference" / f"{name}.csv"
        con.execute(
            f"create or replace table raw.{name} as select * from read_csv(?, all_varchar=true, header=true)",
            [str(path)],
        )


def _bulk(con, rows):
    import pyarrow as pa

    cols = ["report_date", "source_row", *CANONICAL, "schema_version", "file_sha256"]
    table = pa.table({c: [r[i] for r in rows] for i, c in enumerate(cols)})
    con.register("_batch", table)
    con.execute(f"insert into raw.daily_reports select {', '.join(cols)} from _batch")
    con.unregister("_batch")


if __name__ == "__main__":
    c = connect()
    r = load(c)
    load_reference(c)
    print(f"loaded {len(r.loaded)} files ({r.rows:,} rows), {r.skipped} unchanged")
