"""Validate and inspect telemetry events consumed from an AtmoSync Kafka topic."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Iterable
from typing import Any

from atmosync.runtime_env import load_local_environment
from atmosync.simulation.sensor_simulator import TelemetrySimulator

DEFAULT_TOPIC = "atmosync.telemetry.v1"
DEFAULT_BOOTSTRAP = "localhost:29092"
REQUIRED_EVENT_FIELDS = ("schema_version", "event_id", "event_ts", "container_id", "telemetry")
REQUIRED_TELEMETRY_FIELDS = ("temperature_c", "humidity_pct", "vibration_g")


def validate_event(event: object) -> dict[str, object]:
    """Validate the producer-to-loader event contract before any persistence."""

    if not isinstance(event, dict):
        raise ValueError("Kafka event must decode to a JSON object")
    missing = [field for field in REQUIRED_EVENT_FIELDS if not event.get(field)]
    if missing:
        raise ValueError(f"Kafka event is missing required field(s): {', '.join(missing)}")
    telemetry = event["telemetry"]
    if not isinstance(telemetry, dict):
        raise ValueError("Kafka event telemetry must be a JSON object")
    missing_telemetry = [field for field in REQUIRED_TELEMETRY_FIELDS if telemetry.get(field) is None]
    if missing_telemetry:
        raise ValueError(
            "Kafka event telemetry is missing required field(s): "
            + ", ".join(missing_telemetry)
        )
    for field in REQUIRED_TELEMETRY_FIELDS:
        try:
            float(telemetry[field])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Kafka telemetry field {field} must be numeric") from exc
    return event


def inspect_events(events: Iterable[object], max_messages: int | None = None) -> dict[str, object]:
    """Count a finite event stream and return an auditable validation summary."""

    accepted = 0
    containers: set[str] = set()
    for event in events:
        valid = validate_event(event)
        accepted += 1
        containers.add(str(valid["container_id"]))
        if max_messages is not None and accepted >= max_messages:
            break
    return {
        "accepted_messages": accepted,
        "container_count": len(containers),
        "container_ids": sorted(containers),
        "status": "validated",
    }


def _load_consumer() -> Any:
    try:
        from kafka import KafkaConsumer  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Kafka support is not installed. Activate the virtual environment and run "
            "pip install -r requirements.txt. Use --dry-run for an offline contract check."
        ) from exc
    return KafkaConsumer


def consume(
    bootstrap_servers: str,
    topic: str,
    group_id: str,
    max_messages: int,
) -> dict[str, object]:
    """Consume a bounded local Kafka batch and commit only after validation."""

    KafkaConsumer = _load_consumer()
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=15_000,
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    try:
        messages = []
        for message in consumer:
            messages.append(message.value)
            if len(messages) >= max_messages:
                break
        result = inspect_events(messages, max_messages=max_messages)
        if messages:
            consumer.commit()
        return {**result, "topic": topic, "bootstrap_servers": bootstrap_servers}
    finally:
        consumer.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate AtmoSync Kafka telemetry consumption.")
    parser.add_argument("--bootstrap-servers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", DEFAULT_BOOTSTRAP))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TELEMETRY_TOPIC", DEFAULT_TOPIC))
    parser.add_argument("--group-id", default="atmosync-validator-v1")
    parser.add_argument("--max-messages", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true", help="Validate simulator events without Kafka.")
    return parser


def main() -> int:
    load_local_environment()
    args = build_parser().parse_args()
    if args.max_messages <= 0:
        raise SystemExit("--max-messages must be positive")
    try:
        if args.dry_run:
            result = inspect_events(TelemetrySimulator(seed=args.seed).events(args.max_messages))
            result["mode"] = "dry_run"
        else:
            result = consume(args.bootstrap_servers, args.topic, args.group_id, args.max_messages)
            result["mode"] = "kafka"
    except (RuntimeError, ValueError) as exc:
        print(f"Kafka validation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
