{{ config(materialized='view') }}

-- Week 3 Day 5: feasible markets (at least a two-hour shelf-life buffer) are
-- preferred before values are compared. If none is feasible, escalate rather
-- than presenting an unsafe route as a continue decision.
with exposure as (
    select * from {{ ref('int_spoilage_exposure') }}
),

market_scenarios as (
    select
        exposure.container_id,
        exposure.commodity,
        exposure.route_id,
        exposure.primary_market,
        exposure.latest_event_ts,
        exposure.observation_hours,
        exposure.temperature_degree_hours,
        exposure.humidity_percent_hours,
        exposure.shelf_life_loss_hours,
        exposure.remaining_shelf_life_hours,
        exposure.quality_now_pct,
        options.market,
        options.option_type,
        options.travel_hours,
        options.distance_km,
        options.market_price_inr_per_kg,
        options.handling_cost_inr_per_kg,
        exposure.remaining_shelf_life_hours as time_to_spoilage_hours,
        exposure.remaining_shelf_life_hours - options.travel_hours as shelf_life_buffer_hours,
        case
            when exposure.remaining_shelf_life_hours - options.travel_hours >= 2 then 'FEASIBLE'
            else 'NOT_FEASIBLE'
        end as market_feasibility,
        greatest(
            0,
            exposure.quality_now_pct - options.travel_hours / exposure.shelf_life_hours * 100
        ) as quality_at_arrival_pct
    from exposure
    inner join {{ ref('market_options') }} as options
        on exposure.container_id = options.container_id
),

valued_scenarios as (
    select
        *,
        round(
            market_price_inr_per_kg * quality_at_arrival_pct / 100 - handling_cost_inr_per_kg,
            2
        ) as recoverable_value_inr_per_kg
    from market_scenarios
),

primary_options as (
    select
        container_id,
        recoverable_value_inr_per_kg as primary_value_inr_per_kg
    from valued_scenarios
    where option_type = 'primary'
),

ranked_options as (
    select
        *,
        row_number() over (
            partition by container_id
            order by
                case when market_feasibility = 'FEASIBLE' then 1 else 0 end desc,
                recoverable_value_inr_per_kg desc,
                travel_hours asc
        ) as value_rank,
        max(case when market_feasibility = 'FEASIBLE' then 1 else 0 end)
            over (partition by container_id) as has_feasible_market
    from valued_scenarios
)

select
    ranked.container_id,
    ranked.commodity,
    ranked.route_id,
    ranked.latest_event_ts,
    ranked.observation_hours,
    ranked.temperature_degree_hours,
    ranked.humidity_percent_hours,
    ranked.shelf_life_loss_hours,
    ranked.remaining_shelf_life_hours,
    ranked.quality_now_pct,
    ranked.primary_market,
    primary_options.primary_value_inr_per_kg,
    ranked.market as recommended_market,
    ranked.option_type as recommended_option_type,
    ranked.travel_hours as recommended_travel_hours,
    ranked.distance_km as recommended_distance_km,
    ranked.time_to_spoilage_hours,
    ranked.shelf_life_buffer_hours as recommended_shelf_life_buffer_hours,
    ranked.market_feasibility as recommended_market_feasibility,
    ranked.quality_at_arrival_pct as recommended_quality_at_arrival_pct,
    ranked.recoverable_value_inr_per_kg as recommended_value_inr_per_kg,
    round(
        ranked.recoverable_value_inr_per_kg - primary_options.primary_value_inr_per_kg,
        2
    ) as arbitrage_margin_inr_per_kg,
    round(100 - ranked.quality_now_pct, 2) as spoilage_risk_score,
    case
        when ranked.has_feasible_market = 0 then 'ESCALATE'
        when ranked.option_type = 'secondary'
            and ranked.recoverable_value_inr_per_kg - primary_options.primary_value_inr_per_kg >= 3
            then 'REROUTE'
        else 'CONTINUE'
    end as recommendation,
    case
        when ranked.has_feasible_market = 0 then 'URGENT'
        when ranked.option_type = 'secondary'
            and ranked.recoverable_value_inr_per_kg - primary_options.primary_value_inr_per_kg >= 3
            then 'URGENT'
        when 100 - ranked.quality_now_pct >= 35 then 'MONITOR'
        else 'STABLE'
    end as priority_status,
    case
        when ranked.has_feasible_market = 0
            then 'No configured market can meet the two-hour shelf-life buffer; escalate for manual intervention.'
        when ranked.option_type = 'secondary'
            and ranked.recoverable_value_inr_per_kg - primary_options.primary_value_inr_per_kg >= 3
            then 'Secondary market protects more estimated value after quality and handling costs.'
        else 'Primary market remains the best estimated value under the Day 1 assumptions.'
    end as recommendation_reason
from ranked_options as ranked
inner join primary_options
    on ranked.container_id = primary_options.container_id
where ranked.value_rank = 1

