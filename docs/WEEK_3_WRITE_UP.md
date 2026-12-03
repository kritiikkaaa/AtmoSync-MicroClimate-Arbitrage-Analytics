# Week 3 Write-Up — Spoilage Arbitrage Analytics and Decision Dashboard

**Project:** AtmoSync: Micro-Climate Arbitrage Analytics  
**Internship role:** Data Associate L1 Intern  
**Organisation:** Infotact Solutions  
**Week focus:** Advanced analytics, spoilage-arbitrage calculation, and an at-risk container decision interface

## 1. Introduction

AtmoSync is a supply-chain analytics prototype for perishable commodities such as avocados and mangoes. Traditional supply-chain monitoring may track planned delivery times and broad weather conditions but can miss the micro-climate inside an individual refrigerated container. A temperature or humidity drift inside a single container can reduce product quality before the shipment reaches its planned destination.

The Week 3 objective was to convert the raw container-health signals developed in Weeks 1 and 2 into an actionable business decision. Instead of only showing an abnormal temperature reading, the system estimates the effect on remaining shelf life, compares market options, and identifies whether rerouting can protect more value.

## 2. Week 3 Objectives

The Week 3 work focused on the following objectives:

1. Develop an explainable spoilage-pressure model using temperature and humidity exposure.
2. Estimate remaining shelf life and current quality for each container.
3. Compare the planned destination with a nearer secondary market.
4. Calculate quality-adjusted recoverable value per kilogram.
5. Recommend `CONTINUE`, `REROUTE`, or `ESCALATE` based on financial value and route feasibility.
6. Build an interactive dashboard that highlights the most urgent container and enables filtering of decisions.
7. Validate that a selected market can be reached before the estimated remaining shelf life is exhausted.
8. Run a bounded temperature sensitivity scenario without changing the baseline simulated dataset.

## 3. Dataset Used

This project currently uses **synthetic and mock prototype datasets**. No confidential company shipment data or commercial market data was provided.

| Dataset | Source | Fields used |
| --- | --- | --- |
| IoT container telemetry | Python `TelemetrySimulator` in the project | Timestamp, container ID, route, commodity, location, temperature, humidity, and vibration |
| Commodity price data | Mock CSV reference file | Commodity, market, date, and market price per kilogram |
| Commodity-quality rules | Mock CSV reference file | Shelf life, temperature threshold, humidity threshold, and exposure penalties |
| Market options | Mock CSV reference file | Primary/secondary market, travel time, distance, price, and handling cost |

The simulator generates readings for three sample containers: two avocado shipments and one mango shipment. It deliberately introduces a temperature and humidity drift for Container A (`CONT-A-AVO-001`) so that the Week 3 decision logic can be tested in a controlled manner.

## 4. Work Completed

### Day 1 — Spoilage-Arbitrage Model Foundation

An explainable, rule-based analytics model was created in Python and represented in dbt model definitions.

The model measures:

- **Temperature degree-hours:** the accumulated temperature above the commodity’s defined cold-chain limit.
- **Humidity percent-hours:** the accumulated humidity above the allowed commodity limit.
- **Shelf-life loss:** additional loss caused by excess temperature and humidity exposure.
- **Quality now:** remaining shelf life expressed as a percentage.
- **Quality at arrival:** projected quality after the travel time to each market.
- **Recoverable value:** market price adjusted for projected quality and handling cost.

The following calculation logic is used:

```text
temperature degree-hours = max(temperature − temperature limit, 0) × interval hours
humidity percent-hours = max(humidity − humidity limit, 0) × interval hours

shelf-life loss =
  (temperature degree-hours × temperature penalty)
  + (humidity percent-hours × humidity penalty)

remaining shelf life = baseline shelf life − observation time − shelf-life loss
quality now (%) = remaining shelf life / baseline shelf life × 100

recoverable value (INR/kg) =
  market price × projected quality at arrival − handling cost
```

The market option with the greatest estimated recoverable value is selected. A secondary market receives a `REROUTE` recommendation only when it improves value by at least **INR 3 per kilogram** compared with the planned destination.

### Day 2 — At-Risk Container Decision Interface

The Day 1 calculation was converted into an operator-facing dashboard. The local interface includes:

- A **Highest-Priority Decision** card for the shipment requiring immediate attention.
- A temperature trend chart with the avocado monitoring threshold shown at 7°C.
- Recommended market-action cards with the business reason for the decision.
- A complete spoilage-arbitrage decision queue containing quality, shelf life, exposure, market value, margin, and action.
- Action, commodity, and priority filters.
- Visible model assumptions so that the decision logic remains auditable.

The interface classifies decisions as follows:

| Rule | Priority status |
| --- | --- |
| A secondary market improves estimated value by at least INR 3/kg | `URGENT` and `REROUTE` |
| No reroute, but estimated spoilage risk is at least 35% | `MONITOR` and `CONTINUE` |
| No reroute and estimated spoilage risk is below 35% | `STABLE` and `CONTINUE` |
| No configured market has the two-hour shelf-life buffer | `URGENT` and `ESCALATE` for manual intervention |

### Day 3 — Market Feasibility and Shelf-Life Buffer

Day 3 added a feasibility safeguard to the market comparison. For every market option, the model now calculates the estimated time to spoilage and subtracts the projected travel time. The resulting shelf-life buffer determines whether an option is feasible:

```text
time to spoilage = quality now (%) × commodity shelf life / 100
shelf-life buffer = time to spoilage − travel time
```

A market is labelled `FEASIBLE` only when the calculated buffer is at least two hours. The decision model ranks feasible options ahead of infeasible options before comparing projected value. The dashboard includes a Market Feasibility Explorer where a user can select a container and compare its primary and secondary market options by distance, travel time, quality at arrival, buffer, feasibility, and value.

### Day 4 — Decision Report and Analyst Handoff

Day 4 added an export-ready decision handoff. The dashboard now provides a downloadable CSV report of the current ranked container decisions. The report captures the generated timestamp, priority rank, container, commodity, estimated quality, remaining shelf life, risk, primary and recommended market, feasibility, shelf-life buffer, value margin, action, priority, and recommendation reason. This creates an auditable record that can be shared with an operations or trading reviewer after the dashboard analysis.

### Day 5 — Controlled Temperature Stress Test

Day 5 added a controlled temperature sensitivity test to the local dashboard. The user can apply a uniform offset from `+0°C` to `+5°C` to the local synthetic telemetry snapshot and re-run the same exposure, shelf-life, market-feasibility, and recommendation logic. When no configured market retains the required two-hour shelf-life buffer, the model returns `ESCALATE` for manual intervention rather than presenting an unsafe automatic route. The baseline snapshot is generated separately and is not altered by the test. The CSV decision report also uses the selected scenario, so the analyst can save the same results visible on screen.

This feature is deliberately labelled as a bounded what-if simulation. It is useful for demonstrating how the model responds to warmer container conditions, but it is not a weather forecast, a live sensor feed, or an automatic reroute instruction.

## 5. Results

The controlled Container A scenario produced the following Week 3 prototype output:

| Container | Planned market | Recommended market | Action | Priority | Estimated margin |
| --- | --- | --- | --- | --- | --- |
| CONT-A-AVO-001 | Bengaluru | Pune | REROUTE | URGENT | +INR 7.83/kg |
| CONT-B-AVO-002 | Hyderabad | Hyderabad | CONTINUE | STABLE | INR 0.00/kg |
| CONT-C-MNG-003 | Pune | Pune | CONTINUE | STABLE | INR 0.00/kg |

Container A accumulated excess temperature and humidity exposure. In the prototype market-options data, Pune is substantially closer than Bengaluru. The shorter transit time preserves sufficient estimated quality to offset Pune’s lower market price and the handling cost, resulting in a positive estimated gain of INR 7.83 per kilogram.

The other two containers remain on their planned routes because their primary markets retain the highest estimated recoverable value under the current assumptions.

For Day 5, the evaluator can apply `+4°C` in the dashboard’s Temperature stress test panel. The interface will recompute the synthetic readings and all downstream metrics from that selected scenario. Under the current mock rules, this produces an urgent `ESCALATE` state for Container A because no configured market retains the required shelf-life buffer. Resetting the control returns to the unmodified baseline snapshot.

## 6. Technical Implementation

| Area | Week 3 implementation |
| --- | --- |
| Python analytics | `src/atmosync/analytics/spoilage_arbitrage.py` contains the rule-based exposure, quality, market-value, and recommendation calculations. |
| dbt exposure model | `int_spoilage_exposure.sql` defines the Snowflake/dbt transformation for sensor exposure and shelf-life estimation. |
| dbt recommendation model | `fct_spoilage_arbitrage.sql` compares market scenarios and generates recommendation, priority, shelf-life buffer, and feasibility fields. |
| Local user interface | `src/atmosync/dashboard/` serves the decision queue at `http://localhost:8000`. |
| Scenario layer | The local dashboard accepts a bounded temperature offset and recalculates the synthetic snapshot without mutating the baseline data. |
| Reference data | Commodity rules and market options are maintained as versioned CSV seed files. |

## 7. Validation

The project currently includes 16 automated tests. The Week 3 tests verify that:

- stable sensor readings consume normal observation time but create no exposure penalty;
- excess temperature and humidity reduce estimated shelf life;
- Container A’s controlled drift results in `URGENT REROUTE` to Pune;
- Container B remains on its primary route;
- dashboard data ranks the urgent reroute first; and
- an option whose travel time exceeds remaining shelf life is labelled `NOT_FEASIBLE`; and
- the decision report includes all ranked recommendations and key audit fields; and
- a higher bounded temperature scenario increases calculated exposure without changing the baseline snapshot; and
- unsupported temperature offsets are rejected; and
- dbt model definitions include exposure and market-decision logic.

The local dashboard API and user-interface assets were also checked successfully. The required command is:

```bash
make test
```

## 8. Limitations and Future Work

The current model is an explainable academic prototype. The shelf-life limits, exposure penalties, travel times, prices, and handling costs are mock assumptions and should be validated with approved commodity and logistics experts before operational use.

The remaining work includes:

- Run the dbt models against a connected Snowflake account.
- Build the equivalent executive dashboard in Apache Superset.
- Replace mock data with approved real IoT and market-price inputs.
- Tune the spoilage assumptions using historical outcomes.
- Add scheduled dbt runs and automated Slack/email alerts in Week 4.

## 9. Conclusion

Week 3 successfully extends AtmoSync from a container-monitoring prototype into an initial decision-support system. The project now detects micro-climate risk, estimates its impact on product quality, compares market alternatives, prioritises a reroute decision through a clear dashboard interface, and demonstrates the effect of a controlled warmer-temperature scenario.

The Week 3 result demonstrates the intended business value of AtmoSync: transforming raw container telemetry into a timely, explainable action that can help reduce spoilage-related losses.

