"""Consume Kafka telemetry and persist immutable raw payloads in Snowflake.

The loader commits Kafka offsets only after its current batch has been inserted.
It includes a no-credential dry-run validator so the ELT event contract can be
checked locally before a broker or Snowflake account is configured.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Any

from atmosync.runtime_env import load_local_environment
from atmosync.simulation.sensor_simulator import TelemetrySimulator
from atmosync.streaming.kafka_consumer import validate_event

DEFAULT_TOPIC = "atmosync.telemetry.v1"
RAW_MERGE = """
MERGE INTO RAW_IOT_TELEMETRY AS target
USING (
    SELECT
        %s AS EVENT_ID,
        %s AS EVENT_TS,
        %s AS CONTAINER_ID,
        %s AS KAFKA_TOPIC,
        %s AS KAFKA_PARTITION,
        %s AS KAFKA_OFFSET,
        PARSE_JSON(%s) AS PAYLOAD
) AS source
ON target.EVENT_ID = source.EVENT_ID
WHEN NOT MATCHED THEN INSERT
    (EVENT_ID, EVENT_TS, CONTAINER_ID, KAFKA_TOPIC, KAFKA_PARTITION, KAFKA_OFFSET, PAYLOAD)
VALUES
    (source.EVENT_ID, source.EVENT_TS, source.CONTAINER_ID, source.KAFKA_TOPIC,
     source.KAFKA_PARTITION, source.KAFKA_OFFSET, source.PAYLOAD)
"""


@dataclass(frozen=True)
class LoaderConfig:
    bootstrap_servers: str
    topic: str
    group_id: str
    batch_size: int
    account: str
    user: str
    password: str
    role: str
    warehouse: str
    database: str
    schema: str

    @classmethod
    def from_environment(cls, args: argparse.Namespace) -> "LoaderConfig":
        required = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD")
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
        return cls(
            bootstrap_servers=args.bootstrap_servers,
            topic=args.topic,
            group_id=args.group_id,
            batch_size=args.batch_size,
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            role=os.getenv("SNOWFLAKE_INGEST_ROLE", "ATMOSYNC_INGESTOR"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "ATMOSYNC_WH"),
            database=os.getenv("SNOWFLAKE_DATABASE", "ATMOSYNC"),
            schema=os.getenv("SNOWFLAKE_RAW_SCHEMA", "RAW"),
        )


def _load_clients():
    try:
        from kafka import KafkaConsumer  # type: ignore[import-not-found]
        import snowflake.connector  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt before running the Snowflake loader.") from exc
    return KafkaConsumer, snowflake.connector


def _row_from_message(message: Any) -> tuple[object, ...]:
    payload = message.value
    payload = validate_event(payload)
    return (
        payload["event_id"],
        payload["event_ts"],
        payload["container_id"],
        message.topic,
        message.partition,
        message.offset,
        json.dumps(payload, separators=(",", ":")),
    )


def validate_loader_contract(event_count: int, seed: int = 42) -> dict[str, object]:
    """Validate the exact JSON fields the loader will persist, without clients."""

    if event_count <= 0:
        raise ValueError("event_count must be positive")
    validated = 0
    for event in TelemetrySimulator(seed=seed).events(event_count):
        validate_event(event)
        validated += 1
    return {
        "mode": "dry_run",
        "validated_events": validated,
        "raw_target": "ATMOSYNC.RAW.RAW_IOT_TELEMETRY",
        "status": "validated",
    }


def load(config: LoaderConfig, max_messages: int | None = None) -> int:
    KafkaConsumer, snowflake = _load_clients()
    consumer = KafkaConsumer(
        config.topic,
        bootstrap_servers=config.bootstrap_servers,
        group_id=config.group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    connection = snowflake.connect(
        account=config.account,
        user=config.user,
        password=config.password,
        role=config.role,
        warehouse=config.warehouse,
        database=config.database,
        schema=config.schema,
    )
    loaded = 0
    batch: list[tuple[object, ...]] = []
    try:
        for message in consumer:
            batch.append(_row_from_message(message))
            if max_messages is not None and loaded + len(batch) >= max_messages:
                batch = batch[: max_messages - loaded]
            if len(batch) >= config.batch_size or (max_messages is not None and loaded + len(batch) >= max_messages):
                with connection.cursor() as cursor:
                    cursor.executemany(RAW_MERGE, batch)
                connection.commit()
                consumer.commit()
                loaded += len(batch)
                print(f"Loaded {loaded} message(s)", file=sys.stderr)
                batch = []
            if max_messages is not None and loaded >= max_messages:
                break
        return loaded
    finally:
        if batch:
            with connection.cursor() as cursor:
                cursor.executemany(RAW_MERGE, batch)
            connection.commit()
            consumer.commit()
            loaded += len(batch)
        connection.close()
        consumer.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Load AtmoSync Kafka telemetry into Snowflake raw storage.")
    parser.add_argument("--bootstrap-servers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TELEMETRY_TOPIC", DEFAULT_TOPIC))
    parser.add_argument("--group-id", default="atmosync-snowflake-loader-v1")
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--max-messages", type=int, help="Stop after this number of records.")
    parser.add_argument("--dry-run", action="store_true", help="Validate source payloads without Kafka or Snowflake.")
    parser.add_argument("--count", type=int, default=10, help="Dry-run event count.")
    parser.add_argument("--seed", type=int, default=42, help="Dry-run simulator seed.")
    return parser


def main() -> int:
    load_local_environment()
    args = build_parser().parse_args()
    if args.batch_size <= 0 or (args.max_messages is not None and args.max_messages <= 0):
        raise SystemExit("--batch-size and --max-messages must be positive")
    if args.dry_run:
        try:
            print(json.dumps(validate_loader_contract(args.count, args.seed), sort_keys=True))
            return 0
        except ValueError as exc:
            print(f"Loader dry-run failed: {exc}", file=sys.stderr)
            return 2
    config = LoaderConfig.from_environment(args)
    loaded = load(config, args.max_messages)
    print(f"Loader finished after {loaded} message(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
