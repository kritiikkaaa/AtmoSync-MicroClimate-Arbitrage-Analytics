-- AtmoSync Week 4: run as ACCOUNTADMIN in the trial account. The project
-- warehouse is intentionally created under that role during setup.
--
-- This script improves pruning for the workload actually used by the dashboard:
-- time windows narrowed by container.  Monitor cost and clustering information
-- before retaining clustering in a production account.

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE ATMOSYNC_WH;
USE DATABASE ATMOSYNC;

ALTER TABLE IF EXISTS RAW.RAW_IOT_TELEMETRY
  CLUSTER BY (TO_DATE(EVENT_TS), CONTAINER_ID);

-- Snowflake materialized views must read exactly one base table.  This view
-- therefore intentionally pre-aggregates raw telemetry only; price joins and
-- recommendation logic remain dbt models.  Materialized views require a
-- Snowflake edition/privileges that support them.  If CREATE MATERIALIZED VIEW
-- is unavailable in the target account, continue with the dbt incremental
-- model below and record the command's account-level error in the review log.
-- Snowflake requires an explicit column list when a materialized view uses
-- CLUSTER BY. Keep these names aligned with the SELECT aliases below.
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
GROUP BY 1, 2;

USE ROLE ACCOUNTADMIN;
GRANT SELECT ON MATERIALIZED VIEW ATMOSYNC.RAW.MV_CONTAINER_TELEMETRY_HOURLY
  TO ROLE ATMOSYNC_ANALYST;

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE ATMOSYNC_WH;
USE DATABASE ATMOSYNC;

-- Use a query tag to make dashboard workload history auditable.  The selective
-- predicates deliberately match the clustering fields instead of scanning
-- every raw JSON payload.
ALTER SESSION SET QUERY_TAG = 'atmosync:week4:superset-container-health';
SELECT
  EVENT_HOUR,
  CONTAINER_ID,
  EVENT_COUNT,
  AVG_TEMPERATURE_C,
  MAX_TEMPERATURE_C,
  AVG_HUMIDITY_PCT,
  LAST_INGESTED_AT
FROM RAW.MV_CONTAINER_TELEMETRY_HOURLY
WHERE EVENT_HOUR >= DATEADD('day', -7, CURRENT_TIMESTAMP())
  AND CONTAINER_ID = '<container_id>'
ORDER BY EVENT_HOUR DESC;

-- Verification commands: run after the DDL above, then capture the actual
-- output in the final evaluation file.  They are not claims of an executed
-- connected environment.
SHOW MATERIALIZED VIEWS LIKE 'MV_CONTAINER_TELEMETRY_HOURLY' IN SCHEMA RAW;
SELECT SYSTEM$CLUSTERING_INFORMATION('RAW.RAW_IOT_TELEMETRY');
SELECT QUERY_ID, QUERY_TAG, TOTAL_ELAPSED_TIME, BYTES_SCANNED, PARTITIONS_SCANNED
FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY_BY_SESSION(RESULT_LIMIT => 20))
WHERE QUERY_TAG = 'atmosync:week4:superset-container-health'
ORDER BY START_TIME DESC;
