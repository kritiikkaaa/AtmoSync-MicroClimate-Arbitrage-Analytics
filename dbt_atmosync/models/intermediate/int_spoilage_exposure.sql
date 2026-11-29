{{ config(materialized='view') }}

-- Week 3 Day 1: make the spoilage assumptions explicit and auditable.
-- Each reading applies until the following same-container reading. The final
-- interval uses the expected 45-minute cadence of each container stream.
with readings as (
    select
        telemetry.*,
        rules.shelf_life_hours,
        rules.cold_chain_max_c,
        rules.humidity_max_pct,
        rules.temperature_degree_hour_penalty,
        rules.humidity_percent_hour_penalty,
        lead(telemetry.event_ts) over (
            partition by telemetry.container_id
            order by telemetry.event_ts
        ) as next_event_ts
    from {{ ref('int_container_telemetry_enriched') }} as telemetry
    inner join {{ ref('commodity_quality_rules') }} as rules
        on telemetry.commodity = rules.commodity
),

reading_exposure as (
    select
        *,
        coalesce(
            datediff('second', event_ts, next_event_ts) / 3600.0,
            0.75
        ) as exposure_interval_hours
    from readings
),

container_exposure as (
    select
        container_id,
        max_by(commodity, event_ts) as commodity,
        max_by(route_id, event_ts) as route_id,
        max_by(origin, event_ts) as origin,
        max_by(destination_market, event_ts) as primary_market,
        max_by(event_ts, event_ts) as latest_event_ts,
        max(shelf_life_hours) as shelf_life_hours,
        max(cold_chain_max_c) as cold_chain_max_c,
        sum(exposure_interval_hours) as observation_hours,
        sum(greatest(temperature_c - cold_chain_max_c, 0) * exposure_interval_hours) as temperature_degree_hours,
        sum(greatest(humidity_pct - humidity_max_pct, 0) * exposure_interval_hours) as humidity_percent_hours,
        sum(
            greatest(temperature_c - cold_chain_max_c, 0)
                * exposure_interval_hours
                * temperature_degree_hour_penalty
            + greatest(humidity_pct - humidity_max_pct, 0)
                * exposure_interval_hours
                * humidity_percent_hour_penalty
        ) as shelf_life_loss_hours
    from reading_exposure
    group by container_id
)

select
    *,
    greatest(
        0,
        shelf_life_hours - observation_hours - shelf_life_loss_hours
    ) as remaining_shelf_life_hours,
    round(
        greatest(0, shelf_life_hours - observation_hours - shelf_life_loss_hours)
            / nullif(shelf_life_hours, 0) * 100,
        2
    ) as quality_now_pct
from container_exposure

