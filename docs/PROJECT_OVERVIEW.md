# AtmoSync Project Overview

## Problem statement

Perishable commodities can lose value when the temperature, humidity, or handling conditions inside a container move outside a commodity's safe range. A trader needs to see the condition early enough to compare the planned destination with an alternative market before spoilage removes the benefit of a reroute.

## Project objective

AtmoSync is a four-week micro-climate analytics implementation that turns container telemetry into an explainable **Continue**, **Reroute**, or **Escalate for manual review** decision. It includes the Week 4 scheduler, alert service, Snowflake performance configuration, and final Superset dashboard specification, without claiming to be a live logistics or trading system.

## Data source and prototype inputs

- A deterministic Python simulator produces JSON telemetry for three sample containers.
- Each event contains an event ID, timestamp, route, container, commodity, temperature, humidity, and vibration.
- Container A has a controlled temperature drift so that the demonstration contains a visible at-risk decision.
- CSV reference data supplies commodity rules, mock daily prices, and available primary/secondary market options.

The local dashboard uses synthetic telemetry and mock market assumptions only. Kafka, Snowflake, dbt, and Superset are connected-environment integrations. Their bounded account-specific validation was completed with least-privilege credentials on 12 December 2026 and is recorded in [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md).

## Architecture

```text
IoT simulator → Kafka producer → Snowflake RAW telemetry
                         ↓
             dbt staging and market-price enrichment
                         ↓
          spoilage exposure and market comparison
                         ↓
         Superset dashboard, alert service, decision reports, and review evidence
```

## Decision logic

1. The model calculates excess temperature and humidity exposure over time.
2. Exposure reduces remaining shelf life and estimated quality.
3. Each configured market is evaluated using travel time, quality at arrival, market price, and handling cost.
4. A market must meet the selected shelf-life buffer to be eligible for automatic selection.
5. A secondary market must also exceed the selected reroute-value gain threshold before the prototype recommends rerouting.
6. If no configured market meets the freshness guardrail, the result is **Escalate** and the review playbook blocks automatic selection.

## Final project deliverables

- Deterministic simulator and Kafka/Snowflake/dbt/Superset foundations.
- Local review dashboard at `http://localhost:8000`.
- Temperature stress test and policy-sensitivity controls.
- Baseline comparison, data-quality readiness checks, and non-executing review playbooks.
- CSV decision and comparison exports.
- Configuration fingerprint, decision guardrail trace, and a one-file JSON evidence package.
- Scheduled Kafka → Snowflake → dbt → alert orchestration with dry-run and run logging.
- Snowflake clustering/materialized-view DDL and an incremental clustered health mart.
- Slack/SMTP alert adapters with explicit thresholds, cooldown-based deduplication, logging, and failure isolation.
- Final Superset datasets, charts, native filters, and dashboard layout specification.
- Week 1–4 write-ups, project report, evaluation record, compliance matrix, and final-demo documentation in `docs/`.

## Honest scope boundary

The local dashboard is a safe completed prototype demonstration. It does not connect to a running Kafka cluster, Snowflake account, or Superset instance by default, and it does not execute a logistics reroute, market trade, Slack webhook, or email. The connected commands are reproducible; the locally ignored credentials used for the bounded validation are not included in this repository.
