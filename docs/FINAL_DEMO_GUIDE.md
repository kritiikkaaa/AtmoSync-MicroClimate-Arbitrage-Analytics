# Final Demonstration Guide

## A. Safe local demonstration

Run these commands in order. They do not need Docker, Snowflake, Slack, or email credentials.

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
make test
make kafka-contract
make elt-contract
make alert-dry-run
make pipeline-plan
make schedule-plan
make dashboard
```

Open [http://localhost:8000](http://localhost:8000). Leave the dashboard terminal running. Use `Ctrl+C` after the demo.

### What to show in the browser

1. Baseline decision: Container A is recommended for reroute to Pune because the model’s freshness and value guardrails both pass.
2. Decision trace: open the guardrail section to show the candidate market, shelf-life buffer, expected value gain, and the final outcome.
3. Threshold behavior: set **Minimum reroute gain** to ₹10/kg and apply the policy. The outcome switches to Continue because the lower gain does not meet policy.
4. Safety behavior: reset policy, set **Temperature stress** to +4°C, and apply it. The model returns Escalate, not an automatic market selection.
5. Alert preview: show that the Week 4 panel identifies exactly the qualifying synthetic decision but is labelled **Dry run — no delivery**.
6. Evidence: download the decision CSV, comparison CSV, and JSON evidence package.

## B. Connected integration demonstration

Use this only after Docker Desktop reports that it is running and valid Snowflake values have been set locally in `.env`. This connected route was successfully exercised on 12 December 2026 with bounded synthetic telemetry; see [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md). Do not claim the result for a changed environment until the commands succeed again.

```bash
cd /Users/HP/Downloads/AtmoSync-MicroClimate-Arbitrage-Analytics
docker compose up -d --build
docker compose ps

. .venv/bin/activate
export PYTHONPATH=src
export KAFKA_BOOTSTRAP_SERVERS=localhost:29092
python3 -m atmosync.streaming.kafka_producer --create-topic --count 100 --interval-seconds 0
python3 -m atmosync.streaming.kafka_consumer --max-messages 10
python3 -m atmosync.streaming.snowflake_loader --max-messages 100 --batch-size 100

.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt deps --profiles-dir .
.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt build --profiles-dir .
```

Then open `http://localhost:8088` and follow [SUPERSET_SETUP.md](SUPERSET_SETUP.md). Run the Snowflake clustering/materialized-view verification statements in `sql/snowflake/02_week4_performance.sql`. For scheduled connected orchestration:

```bash
PYTHONPATH=src python3 -m atmosync.orchestration.scheduler --interval-seconds 900 --enable-notifications
```

The scheduler sends Slack/email only if all relevant local configuration values are explicitly present. Test alert policy safely first with `make alert-dry-run`.

## Short presentation script

“Good morning. Our project is AtmoSync: Micro-Climate Arbitrage Analytics. It helps a commodities trader monitor perishable cargo at container level and decide whether the planned market should be retained, rerouted, or escalated for manual review before quality loss removes the commercial benefit.

The architecture begins with a deterministic Python simulator that emits temperature, humidity, and vibration events. In the connected design, Kafka streams those events, Snowflake stores the original JSON and offsets, dbt transforms it into health and arbitrage datasets, and Apache Superset presents the executive dashboard. We use clearly identified mock prices, routes, and quality rules for this academic prototype.

On this local dashboard, Container A has controlled temperature drift. At the baseline, Pune is selected because it retains a safe shelf-life buffer and provides higher estimated recoverable value than the primary market. The guardrail trace makes both conditions visible.

If I raise the reroute gain threshold to ₹10 per kilogram, the model retains the primary market because the financial policy is not met. If I apply a +4°C stress test, no market meets the freshness rule, so the model escalates for manual intervention instead of making an unsafe automatic choice.

Week 4 adds scheduled Kafka publishing, Snowflake loading, dbt build, and alert evaluation, plus Snowflake clustering/materialized-view definitions and a final Superset dashboard. In our bounded connected validation, Kafka, Snowflake, dbt, all eight Superset charts, and one Mailtrap SMTP alert were successfully exercised. The immediate repeat alert was suppressed by the cooldown. This local dashboard panel is still deliberately dry-run, so it does not send a message during the presentation.

The project includes tested local evidence, a connected-validation record, the final report, evaluation record, and reproducible deployment instructions. We do not claim production telemetry, trade outcomes, or delivery to a real customer mailbox.”

## Demonstration guardrails

- Say “synthetic” or “mock” whenever displaying local data or financial values.
- Never enter or share an account password, Snowflake key, webhook URL, or SMTP secret on screen.
- Do not describe a dry-run alert as a sent message.
- Do not claim a materialized view or Superset chart has run until the target environment has returned a successful result.
