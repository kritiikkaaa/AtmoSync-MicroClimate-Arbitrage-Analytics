# Evaluation Results

## Final recorded verification — 12 December 2026

| Check | Actual result | Interpretation |
| --- | --- | --- |
| `make test` | **33 tests passed** | Covers simulator, spoilage/arbitrage logic, review evidence, alert threshold/deduplication/failure behavior, non-shell environment loading, Kafka/loader contracts, and ordered pipeline planning. |
| Docker Compose | Kafka and Superset healthy; PostgreSQL and Redis running | The local connected service layer was available. |
| Kafka producer/consumer | 12-event connected load and a separate **300-event** burst completed | The 300-event validator and Snowflake-loader consumer groups both reached **lag 0**. No unmeasured throughput rate is claimed. |
| Snowflake roles and RAW table | Preflight passed for all three AtmoSync roles; **324** RAW rows | Warehouse/database/table access and least-privilege role configuration were exercised successfully. |
| Snowflake ingestion | 12-event and 300-event isolated topic loads reconciled | The read-only count for the throughput topic was exactly **300** rows. |
| dbt connected build | **PASS=36, WARN=0, ERROR=0** | 3 seeds, 1 incremental model, 5 views, and 27 data tests completed against Snowflake. |
| Snowflake performance DDL | Passed | Clustering and a supported materialized view were present; validation observed the documented clustering key, four materialized-view sample rows, and four tagged queries. |
| Scheduler/orchestration | Passed one live scheduled cycle | The scheduler published 12 uniquely identified events, loaded them, ran dbt successfully, and completed a safe dry-run alert evaluation. |
| Superset connected BI | Passed | Snowflake connection, 4 datasets, 8 charts, dashboard layout, and native filters were provisioned. All eight chart query validations passed and the dashboard rendered in the browser. |
| SMTP alert delivery | Passed | One connected Snowflake `ESCALATE` alert was delivered to the authorised Mailtrap sandbox. The immediate duplicate was suppressed; failures were zero. |
| Local prototype evaluation | Passed | The local dashboard/API, data-quality checks, evidence exports, stress scenario, decision guardrails, Python compilation, JavaScript syntax, and Docker configuration were previously verified. |
| Presentation | Generated locally | `deliverables/AtmoSync_Final_Presentation.pptx` is generated from `scripts/generate_presentation.py`; regenerate it after this final evidence update. |

The detailed evidence and boundaries are in
[CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md). The
project does not report model accuracy, real commodity prices, production
throughput, financial outcomes, or logistics actions that were not measured.
