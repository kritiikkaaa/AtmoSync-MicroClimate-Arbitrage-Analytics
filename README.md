# AtmoSync — Micro-Climate Arbitrage Analytics

AtmoSync is a four-week data-analytics project for monitoring perishable commodity containers. It converts container temperature, humidity, and vibration events into explainable **Continue**, **Reroute**, or **Escalate** decisions. It preserves raw telemetry, uses dbt for analytical modeling, specifies a Superset executive dashboard, and adds Week 4 pipeline scheduling, Snowflake performance design, and safe alerting.

All demonstration telemetry, prices, routes, and quality rules are synthetic and deterministic. Values shown by the prototype are not live trade results, food-safety certification, or executed reroutes. The connected services have been exercised only with bounded synthetic workloads; see [connected validation evidence](docs/CONNECTED_VALIDATION_EVIDENCE.md).

## What is implemented

| Official requirement | Implementation |
| --- | --- |
| Week 1 ingestion | Python simulator, Kafka producer/consumer contract, immutable Snowflake raw-loader design |
| Week 2 ELT and BI foundation | dbt staging/enrichment models, mock reference seeds, Superset datasets and baseline charts |
| Week 3 arbitrage analytics | spoilage exposure, market-feasibility guard, financial decision model, local interactive dashboard |
| Week 4 automation | interval scheduler, ordered Kafka → Snowflake → dbt → alert orchestration, JSON run logs, failure stop/skip behavior |
| Week 4 Snowflake performance | clustering DDL, materialized-view DDL where the account supports it, an incrementally refreshed clustered health mart, query-tag verification SQL |
| Week 4 alerts | policy thresholds, cooldown deduplication, Slack/webhook and SMTP adapters, JSONL logs, failure isolation, dry run |
| Week 4 BI refinement | full Superset dashboard specification for routes, fluctuations, live health, risk, arbitrage, and reroute destinations; refined local dashboard alert preview |
| Final deliverables | report, presentation source/generator, evaluation record, demo guide, weekly write-ups, compliance matrix |

## Architecture

```mermaid
flowchart LR
  S[Python IoT simulator] --> P[Kafka producer]
  P --> K[(Kafka telemetry topic)]
  K --> C[Kafka validator / Snowflake loader]
  C --> R[(Snowflake RAW telemetry)]
  R --> D[dbt staging, enrichment, health mart]
  M[(Mock prices, rules, routes)] --> D
  D --> A[Arbitrage and health datasets]
  A --> U[Apache Superset executive dashboard]
  A --> L[Alert evaluation]
  O[Interval scheduler] --> P
  O --> C
  O --> D
  O --> L
  L --> N[Opt-in Slack / email]
```

## Fast local verification

These commands are safe: no cloud account, Kafka broker, Slack message, or email is required.

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
make test
make kafka-contract
make elt-contract
make alert-dry-run
make pipeline-plan
make schedule-plan
```

## Connected validation recorded

The configured local/trial environment was validated on 12 December 2026:

- Kafka and Superset were healthy under Docker Compose.
- Snowflake preflight passed for ingestor, transformer, and analyst roles; RAW contained 324 telemetry rows.
- An isolated 300-event Kafka burst reconciled to 300 Snowflake rows, with validator and loader consumer lag at zero.
- Connected dbt completed with `PASS=36 WARN=0 ERROR=0`.
- Snowflake clustering/materialized-view validation, one scheduled ELT cycle, eight Superset charts, and a controlled SMTP alert with duplicate suppression all passed.

The exact results, including boundaries that must not be overstated in a review, are in [docs/CONNECTED_VALIDATION_EVIDENCE.md](docs/CONNECTED_VALIDATION_EVIDENCE.md).

## Local dashboard

```bash
make dashboard
```

Open [http://localhost:8000](http://localhost:8000). The local dashboard remains an additional evaluator-friendly environment. It has a clearly marked alert preview that is always dry-run and never sends an external message.

## Connected deployment

1. Start Docker Desktop, wait until it reports that the engine is running, then verify the Compose file:

   ```bash
   make docker-config
   docker compose up -d --build
   docker compose ps
   ```

2. Install the Python packages if `.venv` does not already exist:

   ```bash
   python3 -m venv .venv
   . .venv/bin/activate
   python3 -m pip install -r requirements.txt
   ```

3. In Snowflake, run [00_bootstrap.sql](sql/snowflake/00_bootstrap.sql), then [02_week4_performance.sql](sql/snowflake/02_week4_performance.sql), and finally [01_grants.sql](sql/snowflake/01_grants.sql) with the roles described in those files.

4. Create a local `.env` from the non-secret template and set Snowflake account credentials only on your computer. Do not paste or commit secrets:

   ```bash
   cp .env.example .env
   ```

5. In a terminal with the virtual environment active, use the running Kafka broker and load the bounded batch into Snowflake:

   ```bash
   export PYTHONPATH=src
   export KAFKA_BOOTSTRAP_SERVERS=localhost:29092
   python3 -m atmosync.streaming.kafka_producer --create-topic --count 100 --interval-seconds 0
   python3 -m atmosync.streaming.kafka_consumer --max-messages 10
   python3 -m atmosync.streaming.snowflake_loader --max-messages 100 --batch-size 100
   ```

6. Build the dbt seeds/models/tests against the configured Snowflake account:

   ```bash
   .venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt deps --profiles-dir .
   .venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt build --profiles-dir .
   ```

7. Configure the Snowflake connection and create the eight documented datasets/charts in Superset at `http://localhost:8088`, following [docs/SUPERSET_SETUP.md](docs/SUPERSET_SETUP.md). The source-of-truth configuration is [superset/dataset_and_chart_specs.yml](superset/dataset_and_chart_specs.yml).

8. For recurring connected ELT, either keep the scheduler in a terminal or start the optional Compose profile. Enable Slack/email only after filling the appropriate local `.env` variables:

   ```bash
   PYTHONPATH=src python3 -m atmosync.orchestration.scheduler --interval-seconds 900 --enable-notifications
   docker compose --profile automation up -d --build
   ```

## Evidence and submission documents

- [Project overview](docs/PROJECT_OVERVIEW.md)
- [Week 1 write-up](docs/WEEK_1_WRITE_UP.md), [Week 2 write-up](docs/WEEK_2_WRITE_UP.md), [Week 3 write-up](docs/WEEK_3_WRITE_UP.md), [Week 4 write-up](docs/WEEK_4_WRITE_UP.md)
- [Final project report](docs/FINAL_PROJECT_REPORT.md)
- [Evaluation results](docs/EVALUATION_RESULTS.md)
- [Superset deployment guide](docs/SUPERSET_SETUP.md)
- [Final demonstration guide](docs/FINAL_DEMO_GUIDE.md)
- [Requirement compliance matrix](docs/REQUIREMENTS_COMPLIANCE_MATRIX.md)
- [Submission checklist](docs/SUBMISSION_CHECKLIST.md)

No changes in this repository have been committed or pushed by the project automation.
