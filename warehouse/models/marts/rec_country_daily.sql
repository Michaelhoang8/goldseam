-- Our rebuilt country totals next to JHU's own time series for the same day.
-- JHU built its series separately, so agreement is a check that the repairs
-- (renames, de-duplication, gap filling) reproduce the published numbers.
with series as (
    unpivot (
        select * exclude (Lat, Long) from {{ source('raw', 'time_series_confirmed') }}
    ) on columns(* exclude ("Province/State", "Country/Region")) into name day value confirmed
),

deaths as (
    unpivot (
        select * exclude (Lat, Long) from {{ source('raw', 'time_series_deaths') }}
    ) on columns(* exclude ("Province/State", "Country/Region")) into name day value deaths
),

jhu as (
    select
        strptime(s.day, '%m/%d/%y')::date                         as report_date,
        coalesce(a.country, trim(s."Country/Region"))             as country,
        sum(try_cast(s.confirmed as bigint))                      as confirmed,
        sum(try_cast(d.deaths as bigint))                         as deaths
    from series s
    join deaths d
        on d."Country/Region" = s."Country/Region"
       and d."Province/State" is not distinct from s."Province/State"
       and d.day = s.day
    left join {{ ref('country_aliases') }} a
        on a.raw_country = trim(s."Country/Region") and a.raw_province is null
    group by all
)

select
    coalesce(f.report_date, j.report_date)        as report_date,
    coalesce(f.country, j.country)                as country,
    f.confirmed                                   as rebuilt_confirmed,
    j.confirmed                                   as jhu_confirmed,
    f.deaths                                      as rebuilt_deaths,
    j.deaths                                      as jhu_deaths,
    f.confirmed - j.confirmed                     as confirmed_gap,
    f.deaths - j.deaths                           as deaths_gap,
    case
        when f.country is null and j.confirmed = 0 and j.deaths = 0 then 'before first report'
        when f.country is null then 'only in JHU series'
        when j.country is null then 'only in daily files'
        when f.confirmed = j.confirmed and f.deaths = j.deaths then 'exact'
        when abs(f.confirmed - j.confirmed) <= greatest(10, 0.01 * j.confirmed)
         and abs(f.deaths - j.deaths) <= greatest(10, 0.01 * j.deaths) then 'within 1%'
        else 'differs'
    end                                           as status
from {{ ref('fct_country_daily') }} f
full join jhu j
    on j.report_date = f.report_date and j.country = f.country
