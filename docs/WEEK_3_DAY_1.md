# Week 3, Day 1 — Spoilage-Arbitrage Model Foundation

## Day 1 objective

Week 3 in the project brief requires the **Spoilage Arbitrage** metric: compare a container's time-to-spoilage with the distance/time to a market, then identify whether a closer market preserves more value. Day 1 implements the explainable calculation foundation and its dashboard output.

## What was added

| Component | Day 1 implementation |
| --- | --- |
| Commodity rules | Shelf life, temperature limit, humidity limit, and stated exposure penalties for avocado and mango. |
| Sensor-exposure model | Converts readings to temperature degree-hours and humidity percent-hours above the commodity limits. |
| Remaining shelf-life estimate | Deducts normal observed time and calculated exposure loss from baseline shelf life. |
| Market options | Primary and secondary markets, travel hours, distance, price, and handling costs for each mock container. |
| Arbitrage comparison | Projects quality at each market, calculates quality-adjusted recoverable value, and chooses `CONTINUE` or `REROUTE`. |
| dbt analytics models | `int_spoilage_exposure` and `fct_spoilage_arbitrage`. |
| Local dashboard | A decision table and market-action cards that use the same Python rules as the model specification. |

## Transparent prototype formula

For every sensor interval, the model calculates:

```text
temperature degree-hours = max(temperature − commodity temperature limit, 0) × interval hours
humidity percent-hours  = max(humidity − commodity humidity limit, 0) × interval hours

shelf-life loss hours =
  (temperature degree-hours × temperature penalty)
  + (humidity percent-hours × humidity penalty)

remaining shelf life = baseline shelf life − observed time − shelf-life loss
quality now (%) = remaining shelf life / baseline shelf life × 100

quality at market (%) = max(quality now − travel hours / baseline shelf life × 100, 0)
recoverable value (INR/kg) = market price × quality at market − handling cost
```

The option with the highest recoverable value is selected. A secondary market is labelled `REROUTE` only if its advantage is at least **INR 3/kg** over the primary market. These are prototype assumptions stored in code and seed data, not real commercial or food-safety values.

## Demonstration result

The controlled temperature/humidity drift in `CONT-A-AVO-001` produces the expected Day 1 example:

| Container | Primary market | Day 1 recommendation | Recommended market | Reason |
| --- | --- | --- | --- | --- |
| CONT-A-AVO-001 | Bengaluru | REROUTE | Pune | Shorter travel time protects enough estimated quality to outweigh the lower price and handling cost. |
| CONT-B-AVO-002 | Hyderabad | CONTINUE | Hyderabad | The normal destination keeps the strongest estimated value. |
| CONT-C-MNG-003 | Pune | CONTINUE | Pune | The normal destination keeps the strongest estimated value. |

## Run and show Day 1

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
make test
make dashboard
```

Open `http://localhost:8000`. Show the **Spoilage arbitrage decision engine** table and the **Recommended market action** cards.

## What remains for the rest of Week 3

- Validate and tune the assumptions with a domain-approved dataset.
- Move the dbt Day 1 models through a connected Snowflake run and display their tables in Superset.
- Add the dedicated executive arbitrage dashboard view, filters, and at-risk-container prioritisation.

