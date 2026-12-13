.PHONY: test simulate dry-run dashboard kafka-contract elt-contract alert-dry-run pipeline-plan schedule-plan dbt-parse dbt-compile dbt-connected-build docker-config presentation snowflake-preflight snowflake-performance-validate kafka-throughput-validate superset-chart-validate

PYCACHE_PREFIX ?= /private/tmp/atmosync-pycache

test:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m unittest discover -s tests -v

simulate:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.simulation.sensor_simulator --count 10 --interval-seconds 0

dry-run:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.streaming.kafka_producer --dry-run --count 10 --interval-seconds 0

dashboard:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.dashboard.server

kafka-contract:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.streaming.kafka_consumer --dry-run --max-messages 10

elt-contract:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.streaming.snowflake_loader --dry-run --count 10

alert-dry-run:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.alerts.alert_service --dry-run

pipeline-plan:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.orchestration.pipeline --dry-run

schedule-plan:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src python3 -m atmosync.orchestration.scheduler --once --dry-run

dbt-parse:
	@cd dbt_atmosync && SNOWFLAKE_ACCOUNT=example_org-account SNOWFLAKE_USER=placeholder SNOWFLAKE_PASSWORD=placeholder DBT_LOG_PATH=/private/tmp/atmosync-dbt-logs DBT_TARGET_PATH=/private/tmp/atmosync-dbt-target ../.venv/bin/dbt parse --profiles-dir .

dbt-compile:
	cd dbt_atmosync && ../.venv/bin/dbt deps && ../.venv/bin/dbt compile --profiles-dir .

dbt-connected-build:
	@.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt deps --profiles-dir .
	@.venv/bin/python scripts/with_local_env.py --cwd dbt_atmosync -- ../.venv/bin/dbt build --profiles-dir .

docker-config:
	docker compose config

presentation:
	@.venv/bin/python scripts/generate_presentation.py

snowflake-preflight:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" PYTHONPATH=src .venv/bin/python -m atmosync.integrations.snowflake_preflight

snowflake-performance-validate:
	@PYTHONPYCACHEPREFIX="$(PYCACHE_PREFIX)" .venv/bin/python scripts/run_week4_performance.py

# Connected, bounded validation targets. They read local ignored `.env` values
# through the project's non-shell loader and should not be run against a paid
# warehouse without intended compute usage.
kafka-throughput-validate:
	@.venv/bin/python scripts/validate_kafka_throughput.py --event-count 300 --batch-size 100

superset-chart-validate:
	@.venv/bin/python scripts/validate_superset_charts.py
