-- Every place name that was changed on the way in, and how often.
select
    raw_country,
    raw_province,
    country,
    province,
    coalesce(alias_reason, 'stray whitespace trimmed') as reason,
    count(*)                                           as rows,
    min(report_date)                                   as first_day,
    max(report_date)                                   as last_day
from {{ ref('stg_daily_reports') }}
where alias_reason is not null or had_stray_whitespace
group by all
order by rows desc
