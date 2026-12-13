"""Perform a credential-safe, read-only Snowflake access preflight."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from atmosync.runtime_env import load_local_environment


REQUIRED_ENVIRONMENT = (
    "SNOWFLAKE_ACCOUNT",
    "SNOWFLAKE_USER",
    "SNOWFLAKE_PASSWORD",
    "SNOWFLAKE_WAREHOUSE",
    "SNOWFLAKE_DATABASE",
    "SNOWFLAKE_INGEST_ROLE",
    "SNOWFLAKE_DBT_ROLE",
    "SNOWFLAKE_ALERT_ROLE",
)


def _connector() -> Any:
    try:
        import snowflake.connector  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt before running the Snowflake preflight.") from exc
    return snowflake.connector


def run_preflight() -> dict[str, object]:
    """Check role authentication and raw-table read access without writing data."""

    load_local_environment()
    missing = [name for name in REQUIRED_ENVIRONMENT if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing required local configuration: {', '.join(missing)}")

    connector = _connector()
    database = os.environ["SNOWFLAKE_DATABASE"]
    outcomes: list[dict[str, object]] = []
    for role, schema in (
        (os.environ["SNOWFLAKE_INGEST_ROLE"], "RAW"),
        (os.environ["SNOWFLAKE_DBT_ROLE"], "ANALYTICS"),
        (os.environ["SNOWFLAKE_ALERT_ROLE"], "ANALYTICS"),
    ):
        connection = connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            role=role,
            warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
            database=database,
            schema=schema,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE()")
                active_role, active_warehouse, active_database = cursor.fetchone()
                cursor.execute("SELECT COUNT(*) FROM RAW.RAW_IOT_TELEMETRY")
                raw_row_count = int(cursor.fetchone()[0])
            outcomes.append(
                {
                    "role": str(active_role),
                    "warehouse": str(active_warehouse),
                    "database": str(active_database),
                    "raw_table_access": "passed",
                    "raw_row_count": raw_row_count,
                }
            )
        finally:
            connection.close()
    return {"snowflake_preflight": "passed", "roles": outcomes}


def main() -> int:
    try:
        print(json.dumps(run_preflight(), sort_keys=True))
    except RuntimeError as exc:
        print(f"Snowflake preflight failed: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # do not echo connection-string values or secrets
        print(f"Snowflake preflight failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
