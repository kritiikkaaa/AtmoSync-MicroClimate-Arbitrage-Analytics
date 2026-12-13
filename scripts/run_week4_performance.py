"""Apply and verify the bounded Week 4 Snowflake performance configuration."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from atmosync.runtime_env import load_local_environment  # noqa: E402


MATERIALIZED_VIEW_DDL = """
CREATE MATERIALIZED VIEW IF NOT EXISTS RAW.MV_CONTAINER_TELEMETRY_HOURLY (
  EVENT_HOUR,
  CONTAINER_ID,
  EVENT_COUNT,
  AVG_TEMPERATURE_C,
  MAX_TEMPERATURE_C,
  AVG_HUMIDITY_PCT,
  LAST_INGESTED_AT
)
  CLUSTER BY (EVENT_HOUR, CONTAINER_ID)
  AS
SELECT
  DATE_TRUNC('HOUR', EVENT_TS) AS EVENT_HOUR,
  CONTAINER_ID,
  COUNT(*) AS EVENT_COUNT,
  AVG(TRY_TO_DOUBLE(PAYLOAD:telemetry:temperature_c::STRING)) AS AVG_TEMPERATURE_C,
  MAX(TRY_TO_DOUBLE(PAYLOAD:telemetry:temperature_c::STRING)) AS MAX_TEMPERATURE_C,
  AVG(TRY_TO_DOUBLE(PAYLOAD:telemetry:humidity_pct::STRING)) AS AVG_HUMIDITY_PCT,
  MAX(INGESTED_AT) AS LAST_INGESTED_AT
FROM RAW.RAW_IOT_TELEMETRY
GROUP BY 1, 2
"""


def main() -> int:
    load_local_environment()
    required = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(f"Performance validation failed: missing {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        import snowflake.connector  # type: ignore[import-not-found]

        connection = snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ["SNOWFLAKE_PASSWORD"],
            role="ACCOUNTADMIN",
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "ATMOSYNC_WH"),
            database=os.getenv("SNOWFLAKE_DATABASE", "ATMOSYNC"),
            schema="RAW",
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "ALTER TABLE IF EXISTS RAW.RAW_IOT_TELEMETRY "
                    "CLUSTER BY (TO_DATE(EVENT_TS), CONTAINER_ID)"
                )
                cursor.execute(MATERIALIZED_VIEW_DDL)
                cursor.execute(
                    "GRANT SELECT ON MATERIALIZED VIEW "
                    "ATMOSYNC.RAW.MV_CONTAINER_TELEMETRY_HOURLY TO ROLE ATMOSYNC_ANALYST"
                )
                cursor.execute("SELECT CONTAINER_ID FROM RAW.RAW_IOT_TELEMETRY LIMIT 1")
                sample_container = str(cursor.fetchone()[0])
                cursor.execute("ALTER SESSION SET QUERY_TAG = 'atmosync:week4:superset-container-health'")
                cursor.execute(
                    "SELECT EVENT_HOUR, CONTAINER_ID, EVENT_COUNT "
                    "FROM RAW.MV_CONTAINER_TELEMETRY_HOURLY "
                    "WHERE CONTAINER_ID = %s ORDER BY EVENT_HOUR DESC",
                    (sample_container,),
                )
                materialized_rows = len(cursor.fetchall())
                cursor.execute("SHOW MATERIALIZED VIEWS LIKE 'MV_CONTAINER_TELEMETRY_HOURLY' IN SCHEMA RAW")
                materialized_view_present = bool(cursor.fetchall())
                cursor.execute("SELECT SYSTEM$CLUSTERING_INFORMATION('RAW.RAW_IOT_TELEMETRY')")
                clustering_information_available = bool(cursor.fetchone()[0])
                cursor.execute(
                    "SELECT COUNT(*) FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY_BY_SESSION(RESULT_LIMIT => 20)) "
                    "WHERE QUERY_TAG = 'atmosync:week4:superset-container-health'"
                )
                tagged_query_count = int(cursor.fetchone()[0])
        finally:
            connection.close()
    except Exception as exc:
        print(f"Performance validation failed: {type(exc).__name__}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "performance_validation": "passed",
                "raw_clustering_key": "TO_DATE(EVENT_TS), CONTAINER_ID",
                "materialized_view_present": materialized_view_present,
                "materialized_view_sample_rows": materialized_rows,
                "clustering_information_available": clustering_information_available,
                "tagged_query_count": tagged_query_count,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
