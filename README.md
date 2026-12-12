# AtmoSync — Micro-Climate Arbitrage Analytics

AtmoSync is a Week 1–2 implementation plus the Week 3, Day 1–13 analytics/UI foundation for a commodities trader. It tracks container-level temperature, humidity, and vibration so that perishable cargo can be monitored before a local climate change becomes a costly spoilage event.

It implements ingestion, raw storage design, cleaning/joining models, baseline dashboard specifications, explainable spoilage-arbitrage logic, a filterable at-risk-container decision queue, a market-feasibility explorer based on time-to-spoilage versus travel time, a downloadable analyst decision report, a bounded temperature stress test, a baseline-versus-scenario impact comparison, a local data-quality readiness guard, an exportable scenario-evidence report, a non-executing operational review playbook, bounded policy-sensitivity controls, a reproducibility manifest with a configuration fingerprint, an explainable decision-guardrail trace, and a one-file review-evidence package. The connected Snowflake/Superset validation work and Week 4 alerting/orchestration remain future scope.

## What is included

| Assignment requirement | Deliverable in this repository |
| --- | --- |
| Python IoT simulator | `src/atmosync/simulation/sensor_simulator.py` |
| Kafka topic and streaming producer | `src/atmosync/streaming/kafka_producer.py`, `docker-compose.yml` |
| Snowflake raw storage | `sql/snowflake/00_bootstrap.sql`, `snowflake_loader.py` |
| dbt staging / price join | `dbt_atmosync/models/` and `data/mock/commodity_prices.csv` |
| Week 3 Day 1–13 spoilage-arbitrage and decision UI | `src/atmosync/analytics/`, `dbt_atmosync/models/intermediate/int_spoilage_exposure.sql`, `dbt_atmosync/models/marts/fct_spoilage_arbitrage.sql`, and the local dashboard |
| Superset foundations and baseline visuals | `superset/` and `docs/SUPERSET_SETUP.md` |
| Mid-review evidence plan | `docs/MID_PROJECT_REVIEW.md` |
| Week 1 and Week 2 submissions | `docs/WEEK_1_WRITE_UP.md`, `docs/WEEK_2_WRITE_UP.md` |

## Architecture

```mermaid
flowchart LR
  S[Python IoT simulator] --> P[Kafka producer]
  P --> K[(Kafka topic<br/>atmosync.telemetry.v1)]
  K --> L[Snowflake loader]
  L --> R[(Snowflake RAW<br/>VARIANT payloads)]
  R --> D[dbt staging + price join]
  C[(Mock commodity prices)] --> D
  D --> E[Spoilage exposure model]
  O[(Market options)] --> M[Market-value comparison]
  E --> M
  M --> A[(ANALYTICS views)]
  R --> U[Superset raw-data table]
  A --> U
```

## Quick start — code-only verification

The simulator and unit tests use only the Python standard library.

```bash
make test
make simulate
make dry-run
```

## Open the local review dashboard

For a browser-ready Week 3 Day 13 demo that needs no Docker or Snowflake account:

```bash
make dashboard
```

Open [http://localhost:8000](http://localhost:8000). The dashboard visualizes simulator data, Container A’s controlled drift, spoilage exposure, a ranked decision queue, filterable at-risk actions, quality-adjusted market values, time-to-spoilage versus travel feasibility, an exportable decision report, and a bounded +0°C to +5°C temperature stress test. Day 6 compares every selected scenario with its separate baseline, while Day 7 verifies that each local container has complete required sensor inputs, full reading coverage, and the expected per-container cadence before the demo decision is marked ready. Day 8 exports the selected scenario, deltas, impact classification, and readiness evidence in one CSV. Day 9 adds a non-executing review checklist for every Continue, Reroute, or Escalate outcome. Day 10 lets the reviewer test bounded reroute-value and shelf-life-buffer assumptions. Day 11 records the local simulator configuration, selected scenario, and selected policy as a stable configuration fingerprint that is included in both CSV exports. Day 12 exposes the freshness and value checks behind each prototype outcome so the reviewer can see why it reroutes, retains the primary market, or requires manual escalation. Day 13 packages the selected dashboard snapshot, manifest, decision rows, readiness evidence, guardrails, playbook, and baseline comparison in a single JSON download. It clearly labels itself as a **local simulated demo**; the separate Superset instructions remain the connected-environment deliverable.

## Run the local development services

1. Copy `.env.example` to `.env` and replace all Snowflake placeholders. Do not commit `.env`.
2. Start Kafka, Postgres, Redis, and Superset:

   ```bash
   docker compose up -d
   ```

3. Create the Snowflake role, warehouse, tables, and raw schema by running `sql/snowflake/00_bootstrap.sql` as an account administrator. Run `sql/snowflake/01_grants.sql` after confirming the analyst users.
4. Install runtime packages, then create the Kafka topic and begin publishing:

   ```bash
   python3 -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   export PYTHONPATH=src
   python3 -m atmosync.streaming.kafka_producer --create-topic --count 0
   python3 -m atmosync.streaming.kafka_producer --count 500 --interval-seconds 0.05
   ```

5. In a second terminal, load Kafka payloads into Snowflake:

   ```bash
   export PYTHONPATH=src
   python3 -m atmosync.streaming.snowflake_loader --max-messages 500
   ```

6. Create and compile the dbt models:

   ```bash
   cd dbt_atmosync
   cp profiles.yml.example profiles.yml
   # edit profiles.yml or use the required SNOWFLAKE_* environment variables
   dbt seed
   dbt build
   ```

7. Open Superset at `http://localhost:8088`, connect using the Snowflake SQLAlchemy URI in [docs/SUPERSET_SETUP.md](docs/SUPERSET_SETUP.md), then create the documented baseline charts.

## Repository map

The source code is in `src/atmosync/`; Snowflake scripts in `sql/snowflake/`; dbt models in `dbt_atmosync/`; Superset specifications in `superset/`; mock data in `data/mock/`; and review/write-up material in `docs/`.

See [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) for the business rationale and scope, and [docs/MID_PROJECT_REVIEW.md](docs/MID_PROJECT_REVIEW.md) for exactly what must be shown during review.
