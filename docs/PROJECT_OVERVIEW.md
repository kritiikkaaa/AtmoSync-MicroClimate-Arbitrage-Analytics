# AtmoSync: Micro-Climate Arbitrage Analytics

**Internship role:** Data Associate L1 Intern (Data Analytics)  
**Organisation:** Infotact Solutions  
**Assigned project:** AtmoSync: Micro-Climate Arbitrage Analytics  
**Project window stated in the assignment letter:** 10 November 2026–10 December 2026

## What the project is

AtmoSync is a data-engineering and analytics system for perishable commodity shipments. Conventional supply-chain reporting works from scheduled transit times and broad weather forecasts. It can miss a dangerous local condition inside one refrigerated container, such as a sudden humidity or temperature increase. That gap matters because avocados, mangoes, and similar products can lose quality before a trader sees the problem.

The intended operational story is a commodities trader monitoring a container. When its internal temperature drifts and spoilage risk rises, the system calculates a transparent prototype estimate of whether rerouting to a nearer market protects more value than continuing to the original destination.

## Why it is needed

| Need | AtmoSync response |
| --- | --- |
| Perishable quality can change between checkpoints. | Frequent container telemetry captures temperature, humidity, and vibration as events. |
| Raw sensor messages are semi-structured and high-volume. | Kafka separates event production from consumption; Snowflake keeps an immutable JSON landing layer. |
| Analysts need trustworthy, reusable fields instead of JSON fragments. | dbt types, validates, deduplicates, and enriches telemetry with price reference data. |
| Operations users need to notice abnormal conditions quickly. | Superset baseline time-series, route, and raw-data views make the stream visible. |
| Rerouting requires a financial decision, not only a sensor alert. | The Week 3 prototype compares spoilage pressure with market price, travel time, distance, handling costs, and shelf-life feasibility. |

## Required technology modules

The project brief calls for Apache Kafka for streaming ingestion, Snowflake for raw streams and commodity-price history, dbt for SQL ELT models, and Apache Superset for live business intelligence. This repository implements Weeks 1–2 and the first five days of Week 3:

| Delivery period | Included work |
| --- | --- |
| Week 1 | Python sensor simulator; Kafka topic/producer; Snowflake `RAW_IOT_TELEMETRY` design and loader; Superset local deployment foundations and role guidance. |
| Week 2 | Mock commodity-price seed; dbt source and staging models; validation tests; telemetry-to-price join; baseline Superset datasets/charts for routes and temperature. |
| Week 3, Day 1 | Explainable spoilage-pressure calculation, remaining-shelf-life estimate, market comparison, `CONTINUE`/`REROUTE` recommendation, and dbt model definitions. See `docs/WEEK_3_DAY_1.md`. |
| Week 3, Day 2 | Core arbitrage UI: ranked at-risk decision queue, priority status, action/commodity/priority filters, and visible reroute details. See `docs/WEEK_3_DAY_2.md`. |
| Week 3, Day 3 | Time-to-spoilage versus travel-time feasibility check, shelf-life buffer, feasible-market safeguard, and interactive market-option explorer. See `docs/WEEK_3_DAY_3.md`. |
| Week 3, Day 4 | Decision-handoff panel and downloadable, auditable CSV report for the ranked recommendations. See `docs/WEEK_3_DAY_4.md`. |
| Week 3, Day 5 | Bounded +0°C to +5°C local temperature stress test that recomputes simulated risk, shelf life, recommendations, and the matching CSV report. See `docs/WEEK_3_DAY_5.md`. |
| Remainder of Week 3 — not implemented | Validate model assumptions with approved data and build the connected executive arbitrage dashboard in Superset. |
| Week 4 — not implemented | Scheduled dbt orchestration, Snowflake optimization, and Slack/email alerts. |

## Data contract

Every simulated Kafka message has the following important fields:

```json
{
  "schema_version": "1.0",
  "event_id": "atm-00000030-…",
  "event_ts": "2026-11-27T09:07:30Z",
  "container_id": "CONT-A-AVO-001",
  "route_id": "MUM-BLR-01",
  "commodity": "avocado",
  "destination_market": "Bengaluru",
  "telemetry": {
    "temperature_c": 8.1,
    "humidity_pct": 90.3,
    "vibration_g": 0.22
  }
}
```

Container A has a controlled simulated temperature/humidity drift. It is intentional test data for proving that the model visibly detects abnormal cold-chain conditions and produces a prototype market comparison; it is not a real trading or food-safety recommendation.

## Deliverables required by the assignment

The assignment letter requires source code where applicable, project documentation/report, a presentation, model evaluation results where applicable, and a final demonstration where applicable. This Week 1–3 Day 5 repository supplies the source, documentation, test evidence structure, and review material. A final presentation/demonstration can be prepared after the remaining Week 3–4 features and a connected Snowflake/Superset environment are complete.
