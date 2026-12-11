-- Lines dropped because the same file listed the same place twice.
select
    report_date,
    location_key,
    source_row,
    confirmed,
    deaths,
    last_update_text
from {{ ref('stg_daily_reports') }}
qualify row_number() over (
    partition by report_date, location_key
    order by last_updated_at desc nulls last, confirmed desc nulls last, source_row
) > 1
