-- Country-days where a running total went down: the country revised its figures.
select
    report_date,
    country,
    new_confirmed,
    new_deaths,
    confirmed_revised_down,
    deaths_revised_down
from {{ ref('fct_country_daily') }}
where confirmed_revised_down or deaths_revised_down
