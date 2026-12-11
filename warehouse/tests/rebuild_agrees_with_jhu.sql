-- Our rebuilt totals agree with JHU's own time series (exactly or within 1%)
-- on at least 98.5% of the country-days both sources cover, and on every
-- country on the final day.
with comparable as (
    select * from {{ ref('rec_country_daily') }}
    where status in ('exact', 'within 1%', 'differs')
)
select 'overall' as scope, avg(case when status <> 'differs' then 1.0 else 0 end) as agreement
from comparable
having avg(case when status <> 'differs' then 1.0 else 0 end) < 0.985
union all
select 'final day', avg(case when status <> 'differs' then 1.0 else 0 end)
from comparable
where report_date = (select max(report_date) from comparable)
having avg(case when status <> 'differs' then 1.0 else 0 end) < 1
