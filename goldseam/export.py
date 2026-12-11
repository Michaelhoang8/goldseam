"""Export what the console needs: repairs by day, schema versions, name fixes,
lineage and test results from dbt's own artifacts, the check against JHU's
series, and every country's daily figures.

Writes site/data/goldseam.json (small, loaded first) and
site/data/countries.json (daily series, loaded after).
"""
from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from pathlib import Path

import duckdb
import yaml

from .land import ROOT
from .load import DB, SCHEMAS

OUT = ROOT / "site" / "data"
TARGET = ROOT / "warehouse" / "target"


def _iso(v):
    return v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v


def rows(con, sql):
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [{c: _iso(v) for c, v in zip(cols, r)} for r in cur.fetchall()]


def lineage(con) -> dict:
    manifest = json.loads((TARGET / "manifest.json").read_text())
    results = json.loads((TARGET / "run_results.json").read_text())
    status = {r["unique_id"]: r for r in results["results"]}

    nodes, edges, tests = [], [], []
    keep = {}
    for uid, s in manifest["sources"].items():
        if any(uid in n.get("depends_on", {}).get("nodes", []) for n in manifest["nodes"].values()):
            keep[uid] = {"id": s["name"], "kind": "source", "layer": "raw", "description": s.get("description", ""),
                         "relation": f"raw.{s['name']}", "sql": None}
    for uid, n in manifest["nodes"].items():
        if n["resource_type"] in ("model", "seed"):
            layer = n["schema"] if n["resource_type"] == "model" else "reference"
            keep[uid] = {"id": n["name"], "kind": n["resource_type"], "layer": layer,
                         "description": n.get("description", ""), "relation": f"{n['schema']}.{n['name']}",
                         "sql": n.get("raw_code") if n["resource_type"] == "model" else None,
                         "materialized": n["config"].get("materialized")}
    for uid, n in manifest["nodes"].items():
        if n["resource_type"] == "test":
            r = status.get(uid, {})
            attached = [keep[d]["id"] for d in n.get("depends_on", {}).get("nodes", []) if d in keep]
            meta = n.get("test_metadata") or {}
            tests.append({
                "name": n["name"],
                "kind": meta.get("name", "singular"),
                "column": n.get("column_name"),
                "nodes": attached,
                "status": r.get("status", "not run"),
                "failures": r.get("failures"),
                "seconds": round(r.get("execution_time", 0), 3),
                "sql": n.get("raw_code") if not meta else None,
            })
        if uid in keep:
            for d in n.get("depends_on", {}).get("nodes", []):
                if d in keep:
                    edges.append([keep[d]["id"], keep[uid]["id"]])
    for uid, u in manifest.get("unit_tests", {}).items():
        r = status.get(uid, {})
        model = u["model"] if isinstance(u.get("model"), str) else u["depends_on"]["nodes"][0].split(".")[-1]
        tests.append({"name": u["name"], "kind": "unit", "column": None, "nodes": [model],
                      "status": r.get("status", "not run"), "failures": r.get("failures"),
                      "seconds": round(r.get("execution_time", 0), 3), "sql": None,
                      "description": u.get("description", "")})
    for uid, node in keep.items():
        rel = node["relation"]
        try:
            node["rows"] = con.execute(f"select count(*) from {rel}").fetchall()[0][0]
        except duckdb.Error:
            node["rows"] = None
        r = status.get(uid)
        node["seconds"] = round(r["execution_time"], 2) if r else None
        node["tests"] = sum(1 for t in tests if node["id"] in t["nodes"])
        nodes.append(node)
    return {"nodes": nodes, "edges": edges, "tests": tests}


def schema_versions(con) -> list[dict]:
    found = {r["schema_version"]: r for r in rows(con, "select * from audit.audit_schema_versions")}
    out, prev = [], None
    for name, v in SCHEMAS["versions"].items():
        cols = v["header"]
        canon = [v["map"][c] for c in cols]
        prev_canon = {} if prev is None else {prev["map"][c]: c for c in prev["header"]}
        out.append({
            "version": name,
            "note": v["note"],
            "columns": [{"name": c, "canonical": v["map"][c],
                         "change": "new" if v["map"][c] not in prev_canon else ("renamed" if prev_canon[v["map"][c]] != c else None),
                         "was": prev_canon.get(v["map"][c]) if v["map"][c] in prev_canon and prev_canon[v["map"][c]] != c else None}
                        for c in cols],
            "dropped": [] if prev is None else [prev_canon[c] for c in prev_canon if c not in canon],
            **{k: found.get(name, {}).get(k) for k in ("first_day", "last_day", "files", "rows")},
        })
        prev = v
    return out


def countries(con) -> dict:
    dims = {r["country"]: r for r in rows(con, "select * from marts.dim_country")}
    first = con.execute("select min(report_date) from marts.fct_country_daily").fetchall()[0][0]
    n_days = (con.execute("select max(report_date) from marts.fct_country_daily").fetchall()[0][0] - first).days + 1
    # running totals are left out: they are the running sum of the daily changes
    series = defaultdict(lambda: {"nc": [0] * n_days, "nd": [0] * n_days, "fill": [], "rev": [], "total": [0, 0]})
    for day, country, c, d, nc, nd, filled, rc, rd in con.execute(
        """select report_date, country, confirmed, deaths, new_confirmed, new_deaths, places_filled,
                  confirmed_revised_down, deaths_revised_down
           from marts.fct_country_daily order by country, report_date"""
    ).fetchall():
        i = (day - first).days
        s = series[country]
        s["nc"][i], s["nd"][i] = nc, nd
        s["total"] = [c, d]
        if filled:
            s["fill"].append([i, filled])
        if rc or rd:
            s["rev"].append(i)
    rec = defaultdict(lambda: {"exact": 0, "within 1%": 0, "differs": 0})
    for country, st, n in con.execute(
        "select country, status, count(*) from marts.rec_country_daily where status in ('exact','within 1%','differs') group by all"
    ).fetchall():
        rec[country][st] = n
    out = []
    for name, s in series.items():
        d = dims.get(name, {})
        out.append({"name": name, "iso3": d.get("iso3"), "kind": d.get("kind"), "population": d.get("population"),
                    "check": rec.get(name), **s})
    out.sort(key=lambda x: -x["total"][0])
    return {"first_day": first.isoformat(), "days": n_days, "countries": out}


def export(stages: list | None = None) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    days = rows(con, "select * from audit.audit_repairs_by_day order by report_date")
    names = rows(con, """
        select raw_country, country, any_value(reason) as reason, sum(rows) as rows,
               min(first_day) as first_day, max(last_day) as last_day,
               count(distinct coalesce(raw_province, '')) as provinces
        from audit.audit_name_repairs group by raw_country, country order by rows desc""")
    province_fixes = rows(con, """
        select raw_country, raw_province, country, province, reason, rows, first_day, last_day
        from audit.audit_name_repairs
        where raw_province is distinct from province and reason <> 'territory folded into its country'
        order by rows desc""")
    recon = {
        "status": dict(con.execute("select status, count(*) from marts.rec_country_daily group by 1").fetchall()),
        "by_month": rows(con, """
            select date_trunc('month', report_date)::date as month,
                   count(*) filter (where status = 'exact') as exact,
                   count(*) filter (where status = 'within 1%') as close,
                   count(*) filter (where status = 'differs') as differs
            from marts.rec_country_daily group by 1 order by 1"""),
        "examples": rows(con, """
            select country, report_date, rebuilt_confirmed, jhu_confirmed, rebuilt_deaths, jhu_deaths
            from marts.rec_country_daily where status = 'differs' and country in ('China', 'Netherlands')
            qualify row_number() over (partition by country order by report_date) = 1"""),
    }
    world = rows(con, """
        select report_date, sum(new_confirmed) as new_confirmed, sum(new_deaths) as new_deaths
        from marts.fct_country_daily group by 1 order by 1""")
    totals = con.execute("""
        select (select count(*) from raw.landing_manifest),
               (select count(*) from raw.daily_reports),
               (select count(*) from marts.dim_country where kind = 'country'),
               (select count(distinct location_key) from intermediate.int_location_days),
               (select sum(renamed_rows) from audit.audit_repairs_by_day),
               (select count(*) from audit.audit_duplicate_rows),
               (select count(*) from audit.audit_value_problems),
               (select sum(places_filled) from audit.audit_repairs_by_day),
               (select count(*) from audit.audit_revisions)""").fetchall()[0]
    keys = ["files", "rows", "countries", "places", "renamed_rows", "duplicate_rows", "value_problems",
            "places_filled", "revisions"]
    graph = lineage(con)
    passed = sum(1 for t in graph["tests"] if t["status"] == "pass")
    comparable = sum(recon["status"].get(k, 0) for k in ("exact", "within 1%", "differs"))
    stats = dict(zip(keys, totals)) | {
        "schema_versions": len(SCHEMAS["versions"]),
        "timestamp_formats": con.execute("select count(distinct timestamp_format) from staging.stg_daily_reports").fetchall()[0][0],
        "tests": len(graph["tests"]),
        "tests_passed": passed,
        "comparable_days": comparable,
        "exact_share": recon["status"].get("exact", 0) / comparable,
        "agree_share": (recon["status"].get("exact", 0) + recon["status"].get("within 1%", 0)) / comparable,
        "first_day": days[0]["report_date"],
        "last_day": days[-1]["report_date"],
    }
    doc = {"stats": stats, "days": days, "schemas": schema_versions(con), "names": names,
           "province_fixes": province_fixes, "lineage": graph, "recon": recon, "world": world,
           "stages": stages or [], "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    (OUT / "goldseam.json").write_text(json.dumps(doc, separators=(",", ":"), default=str))
    (OUT / "countries.json").write_text(json.dumps(countries(con), separators=(",", ":")))
    con.close()
    return OUT


if __name__ == "__main__":
    print(export())
