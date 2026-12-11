-- The rows stored for each day equal the rows counted when its file was loaded.
select m.report_date, m.row_count, count(r.report_date) as stored
from {{ source('raw', 'landing_manifest') }} m
left join {{ source('raw', 'daily_reports') }} r using (report_date)
group by all
having m.row_count <> count(r.report_date)
