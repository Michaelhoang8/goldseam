-- Lines whose numbers or timestamps could not be taken at face value.
select
    report_date,
    source_row,
    location_key,
    case
        when had_negative_count then 'negative count'
        when had_unreadable_count then 'unreadable count'
        when had_fractional_count then 'fractional count'
        when had_unreadable_timestamp then 'unreadable timestamp'
    end as problem,
    last_update_text
from {{ ref('stg_daily_reports') }}
where had_negative_count or had_unreadable_count or had_fractional_count or had_unreadable_timestamp
