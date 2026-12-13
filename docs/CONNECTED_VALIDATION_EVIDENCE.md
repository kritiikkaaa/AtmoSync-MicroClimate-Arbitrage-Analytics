# Connected Validation Evidence

## Recorded 12 December 2026

This record distinguishes the connected execution performed in the configured
local/trial environment from the deterministic synthetic demonstration data.
Telemetry, commodity prices, routes, quality rules, and decision values remain
prototype inputs; no live market trade, logistics reroute, or production-scale
claim is made.

| Area | Actual verified result |
| --- | --- |
| Docker services | Kafka and Superset reported `healthy`; PostgreSQL and Redis were running. Kafka was exposed locally on `localhost:29092` and Superset on `localhost:8088`. |
| Snowflake access | `make snowflake-preflight` passed with `ATMOSYNC_INGESTOR`, `ATMOSYNC_TRANSFORMER`, and `ATMOSYNC_ANALYST`. Every role could use `ATMOSYNC_WH`, access database `ATMOSYNC`, and select the RAW table. |
| Snowflake RAW | Final preflight counted **324** rows in `ATMOSYNC.RAW.RAW_IOT_TELEMETRY`. |
| Kafka → Snowflake bounded load | A 12-event connected topic was loaded successfully. A separate 300-event, zero-interval burst was published to an isolated topic; its validator and loader groups both reached **lag 0**, and a read-only Snowflake reconciliation counted **300** rows for that topic. No events-per-second figure is claimed. |
| dbt | A connected `dbt build` completed successfully with **PASS=36, WARN=0, ERROR=0**: 3 seeds, 1 incremental model, 5 views, and 27 data tests. |
| Scheduler/orchestration | One live `scheduler --once` cycle published 12 uniquely identified events, loaded 12 RAW rows, completed the dbt build, and evaluated the alert policy in dry-run mode. The full JSONL run record is retained locally in ignored `.atmosync/` state. |
| Snowflake performance DDL | Clustering and the supported single-table materialized view were executed. Validation reported a clustering key of `TO_DATE(EVENT_TS), CONTAINER_ID`, materialized view present, 4 sample rows, and 4 tagged queries. |
| Superset | The local Snowflake connection, 4 datasets, 8 charts, native filters, and dashboard `AtmoSync - Executive Micro-Climate Arbitrage` were provisioned. All 8 chart data endpoints passed final validation, and the rendered dashboard was visually checked. |
| Email alert | A live alert sourced from `ANALYTICS.FCT_SPOILAGE_ARBITRAGE` was delivered by SMTP to the authorised Mailtrap sandbox. It was an `ESCALATE` candidate for `CONT-A-AVO-001`. A second identical cycle returned `suppressed_duplicate`; no second email was sent. |
| Python tests | `make test` passed **33/33** tests after the connected-readiness changes. |

## Boundaries and operational notes

- Mailtrap is an authorised SMTP test inbox. It proves application-to-SMTP
  delivery safely, but is not a claim of delivery to a real customer mailbox.
- Alert failure isolation is covered by automated tests; an artificial live
  delivery failure was not introduced after successful delivery.
- The scheduler supports recurring intervals. It was verified with one live
  scheduled cycle and is not intentionally left running, so the trial
  warehouse does not consume compute after the evaluation.
- Python 3.9 emitted non-fatal LibreSSL and boto3 deprecation warnings during
  Snowflake calls. The connected commands completed successfully; move to a
  supported newer Python before a production deployment.
- Local `.env`, `.atmosync/` run logs, Snowflake credentials, and Mailtrap SMTP
  credentials are intentionally excluded from source control.
