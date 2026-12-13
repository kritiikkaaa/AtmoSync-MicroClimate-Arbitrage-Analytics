{{
    config(
        materialized='incremental',
        unique_key=['event_hour', 'container_id'],
        incremental_strategy='merge',
        cluster_by=['event_date', 'container_id'],
        on_schema_change='sync_all_columns',
        query_tag='atmosync:week4:container-hourly-health'
    )
}}

-- Week 4 serving table.  A two-hour lookback refreshes the most recent
-- partially filled buckets while avoiding a full telemetry scan on each run.
with telemetry as (
    select *
    from {{ ref('int_container_telemetry_enriched') }}
    {% if is_incremental() %}
    where event_ts >= (
        select dateadd('hour', -2, coalesce(max(event_hour), '1900-01-01'::timestamp_tz))
        from {{ this }}
    )
    {% endif %}
),

hourly as (
    select
        date_trunc('hour', event_ts) as event_hour,
        to_date(event_ts) as event_date,
        container_id,
        max_by(route_id, event_ts) as route_id,
        max_by(commodity, event_ts) as commodity,
        max_by(destination_market, event_ts) as destination_market,
        count(*) as event_count,
        avg(temperature_c) as avg_temperature_c,
        max(temperature_c) as max_temperature_c,
        avg(humidity_pct) as avg_humidity_pct,
        max(event_ts) as latest_event_ts,
        sum(case when temperature_status = 'above_cold_chain_target' then 1 else 0 end)
            as at_risk_event_count
    from telemetry
    group by 1, 2, 3
)

select
    *,
    case when at_risk_event_count > 0 then 'AT_RISK' else 'HEALTHY' end as health_status
from hourly
