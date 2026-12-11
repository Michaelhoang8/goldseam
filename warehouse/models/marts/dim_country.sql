-- One row per place in the country totals, with ISO code and population from
-- JHU's lookup table where it has one.
with places as (
    select distinct country from {{ ref('int_location_days') }}
),

lookup as (
    select
        trim(Country_Region)                 as country,
        nullif(iso3, '')                     as iso3,
        try_cast(Population as bigint)       as population,
        try_cast(Lat as double)              as lat,
        try_cast(Long_ as double)            as lon
    from {{ source('raw', 'uid_lookup') }}
    where Province_State is null and Admin2 is null
)

select
    p.country,
    l.iso3,
    l.population,
    l.lat,
    l.lon,
    coalesce(k.kind, 'country') as kind
from places p
left join lookup l using (country)
left join {{ ref('place_kinds') }} k using (country)
