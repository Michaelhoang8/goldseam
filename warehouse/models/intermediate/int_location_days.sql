-- Every place, every day between its first and last appearance.
-- A place missing from a day's file inside that span carries its last known
-- total forward, flagged as filled. A listed place with a blank count (early
-- files leave deaths blank for zero) takes its previous total, or zero. Places
-- are never carried past their last appearance, so a place that is retired
-- when reporting changes granularity (US cities -> states, Japan -> prefectures)
-- is not double counted.
with reports as (
    select * from {{ ref('int_reports_deduped') }}
),

spans as (
    select
        location_key,
        any_value(country)  as country,
        any_value(province) as province,
        any_value(admin2)   as admin2,
        min(report_date)    as first_day,
        max(report_date)    as last_day
    from reports
    group by location_key
),

spine as (
    select s.*, unnest(generate_series(s.first_day, s.last_day, interval 1 day))::date as report_date
    from spans s
),

joined as (
    select
        sp.location_key,
        sp.country,
        sp.province,
        sp.admin2,
        sp.report_date,
        r.confirmed as reported_confirmed,
        r.deaths    as reported_deaths,
        r.location_key is not null as was_listed
    from spine sp
    left join reports r
        on r.location_key = sp.location_key
       and r.report_date = sp.report_date
)

select
    location_key,
    country,
    province,
    admin2,
    report_date,
    was_listed,
    reported_confirmed,
    reported_deaths,
    coalesce(reported_confirmed, last_value(reported_confirmed ignore nulls) over w, 0) as confirmed,
    coalesce(reported_deaths, last_value(reported_deaths ignore nulls) over w, 0)       as deaths,
    not was_listed                                                                      as was_filled,
    was_listed and (reported_confirmed is null or reported_deaths is null)              as had_blank_count
from joined
window w as (partition by location_key order by report_date rows between unbounded preceding and 1 preceding)
