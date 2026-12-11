-- Typed, trimmed and renamed copy of every raw line.
-- Nothing is dropped here: each repair is recorded as a flag so audits can count it.
with src as (
    select * from {{ source('raw', 'daily_reports') }}
),

typed as (
    select
        report_date,
        source_row,
        schema_version,
        country_region                                   as raw_country_text,
        province_state                                   as raw_province_text,
        trim(country_region)                             as raw_country,
        -- a few files write the word "None" where they mean no province
        case when trim(province_state) in ('', 'None') then null else trim(province_state) end as raw_province,
        nullif(trim(admin2), '')                         as admin2,
        nullif(trim(fips), '')                           as fips,
        last_update                                      as last_update_text,
        case
            when regexp_matches(last_update, '^\d{1,2}/\d{1,2}/\d{4} ')
                then try_strptime(last_update, '%m/%d/%Y %H:%M')
            when regexp_matches(last_update, '^\d{1,2}/\d{1,2}/\d{2} ')
                then try_strptime(last_update, '%m/%d/%y %H:%M')
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2}T')
                then try_strptime(last_update, '%Y-%m-%dT%H:%M:%S')
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}:\d{2}$')
                then try_strptime(last_update, '%Y-%m-%d %H:%M:%S')
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}$')
                then try_strptime(last_update, '%Y-%m-%d %H:%M')
        end                                              as last_updated_at,
        case
            when regexp_matches(last_update, '^\d{1,2}/\d{1,2}/\d{4} ') then 'm/d/yyyy h:mm'
            when regexp_matches(last_update, '^\d{1,2}/\d{1,2}/\d{2} ') then 'm/d/yy h:mm'
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2}T') then 'iso T'
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}:\d{2}$') then 'iso seconds'
            when regexp_matches(last_update, '^\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}$') then 'iso minutes'
        end                                              as timestamp_format,
        try_cast(lat as double)                          as lat,
        try_cast(lon as double)                          as lon,
        try_cast(confirmed as double)                    as confirmed_value,
        try_cast(deaths as double)                       as deaths_value,
        try_cast(recovered as double)                    as recovered_value,
        confirmed                                        as confirmed_text,
        deaths                                           as deaths_text
    from src
),

aliased as (
    select
        t.*,
        a.country                                        as alias_country,
        a.province                                       as alias_province,
        a.reason                                         as alias_reason
    from typed t
    left join {{ ref('country_aliases') }} a
        on a.raw_country = t.raw_country
       and (a.raw_province is null or a.raw_province = t.raw_province)
    qualify row_number() over (
        partition by t.report_date, t.source_row
        order by a.raw_province is null
    ) = 1
),

named as (
    select
        *,
        coalesce(alias_country, raw_country) as country,
        case
            when alias_province = '(none)' then null
            when alias_province is not null then alias_province
            else raw_province
        end as province_candidate
    from aliased
)

select
    report_date,
    source_row,
    schema_version,
    raw_country,
    raw_province,
    country,
    -- a province that only repeats its country's name ("Taiwan, Taiwan") is no province
    case
        when province_candidate = country or province_candidate || '*' = country then null
        else province_candidate
    end                                                    as province,
    admin2,
    fips,
    country || '|' || coalesce(
        case when province_candidate = country or province_candidate || '*' = country then null
             else province_candidate end, '') || '|' || coalesce(admin2, '') as location_key,
    last_update_text,
    last_updated_at,
    timestamp_format,
    lat,
    lon,
    case when confirmed_value >= 0 then round(confirmed_value)::bigint end as confirmed,
    case when deaths_value >= 0 then round(deaths_value)::bigint end       as deaths,
    case when recovered_value >= 0 then round(recovered_value)::bigint end as recovered,
    -- repair flags
    alias_reason,
    coalesce(raw_country_text <> raw_country, false)
        or coalesce(raw_province_text <> trim(raw_province_text), false)    as had_stray_whitespace,
    coalesce(confirmed_value < 0, false) or coalesce(deaths_value < 0, false) as had_negative_count,
    (confirmed_text is not null and confirmed_value is null)
        or (deaths_text is not null and deaths_value is null)               as had_unreadable_count,
    coalesce(confirmed_value <> round(confirmed_value), false)
        or coalesce(deaths_value <> round(deaths_value), false)             as had_fractional_count,
    last_update_text is not null and last_updated_at is null                as had_unreadable_timestamp
from named
