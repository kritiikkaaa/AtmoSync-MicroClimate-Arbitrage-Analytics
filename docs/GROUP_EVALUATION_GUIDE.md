# Group Evaluation Guide — Week 3, Day 5

Use this guide for the local evaluator demo. It works without Docker, Kafka, Snowflake, dbt, or a `.env` file.

## Before the evaluator arrives

1. Open Terminal and keep the project folder ready.
2. Open a browser tab but do not close Terminal after starting the dashboard.
3. Replace the four role labels below with your group members' names if you are using slides.

## Commands to run — exactly in this order

### Terminal 1: tests and dashboard

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
```

```bash
make test
```

Show this final result:

```text
Ran 16 tests
OK
```

Say: **“These automated tests validate the data structure, sensor ranges, temperature/humidity exposure calculation, market comparison, priority logic, and dashboard data.”**

Now start the local dashboard:

```bash
make dashboard
```

Show the terminal line:

```text
AtmoSync dashboard is running at http://127.0.0.1:8000
```

Keep this terminal running.

### Browser: local interface

1. Open Chrome or Safari.
2. Press `Command + L`.
3. Enter:

   ```text
   http://localhost:8000
   ```

4. Press Enter.

If you see `Address already in use`, the dashboard is already running. Simply open or refresh `http://localhost:8000`. To restart it, click the dashboard Terminal and press `Ctrl + C`, then run `make dashboard` again.

### Terminal 2: optional engineering proof

Open a new Terminal tab with `Command + T`, then run:

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
```

```bash
make simulate
```

Show one JSON row and say: **“This is our synthetic IoT telemetry source. It includes a timestamp, container ID, route, commodity, temperature, humidity, vibration, and location.”**

Then run:

```bash
make dry-run
```

Show:

```text
Published 10 event(s) to atmosync.telemetry.v1
```

Say: **“This validates the Kafka producer payload format without requiring an active Kafka server during this local presentation.”**

## Dashboard demo sequence

| Step | Click/show | What to say |
| --- | --- | --- |
| 1 | Metrics at the top | “The dashboard shows the generated telemetry volume, readings above safe temperature, urgent reroutes, and estimated value protected.” |
| 2 | Highest-priority decision | “Container A is first because its simulated temperature and humidity drift reduce projected quality. The model recommends rerouting it to Pune.” |
| 3 | Temperature Trend chart | “The dotted line is the avocado 7°C threshold. The drift above it creates temperature degree-hours, which are part of the spoilage-pressure calculation.” |
| 4 | Recommended Market Action cards | “This section lists the market action and the reason. The reroute is chosen only when the projected gain exceeds INR 3 per kilogram.” |
| 5 | Decision Queue | “This compares estimated quality, remaining shelf life, exposure, value at the normal market, best market, margin, and action.” |
| 6 | Action filter → `Reroute only` | “The analyst can isolate only shipments requiring action.” |
| 7 | Commodity filter → `Avocado` | “The analyst can focus the decision queue on a commodity. I will now reset the filters.” |
| 8 | `Show Day 3 model assumptions` | “The logic is transparent: sensor cadence, reroute threshold, priority rule, and shelf-life feasibility guard are visible instead of hidden inside a black-box model.” |
| 9 | Market Feasibility Explorer | “This compares each market’s travel time against time to spoilage. A market needs a two-hour shelf-life buffer to be feasible.” |
| 10 | Temperature stress test → set `+4°C` → Apply stress test | “This is a bounded local what-if test. At this stronger stress level no configured market has the two-hour safety buffer, so the model returns `ESCALATE` rather than selecting an unsafe route. It is not a weather forecast or live production feed.” |
| 11 | Download decision report (CSV) | “This creates a shareable, auditable record for this selected scenario; it includes the temperature offset with every Continue, Reroute, or Escalate recommendation.” |
| 12 | Reset baseline, then Route Health and Raw Telemetry tables | “Reset returns to the original simulation. These tables show the operational container view and the original event shape used by the pipeline.” |

## Brief group introduction — four speakers

### Speaker 1 — Problem and objective

“Good morning, respected evaluator. We are a group of four members, and our project is **AtmoSync: Micro-Climate Arbitrage Analytics**.

The project focuses on perishable commodities such as avocados and mangoes transported in refrigerated containers. Standard supply-chain monitoring often checks delivery time and broad weather forecasts, but it can miss the actual temperature and humidity inside one container. If the internal environment changes, the commodity can lose quality before reaching the market.

Our objective is to monitor container conditions, estimate spoilage pressure, and help a trader decide whether to continue to the planned market or reroute the shipment to a closer market that protects more value.”

### Speaker 2 — Dataset and Week 1 engineering

“For this prototype, our dataset is **synthetic and mock data created inside the project**. We use a Python IoT simulator to generate readings for three containers. Each reading has a timestamp, container ID, route, commodity, location, temperature, humidity, and vibration.

We also created mock commodity price data and market-route options, including travel time, distance, price per kilogram, and handling cost. We clearly label this as simulated prototype data; it is not real commercial data.

In Week 1, we created the Python simulator, Kafka producer design, Snowflake raw-table design, and Kafka-to-Snowflake loader architecture.”

### Speaker 3 — Week 2 and Week 3 Day 1 analytics

“In Week 2, we used dbt model definitions to clean and validate the raw telemetry and join it with mock commodity-price data.

In Week 3 Day 1, we created an explainable spoilage-arbitrage model. It calculates temperature degree-hours and humidity exposure above defined thresholds. This reduces the estimated remaining shelf life and gives a current quality percentage.

For each market option, the model estimates quality at arrival, adjusts the market value for quality and handling cost, and compares the result with the original destination.”

### Speaker 4 — Week 3 Day 2–5 interface and conclusion

“In Week 3 Day 2, we converted the calculation into an at-risk decision interface. The dashboard ranks the highest-priority container first and provides action, commodity, and priority filters.

In Week 3 Day 3, we added a market-feasibility safeguard. The system compares time to spoilage with travel time and only prefers markets that retain at least a two-hour shelf-life buffer.

In Week 3 Day 4, we added an exportable CSV decision report. This creates a shareable record of the recommendation, priority, quality, feasibility, value margin, and reason for each container.

In Week 3 Day 5, we added a bounded temperature stress test. We can apply a +0°C to +5°C offset to the local simulated readings and the dashboard recalculates the risk and decision. If no route remains feasible, it explicitly returns Escalate for manual intervention. This is a sensitivity demonstration, not a weather forecast or a production alert.

In this simulated example, Container A has a temperature and humidity drift. The model recommends rerouting it from Bengaluru to Pune because the shorter travel time protects more estimated value. The current estimated gain is shown as approximately INR 7.83 per kilogram.

At this stage, the dashboard is a local simulated prototype. Our next steps are to validate the assumptions with approved data, run the dbt models against Snowflake, build the connected Superset dashboard, and then add automated alerts in Week 4. Thank you.”

## If the evaluator asks “Where is the dataset from?”

Answer exactly:

> “For this academic prototype, the telemetry dataset is synthetically generated by our Python IoT simulator, and the commodity prices and market options are mock reference datasets created in CSV files. We used simulated data because no confidential company shipment or commercial pricing data was provided. The data schema is designed so approved real sensor and market data can replace these mock inputs later.”

## If the evaluator asks “Why did you recommend Pune?”

Answer exactly:

> “Container A has excess temperature and humidity exposure, so its projected quality falls faster. Pune is the nearer secondary market in our simulated market-options dataset. The shorter travel time preserves enough estimated quality to offset its lower price and handling cost, giving an estimated improvement of INR 7.83 per kilogram compared with Bengaluru.”

## Scope summary

| Completed | Still planned |
| --- | --- |
| Weeks 1–2 engineering/data model foundation | Connected Kafka → Snowflake proof using real credentials |
| Week 3 Day 1 exposure, shelf-life, and market-value prototype | Assumption tuning with approved domain data |
| Week 3 Day 2 decision queue, ranking, filters, and local UI | Connected Superset executive dashboard |
| Week 3 Day 3 market-feasibility explorer and shelf-life buffer | Week 4 orchestration and alerts |
| Week 3 Day 4 CSV decision report and analyst handoff | Connected reporting using approved production data |
| Week 3 Day 5 bounded temperature stress test and scenario-matched CSV | Model validation using approved historical data |
| Automated unit tests and local dashboard | Week 4 orchestration and Slack/email alerts |

