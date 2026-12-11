-- When US reporting switched from cities to states (2020-03-10), no retired
-- city row may be carried into the new days.
select *
from {{ ref('int_location_days') }}
where country = 'US'
  and province like '%, %'
  and report_date >= date '2020-03-10'
