# Local Dashboard — What to Show in the Week 3, Day 5 Review

## Start it

From the project folder, run:

```bash
make dashboard
```

Then open **http://localhost:8000** in Chrome/Safari. Keep the terminal open while presenting; `Ctrl+C` stops the dashboard.

No `.env`, Docker, Kafka, Snowflake, or dbt installation is required for this view. It uses the same deterministic Python sensor simulator that powers the Kafka producer and the Week 3 spoilage-arbitrage calculation, so the interface is always ready to show.

## What appears in the interface

| Screen element | What to say in review |
| --- | --- |
| Telemetry readings and at-risk readings | “The Python IoT simulator generates schema-controlled temperature, humidity, and vibration messages for three mock shipments.” |
| Temperature trend | “This is a decision-model input. The dotted 7°C line is the avocado monitoring threshold.” |
| Container A alert | “Container A is given a controlled temperature/humidity drift to test whether abnormal cold-chain conditions become visible.” |
| Spoilage arbitrage decision engine | “The model calculates exposure, estimated remaining shelf life, quality-adjusted market value, and a Continue, Reroute, or Escalate action.” |
| Recommended market action | “Container A's shorter Pune route preserves more value in the prototype calculation, so it is recommended for rerouting.” |
| Highest-priority decision | “The dashboard places the urgent Container A reroute first, so an analyst can act on the most time-sensitive shipment.” |
| Filters | “The decision queue can be filtered by action, commodity, and priority. This lets a trader focus only on reroutes or only on one commodity.” |
| Market feasibility explorer | “This compares time to spoilage against travel time. A market is feasible only if the shipment is expected to arrive with at least a two-hour shelf-life buffer.” |
| Decision handoff | “The dashboard exports the full ranked decision queue as a CSV, so the analyst has a shareable and auditable record of the recommendation.” |
| Temperature stress test | “This is a controlled, local what-if test. Applying +1°C to +5°C recalculates synthetic telemetry, risk, shelf life, and market actions. If no market is feasible, it escalates the case instead of selecting an unsafe route. It is not a weather forecast or live production data.” |
| Route-health table | “The cleaned dataset groups container readings by route, commodity, destination, status, and model decision.” |
| Raw telemetry table | “These are the fields that are sent as Kafka JSON and stored in Snowflake’s raw `VARIANT` payload in the connected pipeline.” |
| Data-flow cards | “Week 1 builds simulator/Kafka/raw storage, Week 2 cleans and joins the data, and Week 3 converts sensor exposure into a feasible market action.” |

## Honest scope statement

The page has a visible **Local simulated demo** label. It is a presentation interface for the completed Week 1–3 Day 5 code and is not presented as a live Superset/Snowflake connection. The temperature slider is a bounded synthetic sensitivity test, not a forecast. The actual Kafka, Snowflake, dbt, and Superset implementation files remain in the repository and the connected review steps are in `MID_PROJECT_REVIEW.md`.

## Suggested two-minute demo

1. Open the local dashboard and point out the total readings and three containers.
2. Explain the Temperature Trend chart and the 7°C threshold.
3. Open/point to the Container A alert and explain that it is an intentionally simulated drift.
4. Show the Highest-Priority Decision: it recommends rerouting Container A to Pune.
5. Filter the queue to **Reroute only**, then reset it.
6. Show the Market Feasibility Explorer and compare travel time with shelf-life buffer for Container A.
7. Set the **Temperature stress test** slider to `+4°C`, click **Apply stress test**, and show the urgent `ESCALATE` output: no configured market retains the two-hour safety buffer. Then click **Reset baseline**.
8. Click **Download decision report (CSV)** and explain that it matches the currently selected scenario.
9. Show the Route Health table and Raw Telemetry Events table.
10. Finish: “The remaining work is to validate these assumptions in Snowflake/Superset. Week 4 will automate scheduled dbt runs and alerts.”

