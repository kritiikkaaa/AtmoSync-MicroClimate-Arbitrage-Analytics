# Week 3, Day 2 — At-Risk Container Decision Queue

## Day 2 objective

The Week 3 brief requires an arbitrage interface that highlights **at-risk containers** and recommended reroute destinations. Day 2 turns the Day 1 calculation into an operator-facing decision queue: the most urgent action appears first, and the evaluator can filter decisions by action, commodity, or priority.

## Features completed

| Feature | What it does |
| --- | --- |
| Highest-priority action panel | Shows the container that needs attention first, its proposed market, risk score, quality estimate, value gain, and travel time saved. |
| Priority status | Labels each decision as `URGENT`, `MONITOR`, or `STABLE`. A qualifying reroute is urgent. |
| Decision queue | Ranks all container decisions and shows the complete quality, exposure, price, margin, and action explanation. |
| Interactive filters | Filters the queue by action (`REROUTE`/`CONTINUE`), commodity, and priority. |
| Assumption disclosure | Lets the evaluator inspect the prototype sensor cadence, reroute threshold, and priority rules in the dashboard. |
| dbt priority fields | Adds `spoilage_risk_score` and `priority_status` to `fct_spoilage_arbitrage`. |

## Day 2 priority rules

| Condition | Interface status |
| --- | --- |
| Secondary market improves estimated value by at least INR 3/kg | `URGENT` and `REROUTE` |
| No reroute, but modelled spoilage risk is at least 35% | `MONITOR` and `CONTINUE` |
| No reroute and modelled spoilage risk is below 35% | `STABLE` and `CONTINUE` |

The modelled spoilage-risk score is `100 − quality now (%)`. This is a transparent prototype score for prioritisation, not a scientific food-safety classification.

## Local demo

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
make test
make dashboard
```

Open `http://localhost:8000`.

1. Start at **Highest-priority decision**: `CONT-A-AVO-001` recommends `REROUTE` to Pune.
2. Show the **Spoilage arbitrage decision queue** and its `URGENT` status.
3. Choose **Reroute only** in the Action filter. The queue isolates Container A.
4. Select **Avocado** in the Commodity filter, then use **Reset filters**.
5. Open **Show Day 2 model assumptions** to make the prototype rules auditable.

## What remains in Week 3

- Connect the priority view to materialised Snowflake/dbt data rather than the local simulator snapshot.
- Create the matching executive dashboard in Apache Superset.
- Validate shelf-life, market price, and distance assumptions with approved domain data.

