# AtmoSync: Micro-Climate Arbitrage Analytics

## Final Project Report

### Executive summary

AtmoSync is a data-analytics system design for perishable commodity containers. It uses container telemetry to expose a practical decision problem: a temperature or humidity shift may reduce expected product quality before a planned market is reached, while a nearer secondary market may preserve more recoverable value. The project combines streaming ingestion, warehouse modeling, explainable risk and arbitrage logic, BI specifications, orchestration, and safe alerting.

The final local demonstration runs on deterministic synthetic telemetry and mock pricing/route assumptions. It is intentionally clear that the resulting values are demonstration outputs, not live financial outcomes or automated logistics instructions.

### Problem statement

Traditional supply-chain analysis can miss hyper-local conditions inside an individual container. A delayed response to an internal temperature or humidity excursion can cause produce to arrive below a quality threshold. AtmoSync detects those conditions, models their effect on remaining shelf life, evaluates market options, and returns an explainable action with a manual safety boundary.

### Objectives

1. Ingest high-frequency mock IoT telemetry with Kafka and preserve raw source fidelity in Snowflake.
2. Clean, validate, and enrich telemetry with commodity-price and route inputs using dbt.
3. Calculate explainable spoilage exposure and financial arbitrage decisions.
4. Present historical and operational information in Apache Superset.
5. Automate the streaming ELT sequence, optimise Snowflake serving design, and issue controlled opportunity alerts.

### Data and methodology

The Python simulator emits schema-controlled JSON events for three sample containers. Each event contains an ID, timestamp, route, commodity, location, and temperature/humidity/vibration values. Container A has an intentional controlled drift for a repeatable at-risk case. CSV seeds contain mock commodity prices, commodity quality rules, and primary/secondary market options.

The spoilage model computes degree-hours above a commodity temperature limit and percent-hours above its humidity limit. These exposures reduce estimated remaining shelf life. A market is automatically eligible only if it preserves the selected shelf-life buffer. A secondary market is recommended only if it is feasible and improves projected recoverable value by the selected policy threshold; otherwise the model either continues to the primary market or escalates for manual review.

### Technical implementation

| Layer | Final implementation |
| --- | --- |
| Event generation | `TelemetrySimulator` produces deterministic, schema-versioned container events. |
| Streaming | Kafka producer creates/publishes the telemetry topic; consumer validator verifies payloads and bounded consumption. |
| Raw ELT | Snowflake loader writes immutable JSON payloads and Kafka metadata, then commits offsets after a successful batch insertion. |
| Transformation | dbt staging validates typed `VARIANT` fields; enrichment joins prices; marts calculate exposure, arbitrage, and hourly health. |
| Snowflake performance | Time/container clustering plus a supported single-table hourly materialized-view definition; selective query tag and verification SQL. |
| Orchestration | Pipeline plan orders publish → load → dbt dependencies/build → alert evaluation. Interval scheduler supports safe planning, logs, and failure stop/skip behavior. |
| Alerting | Policy-qualified reroute/escalation candidates, cooldown deduplication, JSONL logs, isolated Slack/SMTP delivery failures, and dry run. |
| BI | Final Superset dataset/chart/filter/dashboard specification plus a separate local interactive review dashboard. |

### Week-by-week result

- **Week 1:** Implemented simulator, Kafka publishing, Snowflake raw-table/role DDL, and the raw loader.
- **Week 2:** Implemented dbt source/staging/enrichment logic, reference data seeds, and baseline Superset specification.
- **Week 3:** Implemented the spoilage-arbitrage model, feasibility guardrails, evidence exports, stress/policy sensitivity, data-quality checks, reviewer playbook, and local decision dashboard.
- **Week 4:** Implemented and connected-validated orchestration/scheduling, Kafka ingestion, Snowflake performance DDL, the incremental health mart, the executive Superset dashboard, controlled SMTP alerts, and final delivery material.

### Evaluation

Actual verification is recorded in [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) and [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md). On 12 December 2026, the complete automated suite passed **33 tests**. Docker Kafka and Superset were healthy; Snowflake preflight passed through the ingestor, transformer, and analyst roles with 324 RAW rows; and the connected dbt build completed with **PASS=36, WARN=0, ERROR=0**.

Connected execution was deliberately bounded. A 12-event load and a separate 300-event zero-interval Kafka burst were reconciled in Snowflake; both test consumer groups ended at lag 0. The Snowflake clustering and supported materialized-view definitions were executed and validated. The provisioned Superset dashboard rendered against Snowflake, and all eight chart queries passed. One live `scheduler --once` ELT cycle published, loaded, built dbt, and evaluated alerts. Finally, an `ESCALATE` candidate sourced from the Snowflake arbitrage mart was delivered to an authorised Mailtrap SMTP sandbox, while the immediate duplicate was suppressed. The project does not claim a production traffic rate, real financial outcome, or delivery to a customer mailbox.

### Safety and limitations

- The quality and financial outputs are rule-based prototype estimates using synthetic/mock inputs.
- An `ESCALATE` outcome deliberately blocks automatic market selection.
- The local alert preview is always dry-run; live notification requires explicit local configuration.
- The loader does not expose credentials in source control. Snowflake passwords, webhook URLs, and SMTP credentials must remain in a local ignored `.env` or secure deployment secret store.
- The supported materialized view was exercised on the trial account; the dbt incremental health mart remains the documented serving fallback for environments without that capability.

### Conclusion

AtmoSync delivers the assigned end-to-end academic prototype: telemetry ingestion, cloud-warehouse modeling, analytical decisions, BI, automation, performance configuration, controlled alerts, and final documentation. The local prototype remains repeatable and testable, while the connected trial execution is documented with bounded, reproducible evidence rather than invented production claims.
