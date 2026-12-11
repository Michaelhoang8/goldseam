-- Every country in the totals carries the name JHU used in its last file, so
-- each old spelling has been mapped. A new spelling fails here until it is
-- added to seeds/country_aliases.csv.
with final_names as (
    select distinct trim(country_region) as country
    from {{ source('raw', 'daily_reports') }}
    where report_date = (select max(report_date) from {{ source('raw', 'daily_reports') }})
)
select distinct country
from {{ ref('fct_country_daily') }}
where country not in (select country from final_names)
