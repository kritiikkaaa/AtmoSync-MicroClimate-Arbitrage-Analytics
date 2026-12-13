# Week 2 Write-Up — Data Transformation and Baseline Monitoring

## Goal

The Week 2 objective was to transform raw IoT events into clean analytical data, join market-price assumptions, and specify baseline monitoring views for Superset.

## Work completed

- Added dbt source definitions for `RAW.RAW_IOT_TELEMETRY`.
- Built a staging model that extracts typed telemetry attributes from the Snowflake `VARIANT` payload.
- Added mock commodity-price seed data in INR.
- Built an enriched telemetry model that joins the cleaned events with commodity prices and assigns a temperature status.
- Added dbt schema checks and a price-join coverage test.
- Added Superset dataset and chart specifications for raw-telemetry integrity, container temperature over time, and route-health summary.

## Why this work was needed

Raw JSON is useful for traceability but not convenient for analysis. The dbt models create a reliable table shape for time-series charts and market-aware analytics. The mock price data lets the project demonstrate the required market join before a live commodity-price source is connected.

## Evidence for review

The reviewer can inspect:

- `dbt_atmosync/models/staging/stg_iot_telemetry.sql`
- `dbt_atmosync/models/intermediate/int_container_telemetry_enriched.sql`
- `dbt_atmosync/seeds/commodity_prices.csv`
- `superset/dataset_and_chart_specs.yml`

For a connected environment, configure `dbt_atmosync/profiles.yml` from `profiles.yml.example`, then run `dbt seed` and `dbt build` inside `dbt_atmosync`.

## Connected-environment note

Superset specifications are included, but a live Superset dashboard requires a configured Snowflake connection and an available Superset instance. The local AtmoSync dashboard is a separate presentation layer for the synthetic prototype.

### Follow-up connected validation

The final connected dbt build seeded the reference data and completed all 36 dbt tasks without warnings or errors. The Snowflake-backed Superset datasets and baseline route/temperature charts were then provisioned and validated as part of the eight-chart executive dashboard. See [CONNECTED_VALIDATION_EVIDENCE.md](CONNECTED_VALIDATION_EVIDENCE.md).
