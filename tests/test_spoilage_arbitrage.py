from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from atmosync.analytics.spoilage_arbitrage import (
    COMMODITY_RULES,
    MarketOption,
    build_arbitrage_recommendation,
    calculate_spoilage_pressure,
    evaluate_market_option,
)
from atmosync.simulation.sensor_simulator import CONTAINER_PROFILES, TelemetrySimulator


def readings_for(
    temperature_c: float, humidity_pct: float, count: int = 3
) -> list[dict[str, object]]:
    start = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
    return [
        {
            "event_ts": (start + timedelta(hours=index)).isoformat(),
            "temperature_c": temperature_c,
            "humidity_pct": humidity_pct,
        }
        for index in range(count)
    ]


class SpoilageArbitrageTests(unittest.TestCase):
    def test_stable_readings_only_consume_observation_time(self) -> None:
        result = calculate_spoilage_pressure(readings_for(5.0, 80.0), COMMODITY_RULES["avocado"])

        self.assertEqual(result["temperature_degree_hours"], 0.0)
        self.assertEqual(result["humidity_percent_hours"], 0.0)
        self.assertEqual(result["shelf_life_loss_hours"], 0.0)
        self.assertEqual(result["observation_hours"], 3.0)
        self.assertEqual(result["remaining_shelf_life_hours"], 117.0)

    def test_excess_temperature_and_humidity_reduce_shelf_life(self) -> None:
        result = calculate_spoilage_pressure(readings_for(9.0, 90.0), COMMODITY_RULES["avocado"])

        self.assertEqual(result["temperature_degree_hours"], 6.0)
        self.assertEqual(result["humidity_percent_hours"], 15.0)
        self.assertEqual(result["shelf_life_loss_hours"], 13.2)
        self.assertEqual(result["remaining_shelf_life_hours"], 103.8)
        self.assertEqual(result["quality_now_pct"], 86.5)

    def test_controlled_container_a_drift_generates_reroute_recommendation(self) -> None:
        start = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
        events = list(TelemetrySimulator(seed=42, start_time=start).events(135))
        profile = CONTAINER_PROFILES[0]
        readings = [
            {"event_ts": event["event_ts"], **event["telemetry"]}
            for event in events
            if event["container_id"] == profile.container_id
        ]

        result = build_arbitrage_recommendation(profile.container_id, profile.commodity, readings)

        self.assertEqual(result["recommendation"], "REROUTE")
        self.assertEqual(result["recommended_market"], "Pune")
        self.assertGreater(result["arbitrage_margin_inr_per_kg"], 3.0)
        self.assertGreater(result["temperature_degree_hours"], 0.0)
        self.assertEqual(result["priority_status"], "URGENT")

    def test_stable_container_b_remains_on_primary_route(self) -> None:
        start = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
        events = list(TelemetrySimulator(seed=42, start_time=start).events(135))
        profile = CONTAINER_PROFILES[1]
        readings = [
            {"event_ts": event["event_ts"], **event["telemetry"]}
            for event in events
            if event["container_id"] == profile.container_id
        ]

        result = build_arbitrage_recommendation(profile.container_id, profile.commodity, readings)

        self.assertEqual(result["recommendation"], "CONTINUE")
        self.assertEqual(result["recommended_market"], "Hyderabad")
        self.assertEqual(result["temperature_degree_hours"], 0.0)
        self.assertEqual(result["priority_status"], "STABLE")

    def test_market_with_insufficient_shelf_life_buffer_is_not_feasible(self) -> None:
        option = MarketOption(
            "CONT-TEST",
            "Distant Market",
            "secondary",
            travel_hours=70.0,
            distance_km=2500.0,
            market_price_inr_per_kg=250.0,
            handling_cost_inr_per_kg=0.0,
        )

        result = evaluate_market_option(option, quality_now_pct=50.0, rule=COMMODITY_RULES["avocado"])

        self.assertEqual(result["time_to_spoilage_hours"], 60.0)
        self.assertEqual(result["shelf_life_buffer_hours"], -10.0)
        self.assertEqual(result["market_feasibility"], "NOT_FEASIBLE")


if __name__ == "__main__":
    unittest.main()

