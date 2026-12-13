# Week 1 Write-Up — IoT Streaming Foundation

## Goal

The Week 1 objective was to create the ingestion foundation for AtmoSync: generate micro-climate telemetry, publish it in a streaming-friendly format, and define durable raw storage in Snowflake.

## Work completed

- Built a Python telemetry simulator in `src/atmosync/simulation/sensor_simulator.py`.
- Defined three sample perishable-container profiles with route and commodity metadata.
- Produced JSON-compatible events containing event ID, event timestamp, container ID, route ID, commodity, destination market, temperature, humidity, and vibration.
- Added controlled temperature drift for Container A so the later analytics layer has a realistic at-risk scenario to analyse.
- Built a Kafka producer in `src/atmosync/streaming/kafka_producer.py` with a dry-run mode for local verification.
- Added `docker-compose.yml` services for Kafka and the local supporting services.
- Defined the Snowflake database, raw schema, role structure, warehouse, and `RAW_IOT_TELEMETRY` table in `sql/snowflake/00_bootstrap.sql`.
- Implemented an idempotent Snowflake loader that preserves the original event payload as a `VARIANT` value.

## Why this work was needed

The simulator provides repeatable data without relying on physical sensors. Kafka supports streaming delivery, while the raw Snowflake table preserves the source event and Kafka metadata for traceability. This separation makes it possible to validate raw data before transformations and analytics are applied.

## Evidence for review

```bash
make simulate
make dry-run
make test
```

The dry-run command prints JSON events without requiring a Kafka broker. The unit tests validate the event contract, deterministic seed behaviour, and controlled Container A drift.

## Connected-environment note

Running Kafka and loading Snowflake require valid environment configuration and a Snowflake account. The repository includes the implementation and setup assets; the local test commands do not claim that external services are running.

### Follow-up connected validation

In the final bounded validation, the Week 1 Kafka/Snowflake foundation was exercised with a 12-event load and a separate 300-event burst. The burst reconciled to 300 Snowflake RAW rows and both test consumer groups ended at lag 0. See [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md).
