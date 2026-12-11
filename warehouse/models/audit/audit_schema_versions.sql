-- Each header layout the files used and the days it covers.
select
    schema_version,
    min(report_date)    as first_day,
    max(report_date)    as last_day,
    count(*)            as files,
    sum(row_count)      as rows,
    any_value(header)   as header
from {{ source('raw', 'landing_manifest') }}
group by schema_version
order by first_day
