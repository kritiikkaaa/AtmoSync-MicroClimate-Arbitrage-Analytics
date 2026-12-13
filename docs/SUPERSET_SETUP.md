# Apache Superset — Final Dashboard Deployment Guide

## Purpose

This guide deploys the **official connected BI deliverable**, separate from the local synthetic dashboard. The final dashboard is named **AtmoSync - Executive Micro-Climate Arbitrage** and is specified in [../superset/dataset_and_chart_specs.yml](../superset/dataset_and_chart_specs.yml).

It contains historical container routes, temperature fluctuations, live container health, at-risk containers, spoilage-risk metrics, financial arbitrage opportunities, recommended rerouting destinations, and raw-telemetry traceability.

## Prerequisites

- Docker Desktop is running.
- The local virtual environment has packages from `requirements.txt`.
- A Snowflake administrator has run `sql/snowflake/00_bootstrap.sql` and, after data is loaded, `sql/snowflake/02_week4_performance.sql` where materialized views are supported. Run the Week 4 performance file as `ACCOUNTADMIN` in the trial account.
- A Snowflake user has the `ATMOSYNC_ANALYST` role and read access granted by `sql/snowflake/01_grants.sql`.
- Telemetry has been loaded and dbt has built the models/seeds.

Never put Snowflake passwords, webhook URLs, or SMTP passwords in this repository. Use a local `.env` that remains ignored by Git.

## 1. Start local services

Docker Compose now supplies a development-only Superset secret fallback, so do **not** run `source .env` first. Docker Compose reads `.env` automatically if it exists.

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
docker compose up -d --build
docker compose ps
```

Wait until the `superset` service is running in `docker compose ps`, then open `http://localhost:8088`. The local development defaults are `admin` / `admin`; change them in your local `.env` before sharing the instance.

If Docker reports that `docker.sock` is unavailable, open Docker Desktop and wait for the engine to finish starting, then rerun the commands above.

## 2. Populate Snowflake and dbt

Create `.env` locally from `.env.example` and set the required `SNOWFLAKE_*` values. In an activated Python environment:

```bash
export PYTHONPATH=src
export KAFKA_BOOTSTRAP_SERVERS=localhost:29092
python3 -m atmosync.streaming.kafka_producer --create-topic --count 100 --interval-seconds 0
python3 -m atmosync.streaming.snowflake_loader --max-messages 100 --batch-size 100
.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt deps --profiles-dir .
.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt build --profiles-dir .
```

The warehouse models exposed to Superset are:

- `RAW.RAW_IOT_TELEMETRY`
- `ANALYTICS.INT_CONTAINER_TELEMETRY_ENRICHED`
- `ANALYTICS.FCT_CONTAINER_HOURLY_HEALTH`
- `ANALYTICS.FCT_SPOILAGE_ARBITRAGE`

## 3. Add the Snowflake database connection

In Superset, choose **Settings → Database Connections → + Database**, select Snowflake, then use this URI with values from the local `.env`:

```text
snowflake://<user>:<url-encoded-password>@<account>/ATMOSYNC/ANALYTICS?warehouse=ATMOSYNC_WH&role=ATMOSYNC_ANALYST
```

Test the connection and save it as `AtmoSync Snowflake`. Grant the analyst role access before troubleshooting in Superset; a successful login without relation privileges is insufficient.

## 4. Register the four datasets

Use **Data → Datasets → + Dataset**, select `AtmoSync Snowflake`, and register each relation below. Set the indicated temporal column as the dataset’s default temporal column.

| Dataset display name | Snowflake relation | Temporal column |
| --- | --- | --- |
| `raw_telemetry_integrity` | `RAW.RAW_IOT_TELEMETRY` | `EVENT_TS` |
| `container_telemetry_enriched` | `ANALYTICS.INT_CONTAINER_TELEMETRY_ENRICHED` | `EVENT_TS` |
| `container_hourly_health` | `ANALYTICS.FCT_CONTAINER_HOURLY_HEALTH` | `EVENT_HOUR` |
| `spoilage_arbitrage` | `ANALYTICS.FCT_SPOILAGE_ARBITRAGE` | `LATEST_EVENT_TS` |

Synchronize columns after each registration. The exact columns, grouping, metrics, filters, and chart purposes are declared in `superset/dataset_and_chart_specs.yml`.

## 5. Build the eight charts

Create charts with the exact names in the spec:

1. Historical container routes — table grouped by container, route, commodity, origin, destination.
2. Temperature fluctuations — time-series line, `avg(TEMPERATURE_C)` by `CONTAINER_ID`.
3. Live container health — hourly-health table ordered by `EVENT_HOUR` descending.
4. At-risk containers — hourly-health table filtered to `HEALTH_STATUS = 'AT_RISK'`.
5. Spoilage exposure metric — big number using `avg(SPOILAGE_RISK_SCORE)`.
6. Financial arbitrage opportunities — bar chart of `ARBITRAGE_MARGIN_INR_PER_KG` by container, filtered to `REROUTE`.
7. Recommended rerouting destinations — decision table with primary/recommended markets, buffer, value margin, recommendation, and priority.
8. Raw telemetry integrity table — immutable source offset / ingestion traceability table.

## 6. Assemble the dashboard and filters

Create **AtmoSync - Executive Micro-Climate Arbitrage** with this layout:

1. Spoilage exposure metric and financial arbitrage opportunities.
2. Temperature fluctuations and live container health.
3. At-risk containers and recommended rerouting destinations.
4. Historical routes and raw telemetry integrity.

Add native filters for event time, container, commodity, route, health status, and decision priority. Map each filter to the targets specified in `dataset_and_chart_specs.yml`; do not map the health-status filter to the arbitrage table because it has a different semantic grain.

## 7. Connected validation checklist

Capture actual evidence only after completion:

```bash
docker compose ps
docker compose logs --tail=100 kafka superset
curl -I http://localhost:8088/health
```

In Snowflake, verify raw/table/mart rows and the Week 4 query tag using the queries at the end of `sql/snowflake/02_week4_performance.sql`. In Superset, apply every native filter once and confirm that each target chart refreshes. Record the results in [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md), including failures.

## Recorded connected validation

On 12 December 2026, Docker Desktop was running, the Snowflake connection was
configured, the four documented datasets and eight charts were provisioned,
and every chart data query passed. The dashboard was also rendered in the
browser with its native filters. See
[CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md) for the
bounded evidence. Re-run the checklist after changing a dataset, role, or
connection; do not treat an old validation as evidence for a different
environment.
