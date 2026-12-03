# Week 3, Day 4 — Decision Report and Analyst Handoff

## Day 4 objective

Week 3 has produced a prioritised reroute recommendation, but an analyst also needs a shareable record of why that decision was made. Day 4 adds an auditable decision handoff: the dashboard can download its current ranked decision queue as a CSV report.

## What was added

| Component | Day 4 implementation |
| --- | --- |
| Decision handoff panel | Summarises the top urgent action and states what information is included in the report. |
| CSV report endpoint | `GET /api/decision-report.csv` generates a standard CSV from the current local dashboard snapshot. |
| Dashboard download | The **Download decision report (CSV)** button downloads the report without any external service or credentials. |
| Auditable fields | Each row includes rank, container, commodity, quality, remaining shelf life, risk, primary market, selected market, feasibility, shelf-life buffer, value margin, action, priority, and reason. Day 5 additionally records `temperature_offset_c` for scenario exports. |
| Automated test | Verifies that the CSV includes all three ranked decisions and essential feasibility/action fields. |

## How to use it

1. Start the dashboard with `make dashboard`.
2. Open `http://localhost:8000`.
3. Review the **Decision handoff** panel.
4. Click **Download decision report (CSV)**.
5. Open `atmosync-decision-report.csv` from the browser Downloads folder.

The CSV is generated from the current simulated snapshot. It is clearly intended for prototype review; it is not an automatic reroute order.

## CSV fields

```text
generated_at, temperature_offset_c, priority_rank, container_id, commodity, quality_now_pct,
remaining_shelf_life_hours, spoilage_risk_score, primary_market,
primary_value_inr_per_kg, recommended_market,
recommended_market_feasibility, recommended_shelf_life_buffer_hours,
recommended_value_inr_per_kg, arbitrage_margin_inr_per_kg,
recommendation, priority_status, reason
```

The `temperature_offset_c` value records the Day 5 selected scenario so that an exported result can be tied to its local stress test.

## What to say in the demonstration

> “After reviewing the priority queue and market feasibility, the analyst can download a CSV decision report. It creates an auditable handoff containing the evidence behind every Continue, Reroute, or Escalate decision, rather than relying only on the visual dashboard.”

## Remaining Week 3 work

- Materialise the dbt arbitrage model in a connected Snowflake environment.
- Export the same decision report from approved production data rather than the local simulator.
- Recreate the completed dashboard views in Apache Superset for the connected pipeline.

