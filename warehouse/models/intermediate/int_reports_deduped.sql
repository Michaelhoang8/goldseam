-- One row per place per day. When a file lists the same place twice, keep the
-- most recently updated line (then the larger count). The losers are kept in
-- audit_duplicate_rows.
select *
from {{ ref('stg_daily_reports') }}
qualify row_number() over (
    partition by report_date, location_key
    order by last_updated_at desc nulls last, confirmed desc nulls last, source_row
) = 1
