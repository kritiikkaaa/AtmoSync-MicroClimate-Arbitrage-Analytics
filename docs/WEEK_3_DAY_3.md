# Week 3, Day 3 — Market Feasibility and Shelf-Life Buffer

## Day 3 objective

The Week 3 project requirement is to calculate spoilage arbitrage using **time-to-spoilage versus distance-to-market**. Day 3 makes that comparison explicit. Before a market can be preferred, the system now checks whether the shipment is estimated to arrive with an adequate shelf-life buffer.

## What was added

| Component | Day 3 implementation |
| --- | --- |
| Time-to-spoilage | Converts current quality percentage into estimated remaining shelf-life hours. |
| Shelf-life buffer | Calculates `time to spoilage − projected travel hours` for every market option. |
| Market feasibility | Labels each option `FEASIBLE` only when it has at least a 2-hour shelf-life buffer; otherwise it is `NOT_FEASIBLE`. |
| Selection safeguard | The arbitrage model ranks feasible options ahead of infeasible options before comparing recoverable value. |
| dbt mart fields | Adds time-to-spoilage, recommended shelf-life buffer, and market-feasibility fields to `fct_spoilage_arbitrage`. |
| Dashboard explorer | Adds a selectable market-option table that displays distance, travel, quality at arrival, time buffer, feasibility, and value. |

## Day 3 calculation

```text
time to spoilage (hours) = quality now (%) × commodity shelf life / 100
shelf-life buffer (hours) = time to spoilage − market travel time

market is FEASIBLE when shelf-life buffer >= 2 hours
market is NOT_FEASIBLE when shelf-life buffer < 2 hours
```

The 2-hour buffer is an explicit prototype safety margin. It is not a real food-safety threshold and must be validated with approved domain data before operational use.

## Dashboard demonstration

1. Run `make dashboard` and open `http://localhost:8000`.
2. Scroll to **Market feasibility explorer**.
3. Select `CONT-A-AVO-001`.
4. Explain that the explorer compares Bengaluru and Pune using distance, travel time, projected arrival quality, and shelf-life buffer.
5. Point out the `FEASIBLE` label. Pune has more arrival buffer because its mock route is shorter.
6. Select the other two containers to show that their primary markets remain the highest-value feasible option.

## Validation

An automated unit test verifies that a market requiring more travel time than the remaining shelf life is labelled `NOT_FEASIBLE`. Existing tests confirm that the simulated Container A scenario still returns an `URGENT REROUTE` to Pune.

## Remaining Week 3 work

- Use approved real logistics data to validate travel-time and shelf-life assumptions.
- Materialise the full arbitrage mart in Snowflake using dbt.
- Reproduce the priority and feasibility explorer in Apache Superset.

