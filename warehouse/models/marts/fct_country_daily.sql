-- Country totals for every day, rebuilt from place-level rows, with daily
-- changes. Cumulative totals sometimes go down when a country revises its
-- figures; those days keep their negative change and are flagged, never hidden.
with places as (
    select * from {{ ref('int_location_days') }}
),

totals as (
    select
        report_date,
        country,
        sum(confirmed)                                    as confirmed,
        sum(deaths)                                       as deaths,
        sum(coalesce(reported_confirmed, 0))              as confirmed_as_listed,
        count(*)                                          as places,
        count(*) filter (where was_filled)                as places_filled
    from places
    group by all
)

select
    report_date,
    country,
    confirmed,
    deaths,
    confirmed - coalesce(lag(confirmed) over w, 0)        as new_confirmed,
    deaths - coalesce(lag(deaths) over w, 0)              as new_deaths,
    confirmed_as_listed,
    places,
    places_filled,
    confirmed < lag(confirmed) over w                     as confirmed_revised_down,
    deaths < lag(deaths) over w                           as deaths_revised_down
from totals
window w as (partition by country order by report_date)
