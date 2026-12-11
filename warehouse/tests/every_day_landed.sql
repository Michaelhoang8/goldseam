-- Every day from the first file to the last has exactly one landed file.
with m as (select report_date from {{ source('raw', 'landing_manifest') }})
select 'gap' as problem, count(*) as n
from m
having count(*) <> date_diff('day', min(report_date), max(report_date)) + 1
