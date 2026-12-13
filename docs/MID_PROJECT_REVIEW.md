# Mid-Project Review Guide

## What to show

1. Start the local dashboard with `make dashboard` and open `http://localhost:8000`.
2. Explain that the screen uses deterministic synthetic telemetry for three containers and mock market assumptions.
3. Show the temperature chart and the ranked decision queue.
4. Point out Container A's baseline reroute to Pune.
5. Open the market-feasibility explorer and show time to spoilage, travel time, quality at arrival, and estimated value.
6. Show the decision-readiness section and the non-executing operational playbook.
7. Set the reroute-gain threshold to ₹10/kg, apply it, and show why Container A changes from Reroute to Continue.
8. Reset the policy, apply +4°C temperature stress, and show the escalation outcome and blocked freshness guardrail.
9. Show the run manifest and decision guardrail trace.
10. Download the decision CSV, comparison CSV, and JSON review-evidence package.

## What to say about the architecture

The intended connected workflow is: Python simulator → Kafka → Snowflake raw telemetry → dbt transformations and price join → Superset monitoring. The repository contains these assets. The local dashboard is used for the review because it works without external credentials and clearly labels all values as synthetic prototype data.

## Evidence to keep ready

- `make test` result.
- The local dashboard open in a browser.
- The two CSV downloads and JSON evidence package.
- `docs/WEEK_1_WRITE_UP.md`, `docs/WEEK_2_WRITE_UP.md`, and `docs/WEEK_3_WRITE_UP.md`.

## Avoid claiming

- Do not say that Kafka, Snowflake, or Superset are running unless they have actually been configured and verified.
- Do not say that the dashboard executes a reroute or trade.
- Do not present the synthetic prices or shelf-life estimates as live market or food-safety data.
