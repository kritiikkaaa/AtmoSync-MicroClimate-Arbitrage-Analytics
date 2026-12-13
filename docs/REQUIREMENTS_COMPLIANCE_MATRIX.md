# Requirement-by-Requirement Compliance Matrix

Status meanings: **Implemented and verified** = source/configuration exists and
was successfully exercised in the local/trial environment; **Implemented with
bounded validation** = the implementation was run safely with an intentionally
limited test rather than an open-ended production workload; **Documented
boundary** = a conscious scope/safety boundary, not unimplemented code.

## PROJECT.pdf

| Requirement | Evidence | Status |
| --- | --- | --- |
| Identify container-level micro-climate shifts that can degrade commodities | Simulator, spoilage model, local dashboard, report | Implemented and verified |
| Kafka streaming ingestion for temperature, humidity, vibration | Kafka producer/consumer, Docker Kafka, 12-event load and 300-event burst | Implemented with bounded validation; both test consumer groups reached lag 0 |
| Snowflake raw storage for IoT and pricing data | Bootstrap DDL, loader, reference seeds, preflight | Implemented and verified; 324 RAW rows and all three roles passed preflight |
| dbt ELT cleaning and arbitrage/degradation SQL | staging/intermediate/mart models and seed files | Implemented and verified; connected `dbt build` PASS=36 |
| Superset live health and financial-opportunity dashboard | Local Superset, Snowflake connection, 4 datasets, 8 charts, filters, dashboard | Implemented and verified; all 8 chart queries passed and dashboard rendered |
| Week 1 simulator, topics, Snowflake raw tables | source, Compose, bootstrap SQL, Week 1 write-up | Implemented and verified |
| Week 1 Superset deploy/connect/roles | Compose, role DDL, configured Snowflake connection | Implemented and verified |
| Week 2 staging and mock-price join | dbt staging/enrichment models and seeds | Implemented and verified through connected build/tests |
| Week 2 routes and temperature visualizations | Historical-routes and temperature-fluctuation Superset charts | Implemented and verified |
| Mid-review Kafka high-frequency/lag proof | `validate_kafka_throughput.py`, isolated 300-event topic | Implemented with bounded validation; 300 Snowflake rows and lag 0; no throughput-rate claim |
| Mid-review dbt compilation | connected dbt seeds/build/tests | Implemented and verified; PASS=36 |
| Mid-review Superset raw-data rendering | RAW dataset and integrity chart | Implemented and verified |
| Week 3 spoilage-arbitrage metric | analytics module, dbt marts, local review workflow | Implemented and verified with synthetic/mock inputs |
| Week 3 at-risk view and reroute destination | connected Superset health/risk/reroute charts | Implemented and verified |
| Week 4 scheduled dbt orchestration | scheduler, pipeline, JSONL run evidence | Implemented and verified for one live scheduled cycle; recurring mode is available but intentionally not left running |
| Week 4 Snowflake query performance with clustering/materialized views | performance SQL and validation output | Implemented and verified on the trial account |
| Week 4 final BI polish | final dashboard, eight charts, six native filters | Implemented and verified |
| Week 4 Slack/email alerts on arbitrage opportunities | alert service, Mailtrap SMTP test, alert logs | Implemented and verified; one live sandbox email plus duplicate suppression |
| Final automated streaming ELT pipeline | publish → load → dbt → alert scheduler workflow | Implemented and verified with a bounded live cycle |
| Final real-time executive dashboard | Apache Superset executive dashboard | Implemented and verified against connected Snowflake data |

## Assignment letter.pdf

| Requirement | Evidence | Status |
| --- | --- | --- |
| Collect, clean, analyse, and visualize data | Kafka, Snowflake, dbt, Superset, local dashboard | Implemented and verified using synthetic telemetry and mock reference data |
| Generate actionable insights and interactive dashboards/reports | guardrail decisions, Superset dashboard, CSV/JSON evidence | Implemented and verified |
| Identify trends, patterns, and business insights | temperature, health, spoilage-risk, margin, and reroute views | Implemented and verified |
| Maintain documentation and periodic progress material | Week 1–4 write-ups and final documentation | Implemented and verified |
| Source code | `src/`, `dbt_atmosync/`, `sql/`, `superset/`, Compose | Complete |
| Project documentation | README and `docs/` | Complete and updated with connected evidence |
| Project report | `docs/FINAL_PROJECT_REPORT.md` | Complete and updated with connected evidence |
| Presentation (PPT) | generator and regenerated `.pptx` | Complete |
| Evaluation results, where applicable | `docs/EVALUATION_RESULTS.md` and connected evidence | Complete; no unsuitable predictive-accuracy claim |
| Final project demonstration | local dashboard plus connected Superset/Kafka/Snowflake workflow | Complete for the bounded academic prototype |

## Remaining operational boundaries

No project requirement remains unimplemented. Before sharing or deploying,
keep `.env` and `.atmosync/` private, revoke test SMTP credentials when no
longer needed, and do not leave the interval scheduler running on a trial
warehouse unless recurring compute is desired.
