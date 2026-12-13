# Week 4 Write-Up — Automation, Performance, Alerts, and BI Finalization

## Objective

Week 4 completes the assignment’s operational layer: schedule the ELT sequence, improve Snowflake serving performance, refine the executive BI interface, and notify authorised users when an arbitrage decision crosses the stated alert policy.

## Implemented work

- Added `src/atmosync/orchestration/pipeline.py`, which defines a fixed, inspectable workflow: publish telemetry to Kafka, load the bounded Kafka batch into Snowflake raw storage, run dbt dependencies/build, and evaluate alerts.
- Added `src/atmosync/orchestration/scheduler.py`, a dependency-free interval scheduler. It supports `--once`, `--interval-seconds`, bounded runs, dry-run plans, and orderly stopping. Each live pipeline result is recorded as JSONL.
- Added a Kafka consumer validator and Snowflake-loader dry-run validation path. These exercise the producer-to-loader event contract locally without a broker or cloud account.
- Added `sql/snowflake/02_week4_performance.sql`. It defines time-and-container clustering, a single-table hourly raw-telemetry materialized view where Snowflake account capabilities permit it, a query tag, and explicit workload-history verification queries.
- Added the dbt incremental clustered serving model `fct_container_hourly_health`. It reprocesses a two-hour lookback to refresh partial hourly buckets while avoiding a full historical scan on each run.
- Added `src/atmosync/alerts/alert_service.py`. It creates alerts only for policy-qualified reroutes or escalations, applies a cooldown-based deduplication key, records JSONL outcomes, isolates individual channel failures, and supports Slack-webhook and SMTP delivery only when explicitly configured.
- Added a permanent dry-run alert command and a local dashboard alert-preview panel. Neither sends an external message or persists deduplication state.
- Expanded the Superset configuration to the final executive dashboard: routes, temperature fluctuations, live hourly health, at-risk containers, spoilage risk, financial opportunities, recommended rerouting destinations, and raw telemetry traceability.

## Verification performed

On 12 December 2026, the following local commands completed successfully:

```bash
make test
make kafka-contract
make elt-contract
make alert-dry-run
make pipeline-plan
make schedule-plan
```

The test suite ran **33 tests** successfully. The dry-run alert produced one synthetic candidate and sent no notification. Docker Compose brought Kafka and Superset to healthy status, with PostgreSQL and Redis running.

Connected validation was then completed against the configured Snowflake trial and local Kafka broker. All three AtmoSync roles passed preflight and the RAW table contained 324 rows. A 12-event load plus an isolated 300-event zero-interval Kafka burst were ingested; the validator and loader groups for the burst both finished at lag 0, and Snowflake counted exactly 300 rows for its topic. The connected dbt build passed all 36 tasks.

The Week 4 performance DDL created/validated the time-and-container clustering and supported materialized view. The final Superset dashboard, datasets, filters, and eight charts were provisioned; all eight live chart queries passed and the UI rendered. One actual `scheduler --once` run completed publish → load → dbt → dry-run alert evaluation. An SMTP alert sourced from Snowflake was delivered to the authorised Mailtrap sandbox; the immediate repeated alert was suppressed by the 60-minute cooldown.

See [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md) for the exact bounded results and safety boundaries.

## Outcome

The repository now contains the Week 4 implementation, test coverage, deployment configuration, a safe local demonstration path, and recorded connected-validation evidence. The connected work was deliberately bounded to protect the trial environment; no recurring scheduler or production alert route is left running.
