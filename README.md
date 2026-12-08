# AtmoSync: MicroClimate Arbitrage Analytics

A local demonstration project that simulates container sensor readings, analyzes temperature risk, estimates mock market reroute uplift, and displays recommendations in an HTML dashboard.

## Quick start

Run these commands from the repository folder in PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe scripts\run_pipeline.py
```

Open the generated dashboard:

```powershell
start .\reports\charts\arbitrage_dashboard.html
```

The project uses Python's standard library and SQLite. No `requirements.txt`, Docker, or package installation is needed.

## Pipeline

The one-command pipeline:

1. Generates synthetic sensor readings for three containers.
2. Validates readings and saves valid and rejected CSV files.
3. Analyzes microclimate conditions and creates charts.
4. Simulates a local sensor event stream in JSON Lines format and summarizes it.
5. Loads sensor readings and mock market quotes into a local SQLite warehouse.
6. Builds a SQL analytics mart, reroute recommendations, and an HTML dashboard.

## Configuring the demo risk threshold

The default reroute risk threshold is 50%. To use a different threshold for the current PowerShell session, set the environment variable before running the pipeline. For example, to use 60%:

```powershell
$env:ATMOSYNC_RISK_THRESHOLD_PCT = "60"
.\.venv\Scripts\python.exe scripts\run_pipeline.py
```

The threshold must be between 0 and 100. To return to the default for the current session:

```powershell
Remove-Item Env:ATMOSYNC_RISK_THRESHOLD_PCT
```
## Interactive dashboard

Open the dashboard after running the pipeline:

```powershell
start .\reports\charts\arbitrage_dashboard.html
## Local data and outputs

- `data/raw/`: synthetic sensor readings and mock market quotes.
- `data/processed/`: validation results, analysis outputs, and the exported SQLite mart.
- `data/stream/`: locally simulated sensor events in JSON Lines format.
- `data/atmosync_warehouse.db`: generated SQLite database; it is ignored by Git.
- `reports/charts/`: SVG charts and HTML dashboards.
- `scripts/`: pipeline, streaming simulation, SQLite, recommendation, and dashboard scripts.
- `src/atmosync/`: sensor simulation, validation, and microclimate analytics code.

## Metric definitions

- **Temperature risk:** A demo score based on how much a sensor reading exceeds the configured temperature limit for its commodity. Scores are capped at 100 and averaged.
- **Divergence score:** A measure of how much a location's readings differ from network averages. A high divergence score does not necessarily mean high temperature risk.
- **Net reroute uplift:** `(alternate market price - origin market price) × quantity - extra freight cost`.
- **Reroute candidate:** A demo recommendation when average temperature risk meets or exceeds the configured threshold and estimated reroute uplift is positive.

## Assumptions and limitations

Sensor readings, market prices, quantities, temperature limits, and recommendations use synthetic demonstration values. The risk score is an educational heuristic, not a food-safety assessment. Do not use the results to make real shipment decisions.

The event stream is simulated locally with Python and a JSON Lines file; it does not use Kafka. The warehouse is local SQLite; Snowflake, dbt, and Superset are not deployed.