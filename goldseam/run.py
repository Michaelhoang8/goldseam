"""Run the whole pipeline: land -> load -> dbt build (models + tests) -> export.

    python -m goldseam.run                      # everything, downloading from GitHub
    python -m goldseam.run --source DIR         # land from a local copy instead
    python -m goldseam.run --through 2020-06-30 # stop the clock early (replay day by day)

Each stage is timed and the run fails if any dbt test fails.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import land as land_mod
from . import load as load_mod
from .land import DATA, LAST_DAY, ROOT

WAREHOUSE = ROOT / "warehouse"


def dbt(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, GOLDSEAM_DB=str(load_mod.DB), DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    cmd = ["dbt", *args, "--project-dir", str(WAREHOUSE), "--profiles-dir", str(WAREHOUSE)]
    return subprocess.run(cmd, env=env, cwd=WAREHOUSE, text=True, capture_output=True)


def run(through: dt.date = LAST_DAY, source: Path | None = None, export: bool = True) -> dict:
    stages = []

    def stage(name, fn):
        t = time.time()
        out = fn()
        stages.append({"stage": name, "seconds": round(time.time() - t, 2)})
        print(f"{name:<8} {stages[-1]['seconds']:>7.1f}s", file=sys.stderr)
        return out

    files = stage("land", lambda: land_mod.land(through, source))
    con = load_mod.connect()
    result = stage("load", lambda: load_mod.load(con))
    stage("reference", lambda: load_mod.load_reference(con))
    con.close()
    built = stage("build", lambda: dbt("build"))
    if built.returncode != 0:
        sys.stderr.write(built.stdout[-4000:])
        raise SystemExit("dbt build failed")
    if export:
        from . import export as export_mod

        stage("export", lambda: export_mod.export(stages))
    summary = {
        "through": through.isoformat(),
        "files_landed": len(files),
        "files_loaded": len(result.loaded),
        "files_unchanged": result.skipped,
        "rows_loaded": result.rows,
        "stages": stages,
    }
    (DATA / "last_run.json").write_text(json.dumps(summary, indent=2))
    return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--through", type=dt.date.fromisoformat, default=LAST_DAY)
    p.add_argument("--source", type=Path)
    p.add_argument("--no-export", action="store_true")
    a = p.parse_args(argv)
    s = run(a.through, a.source, not a.no_export)
    print(json.dumps(s, indent=2))


if __name__ == "__main__":
    main()
