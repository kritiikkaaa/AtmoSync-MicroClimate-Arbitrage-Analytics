"""Serve the self-contained AtmoSync Week 4 local dashboard on localhost.

This browser view uses the project's deterministic simulator so it is useful in
a classroom/demo setting without Kafka, Snowflake, or Superset credentials. It
does not replace the documented Superset integration; it is an honest local
presentation layer for the implemented Week 1–4 data contract.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from atmosync.analytics.spoilage_arbitrage import build_arbitrage_recommendation
from atmosync.simulation.sensor_simulator import (
    CONTAINER_PROFILES,
    EVENT_INTERVAL_MINUTES,
    TelemetrySimulator,
)

WEB_DIRECTORY = Path(__file__).with_name("web")
DEFAULT_EVENT_COUNT = 135
SIMULATOR_SEED = 42
LOCAL_MODEL_VERSION = "atmosync-local-prototype-v5"
MAX_SCENARIO_TEMPERATURE_OFFSET_C = 5.0
DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG = 3.0
MAX_REROUTE_MINIMUM_GAIN_INR_PER_KG = 10.0
DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS = 2.0
MAX_MINIMUM_SHELF_LIFE_BUFFER_HOURS = 12.0
REQUIRED_TELEMETRY_FIELDS = ("temperature_c", "humidity_pct", "vibration_g")
DECISION_REPORT_FIELDS = (
    "generated_at",
    "run_fingerprint",
    "temperature_offset_c",
    "reroute_minimum_gain_inr_per_kg",
    "minimum_shelf_life_buffer_hours",
    "priority_rank",
    "container_id",
    "commodity",
    "quality_now_pct",
    "remaining_shelf_life_hours",
    "spoilage_risk_score",
    "primary_market",
    "primary_value_inr_per_kg",
    "recommended_market",
    "recommended_market_feasibility",
    "recommended_shelf_life_buffer_hours",
    "recommended_value_inr_per_kg",
    "arbitrage_margin_inr_per_kg",
    "recommendation",
    "priority_status",
    "reason",
)
SCENARIO_COMPARISON_REPORT_FIELDS = (
    "generated_at",
    "run_fingerprint",
    "temperature_offset_c",
    "reroute_minimum_gain_inr_per_kg",
    "minimum_shelf_life_buffer_hours",
    "overall_readiness",
    "container_id",
    "commodity",
    "container_readiness",
    "baseline_recommendation",
    "baseline_priority_status",
    "scenario_recommendation",
    "scenario_priority_status",
    "baseline_quality_now_pct",
    "scenario_quality_now_pct",
    "quality_delta_pct_points",
    "baseline_remaining_shelf_life_hours",
    "scenario_remaining_shelf_life_hours",
    "shelf_life_delta_hours",
    "baseline_spoilage_risk_score",
    "scenario_spoilage_risk_score",
    "risk_delta_pct_points",
    "impact",
    "missing_input_count",
    "cadence_anomaly_count",
)


def _temperature_status(temperature_c: float) -> str:
    if temperature_c > 7:
        return "At risk"
    if temperature_c < 2:
        return "Cold alert"
    return "Stable"


def create_dashboard_snapshot(
    event_count: int = DEFAULT_EVENT_COUNT,
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Create browser-ready telemetry, health, and scenario data."""

    if event_count < len(CONTAINER_PROFILES):
        raise ValueError("event_count must include at least one reading per container")
    if not 0.0 <= temperature_offset_c <= MAX_SCENARIO_TEMPERATURE_OFFSET_C:
        raise ValueError(
            f"temperature_offset_c must be between 0 and {MAX_SCENARIO_TEMPERATURE_OFFSET_C}"
        )
    if not 0.0 <= reroute_minimum_gain_inr_per_kg <= MAX_REROUTE_MINIMUM_GAIN_INR_PER_KG:
        raise ValueError(
            "reroute_minimum_gain_inr_per_kg must be between 0 and "
            f"{MAX_REROUTE_MINIMUM_GAIN_INR_PER_KG}"
        )
    if not 0.0 <= minimum_shelf_life_buffer_hours <= MAX_MINIMUM_SHELF_LIFE_BUFFER_HOURS:
        raise ValueError(
            "minimum_shelf_life_buffer_hours must be between 0 and "
            f"{MAX_MINIMUM_SHELF_LIFE_BUFFER_HOURS}"
        )

    start_time = datetime.now(timezone.utc) - timedelta(
        minutes=(event_count - 1) * EVENT_INTERVAL_MINUTES
    )
    baseline_events = list(
        TelemetrySimulator(seed=SIMULATOR_SEED, start_time=start_time).events(event_count)
    )
    events: list[dict[str, object]] = []
    for baseline_event in baseline_events:
        telemetry = baseline_event["telemetry"]
        assert isinstance(telemetry, dict)
        adjusted_telemetry = dict(telemetry)
        adjusted_telemetry["temperature_c"] = round(
            float(adjusted_telemetry["temperature_c"]) + temperature_offset_c,
            2,
        )
        events.append({**baseline_event, "telemetry": adjusted_telemetry})
    readings_by_container: dict[str, list[dict[str, object]]] = defaultdict(list)
    latest_by_container: dict[str, dict[str, object]] = {}
    raw_rows: list[dict[str, object]] = []

    for event in events:
        telemetry = event["telemetry"]
        assert isinstance(telemetry, dict)
        temperature_c = float(telemetry["temperature_c"])
        reading = {
            "event_id": event["event_id"],
            "event_ts": event["event_ts"],
            "temperature_c": temperature_c,
            "humidity_pct": float(telemetry["humidity_pct"]),
            "vibration_g": float(telemetry["vibration_g"]),
            "status": _temperature_status(temperature_c),
        }
        container_id = str(event["container_id"])
        readings_by_container[container_id].append(reading)
        latest_by_container[container_id] = {**event, **reading}
        raw_rows.append(
            {
                "event_id": event["event_id"],
                "event_ts": event["event_ts"],
                "container_id": event["container_id"],
                "route_id": event["route_id"],
                "commodity": event["commodity"],
                "destination_market": event["destination_market"],
                "temperature_c": temperature_c,
                "humidity_pct": float(telemetry["humidity_pct"]),
                "vibration_g": float(telemetry["vibration_g"]),
                "status": _temperature_status(temperature_c),
            }
        )

    containers = []
    recommendations = []
    for profile in CONTAINER_PROFILES:
        latest = latest_by_container[profile.container_id]
        telemetry = latest["telemetry"]
        assert isinstance(telemetry, dict)
        recommendation = build_arbitrage_recommendation(
            profile.container_id,
            profile.commodity,
            readings_by_container[profile.container_id],
            reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        )
        recommendations.append(recommendation)
        containers.append(
            {
                "container_id": profile.container_id,
                "route_id": profile.route_id,
                "commodity": profile.commodity,
                "origin": profile.origin,
                "destination_market": profile.destination_market,
                "temperature_c": latest["temperature_c"],
                "humidity_pct": latest["humidity_pct"],
                "vibration_g": latest["vibration_g"],
                "status": latest["status"],
                "last_seen": latest["event_ts"],
                "recommendation": recommendation["recommendation"],
                "recommended_market": recommendation["recommended_market"],
            }
        )

    at_risk_events = [row for row in raw_rows if row["status"] == "At risk"]
    recommendations.sort(
        key=lambda recommendation: (
            recommendation["priority_status"] != "URGENT",
            -float(recommendation["spoilage_risk_score"]),
            -float(recommendation["arbitrage_margin_inr_per_kg"]),
        )
    )
    for rank, recommendation in enumerate(recommendations, start=1):
        recommendation["priority_rank"] = rank
    return {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "mode": "Local review demo — Week 4 automation and decision readiness",
        "scenario": {
            "temperature_offset_c": round(temperature_offset_c, 1),
            "label": (
                "Baseline scenario"
                if temperature_offset_c == 0
                else f"Stress test: +{temperature_offset_c:.1f}°C applied to all simulated readings"
            ),
        },
        "policy": {
            "reroute_minimum_gain_inr_per_kg": round(
                reroute_minimum_gain_inr_per_kg, 1
            ),
            "minimum_shelf_life_buffer_hours": round(
                minimum_shelf_life_buffer_hours, 1
            ),
        },
        "total_readings": len(events),
        "container_count": len(CONTAINER_PROFILES),
        "at_risk_events": len(at_risk_events),
        "at_risk_containers": sum(1 for row in containers if row["status"] == "At risk"),
        "reroute_recommendations": sum(
            1 for recommendation in recommendations if recommendation["recommendation"] == "REROUTE"
        ),
        "urgent_decisions": sum(
            1 for recommendation in recommendations if recommendation["priority_status"] == "URGENT"
        ),
        "value_protected_inr_per_kg": round(
            sum(
                max(0.0, float(recommendation["arbitrage_margin_inr_per_kg"]))
                for recommendation in recommendations
                if recommendation["recommendation"] == "REROUTE"
            ),
            2,
        ),
        "containers": containers,
        "recommendations": recommendations,
        "top_priority": recommendations[0],
        "readings_by_container": dict(readings_by_container),
        "recent_alerts": list(reversed(at_risk_events[-6:])),
        "raw_rows": list(reversed(raw_rows[-12:])),
    }


def _build_run_manifest(snapshot: dict[str, object]) -> dict[str, object]:
    """Describe the deterministic local configuration behind a dashboard output."""

    scenario = snapshot["scenario"]
    policy = snapshot["policy"]
    assert isinstance(scenario, dict)
    assert isinstance(policy, dict)
    configuration = {
        "data_mode": "local_synthetic",
        "model_version": LOCAL_MODEL_VERSION,
        "simulator_seed": SIMULATOR_SEED,
        "event_count": snapshot["total_readings"],
        "source_event_interval_minutes": EVENT_INTERVAL_MINUTES,
        "per_container_cadence_minutes": EVENT_INTERVAL_MINUTES * len(CONTAINER_PROFILES),
        "scenario": {"temperature_offset_c": scenario["temperature_offset_c"]},
        "policy": {
            "reroute_minimum_gain_inr_per_kg": policy[
                "reroute_minimum_gain_inr_per_kg"
            ],
            "minimum_shelf_life_buffer_hours": policy[
                "minimum_shelf_life_buffer_hours"
            ],
        },
    }
    run_fingerprint = hashlib.sha256(
        json.dumps(configuration, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16].upper()
    return {
        "generated_at": snapshot["generated_at"],
        "run_fingerprint": run_fingerprint,
        **configuration,
    }


def create_run_manifest(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Return a portable manifest for the selected local demo configuration."""

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    return _build_run_manifest(snapshot)


def create_decision_guardrail_trace(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Show how freshness and value guardrails produce each local decision."""

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    policy = snapshot["policy"]
    recommendations = snapshot["recommendations"]
    assert isinstance(policy, dict)
    assert isinstance(recommendations, list)
    reroute_threshold = float(policy["reroute_minimum_gain_inr_per_kg"])
    shelf_life_threshold = float(policy["minimum_shelf_life_buffer_hours"])
    trace_rows = []

    for recommendation in recommendations:
        market_options = recommendation["market_options"]
        assert isinstance(market_options, list)
        primary = next(
            option for option in market_options if option["option_type"] == "primary"
        )
        feasible_options = [
            option for option in market_options if option["market_feasibility"] == "FEASIBLE"
        ]
        candidate_options = feasible_options or market_options
        candidate = max(
            candidate_options,
            key=lambda option: float(option["recoverable_value_inr_per_kg"]),
        )
        candidate_is_secondary = candidate["option_type"] == "secondary"
        candidate_is_feasible = candidate["market_feasibility"] == "FEASIBLE"
        value_gain = round(
            float(candidate["recoverable_value_inr_per_kg"])
            - float(primary["recoverable_value_inr_per_kg"]),
            2,
        )
        freshness_guard = "PASS" if candidate_is_feasible else "BLOCKED"
        if not candidate_is_feasible:
            value_guard = "BLOCKED"
        elif not candidate_is_secondary:
            value_guard = "NOT_REQUIRED"
        elif value_gain >= reroute_threshold:
            value_guard = "PASS"
        else:
            value_guard = "BELOW_THRESHOLD"
        action = str(recommendation["recommendation"])
        outcome = {
            "REROUTE": "REROUTE_APPROVED",
            "ESCALATE": "MANUAL_ESCALATION",
            "CONTINUE": "RETAIN_PRIMARY",
        }[action]
        trace_rows.append(
            {
                "container_id": recommendation["container_id"],
                "commodity": recommendation["commodity"],
                "candidate_market": candidate["market"],
                "candidate_basis": (
                    "HIGHEST_VALUE_FEASIBLE"
                    if feasible_options
                    else "HIGHEST_VALUE_AVAILABLE"
                ),
                "candidate_shelf_life_buffer_hours": candidate[
                    "shelf_life_buffer_hours"
                ],
                "minimum_shelf_life_buffer_hours": shelf_life_threshold,
                "freshness_guard": freshness_guard,
                "candidate_value_inr_per_kg": candidate["recoverable_value_inr_per_kg"],
                "primary_value_inr_per_kg": primary["recoverable_value_inr_per_kg"],
                "candidate_value_gain_inr_per_kg": value_gain,
                "reroute_minimum_gain_inr_per_kg": reroute_threshold,
                "value_guard": value_guard,
                "recommendation": action,
                "outcome": outcome,
                "reason": recommendation["reason"],
            }
        )

    return {
        "generated_at": snapshot["generated_at"],
        "scenario": snapshot["scenario"],
        "policy": policy,
        "trace_rows": trace_rows,
    }


def create_data_quality_summary(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Check whether local telemetry inputs are complete enough for a demo decision."""

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    readings_by_container = snapshot["readings_by_container"]
    assert isinstance(readings_by_container, dict)
    expected_readings = max(len(readings) for readings in readings_by_container.values())
    expected_container_cadence_minutes = EVENT_INTERVAL_MINUTES * len(CONTAINER_PROFILES)
    container_checks = []

    for container_id, readings in readings_by_container.items():
        assert isinstance(readings, list)
        timestamps = [
            datetime.fromisoformat(str(row["event_ts"]).replace("Z", "+00:00"))
            for row in readings
        ]
        cadence_minutes = [
            (right - left).total_seconds() / 60
            for left, right in zip(timestamps, timestamps[1:])
        ]
        sorted_cadence = sorted(cadence_minutes)
        median_cadence_minutes = (
            sorted_cadence[len(sorted_cadence) // 2] if sorted_cadence else 0.0
        )
        cadence_anomaly_count = sum(
            1
            for cadence in cadence_minutes
            if abs(cadence - expected_container_cadence_minutes) > 0.01
        )
        missing_input_count = sum(
            1
            for row in readings
            for field in REQUIRED_TELEMETRY_FIELDS
            if row.get(field) is None
        )
        coverage_pct = round(len(readings) / expected_readings * 100, 1)
        readiness = (
            "READY"
            if (
                len(readings) >= 2
                and coverage_pct == 100.0
                and missing_input_count == 0
                and cadence_anomaly_count == 0
            )
            else "REVIEW_DATA"
        )
        container_checks.append(
            {
                "container_id": container_id,
                "reading_count": len(readings),
                "expected_reading_count": expected_readings,
                "coverage_pct": coverage_pct,
                "median_cadence_minutes": round(median_cadence_minutes, 2),
                "missing_input_count": missing_input_count,
                "cadence_anomaly_count": cadence_anomaly_count,
                "readiness": readiness,
            }
        )

    containers_ready = sum(
        1 for check in container_checks if check["readiness"] == "READY"
    )
    return {
        "generated_at": snapshot["generated_at"],
        "scenario": snapshot["scenario"],
        "policy": snapshot["policy"],
        "readiness": "READY" if containers_ready == len(container_checks) else "REVIEW_DATA",
        "containers_ready": containers_ready,
        "container_count": len(container_checks),
        "required_fields": list(REQUIRED_TELEMETRY_FIELDS),
        "expected_cadence_minutes": expected_container_cadence_minutes,
        "container_checks": container_checks,
    }


def create_scenario_comparison(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Compare the selected synthetic scenario with an untouched baseline."""

    baseline = create_dashboard_snapshot(
        temperature_offset_c=0.0,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    scenario = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    baseline_recommendations = {
        str(row["container_id"]): row for row in baseline["recommendations"]
    }
    comparison_rows = []
    for scenario_row in scenario["recommendations"]:
        container_id = str(scenario_row["container_id"])
        baseline_row = baseline_recommendations[container_id]
        baseline_action = str(baseline_row["recommendation"])
        scenario_action = str(scenario_row["recommendation"])
        risk_delta = round(
            float(scenario_row["spoilage_risk_score"])
            - float(baseline_row["spoilage_risk_score"]),
            2,
        )
        if scenario_action == "ESCALATE" and baseline_action != "ESCALATE":
            impact = "ESCALATED"
        elif scenario_action != baseline_action:
            impact = "DECISION_CHANGED"
        elif risk_delta > 0:
            impact = "RISK_INCREASED"
        else:
            impact = "NO_CHANGE"
        comparison_rows.append(
            {
                "container_id": container_id,
                "commodity": scenario_row["commodity"],
                "baseline_recommendation": baseline_action,
                "baseline_priority_status": baseline_row["priority_status"],
                "scenario_recommendation": scenario_action,
                "scenario_priority_status": scenario_row["priority_status"],
                "baseline_quality_now_pct": baseline_row["quality_now_pct"],
                "scenario_quality_now_pct": scenario_row["quality_now_pct"],
                "quality_delta_pct_points": round(
                    float(scenario_row["quality_now_pct"])
                    - float(baseline_row["quality_now_pct"]),
                    2,
                ),
                "baseline_remaining_shelf_life_hours": baseline_row[
                    "remaining_shelf_life_hours"
                ],
                "scenario_remaining_shelf_life_hours": scenario_row[
                    "remaining_shelf_life_hours"
                ],
                "shelf_life_delta_hours": round(
                    float(scenario_row["remaining_shelf_life_hours"])
                    - float(baseline_row["remaining_shelf_life_hours"]),
                    2,
                ),
                "baseline_spoilage_risk_score": baseline_row["spoilage_risk_score"],
                "scenario_spoilage_risk_score": scenario_row["spoilage_risk_score"],
                "risk_delta_pct_points": risk_delta,
                "impact": impact,
            }
        )

    return {
        "generated_at": scenario["generated_at"],
        "baseline": {
            "scenario": baseline["scenario"],
            "at_risk_events": baseline["at_risk_events"],
            "urgent_decisions": baseline["urgent_decisions"],
        },
        "scenario": {
            "scenario": scenario["scenario"],
            "at_risk_events": scenario["at_risk_events"],
            "urgent_decisions": scenario["urgent_decisions"],
        },
        "policy": scenario["policy"],
        "decision_changes": sum(
            1
            for row in comparison_rows
            if row["baseline_recommendation"] != row["scenario_recommendation"]
        ),
        "escalations": sum(1 for row in comparison_rows if row["impact"] == "ESCALATED"),
        "comparison_rows": comparison_rows,
    }


def create_action_playbook(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Translate local model outcomes into non-executing reviewer checklists."""

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    data_quality = create_data_quality_summary(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    playbook_rows = []
    for recommendation in snapshot["recommendations"]:
        action = str(recommendation["recommendation"])
        if action == "ESCALATE":
            review_state = "MANUAL_REVIEW_REQUIRED"
            steps = [
                "Do not select a market automatically.",
                "Review cargo condition and available logistics options with an authorised reviewer.",
                "Record the final manual resolution in the operations process.",
            ]
        elif action == "REROUTE":
            review_state = "CONFIRM_REROUTE"
            steps = [
                "Verify the secondary-market and logistics assumptions with an authorised reviewer.",
                "Confirm the reroute through the approved operations process.",
                "Continue monitoring telemetry after the route decision is recorded.",
            ]
        else:
            review_state = "CONTINUE_MONITORING"
            steps = [
                "Retain the planned market under the current prototype assumptions.",
                "Review the next telemetry cycle for a change in risk or feasibility.",
                "Record any exception through the approved operations process.",
            ]
        playbook_rows.append(
            {
                "container_id": recommendation["container_id"],
                "commodity": recommendation["commodity"],
                "recommendation": action,
                "priority_status": recommendation["priority_status"],
                "review_state": review_state,
                "reason": recommendation["reason"],
                "suggested_steps": steps,
            }
        )

    return {
        "generated_at": snapshot["generated_at"],
        "scenario": snapshot["scenario"],
        "policy": snapshot["policy"],
        "data_readiness": data_quality["readiness"],
        "playbook_rows": playbook_rows,
    }


def create_decision_report_rows(snapshot: dict[str, object]) -> list[dict[str, object]]:
    """Create a portable, auditable analyst handoff from a dashboard snapshot."""

    generated_at = snapshot["generated_at"]
    recommendations = snapshot["recommendations"]
    scenario = snapshot["scenario"]
    policy = snapshot["policy"]
    manifest = _build_run_manifest(snapshot)
    assert isinstance(recommendations, list)
    assert isinstance(scenario, dict)
    assert isinstance(policy, dict)
    return [
        {
            "generated_at": generated_at,
            "run_fingerprint": manifest["run_fingerprint"],
            "temperature_offset_c": scenario["temperature_offset_c"],
            "reroute_minimum_gain_inr_per_kg": policy[
                "reroute_minimum_gain_inr_per_kg"
            ],
            "minimum_shelf_life_buffer_hours": policy[
                "minimum_shelf_life_buffer_hours"
            ],
            **{
                field: recommendation[field]
                for field in DECISION_REPORT_FIELDS
                if field
                not in {
                    "generated_at",
                    "run_fingerprint",
                    "temperature_offset_c",
                    "reroute_minimum_gain_inr_per_kg",
                    "minimum_shelf_life_buffer_hours",
                }
            },
        }
        for recommendation in recommendations
    ]


def create_decision_report_csv(snapshot: dict[str, object]) -> str:
    """Serialize the current ranked decisions as a standard CSV download."""

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=DECISION_REPORT_FIELDS)
    writer.writeheader()
    writer.writerows(create_decision_report_rows(snapshot))
    return output.getvalue()


def create_review_evidence_package(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Bundle the selected local review outputs into one portable JSON record."""

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    manifest = _build_run_manifest(snapshot)
    return {
        "package_type": "atmosync_local_review_evidence",
        "package_version": 1,
        "generated_at": snapshot["generated_at"],
        "scope_notice": (
            "Local synthetic prototype evidence only. This package does not represent "
            "live telemetry, an approved trade, or an executed operational action."
        ),
        "manifest": manifest,
        "dashboard_snapshot": snapshot,
        "decision_report_rows": create_decision_report_rows(snapshot),
        "data_quality": create_data_quality_summary(
            temperature_offset_c=temperature_offset_c,
            reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        ),
        "decision_guardrails": create_decision_guardrail_trace(
            temperature_offset_c=temperature_offset_c,
            reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        ),
        "action_playbook": create_action_playbook(
            temperature_offset_c=temperature_offset_c,
            reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        ),
        "scenario_comparison": create_scenario_comparison(
            temperature_offset_c=temperature_offset_c,
            reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
        ),
    }


def create_alert_preview(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> dict[str, object]:
    """Return the exact Week 4 alert candidates without contacting any channel."""

    # Imported lazily to keep the dashboard independent from notification adapters.
    from atmosync.alerts.alert_service import AlertPolicy, run_alert_cycle

    snapshot = create_dashboard_snapshot(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    return run_alert_cycle(
        snapshot,
        AlertPolicy(
            minimum_reroute_margin_inr_per_kg=reroute_minimum_gain_inr_per_kg
        ),
        dry_run=True,
        log_file=None,
    )


def create_scenario_comparison_report_rows(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> list[dict[str, object]]:
    """Create an auditable baseline-versus-scenario evidence record."""

    comparison = create_scenario_comparison(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    data_quality = create_data_quality_summary(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    manifest = create_run_manifest(
        temperature_offset_c=temperature_offset_c,
        reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
        minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
    )
    checks_by_container = {
        str(check["container_id"]): check for check in data_quality["container_checks"]
    }
    scenario = comparison["scenario"]
    assert isinstance(scenario, dict)
    scenario_metadata = scenario["scenario"]
    policy = comparison["policy"]
    assert isinstance(scenario_metadata, dict)
    assert isinstance(policy, dict)

    return [
        {
            "generated_at": comparison["generated_at"],
            "run_fingerprint": manifest["run_fingerprint"],
            "temperature_offset_c": scenario_metadata["temperature_offset_c"],
            "reroute_minimum_gain_inr_per_kg": policy[
                "reroute_minimum_gain_inr_per_kg"
            ],
            "minimum_shelf_life_buffer_hours": policy[
                "minimum_shelf_life_buffer_hours"
            ],
            "overall_readiness": data_quality["readiness"],
            "container_id": row["container_id"],
            "commodity": row["commodity"],
            "container_readiness": checks_by_container[str(row["container_id"])]["readiness"],
            "baseline_recommendation": row["baseline_recommendation"],
            "baseline_priority_status": row["baseline_priority_status"],
            "scenario_recommendation": row["scenario_recommendation"],
            "scenario_priority_status": row["scenario_priority_status"],
            "baseline_quality_now_pct": row["baseline_quality_now_pct"],
            "scenario_quality_now_pct": row["scenario_quality_now_pct"],
            "quality_delta_pct_points": row["quality_delta_pct_points"],
            "baseline_remaining_shelf_life_hours": row[
                "baseline_remaining_shelf_life_hours"
            ],
            "scenario_remaining_shelf_life_hours": row[
                "scenario_remaining_shelf_life_hours"
            ],
            "shelf_life_delta_hours": row["shelf_life_delta_hours"],
            "baseline_spoilage_risk_score": row["baseline_spoilage_risk_score"],
            "scenario_spoilage_risk_score": row["scenario_spoilage_risk_score"],
            "risk_delta_pct_points": row["risk_delta_pct_points"],
            "impact": row["impact"],
            "missing_input_count": checks_by_container[str(row["container_id"])][
                "missing_input_count"
            ],
            "cadence_anomaly_count": checks_by_container[str(row["container_id"])][
                "cadence_anomaly_count"
            ],
        }
        for row in comparison["comparison_rows"]
    ]


def create_scenario_comparison_report_csv(
    temperature_offset_c: float = 0.0,
    reroute_minimum_gain_inr_per_kg: float = DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG,
    minimum_shelf_life_buffer_hours: float = DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS,
) -> str:
    """Serialize the Day 8 scenario evidence record as a standard CSV."""

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=SCENARIO_COMPARISON_REPORT_FIELDS)
    writer.writeheader()
    writer.writerows(
        create_scenario_comparison_report_rows(
            temperature_offset_c,
            reroute_minimum_gain_inr_per_kg,
            minimum_shelf_life_buffer_hours,
        )
    )
    return output.getvalue()


class AtmoSyncDashboardHandler(SimpleHTTPRequestHandler):
    """Serve dashboard assets and a fresh synthetic telemetry snapshot endpoint."""

    def __init__(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        super().__init__(*args, directory=str(WEB_DIRECTORY), **kwargs)

    def do_GET(self) -> None:  # noqa: N802
        request = urlparse(self.path)
        request_path = request.path
        if request_path in {
            "/api/dashboard",
            "/api/decision-report.csv",
            "/api/scenario-comparison",
            "/api/data-quality",
            "/api/scenario-comparison-report.csv",
            "/api/action-playbook",
            "/api/run-manifest",
            "/api/decision-guardrails",
            "/api/review-evidence.json",
            "/api/alert-preview",
        }:
            try:
                query = parse_qs(request.query)
                temperature_offset_c = float(query.get("temperature_offset", ["0"])[0])
                reroute_minimum_gain_inr_per_kg = float(
                    query.get(
                        "reroute_minimum_gain",
                        [str(DEFAULT_REROUTE_MINIMUM_GAIN_INR_PER_KG)],
                    )[0]
                )
                minimum_shelf_life_buffer_hours = float(
                    query.get(
                        "minimum_shelf_life_buffer",
                        [str(DEFAULT_MINIMUM_SHELF_LIFE_BUFFER_HOURS)],
                    )[0]
                )
                create_dashboard_snapshot(
                    event_count=len(CONTAINER_PROFILES) * 2,
                    temperature_offset_c=temperature_offset_c,
                    reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                    minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
                )
            except ValueError as exc:
                self.send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
        if request_path == "/api/dashboard":
            snapshot = create_dashboard_snapshot(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(snapshot, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/decision-report.csv":
            snapshot = create_dashboard_snapshot(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = create_decision_report_csv(snapshot).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=atmosync-decision-report.csv")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/scenario-comparison":
            comparison = create_scenario_comparison(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(comparison, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/data-quality":
            data_quality = create_data_quality_summary(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(data_quality, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/scenario-comparison-report.csv":
            payload = create_scenario_comparison_report_csv(
                temperature_offset_c,
                reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours,
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition",
                "attachment; filename=atmosync-scenario-comparison-report.csv",
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/action-playbook":
            playbook = create_action_playbook(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(playbook, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/run-manifest":
            manifest = create_run_manifest(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/decision-guardrails":
            guardrails = create_decision_guardrail_trace(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(guardrails, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/review-evidence.json":
            evidence_package = create_review_evidence_package(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(evidence_package, indent=2).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header(
                "Content-Disposition",
                "attachment; filename=atmosync-review-evidence.json",
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/api/alert-preview":
            alert_preview = create_alert_preview(
                temperature_offset_c=temperature_offset_c,
                reroute_minimum_gain_inr_per_kg=reroute_minimum_gain_inr_per_kg,
                minimum_shelf_life_buffer_hours=minimum_shelf_life_buffer_hours,
            )
            payload = json.dumps(alert_preview, separators=(",", ":")).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if request_path == "/":
            self.path = "/index.html"
        else:
            self.path = request_path
        super().do_GET()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the AtmoSync Week 4 local review dashboard."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Local port to use (default: 8000).")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not 1 <= args.port <= 65535:
        raise SystemExit("--port must be between 1 and 65535")
    server = ThreadingHTTPServer((args.host, args.port), AtmoSyncDashboardHandler)
    print(f"AtmoSync dashboard is running at http://{args.host}:{args.port}")
    print("Press Ctrl+C in this terminal to stop the dashboard.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAtmoSync dashboard stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

