-- One row per file day: what had to be mended that day. Drives the console's seam strip.
with files as (
    select
        report_date,
        schema_version,
        row_count,
        schema_version <> lag(schema_version) over (order by report_date) as schema_changed
    from {{ source('raw', 'landing_manifest') }}
),

names as (
    select report_date, count(*) as renamed_rows
    from {{ ref('stg_daily_reports') }}
    where alias_reason is not null or had_stray_whitespace
    group by all
),

stamps as (
    select report_date, string_agg(distinct timestamp_format, ', ' order by timestamp_format) as timestamp_formats
    from {{ ref('stg_daily_reports') }}
    group by all
),

dupes as (
    select report_date, count(*) as duplicate_rows
    from {{ ref('audit_duplicate_rows') }}
    group by all
),

values_ as (
    select report_date, count(*) as value_problems
    from {{ ref('audit_value_problems') }}
    group by all
),

fills as (
    select report_date, count(*) filter (where was_filled) as places_filled, count(*) as places
    from {{ ref('int_location_days') }}
    group by all
),

revisions as (
    select report_date, count(*) as countries_revised
    from {{ ref('audit_revisions') }}
    group by all
)

select
    f.report_date,
    f.schema_version,
    coalesce(f.schema_changed, false)       as schema_changed,
    f.row_count,
    s.timestamp_formats,
    coalesce(n.renamed_rows, 0)             as renamed_rows,
    coalesce(d.duplicate_rows, 0)           as duplicate_rows,
    coalesce(v.value_problems, 0)           as value_problems,
    coalesce(fl.places_filled, 0)           as places_filled,
    coalesce(fl.places, 0)                  as places,
    coalesce(r.countries_revised, 0)        as countries_revised
from files f
left join names n using (report_date)
left join stamps s using (report_date)
left join dupes d using (report_date)
left join values_ v using (report_date)
left join fills fl using (report_date)
left join revisions r using (report_date)
order by f.report_date
