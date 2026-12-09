"""Explainable Day 1 spoilage-arbitrage calculations.

These calculations are deliberately rule-based for the project prototype. They
make every assumption visible: a commodity's shelf life and sensor thresholds,
the observed excess temperature/humidity exposure, and the travel/cost/price
of each market option. They are not a food-safety certification or a deployed
trading model.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Mapping


@dataclass(frozen=True)
class CommodityRule:
    """Quality assumptions for a commodity in the Week 3 prototype."""

    commodity: str
    shelf_life_hours: float
    cold_chain_max_c: float
    humidity_max_pct: float
    temperature_degree_hour_penalty: float
    humidity_percent_hour_penalty: float


@dataclass(frozen=True)
class MarketOption:
    """A market reachable by a simulated shipment."""

    container_id: str
    market: str
    option_type: str
    travel_hours: float
    distance_km: float
    market_price_inr_per_kg: float
    handling_cost_inr_per_kg: float


COMMODITY_RULES: dict[str, CommodityRule] = {
    "avocado": CommodityRule(
        commodity="avocado",
        shelf_life_hours=120.0,
        cold_chain_max_c=7.0,
        humidity_max_pct=85.0,
        temperature_degree_hour_penalty=2.0,
        humidity_percent_hour_penalty=0.08,
    ),
    "mango": CommodityRule(
        commodity="mango",
        shelf_life_hours=168.0,
        cold_chain_max_c=13.0,
        humidity_max_pct=85.0,
        temperature_degree_hour_penalty=1.2,
        humidity_percent_hour_penalty=0.05,
    ),
}


MARKET_OPTIONS: tuple[MarketOption, ...] = (
    MarketOption("CONT-A-AVO-001", "Bengaluru", "primary", 18.0, 980.0, 182.0, 0.0),
    MarketOption("CONT-A-AVO-001", "Pune", "secondary", 4.0, 150.0, 170.0, 8.0),
    MarketOption("CONT-B-AVO-002", "Hyderabad", "primary", 13.0, 625.0, 176.0, 0.0),
    MarketOption("CONT-B-AVO-002", "Bengaluru", "secondary", 7.0, 350.0, 170.0, 8.0),
    MarketOption("CONT-C-MNG-003", "Pune", "primary", 24.0, 1175.0, 128.0, 0.0),
    MarketOption("CONT-C-MNG-003", "Bengaluru", "secondary", 12.0, 550.0, 121.0, 8.0),
)


def _as_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _number(reading: Mapping[str, object], field: str) -> float:
    value = reading.get(field)
    if value is None:
        raise ValueError(f"Telemetry reading is missing {field}")
    return float(value)


def calculate_spoilage_pressure(
    readings: Iterable[Mapping[str, object]], rule: CommodityRule
) -> dict[str, float]:
    """Calculate an explainable quality estimate from ordered sensor readings.

    Each reading describes the sensor condition until the next reading. The
    final reading uses the median observed cadence. A degree-hour above the
    commodity temperature limit and a percent-hour above its humidity limit
    increase the modelled shelf-life loss according to the stated rule.
    """

    ordered = sorted(readings, key=lambda row: _as_datetime(row["event_ts"]))
    if len(ordered) < 2:
        raise ValueError("At least two telemetry readings are required")

    timestamps = [_as_datetime(row["event_ts"]) for row in ordered]
    intervals = [
        max(0.0, (right - left).total_seconds() / 3600)
        for left, right in zip(timestamps, timestamps[1:])
    ]
    positive_intervals = sorted(interval for interval in intervals if interval > 0)
    if not positive_intervals:
        raise ValueError("Telemetry readings must have increasing timestamps")
    median_interval_hours = positive_intervals[len(positive_intervals) // 2]
    exposure_intervals = intervals + [median_interval_hours]

    degree_hours = 0.0
    humidity_percent_hours = 0.0
    for reading, interval_hours in zip(ordered, exposure_intervals):
        degree_hours += max(0.0, _number(reading, "temperature_c") - rule.cold_chain_max_c) * interval_hours
        humidity_percent_hours += max(0.0, _number(reading, "humidity_pct") - rule.humidity_max_pct) * interval_hours

    observation_hours = sum(exposure_intervals)
    shelf_life_loss_hours = (
        degree_hours * rule.temperature_degree_hour_penalty
        + humidity_percent_hours * rule.humidity_percent_hour_penalty
    )
    remaining_shelf_life_hours = max(0.0, rule.shelf_life_hours - observation_hours - shelf_life_loss_hours)
    quality_now_pct = max(0.0, min(100.0, remaining_shelf_life_hours / rule.shelf_life_hours * 100))

    return {
        "observation_hours": round(observation_hours, 2),
        "temperature_degree_hours": round(degree_hours, 2),
        "humidity_percent_hours": round(humidity_percent_hours, 2),
        "shelf_life_loss_hours": round(shelf_life_loss_hours, 2),
        "remaining_shelf_life_hours": round(remaining_shelf_life_hours, 2),
        "quality_now_pct": round(quality_now_pct, 2),
    }


def evaluate_market_option(
    option: MarketOption,
    quality_now_pct: float,
    rule: CommodityRule,
    minimum_shelf_life_buffer_hours: float = 2.0,
) -> dict[str, object]:
    """Project quality, value, and arrival feasibility for one market."""

    time_to_spoilage_hours = max(0.0, quality_now_pct / 100 * rule.shelf_life_hours)
    shelf_life_buffer_hours = time_to_spoilage_hours - option.travel_hours
    quality_at_arrival_pct = max(
        0.0, quality_now_pct - option.travel_hours / rule.shelf_life_hours * 100
    )
    recoverable_value_inr_per_kg = (
        option.market_price_inr_per_kg * quality_at_arrival_pct / 100
        - option.handling_cost_inr_per_kg
    )
    return {
        "market": option.market,
        "option_type": option.option_type,
        "travel_hours": option.travel_hours,
        "distance_km": option.distance_km,
        "market_price_inr_per_kg": option.market_price_inr_per_kg,
        "handling_cost_inr_per_kg": option.handling_cost_inr_per_kg,
        "time_to_spoilage_hours": round(time_to_spoilage_hours, 2),
        "shelf_life_buffer_hours": round(shelf_life_buffer_hours, 2),
        "market_feasibility": (
            "FEASIBLE"
            if shelf_life_buffer_hours >= minimum_shelf_life_buffer_hours
            else "NOT_FEASIBLE"
        ),
        "quality_at_arrival_pct": round(quality_at_arrival_pct, 2),
        "recoverable_value_inr_per_kg": round(recoverable_value_inr_per_kg, 2),
    }


def build_arbitrage_recommendation(
    container_id: str,
    commodity: str,
    readings: Iterable[Mapping[str, object]],
    options: Iterable[MarketOption] = MARKET_OPTIONS,
    rules: Mapping[str, CommodityRule] = COMMODITY_RULES,
    reroute_minimum_gain_inr_per_kg: float = 3.0,
    minimum_shelf_life_buffer_hours: float = 2.0,
) -> dict[str, object]:
    """Compare the primary market to alternatives and return a recommendation."""

    commodity_key = commodity.lower()
    if commodity_key not in rules:
        raise ValueError(f"No commodity rule configured for {commodity}")
    rule = rules[commodity_key]
    spoilage = calculate_spoilage_pressure(readings, rule)
    evaluated_options = [
        evaluate_market_option(
            option,
            float(spoilage["quality_now_pct"]),
            rule,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        )
        for option in options
        if option.container_id == container_id
    ]
    primary = next((option for option in evaluated_options if option["option_type"] == "primary"), None)
    if primary is None:
        raise ValueError(f"No primary market is configured for {container_id}")
    feasible_options = [
        option for option in evaluated_options if option["market_feasibility"] == "FEASIBLE"
    ]
    no_feasible_market = not feasible_options
    best = max(
        feasible_options or evaluated_options,
        key=lambda option: float(option["recoverable_value_inr_per_kg"]),
    )
    arbitrage_margin = float(best["recoverable_value_inr_per_kg"]) - float(primary["recoverable_value_inr_per_kg"])
    should_reroute = (
        not no_feasible_market
        and best["option_type"] == "secondary"
        and arbitrage_margin >= reroute_minimum_gain_inr_per_kg
    )
    selected_option = best if should_reroute else primary
    spoilage_risk_score = max(0.0, min(100.0, 100.0 - float(spoilage["quality_now_pct"])))
    priority_status = (
        "URGENT"
        if no_feasible_market or should_reroute
        else "MONITOR"
        if spoilage_risk_score >= 35.0
        else "STABLE"
    )
    buffer_label = (
        "two-hour"
        if minimum_shelf_life_buffer_hours == 2.0
        else f"{minimum_shelf_life_buffer_hours:g}-hour"
    )

    return {
        "container_id": container_id,
        "commodity": commodity_key,
        **spoilage,
        "primary_market": primary["market"],
        "primary_value_inr_per_kg": primary["recoverable_value_inr_per_kg"],
        "recommended_market": selected_option["market"],
        "recommended_market_feasibility": selected_option["market_feasibility"],
        "time_to_spoilage_hours": selected_option["time_to_spoilage_hours"],
        "recommended_shelf_life_buffer_hours": selected_option["shelf_life_buffer_hours"],
        "recommended_value_inr_per_kg": selected_option["recoverable_value_inr_per_kg"],
        "arbitrage_margin_inr_per_kg": round(arbitrage_margin, 2),
        "recommendation": (
            "ESCALATE" if no_feasible_market else "REROUTE" if should_reroute else "CONTINUE"
        ),
        "spoilage_risk_score": round(spoilage_risk_score, 2),
        "priority_status": priority_status,
        "reason": (
            f"No configured market can meet the {buffer_label} shelf-life buffer; escalate for manual intervention."
            if no_feasible_market
            else "Secondary market protects more estimated value after quality and handling costs."
            if should_reroute
            else (
                "Secondary market has a better estimated value, but it does not meet the selected "
                "reroute-gain threshold; retain the primary market."
            )
            if best["option_type"] == "secondary"
            else "Primary market remains the best estimated value under the Day 1 assumptions."
        ),
        "market_options": evaluated_options,
    }

