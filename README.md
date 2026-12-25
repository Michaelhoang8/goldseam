# goldseam

<img src="docs/media/demo.webp" alt="The goldseam page: a bowl whose rim marks every day's repairs, the five file layouts, renamed places and a country explorer" width="100%">

**1,143 spreadsheets, one for every day of the pandemic, typed up by hand and rearranged four times along the way. This loads every one, mends what broke, checks the result against a second source, and shows you every repair.**

### [Look at the mended record](https://michaelhoang8.github.io/goldseam/) · [Play “Is it going up?”](https://michaelhoang8.github.io/goldseam/trend.html)

The name comes from kintsugi, the craft of mending broken pottery with gold so the repair stays visible. Here the broken pot is Johns Hopkins University's daily COVID-19 reports (Jan 2020 – Mar 2023). The pipeline doesn't quietly smooth the data over. It counts each repair and draws it in gold.

| What was broken | What the pipeline does |
|---|---|
| The files used **5 different column layouts** (renamed, respelled, added) | Each layout is registered in [`schemas.yml`](schemas.yml) and mapped to one set of names. A file with an unknown layout **stops the load** instead of being guessed at |
| Timestamps were written **5 different ways**, including two-digit years | Each format is matched by its shape before it is read, so `3/22/20` never becomes the year 20 |
| The same place had **many names**: "Mainland China", "Viet Nam", " Azerbaijan", "Fench Guiana" | A mapping file sends every spelling to the name JHU settled on in its last file. A test fails if a new spelling ever appears |
| Territories moved between countries (Reunion, Guam, Hong Kong…) | Folded into their countries so totals line up over time |
| Places **missing** from some days' files | Their last known total carries forward for that day (27,911 place-days), flagged. Places are never carried past their last report |
| Reporting changed granularity (US cities → states → counties; Japan → prefectures) | Retired rows stop at their last day, so nothing is counted twice. A test checks this directly |
| **Duplicate** lines in one file | The most recently updated line wins; the others are kept for inspection |
| Running totals that **went down** when a country revised its count | The negative change is kept and flagged (542 country-days), not hidden |
| Old files were **regenerated later** (the 22 Jan 2020 file lists the 2022 Winter Olympics) | Every file is fingerprinted; a changed file replaces its day whole, so reloading is always safe |

The rebuilt country totals were then compared with JHU's separately published time series. They match **exactly on 97.6%** of 220,769 country-days and **within 1% on 98.9%**. On the final day, 200 of the 201 places match exactly, and the remaining one is within 1%. The console explains where the two disagree and why.

## Is it going up?

<img src="docs/media/trend.webp" alt="A fridge door with plastic letter magnets, a calendar of daily numbers, and a person guessing whether next week will be higher or lower" width="100%">

Once the daily numbers are clean, people still misread them. Offices shut on Sunday, so Monday looks like a disaster and the weekend looks like good news. [This page](https://michaelhoang8.github.io/goldseam/trend.html) shows you four real weeks and asks what the next one does. Then it tests five common ways of reading a daily chart on the same question, 73,943 times:

| Comparing | Called the next week right |
|---|---:|
| Today with yesterday | 53% |
| The last 3 days with the 3 before | 61% |
| Today with the same day last week | 67% |
| The last 14 days with the 14 before | 71% |
| **The last 7 days with the 7 before** | **75%** |

A coin gets 50%. You can also paste in your own daily numbers (sales, visitors, support tickets) and it tells you whether this week really is up, or only moving as much as it always does. If a date could be read two ways or a line isn't a number, it says so.

Weeks that ended up within 10% of the last one were left out of the test, and a rule that saw no difference counts as wrong. Epidemics climb and fall for weeks at a time, so other numbers may be harder to call. The code is in [`trend/`](trend), and `node trend/measure.mjs` works the table out again from the original file.

## Screenshots

<img src="docs/media/hero.png" alt="Hero: a ceramic bowl whose rim holds one mark per day, with gold cracks where the file layout changed" width="100%">

| | |
|---|---|
| <img src="docs/media/shapes.png" alt="The five file layouts with new and renamed columns marked"> | <img src="docs/media/names.png" alt="Old place names and the names they were mapped to"> |
| <img src="docs/media/check.png" alt="Monthly agreement with JHU's time series"> | <img src="docs/media/record.png" alt="Daily new cases for India with revision days marked"> |

<img src="docs/media/lineage.png" alt="Pipeline lineage from raw files through staging, intermediate, marts and audit tables, with a model's SQL and tests" width="100%">

## How it works

```
GitHub (JHU CSSE)                 Python                         dbt on DuckDB
1,143 daily CSVs ──▶ land.py ──▶ load.py ──▶ raw.* ──▶ staging ──▶ intermediate ──▶ marts ──▶ export.py ──▶ site/
+ time series        copies       fingerprints,          types,     de-duplicates,    country    reads dbt's
+ lookup table       untouched    detects layout,        renames,   fills gaps        totals,    manifest and
                                  replaces a day whole   flags      by place          check vs   test results
                                                         repairs                      JHU, audits
```

* **Landing** (`goldseam/land.py`): copies each day's file untouched. This is the record of exactly what arrived.
* **Bronze load** (`goldseam/load.py`): fingerprints each file (SHA-256). It loads only new or changed files, and replaces that day's rows in one transaction. A second run loads nothing; CI checks this.
* **dbt models** (`warehouse/models/`):
  * `stg_daily_reports` types every value, reads the five timestamp formats, applies the name mapping, and sets a flag for each kind of repair.
  * `int_reports_deduped` keeps one row per place per day.
  * `int_location_days` builds every place's daily series and carries gaps forward.
  * `fct_country_daily` and `dim_country` are the finished tables.
  * `rec_country_daily` sets the rebuild beside JHU's own series.
  * The `audit_*` tables count every repair.
* **Seeds** (`warehouse/seeds/`): the place-name mapping, kept by hand as a CSV so every decision is reviewable.
* **Export** (`goldseam/export.py`): writes the console's JSON, including lineage and test results taken from dbt's own `manifest.json` and `run_results.json`.
* **Console** (`site/`): a single static page with no framework, drawn with canvas and SVG.

## Tests

**51 checks**, and all of them pass:

* **dbt data tests (29)**:
  * one row per key, never empty, never negative, allowed values, relationships;
  * five checks on the real data: every day landed once, stored rows match counted rows, every country uses its final name, retired US city rows are never double counted, and agreement with JHU stays at or above 98.5% overall and 100% on the final day.
* **dbt unit tests (4)**, run on hand-made rows:
  * every timestamp format parses;
  * old names map to final names (with negative counts refused);
  * gaps carry forward but retired places don't;
  * revisions keep their negative change.
* **Python tests (18)**:
  * every layout is recognised;
  * an unknown header stops the load;
  * a second load changes nothing;
  * a corrected file replaces only its own day;
  * loading in batches equals loading at once;
  * facts about the finished warehouse.
* **Is it going up? (8, plus a browser)**: dates and numbers read from pasted text, no rule ever sees past today, a quiet weekend is never called a fall, the table comes out the same from scratch, and a browser plays the page at computer and phone size.

GitHub Actions runs the whole pipeline on every push: download, load, build, all tests, then a second run that must load nothing. The console is published to GitHub Pages only if every step passes.

## Run it yourself

```bash
pip install -r requirements.txt
python -m goldseam.run          # downloads ~560 MB of CSVs from GitHub, about 2 minutes
python -m pytest -q
python -m http.server -d site   # open http://localhost:8000
```

`python -m goldseam.run --through 2020-06-30` stops the clock early. Run it again with a later date and only the new days load.

## Honest scope

* **The data is reported counts.** It reflects how much each place tested and reported, not true infections. The pipeline repairs the *record*; it doesn't model the pandemic.
* **The name mapping is a judgement.** I map every spelling to the name JHU itself used in its last file (for example "Taiwan\*", "Korea, South"), rather than to an outside standard, so the totals line up with JHU's own series. Territories follow JHU's final placement too.
* **Carrying a gap forward is an assumption.** If a place is missing for a day, the rebuild assumes its total didn't change. Every carried day is flagged, so you can see where it applies; it is most common in late March 2020, when US counties dropped in and out of the files.
* **Where the rebuild and JHU disagree, neither is "right".** JHU later back-filled its time series, for example by adding an "Unknown" row to China. The old daily files never had those changes, so the gap is between two versions of the record, not an error in either.
* **It's a batch pipeline over an archive.** JHU stopped publishing in March 2023, so there's no scheduler or streaming. Incremental loading is built and tested, but there are no new files for it to pick up.
* **Runs on one machine.** DuckDB comfortably handles the 4.3 million raw rows. The same dbt models would run on a cloud warehouse with a different profile, but I haven't tried that here.

## Data and credits

COVID-19 Data Repository by the Center for Systems Science and Engineering (CSSE) at Johns Hopkins University, [github.com/CSSEGISandData/COVID-19](https://github.com/CSSEGISandData/COVID-19), licensed CC BY 4.0. Fonts: Shippori Mincho B1 and Zen Kaku Gothic New, SIL Open Font License (licences in `site/fonts`), and Sniglet and Mali, also SIL Open Font License (in `trend/fonts`).
